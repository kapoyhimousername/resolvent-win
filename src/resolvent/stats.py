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


def wmean(xs: list[float], p: float = 99.0) -> float | None:
    """Mean with values above the p-th percentile clipped to it: counts the tail a user feels without
    letting one stray multi-second sample decide a ranking."""
    if not xs:
        return None
    cap = percentile(xs, p)
    return sum(min(x, cap) for x in xs) / len(xs)


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float | None, float | None]:
    """95% Wilson interval for a proportion k/n."""
    if n == 0:
        return None, None
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, (c - m) / d), min(1.0, (c + m) / d)


def bootstrap_ci(fn, samples: list[list[float]], iters: int = 300, seed: int = 7) -> tuple[float | None, float | None]:
    """Percentile bootstrap 95% CI of fn(*resampled lists). Each list is resampled independently."""
    if any(not s for s in samples):
        return None, None
    rng = random.Random(seed)
    vals = []
    for _ in range(iters):
        res = [[s[rng.randrange(len(s))] for _ in range(len(s))] for s in samples]
        v = fn(*res)
        if v is not None:
            vals.append(v)
    if not vals:
        return None, None
    return percentile(vals, 2.5), percentile(vals, 97.5)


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
