"""report.html: the results of one test as one page, with the content of the Results page of the window and the
numbers behind it.

It is built like the window: a sidebar with the sections, and the name of the test with its three views (overview,
charts, all numbers), which stay in place. A phone gets a floating bar instead. Without a script, and on paper, the
three views follow each other.

The page is self-contained: its style, script, fonts and logo (resolvent/reportkit) are inside the file, so it
opens offline and can be sent as it is. Everything is in the HTML itself, so it reads and prints without a
script. The script adds motion, the light and dark switch, tooltips, chart readouts, the protocol filter and
sorting. The design rules are in docs/DESIGN.md.
"""
from __future__ import annotations

import base64
import json
import math
from datetime import datetime
from functools import lru_cache
from html import escape as e
from pathlib import Path
from typing import Any

from . import decide, report
from .stats import count, fmt_ms, fmt_pct

KIT = Path(__file__).parent / "reportkit"
PROTO = {"udp": "UDP", "tcp": "TCP", "dot": "DoT", "doh": "DoH", "doh3": "DoH3", "doq": "DoQ"}
PROTO_LONG = {"udp": "Unencrypted DNS (UDP)", "tcp": "Unencrypted DNS (TCP)", "dot": "DNS over TLS (DoT)", "doh": "DNS over HTTPS (DoH)",
              "doh3": "DNS over HTTP/3 (DoH3)", "doq": "DNS over QUIC (DoQ)"}
SERIES = ["var(--s1)", "var(--s2)", "var(--s3)", "var(--s7)"]
PART_COLOR = {"expected": "var(--s1)", "fresh_cost": "var(--s3)", "resent_cost": "var(--s5)", "answer_cost": "var(--s4)", "fail_cost": "var(--s7)"}
CUSTOM_NOTE = ("Custom tests can be compared with other tests. They do not count toward a recommendation because "
               "their length can change.")
OLD_NOTE = ("This test was measured by an earlier version in a different way. It can be compared with other tests. It does not "
            "count toward a recommendation.")
DOMAINS_SHOWN = 40
RANKS_SHOWN = 25


# ---------------------------------------------------------------- small pieces

def _ms(v: float | None) -> str:
    return "Not measured" if v is None else f"{fmt_ms(v)} ms"


def _when(ts: float | None) -> str:
    if not ts:
        return ""
    dt = datetime.fromtimestamp(ts)
    return f"{dt.day} {dt:%b %Y, %H:%M}"


def _length(s: dict[str, Any]) -> str:
    a, b = s.get("started"), s.get("finished")
    if not a or not b or b <= a:
        return ""
    m = round((b - a) / 60)
    return f"{m // 60} h {m % 60} min" if m >= 60 else f"{max(1, m)} min"


def _say(*sentences: str, cls: str = "sub") -> str:
    """A paragraph whose sentences move to the next line whole when they do not fit."""
    return f'<p class="{cls}">' + " ".join(f"<span class=snt>{e(x)}</span>" for x in sentences if x) + "</p>"


def _tag(text: str, cls: str = "", tip: str = "") -> str:
    return f'<span class="tag {cls}"' + (f' title="{e(tip)}"' if tip else "") + f">{e(text)}</span>"


def _head(eyebrow: str, title: str, *sentences: str) -> str:
    return f'<div class=head><p class=eye>{e(eyebrow)}</p><h2>{e(title)}</h2>{_say(*sentences) if sentences else ""}</div>'


def _tile(inner: str, span: str = "", cls: str = "") -> str:
    return f'<div class="tile rise {span} {cls}">{inner}</div>'


def _facts(items: list[tuple[str, str]]) -> str:
    return "<dl class=facts>" + "".join(f"<div{' class=long' if len(v) > 85 else ''}><dt>{e(k)}</dt><dd>{e(v)}</dd></div>" for k, v in items if v) + "</dl>"


def _parts(u: dict[str, Any]) -> list[tuple[str, str, float, str]]:
    """(id, name, ms, color) of each part of the score. Tests saved before a part existed lack it."""
    out = []
    for pid, name in report.PARTS:
        v = u.get(pid)
        if v is None and pid == "expected":
            v = u.get("everyday")
        if v is None and pid == "answer_cost":
            v = u.get("answer_excess")
        out.append((pid, name, float(v or 0.0), PART_COLOR[pid]))
    return out


def _nice(v: float) -> float:
    if v <= 0:
        return 1.0
    p = 10 ** math.floor(math.log10(v))
    f = v / p
    return (1 if f <= 1 else 2 if f <= 2 else 5 if f <= 5 else 10) * p


def radar_svg(blips: list[tuple[float, float, bool]], size: int = 236) -> str:
    """The radar of the window: rings, spokes, a turning sweep, and one blip per server (angle and radius 0..1)."""
    c, r = size / 2, size / 2 - 4
    out = [f'<svg class=radar viewBox="0 0 {size} {size}" aria-hidden="true"><defs><radialGradient id=rg>'
           '<stop offset="0" stop-color="var(--accv)" stop-opacity=".22"/><stop offset="1" stop-color="var(--accv)" stop-opacity="0"/>'
           '</radialGradient><linearGradient id=sg x1="0" y1="1" x2="1" y2="0"><stop offset="0" stop-color="var(--s3)" stop-opacity="0"/>'
           '<stop offset="1" stop-color="var(--s3)" stop-opacity=".34"/></linearGradient></defs>'
           f'<circle cx="{c}" cy="{c}" r="{r}" fill="url(#rg)"/>']
    out += [f'<circle cx="{c}" cy="{c}" r="{r * i / 5:.1f}" fill="none" stroke="var(--accv)" stroke-opacity="{0.10 + 0.12 * i / 5:.2f}"/>'
            for i in range(1, 6)]
    for s in range(12):
        a = 2 * math.pi * s / 12
        out.append(f'<line x1="{c + math.cos(a) * r * .12:.1f}" y1="{c + math.sin(a) * r * .12:.1f}" x2="{c + math.cos(a) * r:.1f}" '
                   f'y2="{c + math.sin(a) * r:.1f}" stroke="var(--accv)" stroke-opacity=".12"/>')
    out.append(f'<path class=sweep d="M{c} {c}L{c} {c - r:.1f}A{r} {r} 0 0 1 {c + r * .643:.1f} {c - r * .766:.1f}Z" fill="url(#sg)"/>')
    for ang, rad, good in blips:
        a = 2 * math.pi * ang - math.pi / 2
        x, y, col = c + math.cos(a) * r * rad, c + math.sin(a) * r * rad, "var(--grnv)" if good else "var(--accv)"
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{10 if good else 7}" fill="{col}" fill-opacity=".2"/><circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="{col}"/>')
    return "".join(out) + "</svg>"


