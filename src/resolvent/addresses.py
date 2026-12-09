"""Server addresses as people write them, one per line, turned into what Resolvent tests.

Accepted (the same forms AdGuard Home and most DNS tools use):

    94.140.14.140                      plain DNS over UDP and TCP, port 53
    2a10:50c0::1:ff                    the same for IPv6
    94.140.14.140:5353                 plain DNS on another port
    [2a10:50c0::1:ff]:5353             an IPv6 address with a port goes in brackets
    udp://94.140.14.140                plain DNS over UDP only (an address or a name, with an optional port)
    tcp://94.140.14.140                plain DNS over TCP only
    tls://dns.adguard-dns.com          DNS over TLS (DoT), port 853. Encrypted DNS needs the server's name.
    https://dns.adguard-dns.com/dns-query   DNS over HTTPS (DoH) over HTTP/2, port 443. Any path works.
    h3://dns.adguard-dns.com/dns-query      DNS over HTTPS over HTTP/3 only (DoH3), port 443
    quic://dns.adguard-dns.com         DNS over QUIC (DoQ), port 853
    sdns://...                         a DNS stamp for plain DNS, DoH, DoT, or DoQ
    # a comment                        ignored, like blank lines

A name instead of an address (tls://dns.example) is looked up through DNS over HTTPS by IP when a test
starts, as Resolvent does for its own lists, unless the second box (parse_pins) gives it fixed addresses. Not accepted, with the reason: DNSCrypt and relay stamps
(Resolvent does not test DNSCrypt), [/domain/]server rules (they route some names to a server, they are not
a server), and anything that is not a valid address, name, port, or path.

parse_line() explains each line in words for the editor and gives an error when the line cannot be tested.
"""
from __future__ import annotations

import base64
import ipaddress
import re
from dataclasses import asdict, dataclass, field
from typing import Any
from urllib.parse import urlsplit

NAMES = {"udp": "unencrypted DNS over UDP", "tcp": "unencrypted DNS over TCP", "dot": "DNS over TLS (DoT)",
         "doh": "DNS over HTTPS (DoH, HTTP/2)", "doh3": "DNS over HTTPS on HTTP/3 (DoH3)", "doq": "DNS over QUIC (DoQ)"}
DEFAULT_PORTS = {"udp": 53, "tcp": 53, "dot": 853, "doh": 443, "doh3": 443, "doq": 853}
SCHEMES = {"udp": ["udp"], "tcp": ["tcp"], "tls": ["dot"], "https": ["doh"], "h3": ["doh3"], "quic": ["doq"]}
_LABEL = re.compile(r"^(?!-)[a-z0-9_-]{1,63}(?<!-)$")


@dataclass
class Line:
    text: str
    kind: str = "server"            # server | comment | blank
    protocols: list[str] = field(default_factory=list)
    ip: str = ""
    host: str = ""                  # a name to look up, or the TLS name of an encrypted server
    port: int = 0                   # 0: the protocol's usual port
    path: str = ""
    explain: str = ""
    error: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def is_hostname(name: str) -> bool:
    """A server name: dotted labels, and the last one (the top-level domain) is not all digits, so a mistyped
    address such as 999.1.1.1 is not taken for a name."""
    n = name.strip().rstrip(".").lower()
    labels = n.split(".")
    return (bool(n) and len(n) <= 253 and len(labels) > 1 and all(_LABEL.match(x) for x in labels)
            and not labels[-1].isdigit())


def _ip(text: str) -> str:
    try:
        return str(ipaddress.ip_address(text))
    except ValueError:
        return ""


