"""Write a run's results: summary.json (for the app and for comparing runs), results.csv, summary.txt, and
report.html (one page to open in a browser, print, or send)."""

from __future__ import annotations

import csv
import dataclasses
import io
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from . import __version__, paths, recommend
from .analyze import Analysis, UnitResult
from .config import Config
from .plan import PROTO_LABEL
from .stats import count, fmt_ms, fmt_pct, median, percentile

# The parts of the score in the order the bars draw them, and what each one is (the window and the report share these).
PARTS = [("expected", "Lookup time"), ("fresh_cost", "New connections"), ("resent_cost", "Resent lookups"),
         ("answer_cost", "Distant answers"), ("fail_cost", "Failed lookups")]
PART_HELP = {
    "expected": "Mean time of a lookup, with common and uncached domains weighted together.",
    "fresh_cost": "Extra time of the lookups that wait for a new encrypted connection.",
    "resent_cost": "Waiting before a lookup was sent a second time because the first got no answer.",
    "answer_cost": "Extra time to reach the websites when this server's answers point farther away.",
    "fail_cost": "Waiting after lookups that failed.",
}


def _r(v: float | None, nd: int = 1) -> float | None:
    return None if v is None else round(v, nd)


def unit_dict(u: UnitResult) -> dict[str, Any]:
    return {
        "uid": u.uid, "label": u.label, "disabled_kind": u.disabled_kind, "resolver_id": u.resolver_id, "name": u.name, "operator": u.operator,
        "kind": u.kind, "filtering": u.filtering, "ecs": u.ecs, "protocol": u.protocol, "family": u.family,
        "ip": u.ip, "host": u.host, "eligible": u.eligible, "why_not": u.why_not, "disabled": u.disabled,
        "rank": u.rank, "tied_best": u.tied_best, "behind": None if u.behind is None else [_r(x) for x in u.behind], "baseline": u.baseline, "reference": u.reference,
        "score": _r(u.score), "score_ci": [_r(u.score_ci[0]), _r(u.score_ci[1])],
        "expected": _r(u.expected), "fail_cost": _r(u.fail_cost), "answer_excess": _r(u.answer_excess),
        "answer_cost": _r(u.answer_cost),
        "answer_far": _r(u.answer_far, 3), "answer_domains": u.answer_domains,
        "resent_cost": _r(u.resent_cost), "fresh_cost": _r(u.fresh_cost), "fresh_extra": _r(u.fresh_extra),
        "everyday": _r(u.everyday),
        "popular_p50": _r(u.p("popular", 50)), "popular_p90": _r(u.p("popular", 90)),
        "popular_p99": _r(u.p("popular", 99)), "cached_p50": _r(median(u.cached)),
        "uncached_p50": _r(median(u.uncached)), "uncached_p90": _r(percentile(u.uncached, 90)),
        "fresh_p50": _r(median(u.fresh)), "connect_p50": _r(median(u.connect_ms)),
        "burst_p50": _r(median(u.bursts)), "burst_p90": _r(percentile(u.bursts, 90)), "n_bursts": len(u.bursts),
        "by_qtype": {k: _r(v) for k, v in u.by_qtype.items()},
        "success": _r(u.success, 4), "success_lo": _r(u.success_lo, 4), "sent": u.sent, "correct": u.correct,
        "failures": u.failures, "failure_kinds": dict(u.failure_kinds), "filtered": u.blocked,
        "wrong_nx": u.wrong_nx, "hijack": u.hijack, "excluded": u.excluded, "spike_set_aside": u.spike_set_aside,
        "excused": u.excused, "resent": u.resent, "resent_judged": u.resent_judged, "reconnects": u.reconnects, "reconnect_base": u.reconnect_base,
        "drops": u.drops, "retries": u.retries, "tc": u.tc, "http_versions": dict(u.http_versions),
        "https_ttfb": _r(u.https_ttfb), "https_sites": u.https_sites, "as_top": u.as_top,
        "backoff_pauses": u.backoff_pauses, "timeline": [[m, _r(v)] for m, v in u.timeline],
        "rounds": [[r, _r(v)] for r, v in u.rounds], "n_popular": len(u.popular), "n_uncached": len(u.uncached),
        "n_popular_first": sum(1 for a in u.popular_after if not a), "sibling_adjust_ms": _r(u.sibling_adjust_ms),
    }


# Raised when the summary's wording or fields change, so saved tests are written again on opening.
SUMMARY_FORMAT = 6


def judged_with(scoring: dict[str, Any], cfg: Config | None) -> str:
    """A short fingerprint of what a test was judged by: the scoring settings and the device list (its
    'keep' verdicts depend on each device's current servers). When it differs from the current settings,
    the test is judged again."""
    import hashlib

    devices = [dataclasses.asdict(d) for d in cfg.devices] if cfg else []
    text = json.dumps({"scoring": scoring, "devices": devices, "format": SUMMARY_FORMAT}, sort_keys=True, default=str)
    return hashlib.sha1(text.encode()).hexdigest()[:16]


