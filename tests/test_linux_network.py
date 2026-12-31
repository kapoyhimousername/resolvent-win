"""The Linux side of the network details, with the output of real tools and with missing or broken ones."""

from __future__ import annotations

import json
import sys
import threading

import pytest

from resolvent import linnet, safety, winnet
from resolvent.gui import linuxfx

ADDR = json.dumps([
    {"ifindex": 1, "ifname": "lo", "flags": ["LOOPBACK", "UP"], "operstate": "UNKNOWN", "addr_info": []},
    {"ifindex": 2, "ifname": "enp2s0", "flags": ["BROADCAST", "MULTICAST", "UP", "LOWER_UP"], "operstate": "UP",
     "address": "98:fa:9b:00:00:01", "addr_info": [
         {"family": "inet", "local": "192.168.254.10"}, {"family": "inet6", "local": "2001:4453::10"},
         {"family": "inet6", "local": "fe80::1"}]},
    {"ifindex": 3, "ifname": "wlo1", "flags": ["BROADCAST"], "operstate": "DOWN", "address": "98:fa:9b:00:00:02", "addr_info": []},
    {"ifindex": 4, "ifname": "tailscale0", "flags": ["UP"], "operstate": "UNKNOWN", "addr_info": [
        {"family": "inet", "local": "100.64.0.1"}]}])
TOOLS = {
    ("nmcli", "-t", "-f", "DEVICE,TYPE"): "enp2s0:ethernet\nwlo1:wifi\ntailscale0:tun\nlo:loopback\n",
    ("nmcli", "-t", "-f", "GENERAL,IP4,IP6,DHCP4,DHCP6"): (
        "GENERAL.DEVICE:enp2s0\nGENERAL.CONNECTION:Home cable\nIP4.ADDRESS[1]:192.168.254.10/24\nIP4.GATEWAY:192.168.254.1\n"
        "IP4.DNS[1]:1.1.1.1\nIP4.DNS[2]:9.9.9.9\nIP6.DNS[1]:2606\\:4700\\:4700\\:\\:1111\n"
        "DHCP4.OPTION[1]:dhcp_lease_time = 43200\nDHCP4.OPTION[2]:domain_name_servers = 192.168.254.1\n"),
    ("ip", "-j", "-4", "route", "get"): '[{"dst":"1.1.1.1","gateway":"192.168.254.1","dev":"enp2s0"}]',
    ("ip", "-j", "-6", "route", "get"): '[{"dst":"2606::","gateway":"fe80::9","dev":"enp2s0"}]',
    ("ip", "-j", "addr"): ADDR,
    ("ip", "-j", "neigh"): '[{"dst":"192.168.254.1","dev":"enp2s0","lladdr":"94:83:C4:D1:46:0F","state":["REACHABLE"]}]',
}


def fake_run(table):
    def run(*cmd, timeout=4.0):
        return next((out for key, out in table.items() if cmd[:len(key)] == key), "")
    return run


@pytest.fixture
def tools(monkeypatch):
    def use(table):
        monkeypatch.setattr(linnet, "run", fake_run(table))
        monkeypatch.setattr(linnet, "ping", lambda ip, timeout_ms=1000: 1.0)
        monkeypatch.setattr(linnet, "SYS_NET", linnet.Path("/nonexistent"))
        monkeypatch.setattr(linnet, "RESOLV_FILES", (linnet.Path("/nonexistent/resolv.conf"),))
        monkeypatch.setattr(linnet.shutil, "which", lambda name: "/usr/bin/" + name)
    return use


def test_a_cable_with_dns_typed_in(tools):
    tools(TOOLS)
    s = linnet.snapshot()
    a = s.adapter
    assert s.ok and s.ipv4 and s.ipv6 and a and (a.name, a.kind, a.up) == ("enp2s0", "ethernet", True)
    assert s.gateway == "192.168.254.1" and s.gateway_mac == "94:83:c4:d1:46:0f"
    assert s.dns == ["1.1.1.1", "9.9.9.9", "2606:4700:4700::1111"] and a.dns_manual
    assert s.network_dns == ["192.168.254.1"] == a.dns_dhcp           # what the router hands out is tested
    assert a.ipv6 == ["2001:4453::10"] and a.dns_profile == "Home cable"
    kinds = {x.name: x.kind for x in s.adapters}
    assert kinds == {"enp2s0": "ethernet", "wlo1": "wifi", "tailscale0": "tunnel"}


