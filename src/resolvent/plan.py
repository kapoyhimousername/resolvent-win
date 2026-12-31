"""Turn a profile and your choices into units (resolver address x protocol) and per-round task lists,
and estimate how long the run takes and how much data it uses."""

from __future__ import annotations

import ipaddress
import random
import secrets as pysecrets
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit

from . import identity
from .config import ENCRYPTED, Config, Profile

# How tests are measured. Raised when results of an older version cannot be added to newer ones: Decide counts
# only tests with the current number (1: up to 2.0.0. 2: the same uncached zones for every server, lookups in
# bursts, 20 lookups a second. 3: more domains in the built-in lists).
METHOD = 3
BURST_SIZE = 8         # lookups sent at the same moment to one server, as when a page opens
BURST_SHARE = 0.5      # share of the common names that are looked up in bursts, the rest one at a time
BURST_MAX = 16         # bursts per server and round at most

PROTO_LABEL = {"udp": "UDP", "tcp": "TCP", "dot": "DoT", "doh": "DoH", "doh3": "DoH3", "doq": "DoQ"}


def unit_label(name: str, protocol: str, ip: str, port: int | None = None) -> str:
    """How a server (one address with one protocol) is named everywhere: "Quad9 9.9.9.9 (DoT)", with the
    port when it is not the protocol's usual one: "Control D 76.76.2.0 (DoH3, port 8443)"."""
    proto = PROTO_LABEL.get(protocol, protocol)
    extra = f", port {port}" if port and port not in (53, 443, 853) else ""
    return f"{name} {ip} ({proto}{extra})"


@dataclass
class Choices:
    """What you picked on the main screen."""
    resolvers: list[str]                 # resolver ids
    protocols: list[str]
    family: str = "ipv4"                 # ipv4 | ipv6 | both
    budget: str = "household"            # household | mobile
    domain_sets: list[str] = field(default_factory=list)   # empty: the sets marked default


@dataclass
class Unit:
    uid: str
    resolver_id: str
    name: str
    operator: str
    kind: str
    filtering: str
    ecs: bool | None
    protocol: str
    ip: str
    port: int
    host: str
    path: str
    optional: bool
    family: int = 4

    @property
    def label(self) -> str:
        return unit_label(self.name, self.protocol, self.ip, self.port)

    @property
    def encrypted(self) -> bool:
        return self.protocol in ENCRYPTED


@dataclass
class Task:
    kind: str            # popular | repeat | uncached | fresh | http-dns
    qname: str
    set_id: str = ""
    zone: str = ""
    rdtype: str = "A"
    not_before: float = 0.0
    burst: int = 0       # lookups with the same number go out together (0: on its own)
    again: int = 0       # how often it was asked again because the network lost it


@dataclass
class Skipped:
    resolver_id: str
    name: str
    protocol: str
    reason: str


@dataclass
class Plan:
    tag: str
    seed: int
    units: list[Unit]
    skipped: list[Skipped]
    rounds: list[dict[str, list[Task]]]      # round -> uid -> tasks (repeats are added at run time)
    round_names: list[list[tuple[str, str, str]]]  # round -> [(qname, set_id, rdtype)]
    repeat_names: list[set[str]]
    http_hosts: dict[str, list[str]]          # host -> paths
    steered_sets: set[str]
    estimate: dict[str, Any] = field(default_factory=dict)


def unit_uid(rid: str, ip: str, port: int, protocol: str) -> str:
    return f"{rid}@{ip}/{protocol}" if port in (0, 53, 443, 853) else f"{rid}@{ip}#{port}/{protocol}"


def split_uid(uid: str) -> tuple[str, str, str]:
    """'cloudflare@1.1.1.1/doh' -> ('cloudflare', '1.1.1.1', 'doh'). Works for IPv6 and '#port'."""
    rid, _, rest = uid.partition("@")
    ip, _, proto = rest.rpartition("/")
    return rid, ip.split("#")[0], proto


