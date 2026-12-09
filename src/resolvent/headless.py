"""A test without the window: `Resolvent.exe --test`.

It runs the same checks as the window (network lock, certificate interception), then the test, and
writes the reports to the usual folder. Progress goes to --log (and to the console when there is one),
and a short JSON result goes to --out. Exit codes: 0 finished, 1 failed, 3 refused by a check.
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
from pathlib import Path
from typing import Any, TextIO

from . import config, networks, plan, safety, session, winnet


def _writer(log: TextIO | None) -> Any:
    def out(text: str) -> None:
        line = f"[{time.strftime('%H:%M:%S')}] {text}"
        if log:
            log.write(line + "\n")
            log.flush()
        if sys.stdout is not None:
            try:
                print(line, flush=True)
            except OSError:
                pass
    return out


def _describe(ev: dict[str, Any]) -> str | None:
    t = ev.get("type")
    if t == "progress":
        ping = f"gateway ping {ev['ping_ms']:.0f} ms" if ev.get("ping_ms") is not None else "no gateway ping"
        if ev.get("phase") == "probes":
            return f"DNS queries done. Checking how near the answers are: {ev['probes_left']} left, {ping}"
        if ev.get("phase") == "owners":
            return f"Looking up network owners: {ev['owners_done']} of {ev['owners_total']}"
        eta = ev.get("eta_s")
        left = f", about {max(1, round(eta / 60))} min of queries left" if eta else ""
        return (f"{ev['queries']} of about {ev['planned']} queries, {ev['errors']} failed, {ev['rate']:.1f}/s, "
                f"{ping}{left}")
    if t == "event":
        return f"{ev['what']}" + (f": {ev['detail']}" if ev.get("detail") else "")
    if t == "unit-down":
        return f"Not tested: {ev['label']} ({ev['why']})"
    if t in ("started", "finished", "failed"):
        return f"{t}: {ev.get('run_dir') or ev.get('detail', '')}"
    return None


async def run_test(profile: str, resolvers: str, protocols: str, family: str, budget: str | None,
                   log_path: str | None) -> dict[str, Any]:
    log = open(log_path, "w", encoding="utf-8") if log_path else None
    say = _writer(log)
    try:
        cfg = config.load()
        if profile not in cfg.profiles:
            return {"ok": False, "code": 1, "detail": f"unknown profile {profile!r}: {', '.join(cfg.profiles)}"}
        if resolvers == "default":
            ids = [r.id for r in cfg.resolvers if r.default]
        elif resolvers == "all":
            ids = [r.id for r in cfg.resolvers]
        else:
            ids = [x.strip() for x in resolvers.split(",") if x.strip()]
            unknown = [x for x in ids if x not in {r.id for r in cfg.resolvers}]
            if unknown:
                return {"ok": False, "code": 1, "detail": f"unknown resolvers: {', '.join(unknown)}"}
        protos = [p.strip() for p in protocols.split(",") if p.strip()]
        say("Reading the network settings")
        snap = winnet.snapshot()
        if not snap.ok:
            return {"ok": False, "code": 3, "detail": snap.note or "no network"}
        net = await networks.identify(snap, cfg.settings.get("peak_hours"))
        say(f"Network: {net.name} (gateway {net.gateway or 'none'}, IPv4 {'yes' if net.ipv4 else 'no'}, "
            f"IPv6 {'yes' if net.ipv6 else 'no'})")
        ad = snap.adapter
        if ad and ad.dns_manual:
            say(f"DNS: Windows uses {', '.join(snap.dns) or 'none'} (typed in by you)"
                + (f". This network hands out {', '.join(ad.dns_dhcp)}, and that is what is tested as "
                   "\"This network's DNS\"." if ad.dns_dhcp else
                   ". The servers this network hands out could not be read, so the ones Windows uses are tested."))
        else:
            say(f"DNS: {', '.join(snap.network_dns) or 'none'} (from this network)")
        if net.locked:
            return {"ok": False, "code": 3, "detail": net.lock_reason, "network": net.to_dict()}
        say("Checking for software that changes DNS, and for certificate interception")
        rep = safety.check(snap)
        icpt = await safety.intercept_check()
        found = rep.to_dict()["by_category"]
        for cat, products in found.items():
            if products:
                say(f"Found ({cat}): {', '.join(products)}")
        if icpt.verdict == "intercepted":
            return {"ok": False, "code": 3, "network": net.to_dict(),
                    "detail": f"HTTPS connections are being decrypted on this PC or network (certificate from "
                              f"{icpt.issuer or 'an unknown authority'}). Turn off web protection in your antivirus, or leave the VPN or work network that does this, and try again."}
        fam = family
        if fam == "auto":
            fam = "both" if (net.ipv4 and net.ipv6) else ("ipv6" if net.ipv6 and not net.ipv4 else "ipv4")
        bud = budget or ("mobile" if net.kind == "mobile" else "household")
        choices = plan.Choices(ids, protos, fam, bud)
        say(f"Planning: {profile}, {len(ids)} resolvers, {', '.join(protos)}, {fam}, {bud} pace")
        prepared = await session.prepare(cfg, profile, choices, net, snap,
                                         safety={"report": rep.to_dict(), "intercept": icpt.to_dict()})
        for s in prepared.plan.skipped:
            say(f"Not tested: {s.name} over {plan.PROTO_LABEL.get(s.protocol, s.protocol)}. {s.reason}")
        if not prepared.plan.units:
            return {"ok": False, "code": 1, "detail": "nothing to test after the checks"}
        e = prepared.plan.estimate
        say(f"About {e['total_s'] // 60} min, {e['queries']} queries, {e['data_mb']} MB of data")

        shown: dict[str, Any] = {"t": 0.0, "phase": ""}

        def emit(ev: dict[str, Any]) -> None:
            if ev.get("type") == "progress":
                # One progress line every 10 seconds, and one whenever the phase changes.
                if ev.get("phase") == shown["phase"] and time.monotonic() - shown["t"] < 10:
                    return
                shown["t"], shown["phase"] = time.monotonic(), ev.get("phase", "")
            text = _describe(ev)
            if text:
                say(text)

        sess = session.Session(cfg, prepared, emit=emit)
        summary = await sess.run()
        for line in summary.get("headline", []):
            say(line)
        return {"ok": True, "code": 0, "run_dir": str(sess.outdir), "headline": summary.get("headline", []),
                "network": net.to_dict(), "units": len(summary.get("units", [])),
                "ranked": sum(1 for u in summary.get("units", []) if u.get("rank")),
                "stop_reason": summary.get("stop_reason", "")}
    finally:
        if log:
            log.close()


def main(profile: str, resolvers: str, protocols: str, family: str, budget: str | None, out: str | None,
         log_path: str | None) -> int:
    try:
        result = asyncio.run(run_test(profile, resolvers, protocols, family, budget, log_path))
    except Exception as e:  # noqa: BLE001
        result = {"ok": False, "code": 1, "detail": f"{type(e).__name__}: {e}"}
    text = json.dumps(result, indent=1, default=str)
    if out:
        Path(out).write_text(text, encoding="utf-8")
    elif sys.stdout is not None:
        print(text)
    return int(result.get("code", 1))
