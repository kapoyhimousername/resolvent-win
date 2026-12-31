"""What the current network lets through. Used before a test and while a test waits for the internet.

examine()     before a test: is DNS on port 53 redirected, and which protocols does this network block?
ipv6_works()  does a real lookup over IPv6 get an answer? An address alone says little: many networks hand
              out IPv6 addresses that lead nowhere
online()      is the internet reachable now?

Redirected DNS. A router, a provider or a program on this PC can answer every query to port 53 itself. Then
"1.1.1.1 over UDP" measures that program. Two checks find it:

1. A query to addresses where no server can exist (reserved for documentation). An answer means that all of
   port 53 is redirected. Several addresses get two packets each, so one lost packet hides nothing.
2. Some networks redirect only the servers they know. So four providers are asked for the name of their server
   (id.server, class CHAOS). Each handles this in its own way. On 31 December 2026 Cloudflare gave "msp01", Quad9
   gave "res721.dfw", Google an error and AdGuard "no such name". When at least three answer and all answers are the
   same, one device has answered for all of them. The check compares the answers with each other and expects no
   certain text, because the providers change the form of their names (tools/check_network.py shows the answers).

Blocked protocols. Each protocol is tried with 2 or 3 well-known servers. When none answers and the internet
works otherwise, the network blocks that protocol, whether it refuses it or drops it silently.
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from typing import Any

import dns.message
import dns.rcode
import dns.rdatatype

from . import transports

NOWHERE = {"ipv4": ("192.0.2.1", "198.51.100.1", "203.0.113.1"),              # RFC 5737
           "ipv6": ("2001:db8::53", "2001:db8:1::53", "3fff::53")}            # RFC 3849 and RFC 9637

_CF, _GG, _Q9 = ("1.1.1.1", "2606:4700:4700::1111"), ("8.8.8.8", "2001:4860:4860::8888"), ("9.9.9.9", "2620:fe::fe")
_AG, _ALI = ("94.140.14.140", "2a10:50c0::1:ff"), ("223.5.5.5", "2400:3200::1")
IDENTITY = {"ipv4": tuple(x[0] for x in (_CF, _Q9, _GG, _AG)), "ipv6": tuple(x[1] for x in (_CF, _Q9, _GG, _AG))}
REFERENCES: dict[str, tuple[tuple[tuple[str, str], int, str], ...]] = {
    "udp": ((_CF, 53, ""), (_GG, 53, ""), (_Q9, 53, "")),
    "tcp": ((_CF, 53, ""), (_GG, 53, ""), (_Q9, 53, "")),
    "dot": ((_CF, 853, "one.one.one.one"), (_GG, 853, "dns.google"), (_Q9, 853, "dns.quad9.net")),
    "doh": ((_CF, 443, "cloudflare-dns.com"), (_GG, 443, "dns.google"), (_Q9, 443, "dns.quad9.net")),
    "doh3": ((_CF, 443, "cloudflare-dns.com"), (_GG, 443, "dns.google")),
    "doq": ((_AG, 853, "unfiltered.adguard-dns.com"), (_ALI, 853, "dns.alidns.com")),
}
WHAT = {"udp": "DNS on UDP port 53", "tcp": "DNS on TCP port 53", "dot": "DoT on TCP port 853", "doh": "HTTPS on TCP port 443",
        "doh3": "HTTP/3 on UDP port 443", "doq": "DoQ on UDP port 853"}
FAMILY_NAME = {"ipv4": "IPv4", "ipv6": "IPv6"}


class NoInternet(Exception):
    """Nothing answered over any protocol. Shown to the user as it is."""

    def __init__(self) -> None:
        super().__init__("The internet cannot be reached from this PC. Check the connection and start the test again.")


@dataclass
class Checks:
    """What examine() found. `blocked` maps a protocol to the reason, for one family with the key "dot/ipv6"."""
    results: dict[str, str] = field(default_factory=dict)
    blocked: dict[str, str] = field(default_factory=dict)
    redirected: dict[str, bool] = field(default_factory=dict)        # by family
    redirect_scope: str = ""                                          # "all", "known servers", or ""
    redirect_detail: str = ""
    internet: bool = True

    @property
    def any_redirect(self) -> bool:
        return any(self.redirected.values())

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def families(family: str) -> list[str]:
    return ["ipv4", "ipv6"] if family == "both" else [family]


async def _udp_ask(ip: str, name: str, rdtype: str = "A", rdclass: str = "IN", timeout: float = 2.5,
                   retry_s: float = 0.8) -> dns.message.Message | None:
    q = dns.message.make_query(name, rdtype, rdclass)
    try:
        data, _, _ = await transports.udp_exchange(ip, 53, q.to_wire(), q.id, timeout, retry_s)
        return dns.message.from_wire(data, ignore_trailing=True)
    except asyncio.CancelledError:
        raise
    except Exception:  # noqa: BLE001  (no answer, a refusal, or no route: all mean "nothing there")
        return None


def _txt(r: dns.message.Message | None) -> str:
    for rrset in (r.answer if r else []):
        if rrset.rdtype == dns.rdatatype.TXT:
            for rd in rrset:
                return b"".join(rd.strings).decode(errors="replace").strip()  # type: ignore[attr-defined]
    return ""


async def redirect(family: str) -> tuple[str, str]:
    """(scope, detail) for one family. scope is "all", "known servers" or "" (not redirected)."""
    answers = await asyncio.gather(*(_udp_ask(ip, "example.com") for ip in NOWHERE[family]))
    hits = [ip for ip, r in zip(NOWHERE[family], answers, strict=True) if r is not None]
    if hits:
        return "all", f"{hits[0]} answered on port 53, and no server exists there."
    who = await asyncio.gather(*(_udp_ask(ip, "id.server", "TXT", "CH") for ip in IDENTITY[family]))
    told = [(ip, dns.rcode.to_text(r.rcode()), _txt(r)) for ip, r in zip(IDENTITY[family], who, strict=True) if r is not None]
    if len(told) >= 3 and len({(code, name) for _, code, name in told}) == 1:
        return "known servers", (f"{', '.join(ip for ip, _, _ in told)} are servers of different providers. All gave the same "
                                 f"answer to the question for their name ({told[0][2] or told[0][1]}).")
    return "", "No answer came from addresses without a server."


async def _try(protocol: str, ip: str, port: int, host: str, timeout: float) -> str:
    """"ok", or the reason a lookup over this protocol failed."""
    t = transports.make(protocol, ip, port, host, "/dns-query", timeout, 1.0)
    try:
        r = await asyncio.wait_for(t.query("example.com"), timeout + 1)
        return "ok" if r.ok else (r.error or "error")
    except TimeoutError:
        return "timeout"
    except asyncio.CancelledError:
        raise
    except Exception as e:  # noqa: BLE001
        return transports.classify_exc(e)[0]
    finally:
        try:
            await asyncio.wait_for(t.close(), 2.0)
        except Exception:  # noqa: BLE001
            pass


async def try_protocol(protocol: str, family: str, timeout: float = 3.5) -> str:
    """"ok" when at least one reference server answered, "refused" when the network sent a refusal, else the
    most frequent reason."""
    refs = REFERENCES[protocol]
    out = await asyncio.gather(*(_try(protocol, ips[family == "ipv6"], port, host, timeout) for ips, port, host in refs))
    if "ok" in out:
        return "ok"
    return "refused" if "refused" in out else max(set(out), key=out.count)


async def online(family: str = "ipv4", timeout: float = 2.5) -> bool:
    """True when at least one of three well-known addresses accepts a connection on TCP port 443."""
    v6 = family == "ipv6"
    tasks = [asyncio.create_task(transports.tcp_connect_ms(ips[v6], 443, timeout)) for ips in (_CF, _GG, _Q9)]
    try:
        for done in asyncio.as_completed(tasks):
            if await done is not None:
                return True
        return False
    finally:
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


async def ipv6_works(timeout: float = 3.0) -> bool:
    """One real lookup over IPv6 to three servers, and a connection on port 443 beside it, for a network that
    blocks port 53. Without IPv6 the system refuses at once, so this costs nothing."""
    asked = asyncio.gather(*(_udp_ask(ips[1], "example.com", "AAAA", timeout=timeout) for ips in (_CF, _GG, _Q9)))
    answers, connected = await asyncio.gather(asked, online("ipv6", timeout))
    return connected or any(r is not None for r in answers)


async def examine(protocols: Iterable[str], family: str) -> Checks:
    """Check redirects and every chosen protocol, all at the same time (about 4 seconds at most)."""
    protocols = [p for p in REFERENCES if p in set(protocols)]
    fams = families(family)
    res = Checks()
    plain = any(p in protocols for p in ("udp", "tcp"))
    red = await asyncio.gather(*(redirect(f) for f in fams)) if plain else []
    pairs = [(p, f) for p in protocols for f in fams]
    got = dict(zip(pairs, await asyncio.gather(*(try_protocol(p, f) for p, f in pairs)), strict=True))
    for f, (scope, detail) in zip(fams, red, strict=False):
        res.redirected[f] = bool(scope)
        if scope and not res.redirect_scope:
            res.redirect_scope, res.redirect_detail = scope, detail
    if red and not res.redirect_scope:
        res.redirect_detail = red[0][1]
    if "ok" not in got.values():
        res.internet = any([await online(f) for f in fams])
    for p in protocols:
        bad = {f: got[p, f] for f in fams if got[p, f] != "ok"}
        for f in fams:
            res.results[f"{p}/{f}"] = got[p, f]
        if not res.internet or not bad:
            continue
        verb = "refuses" if "refused" in bad.values() else "does not let through"
        if len(bad) == len(fams):
            res.blocked[p] = f"This network {verb} {WHAT[p]}."
        else:
            f = next(iter(bad))
            res.blocked[f"{p}/{f}"] = f"This network {verb} {WHAT[p]} over {FAMILY_NAME[f]}."
    return res