def line_svg(series: list[dict[str, Any]], bands: list[list[float]], label: str, height: int = 190) -> str:
    """Lines on one axis of milliseconds. series: [{name, color, points: [[seconds, ms or None]]}]."""
    w, h, left, bottom, top = 1200, height, 44, 22, 8
    pw, ph = w - left - 6, h - bottom - top
    xs = sorted({p[0] for s in series for p in s["points"]})
    ys = [p[1] for s in series for p in s["points"] if p[1] is not None]
    if len(xs) < 2 or not ys:
        return ""
    xmax = max(xs[-1], 1)
    step = _nice(max(max(ys), 1) / 4)          # round steps from 0, at most 4 of them, as in the window's charts
    ticks = max(1, math.ceil(max(max(ys), 1) / step - 1e-9))

    def px(x: float) -> float:
        return left + pw * min(max(x, 0), xmax) / xmax

    def py(y: float) -> float:
        return top + ph - ph * y / (step * ticks)

    read = {"w": w, "x": [round(px(x), 1) for x in xs], "t": [f"{int(max(x, 0) // 60)}:{int(max(x, 0) % 60):02d}" for x in xs], "s": []}
    out = [f'<rect x="{px(b[0]):.1f}" y="{top}" width="{max(2, px(b[1]) - px(b[0])):.1f}" height="{ph}" class=band />' for b in bands if b[0] < xmax]
    for g in range(ticks + 1):
        y = py(step * g)
        out.append(f'<line x1="{left}" x2="{left + pw}" y1="{y:.1f}" y2="{y:.1f}" class=g /><text x="{left - 7}" y="{y + 4:.1f}" text-anchor="end">{step * g:g}</text>')
    out.append(f'<text x="{left}" y="{h - 4}">0</text><text x="{left + pw}" y="{h - 4}" text-anchor="end">{round(xmax / 60)} min</text>'
               f'<line class=x y1="{top}" y2="{top + ph}"/>')
    for s in series:
        at = {p[0]: p[1] for p in s["points"]}
        run: list[str] = []
        d = ""
        for x, y in s["points"]:
            if y is None:
                run = []
                continue
            d += f"{'L' if run else 'M'}{px(x):.1f} {py(y):.1f}"
            run.append("")
        out.append(f'<path d="{d}" stroke="{s["color"]}"/>')
        vals = [at.get(x) for x in xs]
        read["s"].append({"n": s["name"], "v": [None if v is None else round(v, 1) for v in vals],          # type: ignore[attr-defined]
                          "y": [None if v is None else round(py(v), 1) for v in vals]})
    out += [f'<circle class=pt r="4.5" fill="{s["color"]}"/>' for s in series]
    legend = "".join(f'<span><i class=l style="--k:{s["color"]}"></i>{e(s["name"])}</span>' for s in series)
    return (f'<figure><div class=leg>{legend}</div><svg class=chart viewBox="0 0 {w} {h}" role="img" aria-label="{e(label)}" '
            f"data-c='{e(json.dumps(read, separators=(',', ':')), quote=True)}'>{''.join(out)}</svg></figure>")


# ---------------------------------------------------------------- sections

def _evidence(dec: dict[str, Any] | None, best: dict[str, Any], s: dict[str, Any]) -> str:
    if s.get("profile") == "custom":
        return _say(CUSTOM_NOTE)
    if decide.not_counted_why(s) == "method":
        return _say(OLD_NOTE)
    ev = decide.evidence(dec, best["uid"])
    dots = "".join(f'<i class="{"on" if i < ev["tied"] else ""}" style="--i:{i}"></i>' for i in range(ev["total"]))
    return (f'<div class=dots role="img" aria-label="Tied with the fastest in {ev["tied"]} of {count(ev["runs"], "test")}">{dots}</div>'
            + _say(ev["note"], "This counts the tests saved when this report was written."))


