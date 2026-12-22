"""The engine's transports against the fake network: every protocol, retries, and error classes."""

from __future__ import annotations

import asyncio
import socket

import pytest

from resolvent import transports
from tests.fakenet import ANSWER_V4, ANSWER_V6, MISSING_ZONE, OK_ZONE, Behavior
from tests.fakenet.servers import HOST

SNI = "dns.fakenet.test"


@pytest.fixture(autouse=True)
def trust_fake_ca(real_certs, monkeypatch):
    monkeypatch.setenv("RESOLVENT_EXTRA_CA", str(real_certs.ca_path))


def port_of(ep, protocol: str) -> int:
    return getattr(ep, protocol)


@pytest.mark.parametrize("protocol", ["udp", "tcp", "dot", "doh", "doh3", "doq"])
async def test_every_protocol_answers_and_times(fake_resolver, protocol):
    ep = await fake_resolver()
    t = transports.make(protocol, HOST, port_of(ep, protocol), SNI, "/dns-query", 3.0)
    try:
        await t.open()
        r = await t.query("www." + OK_ZONE)
        assert r.ok, (r.error, r.detail)
        assert r.parsed and r.parsed.answers == [ANSWER_V4]
        assert r.elapsed_ms is not None and r.elapsed_ms >= 0
        r6 = await t.query("www." + OK_ZONE, "AAAA")
        assert r6.ok and r6.parsed and r6.parsed.answers == [ANSWER_V6]
        nx = await t.query("x." + MISSING_ZONE)
        assert nx.ok and nx.parsed and nx.parsed.outcome == "nxdomain"
        fresh = await t.fresh("www." + OK_ZONE)
        assert fresh.ok and (fresh.reconnected or protocol == "udp")
    finally:
        await t.close()


@pytest.mark.parametrize("protocol", ["dot", "doh"])
async def test_reused_connection_is_not_marked_as_reconnect(fake_resolver, protocol):
    ep = await fake_resolver()
    t = transports.make(protocol, HOST, port_of(ep, protocol), SNI, "/dns-query", 3.0)
    try:
        await t.open()
        await t.query("a." + OK_ZONE)
        r = await t.query("b." + OK_ZONE)
        assert r.ok and not r.reconnected
    finally:
        await t.close()


async def test_udp_falls_back_to_tcp_when_truncated(fake_resolver):
    ep = await fake_resolver(Behavior(truncate_udp=True))
    t = transports.UDP(HOST, ep.udp, timeout=3.0)
    t.port = ep.udp
    # the fake serves TCP on another port, so point the fallback there
    orig = transports.TCP.__init__

    def tcp_init(self, ip, port, *a, **kw):
        orig(self, ip, ep.tcp, *a, **kw)

    transports.TCP.__init__ = tcp_init  # type: ignore[method-assign]
    try:
        r = await t.query("www." + OK_ZONE)
    finally:
        transports.TCP.__init__ = orig  # type: ignore[method-assign]
    assert r.ok and r.tc_retry


class _DropFirst(asyncio.DatagramProtocol):
    """Ignores the first copy of each query, answers the second (a lost packet)."""

    def __init__(self):
        self.seen: dict[bytes, int] = {}
        self.transport = None

    def connection_made(self, transport):
        self.transport = transport

    def datagram_received(self, data, addr):
        import dns.message

        key = data[:2]
        self.seen[key] = self.seen.get(key, 0) + 1
        if self.seen[key] == 1:
            return
        q = dns.message.from_wire(data)
        r = dns.message.make_response(q)
        self.transport.sendto(r.to_wire(), addr)


async def test_udp_resends_after_one_second_like_windows():
    loop = asyncio.get_running_loop()
    tr, proto = await loop.create_datagram_endpoint(_DropFirst, local_addr=(HOST, 0))
    port = tr.get_extra_info("sockname")[1]
    try:
        t = transports.UDP(HOST, port, timeout=3.0, retry_s=0.3)
        r = await t.query("www." + OK_ZONE)
        assert r.ok
        assert r.extra.get("resent") is True
        assert r.elapsed_ms is not None and r.elapsed_ms >= 300   # timed from the first send
    finally:
        tr.close()


async def test_udp_without_answer_times_out_at_the_limit():
    loop = asyncio.get_running_loop()
    tr, _ = await loop.create_datagram_endpoint(asyncio.DatagramProtocol, local_addr=(HOST, 0))
    port = tr.get_extra_info("sockname")[1]
    try:
        t = transports.UDP(HOST, port, timeout=0.6, retry_s=0.2)
        t0 = loop.time()
        r = await t.query("www." + OK_ZONE)
        assert not r.ok and r.error == "timeout"
        assert 0.5 <= loop.time() - t0 < 1.5
    finally:
        tr.close()


async def test_closed_tcp_port_is_refused():
    with socket.socket() as s:
        s.bind((HOST, 0))
        port = s.getsockname()[1]
    # Windows retries a refused connection twice, 0.5 s apart, before it reports the refusal (about 2 s).
    r = await transports.TCP(HOST, port, timeout=5.0).query("www." + OK_ZONE)
    assert not r.ok and r.error == "refused"


