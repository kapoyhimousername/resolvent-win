"""report.html: the results of one test as one page, with the same content as the Results page of the window.

The page is self-contained (no outside files, works offline) and reads in light or dark as the browser
prefers. Everything is in the HTML itself, drawn with inline SVG, so it reads and prints without scripts.
A small script adds what needs one: the protocol filter on the ranking, and sorting the table. Before
printing, every details section opens.
"""
from __future__ import annotations

import json
import math
from datetime import datetime
from html import escape as e
from typing import Any

from . import decide, report
from .stats import count, fmt_ms, fmt_pct

PROTO = {"udp": "UDP", "tcp": "TCP", "dot": "DoT", "doh": "DoH", "doh3": "DoH3", "doq": "DoQ"}
PROTO_LONG = {"udp": "Unencrypted DNS (UDP)", "tcp": "Unencrypted DNS (TCP)", "dot": "DNS over TLS (DoT)", "doh": "DNS over HTTPS (DoH)",
              "doh3": "DNS over HTTP/3 (DoH3)", "doq": "DNS over QUIC (DoQ)"}
SERIES = ["var(--s1)", "var(--s2)", "var(--s3)", "var(--s7)"]


def _ms(v: float | None) -> str:
    return "not measured" if v is None else f"{fmt_ms(v)} ms"


def _when(ts: float | None) -> str:
    if not ts:
        return ""
    dt = datetime.fromtimestamp(ts)
    return f"{dt.day} {dt:%b %Y, %H:%M}"


def radar_svg(blips: list[tuple[float, float, bool]], size: int = 260) -> str:
    """The translucent radar web of the window, as SVG: rings, spokes, and blips (angle 0..1, radius 0..1)."""
    c, r = size / 2, size / 2 - 4
    parts = [f'<svg class=radar viewBox="0 0 {size} {size}" aria-hidden="true">',
             '<defs><radialGradient id=rg><stop offset="0" stop-color="var(--acc)" stop-opacity=".18"/>'
             '<stop offset="1" stop-color="var(--acc)" stop-opacity="0"/></radialGradient></defs>',
             f'<circle cx="{c}" cy="{c}" r="{r}" fill="url(#rg)"/>']
    for i in range(1, 6):
        parts.append(f'<circle cx="{c}" cy="{c}" r="{r * i / 5:.1f}" fill="none" stroke="var(--acc)" '
                     f'stroke-opacity="{0.10 + 0.12 * i / 5:.2f}"/>')
    for s in range(12):
        a = 2 * math.pi * s / 12 - math.pi / 2
        parts.append(f'<line x1="{c + math.cos(a) * r * .12:.1f}" y1="{c + math.sin(a) * r * .12:.1f}" '
                     f'x2="{c + math.cos(a) * r:.1f}" y2="{c + math.sin(a) * r:.1f}" stroke="var(--acc)" stroke-opacity=".12"/>')
    for ang, rad, good in blips:
        a = 2 * math.pi * ang - math.pi / 2
        x, y = c + math.cos(a) * r * rad, c + math.sin(a) * r * rad
        col = "var(--grn)" if good else "var(--acc)"
        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="8" fill="{col}" fill-opacity=".18"/>'
                     f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.8" fill="{col}"/>')
    parts.append("</svg>")
    return "".join(parts)


def _nice(v: float) -> float:
    if v <= 0:
        return 1.0
    p = 10 ** math.floor(math.log10(v))
    f = v / p
    return (1 if f <= 1 else 2 if f <= 2 else 5 if f <= 5 else 10) * p


