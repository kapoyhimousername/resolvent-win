"""What the router's own settings say, read from the output of the fixed commands in link.py."""

from __future__ import annotations

import ipaddress
import re
import shlex
from dataclasses import asdict, dataclass, field
from typing import Any
from urllib.parse import urlsplit

from . import schedule


class FactsError(Exception):
    """Something needed could not be read. The text goes to the user."""


@dataclass
class Upstream:
    name: str
    ip: str
    host: str
    path: str = "/dns-query"

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


@dataclass
class Facts:
    model: str = ""
    system: str = ""
    adguard: str = ""                       # version
    smartdns: str = ""
    smartdns_port: int = 0
    adguard_dns_port: int = 53
    adguard_web_port: int = 8080
    upstreams: list[Upstream] = field(default_factory=list)
    unread: list[str] = field(default_factory=list)          # upstreams and cron lines that could not be read
    events: list[schedule.Event] = field(default_factory=list)
    download: str = ""
    upload: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def sections(text: str) -> dict[str, str]:
    """The parts of one output, each after a line "@@name"."""
    out: dict[str, list[str]] = {}
    part: list[str] = []
    for line in text.splitlines():
        if line.startswith("@@"):
            part = out.setdefault(line[2:].strip(), [])
        else:
            part.append(line)
    return {k: "\n".join(v).strip() for k, v in out.items()}


def uci_show(text: str) -> dict[str, dict[str, str]]:
    """`uci show <file>` as section -> option -> value. A list value keeps its parts joined by a space."""
    out: dict[str, dict[str, str]] = {}
    for line in text.splitlines():
        key, eq, value = line.partition("=")
        parts = key.split(".")
        if not eq or len(parts) < 2:
            continue
        try:
            plain = " ".join(shlex.split(value))
        except ValueError:
            plain = value.strip("'")
        sec = out.setdefault(parts[1], {})
        sec["type" if len(parts) == 3 and parts[2] == "type" else ".type" if len(parts) == 2 else parts[2]] = plain
    return out


def _is_ip(text: str) -> bool:
    try:
        ipaddress.ip_address(text)
        return True
    except ValueError:
        return False


def upstream(opts: dict[str, str]) -> Upstream | None:
    """One `config server` of SmartDNS over HTTPS. The address stands in `ip` (with the name in host_name), or in
    addition_arg as -host-ip (with the name in `ip`). None when it is not DoH or something is missing."""
    raw = opts.get("ip", "")
    if not raw.startswith("https://"):
        return None
    u = urlsplit(raw)
    try:
        port = u.port
    except ValueError:
        return None
    where = u.hostname or ""
    extra = opts.get("addition_arg", "")
    pinned = re.search(r"-host-ip\s+(\S+)", extra)
    ip = where if _is_ip(where) else pinned.group(1) if pinned else ""
    host = opts.get("host_name", "") or opts.get("tls_host_verify", "") or ("" if _is_ip(where) else where)
    if not _is_ip(ip) or not host or port not in (None, 443):
        return None
    return Upstream(opts.get("name") or host, ip, host.lower(), u.path or "/dns-query")


def parse(text: str) -> Facts:
    s = sections(text)
    f = Facts(model=s.get("model", ""), system=s.get("system", ""),
              adguard=(re.search(r"v?(\d+\.\d+\.\d+)", s.get("adguard", "")) or ["", ""])[1],
              smartdns=(re.search(r"smartdns - (\S+)", s.get("smartdns", "")) or ["", ""])[1])
    uci = uci_show(s.get("smartdns_uci", ""))
    main = next((v for v in uci.values() if v.get(".type") == "smartdns"), {})
    if main.get("enabled", "1") == "0" or not main.get("port", "").isdigit():
        raise FactsError("SmartDNS is turned off on the router, or its port could not be read.")
    f.smartdns_port = int(main["port"])
    for name, opts in uci.items():
        if opts.get(".type") != "server" or opts.get("enabled", "1") == "0":
            continue
        up = upstream(opts)
        if up:
            f.upstreams.append(up)
        else:
            f.unread.append("server " + (opts.get("name") or name))
    if not f.upstreams:
        raise FactsError("No DoH server was found in the SmartDNS settings of the router.")
    f.events, bad = schedule.from_crontab(s.get("crontab", ""))
    f.unread += ["schedule " + x for x in bad]
    speed = s.get("sqm", "").splitlines() + ["", ""]
    f.download, f.upload = speed[0].strip(), speed[1].strip()
    if m := re.search(r"^\s*address:\s*\S*:(\d+)", s.get("adguard_yaml", ""), re.M):
        f.adguard_web_port = int(m[1])
    if m := re.search(r"^\s*port:\s*(\d+)", s.get("adguard_yaml", ""), re.M):
        f.adguard_dns_port = int(m[1])
    return f


@dataclass
class State:
    """The router at one moment (link.POLL)."""
    uptime_s: float
    outage: bool
    pids: dict[str, str]
    epoch: int
    download: str

    def restarted(self, before: State) -> list[str]:
        """Names of the services that run under another process number than before, or not at all."""
        names = {"agh": "AdGuard Home", "sdns": "SmartDNS", "dnsm": "dnsmasq"}
        return [names[k] for k in names if self.pids.get(k) != before.pids.get(k)]


def parse_state(text: str) -> State:
    s = sections(text)
    try:
        return State(float(s["uptime"]), s["outage"] == "yes",
                     {k: " ".join(sorted(s[k].split())) for k in ("agh", "sdns", "dnsm")}, int(s["epoch"]), s["download"])
    except (KeyError, ValueError):
        raise FactsError(f"The router gave an answer that Resolvent cannot read: {text[:80]!r}") from None
