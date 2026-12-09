"""'Check what this server supports': one query over each of the six protocols to the server described in
the resolver editor, so the editor can tick what answers.

Plain DNS (UDP, TCP) needs an address. Encrypted DNS (DoT, DoH, DoH3, DoQ) needs the server's name for its
certificate. A name without an address is looked up first, through DNS over HTTPS by IP, as a test does.
Nothing about an address tells which protocols it serves (1.1.1.1 answers all six, many servers answer only
plain DNS), so this asks each one.
"""
from __future__ import annotations

import asyncio
import time
from typing import Any

from . import addresses, transports
from .config import Config

TIMEOUT_S = 4.0


def _sentence(t: str) -> str:
    """One detail as a sentence: a capital first letter and a final period."""
    t = (t or "").strip()
    return "" if not t else t[0].upper() + t[1:].rstrip(".") + "."


async def check(cfg: Config, text: str, family: str = "ipv4") -> dict[str, Any]:
    lines = [x for x in addresses.parse_text(text) if x.kind == "server" and not x.error]
    ips = list(dict.fromkeys(x.ip for x in lines if x.ip))
    hosts = list(dict.fromkeys(x.host for x in lines if x.host))
    path = next((x.path for x in lines if x.path), "/dns-query")
    ports = {p: x.port for x in lines for p in x.protocols if x.port}
    notes: list[str] = []
    if hosts and not ips:
        from .session import bootstrap_hosts

        found, bnotes = await bootstrap_hosts(cfg, hosts[:1], family)
        notes += bnotes
        ips = found.get(hosts[0], [])
        if not ips:
            notes.append(f"Could not look up {hosts[0]}, so no lookup could be sent to it.")
    host = hosts[0] if hosts else ""
    if family == "ipv6":
        ordered = [ip for ip in ips if ":" in ip] or ips
    else:
        ordered = [ip for ip in ips if ":" not in ip] or ips
    ip = ordered[0] if ordered else ""

    async def one(proto: str) -> dict[str, Any]:
        port = ports.get(proto) or addresses.DEFAULT_PORTS[proto]
        if not ip:
            return {"protocol": proto, "ok": False, "detail": "There is no IP address to send the lookup to."}
        if proto in ("dot", "doh", "doh3", "doq") and not host:
            return {"protocol": proto, "ok": False, "detail": "The server's hostname is needed to check its certificate.",
                    "skipped": True}
        t = transports.make(proto, ip, port, host, path, TIMEOUT_S, 1.0)
        start = time.perf_counter()
        try:
            r = await asyncio.wait_for(t.query("example.com"), TIMEOUT_S + 2)
            # A reply counts when the server resolved the name (NOERROR, or NXDOMAIN from one that filters or
            # has its own view). REFUSED or SERVFAIL means it answers this protocol but will not resolve for
            # this PC, so it cannot be tested.
            rcode = r.parsed.rcode if r.ok and r.parsed else ""
            ok = bool(r.ok) and rcode in ("NOERROR", "NXDOMAIN")
            detail = "" if ok else (f"The server answered {rcode}, so it does not resolve lookups for this PC." if rcode
                                    else " ".join(x for x in (_sentence(transports.describe_error(r.error)) if r.error else "",
                                                              _sentence(r.detail)) if x) or "No answer.")
            ms = r.elapsed_ms if ok else None
        except Exception as e:  # noqa: BLE001 - one protocol failing must not hide the others
            ok, detail, ms = False, _sentence(f"{type(e).__name__}: {e}"[:160]), None
        finally:
            try:
                await asyncio.wait_for(t.close(), 3)
            except Exception:  # noqa: BLE001
                pass
        return {"protocol": proto, "ok": ok, "ms": None if ms is None else round(ms, 1), "detail": detail,
                "ip": ip, "port": port, "elapsed": round((time.perf_counter() - start) * 1000)}

    results = await asyncio.gather(*(one(p) for p in addresses.DEFAULT_PORTS))
    return {"ip": ip, "host": host, "path": path, "results": list(results), "notes": notes}
