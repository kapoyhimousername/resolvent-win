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
    runs = [{"run_id": s["run_id"], "profile": s.get("profile"), "time_of_day": s.get("time_of_day", ""),
             "started": s.get("started"), "network": (s.get("network") or {}).get("name") or s.get("mode", ""),
             "imported": bool(s.get("imported"))} for s in summaries]
    rows: dict[str, dict[str, Any]] = {}
    for i, s in enumerate(summaries):
        for u in s.get("units", []):
            row = rows.setdefault(u["uid"], {"uid": u["uid"], "label": u["label"], "cells": [None] * len(summaries)})
            row["cells"][i] = {"score": u.get("score"), "lo": (u.get("score_ci") or [None, None])[0],
                               "hi": (u.get("score_ci") or [None, None])[1], "rank": u.get("rank"),
                               "tied_best": u.get("tied_best"), "eligible": u.get("eligible"),
                               "why_not": u.get("why_not", "")}
    ordered = sorted(rows.values(), key=lambda r: (
        -sum(1 for c in r["cells"] if c and c["eligible"]),
        _mean([c["score"] for c in r["cells"] if c and c["score"] is not None]) or 1e9))
    return {"runs": runs, "rows": ordered}


def _mean(xs: list[float]) -> float | None:
    return sum(xs) / len(xs) if xs else None


def decision(summaries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The decision rule, per network. Imported 1.2.0 runs are shown in comparisons but not counted."""
    by_net: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for s in summaries:
        net = s.get("network") or {}
        if s.get("imported") or not net.get("id") or s.get("profile") not in DECIDING_PROFILES or s.get("stop_reason"):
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
        out.append({"network_id": nid, "network": name, "runs": n, "peak": len(peak), "off_peak": len(off),
                    "days": len(days), "ready": ready, "verdict": verdict, "picks": [p["uid"] for p in picks],
                    # Shown as "how often each resolver was tied with the best", so most often first, then the
                    # lower mean score. The window shows the first 12.
                    "tally": sorted(tally.values(), key=lambda t: (-t["tied"], t["mean_score"] or 1e9))})
    return out