def _hero(s: dict[str, Any], ranked: list[dict[str, Any]], base: dict[str, Any] | None, autos: list[dict[str, Any]],
          dec: dict[str, Any] | None) -> str:
    prov = (s.get("network") or {}).get("provider") or {}
    prev = s.get("previous_on_network") or {}
    tod = s.get("time_of_day") or ""
    title = str(s.get("profile_title") or s.get("profile") or "")
    tags = _tag(f"{title} test" + (f", {tod}" if tod else ""))
    if prov.get("label"):
        tags += _tag(prov.get("shown") or prov["label"], "", "Internet provider during this test. A provider can have several network numbers (ASNs). The number can change while the network stays the same.")
    if prev.get("warm"):
        tags += _tag("Router cache may be warm", "w", f"This test started {round(prev.get('gap_minutes') or 0)} min after the previous test on this network. "
                     "The router may still hold answers from it. Automatic DNS then looks faster than usual.")
    ended = (f'<p class=warn>The test ended early because {e(s["stop_reason"])}. The results cover what was measured until then, '
             "and the test does not count toward a recommendation.</p>") if s.get("stop_reason") else ""
    if not ranked:
        return (f'<section class=hero id=result><div class=grid>{_tile(f"""<div class=th><p class=eye>Result</p><h2 class=h1>No server could be ranked</h2></div>{ended}"""
                + _say(*s.get("headline", [])) + f"<div class=tags>{tags}</div>")}</div></section>')
    best = ranked[0]
    lo, hi = ranked[0]["score"], ranked[min(9, len(ranked) - 1)]["score"]
    blips = [((i * 0.618) % 1, 0.15 + 0.8 * (u["score"] - lo) / (hi - lo) if hi > lo else 0.3, i == 0) for i, u in enumerate(ranked[:10])]
    versus = ""
    if base and base["uid"] != best["uid"]:
        mx = max(best["score"], base["score"]) or 1.0
        rows = "".join(f'<div><span>{e(n)}</span><span class=num>{fmt_ms(v)} ms</span><div class=track><i class="{c}" style="--w:{100 * v / mx:.1f}%"></i></div></div>'
                       for n, v, c in ((best["label"], best["score"], "g"), ("Automatic DNS", base["score"], "")))
        d = base["score"] - best["score"]
        if base.get("tied_best"):
            said = ('<p class=said>Automatic DNS was tied with it.</p>'
                    + _say("A change of servers would make no noticeable difference."))
        else:
            said = (f'<p class="said big"><span class=num data-n="{d:.1f}" data-dec=1>{fmt_ms(d)}</span> <span>ms faster per lookup than Automatic DNS '
                    f'({100 * d / base["score"]:.0f}%)</span></p>')
        versus = f"{said}<div class=vs>{rows}</div>"
    elif base:
        versus = "<p class=said>This is Automatic DNS, the server this network already gives its devices.</p>"
    elif autos:
        versus = _say("Automatic DNS was in this test but failed the reliability checks.", "It is listed under Not ranked, and the scores are not compared with it.")
    else:
        versus = _say("Automatic DNS was not in this test.", "Include it in the next test to compare these scores with the DNS this network uses now.")
    answer = _tile(f'{radar_svg(blips)}<div class=in><div class=th><p class=eye>Fastest server</p><h2 class=h1>{e(best["label"])}</h2></div>'
                   f'{ended}{versus}{_evidence(dec, best, s)}<div class=tags>{tags}</div></div>', "w8", "answer feature fillh")
    # ---- four numbers
    units = s.get("units", [])
    tied = sum(1 for u in ranked if u.get("tied_best"))
    sent = (s.get("test") or {}).get("queries") or sum(u.get("sent") or 0 for u in units)
    judged = sum((u.get("correct") or 0) + (u.get("failures") or 0) for u in units if u.get("rank"))
    good = sum(u.get("correct") or 0 for u in units if u.get("rank"))
    udp = [u for u in units if u.get("protocol") == "udp"]
    udp_n = sum((u.get("correct") or 0) + (u.get("failures") or 0) for u in udp)
    resent = sum(u.get("resent_judged") if u.get("resent_judged") is not None else (u.get("resent") or 0) for u in udp)

    def stat(v: float, dec_: int, unit: str, text: str, color: str) -> str:
        return (f'<div class="tile rise lift stat" style="--c:{color}"><p class=num><span data-n="{v:.{dec_}f}" data-dec={dec_}>{v:,.{dec_}f}</span>'
                f'<small> {e(unit)}</small></p><p class=small>{e(text)}</p></div>')

    loc = s.get("local") or {}
    stats = [stat(best["score"], 1 if best["score"] < 100 else 0, "ms", "score of the fastest server", "var(--grnv)"),
             stat(tied, 0, f"of {len(ranked)}", "servers tied with the fastest" if tied != 1 else "server is the fastest, with no ties", "var(--accv)"),
             stat(100 * good / judged if judged else 0, 1, "%", f"of {judged:,} judged lookups answered correctly", "var(--s3)"),
             stat(100 * resent / udp_n, 1, "%", "of UDP lookups were sent twice", "var(--s5)") if udp_n else
             stat(sent, 0, "", "lookups sent in this test", "var(--s7)")]
    if udp_n:
        stats.append(stat(sent, 0, "", f"lookups sent to {count(len(units), 'server')}", "var(--s7)"))
    if loc.get("ping_usual_ms") is not None:
        stats.append(stat(loc["ping_usual_ms"], 1, "ms", "usual ping to the router", "var(--s4)"))
    if len(stats) % 2:
        stats.append(stat(len({u.get("operator") for u in ranked}), 0, "", "DNS providers in the ranking", "var(--s2)"))
    return f'<section class=hero id=result><div class=grid>{answer}<div class="stats w4">{"".join(stats)}</div></div></section>'


def _ranking(s: dict[str, Any], ranked: list[dict[str, Any]], base: dict[str, Any] | None) -> str:
    if not ranked:
        return ""
    ends = sorted(u["score_ci"][1] or u["score"] or 0 for u in ranked)
    # A few servers can be ten times slower than the rest. The axis covers most servers and Automatic DNS, and
    # longer bars run to the edge with their number beside them.
    top = max(1.0, min(ends[-1], max(1.15 * ends[int(0.8 * (len(ends) - 1))], 1.15 * base["score"] if base else 0.0)))
    used = [pid for pid, _ in report.PARTS if any(v > 0.05 for u in ranked for p, _, v, _ in _parts(u) if p == pid)]
    rows = ""
    for u in ranked:
        lo, hi, sc = u["score_ci"][0] or u["score"], u["score_ci"][1] or u["score"], u["score"]
        ps = [p for p in _parts(u) if p[2] > 0.05]
        tip = f"{u['label']}: {fmt_ms(sc)} ms\n95% range {fmt_ms(lo)} to {fmt_ms(hi)} ms\n" + "\n".join(f"{n}: {fmt_ms(v)} ms" for _, n, v, _ in ps)
        auto = f'<span class=au style="--l:{100 * base["score"] / top:.2f}%"></span>' if base else ""
        gap = u.get("behind")
        diff = ("fastest" if u["rank"] == 1 else "tied" if u.get("tied_best") else f"+{fmt_ms(sc - ranked[0]['score'])} ms")
        dtip = (f"{fmt_ms(gap[0])} ms slower than the fastest\n95% range of the difference: {fmt_ms(gap[1])} to {fmt_ms(gap[2])} ms" if gap and u["rank"] > 1 else "")
        cut = min(1.0, sc / top)
        rows += (f'<tr class="{"tie" if u.get("tied_best") else ""}{" more" if u["rank"] > RANKS_SHOWN else ""}" data-proto="{e(u.get("protocol", ""))}"><td class=n>{u["rank"]}</td>'
                 f'<td class=name>{e(u["label"])}{"<span class=small>Automatic DNS</span>" if u.get("baseline") and "Automatic" not in u["label"] else ""}</td>'
                 f'<td class=b><div class="sb{" cut" if sc > top else ""}" title="{e(tip)}">{auto}<span class=st style="--w:{100 * cut:.2f}%">'
                 + "".join(f'<i style="--k:{c};--v:{v:.2f}"></i>' for _, _, v, c in ps)
                 + f'</span><span class=ci style="--l:{100 * min(1, lo / top):.2f}%;--r:{max(0.0, 100 * (min(1, hi / top) - min(1, lo / top))):.2f}%"></span></div></td>'
                 f'<td class="n num">{fmt_ms(sc)}</td><td class="n d"' + (f' title="{e(dtip)}"' if dtip else "")
                 + f'>{_tag(diff, "g") if u.get("tied_best") else e(diff)}</td></tr>')
    protos = [p for p in PROTO if any(u.get("protocol") == p for u in ranked)]
    pick = ('<div class=pick data-for=rank role=group aria-label="Protocol"><button type=button data-p="" class=on aria-pressed=true>All</button>'
            + "".join(f'<button type=button data-p="{p}" aria-pressed=false>{PROTO[p]}</button>' for p in protos) + "</div>") if len(protos) > 1 else ""
    names = dict(report.PARTS)
    leg = "<div class=leg>" + "".join(f'<span title="{e(report.PART_HELP[p])}"><i style="--k:{PART_COLOR[p]}"></i>{e(names[p])}</span>' for p in used) + "</div>"
    head = _head("Ranking", "Score by server",
                 "The score is the time one everyday lookup costs on this server, in milliseconds. Lower is better.",
                 "Each bar is split into the parts of the score, and the thin line across its end is the 95% range." + (" The dashed line marks Automatic DNS." if base else ""),
                 "Tied means that this test cannot tell the server from the fastest, or that the difference is below 3 ms or 5%.")
    return (f'<section id=ranking style="--c:var(--accv)">{head}' + _tile(
        f'<div class=row>{pick}{leg}</div><table class=rank id=rank><thead><tr><th class=n>#</th><th>Server</th><th>Parts of the score</th>'
        f'<th class=n>Score, ms</th><th class=n>Behind</th></tr></thead><tbody>{rows}</tbody></table>'
        + (f'<button type=button class=all data-for=rank>Show all {len(ranked)} servers</button>' if len(ranked) > RANKS_SHOWN else "")) + "</section>")


