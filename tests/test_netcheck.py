"""Redirected DNS, blocked protocols and IPv6 that leads nowhere, with a made-up network."""

from __future__ import annotations

import dns.message
import dns.rcode
import dns.rrset
import pytest

from resolvent import config, netcheck, plan, session
from tests.test_engine_run import fake_snapshot


class Net:
    """`answers(ip, name, rdtype)` decides what a query to port 53 gets: None for silence, else a TXT or A text."""

    def __init__(self, monkeypatch, answers=lambda *_: None, blocked=(), refused=(), internet=True):
        async def ask(ip, name, rdtype="A", rdclass="IN", timeout=2.5, retry_s=0.8):
            got = answers(ip, name, rdtype)
            if got is None:
                return None
            r = dns.message.make_response(dns.message.make_query(name, rdtype, rdclass))
            if got in ("SERVFAIL", "NXDOMAIN", "REFUSED"):
                r.set_rcode(dns.rcode.from_text(got))
            elif got:
                r.answer.append(dns.rrset.from_text(name + ".", 60, rdclass, rdtype, f'"{got}"' if rdtype == "TXT" else got))
            return r

        async def attempt(protocol, ip, port, host, timeout):
            fam = "ipv6" if ":" in ip else "ipv4"
            if (protocol, fam) in refused or protocol in refused:
                return "refused"
            return "timeout" if not internet or (protocol, fam) in blocked or protocol in blocked else "ok"

        async def online(family="ipv4", timeout=2.5):
            return internet

        monkeypatch.setattr(netcheck, "_udp_ask", ask)
        monkeypatch.setattr(netcheck, "_try", attempt)
        monkeypatch.setattr(netcheck, "online", online)


def real(ip, name, rdtype):
    """How the real servers answer: their own names, and silence where nothing is."""
    if ip in netcheck.NOWHERE["ipv4"] + netcheck.NOWHERE["ipv6"]:
        return None
    if name == "id.server":
        fam = "ipv6" if ":" in ip else "ipv4"       # as a GitHub computer saw it on 31 December 2026
        return dict(zip(netcheck.IDENTITY[fam], ("msp01", "res721.dfw", "SERVFAIL", "NXDOMAIN"), strict=True))[ip]
    return "2001:db8::7" if rdtype == "AAAA" else "192.0.2.7"


async def test_a_normal_network_is_neither_redirected_nor_blocked(monkeypatch):
    Net(monkeypatch, real)
    c = await netcheck.examine(["udp", "tcp", "dot", "doh", "doh3", "doq"], "both")
    assert not c.any_redirect and not c.blocked and c.internet and len(c.results) == 12


async def test_a_router_that_answers_everything_is_found(monkeypatch):
    Net(monkeypatch, lambda ip, name, t: "192.0.2.7" if t == "A" else "")
    c = await netcheck.examine(["udp"], "ipv4")
    assert c.redirected == {"ipv4": True} and c.redirect_scope == "all" and "no server exists" in c.redirect_detail


async def test_one_answer_out_of_three_is_enough(monkeypatch):
    """Lost packets hide a redirect only when all of them are lost."""
    Net(monkeypatch, lambda ip, n, t: "192.0.2.7" if ip == "203.0.113.1" else real(ip, n, t))
    assert (await netcheck.redirect("ipv4"))[0] == "all"


@pytest.mark.parametrize("same", ["my-router", "REFUSED", "NXDOMAIN", ""])
async def test_a_network_that_redirects_only_known_servers_is_found(monkeypatch, same):
    """One device answers for every provider, whatever it says about its name."""
    def answers(ip, name, t):
        if ip in netcheck.NOWHERE["ipv4"]:
            return None
        return same if name == "id.server" else "192.0.2.7"

    Net(monkeypatch, answers)
    assert (await netcheck.redirect("ipv4"))[0] == "known servers"


@pytest.mark.parametrize("names", [("MNL", "res100.mnl.rrdns.pch.net", "x", "y"), ("REFUSED", "REFUSED", "REFUSED", "res1.sin"),
                                   (None, "res721.dfw", "SERVFAIL", "NXDOMAIN"), (None, None, "SERVFAIL", "SERVFAIL"), (None,) * 4])
