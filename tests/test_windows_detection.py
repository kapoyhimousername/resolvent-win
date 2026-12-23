"""Network detection, safety checks, and change notices. On Windows these call the real APIs (the CI
runner checks the ctypes structures against a live system). On Linux the fallbacks run."""

from __future__ import annotations

import ipaddress
import sys
import threading

import pytest

from resolvent import safety, wifi, winnet

WINDOWS = sys.platform == "win32"


def test_snapshot_describes_the_route_to_the_internet():
    snap = winnet.snapshot()
    assert snap.ok, snap.note
    assert snap.adapter is not None and snap.adapter.up
    for ip in snap.dns + snap.network_dns + ([snap.gateway] if snap.gateway else []):
        ipaddress.ip_address(ip.split("%")[0])
    if WINDOWS:
        assert snap.adapter.name and snap.adapter.guid.startswith("{")
        assert snap.ipv4 and snap.gateway, "the CI runner has an IPv4 default route"
        assert snap.adapter.index > 0
        assert snap.key() == winnet.snapshot().key()   # stable when nothing changed
    d = snap.to_dict()
    assert {"adapter", "adapters", "dns", "network_dns", "gateway", "ipv4", "ipv6"} <= set(d)


def test_adapter_list_has_sane_values():
    snap = winnet.snapshot()
    for a in snap.adapters:
        assert isinstance(a.name, str) and isinstance(a.if_type, int)
        for ip in a.ipv4:
            assert ipaddress.ip_address(ip).version == 4
        for ip in a.ipv6:
            assert ipaddress.ip_address(ip).version == 6
        if a.mac:
            assert len(a.mac.split(":")) in (6, 8)


def test_ping_returns_milliseconds_or_none():
    snap = winnet.snapshot()
    ms = winnet.ping(snap.gateway or "127.0.0.1", 500)
    assert ms is None or (isinstance(ms, float) and 0 <= ms < 1000)
    if WINDOWS:
        assert winnet.ping("127.0.0.1", 500) is not None   # loopback always answers on Windows


def test_adapter_byte_counters():
    snap = winnet.snapshot()
    c = winnet.if_octets(snap.adapter.index if snap.adapter else 0)
    if WINDOWS:
        assert c is not None and c[0] >= 0 and c[1] >= 0


def test_wifi_info_never_raises():
    info = wifi.info()
    assert info.access in ("ok", "denied", "error")
    if info.present and info.access == "ok" and info.signal_quality is not None:
        assert 0 <= info.signal_quality <= 100


def test_network_names_is_a_mapping():
    names = winnet.network_names()
    assert isinstance(names, dict)


def test_safety_check_runs_and_categorizes():
    rep = safety.check(winnet.snapshot())
    d = rep.to_dict()
    assert set(d["by_category"]) == set(safety.CATEGORIES)
    for f in rep.findings:
        assert f.category in safety.CATEGORIES
    procs = safety.process_names()
    assert procs, "the process list is never empty"
    if WINDOWS:
        assert "python.exe" in procs or any(p.startswith("python") for p in procs)


@pytest.mark.skipif(not WINDOWS, reason="Windows change notices")
def test_change_watcher_subscribes_and_stops_cleanly():
    fired = threading.Event()
    w = winnet.ChangeWatcher(fired.set)
    assert w.start() is True
    w.stop()


async def test_interception_check_detects_a_substituted_certificate(fake_resolver, interceptor_certs, real_certs):
    """A fake DoH server that presents the interceptor's certificate. 'Windows' (system_ctx) trusts the
    interceptor, the public list (public_ctx) trusts only the real authority: that is interception."""
    import ssl

    from tests.fakenet.servers import HOST

    ep = await fake_resolver(intercepted=True, interceptor_set=interceptor_certs)
    sys_ctx = ssl.create_default_context(cafile=str(interceptor_certs.ca_path))
    pub_ctx = ssl.create_default_context(cafile=str(real_certs.ca_path))
    original = safety._handshake

    async def handshake(ip, host, ctx, timeout):
        # the fake DoH server listens on its own port, not 443
        import asyncio

        try:
            _, w = await asyncio.wait_for(asyncio.open_connection(ip, ep.doh, ssl=ctx, server_hostname=host), timeout)
        except ssl.SSLCertVerificationError as e:
            return "untrusted", str(e.verify_message)
        sslobj = w.get_extra_info("ssl_object")
        issuer = safety._issuer_text(sslobj.getpeercert() or {})
        w.close()
        return "ok", issuer

    safety._handshake = handshake  # type: ignore[assignment]
    try:
        res = await safety.intercept_check(((HOST, "dns.fakenet.test"),), 3.0, sys_ctx, pub_ctx)
        assert res.verdict == "intercepted"
        assert res.issuer, res.targets
        # When the public list also trusts what the server presents, nothing is decrypting the connection.
        clean = await safety.intercept_check(((HOST, "dns.fakenet.test"),), 3.0, sys_ctx, sys_ctx)
        assert clean.verdict == "clean"
    finally:
        safety._handshake = original  # type: ignore[assignment]