def _usable_dns(ip: str) -> bool:
    try:
        a = ipaddress.ip_address(ip.split("%")[0])
    except ValueError:
        return False
    if a.is_loopback or a.is_unspecified:
        return False
    if a.version == 6 and (a.is_link_local or ip.lower().startswith("fec0:")):
        return False   # needs a zone id, or is the old site-local default Windows fills in
    return True


def _family_ok(ip: str, family: str) -> bool:
    v = ipaddress.ip_address(ip).version
    return family == "both" or (family == "ipv4" and v == 4) or (family == "ipv6" and v == 6)


def _pick_ips(ips: list[str], family: str, policy: str) -> list[str]:
    ips = [ip for ip in ips if _family_ok(ip, family)]
    if policy == "all":
        return ips
    out, seen = [], set()
    for ip in ips:  # the first address of each family
        v = ipaddress.ip_address(ip).version
        if v not in seen:
            seen.add(v)
            out.append(ip)
    return out


def default_sets(cfg: Config, prof: Profile, choices: Choices) -> list[str]:
    if choices.domain_sets:
        return [s for s in choices.domain_sets if s in cfg.domain_sets]
    if prof.domain_sets:
        return list(prof.domain_sets)
    return [sid for sid, s in cfg.domain_sets.items() if s.default]


def _sample_names(cfg: Config, sets: list[str], k: int, rng: random.Random) -> list[tuple[str, str]]:
    seen: set[str] = set()
    pool: list[tuple[str, str]] = []
    for sid in sets:
        for n in cfg.domain_sets[sid].names + cfg.domain_sets[sid].added:
            if n not in seen:
                seen.add(n)
                pool.append((n, sid))
    if k <= 0 or k >= len(pool):
        return pool
    # stratified: each set contributes in proportion to its size, at least one name
    by: dict[str, list[tuple[str, str]]] = {}
    for item in pool:
        by.setdefault(item[1], []).append(item)
    out: list[tuple[str, str]] = []
    for _sid, items in by.items():
        take = max(1, round(k * len(items) / len(pool)))
        out.extend(rng.sample(items, min(take, len(items))))
    rng.shuffle(out)
    return out[:k]


def _qtypes(cfg: Config, family: str) -> tuple[list[str], list[float]]:
    mix = dict(cfg.settings.get("query_mix", {"A": 1.0}))
    if family == "ipv6":
        mix["AAAA"] = mix.get("AAAA", 0) + mix.pop("A", 0)   # an IPv6-only PC asks for AAAA instead of A
    types = [t for t, w in mix.items() if w > 0]
    return types, [float(mix[t]) for t in types]