def _host_port(text: str) -> tuple[str, str, int | None, str]:
    """'1.1.1.1:53', '[::1]:53', 'dns.example:853', '::1' -> (ip, host, port, error)."""
    port: int | None = None
    t = text.strip()
    if t.startswith("["):
        end = t.find("]")
        if end < 0:
            return "", "", None, "Add the closing bracket, as in [2a10:50c0::1:ff]:53."
        addr, rest = t[1:end], t[end + 1:]
        if rest:
            if not rest.startswith(":") or not rest[1:].isdigit():
                return "", "", None, "Only a port can follow the closing bracket, as in [2a10:50c0::1:ff]:53."
            port = int(rest[1:])
        if not _ip(addr) or ":" not in addr:
            return "", "", None, f"{addr} is not an IPv6 address."
        return _ip(addr), "", port, ""
    if _ip(t):
        return _ip(t), "", None, ""                       # a bare IPv6 address has colons but no port
    if t.count(":") == 1:
        t, p = t.split(":")
        if not p.isdigit():
            return "", "", None, f"Enter a port number after the colon, not '{p}'."
        port = int(p)
    if _ip(t):
        return _ip(t), "", port, ""
    if is_hostname(t):
        return "", t.rstrip(".").lower(), port, ""
    return "", "", None, f"Enter an IP address or hostname. '{t}' is neither an IP address nor a valid hostname."


def _check_port(port: int | None) -> str:
    if port is not None and not 1 <= port <= 65535:
        return f"Enter a port from 1 to 65535. {port} is outside that range."
    return ""


def _stamp(text: str) -> Line:
    line = Line(text)
    body = text[len("sdns://"):]
    try:
        raw = base64.b64decode(body + "=" * (-len(body) % 4), altchars=b"-_", validate=True)
    except (ValueError, TypeError):
        line.error = "This DNS stamp is not valid base64."
        return line
    if not raw:
        line.error = "This DNS stamp is empty."
        return line
    kind = raw[0]
    if kind == 0x01:
        line.error = "This is a DNSCrypt stamp. Resolvent cannot test DNSCrypt."
        return line
    if kind in (0x05, 0x81, 0x85):
        line.error = "This stamp is for a relay or an Oblivious DoH server. Resolvent tests only servers that answer directly."
        return line
    if kind not in (0x00, 0x02, 0x03, 0x04):
        line.error = "Resolvent does not recognize this type of DNS stamp."
        return line
    pos = 9                                                # the type byte and 8 bytes of properties

    def lp() -> str:
        nonlocal pos
        if pos >= len(raw):
            raise ValueError("the stamp ends too early")
        n = raw[pos]
        val = raw[pos + 1:pos + 1 + n]
        if len(val) != n:
            raise ValueError("the stamp ends too early")
        pos += 1 + n
        return val.decode("utf-8")

    def vlp() -> None:                                     # certificate hashes: skipped
        nonlocal pos
        while pos < len(raw):
            n = raw[pos]
            pos += 1 + (n & 0x7F)
            if not n & 0x80:
                return

    try:
        addr = lp()
        if kind == 0x00:
            ip, host, port, err = _host_port(addr)
            if err or not ip:
                line.error = err or "An unencrypted DNS stamp needs an IP address."
                return line
            line.protocols, line.ip, line.port = ["udp", "tcp"], ip, port or 0
        else:
            vlp()
            hostport = lp()
            path = lp() if kind == 0x02 else ""
            ip = ""
            if addr:
                ip, _, aport, err = _host_port(addr)
                if err:
                    line.error = err
                    return line
            _, host, port, err = _host_port(hostport) if hostport else ("", "", None, "")
            if err or not host:
                line.error = err or "This stamp has no hostname, which encrypted DNS needs."
                return line
            # The stamp format's default port for DoH, DoT and DoQ is 443.
            line.protocols = [{0x02: "doh", 0x03: "dot", 0x04: "doq"}[kind]]
            line.ip, line.host, line.port, line.path = ip, host, port or 443, path or ""
    except (ValueError, UnicodeDecodeError) as e:
        line.error = f"This DNS stamp cannot be read: {e}."
        return line
    if line.protocols == ["doh"] and not line.path.startswith("/"):
        line.error = "This DoH stamp has no path."
    return line


