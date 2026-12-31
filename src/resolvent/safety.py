"""Checks that run before a test: things on this PC that change DNS answers or timing.

Four kinds of software matter, and the app asks you to confirm each one separately before a test:

antivirus   antivirus web protection, which can inspect encrypted connections and add delay
vpn         VPNs, which send DNS and traffic through another network
adblock     ad blockers and filters that work at the network level
dnsapp      DNS apps and local DNS servers (a DNS proxy on this PC answers before the network does)

Detection reads the running process list, the network adapters, the proxy setting, and whether
something on this PC already listens on port 53. It cannot see everything, which is why the app asks
you to confirm each kind even when nothing was found.

intercept_check() is separate: it looks at the certificates of three public DoH servers. When Windows
trusts a certificate that the public list of authorities does not, something on this PC or network is
decrypting HTTPS, and the app does not let a test start.
"""

from __future__ import annotations

import asyncio
import ctypes
import socket
import ssl
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from . import linnet, winnet

IS_WINDOWS = sys.platform == "win32"
CATEGORIES = ("antivirus", "vpn", "adblock", "dnsapp")

# Process names (lowercase) -> (product, category). Only products that are known to change DNS or to
# inspect web traffic are listed. Microsoft Defender is listed separately: its web protection blocks
# sites by address and does not decrypt connections.
KNOWN_PROCESSES: dict[str, tuple[str, str]] = {
    # antivirus with web protection
    "avastsvc.exe": ("Avast", "antivirus"), "avastui.exe": ("Avast", "antivirus"),
    "avgsvc.exe": ("AVG", "antivirus"), "avgui.exe": ("AVG", "antivirus"),
    "ekrn.exe": ("ESET", "antivirus"), "egui.exe": ("ESET", "antivirus"),
    "avp.exe": ("Kaspersky", "antivirus"), "avpui.exe": ("Kaspersky", "antivirus"),
    "bdservicehost.exe": ("Bitdefender", "antivirus"), "vsserv.exe": ("Bitdefender", "antivirus"),
    "bdagent.exe": ("Bitdefender", "antivirus"),
    "nortonsecurity.exe": ("Norton", "antivirus"), "ns.exe": ("Norton", "antivirus"),
    "nswscsvc.exe": ("Norton", "antivirus"), "nortonui.exe": ("Norton", "antivirus"),
    "mcshield.exe": ("McAfee", "antivirus"), "mfemms.exe": ("McAfee", "antivirus"),
    "mcuicnt.exe": ("McAfee", "antivirus"),
    "coreserviceshell.exe": ("Trend Micro", "antivirus"), "pccntmon.exe": ("Trend Micro", "antivirus"),
    "sophoshealth.exe": ("Sophos", "antivirus"), "sophosui.exe": ("Sophos", "antivirus"),
    "mbamservice.exe": ("Malwarebytes", "antivirus"),
    "fsulprothoster.exe": ("F-Secure", "antivirus"), "wrsa.exe": ("Webroot", "antivirus"),
    "avguard.exe": ("Avira", "antivirus"), "psanhost.exe": ("Panda", "antivirus"),
    "qhactivedefense.exe": ("360 Total Security", "antivirus"), "hipsdaemon.exe": ("Huorong", "antivirus"),
    # VPNs
    "openvpn.exe": ("OpenVPN", "vpn"), "openvpn-gui.exe": ("OpenVPN", "vpn"),
    "wireguard.exe": ("WireGuard", "vpn"), "tailscaled.exe": ("Tailscale", "vpn"),
    "tailscale-ipn.exe": ("Tailscale", "vpn"), "zerotier-one_x64.exe": ("ZeroTier", "vpn"),
    "nordvpn.exe": ("NordVPN", "vpn"), "nordvpn-service.exe": ("NordVPN", "vpn"),
    "expressvpn.exe": ("ExpressVPN", "vpn"), "expressvpnservice.exe": ("ExpressVPN", "vpn"),
    "protonvpn.exe": ("Proton VPN", "vpn"), "protonvpnservice.exe": ("Proton VPN", "vpn"),
    "protonvpn.client.exe": ("Proton VPN", "vpn"),
    "surfshark.exe": ("Surfshark", "vpn"), "warp-svc.exe": ("Cloudflare WARP", "vpn"),
    "vpnagent.exe": ("Cisco Secure Client", "vpn"), "vpnui.exe": ("Cisco Secure Client", "vpn"),
    "pangps.exe": ("GlobalProtect", "vpn"), "forticlient.exe": ("FortiClient", "vpn"),
    "zsatunnel.exe": ("Zscaler", "vpn"), "zsaservice.exe": ("Zscaler", "vpn"),
    "mullvad-daemon.exe": ("Mullvad VPN", "vpn"), "windscribe.exe": ("Windscribe", "vpn"),
    "pia-service.exe": ("Private Internet Access", "vpn"), "cyberghost.exe": ("CyberGhost", "vpn"),
    "tunnelbear.exe": ("TunnelBear", "vpn"), "hsscp.exe": ("Hotspot Shield", "vpn"),
    # network-level ad blockers and filters
    "adguard.exe": ("AdGuard for Windows", "adblock"), "adguardsvc.exe": ("AdGuard for Windows", "adblock"),
    "portmaster-core.exe": ("Portmaster", "adblock"), "portmaster.exe": ("Portmaster", "adblock"),
    "glasswire.exe": ("GlassWire", "adblock"), "simplewall.exe": ("simplewall", "adblock"),
    "acumbrellaagent.exe": ("Cisco Umbrella", "adblock"), "ercservice.exe": ("Cisco Umbrella", "adblock"),
    # DNS apps and local DNS servers
    "nextdns.exe": ("NextDNS", "dnsapp"), "dnscrypt-proxy.exe": ("dnscrypt-proxy", "dnsapp"),
    "yogadns.exe": ("YogaDNS", "dnsapp"), "simplednscrypt.exe": ("Simple DNSCrypt", "dnsapp"),
    "acrylicservice.exe": ("Acrylic DNS Proxy", "dnsapp"), "dnsproxy.exe": ("AdGuard dnsproxy", "dnsapp"),
    "ctrld.exe": ("Control D", "dnsapp"), "controld.exe": ("Control D", "dnsapp"),
    "dnsserverapp.exe": ("Technitium DNS Server", "dnsapp"), "unbound.exe": ("Unbound", "dnsapp"),
    "coredns.exe": ("CoreDNS", "dnsapp"), "smartdns.exe": ("SmartDNS", "dnsapp"),
}
# The same for Linux, by the name of the program (the kernel keeps its first 15 characters).
LINUX_PROCESSES: dict[str, tuple[str, str]] = {
    "openvpn": ("OpenVPN", "vpn"), "openvpn3-servic": ("OpenVPN", "vpn"), "wireguard-go": ("WireGuard", "vpn"),
    "tailscaled": ("Tailscale", "vpn"), "zerotier-one": ("ZeroTier", "vpn"), "nordvpnd": ("NordVPN", "vpn"),
    "expressvpnd": ("ExpressVPN", "vpn"), "protonvpn-app": ("Proton VPN", "vpn"), "protonvpn": ("Proton VPN", "vpn"),
    "surfsharkd": ("Surfshark", "vpn"), "warp-svc": ("Cloudflare WARP", "vpn"), "vpnagentd": ("Cisco Secure Client", "vpn"),
    "openconnect": ("OpenConnect", "vpn"), "mullvad-daemon": ("Mullvad VPN", "vpn"), "windscribe": ("Windscribe", "vpn"),
    "pia-daemon": ("Private Internet Access", "vpn"), "charon": ("strongSwan", "vpn"), "charon-nm": ("strongSwan", "vpn"),
    "portmaster-core": ("Portmaster", "adblock"), "opensnitchd": ("OpenSnitch", "adblock"),
    "adguard-cli": ("AdGuard for Linux", "adblock"),
    "adguardhome": ("AdGuard Home", "dnsapp"), "pihole-ftl": ("Pi-hole", "dnsapp"),
    "nextdns": ("NextDNS", "dnsapp"), "dnscrypt-proxy": ("dnscrypt-proxy", "dnsapp"), "ctrld": ("Control D", "dnsapp"),
    "stubby": ("Stubby", "dnsapp"), "unbound": ("Unbound", "dnsapp"), "dnsproxy": ("AdGuard dnsproxy", "dnsapp"),
    "cloudflared": ("cloudflared", "dnsapp"), "coredns": ("CoreDNS", "dnsapp"), "smartdns": ("SmartDNS", "dnsapp"),
    "blocky": ("blocky", "dnsapp"), "named": ("BIND", "dnsapp"),
    "savd": ("Sophos", "antivirus"), "esets_daemon": ("ESET", "antivirus"), "bdsecd": ("Bitdefender", "antivirus"),
}
DEFENDER = "msmpeng.exe"

