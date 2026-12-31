"""The fake network answers correctly over all six protocols and applies each behavior.

Stage 1 points the engine at these same fake resolvers to check that it classifies every case.
"""

from __future__ import annotations

import ssl
import time
from dataclasses import replace

import dns.asyncquery
import dns.exception
import dns.flags
import dns.message
import dns.query
import dns.rcode
import dns.rdatatype
import pytest

from tests.fakenet import ANSWER_V4, ANSWER_V6, BLOCKED_ZONE, MISSING_ZONE, OK_ZONE, Behavior

HOST = "127.0.0.1"
SNI = "dns.fakenet.test"


def q(name: str, rdtype: str = "A") -> dns.message.QueryMessage:
    return dns.message.make_query(name, rdtype)


def first_address(response: dns.message.Message) -> str:
    return response.answer[0][0].to_text()


def tls_context(ca_path) -> ssl.SSLContext:
    ctx = ssl.create_default_context(cafile=str(ca_path))
    ctx.set_alpn_protocols(["dot"])
    return ctx


async def ask(protocol: str, ep, message, timeout: float = 3.0):
    if protocol == "udp":
        return await dns.asyncquery.udp(message, HOST, timeout=timeout, port=ep.udp)
    if protocol == "tcp":
        return await dns.asyncquery.tcp(message, HOST, timeout=timeout, port=ep.tcp)
    if protocol == "dot":
        return await dns.asyncquery.tls(message, HOST, timeout=timeout, port=ep.dot,
                                        ssl_context=tls_context(ep.ca_path), server_hostname=SNI)
    if protocol == "doh":
        return await dns.asyncquery.https(message, ep.doh_url(), timeout=timeout, verify=str(ep.ca_path),
                                          http_version=dns.query.HTTPVersion.H2)
    if protocol == "doh3":
        return await dns.asyncquery.https(message, ep.doh3_url(), timeout=timeout, verify=str(ep.ca_path),
                                          http_version=dns.query.HTTPVersion.H3)
    if protocol == "doq":
        return await dns.asyncquery.quic(message, HOST, timeout=timeout, port=ep.doq,
                                         verify=str(ep.ca_path), server_hostname=SNI)
    raise ValueError(protocol)


PROTOCOLS = ["udp", "tcp", "dot", "doh", "doh3", "doq"]


@pytest.mark.parametrize("protocol", PROTOCOLS)
async def test_answers_existing_names_over_every_protocol(fake_resolver, protocol):
    ep = await fake_resolver()
    response = await ask(protocol, ep, q("www." + OK_ZONE))
    assert response.rcode() == dns.rcode.NOERROR
    assert first_address(response) == ANSWER_V4
    response6 = await ask(protocol, ep, q("www." + OK_ZONE, "AAAA"))
    assert first_address(response6) == ANSWER_V6


@pytest.mark.parametrize("protocol", PROTOCOLS)
async def test_missing_names_return_nxdomain(fake_resolver, protocol):
    ep = await fake_resolver()
    response = await ask(protocol, ep, q("x7k2q." + MISSING_ZONE))
    assert response.rcode() == dns.rcode.NXDOMAIN


async def test_blocked_names_return_zero_address(fake_resolver):
    ep = await fake_resolver()
    response = await ask("udp", ep, q("ads." + BLOCKED_ZONE))
    assert first_address(response) == "0.0.0.0"


async def test_https_record_is_answered(fake_resolver):
    ep = await fake_resolver()
    response = await ask("udp", ep, q("www." + OK_ZONE, "HTTPS"))
    assert response.answer and response.answer[0].rdtype == dns.rdatatype.HTTPS


@pytest.mark.parametrize("protocol", ["udp", "tcp", "doq"])
async def test_delay_is_applied(fake_resolver, protocol):
    ep = await fake_resolver(Behavior(delay_ms=250))
    start = time.monotonic()
    await ask(protocol, ep, q("a." + OK_ZONE))
    assert time.monotonic() - start >= 0.24


async def test_dropped_queries_time_out(fake_resolver):
    ep = await fake_resolver(Behavior(drop_rate=1.0))
    with pytest.raises(dns.exception.Timeout):
        await ask("udp", ep, q("a." + OK_ZONE), timeout=0.5)


async def test_servfail_is_returned(fake_resolver):
    ep = await fake_resolver(Behavior(servfail_rate=1.0))
    response = await ask("tcp", ep, q("a." + OK_ZONE))
    assert response.rcode() == dns.rcode.SERVFAIL


async def test_rate_limit_refuses_excess_queries(fake_resolver):
    ep = await fake_resolver(Behavior(rate_limit_qps=3))
    codes = [(await ask("udp", ep, q(f"n{i}." + OK_ZONE))).rcode() for i in range(6)]
    assert codes[:3] == [dns.rcode.NOERROR] * 3
    assert dns.rcode.REFUSED in codes[3:]


async def test_missing_name_rewrite_is_detectable(fake_resolver):
    ep = await fake_resolver(Behavior(rewrite_missing_to="198.51.100.77"))
    response = await ask("udp", ep, q("nothere." + MISSING_ZONE))
    assert response.rcode() == dns.rcode.NOERROR
    assert first_address(response) == "198.51.100.77"


async def test_truncated_udp_answer_sets_tc_and_tcp_has_full_answer(fake_resolver):
    ep = await fake_resolver(Behavior(truncate_udp=True))
    udp = await ask("udp", ep, q("big." + OK_ZONE))
    assert udp.flags & dns.flags.TC
    tcp = await ask("tcp", ep, q("big." + OK_ZONE))
    assert first_address(tcp) == ANSWER_V4


@pytest.mark.parametrize("protocol", ["dot", "doh", "doh3", "doq"])
async def test_intercepted_certificate_fails_verification(fake_resolver, interceptor_certs, protocol):
    """A web shield's certificate fails against the real authority but works against its own."""
    ep = await fake_resolver(intercepted=True, interceptor_set=interceptor_certs)
    with pytest.raises(Exception):  # noqa: B017 - each client raises its own TLS error type
        await ask(protocol, ep, q("a." + OK_ZONE), timeout=3.0)
    trusting_interceptor = replace(ep, ca_path=interceptor_certs.ca_path)
    response = await ask(protocol, trusting_interceptor, q("a." + OK_ZONE), timeout=3.0)
    assert first_address(response) == ANSWER_V4


async def test_the_doh_server_takes_another_port_when_the_udp_side_is_in_use(fake_resolver, monkeypatch):
    """DoH and DoH3 share a port number. Another program can hold it for UDP only."""
    import socket

    from tests.fakenet import servers

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as taken:
        taken.bind((HOST, 0))
        ports, real = [taken.getsockname()[1]], servers.free_port
        monkeypatch.setattr(servers, "free_port", lambda kind: ports.pop() if kind == socket.SOCK_STREAM and ports else real(kind))
        t0 = time.monotonic()
        ep = await fake_resolver()
        assert not ports and ep.doh != taken.getsockname()[1]
        assert time.monotonic() - t0 < 10