def _devices(s: dict[str, Any]) -> str:
    cards = ""
    for d in s.get("devices", []):
        same = d.get("same_company")
        mark = {"use": ("Use", "g"), "keep": ("Keep", "g"), "change": ("Change", "w")}.get(str(d.get("action")), ("No answer", ""))
        cards += _tile(f'<div class=row><h3>{e(d["name"])}</h3>{_tag(*mark)}</div><p><b>{e(d["verdict"])}</b></p>'
                       + ("<details><summary>Details</summary><div class=pad><ul class=small>" + "".join(f"<li>{e(x)}</li>" for x in d.get("lines", []))
                          + (f"<li>With one DNS provider: {e(same['verdict'])}</li>" if same else "") + "</ul></div></details>" if d.get("lines") or same else ""), "", "lift")
    if not cards:
        return ""
    return ('<section id=devices style="--c:var(--s2)">' + _head(
        "Devices", "Servers for each device", "One test can catch a brief slowdown.",
        "Change DNS settings after a recommendation. It needs 4 Standard or Thorough tests on this network: 2 at peak hours and 2 off-peak. They have to be on at least 2 different days.")
        + f"<div class=cards>{cards}</div></section>")


def _heat(rows: list[tuple[str, str, list[float | None]]], heads: list[tuple[str, str]], first: str, by_column: bool = False) -> str:
    """A table whose cells are shaded from the fastest to the slowest, per row or per column. Full color needs
    at least 10 ms and twice the fastest time, so a small difference keeps a pale color."""
    cols = list(zip(*[r[2] for r in rows], strict=True)) if by_column else []
    body = ""
    for name, tip, vals in rows:
        cells = ""
        for i, v in enumerate(vals):
            if v is None:
                cells += "<td class=h>-</td>"
                continue
            got = [x for x in (cols[i] if by_column else vals) if x is not None]
            lo, hi = min(got), max(got)
            f = ((v - lo) / max(hi - lo, lo, 10.0)) ** 0.7
            cells += f'<td class="h{" k" if f > 0.8 else ""}" style="--f:{0.05 + 0.8 * f:.2f}">{v:.0f}</td>'
        body += f'<tr><td class=name{f" title={chr(34)}{e(tip)}{chr(34)}" if tip else ""}>{e(name)}</td>{cells}</tr>'
    hs = "".join(f'<th style="text-align:center"{f" title={chr(34)}{e(t)}{chr(34)}" if t else ""}>{e(h)}</th>' for h, t in heads)
    return (f'<div class=scroll style="--min:{180 + 62 * len(heads)}px"><table class="heat stick"><thead><tr><th>{e(first)}</th>{hs}</tr></thead>'
            f"<tbody>{body}</tbody></table></div>")