VPN_WORDS = ("wireguard", "wintun", "tap-windows", "openvpn", "tailscale", "zerotier", "anyconnect",
             "secure client", "zscaler", "cloudflare warp", "warp", "nordlynx", "protonvpn", "proton vpn",
             "mullvad", "fortinet", "fortissl", "pangp", "globalprotect", "windscribe", "surfshark",
             "expressvpn", "softether", "hamachi", "vpn")
NOT_VPN_WORDS = ("hyper-v", "vmware", "virtualbox", "wsl", "bluetooth", "loopback", "kernel debug", "wi-fi direct",
                 "microsoft wi-fi direct", "teredo", "6to4", "isatap", "ip-https")


@dataclass
class Finding:
    category: str
    product: str
    source: str          # process | adapter | proxy | port53 | dns
    detail: str = ""


@dataclass
class SafetyReport:
    findings: list[Finding] = field(default_factory=list)
    defender: bool = False
    proxy: str = ""
    local_dns: bool = False
    vpn_is_route: bool = False      # the adapter that carries internet traffic is a VPN
    note: str = ""

    def by_category(self) -> dict[str, list[Finding]]:
        out: dict[str, list[Finding]] = {c: [] for c in CATEGORIES}
        for f in self.findings:
            out[f.category].append(f)
        return out

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["by_category"] = {c: sorted({f.product for f in fs}) for c, fs in self.by_category().items()}
        return d


