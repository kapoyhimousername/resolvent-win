"""Rate limits and backoff. All limits are hard caps, enforced before a query is sent."""

from __future__ import annotations

import time
from collections import deque


class Bucket:
    """Token bucket: `rate` tokens per second, burst of `burst` tokens."""

    def __init__(self, rate: float, burst: float = 1.0):
        self.rate = rate
        self.burst = max(1.0, burst)
        self.tokens = self.burst
        self.t = time.monotonic()

    def _refill(self) -> None:
        now = time.monotonic()
        self.tokens = min(self.burst, self.tokens + (now - self.t) * self.rate)
        self.t = now

    def ready(self) -> bool:
        self._refill()
        return self.tokens >= 1.0

    def wait_s(self) -> float:
        self._refill()
        return 0.0 if self.tokens >= 1.0 else (1.0 - self.tokens) / self.rate

    def take(self) -> None:
        self._refill()
        self.tokens -= 1.0


class Interval:
    """At most one event per `seconds`."""

    def __init__(self, seconds: float):
        self.seconds = seconds
        self.last = -1e18

    def ready(self) -> bool:
        return time.monotonic() - self.last >= self.seconds

    def take(self) -> None:
        self.last = time.monotonic()


class Backoff:
    """Pause a unit when its recent errors suggest rate limiting or trouble at that resolver.

    Two conditions must hold inside the window: at least `min_bad` bad outcomes AND a bad share above
    `ratio`. Failures on names that several other units also fail ("excused") are the name's fault, not
    the resolver's, so they never count. (1.1.x paused on a single SERVFAIL for a dead name.)"""

    BAD = {"timeout", "servfail", "refused"}

    def __init__(self, ratio: float, window_s: float, min_samples: int, pause_s: float, min_bad: int = 3):
        self.ratio, self.window_s, self.min_samples, self.pause_s = ratio, window_s, min_samples, pause_s
        self.min_bad = max(1, min_bad)
        self.events: deque[tuple[float, bool]] = deque()
        self.paused_until = 0.0
        self.pauses = 0
        self.last_pause = -1e18

    def cancel_recent(self, within_s: float) -> None:
        """Undo a pause that started within the last `within_s` seconds and forget the window. Used when
        the whole network turned out to be down: those errors were not this resolver's fault."""
        now = time.monotonic()
        if now - self.last_pause <= within_s and self.paused_until > now:
            self.paused_until = 0.0
            self.pauses = max(0, self.pauses - 1)
        self.events.clear()

    def record(self, outcome: str, excused: bool = False) -> bool:
        """Record an outcome. Returns True if this triggered a new pause."""
        now = time.monotonic()
        self.events.append((now, outcome in self.BAD and not excused))
        while self.events and now - self.events[0][0] > self.window_s:
            self.events.popleft()
        if now < self.paused_until or len(self.events) < self.min_samples:
            return False
        bad = sum(1 for _, b in self.events if b)
        if bad >= self.min_bad and bad / len(self.events) > self.ratio:
            self.paused_until = now + self.pause_s
            self.pauses += 1
            self.last_pause = now
            self.events.clear()
            return True
        return False

    def paused(self) -> bool:
        return time.monotonic() < self.paused_until
