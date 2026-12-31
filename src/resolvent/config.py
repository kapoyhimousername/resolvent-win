"""Configuration.

The app ships four default files in resolvent/defaults. Your own changes live in %APPDATA%\\Resolvent
as files with the same names, and they are laid over the defaults when the app loads:

resolvent.toml  tables are merged key by key over the defaults (a list replaces the default list)
resolvers.toml  [[resolver]] entries are added, or replace the default with the same id.
                 hidden = ["id", ...] removes default resolvers from the list
domains.toml    [[set]] entries are added, or replace the default set with the same id
targets.toml    replaces the default file when present

Because your file holds only your changes, a new version of Resolvent can update the default catalog
without overwriting anything you set.
"""

from __future__ import annotations

import copy
import dataclasses
import ipaddress
import os
import re
import tempfile
import tomllib
from collections.abc import Callable
from contextvars import ContextVar
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import tomli_w

from . import identity, paths

FILES = ("resolvent.toml", "resolvers.toml", "domains.toml", "targets.toml")
PROTOCOLS = ("udp", "tcp", "dot", "doh", "doh3", "doq")
ENCRYPTED = ("dot", "doh", "doh3", "doq")
DEFAULT_PORTS = {"udp": 53, "tcp": 53, "dot": 853, "doh": 443, "doh3": 443, "doq": 853}
KINDS = ("public", "isp", "network", "router")       # router: only made by router/overlay.py
FILTERING = ("none", "security", "family", "ads")
FAMILIES = ("ipv4", "ipv6", "both")
QTYPES = ("A", "AAAA", "HTTPS")


class ConfigError(Exception):
    pass


@dataclass
class Endpoint:
    protocol: str
    ips: list[str]
    host: str = ""
    path: str = "/dns-query"
    port: int = 0
    optional: bool = False

    def effective_port(self) -> int:
        return self.port or DEFAULT_PORTS[self.protocol]


@dataclass
class Resolver:
    id: str
    name: str
    operator: str
    endpoints: list[Endpoint]
    kind: str = "public"
    filtering: str = "none"
    ecs: bool | None = None
    default: bool = False
    notes: str = ""
    country: str = ""          # where the operator is based (two letters), shown in the list


@dataclass
class Budget:
    name: str
    total_qps: float
    per_unit_qps: float
    per_unit_inflight: int
    per_zone_uncached_qps: float
    fresh_connection_min_interval_s: float
    connect_probe_qps: float
    http_min_interval_s: float
    query_timeout_s: float
    udp_retry_s: float
    backoff_error_ratio: float
    backoff_window_s: float
    backoff_min_samples: int
    backoff_pause_s: float
    backoff_min_bad: int


BUDGET_FIELDS = [f for f in Budget.__dataclass_fields__ if f != "name"]
BUDGET_INTS = ("per_unit_inflight", "backoff_min_samples", "backoff_min_bad")


@dataclass
class Profile:
    name: str
    title: str
    description: str
    domain_sets: list[str]
    sample_names: int
    repeats: int
    uncached: int
    fresh_connections: int
    rounds: int
    round_interval_min: float
    answer_quality: bool
    http_probes: bool
    http_light_only: bool
    ip_policy: dict[str, str]


@dataclass
class Device:
    id: str
    name: str
    protocols: list[str]
    slots: int
    min_operators: int
    current: list[str] = field(default_factory=list)
    filtering: list[str] = field(default_factory=lambda: ["none", "security"])
    selection: str = "failover"       # "race": asks all upstreams at once (SmartDNS). "failover": one at a time


@dataclass
class DomainSet:
    id: str
    description: str
    steered: bool
    names: list[str]
    added: list[str] = field(default_factory=list)
    default: bool = True


@dataclass
class HttpTarget:
    url: str
    light: bool = False


@dataclass
class Zone:
    zone: str
    operator: str
    expect: str


@dataclass
class Config:
    settings: dict[str, Any]
    analysis: dict[str, Any]
    budgets: dict[str, Budget]
    profiles: dict[str, Profile]
    devices: list[Device]
    resolvers: list[Resolver]
    domain_sets: dict[str, DomainSet]
    http_targets: list[HttpTarget]
    zones: list[Zone]
    raw: dict[str, dict] = field(default_factory=dict)
    # Resolvers you hid: not listed or tested, but still checked and still usable to look up the addresses
    # of encrypted resolvers (bootstrap_doh), so hiding Google does not break that lookup.
    hidden: list[Resolver] = field(default_factory=list)

    def resolver(self, rid: str) -> Resolver:
        for r in self.resolvers + self.hidden:
            if r.id == rid:
                return r
        raise KeyError(rid)


