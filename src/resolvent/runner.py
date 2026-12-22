"""Execute a plan within the budget and write the raw records.

Besides the DNS queries, three monitors run for the whole test:

gateway ping   one ping to your router every second. A ping far above its usual value means the
               local network (Wi-Fi, a busy router) was slow at that moment. Queries sent around such a
               spike are set aside for every resolver alike, so a Wi-Fi hiccup is not blamed on whichever
               resolver happened to be asked.
app lag        the engine checks four times a second that it is on time. If Windows paused it (a busy
               CPU, sleep), the queries in flight are set aside, because their timing includes the pause.
traffic        bytes in and out on the adapter every 5 seconds. Heavy traffic from other apps is shown in
               the report, since it can slow every answer.
"""

from __future__ import annotations

import asyncio
import json
import platform
import random
import socket
import sys
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, TextIO

from . import __version__, networks, transports, winnet
from .config import Budget, Config, Profile
from .dnsmsg import is_public_ip
from .pacing import Backoff, Bucket, Interval
from .plan import PROTO_LABEL, Plan, Task, Unit
from .stats import count, median, wilson

LOOKAHEAD = 8
MAX_CONSECUTIVE_FAIL = 8
EARLY_MIN_QUERIES = 120
MAX_BACKOFFS = 3
MAX_CONNECT_IPS = 600
MAX_ASN_IPS = 150
MAX_HTTP_PAIRS = 150
DRAIN_LIMIT_S = 45          # answer probes still queued when the DNS queries end get this long
OWNER_PARALLEL = 8          # owner lookups in flight at once (each waits on a DNS round trip)
LAG_TICK_S = 0.25
PROGRESS_EVERY_S = 1.0

Emit = Callable[[dict[str, Any]], None]


@dataclass
class UnitState:
    unit: Unit
    transport: transports.Transport
    bucket: Bucket
    fresh_gate: Interval
    backoff: Backoff
    queue: deque = field(default_factory=deque)
    inflight: int = 0
    disabled: str = ""
    # Why the server stopped being tested, as a code the logic can rely on (the text above is for people):
    # "not-offered", "unreachable", "failures", "rate-limit", "unreliable"
    disabled_kind: str = ""
    consecutive_fail: int = 0
    strikes: int = 0
    done: int = 0
    failed: int = 0
    excused: int = 0          # failures on names that several other units also failed
    retries: int = 0          # dropped connections retried once on a new connection
    resent: int = 0           # UDP queries that needed the second send
    bad_burst: tuple = ()     # the last burst that had a failure (round, number)
    fail_times: list = field(default_factory=list)
    recent: deque = field(default_factory=lambda: deque(maxlen=200))


def covered_s(spans: list[tuple[float, float]]) -> float:
    """Seconds covered by these time spans, counting overlaps once."""
    total, end = 0.0, float("-inf")
    for a, b in sorted(spans):
        if b <= a:
            continue
        if a > end:
            total += b - a
            end = b
        elif b > end:
            total += b - end
            end = b
    return total


