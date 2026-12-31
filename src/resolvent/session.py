"""One test from start to finish: check the network, plan, run, analyze, and write the reports.

Each run gets its own folder in Documents\\Resolvent\\runs:

run.json        what was tested and how (settings, plan, network, safety checks) and the run's outcome
raw.jsonl       one line per DNS query
probes.jsonl    answer-address probes, gateway pings, app lag, traffic, events
summary.json    the analysis: scores, ranges, ranking, device picks, local conditions
results.csv     one row per resolver address and protocol, for spreadsheets
summary.txt     the same results as plain text
"""

from __future__ import annotations

import asyncio
import dataclasses
import json
import time
from collections.abc import Awaitable, Callable, Coroutine
from datetime import datetime
from pathlib import Path
from typing import Any

from . import __version__, analyze, netcheck, networks, paths, plan, providers, report, transports, winnet
from .config import Config
from .networks import Network
from .runner import Runner, host_info

Emit = Callable[[dict[str, Any]], None]

examine = netcheck.examine       # a name of its own, so tests can replace it


def runs_dir() -> Path:
    return paths.reports_dir() / "runs"


async def bootstrap_hosts(cfg: Config, hosts: list[str], family: str) -> tuple[dict[str, list[str]], list[str]]:
    """Look up encrypted endpoint names through DoH by IP address, so no local filter or the network's
    DNS decides which server address is tested."""
    out: dict[str, list[str]] = {}
    notes: list[str] = []
    if not hosts:
        return out, notes
    boots: list[transports.Transport] = []
    for spec in cfg.settings.get("bootstrap_doh", []):
        rid, _, ip = spec.partition("@")
        try:
            r = cfg.resolver(rid)
        except KeyError:
            notes.append(f"bootstrap '{spec}': resolver not found")
            continue
        ep = next((e for e in r.endpoints if e.protocol == "doh"), None)
        if ep:
            boots.append(transports.DoH(ip, ep.effective_port(), host=ep.host, path=ep.path, timeout=4.0))
    types = {"ipv4": ["A"], "ipv6": ["AAAA"], "both": ["A", "AAAA"]}[family]
    for h in hosts:
        found: list[str] = []
        for t in types:
            for b in boots:
                res = await b.query(h, t)
                await asyncio.sleep(0.2)
                if res.ok and res.parsed and res.parsed.answers:
                    found += res.parsed.answers[:2]
                    break
        if found:
            out[h] = found
        else:
            notes.append(f"could not look up {h}")
    for b in boots:
        await b.close()
    return out, notes


@dataclasses.dataclass
class Prepared:
    plan: plan.Plan
    meta: dict[str, Any]
    notes: list[str]


