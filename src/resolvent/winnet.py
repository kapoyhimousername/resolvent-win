"""What Windows knows about the current network, read through the IP Helper API (iphlpapi.dll) and the
registry. No PowerShell, no admin rights.

snapshot()        the adapter that carries traffic to the internet, its DNS servers (and whether they
                  came from DHCP or were typed in), its gateway and the gateway's MAC address, IPv4 and
                  IPv6 reachability, and every other adapter that is up (VPN detection uses these)
ChangeWatcher     calls back when Windows reports a change to network interfaces, routes, or the DNS
                  settings (NotifyIpInterfaceChange, NotifyRouteChange2, and a registry change notice).
                  Nothing is polled.
ping(ip)          one ICMP echo to an IPv4 address, in milliseconds (IcmpSendEcho, no admin needed)
network_names()   the names Windows gave networks it has seen, keyed by gateway MAC (no location
                  permission needed, unlike the Wi-Fi API)

On Linux (tests and development) the same functions read /etc/resolv.conf and /proc/net/route, and
ping() returns None.
"""

from __future__ import annotations

import ctypes
import ipaddress
import socket
import struct
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

IS_WINDOWS = sys.platform == "win32"

# IfType values (ipifcons.h)
IF_TYPE_ETHERNET = 6
IF_TYPE_PPP = 23
IF_TYPE_LOOPBACK = 24
IF_TYPE_PROPVIRTUAL = 53
IF_TYPE_IEEE80211 = 71
IF_TYPE_TUNNEL = 131
IF_TYPE_WWANPP = 243
IF_TYPE_WWANPP2 = 244

IF_KIND = {IF_TYPE_ETHERNET: "ethernet", IF_TYPE_IEEE80211: "wifi", IF_TYPE_WWANPP: "mobile",
           IF_TYPE_WWANPP2: "mobile", IF_TYPE_PPP: "ppp", IF_TYPE_PROPVIRTUAL: "virtual", IF_TYPE_TUNNEL: "tunnel",
           IF_TYPE_LOOPBACK: "loopback"}

# Gateways that phones use for their hotspots. A match means the PC is probably on mobile data.
HOTSPOT_GATEWAYS = {"172.20.10.1": "iPhone hotspot", "192.168.43.1": "Android hotspot"}

PROBE_V4 = "1.1.1.1"
PROBE_V6 = "2606:4700:4700::1111"


@dataclass
class Adapter:
    index: int
    guid: str
    name: str                     # what Windows shows, for example "Wi-Fi" or "Ethernet 2"
    description: str              # the driver's name, for example "Intel(R) Wi-Fi 6E AX211 160MHz"
    if_type: int
    kind: str                     # ethernet, wifi, mobile, virtual, tunnel, ppp, other
    up: bool
    mac: str
    ipv4: list[str] = field(default_factory=list)
    ipv6: list[str] = field(default_factory=list)       # global addresses only
    dns: list[str] = field(default_factory=list)
    gateways: list[str] = field(default_factory=list)
    dhcp: bool = False
    dns_manual: bool = False     # DNS servers typed into Windows settings, not handed out by DHCP
    dns_dhcp: list[str] = field(default_factory=list)       # what the network's DHCP server hands out
    dns_encrypted: list[str] = field(default_factory=list)  # servers Windows itself reaches over DoH
    dns_profile: str = ""        # the Windows 11 network profile whose DNS settings apply now
    metric: int = 0
    speed_mbps: int = 0


@dataclass
class Snapshot:
    ok: bool
    adapter: Adapter | None
    adapters: list[Adapter]
    ipv4: bool                    # this PC has a route to the IPv4 internet
    ipv6: bool                    # this PC has a global IPv6 address and a route to the IPv6 internet
    gateway: str = ""
    gateway_mac: str = ""
    dns: list[str] = field(default_factory=list)            # what Windows uses now
    network_dns: list[str] = field(default_factory=list)    # what this network hands out (DHCP), tested as its DNS
    hotspot: str = ""             # "iPhone hotspot" and so on, when the gateway looks like one
    note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def key(self) -> tuple:
        """Changes when the network changes in a way that matters for a test."""
        a = self.adapter
        return (a.guid if a else "", self.gateway, self.gateway_mac, tuple(self.dns), tuple(self.network_dns),
                self.ipv4, self.ipv6)


