"""Recommendations per device.

failover devices (one server at a time: routers, phones): rank by score, the expected cost of one lookup
when only that server is used, and keep what is set unless something is clearly better.

race devices (all upstreams at once, first answer wins: SmartDNS): judge whole sets with the race
simulation in race.py, and only suggest a swap that makes the race clearly faster."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .analyze import Analysis, UnitResult
from .config import Device
from .plan import split_uid
from .race import Race, clearly_better, clearly_worse
from .stats import count, fmt_ms, fmt_pct

DECIDE_NOTE = ("This result comes from one test at one time of day. A recommendation needs 4 Standard or "
               "Thorough tests on this network, 2 at peak hours and 2 off-peak, on at least 2 different days.")


@dataclass
class DeviceRec:
    device_id: str
    name: str
    verdict: str
    picks: list[UnitResult] = field(default_factory=list)
    current: list[tuple[str, UnitResult | None]] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    selection: str = "failover"
    race: dict | None = None
    # What the verdict says, for the logic that adds tests up (Decide): "use" (no current servers given),
    # "keep" or "change" (the servers it uses now), or "none" (nothing it can use was ranked).
    action: str = "none"
    # The other choice for the same device: all servers from the one company that ranked best. Its servers
    # steer you to the same content servers, so streaming and downloads behave the same whichever answers,
    # but an outage at that company takes all of them down at once.
    same_company: dict[str, Any] | None = None
    # the servers this device can use that were tied with the fastest of them in this test
    tied: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {"device_id": self.device_id, "name": self.name, "verdict": self.verdict, "selection": self.selection,
                "picks": [p.uid for p in self.picks], "lines": self.lines,
                "current": [[spec, u.uid if u else None] for spec, u in self.current], "race": self.race,
                "action": self.action, "tied": self.tied,
                "same_company": self.same_company}


def _match(spec: str, units: list[UnitResult]) -> UnitResult | None:
    rid, ip, proto = split_uid(spec)
    if ip.count(":") == 1:          # 1.2.0 wrote "ip:port"
        ip = ip.split(":")[0]
    for u in units:
        if u.resolver_id == rid and u.ip == ip and u.protocol == proto:
            return u
    return None


def _spec_label(spec: str) -> str:
    """A server the device uses, from its spec: "cloudflare@1.1.1.1/doh" gives "1.1.1.1 (DoH)"."""
    from resolvent.plan import PROTO_LABEL

    _rid, ip, proto = split_uid(spec)
    return f"{ip} ({PROTO_LABEL.get(proto, proto)})"


def _clearly_better(a: UnitResult, b: UnitResult, notice_ms: float = 0.0) -> bool:
    """a is faster than b beyond the uncertainty of their difference, and by enough to notice in use
    (analyze.notice_margin of b's score): a change of servers for a difference nobody would feel is not worth
    making."""
    from resolvent.analyze import notice_margin
    from resolvent.scoring import difference

    d = difference(b, a)
    return d is not None and b.score is not None and d[1] > 0 and d[0] >= notice_margin(b.score, notice_ms)


def _pick(cands: list[UnitResult], slots: int, min_ops: int) -> list[UnitResult]:
    picks: list[UnitResult] = []
    used_resolvers: set[str] = set()
    for u in cands:
        if len(picks) >= slots:
            break
        if u.resolver_id in used_resolvers:
            continue
        ops = {p.operator for p in picks}
        need = min_ops - len(ops)
        left = slots - len(picks)
        if u.operator in ops and need >= left and any(c.operator not in ops and c.resolver_id not in used_resolvers
                                                      for c in cands):
            continue
        picks.append(u)
        used_resolvers.add(u.resolver_id)
    return picks


def _same_company(cands: list[UnitResult], slots: int) -> list[UnitResult]:
    """Up to `slots` servers (different addresses) from the company of the best candidate, best first."""
    if not cands:
        return []
    company = cands[0].operator
    picks: list[UnitResult] = []
    ips: set[str] = set()
    for u in cands:
        if u.operator == company and u.ip not in ips:
            picks.append(u)
            ips.add(u.ip)
        if len(picks) >= slots:
            break
    return picks


def _lines(picks: list[UnitResult]) -> list[str]:
    out = []
    for i, p in enumerate(picks, 1):
        # Windows names the first two "Preferred DNS" and "Alternate DNS".
        role = "Preferred DNS" if i == 1 else ("Alternate DNS" if i == 2 else f"Server {i}")
        tie = " Tied with the fastest." if p.tied_best else ""
        out.append(f"{role}: {p.label}{(', hostname ' + p.host) if p.host else ''}. Score {fmt_ms(p.score)} ms. "
                   f"A typical lookup, with common and uncached domains weighted together, took {fmt_ms(p.everyday)} ms. "
                   f"For common domains alone, the slowest 10% of lookups took {fmt_ms(p.p('popular', 90))} ms or more.{tie}")
    return out


def _protocol_list(protos: set[str]) -> str:
    """Protocol names as people write them, in the usual order: "DoT", "UDP and DoH", "UDP, DoT, and DoH"."""
    from resolvent.plan import PROTO_LABEL

    names = [PROTO_LABEL[p] for p in PROTO_LABEL if p in protos] + sorted(p for p in protos if p not in PROTO_LABEL)
    if len(names) <= 2:
        return " and ".join(names)
    return ", ".join(names[:-1]) + ", and " + names[-1]


def for_devices(a: Analysis, devices: list[Device]) -> list[DeviceRec]:
    out = []
    for dev in devices:
        d: dict[str, Any] = {"id": dev.id, "name": dev.name, "protocols": dev.protocols, "slots": dev.slots,
             "min_operators": dev.min_operators, "current": dev.current, "filtering": dev.filtering,
             "selection": dev.selection}
        allowed = set(d["filtering"])
        protos = set(d["protocols"])
        cands = [u for u in a.ranked if u.protocol in protos and u.kind in ("public", "isp") and u.filtering in allowed]
        rec = DeviceRec(d["id"], d["name"], "")
        # saved even when nothing could be recommended, so later decisions still know what the device uses
        rec.current = [(spec, _match(spec, a.units)) for spec in d.get("current", [])]
        if not cands:
            tested = {u.protocol for u in a.units}
            if not protos & tested:
                rec.verdict = (f"Not tested. This device uses {_protocol_list(protos)}, and this test included "
                               f"{_protocol_list(tested) or 'no protocols'}.")
            else:
                rec.verdict = "No server this device can use was reliable enough in this test."
            out.append(rec)
            continue
        from resolvent.analyze import notice_margin
        from resolvent.scoring import tied

        margin = notice_margin(cands[0].score or 0.0, float(a.scoring.get("notice_ms", 3.0)))
        rec.tied = [u.uid for u in cands if u is cands[0] or tied(u, cands[0], margin)]
        sel = d["selection"]
        rec.selection = sel
        if sel == "race":
            _race_device(a, d, cands, rec)
            out.append(rec)
            continue
        picks = _pick(cands, d["slots"], d.get("min_operators", 1))
        rec.picks = picks
        cur = [(spec, _match(spec, a.units)) for spec in d.get("current", [])]
        rec.current = cur
        if cur:
            keep, changes = [], []
            kept: list[UnitResult] = []
            measured = [(spec, cu) for spec, cu in cur if cu is not None]
            for spec, cu in cur:
                if cu is None:
                    changes.append(f"{_spec_label(spec)} was not in this test. There is no result for it.")
            if not measured:
                # none of them was tested: no keep or change answer, only what the device could use
                rec.action = "none"
                rec.verdict = ("The servers this device uses now were not in this test. There is no keep or change "
                               "answer. The next test gives one when their resolvers and protocols are selected on the Test page.")
                rec.lines = changes + _lines(picks)
                out.append(rec)
                continue
            cur_uids = {cu.uid for _, cu in measured}
            proposed: list[UnitResult] = []
            # worst first, so the best replacement goes where it helps most
            order = sorted(measured, key=lambda x: (x[1].eligible, -(x[1].score or 1e9)))
            for _spec, cu in order:
                others = {c.operator for _, c in measured if c.uid != cu.uid} | {p.operator for p in proposed}
                pool = [p for p in cands if p.uid not in cur_uids and p not in proposed and p.operator not in others]
                if not cu.eligible:
                    alt = pool[0] if pool else None
                    if alt:
                        proposed.append(alt)
                    changes.append(f"Replace {cu.label}. {cu.why_not}" + (f" Suggested replacement: {alt.label}." if alt else
                                                                          " No reliable replacement from another DNS provider was tested."))
                    continue
                better = [p for p in pool if _clearly_better(p, cu, float(a.scoring.get("notice_ms", 3.0)))]
                if better:
                    b = better[0]
                    proposed.append(b)
                    changes.append(f"Replace {cu.label} ({fmt_ms(cu.score)} ms) with {b.label} ({fmt_ms(b.score)} ms). "
                                   "It was faster beyond the 95% range of the difference and by enough to notice.")
                else:
                    keep.append(cu.label)
                    kept.append(cu)
            if any(c.startswith("Replace") for c in changes):
                rec.action = "change"
                rec.picks = kept + proposed
                rec.verdict = "Change some of the servers it uses now."
            else:
                rec.action = "keep"
                rec.picks = [cu for _, cu in measured]
                rec.verdict = ("Keep the servers it uses now. No tested server was faster by more than the margin of error "
                               "and by enough to notice.")
            rec.lines = changes + [f"Keep {k}." for k in keep]
            rec.lines.append(DECIDE_NOTE)
        else:
            rec.action = "use"
            rec.verdict = "Use " + " and ".join(p.label for p in picks) + "."
            rec.lines += _lines(picks)
            if len({p.operator for p in picks}) < d.get("min_operators", 1):
                rec.lines.append("Only one DNS provider had reliable servers this device can use. There is no backup "
                                 "from a second DNS provider.")
            same = _same_company(cands, d["slots"])
            if d["slots"] >= 2 and same and [p.uid for p in same] != [p.uid for p in picks]:
                lines = _lines(same)
                if len(same) < 2:
                    lines.append(f"Only one {same[0].operator} server was reliable in this test. This choice has no "
                                 "second server.")
                rec.same_company = {"company": same[0].operator, "verdict": "Use " + " and ".join(p.label for p in same) + ".",
                                    "picks": [p.uid for p in same], "lines": lines}
        out.append(rec)
    return out


def headline(a: Analysis) -> list[str]:
    lines = []
    if not a.ranked:
        return ["No server was reliable enough to rank in this test. The reasons are listed under Not ranked."]
    best = a.ranked[0]
    tied = [u for u in a.ranked if u.tied_best and u is not best]
    lines.append(f"The fastest server is {best.label}. Its score is {fmt_ms(best.score)} ms per lookup.")
    if tied:
        shown = [u.label for u in tied[:5]] + ([f"{len(tied) - 5} more"] if len(tied) > 5 else [])
        names = shown[0] if len(shown) == 1 else ", ".join(shown[:-1]) + (", and " if len(shown) > 2 else " and ") + shown[-1]
        lines.append(f"{names} {'was' if len(tied) == 1 else 'were'} tied with it. The difference is "
                     "within the 95% range or too small to notice.")
    bad = [u for u in a.units if not u.eligible and u.why_not and u.disabled_kind != "not-offered"]
    if bad:
        lines.append(f"{count(len(bad), 'server')} failed the reliability checks and {'is' if len(bad) == 1 else 'are'} "
                     "not recommended. The reasons are listed under Not ranked.")
    return lines


# ======================================================================== race devices

def _ops(uids: list[str], by: dict[str, UnitResult]) -> set[str]:
    return {by[u].operator for u in uids}


def _race_greedy_new(race: Race, cands: list[UnitResult], slots: int, by: dict[str, UnitResult]) -> list[str]:
    """No current set: add the member that lowers the expected race wait most, one operator each."""
    chosen: list[str] = []
    while len(chosen) < slots:
        best, best_e = None, None
        for c in cands:
            if c.uid in chosen or c.operator in _ops(chosen, by):
                continue
            s = chosen + [c.uid]
            if not race.covers(s):
                continue
            e = race.stats(s).expected
            if e is not None and (best_e is None or e < best_e):
                best, best_e = c.uid, e
        if best is None:
            break
        chosen.append(best)
    return chosen


def _race_device(a: Analysis, d: dict, cands: list[UnitResult], rec: DeviceRec) -> None:
    race = Race(a.race_pop, a.race_unc, a.race_answer, a.weights)
    by = {u.uid: u for u in a.units}
    cur = [(spec, _match(spec, a.units)) for spec in d.get("current", [])]
    rec.current = cur
    lab = lambda uid: by[uid].label  # noqa: E731
    info: dict = {"members": [], "swaps": [], "changes": []}
    if not cur:
        chosen = _race_greedy_new(race, cands, d["slots"], by)
        if not chosen:
            rec.verdict = ("Not enough lookups were shared between the servers in this test to estimate how they "
                           "perform when asked at the same time.")
            return
        st = race.stats(chosen)
        rec.picks = [by[u] for u in chosen]
        rec.action = "use"
        rec.verdict = "Use " + " and ".join(lab(u) for u in chosen) + "."
        rec.lines.append(_race_line("These servers together", st))
        info.update(current=st.to_dict(), proposed=chosen)
        rec.race = info
        return
    missing = [spec for spec, cu in cur if cu is None]
    S = [cu.uid for _, cu in cur if cu is not None]
    if not S or not race.covers(S):
        rec.verdict = ("The servers it uses now were not tested well enough to estimate how they perform when asked "
                       "at the same time.")
        rec.lines += [f"{_spec_label(m)} was not in this test." for m in missing]
        return
    base = race.stats(S)
    info["current"] = base.to_dict()
    rec.lines.append(_race_line("The servers it uses now, together", base))
    # ---- what each member contributes
    for m in S:
        rest = [x for x in S if x != m]
        dd = race.compare(S, rest) if rest else None
        ent = {"uid": m, "win": base.wins.get(m, 0.0), "eligible": by[m].eligible}
        if dd:
            ent.update(cost=dd.diff, lo=dd.lo, hi=dd.hi)
        info["members"].append(ent)
        w = fmt_pct(base.wins.get(m, 0.0), 0)
        if not by[m].eligible:
            rec.lines.append(f"{lab(m)} was not reliable in this test. {by[m].why_not}")
        elif dd is None:
            rec.lines.append(f"{lab(m)} answered first for {w} of domains.")
        elif dd.lo > 0 and dd.diff >= 0.5:
            rec.lines.append(f"Keep {lab(m)}. It answered first for {w} of domains, and without it lookups take "
                             f"{fmt_ms(dd.diff)} ms longer (95% range {fmt_ms(dd.lo)} to {fmt_ms(dd.hi)} ms).")
        else:
            how = "are only slightly slower" if dd.lo > 0 else "are not measurably slower"
            rec.lines.append(f"Keep {lab(m)} as a backup. It answered first for {w} of domains, and without it "
                             f"lookups {how} ({fmt_ms(dd.diff)} ms, 95% range {fmt_ms(dd.lo)} to {fmt_ms(dd.hi)} ms). "
                             "It keeps DNS working if another DNS provider fails.")
    # ---- swaps, greedy, one at a time
    notice = float(a.scoring.get("notice_ms", 3.0))
    current = list(S)
    pool = [c for c in cands if c.uid not in S]
    for _ in range(d["slots"]):
        cur_st = race.stats(current)
        options = []
        for m in current:
            others = [x for x in current if x != m]
            for cu in pool:
                if cu.uid in current or cu.operator in _ops(others, by):
                    continue
                cand = others + [cu.uid]
                dd = race.compare(current, cand)
                if dd is not None:
                    options.append((m, cu.uid, dd))
        if current == S:
            info["swaps"] = [{"out": m, "in": c, "diff": dd.diff, "lo": dd.lo, "hi": dd.hi,
                              "clearly_better": clearly_better(dd, cur_st.expected, notice), "clearly_worse": clearly_worse(dd)}
                             for m, c, dd in sorted(options, key=lambda x: x[2].diff)]
        forced = [m for m in current if not by[m].eligible]
        if forced:
            opts = [o for o in options if o[0] == forced[0]]
            if not opts:
                info["changes"].append(f"Replace {lab(forced[0])}. {by[forced[0]].why_not} No reliable replacement "
                                       "from another DNS provider was tested.")
                break
            m, c, dd = min(opts, key=lambda x: x[2].diff)
            info["changes"].append(f"Replace {lab(m)} with {lab(c)}. {by[m].why_not} With the change, lookups take "
                                   f"{_sgn(dd.diff)} ms (95% range {_sgn(dd.lo)} to {_sgn(dd.hi)} ms).")
        else:
            good = [o for o in options if clearly_better(o[2], cur_st.expected, notice)]
            if not good:
                break
            m, c, dd = min(good, key=lambda x: x[2].diff)
            info["changes"].append(f"Replace {lab(m)} with {lab(c)}. With the change, lookups take {_sgn(dd.diff)} ms "
                                   f"(95% range {_sgn(dd.lo)} to {_sgn(dd.hi)} ms).")
        current = [x for x in current if x != m] + [c]
    info["proposed"] = current
    _one_more(race, S, pool, by, info, rec, notice)
    rec.lines += [f"{x} was not in this test. There is no result for it." for x in missing]
    # The servers to use after this test: the proposed set when something changes, the current set otherwise.
    rec.picks = [by[u] for u in current]
    if info["changes"]:
        rec.action = "change"
        rec.verdict = "Change some of the servers it uses now."
        rec.lines += info["changes"]
        rec.lines.append(_race_line("The suggested servers together", race.stats(current)))
    else:
        rec.action = "keep"
        rec.verdict = ("Keep the servers it uses now. No single change made lookups faster by more than the margin of "
                       "error and by enough to notice.")
        if info["swaps"]:
            b = info["swaps"][0]
            rec.lines.append(f"Closest alternative: replace {lab(b['out'])} with {lab(b['in'])}. Lookups would take "
                             f"{_sgn(b['diff'])} ms (95% range {_sgn(b['lo'])} to {_sgn(b['hi'])} ms), which is within "
                             "the margin of error or too small to notice.")
    rec.lines.append("This device asks all its servers at the same time and uses the first answer. The servers "
                     "are judged together. " + DECIDE_NOTE)
    rec.race = info


def _one_more(race: Race, S: list[str], pool: list[UnitResult], by: dict[str, UnitResult], info: dict, rec: DeviceRec,
              notice: float) -> None:
    """What one server more would bring, and what one fewer would cost. The race can only get faster with
    one more, so the gain has to be large enough to notice before it is worth the extra traffic."""
    base = race.stats(S)
    adds = [(c.uid, dd) for c in pool if c.operator not in _ops(S, by) and (dd := race.compare(S, [*S, c.uid])) is not None]
    adds.sort(key=lambda x: x[1].diff)
    info["adds"] = [{"in": u, "diff": dd.diff, "lo": dd.lo, "hi": dd.hi, "clearly_better": clearly_better(dd, base.expected, notice)}
                    for u, dd in adds]
    if adds:
        u, dd = adds[0]
        gain = f"Lookups would take {_sgn(dd.diff)} ms (95% range {_sgn(dd.lo)} to {_sgn(dd.hi)} ms)"
        rec.lines.append(f"One server more: {by[u].label} would help most. {gain}"
                         + (", which is enough to notice." if clearly_better(dd, base.expected, notice)
                            else ". That is too small to notice."))
    cheap = [m for m in info["members"] if "cost" in m]
    if len(S) > 1 and cheap:
        m = min(cheap, key=lambda x: x["cost"])
        rec.lines.append(f"One server fewer: without {by[m['uid']].label}, lookups would take {_sgn(m['cost'])} ms "
                         f"(95% range {_sgn(m['lo'])} to {_sgn(m['hi'])} ms).")


def _sgn(v: float | None) -> str:
    if v is None:
        return "-"
    return ("+" if v > 0 else "") + fmt_ms(v) if v >= 0 else "-" + fmt_ms(-v)


def _race_line(title: str, st) -> str:
    return (f"{title}: {fmt_ms(st.expected)} ms per lookup expected. Lookups of common domains take "
            f"{fmt_ms(st.pop_p50)} ms typically and {fmt_ms(st.pop_p99)} ms at the slowest 1%. Uncached lookups take {fmt_ms(st.unc_p50)} ms "
            f"typically. {fmt_pct(st.answer_far, 0)} of answers pointed to a server more than 5 ms farther than the "
            "nearest one.")
