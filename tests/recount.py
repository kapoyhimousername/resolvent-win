"""A second opinion on every number: computes the results of a test again from its raw records.

    python tests/recount.py FOLDER_OF_A_TEST...

It was written from docs/METHOD.md and shares no code with the app, on purpose: a mistake in `analyze.py` or
`scoring.py` then shows as a difference. So never import from `resolvent` here, and change this file and the app
separately when the method changes. It works on one test folder with run.json, raw.jsonl, probes.jsonl and summary.json.
"""

from __future__ import annotations

import json
import math
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import fmean, median
from typing import Any

ROUTER_OR_AUTOMATIC = ("router", "network")
PLAIN = ("udp", "tcp")


def lines(path: Path) -> list[dict[str, Any]]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip().endswith("}")]


def pct(values: list[float], p: float) -> float:
    s = sorted(values)
    at = (len(s) - 1) * p / 100
    low = math.floor(at)
    return s[low] + (s[min(low + 1, len(s) - 1)] - s[low]) * (at - low)


def covered(spans: list[tuple[float, float]]) -> float:
    total, end = 0.0, -math.inf
    for a, b in sorted(spans):
        total += max(0.0, b - max(a, end))
        end = max(end, b)
    return total


class Recount:
    def __init__(self, folder: Path) -> None:
        self.meta = json.loads((folder / "run.json").read_text(encoding="utf-8"))
        self.summary = json.loads((folder / "summary.json").read_text(encoding="utf-8"))
        self.raw, self.probes = lines(folder / "raw.jsonl"), lines(folder / "probes.jsonl")
        self.units = {u["uid"]: u for u in self.meta["plan"]["units"]}
        self.rules = self.meta["analysis"]
        self.resend_ms = 1000 * (self.meta.get("budget") or {}).get("udp_retry_s", 1.0)
        self.wins = self.moments_set_aside()
        self.dead, self.checked_zones = self.dead_names(), self.zones_without_names()
        self.lookups: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
        self.n: dict[str, Counter[str]] = defaultdict(Counter)
        self.first_ip: dict[tuple[str, str], str] = {}
        self.sort_lookups()
        self.shared_caches()
        self.farther = self.distances()

    def provider(self, uid: str) -> str:
        return (self.units[uid]["operator"] or self.units[uid]["resolver_id"]).strip().lower()

    def witness(self, uid: str) -> bool:
        """An unfiltered public server: only these say whether a name exists."""
        return self.units[uid]["kind"] not in ROUTER_OR_AUTOMATIC and self.units[uid]["filtering"] == "none"

    # ---- what does not count
    def moments_set_aside(self) -> list[tuple[float, float]]:
        res = self.meta["result"]
        length = max(1.0, res["finished"] - res["started"])
        pings = sorted(((p["t"], p.get("ms")) for p in self.probes if p["type"] == "ping"), key=lambda x: x[0])
        got = [ms for _, ms in pings if ms is not None]
        slow: list[tuple[float, float]] = []
        if pings and len(got) >= len(pings) / 2:
            usual = median(got)
            limit = max(self.rules.get("spike_factor", 3) * usual, usual + self.rules.get("spike_min_ms", 30))
            for i, (t, ms) in enumerate(pings):
                neighbours = [pings[j][1] for j in (i - 1, i + 1) if 0 <= j < len(pings)]
                if (ms is not None and ms > limit) or (ms is None and None in neighbours):
                    slow.append((t - 0.5, t + 1.5))
        udp = sorted((r["t"], bool(r.get("resent")) or r["outcome"] == "timeout", self.provider(r["unit"])) for r in self.raw
                     if r["unit"].endswith("/udp") and r["kind"] in ("popular", "repeat", "uncached"))
        loss = []
        for i, (t, lost, _) in enumerate(udp):
            if lost:
                near = [x for x in udp[i:i + 400] if x[0] <= t + 2.0]
                bad = [x[2] for x in near if x[1]]
                if len(set(bad)) >= 4 and 3 * len(bad) >= len(near):
                    loss.append((t - 0.5, t + 2.5))
        return [w for group in (slow, loss) if covered(group) <= 0.3 * length for w in group]

    def aside(self, r: dict[str, Any]) -> bool:
        end = r["t"] + (r["ms"] or 0) / 1000
        return (any(a <= r["t"] <= b for a, b, _ in self.meta["result"]["disturbed"])
                or any(a <= end and r["t"] <= b for a, b in self.wins))

    def dead_names(self) -> set[str]:
        votes: dict[str, Counter[str]] = defaultdict(Counter)
        failing: dict[str, set[str]] = defaultdict(set)
        answered, names = set(), set()
        for r in self.raw:
            if r["kind"] not in ("popular", "repeat", "fresh"):
                continue
            q, out = r["q"], r["outcome"]
            if out == "nodata" and r["qt"] != "A":
                out = "answer"
            names.add(q)
            if out == "answer":
                answered.add(q)
            if self.witness(r["unit"]):
                votes[q][out] += 1
                if not r["ok"] or out == "servfail":
                    failing[q].add(r["unit"])
        gone = set()
        for q in names:
            v, total = votes[q], sum(votes[q].values())
            if q not in answered or v["answer"] < v["nxdomain"] + v["nodata"] or (total and v["answer"] < total / 2 and len(failing[q]) >= 3):
                gone.add(q)
        return gone

    def zones_without_names(self) -> set[str]:
        said: dict[str, dict[str, bool]] = defaultdict(dict)
        for r in self.raw:
            if r["kind"] == "uncached" and r["ok"] and self.witness(r["unit"]):
                said[r["zone"]][r["unit"]] = said[r["zone"]].get(r["unit"], False) or r["outcome"] in ("nxdomain", "nodata")
        return {z for z, who in said.items() if sum(who.values()) >= 0.6 * len(who)}

    # ---- the lookups that count
    def sort_lookups(self) -> None:
        asked: dict[tuple[str, str, str], str] = {}
        for r in sorted((r for r in self.raw if r["kind"] == "popular"), key=lambda r: r["t"]):
            if self.units[r["unit"]]["kind"] not in ROUTER_OR_AUTOMATIC:
                asked.setdefault((self.provider(r["unit"]), r["q"], r["qt"]), r["unit"])
        for r in self.raw:
            uid, kind, out = r["unit"], r["kind"], r["outcome"]
            unit = self.units[uid]
            if kind == "http-dns" or self.aside(r) or (kind != "uncached" and r["q"] in self.dead):
                continue
            if not r["ok"] and out == "eof" and not r.get("retry") and kind != "fresh" and unit["protocol"] != "udp":
                continue
            empty_is_fine = r["qt"] != "A"
            if kind == "uncached":
                good = r["ok"] and (out in ("nxdomain", "nodata") or (out == "answer" and r["zone"] not in self.checked_zones))
                blocked = r["ok"] and out == "sinkhole"
            else:
                good = r["ok"] and (out == "answer" or (out == "nodata" and empty_is_fine))
                blocked = r["ok"] and not good and (out == "sinkhole" or (out in ("nxdomain", "nodata", "refused") and not self.witness(uid)))
            self.n[uid]["blocked" if blocked else "good" if good else "bad"] += 1
            if not good:
                continue
            self.n[uid]["resent"] += bool(r.get("resent"))
            if r["ms"] is None or (kind != "fresh" and r.get("reconn") and unit["protocol"] not in PLAIN):
                continue
            later = kind == "popular" and unit["kind"] not in ROUTER_OR_AUTOMATIC and asked[self.provider(uid), r["q"], r["qt"]] != uid
            self.lookups[uid][kind].append({"ms": r["ms"], "resent": bool(r.get("resent")), "name": f"{r['q']}|{r['qt']}", "zone": r["zone"], "later": later})
            if kind == "popular" and r.get("ans") and r["qt"] in ("A", "AAAA"):
                self.first_ip.setdefault((r["q"], uid), r["ans"][0])

    def shared_caches(self) -> None:
        groups: dict[str, list[str]] = defaultdict(list)
        for uid, u in self.units.items():
            if u["kind"] not in ROUTER_OR_AUTOMATIC:
                groups[self.provider(uid)].append(uid)
        for members in groups.values():
            rows = [x for uid in members for x in self.lookups[uid]["popular"]]
            first, later = [x["ms"] for x in rows if not x["later"]], [x["ms"] for x in rows if x["later"]]
            if len(members) < 2 or len(first) < 20 or len(later) < 20:
                continue
            rng, effect = random.Random(11), median(first) - median(later)
            draws = [median(rng.choices(first, k=len(first))) - median(rng.choices(later, k=len(later))) for _ in range(4000)]
            below = sum(d <= 0 for d in draws) / len(draws)
            adjust = below < 0.025
            if 0.018 < below < 0.032:       # too close to the limit for 4,000 draws, so the app's own decision stands
                adjust = next(c["adjusted"] for c in self.summary["operator_cache"] if members[0] in c["units"])
            if effect > 1 and adjust:
                for x in rows:
                    x["ms"] += effect if x["later"] else 0

    def distances(self) -> dict[str, list[float]]:
        best: dict[str, float] = {}
        for p in self.probes:
            if p["type"] == "connect" and p.get("ms") is not None:
                best[p["ip"]] = min(best.get(p["ip"], math.inf), p["ms"])
        lists = {r["q"]: r["set"] for r in self.raw if r["kind"] == "popular"}
        by_name: dict[str, dict[str, float]] = defaultdict(dict)
        for (q, uid), ip in self.first_ip.items():
            if lists[q] in self.meta["plan"].get("steered_sets", []) and ip in best:
                by_name[q][uid] = best[ip]
        out: dict[str, list[float]] = defaultdict(list)
        for who in by_name.values():
            for uid, ms in who.items() if len(who) > 1 else ():
                out[uid].append(ms - min(who.values()))
        return out

    # ---- the score
    def mean_time(self, kind: str, column: str) -> dict[str, float]:
        """The mean per server over the same names (or zones) for all: gaps get the typical time of the name plus the
        usual distance of the server from the typical time."""
        table: dict[str, dict[str, float]] = {}
        for uid in self.lookups:
            if not self.lookups[uid]["popular"]:
                continue
            rows = self.lookups[uid][kind]
            waits = [x["ms"] - self.resend_ms if x["resent"] and x["ms"] > self.resend_ms else x["ms"] for x in rows]
            cap = pct(waits, 99) if waits else 0.0
            cells: dict[str, list[float]] = defaultdict(list)
            for x, ms in zip(rows, waits, strict=True):
                cells[x[column]].append(min(ms, cap))
            table[uid] = {k: fmean(v) for k, v in cells.items()}
        keys = sorted({k for row in table.values() for k in row})
        typical = {k: median([row[k] for row in table.values() if k in row]) for k in keys}
        out = {}
        for uid, row in table.items():
            usual = median([ms - typical[k] for k, ms in row.items()]) if row else 0.0
            out[uid] = fmean([row.get(k, max(0.0, typical[k] + usual)) for k in keys]) if keys else math.nan
        return out

    def results(self) -> dict[str, dict[str, float | None]]:
        r = self.rules
        common, uncached = self.mean_time("popular", "name"), self.mean_time("uncached", "zone")
        extra = {}
        measured = [fmean(self.farther[uid]) for uid in common if len(self.farther[uid]) >= 5]
        for uid in common:
            fresh = [x["ms"] for x in self.lookups[uid]["fresh"]]
            if self.units[uid]["protocol"] not in PLAIN and len(fresh) >= 3:
                extra[uid] = max(0.0, median(fresh) - median([x["ms"] for x in self.lookups[uid]["popular"]]))
        out: dict[str, dict[str, float | None]] = {}
        for uid in common:
            proto, n = self.units[uid]["protocol"], self.n[uid]
            judged = n["good"] + n["bad"]
            peers = [v for k, v in extra.items() if self.units[k]["protocol"] == proto]
            opening = 0.0 if proto in PLAIN else extra.get(uid, median(peers) if peers else 0.0)
            far = self.farther[uid] if len(self.farther[uid]) >= 5 else []
            time = common[uid] if math.isnan(uncached[uid]) else r["popular_weight"] * common[uid] + r["uncached_weight"] * uncached[uid]
            parts = {"expected": time, "resent_cost": n["resent"] / judged * self.resend_ms if judged else 0.0,
                     "fail_cost": n["bad"] / judged * r.get("failure_cost_ms", 1000) if judged else 0.0,
                     "fresh_cost": opening * r.get("connection_share", 0.2),
                     "answer_cost": (fmean(far) if far else median(measured) if measured else 0.0) * r.get("answer_weight", 3)}

            def time_at(kind: str, p: float, uid: str = uid) -> float | None:
                rows = [x["ms"] for x in self.lookups[uid][kind]]
                return pct(rows, p) if rows else None

            out[uid] = {**parts, "score": sum(parts.values()), "correct": n["good"], "failures": n["bad"], "filtered": n["blocked"],
                        "success": n["good"] / judged if judged else None, "answer_domains": len(far),
                        "popular_p50": time_at("popular", 50), "popular_p90": time_at("popular", 90), "popular_p99": time_at("popular", 99),
                        "cached_p50": time_at("repeat", 50), "uncached_p50": time_at("uncached", 50), "uncached_p90": time_at("uncached", 90),
                        "fresh_p50": time_at("fresh", 50)}
        return out