def build_summary(run_dir: Path, a: Analysis, cfg: Config | None) -> dict[str, Any]:
    meta = a.meta
    res = meta.get("result", {})
    devices = recommend.for_devices(a, cfg.devices) if cfg else []
    local = {k: v for k, v in a.local.items() if k not in ("spike_windows", "loss_windows")}
    net = meta.get("network") or {}
    out = {
        "analyzed_by": __version__, "format": meta.get("format", 1), "method": meta.get("method", 1), "run_id": run_dir.name,
        "started": res.get("started"), "finished": res.get("finished"), "stop_reason": {"stopped by you": "you stopped it"}.get(res.get("stop_reason", ""), res.get("stop_reason", "")),
        "profile": meta.get("profile"), "profile_title": meta.get("profile_title", meta.get("profile")),
        "time_of_day": time_of_day(res.get("started"), res.get("finished"), meta.get("peak_hours")) or meta.get("time_of_day", ""),
        "network": dict({k: net.get(k) for k in ("id", "name", "kind", "ssid")}, provider=net.get("provider") or {}),
        "previous_on_network": meta.get("previous_on_network"), "operator_cache": a.operator_cache,
        "peak_hours": meta.get("peak_hours"), "scoring": a.scoring, "judged_with": judged_with(a.scoring, cfg), "dead_names": a.dead_names,
        "test": test_facts(meta), "mode": meta.get("mode", "windows"), "choices": meta.get("choices", {}),
        "weights": list(a.weights), "failure_cost_ms": a.failure_cost_ms, "domain_counts": a.domain_counts,
        "dead_domains": a.dead_domains, "unstable_domains": a.unstable_domains,
        "excluded_records": a.excluded_records, "local": local, "probe_counts": a.probe_counts,
        "units": [unit_dict(u) for u in sorted(a.units, key=lambda x: (x.rank is None, x.rank or 0, x.label))],
        "headline": (["Made-up sample results for checking the window."] if meta.get("sample") else [])
        + recommend.headline(a), "devices": [d.to_dict() for d in devices],
        "events": [{k: e.get(k) for k in ("t", "what", "detail", "level")} for e in a.events],
        "skipped": meta.get("plan", {}).get("skipped", []), "checks": meta.get("checks", {}),
        "bucket_s": a.bucket_s, "ping_series": [[b, _r(m), _r(x), lost] for b, m, x, lost in a.ping_series],
        # only windows that were excluded: an unstable link excludes nothing, so nothing is shaded
        "spike_windows": [] if a.local.get("unstable") else [[round(x, 1), round(y, 1)] for x, y in a.local.get("spike_windows", [])],
        "loss_windows": [[round(x, 1), round(y, 1)] for x, y in a.local.get("loss_windows", [])],
        "disturbed": [[round(x, 1), round(y, 1), why] for x, y, why in res.get("disturbed", [])],
        "per_name": per_name(a),
        "https": [{"site": h, "uid": uid, "ip": ip, "ms": _r(ms), "status": st} for h, uid, ip, ms, st in a.http_rows],
        "answers": answer_summary(a),
    }
    out["excluded_note"] = excluded_note(out)
    for c in out.get("operator_cache") or []:
        c["note"] = cache_note(c)
    return out



def test_facts(meta: dict[str, Any]) -> dict[str, Any]:
    """How the test was sent: its size, its speed limits and the lists it used, for the report."""
    res, budget = meta.get("result") or {}, meta.get("budget") or {}
    return {"queries": res.get("queries"), "errors": res.get("errors"), "total_qps": budget.get("total_qps"),
            "per_unit_qps": budget.get("per_unit_qps"), "timeout_s": budget.get("query_timeout_s"),
            "udp_retry_s": budget.get("udp_retry_s"), "domain_sets": (meta.get("plan") or {}).get("domain_sets") or [],
            "version": meta.get("version", "")}


def answer_summary(a: Analysis) -> list[dict[str, Any]]:
    """Per resolver address: how many names had a farther answer than the best one, and the worst ones."""
    by: dict[str, list[tuple[str, float, str]]] = {}
    for q, uid, _ip, rtt, best, as_name in a.answer_rows:
        by.setdefault(uid, []).append((q, rtt - best, as_name))
    out = []
    for uid, rows in by.items():
        far = sorted((r for r in rows if r[1] > 5), key=lambda r: -r[1])
        out.append({"uid": uid, "names": len(rows), "far": len(far),
                    "worst": [{"q": q, "extra_ms": _r(x), "as_name": n} for q, x, n in far[:5]]})
    return out