async def test_untrusted_certificate_is_a_tls_failure(fake_resolver, interceptor_certs, monkeypatch):
    ep = await fake_resolver(intercepted=True, interceptor_set=interceptor_certs)
    t = transports.DoT(HOST, ep.dot, host=SNI, timeout=3.0)
    r = await t.query("www." + OK_ZONE)
    assert not r.ok and r.error == "tls"


def test_hostport_brackets_ipv6():
    assert transports.hostport("1.1.1.1", 443) == "1.1.1.1:443"
    assert transports.hostport("2606:4700:4700::1111", 443) == "[2606:4700:4700::1111]:443"


def test_windows_error_codes_are_classified():
    def err(code: int) -> OSError:
        e = OSError(0, "x")
        e.winerror = code  # type: ignore[attr-defined]
        return e

    assert transports.classify_exc(err(10051))[0] == "unreachable"
    assert transports.classify_exc(err(1225))[0] == "refused"
    assert transports.classify_exc(err(121))[0] == "timeout"
    assert transports.classify_exc(err(64))[0] == "eof"
    assert transports.classify_exc(err(10049))[0] == "no-route"


@pytest.mark.parametrize("protocol", ["dot", "doh", "doh3", "doq"])
async def test_reused_connection_survives_idle_gaps(fake_resolver, protocol):
    """dnspython 2.9's HTTP/3 client lost every second answer after a short pause. The engine must not."""
    ep = await fake_resolver()
    t = transports.make(protocol, HOST, port_of(ep, protocol), SNI, "/dns-query", 1.5)
    try:
        await t.open()
        results = []
        for i in range(5):
            await asyncio.sleep(0.3)
            r = await t.query(f"n{i}." + OK_ZONE)
            results.append((r.ok, r.error, r.reconnected))
        assert results == [(True, "", False)] * 5
    finally:
        await t.close()


async def test_a_transport_call_that_never_ends_cannot_hang_a_test():
    """Found on the Windows runner: a test hung until pytest's limit. Every transport call in the runner now
    has a hard limit, and closing a connection waits at most 3 s."""
    import asyncio
    from types import MethodType, SimpleNamespace

    from resolvent import runner

    fake = SimpleNamespace(budget=SimpleNamespace(query_timeout_s=0.1))
    fake._hard_limit = MethodType(runner.Runner._hard_limit, fake)
    bounded = MethodType(runner.Runner._bounded, fake)
    close = MethodType(runner.Runner._close, fake)

    async def forever():
        await asyncio.Event().wait()

    t0 = asyncio.get_running_loop().time()
    r = await bounded(forever())
    assert not r.ok and r.error == "timeout"
    stuck = SimpleNamespace(transport=SimpleNamespace(close=forever))
    await asyncio.wait_for(close(stuck), 5.0)      # returns after 3 s instead of never
    assert asyncio.get_running_loop().time() - t0 < 10


@pytest.mark.parametrize("protocol", ["udp", "tcp", "dot", "doh", "doh3", "doq"])
async def test_eight_lookups_at_once_are_answered_and_timed_each_on_its_own(fake_resolver, protocol):
    ep = await fake_resolver(Behavior(delay_ms=60.0))
    t = transports.make(protocol, HOST, port_of(ep, protocol), SNI, "/dns-query", 3.0)
    try:
        await t.open()
        await t.query("warm." + OK_ZONE)
        assert t.parallel
        rs = await asyncio.gather(*(t.query(f"n{i}." + OK_ZONE) for i in range(8)))
        assert all(r.ok for r in rs), [(r.error, r.detail) for r in rs]
        assert protocol == "tcp" or not any(r.reconnected for r in rs)
        # one after the other would take 480 ms for the last one
        assert max(r.elapsed_ms for r in rs) < 240
    finally:
        await t.close()


@pytest.mark.parametrize("protocol", ["dot", "doh", "doh3", "doq"])
async def test_lookups_sent_together_after_a_closed_connection_share_one_new_connection(fake_resolver, protocol):
    ep = await fake_resolver()
    t = transports.make(protocol, HOST, port_of(ep, protocol), SNI, "/dns-query", 3.0)
    try:
        await t.open()
        await t.query("a." + OK_ZONE)
        await t.close()
        rs = await asyncio.gather(*(t.query(f"n{i}." + OK_ZONE) for i in range(8)))
        assert all(r.ok for r in rs), [(r.error, r.detail) for r in rs]
        assert any(r.reconnected for r in rs)       # their time includes the new connection, so they are marked
        assert (await t.query("b." + OK_ZONE)).reconnected is False
    finally:
        await t.close()


async def test_a_dot_server_that_answers_in_turn_shows_its_waiting_time(fake_resolver):
    ep = await fake_resolver(Behavior(delay_ms=30.0, in_order=True))
    t = transports.make("dot", HOST, ep.dot, SNI, "", 3.0)
    try:
        await t.open()
        rs = await asyncio.gather(*(t.query(f"n{i}." + OK_ZONE) for i in range(8)))
        assert all(r.ok for r in rs)
        assert max(r.elapsed_ms for r in rs) > 200
    finally:
        await t.close()
