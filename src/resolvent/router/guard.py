"""Watches the router while a test runs, and lets the test wait when the router is not in its normal state.

Every 5 seconds: does the schedule disturb now (a speed switch, a restart, the modem's power cut)?
Every 60 seconds, over the one SSH connection: uptime, the outage flag of the watchdog, the process numbers of the
three DNS services, and the speed limit.

The test waits through runner.hold_for() and goes on by itself after runner.release(). The runner leaves the time out
for every server and asks lost lookups again.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable
from datetime import datetime
from typing import Any

from . import schedule
from .facts import FactsError, State
from .link import Link, LinkError, Refused, WrongKey

READY_AFTER_S = 600.0           # after a start, the router needs this long until its caches and speed limit are settled


def clock(t: datetime) -> str:
    return f"{t.hour % 12 or 12}:{t.minute:02d} {'AM' if t.hour < 12 else 'PM'}"


def not_ready(state: State) -> str:
    """Why a test cannot run now, or ""."""
    if state.outage:
        return "The router reports that the internet is down."
    missing = [n for k, n in (("agh", "AdGuard Home"), ("sdns", "SmartDNS")) if not state.pids.get(k)]
    if missing:
        return f"{' and '.join(missing)} {'does' if len(missing) == 1 else 'do'} not run on the router."
    if state.uptime_s < READY_AFTER_S:
        left = max(1, round((READY_AFTER_S - state.uptime_s) / 60))
        return f"The router started {round(state.uptime_s / 60)} min ago. It is ready in about {left} min."
    return ""


class Guard:
    EVERY_S = 5.0
    POLL_S = 60.0
    SETTLE_S = 60.0             # after a restart of a service or a change of the speed limit

    def __init__(self, link: Link, events: list[schedule.Event], runner: Any, first: State | None = None,
                 now: Callable[[], datetime] = datetime.now) -> None:
        self.link, self.events, self.runner, self.now = link, events, runner, now
        self.last = first
        self.settled_at = 0.0
        self.misses = 0

    async def run(self) -> None:
        polled = time.monotonic()
        while not self.runner.stop:
            self.check_schedule()
            # While the router is away or not ready, ask more often, so the test goes on soon after it is back.
            every = self.POLL_S if "router" not in self.runner.waiting_for else self.POLL_S / 6
            if time.monotonic() - polled >= every:
                polled = time.monotonic()
                await self.check_router()
            if "service" in self.runner.waiting_for and time.monotonic() >= self.settled_at:
                self.runner.release("service")
            await asyncio.sleep(self.EVERY_S)

    def check_schedule(self) -> None:
        hit = schedule.now_in(self.events, self.now())
        if hit and "schedule" not in self.runner.waiting_for:
            self.runner.hold_for("schedule", f"{hit[0].label} around this time. The test waits until {clock(hit[1])}.")
        elif not hit:
            self.runner.release("schedule")

    async def check_router(self) -> None:
        try:
            state = await self.link.state()
        except (LinkError, FactsError) as e:
            self.misses += 1
            if self.misses >= 2:                # one lost answer is no reason to wait
                self.runner.hold_for("router", str(e))
            return
        except (WrongKey, Refused) as e:
            self.runner.request_stop(str(e).rstrip("."))
            return
        self.misses = 0
        before, self.last = self.last, state
        if why := not_ready(state):
            self.runner.hold_for("router", why)
            return
        self.runner.release("router")
        if before is None or state.uptime_s < before.uptime_s:
            return
        changed = [f"{n} restarted" for n in state.restarted(before)]
        if state.download != before.download:
            changed.append("the speed limit changed")
        if changed:
            self.settled_at = time.monotonic() + self.SETTLE_S
            text = ", ".join(changed)
            self.runner.hold_for("service", f"On the router, {text}.")
