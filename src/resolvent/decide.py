"""Compare runs, decide across runs, and import runs from Resolvent 1.2.0.

The decision rule: one run is one time of day, and resolver speed here changes with the time of day.
So Resolvent recommends a resolver for a network only after four Standard (or Thorough) runs on that
network: two at peak and two off-peak, on at least two different days. A resolver is recommended when
it ranks tied with the best in at least three of every four of those runs and passes the reliability
checks in all of them.

compare() lines up any runs you pick, from any network, so you can look at them side by side. It
does not make a recommendation unless the runs meet the rule above.
"""

from __future__ import annotations

import json
import math
import shutil
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

from . import __version__, analyze, paths, report
from .config import Config

DECIDING_PROFILES = ("standard", "thorough")


def imported_dir() -> Path:
    return paths.reports_dir() / "imported"


def find_runs(root: Path | None = None) -> list[Path]:
    roots = [root] if root else [paths.reports_dir() / "runs", imported_dir()]
    out: list[Path] = []
    for r in roots:
        if r.exists():
            out += [p.parent for p in r.glob("*/run.json")]
    return sorted(out, key=lambda p: p.name)


def is_imported(run: Path) -> bool:
    return (run / "imported.json").exists()


def load_summary(run: Path, cfg: Config | None = None) -> dict[str, Any]:
    """The run's summary.json, rebuilt first when an older version of Resolvent wrote it, or when the scoring
    settings or the device list changed since it was judged (then it is judged by the current ones)."""
    s = run / "summary.json"
    stale, rejudge = True, False
    scoring = analyze.scoring_of(cfg.analysis) if cfg else None
    if s.exists():
        try:
            old = json.loads(s.read_text(encoding="utf-8"))
            stale = old.get("analyzed_by") != __version__
            rejudge = (not stale and cfg is not None and (run / "raw.jsonl").exists()
                       and old.get("judged_with") != report.judged_with(scoring or {}, cfg))
        except (OSError, json.JSONDecodeError):
            stale = True
    if stale:
        report.write_all(run, analyze.analyze(run, scoring), cfg)
    elif rejudge:
        try:
            report.write_all(run, analyze.analyze(run, scoring), cfg)
        except Exception as e:  # noqa: BLE001 - the test still shows, judged by the settings it was saved with
            print(f"{run.name} could not be judged again: {type(e).__name__}: {e}", file=sys.stderr)
    data: dict[str, Any] = json.loads(s.read_text(encoding="utf-8"))
    if is_imported(run):
        data["imported"] = json.loads((run / "imported.json").read_text(encoding="utf-8"))
    html = run / "report.html"
    if not html.exists():       # tests analyzed before the HTML report existed get one now
        try:
            html.write_text(report.html_report(data), encoding="utf-8")
        except (OSError, KeyError, TypeError, ValueError) as e:     # the results still show without it
            print(f"report.html for {run.name} could not be written: {type(e).__name__}: {e}", file=sys.stderr)
    return data


def import_runs(src: Path, cfg: Config | None = None) -> tuple[list[str], list[str]]:
    """Copy Resolvent 1.2.0 run folders (each with run.json and raw.jsonl) into Documents\\Resolvent\\imported,
    then analyze them with the current rules. The originals are not changed. Returns (imported, skipped)."""
    done, skipped = [], []
    candidates = [src] if (src / "run.json").exists() else [p.parent for p in src.glob("*/run.json")]
    dest_root = imported_dir()
    dest_root.mkdir(parents=True, exist_ok=True)
    for run in sorted(candidates):
        if not (run / "raw.jsonl").exists():
            skipped.append(f"{run.name}: no raw.jsonl")
            continue
        dest = dest_root / run.name
        if dest.exists():
            skipped.append(f"{run.name}: already imported")
            continue
        shutil.copytree(run, dest, ignore=shutil.ignore_patterns("*.html", "summary.json", "*.csv", "*.txt"))
        try:
            meta = json.loads((dest / "run.json").read_text(encoding="utf-8"))
            (dest / "imported.json").write_text(json.dumps({
                "source": f"Resolvent {meta.get('version', '1.x')} on Linux", "from": str(run),
                "imported": datetime.now().isoformat(timespec="seconds"), "read_only": True,
                "mode": meta.get("mode", "")}, indent=1), encoding="utf-8")
            load_summary(dest, cfg)
            done.append(run.name)
        except Exception as e:  # noqa: BLE001
            shutil.rmtree(dest, ignore_errors=True)
            skipped.append(f"{run.name}: could not be analyzed ({type(e).__name__}: {e})"[:200])
    return done, skipped