# ---------------------------------------------------------------- helpers

def _req(d: dict, key: str, typ: type, where: str) -> Any:
    if key not in d:
        raise ConfigError(f"{where}: missing '{key}'")
    v = d[key]
    if typ is float and isinstance(v, int) and not isinstance(v, bool):
        v = float(v)
    if not isinstance(v, typ) or (typ is int and isinstance(v, bool)):
        raise ConfigError(f"{where}: '{key}' must be {typ.__name__}, got {type(v).__name__}")
    return v


def _opt(d: dict, key: str, typ: type, default: Any, where: str) -> Any:
    if key not in d:
        return default
    return _req(d, key, typ, where)


def check_ip(ip: str, where: str) -> None:
    try:
        ipaddress.ip_address(ip)
    except ValueError:
        raise ConfigError(f"{where}: '{ip}' is not an IP address") from None


def norm_name(n: str) -> str:
    return n.strip().rstrip(".").lower()


_LABEL = re.compile(r"^(?!-)[a-z0-9_-]{1,63}(?<!-)$")


def check_host(name: str, where: str) -> None:
    """A DNS name: dot-separated labels of letters, digits, '-' and '_' (no spaces, no URL)."""
    n = norm_name(name)
    if not n or len(n) > 253 or not all(_LABEL.match(label) for label in n.split(".")):
        raise ConfigError(f"{where}: '{name}' is not a valid domain name")


# ---------------------------------------------------------------- parse