class Runner:
    def __init__(self, cfg: Config, prof: Profile, plan: Plan, budget: str, outdir: Path,
                 gateway: str = "", adapter_index: int | None = None, network_dns: list[str] | None = None,
                 emit: Emit | None = None, ping: Callable[[str], float | None] | None = None):
        self.cfg, self.prof, self.plan = cfg, prof, plan
        self.out = outdir
        self.emit_cb = emit or (lambda _ev: None)
        self.budget: Budget = cfg.budgets[budget]
        self.gateway = gateway
        self.adapter_index = adapter_index
        self.network_dns = network_dns or []
        self.ping_fn = ping or winnet.ping
        self.stop = False
        self.stop_reason = ""
        self.pause_until = 0.0
        self.disturbed: list[tuple[float, float, str]] = []
        self.events: list[dict[str, Any]] = []
        self.counts = {"queries": 0, "errors": 0}
        self.started = 0.0
        self.total_planned = plan.estimate.get("queries", 0)
        b = self.budget
        # total_qps on average. A burst of 8 goes out at once and is then paid back before the next lookup.
        self.global_bucket = Bucket(b.total_qps, burst=1.0)
        self.zone_buckets = {z.zone: Bucket(b.per_zone_uncached_qps) for z in cfg.zones}
        self.units: dict[str, UnitState] = {}
        for u in plan.units:
            self.units[u.uid] = UnitState(
                u, transports.make(u.protocol, u.ip, u.port, u.host, u.path, b.query_timeout_s, b.udp_retry_s),
                Bucket(b.per_unit_qps), Interval(b.fresh_connection_min_interval_s),
                Backoff(b.backoff_error_ratio, b.backoff_window_s, b.backoff_min_samples, b.backoff_pause_s,
                        b.backoff_min_bad))
        self.name_fail: dict[str, set[str]] = {}
        self.name_ok: set[str] = set()
        self.round = 0
        self.round_zero: float | None = None   # when round 1 started (monotonic), for the time-left estimate
        self.round_starts: list[float] = []
        self.repeat_names: set[str] = set()
        self.repeat_types: dict[str, str] = {}
        self.connect_q: asyncio.Queue = asyncio.Queue()
        self.connect_seen: set[str] = set()
        self.http_q: asyncio.Queue = asyncio.Queue()
        self.http_seen: set[tuple[str, str]] = set()
        self.dns_done = asyncio.Event()
        self.last_ping: float | None = None
        self._as_names: dict[str, str] = {}      # owner names already looked up, by AS number
        self.phase = "dns"                        # dns | probes | owners
        self.owners_total = 0
        self.owners_done = 0
        self.max_lag_ms = 0.0
        outdir.mkdir(parents=True, exist_ok=True)
        self._raw: TextIO = open(outdir / "raw.jsonl", "w", buffering=1, encoding="utf-8")
        self._probes: TextIO = open(outdir / "probes.jsonl", "w", buffering=1, encoding="utf-8")

    # ------------------------------------------------------------ records and events
    def _w(self, fh: TextIO, rec: dict[str, Any]) -> None:
        if not fh.closed:
            fh.write(json.dumps(rec, separators=(",", ":")) + "\n")

    def emit(self, ev: dict[str, Any]) -> None:
        try:
            self.emit_cb(ev)
        except Exception:  # noqa: BLE001  (a broken listener must not stop the test)
            pass

    def event(self, what: str, detail: str = "", level: str = "info") -> None:
        rec = {"type": "event", "t": time.time(), "what": what, "detail": detail, "level": level}
        self.events.append(rec)
        self._w(self._probes, rec)
        self.emit(rec)

    def record_query(self, us: UnitState, task: Task, r: transports.QResult, t_start: float) -> None:
        p = r.parsed
        outcome = p.outcome if (r.ok and p) else r.error
        rec: dict[str, Any] = {"t": round(t_start, 3), "round": self.round, "unit": us.unit.uid, "kind": task.kind,
                               "q": task.qname, "qt": task.rdtype, "set": task.set_id, "zone": task.zone,
                               "ok": r.ok, "ms": None if r.elapsed_ms is None else round(r.elapsed_ms, 3),
                               "outcome": outcome}
        if p:
            rec["ans"] = p.answers[:4]
            rec["ttl"] = p.min_ttl
            if p.has_soa:
                rec["soa"] = True
        if r.detail:
            rec["detail"] = r.detail
        if r.reconnected:
            rec["reconn"] = True
        if r.connect_ms is not None:
            rec["connect_ms"] = round(r.connect_ms, 3)
        if r.tc_retry:
            rec["tc"] = True
        if r.extra.get("retry"):
            rec["retry"] = r.extra["retry"]
        if r.extra.get("resent"):
            rec["resent"] = True
        if r.http_version:
            rec["hv"] = r.http_version
        if task.burst:
            rec["burst"] = task.burst
        self._w(self._raw, rec)

    # ------------------------------------------------------------ monitors
    async def ping_monitor(self) -> None:
        if not self.gateway or ":" in self.gateway:
            return
        loop = asyncio.get_running_loop()
        while not self.stop:
            t = time.time()
            try:
                ms = await loop.run_in_executor(None, self.ping_fn, self.gateway)
            except Exception:  # noqa: BLE001
                ms = None
            self.last_ping = ms
            self._w(self._probes, {"type": "ping", "t": round(t, 3), "ms": ms})
            await asyncio.sleep(max(0.0, 1.0 - (time.time() - t)))

    async def lag_monitor(self) -> None:
        limit = float(self.cfg.analysis.get("lag_limit_ms", 50.0))
        while not self.stop:
            t0 = time.perf_counter()
            await asyncio.sleep(LAG_TICK_S)
            late_ms = (time.perf_counter() - t0 - LAG_TICK_S) * 1000.0
            if late_ms > limit:
                now = time.time()
                self.max_lag_ms = max(self.max_lag_ms, late_ms)
                self._w(self._probes, {"type": "lag", "t": round(now, 3), "ms": round(late_ms, 1)})
                start = now - late_ms / 1000.0 - self.budget.query_timeout_s
                self.disturbed.append((start, now, f"Resolvent was paused for {late_ms:.0f} ms because the PC was busy or asleep"))

    async def traffic_monitor(self) -> None:
        if self.adapter_index is None:
            return
        loop = asyncio.get_running_loop()
        prev = await loop.run_in_executor(None, winnet.if_octets, self.adapter_index)
        t_prev = time.time()
        while not self.stop and prev is not None:
            await asyncio.sleep(5)
            cur = await loop.run_in_executor(None, winnet.if_octets, self.adapter_index)
            t = time.time()
            if cur is None:
                return
            dt = max(0.1, t - t_prev)
            din = (cur[0] - prev[0]) % 2**32
            dout = (cur[1] - prev[1]) % 2**32
            self._w(self._probes, {"type": "traffic", "t": round(t, 3), "in_bps": round(din * 8 / dt),
                                   "out_bps": round(dout * 8 / dt)})
            prev, t_prev = cur, t

    # ------------------------------------------------------------ answer probe lanes
    async def connect_lane(self) -> None:
        if not self.prof.answer_quality:
            return
        bucket = Bucket(self.budget.connect_probe_qps)
        while True:
            if self.dns_done.is_set() and self.connect_q.empty():
                return
            try:
                ip, n = await asyncio.wait_for(self.connect_q.get(), 1.0)
            except TimeoutError:
                continue
            while not bucket.ready():
                await asyncio.sleep(bucket.wait_s())
            bucket.take()
            t = time.time()
            ms = await transports.tcp_connect_ms(ip, 443, 2.0)
            self._w(self._probes, {"type": "connect", "t": round(t, 3), "ip": ip,
                                   "ms": None if ms is None else round(ms, 3)})
            if n < 2 and not self.dns_done.is_set():
                await self.connect_q.put((ip, n + 1))   # a second probe only while the queries still run

    async def http_lane(self) -> None:
        if not self.plan.http_hosts:
            return
        gate = Interval(self.budget.http_min_interval_s)
        while True:
            if self.dns_done.is_set() and self.http_q.empty():
                return
            try:
                host, ip, n = await asyncio.wait_for(self.http_q.get(), 1.0)
            except TimeoutError:
                continue
            while not gate.ready():
                await asyncio.sleep(0.1)
            gate.take()
            for path in self.plan.http_hosts.get(host, ["/"])[:1]:
                t = time.time()
                ms, status, err = await transports.https_ttfb(ip, host, path, 6.0)
                self._w(self._probes, {"type": "http", "t": round(t, 3), "host": host, "ip": ip, "path": path,
                                       "ms": None if ms is None else round(ms, 3), "status": status, "err": err})
            if n < 2 and not self.dns_done.is_set():
                await self.http_q.put((host, ip, n + 1))

    def _feed_lanes(self, us: UnitState, task: Task, r: transports.QResult) -> None:
        if not (r.ok and r.parsed and r.parsed.answers) or task.rdtype not in ("A", "AAAA"):
            return
        ip = r.parsed.answers[0]
        if not is_public_ip(ip):
            return
        if self.prof.answer_quality and task.kind in ("popular", "http-dns") and (
                task.set_id in self.plan.steered_sets or task.kind == "http-dns"):
            if ip not in self.connect_seen and len(self.connect_seen) < MAX_CONNECT_IPS:
                self.connect_seen.add(ip)
                self.connect_q.put_nowait((ip, 1))
        if task.kind == "http-dns" and (task.qname, ip) not in self.http_seen and len(self.http_seen) < MAX_HTTP_PAIRS:
            self.http_seen.add((task.qname, ip))
            self.http_q.put_nowait((task.qname, ip, 1))

    # ------------------------------------------------------------ dns
    def _excused(self, us: UnitState, task: Task, r: transports.QResult) -> bool:
        """True when this failure is the name's fault: two or more other units failed the same name and no
        unit has answered it. Such failures never trigger back-off or the consecutive-failure guard."""
        if task.kind not in ("popular", "repeat", "fresh"):
            return False
        q = task.qname
        if r.ok and r.parsed and r.parsed.outcome == "answer":
            self.name_ok.add(q)
            return False
        if r.ok and r.parsed and r.parsed.outcome != "servfail":
            return False
        if us.unit.filtering != "none":
            return q not in self.name_ok and len(self.name_fail.get(q, ())) >= 2
        others = self.name_fail.setdefault(q, set())
        excused = q not in self.name_ok and len(others - {us.unit.uid}) >= 2
        others.add(us.unit.uid)
        return excused

    def _hard_limit(self) -> float:
        """The longest one transport call may take: a new connection plus the query, with room to spare.
        Each transport has its own timeouts. This limit only catches a call that never returns (a stuck
        socket or a bug), so it never shapes a measurement."""
        return 2 * self.budget.query_timeout_s + 5.0

    async def _bounded(self, coro: Any) -> Any:
        try:
            return await asyncio.wait_for(coro, self._hard_limit())
        except TimeoutError:
            return transports.QResult(False, None, error="timeout",
                                      detail=f"no result within {self._hard_limit():.0f} s (the call did not end by itself)")

    async def _close(self, us: UnitState) -> None:
        """Close a connection without waiting more than 3 s (closing can hang on Windows)."""
        try:
            await asyncio.wait_for(us.transport.close(), 3.0)
        except Exception:  # noqa: BLE001  (includes the timeout: the socket is dropped either way)
            pass

    async def _reset(self, us: UnitState, conn: Any) -> None:
        try:
            await asyncio.wait_for(us.transport.reset(conn), 3.0)
        except Exception:  # noqa: BLE001
            pass

    async def _execute(self, us: UnitState, task: Task) -> None:
        t_start = time.time()
        try:
            if task.kind == "fresh":
                r = await self._bounded(us.transport.fresh(task.qname, task.rdtype))
            else:
                r = await self._bounded(us.transport.query(task.qname, task.rdtype))
                # A dropped long-lived connection (server closed it, GOAWAY, reset) is what every real client
                # handles by reconnecting and asking again. Do the same once, and mark the query as a
                # reconnect so its latency is not mixed with reused-connection latency.
                if not r.ok and r.error == "eof" and us.unit.protocol in ("doh", "dot", "tcp", "doh3", "doq"):
                    await self._reset(us, r.conn)
                    r = await self._bounded(us.transport.query(task.qname, task.rdtype))
                    r.reconnected = True
                    r.extra["retry"] = "eof"
                    us.retries += 1
        except Exception as e:  # noqa: BLE001  (a transport bug must not end the run)
            c, d = transports.classify_exc(e)
            r = transports.QResult(False, None, error=c, detail=d)
        finally:
            us.inflight -= 1
        self.record_query(us, task, r, t_start)
        self.counts["queries"] += 1
        us.done += 1
        if r.extra.get("resent"):
            us.resent += 1
        outcome = r.parsed.outcome if (r.ok and r.parsed) else r.error
        excused = self._excused(us, task, r)
        if not r.ok and any(a <= t_start <= b for a, b, _ in self.disturbed):
            excused = True  # inside a network-problem range: not this resolver's fault
        if r.ok:
            us.consecutive_fail = 0
            us.strikes = 0
            if r.elapsed_ms is not None and task.kind == "popular" and not r.reconnected:
                us.recent.append(r.elapsed_ms)
        elif excused:
            us.excused += 1
        else:
            us.failed += 1
            us.fail_times.append(t_start)
            self.counts["errors"] += 1
            # Lookups sent together fail together, so a burst counts once toward pausing the server
            same_burst = bool(task.burst) and us.bad_burst == (self.round, task.burst)
            if task.burst:
                us.bad_burst = (self.round, task.burst)
            if same_burst:
                excused = True
            else:
                us.consecutive_fail += 1
            self._network_check()
            if us.consecutive_fail >= MAX_CONSECUTIVE_FAIL and not us.disabled:
                us.strikes += 1
                us.consecutive_fail = 0
                if us.strikes >= 3:
                    us.disabled = (f"Stopped after {MAX_CONSECUTIVE_FAIL} failed lookups in a row, three times. "
                                   f"Last error: {transports.describe_error(r.error)}.")
                    us.disabled_kind = "failures"
                    left = len(us.queue)
                    us.queue.clear()
                    self.event(f"Stopped testing {us.unit.label}", f"{us.disabled} {count(left, 'planned lookup was', 'planned lookups were')} not sent.",
                               "warn")
                else:
                    us.backoff.paused_until = time.monotonic() + self.budget.backoff_pause_s
                    self.event(f"Paused {us.unit.label}", f"{MAX_CONSECUTIVE_FAIL} lookups in a row failed. Last error: "
                               f"{transports.describe_error(r.error)}. Testing resumes in "
                               f"{self.budget.backoff_pause_s:.0f} seconds.", "warn")
        self._early_verdict(us)
        if us.backoff.record(outcome, excused=excused):
            if us.backoff.pauses >= MAX_BACKOFFS and not us.disabled:
                # Three bursts of errors are enough to judge it. More pauses would only hold the whole run open.
                us.disabled = (f"Paused {us.backoff.pauses} times for bursts of errors. The DNS provider may limit "
                               "how many lookups it answers.")
                us.disabled_kind = "rate-limit"
                left = len(us.queue)
                us.queue.clear()
                us.backoff.paused_until = 0.0
                self.event(f"Stopped testing {us.unit.label}", f"{us.disabled} {count(left, 'planned lookup was', 'planned lookups were')} not sent.",
                           "warn")
            else:
                self.event(f"Paused {us.unit.label}", f"{us.backoff.min_bad} or more errors in "
                           f"{self.budget.backoff_window_s:.0f} seconds, more than {self.budget.backoff_error_ratio:.0%} "
                           f"of its answers. Testing resumes in {self.budget.backoff_pause_s:.0f} seconds. The DNS "
                           "provider may limit how many lookups it answers.", "warn")
        if task.kind == "popular" and task.qname in self.repeat_names and r.ok:
            us.queue.appendleft(Task("repeat", task.qname, set_id=task.set_id, rdtype=task.rdtype,
                                     not_before=time.monotonic() + random.uniform(2.0, 8.0)))
        self._feed_lanes(us, task, r)

    def _early_verdict(self, us: UnitState) -> None:
        """Stop a unit whose reliability is already certain to fail the floor: its remaining queries would
        only spend the budget and lengthen the run. Excused failures do not count against it."""
        if us.disabled or us.done < EARLY_MIN_QUERIES:
            return
        now = time.time()
        if any(a - 60 <= now <= b + 60 for a, b, _ in self.disturbed):
            return  # never judge a unit around a network problem
        floor = float(self.cfg.analysis.get("reliability_floor", 0.98))
        bad = sum(1 for t in us.fail_times if not any(a <= t <= b for a, b, _ in self.disturbed))
        n = us.done - us.excused - (us.failed - bad)
        if n < EARLY_MIN_QUERIES:
            return
        hi = wilson(n - bad, n)[1]
        if hi is not None and hi < floor:
            us.disabled = (f"Answered {(n - bad) / n:.1%} of {n} lookups correctly. Ranking needs {floor:.0%}, and "
                           f"more lookups could not reach it (95% upper bound {hi:.1%}).")
            us.disabled_kind = "unreliable"
            left = len(us.queue)
            us.queue.clear()
            self.event(f"Stopped testing {us.unit.label}", f"{us.disabled} {count(left, 'planned lookup was', 'planned lookups were')} not sent.", "warn")

    def _network_check(self) -> None:
        """If most units fail at once, the problem is the network, not the resolvers: pause everything."""
        live = [u for u in self.units.values() if not u.disabled]
        if len(live) < 3 or time.monotonic() < self.pause_until:
            return
        failing = sum(1 for u in live if u.consecutive_fail >= 3)
        if failing / len(live) >= 0.5:
            now = time.time()
            self.pause_until = time.monotonic() + 30
            self.disturbed.append((now - 20, now + 30, "most servers failed at once, which points to a network problem"))
            for u in live:
                u.consecutive_fail = 0
                u.backoff.cancel_recent(30)  # the errors that paused it were the network's
            self.event("Network problem, pausing 30 seconds", f"{failing} of {len(live)} servers failed at the same "
                       "time. Lookups from that time are excluded for every server.", "warn")

    def _eligible(self, us: UnitState, now: float) -> int | None:
        if us.disabled or us.inflight >= self.budget.per_unit_inflight or us.backoff.paused() or not us.queue:
            return None
        if not us.bucket.ready():
            return None
        for i, t in enumerate(list(us.queue)[:LOOKAHEAD]):
            if t.not_before > now:
                continue
            if t.kind == "uncached" and t.zone in self.zone_buckets and not self.zone_buckets[t.zone].ready():
                continue
            if t.kind == "fresh" and not us.fresh_gate.ready():
                continue
            return i
        return None

    async def _warmup(self) -> None:
        """Open every unit's connection (in parallel, still inside the global rate cap)."""
        self.event("Connecting to servers", f"{count(len(self.units), 'server')} in this test")

        async def one(us: UnitState) -> None:
            err = ""
            for attempt in (1, 2):
                while not self.global_bucket.ready():
                    await asyncio.sleep(self.global_bucket.wait_s())
                self.global_bucket.take()
                try:
                    await asyncio.wait_for(us.transport.open(), self.budget.query_timeout_s + 1)
                    if us.unit.protocol in ("udp", "tcp"):
                        r = await self._bounded(us.transport.query("example.com"))
                        if not r.ok:
                            raise transports.QueryFailed(r.error, r.detail)
                    err = ""
                    break
                except Exception as e:  # noqa: BLE001
                    c, d = transports.classify_exc(e)
                    err = transports.describe_error(c) + (f": {d}" if d else "")
                    await self._close(us)
                    if attempt == 1 and not self.stop:
                        await asyncio.sleep(3)
            if err:
                if us.unit.optional:
                    us.disabled = (f"This server does not offer {PROTO_LABEL.get(us.unit.protocol, us.unit.protocol)} "
                                   f"at this address ({err}).")
                    us.disabled_kind = "not-offered"
                else:
                    us.disabled = f"Could not reach this server when the test started ({err})."
                    us.disabled_kind = "unreachable"
                self._w(self._probes, {"type": "unit-down", "t": time.time(), "unit": us.unit.uid, "why": us.disabled,
                                       "optional": us.unit.optional})
                self.emit({"type": "unit-down", "unit": us.unit.uid, "label": us.unit.label, "why": us.disabled,
                           "optional": us.unit.optional})

        await asyncio.gather(*(one(us) for us in self.units.values()))

    async def _dispatch_round(self) -> None:
        pending: set[asyncio.Task] = set()
        while not self.stop:
            now = time.monotonic()
            if now < self.pause_until:
                await asyncio.sleep(0.5)
                continue
            active = [u for u in self.units.values() if u.queue and not u.disabled]
            if not active and not pending:
                break
            if not self.global_bucket.ready():
                await asyncio.sleep(min(0.05, self.global_bucket.wait_s()))
                continue
            choices = []
            for us in active:
                i = self._eligible(us, now)
                if i is not None:
                    choices.append((us, i))
            if not choices:
                if pending:
                    _done, pending = await asyncio.wait(pending, timeout=0.02, return_when=asyncio.FIRST_COMPLETED)
                else:
                    await asyncio.sleep(0.02)
                continue
            us, i = random.choices(choices, weights=[len(c[0].queue) for c in choices])[0]
            task = us.queue[i]
            del us.queue[i]
            if task.burst and us.transport.parallel:
                # the rest of the burst stands right behind its first lookup in the queue
                while i < len(us.queue) and us.queue[i].burst == task.burst:
                    extra = us.queue[i]
                    del us.queue[i]
                    self.global_bucket.take()
                    us.bucket.take()
                    us.inflight += 1
                    pending.add(asyncio.create_task(self._execute(us, extra)))
            else:
                task.burst = 0      # a server that answers in turn gets them one at a time
            self.global_bucket.take()
            us.bucket.take()
            if task.kind == "uncached" and task.zone in self.zone_buckets:
                self.zone_buckets[task.zone].take()
            if task.kind == "fresh":
                us.fresh_gate.take()
            us.inflight += 1
            pending.add(asyncio.create_task(self._execute(us, task)))
            pending = {p for p in pending if not p.done()}
        if pending:
            await asyncio.wait(pending)

    async def progress_loop(self) -> None:
        last_board = 0.0
        recent: deque[tuple[float, int]] = deque(maxlen=15)   # the rate over the last 15 seconds
        while not self.stop:
            await asyncio.sleep(PROGRESS_EVERY_S)
            el = time.monotonic() - self.started
            q = self.counts["queries"]
            recent.append((time.monotonic(), q))
            t_old, q_old = recent[0]
            rate = (q - q_old) / (time.monotonic() - t_old) if time.monotonic() > t_old else 0.0
            left = sum(len(u.queue) for u in self.units.values())
            rounds_left = max(0, len(self.plan.rounds) - self.round - 1)
            # The pace cannot beat the total rate limit, so the first seconds (opening connections) do not
            # produce a wild estimate.
            pace = min(max(rate, 0.1), self.budget.total_qps) if rate > 0 else self.budget.total_qps
            eta = left / pace
            if rounds_left and self.round_zero is not None:
                # The whole test, not this round: the last round starts on its schedule (or when this one
                # ends, if later) and then takes its own lookups. Servers stopped for good send none.
                last_start = self.round_zero + (len(self.plan.rounds) - 1) * self.prof.round_interval_min * 60
                last = sum(len(t) for uid, t in self.plan.rounds[-1].items()
                           if self.units[uid].disabled_kind in ("", "failures"))
                eta = max(eta, last_start - time.monotonic()) + last / pace
            ev: dict[str, Any] = {
                "type": "progress", "phase": self.phase, "elapsed_s": round(el, 1), "queries": q,
                "planned": self.total_planned, "errors": self.counts["errors"], "rate": round(rate, 2),
                "left_in_round": left, "eta_s": round(eta) if self.phase == "dns" else None,
                "owners_done": self.owners_done, "owners_total": self.owners_total, "round": self.round + 1,
                "rounds": len(self.plan.rounds), "rounds_left": rounds_left, "ping_ms": self.last_ping,
                "probes_left": self.connect_q.qsize() + self.http_q.qsize(),
                "units_live": sum(1 for u in self.units.values() if not u.disabled),
                "units_off": sum(1 for u in self.units.values() if u.disabled),
                # seconds of the test set aside so far (the PC paused, or most resolvers failed at once)
                "set_aside_s": round(covered_s([(a, min(b, time.time())) for a, b, _ in self.disturbed]), 1)}
            if time.monotonic() - last_board >= 5:
                last_board = time.monotonic()
                board = []
                for u in self.units.values():
                    m = median(list(u.recent))
                    board.append({"unit": u.unit.uid, "label": u.unit.label, "median_ms": None if m is None else round(m, 1),
                                  "done": u.done, "failed": u.failed, "off": bool(u.disabled)})
                ev["board"] = sorted(board, key=lambda b: (b["off"], b["median_ms"] is None, b["median_ms"] or 0))
            self.emit(ev)

    # ------------------------------------------------------------ after the run
    async def asn_labels(self) -> None:
        if not self.cfg.settings.get("asn_labels", True):
            return
        ips = sorted(self.connect_seen)[:MAX_ASN_IPS]
        if not ips:
            return
        via = next((d for d in self.network_dns if ":" not in d and not d.startswith("127.")), "1.1.1.1")
        self.phase, self.owners_total, self.owners_done = "owners", len(ips), 0
        self.event("Identifying answer networks", f"Looking up the network of {len(ips)} returned addresses through Team Cymru")
        bucket = Bucket(5.0)
        sem = asyncio.Semaphore(OWNER_PARALLEL)

        async def one(ip: str) -> None:
            async with sem:
                if self.stop:
                    return
                while not bucket.ready():
                    await asyncio.sleep(bucket.wait_s())
                bucket.take()
                info = await networks.asn_of(ip, via, self._as_names)
                self.owners_done += 1
                if info.asn:
                    self._w(self._probes, {"type": "asn", "ip": ip, "asn": info.asn, "as_name": info.as_name})

        await asyncio.gather(*(one(ip) for ip in ips))

    # ------------------------------------------------------------ main
    def request_stop(self, reason: str = "you stopped it") -> None:
        if not self.stop:
            self.stop, self.stop_reason = True, reason
            self.event("Stopping", "Waiting for lookups already sent. Results will cover what was measured.")

    async def run(self) -> dict[str, Any]:
        self.started = time.monotonic()
        t0 = time.time()
        monitors = [asyncio.create_task(c) for c in (self.ping_monitor(), self.lag_monitor(),
                                                     self.traffic_monitor(), self.progress_loop())]
        lanes = [asyncio.create_task(self.connect_lane()), asyncio.create_task(self.http_lane())]
        await self._warmup()
        round_start = self.round_zero = time.monotonic()
        for rnd, per_unit in enumerate(self.plan.rounds):
            if self.stop:
                break
            self.round = rnd
            if rnd > 0:
                target = round_start + rnd * self.prof.round_interval_min * 60
                wait = target - time.monotonic()
                if wait > 0:
                    self.event(f"Round {rnd} finished", f"The next round starts in {wait / 60:.0f} min.")
                    while wait > 0 and not self.stop:
                        await asyncio.sleep(min(1.0, wait))
                        wait = target - time.monotonic()
                if self.stop:
                    break
            self.repeat_names = self.plan.repeat_names[rnd]
            for uid, tasks in per_unit.items():
                us = self.units[uid]
                if us.unit.optional and us.disabled_kind == "not-offered":
                    continue
                if us.disabled_kind == "failures":
                    us.disabled, us.disabled_kind, us.consecutive_fail, us.strikes = "", "", 0, 0  # a new chance each round
                if not us.disabled:
                    us.queue.extend(tasks)
            self.round_starts.append(time.time())
            self._w(self._probes, {"type": "round", "t": time.time(), "round": rnd})
            await self._dispatch_round()
        self.dns_done.set()
        self.phase = "probes"
        drain_start = time.monotonic()
        while any(not lane.done() for lane in lanes) and time.monotonic() - drain_start < DRAIN_LIMIT_S \
                and not self.stop:
            await asyncio.sleep(1)
        for lane in lanes:
            lane.cancel()
        await asyncio.gather(*lanes, return_exceptions=True)
        await asyncio.gather(*(self._close(us) for us in self.units.values()))
        if not self.stop:
            await self.asn_labels()
        stopped_early = self.stop
        self.stop = True
        for m in monitors:
            m.cancel()
        await asyncio.gather(*monitors, return_exceptions=True)
        self._raw.close()
        self._probes.close()
        return {"started": t0, "finished": time.time(), "queries": self.counts["queries"],
                "errors": self.counts["errors"], "stop_reason": self.stop_reason if stopped_early else "",
                "disturbed": self.disturbed, "round_starts": self.round_starts, "max_lag_ms": round(self.max_lag_ms, 1),
                "unit_status": {uid: {"disabled": u.disabled, "disabled_kind": u.disabled_kind, "done": u.done, "failed": u.failed,
                                      "backoff_pauses": u.backoff.pauses, "excused": u.excused,
                                      "retries": u.retries, "resent": u.resent} for uid, u in self.units.items()}}


def host_info() -> dict[str, Any]:
    return {"hostname": socket.gethostname(), "os": f"{platform.system()} {platform.release()}",
            "os_version": platform.version(), "python": sys.version.split()[0], "resolvent": __version__}