def _day(ts: float | None) -> str:
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d") if ts else ""


def compare(summaries: list[dict[str, Any]]) -> dict[str, Any]:
    """Line up runs: one row per resolver address and protocol, one column per run."""
    runs = [{"run_id": s["run_id"], "profile": s.get("profile"), "profile_title": s.get("profile_title", s.get("profile")),
             "time_of_day": s.get("time_of_day", ""), "started": s.get("started"),
             "network": (s.get("network") or {}).get("name") or s.get("mode", ""),
             "network_id": (s.get("network") or {}).get("id") or "",
             "provider": ((s.get("network") or {}).get("provider") or {}).get("label", ""),
             "provider_shown": ((s.get("network") or {}).get("provider") or {}).get("shown", ""),
             "warm": bool((s.get("previous_on_network") or {}).get("warm")),
             "gap_minutes": (s.get("previous_on_network") or {}).get("gap_minutes"),
             "counted": not s.get("imported") and not s.get("stop_reason") and s.get("profile") in DECIDING_PROFILES,
             "imported": bool(s.get("imported"))} for s in summaries]
    rows: dict[str, dict[str, Any]] = {}
    for i, s in enumerate(summaries):
        for u in s.get("units", []):
            row = rows.setdefault(u["uid"], {"uid": u["uid"], "label": u["label"], "protocol": u.get("protocol"),
                                             "baseline": bool(u.get("baseline")), "cells": [None] * len(summaries)})
            row["cells"][i] = {"score": u.get("score"), "lo": (u.get("score_ci") or [None, None])[0],
                               "hi": (u.get("score_ci") or [None, None])[1], "rank": u.get("rank"),
                               "tied_best": u.get("tied_best"), "eligible": u.get("eligible"),
                               "why_not": u.get("why_not", "")}
    ordered = sorted(rows.values(), key=lambda r: (
        -sum(1 for c in r["cells"] if c and c["eligible"]),
        _mean([c["score"] for c in r["cells"] if c and c["score"] is not None]) or 1e9))
    ids = {r["network_id"] for r in runs if r["network_id"]}
    return {"runs": runs, "rows": ordered, "same_network": len(ids) == 1 and all(r["network_id"] for r in runs),
            "networks": sorted({r["network"] for r in runs}), "providers": sorted({r["provider"] for r in runs} - {""}),
            "provider_numbers": sorted({r["provider_shown"] for r in runs} - {""})}


def _mean(xs: list[float]) -> float | None:
    return sum(xs) / len(xs) if xs else None


def _cell(s: dict[str, Any], uid: str) -> dict[str, Any] | None:
    u = next((u for u in s.get("units", []) if u["uid"] == uid), None)
    if u is None:
        return None
    return {"tied": bool(u.get("tied_best")), "rank": u.get("rank"), "score": u.get("score"),
            "eligible": bool(u.get("eligible")), "why_not": u.get("why_not", "")}


def _baseline(s: dict[str, Any]) -> dict[str, Any] | None:
    """This network's own DNS in one test (the router, usually): the line every resolver is compared with."""
    base = [u for u in s.get("units", []) if (u.get("baseline") or u.get("kind") == "network") and u.get("score") is not None]
    return min(base, key=lambda u: u["score"]) if base else None


def _baseline_stats(runs: list[dict[str, Any]]) -> dict[str, Any] | None:
    scores = [b["score"] for b in (_baseline(s) for s in runs) if b]
    if not scores:
        return None
    return {"mean": round(sum(scores) / len(scores), 1), "runs": len(scores)}