def test_automatic_dns_is_not_called_manual(tools):
    t = dict(TOOLS)
    key = ("nmcli", "-t", "-f", "GENERAL,IP4,IP6,DHCP4,DHCP6")
    t[key] = "IP4.DNS[1]:192.168.254.1\nDHCP4.OPTION[1]:domain_name_servers = 192.168.254.1\n"
    tools(t)
    s = linnet.snapshot()
    assert s.adapter and not s.adapter.dns_manual and s.network_dns == ["192.168.254.1"]


def test_without_a_route_there_is_no_network(tools):
    tools({k: v for k, v in TOOLS.items() if "route" not in k})
    s = linnet.snapshot()
    assert not s.ok and s.adapter is None and "no" in s.note.lower() and len(s.adapters) == 3


def test_every_tool_missing_or_broken_gives_an_empty_answer_and_no_crash(tools):
    for table in ({}, {k: "garbage {[" for k in TOOLS}, {("ip",): "null"}, {("ip",): '{"a": 1}'}):
        tools(table)
        assert not linnet.snapshot().ok
        assert linnet.wifi_info() == {"detail": "Wi-Fi is not connected."} and linnet.network_names() == {}


def test_split_terse_keeps_escaped_colons():
    assert linnet.split_terse(r"*:My\: net:AA\:BB\:CC\:DD\:EE\:FF:36") == ["*", "My: net", "AA:BB:CC:DD:EE:FF", "36"]
    assert linnet.split_terse("") == [""] and linnet.split_terse("a\\") == ["a\\"]


def test_wifi_details_from_nmcli_and_iw(tools):
    t = {("ip", "-j", "-4", "route", "get"): '[{"dev":"wlo1","gateway":"192.168.68.1"}]',
         ("nmcli", "-t", "-f", "IN-USE,SSID,BSSID,CHAN,FREQ,RATE,SIGNAL"):
             " :Other:11\\:22\\:33\\:44\\:55\\:66:1:2412 MHz:130 Mbit/s:40\n"
             "*:My\\: Wi-Fi:5C\\:E9\\:31\\:90\\:27\\:F9:161:5805 MHz:540 Mbit/s:82\n",
         ("iw", "dev", "wlo1", "link"): "Connected to 5c:e9:31:90:27:f9 (on wlo1)\n\tSSID: My: Wi-Fi\n\tfreq: 5805.0\n"
             "\tsignal: -47 dBm\n\trx bitrate: 1200.9 MBit/s 80MHz HE-MCS 11 HE-NSS 2\n\ttx bitrate: 1080.6 MBit/s 80MHz HE-MCS 10\n",
         ("ip", "-j", "neigh"): '[{"dst":"192.168.68.1","dev":"wlo1","lladdr":"5c:e9:31:90:27:f9"}]'}
    tools(t)
    import unittest.mock as m

    with m.patch.object(linnet, "kind_of", lambda d, nm="": "wifi" if d == "wlo1" else "other"):
        w = linnet.wifi_info()
        assert linnet.network_names() == {"5c:e9:31:90:27:f9": "My: Wi-Fi"}
    assert (w["ssid"], w["signal_quality"], w["channel"], w["band"], w["rssi_dbm"]) == ("My: Wi-Fi", 82, 161, "5 GHz", -47)
    assert w["rx_mbps"] == 1200.9 and "Wi-Fi 6" in w["phy"]


def test_resolved_link_reads_long_lists_and_encryption(tools):
    tools({("resolvectl", "status"): (
        "Link 2 (enp2s0)\n    Current Scopes: DNS LLMNR/IPv4\n         Protocols: +DefaultRoute +LLMNR -mDNS +DNSOverTLS\n"
        "Current DNS Server: 1.1.1.1#one.one.one.one\n       DNS Servers: 1.1.1.1#one.one.one.one 1.0.0.1\n"
        "                    2606:4700:4700::1111\n        DNS Domain: ~.\n")})
    assert linnet.resolved_link("enp2s0") == (["1.1.1.1", "1.0.0.1", "2606:4700:4700::1111"], True)