async def prepare(cfg: Config, profile: str, choices: plan.Choices, net: Network | None = None,
                  snap: winnet.Snapshot | None = None, safety: dict[str, Any] | None = None,
                  seed: int | None = None, network_dns: list[str] | None = None) -> Prepared:
    prof = cfg.profiles[profile]
    snap = snap or winnet.snapshot()
    dns_servers = network_dns if network_dns is not None else list(snap.network_dns or snap.dns)
    notes: list[str] = []
    picked = set(choices.resolvers)
    need = sorted({e.host for r in cfg.resolvers if r.id in picked for e in r.endpoints
                   if e.protocol in choices.protocols and e.host and not e.ips})
    boot, bnotes = await bootstrap_hosts(cfg, need, choices.family)
    notes += bnotes
    checks = await examine(choices.protocols, choices.family)
    if not checks.internet:
        raise netcheck.NoInternet
    pl = plan.build(cfg, prof, choices, network_dns=dns_servers, bootstrap=boot, blocked=checks.blocked, seed=seed)
    if checks.any_redirect:
        # Unencrypted lookups to public resolvers would only measure whoever answers in their place. Keep the
        # network's own DNS, which is what it is, and drop the others with a reason.
        pl = plan.without(cfg, prof, pl, choices.budget, lambda u: (
            "Something on this network or on this PC (a DNS app, for example) answers all unencrypted DNS itself. "
            "This server cannot be measured over it."
            if u.protocol in ("udp", "tcp") and u.kind not in ("network", "router")
            and checks.redirected.get("ipv6" if u.family == 6 else "ipv4") else ""))
    now = time.time()
    peak = (net.peak_hours if net else cfg.settings.get("peak_hours", [19, 23]))
    hour = datetime.fromtimestamp(now).hour
    meta = {
        "format": 2, "method": plan.METHOD, "version": __version__, "created": now, "profile": profile,
        "profile_title": prof.title, "choices": dataclasses.asdict(choices),
        "time_of_day": "peak" if peak[0] <= hour < peak[1] else "off-peak", "peak_hours": list(peak),
        "network": net.to_dict() if net else None, "snapshot": snap.to_dict(), "safety": safety or {},
        "previous_on_network": previous_test(net.id, now) if net else None,
        "checks": {**checks.to_dict(), "redirected": checks.any_redirect,
                   "bootstrap": boot, "notes": notes},
        "host": host_info(), "analysis": cfg.analysis, "budget": dataclasses.asdict(cfg.budgets[choices.budget]),
        "plan": {"tag": pl.tag, "seed": pl.seed, "estimate": pl.estimate, "steered_sets": sorted(pl.steered_sets),
                 "units": [dict(dataclasses.asdict(u), label=u.label) for u in pl.units],
                 "skipped": [dataclasses.asdict(s) for s in pl.skipped],
                 "domain_sets": plan.default_sets(cfg, prof, choices)},
    }
    return Prepared(pl, meta, notes)


WARM_HOURS = 6.0   # a router's cache can still hold the names of a test that ended this recently