def _is_global_v6(ip: str) -> bool:
    try:
        a = ipaddress.ip_address(ip.split("%")[0])
    except ValueError:
        return False
    return a.version == 6 and a.is_global


# ======================================================================== Windows

if IS_WINDOWS:
    from ctypes import wintypes

    class SOCKET_ADDRESS(ctypes.Structure):
        _fields_ = [("lpSockaddr", ctypes.c_void_p), ("iSockaddrLength", ctypes.c_int)]

    class _ADDR(ctypes.Structure):
        pass

    # Unicast, DNS server and gateway entries share this start: Length, Flags, Next, Address.
    _ADDR._fields_ = [("Length", wintypes.ULONG), ("Flags", wintypes.DWORD),
                      ("Next", ctypes.POINTER(_ADDR)), ("Address", SOCKET_ADDRESS)]

    class GUID(ctypes.Structure):
        _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD), ("Data3", wintypes.WORD),
                    ("Data4", ctypes.c_ubyte * 8)]

    class IP_ADAPTER_ADDRESSES(ctypes.Structure):
        pass

    IP_ADAPTER_ADDRESSES._fields_ = [
        ("Length", wintypes.ULONG), ("IfIndex", wintypes.DWORD),
        ("Next", ctypes.POINTER(IP_ADAPTER_ADDRESSES)),
        ("AdapterName", ctypes.c_char_p),
        ("FirstUnicastAddress", ctypes.POINTER(_ADDR)),
        ("FirstAnycastAddress", ctypes.c_void_p),
        ("FirstMulticastAddress", ctypes.c_void_p),
        ("FirstDnsServerAddress", ctypes.POINTER(_ADDR)),
        ("DnsSuffix", ctypes.c_wchar_p),
        ("Description", ctypes.c_wchar_p),
        ("FriendlyName", ctypes.c_wchar_p),
        ("PhysicalAddress", ctypes.c_ubyte * 8),
        ("PhysicalAddressLength", wintypes.ULONG),
        ("Flags", wintypes.ULONG),
        ("Mtu", wintypes.ULONG),
        ("IfType", wintypes.ULONG),
        ("OperStatus", ctypes.c_int),
        ("Ipv6IfIndex", wintypes.DWORD),
        ("ZoneIndices", wintypes.ULONG * 16),
        ("FirstPrefix", ctypes.c_void_p),
        ("TransmitLinkSpeed", ctypes.c_uint64),
        ("ReceiveLinkSpeed", ctypes.c_uint64),
        ("FirstWinsServerAddress", ctypes.c_void_p),
        ("FirstGatewayAddress", ctypes.POINTER(_ADDR)),
        ("Ipv4Metric", wintypes.ULONG),
        ("Ipv6Metric", wintypes.ULONG),
        ("Luid", ctypes.c_uint64),
        ("Dhcpv4Server", SOCKET_ADDRESS),
        ("CompartmentId", wintypes.UINT),
        ("NetworkGuid", GUID),
        ("ConnectionType", ctypes.c_int),
        ("TunnelType", ctypes.c_int),
        ("Dhcpv6Server", SOCKET_ADDRESS),
        ("Dhcpv6ClientDuid", ctypes.c_ubyte * 130),
        ("Dhcpv6ClientDuidLength", wintypes.ULONG),
        ("Dhcpv6Iaid", wintypes.ULONG),
        ("FirstDnsSuffix", ctypes.c_void_p),
    ]

    GAA_FLAG_SKIP_ANYCAST = 0x2
    GAA_FLAG_SKIP_MULTICAST = 0x4
    GAA_FLAG_INCLUDE_GATEWAYS = 0x80
    IP_ADAPTER_DHCP_ENABLED = 0x4
    ERROR_BUFFER_OVERFLOW = 111
    AF_INET6_WIN = 23

    _iphlp = ctypes.WinDLL("iphlpapi.dll")
    _GetAdaptersAddresses = _iphlp.GetAdaptersAddresses
    _GetAdaptersAddresses.argtypes = [wintypes.ULONG, wintypes.ULONG, ctypes.c_void_p, ctypes.c_void_p,
                                      ctypes.POINTER(wintypes.ULONG)]
    _GetAdaptersAddresses.restype = wintypes.ULONG
    _GetBestInterfaceEx = _iphlp.GetBestInterfaceEx
    _GetBestInterfaceEx.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD)]
    _GetBestInterfaceEx.restype = wintypes.DWORD
    _SendARP = _iphlp.SendARP
    _SendARP.argtypes = [wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, ctypes.POINTER(wintypes.ULONG)]
    _SendARP.restype = wintypes.DWORD
    _IcmpCreateFile = _iphlp.IcmpCreateFile
    _IcmpCreateFile.restype = wintypes.HANDLE
    _IcmpCloseHandle = _iphlp.IcmpCloseHandle
    _IcmpCloseHandle.argtypes = [wintypes.HANDLE]
    _IcmpSendEcho = _iphlp.IcmpSendEcho
    _IcmpSendEcho.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p, wintypes.WORD, ctypes.c_void_p,
                              ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD]
    _IcmpSendEcho.restype = wintypes.DWORD

    class MIB_IFROW(ctypes.Structure):
        _fields_ = [("wszName", ctypes.c_wchar * 256), ("dwIndex", wintypes.DWORD), ("dwType", wintypes.DWORD),
                    ("dwMtu", wintypes.DWORD), ("dwSpeed", wintypes.DWORD), ("dwPhysAddrLen", wintypes.DWORD),
                    ("bPhysAddr", ctypes.c_ubyte * 8), ("dwAdminStatus", wintypes.DWORD),
                    ("dwOperStatus", wintypes.DWORD), ("dwLastChange", wintypes.DWORD),
                    ("dwInOctets", wintypes.DWORD), ("dwInUcastPkts", wintypes.DWORD),
                    ("dwInNUcastPkts", wintypes.DWORD), ("dwInDiscards", wintypes.DWORD),
                    ("dwInErrors", wintypes.DWORD), ("dwInUnknownProtos", wintypes.DWORD),
                    ("dwOutOctets", wintypes.DWORD), ("dwOutUcastPkts", wintypes.DWORD),
                    ("dwOutNUcastPkts", wintypes.DWORD), ("dwOutDiscards", wintypes.DWORD),
                    ("dwOutErrors", wintypes.DWORD), ("dwOutQLen", wintypes.DWORD),
                    ("dwDescrLen", wintypes.DWORD), ("bDescr", ctypes.c_ubyte * 256)]

    _GetIfEntry = _iphlp.GetIfEntry
    _GetIfEntry.argtypes = [ctypes.POINTER(MIB_IFROW)]
    _GetIfEntry.restype = wintypes.DWORD

    class ICMP_ECHO_REPLY(ctypes.Structure):
        _fields_ = [("Address", wintypes.DWORD), ("Status", wintypes.ULONG), ("RoundTripTime", wintypes.ULONG),
                    ("DataSize", wintypes.WORD), ("Reserved", wintypes.WORD), ("Data", ctypes.c_void_p),
                    ("Ttl", ctypes.c_ubyte), ("Tos", ctypes.c_ubyte), ("Flags", ctypes.c_ubyte),
                    ("OptionsSize", ctypes.c_ubyte), ("OptionsData", ctypes.c_void_p)]