PER_NAME_MAX = 400


def per_name(a: Analysis) -> list[dict[str, Any]]:
    """Each popular name's median answer time per resolver address (the heatmap), for the names asked of
    the most addresses, up to PER_NAME_MAX."""
    rows = [{"q": q, "set": a.name_sets.get(q, ""), "ms": {uid: _r(v) for uid, v in m.items()}}
            for q, m in a.per_domain.items() if len(m) >= 2]
    rows.sort(key=lambda r: (-len(r["ms"]), r["q"]))
    return rows[:PER_NAME_MAX]


CSV_COLS = ["rank", "label", "resolver_id", "protocol", "family", "ip", "host", "eligible", "tied_best", "score",
            "score_lo", "score_hi", "expected", "fail_cost", "answer_excess", "popular_p50", "popular_p90",
            "popular_p99", "cached_p50", "uncached_p50", "fresh_p50", "success", "failures", "filtered", "resent",
            "spike_set_aside", "reconnects", "https_ttfb", "why_not"]


def time_of_day(started: Any, finished: Any, peak: Any) -> str:
    """"peak" when most of the test ran inside the peak hours, else "off-peak" (a test that starts at 6:50 PM
    and runs until 7:40 PM is mostly a peak test). "" when the times are unknown."""
    if not isinstance(started, (int, float)) or not isinstance(finished, (int, float)) or finished < started \
            or not isinstance(peak, (list, tuple)) or len(peak) < 2:
        return ""
    a, b = int(peak[0]), int(peak[1])
    inside, t, step = 0.0, float(started), 60.0
    while t < finished:
        dt = min(step, finished - t)
        h = datetime.fromtimestamp(t + dt / 2).hour
        if (a <= h < b) if a <= b else (h >= a or h < b):
            inside += dt
        t += dt
    total = finished - started
    if total <= 0:
        h = datetime.fromtimestamp(started).hour
        return "peak" if ((a <= h < b) if a <= b else (h >= a or h < b)) else "off-peak"
    return "peak" if inside * 2 > total else "off-peak"


def cache_note(c: dict[str, Any]) -> str:
    """The shared-cache check for one DNS provider, as one or two sentences for the notes and the report."""
    eff = c.get("effect_ms")
    if eff is None:
        return ""
    op = c.get("operator", "")
    lo = (c.get("ci") or [None, None])[0]
    found = (f"{op}: lookups of a domain that another {op} server had already looked up were "
             f"{abs(eff):.1f} ms {'faster' if eff >= 0 else 'slower'}.")
    if c.get("adjusted"):
        return found + " That difference was added back to those lookups. Every DNS provider is then timed without a shared cache."
    if lo is not None and lo > 0:
        return found + " The difference is real but 1 ms or less, too small to correct."
    return found + " This is within the margin of error. No correction was made."


def excluded_note(s: dict[str, Any]) -> str:
    """What was excluded from timing for every server alike, and why: router delays (from the router ping)
    and moments the PC or the network disturbed the test. Shown under the timeline and in the notes."""
    loc = s.get("local") or {}
    out = []
    if loc.get("ping_available") is False:
        out.append("The router did not answer ping. Router delays could not be measured or excluded.")
    elif loc.get("ping_samples"):
        usual = f"Router ping was usually {fmt_ms(loc.get('ping_usual_ms'))} ms."
        # one slowdown spans several pings a second apart, so count the merged windows (kept at the top level of
        # the summary, not under "local"), or the pings in older summaries
        n = len(s.get("spike_windows") or []) or int(loc.get("spikes", 0) or 0)
        if loc.get("unstable"):
            out.append(f"{usual} Router delays covered {fmt_pct(loc.get('spike_share'), 0)} of the test. That is too much "
                       "to exclude. The results include them.")
        elif n:
            out.append(f"{usual} {n} router {'delay was' if n == 1 else 'delays were'} excluded for every server alike.")
        else:
            out.append(f"{usual} No router delays were found.")
    bursts = int(loc.get("loss_bursts") or 0)
    if bursts and loc.get("loss_excluded", True):
        out.append(f"{count(bursts, 'moment')} of packet loss that hit at least 4 DNS providers at once {'was' if bursts == 1 else 'were'} "
                   "excluded for every server alike.")
    elif bursts:
        out.append(f"Packet loss that hit several DNS providers at once covered {fmt_pct(loc.get('loss_share'), 0)} of the test. "
                   "That is too much to exclude. The results include it.")
    dist = [str(d[2]) for d in s.get("disturbed") or []]
    pauses = [d for d in dist if "paused" in d]
    network = [d for d in dist if "failed at once" in d]
    other = [d for d in dist if d not in pauses and d not in network]
    if pauses:
        out.append(f"Lookups were excluded for every server at {count(len(pauses), 'moment')} when the PC was busy or "
                   "asleep and Resolvent could not time them.")
    if network:
        out.append(f"Lookups were excluded for every server at {count(len(network), 'moment')} when most servers "
                   "failed at once, which points to a network problem.")
    for d in other:
        out.append(f"Lookups were excluded for every server at 1 moment ({d.rstrip('.')}).")
    return " ".join(out)


