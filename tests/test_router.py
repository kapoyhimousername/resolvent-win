"""The hidden section for the owner's router: settings read from real output, a made-up router over real SSH, and the
faults that can happen (another device, wrong passwords, a restart, a lost connection, damaged files)."""

from __future__ import annotations

import asyncio
import hashlib
import json
import time
from datetime import datetime

import pytest

from resolvent import config, netcheck, networks, plan, session, winnet
from resolvent.engine.main import Engine
from resolvent.router import facts, gate, guard, link, overlay, schedule, section, vault
from tests.fakenet import MISSING_ZONE, Behavior
from tests.fakenet.servers import HOST
from tests.test_engine_run import SNI, fake_config, isolated  # noqa: F401  (a fixture)

CRONTAB = """1 18 * * * uci set sqm.@queue[0].download='250000'; uci commit sqm; /etc/init.d/sqm restart >/dev/null 2>&1
1 23 * * * uci set sqm.@queue[0].download='340000'; uci commit sqm; /etc/init.d/sqm restart >/dev/null 2>&1
5 5 1,15 * * [ "$(cut -d. -f1 /proc/uptime)" -gt 3600 ] && /sbin/reboot
*/3 * * * * /root/wan_watchdog.sh >/dev/null 2>&1
"""
UCI = """smartdns.@smartdns[0]=smartdns
smartdns.@smartdns[0].enabled='1'
smartdns.@smartdns[0].port='{port}'
smartdns.@server[0]=server
smartdns.@server[0].name='AliDNS'
smartdns.@server[0].ip='https://223.5.5.5/dns-query'
smartdns.@server[0].type='https'
smartdns.@server[0].host_name='dns.alidns.com'
smartdns.@server[1]=server
smartdns.@server[1].name='ControlD'
smartdns.@server[1].ip='https://76.76.2.11/p0'
smartdns.@server[1].type='https'
smartdns.@server[1].host_name='freedns.controld.com'
smartdns.@server[2]=server
smartdns.@server[2].name='OpenDNS_Sandbox'
smartdns.@server[2].ip='https://sandbox.opendns.com/dns-query'
smartdns.@server[2].type='https'
smartdns.@server[2].addition_arg='-host-ip 208.67.220.2'
smartdns.@server[3]=server
smartdns.@server[3].enabled='0'
smartdns.@server[3].name='Off'
smartdns.@server[3].ip='https://9.9.9.9/dns-query'
smartdns.@server[4]=server
smartdns.@server[4].name='Plain'
smartdns.@server[4].ip='8.8.8.8'
"""


def output(port=5335, web=8080, uci=UCI, cron=CRONTAB) -> str:
    return (f"@@model\nGL.iNet GL-MT6000\n@@system\nOpenWrt 24.10.8 r29233\n@@adguard\nAdGuard Home, version v0.107.78\n"
            f"@@smartdns\nsmartdns - 1.2026.08.05-1\n@@smartdns_uci\n{uci.replace('{port}', str(port))}@@crontab\n{cron}"
            f"@@sqm\n340000\n300000\n@@adguard_yaml\n  address: 0.0.0.0:{web}\n  port: 53\n")


def state_output(uptime=162006.2, outage="no", agh="100", sdns="200", dnsm="301 300", speed="340000") -> str:
    return f"@@uptime\n{uptime}\n@@outage\n{outage}\n@@agh\n{agh}\n@@sdns\n{sdns}\n@@dnsm\n{dnsm}\n@@epoch\n1798700000\n@@download\n{speed}\n"


# ---------------------------------------------------------------- the router's settings

def test_both_ways_to_write_an_upstream_are_read_and_the_rest_is_named():
    f = facts.parse(output())
    assert [(u.name, u.ip, u.host, u.path) for u in f.upstreams] == [
        ("AliDNS", "223.5.5.5", "dns.alidns.com", "/dns-query"), ("ControlD", "76.76.2.11", "freedns.controld.com", "/p0"),
        ("OpenDNS_Sandbox", "208.67.220.2", "sandbox.opendns.com", "/dns-query")]
    assert f.unread == ["server Plain"]                     # "Off" is turned off on purpose
    assert (f.smartdns_port, f.adguard_web_port, f.adguard_dns_port) == (5335, 8080, 53)
    assert (f.adguard, f.smartdns, f.download, f.upload) == ("0.107.78", "1.2026.08.05-1", "340000", "300000")
    assert [e.kind for e in f.events] == ["speed", "speed", "reboot"]
    assert section.facts_from(json.loads(json.dumps(f.to_dict()))) == f


