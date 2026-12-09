"""Which network this PC is on, and the networks Resolvent has seen before.

identify() looks at the adapter, the gateway and its MAC address, and the public address with its
network owner (found over DNS: OpenDNS tells the address, Team Cymru tells the owner). From these it
builds a stable id, so results from the same network line up across runs.

The Converge network with the Flint 2 router is recognized and locked: its DNS is tested with the
Linux tool on the router side, so this app shows it but does not test it.

Saved networks live in %APPDATA%\\Resolvent\\networks.json with your name for each one, its type (home
or mobile data), and its peak hours.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import tempfile
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import dns.message
import dns.rdatatype

from . import paths, providers, transports, winnet

FLINT2_GATEWAY = "192.168.254.1"
# The Flint 2's LAN MAC address, seen as the gateway by every PC on that network (Wi-Fi and cable alike).
# The PLDT network with the Deco also uses gateway 192.168.254.1, so the address alone cannot tell them apart.
FLINT2_MACS = {"94:83:c4:d1:46:0f"}
OPENDNS_V4 = "208.67.222.222"
OPENDNS_V6 = "2620:119:35::35"
LOOKUP_VIA = ("1.1.1.1", "8.8.8.8")


@dataclass
class PublicInfo:
    ip: str = ""
    asn: str = ""
    as_name: str = ""
    country: str = ""


@dataclass
class Network:
    id: str
    name: str
    kind: str                       # home | mobile
    adapter: str                    # ethernet, wifi, mobile, ...
    gateway: str
    gateway_mac: str
    dns: list[str]
    ipv4: bool
    ipv6: bool
    public4: PublicInfo = field(default_factory=PublicInfo)
    public6: PublicInfo = field(default_factory=PublicInfo)
    locked: bool = False
    lock_reason: str = ""
    known: bool = False             # seen before (saved in networks.json)
    peak_hours: list[int] = field(default_factory=lambda: [19, 23])
    hotspot: str = ""
    windows_name: str = ""
    cloudflare_site: str = ""       # which Cloudflare site answers 1.1.1.1 here (IATA code)
    provider: dict[str, str] = field(default_factory=dict)   # the provider family (providers.Provider)
    ssid: str = ""                  # the Wi-Fi network's name, when Windows lets Resolvent read it

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


async def _ask(server: str, name: str, rdtype: str, timeout: float = 2.0,
               rdclass: str = "IN") -> dns.message.Message | None:
    q = dns.message.make_query(name, rdtype, rdclass)
    try:
        data, _, _ = await transports.udp_exchange(server, 53, q.to_wire(), q.id, timeout, 1.0)
        return dns.message.from_wire(data)
    except Exception:  # noqa: BLE001
        return None


def _first(r: dns.message.Message | None, rdtype: str) -> str:
    if r is None:
        return ""
    want = dns.rdatatype.from_text(rdtype)
    for rrset in r.answer:
        if rrset.rdtype == want:
            for rd in rrset:
                if want == dns.rdatatype.TXT:
                    return b"".join(rd.strings).decode(errors="replace")  # type: ignore[attr-defined]
                return rd.to_text()
    return ""


def _all_txt(r: dns.message.Message | None) -> list[str]:
    if r is None:
        return []
    return [b"".join(rd.strings).decode(errors="replace") for rrset in r.answer  # type: ignore[attr-defined]
            if rrset.rdtype == dns.rdatatype.TXT for rd in rrset]


def pick_origin(records: list[str]) -> tuple[str, str]:
    """(ASN, country) from Team Cymru origin records ('ASN [ASN...] | prefix | CC | registry | date').

    An address can be covered by several announced prefixes, one record each, and a record can list several
    origin ASNs. DNS servers may return the records in any order, so taking the first would give a different
    provider (and a different network id) from one scan to the next. The most specific prefix wins, and on a
    tie the lowest ASN, so the same answer always gives the same provider."""
    best: tuple[int, int, str, str] | None = None
    for rec in records:
        f = [x.strip() for x in rec.split("|")]
        asns = [a for a in (f[0].split() if f else []) if a.isdigit()]
        if not asns:
            continue
        prefix = f[1] if len(f) > 1 else ""
        length = int(prefix.rsplit("/", 1)[1]) if "/" in prefix and prefix.rsplit("/", 1)[1].isdigit() else 0
        asn = min(asns, key=int)
        key = (-length, int(asn), asn, f[2] if len(f) > 2 else "")
        if best is None or key[:2] < best[:2]:
            best = key
    return (best[2], best[3]) if best else ("", "")


def _reverse_v4(ip: str) -> str:
    return ".".join(reversed(ip.split(".")))


def _reverse_v6(ip: str) -> str:
    import ipaddress

    full = ipaddress.ip_address(ip).exploded.replace(":", "")
    return ".".join(reversed(full))


async def asn_of(ip: str, via: str = LOOKUP_VIA[0], names: dict[str, str] | None = None) -> PublicInfo:
    """Team Cymru IP-to-ASN over DNS: 'ASN | prefix | CC | registry | date'. `names` caches owner names."""
    info = PublicInfo(ip=ip)
    if not ip:
        return info
    zone = "origin6.asn.cymru.com" if ":" in ip else "origin.asn.cymru.com"
    rev = _reverse_v6(ip) if ":" in ip else _reverse_v4(ip)
    records = _all_txt(await _ask(via, f"{rev}.{zone}", "TXT"))
    if not records:
        return info
    info.asn, info.country = pick_origin(records)
    if info.asn:
        if names is not None and info.asn in names:
            info.as_name = names[info.asn]
            return info
        name = ""
        for server in dict.fromkeys((via, *LOOKUP_VIA)):   # try the other servers when the first one is slow
            name = _first(await _ask(server, f"AS{info.asn}.asn.cymru.com", "TXT"), "TXT")
            if name:
                break
        info.as_name = name.split("|")[-1].strip() if name else ""
        if names is not None:
            names[info.asn] = info.as_name
    return info


async def public_info(v6: bool = False) -> PublicInfo:
    server = OPENDNS_V6 if v6 else OPENDNS_V4
    ip = _first(await _ask(server, "myip.opendns.com", "AAAA" if v6 else "A"), "AAAA" if v6 else "A")
    if not ip:
        return PublicInfo()
    for via in LOOKUP_VIA:
        info = await asn_of(ip, via)
        if info.asn:
            return info
    return PublicInfo(ip=ip)


async def cloudflare_site() -> str:
    """The Cloudflare site that answers 1.1.1.1 for this network (for example MNL), from a CHAOS TXT query."""
    txt = _first(await _ask("1.1.1.1", "id.server", "TXT", rdclass="CH"), "TXT")
    return txt.strip().upper()[:8]


def _carrier_sensitive(snap: winnet.Snapshot) -> bool:
    """A connection whose internet provider can change under the same router: a phone hotspot (the SIM in
    the phone decides) or a mobile data adapter."""
    return bool(snap.hotspot) or bool(snap.adapter and snap.adapter.kind == "mobile")


def network_id(snap: winnet.Snapshot, asn: str) -> str:
    """A stable id for this network.

    The router's MAC address decides when Windows can read it. It tells routers apart even when two networks
    use the same addresses (the PLDT Deco and the Converge Flint 2 both use 192.168.254.x), and it does not
    change when the provider moves the home's public address between its own networks.

    Without the MAC, the id uses the router's address, the DNS servers the network hands out, and the
    provider's family (providers.py), never the exact network number: a PLDT line is PLDT whether it shows up
    as AS9299 or as Smart Broadband's AS10139 that day."""
    a = snap.adapter
    if snap.gateway_mac:
        basis = "|".join([a.kind if a else "", "mac:" + snap.gateway_mac.lower()])
        if _carrier_sensitive(snap):
            # A phone hotspot or a mobile adapter keeps its MAC when the SIM changes: a Globe test and a
            # Smart test through the same phone are two networks.
            basis += "|" + providers.of(asn).key
    else:
        router = "ip:" + snap.gateway + "|dns:" + ",".join(sorted(snap.network_dns or snap.dns))
        basis = "|".join([a.kind if a else "", router, providers.of(asn).key])
    return hashlib.sha1(basis.encode()).hexdigest()[:12]


