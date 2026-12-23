"""What a fake resolver does with each query.

Names under `ok.fakenet.test.` exist. Names under `missing.fakenet.test.` do not exist, and a
fake resolver answers them with NXDOMAIN unless it is set to rewrite missing names.
Names under `blocked.fakenet.test.` are answered like a filtering resolver answers a blocked
name: with 0.0.0.0 and ::.
"""

from __future__ import annotations

import random
import time
from dataclasses import dataclass, field

import dns.flags
import dns.message
import dns.rcode
import dns.rdataclass
import dns.rdatatype
import dns.rrset

OK_ZONE = "ok.fakenet.test."
MISSING_ZONE = "missing.fakenet.test."
BLOCKED_ZONE = "blocked.fakenet.test."
ANSWER_V4 = "203.0.113.10"
ANSWER_V6 = "2001:db8::10"


@dataclass
class Behavior:
    delay_ms: float = 0.0              # added to every answer
    jitter_ms: float = 0.0             # uniform extra delay, 0 to this value
    drop_rate: float = 0.0             # share of queries that get no answer at all
    servfail_rate: float = 0.0         # share of queries answered with SERVFAIL
    rate_limit_qps: int | None = None   # queries per second before the limit applies
    rate_limit_action: str = "refused"     # "refused" or "drop"
    rewrite_missing_to: str | None = None   # answer missing names with this IPv4 address
    in_order: bool = False             # DNS over TLS answers one question after the other
    truncate_udp: bool = False         # set the TC bit on UDP answers, forcing a TCP retry
    ttl: int = 300
    seed: int = 1


@dataclass
class Decision:
    drop: bool
    delay_s: float
    response: bytes | None


@dataclass
class ResolverState:
    behavior: Behavior
    rng: random.Random = field(init=False)
    window_start: float = field(default=0.0)
    window_count: int = field(default=0)
    queries: int = field(default=0)

    def __post_init__(self) -> None:
        self.rng = random.Random(self.behavior.seed)

    def _over_limit(self) -> bool:
        limit = self.behavior.rate_limit_qps
        if limit is None:
            return False
        now = time.monotonic()
        if now - self.window_start >= 1.0:
            self.window_start = now
            self.window_count = 0
        self.window_count += 1
        return self.window_count > limit

    def decide(self, wire: bytes, transport: str) -> Decision:
        """Return what to send back for one query received over `transport`."""
        self.queries += 1
        b = self.behavior
        delay = (b.delay_ms + self.rng.uniform(0.0, b.jitter_ms)) / 1000.0
        try:
            query = dns.message.from_wire(wire)
        except Exception:  # noqa: BLE001 - malformed input gets FORMERR-like silence
            return Decision(True, 0.0, None)

        if self._over_limit():
            if b.rate_limit_action == "drop":
                return Decision(True, 0.0, None)
            return Decision(False, delay, _reply(query, dns.rcode.REFUSED).to_wire())
        if self.rng.random() < b.drop_rate:
            return Decision(True, 0.0, None)
        if self.rng.random() < b.servfail_rate:
            return Decision(False, delay, _reply(query, dns.rcode.SERVFAIL).to_wire())

        response = answer(query, b)
        if transport == "udp" and b.truncate_udp:
            response.flags |= dns.flags.TC
            response.answer = []
        return Decision(False, delay, response.to_wire())


def _reply(query: dns.message.Message, rcode: int) -> dns.message.Message:
    response = dns.message.make_response(query)
    response.flags |= dns.flags.RA
    response.set_rcode(rcode)
    return response


def answer(query: dns.message.Message, b: Behavior) -> dns.message.Message:
    response = _reply(query, dns.rcode.NOERROR)
    if not query.question:
        response.set_rcode(dns.rcode.FORMERR)
        return response
    q = query.question[0]
    name = q.name.to_text().lower()

    def add(rdtype: int, value: str) -> None:
        response.answer.append(dns.rrset.from_text(q.name, b.ttl, dns.rdataclass.IN, rdtype, value))

    if name.endswith(OK_ZONE):
        if q.rdtype == dns.rdatatype.A:
            add(dns.rdatatype.A, ANSWER_V4)
        elif q.rdtype == dns.rdatatype.AAAA:
            add(dns.rdatatype.AAAA, ANSWER_V6)
        elif q.rdtype == dns.rdatatype.HTTPS:
            add(dns.rdatatype.HTTPS, '1 . alpn="h2,h3"')
    elif name.endswith(BLOCKED_ZONE):
        if q.rdtype == dns.rdatatype.A:
            add(dns.rdatatype.A, "0.0.0.0")
        elif q.rdtype == dns.rdatatype.AAAA:
            add(dns.rdatatype.AAAA, "::")
    elif name.endswith(MISSING_ZONE) and b.rewrite_missing_to and q.rdtype == dns.rdatatype.A:
        add(dns.rdatatype.A, b.rewrite_missing_to)
    else:
        response.set_rcode(dns.rcode.NXDOMAIN)
    return response