def parse_line(text: str) -> Line:
    t = text.strip()
    if not t:
        return Line(text, kind="blank")
    if t.startswith("#"):
        return Line(text, kind="comment", explain="A note. It is ignored.")
    if t.startswith("[/"):
        return Line(text, error="A [/domain/] rule sends some domains to a server, so it is a routing rule rather than "
                                "a server to test. Write the server's address alone.")
    if " " in t or "\t" in t:
        return Line(text, error="Write one server per line.")
    if t.lower().startswith("sdns://"):
        line = _stamp(t)
    else:
        line = Line(text)
        if "://" in t:
            scheme, rest = t.split("://", 1)
            scheme = scheme.lower()
            if scheme not in SCHEMES:
                line.error = (f"Resolvent cannot test {scheme}://. Use udp://, tcp://, tls://, https://, h3://, quic:// "
                              "or sdns://.")
                return line
            line.protocols = list(SCHEMES[scheme])
            if scheme in ("https", "h3"):
                u = urlsplit("https://" + rest)
                if u.query or u.fragment:
                    line.error = "Remove the part after ? or #. Resolvent adds the query itself."
                    return line
                hostport = u.netloc
                line.path = u.path or ""
                if not line.path:
                    line.error = "Add the path, as in https://dns.example/dns-query. DNS over HTTPS needs it."
                    return line
            else:
                hostport = rest
                if "/" in hostport:
                    line.error = f"Remove the path. {scheme}:// takes an address or hostname and an optional port."
                    return line
            ip, host, port, err = _host_port(hostport)
            if err:
                line.error = err
                return line
            line.ip, line.host, line.port = ip, host, port or 0
            if line.protocols[0] in ("dot", "doh", "doh3", "doq") and ip and not host:
                line.error = (f"Write the server's hostname instead of {ip}, as in {scheme}://one.one.one.one for "
                              "Cloudflare. Encrypted DNS checks the server's certificate against its hostname. Resolvent "
                              "looks the hostname up when a test starts.")
                return line
        else:
            ip, host, port, err = _host_port(t)
            if err:
                line.error = err
                return line
            if host and not ip:
                line.error = (f"Add the protocol, as in tls://{host}. A hostname alone could mean any protocol. For "
                              f"unencrypted DNS by hostname, write udp://{host} or tcp://{host}.")
                return line
            line.protocols, line.ip, line.port = ["udp", "tcp"], ip, port or 0
    if line.error:
        return line
    err = _check_port(line.port or None)
    if err:
        line.error = err
        return line
    line.explain = explain(line)
    return line


def explain(line: Line) -> str:
    where = line.ip or line.host
    port = line.port or DEFAULT_PORTS[line.protocols[0]]
    usual = port == DEFAULT_PORTS[line.protocols[0]]
    what = "unencrypted DNS over UDP and TCP" if line.protocols == ["udp", "tcp"] else " and ".join(NAMES[p] for p in line.protocols)
    text = f"{what[0].upper()}{what[1:]} to {where}"
    if line.path:
        text += f", path {line.path}"
    text += f", port {port}" + (" (standard)" if usual else "")
    if line.host and not line.ip:
        text += f". Resolvent looks up {line.host} over DNS over HTTPS when a test starts"
    return text + "."


def parse_text(text: str) -> list[Line]:
    return [parse_line(x) for x in text.splitlines()]


def parse_pins(text: str, hosts: list[str] | None = None) -> list[dict[str, Any]]:
    """The optional second box: fixed addresses for an encrypted server's name, one name per line followed by
    its addresses, as in `dns.quad9.net 9.9.9.9 149.112.112.112`. With them a test connects to these
    addresses instead of looking the name up first (the built-in resolvers work this way)."""
    out = []
    used = {h.lower() for h in hosts or []}
    for raw in text.splitlines():
        t = raw.strip()
        row: dict[str, Any] = {"text": raw, "host": "", "ips": [], "error": "", "note": ""}
        if not t or t.startswith("#"):
            out.append(row)
            continue
        parts = t.replace(",", " ").split()
        host, rest = parts[0].rstrip(".").lower(), parts[1:]
        if _ip(host):
            row["error"] = "Start with the server's hostname, then its addresses, as in dns.quad9.net 9.9.9.9."
        elif not is_hostname(host):
            row["error"] = f"{parts[0]} is not a valid server name."
        elif not rest:
            row["error"] = "Add at least 1 address after the hostname."
        else:
            bad = [x for x in rest if not _ip(x)]
            if bad:
                row["error"] = f"{bad[0]} is not an IP address."
            else:
                row["host"], row["ips"] = host, list(dict.fromkeys(_ip(x) for x in rest))
                if hosts is not None and host not in used:
                    row["note"] = "No encrypted server in the list above uses this hostname, so these addresses are not used."
        out.append(row)
    seen: set[str] = set()
    for row in out:
        if row["host"] and row["host"] in seen:
            row["error"] = "This hostname already has a line. Put all its addresses on one line."
        seen.add(row["host"])
    return out