@pytest.mark.parametrize("text", ["", "garbage", "@@smartdns_uci\n", output(uci="smartdns.@smartdns[0]=smartdns\n"),
                                  output(uci=UCI.replace("enabled='1'", "enabled='0'", 1)),
                                  output(uci="smartdns.a=smartdns\nsmartdns.a.port='5335'\n")])
def test_settings_that_cannot_be_read_give_a_reason_and_no_crash(text):
    with pytest.raises(facts.FactsError):
        facts.parse(text)


@pytest.mark.parametrize("opts", [{"ip": "https://1.1.1.1/dns-query"}, {"ip": "https://dns.example/dns-query"}, {"ip": "https://"},
                                  {"ip": "tls://1.1.1.1", "host_name": "x"}, {"ip": "https://1.1.1.1:99999/", "host_name": "x"}, {},
                                  {"ip": "https://dns.example/", "addition_arg": "-host-ip nonsense"}])
def test_an_upstream_without_an_address_or_a_name_is_left_out(opts):
    assert facts.upstream(opts) is None


def test_the_state_of_the_router_and_what_restarted():
    a, b = facts.parse_state(state_output()), facts.parse_state(state_output(sdns="201", dnsm="300 301"))
    assert a.restarted(a) == [] and b.restarted(a) == ["SmartDNS"] and not a.outage
    for bad in ("", "@@uptime\nx\n", state_output().replace("@@epoch\n1798700000\n", "")):
        with pytest.raises(facts.FactsError):
            facts.parse_state(bad)
    assert guard.not_ready(a) == "" and "internet is down" in guard.not_ready(facts.parse_state(state_output(outage="yes")))
    assert "SmartDNS does not run" in guard.not_ready(facts.parse_state(state_output(sdns="")))
    assert "started 5 min ago" in guard.not_ready(facts.parse_state(state_output(uptime=300)))


# ---------------------------------------------------------------- the schedule

def test_the_schedule_of_the_router():
    events, unread = schedule.from_crontab(CRONTAB + "# comment\n61 1 * * * /sbin/reboot\nnonsense\n")
    assert len(events) == 3 and len(unread) == 2
    hit = schedule.now_in(events, datetime(2027, 1, 4, 17, 59))
    assert hit and hit[0].kind == "speed" and hit[1] == datetime(2027, 1, 4, 18, 6)
    assert schedule.now_in(events, datetime(2027, 1, 4, 17, 57)) is None
    assert schedule.now_in(events, datetime(2027, 1, 15, 5, 1)) and not schedule.now_in(events, datetime(2027, 1, 14, 5, 1))


def test_the_power_cut_of_the_modem():
    ev = schedule.modem_event(["4:28", "4:40"])
    assert ev and [bool(schedule.now_in([ev], datetime(2027, 1, 4, 4, m))) for m in (27, 28, 40, 41)] == [False, True, True, False]
    night = schedule.modem_event(["23:50", "0:10"])         # past midnight
    assert night and schedule.now_in([night], datetime(2027, 1, 5, 0, 5))
    assert schedule.modem_event(["", ""]) is None
    for bad in (["4:28", ""], ["4:28", "4:28"], ["25:00", "26:00"], ["4", "5"], ["1:00", "9:00"]):
        with pytest.raises(schedule.ScheduleError):
            schedule.modem_event(bad)