def _sockaddr_text(sa: Any) -> str:
    if not sa.lpSockaddr or sa.iSockaddrLength < 8:
        return ""
    raw = ctypes.string_at(sa.lpSockaddr, sa.iSockaddrLength)
    fam = struct.unpack_from("<H", raw, 0)[0]
    if fam == socket.AF_INET:
        return socket.inet_ntop(socket.AF_INET, raw[4:8])
    if fam == 23 and len(raw) >= 24:  # AF_INET6 on Windows
        return socket.inet_ntop(socket.AF_INET6, raw[8:24])
    return ""


def _walk(p: Any) -> list[str]:
    out = []
    while p:
        t = _sockaddr_text(p.contents.Address)
        if t:
            out.append(t)
        p = p.contents.Next
    return out


def _reg_values(path: str) -> dict[str, Any]:
    import winreg

    out: dict[str, Any] = {}
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as k:
            i = 0
            while True:
                try:
                    name, value, _ = winreg.EnumValue(k, i)
                except OSError:
                    break
                out[name] = value
                i += 1
    except OSError:
        pass
    return out


def _split_servers(text: Any) -> list[str]:
    out = []
    for part in str(text or "").replace(",", " ").split():
        try:
            ipaddress.ip_address(part)
            out.append(part)
        except ValueError:
            continue
    return out


