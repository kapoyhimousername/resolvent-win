"""What each setting may be set to, and the checks a change must pass before it is saved.

Every check returns a list of problems, each {"field": ..., "error": ...} (or per line for lists of names),
so the window can show them next to the field and keep Save off until the list is empty. The engine runs the
same checks again before it writes anything.

Speed limits: lower as far as you like (down to a floor that still lets a test finish), but higher only a
little: at most 20% above the limits Vince approved for this household (10 lookups per second in total,
2 per resolver), so a test can never load a resolver or the network much more than agreed.
"""
from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlsplit

from .addresses import is_hostname
from .config import PROTOCOLS

UP_FACTOR = 1.2           # speed limits may go this far above the approved defaults, no further
FILTERING = ("none", "security", "family", "ads")

# field: (floor, step, what it is)
LIMIT_FIELDS = {
    "total_qps": (0.5, 0.5, "Lookups per second in total"),
    "per_unit_qps": (0.1, 0.1, "Lookups per second to one resolver address"),
    "per_zone_uncached_qps": (0.1, 0.1, "Lookups per second for names no cache holds, per test zone"),
    "connect_probe_qps": (0.5, 0.5, "Connections per second to the addresses resolvers answer with"),
}

CUSTOM_RANGES = {
    "sample_names": (0, 2000, "Names per round (0 means every name in the chosen lists)"),
    "repeats": (0, 200, "Repeat asks, to time cached answers"),
    "uncached": (0, 100, "Names no cache can hold"),
    "fresh_connections": (0, 20, "Lookups on a brand-new connection"),
    "rounds": (1, 24, "Rounds"),
    "round_interval_min": (10, 240, "Minutes between the starts of rounds"),
}

ANALYSIS_RANGES = {
    "popular_weight": (0.5, 1.0, "Share of the score from names people visit (the rest is names no cache holds)"),
    "reliability_floor": (0.90, 0.999, "Lowest share of correct answers to be ranked"),
    "failure_cost_ms": (100.0, 5000.0, "What one failed lookup costs a device, in milliseconds"),
    "min_samples": (10, 100, "Fewest timed lookups to be ranked"),
}


def _whole(v: Any) -> int | None:
    n = _num(v)
    return int(n) if n is not None and n == int(n) else None


def _num(v: Any) -> float | None:
    """A number, or None for anything else (the window sends NaN for a field that holds no valid number)."""
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v:
        return None
    return float(v)


def limit_ranges(approved: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """For one budget (household or mobile): the floor, the ceiling (20% above the approved value), the step,
    and the approved value of each speed limit."""
    out = {}
    for f, (floor, step, what) in LIMIT_FIELDS.items():
        base = float(approved[f])
        out[f] = {"min": floor, "max": round(base * UP_FACTOR, 2), "step": step, "approved": base, "label": what}
    return out


def check_limits(values: dict[str, Any], approved: dict[str, Any]) -> list[dict[str, str]]:
    problems = []
    ranges = limit_ranges(approved)
    for f, r in ranges.items():
        v = _num(values.get(f))
        if v is None:
            problems.append({"field": f, "error": f"{r['label']} needs a number."})
        elif v < r["min"]:
            problems.append({"field": f, "error": f"{r['label']} can go down to {r['min']:g}, no lower, so a test can still finish."})
        elif v > r["max"] + 1e-9:
            problems.append({"field": f, "error": f"{r['label']} can go up to {r['max']:g} (20% above the approved {r['approved']:g}), no higher."})
    t, u = _num(values.get("total_qps")), _num(values.get("per_unit_qps"))
    if t is not None and u is not None and u > t:
        problems.append({"field": "per_unit_qps", "error": "One resolver cannot get more lookups per second than the total."})
    return problems


def check_custom(p: dict[str, Any], set_ids: set[str], check_sets: bool = True) -> list[dict[str, str]]:
    """The Custom test length. An empty list of name lists means the lists marked as used by default.
    check_sets=False skips the list names (the configuration check reports an unknown list itself)."""
    problems = []
    for f, (lo, hi, what) in CUSTOM_RANGES.items():
        if f == "round_interval_min" and (_whole(p.get("rounds", 1)) or 1) <= 1:
            continue
        v = _num(p.get(f))
        if v is None or v != int(v):
            problems.append({"field": f, "error": f"{what} needs a whole number."})
        elif not lo <= v <= hi:
            problems.append({"field": f, "error": f"{what} must be {lo} to {hi}."})
    sets = p.get("domain_sets", [])
    if not isinstance(sets, list):
        problems.append({"field": "domain_sets", "error": "Pick the lists of names, or none for the usual ones."})
    elif check_sets:
        unknown = [s for s in sets if s not in set_ids]
        if unknown:
            problems.append({"field": "domain_sets", "error": f"No list is called {', '.join(unknown)}."})
    for f in ("answer_quality", "http_probes", "http_light_only"):
        if f in p and not isinstance(p.get(f), bool):
            problems.append({"field": f, "error": "Needs on or off."})
    pol = p.get("ip_policy") or {}
    if not isinstance(pol, dict) or any(k not in PROTOCOLS or v not in ("first", "all") for k, v in pol.items()):
        problems.append({"field": "ip_policy", "error": "Each protocol tests its first address or all of them."})
    return problems


def check_analysis(a: dict[str, Any]) -> list[dict[str, str]]:
    problems = []
    for f, (lo, hi, what) in ANALYSIS_RANGES.items():
        v = _num(a.get(f))
        if v is None:
            problems.append({"field": f, "error": f"{what} needs a number."})
        elif not lo <= v <= hi:
            problems.append({"field": f, "error": f"{what} must be {lo:g} to {hi:g}."})
        elif f == "min_samples" and v != int(v):
            problems.append({"field": f, "error": f"{what} needs a whole number."})
    return problems


def norm_domain(text: str) -> tuple[str, str]:
    """(name, error) for one line of a list of names. Accepts what people paste: a trailing dot, capitals,
    a site address with https:// and a path, and names in other scripts (written in punycode for DNS)."""
    t = text.strip()
    if not t or t.startswith("#"):
        return "", ""
    if "://" in t:
        t = urlsplit(t).hostname or ""
    t = t.split("/")[0].strip().rstrip(".").lower()
    if t.startswith("*."):
        return "", "Wildcards cannot be looked up. Write one real name, as in www.example.com."
    if re.fullmatch(r"[0-9.]+|[0-9a-f:]+", t) and (t.count(".") == 3 or ":" in t):
        return "", "This is an address, not a name to look up."
    try:
        t = t.encode("idna").decode("ascii") if any(ord(c) > 127 for c in t) else t
    except UnicodeError:
        return "", "This name cannot be written for DNS."
    if not is_hostname(t):
        return "", "Not a valid name. A name has letters, digits and hyphens in parts separated by dots."
    return t, ""


def check_names(lines: list[str], limit: int = 2000) -> dict[str, Any]:
    """Per line: the name as it will be saved, or why not, and a note on repeats. With the clean list."""
    out, seen, names = [], set(), []
    for i, line in enumerate(lines):
        name, error = norm_domain(line)
        note = ""
        if name and name in seen:
            note = "Already in this list. It is kept once."
        elif name:
            seen.add(name)
            names.append(name)
        out.append({"line": i + 1, "text": line, "name": name, "error": error, "note": note})
    errors = sum(1 for x in out if x["error"])
    if len(names) > limit:
        errors += 1
        out.append({"line": 0, "text": "", "name": "", "error": f"A list holds up to {limit} names.", "note": ""})
    return {"lines": out, "names": names, "errors": errors}


def check_set(s: dict[str, Any], taken: set[str]) -> list[dict[str, str]]:
    problems = []
    sid = str(s.get("id", "")).strip()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,39}", sid):
        problems.append({"field": "id", "error": "A short id: lowercase letters, digits and hyphens, up to 40."})
    elif sid in taken:
        problems.append({"field": "id", "error": "Another list already has this id."})
    if not str(s.get("description", "")).strip():
        problems.append({"field": "description", "error": "Say in a few words what the list is for."})
    return problems


