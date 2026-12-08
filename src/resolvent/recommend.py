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
from .stats import fmt_ms, fmt_pct

DECIDE_NOTE = ("This is one run at one time of day. Decide after four Standard runs: two at peak and two "
               "off-peak, on two different days, then compare them.")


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
    # The other choice for the same device: all servers from the one company that ranked best. Its servers
    # steer you to the same content servers, so streaming and downloads behave the same whichever answers,
    # but an outage at that company takes all of them down at once.
    same_company: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {"device_id": self.device_id, "name": self.name, "verdict": self.verdict, "selection": self.selection,
                "picks": [p.uid for p in self.picks], "lines": self.lines,
                "current": [[spec, u.uid if u else None] for spec, u in self.current], "race": self.race,
                "same_company": self.same_company}


def _match(spec: str, units: list[UnitResult]) -> UnitResult | None:
    rid, ip, proto = split_uid(spec)
    if ip.count(":") == 1:          # 1.2.0 wrote "ip:port"
        ip = ip.split(":")[0]
    for u in units:
        if u.resolver_id == rid and u.ip == ip and u.protocol == proto:
            return u
    return None


def _clearly_better(a: UnitResult, b: UnitResult) -> bool:
    """a is faster than b beyond both uncertainty ranges."""
    if a.score is None or b.score is None:
        return False
    a_hi = a.score_ci[1] if a.score_ci[1] is not None else a.score
    b_lo = b.score_ci[0] if b.score_ci[0] is not None else b.score
    return a_hi < b_lo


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
        role = "primary" if i == 1 else ("secondary" if i == 2 else f"slot {i}")
        tie = " (tied with the best)" if p.tied_best else ""
        out.append(f"{role}: {p.label}{(' host ' + p.host) if p.host else ''}, score {fmt_ms(p.score)} ms "
                   f"(everyday wait {fmt_ms(p.everyday)} ms, slow 10% of visited names {fmt_ms(p.p('popular', 90))} ms){tie}")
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
        if not cands:
            tested = {u.protocol for u in a.units}
            if not protos & tested:
                rec.verdict = (f"Not measured in this run. This device takes {_protocol_list(protos)}, and this run "
                               f"tested {_protocol_list(tested) or 'nothing'}.")
            else:
                rec.verdict = "No reliable candidate passed the checks in this run."
            out.append(rec)
            continue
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
            measured = [(spec, cu) for spec, cu in cur if cu is not None]
            for spec, cu in cur:
                if cu is None:
                    changes.append(f"{spec}: not measured in this run, so no judgement on it")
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
                    changes.append(f"replace {cu.label}: {cu.why_not}" + (f". Suggested: {alt.label}" if alt else
                                                                         ". No eligible replacement from another operator."))
                    continue
                better = [p for p in pool if _clearly_better(p, cu)]
                if better:
                    b = better[0]
                    proposed.append(b)
                    changes.append(f"replace {cu.label} ({fmt_ms(cu.score)} ms) with {b.label} ({fmt_ms(b.score)} ms): "
                                   "faster beyond the uncertainty of both, in this run")
                else:
                    keep.append(cu.label)
            if any(c.startswith("replace") for c in changes):
                rec.verdict = "Change part of the current set."
            else:
                rec.verdict = "Keep the current set: nothing measured here is clearly better."
            rec.lines = changes + [f"keep {k}" for k in keep]
            rec.lines.append(DECIDE_NOTE)
        else:
            rec.verdict = "Use: " + " + ".join(p.label for p in picks)
            rec.lines += _lines(picks)
            if len({p.operator for p in picks}) < d.get("min_operators", 1):
                rec.lines.append("Only one operator passed the checks, so there is no independent backup.")
            same = _same_company(cands, d["slots"])
            if d["slots"] >= 2 and same and [p.uid for p in same] != [p.uid for p in picks]:
                lines = _lines(same)
                if len(same) < 2:
                    lines.append(f"Only one {same[0].operator} server passed the checks in this run, so this choice "
                                 "has no second server.")
                rec.same_company = {"company": same[0].operator, "verdict": "Use: " + " + ".join(p.label for p in same),
                                    "picks": [p.uid for p in same], "lines": lines}
        out.append(rec)
    return out