def decode_profile_key(name: str) -> str:
    """Windows 11 names the per-network subkey after the network (usually the Wi-Fi name), as hex with the two
    digits of each byte swapped: '05275...' is 'Pr...'. Returns '' when the name is not in that form."""
    if len(name) % 2 or not all(c in "0123456789abcdefABCDEF" for c in name):
        return ""
    try:
        raw = bytes.fromhex("".join(name[i + 1] + name[i] for i in range(0, len(name), 2)))
        text = raw.decode("utf-8")
    except (ValueError, UnicodeDecodeError):
        return ""
    return text if text.isprintable() else ""


def _as_list(v: Any) -> list[str]:
    if isinstance(v, (list, tuple)):
        return [str(x) for x in v]
    return [str(v)] if v else []


def pick_profile(subkeys: dict[str, dict[str, Any]], ipv4: list[str], gateway: str,
                 network_name: str = "") -> tuple[str, dict[str, Any]] | None:
    """Choose the per-network subkey that belongs to the network the adapter is on now. Windows keeps one
    subkey for every network the adapter has joined. In order: the subkey whose DHCP address is the adapter's
    address now, the only one whose DHCP gateway is the gateway now, the one named after this network, or the
    only one that holds DNS settings at all."""
    with_data = {k: v for k, v in subkeys.items()
                 if _split_servers(v.get("ProfileNameServer")) or _split_servers(v.get("DhcpNameServer"))}
    for k, v in with_data.items():
        if str(v.get("DhcpIPAddress", "")) in ipv4 and v.get("DhcpIPAddress"):
            return k, v
    gw = [(k, v) for k, v in with_data.items() if gateway and gateway in _as_list(v.get("DhcpDefaultGateway"))]
    if len(gw) == 1:
        return gw[0]
    if network_name:
        named = [(k, v) for k, v in with_data.items() if decode_profile_key(k) == network_name]
        if len(named) == 1:
            return named[0]
    if len(with_data) == 1:
        return next(iter(with_data.items()))
    return None


def _subkeys(path: str) -> dict[str, dict[str, Any]]:
    import winreg

    out: dict[str, dict[str, Any]] = {}
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as k:
            i = 0
            while True:
                try:
                    sub = winreg.EnumKey(k, i)
                except OSError:
                    break
                i += 1
                out[sub] = _reg_values(path + "\\" + sub)
    except OSError:
        pass
    return out