@pytest.mark.parametrize("cron,when,fires", [
    ("*/15 * * * *", datetime(2027, 1, 1, 3, 45), True), ("*/15 * * * *", datetime(2027, 1, 1, 3, 46), False),
    ("0 9 * * sun", datetime(2027, 1, 3, 9, 0), True), ("0 9 * * 7", datetime(2027, 1, 3, 9, 0), True),
    ("0 9 1 * mon", datetime(2027, 1, 4, 9, 0), True), ("0 9 1 * mon", datetime(2027, 1, 1, 9, 0), True),
    ("0 9 1 * mon", datetime(2027, 1, 5, 9, 0), False), ("0 9 * feb *", datetime(2027, 1, 5, 9, 0), False),
    ("10-20/5 9 * * *", datetime(2027, 1, 5, 9, 15), True), ("5/20 9 * * *", datetime(2027, 1, 5, 9, 45), True)])
def test_cron_fields(cron, when, fires):
    assert schedule.Event("x", "x", cron, 0, 0).fires(when) is fires


# ---------------------------------------------------------------- the catalog of this network

def test_the_catalog_holds_the_upstreams_in_use_and_only_a_lookups():
    raw, _ = config.load_raw()
    before = json.dumps(raw, sort_keys=True)
    f = facts.parse(output())
    f.upstreams.append(facts.Upstream("Mine", "203.0.113.5", "dns.mine.example", "/q"))
    cfg = config.parse(overlay.apply(raw, f, "192.168.254.1"))
    assert json.dumps(raw, sort_keys=True) == before             # the built-in catalog stays as it is
    dev, = cfg.devices
    assert dev.selection == "race" and dev.slots == 4 and "upstream-mine@203.0.113.5/doh" in dev.current
    for spec in dev.current:
        rid, _, rest = spec.partition("@")
        r = cfg.resolver(rid)
        doh = next(e for e in r.endpoints if e.protocol == "doh" and e.ips and e.ips[0] == rest.split("/")[0])
        assert r.default and doh.host
    pl = plan.build(cfg, cfg.profiles["quick"], plan.Choices([r.id for r in cfg.resolvers if r.default], ["udp", "doh"], "ipv4",
                    "household"), network_dns=["192.168.254.1"], bootstrap={}, blocked={}, seed=3)
    assert {t.rdtype for rnd in pl.rounds for ts in rnd.values() for t in ts} == {"A"}
    assert {u.uid for u in pl.units if u.kind == "router"} == {"router-smartdns@192.168.254.1#5335/udp"}
    assert set(dev.current) <= {u.uid for u in pl.units}         # so the race can judge the servers in use


# ---------------------------------------------------------------- the PIN and the passwords

def test_the_gate_opens_only_with_its_pin_and_slows_down_guessing(monkeypatch):
    monkeypatch.setattr(gate, "digest", lambda pin, salt=b"": hashlib.sha256(pin.encode()).digest())
    g = gate.Gate(hashlib.sha256(b"9").digest())
    assert not g.enter("") and not g.enter("abc") and not g.open
    assert not g.enter("8") and g.wait_s() > 0
    assert not g.enter("9") and not g.open                       # right, but too early
    g.next_try = time.monotonic() - 1
    assert g.enter("9") and g.open and g.wait_s() == 0


def test_the_pin_itself_stands_nowhere_in_the_repository():
    """The code holds a hash. Every run of 6 digits in the files of the section and its tests is tried against it."""
    import re
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    files = [*(root / "src/resolvent/router").glob("*.py"), Path(__file__), root / "docs/router-test.md"]
    for number in {m for f in files for m in re.findall(r"(?<![0-9a-fA-F])\d{6}(?![0-9a-fA-F])", f.read_text(encoding="utf-8"))}:
        assert gate.digest(number) != gate.HASH, "a file holds the PIN"


class Store:
    data: dict = {}

    def get_password(self, s, k):
        return self.data.get((s, k))

    def set_password(self, s, k, v):
        self.data[s, k] = v

    def delete_password(self, s, k):
        del self.data[s, k]


@pytest.fixture
def store(monkeypatch):
    st = Store()
    st.data = {}
    monkeypatch.setattr(vault, "_backend", lambda: st)
    return st