def test_lock_needs_the_flint2_mac_or_converge_itself():
    from resolvent import networks

    def snap(gw, mac):
        ad = winnet.Adapter(1, "{x}", "Wi-Fi", "w", 71, "wifi", True, "")
        return winnet.Snapshot(True, ad, [ad], True, False, gateway=gw, gateway_mac=mac)

    flint = "94:83:c4:d1:46:0f"
    deco = "5c:e9:31:90:27:f9"     # the PLDT Deco network also uses gateway 192.168.254.1
    assert networks.lock_state(snap("192.168.254.1", flint), "")[0]           # provider lookup failed: still locked
    assert networks.lock_state(snap("192.168.254.1", deco), "17639")[0]       # Converge provider with that gateway
    assert not networks.lock_state(snap("192.168.254.1", deco), "")[0]        # Deco, provider unknown: not locked
    assert not networks.lock_state(snap("192.168.254.1", deco), "10139")[0]   # Deco on PLDT/Smart
    assert not networks.lock_state(snap("192.168.68.1", deco), "17639")[0]    # Converge elsewhere


def test_windows11_profile_subkey_names_decode():
    # A real subkey name from a Windows 11 PC (published in a blog about stale profile DNS servers)
    assert winnet.decode_profile_key("052756D69657D6027596D2649602358656271647F6E6027457563747") == \
        "Premium Wi-Fi Sheraton Guest"
    assert winnet.decode_profile_key("{8ea49799-e862}") == ""


def test_the_current_network_profile_is_picked():
    subs = {
        "AA": {"DhcpNameServer": "94.140.14.49 94.140.14.59", "ProfileNameServer": "8.8.4.4 1.1.1.1",
               "DhcpIPAddress": "192.168.254.23", "DhcpDefaultGateway": ["192.168.254.1"]},
        "BB": {"DhcpNameServer": "192.168.254.1", "DhcpIPAddress": "192.168.254.77",
               "DhcpDefaultGateway": ["192.168.254.1"]},
        "CC": {},
    }
    key, v = winnet.pick_profile(subs, ["192.168.254.23"], "192.168.254.1")
    assert key == "AA"
    # same gateway on two networks: the address decides, and without it the gateway alone does not
    assert winnet.pick_profile(subs, ["10.0.0.5"], "192.168.254.1") is None
    only = {"AA": subs["AA"], "CC": {}}
    assert winnet.pick_profile(only, [], "")[0] == "AA"


def test_servers_in_use_that_dhcp_did_not_hand_out_count_as_typed_in():
    """The PLDT Wi-Fi case: DHCP hands out the Deco (192.168.254.1), Windows uses 8.8.4.4 and 1.1.1.1."""
    from resolvent.winnet import differs_from_dhcp

    assert differs_from_dhcp(["8.8.4.4", "1.1.1.1"], ["192.168.254.1"])
    assert not differs_from_dhcp(["192.168.254.1"], ["192.168.254.1"])
    assert not differs_from_dhcp(["192.168.254.1", "fe80::1"], ["192.168.254.1"])   # IPv6 from the router
    assert not differs_from_dhcp(["8.8.8.8"], [])                                    # nothing to compare with


def _fake_registry(monkeypatch, top: dict, subkeys: dict):
    from resolvent import winnet

    def values(path):
        return top if path.endswith("}") and "Tcpip\\" in path else {}

    monkeypatch.setattr(winnet, "_reg_values", values)
    monkeypatch.setattr(winnet, "_subkeys", lambda path: subkeys if "Tcpip\\" in path else {})
    monkeypatch.setattr(winnet, "_doh_servers", lambda guid: [])
    return winnet