def _same_router(saved: dict[str, dict[str, Any]], snap: winnet.Snapshot,
                 asn: str = "", ssid: str = "") -> tuple[str, dict[str, Any] | None]:
    """The one network seen before that is this network, when the id alone does not find it. Nothing when none
    or more than one fits, so two networks are never mixed up.

    In order:
    1. The router's MAC address, when both sides have it. The provider does not matter here, except through a
       phone hotspot or mobile adapter, where another provider family means another SIM.
    2. The Wi-Fi name, when both sides have it and the router's address is the same, for a router whose MAC
       changed (a phone hotspot can use a new MAC each time). The providers must then be known and of one
       family, so a neighbour's network with the same name and the same default address is not taken for it.
    3. Without a MAC on one side: the router's address, the handed-out DNS servers when both sides have them,
       and the provider's family when both are known. With a provider unknown (its lookup failed), only
       handed-out DNS servers that are not the router itself (a carrier's servers, AdGuard, and so on) can
       identify the network.
    A known Wi-Fi name that differs always rules a candidate out. The router's address alone never matches:
    the PLDT Deco and the Converge Flint 2 both use 192.168.254.1."""
    a = snap.adapter
    kind = a.kind if a else ""
    mac = snap.gateway_mac.lower()
    dns = sorted(snap.network_dns or snap.dns)
    family = providers.of(asn).key
    same_kind = {k: v for k, v in saved.items() if v.get("adapter") == kind}

    def ssid_ok(v: dict[str, Any]) -> bool:
        return not (ssid and v.get("ssid") and v["ssid"] != ssid)

    def one(hits: list[tuple[str, dict[str, Any]]]) -> tuple[str, dict[str, Any] | None] | None:
        if len(hits) == 1:
            return hits[0]
        return ("", None) if hits else None

    def carrier_ok(v: dict[str, Any]) -> bool:
        """Through a phone hotspot, a known provider of another family is another network (another SIM)."""
        if not _carrier_sensitive(snap) or not family:
            return True
        saved_family = providers.of(str(v.get("asn", ""))).key
        return not saved_family or saved_family == family

    if mac:
        found = one([(k, v) for k, v in same_kind.items()
                     if str(v.get("gateway_mac", "")).lower() == mac and carrier_ok(v)])
        if found is not None:
            return found
    if ssid:
        found = one([(k, v) for k, v in same_kind.items()
                     if v.get("ssid") == ssid and v.get("gateway") == snap.gateway and family
                     and providers.of(str(v.get("asn", ""))).key == family])
        if found is not None:
            return found
    telling = bool(dns) and all(ip != snap.gateway and not ip.startswith("127.") and ip != "::1" for ip in dns)

    def fits(v: dict[str, Any]) -> bool:
        if (mac and v.get("gateway_mac")) or v.get("gateway") != snap.gateway or not ssid_ok(v):
            return False
        saved_dns = sorted(v.get("network_dns") or [])
        saved_family = providers.of(str(v.get("asn", ""))).key
        if family and saved_family:          # both providers known: one family
            return saved_family == family and (not saved_dns or not dns or saved_dns == dns)
        return telling and saved_dns == dns

    return one([(k, v) for k, v in same_kind.items() if fits(v)]) or ("", None)


def _store_path() -> Path:
    return paths.settings_dir() / "networks.json"


def load_saved() -> dict[str, dict[str, Any]]:
    try:
        data = json.loads(_store_path().read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save(net: Network, saved: dict[str, dict[str, Any]] | None = None, named: bool = True) -> None:
    """Remember this network. Every network is remembered when it is first seen (named=False), so its tests
    line up later even before you name it, and the name it got then stays. Naming it sets named=True."""
    saved = load_saved() if saved is None else saved
    old = saved.get(net.id, {})
    saved[net.id] = {"name": net.name, "named": bool(old.get("named")) or named, "kind": net.kind,
                     "peak_hours": net.peak_hours, "ssid": net.ssid or old.get("ssid", ""),
                     "provider": (net.provider or {}).get("key", "") or old.get("provider", ""),
                     "first_seen": old.get("first_seen", time.time()), "last_seen": time.time(),
                     "asn": net.public4.asn or net.public6.asn or old.get("asn", ""),
                     "as_name": net.public4.as_name or net.public6.as_name or old.get("as_name", ""),
                     "gateway": net.gateway,
                     "gateway_mac": net.gateway_mac or old.get("gateway_mac", ""), "adapter": net.adapter,
                     "network_dns": net.dns or old.get("network_dns", [])}
    p = _store_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=p.parent, prefix=".networks.")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(saved, fh, indent=2)
    os.replace(tmp, p)


LOCK_REASON = ("This is the Converge network with the Flint 2 router. Its DNS is tested with the Linux version of "
               "Resolvent on the ThinkBook, so testing is turned off here.")


UNSURE_REASON = ("This network uses the same router address as the Converge and Flint 2 network, and Resolvent "
                 "could not read the router's MAC address or the internet provider to tell them apart. Testing "
                 "stays off until it can. Select Detect again in a moment.")


def lock_state(snap: winnet.Snapshot, asn: str) -> tuple[bool, str]:
    """Locked when the gateway is the Flint 2 (by its MAC address), or when the gateway address matches and
    the internet provider is Converge (any of Converge's own networks). Neither the address nor an unknown provider is enough alone to lock.

    The address alone is not enough to unlock either: when the router's MAC address and the provider are both
    unknown and the address is the Flint 2's, Resolvent cannot tell the networks apart, so it stays locked."""
    mac = snap.gateway_mac.lower()
    if mac in FLINT2_MACS:
        return True, LOCK_REASON
    if snap.gateway == FLINT2_GATEWAY and providers.of(asn).key == "converge":
        return True, LOCK_REASON
    if snap.gateway == FLINT2_GATEWAY and not mac and not asn:
        return True, UNSURE_REASON
    return False, ""


def default_name(snap: winnet.Snapshot, pub: PublicInfo, windows_name: str) -> str:
    owner = providers.of(pub.asn, pub.as_name).label
    if snap.hotspot:
        return f"{snap.hotspot}{' on ' + owner if owner else ''}"
    if windows_name and owner:
        return f"{windows_name} ({owner})"
    return windows_name or owner or "Unknown network"


async def identify(snap: winnet.Snapshot | None = None, peak_default: list[int] | None = None) -> Network:
    snap = snap or winnet.snapshot()
    async def none_info() -> PublicInfo:
        return PublicInfo()

    async def no_site() -> str:
        return ""

    t4 = asyncio.create_task(public_info(False) if snap.ipv4 else none_info())
    t6 = asyncio.create_task(public_info(True) if snap.ipv6 else none_info())
    ts = asyncio.create_task(cloudflare_site() if snap.ipv4 else no_site())
    pub4, pub6, site = await t4, await t6, await ts
    asn = pub4.asn or pub6.asn
    nid = network_id(snap, asn)
    names = winnet.network_names()
    win_name = names.get(snap.gateway_mac, "") if snap.gateway_mac else ""
    ssid = ""
    if snap.adapter and snap.adapter.kind == "wifi":
        try:
            from . import wifi

            ssid = wifi.info().ssid
        except Exception:  # noqa: BLE001 - the name only helps; without location access it is empty
            ssid = ""
    locked, why = lock_state(snap, asn)
    a = snap.adapter
    kind = "mobile" if (snap.hotspot or (a and a.kind == "mobile")) else "home"
    net = Network(nid, default_name(snap, pub4 if pub4.asn else pub6, win_name), kind, a.kind if a else "",
                  snap.gateway, snap.gateway_mac, list(snap.network_dns or snap.dns), snap.ipv4, snap.ipv6, pub4, pub6, locked, why,
                  peak_hours=list(peak_default or [19, 23]), hotspot=snap.hotspot, windows_name=win_name,
                  cloudflare_site=site, provider=providers.of(asn, (pub4 if pub4.asn else pub6).as_name).to_dict(),
                  ssid=ssid)
    all_saved = load_saved()
    saved = all_saved.get(nid)
    if saved is None:
        # The provider lookup failed this time or when the network was saved (it needs the internet), so the
        # ids differ (or it was saved by an earlier build, whose ids included the provider). Find the saved
        # network on the same router instead, so a network you named keeps its name and its id.
        old_id, saved = _same_router(all_saved, snap, asn, ssid)
        net.id = old_id or net.id
    if saved:
        net.known = True
        net.name = saved.get("name") or net.name
        net.kind = saved.get("kind") or net.kind
        ph = saved.get("peak_hours")
        if isinstance(ph, list) and len(ph) == 2:
            net.peak_hours = [int(ph[0]), int(ph[1])]
    try:
        save(net, all_saved, named=False)   # first seen, or what this scan learned (the MAC, the Wi-Fi name)
    except OSError:
        pass
    return net