def test_passwords_go_to_the_store_of_the_system_and_leave_it(store, monkeypatch):
    v = vault.Vault()
    assert v.put("ssh", "a", keep=True) and vault.Vault().get("ssh") == "a"
    assert not v.put("ssh", "b", keep=False) and v.get("ssh") == "b" and vault.Vault().get("ssh") == ""
    v.put("adguard", "c", keep=True)
    v.forget()
    assert store.data == {} and v.get("adguard") == ""

    def broken():
        raise vault.StoreError("locked")

    monkeypatch.setattr(vault, "_backend", broken)
    w = vault.Vault()
    assert not w.put("ssh", "d", keep=True) and w.get("ssh") == "d" and "until Resolvent closes" in w.note
    w.forget()
    assert w.get("ssh") == ""


@pytest.mark.parametrize("text", ["", "{", "[]", '{"host": 5}', '{"host": "1.1.1.1", "user": "root", "fingerprints": []}'])
def test_a_damaged_setup_file_counts_as_no_setup(tmp_path, monkeypatch, text):
    monkeypatch.setenv("RESOLVENT_HOME", str(tmp_path))
    vault.folder().mkdir(parents=True)
    (vault.folder() / "setup.json").write_text(text)
    assert vault.load_setup() == {}


# ---------------------------------------------------------------- the guard

class FakeRunner:
    def __init__(self):
        self.waiting_for: dict = {}
        self.stop, self.reasons = False, []

    def hold_for(self, key, why):
        self.waiting_for[key] = why

    def release(self, key):
        self.waiting_for.pop(key, None)

    def request_stop(self, why):
        self.stop = True
        self.reasons.append(why)


class FakeLink:
    def __init__(self, answers):
        self.answers = answers

    async def state(self):
        a = self.answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return facts.parse_state(a)


async def test_the_guard_waits_for_the_router_and_goes_on():
    r = FakeRunner()
    first = facts.parse_state(state_output(uptime=5000))
    g = guard.Guard(FakeLink([link.LinkError("gone"), link.LinkError("gone"), state_output(uptime=100, agh="5", sdns="6"),
                              state_output(uptime=700, agh="5", sdns="6"), state_output(uptime=760, agh="5", sdns="7"),
                              state_output(uptime=820, agh="5", sdns="7", speed="250000"), state_output(uptime=880, agh="5", sdns="7", speed="250000"),
                              link.WrongKey("Another device answers at this address.")]), [], r, first)
    await g.check_router()
    assert not r.waiting_for                    # one lost answer is no reason
    await g.check_router()
    assert "gone" in r.waiting_for["router"]
    await g.check_router()
    assert "started 2 min ago" in r.waiting_for["router"]
    await g.check_router()
    assert not r.waiting_for                    # after the restart everything has a new number, which is no news
    await g.check_router()
    assert "SmartDNS restarted" in r.waiting_for.pop("service")
    await g.check_router()
    assert "speed limit changed" in r.waiting_for.pop("service")
    await g.check_router()
    assert not r.waiting_for
    await g.check_router()
    assert r.stop and "Another device" in r.reasons[0]


def test_the_guard_waits_at_the_times_of_the_schedule():
    r, now = FakeRunner(), [datetime(2027, 1, 4, 17, 50)]
    g = guard.Guard(FakeLink([]), schedule.from_crontab(CRONTAB)[0], r, None, lambda: now[0])
    g.check_schedule()
    assert not r.waiting_for
    now[0] = datetime(2027, 1, 4, 17, 58)
    g.check_schedule()
    assert "until 6:06 PM" in r.waiting_for["schedule"]
    now[0] = datetime(2027, 1, 4, 18, 7)
    g.check_schedule()
    assert not r.waiting_for


# ---------------------------------------------------------------- the whole section against a made-up router