# The registry of the IdeaPad on the PLDT Wi-Fi (6 Dec 2026): 8.8.4.4 and 1.1.1.1 typed into Windows, the
# Deco hands out AdGuard DNS by DHCP. The subkeys still hold older networks, including an old address on
# this same Wi-Fi (192.168.254.84) from when the Deco handed out itself.
IDEAPAD_TOP = {"NameServer": "", "ProfileNameServer": "8.8.4.4,1.1.1.1",
               "DhcpNameServer": "94.140.14.49 94.140.14.59", "DhcpIPAddress": "192.168.254.131"}
IDEAPAD_SUBKEYS = {
    "07F6E602E696022496E637": {"DhcpNameServer": "172.20.10.1", "DhcpIPAddress": "172.20.10.2", "DhcpDefaultGateway": ["172.20.10.1"]},
    "25631402052796D6560275F627B602E4564777F627B6": {"DhcpNameServer": "192.168.254.1", "DhcpIPAddress": "192.168.254.84", "DhcpDefaultGateway": ["192.168.254.1"]},
    "2563140275F627B602E4564777F627B6": {"DhcpNameServer": "192.168.254.1", "DhcpIPAddress": "192.168.254.84", "DhcpDefaultGateway": ["192.168.254.1"]},
    "334405F58323645354145493": {"DhcpNameServer": "10.10.10.10", "DhcpIPAddress": "10.10.10.134", "DhcpDefaultGateway": ["10.10.10.10"]},
}


def test_ideapad_typed_in_servers_and_the_network_dns(monkeypatch):
    winnet = _fake_registry(monkeypatch, IDEAPAD_TOP, IDEAPAD_SUBKEYS)
    manual, dhcp, enc, _profile = winnet._dns_settings("{GUID}", ["192.168.254.131"], "192.168.254.1")
    assert manual is True
    assert dhcp == ["94.140.14.49", "94.140.14.59"]      # what the Deco hands out now, not the stale .1 subkeys


def test_automatic_dns_pc_on_the_same_wifi(monkeypatch):
    """The other home PC (GELOL): DNS set to automatic, the adapter key holds only the DHCP servers."""
    top = {"NameServer": "", "ProfileNameServer": "", "DhcpNameServer": "94.140.14.49 94.140.14.59",
           "DhcpIPAddress": "192.168.254.138"}
    winnet = _fake_registry(monkeypatch, top, {"05C4444507564727F637375627530374": {}})
    manual, dhcp, _enc, _profile = winnet._dns_settings("{GUID}", ["192.168.254.138"], "192.168.254.1")
    assert manual is False and dhcp == ["94.140.14.49", "94.140.14.59"]
    assert not winnet.differs_from_dhcp(["94.140.14.49", "94.140.14.59"], dhcp)


def test_a_named_network_is_found_by_its_router_when_the_provider_lookup_fails():
    from resolvent import networks

    def snap(gw, mac, kind="wifi"):
        ad = winnet.Adapter(1, "{x}", "Wi-Fi", "w", 71, kind, True, "")
        return winnet.Snapshot(True, ad, [ad], True, False, gateway=gw, gateway_mac=mac)

    deco, flint = "5c:e9:31:90:27:f9", "94:83:c4:d1:46:0f"
    saved = {"aaa": {"name": "PLDT Deco", "adapter": "wifi", "gateway": "192.168.254.1", "gateway_mac": deco},
             "bbb": {"name": "Flint 2", "adapter": "ethernet", "gateway": "192.168.254.1", "gateway_mac": flint}}
    assert networks._same_router(saved, snap("192.168.254.1", deco))[0] == "aaa"
    assert networks._same_router(saved, snap("192.168.254.1", flint, "ethernet"))[0] == "bbb"
    assert networks._same_router(saved, snap("192.168.254.1", flint))[0] == ""          # other adapter type
    assert networks._same_router(saved, snap("192.168.254.1", ""))[0] == ""             # no MAC: never by address
    two = dict(saved, ccc=dict(saved["aaa"], name="Copy"))
    assert networks._same_router(two, snap("192.168.254.1", deco))[0] == ""             # ambiguous: never mix up
    # With the MAC on both sides, the MAC decides whatever the provider is called this time: PLDT moves a
    # home's public address between its own networks (PLDT 9299, Smart Broadband 10139).
    assert networks._same_router(saved, snap("192.168.254.1", deco), "9299")[0] == "aaa"
    with_asn = {"aaa": dict(saved["aaa"], asn="9299")}
    assert networks._same_router(with_asn, snap("192.168.254.1", deco), "9299")[0] == "aaa"
    assert networks._same_router(with_asn, snap("192.168.254.1", deco), "10139")[0] == "aaa"
    # The id no longer changes with the provider when the MAC is known, and still does without a MAC.
    assert networks.network_id(snap("192.168.254.1", deco), "9299") == networks.network_id(snap("192.168.254.1", deco), "10139")
    assert networks.network_id(snap("192.168.254.1", ""), "9299") != networks.network_id(snap("192.168.254.1", ""), "17639")
    assert networks.network_id(snap("192.168.254.1", deco), "9299") != networks.network_id(snap("192.168.254.1", flint), "9299")


