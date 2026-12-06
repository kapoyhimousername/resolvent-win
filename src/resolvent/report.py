"""Write a run's results: summary.json (for the app and for comparing runs), results.csv, summary.txt."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from . import __version__, recommend
from .analyze import Analysis, UnitResult
from .config import Config
from .plan import PROTO_LABEL
from .stats import fmt_ms, fmt_pct, median, percentile


def _r(v: float | None, nd: int = 1) -> float | None:
    return None if v is None else round(v, nd)


def unit_dict(u: UnitResult) -> dict[str, Any]:
    return {
        "uid": u.uid, "label": u.label, "resolver_id": u.resolver_id, "name": u.name, "operator": u.operator,
        "kind": u.kind, "filtering": u.filtering, "ecs": u.ecs, "protocol": u.protocol, "family": u.family,
        "ip": u.ip, "host": u.host, "eligible": u.eligible, "why_not": u.why_not, "disabled": u.disabled,
        "rank": u.rank, "tied_best": u.tied_best, "baseline": u.baseline, "reference": u.reference,
        "score": _r(u.score), "score_ci": [_r(u.score_ci[0]), _r(u.score_ci[1])],
        "expected": _r(u.expected), "fail_cost": _r(u.fail_cost), "answer_excess": _r(u.answer_excess),
        "answer_far": _r(u.answer_far, 3), "answer_domains": u.answer_domains,
        "everyday": _r(u.everyday), "everyday_ci": [_r(u.everyday_ci[0]), _r(u.everyday_ci[1])],
        "popular_p50": _r(u.p("popular", 50)), "popular_p90": _r(u.p("popular", 90)),
        "popular_p99": _r(u.p("popular", 99)), "cached_p50": _r(median(u.cached)),
        "uncached_p50": _r(median(u.uncached)), "uncached_p90": _r(percentile(u.uncached, 90)),
        "fresh_p50": _r(median(u.fresh)), "connect_p50": _r(median(u.connect_ms)),
        "by_qtype": {k: _r(v) for k, v in u.by_qtype.items()},
        "success": _r(u.success, 4), "success_lo": _r(u.success_lo, 4), "sent": u.sent, "correct": u.correct,
        "failures": u.failures, "failure_kinds": dict(u.failure_kinds), "filtered": u.blocked,
        "wrong_nx": u.wrong_nx, "hijack": u.hijack, "excluded": u.excluded, "spike_set_aside": u.spike_set_aside,
        "excused": u.excused, "resent": u.resent, "reconnects": u.reconnects, "reconnect_base": u.reconnect_base,
        "drops": u.drops, "retries": u.retries, "tc": u.tc, "http_versions": dict(u.http_versions),
        "https_ttfb": _r(u.https_ttfb), "https_sites": u.https_sites, "as_top": u.as_top,
        "backoff_pauses": u.backoff_pauses, "timeline": [[m, _r(v)] for m, v in u.timeline],
        "rounds": [[r, _r(v)] for r, v in u.rounds], "n_popular": len(u.popular), "n_uncached": len(u.uncached),
    }


def build_summary(run_dir: Path, a: Analysis, cfg: Config | None) -> dict[str, Any]:
    meta = a.meta
    res = meta.get("result", {})
    devices = recommend.for_devices(a, cfg.devices) if cfg else []
    local = {k: v for k, v in a.local.items() if k != "spike_windows"}
    net = meta.get("network") or {}
    return {
        "analyzed_by": __version__, "format": meta.get("format", 1), "run_id": run_dir.name,
        "started": res.get("started"), "finished": res.get("finished"), "stop_reason": res.get("stop_reason", ""),
        "profile": meta.get("profile"), "profile_title": meta.get("profile_title", meta.get("profile")),
        "time_of_day": meta.get("time_of_day", ""), "network": {k: net.get(k) for k in ("id", "name", "kind")},
        "mode": meta.get("mode", "windows"), "choices": meta.get("choices", {}),
        "weights": list(a.weights), "failure_cost_ms": a.failure_cost_ms, "domain_counts": a.domain_counts,
        "dead_domains": a.dead_domains, "unstable_domains": a.unstable_domains,
        "excluded_records": a.excluded_records, "local": local, "probe_counts": a.probe_counts,
        "units": [unit_dict(u) for u in sorted(a.units, key=lambda x: (x.rank is None, x.rank or 0, x.label))],
        "headline": recommend.headline(a), "devices": [d.to_dict() for d in devices],
        "events": [{k: e.get(k) for k in ("t", "what", "detail", "level")} for e in a.events],
        "skipped": meta.get("plan", {}).get("skipped", []), "checks": meta.get("checks", {}),
    }


CSV_COLS = ["rank", "label", "resolver_id", "protocol", "family", "ip", "host", "eligible", "tied_best", "score",
            "score_lo", "score_hi", "expected", "fail_cost", "answer_excess", "popular_p50", "popular_p90",
            "popular_p99", "cached_p50", "uncached_p50", "fresh_p50", "success", "failures", "filtered", "resent",
            "spike_set_aside", "reconnects", "https_ttfb", "why_not"]


def write_csv(p: Path, summary: dict[str, Any]) -> None:
    with open(p, "w", newline="", encoding="utf-8-sig") as fh:   # with BOM, so Excel reads it as UTF-8
        w = csv.writer(fh)
        w.writerow(CSV_COLS)
        for u in summary["units"]:
            row = dict(u, score_lo=u["score_ci"][0], score_hi=u["score_ci"][1])
            w.writerow(["" if row.get(c) is None else row.get(c) for c in CSV_COLS])


def text_summary(summary: dict[str, Any]) -> str:
    lines = [f"Resolvent {summary['analyzed_by']}: {summary['profile_title']} run {summary['run_id']}",
             f"Network: {summary['network'].get('name') or 'unknown'} ({summary['time_of_day'] or 'time unknown'})", ""]
    if summary["stop_reason"]:
        lines += [f"The run ended early: {summary['stop_reason']}.", ""]
    lines += summary["headline"] + [""]
    loc = summary["local"]
    if loc.get("ping_available") is False:
        lines.append("Your router did not answer ping, so local spikes could not be measured or set aside.")
    elif loc.get("ping_samples"):
        lines.append(f"Gateway ping: usual {fmt_ms(loc.get('ping_usual_ms'))} ms, {loc.get('spikes', 0)} spikes "
                     f"({fmt_pct(loc.get('spike_share'), 0)} of the run)."
                     + (" The local network was too unstable to set spikes aside." if loc.get("unstable") else ""))
    lines.append("")
    lines.append(f"{'#':>3}  {'Resolver':<46} {'Score':>8} {'Range':>17} {'Typical':>8} {'OK':>7}")
    for u in summary["units"]:
        if not u["eligible"]:
            continue
        rng = f"{fmt_ms(u['score_ci'][0])} to {fmt_ms(u['score_ci'][1])}"
        tie = " =" if u["tied_best"] else ""
        lines.append(f"{u['rank'] or '':>3}  {u['label'][:46]:<46} {fmt_ms(u['score']):>8} {rng:>17} "
                     f"{fmt_ms(u['everyday']):>8} {fmt_pct(u['success'], 1):>7}{tie}")
    bad = [u for u in summary["units"] if not u["eligible"]]
    if bad:
        lines += ["", "Not ranked:"] + [f"  {u['label']}: {u['why_not']}" for u in bad]
    for d in summary["devices"]:
        lines += ["", f"{d['name']}: {d['verdict']}"] + [f"  {x}" for x in d["lines"]]
    lines += ["", "Score: the average wait for one everyday lookup in milliseconds, plus a cost for failed lookups "
              "and for answers that point farther away than the best answer. Lower is better. "
              "'=' marks results tied with the best within the measurement range."]
    return "\n".join(lines) + "\n"


def write_all(run_dir: Path, a: Analysis, cfg: Config | None = None) -> dict[str, Any]:
    summary = build_summary(run_dir, a, cfg)
    tmp = run_dir / "summary.json.tmp"
    tmp.write_text(json.dumps(summary, indent=1, default=str), encoding="utf-8")
    tmp.replace(run_dir / "summary.json")
    write_csv(run_dir / "results.csv", summary)
    (run_dir / "summary.txt").write_text(text_summary(summary), encoding="utf-8")
    return summary


def proto_name(p: str) -> str:
    return PROTO_LABEL.get(p, p)