def _device_decisions(runs: list[dict[str, Any]], need_tied: int, ready: bool) -> list[dict[str, Any]]:
    """Per device: the servers it was told to use most often across these tests, in how many tests they won
    (the first one tied with the best, the others ranked), and how much faster or slower they were than this network's DNS in each test.
    With current servers known, says whether to keep them."""
    out = []
    names: dict[str, str] = {}
    by_dev: dict[str, list[tuple[dict[str, Any], dict[str, Any]]]] = defaultdict(list)
    for s in runs:
        for d in s.get("devices", []):
            by_dev[d["device_id"]].append((s, d))
            names[d["device_id"]] = d.get("name", d["device_id"])
    for did, pairs in by_dev.items():
        counts: dict[tuple[str, ...], int] = defaultdict(int)
        for _, d in pairs:
            if d.get("picks"):
                counts[tuple(d["picks"])] += 1
        if not counts:
            out.append({"device_id": did, "name": names[did], "picks": [], "labels": [], "won": 0, "runs": len(pairs),
                        "deltas": [], "keep": False, "current": [], "verdict": "No server it can use was ranked in these tests."})
            continue
        best = max(counts.items(), key=lambda kv: (kv[1], -len(kv[0])))[0]
        primary = best[0]
        won, deltas, labels = 0, [], {}
        for s, d in pairs:
            units = {u["uid"]: u for u in s.get("units", [])}
            # A test counts as won when the first pick was tied with the best this device could use in it
            # (its range overlaps that one's, the same rule as the network's decision), and every other pick
            # could be ranked.
            mine = units.get(primary) or {}
            top = units.get((d.get("picks") or [""])[0]) or {}
            lo, hi = (mine.get("score_ci") or [None, None])[0], (top.get("score_ci") or [None, None])[1]
            if mine.get("eligible") and lo is not None and hi is not None and lo <= hi \
                    and all((units.get(x) or {}).get("eligible") for x in best):
                won += 1
            for uid in best:
                if uid in units:
                    labels[uid] = units[uid]["label"]
            base = _baseline(s)
            u = units.get(primary)
            if base and u and u.get("score") is not None:
                deltas.append(round(u["score"] - base["score"], 1))
        current = [c[1] for c in (pairs[-1][1].get("current") or []) if c[1]]
        keep = bool(current) and primary in current
        n = len(pairs)
        if not ready:
            verdict = "Not enough tests yet. So far: " + " and ".join(labels.get(u, u) for u in best) + f", picked in {won} of {n}."
        elif won >= need_tied and not keep:
            verdict = "Change to " + " and ".join(labels.get(u, u) for u in best) + "."
        elif keep:
            verdict = "Keep what it uses now: it was among the best in " + f"{won} of {n} tests."
        else:
            verdict = "Keep what it uses now: no choice won in three of every four tests."
        out.append({"device_id": did, "name": names[did], "picks": list(best), "labels": [labels.get(u, u) for u in best],
                    "won": won, "runs": n, "deltas": deltas,
                    "delta_mean": round(sum(deltas) / len(deltas), 1) if deltas else None,
                    "delta_lo": min(deltas) if deltas else None, "delta_hi": max(deltas) if deltas else None,
                    "keep": keep, "current": current, "verdict": verdict})
    return out


def _next_test(peak: list, off: list, days: set, ready: bool) -> str:
    if ready:
        return "Enough tests to decide. More tests at both times keep the decision current."
    if len(peak) < 2 and len(peak) <= len(off):
        return "Run a Standard test at peak, the evening hours set for this network" + (" on another day." if len(days) < 2 else ".")
    if len(off) < 2:
        return "Run a Standard test off-peak, outside the evening hours" + (" on another day." if len(days) < 2 else ".")
    if len(peak) < 2:
        return "Run a Standard test at peak, the evening hours set for this network."
    return "Run a Standard test on another day."


