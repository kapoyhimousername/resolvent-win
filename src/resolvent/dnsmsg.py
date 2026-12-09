"""DNS message building and answer classification."""

from __future__ import annotations

import ipaddress
from dataclasses import dataclass

import dns.flags
import dns.message
import dns.name
import dns.rcode
import dns.rdatatype

SINKHOLES = {"0.0.0.0", "127.0.0.1", "::", "::1"}


def make_query(qname: str, rdtype: str = "A", msg_id: int | None = None) -> dns.message.Message:
    q = dns.message.make_query(qname, rdtype, use_edns=0, payload=1232)
    q.flags |= dns.flags.RD
    if msg_id is not None:
        q.id = msg_id
    return q


@dataclass
class Parsed:
    rcode: str
    answers: list[str]
    min_ttl: int | None
    has_soa: bool
    tc: bool
    ad: bool

    @property
    def outcome(self) -> str:
        if self.rcode == "NOERROR":
            if self.answers:
                if all(a in SINKHOLES for a in self.answers):
                    return "sinkhole"
                return "answer"
            return "nodata"
        if self.rcode == "NXDOMAIN":
            return "nxdomain"
        return self.rcode.lower()


def parse_response(r: dns.message.Message, rdtype: str = "A") -> Parsed:
    want = dns.rdatatype.from_text(rdtype)
    ips: list[str] = []
    ttls: list[int] = []
    for rrset in r.answer:
        ttls.append(rrset.ttl)
        if rrset.rdtype == want:
            for rd in rrset:
                ips.append(rd.to_text())
    has_soa = any(rrs.rdtype == dns.rdatatype.SOA for rrs in r.authority)
    return Parsed(dns.rcode.to_text(r.rcode()), ips, min(ttls) if ttls else None, has_soa,
                  bool(r.flags & dns.flags.TC), bool(r.flags & dns.flags.AD))


def is_public_ipv4(ip: str) -> bool:
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return a.version == 4 and a.is_global


def is_public_ip(ip: str) -> bool:
    """A globally routable IPv4 or IPv6 address (used to pick answer addresses worth connecting to)."""
    try:
        return ipaddress.ip_address(ip).is_global
    except ValueError:
        return False


def family_of(ip: str) -> int:
    """4 or 6, or 0 when the text is not an IP address."""
    try:
        return ipaddress.ip_address(ip).version
    except ValueError:
        return 0