def parse(raw: dict[str, dict]) -> Config:
    main = raw["resolvent.toml"]
    st = dict(main.get("settings", {}))
    st.setdefault("bootstrap_doh", ["cloudflare@1.1.1.1", "google@8.8.8.8"])
    st.setdefault("asn_labels", True)
    st.setdefault("default_profile", "standard")
    st.setdefault("default_protocols", ["udp", "doh"])
    st.setdefault("default_family", "ipv4")
    st.setdefault("peak_hours", [19, 23])
    qmix = st.setdefault("query_mix", {"A": 0.6, "AAAA": 0.3, "HTTPS": 0.1})
    if not isinstance(qmix, dict) or not qmix or any(k not in QTYPES for k in qmix):
        raise ConfigError("resolvent.toml [settings]: query_mix keys must be A, AAAA, HTTPS")
    if any(not isinstance(v, (int, float)) or v < 0 for v in qmix.values()) or sum(qmix.values()) <= 0:
        raise ConfigError("resolvent.toml [settings]: query_mix weights must be numbers 0 or above, not all 0")
    if st["default_family"] not in FAMILIES:
        raise ConfigError(f"resolvent.toml [settings]: default_family must be one of {', '.join(FAMILIES)}")
    for p in st["default_protocols"]:
        if p not in PROTOCOLS:
            raise ConfigError(f"resolvent.toml [settings]: unknown protocol '{p}' in default_protocols")
    ph = st["peak_hours"]
    if (not isinstance(ph, list) or len(ph) != 2 or not all(isinstance(h, int) and 0 <= h <= 24 for h in ph)
            or ph[0] >= ph[1]):
        raise ConfigError("resolvent.toml [settings]: peak_hours must be [start, end] hours, for example [19, 23]")

    an = dict(main.get("analysis", {}))
    for k in ("popular_weight", "uncached_weight", "reliability_floor"):
        an[k] = _req(an, k, float, "resolvent.toml [analysis]")
    an["min_samples"] = _req(an, "min_samples", int, "resolvent.toml [analysis]")
    an["failure_cost_ms"] = float(_opt(an, "failure_cost_ms", float, 1000.0, "resolvent.toml [analysis]"))
    an["spike_factor"] = float(_opt(an, "spike_factor", float, 3.0, "resolvent.toml [analysis]"))
    an["spike_min_ms"] = float(_opt(an, "spike_min_ms", float, 30.0, "resolvent.toml [analysis]"))
    an["lag_limit_ms"] = float(_opt(an, "lag_limit_ms", float, 50.0, "resolvent.toml [analysis]"))
    an["notice_ms"] = float(_opt(an, "notice_ms", float, 3.0, "resolvent.toml [analysis]"))
    an["answer_weight"] = float(_opt(an, "answer_weight", float, 3.0, "resolvent.toml [analysis]"))
    an["connection_share"] = float(_opt(an, "connection_share", float, 0.2, "resolvent.toml [analysis]"))
    if not 0.0 <= an["connection_share"] <= 1.0:
        raise ConfigError("resolvent.toml [analysis]: connection_share must be from 0 to 1")
    if an["notice_ms"] < 0 or an["answer_weight"] < 0:
        raise ConfigError("resolvent.toml [analysis]: notice_ms and answer_weight cannot be negative")
    if an["failure_cost_ms"] < 0:
        raise ConfigError("resolvent.toml [analysis]: failure_cost_ms cannot be negative")
    if abs(an["popular_weight"] + an["uncached_weight"] - 1.0) > 1e-6:
        raise ConfigError("resolvent.toml [analysis]: popular_weight + uncached_weight must equal 1")

    budgets = {}
    for name, b in main.get("budget", {}).items():
        where = f"resolvent.toml [budget.{name}]"
        vals: dict[str, Any] = {}
        for f in BUDGET_FIELDS:
            vals[f] = _req(b, f, int if f in BUDGET_INTS else float, where)
            if vals[f] <= 0:
                raise ConfigError(f"{where}: '{f}' must be greater than 0")
        if vals["udp_retry_s"] >= vals["query_timeout_s"]:
            raise ConfigError(f"{where}: udp_retry_s must be shorter than query_timeout_s")
        budgets[name] = Budget(name=name, **vals)
    for need in ("household", "mobile"):
        if need not in budgets:
            raise ConfigError(f"resolvent.toml: [budget.{need}] is missing")

    dom = raw["domains.toml"]
    sets: dict[str, DomainSet] = {}
    for i, s in enumerate(dom.get("set", [])):
        where = f"domains.toml [[set]] #{i + 1}"
        sid = _req(s, "id", str, where)
        if sid in sets:
            raise ConfigError(f"{where}: duplicate set id '{sid}'")
        names = [norm_name(n) for n in _req(s, "names", list, where)]
        added = [norm_name(n) for n in _opt(s, "added", list, [], where)]
        for n in names + added:
            check_host(n, f"{where} (set '{sid}')")
        sets[sid] = DomainSet(sid, _opt(s, "description", str, "", where),
                              bool(_opt(s, "steered", bool, False, where)), names, added,
                              bool(_opt(s, "default", bool, True, where)))
    if sets and not any(s.default for s in sets.values()):
        raise ConfigError("domains.toml: at least one list must have default = true, or Quick, Standard and Thorough "
                          "tests have no domains to look up")

    profiles = {}
    for name, p in main.get("profile", {}).items():
        where = f"resolvent.toml [profile.{name}]"
        ipp = {k: "first" for k in PROTOCOLS}
        ipp.update(_opt(p, "ip_policy", dict, {}, where))
        for k, v in ipp.items():
            if k not in PROTOCOLS or v not in ("all", "first"):
                raise ConfigError(f"{where}: ip_policy entry {k} = {v!r} is invalid")
        dsets = _opt(p, "domain_sets", list, [], where)
        for ds in dsets:
            if ds not in sets:
                raise ConfigError(f"{where}: domain set '{ds}' is not in domains.toml")
        prof = Profile(
            name=name, title=_opt(p, "title", str, name.title(), where),
            description=_opt(p, "description", str, "", where), domain_sets=dsets,
            sample_names=_req(p, "sample_names", int, where), repeats=_req(p, "repeats", int, where),
            uncached=_req(p, "uncached", int, where),
            fresh_connections=_req(p, "fresh_connections", int, where),
            rounds=max(1, _req(p, "rounds", int, where)),
            round_interval_min=float(_req(p, "round_interval_min", float, where)),
            answer_quality=_req(p, "answer_quality", bool, where),
            http_probes=_req(p, "http_probes", bool, where),
            http_light_only=_req(p, "http_light_only", bool, where), ip_policy=ipp)
        for f in ("sample_names", "repeats", "uncached", "fresh_connections"):
            if getattr(prof, f) < 0:
                raise ConfigError(f"{where}: '{f}' cannot be negative")
        if prof.rounds > 1 and prof.round_interval_min <= 0:
            raise ConfigError(f"{where}: rounds above 1 need round_interval_min greater than 0")
        profiles[name] = prof
    if not profiles:
        raise ConfigError("resolvent.toml: no [profile.*] defined")
    if st["default_profile"] not in profiles:
        raise ConfigError(f"resolvent.toml [settings]: default_profile '{st['default_profile']}' is not defined")

    devices = []
    for i, d in enumerate(main.get("device", [])):
        where = f"resolvent.toml [[device]] #{i + 1}"
        dev = Device(_req(d, "id", str, where), _req(d, "name", str, where), _req(d, "protocols", list, where),
                     _req(d, "slots", int, where), _opt(d, "min_operators", int, 1, where),
                     _opt(d, "current", list, [], where), _opt(d, "filtering", list, ["none", "security"], where),
                     _opt(d, "selection", str, "failover", where))
        if dev.selection not in ("race", "failover"):
            raise ConfigError(f"{where}: selection must be 'race' or 'failover'")
        for f in dev.filtering:
            if f not in FILTERING:
                raise ConfigError(f"{where}: filtering entry '{f}' must be one of {', '.join(FILTERING)}")
        for p in dev.protocols:
            if p not in PROTOCOLS:
                raise ConfigError(f"{where}: unknown protocol '{p}'")
        for c in dev.current:
            if "@" not in c or "/" not in c:
                raise ConfigError(f"{where}: current entry '{c}' must look like id@ip/protocol")
        devices.append(dev)

    resolvers: list[Resolver] = []
    hidden_list: list[Resolver] = []
    seen = set()
    hidden = set(raw["resolvers.toml"].get("hidden", []))
    for i, r in enumerate(raw["resolvers.toml"].get("resolver", [])):
        where = f"resolvers.toml [[resolver]] #{i + 1}"
        rid = _req(r, "id", str, where)
        where = f"resolvers.toml resolver '{rid}'"
        if rid in seen or "@" in rid or "/" in rid:
            raise ConfigError(f"{where}: id must be unique and must not contain '@' or '/'")
        seen.add(rid)
        kind = _opt(r, "kind", str, "public", where)
        if kind not in KINDS:
            raise ConfigError(f"{where}: kind must be one of {', '.join(KINDS)}")
        filt = _opt(r, "filtering", str, "none", where)
        if filt not in FILTERING:
            raise ConfigError(f"{where}: filtering must be one of {', '.join(FILTERING)}")
        eps = []
        for j, e in enumerate(r.get("endpoint", [])):
            w2 = f"{where} endpoint #{j + 1}"
            pr = _req(e, "protocol", str, w2)
            if pr not in PROTOCOLS:
                raise ConfigError(f"{w2}: unknown protocol '{pr}'")
            ips = _opt(e, "ips", list, [], w2)
            for ip in ips:
                check_ip(ip, w2)
            host = _opt(e, "host", str, "", w2)
            if pr in ENCRYPTED and not host:
                raise ConfigError(f"{w2}: encrypted protocol '{pr}' needs a host (TLS name)")
            if host:
                check_host(host, f"{w2} host")
            port = _opt(e, "port", int, 0, w2)
            if not 0 <= port <= 65535:
                raise ConfigError(f"{w2}: port must be 0 to 65535")
            if pr not in ENCRYPTED and not ips and not host and kind != "network":
                raise ConfigError(f"{w2}: plain protocol '{pr}' needs at least one IP or a host name to look up")
            path = _opt(e, "path", str, "/dns-query", w2)
            if pr in ("doh", "doh3") and not path.startswith("/"):
                raise ConfigError(f"{w2}: path must start with '/'")
            eps.append(Endpoint(pr, ips, host, path, port, bool(_opt(e, "optional", bool, False, w2))))
        if not eps:
            raise ConfigError(f"{where}: has no endpoints")
        ecs = r.get("ecs")
        if ecs is not None and not isinstance(ecs, bool):
            raise ConfigError(f"{where}: ecs must be true or false")
        (hidden_list if rid in hidden else resolvers).append(Resolver(rid, _req(r, "name", str, where), _opt(r, "operator", str, rid, where),
                                  eps, kind, filt, ecs, bool(_opt(r, "default", bool, False, where)),
                                  _opt(r, "notes", str, "", where), _opt(r, "country", str, "", where)))

    tg = raw["targets.toml"]
    http = []
    for i, h in enumerate(tg.get("http", [])):
        where = f"targets.toml [[http]] #{i + 1}"
        url = _req(h, "url", str, where)
        if not url.startswith("https://"):
            raise ConfigError(f"{where}: url must start with https://")
        check_host(urlsplit(url).hostname or "", f"{where} url host")
        http.append(HttpTarget(url, bool(_opt(h, "light", bool, False, where))))
    zones = []
    for i, z in enumerate(tg.get("uncached_zone", [])):
        where = f"targets.toml [[uncached_zone]] #{i + 1}"
        exp = _req(z, "expect", str, where)
        if exp not in ("nxdomain", "nodata"):
            raise ConfigError(f"{where}: expect must be nxdomain or nodata")
        zn = _req(z, "zone", str, where)
        check_host(zn, where)
        zones.append(Zone(norm_name(zn), _opt(z, "operator", str, "", where), exp))

    ids = {r.id: r for r in resolvers + hidden_list}
    for spec in st["bootstrap_doh"]:
        rid, _, ip = str(spec).partition("@")
        if rid not in ids or not any(e.protocol == "doh" for e in ids[rid].endpoints):
            raise ConfigError(f"resolvent.toml [settings] bootstrap_doh: '{spec}' must name a resolver with a "
                              "DoH endpoint, as id@ip")
        check_ip(ip, "resolvent.toml [settings] bootstrap_doh")

    return Config(st, an, budgets, profiles, devices, resolvers, sets, http, zones, raw, hidden_list)


