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

from .stats import fmt_ms, fmt_pct

PROTO = {"udp": "UDP", "tcp": "TCP", "dot": "DoT", "doh": "DoH", "doh3": "DoH3", "doq": "DoQ"}
PROTO_LONG = {"udp": "Plain DNS (UDP)", "tcp": "Plain DNS (TCP)", "dot": "DNS over TLS (DoT)", "doh": "DNS over HTTPS (DoH)",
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
    ymax = _nice(max(ys))

    def px(x: float) -> float:
        return left + pw * x / xmax

    def py(y: float) -> float:
        return top + ph - ph * y / ymax

    out = [f'<svg class=chart viewBox="0 0 {w} {h}" role="img" aria-label="Line chart">']
    for b in bands:
        out.append(f'<rect x="{px(b[0]):.1f}" y="{top}" width="{max(2, px(b[1]) - px(b[0])):.1f}" height="{ph}" class=band />')
    for g in range(5):
        y = py(ymax * g / 4)
        out.append(f'<line x1="{left}" x2="{left + pw}" y1="{y:.1f}" y2="{y:.1f}" class=grid />'
                   f'<text x="{left - 6}" y="{y + 4:.1f}" text-anchor="end" class=axis>{ymax * g / 4:.0f}{" " + unit if g == 4 else ""}</text>')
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


def _evidence_html(dec: dict[str, Any] | None, best: dict[str, Any] | None, profile: str | None) -> str:
    if profile == "custom":
        return "<p class=small>A Custom test: it can be compared, but Decide does not count it, because its length can differ from test to test.</p>"
    if not best:
        return ""
    tied = 0
    if dec:
        t = next((t for t in dec.get("tally", []) if t["uid"] == best["uid"]), None)
        tied = t["tied"] if t else 0
    total = max(4, dec["runs"] if dec else 0)
    dots = "".join(f'<i class="{"on" if i < tied else ""}"></i>' for i in range(total))
    if not dec:
        note = "Standard and Thorough tests on this network count. This was the first."
    elif dec.get("ready") and tied >= dec.get("need_tied", 3):
        note = f"Enough evidence: tied with the best in {tied} of {dec['runs']} tests."
    else:
        note = (f"{4 - tied} more tests with it tied with the best are needed. " if tied < 4 else "") + dec.get("next", "")
    return (f'<p class=eyebrow>Evidence for a change, when this report was written: {min(tied, 4)} of 4 tests</p>'
            f'<div class=segs role="img" aria-label="{tied} of {total}">{dots}</div><p class=small>{e(note)}</p>')


def html_report(summary: dict[str, Any], decision: dict[str, Any] | None = None) -> str:
    s = summary
    units = s.get("units", [])
    net = (s.get("network") or {}).get("name") or "Unknown network"
    when = _when(s.get("started")) or s.get("run_id", "")
    ranked = sorted((u for u in units if u.get("eligible") and u.get("rank")), key=lambda u: u["rank"])
    base = min((u for u in units if (u.get("baseline") or u.get("kind") == "network") and u.get("score") is not None),
               key=lambda u: u["score"], default=None)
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
            for name, v, cls in ((best["name"], best["score"], "good"), ("Your network's DNS (baseline)", base["score"], "")):
                bars += (f'<div class=hbar><div class=hl><span>{e(name)}</span><b>{v:.0f} ms</b></div>'
                         f'<div class=track><span class="{cls}" style="width:{100 * v / mx:.1f}%"></span></div></div>')
            d = best["score"] - base["score"]
            pct = abs(100 * d / base["score"]) if base["score"] else 0
            delta = (f'<p class="delta {"good" if d < 0 else "warn"}">{"&minus;" if d < 0 else "+"}{abs(d):.0f} ms per everyday lookup '
                     f'compared with your network\'s DNS ({pct:.0f}% {"faster" if d < 0 else "slower"})</p>')
        elif not base:
            delta = "<p class=small>Your network's DNS was not in this test, so there is no baseline to compare with.</p>"
        prev = s.get("previous_on_network") or {}
        prov = ((s.get("network") or {}).get("provider") or {})
        tags = ""
        if prev.get("warm"):
            tags += (f'<span class="tag warn" title="This test started within 6 hours of the previous test on this network. '
                     f'The router may still have held answers from it, which makes your network\'s DNS look faster than usual.">'
                     f'Warm cache: {round(prev.get("gap_minutes") or 0)} min after the last test</span>')
        if prov.get("label"):
            tags += f'<span class=tag title="Providers move a line between their own numbers (ASNs), so the number can change while the network stays the same.">{e(prov.get("shown") or prov["label"])}</span>'
        tags += f'<span class=tag>{e(str(s.get("profile_title") or s.get("profile") or ""))}, {e(s.get("time_of_day") or "time unknown")}</span>'
        title = "Your network's DNS is the best here" if base and base["uid"] == best["uid"] else "Best for this network"
        hero = (f'<section class="card hero">{radar_svg(blips)}<div class=herobody><p class=eyebrow>{title}</p>'
                f'<h2 class=big>{e(best["label"])}</h2>{bars}{delta}{_evidence_html(decision, best, s.get("profile"))}'
                f'<p class=tags>{tags}</p></div></section>')
    ended = f"<p class=warn>The test ended early: {e(s['stop_reason'])}.</p>" if s.get("stop_reason") else ""
    head = (f'<section class=card><p class=eyebrow>{e(str(s.get("profile_title") or ""))} test, {e(s.get("time_of_day") or "")}</p>'
            f'<h1>{e(net)}</h1><p class=small>{e(when)}</p>{ended}'
            + "".join(f"<p>{e(x)}</p>" for x in s.get("headline", [])) + "</section>")
    # ---- devices
    devices = ""
    for d in s.get("devices", []):
        same = d.get("same_company")
        devices += (f"<div class=device><h3>{e(d['name'])}</h3><p><b>{e(d['verdict'])}</b></p>"
                    + "".join(f"<p class=small>{e(x)}</p>" for x in d.get("lines", []))
                    + (f"<p class=small><b>Same company instead:</b> {e(same['verdict'])}</p>" if same else "") + "</div>")
    devices = (f'<section class=card><p class=eyebrow>Your devices</p><h2>What this test says to set</h2>{devices}'
               '<p class=small>One test can be lucky. A change is worth making when the same picks win across four Standard or Thorough tests (see Decide in Resolvent).</p></section>') if devices else ""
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
        f'<td>{e(u["label"])}{" <span class=small>(your network&#39;s DNS)</span>" if u.get("baseline") else ""}</td>'
        f'<td class=b>{bar(u)}</td><td class=n>{fmt_ms(u["score"])} ms</td></tr>' for u in ranked)
    filt = "".join(f'<button type=button data-p="{p}">{PROTO[p]}</button>' for p in protos)
    ranking = (f'<section class=card><p class=eyebrow>Ranking</p><h2>Score per resolver address</h2>'
               '<p class=small>The average wait for one everyday lookup, in milliseconds, plus a cost for failed lookups and for answers that point farther away than the best answer. Lower is better. The shaded bar is the 95% range, the upright mark the score, and the thin line your network\'s DNS. Bold rows were tied with the best.</p>'
               f'<div class=filters><button type=button data-p="" class=on>All</button>{filt}</div>'
               f'<table class=rank><thead><tr><th>#</th><th>Resolver address</th><th>95% range</th><th>Score</th></tr></thead><tbody>{rows}</tbody></table></section>') if ranked else ""
    # ---- details per address
    answers = {a["uid"]: a for a in s.get("answers", [])}
    sites: dict[str, list[dict[str, Any]]] = {}
    for h in s.get("https", []):
        sites.setdefault(h["uid"], []).append(h)
    det = ""
    for u in ranked + [u for u in units if not u.get("rank")]:
        a = answers.get(u["uid"])
        kinds = ", ".join(f"{n} {k}" for k, n in (u.get("failure_kinds") or {}).items())
        items = [("Score", f'{_ms(u.get("score"))} (95% range {_ms(u["score_ci"][0])} to {_ms(u["score_ci"][1])})' if u.get("score") is not None else (u.get("why_not") or "not ranked")),
                 ("Everyday wait", _ms(u.get("everyday"))), ("Failed lookups cost", _ms(u.get("fail_cost"))),
                 ("Farther answers cost", _ms(u.get("answer_excess"))),
                 ("Names people visit: middle, slow 10%, slowest 1%", f'{_ms(u.get("popular_p50"))}, {_ms(u.get("popular_p90"))}, {_ms(u.get("popular_p99"))}'),
                 ("Names it had cached", _ms(u.get("cached_p50"))), ("Names no cache holds", _ms(u.get("uncached_p50"))),
                 ("On a new connection", _ms(u.get("fresh_p50"))),
                 ("Answered correctly", fmt_pct(u.get("success"), 1) if u.get("success") is not None else "not measured"),
                 ("Failed", f'{u.get("failures", 0)} of {u.get("sent", 0)}' + (f": {kinds}" if kinds else "")),
                 ("Refused on purpose (filtering)", str(u.get("filtered", 0))),
                 ("Set aside (slow router moments)", f'{u.get("spike_set_aside", 0)} lookups'),
                 ("Farther answers", f'{a["far"]} of {a["names"]} names pointed farther than the best' if a else "not checked"),
                 ("Websites over HTTPS", ", ".join(f'{h["site"]} {h["ms"]:.0f} ms' for h in sites.get(u["uid"], [])) or "not timed"),
                 ("Shared cache correction", f'+{u["sibling_adjust_ms"]:.1f} ms added back' if u.get("sibling_adjust_ms") else "none needed")]
        det += (f'<details><summary>{e(u["label"])} <span class=small>{_ms(u.get("score")) if u.get("score") is not None else "not ranked"}</span></summary>'
                '<dl>' + "".join(f"<dt>{e(k)}</dt><dd>{e(v)}</dd>" for k, v in items) + "</dl></details>")
    details = f'<section class=card><p class=eyebrow>Details</p><h2>What each score is made of</h2>{det}</section>' if det else ""
    # ---- over time
    picks = ranked[:3] + ([base] if base and base not in ranked[:3] else [])
    series = [{"name": "Your network's DNS" if u.get("baseline") else u["label"], "color": SERIES[i],
               "points": [[p[0] - t0, p[1]] for p in u.get("timeline") or []]} for i, u in enumerate(picks)]
    bands = [[b[0] - t0, b[1] - t0] for b in (s.get("spike_windows") or [])] + [[d[0] - t0, d[1] - t0] for d in (s.get("disturbed") or [])]
    timeline = ""
    if series and len(series[0]["points"]) > 1:
        ping = s.get("ping_series") or []
        ping_svg = line_svg([{"name": "Router ping, slowest in each slice", "color": "var(--tx2)", "points": [[p[0] - t0, p[2]] for p in ping]}],
                            bands, height=100) if len(ping) > 1 else ""
        loc = s.get("local") or {}
        note = (f'Router ping usually {fmt_ms(loc.get("ping_usual_ms"))} ms. {loc.get("spikes", 0)} slow moments set aside.'
                if loc.get("ping_available") else "Your router did not answer ping, so slow moments could not be set aside.")
        timeline = (f'<section class=card><p class=eyebrow>Over time</p><h2>Answer times during the test</h2>'
                    f'<p class=small>The middle answer time in each {s.get("bucket_s", 10)}-second slice. Shaded slices were set aside for every resolver alike.</p>'
                    f'{line_svg(series, bands)}' + (f'<h3>Router ping</h3>{ping_svg}' if ping_svg else "") + f'<p class=small>{e(note)}</p></section>')
    # ---- consistency
    crow = [u for u in ranked if u.get("popular_p50") is not None][:10]
    cmax = max([(u.get("popular_p99") or u.get("popular_p90") or 0) for u in crow] + [1.0])
    cons = "".join(
        f'<tr><td>{e(u["label"])}</td><td class=b><div class=lane title="middle {fmt_ms(u["popular_p50"])} ms, slow 10% {fmt_ms(u.get("popular_p90"))} ms, slowest 1% {fmt_ms(u.get("popular_p99"))} ms">'
        f'<span class=tail style="left:{100 * (u.get("popular_p90") or 0) / cmax:.1f}%;width:{100 * max(0, (u.get("popular_p99") or u.get("popular_p90") or 0) - (u.get("popular_p90") or 0)) / cmax:.1f}%"></span>'
        f'<span class=box style="left:{100 * u["popular_p50"] / cmax:.1f}%;width:{max(0.6, 100 * ((u.get("popular_p90") or u["popular_p50"]) - u["popular_p50"]) / cmax):.1f}%"></span>'
        f'<span class=dot style="left:{100 * u["popular_p50"] / cmax:.1f}%"></span></div></td>'
        f'<td class=n>{u["popular_p50"]:.0f} / {(u.get("popular_p90") or 0):.0f} / {(u.get("popular_p99") or 0):.0f} ms</td></tr>' for u in crow)
    consistency = (f'<section class=card><p class=eyebrow>Consistency</p><h2>Steady or jumpy</h2>'
                   '<p class=small>For names people visit: the dot is the middle answer time, the bar runs to the slow 10%, and the thin line to the slowest 1%. Shorter is steadier.</p>'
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
        st = ("<h3>Websites at the addresses each resolver gave</h3><p class=small>Time to the first byte over HTTPS, in milliseconds.</p>"
              "<table><thead><tr><th>Site</th>" + "".join(f'<th class=n title="{e(u["label"])}">#{u["rank"]}</th>' for u in scols) + "</tr></thead><tbody>"
              + "".join("<tr><td>" + e(site) + "</td>" + "".join(
                  f'<td class=n>{next((f"{h["ms"]:.0f}" for h in s.get("https", []) if h["site"] == site and h["uid"] == u["uid"]), "none")}</td>' for u in scols)
                  + "</tr>" for site in site_names) + "</tbody></table>")
    protocols = (f'<section class=card><p class=eyebrow>By protocol</p><h2>The best of each protocol</h2>'
                 '<p class=small>Not every device can use every protocol. This is the best address of each protocol in this test.</p>'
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
                    cells += '<td class=hm title="not asked"></td>'
                    continue
                f = (v - lo2) / (hi2 - lo2) if hi2 > lo2 else 0
                cells += (f'<td class=hm style="--f:{0.08 + 0.72 * f:.2f}" title="{e(r["q"])}, {e(c["label"])}: {v:.1f} ms">'
                          f'<span class="{"hi" if f > 0.55 else ""}">{v:.0f}</span></td>')
            body += f"<tr><td>{e(r['q'])}</td>{cells}</tr>"
        heads = "".join(f'<th class=n title="{e(c["label"])}">{"You" if c.get("baseline") else "#" + str(c["rank"])}</th>' for c in hcols)
        heat = (f'<section class=card><p class=eyebrow>Name by name</p><h2>Which sites each resolver is slow for</h2>'
                '<p class=small>The middle answer time of each name, in milliseconds. The darker the cell, the slower than the fastest address for that name. Hover a cell for the numbers.</p>'
                f'<table class=heat><thead><tr><th>Name</th>{heads}</tr></thead><tbody>{body}</tbody></table>'
                f'<p class=small>{len(hrows)} names in this test{", the first 60 shown" if len(hrows) > 60 else ""}.</p></section>')
    # ---- table of every address
    tcols = [("rank", "#"), ("label", "Resolver address"), ("protocol", "Protocol"), ("score", "Score"), ("popular_p50", "Visited"),
             ("uncached_p50", "No cache"), ("success", "Correct"), ("failures", "Failed")]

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
    table = ('<section class=card><p class=eyebrow>All numbers</p><h2>Table of every address</h2>'
             '<p class=small>In milliseconds. Click a column title to sort. The test folder has results.csv with every column.</p>'
             '<table class=sortable><thead><tr>' + "".join(f'<th data-k="{k}" tabindex=0>{t}</th>' for k, t in tcols)
             + f'</tr></thead><tbody>{trows}</tbody></table></section>')
    # ---- notes
    notes = ""
    bad = [u for u in units if not u.get("rank")]
    if bad:
        notes += "<h3>Not ranked</h3><ul class=small>" + "".join(
            f"<li>{e(u['label'])}: {e(u.get('why_not') or u.get('disabled') or 'not enough answers')}</li>" for u in bad) + "</ul>"
    if s.get("dead_names"):
        notes += ("<h3>Names that got no address</h3><p class=small>" + e(", ".join(d["q"] for d in s["dead_names"]))
                  + ". No resolver gave an address for them, so they were left out of every score.</p>")
    for c in s.get("operator_cache") or []:
        if c.get("effect_ms") is not None:
            notes += (f'<p class=small>Shared cache, {e(c["operator"])}: a name asked after another of its addresses had asked it came back '
                      f'{abs(c["effect_ms"]):.1f} ms {"faster" if c["effect_ms"] >= 0 else "slower"}'
                      + (", so that difference was added back to the later lookups." if c.get("adjusted") else ", which is within the noise, so nothing was changed.") + "</p>")
    loc = s.get("local") or {}
    dist = s.get("disturbed") or []
    notes += ("<h3>Set aside</h3><p class=small>" + (f'{loc.get("spikes", 0)} slow router moments' if loc.get("ping_available") else "No router ping")
              + (f", and {len(dist)} moments when " + e("; ".join(d[2] for d in dist)) if dist else "") + ". Lookups from these moments count for no resolver.</p>")
    if s.get("events"):
        notes += "<h3>During the test</h3><ul class=small>" + "".join(
            f'<li>{max(0, round(((ev.get("t") or t0) - t0) / 60)) if t0 else ""} min: {e(ev.get("what", ""))}{". " + e(ev["detail"]) if ev.get("detail") else ""}</li>'
            for ev in s["events"][:30]) + "</ul>"
    notes_html = f'<section class=card><p class=eyebrow>Notes</p><h2>Left out, and other things to know</h2>{notes}</section>'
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
