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
    assert "port 53 (the usual port)" in ok("1.1.1.1").explain


def test_what_is_refused_and_why():
    bad("[/example.local/]94.140.14.140", "routing rule")
    bad("1.1.1.1 8.8.8.8", "One server per line")
    bad("ftp://1.1.1.1", "not a protocol")
    bad("tls://1.1.1.1", "needs the server's name")
    bad("https://dns.example", "needs a path")
    bad("https://dns.example/dns-query?dns=x", "after '?'")
    bad("tls://dns.example/path", "without a path")
    bad("dns.example", "ambiguous")
    bad("1.1.1.1:99999", "between 1 and 65535")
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