def to_endpoints(lines: list[Line], pins: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """The endpoints for resolvers.toml: one per protocol, with every address of that protocol, port, name,
    and path together. Lines that differ in port, name, or path become endpoints of their own. An encrypted
    server whose name has fixed addresses (pins) gets them."""
    pinned = {p["host"]: p["ips"] for p in pins or [] if p.get("host") and not p.get("error")}
    out: list[dict[str, Any]] = []
    for line in lines:
        if line.kind != "server" or line.error:
            continue
        for proto in line.protocols:
            key = {"protocol": proto, "host": line.host, "port": line.port,
                   "path": line.path if proto in ("doh", "doh3") else ""}
            ep = next((e for e in out if all(e.get(k, "" if k != "port" else 0) == v for k, v in key.items())), None)
            if ep is None:
                ep = {"protocol": proto, "ips": []}
                if line.host:
                    ep["host"] = line.host
                if line.port:
                    ep["port"] = line.port
                if proto in ("doh", "doh3"):
                    ep["path"] = line.path
                out.append(ep)
            if line.ip and line.ip not in ep["ips"]:
                ep["ips"].append(line.ip)
            if not line.ip and proto not in ("udp", "tcp") and line.host in pinned:
                ep["ips"] += [ip for ip in pinned[line.host] if ip not in ep["ips"]]
    return out


def pins_from_endpoints(endpoints: list[dict[str, Any]]) -> str:
    """The fixed addresses of encrypted servers' names, for the second box."""
    pins: dict[str, list[str]] = {}
    for e in endpoints:
        if e.get("protocol") not in ("udp", "tcp") and e.get("host") and e.get("ips"):
            row = pins.setdefault(e["host"], [])
            row += [ip for ip in e["ips"] if ip not in row]
    return "\n".join(f"{h} {' '.join(ips)}" for h, ips in pins.items())


def from_endpoints(endpoints: list[dict[str, Any]]) -> str:
    """Back to lines, so a saved resolver opens in the editor as you would have typed it."""
    lines: list[str] = []
    scheme = {"dot": "tls", "doh": "https", "doh3": "h3", "doq": "quic"}
    plain: dict[tuple[str, int], set[str]] = {}
    for e in endpoints:
        proto, port, host = e.get("protocol", ""), int(e.get("port", 0) or 0), e.get("host", "")
        ips = e.get("ips", []) or [""]
        for ip in ips:
            if proto in ("udp", "tcp"):
                key = (ip or host, port)
                plain.setdefault(key, set()).add(proto)
                continue
            target = host or ip
            hp = (f"[{target}]" if ":" in target else target) + (f":{port}" if port else "")
            if proto in ("doh", "doh3"):
                lines.append(f"{scheme[proto]}://{hp}{e.get('path', '/dns-query')}")
            else:
                lines.append(f"{scheme[proto]}://{hp}")
    first: list[str] = []
    for (target, port), protos in plain.items():
        ip = _ip(target)
        hp = (f"[{target}]" if ":" in target else target) + (f":{port}" if port else "")
        if protos == {"udp", "tcp"} and ip:
            first.append(hp if port else target)
        else:
            first += [f"{p}://{hp}" for p in sorted(protos, reverse=True)]
    return "\n".join(dict.fromkeys(first + lines))
