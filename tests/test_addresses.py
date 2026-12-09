"""The server address lines of the resolver editor: what each accepted form means, and the errors."""
from __future__ import annotations

import base64

from resolvent import addresses as A


def ok(text):
    line = A.parse_line(text)
    assert not line.error, (text, line.error)
    return line


def bad(text, words):
    line = A.parse_line(text)
    assert line.error and words in line.error, (text, line.error)


def test_every_accepted_form():
    assert (ok("94.140.14.140").protocols, ok("94.140.14.140").port) == (["udp", "tcp"], 0)
    assert ok("2a10:50c0::1:ff").ip == "2a10:50c0::1:ff"
    assert (ok("94.140.14.140:5353").port, ok("[2a10:50c0::1:ff]:53").ip) == (5353, "2a10:50c0::1:ff")
    assert ok("udp://94.140.14.140").protocols == ["udp"] and ok("tcp://[2a10:50c0::1:ff]:53").protocols == ["tcp"]
    by_name = ok("udp://unfiltered.adguard-dns.com")
    assert (by_name.host, by_name.ip) == ("unfiltered.adguard-dns.com", "") and "looks" in by_name.explain
    assert ok("tls://unfiltered.adguard-dns.com").protocols == ["dot"]
    doh = ok("https://unfiltered.adguard-dns.com/dns-query")
    assert (doh.protocols, doh.path) == (["doh"], "/dns-query")
    assert ok("https://freedns.controld.com/p0").path == "/p0"          # any path is DoH: the scheme decides
    assert ok("h3://unfiltered.adguard-dns.com/dns-query").protocols == ["doh3"]
    assert ok("quic://unfiltered.adguard-dns.com:784").port == 784
    assert A.parse_line("# my servers").kind == "comment" and A.parse_line("   ").kind == "blank"
    assert "port 53 (standard)" in ok("1.1.1.1").explain


def test_what_is_refused_and_why():
    bad("[/example.local/]94.140.14.140", "routing rule")
    bad("1.1.1.1 8.8.8.8", "one server per line")
    bad("ftp://1.1.1.1", "cannot test ftp://")
    bad("tls://1.1.1.1", "server's hostname instead of")
    bad("https://dns.example", "Add the path")
    bad("https://dns.example/dns-query?dns=x", "after ? or #")
    bad("tls://dns.example/path", "Remove the path")
    bad("dns.example", "Add the protocol")
    bad("1.1.1.1:99999", "from 1 to 65535")
    bad("999.1.1.1", "neither an IP address")
    bad("[2a10::1:53", "closing bracket")


def stamp(kind, *fields, props=0):
    out = bytes([kind]) + props.to_bytes(8, "little")
    for f in fields:
        out += f
    return "sdns://" + base64.urlsafe_b64encode(out).decode().rstrip("=")


def lp(s):
    b = s.encode()
    return bytes([len(b)]) + b


def test_dns_stamps():
    plain = ok(stamp(0x00, lp("9.9.9.9")))
    assert (plain.protocols, plain.ip) == (["udp", "tcp"], "9.9.9.9")
    doh = ok(stamp(0x02, lp("1.1.1.1"), bytes([0]), lp("cloudflare-dns.com"), lp("/dns-query")))
    assert (doh.protocols, doh.ip, doh.host, doh.port, doh.path) == (["doh"], "1.1.1.1", "cloudflare-dns.com", 443, "/dns-query")
    dot = ok(stamp(0x03, lp(""), bytes([0]), lp("dns.quad9.net:853")))
    assert (dot.protocols, dot.host, dot.port) == (["dot"], "dns.quad9.net", 853)
    bad(stamp(0x01, lp("1.2.3.4"), lp("x" * 32), lp("2.dnscrypt-cert.example")), "DNSCrypt")
    bad(stamp(0x81, lp("1.2.3.4:443")), "relay")
    bad("sdns://!!!", "not valid base64")


def test_lines_become_endpoints_and_back():
    lines = A.parse_text("# Quad9\n9.9.9.9\n149.112.112.112\ntls://dns.quad9.net\nhttps://dns.quad9.net/dns-query\n")
    eps = A.to_endpoints(lines)
    assert eps == [{"protocol": "udp", "ips": ["9.9.9.9", "149.112.112.112"]},
                   {"protocol": "tcp", "ips": ["9.9.9.9", "149.112.112.112"]},
                   {"protocol": "dot", "ips": [], "host": "dns.quad9.net"},
                   {"protocol": "doh", "ips": [], "host": "dns.quad9.net", "path": "/dns-query"}]
    back = A.from_endpoints(eps)
    assert A.to_endpoints(A.parse_text(back)) == eps


def test_fixed_addresses_for_server_names():
    rows = A.parse_pins("dns.quad9.net 9.9.9.9, 149.112.112.112\n9.9.9.9 dns.quad9.net\nother.example 1.2.3.4\n"
                        "dns.quad9.net 9.9.9.10\nbad.example nope", ["dns.quad9.net"])
    assert rows[0]["ips"] == ["9.9.9.9", "149.112.112.112"] and not rows[0]["error"]
    assert "Start with the server's hostname" in rows[1]["error"]
    assert "not used" in rows[2]["note"]
    assert "already has a line" in rows[3]["error"] and "not an IP" in rows[4]["error"]
    eps = A.to_endpoints(A.parse_text("tls://dns.quad9.net"), A.parse_pins("dns.quad9.net 9.9.9.9"))
    assert eps == [{"protocol": "dot", "ips": ["9.9.9.9"], "host": "dns.quad9.net"}]


def test_every_built_in_resolver_opens_and_saves_unchanged():
    """Copying a built-in resolver into the editor and saving it keeps every endpoint as it was."""
    from resolvent.config import load_defaults

    cfg = load_defaults()
    for r in cfg.resolvers + cfg.hidden:
        eps = [{"protocol": e.protocol, "ips": list(e.ips), **({"host": e.host} if e.host else {}),
                **({"port": e.port} if e.port else {}), **({"path": e.path} if e.protocol in ("doh", "doh3") else {})}
               for e in r.endpoints]
        if r.kind == "network":       # this network's DNS: its addresses come from Windows, it cannot be copied
            continue
        lines, pins = A.from_endpoints(eps), A.pins_from_endpoints(eps)
        parsed = A.parse_text(lines)
        assert not [x.error for x in parsed if x.error], (r.id, lines)
        back = A.to_endpoints(parsed, A.parse_pins(pins))
        key = lambda e: (e["protocol"], e.get("host", ""), e.get("port", 0), e.get("path", ""))  # noqa: E731
        assert {key(e): sorted(e["ips"]) for e in back} == {key(e): sorted(e["ips"]) for e in eps}, r.id