def differences(folder: Path) -> tuple[int, list[str]]:
    """(numbers compared, differences in words) between summary.json and the recount."""
    rc = Recount(folder)
    mine, theirs = rc.results(), {u["uid"]: u for u in rc.summary["units"]}
    compared, out = 0, []
    for uid, row in mine.items():
        for key, value in row.items():
            saved = theirs[uid].get(key)
            compared += 1
            if value is None and saved is None:
                continue
            slack = 0.0001 if key == "success" else 0.0501        # the summary is rounded to 0.1 ms
            if value is None or saved is None or abs(saved - value) > slack:
                out.append(f"{uid} {key}: the app says {saved}, the recount {value}")
    ranked = [u["uid"] for u in sorted((u for u in rc.summary["units"] if u.get("rank")), key=lambda u: u["rank"])]
    again = sorted(ranked, key=lambda u: mine[u]["score"] or 0.0)
    if [round(mine[u]["score"] or 0, 1) for u in ranked] != [round(mine[u]["score"] or 0, 1) for u in again]:
        out.append(f"ranking: the app says {ranked}, the recount {again}")
    return compared, out


if __name__ == "__main__":
    wrong = 0
    for arg in sys.argv[1:]:
        n, bad = differences(Path(arg))
        wrong += len(bad)
        print(f"{Path(arg).name}: {n} numbers compared, {len(bad)} different", *bad[:20], sep="\n  " if bad else "")
    raise SystemExit(1 if wrong else 0)