# ---------------------------------------------------------------- layering

def _deep_merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def _merge_by_id(base: list[dict], over: list[dict]) -> list[dict]:
    out = [copy.deepcopy(x) for x in base]
    index = {x.get("id"): i for i, x in enumerate(out)}
    for x in over:
        if x.get("id") in index:
            out[index[x["id"]]] = copy.deepcopy(x)
        else:
            index[x.get("id")] = len(out)
            out.append(copy.deepcopy(x))
    return out


def _check_user_limits(defaults: dict, user: dict) -> None:
    """Your speed limits and your Custom test length, checked against the rules in settingsrules (the same
    ones the window shows), so a hand-edited settings file cannot raise a limit past 20% above the approved
    default either."""
    from . import settingsrules

    for name, over in (user.get("budget") or {}).items():
        base = (defaults.get("budget") or {}).get(name)
        if base is None:
            raise ConfigError(f"your resolvent.toml: there is no built-in [budget.{name}] to change")
        # Only the speed limits Settings shows can change. Timeouts, intervals between new connections and
        # website checks, and the back-off rules keep their tested values, so no file edit can make a test
        # harder on a DNS provider than the approved limits allow.
        fixed = sorted(set(over) - set(settingsrules.LIMIT_FIELDS))
        if fixed:
            raise ConfigError(f"your resolvent.toml [budget.{name}]: {', '.join(fixed)} cannot be changed. Only "
                              + ", ".join(settingsrules.LIMIT_FIELDS) + " can.")
        merged = dict(base, **over)
        problems = settingsrules.check_limits(merged, base)
        if problems:
            raise ConfigError(f"your resolvent.toml [budget.{name}]: {problems[0]['error']}")
    custom = (user.get("profile") or {}).get("custom")
    if custom is not None:
        if "custom" in (defaults.get("profile") or {}):
            raise ConfigError("the built-in profiles cannot have one called custom")
        problems = settingsrules.check_custom(custom, set(), check_sets=False)
        if problems:
            raise ConfigError(f"your resolvent.toml [profile.custom]: {problems[0]['field']}: {problems[0]['error']}")
    for name in (user.get("profile") or {}):
        if name != "custom":
            raise ConfigError(f"your resolvent.toml: only the Custom length can be set, not [profile.{name}]")


