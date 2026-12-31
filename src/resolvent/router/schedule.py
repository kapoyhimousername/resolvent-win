"""Times at which a test should not run: the router's cron jobs that matter, and the modem's power cut."""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta

_RANGES = ((0, 59), (0, 23), (1, 31), (1, 12), (0, 7))
_NAMES = {n: i for i, n in enumerate(("sun", "mon", "tue", "wed", "thu", "fri", "sat"))} | {
    n: i + 1 for i, n in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"))}


class ScheduleError(ValueError):
    pass


def _field(spec: str, lo: int, hi: int) -> set[int]:
    out: set[int] = set()
    for part in spec.lower().split(","):
        base, slash, step_text = part.partition("/")
        if slash and (not step_text.isdigit() or int(step_text) == 0):
            raise ScheduleError(f"bad step in {spec!r}")
        step = int(step_text) if slash else 1
        if base == "*":
            a, b = lo, hi
        else:
            ends = [_NAMES.get(x, int(x) if x.isdigit() else -1) for x in base.split("-")]
            if len(ends) > 2 or -1 in ends:
                raise ScheduleError(f"cannot read {spec!r}")
            a, b = ends[0], ends[-1] if len(ends) == 2 or not slash else hi
        if a < lo or b > hi or a > b:
            raise ScheduleError(f"{spec!r} is out of range")
        out.update(range(a, b + 1, step))
    return out


@dataclass(frozen=True)
class Event:
    """Something that happens at a time and disturbs a test from before_min before it to after_min after it."""
    kind: str               # speed, reboot, modem
    label: str              # "The router changes its speed limit"
    cron: str
    before_min: float
    after_min: float

    def fires(self, t: datetime) -> bool:
        parts = self.cron.split()
        if len(parts) != 5:
            raise ScheduleError(f"{self.cron!r} does not have 5 fields")
        mi, ho, dom, mon, dow = (_field(p, lo, hi) for p, (lo, hi) in zip(parts, _RANGES, strict=True))
        if 7 in dow:
            dow.add(0)
        if t.minute not in mi or t.hour not in ho or t.month not in mon:
            return False
        day, week = t.day in dom, (t.weekday() + 1) % 7 in dow
        if parts[2] != "*" and parts[4] != "*":
            return day or week           # cron: with both fields set, either one is enough
        return day and week

    def spans(self, start: datetime, end: datetime) -> Iterator[tuple[datetime, datetime]]:
        """The disturbed times that touch start to end."""
        t = (start - timedelta(minutes=self.after_min)).replace(second=0, microsecond=0)
        while t <= end + timedelta(minutes=self.before_min):
            if self.fires(t):
                a, b = t - timedelta(minutes=self.before_min), t + timedelta(minutes=self.after_min)
                if b >= start and a <= end:
                    yield a, b
            t += timedelta(minutes=1)


def hhmm(text: str) -> tuple[int, int]:
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", text.strip())
    if not m or int(m[1]) > 23 or int(m[2]) > 59:
        raise ScheduleError(f"{text!r} is not a time such as 4:28")
    return int(m[1]), int(m[2])


def modem_event(window: Iterable[str]) -> Event | None:
    """The daily power cut of the modem, from two times such as "4:28" and "4:40". Empty times turn it off."""
    a, b = (str(x).strip() for x in window)
    if not a and not b:
        return None
    (h1, m1), (h2, m2) = hhmm(a), hhmm(b)
    length = (h2 * 60 + m2 - h1 * 60 - m1) % 1440
    if not 1 <= length <= 240:
        raise ScheduleError("The power cut must last from 1 minute to 4 hours.")
    return Event("modem", "The modem's power is cut", f"{m1} {h1} * * *", 0, length)


def from_crontab(text: str) -> tuple[list[Event], list[str]]:
    """(events that matter for a test, lines that could not be read). Jobs that run every few minutes, such as
    the watchdog, are not events: the guard sees their effects."""
    out, unread = [], []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(None, 5)
        if len(parts) < 6:
            unread.append(line[:80])
            continue
        cron, command = " ".join(parts[:5]), parts[5]
        if "reboot" in command:
            ev = Event("reboot", "The router restarts", cron, 5, 15)
        elif "sqm" in command:
            ev = Event("speed", "The router changes its speed limit", cron, 3, 5)
        else:
            continue
        try:
            ev.fires(datetime(2027, 1, 1))
        except ScheduleError:
            unread.append(line[:80])
            continue
        out.append(ev)
    return out, unread


def now_in(events: Iterable[Event], t: datetime) -> tuple[Event, datetime] | None:
    """(event, end of its disturbed time) when t lies in one. The one that ends last wins."""
    hits = [(ev, b) for ev in events for a, b in ev.spans(t, t) if a <= t <= b]
    return max(hits, key=lambda x: x[1]) if hits else None


def upcoming(events: Iterable[Event], start: datetime, end: datetime) -> list[tuple[Event, datetime, datetime]]:
    return sorted(((ev, a, b) for ev in events for a, b in ev.spans(start, end)), key=lambda x: x[1])
