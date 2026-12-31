"""What Linux knows about the current network, for winnet, wifi and safety. No root rights are needed.

Sources, in this order: NetworkManager (`nmcli`, on every Fedora Workstation), the kernel through `ip -j`,
`resolvectl`, and the files in /proc, /sys and /run. A tool that is missing only leaves its part empty.

snapshot()        the same Snapshot that winnet builds on Windows
wifi_info()       signal, band, channel and link rate
ping()            one ICMP echo through an unprivileged ICMP socket, or through `ping`
if_octets()       bytes received and sent on an adapter
watch()           calls back when links, addresses, routes or DNS servers change (a netlink socket)
"""

from __future__ import annotations

import json
import os
import re
import select
import shutil
import socket
import struct
import subprocess
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .winnet import Adapter, Snapshot

SYS_NET = Path("/sys/class/net")
RESOLV_FILES = (Path("/run/systemd/resolve/resolv.conf"), Path("/etc/resolv.conf"))
# One language for all tools, so their words can be read.
_ENV = {**os.environ, "LC_ALL": "C.UTF-8", "LANG": "C.UTF-8"}


def run(*cmd: str, timeout: float = 4.0) -> str:
    """The output of a tool, or an empty text when it is missing, fails or takes too long."""
    if not shutil.which(cmd[0]):
        return ""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=_ENV, stdin=subprocess.DEVNULL,
                           errors="replace")
    except (OSError, subprocess.SubprocessError):
        return ""
    return r.stdout if r.returncode == 0 else ""


def _json(*cmd: str) -> list[dict[str, Any]]:
    try:
        data = json.loads(run(*cmd) or "[]")
    except ValueError:
        return []
    return [x for x in data if isinstance(x, dict)] if isinstance(data, list) else []