# ---------------------------------------------------------------- processes

def process_names() -> set[str]:
    if not IS_WINDOWS:
        out = set()
        for p in Path("/proc").glob("[0-9]*/comm"):
            try:
                out.add(p.read_text().strip().lower())
            except OSError:
                continue
        return out
    from ctypes import wintypes

    class PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                    ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD),
                    ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD),
                    ("pcPriClassBase", wintypes.LONG), ("dwFlags", wintypes.DWORD),
                    ("szExeFile", ctypes.c_wchar * 260)]

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    k32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    k32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
    k32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    snap = k32.CreateToolhelp32Snapshot(0x2, 0)  # TH32CS_SNAPPROCESS
    if not snap or snap == wintypes.HANDLE(-1).value:
        return set()
    names = set()
    try:
        e = PROCESSENTRY32W()
        e.dwSize = ctypes.sizeof(PROCESSENTRY32W)
        ok = k32.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            names.add(e.szExeFile.lower())
            ok = k32.Process32NextW(snap, ctypes.byref(e))
    finally:
        k32.CloseHandle(snap)
    return names


# ---------------------------------------------------------------- proxy, port 53

def system_proxy() -> str:
    if not IS_WINDOWS:
        return linnet.proxy()
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Internet Settings") as k:
            def val(name: str) -> Any:
                try:
                    return winreg.QueryValueEx(k, name)[0]
                except OSError:
                    return None
            if val("ProxyEnable") == 1 and val("ProxyServer"):
                return f"proxy {val('ProxyServer')}"
            if val("AutoConfigURL"):
                return f"automatic proxy script {val('AutoConfigURL')}"
    except OSError:
        pass
    return ""


