"""'Check what this server supports' against the fake network: all six protocols answer, and a server given
only by address is asked over plain DNS (encrypted DNS needs its name)."""
from __future__ import annotations

import pytest

from resolvent import servercheck
from resolvent.config import load_defaults
from tests.fakenet.servers import HOST

SNI = "dns.fakenet.test"


@pytest.fixture(autouse=True)
def trust_fake_ca(real_certs, monkeypatch):
    monkeypatch.setenv("RESOLVENT_EXTRA_CA", str(real_certs.ca_path))


async def test_every_protocol_is_asked_and_answers(fake_resolver):
    ep = await fake_resolver()
    text = "\n".join([f"udp://{HOST}:{ep.udp}", f"tcp://{HOST}:{ep.tcp}", f"tls://{SNI}:{ep.dot}",
                      f"https://{SNI}:{ep.doh}/dns-query", f"h3://{SNI}:{ep.doh3}/dns-query", f"quic://{SNI}:{ep.doq}"])
    out = await servercheck.check(load_defaults(), text)
    got = {r["protocol"]: r for r in out["results"]}
    assert all(got[p]["ok"] for p in ("udp", "tcp", "dot", "doh", "doh3", "doq")), got
    assert out["host"] == SNI and out["ip"] == HOST


async def test_an_address_alone_is_asked_over_plain_dns_only(fake_resolver):
    ep = await fake_resolver()
    out = await servercheck.check(load_defaults(), f"{HOST}:{ep.udp}")
    got = {r["protocol"]: r for r in out["results"]}
    assert got["udp"]["ok"]
    assert all(got[p].get("skipped") for p in ("dot", "doh", "doh3", "doq"))


async def test_a_server_that_refuses_this_pc_does_not_count_as_supported(fake_resolver):
    """M11 of the 2026-12-09 audit: REFUSED and SERVFAIL are replies, but the server will not resolve for
    this PC, so the protocol cannot be tested."""
    from tests.fakenet.behavior import Behavior

    ep = await fake_resolver(Behavior(servfail_rate=1.0))
    out = await servercheck.check(load_defaults(), f"udp://{HOST}:{ep.udp}")
    got = {r["protocol"]: r for r in out["results"]}
    assert not got["udp"]["ok"] and "SERVFAIL" in got["udp"]["detail"], got["udp"]
    ep = await fake_resolver(Behavior(rate_limit_qps=0))
    out = await servercheck.check(load_defaults(), f"udp://{HOST}:{ep.udp}")
    got = {r["protocol"]: r for r in out["results"]}
    assert not got["udp"]["ok"] and "REFUSED" in got["udp"]["detail"], got["udp"]