def headline(a: Analysis) -> list[str]:
    lines = []
    if not a.ranked:
        return ["No resolver passed the reliability checks in this run. See 'Not ranked' below."]
    best = a.ranked[0]
    tied = [u for u in a.ranked if u.tied_best and u is not best]
    lines.append(f"Best single server: {best.label}, score {fmt_ms(best.score)} ms per everyday lookup"
                 + (f", tied with {len(tied)} other{'s' if len(tied) != 1 else ''} within the measurement range: "
                    + ", ".join(u.label for u in tied[:5])
                    + ("..." if len(tied) > 5 else "") if tied else "") + ".")
    bad = [u for u in a.units if not u.eligible and u.why_not and not u.why_not.startswith("not offered")]
    if bad:
        lines.append("Not recommended: " + " | ".join(f"{u.label} ({u.why_not})" for u in bad[:6])
                     + (", more below" if len(bad) > 6 else "") + ".")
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
            rec.verdict = "Not enough overlapping data to simulate a race in this run."
            return
        st = race.stats(chosen)
        rec.picks = [by[u] for u in chosen]
        rec.verdict = "Use: " + " + ".join(lab(u) for u in chosen)
        rec.lines.append(_race_line("Race of this set", st))
        info.update(current=st.to_dict(), proposed=chosen)
        rec.race = info
        return
    missing = [spec for spec, cu in cur if cu is None]
    S = [cu.uid for _, cu in cur if cu is not None]
    if not S or not race.covers(S):
        rec.verdict = "The current set was not measured well enough in this run to simulate its race."
        rec.lines += [f"{m}: not measured in this run" for m in missing]
        return
    base = race.stats(S)
    info["current"] = base.to_dict()
    rec.lines.append(_race_line("Race of the current set", base))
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
            rec.lines.append(f"{lab(m)}: not reliable in this run ({by[m].why_not})")
        elif dd is None:
            rec.lines.append(f"{lab(m)}: answers first on {w} of names")
        elif dd.lo > 0 and dd.diff >= 0.5:
            rec.lines.append(f"keep {lab(m)}: answers first on {w} of names. Without it the race is "
                             f"{fmt_ms(dd.diff)} ms slower per lookup (95% {fmt_ms(dd.lo)} to {fmt_ms(dd.hi)})")
        else:
            how = "only slightly slower" if dd.lo > 0 else "not measurably slower"
            rec.lines.append(f"keep {lab(m)} for failover: answers first on {w} of names, and the race without it "
                             f"is {how} ({fmt_ms(dd.diff)} ms, 95% {fmt_ms(dd.lo)} to {fmt_ms(dd.hi)}). "
                             "Its value is an independent operator if another upstream fails")
    # ---- swaps, greedy, one at a time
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
                              "clearly_better": clearly_better(dd, cur_st.expected), "clearly_worse": clearly_worse(dd)}
                             for m, c, dd in sorted(options, key=lambda x: x[2].diff)]
        forced = [m for m in current if not by[m].eligible]
        if forced:
            opts = [o for o in options if o[0] == forced[0]]
            if not opts:
                info["changes"].append(f"replace {lab(forced[0])}: {by[forced[0]].why_not}. No eligible replacement "
                                       "from another operator was measured.")
                break
            m, c, dd = min(opts, key=lambda x: x[2].diff)
            info["changes"].append(f"replace {lab(m)} ({by[m].why_not}) with {lab(c)}: race {_sgn(dd.diff)} ms per lookup "
                                   f"(95% {_sgn(dd.lo)} to {_sgn(dd.hi)})")
        else:
            good = [o for o in options if clearly_better(o[2], cur_st.expected)]
            if not good:
                break
            m, c, dd = min(good, key=lambda x: x[2].diff)
            info["changes"].append(f"replace {lab(m)} with {lab(c)}: race {_sgn(dd.diff)} ms per lookup "
                                   f"(95% {_sgn(dd.lo)} to {_sgn(dd.hi)})")
        current = [x for x in current if x != m] + [c]
    info["proposed"] = current
    rec.lines += [f"{x}: not measured in this run, so no judgement on it" for x in missing]
    if info["changes"]:
        rec.verdict = "Change part of the current set (in this run)."
        rec.lines += info["changes"]
        rec.lines.append(_race_line("Race of the proposed set", race.stats(current)))
    else:
        rec.verdict = "Keep the current set: no swap makes the race clearly faster in this run."
        if info["swaps"]:
            b = info["swaps"][0]
            rec.lines.append(f"closest alternative: replace {lab(b['out'])} with {lab(b['in'])}, race {_sgn(b['diff'])} ms "
                             f"per lookup (95% {_sgn(b['lo'])} to {_sgn(b['hi'])}), inside the uncertainty or too small to matter")
    rec.lines.append("This device asks all its upstream servers at once and uses the first answer. So a set is "
                     "judged by its race, not by each member's own score. " + DECIDE_NOTE)
    rec.race = info


def _sgn(v: float | None) -> str:
    if v is None:
        return "-"
    return ("+" if v > 0 else "") + fmt_ms(v) if v >= 0 else "-" + fmt_ms(-v)


def _race_line(title: str, st) -> str:
    return (f"{title}: popular p50 {fmt_ms(st.pop_p50)} / p90 {fmt_ms(st.pop_p90)} / p99 {fmt_ms(st.pop_p99)} ms, "
            f"uncached p50 {fmt_ms(st.unc_p50)} / p90 {fmt_ms(st.unc_p90)} ms, answers +{fmt_ms(st.answer_mean)} ms "
            f"on average ({fmt_pct(st.answer_far, 0)} of names more than 5 ms from the best), "
            f"expected {fmt_ms(st.expected)} ms per lookup")