def write_csv(p: Path, summary: dict[str, Any]) -> None:
    buf = io.StringIO(newline="")
    w = csv.writer(buf)
    w.writerow(CSV_COLS)
    for u in summary["units"]:
        row = dict(u, score_lo=u["score_ci"][0], score_hi=u["score_ci"][1])
        w.writerow(["" if row.get(c) is None else row.get(c) for c in CSV_COLS])
    # whole or not at all, like the other files, with a BOM so Excel reads it as UTF-8
    paths.write_atomic(p, buf.getvalue(), encoding="utf-8-sig", newline="")


def text_summary(summary: dict[str, Any]) -> str:
    lines = [f"Resolvent {summary['analyzed_by']}: {summary['profile_title']} test {summary['run_id']}",
             f"Network: {summary['network'].get('name') or 'Unknown'} ({summary['time_of_day'] or 'time unknown'})", ""]
    if summary["stop_reason"]:
        lines += [f"The test ended early because {summary['stop_reason']}. The results cover what was measured until then.", ""]
    lines += summary["headline"] + [""]
    if excluded_note(summary):
        lines.append(excluded_note(summary))
    lines.append("")
    lines.append(f"{'#':>3}  {'Server':<46} {'Score':>8} {'95% range':>17} {'Median':>8} {'Correct':>7}")
    for u in summary["units"]:
        if not u["eligible"]:
            continue
        rng = f"{fmt_ms(u['score_ci'][0])} to {fmt_ms(u['score_ci'][1])}"
        tie = " =" if u["tied_best"] else ""
        lines.append(f"{u['rank'] or '':>3}  {u['label'][:46]:<46} {fmt_ms(u['score']):>8} {rng:>17} "
                     f"{fmt_ms(u['everyday']):>8} {fmt_pct(u['success'], 1):>7}{tie}")
    bad = [u for u in summary["units"] if not u["eligible"]]
    if bad:
        lines += ["", "Not ranked:"] + [f"  {u['label']}: {u['why_not'] or 'Too few correct answers to rank.'}" for u in bad]
    for d in summary["devices"]:
        lines += ["", f"{d['name']}: {d['verdict']}"] + [f"  {x}" for x in d["lines"]]
    lines += ["", "Score: the time one everyday lookup costs on a server, in milliseconds. Lower is better. It adds up lookup time, "
              "new connections, resent and failed lookups, and the distance of the answers. Median: the typical lookup time. "
              "'=' marks servers tied with the fastest. The test cannot tell them apart, or the difference is too small to notice.", "",
              footer(summary)]
    return "\n".join(lines) + "\n"


def footer(summary: dict[str, Any]) -> str:
    return f"Made with Resolvent {summary['analyzed_by']} by Vince Retutal."


def html_report(summary: dict[str, Any], decision: dict[str, Any] | None = None) -> str:
    """The test as one self-contained page, with the same content as the window's Results page."""
    from .htmlreport import html_report as page

    return page(summary, decision)


def network_decision(summary: dict[str, Any]) -> dict[str, Any] | None:
    """Decide's answer for this test's network, from the saved summaries of the tests on it (for the evidence
    line of the report). None when it cannot be worked out."""
    nid = (summary.get("network") or {}).get("id")
    if not nid:
        return None
    try:
        from . import decide

        sums = []
        for run in decide.find_runs():
            if run.name == summary.get("run_id"):
                continue
            try:
                other = json.loads((run / "summary.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if (other.get("network") or {}).get("id") == nid:
                sums.append(other)
        return next((d for d in decide.decision(sums + [summary]) if d["network_id"] == nid), None)
    except Exception:  # noqa: BLE001 - the report is written without the evidence line rather than not at all
        return None


def write_all(run_dir: Path, a: Analysis, cfg: Config | None = None) -> dict[str, Any]:
    # Judging a test again can start while it is still being judged (Settings saved twice): one at a time per
    # test, and every file is written whole, so a reader never sees half a file.
    with paths.lock_for(run_dir):
        summary = build_summary(run_dir, a, cfg)
        paths.write_atomic(run_dir / "summary.json", json.dumps(summary, indent=1, default=str))
        write_csv(run_dir / "results.csv", summary)
        paths.write_atomic(run_dir / "summary.txt", text_summary(summary))
        paths.write_atomic(run_dir / "report.html", html_report(summary, network_decision(summary)))
    return summary


def proto_name(p: str) -> str:
    return PROTO_LABEL.get(p, p)