def _speed(s: dict[str, Any], ranked: list[dict[str, Any]], base: dict[str, Any] | None) -> str:
    rows = [u for u in ranked if u.get("popular_p50") is not None][:12]
    if base and base in ranked and base not in rows:
        rows.append(base)
    if not rows:
        return ""
    # the axis covers the slowest 10% of every server. The slowest 1% can be ten times longer and run to the edge
    cmax = max(1.0, min(max(u.get("popular_p99") or u.get("popular_p90") or 0 for u in rows), 1.5 * max(u.get("popular_p90") or 0 for u in rows)))
    lanes = ""
    for u in rows:
        p5, p9 = u["popular_p50"], u.get("popular_p90") or u["popular_p50"]
        p99 = u.get("popular_p99") or p9
        lanes += (f'<tr><td class=name>{e(u["label"])}</td><td class=b><div class=lane title="{e(u["label"])}&#10;Median {fmt_ms(p5)} ms&#10;Slowest 10% from {fmt_ms(p9)} ms&#10;Slowest 1% from {fmt_ms(p99)} ms">'
                  f'<i class=q9 style="--l:{100 * p9 / cmax:.1f}%;--w:{100 * max(0, min(p99, cmax) - p9) / cmax:.1f}%"></i>'
                  f'<i class=q5 style="--l:{100 * p5 / cmax:.1f}%;--w:{max(0.6, 100 * (p9 - p5) / cmax):.1f}%"></i><i class=q0 style="--l:{100 * p5 / cmax:.1f}%"></i></div></td>'
                  f'<td class=n>{p5:.0f} / {p9:.0f} / {p99:.0f}</td></tr>')
    kinds = [("A", "IPv4 address of a common domain", lambda u: (u.get("by_qtype") or {}).get("A")),
             ("AAAA", "IPv6 address of a common domain", lambda u: (u.get("by_qtype") or {}).get("AAAA")),
             ("HTTPS", "Connection details of a common domain. Browsers ask for them.", lambda u: (u.get("by_qtype") or {}).get("HTTPS")),
             ("Cached", "A domain this server answered seconds before", lambda u: u.get("cached_p50")),
             ("Uncached", "A made-up domain no cache holds", lambda u: u.get("uncached_p50")),
             ("8 at once", "Time until the last of 8 lookups sent together is answered, as when a page opens", lambda u: u.get("burst_p50")),
             ("New conn.", "First lookup on a new encrypted connection, including the time to connect", lambda u: u.get("fresh_p50"))]
    kinds = [k for k in kinds if any(k[2](u) is not None for u in rows)]
    wide = ("w5 duo", "w7 duo") if len(kinds) > 5 else ("w6 duo", "w6 duo")
    lane_tile = _tile('<div class=th><h3>Consistency</h3>' + _say("Lookups of common domains. The dot is the median, the bar reaches the slowest 10%, and the line reaches the slowest 1%.",
                                                                  "A short bar and line mean steady lookup times.", cls="small")
                      + f'</div><table class=lanes><thead><tr><th>Server</th><th></th><th class=n>50% / 90% / 99%, ms</th></tr></thead><tbody>{lanes}</tbody></table>', wide[0])
    kind_tile = _tile('<div class=th><h3>Lookup time by kind</h3>' + _say("Medians in milliseconds. Stronger color means slower than the other servers in that column.", cls="small")
                      + "</div>" + _heat([(u["label"], "", [k[2](u) for k in kinds]) for u in rows], [(k[0], k[1]) for k in kinds], "Server", by_column=True), wide[1])
    # ---- by protocol, and websites
    bestper = [(p, next(u for u in ranked if u.get("protocol") == p)) for p in PROTO if any(u.get("protocol") == p for u in ranked)]
    pmax = max([u["score"] for _, u in bestper] + [1.0])
    prot = "".join(f'<div><span><b>{PROTO_LONG[p]}</b>, {e(u["label"])}</span><span class=num>{fmt_ms(u["score"])} ms</span><div class=track><i class=a style="--w:{100 * u["score"] / pmax:.1f}%"></i></div></div>'
                   for p, u in bestper)
    sites = list(dict.fromkeys(h["site"] for h in s.get("https", [])))
    scols = ranked[:10] + ([base] if base and base not in ranked[:10] else [])
    at = {(h["site"], h["uid"]): h["ms"] for h in s.get("https", [])}
    prot_tile = _tile('<div class=th><h3>Fastest server for each protocol</h3>' + _say(
        "Devices support different protocols. Many routers support only unencrypted DNS. Phones support DoT or DoH.",
        "Encrypted DNS takes longer because it has to open connections. It hides lookups from the internet provider.", cls="small")
        + f'</div><div class="vs wide" style="--cols:{(1, 1, 2, 3, 2, 3, 3)[min(6, len(bestper))]}">{prot}</div>', "w12")
    site_tile = _tile("<div class=th><h3>Website response at each server's answer</h3>" + _say(
        "Milliseconds until the first byte over HTTPS from the address each server returned. Column titles are ranks.", cls="small") + "</div>"
        + _heat([(site, "", [at.get((site, u["uid"])) for u in scols]) for site in sites],
                [("Auto" if u.get("baseline") else f"#{u['rank']}", u["label"]) for u in scols], "Website"), "w12") if sites and scols else ""
    return ('<section id=speed style="--c:var(--s3)">' + _head("Speed", "Lookup times by server",
            ("The fastest server" if len(rows) == 1 else f"The {min(12, len(rows))} fastest servers") + (" and Automatic DNS." if base and base in rows[12:] else "."))
            + f"<div class=grid>{lane_tile}{kind_tile}{prot_tile}{site_tile}</div></section>")


def _time(s: dict[str, Any], ranked: list[dict[str, Any]], base: dict[str, Any] | None) -> str:
    t0 = s.get("started") or 0
    picks = ranked[:3] + ([base] if base and base not in ranked[:3] else [])
    series = [{"name": "Automatic DNS" if u.get("baseline") else u["label"], "color": SERIES[i],
               "points": [[p[0] - t0, p[1]] for p in u.get("timeline") or []]} for i, u in enumerate(picks)]
    series = [x for x in series if len(x["points"]) > 1]
    if not series:
        return ""
    bands = [[b[0] - t0, b[1] - t0] for b in (s.get("spike_windows") or []) + (s.get("loss_windows") or []) + (s.get("disturbed") or [])]
    ping = s.get("ping_series") or []
    ping_fig = line_svg([{"name": "Slowest router ping", "color": "var(--tx3)", "points": [[p[0] - t0, p[2]] for p in ping]}], bands,
                        "Router ping during the test", height=110) if len(ping) > 1 else ""
    return ('<section id=time style="--c:var(--s7)">' + _head(
        "Over time", "Lookup times during the test", f"Median lookup time in each {s.get('bucket_s', 10)} seconds, in milliseconds.",
        "Shaded moments were set aside for every server alike.") + _tile(
        line_svg(series, bands, "Median lookup time of the fastest servers during the test") + ping_fig + _say(s.get("excluded_note") or "", cls="small")) + "</section>")


def _domains(s: dict[str, Any], ranked: list[dict[str, Any]], base: dict[str, Any] | None) -> str:
    cols = [u for u in ranked if not u.get("baseline")][:8] + ([base] if base else [])
    got = [r for r in s.get("per_name", []) if any(r["ms"].get(c["uid"]) is not None for c in cols)]
    if not got or len(cols) < 2:
        return ""
    # the domains that differ most between these servers first: they are where the choice of server matters

    def spread(r: dict[str, Any]) -> float:
        v = [r["ms"][c["uid"]] for c in cols if r["ms"].get(c["uid"]) is not None]
        return max(v) - min(v)

    got.sort(key=lambda r: -spread(r))
    heads = [("Auto" if c.get("baseline") else f"#{c['rank']}", c["label"]) for c in cols]
    rows = [(r["q"], f"List: {r['set']}" if r.get("set") else "", [r["ms"].get(c["uid"]) for c in cols]) for r in got]
    rest = (f"<details><summary>The other {count(len(rows) - DOMAINS_SHOWN, 'domain')}</summary><div class=pad>{_heat(rows[DOMAINS_SHOWN:], heads, 'Domain')}</div></details>"
            if len(rows) > DOMAINS_SHOWN else "")
    return ('<section id=domains style="--c:var(--cy)">' + _head(
        "By domain", "Lookup time by domain", f"{count(len(rows), 'domain')}. Times are in milliseconds. The domains with the largest difference between servers come first.",
        "Stronger color means slower than the fastest server for that domain.",
        "A single value a little above 1000 ms is usually one lost packet. A lookup is sent again after 1 second.")
        + _tile(_heat(rows[:DOMAINS_SHOWN], heads, "Domain") + rest) + "</section>")