def build(cfg: Config, prof: Profile, choices: Choices, *, network_dns: list[str],
          bootstrap: dict[str, list[str]], blocked: dict[str, str] | None = None, seed: int | None = None) -> Plan:
    seed = seed if seed is not None else pysecrets.randbits(32)
    rng = random.Random(seed)
    tag = "rv" + pysecrets.token_hex(3)
    blocked = blocked or {}
    units: list[Unit] = []
    skipped: list[Skipped] = []
    picked = set(choices.resolvers)
    # A router can hand out a server that is also in the list (1.1.1.1, say). Asking it under both names
    # would only double the load on it, so the network's DNS uses its other servers, and a server that is
    # only in the list under another name is tested under that name.
    listed = {(ip, ep.protocol, ep.effective_port()): r.name for r in cfg.resolvers
              if r.id in picked and r.kind != "network" for ep in r.endpoints for ip in ep.ips}
    for r in cfg.resolvers:
        if r.id not in picked:
            continue
        for ep in r.endpoints:
            if ep.protocol not in choices.protocols:
                continue
            # the network's own server answers on port 53 even where public servers on that port are blocked
            own = r.kind in ("network", "router") and ep.protocol in ("udp", "tcp")
            if ep.protocol in blocked and not own:
                skipped.append(Skipped(r.id, r.name, ep.protocol, blocked[ep.protocol]))
                continue
            ips = list(ep.ips)
            if r.kind == "network":
                usable = [ip for ip in network_dns if _usable_dns(ip)]
                ips = [ip for ip in usable if (ip, ep.protocol, ep.effective_port()) not in listed]
                if not usable:
                    skipped.append(Skipped(r.id, r.name, ep.protocol, f"{identity.SYSTEM} lists no DNS server for this network."))
                    continue
                if not ips:
                    twins = ", ".join(f"{ip} ({listed[(ip, ep.protocol, ep.effective_port())]})" for ip in usable)
                    skipped.append(Skipped(r.id, r.name, ep.protocol,
                                           f"The network gives out only servers that are tested under their own names: {twins}."))
                    continue
            if not ips and ep.host:     # given by name: looked up through the bootstrap DoH servers
                ips = bootstrap.get(ep.host, [])
                if not ips:
                    skipped.append(Skipped(r.id, r.name, ep.protocol,
                                           f"Could not look up {ep.host} through the bootstrap DNS over HTTPS servers."))
                    continue
            chosen = _pick_ips(ips, choices.family, prof.ip_policy.get(ep.protocol, "first"))
            if not chosen:
                fam = {"ipv4": "IPv4", "ipv6": "IPv6"}.get(choices.family, "IPv4 or IPv6")
                skipped.append(Skipped(r.id, r.name, ep.protocol, f"It has no {fam} address in the resolver list."))
                continue
            for ip in chosen:
                v = ipaddress.ip_address(ip).version
                if (why := blocked.get(f"{ep.protocol}/ipv{v}")) and not own:
                    skipped.append(Skipped(r.id, r.name, ep.protocol, why))
                    continue
                uid = unit_uid(r.id, ip, ep.port, ep.protocol)
                if any(u.uid == uid for u in units):
                    continue
                units.append(Unit(uid, r.id, r.name, r.operator, r.kind, r.filtering, r.ecs, ep.protocol, ip,
                                  ep.effective_port(), ep.host, ep.path, ep.optional, v))

    http_hosts: dict[str, list[str]] = {}
    if prof.http_probes:
        for t in cfg.http_targets:
            if prof.http_light_only and not t.light:
                continue
            sp = urlsplit(t.url)
            http_hosts.setdefault(sp.hostname or "", []).append((sp.path or "/") + (f"?{sp.query}" if sp.query else ""))

    sets = default_sets(cfg, prof, choices)
    types, weights = _qtypes(cfg, choices.family)
    http_type = "AAAA" if choices.family == "ipv6" else "A"
    zones = cfg.zones
    rounds: list[dict[str, list[Task]]] = []
    round_names: list[list[tuple[str, str, str]]] = []
    repeat_names: list[set[str]] = []
    for rnd in range(prof.rounds):
        rr = random.Random(seed + rnd * 7919)
        names = [(n, s, rr.choices(types, weights)[0]) for n, s in _sample_names(cfg, sets, prof.sample_names, rr)]
        round_names.append(names)
        rep = {n for n, _, _ in rng.sample(names, min(prof.repeats, len(names)))}
        repeat_names.append(rep)
        per_unit: dict[str, list[Task]] = {}
        # which names go out together: the same groups for every server, so servers stay comparable
        order = rr.sample(names, len(names))
        bursts = min(BURST_MAX, int(len(names) * BURST_SHARE) // BURST_SIZE)
        together = [order[b * BURST_SIZE:(b + 1) * BURST_SIZE] for b in range(bursts)]
        for ui, u in enumerate(units):
            tasks = [Task("popular", n, set_id=s, rdtype=t) for n, s, t in order[bursts * BURST_SIZE:]]
            for k in range(prof.uncached):
                if not zones:
                    break
                # the same zones for every server: some zones answer slowly for everyone
                z = zones[(rnd * prof.uncached + k) % len(zones)]
                tasks.append(Task("uncached", f"{tag}-{pysecrets.token_hex(4)}.{z.zone}", zone=z.zone))
            if u.encrypted:
                for _ in range(prof.fresh_connections):
                    tasks.append(Task("fresh", rng.choice(names)[0] if names else "example.com"))
            if rnd == 0:
                for h in http_hosts:
                    tasks.append(Task("http-dns", h, rdtype=http_type))
            groups = [[t] for t in tasks] + [[Task("popular", n, set_id=s, rdtype=t, burst=b + 1) for n, s, t in g]
                                             for b, g in enumerate(together)]
            random.Random(seed ^ (ui * 104729 + rnd)).shuffle(groups)
            per_unit[u.uid] = [t for g in groups for t in g]
        rounds.append(per_unit)

    steered = {sid for sid in sets if cfg.domain_sets[sid].steered}
    plan = Plan(tag, seed, units, skipped, rounds, round_names, repeat_names, http_hosts, steered)
    plan.estimate = estimate(cfg, prof, plan, choices.budget)
    return plan


def without(cfg: Config, prof: Profile, pl: Plan, budget: str, why: Callable[[Unit], str]) -> Plan:
    """The plan without the units for which why() gives a reason. They are listed as skipped with it."""
    gone = {u.uid: reason for u in pl.units if (reason := why(u))}
    pl.skipped += [Skipped(u.resolver_id, u.name, u.protocol, gone[u.uid]) for u in pl.units if u.uid in gone]
    pl.units = [u for u in pl.units if u.uid not in gone]
    pl.rounds = [{uid: tasks for uid, tasks in rnd.items() if uid not in gone} for rnd in pl.rounds]
    pl.estimate = estimate(cfg, prof, pl, budget)
    return pl


def estimate(cfg: Config, prof: Profile, plan: Plan, budget: str) -> dict[str, Any]:
    b = cfg.budgets[budget]
    per_round_q = 0
    worst_unit_s = 0.0
    for per_unit in plan.rounds[:1]:
        for u in plan.units:
            n = len(per_unit.get(u.uid, [])) + len(plan.repeat_names[0])
            per_round_q += n
            fresh = sum(1 for t in per_unit.get(u.uid, []) if t.kind == "fresh")
            worst_unit_s = max(worst_unit_s, n / b.per_unit_qps, fresh * b.fresh_connection_min_interval_s)
    round_s = max(per_round_q / b.total_qps if b.total_qps else 0, worst_unit_s) * 1.08 + 5
    if prof.rounds > 1:
        total_s = (prof.rounds - 1) * max(prof.round_interval_min * 60, round_s) + round_s
    else:
        total_s = round_s
    # warm-up (one query per unit inside the cap) and network-owner labels after the run (5 lookups/s)
    total_s += len(plan.units) / max(b.total_qps, 0.1)
    if prof.answer_quality and cfg.settings.get("asn_labels", True):
        total_s += 35    # up to 150 owner lookups at 5 a second
    queries = per_round_q * prof.rounds
    first = plan.rounds[0] if plan.rounds else {}
    fresh_total = sum(1 for tasks in first.values() for task in tasks if task.kind == "fresh") * prof.rounds
    enc_units = sum(1 for u in plan.units if u.encrypted)
    http_pairs = len(plan.http_hosts) * 3
    data_mb = (queries * 330 + (fresh_total + enc_units) * 7000 + http_pairs * 2 * 12000 + 600 * 400) / 1e6
    return {"units": len(plan.units), "queries": queries, "queries_per_round": per_round_q,
            "round_s": round(round_s), "total_s": round(total_s), "data_mb": round(data_mb, 1),
            "total_qps_cap": b.total_qps, "per_unit_qps_cap": b.per_unit_qps, "budget": budget}
