"""Write a run's results: summary.json (for the app and for comparing runs), results.csv, summary.txt, and
report.html (one page to open in a browser, print, or send)."""

from __future__ import annotations

import csv
import dataclasses
import json
from datetime import datetime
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
        "n_popular_first": sum(1 for a in u.popular_after if not a), "sibling_adjust_ms": _r(u.sibling_adjust_ms),
    }


def judged_with(scoring: dict[str, Any], cfg: Config | None) -> str:
    """A short fingerprint of what a test was judged by: the scoring settings and the device list (its
    'keep' verdicts depend on each device's current servers). When it differs from the current settings,
    the test is judged again."""
    import hashlib

    devices = [dataclasses.asdict(d) for d in cfg.devices] if cfg else []
    text = json.dumps({"scoring": scoring, "devices": devices}, sort_keys=True, default=str)
    return hashlib.sha1(text.encode()).hexdigest()[:16]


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
        "time_of_day": meta.get("time_of_day", ""),
        "network": dict({k: net.get(k) for k in ("id", "name", "kind", "ssid")}, provider=net.get("provider") or {}),
        "previous_on_network": meta.get("previous_on_network"), "operator_cache": a.operator_cache,
        "scoring": a.scoring, "judged_with": judged_with(a.scoring, cfg),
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
              "'=' marks results tied with the best within the measurement range.", "", footer(summary)]
    return "\n".join(lines) + "\n"


def footer(summary: dict[str, Any]) -> str:
    return f"Made with Resolvent {summary['analyzed_by']} by Vince Retutal."


def html_report(summary: dict[str, Any]) -> str:
    """A self-contained page: no scripts, no outside files, light or dark as the browser prefers."""
    from html import escape as e

    net = summary["network"].get("name") or "Unknown network"
    started = summary.get("started")
    dt = datetime.fromtimestamp(started) if started else None
    when = f"{dt.day} {dt:%b %Y, %H:%M}" if dt else summary["run_id"]
    ranked = sorted((u for u in summary["units"] if u["eligible"] and u.get("rank")), key=lambda u: u["rank"])
    top = max([u["score_ci"][1] or u["score"] or 0 for u in ranked] + [1.0])

    def bar(u: dict[str, Any]) -> str:
        lo, hi, sc = u["score_ci"][0] or u["score"], u["score_ci"][1] or u["score"], u["score"]
        x0, x1, xs = (lo / top) * 100, (hi / top) * 100, (sc / top) * 100
        cls = "bar best" if u["tied_best"] else "bar"
        return (f'<div class="{cls}" role="img" aria-label="score {fmt_ms(sc)} ms, range {fmt_ms(lo)} to {fmt_ms(hi)}">'
                f'<span class="range" style="left:{x0:.2f}%;width:{max(0.6, x1 - x0):.2f}%"></span>'
                f'<span class="mark" style="left:{xs:.2f}%"></span></div>')

    rows = "".join(
        f'<tr class="{"best" if u["tied_best"] else ""}"><td class="n">{u["rank"]}</td><td>{e(u["label"])}</td>'
        f'<td class="n">{fmt_ms(u["score"])} ms</td><td class="b">{bar(u)}</td>'
        f'<td class="n">{fmt_ms(u["everyday"])} ms</td><td class="n">{fmt_pct(u["success"], 1)}</td></tr>'
        for u in ranked)
    bad = "".join(f"<li>{e(u['label'])}: {e(u['why_not'] or u.get('disabled') or '')}</li>"
                  for u in summary["units"] if not u["eligible"])
    devices = ""
    for d in summary["devices"]:
        same = d.get("same_company")
        devices += (f"<div class=device><h3>{e(d['name'])}</h3><p><b>{e(d['verdict'])}</b></p>"
                    + "".join(f"<p class=small>{e(x)}</p>" for x in d["lines"])
                    + (f"<p class=small><b>Same company instead:</b> {e(same['verdict'])}</p>" if same else "")
                    + "</div>")
    loc = summary["local"]
    local = ("Your router did not answer ping, so local slowdowns could not be measured or set aside."
             if loc.get("ping_available") is False else
             f"Router ping: usually {fmt_ms(loc.get('ping_usual_ms'))} ms, {loc.get('spikes', 0)} slow moments set aside."
             if loc.get("ping_samples") else "")
    ended = f"<p class=warn>The test ended early: {e(summary['stop_reason'])}.</p>" if summary.get("stop_reason") else ""
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(net)}, {e(when)} - Resolvent</title>
<style>
:root {{ color-scheme: light dark; --bg:#edf2f9; --card:#ffffff; --tx:#0f172a; --tx2:#475569; --acc:#0a5fd6;
        --accbg:#dbe8fb; --track:#d6dde8; --warn:#9a5b00; }}
@media (prefers-color-scheme: dark) {{ :root {{ --bg:#0b1220; --card:#16223a; --tx:#e7edf7; --tx2:#9fb0c8;
        --acc:#5aa4ff; --accbg:#1b3358; --track:#2a3956; --warn:#f0b354; }} }}
body {{ margin:0; background:var(--bg); color:var(--tx); font:15px/1.5 "Segoe UI Variable","Segoe UI",system-ui,sans-serif; }}
main {{ max-width:1000px; margin:0 auto; padding:24px 16px; }}
.card {{ background:var(--card); border-radius:8px; padding:16px 20px; margin:0 0 16px; }}
h1 {{ font-size:24px; margin:0 0 4px; }} h2 {{ font-size:18px; margin:0 0 8px; }} h3 {{ font-size:15px; margin:0 0 4px; }}
.small {{ font-size:13px; color:var(--tx2); margin:2px 0; }} .warn {{ color:var(--warn); }}
table {{ width:100%; border-collapse:collapse; font-size:13px; }} th {{ text-align:left; color:var(--tx2); font-weight:600; }}
td, th {{ padding:4px 6px; vertical-align:middle; }} td.n {{ text-align:right; white-space:nowrap; }} td.b {{ width:30%; }}
tr.best td {{ font-weight:600; }}
.bar {{ position:relative; height:14px; }}
.bar::before {{ content:""; position:absolute; left:0; right:0; top:6px; height:2px; background:var(--track); }}
.bar .range {{ position:absolute; top:3px; height:8px; border-radius:4px; background:var(--track); }}
.bar.best .range {{ background:var(--accbg); outline:1px solid var(--acc); }}
.bar .mark {{ position:absolute; top:0; width:3px; height:14px; margin-left:-1px; border-radius:1px; background:var(--tx2); }}
.bar.best .mark {{ background:var(--acc); }}
.device {{ margin:12px 0 0; }}
footer {{ color:var(--tx2); font-size:12px; text-align:center; margin:24px 0 8px; }}
@media (max-width: 640px) {{ th:nth-child(5), td:nth-child(5) {{ display:none; }} td.b {{ width:22%; }} main {{ padding:12px 8px; }} }}
@media print {{ body {{ background:#fff; }} .card {{ break-inside:auto; }} tr, .device, li {{ break-inside:avoid; }}
  h2, h3 {{ break-after:avoid; }} thead {{ display:table-header-group; }}
  .bar, .bar span {{ -webkit-print-color-adjust:exact; print-color-adjust:exact; }} }}
</style></head><body><main>
<section class=card><p class=small>{e(summary['profile_title'])} test, {e(summary['time_of_day'] or 'time unknown')}</p>
<h1>{e(net)}</h1><p class=small>{e(when)}</p>{ended}
{''.join(f'<p>{e(x)}</p>' for x in summary['headline'])}<p class=small>{e(local)}</p></section>
<section class=card><h2>Score per resolver</h2>
<p class=small>The average wait for one everyday lookup, in milliseconds, plus a cost for failed lookups and for answers that point farther away than the best answer. Lower is better. The shaded bar is the 95% range and the upright mark is the score. Bold rows were tied with the best.</p>
<table><thead><tr><th>#</th><th>Resolver</th><th>Score</th><th>95% range</th><th>Typical</th><th>Answered</th></tr></thead>
<tbody>{rows}</tbody></table></section>
{f'<section class=card><h2>Not ranked</h2><ul class=small>{bad}</ul></section>' if bad else ''}
{f'<section class=card><h2>What to set</h2>{devices}</section>' if devices else ''}
<footer>{e(footer(summary))}</footer>
</main></body></html>
"""


def write_all(run_dir: Path, a: Analysis, cfg: Config | None = None) -> dict[str, Any]:
    summary = build_summary(run_dir, a, cfg)
    tmp = run_dir / "summary.json.tmp"
    tmp.write_text(json.dumps(summary, indent=1, default=str), encoding="utf-8")
    tmp.replace(run_dir / "summary.json")
    write_csv(run_dir / "results.csv", summary)
    (run_dir / "summary.txt").write_text(text_summary(summary), encoding="utf-8")
    (run_dir / "report.html").write_text(html_report(summary), encoding="utf-8")
    return summary


def proto_name(p: str) -> str:
    return PROTO_LABEL.get(p, p)