def layer(defaults: dict[str, dict], user: dict[str, dict]) -> dict[str, dict]:
    """Lay the user's files over the defaults (see the module text for the rules)."""
    raw = copy.deepcopy(defaults)
    if "resolvent.toml" in user:
        _check_user_limits(defaults["resolvent.toml"], user["resolvent.toml"])
        raw["resolvent.toml"] = _deep_merge(raw["resolvent.toml"], user["resolvent.toml"])
    if "resolvers.toml" in user:
        u = user["resolvers.toml"]
        raw["resolvers.toml"]["resolver"] = _merge_by_id(raw["resolvers.toml"].get("resolver", []),
                                                         u.get("resolver", []))
        raw["resolvers.toml"]["hidden"] = list(u.get("hidden", []))
    if "domains.toml" in user:
        raw["domains.toml"]["set"] = _merge_by_id(raw["domains.toml"].get("set", []),
                                                  user["domains.toml"].get("set", []))
    if "targets.toml" in user:
        raw["targets.toml"] = copy.deepcopy(user["targets.toml"])
    return raw


def _read_dir(d: Path, required: bool) -> dict[str, dict]:
    out = {}
    for f in FILES:
        p = d / f
        if not p.exists():
            if required:
                raise ConfigError(f"{p} is missing. Reinstall Resolvent to restore the default files.")
            continue
        try:
            with open(p, "rb") as fh:
                out[f] = tomllib.load(fh)
        except tomllib.TOMLDecodeError as e:
            raise ConfigError(f"{p}: {e}") from None
    return out