def test_a_named_network_is_found_when_the_router_mac_is_missing_from_one_scan():
    """Windows (and Linux) can scan before the router's MAC address is in the neighbour cache, so a network
    saved with its MAC can come back without one, and the other way round. It is still the same network
    when the provider is known and the same, and the handed-out DNS servers match. The shared subnet of the
    PLDT Deco and the Converge Flint 2 must never make them match each other."""
    from resolvent import networks

    def snap(mac, dns):
        ad = winnet.Adapter(1, "{x}", "Wi-Fi", "w", 71, "wifi", True, "")
        return winnet.Snapshot(True, ad, [ad], True, False, gateway="192.168.254.1", gateway_mac=mac,
                               dns=dns, network_dns=dns)

    deco, flint = "5c:e9:31:90:27:f9", "94:83:c4:d1:46:0f"
    adguard, router = ["94.140.14.49", "94.140.14.59"], ["192.168.254.1"]
    deco_saved = {"gateway": "192.168.254.1", "gateway_mac": deco, "adapter": "wifi", "asn": "9299", "network_dns": adguard}
    saved = {"aaa": deco_saved}
    assert networks._same_router(saved, snap("", adguard), "9299")[0] == "aaa"           # MAC missing this time
    assert networks._same_router(saved, snap("", adguard), "")[0] == "aaa"               # provider unknown: AdGuard DNS tells
    flint_saved = {"bbb": {"gateway": "192.168.254.1", "gateway_mac": flint, "adapter": "wifi", "asn": "17639",
                           "network_dns": router}}
    assert networks._same_router(flint_saved, snap("", router), "")[0] == ""            # the router itself tells nothing
    assert networks._same_router(saved, snap("", ["127.0.0.53"]), "")[0] == ""          # nor a stub on this PC
    assert networks._same_router(saved, snap("", adguard), "17639")[0] == ""             # Converge, not PLDT
    assert networks._same_router(saved, snap("", router), "9299")[0] == ""               # other DNS handed out
    no_mac = {"aaa": dict(deco_saved, gateway_mac="")}
    assert networks._same_router(no_mac, snap(deco, adguard), "9299")[0] == "aaa"        # MAC missing when saved
    assert networks._same_router(no_mac, snap(flint, adguard), "17639")[0] == ""         # Flint 2: other provider
    # with the MAC on both sides, a different MAC is a different router even with the same provider
    assert networks._same_router(saved, snap(flint, adguard), "9299")[0] == ""
    # an old save without the DNS list still matches on the provider and the address
    old = {"aaa": {k: v for k, v in deco_saved.items() if k != "network_dns"}}
    assert networks._same_router(old, snap("", adguard), "9299")[0] == "aaa"
    both = {"aaa": deco_saved, "bbb": dict(deco_saved, gateway_mac="aa:bb:cc:dd:ee:ff")}
    assert networks._same_router(both, snap("", adguard), "9299")[0] == ""               # two candidates: none



def test_networks_on_the_same_subnet_are_told_apart():
    """The PLDT Deco and the Converge Flint 2 both use 192.168.254.x by the user's choice. Ids and the lock
    must come from the router itself (its MAC) and the provider, never from the shared address."""
    from resolvent import networks

    def snap(mac, dns, kind="wifi"):
        ad = winnet.Adapter(1, "{x}", "Wi-Fi", "w", 71, kind, True, "")
        return winnet.Snapshot(True, ad, [ad], True, False, gateway="192.168.254.1", gateway_mac=mac,
                               dns=dns, network_dns=dns)

    deco, flint = "5c:e9:31:90:27:f9", "94:83:c4:d1:46:0f"
    adguard, router = ["94.140.14.49", "94.140.14.59"], ["192.168.254.1"]
    # different routers on the same subnet: different ids, whatever the DHCP DNS
    assert networks.network_id(snap(deco, adguard), "9299") != networks.network_id(snap(flint, router), "17639")
    assert networks.network_id(snap(deco, router), "") != networks.network_id(snap(flint, router), "")
    # the same router keeps its id when it changes the DNS it hands out
    assert networks.network_id(snap(deco, adguard), "9299") == networks.network_id(snap(deco, router), "9299")
    # MAC unknown: the handed-out DNS servers still tell the two apart
    assert networks.network_id(snap("", adguard), "") != networks.network_id(snap("", router), "")
    # the lock: Flint 2 by MAC; Deco never by address; unknown MAC and provider at that address: stay locked
    assert networks.lock_state(snap(flint, router), "")[0]
    assert not networks.lock_state(snap(deco, adguard), "")[0]
    locked, why = networks.lock_state(snap("", adguard), "")
    assert locked and "could not be read" in why
    assert not networks.lock_state(snap("", adguard), "9299")[0]          # provider known: PLDT, not Converge
    assert networks.lock_state(snap("", router), "17639")[0]              # provider known: Converge


def test_the_provider_is_the_same_whatever_order_the_records_come_in():
    """Team Cymru returns one record per announced prefix that covers the address, and a record can list
    several origin ASNs. Taking the first record gave a different provider from one scan to the next."""
    from resolvent import networks

    aws = ["16509 | 3.0.0.0/9 | US | arin | 2017-12-07", "14618 | 3.80.0.0/12 | US | arin | 2017-12-07"]
    assert networks.pick_origin(aws) == ("14618", "US")
    assert networks.pick_origin(list(reversed(aws))) == ("14618", "US")
    assert networks.pick_origin(["9299 4775 | 112.198.0.0/16 | PH | apnic | 2008-01-01"]) == ("4775", "PH")
    assert networks.pick_origin(["4775 9299 | 112.198.0.0/16 | PH | apnic | 2008-01-01"]) == ("4775", "PH")
    assert networks.pick_origin(["17639 | 120.28.0.0/17 | PH | apnic | 2009-01-01"]) == ("17639", "PH")
    assert networks.pick_origin([]) == ("", "")
    assert networks.pick_origin(["NA | 10.0.0.0/8 | | |"]) == ("", "")


def test_providers_are_families_so_a_line_keeps_one_provider_across_its_networks():
    """Philippine lines on DHCP and carrier-grade NAT get public addresses from several of their provider's
    own networks. A PLDT line is PLDT whether it shows up as AS9299 or as Smart Broadband's AS10139."""
    from resolvent import providers

    assert providers.same("9299", "10139") and providers.same("AS4775", "132199") and providers.same("17639", "56207")
    assert not providers.same("9299", "17639") and not providers.same("9299", "") and not providers.same("", "")
    assert providers.of("23944").label == "Sky" and providers.of("139831").label == "DITO"
    p = providers.of("10139", "SMARTBRO-PH-AP - Smart Broadband, Inc., PH")
    assert (p.key, p.label, p.shown()) == ("pldt", "PLDT", "PLDT (AS10139, Smart Broadband, Inc.)")
    other = providers.of("8075", "MICROSOFT-CORP-MSN-AS-BLOCK - Microsoft Corporation, US")
    assert (other.key, other.label, other.shown()) == ("asn:8075", "Microsoft Corporation", "Microsoft Corporation (AS8075)")
    assert providers.owner_name("PLDT-AS-AP Philippine Long Distance Telephone Company, PH") == "Philippine Long Distance Telephone Company"
    assert providers.owner_name("GOOGLE, US") == "GOOGLE"


def test_without_a_router_mac_the_id_follows_the_provider_family_not_the_network_number():
    from resolvent import networks

    ad = winnet.Adapter(1, "{x}", "Cellular", "c", 243, "mobile", True, "")
    snap = winnet.Snapshot(True, ad, [ad], True, False, gateway="10.64.64.64", gateway_mac="",
                           dns=["112.198.115.36"], network_dns=["112.198.115.36"])
    assert networks.network_id(snap, "9299") == networks.network_id(snap, "10139")      # PLDT both days
    assert networks.network_id(snap, "4775") == networks.network_id(snap, "132199")     # Globe both days
    assert networks.network_id(snap, "9299") != networks.network_id(snap, "4775")       # PLDT is not Globe


def test_the_flint2_network_locks_on_any_of_converges_networks():
    from resolvent import networks

    ad = winnet.Adapter(1, "{x}", "Wi-Fi", "w", 71, "wifi", True, "")
    snap = winnet.Snapshot(True, ad, [ad], True, False, gateway="192.168.254.1", gateway_mac="")
    assert networks.lock_state(snap, "17639")[0] and networks.lock_state(snap, "56207")[0]
    assert not networks.lock_state(snap, "10139")[0]          # the PLDT Deco, through Smart Broadband


def test_the_wifi_name_finds_a_router_whose_mac_changed_but_never_a_neighbours_network():
    """A phone hotspot can use a new MAC each time. Its Wi-Fi name, the router's address and the provider's
    family still say it is the same network. A different Wi-Fi name always rules a network out."""
    from resolvent import networks

    def snap(mac):
        ad = winnet.Adapter(1, "{x}", "Wi-Fi", "w", 71, "wifi", True, "")
        return winnet.Snapshot(True, ad, [ad], True, False, gateway="172.20.10.1", gateway_mac=mac,
                               dns=["172.20.10.1"], network_dns=["172.20.10.1"])

    saved = {"hot": {"gateway": "172.20.10.1", "gateway_mac": "aa:aa:aa:aa:aa:01", "adapter": "wifi", "asn": "132199",
                     "ssid": "Vince's iPhone", "network_dns": ["172.20.10.1"]}}
    assert networks._same_router(saved, snap("aa:aa:aa:aa:aa:02"), "4775", "Vince's iPhone")[0] == "hot"
    assert networks._same_router(saved, snap("aa:aa:aa:aa:aa:02"), "9299", "Vince's iPhone")[0] == ""   # other provider
    assert networks._same_router(saved, snap("aa:aa:aa:aa:aa:02"), "", "Vince's iPhone")[0] == ""      # provider unknown
    assert networks._same_router(saved, snap(""), "4775", "Someone else")[0] == ""                    # other Wi-Fi name


def test_every_network_is_remembered_when_first_seen_so_unnamed_networks_line_up_too(tmp_path, monkeypatch):
    """A network you never named still keeps one id across tests: it is remembered the first time, with the
    name it got then, and found again when this scan lacks the MAC or the provider is shown differently."""
    import asyncio

    from resolvent import networks

    monkeypatch.setenv("RESOLVENT_HOME", str(tmp_path))
    ad = winnet.Adapter(1, "{x}", "Wi-Fi", "w", 71, "wifi", True, "")
    first = winnet.Snapshot(True, ad, [ad], True, False, gateway="192.168.1.1", gateway_mac="5c:e9:31:90:27:f9",
                            dns=["192.168.1.1"], network_dns=["192.168.1.1"])
    later = winnet.Snapshot(True, ad, [ad], True, False, gateway="192.168.1.1", gateway_mac="",
                            dns=["192.168.1.1"], network_dns=["192.168.1.1"])
    infos = iter([networks.PublicInfo("1.2.3.4", "9299", "IPG-AS-AP - Philippine Long Distance Telephone Co., PH", "PH"),
                  networks.PublicInfo("1.2.3.5", "10139", "SMARTBRO-PH-AP - Smart Broadband, Inc., PH", "PH")])

    async def fake_public(v6=False):
        return next(infos) if not v6 else networks.PublicInfo()

    async def no_site():
        return ""

    monkeypatch.setattr(networks, "public_info", fake_public)
    monkeypatch.setattr(networks, "cloudflare_site", no_site)
    monkeypatch.setattr(networks.winnet, "network_names", lambda: {})
    a = asyncio.run(networks.identify(first))
    b = asyncio.run(networks.identify(later))
    assert a.id == b.id and a.name == b.name == "PLDT" and b.provider["label"] == "PLDT"
    assert networks.load_saved()[a.id]["named"] is False