def test_resolver_files_leave_out_the_stub(tmp_path, monkeypatch):
    a, b = tmp_path / "a", tmp_path / "b"
    a.write_text("nameserver 127.0.0.53\noptions edns0\n")
    b.write_text("# comment\nnameserver 192.168.1.1\nnameserver\nnameserver 192.168.1.1\n")
    monkeypatch.setattr(linnet, "RESOLV_FILES", (a, b))
    assert linnet.resolver_files() == ["192.168.1.1"]


def test_port_53_listeners(tmp_path, monkeypatch):
    head = "  sl  local_address rem_address   st\n"
    rows = {"udp": ["3500007F:0035", "017AA8C0:0035", "0100007F:0035"], "tcp": ["00000000:0035"], "udp6": [], "tcp6": []}
    for name, addrs in rows.items():
        (tmp_path / name).write_text(head + "".join(f"  0: {a} 00000000:0000 {'0A' if 'tcp' in name else '07'} 0\n" for a in addrs))
    real = linnet.Path
    monkeypatch.setattr(linnet, "Path", lambda p: tmp_path if str(p) == "/proc/net" else real(p))
    assert linnet.port53_listeners() == ["0.0.0.0", "127.0.0.1"]        # the stub and the bridge do not count


@pytest.mark.skipif(sys.platform == "win32", reason="Linux only")
def test_the_stub_of_systemd_resolved_is_no_dns_app(monkeypatch):
    ad = winnet.Adapter(1, "x", "enp2s0", "", 6, "ethernet", True, "")
    monkeypatch.setattr(safety, "process_names", lambda: {"tailscaled", "gnome-shell", "systemd-resolve"})
    monkeypatch.setattr(safety, "port53_in_use", lambda: False)
    monkeypatch.setattr(safety, "system_proxy", lambda: "")
    rep = safety.check(winnet.Snapshot(True, ad, [ad], True, False, dns=["127.0.0.53"]))
    assert not rep.local_dns and [f.product for f in rep.findings] == ["Tailscale"]
    rep = safety.check(winnet.Snapshot(True, ad, [ad], True, False, dns=["127.0.0.1"]))
    assert rep.local_dns


@pytest.mark.skipif(sys.platform == "win32", reason="Linux only")
def test_the_watcher_calls_back_after_a_dns_change(tmp_path, monkeypatch):
    f = tmp_path / "resolv.conf"
    f.write_text("nameserver 192.0.2.1\n")
    monkeypatch.setattr(linnet, "RESOLV_FILES", (f,))
    woke, stop = threading.Event(), threading.Event()
    if not linnet.watch(woke.set, stop):
        pytest.skip("this system gives no netlink socket")
    f.write_text("nameserver 192.0.2.1\nnameserver 192.0.2.2\n")
    assert woke.wait(5)
    stop.set()


def test_desktop_settings_are_read_and_survive_missing_tools(monkeypatch):
    answers = {"enable-animations": "false", "text-scaling-factor": "1.25", "high-contrast": "true"}
    monkeypatch.setattr(linuxfx, "_ask", lambda *c: answers.get(c[-1], ""))
    assert not linuxfx.animations_on() and linuxfx.text_scale() == 1.25 and not linuxfx.glass_on()
    for bad in ("", "uint32 3", "-1", "nan"):
        monkeypatch.setattr(linuxfx, "_ask", lambda *c, bad=bad: bad)
        assert linuxfx.animations_on() and linuxfx.text_scale() == 1.0 and linuxfx.glass_on()
    assert linuxfx.settings_commands("wifi", False)[0] == ["gnome-control-center", "wifi"]
    assert linuxfx.settings_commands("wifi", True)[0][0] == "systemsettings" and linuxfx.settings_commands("security", False) == []


def test_every_icon_name_in_the_window_exists_and_a_wrong_one_is_found(tmp_path, monkeypatch):
    import shutil

    from resolvent.gui import app, layoutcheck

    assert layoutcheck.missing_icons() == []
    copy = tmp_path / "qml"
    shutil.copytree(app.QML_DIR, copy)
    (copy / "Bad.qml").write_text('Btn { glyph: "nosuchicon" }\nGlyph { code: x ? "warn" : "alsowrong" }\n', encoding="utf-8")
    monkeypatch.setattr(app, "QML_DIR", copy)
    assert len(layoutcheck.missing_icons()) == 2