def check_targets(t: dict[str, Any]) -> list[dict[str, str]]:
    problems = []
    https = t.get("http", [])
    zones = t.get("uncached_zone", [])
    if len(https) > 40:
        problems.append({"field": "http", "error": "Up to 40 websites."})
    for i, h in enumerate(https):
        u = urlsplit(str(h.get("url", "")))
        if u.scheme != "https" or not u.hostname or not is_hostname(u.hostname):
            problems.append({"field": f"http.{i}", "error": "A website address starts with https:// and a valid name."})
    if not zones:
        problems.append({"field": "uncached_zone", "error": "Keep at least one zone, or nothing can time names no cache holds."})
    if len(zones) > 20:
        problems.append({"field": "uncached_zone", "error": "Up to 20 zones."})
    seen = set()
    for i, z in enumerate(zones):
        name = str(z.get("zone", "")).strip().rstrip(".").lower()
        if not is_hostname(name):
            problems.append({"field": f"uncached_zone.{i}", "error": "A zone is a domain such as wikipedia.org."})
        elif name in seen:
            problems.append({"field": f"uncached_zone.{i}", "error": "This zone is already in the list."})
        seen.add(name)
        if z.get("expect") not in ("nxdomain", "nodata"):
            problems.append({"field": f"uncached_zone.{i}", "error": "Choose what a missing name returns there."})
    return problems


def check_device(d: dict[str, Any], unit_ids: set[str]) -> list[dict[str, str]]:
    problems = []
    if not str(d.get("name", "")).strip():
        problems.append({"field": "name", "error": "Give the device a name."})
    protos = d.get("protocols") or []
    if not protos or any(p not in PROTOCOLS for p in protos):
        problems.append({"field": "protocols", "error": "Tick at least one protocol the device can use."})
    # The window sends numbers as floats (3.0): a whole number counts, whatever its type.
    slots, mins = _whole(d.get("slots")), _whole(d.get("min_operators"))
    if not isinstance(slots, int) or not 1 <= slots <= 8:
        problems.append({"field": "slots", "error": "A device takes 1 to 8 servers."})
    if not isinstance(mins, int) or not isinstance(slots, int) or not 1 <= mins <= slots:
        problems.append({"field": "min_operators", "error": "Different companies: 1 up to the number of servers."})
    filt = d.get("filtering") or []
    if not filt or any(f not in FILTERING for f in filt):
        problems.append({"field": "filtering", "error": "Tick at least one kind of filtering the device may get."})
    cur = d.get("current") or []
    unknown = [c for c in cur if c not in unit_ids]  # specs such as cloudflare@1.1.1.1/doh
    if unknown:
        problems.append({"field": "current", "error": f"Not in the resolver list: {', '.join(unknown)}."})
    if isinstance(slots, int) and len(cur) > slots:
        problems.append({"field": "current", "error": "More current servers than the device takes."})
    if d.get("selection", "failover") not in ("failover", "race"):
        problems.append({"field": "selection", "error": "One at a time, or all at once."})
    return problems