def _servers(s: dict[str, Any], units: list[dict[str, Any]]) -> str:
    answers = {a["uid"]: a for a in s.get("answers", [])}
    sites: dict[str, list[dict[str, Any]]] = {}
    for h in s.get("https", []):
        sites.setdefault(h["uid"], []).append(h)
    rows = [u for u in units if u.get("rank")] + [u for u in units if not u.get("rank")]
    cols: list[tuple[str, str, str]] = [
        ("rank", "#", ""), ("label", "Server", ""), ("score", "Score", "ms"), ("popular_p50", "Common", "Median, ms"), ("popular_p90", "Slow 10%", "Of common domains, in ms"),
        ("popular_p99", "Slow 1%", "Of common domains, in ms"), ("cached_p50", "Cached", "Median, ms"), ("uncached_p50", "Uncached", "Median, ms"),
        ("burst_p50", "8 at once", "Median time until the last answer, ms"), ("fresh_p50", "New conn.", "Median, ms"), ("answer_excess", "Distance", "Mean extra time to connect to its answers, ms"),
        ("success", "Correct", "Share of judged lookups"), ("resent", "Resent", "UDP lookups that needed a second send"), ("failures", "Failed", "Lookups"), ("filtered", "Blocked", "Lookups blocked by filtering"), ("sent", "Sent", "Lookups")]
    cols = [c for c in cols if c[0] in ("rank", "label") or any(u.get(c[0]) is not None for u in rows)]

    def cell(u: dict[str, Any], k: str) -> str:
        v = u.get(k)
        text = "" if v is None else f"{100 * v:.1f}%" if k == "success" else fmt_ms(v) if isinstance(v, float) else str(v)
        return f'<td class="{"name" if k == "label" else "n"}" data-v="{"" if v is None else e(str(v))}">{e(text)}</td>'

    table = ('<div class=scroll style="--min:1080px"><table class="sort"><thead><tr>' + "".join(
        f'<th data-k="{k}" class="{"" if k == "label" else "n"}"{f" title={chr(34)}{e(t)}{chr(34)}" if t else ""}>{e(n)}</th>' for k, n, t in cols)
        + "</tr></thead><tbody>" + "".join("<tr>" + "".join(cell(u, k) for k, _, _ in cols) + "</tr>" for u in rows) + "</tbody></table></div>")
    det = ""
    for u in rows:
        a = answers.get(u["uid"])
        kinds = ", ".join(f"{n} {k}" for k, n in (u.get("failure_kinds") or {}).items())
        ps = [p for p in _parts(u) if p[2] > 0.05] if u.get("score") is not None else []
        bar = ("<div class=parts>" + "".join(f'<i style="--k:{c};--v:{v:.2f}" title="{e(n)}: {fmt_ms(v)} ms"></i>' for _, n, v, c in ps) + "</div><div class=leg>"
               + "".join(f'<span><i style="--k:{c}"></i>{e(n)} {fmt_ms(v)} ms</span>' for _, n, v, c in ps) + "</div>") if ps else ""
        ci = u.get("score_ci") or [None, None]
        enc = u.get("protocol") not in ("udp", "tcp")
        items = [("Score", f"{_ms(u.get('score'))} (95% range {fmt_ms(ci[0])} to {fmt_ms(ci[1])})" if u.get("score") is not None and ci[0] is not None else _ms(u.get("score"))),
                 ("Operator", str(u.get("operator") or "")), ("Hostname", str(u.get("host") or "")), ("Filtering", {"none": "None", "security": "Security", "family": "Family", "ads": "Ads"}.get(str(u.get("filtering")), "")),
                 ("Typical lookup", _ms(u.get("everyday"))), ("Common domains", f"{_ms(u.get('popular_p50'))}, slowest 10% {_ms(u.get('popular_p90'))}, slowest 1% {_ms(u.get('popular_p99'))}"),
                 ("Cached lookups", _ms(u.get("cached_p50"))), ("Uncached domains", _ms(u.get("uncached_p50")) + (f", slowest 10% {_ms(u.get('uncached_p90'))}" if u.get("uncached_p90") is not None else "")),
                 ("8 lookups at once", f"{_ms(u.get('burst_p50'))}, slowest 10% {_ms(u.get('burst_p90'))} ({count(u.get('n_bursts') or 0, 'burst')})" if u.get("burst_p50") is not None else ""),
                 ("First lookup on a new connection", _ms(u.get("fresh_p50")) if enc else ""),
                 ("Reconnections", f"{u.get('reconnects', 0)} of {u.get('reconnect_base', 0)} lookups" if enc else ""),
                 ("Resent lookups", f"{u.get('resent', 0)} needed a second send" if u.get("protocol") == "udp" else ""),
                 ("Answered correctly", fmt_pct(u.get("success"), 1) + (f" (95% range from {fmt_pct(u.get('success_lo'), 1)})" if u.get("success_lo") is not None else "") if u.get("success") is not None else "Not measured"),
                 ("Failed", f"{u.get('failures', 0)} of {u.get('sent', 0)}" + (f": {kinds}" if kinds else "")), ("Blocked by filtering", count(u.get("filtered") or 0, "lookup")),
                 ("Set aside", count(u.get("spike_set_aside") or 0, "lookup") + " during router delays or packet loss"),
                 ("Distant answers", f"{a['far']} of {count(a['names'], 'domain')} pointed to a farther server than the nearest one found" if a else "Not checked"),
                 ("Farthest answers", ", ".join(f"{w['q']} +{w['extra_ms']:.0f} ms" + (f" ({w['as_name']})" if w.get("as_name") else "") for w in a["worst"]) if a and a.get("worst") else ""),
                 ("Networks of its answers", ", ".join(f"{n} ({c})" for n, c in u.get("as_top") or [])),
                 ("Websites over HTTPS", ", ".join(f"{h['site']} {h['ms']:.0f} ms" for h in sites.get(u["uid"], []))),
                 ("Shared cache correction", f"+{u['sibling_adjust_ms']:.1f} ms on domains another of its servers had already looked up" if u.get("sibling_adjust_ms") else "")]
        side = _ms(u.get("score")) if u.get("rank") else "Not ranked"
        why = f'<p class=warn>{e(u.get("why_not") or u.get("disabled") or "")}</p>' if not u.get("rank") and (u.get("why_not") or u.get("disabled")) else ""
        det += f'<details><summary>{e(u["label"])}<span class=n>{side}</span></summary><div class=pad>{why}{bar}{_facts(items)}</div></details>'
    return ('<section id=servers style="--c:var(--accv)">' + _head("All servers", "Every number by server", "Select a column title to sort.", "The test folder also has results.csv and the raw records.")
            + '<div class=grid>' + _tile(table) + _tile(f"<div class=th><h3>Details by server</h3></div><div class=dets>{det}</div>") + "</div></section>")


def _notes(s: dict[str, Any], units: list[dict[str, Any]]) -> str:
    t0 = s.get("started") or 0
    bad = [u for u in units if not u.get("rank")]
    sc, test, dom, loc = s.get("scoring") or {}, s.get("test") or {}, s.get("domain_counts") or {}, s.get("local") or {}
    ch = s.get("choices") or {}
    tiles, short = [], []       # full rows, and short tiles that pack into columns
    if bad:
        floor = sc.get("reliability_floor") or 0.98
        tiles.append(_tile(f'<div class=th><h3>Not ranked ({len(bad)})</h3>' + _say(
            f"A ranked server answered at least {100 * floor:g}% of its lookups correctly and had enough lookups to judge. It was not stopped during the test, and it reported missing domains as missing.", cls="small")
            + "</div><ul>" + "".join(f"<li><b>{e(u['label'])}.</b> {e(u.get('why_not') or u.get('disabled') or ('Shown for reference only.' if u.get('eligible') else 'Too few correct answers to rank.'))}</li>" for u in bad) + "</ul>"))
    w = s.get("weights") or [sc.get("popular_weight"), sc.get("uncached_weight")]
    method = [("Test", f"{s.get('profile_title') or s.get('profile') or ''} ({s.get('run_id', '')})"), ("Lookups sent", f"{test['queries']:,}" if test.get("queries") else ""),
              ("Speed", f"{test['total_qps']:g} lookups per second in total, {test['per_unit_qps']:g} per server" if test.get("total_qps") and test.get("per_unit_qps") else ""),
              ("Protocols", ", ".join(PROTO.get(p, p) for p in ch.get("protocols") or [])), ("Addresses", {"ipv4": "IPv4", "ipv6": "IPv6", "both": "IPv4 and IPv6"}.get(str(ch.get("family")), "")),
              ("Domain lists", ", ".join(test.get("domain_sets") or [])), ("Common domains", f"{dom.get('tested', 0)} looked up, {dom.get('dead', 0)} not usable, {dom.get('unstable', 0)} unreliable" if dom else ""),
              ("Lookup time in the score", f"{100 * w[0]:.0f}% common domains and {100 * w[1]:.0f}% uncached" if w and w[0] is not None and w[1] is not None else ""),
              ("Cost of a failed lookup", f"{sc['failure_cost_ms']:g} ms" if sc.get("failure_cost_ms") else ""), ("Weight of answer distance", f"{sc['answer_weight']:g}" if sc.get("answer_weight") else ""),
              ("Lookups on new connections", f"{100 * sc['connection_share']:.0f}% for encrypted DNS" if sc.get("connection_share") is not None else ""),
              ("Smallest noticeable difference", f"{sc['notice_ms']:g} ms or 5%" if sc.get("notice_ms") is not None else ""),
              ("Router ping", f"{fmt_ms(loc.get('ping_usual_ms'))} ms usual, {fmt_ms(loc.get('ping_p90_ms'))} ms slowest 10%, {loc.get('ping_lost') or 0} lost" if loc.get("ping_samples") else ""),
              ("Other traffic", f"{loc['traffic_peak_in_mbps']:.1f} Mbps down and {loc.get('traffic_peak_out_mbps') or 0:.1f} Mbps up at most" if loc.get("traffic_peak_in_mbps") is not None else ""),
              ("Judged by", f"Resolvent {s.get('analyzed_by', '')}"), ("Measured by", f"Resolvent {test['version']}" if test.get("version") else "")]
    tiles.append(_tile(f"<div class=th><h3>How this test was measured</h3></div>{_facts(method)}"))
    if s.get("excluded_note"):
        short.append(_tile(f"<div class=th><h3>Moments set aside</h3></div>{_say(s['excluded_note'])}"))
    cache = [c for c in s.get("operator_cache") or [] if c.get("effect_ms") is not None]
    if cache:
        short.append(_tile("<div class=th><h3>Shared caches</h3></div><ul>" + "".join(f"<li>{e(report.cache_note(c))}</li>" for c in cache) + "</ul>"))
    if s.get("dead_names"):
        short.append(_tile("<div class=th><h3>Domains with no answer</h3></div>" + _say("No server returned an address for these domains. They are in no score.")
                           + '<div class=tags>' + "".join(_tag(d["q"], "p") for d in s["dead_names"]) + "</div>"))
    if s.get("skipped"):
        short.append(_tile("<div class=th><h3>Not tested</h3></div><ul>" + "".join(f"<li><b>{e(x.get('name', ''))} ({PROTO.get(x.get('protocol', ''), '')}).</b> {e(x.get('reason', ''))}</li>" for x in s["skipped"]) + "</ul>"))
    if len(short) < 3:
        tiles += short
    else:
        tiles.append(f"<div class=pack>{''.join(short)}</div>")
    if s.get("events"):
        tiles.append(_tile(f"<details><summary>Events during the test ({len(s['events'])})</summary><div class=pad><ul class=small>" + "".join(
            f'<li>{max(0, round(((ev.get("t") or t0) - t0) / 60)) if t0 else 0} min. {e(ev.get("what", ""))}{". " + e(ev["detail"]) if ev.get("detail") else ""}</li>' for ev in s["events"]) + "</ul></div></details>"))
    return ('<section id=notes style="--c:var(--s4)">' + _head("Notes", "Notes on this result") + f'<div class=grid>{"".join(tiles)}</div></section>')