def previous_test(network_id: str, before: float | None = None) -> dict[str, Any] | None:
    """The last test on this network that ended before `before` (now), and how long before. The network's own
    DNS (usually the router) may still have that test's names in its cache, which makes it look faster
    than it is for the household. Compare marks such tests."""
    if not network_id:
        return None
    before = before or time.time()
    best: dict[str, Any] | None = None
    try:
        folders = [d for d in runs_dir().iterdir() if d.is_dir() and d.name.endswith("-" + network_id)]
    except OSError:
        return None
    for d in folders:
        try:
            meta = json.loads((d / "run.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if (meta.get("network") or {}).get("id") != network_id:
            continue
        finished = (meta.get("result") or {}).get("finished")
        if isinstance(finished, (int, float)) and finished < before and (best is None or finished > best["finished"]):
            best = {"run_id": d.name, "finished": finished}
    if best:
        best["gap_minutes"] = round((before - best["finished"]) / 60.0, 1)
        best["warm"] = best["gap_minutes"] < WARM_HOURS * 60
    return best


def new_run_dir(profile: str, net: Network | None) -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    nid = net.id if net else "unknown"
    d = runs_dir() / f"{stamp}-{profile}-{nid}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def write_json(p: Path, data: Any) -> None:
    paths.write_atomic(p, json.dumps(data, indent=1, default=str))


def same_network(before: dict[str, Any], snap: winnet.Snapshot) -> str:
    """"same", "gone" (no network, or its settings have not all arrived yet) or "other"."""
    if not snap.ok or not snap.gateway and before.get("gateway"):
        return "gone"
    old, a = before.get("adapter") or {}, snap.adapter
    if a and old.get("guid") != a.guid or before.get("gateway", "") != snap.gateway:
        return "other"
    if before.get("gateway_mac") and snap.gateway_mac and before["gateway_mac"] != snap.gateway_mac:
        return "other"
    if not snap.network_dns and before.get("network_dns"):
        return "gone"
    return "same" if set(before.get("network_dns") or []) == set(snap.network_dns) else "other"


class Session:
    """Runs one prepared test. `stop()` can be called from another task."""

    def __init__(self, cfg: Config, prepared: Prepared, emit: Emit | None = None, outdir: Path | None = None,
                 ping: Callable[[str], float | None] | None = None,
                 online: Callable[[], Awaitable[bool]] | None = None):
        self.cfg, self.prepared = cfg, prepared
        self.emit = emit or (lambda _e: None)
        net = prepared.meta.get("network")
        self.outdir = outdir or new_run_dir(prepared.meta["profile"], Network(**_net_kwargs(net)) if net else None)
        snap = prepared.meta["snapshot"]
        adapter = snap.get("adapter") or {}
        self.runner = Runner(cfg, cfg.profiles[prepared.meta["profile"]], prepared.plan,
                             prepared.meta["choices"]["budget"], self.outdir, gateway=snap.get("gateway", ""),
                             adapter_index=adapter.get("index"),
                             network_dns=snap.get("network_dns") or snap.get("dns", []), emit=self.emit,
                             ping=ping, online=online)
        self.runner.came_back = self._other_provider
        # Set by the router test: what runs beside the test, and what is added to the records before the results.
        self.beside: Callable[[], Coroutine[Any, Any, None]] | None = None
        self.collect: Callable[[Path], Awaitable[None]] | None = None

    async def _other_provider(self) -> str:
        """After an outage: "" when the internet comes from the same provider as before, or a reason to stop. A
        router with two lines can have moved to the other one, and then the rest would measure another network."""
        net = self.prepared.meta.get("network") or {}
        for v6, key in ((False, "public4"), (True, "public6")):
            before = (net.get(key) or {}).get("asn")
            now = (await networks.public_info(v6)).asn if before else ""
            if before and now:
                return "" if providers.same(before, now) else "the internet comes from another provider since the outage"
        return ""

    def link_changed(self, snap: winnet.Snapshot) -> str:
        """The network of this PC changed. Returns "same" (the test goes on), "gone" (it waits) or "other" (it
        has to stop, because the rest would measure another network)."""
        state = same_network(self.prepared.meta["snapshot"], snap)
        if state == "gone":
            self.runner.hold_for("link", "This PC lost its network connection.")
        elif state == "same":
            self.runner.release("link")
        return state

    def stop(self, reason: str = "you stopped it") -> None:
        self.runner.request_stop(reason)

    async def run(self) -> dict[str, Any]:
        meta = dict(self.prepared.meta)
        write_json(self.outdir / "run.json", meta)
        self.emit({"type": "started", "run_dir": str(self.outdir), "estimate": meta["plan"]["estimate"]})
        beside = asyncio.create_task(self.beside()) if self.beside else None
        result = await self.runner.run()
        if beside:
            beside.cancel()
            await asyncio.gather(beside, return_exceptions=True)
        if self.collect:
            await self.collect(self.outdir)
        meta["result"] = result
        if result["held_s"] > 600 and result["answered_by_hour"]:
            # A long wait can move most of the test out of the hours in which it started.
            a, b = meta["peak_hours"][:2]
            in_peak = sum(n for h, n in result["answered_by_hour"].items() if a <= h < b)
            meta["time_of_day"] = "peak" if in_peak * 2 >= sum(result["answered_by_hour"].values()) else "off-peak"
        write_json(self.outdir / "run.json", meta)
        a = analyze.analyze(self.outdir)
        summary = report.write_all(self.outdir, a, self.cfg)
        self.emit({"type": "finished", "run_dir": str(self.outdir), "stop_reason": result["stop_reason"],
                   "headline": summary.get("headline", [])})
        return summary


def _net_kwargs(d: dict[str, Any]) -> dict[str, Any]:
    from .networks import PublicInfo

    k = dict(d)
    k["public4"] = PublicInfo(**k.get("public4", {}))
    k["public6"] = PublicInfo(**k.get("public6", {}))
    return k