class Router:
    """SSH and AdGuard Home's web interface on this PC."""
    user, ssh_password, agh_password = "root", "right-ssh", "right-agh"

    def __init__(self):
        self.commands, self.ssh_tries, self.agh_tries, self.names = [], [], [], []
        self.dns_port = 5335

    async def start(self):
        import asyncssh

        me = self

        class Server(asyncssh.SSHServer):
            def begin_auth(self, username):
                return True

            def password_auth_supported(self):
                return True

            def validate_password(self, username, password):
                me.ssh_tries.append(password)
                return username == me.user and password == me.ssh_password

        async def process(p):
            me.commands.append(p.command)
            p.stdout.write(state_output() if "@@uptime" in p.command else output(me.dns_port, me.web))
            p.exit(0)

        self.key = asyncssh.generate_private_key("ssh-ed25519")
        self.http = await asyncio.start_server(self.serve, "127.0.0.1", 0)
        self.web = self.http.sockets[0].getsockname()[1]
        self.ssh = await asyncssh.create_server(Server, "127.0.0.1", 0, server_host_keys=[self.key], process_factory=process)
        self.port = self.ssh.sockets[0].getsockname()[1]
        return self

    async def serve(self, reader, writer):
        import base64

        head = (await reader.readuntil(b"\r\n\r\n")).decode()
        path = head.split()[1]
        auth = next((x.split()[-1] for x in head.splitlines() if x.lower().startswith("authorization")), "")
        ok = base64.b64decode(auth).decode() == f"admin:{self.agh_password}" if auth else False
        self.agh_tries.append(ok)
        if not ok:
            body, code = {}, "401 Unauthorized"
        elif path.startswith("/control/querylog"):
            older = "older_than" in path
            body, code = {"data": [] if older else [
                {"question": {"name": n}, "elapsedMs": "12.5", "cached": False} for n in self.names] + [{"question": None}, "junk"],
                "oldest": "" if older else "2027-01-01T00:00:00Z"}, "200 OK"
        else:
            body, code = {"version": "v0.107.78", "protection_enabled": True}, "200 OK"
        data = json.dumps(body).encode()
        writer.write(f"HTTP/1.1 {code}\r\nContent-Length: {len(data)}\r\nConnection: close\r\n\r\n".encode() + data)
        await writer.drain()
        writer.close()

    async def stop(self):
        self.ssh.close()
        self.http.close()


class Conn:
    def __init__(self):
        self.sent = []

    def send_bytes(self, b):
        self.sent.append(json.loads(b))


@pytest.fixture
async def router(monkeypatch, store):
    r = await Router().start()
    monkeypatch.setattr(link, "PORT", r.port)
    monkeypatch.setattr(section, "FRESH_S", 0.0)
    monkeypatch.setattr(gate, "HASH", b"")
    monkeypatch.setattr(gate, "digest", lambda pin, salt=b"": hashlib.sha256(pin.encode()).digest())
    monkeypatch.setattr(section.safety, "check", lambda snap: section.safety.SafetyReport())

    async def examined(protocols, family):
        return netcheck.Checks(blocked={"doq": "This network refuses DoQ on UDP port 853."} if "doq" in protocols else {})

    monkeypatch.setattr(section.netcheck, "examine", examined)
    yield r
    config.OVERLAYS.pop("router", None)
    await r.stop()


def new_engine() -> Engine:
    e = Engine.__new__(Engine)
    e.cfgs, e.session, e.run_task, e.network, e.sent = {}, None, None, None, []
    ad = winnet.Adapter(0, "test", "Test", "test adapter", 6, "ethernet", True, "", ["127.0.0.9"])
    e.snapshot = winnet.Snapshot(True, ad, [ad], True, False, gateway="127.0.0.1", gateway_mac="94:83:c4:00:00:01", network_dns=[])
    e.send = e.sent.append
    e.loop = asyncio.get_running_loop()
    e.router = section.Section(e)
    e.router.gate = gate.Gate(hashlib.sha256(b"9").digest())
    return e


async def ask(e: Engine, cmd: str, **kw):
    await asyncio.create_task(e.handle({"cmd": cmd, "id": 1, **kw}))
    r = e.sent[-1]
    return r["ok"], r.get("data") if r["ok"] else r["detail"]


async def set_up(e, **kw):
    await ask(e, "router_unlock", pin="9")
    _, key = await ask(e, "router_key", host="127.0.0.1")
    return await ask(e, "router_setup", **({"host": "127.0.0.1", "fingerprints": key["fingerprints"], "confirmed": True, "user": "root",
                                            "ssh_password": "right-ssh", "adguard_user": "admin", "adguard_password": "right-agh"} | kw))


