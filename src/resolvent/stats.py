"""Small, dependency-free statistics with honest uncertainty."""

from __future__ import annotations

import math
import random


def percentile(xs: list[float], p: float) -> float | None:
    """Linear interpolation percentile (same as numpy default). xs need not be sorted."""
    if not xs:
        return None
    s = sorted(xs)
    if len(s) == 1:
        return s[0]
    k = (len(s) - 1) * p / 100.0
    lo = math.floor(k)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def median(xs: list[float]) -> float | None:
    return percentile(xs, 50)


def mean(xs: list[float]) -> float | None:
    return sum(xs) / len(xs) if xs else None


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float | None, float | None]:
    """95% Wilson interval for a proportion k/n."""
    if n == 0:
        return None, None
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, (c - m) / d), min(1.0, (c + m) / d)


def median_gap_ci(a: list[float], b: list[float], draws: int = 20000, seed: int = 7) -> tuple[float | None, float | None]:
    """95% range of median(a) - median(b), by drawing both lists again and again (bootstrap).

    A decision hangs on the lower end (the shared caches in analyze.py), so it needs many draws: with 300, a clear case
    was decided the wrong way (31 December 2026). Drawing whole lists 20,000 times would take minutes. The median of a
    drawn list is always one value of the sorted list, or the mean of two, and their places follow a beta distribution.
    So each draw needs only the places."""
    if not a or not b:
        return None, None
    rng = random.Random(seed)

    def drawn(s: list[float]) -> float:
        n, half = len(s), len(s) // 2
        if n % 2:
            return s[min(n - 1, int(rng.betavariate(half + 1, half + 1) * n))]
        low = rng.betavariate(half, half + 1)
        high = 1 - (1 - low) * rng.random() ** (1 / half)       # the smallest of the drawn values above the lower one
        return (s[min(n - 1, int(low * n))] + s[min(n - 1, int(high * n))]) / 2

    a, b = sorted(a), sorted(b)
    gaps = [drawn(a) - drawn(b) for _ in range(draws)]
    return percentile(gaps, 2.5), percentile(gaps, 97.5)


def fmt_ms(v: float | None, nd: int = 1) -> str:
    if v is None:
        return "-"
    if abs(v) < 0.05:
        v = 0.0
    if abs(v) >= 100:
        return f"{v:.0f}"
    return f"{v:.{nd}f}"


def fmt_pct(v: float | None, nd: int = 1) -> str:
    return "-" if v is None else f"{v * 100:.{nd}f}%"


def count(n: int, one: str, many: str | None = None) -> str:
    """A number with its noun in the right form: count(1, "test") is "1 test", count(3, "test") is "3 tests"."""
    return f"{n} {one if n == 1 else (many or one + 's')}"