def line_svg(series: list[dict[str, Any]], bands: list[list[float]], unit: str = "ms", height: int = 180,
             x_names: list[str] | None = None) -> str:
    """A line chart on one axis, as SVG with a legend. series: [{name, color, points: [[x, y]]}]."""
    w, h, left, bottom, top = 760, height, 46, 20, 6
    pw, ph = w - left - 8, h - bottom - top
    xs = [p[0] for s in series for p in s["points"]]
    ys = [p[1] for s in series for p in s["points"] if p[1] is not None]
    if not xs or not ys:
        return ""
    xmax = max(max(xs), 1)
    # round steps from 0 (1, 2 or 5 times a power of ten), at most 4 of them, as in the window's charts
    step = _nice(max(max(ys), 1) / 4)
    ticks = max(1, math.ceil(max(max(ys), 1) / step - 1e-9))
    ymax = step * ticks

    def px(x: float) -> float:
        # clamped, so a bucket or band that starts before the test began stays inside the plot
        return left + pw * min(max(x, 0), xmax) / xmax

    def py(y: float) -> float:
        return top + ph - ph * y / ymax

    out = [f'<svg class=chart viewBox="0 0 {w} {h}" role="img" aria-label="Line chart">']
    for b in bands:
        out.append(f'<rect x="{px(b[0]):.1f}" y="{top}" width="{max(2, px(b[1]) - px(b[0])):.1f}" height="{ph}" class=band />')
    for g in range(ticks + 1):
        y = py(step * g)
        out.append(f'<line x1="{left}" x2="{left + pw}" y1="{y:.1f}" y2="{y:.1f}" class=grid />'
                   f'<text x="{left - 6}" y="{y + 4:.1f}" text-anchor="end" class=axis>{step * g:g}{" " + unit if g == ticks else ""}</text>')
    first = x_names[0] if x_names else "0"
    last = x_names[-1] if x_names else f"{round(xmax / 60)} min"
    out.append(f'<text x="{left}" y="{h - 4}" class=axis>{e(first)}</text>'
               f'<text x="{left + pw}" y="{h - 4}" text-anchor="end" class=axis>{e(last)}</text>')
    for s in series:
        seg: list[str] = []
        path: list[list[str]] = []
        for x, y in s["points"]:
            if y is None:
                if seg:
                    path.append(seg)
                seg = []
            else:
                seg.append(f"{px(x):.1f},{py(y):.1f}")
        if seg:
            path.append(seg)
        for p in path:
            out.append(f'<polyline points="{" ".join(p)}" fill="none" stroke="{s["color"]}" stroke-width="2" '
                       f'stroke-linejoin="round"><title>{e(s["name"])}</title></polyline>')
        if x_names:
            for i, (x, y) in enumerate(s["points"]):
                if y is not None:
                    label = x_names[i] if i < len(x_names) else ""
                    out.append(f'<circle cx="{px(x):.1f}" cy="{py(y):.1f}" r="4" fill="{s["color"]}">'
                               f'<title>{e(s["name"])}, {e(label)}: {y:.1f} {unit}</title></circle>')
    out.append("</svg>")
    legend = "".join(f'<span><i style="background:{s["color"]}"></i>{e(s["name"])}</span>' for s in series) if len(series) > 1 else ""
    return (f'<div class=legend>{legend}</div>' if legend else "") + "".join(out)


CUSTOM_NOTE = ("Custom tests can be compared with other tests but do not count toward a recommendation, because "
               "their length can change from test to test.")
def _evidence_html(dec: dict[str, Any] | None, best: dict[str, Any] | None, profile: str | None) -> str:
    if profile == "custom":
        return f"<p class=small>{e(CUSTOM_NOTE)}</p>"
    if not best:
        return ""
    ev = decide.evidence(dec, best["uid"])
    dots = "".join(f'<i class="{"on" if i < ev["tied"] else ""}"></i>' for i in range(ev["total"]))
    return (f'<p class=eyebrow>Evidence</p>'
            f'<div class=segs role="img" aria-label="Tied with the fastest in {ev["tied"]} of {ev["runs"]} '
            f'{"test" if ev["runs"] == 1 else "tests"}">{dots}</div>'
            f'<p class=small>{e(ev["note"])} This counts the tests saved when this report was written.</p>')


