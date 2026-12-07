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
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from . import __version__, analyze, paths, plan, report, transports, winnet
from .config import Config
from .networks import Network
from .runner import Runner, host_info

Emit = Callable[[dict[str, Any]], None]

REDIRECT_PROBE_V4 = "192.0.2.1"        # TEST-NET-1: nothing real answers here
REDIRECT_PROBE_V6 = "2001:db8::53"     # documentation range: nothing real answers here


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


async def redirect_probe(ip: str, timeout: float = 1.5) -> tuple[bool, str]:
    """True when something answers DNS at an address where nothing real exists: the network redirects
    every port 53 query to its own DNS server, so plain DNS to public resolvers cannot be measured."""
    r = await transports.UDP(ip, 53, timeout=timeout, retry_s=None).query("example.com", "A")
    if r.ok:
        return True, (f"{ip} port 53 answered in {r.elapsed_ms:.0f} ms, and nothing real is there. This network "
                      "sends all plain DNS to its own server.")
    return False, f"{ip} port 53 gave '{r.error}', as it should."


async def preflight(protocols: list[str], family: str) -> tuple[dict[str, str], dict[str, str]]:
    """Quick checks against well-known anycast addresses. Only a fast refusal counts as 'blocked'."""
    pre: dict[str, str] = {}
    blocked: dict[str, str] = {}
    loop = asyncio.get_running_loop()
    target = "2606:4700:4700::1111" if family == "ipv6" else "1.1.1.1"
    checks = {"dot": (853, "tcp", "DoT (TCP port 853)"), "doh": (443, "tcp", "HTTPS (TCP port 443)"),
              "doq": (853, "udp", "DoQ (UDP port 853)"), "doh3": (443, "udp", "HTTP/3 (UDP port 443)")}
    for proto, (port, kind, what) in checks.items():
        if proto not in protocols:
            continue
        # 4 s: Windows retries a refused TCP connection for about 2 s before it reports the refusal.
        st = await loop.run_in_executor(None, transports.preflight_socket, target, port, kind, 4.0)
        pre[proto] = f"{kind.upper()} {port} to {target}: {st}"
        if st == "refused":
            blocked[proto] = f"{what} is refused on this network"
    return pre, blocked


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
    pre, blocked = await preflight(choices.protocols, choices.family)
    redirected, rdetail = False, ""
    if any(p in choices.protocols for p in ("udp", "tcp")):
        probe = REDIRECT_PROBE_V6 if choices.family == "ipv6" else REDIRECT_PROBE_V4
        redirected, rdetail = await redirect_probe(probe)
    pl = plan.build(cfg, prof, choices, network_dns=dns_servers, bootstrap=boot, blocked=blocked, seed=seed)
    if redirected:
        # Plain DNS to public resolvers would only measure the network's own server. Keep the network's
        # own DNS (that is what it is), and drop the public plain-DNS units with a reason.
        keep, dropped = [], []
        for u in pl.units:
            if u.protocol in ("udp", "tcp") and u.kind != "network":
                dropped.append(plan.Skipped(u.resolver_id, u.name, u.protocol,
                                            "this network answers all plain DNS itself, so this cannot be measured"))
            else:
                keep.append(u)
        pl.units = keep
        pl.skipped += dropped
        keep_ids = {u.uid for u in keep}
        pl.rounds = [{uid: t for uid, t in r.items() if uid in keep_ids} for r in pl.rounds]
        pl.estimate = plan.estimate(cfg, prof, pl, choices.budget)
    now = time.time()
    peak = (net.peak_hours if net else cfg.settings.get("peak_hours", [19, 23]))
    hour = datetime.fromtimestamp(now).hour
    meta = {
        "format": 2, "version": __version__, "created": now, "profile": profile,
        "profile_title": prof.title, "choices": dataclasses.asdict(choices),
        "time_of_day": "peak" if peak[0] <= hour < peak[1] else "off-peak", "peak_hours": list(peak),
        "network": net.to_dict() if net else None, "snapshot": snap.to_dict(), "safety": safety or {},
        "previous_on_network": previous_test(net.id, now) if net else None,
        "checks": {"preflight": pre, "blocked": blocked, "redirected": redirected, "redirect_detail": rdetail,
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
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=1, default=str), encoding="utf-8")
    tmp.replace(p)


class Session:
    """Runs one prepared test. `stop()` can be called from another task."""

    def __init__(self, cfg: Config, prepared: Prepared, emit: Emit | None = None, outdir: Path | None = None,
                 ping: Callable[[str], float | None] | None = None):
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
                             ping=ping)

    def stop(self, reason: str = "stopped by you") -> None:
        self.runner.request_stop(reason)

    async def run(self) -> dict[str, Any]:
        meta = dict(self.prepared.meta)
        write_json(self.outdir / "run.json", meta)
        self.emit({"type": "started", "run_dir": str(self.outdir), "estimate": meta["plan"]["estimate"]})
        result = await self.runner.run()
        meta["result"] = result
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
