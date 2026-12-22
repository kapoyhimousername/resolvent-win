"""What each setting may be set to, and the checks a change must pass before it is saved.

Every check returns a list of problems, each {"field": ..., "error": ...} (or per line for lists of names),
so the window can show them next to the field and keep Save off until the list is empty. The engine runs the
same checks again before it writes anything.

Speed limits: lower as far as you like (down to a floor that still lets a test finish), but higher only a
little: at most 20% above the approved limits (20 lookups per second in total on average, 2 per resolver), so a test can never load a resolver or the network much more than agreed.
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
    "total_qps": (0.5, 0.5, "Total lookups per second"),
    "per_unit_qps": (0.1, 0.1, "Lookups per second per server"),
    "per_zone_uncached_qps": (0.1, 0.1, "Uncached lookups per second per zone"),
    "connect_probe_qps": (0.5, 0.5, "Connection checks per second"),
}

CUSTOM_RANGES = {
    "sample_names": (0, 2000, "Common domains per round"),
    "repeats": (0, 200, "Cached lookups per server"),
    "uncached": (0, 100, "Uncached lookups per server"),
    "fresh_connections": (0, 20, "Lookups on new connections per server"),
    "rounds": (1, 24, "Rounds"),
    "round_interval_min": (10, 240, "Minutes between rounds"),
}

ANALYSIS_RANGES = {
    "popular_weight": (0.5, 1.0, "Weight of common domains"),
    "reliability_floor": (0.90, 0.999, "Minimum share of correct answers"),
    "failure_cost_ms": (100.0, 5000.0, "Cost of a failed lookup"),
    "min_samples": (10, 100, "Minimum lookups to rank"),
    "notice_ms": (0.0, 20.0, "Smallest noticeable difference"),
    "answer_weight": (1.0, 5.0, "Weight of answer distance"),
    "connection_share": (0.0, 1.0, "Share of lookups on new connections"),
}

# How much each number setting matters, shown beside it in Settings: whether to change it ("leave": best left
# as is, "adjust": worth adjusting, "care": change with care), how much it moves the results or the test
# ("low", "medium", "high"), what it controls, and what raising or lowering it does.
FIELD_GUIDE: dict[str, dict[str, str]] = {
    "total_qps": {
        "advice": "adjust", "impact": "medium",
        "what": "DNS lookups per second of the whole test, on average. This sets how long a test takes.",
        "higher": "The test is shorter. A home router or Wi-Fi that cannot keep up makes every server look slower.",
        "lower": "More room for other people on the network. The test takes longer.",
        "advise": "Lower it on a slow or busy connection. Otherwise keep it near the default."},
    "per_unit_qps": {
        "advice": "leave", "impact": "low",
        "what": "The most lookups per second sent to any one server, on average. A burst of 8 is followed by a rest of 4 seconds.",
        "higher": "Little change in test length because the total limit usually sets the pace. A DNS provider may limit the server, which pauses it.",
        "lower": "Fewer pauses from strict DNS providers. The test takes longer when only a few servers are selected.",
        "advise": "Keep the default unless a DNS provider keeps pausing."},
    "per_zone_uncached_qps": {
        "advice": "leave", "impact": "low",
        "what": "The most uncached lookups per second sent under any one zone in Settings > Websites.",
        "higher": "Uncached lookups finish a little sooner. That domain's name servers may take a high rate for abuse.",
        "lower": "Gentler on those name servers. The test can take slightly longer.",
        "advise": "Keep the default."},
    "connect_probe_qps": {
        "advice": "leave", "impact": "low",
        "what": "Connections per second to the website addresses that servers return. They measure how distant each answer is.",
        "higher": "The answer check after the lookups finishes sooner.",
        "lower": "Fewer connections at once. This suits a slow or metered connection.",
        "advise": "Keep the default."},
    "sample_names": {
        "advice": "adjust", "impact": "high",
        "what": "Domains from the selected lists that each server looks up per round. 0 uses every domain. Half of them are looked up 8 at a time, as when a page opens.",
        "higher": "Scores vary less and fewer servers tie. The test takes longer and uses more data.",
        "lower": "The test is shorter. Scores vary more and more servers tie.",
        "advise": "Standard uses every domain (0). Quick uses 70."},
    "repeats": {
        "advice": "leave", "impact": "low",
        "what": "Lookups of domains a server has just answered. They time answers from its cache. They are shown in the details and are not part of the score.",
        "higher": "A more precise cached-lookup time and a longer test.",
        "lower": "A shorter test and a less precise cached-lookup time.",
        "advise": "Standard uses 50."},
    "uncached": {
        "advice": "adjust", "impact": "medium",
        "what": "Lookups of made-up domains that no cache holds. The server has to ask other name servers. They make up the uncached share of the score (20% by default).",
        "higher": "A more precise uncached part of the score and a longer test.",
        "lower": "The test is shorter. The uncached part of the score varies more.",
        "advise": "Standard uses 27 and Thorough uses 36. A multiple of the number of zones gives every zone the same weight."},
    "fresh_connections": {
        "advice": "leave", "impact": "medium",
        "what": "Lookups sent on a newly opened connection. They time the connection setup of encrypted DNS, which is part of its score.",
        "higher": "The new-connection part of the score varies less. The test takes slightly longer.",
        "lower": "The test is slightly shorter. The new-connection part of the score varies more.",
        "advise": "Standard and Thorough use 12."},
    "rounds": {
        "advice": "adjust", "impact": "medium",
        "what": "How many times the test repeats. With more than 1 round, each round starts after the interval below.",
        "higher": "The test shows how servers change over the hours. It lasts much longer.",
        "lower": "1 round finishes in one sitting.",
        "advise": "Use 1, or 4 to 8 rounds to follow a whole evening or night."},
    "round_interval_min": {
        "advice": "adjust", "impact": "low",
        "what": "Time from the start of one round to the start of the next.",
        "higher": "The rounds cover a longer part of the day.",
        "lower": "The rounds are closer together. If the interval is shorter than one round, the next round starts when the previous one ends.",
        "advise": "Overnight uses 60 minutes."},
    "popular_weight": {
        "advice": "care", "impact": "high",
        "what": "Share of the score that comes from common domains. The rest comes from uncached domains. 0.8 means 80%.",
        "higher": "Favors servers with fast cached answers. Most browsing uses these.",
        "lower": "Favors servers that resolve new domains quickly.",
        "advise": "Keep 0.8 unless you mostly visit websites few other people use."},
    "reliability_floor": {
        "advice": "care", "impact": "high",
        "what": "Servers that answer a smaller share of lookups correctly are not ranked. 0.98 means 98%.",
        "higher": "Stricter. Occasional failures remove a server from the ranking.",
        "lower": "More servers are ranked, including some that fail more often.",
        "advise": "Keep 0.98."},
    "failure_cost_ms": {
        "advice": "care", "impact": "medium",
        "what": "Time added to the score for each failed lookup. A device then waits and tries again.",
        "higher": "Favors servers that rarely fail.",
        "lower": "Favors raw speed over reliability.",
        "advise": "Keep 1000 ms. Windows waits this long before it asks the next DNS server."},
    "notice_ms": {
        "advice": "adjust", "impact": "high",
        "what": "Servers closer than this to the fastest, or within 5% of its score, count as tied with it. No change of servers is suggested for a smaller gain.",
        "higher": "Fewer changes are suggested. More servers count as tied with the fastest.",
        "lower": "Smaller gains count. At 0, a long test can call 1 ms a real difference.",
        "advise": "Keep 3 ms. A page waits for a few lookups in a row at most. A smaller difference per lookup is not felt."},
    "answer_weight": {
        "advice": "care", "impact": "medium",
        "what": "How many times the extra ping to a farther website address counts in the score. A page fetch makes at least 3 round trips to that address: connect, encrypt and request. The lookup happens once.",
        "higher": "Favors servers whose answers point to the nearest copy of a website.",
        "lower": "Favors lookup speed. At 1, a farther address counts once like the lookup.",
        "advise": "Keep 3."},
    "connection_share": {
        "advice": "care", "impact": "medium",
        "what": "Share of encrypted lookups that wait for a new connection first. Devices and servers close idle connections after 10 to 60 seconds. The next lookup then waits for the connection setup. 0.2 means 20%.",
        "higher": "Encrypted DNS scores slower. This suits a device that is used now and then, such as a phone.",
        "lower": "Encrypted DNS scores faster. This suits a router that sends lookups for a whole household all the time.",
        "advise": "Keep 0.2. A study of home networks found that 60% to 80% of lookups can reuse a connection that stays open for 60 seconds."},
    "min_samples": {
        "advice": "leave", "impact": "low",
        "what": "Servers with fewer lookups that could be judged (answered correctly or failed, excluded time aside) are not ranked.",
        "higher": "Rankings rest on more data. Short tests rank fewer servers.",
        "lower": "Short tests rank more servers. Their scores are less certain.",
        "advise": "Keep 20."},
}


def _spec_text(spec: str) -> str:
    """A server spec as people read it: "cloudflare@1.1.1.1/doh" gives "1.1.1.1 (DoH)"."""
    names = {"udp": "UDP", "tcp": "TCP", "dot": "DoT", "doh": "DoH", "doh3": "DoH3", "doq": "DoQ"}
    _rid, _, rest = str(spec).partition("@")
    ip, _, proto = rest.rpartition("/")
    return f"{ip.split('#')[0]} ({names.get(proto, proto)})" if ip else str(spec)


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
            problems.append({"field": f, "error": f"Enter a number for {r['label'].lower()}."})
        elif v < r["min"]:
            problems.append({"field": f, "error": f"Enter {r['min']:g} or more for {r['label'].lower()} so that a test can finish."})
        elif v > r["max"] + 1e-9:
            problems.append({"field": f, "error": f"Enter {r['max']:g} or less for {r['label'].lower()}. That is 20% above the default of {r['approved']:g}."})
    t, u = _num(values.get("total_qps")), _num(values.get("per_unit_qps"))
    if t is not None and u is not None and u > t:
        problems.append({"field": "per_unit_qps", "error": "Enter a value no higher than the total lookups per second."})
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
            problems.append({"field": f, "error": f"Enter a whole number for {what.lower()}."})
        elif not lo <= v <= hi:
            problems.append({"field": f, "error": f"Enter a value from {lo} to {hi} for {what.lower()}."})
    sets = p.get("domain_sets", [])
    if not isinstance(sets, list):
        problems.append({"field": "domain_sets", "error": "Select domain lists, or none to use the lists in the built-in tests."})
    elif check_sets:
        unknown = [s for s in sets if s not in set_ids]
        if unknown:
            problems.append({"field": "domain_sets", "error": f"No domain list has the ID {', '.join(unknown)}."})
    for f in ("answer_quality", "http_probes", "http_light_only"):
        if f in p and not isinstance(p.get(f), bool):
            problems.append({"field": f, "error": "Set this to on or off."})
    pol = p.get("ip_policy") or {}
    if not isinstance(pol, dict) or any(k not in PROTOCOLS or v not in ("first", "all") for k, v in pol.items()):
        problems.append({"field": "ip_policy", "error": "Set each protocol to test its first address or all addresses."})
    return problems


def check_analysis(a: dict[str, Any]) -> list[dict[str, str]]:
    problems = []
    for f, (lo, hi, what) in ANALYSIS_RANGES.items():
        v = _num(a.get(f))
        if v is None:
            problems.append({"field": f, "error": f"Enter a number for {what.lower()}."})
        elif not lo <= v <= hi:
            problems.append({"field": f, "error": f"Enter a value from {lo:g} to {hi:g} for {what.lower()}."})
        elif f == "min_samples" and v != int(v):
            problems.append({"field": f, "error": f"Enter a whole number for {what.lower()}."})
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
        return "", "Write one real domain, as in www.example.com. A wildcard cannot be looked up."
    if re.fullmatch(r"[0-9.]+|[0-9a-f:]+", t) and (t.count(".") == 3 or ":" in t):
        return "", "Write a domain to look up. This is an IP address."
    try:
        t = t.encode("idna").decode("ascii") if any(ord(c) > 127 for c in t) else t
    except UnicodeError:
        return "", "This domain cannot be written in the form DNS uses."
    if not is_hostname(t):
        return "", "Write a valid domain: letters, numbers and hyphens in parts separated by dots."
    return t, ""


def check_names(lines: list[str], limit: int = 2000) -> dict[str, Any]:
    """Per line: the name as it will be saved, or why not, and a note on repeats. With the clean list."""
    out, seen, names = [], set(), []
    for i, line in enumerate(lines):
        name, error = norm_domain(line)
        note = ""
        if name and name in seen:
            note = "Already in this list, so it is kept once."
        elif name:
            seen.add(name)
            names.append(name)
        out.append({"line": i + 1, "text": line, "name": name, "error": error, "note": note})
    errors = sum(1 for x in out if x["error"])
    if len(names) > limit:
        errors += 1
        out.append({"line": 0, "text": "", "name": "", "error": f"A list holds up to {limit} domains.", "note": ""})
    return {"lines": out, "names": names, "errors": errors}


def check_set(s: dict[str, Any], taken: set[str]) -> list[dict[str, str]]:
    problems = []
    sid = str(s.get("id", "")).strip()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,39}", sid):
        problems.append({"field": "id", "error": "Enter an ID of lowercase letters, numbers and hyphens, up to 40 characters."})
    elif sid in taken:
        problems.append({"field": "id", "error": "Another list already has this ID."})
    if not str(s.get("description", "")).strip():
        problems.append({"field": "description", "error": "Enter a short description of the list."})
    return problems


def check_targets(t: dict[str, Any]) -> list[dict[str, str]]:
    problems = []
    https = t.get("http", [])
    zones = t.get("uncached_zone", [])
    if len(https) > 40:
        problems.append({"field": "http", "error": "Keep 40 websites or fewer."})
    for i, h in enumerate(https):
        u = urlsplit(str(h.get("url", "")))
        if u.scheme != "https" or not u.hostname or not is_hostname(u.hostname):
            problems.append({"field": f"http.{i}", "error": "Enter a website address that starts with https:// followed by a valid domain."})
    if not zones:
        problems.append({"field": "uncached_zone", "error": "Keep at least 1 zone, so uncached lookups can be timed."})
    if len(zones) > 20:
        problems.append({"field": "uncached_zone", "error": "Keep 20 zones or fewer."})
    seen = set()
    for i, z in enumerate(zones):
        name = str(z.get("zone", "")).strip().rstrip(".").lower()
        if not is_hostname(name):
            problems.append({"field": f"uncached_zone.{i}", "error": "Enter a domain, such as wikipedia.org."})
        elif name in seen:
            problems.append({"field": f"uncached_zone.{i}", "error": "This zone is already in the list."})
        seen.add(name)
        if z.get("expect") not in ("nxdomain", "nodata"):
            problems.append({"field": f"uncached_zone.{i}", "error": "Choose what a made-up name returns in this zone."})
    return problems


def check_device(d: dict[str, Any], unit_ids: set[str]) -> list[dict[str, str]]:
    problems = []
    if not str(d.get("name", "")).strip():
        problems.append({"field": "name", "error": "Enter a name for the device."})
    protos = d.get("protocols") or []
    if not protos or any(p not in PROTOCOLS for p in protos):
        problems.append({"field": "protocols", "error": "Select at least 1 protocol the device supports."})
    # The window sends numbers as floats (3.0): a whole number counts, whatever its type.
    slots, mins = _whole(d.get("slots")), _whole(d.get("min_operators"))
    if not isinstance(slots, int) or not 1 <= slots <= 8:
        problems.append({"field": "slots", "error": "Enter 1 to 8 DNS servers."})
    if not isinstance(mins, int) or not isinstance(slots, int) or not 1 <= mins <= slots:
        problems.append({"field": "min_operators", "error": "Enter a number from 1 to the number of DNS servers."})
    filt = d.get("filtering") or []
    if not filt or any(f not in FILTERING for f in filt):
        problems.append({"field": "filtering", "error": "Select at least 1 kind of filtering the device allows."})
    cur = d.get("current") or []
    unknown = [c for c in cur if c not in unit_ids]  # specs such as cloudflare@1.1.1.1/doh
    if unknown:
        problems.append({"field": "current", "error": (f"{'This server is' if len(unknown) == 1 else 'These servers are'} not in the "
                                                     f"resolver list: {', '.join(_spec_text(c) for c in unknown)}.")})
    if isinstance(slots, int) and len(cur) > slots:
        problems.append({"field": "current", "error": "Remove a current server. The device takes fewer DNS servers than that."})
    if d.get("selection", "failover") not in ("failover", "race"):
        problems.append({"field": "selection", "error": "Choose One at a time or All at once."})
    return problems