def html_report(summary: dict[str, Any], decision: dict[str, Any] | None = None) -> str:
    s = summary
    units = s.get("units", [])
    net = (s.get("network") or {}).get("name") or "Unknown network"
    when = _when(s.get("started")) or s.get("run_id", "")
    ranked = sorted((u for u in units if u.get("eligible") and u.get("rank")), key=lambda u: u["rank"])
    # the comparison point: the fastest ranked Automatic DNS server, as in the window
    autos = [u for u in units if u.get("baseline") or u.get("kind") == "network"]
    base = min((u for u in autos if u.get("eligible") and u.get("score") is not None), key=lambda u: u["score"], default=None)
    best = ranked[0] if ranked else None
    t0 = s.get("started") or 0
    # ---- hero
    hero = ""
    if best:
        blips = []
        top10 = ranked[:10]
        lo, hi = top10[0]["score"], top10[-1]["score"]
        for i, u in enumerate(top10):
            blips.append(((i * 0.618) % 1, 0.15 + 0.8 * (u["score"] - lo) / (hi - lo) if hi > lo else 0.3, i == 0))
        bars = ""
        delta = ""
        if base and base["uid"] != best["uid"]:
            mx = max(best["score"], base["score"])
            for name, v, cls in ((best["name"], best["score"], "good"), ("Automatic DNS", base["score"], "")):
                bars += (f'<div class=hbar><div class=hl><span>{e(name)}</span><b>{v:.0f} ms</b></div>'
                         f'<div class=track><span class="{cls}" style="width:{100 * v / mx:.1f}%"></span></div></div>')
            d = best["score"] - base["score"]
            pct = abs(100 * d / base["score"]) if base["score"] else 0
            tied = bool(base.get("tied_best"))
            delta = (f'<p class="delta {"" if tied else "good" if d < 0 else "warn"}">{abs(d):.0f} ms {"faster" if d < 0 else "slower"} per lookup '
                     f'than Automatic DNS ({pct:.0f}%)</p>')
            if tied:
                delta += ("<p class=small>Automatic DNS was tied with the fastest in this test. The difference is within the "
                          "95% range or too small to notice, so a change would not be felt.</p>")
        elif not base and autos:
            delta = ("<p class=small>Automatic DNS was in this test but failed the reliability checks, so it is listed under "
                     "Not ranked and the scores are not compared with it.</p>")
        elif not base:
            delta = ("<p class=small>Automatic DNS was not in this test, so these scores cannot be compared with the DNS this "
                     "network uses now. Include it in the next test.</p>")
        prev = s.get("previous_on_network") or {}
        prov = ((s.get("network") or {}).get("provider") or {})
        tags = ""
        if prev.get("warm"):
            tags += (f'<span class="tag warn" title="This test started {round(prev.get("gap_minutes") or 0)} min after the previous test '
                     'on this network. The router may still hold answers from it, which makes Automatic DNS look faster than usual.">'
                     'Router cache may be warm</span>')
        if prov.get("label"):
            tags += (f'<span class=tag title="Internet provider during this test. One internet provider can use several network '
                     f'numbers (ASNs), so the number can change while the network stays the same.">{e(prov.get("shown") or prov["label"])}</span>')
        tags += f'<span class=tag>{e(str(s.get("profile_title") or s.get("profile") or ""))} test, {e(s.get("time_of_day") or "time unknown")}</span>'
        title = "Fastest server, Automatic DNS" if base and base["uid"] == best["uid"] else "Fastest server"
        hero = (f'<section class="card hero">{radar_svg(blips)}<div class=herobody><p class=eyebrow>{title}</p>'
                f'<h2 class=big>{e(best["label"])}</h2>{bars}{delta}{_evidence_html(decision, best, s.get("profile"))}'
                f'<p class=tags>{tags}</p></div></section>')
    ended = (f"<p class=warn>The test ended early because {e(s['stop_reason'])}. The results cover what was measured until "
             "then, and the test does not count toward a recommendation.</p>") if s.get("stop_reason") else ""
    head = (f'<section class=card><p class=eyebrow>{e(str(s.get("profile_title") or ""))} test{", " + e(s["time_of_day"]) if s.get("time_of_day") else ""}</p>'
            f'<h1>{e(net)}</h1><p class=small>{e(when)}</p>{ended}'
            + "".join(f"<p>{e(x)}</p>" for x in s.get("headline", [])) + "</section>")
    # ---- devices
    devices = ""
    for d in s.get("devices", []):
        same = d.get("same_company")
        devices += (f"<div class=device><h3>{e(d['name'])}</h3><p><b>{e(d['verdict'])}</b></p>"
                    + "".join(f"<p class=small>{e(x)}</p>" for x in d.get("lines", []))
                    + (f"<h4>Same DNS provider</h4><p class=small>{e(same['verdict'])}</p>" if same else "") + "</div>")
    devices = (f'<section class=card><p class=eyebrow>Devices</p><h2>Servers for each device</h2>{devices}'
               '<p class=small>One test can be affected by a brief slowdown, so change DNS settings only after a recommendation, '
               'which needs 4 Standard or Thorough tests on this network: 2 at peak hours and 2 off-peak, on at least 2 different days.</p></section>') if devices else ""
    # ---- ranking
    top = max([(u["score_ci"][1] or u["score"] or 0) for u in ranked] + [1.0])
    protos = [p for p in PROTO if any(u.get("protocol") == p for u in ranked)]

    def bar(u: dict[str, Any]) -> str:
        lo_, hi_, sc = u["score_ci"][0] or u["score"], u["score_ci"][1] or u["score"], u["score"]
        b = f'<span class=base style="left:{100 * base["score"] / top:.2f}%"></span>' if base else ""
        return (f'<div class="bar{" best" if u.get("tied_best") else ""}" role="img" aria-label="score {fmt_ms(sc)} ms, range {fmt_ms(lo_)} to {fmt_ms(hi_)}">{b}'
                f'<span class=range style="left:{100 * lo_ / top:.2f}%;width:{max(0.6, 100 * (hi_ - lo_) / top):.2f}%"></span>'
                f'<span class=mark style="left:{100 * sc / top:.2f}%"></span></div>')

    rows = "".join(
        f'<tr class="{"best" if u.get("tied_best") else ""}" data-proto="{u.get("protocol", "")}"><td class=n>{u["rank"]}</td>'
        f'<td>{e(u["label"])}{" <span class=small>(Automatic DNS)</span>" if u.get("baseline") else ""}</td>'
        f'<td class=b>{bar(u)}</td><td class=n>{fmt_ms(u["score"])} ms</td></tr>' for u in ranked)
    filt = "".join(f'<button type=button data-p="{p}">{PROTO[p]}</button>' for p in protos)
    ranking = (f'<section class=card><p class=eyebrow>Ranking</p><h2>Score by server</h2>'
               '<p class=small>The score is the average lookup time in milliseconds, plus a cost for failed lookups and for answers '
               'that send you to a more distant website server. Lower is better. The shaded bar is the 95% range, the vertical mark '
               'is the score, and the thin line marks Automatic DNS. Servers in bold are tied with the fastest, because their 95% '
               'ranges overlap or they are less than 3 ms or 5% slower, which is too small to notice.</p>'
               f'<div class=filters><button type=button data-p="" class=on>All</button>{filt}</div>'
               f'<table class=rank><thead><tr><th>#</th><th>Server</th><th>95% range</th><th>Score</th></tr></thead><tbody>{rows}</tbody></table></section>') if ranked else ""
    # ---- details per address
    answers = {a["uid"]: a for a in s.get("answers", [])}
    sites: dict[str, list[dict[str, Any]]] = {}
    for h in s.get("https", []):
        sites.setdefault(h["uid"], []).append(h)
    det = ""
    for u in ranked + [u for u in units if not u.get("rank")]:
        a = answers.get(u["uid"])
        kinds = ", ".join(f"{n} {k}" for k, n in (u.get("failure_kinds") or {}).items())
        # the three parts add up to the score (tests from before "expected" was saved used the typical lookup)
        avg = u.get("expected") if u.get("expected") is not None else u.get("everyday")
        items = [("Score", f'{_ms(u.get("score"))} (95% range {_ms(u["score_ci"][0])} to {_ms(u["score_ci"][1])})' if u.get("score") is not None else (u.get("why_not") or "Not ranked")),
                 ("Average lookup", _ms(avg)), ("Failed lookup cost", _ms(u.get("fail_cost"))),
                 ("Distant answer cost", _ms(u.get("answer_cost") if u.get("answer_cost") is not None else u.get("answer_excess"))),
                 ("Common domains: median, slowest 10%, slowest 1%", f'{_ms(u.get("popular_p50"))}, {_ms(u.get("popular_p90"))}, {_ms(u.get("popular_p99"))}'),
                 ("Cached lookups", _ms(u.get("cached_p50"))), ("Uncached domains", _ms(u.get("uncached_p50"))),
                 ("First lookup on a new connection", _ms(u.get("fresh_p50"))),
                 ("Answered correctly", fmt_pct(u.get("success"), 1) if u.get("success") is not None else "Not measured"),
                 ("Failed", f'{u.get("failures", 0)} of {u.get("sent", 0)}' + (f": {kinds}" if kinds else "")),
                 ("Blocked by filtering", f'{u.get("filtered", 0)} lookups'),
                 ("Excluded during router delays", f'{u.get("spike_set_aside", 0)} lookups'),
                 ("Distant answers", f'{a["far"]} of {a["names"]} domains pointed to a more distant server than the nearest one found' if a else "Not checked"),
                 ("Website response over HTTPS", ", ".join(f'{h["site"]} {h["ms"]:.0f} ms' for h in sites.get(u["uid"], [])) or "Not timed"),
                 ("Shared cache correction", f'+{u["sibling_adjust_ms"]:.1f} ms added to lookups that another of its servers had already asked' if u.get("sibling_adjust_ms") else "None needed")]
        det += (f'<details><summary>{e(u["label"])} <span class=small>{_ms(u.get("score")) if u.get("score") is not None else "Not ranked"}</span></summary>'
                '<dl>' + "".join(f"<dt>{e(k)}</dt><dd>{e(v)}</dd>" for k, v in items) + "</dl></details>")
    details = ('<section class=card><p class=eyebrow>Details</p><h2>Score parts by server</h2>'
               '<p class=small>The score is the sum of the average lookup time, the failed lookup cost and the distant answer cost. '
               'Times are medians unless they say otherwise.</p>' + det + '</section>') if det else ""
    # ---- over time
    picks = ranked[:3] + ([base] if base and base not in ranked[:3] else [])
    series = [{"name": "Automatic DNS" if u.get("baseline") else u["label"], "color": SERIES[i],
               "points": [[p[0] - t0, p[1]] for p in u.get("timeline") or []]} for i, u in enumerate(picks)]
    bands = [[b[0] - t0, b[1] - t0] for b in (s.get("spike_windows") or [])] + [[d[0] - t0, d[1] - t0] for d in (s.get("disturbed") or [])]
    timeline = ""
    if series and len(series[0]["points"]) > 1:
        ping = s.get("ping_series") or []
        ping_svg = line_svg([{"name": "Router ping, slowest in each slice", "color": "var(--tx2)", "points": [[p[0] - t0, p[2]] for p in ping]}],
                            bands, height=100) if len(ping) > 1 else ""
        note = s.get("excluded_note") or ""
        timeline = (f'<section class=card><p class=eyebrow>Over time</p><h2>Lookup times during the test</h2>'
                    f'<p class=small>Median lookup time in each {s.get("bucket_s", 10)}-second interval. Shaded intervals were excluded for every server alike.</p>'
                    f'{line_svg(series, bands)}' + (f'<h3>Router ping</h3>{ping_svg}' if ping_svg else "") + f'<p class=small>{e(note)}</p></section>')
    # ---- consistency
    crow = [u for u in ranked if u.get("popular_p50") is not None][:10]
    cmax = max([(u.get("popular_p99") or u.get("popular_p90") or 0) for u in crow] + [1.0])
    cons = "".join(
        f'<tr><td>{e(u["label"])}</td><td class=b><div class=lane title="Median {fmt_ms(u["popular_p50"])} ms. Slowest 10% from {fmt_ms(u.get("popular_p90"))} ms, slowest 1% from {fmt_ms(u.get("popular_p99"))} ms.">'
        f'<span class=tail style="left:{100 * (u.get("popular_p90") or 0) / cmax:.1f}%;width:{100 * max(0, (u.get("popular_p99") or u.get("popular_p90") or 0) - (u.get("popular_p90") or 0)) / cmax:.1f}%"></span>'
        f'<span class=box style="left:{100 * u["popular_p50"] / cmax:.1f}%;width:{max(0.6, 100 * ((u.get("popular_p90") or u["popular_p50"]) - u["popular_p50"]) / cmax):.1f}%"></span>'
        f'<span class=dot style="left:{100 * u["popular_p50"] / cmax:.1f}%"></span></div></td>'
        f'<td class=n>{u["popular_p50"]:.0f} / {(u.get("popular_p90") or 0):.0f} / {(u.get("popular_p99") or 0):.0f} ms</td></tr>' for u in crow)
    consistency = (f'<section class=card><p class=eyebrow>Variation</p><h2>Consistency</h2>'
                   '<p class=small>Each row shows lookups of common domains on one server. The dot is the median lookup time, the bar '
                   'reaches the slowest 10%, and the thin line reaches the slowest 1%. A shorter bar and line mean more consistent lookup times.</p>'
                   f'<table>{cons}</table></section>') if crow else ""
    # ---- by protocol and websites
    bestper: list[tuple[str, dict[str, Any]]] = []
    for p in PROTO:
        top_p = next((u for u in ranked if u.get("protocol") == p), None)
        if top_p:
            bestper.append((p, top_p))
    pmax = max([u["score"] for _, u in bestper] + [1.0])
    prot = "".join(f'<tr><td><b>{PROTO_LONG[p]}</b><br><span class=small>{e(u["label"])}</span></td>'
                   f'<td class=b><div class=track><span class="{"acc" if u.get("tied_best") else ""}" style="width:{100 * u["score"] / pmax:.1f}%"></span></div></td>'
                   f'<td class=n>{fmt_ms(u["score"])} ms</td></tr>' for p, u in bestper)
    site_names = list(dict.fromkeys(h["site"] for h in s.get("https", [])))
    scols = ranked[:4]
    st = ""
    if site_names and scols:
        st = ("<h3>Website response at each server's answer</h3><p class=small>Time to the first byte over HTTPS, in milliseconds, "
              "from the website address each server returned. Column numbers are ranks.</p>"
              "<table><thead><tr><th>Website</th>" + "".join(f'<th class=n title="{e(u["label"])}">#{u["rank"]}</th>' for u in scols) + "</tr></thead><tbody>"
              + "".join("<tr><td>" + e(site) + "</td>" + "".join(
                  f'<td class=n>{next((f"{h["ms"]:.0f}" for h in s.get("https", []) if h["site"] == site and h["uid"] == u["uid"]), "-")}</td>' for u in scols)
                  + "</tr>" for site in site_names) + "</tbody></table>")
    protocols = (f'<section class=card><p class=eyebrow>By protocol</p><h2>Fastest server for each protocol</h2>'
                 '<p class=small>Devices support different protocols. A router may support only unencrypted DNS, and a phone only '
                 'DNS over TLS or DNS over HTTPS. Encrypted protocols usually take a few more milliseconds, in return for privacy '
                 'from your internet provider.</p>'
                 f'<table>{prot}</table>{st}</section>') if bestper else ""
    # ---- name by name
    hcols = [u for u in ranked if not u.get("baseline")][:5] + ([base] if base else [])
    hrows = [r for r in s.get("per_name", []) if any(r["ms"].get(c["uid"]) is not None for c in hcols)]
    heat = ""
    if hrows and len(hcols) > 1:
        body = ""
        for r in hrows[:60]:
            vals = [r["ms"].get(c["uid"]) for c in hcols]
            got = [v for v in vals if v is not None]
            lo2, hi2 = min(got), max(got)
            cells = ""
            for c, v in zip(hcols, vals, strict=True):
                if v is None:
                    cells += '<td class=hm title="Not asked"></td>'
                    continue
                f = (v - lo2) / (hi2 - lo2) if hi2 > lo2 else 0
                cells += (f'<td class=hm style="--f:{0.08 + 0.72 * f:.2f}" title="{e(r["q"])}, {e(c["label"])}: {v:.1f} ms">'
                          f'<span class="{"hi" if f > 0.55 else ""}">{v:.0f}</span></td>')
            body += f"<tr><td>{e(r['q'])}</td>{cells}</tr>"
        heads = "".join(f'<th class=n title="{e(c["label"])}">{"Auto" if c.get("baseline") else "#" + str(c["rank"])}</th>' for c in hcols)
        heat = (f'<section class=card><p class=eyebrow>By domain</p><h2>Lookup time by domain</h2>'
                '<p class=small>Each cell is the median lookup time of one domain on one server, in milliseconds. Stronger color '
                'means slower than the fastest of these servers for that domain. A domain that is slow on only one server points to a problem '
                'with that server. '
                'Columns are the 5 fastest servers by rank and Automatic DNS (Auto).</p>'
                f'<table class=heat><thead><tr><th>Domain</th>{heads}</tr></thead><tbody>{body}</tbody></table>'
                f'<p class=small>{count(len(hrows), "domain")} in this test{", the first 60 shown" if len(hrows) > 60 else ""}.</p></section>')
    # ---- table of every address
    tcols = [("rank", "#"), ("label", "Server"), ("protocol", "Protocol"), ("score", "Score"), ("popular_p50", "Common"),
             ("uncached_p50", "Uncached"), ("success", "Correct"), ("failures", "Failed")]

    def cell(u: dict[str, Any], k: str) -> str:
        v = u.get(k)
        if v is None:
            return ""
        if k == "success":
            return f"{100 * v:.1f}%"
        if k == "protocol":
            return PROTO.get(v, v)
        if isinstance(v, float):
            return f"{v:.1f}"
        return str(v)

    trows = "".join("<tr>" + "".join(
        f'<td class="{"" if k == "label" else "n"}" data-v="{"" if u.get(k) is None else e(str(u.get(k)))}">{e(cell(u, k))}</td>' for k, _ in tcols)
        + "</tr>" for u in sorted(units, key=lambda u: (u.get("rank") is None, u.get("rank") or 0)))
    table = ('<section class=card><p class=eyebrow>All numbers</p><h2>All servers</h2>'
             '<p class=small>Times in milliseconds. Common and Uncached are median lookup times. Select a column title to sort. '
             'The test folder also has results.csv with more columns.</p>'
             '<table class=sortable><thead><tr>' + "".join(f'<th data-k="{k}" tabindex=0>{t}</th>' for k, t in tcols)
             + f'</tr></thead><tbody>{trows}</tbody></table></section>')
    # ---- notes
    notes = ""
    bad = [u for u in units if not u.get("rank")]
    unranked = ""
    if bad:
        floor = (s.get("scoring") or {}).get("reliability_floor") or 0.98
        unranked = ('<section class=card><p class=eyebrow>Reliability</p>'
                    f'<h2>Not ranked ({len(bad)})</h2><p class=small>A server is ranked only when it answered at least '
                    f'{100 * floor:g}% of lookups correctly, had enough lookups to judge, was not stopped during the test, and did not rewrite answers for domains '
                    'that do not exist.</p><ul class=small>' + "".join(
                        f"<li>{e(u['label'])}: {e(u.get('why_not') or u.get('disabled') or ('Shown for reference only.' if u.get('eligible') else 'Too few correct answers to rank.'))}</li>"
                        for u in bad) + "</ul></section>")
    if s.get("dead_names"):
        notes += ("<h3>Domains with no answer</h3><p class=small>" + e(", ".join(d["q"] for d in s["dead_names"]))
                  + ". No server returned an address for these domains, so they were excluded from every score.</p>")
    cache = [c for c in s.get("operator_cache") or [] if c.get("effect_ms") is not None]
    if cache:
        notes += "<h3>Shared caches</h3>"
    for c in cache:
        notes += f'<p class=small>{e(report.cache_note(c))}</p>'
    if s.get("excluded_note"):
        notes += f'<h3>Excluded time</h3><p class=small>{e(s["excluded_note"])}</p>'
    if s.get("events"):
        notes += "<h3>Events during the test</h3><ul class=small>" + "".join(
            f'<li>{max(0, round(((ev.get("t") or t0) - t0) / 60)) if t0 else ""} min: {e(ev.get("what", ""))}{". " + e(ev["detail"]) if ev.get("detail") else ""}</li>'
            for ev in s["events"][:30]) + "</ul>"
    notes_html = unranked + (f'<section class=card><p class=eyebrow>Notes</p><h2>Notes on this result</h2>{notes}</section>' if notes else "")
    footer = f"Made with Resolvent {e(str(s.get('analyzed_by', '')))} by Vince Retutal."
    return PAGE.format(title=e(f"{net}, {when} - Resolvent"), body=head + hero + devices + ranking + details + timeline
                       + consistency + protocols + heat + table + notes_html, footer=footer,
                       data=json.dumps({"run_id": s.get("run_id")}))