def _dns_settings(guid: str, ipv4: list[str] | None = None, gateway: str = "",
                  network_name: str = "") -> tuple[bool, list[str], list[str], str]:
    """(typed in by hand, DHCP servers, servers Windows reaches over DoH, network profile) for one adapter.

    Windows 10 keeps NameServer (typed in) and DhcpNameServer on the adapter's key. Windows 11 keeps them per
    network in a subkey, as ProfileNameServer and DhcpNameServer, which is where the DNS servers typed into
    Settings > Network & internet > Wi-Fi > (network) > DNS server assignment end up."""
    manual = False
    dhcp: list[str] = []
    profile = ""
    for ver in ("Tcpip", "Tcpip6"):
        path = rf"SYSTEM\CurrentControlSet\Services\{ver}\Parameters\Interfaces\{guid}"
        v = _reg_values(path)
        if _split_servers(v.get("NameServer")) or _split_servers(v.get("ProfileNameServer")):
            manual = True
        top_dhcp = _split_servers(v.get("DhcpNameServer"))
        dhcp += top_dhcp
        picked = pick_profile(_subkeys(path), ipv4 or [], gateway, network_name) if ver == "Tcpip" else None
        if picked:
            key, pv = picked
            profile = decode_profile_key(key) or key
            if _split_servers(pv.get("ProfileNameServer")) or _split_servers(pv.get("NameServer")):
                manual = True
            if not top_dhcp:
                dhcp += _split_servers(pv.get("DhcpNameServer"))
    enc = _doh_servers(guid)
    return manual, list(dict.fromkeys(dhcp)), enc, profile


def _doh_servers(guid: str) -> list[str]:
    """DNS servers that Windows reaches over DoH on this adapter. Windows 11 keeps them per adapter
    (DohInterfaceSettings) and per network profile (DohProfileSettings), one subkey per server address."""
    try:
        import winreg
    except ImportError:
        return []
    out: list[str] = []
    base = rf"SYSTEM\CurrentControlSet\Services\Dnscache\InterfaceSpecificParameters\{guid}"
    for group in ("DohInterfaceSettings", "DohProfileSettings"):
        for fam in ("Doh", "Doh6"):
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, rf"{base}\{group}\{fam}") as k:
                    i = 0
                    while True:
                        try:
                            out.append(winreg.EnumKey(k, i))
                        except OSError:
                            break
                        i += 1
            except OSError:
                continue
    return list(dict.fromkeys(x for x in out if _split_servers(x)))