def decision(summaries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The decision rule, per network. Imported 1.2.0 runs are shown in comparisons but not counted."""
    by_net: dict[str, list[dict[str, Any]]] = defaultdict(list)
    not_counted: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for s in summaries:
        net = s.get("network") or {}
        if not net.get("id"):
            continue
        why = ("imported" if s.get("imported") else "stopped" if s.get("stop_reason")
               else "custom" if s.get("profile") == "custom"
               else "length" if s.get("profile") not in DECIDING_PROFILES else "")
        if why:
            not_counted[net["id"]][why] += 1
            continue
        by_net[net["id"]].append(s)
    out = []
    for nid, runs in by_net.items():
        peak = [s for s in runs if s.get("time_of_day") == "peak"]
        off = [s for s in runs if s.get("time_of_day") == "off-peak"]
        days = {_day(s.get("started")) for s in runs}
        ready = len(peak) >= 2 and len(off) >= 2 and len(days) >= 2
        need = []
        if len(peak) < 2:
            need.append(f"{2 - len(peak)} more at peak")
        if len(off) < 2:
            need.append(f"{2 - len(off)} more off-peak")
        if len(days) < 2:
            need.append("a run on another day")
        n = len(runs)
        tally: dict[str, dict[str, Any]] = {}
        for s in runs:
            for u in s.get("units", []):
                t = tally.setdefault(u["uid"], {"uid": u["uid"], "label": u["label"], "kind": u.get("kind"),
                                                "protocol": u.get("protocol"), "runs": 0, "eligible": 0, "tied": 0,
                                                "scores": []})
                t["runs"] += 1
                t["eligible"] += 1 if u.get("eligible") else 0
                t["tied"] += 1 if u.get("tied_best") else 0
                if u.get("score") is not None:
                    t["scores"].append(u["score"])
        need_tied = max(1, math.ceil(0.75 * n))
        picks = sorted((t for t in tally.values() if t["runs"] == n and t["eligible"] == n and t["tied"] >= need_tied),
                       key=lambda t: _mean(t["scores"]) or 1e9)
        for t in tally.values():
            t["mean_score"] = _mean(t["scores"])
            del t["scores"]
        name = (runs[-1].get("network") or {}).get("name", nid)
        if not ready:
            verdict = "Not enough runs to decide yet: " + ", ".join(need) + "."
        elif picks:
            verdict = "Recommended: " + ", ".join(p["label"] for p in picks[:3]) + "."
        else:
            verdict = "No resolver was tied with the best in three of every four runs. Keep what you use now."
        runs_sorted = sorted(runs, key=lambda s: s.get("started") or 0)
        top = [t["uid"] for t in sorted(tally.values(), key=lambda t: (-t["tied"], t["mean_score"] or 1e9))[:12]]
        grid = [{"uid": uid, "label": tally[uid]["label"], "cells": [_cell(s, uid) for s in runs_sorted]} for uid in top]
        warm = [s["run_id"] for s in runs_sorted if (s.get("previous_on_network") or {}).get("warm")]
        providers = sorted({(s.get("network") or {}).get("provider", {}).get("label", "") for s in runs_sorted} - {""})
        out.append({"network_id": nid, "network": name, "runs": n, "peak": len(peak), "off_peak": len(off),
                    "days": len(days), "ready": ready, "verdict": verdict, "picks": [p["uid"] for p in picks],
                    "need": need, "need_tied": need_tied, "next": _next_test(peak, off, days, ready),
                    "run_list": [{"run_id": s["run_id"], "started": s.get("started"), "time_of_day": s.get("time_of_day", ""),
                                  "profile": s.get("profile"), "warm": s["run_id"] in warm} for s in runs_sorted],
                    "grid": grid, "warm_runs": warm, "providers": providers,
                    "baseline": _baseline_stats(runs_sorted),
                    "devices": _device_decisions(runs_sorted, need_tied, ready),
                    "not_counted": dict(not_counted.get(nid, {})),
                    # Shown as "how often each resolver was tied with the best", so most often first, then the
                    # lower mean score. The window shows the first 12.
                    "tally": sorted(tally.values(), key=lambda t: (-t["tied"], t["mean_score"] or 1e9))})
    return out