CSS = """
:root { color-scheme: light dark; --bg:#edf2f9; --card:#ffffff; --tx:#0d1626; --tx2:#3a4860; --tx3:#566479; --acc:#0a66d1;
        --accbg:rgba(10,102,209,.10); --track:rgba(16,36,72,.08); --stroke:rgba(16,36,72,.12); --warn:#9a5b00; --warnbg:rgba(245,170,40,.17);
        --grn:#0f7a45; --grnbg:rgba(30,170,105,.13); --hm:10,102,209;
        --s1:#257de0; --s2:#f47230; --s3:#00b894; --s7:#6a4ce2; }
@media (prefers-color-scheme: dark) { :root { --bg:#0b1220; --card:#16223a; --tx:#e9eff9; --tx2:#b4c1d7; --tx3:#8d9cb5; --acc:#4aa3ff;
        --accbg:rgba(74,163,255,.14); --track:rgba(150,185,255,.10); --stroke:rgba(150,185,255,.16); --warn:#f6bd54; --warnbg:rgba(246,189,84,.14);
        --grn:#45d99b; --grnbg:rgba(69,217,155,.12); --hm:74,163,255;
        --s1:#338ced; --s2:#e76624; --s3:#00a888; --s7:#9887ef; } }
body { margin:0; background:var(--bg); color:var(--tx); font:15px/1.5 "Segoe UI Variable","Segoe UI",system-ui,sans-serif; }
main { max-width:1000px; margin:0 auto; padding:24px 16px; }
.card { background:var(--card); border:1px solid var(--stroke); border-radius:8px; padding:16px 20px; margin:0 0 16px; position:relative; overflow:hidden; }
h1 { font-size:24px; margin:0 0 4px; } h2 { font-size:18px; margin:0 0 8px; } h2.big { font-size:24px; } h3 { font-size:15px; margin:14px 0 4px; }
.eyebrow { text-transform:uppercase; letter-spacing:.06em; font-size:11px; font-weight:600; color:var(--tx3); margin:0 0 4px; }
.small { font-size:13px; color:var(--tx2); margin:2px 0; } .warn { color:var(--warn); }
.hero { min-height:240px; } .hero .radar { position:absolute; right:12px; top:50%; width:260px; height:260px; transform:translateY(-50%); }
.herobody { margin-right:290px; position:relative; }
.hbar { margin:6px 0; } .hl { display:flex; justify-content:space-between; font-size:13px; color:var(--tx2); }
.hl b { color:var(--tx); } .track { height:8px; border-radius:4px; background:var(--track); position:relative; }
.track span { position:absolute; left:0; top:0; bottom:0; border-radius:4px; background:var(--tx3); } .track span.good { background:var(--grn); }
.track span.acc { background:var(--acc); }
.delta { font-weight:600; font-size:15px; margin:8px 0; } .delta.good { color:var(--grn); } .delta.warn { color:var(--warn); }
.segs { display:flex; gap:4px; max-width:260px; } .segs i { flex:1; height:8px; border-radius:4px; border:1px solid var(--stroke); }
.segs i.on { background:var(--grn); border-color:var(--grn); }
.tags { display:flex; flex-wrap:wrap; gap:6px; } .tag { font-size:12px; font-weight:600; padding:3px 8px; border-radius:4px; background:var(--track); color:var(--tx2); }
.tag.warn { background:var(--warnbg); color:var(--warn); }
table { width:100%; border-collapse:collapse; font-size:13px; } th { text-align:left; color:var(--tx2); font-weight:600; }
td, th { padding:4px 6px; vertical-align:middle; } td.n, th.n { text-align:right; white-space:nowrap; } td.b { width:34%; }
tr.best td { font-weight:600; }
.bar { position:relative; height:14px; }
.bar::before { content:""; position:absolute; left:0; right:0; top:6px; height:2px; background:var(--track); }
.bar .range { position:absolute; top:3px; height:8px; border-radius:4px; background:var(--track); }
.bar.best .range { background:var(--accbg); outline:1px solid var(--acc); }
.bar .mark { position:absolute; top:0; width:3px; height:14px; margin-left:-1px; border-radius:1px; background:var(--tx2); }
.bar.best .mark { background:var(--acc); } .bar .base { position:absolute; top:0; width:1px; height:14px; background:var(--tx3); opacity:.6; }
.filters { display:flex; flex-wrap:wrap; gap:4px; margin:6px 0; }
.filters button { font:inherit; font-size:13px; font-weight:600; padding:4px 12px; border-radius:6px; border:1px solid var(--stroke); background:none; color:var(--tx); cursor:pointer; }
.filters button.on { background:var(--accbg); border-color:var(--acc); color:var(--acc); }
details { border-top:1px solid var(--stroke); padding:6px 0; } summary { cursor:pointer; font-size:13px; font-weight:600; }
dl { display:grid; grid-template-columns:repeat(auto-fill,minmax(220px,1fr)); gap:6px 16px; margin:8px 0; }
dt { font-size:11px; color:var(--tx3); } dd { margin:0 0 4px; font-size:13px; }
.legend { display:flex; flex-wrap:wrap; gap:14px; font-size:12px; color:var(--tx2); margin:4px 0; }
.legend i { display:inline-block; width:14px; height:3px; border-radius:2px; margin-right:6px; vertical-align:middle; }
svg.chart { width:100%; height:auto; } svg.chart .grid { stroke:var(--stroke); } svg.chart .axis { font-size:10px; fill:var(--tx3); }
svg.chart .band { fill:var(--warn); fill-opacity:.16; }
.lane { position:relative; height:16px; } .lane::before { content:""; position:absolute; left:0; right:0; top:7px; height:2px; background:var(--track); }
.lane .tail { position:absolute; top:7px; height:1px; background:var(--tx3); } .lane .box { position:absolute; top:4px; height:8px; border-radius:4px; background:var(--accbg); outline:1px solid var(--acc); }
.lane .dot { position:absolute; top:3px; width:10px; height:10px; margin-left:-5px; border-radius:5px; background:var(--acc); }
table.heat td.hm { text-align:center; font-size:11px; background:rgba(var(--hm),var(--f,0)); border:2px solid var(--card); border-radius:4px; }
table.heat td.hm span.hi { color:#fff; }
table.sortable th { cursor:pointer; user-select:none; } table.sortable tbody tr:nth-child(odd) { background:var(--track); }
.device { margin:12px 0 0; }
footer { color:var(--tx2); font-size:12px; text-align:center; margin:24px 0 8px; }
@media (max-width: 680px) { .herobody { margin-right:0; } .hero .radar { opacity:.35; top:0; transform:none; right:-60px; }
  td.b { width:26%; } main { padding:12px 8px; } }
@media print { body { background:#fff; } .card { break-inside:auto; border-color:#ccc; } tr, .device, li, details { break-inside:avoid; }
  h2, h3 { break-after:avoid; } thead { display:table-header-group; } .filters { display:none; }
  .bar, .bar span, .track span, .segs i, td.hm, .lane span, svg { -webkit-print-color-adjust:exact; print-color-adjust:exact; } }
"""