def port53_in_use() -> bool:
    """True when something on this PC already listens on port 53 (a local DNS server or proxy)."""
    if not IS_WINDOWS:
        return bool(linnet.port53_listeners())
    for fam, addr in ((socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")):
        try:
            s = socket.socket(fam, socket.SOCK_DGRAM)
        except OSError:
            continue
        try:
            s.setsockopt(socket.SOL_SOCKET, getattr(socket, "SO_EXCLUSIVEADDRUSE", -5), 1)
            s.bind((addr, 53))
        except OSError:
            return True       # address in use, or WSAEACCES: another program holds the port exclusively
        finally:
            s.close()
    return False


# ---------------------------------------------------------------- the whole check

def check(snap: winnet.Snapshot | None = None) -> SafetyReport:
    snap = snap or winnet.snapshot()
    rep = SafetyReport()
    procs = process_names()
    seen: set[tuple[str, str]] = set()
    known = KNOWN_PROCESSES if IS_WINDOWS else LINUX_PROCESSES
    for name in sorted(procs):
        if name in known:
            product, cat = known[name]
            if (product, cat) not in seen:
                seen.add((product, cat))
                rep.findings.append(Finding(cat, product, "process", name))
    rep.defender = DEFENDER in procs
    for a in snap.adapters:
        if not a.up:
            continue
        text = f"{a.name} {a.description}".lower()
        if any(w in text for w in NOT_VPN_WORDS):
            continue
        looks_vpn = any(w in text for w in VPN_WORDS) or a.kind in ("tunnel", "ppp")
        if looks_vpn and (a.ipv4 or a.ipv6):
            rep.findings.append(Finding("vpn", a.description or a.name, "adapter", a.name))
            if snap.adapter and a.guid == snap.adapter.guid:
                rep.vpn_is_route = True
    rep.proxy = system_proxy()
    if rep.proxy:
        rep.findings.append(Finding("adblock", "System proxy", "proxy", rep.proxy))
    # 127.0.0.53 and .54 are the stub of systemd-resolved, a part of most Linux systems
    loop_dns = [d for d in snap.dns if (d.startswith("127.") and d not in ("127.0.0.53", "127.0.0.54")) or d == "::1"]
    if loop_dns:
        rep.local_dns = True
        rep.findings.append(Finding("dnsapp", "A DNS server on this PC", "dns", ", ".join(loop_dns)))
    elif port53_in_use():
        rep.local_dns = True
        rep.findings.append(Finding("dnsapp", "A program listening on port 53", "port53", ""))
    return rep


# ---------------------------------------------------------------- certificate interception

INTERCEPT_TARGETS = (("1.1.1.1", "cloudflare-dns.com"), ("8.8.8.8", "dns.google"), ("9.9.9.9", "dns.quad9.net"))


@dataclass
class InterceptResult:
    verdict: str                  # clean | intercepted | blocked | unknown
    issuer: str = ""              # who signed the certificate Windows accepted
    targets: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _relaxed(ctx: ssl.SSLContext) -> ssl.SSLContext:
    ctx.verify_flags &= ~getattr(ssl, "VERIFY_X509_STRICT", 0)
    return ctx


def _mozilla_ctx() -> ssl.SSLContext | None:
    try:
        import certifi
    except ImportError:
        return None
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.load_verify_locations(cafile=certifi.where())
    return _relaxed(ctx)


async def _unverified_issuer(ip: str, host: str, timeout: float) -> str:
    """The issuer of whatever certificate the server presented, without trusting it."""
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    try:
        _, w = await asyncio.wait_for(asyncio.open_connection(ip, 443, ssl=ctx, server_hostname=host), timeout)
    except asyncio.CancelledError:
        raise
    except BaseException:  # noqa: BLE001
        return ""
    try:
        sslobj = w.get_extra_info("ssl_object")
        chain = sslobj.get_unverified_chain() if sslobj and hasattr(sslobj, "get_unverified_chain") else None
        return _issuer_text(chain[0].get_info()) if chain else ""
    finally:
        w.close()


def _issuer_text(cert: dict[str, Any]) -> str:
    parts = {k: v for rdn in cert.get("issuer", ()) for k, v in rdn}
    return parts.get("organizationName") or parts.get("commonName") or ""


async def _handshake(ip: str, host: str, ctx: ssl.SSLContext, timeout: float) -> tuple[str, str]:
    """('ok', issuer) | ('untrusted', reason) | ('fail', reason)"""
    try:
        _, w = await asyncio.wait_for(asyncio.open_connection(ip, 443, ssl=ctx, server_hostname=host), timeout)
    except ssl.SSLCertVerificationError as e:
        return "untrusted", str(e.verify_message)
    except asyncio.CancelledError:
        raise
    except BaseException as e:  # noqa: BLE001
        return "fail", type(e).__name__
    sslobj = w.get_extra_info("ssl_object")
    issuer = _issuer_text(sslobj.getpeercert() or {}) if sslobj else ""
    w.close()
    return "ok", issuer


async def intercept_check(targets: tuple[tuple[str, str], ...] = INTERCEPT_TARGETS, timeout: float = 5.0,
                          system_ctx: ssl.SSLContext | None = None,
                          public_ctx: ssl.SSLContext | None = None) -> InterceptResult:
    sys_ctx = system_ctx or _relaxed(ssl.create_default_context())
    pub_ctx = public_ctx or _mozilla_ctx()
    res = InterceptResult("unknown")
    if pub_ctx is None:
        return res
    intercepted, clean, blocked = [], 0, 0
    for ip, host in targets:
        a, a_info = await _handshake(ip, host, sys_ctx, timeout)
        b, b_info = await _handshake(ip, host, pub_ctx, timeout) if a == "ok" else ("skip", "")
        res.targets.append({"ip": ip, "host": host, "windows": a, "public": b, "issuer": a_info if a == "ok" else "",
                            "detail": b_info if b != "ok" else ""})
        if a == "ok" and b == "untrusted":
            intercepted.append(a_info)      # Windows trusts an authority the public list does not
        elif a == "untrusted":
            # Not even Windows trusts what was presented: something swapped the certificate.
            intercepted.append(await _unverified_issuer(ip, host, timeout) or a_info)
        elif a == "ok" and b == "ok":
            clean += 1
        else:
            blocked += 1
    if intercepted:
        res.verdict, res.issuer = "intercepted", intercepted[0]
    elif clean:
        res.verdict = "clean"
    elif blocked:
        res.verdict = "blocked"
    return res


def now() -> float:
    return time.time()