# ---------------------------------------------------------------- the page

@lru_cache(maxsize=1)
def _kit() -> tuple[str, str, str]:
    """(style with fonts, script, logo as a data address), read once."""
    faces = ""
    for name, weight, file in (("Resolvent Sans", "400", "sans-400"), ("Resolvent Sans", "600", "sans-600"),
                               ("Resolvent Display", "600 800", "display-700"), ("Resolvent Code", "400", "code-400")):
        data = base64.b64encode((KIT / "fonts" / f"{file}.woff2").read_bytes()).decode()
        faces += f'@font-face{{font-family:"{name}";font-weight:{weight};font-display:swap;src:url(data:font/woff2;base64,{data}) format("woff2")}}\n'
    logo = "data:image/png;base64," + base64.b64encode((KIT / "logo.png").read_bytes()).decode()
    return faces + (KIT / "report.css").read_text(encoding="utf-8"), (KIT / "report.js").read_text(encoding="utf-8"), logo


# The signs of the three views, drawn like the window's icons (parts/icons.js).
ICONS = {k: f'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{v}</svg>'
         for k, v in {"overview": '<path d="M4 17a8 8 0 1 1 16 0"/><path d="M12 17l4-5"/>', "charts": '<path d="M5 20v-7M10 20V9M15 20v-5M20 20V5"/>',
                      "numbers": '<path d="M4 6h16M4 12h16M4 18h16M9 6v12"/>'}.items()}
THEME_FIRST = ("(function(){var t=null;try{t=localStorage.getItem('resolvent-report-theme')}catch(e){}var r=document.documentElement;"
               "r.dataset.theme=t||(matchMedia('(prefers-color-scheme:dark)').matches?'dark':'light');r.classList.add('go')})()")


def html_report(summary: dict[str, Any], decision: dict[str, Any] | None = None) -> str:
    s = summary
    units = sorted(s.get("units", []), key=lambda u: (u.get("rank") is None, u.get("rank") or 0))
    ranked = [u for u in units if u.get("eligible") and u.get("rank")]
    autos = [u for u in units if u.get("baseline") or u.get("kind") == "network"]
    # the comparison point: the fastest ranked Automatic DNS server, as in the window
    base = min((u for u in autos if u.get("eligible") and u.get("rank") and u.get("score") is not None), key=lambda u: u["score"], default=None)
    views = [("overview", "Overview", [("result", "Result", _hero(s, ranked, base, autos, decision)), ("ranking", "Ranking", _ranking(s, ranked, base)),
                                       ("devices", "Devices", _devices(s))]),
             ("charts", "Charts", [("speed", "Speed", _speed(s, ranked, base)), ("time", "Over time", _time(s, ranked, base)),
                                   ("domains", "By domain", _domains(s, ranked, base))]),
             ("numbers", "All numbers", [("servers", "All servers", _servers(s, units)), ("notes", "Notes", _notes(s, units))])]
    shown = [(i, n, [p for p in parts if p[2]]) for i, n, parts in views if any(p[2] for p in parts)]
    css, js, logo = _kit()
    net = (s.get("network") or {}).get("name") or "Unknown network"
    title = str(s.get("profile_title") or s.get("profile") or "")
    when = ", ".join(x for x in (_when(s.get("started")) or str(s.get("run_id", "")), title, str(s.get("time_of_day") or ""), _length(s)) if x)
    by = f"Resolvent {s.get('analyzed_by', '')}".strip()
    # the sidebar and the sheet of a phone hold the sections, grouped by view
    sections = "".join(f'<div class=grp data-view="{i}"><a class=vw href="#v-{i}">{ICONS[i]}<span>{e(n)}</span></a>'
                       + "".join(f'<a href="#{pid}">{e(pn)}</a>' for pid, pn, _ in parts) + "</div>" for i, n, parts in shown)
    tabs = "".join(f'<a href="#v-{i}" data-view="{i}">{e(n)}</a>' for i, n, _ in shown)
    theme = ('<button type=button class=theme aria-label="Switch between light and dark"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
             'stroke-width="2" aria-hidden="true"><circle cx="12" cy="12" r="8"/><path d="M12 4a8 8 0 0 1 0 16z" fill="currentColor"/></svg></button>')
    side = (f'<aside class=side><div class=brand><img src="{logo}" alt="" width=40 height=40><span>RESOLVENT</span></div>'
            f'<nav aria-label="Sections"><i class=pill></i>{sections}</nav><div class=foot><p>{e(by)}<br>by Vince Retutal</p>{theme}</div></aside>'.replace("<div class=foot>", radar_svg([], 96) + "<div class=foot>"))
    bar = (f'<nav class=bar aria-label="Views"><img src="{logo}" alt="Resolvent" width=28 height=28><div class=links>{tabs}</div>'
           '<button type=button class=now popovertarget=sheet><svg class=ring viewBox="0 0 18 18" aria-hidden="true"><circle cx="9" cy="9" r="7"/><circle cx="9" cy="9" r="7"/></svg><span id=here>Overview</span></button>'
           f'{theme}</nav><div class=sheet id=sheet popover>{sections}</div>')
    head = (f'<header class=top><div class=what><h1>{e(net)}</h1><p>{e(when)}</p></div><nav class="views seg" aria-label="Views">{tabs}</nav></header>')
    body = "".join(f'<div class=view id="v-{i}" data-view="{i}">{"".join(p[2] for p in parts)}</div>' for i, _, parts in shown)
    return ('<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>{e(net)}, {e(_when(s.get("started")) or str(s.get("run_id", "")))} - Resolvent</title><link rel="icon" href="{logo}">'
            f"<script>{THEME_FIRST}</script><style>{css}</style></head><body><div class=sky></div>{side}<div class=sheetpage>{bar}{head}<main>{body}"
            f"<footer>Made with {e(by)} by Vince Retutal.</footer></main></div><script>{js}</script></body></html>\n")