JS = """
(function () {
  document.querySelectorAll('.filters').forEach(function (bar) {
    var table = bar.nextElementSibling;
    bar.addEventListener('click', function (ev) {
      var b = ev.target.closest('button'); if (!b) return;
      bar.querySelectorAll('button').forEach(function (x) { x.classList.toggle('on', x === b); });
      table.querySelectorAll('tbody tr').forEach(function (r) { r.hidden = b.dataset.p && r.dataset.proto !== b.dataset.p; });
    });
  });
  document.querySelectorAll('table.sortable').forEach(function (t) {
    var asc = {};
    t.querySelectorAll('th').forEach(function (th, i) {
      function sort() {
        var k = th.dataset.k; asc[k] = !asc[k];
        var rows = Array.prototype.slice.call(t.tBodies[0].rows);
        rows.sort(function (a, b) {
          var x = a.cells[i].dataset.v, y = b.cells[i].dataset.v;
          if (x === '' && y === '') return 0; if (x === '') return 1; if (y === '') return -1;
          var nx = parseFloat(x), ny = parseFloat(y);
          var c = isNaN(nx) || isNaN(ny) ? x.localeCompare(y) : nx - ny;
          return asc[k] ? c : -c;
        });
        rows.forEach(function (r) { t.tBodies[0].appendChild(r); });
      }
      th.addEventListener('click', sort);
      th.addEventListener('keydown', function (ev) { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); sort(); } });
    });
  });
  window.addEventListener('beforeprint', function () { document.querySelectorAll('details').forEach(function (d) { d.open = true; }); });
})();
"""

PAGE = ("<!DOCTYPE html>\n<html lang=\"en\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        "<title>{title}</title><style>" + CSS.replace("{", "{{").replace("}", "}}") + "</style></head><body><main>{body}"
        "<footer>{footer}</footer></main><script type=\"application/json\" id=resolvent-data>{data}</script><script>"
        + JS.replace("{", "{{").replace("}", "}}") + "</script></body></html>\n")
