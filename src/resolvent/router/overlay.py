"""The test catalog of the owner's network: the built-in one, with what the router's settings say laid over it.

The router's own servers are two entries. "Automatic DNS" is AdGuard Home on port 53, the server the router gives to
devices, and every result is compared with it. "SmartDNS on the router" is the server behind it on its own port.
SmartDNS's upstreams are selected, and a device called "SmartDNS" gets the verdict: keep, replace, add or
remove one.
"""

from __future__ import annotations

import copy
from typing import Any

from .facts import Facts, Upstream

DEVICE = "router-smartdns"


def _endpoint_for(resolvers: list[dict[str, Any]], up: Upstream) -> tuple[dict[str, Any], dict[str, Any]] | None:
    """(resolver, DoH endpoint) of the catalog with this TLS name and path."""
    for r in resolvers:
        for e in r.get("endpoint", []):
            if e.get("protocol") == "doh" and e.get("host", "").lower() == up.host and e.get("path", "/dns-query") == up.path:
                return r, e
    return None


def _free_id(taken: set[str], name: str) -> str:
    base = "upstream-" + ("".join(c if c.isalnum() else "-" for c in name.lower()).strip("-") or "server")
    rid, n = base, 2
    while rid in taken:
        rid, n = f"{base}-{n}", n + 1
    return rid


def apply(raw: dict[str, dict], facts: Facts, host: str) -> dict[str, dict]:
    """The raw catalog of this network. `raw` is the built-in one and stays as it is."""
    out = copy.deepcopy(raw)
    st = out["resolvent.toml"].setdefault("settings", {})
    # The router answers AAAA and HTTPS lookups itself, so only A lookups reach a server.
    st["query_mix"] = {"A": 1.0}
    st["default_family"] = "ipv4"
    st["default_protocols"] = ["udp", "doh"]
    resolvers = out["resolvers.toml"].setdefault("resolver", [])
    current: list[str] = []
    used: set[str] = set()
    for up in facts.upstreams:
        hit = _endpoint_for(resolvers, up)
        if hit is None:
            r: dict[str, Any] = {"id": _free_id({x["id"] for x in resolvers}, up.name), "name": up.name, "operator": up.host,
                                 "kind": "public", "filtering": "none", "endpoint": [
                                     {"protocol": "doh", "ips": [up.ip], "host": up.host, "path": up.path}],
                                 "notes": "Read from the router's SmartDNS settings"}
            resolvers.append(r)
        else:
            r, e = hit
            # The address SmartDNS uses comes first: short tests measure the first address of each server.
            e["ips"] = [up.ip] + [ip for ip in e.get("ips", []) if ip != up.ip]
        used.add(r["id"])
        current.append(f"{r['id']}@{up.ip}/doh")
    for r in resolvers:
        r["default"] = r["id"] in used or r.get("kind") == "network" or bool(r.get("default"))
    resolvers.append({"id": "router-smartdns", "name": "SmartDNS on the router", "operator": "My router", "kind": "router",
                      "filtering": "none", "default": True, "notes": "Answers from its cache, or asks all its servers at once",
                      "endpoint": [{"protocol": "udp", "ips": [host], "port": facts.smartdns_port}]})
    out["resolvent.toml"]["device"] = [device(current)]
    return out


def device(current: list[str]) -> dict[str, Any]:
    return {"id": DEVICE, "name": "SmartDNS on the router", "protocols": ["doh"], "slots": max(1, len(current)), "min_operators": 1,
            "current": current, "filtering": ["none"], "selection": "race"}


def keep_current(layered: dict[str, dict], facts_layer: dict[str, dict]) -> dict[str, dict]:
    """The owner's saved devices replace the list, but what SmartDNS uses now always comes from the router."""
    want = next(d for d in facts_layer["resolvent.toml"]["device"] if d["id"] == DEVICE)
    devices = layered["resolvent.toml"].get("device", [])
    for d in devices:
        if d.get("id") == DEVICE:
            d["current"], d["slots"], d["selection"] = want["current"], want["slots"], "race"
            return layered
    layered["resolvent.toml"]["device"] = [copy.deepcopy(want), *devices]
    return layered