async def test_a_closed_section_answers_nothing_and_sends_nothing(router):
    e = new_engine()
    for cmd, kw in (("router_check", {}), ("router_setup", {}), ("router_key", {"host": "127.0.0.1"}), ("router_forget", {}),
                    ("router_modem", {"window": ["1:00", "1:10"]}), ("config", {"scope": "router"}), ("start", {"scope": "router"})):
        ok, why = await ask(e, cmd, **kw)
        assert not ok and "closed" in why, cmd
    assert await ask(e, "router_state") == (True, {"open": False, "wait_s": 0})
    assert not (await ask(e, "router_unlock", pin="1"))[0]
    assert router.ssh_tries == [] and e.router.brief() == {"open": False, "here": False}


async def test_set_up_then_everything_is_there_after_a_restart_with_the_pin(router, store):
    e = new_engine()
    ok, st = await set_up(e)
    assert ok, st
    assert st["ready"] and st["here"] and st["kept"] and len(st["facts"]["upstreams"]) == 3, st["findings"]
    assert list(st["barred"]) == ["doq"]
    ok, cat = await ask(e, "config", scope="router")
    assert ok and any(r["id"] == "router-smartdns" for r in cat["resolvers"])
    ok, main = await ask(e, "config")
    assert ok and not any(r["kind"] == "router" for r in main["resolvers"])      # normal tests know nothing of it
    saved = (vault.folder() / "setup.json").read_text()
    assert "right-ssh" not in saved and "right-agh" not in saved
    await e.router.close()

    again = new_engine()                                                         # the app was closed and opened
    assert (await ask(again, "router_state"))[1] == {"open": False, "wait_s": 0}
    assert not (await ask(again, "config", scope="router"))[0]
    ok, st = await ask(again, "router_unlock", pin="9")
    assert ok and st["set_up"] and st["fingerprints"]
    ok, st = await ask(again, "router_check")
    assert ok and st["ready"], st["findings"]
    assert all(c.startswith("echo @@") for c in router.commands)                 # only the fixed commands

    ok, st = await ask(again, "router_forget")
    assert ok and st == {"open": False, "wait_s": 0} and store.data == {} and not (vault.folder() / "setup.json").exists()


async def test_settings_of_the_two_scopes_never_mix(router):
    e = new_engine()
    await set_up(e)
    ok, _ = await ask(e, "names_save", names=["mine.example"], scope="router")
    assert ok
    assert (await ask(e, "names_get", scope="router"))[1]["names"] == ["mine.example"]
    assert (await ask(e, "names_get"))[1]["names"] == []
    ok, why = await ask(e, "analysis_save", scope="router", analysis={
        "popular_weight": 0.5, "reliability_floor": 0.95, "failure_cost_ms": 500, "min_samples": 30, "notice_ms": 3,
        "answer_weight": 3, "connection_share": 0.2})
    assert ok, why
    assert e.cfgs["router"].analysis["popular_weight"] == 0.5
    assert (await ask(e, "settings_get"))[1] and e.cfgs["main"].analysis["popular_weight"] != 0.5
    await e.router.close()
    again = new_engine()
    await ask(again, "router_unlock", pin="9")
    assert (await ask(again, "names_get", scope="router"))[1]["names"] == ["mine.example"]


@pytest.mark.parametrize("wrong,text", [({"fingerprints": ["SHA256:other"]}, "Another device"), ({"confirmed": False}, "Compare the fingerprint"),
                                        ({"ssh_password": "no"}, "router did not accept"), ({"adguard_password": "no"}, "AdGuard Home did not accept"),
                                        ({"ssh_password": ""}, "Enter both"), ({"host": "8.8.8.8"}, "your own network"),
                                        ({"host": "x"}, "IP address")])
async def test_a_set_up_with_something_wrong_saves_nothing(router, store, wrong, text):
    e = new_engine()
    ok, why = await set_up(e, **wrong)
    assert not ok and text in why, why
    assert store.data == {} and vault.load_setup() == {}
    if "fingerprints" in wrong or "host" in wrong or "confirmed" in wrong:
        assert router.ssh_tries == []                        # no password before the key is right
    assert len(router.ssh_tries) <= 1 and len(router.agh_tries) <= 1


async def test_a_refused_password_is_not_repeated(router):
    e = new_engine()
    await set_up(e)
    await e.router.close()
    router.ssh_password = "changed"
    router.ssh_tries.clear()
    for _ in range(4):
        ok, st = await ask(e, "router_check")
        assert ok and not st["ready"]
    assert router.ssh_tries == ["right-ssh"] and st["ask_password"]


async def test_another_router_at_the_same_address_gets_no_password(router, monkeypatch):
    e = new_engine()
    await set_up(e)
    await e.router.close()
    other = await Router().start()
    monkeypatch.setattr(link, "PORT", other.port)
    ok, st = await ask(e, "router_check")
    assert ok and not st["ready"] and "Another device" in st["findings"][0]["text"] and other.ssh_tries == []
    e.snapshot.gateway_mac = "5c:e9:31:00:00:01"             # its hardware address alone is enough to say no
    ok, st = await ask(e, "router_check")
    assert not st["here"] and "not on the router's network" in st["findings"][0]["text"]
    await other.stop()


async def test_a_vpn_stops_the_test_before_it_starts(router, monkeypatch):
    e = new_engine()
    await set_up(e)
    monkeypatch.setattr(section.safety, "check", lambda snap: section.safety.SafetyReport(vpn_is_route=True))
    ok, st = await ask(e, "router_check")
    assert not st["ready"] and any("VPN" in f["text"] for f in st["findings"])


async def test_a_whole_router_test(router, fake_resolver, monkeypatch):
    """Two upstreams and SmartDNS, each a made-up resolver on this PC, judged as a race."""
    e = new_engine()
    fast, slow, cache = [await fake_resolver(Behavior(delay_ms=d)) for d in (3, 25, 1)]
    router.dns_port = cache.udp
    ok, st = await set_up(e)
    assert ok, st
    base = fake_config({"a": fast, "b": slow})
    base.resolvers = base.resolvers + [config.Resolver("router-smartdns", "SmartDNS on the router", "My router", [
        config.Endpoint("udp", [HOST], port=cache.udp)], "router", default=True)]
    base.devices = [config.Device(overlay.DEVICE, "SmartDNS on the router", ["doh"], 2, 1,
                                  [f"{r}@{HOST}:{ep.doh}/doh" for r, ep in (("a", fast), ("b", slow))], ["none"], "race")]
    monkeypatch.setattr(e, "config", lambda: base)
    e.network = networks.Network("net1", "Home", "home", "ethernet", "127.0.0.1", "", [], True, False)
    events = []
    monkeypatch.setattr(e, "send", events.append)

    async def fine():
        return True

    monkeypatch.setattr(session.Runner, "_ask_online", lambda self: fine())
    # At 18:01, 23:01 and 4:28 the guard would hold this test, as the ones above check. It must pass at any time of the day.
    monkeypatch.setattr(guard.schedule, "now_in", lambda events, t: None)
    s = await e.router.prepare({"profile": "tiny", "choices": {"resolvers": ["a", "b", "router-smartdns"], "protocols": ["udp", "doh"],
                                                                "family": "ipv6", "budget": "mobile"}}, base)
    assert s.prepared.meta["choices"]["family"] == "ipv4" and s.prepared.meta["network"]["id"] == "net1-router"
    unc = [t.qname for ts in s.prepared.plan.rounds[0].values() for t in ts if t.kind == "uncached"]
    router.names = unc[:5] + ["other.example"]
    summary = await s.run()
    dev = next(d for d in summary["devices"] if d["device_id"] == overlay.DEVICE)
    assert dev["selection"] == "race" and dev["current"][0][1], dev
    text = " ".join(dev["lines"])
    assert "One server fewer" in text or "not tested well enough" in dev["verdict"], dev
    probes = [json.loads(x) for x in (s.outdir / "probes.jsonl").read_text(encoding="utf-8").splitlines()]
    assert sum(1 for p in probes if p["type"] == "agh") == 5
    meta = json.loads((s.outdir / "run.json").read_text(encoding="utf-8"))
    assert meta["scope"] == "router" and meta["devices"][0]["id"] == overlay.DEVICE
    # Later the servers of SmartDNS change. The old test is still judged for the servers it was made with.
    assert config.for_run(meta, config.load_defaults()).devices[0].current == base.devices[0].current
    assert MISSING_ZONE and SNI