# Whose settings are meant: "main", or "router" for the owner's own network. Each has its own folder and shares
# nothing with the other. The engine sets it for each command.
SCOPE: ContextVar[str] = ContextVar("scope", default="main")


@dataclass
class Overlay:
    """What a scope lays over the built-in files (under the user's), and over the result."""
    folder: str
    under: Callable[[dict[str, dict]], dict[str, dict]]
    after: Callable[[dict[str, dict], dict[str, dict]], dict[str, dict]]       # (layered, defaults)


OVERLAYS: dict[str, Overlay] = {}


def user_dir_of(scope: str | None = None) -> Path:
    ov = OVERLAYS.get(scope or SCOPE.get())
    return paths.settings_dir() / ov.folder if ov else paths.settings_dir()


def _shipped() -> dict[str, dict]:
    """The default files, with the entry for this PC as the system has it: Linux (systemd-resolved) knows DoT and no DoH."""
    raw = _read_dir(paths.defaults_dir(), required=True)
    if identity.SYSTEM != "Windows":
        for dev in raw["resolvent.toml"].get("device", []):
            if dev["id"] == "windows-pc":
                dev.update(name="This PC (network settings)", protocols=["udp", "dot"])
    return raw


def _defaults() -> dict[str, dict]:
    raw = _shipped()
    ov = OVERLAYS.get(SCOPE.get())
    return ov.under(raw) if ov else raw


def _finish(defaults: dict[str, dict], user: dict[str, dict]) -> dict[str, dict]:
    ov = OVERLAYS.get(SCOPE.get())
    raw = layer(defaults, user)
    return ov.after(raw, defaults) if ov else raw


def load_raw(user_dir: Path | None = None) -> tuple[dict[str, dict], dict[str, dict]]:
    """Returns (defaults, user overrides) as plain dictionaries."""
    return _defaults(), _read_dir(user_dir or user_dir_of(), required=False)


def load(user_dir: Path | None = None) -> Config:
    return parse(_finish(*load_raw(user_dir)))


def for_run(meta: dict[str, Any], cfg: Config | None) -> Config | None:
    """The settings that judge a saved test. A test of the router is judged by the router's settings, for the
    servers that SmartDNS used at that time."""
    if meta.get("scope") != "router" or cfg is None:
        return cfg
    token = SCOPE.set("router")
    try:
        cfg = load()
    except (ConfigError, OSError):
        pass                            # the section is not set up on this PC: judged by the normal settings
    finally:
        SCOPE.reset(token)
    return dataclasses.replace(cfg, devices=[Device(**d) for d in meta.get("devices", [])] or cfg.devices)


def load_defaults() -> Config:
    return parse(_shipped())


HEADER = "# Your changes to Resolvent's defaults. Resolvent writes this file when you change settings.\n"


def save_user(user: dict[str, dict], user_dir: Path | None = None) -> None:
    """Check the whole configuration with these overrides, then write each override file atomically."""
    d = user_dir or user_dir_of()
    parse(_finish(_defaults(), user))
    d.mkdir(parents=True, exist_ok=True)
    for fname in FILES:
        target = d / fname
        if fname not in user:
            continue
        text = HEADER + tomli_w.dumps(user[fname])
        tomllib.loads(text)
        fd, tmp = tempfile.mkstemp(dir=d, prefix=f".{fname}.")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(text)
            os.replace(tmp, target)
        except BaseException:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise
