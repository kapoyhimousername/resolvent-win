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
from .config import Config, for_run
from .plan import METHOD
from .stats import count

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
    with paths.lock_for(run / "judge"):     # the test list and the decision can ask for one test at the same moment
        return _load_summary(run, cfg)


def _load_summary(run: Path, cfg: Config | None) -> dict[str, Any]:
    s = run / "summary.json"
    stale, rejudge = True, False
    try:
        cfg = for_run(json.loads((run / "run.json").read_text(encoding="utf-8")), cfg)
    except (OSError, ValueError, TypeError):
        pass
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
             "counted": not not_counted_why(s), "why": not_counted_why(s),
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
        _mean_or([c["score"] for c in r["cells"] if c and c["score"] is not None], 1e9)))
    ids = {r["network_id"] for r in runs if r["network_id"]}
    # one name per network (by id, or by name for tests without one), the latest name when it was renamed;
    # two networks with one name are told apart by their internet provider, or by a number
    latest: dict[str, dict[str, Any]] = {}
    for r in sorted(runs, key=lambda r: r["started"] or 0):
        latest[r["network_id"] or "name:" + r["network"]] = r
    names = [r["network"] for r in latest.values()]
    named = [(r["network"], r["provider"]) for r in latest.values()]
    networks = []
    for i, r in enumerate(latest.values()):
        dup = names.count(r["network"]) > 1
        # the provider tells them apart unless it is the same too, then a number does
        tag = r["provider"] if r["provider"] and named.count((r["network"], r["provider"])) == 1 else str(i + 1)
        networks.append(r["network"] + (f" ({tag})" if dup else ""))
    return {"runs": runs, "rows": ordered, "same_network": len(ids) == 1 and all(r["network_id"] for r in runs),
            "networks": sorted(networks), "providers": sorted({r["provider"] for r in runs} - {""}),
            "provider_numbers": sorted({r["provider_shown"] for r in runs} - {""})}


def _mean(xs: list[float]) -> float | None:
    return sum(xs) / len(xs) if xs else None


def _mean_or(xs: list[float], none: float) -> float:
    """The mean, or `none` when there is nothing to average (a mean of 0.0 stays 0.0)."""
    m = _mean(xs)
    return none if m is None else m


def _cell(s: dict[str, Any], uid: str) -> dict[str, Any] | None:
    u = next((u for u in s.get("units", []) if u["uid"] == uid), None)
    if u is None:
        return None
    return {"tied": bool(u.get("tied_best")), "rank": u.get("rank"), "score": u.get("score"),
            "eligible": bool(u.get("eligible")), "why_not": u.get("why_not", "")}


def _baseline(s: dict[str, Any]) -> dict[str, Any] | None:
    """This network's own DNS in one test (the router, usually): the line every resolver is compared with."""
    base = [u for u in s.get("units", []) if (u.get("baseline") or u.get("kind") == "network") and u.get("score") is not None
            and u.get("eligible", True)]
    return min(base, key=lambda u: u["score"]) if base else None


def _baseline_stats(runs: list[dict[str, Any]]) -> dict[str, Any] | None:
    scores = [b["score"] for b in (_baseline(s) for s in runs) if b]
    if not scores:
        return None
    return {"mean": round(sum(scores) / len(scores), 1), "runs": len(scores)}


def _action(d: dict[str, Any]) -> str:
    """What one test told the device: use, keep, change or none (tests from before "action" was saved are
    read from the verdict's first word)."""
    if d.get("action"):
        return str(d["action"])
    v = str(d.get("verdict", ""))
    for word, act in (("Change", "change"), ("Keep", "keep"), ("Use", "use")):
        if v.startswith(word):
            return act
    return "none"