def _read(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return ""


# ---------------------------------------------------------------- NetworkManager

def split_terse(line: str) -> list[str]:
    """One line of `nmcli -t`: fields are split at colons, and a colon inside a field is written as '\\:'."""
    out, cur, i = [], "", 0
    while i < len(line):
        c = line[i]
        if c == "\\" and i + 1 < len(line):
            cur += line[i + 1]
            i += 2
            continue
        if c == ":":
            out.append(cur)
            cur = ""
        else:
            cur += c
        i += 1
    return [*out, cur]


def nm_device(dev: str) -> dict[str, list[str]]:
    """What NetworkManager says about one device. A numbered field (IP4.DNS[1]) becomes a list."""
    out: dict[str, list[str]] = {}
    for line in run("nmcli", "-t", "-f", "GENERAL,IP4,IP6,DHCP4,DHCP6", "device", "show", dev).splitlines():
        key, _, value = line.partition(":")
        out.setdefault(re.sub(r"\[\d+\]$", "", key), []).append(value.replace("\\:", ":"))
    return out


def dhcp_dns(fields: dict[str, list[str]]) -> list[str]:
    """The DNS servers in the DHCP answer, whatever is set by hand."""
    found: list[str] = []
    for key, name in (("DHCP4.OPTION", "domain_name_servers"), ("DHCP6.OPTION", "dhcp6_name_servers")):
        for opt in fields.get(key, []):
            k, _, v = opt.partition("=")
            if k.strip() == name:
                found += re.split(r"[\s,]+", v.strip())
    return [x for x in dict.fromkeys(found) if x]


# ---------------------------------------------------------------- kernel

_NM_KINDS = {"wifi": "wifi", "802-11-wireless": "wifi", "ethernet": "ethernet", "802-3-ethernet": "ethernet",
             "gsm": "mobile", "cdma": "mobile", "wwan": "mobile", "wireguard": "tunnel", "tun": "tunnel",
             "vpn": "tunnel", "ip-tunnel": "tunnel", "ppp": "ppp", "bridge": "virtual", "dummy": "virtual",
             "veth": "virtual", "vlan": "ethernet", "bond": "ethernet", "team": "ethernet", "loopback": "loopback"}
_TUNNELS = ("tun", "tap", "wg", "tailscale", "zt", "nordlynx", "proton", "CloudflareWARP", "mullvad")


def kind_of(dev: str, nm_type: str = "") -> str:
    """ethernet, wifi, mobile, virtual, tunnel or ppp, as winnet names them."""
    if nm_type.lower() in _NM_KINDS:
        return _NM_KINDS[nm_type.lower()]
    base = SYS_NET / dev
    if (base / "wireless").exists() or (base / "phy80211").exists():
        return "wifi"
    if dev.startswith("wwan"):
        return "mobile"
    arp = _read(base / "type")
    if arp == "772":
        return "loopback"
    if arp == "512":
        return "ppp"
    if arp == "65534" or dev.startswith(_TUNNELS):
        return "tunnel"
    if arp == "1":
        return "ethernet" if (base / "device").exists() else "virtual"
    return "other"


def _route(target: str, family: str) -> dict[str, Any]:
    rows = _json("ip", "-j", family, "route", "get", target)
    return rows[0] if rows and rows[0].get("dev") else {}


def _route_from_proc() -> dict[str, Any]:
    """The default IPv4 route from /proc, for a system without `ip`."""
    for line in _read(Path("/proc/net/route")).splitlines()[1:]:
        f = line.split()
        if len(f) > 2 and f[1] == "00000000":
            return {"dev": f[0], "gateway": socket.inet_ntoa(struct.pack("<I", int(f[2], 16)))}
    return {}


def _route4() -> dict[str, Any]:
    from .winnet import PROBE_V4

    return _route(PROBE_V4, "-4") or ({} if shutil.which("ip") else _route_from_proc())


def neighbor_mac(ip: str, dev: str = "") -> str:
    """The hardware address behind an address on this network. The kernel learns it from the ping before."""
    if not ip:
        return ""
    for row in _json("ip", "-j", "neigh", "show", ip):
        if row.get("lladdr") and (not dev or row.get("dev") == dev):
            return str(row["lladdr"]).lower()
    for line in _read(Path("/proc/net/arp")).splitlines()[1:]:
        f = line.split()
        if len(f) >= 6 and f[0] == ip and f[3] != "00:00:00:00:00:00":
            return f[3].lower()
    return ""


def resolver_files() -> list[str]:
    """DNS servers from the files of systemd-resolved or /etc/resolv.conf. A stub on this PC is left out."""
    for p in RESOLV_FILES:
        ips = [ln.split()[1] for ln in _read(p).splitlines() if ln.startswith("nameserver") and len(ln.split()) > 1]
        ips = [ip for ip in ips if not ip.startswith("127.") and ip != "::1"]
        if ips:
            return list(dict.fromkeys(ips))
    return []


def resolved_link(dev: str) -> tuple[list[str], bool]:
    """(DNS servers, encrypted) of a link in systemd-resolved."""
    text = run("resolvectl", "status", dev, "--no-pager")
    ips: list[str] = []
    on = False
    for line in text.splitlines():
        key, colon, value = line.partition(": ")
        if key.strip() == "DNS Servers":
            on = True
            ips += value.split()
        elif on and line.startswith(" ") and not (colon and re.fullmatch(r"\s*[A-Z][\w /]+", key)):
            ips += line.split()         # a long list goes on in the next lines
        else:
            on = False
    ips = [re.split(r"[#%]", ip)[0] for ip in ips]
    return [ip for ip in dict.fromkeys(ips) if ip], "+DNSOverTLS" in text


def _adapters(nm_types: dict[str, str]) -> list[Adapter]:
    from .winnet import IF_KIND, Adapter, _is_global_v6

    out = []
    for row in _json("ip", "-j", "addr", "show"):
        dev = str(row.get("ifname", ""))
        if not dev or dev == "lo":
            continue
        kind = kind_of(dev, nm_types.get(dev, ""))
        speed = _read(SYS_NET / dev / "speed")
        info = [a for a in row.get("addr_info", []) if a.get("local")]
        out.append(Adapter(index=int(row.get("ifindex", 0)), guid=dev, name=dev, description=dev,
                           if_type=next((n for n, k in IF_KIND.items() if k == kind), 0), kind=kind,
                           up="UP" in (row.get("flags") or []) and row.get("operstate") in ("UP", "UNKNOWN"),
                           mac=str(row.get("address", "")).lower(),
                           ipv4=[a["local"] for a in info if a.get("family") == "inet"],
                           ipv6=[a["local"] for a in info if a.get("family") == "inet6" and _is_global_v6(a["local"])],
                           speed_mbps=int(speed) if speed.isdigit() else 0))
    return out


def snapshot() -> Snapshot:
    from .winnet import HOTSPOT_GATEWAYS, IF_TYPE_ETHERNET, PROBE_V6, Adapter, Snapshot, differs_from_dhcp

    nm_types = {f[0]: f[1] for f in map(split_terse, run("nmcli", "-t", "-f", "DEVICE,TYPE", "device").splitlines())
                if len(f) >= 2}
    r4, r6 = _route4(), _route(PROBE_V6, "-6")
    dev = str(r4.get("dev") or r6.get("dev") or "")
    adapters = _adapters(nm_types)
    if not dev:
        return Snapshot(False, None, adapters, False, False, note="No network adapter has a route to the internet.")
    best = next((a for a in adapters if a.name == dev), None)
    if best is None:            # `ip` is missing
        best = Adapter(0, dev, dev, dev, IF_TYPE_ETHERNET, kind_of(dev, nm_types.get(dev, "")), True,
                       _read(SYS_NET / dev / "address").lower())
        adapters.append(best)
    fields = nm_device(dev)
    in_use = [x for x in fields.get("IP4.DNS", []) + fields.get("IP6.DNS", []) if x]
    linked, encrypted = resolved_link(dev)
    best.dns = list(dict.fromkeys(in_use or linked or resolver_files()))
    best.dns_dhcp = dhcp_dns(fields)
    best.dhcp = bool(fields.get("DHCP4.OPTION"))
    best.dns_encrypted = list(best.dns) if encrypted else []
    best.dns_profile = (fields.get("GENERAL.CONNECTION") or [""])[0]
    best.dns_manual = differs_from_dhcp(best.dns, best.dns_dhcp)
    gw = str(r4.get("gateway") or "")
    best.gateways = [g for g in (gw, str(r6.get("gateway") or "")) if g]
    if gw and not neighbor_mac(gw, dev):
        ping(gw, 800)           # fills the kernel's table, as the ARP request does on Windows
    v6 = bool(r6) and any(a.ipv6 for a in adapters if a.name == r6.get("dev"))
    return Snapshot(True, best, adapters, ipv4=bool(r4), ipv6=v6, gateway=gw, gateway_mac=neighbor_mac(gw, dev),
                    dns=list(best.dns), hotspot=HOTSPOT_GATEWAYS.get(gw, ""),
                    network_dns=list(best.dns_dhcp) if best.dns_manual and best.dns_dhcp else list(best.dns))


def network_names() -> dict[str, str]:
    """Hardware address of the router -> name of the Wi-Fi network in use. A cable connection has only the
    name that NetworkManager made up ("Wired connection 1"), which says nothing, so it is left out."""
    r4 = _route4()
    dev, gw = str(r4.get("dev") or ""), str(r4.get("gateway") or "")
    if not dev or kind_of(dev) != "wifi":
        return {}
    mac, name = neighbor_mac(gw, dev), wifi_fields(dev).get("SSID", "")
    return {mac: name} if mac and name else {}


# ---------------------------------------------------------------- Wi-Fi

WIFI_FIELDS = ("IN-USE", "SSID", "BSSID", "CHAN", "FREQ", "RATE", "SIGNAL")


def wifi_fields(dev: str) -> dict[str, str]:
    """The connected access point from NetworkManager's list. No new scan is started, because a scan during
    a test would disturb it."""
    text = run("nmcli", "-t", "-f", ",".join(WIFI_FIELDS), "device", "wifi", "list", "ifname", dev, "--rescan", "no")
    for line in text.splitlines():
        f = split_terse(line)
        if len(f) == len(WIFI_FIELDS) and f[0].strip() == "*":
            return dict(zip(WIFI_FIELDS, f, strict=True))
    return {}


def _phy(rate: str) -> str:
    for word, name in (("EHT", "802.11be (Wi-Fi 7)"), ("HE-", "802.11ax (Wi-Fi 6/6E)"), ("VHT", "802.11ac (Wi-Fi 5)"),
                       ("MCS", "802.11n (Wi-Fi 4)")):
        if word in rate:
            return name
    return ""


def wifi_info() -> dict[str, Any]:
    """Fields for wifi.WifiInfo."""
    dev = str(_route4().get("dev") or "")
    if not dev or kind_of(dev) != "wifi":
        up = [p.name for p in sorted(SYS_NET.glob("*")) if kind_of(p.name) == "wifi" and _read(p / "operstate") == "up"]
        dev = up[0] if up else ""
    if not dev:
        return {"detail": "Wi-Fi is not connected."}
    f = wifi_fields(dev)
    link = run("iw", "dev", dev, "link")
    if not f and "Connected to" not in link:
        return {"detail": "Wi-Fi is not connected."}
    out: dict[str, Any] = {"present": True, "interface": dev, "ssid": f.get("SSID", ""), "bssid": f.get("BSSID", "").lower()}
    if not out["ssid"] and (m := re.search(r"^\s*SSID: (.+)$", link, re.M)):
        out["ssid"] = m.group(1)
    if f.get("SIGNAL", "").isdigit():
        out["signal_quality"] = int(f["SIGNAL"])
    if f.get("CHAN", "").isdigit():
        out["channel"] = int(f["CHAN"])
    mhz = re.search(r"(\d+)", f.get("FREQ", "")) or re.search(r"freq: (\d+)", link)
    if mhz:
        from .wifi import band_from_mhz

        out["band"] = band_from_mhz(float(mhz.group(1)))
    if m := re.search(r"signal: (-?\d+)", link):
        out["rssi_dbm"] = int(m.group(1))
    else:
        for line in _read(Path("/proc/net/wireless")).splitlines():
            if line.strip().startswith(dev + ":") and len(line.split()) > 3:
                out["rssi_dbm"] = int(float(line.split()[3]))
    for key, word in (("rx_mbps", "rx"), ("tx_mbps", "tx")):
        if m := re.search(rf"{word} bitrate: ([\d.]+) MBit/s(.*)", link):
            out[key] = float(m.group(1))
            out["phy"] = _phy(m.group(2)) or out.get("phy", "")
    if "tx_mbps" not in out and (m := re.match(r"(\d+)", f.get("RATE", ""))):
        out["tx_mbps"] = float(m.group(1))
    return out


# ---------------------------------------------------------------- ping and counters

def _checksum(data: bytes) -> int:
    if len(data) % 2:
        data += b"\0"
    s = sum(struct.unpack(f"!{len(data) // 2}H", data))
    s = (s >> 16) + (s & 0xFFFF)
    return ~(s + (s >> 16)) & 0xFFFF


def ping(ip: str, timeout_ms: int = 1000) -> float | None:
    """Milliseconds for one ICMP echo, or None. Fedora lets every user open an ICMP socket of this kind
    (net.ipv4.ping_group_range). Elsewhere the `ping` program does it."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_ICMP)
    except OSError:
        text = run("ping", "-n", "-c", "1", "-W", str(max(1, round(timeout_ms / 1000))), ip, timeout=timeout_ms / 1000 + 1)
        m = re.search(r"time[=<]([\d.]+)", text)
        return float(m.group(1)) if m else None
    with s:
        seq = int(time.monotonic() * 1000) & 0xFFFF
        body = b"resolvent-ping00"
        head = struct.pack("!BBHHH", 8, 0, 0, 0, seq)
        packet = struct.pack("!BBHHH", 8, 0, _checksum(head + body), 0, seq) + body
        t0 = time.perf_counter()
        end = t0 + timeout_ms / 1000
        try:
            s.sendto(packet, (ip, 0))
            while (left := end - time.perf_counter()) > 0:
                s.settimeout(left)
                data, _ = s.recvfrom(256)
                if len(data) >= 8 and data[0] == 0 and struct.unpack("!H", data[6:8])[0] == seq:
                    return (time.perf_counter() - t0) * 1000.0
        except OSError:
            return None
    return None


def if_octets(index: int) -> tuple[int, int] | None:
    try:
        base = SYS_NET / socket.if_indextoname(index) / "statistics"
        return int(_read(base / "rx_bytes")) % 2**32, int(_read(base / "tx_bytes")) % 2**32
    except (OSError, ValueError, OverflowError):
        return None


# ---------------------------------------------------------------- change notices

# rtnetlink groups: link 0x1, IPv4 address 0x10, IPv4 route 0x40, IPv6 address 0x100, IPv6 route 0x400
_GROUPS = 0x1 | 0x10 | 0x40 | 0x100 | 0x400


def _dns_state() -> tuple:
    out = []
    for p in RESOLV_FILES:
        try:
            st = p.stat()
            out.append((st.st_mtime_ns, st.st_ino, st.st_size))
        except OSError:
            out.append((0, 0, 0))
    return tuple(out)


def watch(on_change: Callable[[], None], stop: threading.Event) -> bool:
    """Start a thread that calls on_change() after every change of a link, address or route, and after a
    change of the files that hold the DNS servers. Returns False when the kernel gives no such socket."""
    try:
        s = socket.socket(socket.AF_NETLINK, socket.SOCK_RAW, 0)     # type: ignore[attr-defined]
    except (OSError, AttributeError):
        return False
    try:
        s.bind((0, _GROUPS))
    except OSError:
        s.close()
        return False

    first = _dns_state()        # before the thread starts, so that a change at that moment is noticed

    def loop() -> None:
        dns = first
        with s:
            while not stop.is_set():
                ready, _, _ = select.select([s], [], [], 1.0)
                changed = bool(ready)
                if ready:
                    try:
                        s.recv(65535)
                    except OSError:
                        pass        # ENOBUFS: so many changes that some were dropped. It is a change anyway
                now = _dns_state()
                if now != dns:
                    dns, changed = now, True
                if changed and not stop.is_set():
                    on_change()

    threading.Thread(target=loop, name="network changes", daemon=True).start()
    return True


# ---------------------------------------------------------------- this PC, for the safety checks

def proxy() -> str:
    """The proxy of the GNOME settings, or one from the environment."""
    mode = run("gsettings", "get", "org.gnome.system.proxy", "mode").strip().strip("'")
    if mode == "manual":
        for kind in ("https", "http", "socks"):
            host = run("gsettings", "get", f"org.gnome.system.proxy.{kind}", "host").strip().strip("'")
            if host:
                return f"proxy {host}:{run('gsettings', 'get', f'org.gnome.system.proxy.{kind}', 'port').strip()}"
    if mode == "auto":
        return "automatic proxy script"
    for name in ("https_proxy", "HTTPS_PROXY", "all_proxy", "ALL_PROXY"):
        if os.environ.get(name):
            return f"proxy from {name}"
    return ""


def port53_listeners() -> list[str]:
    """Addresses of this PC on which something answers DNS for its own programs. The stub of systemd-resolved
    (127.0.0.53 and .54) belongs to the system, and a DNS server on a bridge (libvirt, containers) serves
    only the virtual machines behind it, so neither counts."""
    found = set()
    for name, width in (("udp", 8), ("tcp", 8), ("udp6", 32), ("tcp6", 32)):
        for line in _read(Path("/proc/net") / name).splitlines()[1:]:
            f = line.split()
            if len(f) < 4:
                continue
            addr, _, port = f[1].partition(":")
            if port != "0035" or len(addr) != width or (name.startswith("tcp") and f[3] != "0A"):
                continue
            raw = bytes.fromhex(addr)
            swapped = b"".join(raw[i:i + 4][::-1] for i in range(0, len(raw), 4))
            found.add(socket.inet_ntop(socket.AF_INET if width == 8 else socket.AF_INET6, swapped))
    return sorted(ip for ip in found if ip in ("0.0.0.0", "::", "::1", "127.0.0.1"))