def _adapters_windows() -> list[Adapter]:
    flags = GAA_FLAG_SKIP_ANYCAST | GAA_FLAG_SKIP_MULTICAST | GAA_FLAG_INCLUDE_GATEWAYS
    size = wintypes.ULONG(16 * 1024)
    buf = ctypes.create_string_buffer(size.value)
    for _ in range(4):
        rc = _GetAdaptersAddresses(0, flags, None, buf, ctypes.byref(size))
        if rc == ERROR_BUFFER_OVERFLOW:
            buf = ctypes.create_string_buffer(size.value)
            continue
        if rc != 0:
            raise OSError(rc, "GetAdaptersAddresses failed")
        break
    out = []
    p = ctypes.cast(buf, ctypes.POINTER(IP_ADAPTER_ADDRESSES))
    while p:
        a = p.contents
        mac = ":".join(f"{b:02x}" for b in a.PhysicalAddress[: a.PhysicalAddressLength])
        uni = _walk(a.FirstUnicastAddress)
        guid = (a.AdapterName or b"").decode(errors="replace")
        ad = Adapter(index=int(a.IfIndex or a.Ipv6IfIndex), guid=guid, name=a.FriendlyName or "",
                     description=a.Description or "", if_type=int(a.IfType),
                     kind=IF_KIND.get(int(a.IfType), "other"), up=a.OperStatus == 1, mac=mac,
                     ipv4=[x for x in uni if ":" not in x], ipv6=[x for x in uni if _is_global_v6(x)],
                     dns=_walk(a.FirstDnsServerAddress), gateways=_walk(a.FirstGatewayAddress),
                     dhcp=bool(a.Flags & IP_ADAPTER_DHCP_ENABLED), metric=int(a.Ipv4Metric),
                     speed_mbps=int(min(a.TransmitLinkSpeed, a.ReceiveLinkSpeed) // 1_000_000))
        if ad.up and ad.kind != "loopback":
            gw4 = next((g for g in ad.gateways if ":" not in g), "")
            ad.dns_manual, ad.dns_dhcp, ad.dns_encrypted, ad.dns_profile = _dns_settings(guid, ad.ipv4, gw4)
        out.append(ad)
        p = a.Next
    return out


def _best_interface(ip: str) -> int | None:
    fam = socket.AF_INET6 if ":" in ip else socket.AF_INET
    if fam == socket.AF_INET:
        sa = struct.pack("<HH4s8x", socket.AF_INET, 0, socket.inet_pton(socket.AF_INET, ip))
    else:
        sa = struct.pack("<HHI16sI", AF_INET6_WIN, 0, 0, socket.inet_pton(socket.AF_INET6, ip), 0)
    b = ctypes.create_string_buffer(sa, len(sa))
    idx = wintypes.DWORD(0)
    rc = _GetBestInterfaceEx(b, ctypes.byref(idx))
    return int(idx.value) if rc == 0 else None


def _arp_mac(ip: str) -> str:
    try:
        dest = struct.unpack("<I", socket.inet_aton(ip))[0]
    except OSError:
        return ""
    mac = (ctypes.c_ubyte * 8)()
    n = wintypes.ULONG(8)
    if _SendARP(dest, 0, mac, ctypes.byref(n)) != 0:
        return ""
    return ":".join(f"{b:02x}" for b in mac[: n.value])


def differs_from_dhcp(in_use: list[str], dhcp: list[str]) -> bool:
    """True when Windows uses an IPv4 DNS server that DHCP did not hand out (so it was typed in). IPv6
    servers are left out of the comparison, because they usually come from router advertisements."""
    v4 = [s for s in in_use if ":" not in s]
    return bool(dhcp) and bool(v4) and any(s not in dhcp for s in v4)


def _snapshot_windows() -> Snapshot:
    adapters = _adapters_windows()
    by_index = {a.index: a for a in adapters}
    i4 = _best_interface(PROBE_V4)
    i6 = _best_interface(PROBE_V6)
    best = by_index.get(i4) if i4 is not None else None
    if best is None and i6 is not None:
        best = by_index.get(i6)
    for a in adapters:  # an adapter reached by IPv6 index only
        if best is None and i6 is not None and a.index == i6:
            best = a
    if best is None:
        return Snapshot(False, None, adapters, False, False, note="No network adapter has a route to the internet.")
    gw4 = next((g for g in best.gateways if ":" not in g), "")
    v6 = i6 is not None and any(a.ipv6 for a in adapters if a.index == i6)
    # When DNS servers were typed into Windows, "this network's DNS" is still what the network hands out.
    # Windows keeps typed-in servers in more than one place (the adapter key on Windows 10, a per-network
    # subkey on Windows 11, and elsewhere for some settings pages), so a server in use that DHCP did not
    # hand out also counts as typed in, wherever Windows stored it.
    best.dns_manual = best.dns_manual or differs_from_dhcp(best.dns, best.dns_dhcp)
    net_dns = list(best.dns_dhcp) if best.dns_manual and best.dns_dhcp else list(best.dns)
    return Snapshot(True, best, adapters, ipv4=i4 is not None and bool(gw4), ipv6=v6, gateway=gw4,
                    gateway_mac=_arp_mac(gw4) if gw4 else "", dns=list(best.dns), network_dns=net_dns,
                    hotspot=HOTSPOT_GATEWAYS.get(gw4, ""))


def _ping_windows(ip: str, timeout_ms: int = 1000) -> float | None:
    try:
        dest = struct.unpack("<I", socket.inet_aton(ip))[0]
    except OSError:
        return None
    h = _IcmpCreateFile()
    if not h or h == wintypes.HANDLE(-1).value:
        return None
    try:
        data = b"resolvent-ping00"
        reply = ctypes.create_string_buffer(ctypes.sizeof(ICMP_ECHO_REPLY) + len(data) + 8 + 64)
        n = _IcmpSendEcho(h, dest, data, len(data), None, reply, len(reply), timeout_ms)
        if n == 0:
            return None
        r = ICMP_ECHO_REPLY.from_buffer_copy(reply.raw[: ctypes.sizeof(ICMP_ECHO_REPLY)])
        if r.Status != 0:
            return None
        return float(r.RoundTripTime)   # whole milliseconds: Windows rounds sub-millisecond replies to 0
    finally:
        _IcmpCloseHandle(h)


def _network_names_windows() -> dict[str, str]:
    """Gateway MAC -> the network name Windows stored (the Wi-Fi SSID or "Network 2" for cable)."""
    import winreg

    base = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\NetworkList\Signatures\Unmanaged"
    out: dict[str, str] = {}
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base) as k:
            i = 0
            while True:
                try:
                    sub = winreg.EnumKey(k, i)
                except OSError:
                    break
                i += 1
                v = _reg_values(base + "\\" + sub)
                mac = v.get("DefaultGatewayMac")
                name = v.get("FirstNetwork") or v.get("Description")
                if isinstance(mac, bytes) and len(mac) >= 6 and name:
                    out[":".join(f"{b:02x}" for b in mac[:6])] = str(name)
    except OSError:
        pass
    return out


# ======================================================================== Linux (tests, development)

def _snapshot_linux() -> Snapshot:
    dns: list[str] = []
    try:
        for line in Path("/etc/resolv.conf").read_text().splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[0] == "nameserver":
                dns.append(parts[1])
    except OSError:
        pass
    gw, dev = "", ""
    try:
        for line in Path("/proc/net/route").read_text().splitlines()[1:]:
            f = line.split()
            if len(f) > 2 and f[1] == "00000000":
                gw = socket.inet_ntoa(struct.pack("<I", int(f[2], 16)))
                dev = f[0]
                break
    except OSError:
        pass
    ipv4 = False
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect((PROBE_V4, 53))
            ipv4 = True
    except OSError:
        pass
    ipv6 = False
    try:
        with socket.socket(socket.AF_INET6, socket.SOCK_DGRAM) as s:
            s.connect((PROBE_V6, 53))
            ipv6 = _is_global_v6(s.getsockname()[0])
    except OSError:
        pass
    ad = Adapter(0, dev, dev or "network", dev, IF_TYPE_ETHERNET, "ethernet", True, "", dns=dns,
                 gateways=[gw] if gw else [])
    return Snapshot(bool(dns) or ipv4, ad, [ad], ipv4, ipv6, gateway=gw, dns=dns, network_dns=list(dns),
                    hotspot=HOTSPOT_GATEWAYS.get(gw, ""))


# ======================================================================== public

def snapshot() -> Snapshot:
    try:
        return _snapshot_windows() if IS_WINDOWS else _snapshot_linux()
    except OSError as e:
        return Snapshot(False, None, [], False, False, note=f"Could not read the network settings: {e}")


def ping(ip: str, timeout_ms: int = 1000) -> float | None:
    return _ping_windows(ip, timeout_ms) if IS_WINDOWS else None


def network_names() -> dict[str, str]:
    return _network_names_windows() if IS_WINDOWS else {}


def if_octets(index: int) -> tuple[int, int] | None:
    """Bytes received and sent on an adapter so far (32-bit counters that wrap at 4 GiB)."""
    if IS_WINDOWS:
        row = MIB_IFROW()
        row.dwIndex = index
        if _GetIfEntry(ctypes.byref(row)) != 0:
            return None
        return int(row.dwInOctets), int(row.dwOutOctets)
    try:
        for line in Path("/proc/net/dev").read_text().splitlines()[2:]:
            name, _, rest = line.partition(":")
            f = rest.split()
            if name.strip() and len(f) >= 9 and name.strip() != "lo":
                return int(f[0]) % 2**32, int(f[8]) % 2**32
    except OSError:
        pass
    return None



# ======================================================================== change notices

class ChangeWatcher:
    """Calls `on_change()` (from a Windows thread) when interfaces, routes, or DNS settings change.

    Windows sends interface and route changes through NotifyIpInterfaceChange and NotifyRouteChange2.
    DNS servers typed into Windows settings live in the registry, so a third thread waits on
    RegNotifyChangeKeyValue for the TCP/IP interface keys. On Linux it does nothing (tests)."""

    def __init__(self, on_change: Any) -> None:
        self.on_change = on_change
        self._handles: list[Any] = []
        self._callbacks: list[Any] = []     # kept alive while Windows may call them
        self._stop_event: Any = None
        self._threads: list[Any] = []

    def _fire(self, *_args: Any) -> None:
        try:
            self.on_change()
        except Exception:  # noqa: BLE001  (never raise into a Windows callback)
            pass

    def start(self) -> bool:
        if not IS_WINDOWS:
            return False
        from ctypes import wintypes

        cb_type = ctypes.WINFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int)
        for name in ("NotifyIpInterfaceChange", "NotifyRouteChange2"):
            fn = getattr(_iphlp, name)
            fn.argtypes = [wintypes.USHORT, cb_type, ctypes.c_void_p, wintypes.BOOLEAN, ctypes.POINTER(wintypes.HANDLE)]
            fn.restype = wintypes.DWORD
            cb = cb_type(self._fire)
            h = wintypes.HANDLE()
            if fn(0, cb, None, False, ctypes.byref(h)) == 0:   # AF_UNSPEC, no initial notification
                self._callbacks.append(cb)
                self._handles.append(h)
        import threading

        k32 = ctypes.WinDLL("kernel32")
        k32.CreateEventW.restype = wintypes.HANDLE
        self._stop_event = k32.CreateEventW(None, True, False, None)
        for path in (r"SYSTEM\CurrentControlSet\Services\Tcpip\Parameters\Interfaces",
                     r"SYSTEM\CurrentControlSet\Services\Tcpip6\Parameters\Interfaces"):
            t = threading.Thread(target=self._registry_loop, args=(path,), daemon=True)
            t.start()
            self._threads.append(t)
        return bool(self._handles)

    def _registry_loop(self, path: str) -> None:
        import winreg
        from ctypes import wintypes

        adv = ctypes.WinDLL("advapi32")
        k32 = ctypes.WinDLL("kernel32")
        k32.CreateEventW.restype = wintypes.HANDLE
        k32.WaitForMultipleObjects.argtypes = [wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE), wintypes.BOOL,
                                               wintypes.DWORD]
        try:
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path, 0, winreg.KEY_NOTIFY | winreg.KEY_READ)
        except OSError:
            return
        ev = k32.CreateEventW(None, False, False, None)
        handles = (wintypes.HANDLE * 2)(ev, self._stop_event)
        try:
            while True:
                flags = 0x1 | 0x4   # REG_NOTIFY_CHANGE_NAME | REG_NOTIFY_CHANGE_LAST_SET
                if adv.RegNotifyChangeKeyValue(wintypes.HANDLE(key.handle), True, flags, ev, True) != 0:
                    return
                which = k32.WaitForMultipleObjects(2, handles, False, 0xFFFFFFFF)
                if which != 0:
                    return          # the stop event, or an error
                self._fire()
        finally:
            key.Close()
            k32.CloseHandle(ev)

    def stop(self) -> None:
        if not IS_WINDOWS:
            return
        cancel = _iphlp.CancelMibChangeNotify2
        for h in self._handles:
            cancel(h)
        self._handles.clear()
        if self._stop_event:
            ctypes.WinDLL("kernel32").SetEvent(self._stop_event)
        for t in self._threads:
            t.join(timeout=2)
        self._callbacks.clear()