def _device_decisions(runs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Per device, across the counted tests that include it (a device added later is judged on its own tests):

    - its own readiness: 2 tests at peak, 2 off-peak, on 2 days, like the network's
    - without current servers: the servers picked most often, and in how many tests the first of them was tied
      with the fastest server this device could use. A recommendation needs that in 3 of every 4 tests.
    - with current servers: how many tests said to change them. A change needs 3 of every 4 tests, and then
      names the servers those tests suggested most often.
    - how much faster or slower the first pick was than Automatic DNS in each test.

    outcome: "wait" (not enough tests), "use", "change", "keep", or "none" (nothing it can use was ranked)."""
    out = []
    names: dict[str, str] = {}
    by_dev: dict[str, list[tuple[dict[str, Any], dict[str, Any]]]] = defaultdict(list)
    for s in runs:
        for d in s.get("devices", []):
            by_dev[d["device_id"]].append((s, d))
            names[d["device_id"]] = d.get("name", d["device_id"])
    for did, pairs in by_dev.items():
        # The servers the device uses now, as saved by the latest test that has them. With them, the question is
        # keep or change, so only the tests that asked it count: tests from before they were entered asked
        # another question, and tests that did not measure any of them (action "none") cannot answer it.
        with_current = [(s, d) for s, d in pairs if d.get("current")]
        entered = [c for c in (with_current[-1][1].get("current") or []) if c and c[0]] if with_current else []
        if entered:
            pairs = [(s, d) for s, d in with_current if _action(d) != "none"] or with_current[-1:]
        n = len(pairs)
        # the network's rule: 3 of every 4 tests, and at least 3 (a recommendation needs 4 tests)
        need = max(3, math.ceil(0.75 * max(4, n)))
        peak = sum(1 for s, _ in pairs if s.get("time_of_day") == "peak")
        off = sum(1 for s, _ in pairs if s.get("time_of_day") == "off-peak")
        ready = peak >= 2 and off >= 2 and len({_day(s.get("started")) for s, _ in pairs}) >= 2
        # the measured ones, from the latest test that measured any
        measured = next(([c[1] for c in (d.get("current") or []) if len(c) > 1 and c[1]]
                         for _, d in reversed(pairs) if any(len(c) > 1 and c[1] for c in (d.get("current") or []))), [])
        current = measured if entered else []
        actions = [_action(d) for _, d in pairs]
        changes = actions.count("change")
        counts: dict[tuple[str, ...], int] = defaultdict(int)
        for (_, d), act in zip(pairs, actions, strict=True):
            # with current servers, the suggestion of the tests that said to change them
            if d.get("picks") and (not entered or act == "change"):
                counts[tuple(d["picks"])] += 1
        if not counts and not current:
            verdict = ("The servers this device uses now were not in these tests. There is no keep or change "
                       "answer yet." if entered else
                       "No server this device can use was reliable enough to rank in these tests.")
            out.append({"device_id": did, "name": names[did], "picks": [], "labels": [], "won": 0, "runs": n,
                        "need": need, "changes": 0, "deltas": [], "keep": False, "current": [],
                        "current_labels": [], "entered": bool(entered), "outcome": "none", "verdict": verdict})
            continue
        best = max(counts.items(), key=lambda kv: (kv[1], -len(kv[0])))[0] if counts else tuple(current)
        primary = best[0]
        won, deltas, labels = 0, [], {}
        for s, d in pairs:
            units = {u["uid"]: u for u in s.get("units", [])}
            # Won: the first pick was tied with the fastest server this device could use in this test (the network
            # decision's rule), and every other pick could be ranked.
            if primary in (d.get("tied") or []) and all((units.get(x) or {}).get("eligible") for x in best):
                won += 1
            for uid in set(best) | set(current):
                if uid in units:
                    labels[uid] = units[uid]["label"]
            base = _baseline(s)
            u = units.get(primary)
            if base and u and u.get("score") is not None:
                deltas.append(round(u["score"] - base["score"], 1))
        names_of = " and ".join(labels.get(u, u) for u in best)
        if not ready:
            outcome = "wait"
            so_far = (f"A change was suggested in {changes} of {count(n, 'test')} so far." if entered
                      else f"So far the tests picked {names_of} most often, in {counts.get(best, 0)} of {count(n, 'test')}.")
            verdict = "No recommendation yet. " + so_far
        elif entered:
            if changes >= need:
                outcome = "change"
                verdict = f"Change to {names_of}. A change was suggested in {changes} of {count(n, 'test')}."
            else:
                outcome = "keep"
                verdict = (f"Keep the servers it uses now. A change was suggested in {changes} of {count(n, 'test')}, and a "
                           f"recommendation needs {need}.")
        elif won >= need:
            outcome = "use"
            verdict = (f"Use {names_of}. It was" if len(best) == 1 else f"Use {names_of}, in that order. The first was") \
                + f" tied with the fastest in {won} of {count(n, 'test')}."
        else:
            outcome = "keep"
            verdict = ("No server was tied with the fastest in 3 of every 4 tests. None is recommended. Enter "
                       "the servers this device uses now in Settings > Devices to get a keep or change answer.")
        out.append({"device_id": did, "name": names[did], "picks": list(best), "labels": [labels.get(u, u) for u in best],
                    "won": won, "runs": n, "need": need, "changes": changes, "deltas": deltas,
                    "delta_mean": round(sum(deltas) / len(deltas), 1) if deltas else None,
                    "delta_lo": min(deltas) if deltas else None, "delta_hi": max(deltas) if deltas else None,
                    "keep": outcome == "keep" and bool(entered), "current": current,
                    "current_labels": [labels.get(u, u) for u in current], "entered": bool(entered),
                    "outcome": outcome, "verdict": verdict})
    return out


NO_COUNTED_NOTE = ("No tests on this network count toward a recommendation yet. A recommendation needs 4 Standard or "
                   "Thorough tests: 2 at peak hours and 2 off-peak, on at least 2 different days. Tests from before "
                   "version 3.0.0 do not count, because they were measured differently.")


def evidence(dec: dict[str, Any] | None, uid: str) -> dict[str, Any]:
    """How the counted tests bear on one server: tied with the fastest in how many of them, and the note shown
    under the dots in the window's hero card and the report. Recommended only by the decision's own rule: the
    tests are enough and the server is among its picks."""
    if not dec:
        return {"tied": 0, "runs": 0, "total": 4, "note": NO_COUNTED_NOTE, "recommended": False}
    t = next((t for t in dec.get("tally", []) if t["uid"] == uid), None)
    tied, n = (t["tied"] if t else 0), int(dec.get("runs", 0))
    need = max(3, math.ceil(0.75 * max(4, n)))
    rec = bool(dec.get("ready")) and uid in (dec.get("picks") or [])
    if rec:
        note = f"Recommended. It was tied with the fastest in {tied} of {count(n, 'test')} and ranked in all of them."
    elif dec.get("ready"):
        note = f"Not recommended. It was tied with the fastest in {tied} of {count(n, 'test')}. "
        missing, unranked = n - int(t["runs"] if t else 0), int(t["runs"] - t["eligible"]) if t else 0
        if tied < need:
            note += f"A recommendation needs {need} of {n}, with the server ranked in every test."
        elif missing:
            note += f"It was not in {missing} of the {count(n, 'test')}, and a recommendation needs it in every test."
        else:
            note += (f"It was not ranked in {unranked} of the {count(n, 'test')}, and a recommendation needs it "
                     "ranked in every test.")
    else:
        note = (f"Tied with the fastest in {tied} of {count(n, 'test')} so far. A recommendation needs at least 4 tests. "
                + str(dec.get("next", "")))
    return {"tied": tied, "runs": n, "total": max(4, n), "note": note, "recommended": rec}


def not_counted_why(s: dict[str, Any]) -> str:
    """Why a test does not count toward a recommendation ("imported", "method", "stopped", "custom", "length"),
    or "" when it counts. "method": measured the way of an earlier version, so its scores cannot be added up with
    newer ones. The Compare picker uses the same rule."""
    return ("imported" if s.get("imported") else "method" if s.get("method", 1) != METHOD else "stopped" if s.get("stop_reason")
            else "custom" if s.get("profile") == "custom"
            else "length" if s.get("profile") not in DECIDING_PROFILES else "")


def _hours(peak_hours: list[int] | None) -> str:
    a, b = (peak_hours or [19, 23])[:2]

    def h(x: int) -> str:
        x %= 24
        return f"{12 if x % 12 == 0 else x % 12} {'AM' if x < 12 else 'PM'}"

    return f"{h(a)} to {h(b)}"


def _next_test(peak: list, off: list, days: set, ready: bool, peak_hours: list[int] | None = None) -> str:
    hours = _hours(peak_hours)
    other_day = " on a different day from the tests so far" if len(days) < 2 else ""
    if ready:
        return ("These tests are enough for a recommendation. Testing again at peak and off-peak hours every few "
                "weeks keeps it up to date.")
    if len(peak) < 2 and len(peak) <= len(off):
        return f"Run a Standard test during peak hours ({hours}){other_day}."
    if len(off) < 2:
        return f"Run a Standard test outside peak hours ({hours}){other_day}."
    if len(peak) < 2:
        return f"Run a Standard test during peak hours ({hours})."
    return "Run a Standard test on a different day from the tests so far."


def decision(summaries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The decision rule, per network. Imported 1.2.0 runs are shown in comparisons but not counted."""
    by_net: dict[str, list[dict[str, Any]]] = defaultdict(list)
    not_counted: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for s in summaries:
        net = s.get("network") or {}
        if not net.get("id"):
            continue
        why = not_counted_why(s)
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
            need.append(f"{2 - len(peak)} more at peak hours")
        if len(off) < 2:
            need.append(f"{2 - len(off)} more off-peak")
        if len(days) < 2:
            need.append("1 on a different day")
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
                       key=lambda t: _mean_or(t["scores"], 1e9))
        for t in tally.values():
            t["mean_score"] = _mean(t["scores"])
            del t["scores"]
        name = (runs[-1].get("network") or {}).get("name", nid)
        if not ready:
            verdict = "No recommendation yet. Tests still needed: " + ", ".join(need) + "."
        elif any(p.get("kind") == "network" for p in picks):
            # The DNS the router hands out keeps up with the fastest: a change would not be felt. Speed is
            # then no reason to change, and the user can decide on other grounds.
            verdict = ("Automatic DNS, the DNS your router gives devices, was tied with the fastest in at least 3 of "
                       "every 4 tests. A change would make no noticeable difference in speed. Filtering or encrypted DNS "
                       "can still be a reason to change.")
        elif picks:
            names = [p["label"] for p in picks[:3]]
            listed = names[0] if len(names) == 1 else ", ".join(names[:-1]) + (", and " if len(names) > 2 else " and ") + names[-1]
            verdict = (f"The fastest {'server' if len(names) == 1 else 'servers'} across these tests "
                       f"{'is' if len(names) == 1 else 'are'} {listed}. "
                       + ("It was" if len(names) == 1 else "Each was") + " tied with the fastest in at least 3 of every 4 tests.")
        else:
            verdict = ("No server was tied with the fastest in 3 of every 4 tests. No change is recommended. Keep "
                       "the DNS servers you use now.")
        runs_sorted = sorted(runs, key=lambda s: s.get("started") or 0)
        top = [t["uid"] for t in sorted(tally.values(), key=lambda t: (-t["tied"], 1e9 if t["mean_score"] is None else t["mean_score"]))[:12]]
        grid = [{"uid": uid, "label": tally[uid]["label"], "cells": [_cell(s, uid) for s in runs_sorted]} for uid in top]
        warm = [s["run_id"] for s in runs_sorted if (s.get("previous_on_network") or {}).get("warm")]
        providers = sorted({(s.get("network") or {}).get("provider", {}).get("label", "") for s in runs_sorted} - {""})
        out.append({"network_id": nid, "network": name, "runs": n, "peak": len(peak), "off_peak": len(off),
                    "days": len(days), "ready": ready, "verdict": verdict, "picks": [p["uid"] for p in picks],
                    "need": need, "need_tied": need_tied,
                    "next": _next_test(peak, off, days, ready, runs_sorted[-1].get("peak_hours")),
                    "peak_hours": runs_sorted[-1].get("peak_hours") or [19, 23],
                    "run_list": [{"run_id": s["run_id"], "started": s.get("started"), "time_of_day": s.get("time_of_day", ""),
                                  "profile": s.get("profile"), "warm": s["run_id"] in warm} for s in runs_sorted],
                    "grid": grid, "warm_runs": warm, "providers": providers,
                    "baseline": _baseline_stats(runs_sorted),
                    "devices": _device_decisions(runs_sorted),
                    "not_counted": dict(not_counted.get(nid, {})),
                    # Shown as "how often each resolver was tied with the best", so most often first, then the
                    # lower mean score. The window shows the first 12.
                    "tally": sorted(tally.values(), key=lambda t: (-t["tied"], 1e9 if t["mean_score"] is None else t["mean_score"]))})
        for t in out[-1]["tally"]:
            t["evidence"] = evidence(out[-1], t["uid"])
    return out