async def test_other_names_or_silence_are_no_proof(monkeypatch, names):
    """The providers may change their answers, and a server may be out of reach. Neither means a redirect."""
    def answers(ip, name, t):
        if name == "id.server":
            return names[netcheck.IDENTITY["ipv4"].index(ip)]
        return real(ip, name, t)

    Net(monkeypatch, answers)
    assert (await netcheck.redirect("ipv4"))[0] == ""


async def test_only_ipv6_is_redirected(monkeypatch):
    Net(monkeypatch, lambda ip, n, t: "192.0.2.7" if ":" in ip and t == "A" else real(ip, n, t))
    c = await netcheck.examine(["udp"], "both")
    assert c.redirected == {"ipv4": False, "ipv6": True} and c.any_redirect


async def test_refused_and_silently_dropped_protocols_are_named(monkeypatch):
    Net(monkeypatch, real, blocked=("doq", ("doh3", "ipv6")), refused=("dot",))
    c = await netcheck.examine(["udp", "dot", "doh", "doh3", "doq"], "both")
    assert "refuses DoT" in c.blocked["dot"] and "does not let through DoQ" in c.blocked["doq"]
    assert c.blocked["doh3/ipv6"].endswith("over IPv6.") and "doh3" not in c.blocked and "doh" not in c.blocked


async def test_without_internet_nothing_is_called_blocked(monkeypatch):
    Net(monkeypatch, lambda *_: None, internet=False)
    c = await netcheck.examine(["udp", "doh"], "ipv4")
    assert not c.internet and not c.blocked
    with pytest.raises(netcheck.NoInternet, match="cannot be reached"):
        await session.prepare(config.load_defaults(), "quick", plan.Choices(["cloudflare"], ["udp"], "ipv4", "household"),
                              None, fake_snapshot())


async def test_ipv6_counts_only_when_a_lookup_or_a_connection_works(monkeypatch):
    Net(monkeypatch, real)
    assert await netcheck.ipv6_works()
    Net(monkeypatch, lambda *_: None, internet=False)
    assert not await netcheck.ipv6_works()
    Net(monkeypatch, lambda *_: None, internet=True)          # port 53 blocked, IPv6 itself works
    assert await netcheck.ipv6_works()


async def test_the_networks_own_dns_stays_in_the_test_when_public_dns_is_redirected_or_blocked(monkeypatch):
    cfg = config.load_defaults()
    ids = [r.id for r in cfg.resolvers if r.kind == "network"] + ["cloudflare"]
    Net(monkeypatch, lambda ip, name, t: "192.0.2.7" if t == "A" else "")
    choices = plan.Choices(ids, ["udp", "doh"], "ipv4", "household")
    p = await session.prepare(cfg, "quick", choices, None, fake_snapshot())
    kinds = {(u.kind, u.protocol) for u in p.plan.units}
    assert ("network", "udp") in kinds and ("public", "udp") not in kinds and ("public", "doh") in kinds
    assert any("DNS app" in s.reason for s in p.plan.skipped)
    assert p.meta["checks"]["redirected"] is True
    Net(monkeypatch, real, blocked=("udp",))
    p = await session.prepare(cfg, "quick", choices, None, fake_snapshot())
    kinds = {(u.kind, u.protocol) for u in p.plan.units}
    assert ("network", "udp") in kinds and ("public", "udp") not in kinds


def test_redirected_ipv6_does_not_remove_ipv4():
    cfg = config.load_defaults()
    pl = plan.build(cfg, cfg.profiles["quick"], plan.Choices(["cloudflare"], ["udp"], "both", "household"),
                    network_dns=[], bootstrap={}, blocked={"udp/ipv6": "blocked here"}, seed=1)
    assert {u.family for u in pl.units} == {4} and any(s.reason == "blocked here" for s in pl.skipped)
    n = len(pl.units)
    pl2 = plan.without(cfg, cfg.profiles["quick"], pl, "household", lambda u: "gone" if u is pl.units[0] else "")
    assert len(pl2.units) == n - 1 and all(len(rnd) == n - 1 for rnd in pl2.rounds) and pl2.estimate["units"] == n - 1
