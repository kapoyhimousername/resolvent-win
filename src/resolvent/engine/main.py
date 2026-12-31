"""Entry point of the engine process.

The engine runs an asyncio loop. A reader thread takes messages from the window and hands them to the
loop, so the engine keeps answering (for example "stop") while a test runs.

Requests are JSON objects with "cmd" and, usually, "id". Each request gets one reply with the same id:
{"id": 7, "event": "reply", "ok": true, "data": ...} or {"id": 7, "event": "reply", "ok": false, "detail": ...}.
A ping without an id gets {"event": "pong", "ok": true, "version": ...}.
Events that are not replies (test progress, network changes) arrive as {"event": "run", "data": {...}}
and {"event": "network", "data": {...}}.

Commands: ping, config, resolver_list, resolver_save, resolver_remove, resolver_hide, names_get, names_save,
detect, network_update, safety, estimate, start, stop, runs, summary, compare, decide, import,
watch, probe, shutdown, and router_* for the hidden section (router/section.py).

A command with "scope": "router" works on the settings of that section instead of the normal ones.
"""

from __future__ import annotations

import asyncio
import dataclasses
import json
import os
import re
import sys
import threading
from pathlib import Path
from typing import Any

from resolvent import config as rconfig
from resolvent import (
    decide,
    identity,
    networks,
    plan,
    safety,
    servercheck,
    session,
    settingsrules,
    wifi,
    winnet,
)
from resolvent.engine.link import Conn, connect_from_engine, send
from resolvent.router.section import Section

SETTLE_S = 1.5


class Engine:
    def __init__(self, conn: Conn) -> None:
        self.conn = conn
        self.loop = asyncio.new_event_loop()
        self.lock = threading.Lock()
        self.done = asyncio.Event()
        self.cfgs: dict[str, rconfig.Config] = {}        # by scope (config.SCOPE)
        self.router = Section(self)
        self.session: session.Session | None = None
        self.run_task: asyncio.Task | None = None
        self.watch_task: asyncio.Task | None = None
        self.network: networks.Network | None = None
        self.snapshot: winnet.Snapshot | None = None
        self.watching = False

    # ------------------------------------------------------------ plumbing
    def send(self, message: dict[str, Any]) -> None:
        with self.lock:
            try:
                send(self.conn, message)
            except (OSError, EOFError):
                self.loop.call_soon_threadsafe(self.done.set)

    def reader(self) -> None:
        while True:
            try:
                data = self.conn.recv_bytes()
            except (EOFError, OSError):
                break
            try:
                import json

                msg = json.loads(data.decode("utf-8"))
            except ValueError:
                continue
            if isinstance(msg, dict):
                self.loop.call_soon_threadsafe(self._dispatch, msg)
        self.loop.call_soon_threadsafe(self.done.set)

    def _dispatch(self, msg: dict[str, Any]) -> None:
        self.loop.create_task(self.handle(msg))

    def reply(self, msg: dict[str, Any], ok: bool, data: Any = None, detail: str = "") -> None:
        out: dict[str, Any] = {"event": "reply", "ok": ok}
        if "id" in msg:
            out["id"] = msg["id"]
        if ok:
            out["data"] = data
        else:
            out["detail"] = detail
        self.send(out)

    def config(self) -> rconfig.Config:
        scope = rconfig.SCOPE.get()
        if scope not in self.cfgs:
            self.cfgs[scope] = rconfig.load()
        return self.cfgs[scope]

    async def blocking(self, fn: Any, *args: Any) -> Any:
        return await asyncio.to_thread(fn, *args)       # keeps the scope of the command

    # ------------------------------------------------------------ commands
    async def handle(self, msg: dict[str, Any]) -> None:
        cmd = msg.get("cmd")
        if cmd == "ping" and "id" not in msg:
            self.send({"event": "pong", "ok": True, "version": identity.VERSION})
            return
        handler = getattr(self, f"cmd_{cmd}", None) if isinstance(cmd, str) else None
        if handler is None:
            self.reply(msg, False, detail=f"unknown command {cmd!r}")
            return
        try:
            if msg.get("scope") == "router":
                self.router.require()
                rconfig.SCOPE.set("router")             # each command runs in a task of its own, so this ends with it
            data = await handler(msg)
            self.reply(msg, True, data)
        except Exception as e:  # noqa: BLE001  (every failure goes back to the window as a reply)
            self.reply(msg, False, detail=f"{type(e).__name__}: {e}")

    async def cmd_ping(self, msg: dict[str, Any]) -> Any:
        return {"version": identity.VERSION}

    async def cmd_shutdown(self, msg: dict[str, Any]) -> Any:
        if self.session:
            self.session.stop("Resolvent was closed")
        self.loop.call_later(0.1, self.done.set)
        return None

    async def cmd_config(self, msg: dict[str, Any]) -> Any:
        if msg.get("reload"):
            self.cfgs.clear()
        cfg = self.config()
        return catalog(cfg)

    # ---- your own resolvers and names (saved in the settings folder, over the built-in lists)
    YOUR_NAMES = "your-names"

    def _user(self) -> dict[str, dict]:
        _defaults, user = rconfig.load_raw()
        return user

    def _save_user(self, user: dict[str, dict]) -> dict[str, Any]:
        rconfig.save_user(user)          # checks the whole configuration first, then writes
        self.cfgs.pop(rconfig.SCOPE.get(), None)
        return catalog(self.config())

    async def cmd_resolver_list(self, msg: dict[str, Any]) -> Any:
        """Every resolver, including hidden ones: where it comes from (built in, yours, or a built-in one you
        changed) and whether it is hidden."""
        defaults, user = await self.blocking(rconfig.load_raw)
        built_in = {r["id"] for r in defaults["resolvers.toml"].get("resolver", [])}
        mine = {r["id"] for r in user.get("resolvers.toml", {}).get("resolver", [])}
        hidden = set(user.get("resolvers.toml", {}).get("hidden", []))
        merged = rconfig.layer(defaults, {k: v for k, v in user.items() if k == "resolvers.toml"})
        out = []
        for r in merged["resolvers.toml"].get("resolver", []):
            rid = r["id"]
            out.append({"id": rid, "name": r.get("name", rid), "operator": r.get("operator", rid),
                        "kind": r.get("kind", "public"), "filtering": r.get("filtering", "none"),
                        "source": "changed" if rid in built_in and rid in mine else "yours" if rid in mine else "built in",
                        "hidden": rid in hidden, "default": bool(r.get("default")), "protocols": [e.get("protocol") for e in r.get("endpoint", [])],
                        "resolver": r})
        return out

    async def cmd_resolver_save(self, msg: dict[str, Any]) -> Any:
        r = dict(msg["resolver"])
        rid = str(r.get("id", "")).strip()
        if not rid:
            raise ValueError("The resolver needs an ID.")
        if rid == "network-default":
            raise ValueError("Automatic DNS is built in and cannot be replaced.")
        if msg.get("new"):
            # A new resolver's id comes from its name: never let it replace another resolver with that id.
            defaults, user_raw = await self.blocking(rconfig.load_raw)
            taken = {x["id"] for f in (defaults, user_raw) for x in f.get("resolvers.toml", {}).get("resolver", [])}
            base, n = rid[:36], 2
            while rid in taken or rid == "network-default":
                rid, n = f"{base}-{n}", n + 1
            r["id"] = rid
        user = self._user()
        rs = user.setdefault("resolvers.toml", {})
        rs["resolver"] = [x for x in rs.get("resolver", []) if x.get("id") != rid] + [r]
        rs.setdefault("hidden", [])
        return await self.blocking(self._save_user, user)

    async def cmd_resolver_remove(self, msg: dict[str, Any]) -> Any:
        """Remove one of your resolvers, or undo your change to a built-in one. A built-in resolver cannot
        be removed, only hidden."""
        rid = msg["id"]
        user = self._user()
        rs = user.setdefault("resolvers.toml", {})
        rs["resolver"] = [x for x in rs.get("resolver", []) if x.get("id") != rid]
        rs.setdefault("hidden", [])
        return await self.blocking(self._save_user, user)

    async def cmd_resolver_hide(self, msg: dict[str, Any]) -> Any:
        rid, hide = msg["id"], bool(msg.get("hidden", True))
        if rid == "network-default" and hide:
            raise ValueError("Automatic DNS cannot be hidden. Every test compares the other servers with it.")
        user = self._user()
        rs = user.setdefault("resolvers.toml", {})
        hidden = [h for h in rs.get("hidden", []) if h != rid] + ([rid] if hide else [])
        rs["hidden"] = hidden
        rs.setdefault("resolver", [])
        return await self.blocking(self._save_user, user)

    async def cmd_names_get(self, msg: dict[str, Any]) -> Any:
        sets = self._user().get("domains.toml", {}).get("set", [])
        mine = next((s for s in sets if s.get("id") == self.YOUR_NAMES), None)
        return {"names": list(mine.get("names", [])) if mine else []}

    async def cmd_names_save(self, msg: dict[str, Any]) -> Any:
        """Your own names to test, in a set of their own that every test includes. An empty list removes it."""
        names = [rconfig.norm_name(n) for n in msg.get("names", []) if str(n).strip()]
        names = list(dict.fromkeys(names))
        if len(names) > 500:
            raise ValueError("Add 500 domains or fewer.")
        user = self._user()
        ds = user.setdefault("domains.toml", {})
        sets = [s for s in ds.get("set", []) if s.get("id") != self.YOUR_NAMES]
        if names:
            sets.append({"id": self.YOUR_NAMES, "description": "Names you added", "steered": False,
                         "default": True, "names": names})
        ds["set"] = sets
        return await self.blocking(self._save_user, user)

    # ---- settings pages: speed limits, the Custom length, scoring, lists of names, websites, devices
    def _settings(self) -> dict[str, Any]:
        defaults, user = rconfig.load_raw()
        cfg = self.config()
        dmain, umain = defaults["resolvent.toml"], user.get("resolvent.toml", {})
        limits = {}
        for name in ("household", "mobile"):
            approved = dmain["budget"][name]
            current = dict(approved, **(umain.get("budget", {}).get(name, {})))
            limits[name] = {"values": {f: current[f] for f in settingsrules.LIMIT_FIELDS},
                            "ranges": settingsrules.limit_ranges(approved),
                            "changed": bool(umain.get("budget", {}).get(name))}
        std = dmain["profile"]["standard"]
        template = {k: std[k] for k in settingsrules.CUSTOM_RANGES}
        template.update(title="Custom", description="A test length set in Settings. Custom tests can be compared with "
                        "other tests but do not count toward a recommendation.", domain_sets=[], answer_quality=True, http_probes=True,
                        http_light_only=False, ip_policy={})
        custom = umain.get("profile", {}).get("custom")
        dsets = {x["id"] for x in defaults["domains.toml"].get("set", [])}
        usets = {x["id"] for x in user.get("domains.toml", {}).get("set", [])}
        sets = [{"id": x.id, "description": x.description, "steered": x.steered, "default": x.default,
                 "names": x.names + x.added,
                 "source": "changed" if x.id in dsets and x.id in usets else "yours" if x.id in usets else "built in"}
                for x in cfg.domain_sets.values()]
        # labelled the way results name servers ("Quad9 9.9.9.9 (DoT)"), with Automatic DNS by that name
        specs = [{"spec": f"{r.id}@{ip}/{e.protocol}",
                  "label": plan.unit_label("Automatic DNS" if r.kind == "network" else r.name, e.protocol, ip, e.effective_port()),
                  "protocol": e.protocol}
                 for r in cfg.resolvers + cfg.hidden for e in r.endpoints for ip in e.ips]
        dead: dict[str, dict[str, Any]] = {}
        recent = [r for r in decide.find_runs() if not decide.is_imported(r)][-5:]
        for r in recent:
            try:
                summ = json.loads((r / "summary.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            for d in summ.get("dead_names") or []:
                e = dead.setdefault(d["q"], {"q": d["q"], "set": d.get("set", ""), "tests": 0})
                e["tests"] += 1
        return {"dead_names": sorted(dead.values(), key=lambda d: (-d["tests"], d["q"])), "recent_tests": len(recent),
                "limits": limits, "custom": custom, "custom_template": template, "custom_saved": custom is not None,
                "custom_ranges": {k: list(v) for k, v in settingsrules.CUSTOM_RANGES.items()},
                "analysis": {k: cfg.analysis[k] for k in settingsrules.ANALYSIS_RANGES},
                "analysis_defaults": {k: dmain["analysis"][k] for k in settingsrules.ANALYSIS_RANGES},
                "analysis_ranges": {k: list(v) for k, v in settingsrules.ANALYSIS_RANGES.items()},
                "guide": settingsrules.FIELD_GUIDE,
                "sets": sets, "targets": {"http": [dict(h) for h in defaults["targets.toml"].get("http", [])]
                                          if "targets.toml" not in user else user["targets.toml"].get("http", []),
                                          "uncached_zone": (user.get("targets.toml") or defaults["targets.toml"])
                                          .get("uncached_zone", [])},
                "targets_changed": "targets.toml" in user,
                "devices": [dataclasses.asdict(d) for d in cfg.devices],
                "devices_changed": "device" in umain, "specs": specs,
                "filtering": list(settingsrules.FILTERING), "protocols": list(rconfig.PROTOCOLS)}

    @staticmethod
    def _raise(problems: list[dict[str, str]]) -> None:
        if problems:
            raise ValueError(" ".join(p["error"] for p in problems))

    async def cmd_settings_get(self, msg: dict[str, Any]) -> Any:
        return await self.blocking(self._settings)

    async def _save_then_settings(self, user: dict[str, dict]) -> dict[str, Any]:
        await self.blocking(self._save_user, user)
        return await self.blocking(self._settings)

    async def cmd_limits_save(self, msg: dict[str, Any]) -> Any:
        """Speed limits for home or mobile data. Lower freely, higher by at most 20% over the approved values.
        reset=True goes back to the approved values."""
        name = msg["budget"]
        if name not in ("household", "mobile"):
            raise ValueError("Speed limits exist for home internet and mobile data only.")
        defaults, _ = rconfig.load_raw()
        approved = defaults["resolvent.toml"]["budget"][name]
        user = self._user()
        main = user.setdefault("resolvent.toml", {})
        budgets = main.setdefault("budget", {})
        if msg.get("reset"):
            budgets.pop(name, None)
        else:
            values = {f: msg["values"].get(f) for f in settingsrules.LIMIT_FIELDS}
            self._raise(settingsrules.check_limits(values, approved))
            values = {f: float(v) for f, v in values.items()}
            budgets[name] = {f: v for f, v in values.items() if v != approved[f]}
            if not budgets[name]:
                budgets.pop(name)
        if not budgets:
            main.pop("budget", None)
        return await self._save_then_settings(user)

    async def cmd_custom_save(self, msg: dict[str, Any]) -> Any:
        """The Custom test length. remove=True deletes it."""
        user = self._user()
        main = user.setdefault("resolvent.toml", {})
        profiles = main.setdefault("profile", {})
        if msg.get("remove"):
            profiles.pop("custom", None)
        else:
            p = dict(msg["profile"])
            # checked first, so a value that is not a number is refused with its reason, not a crash
            self._raise(settingsrules.check_custom(p, set(self.config().domain_sets)))
            for f in settingsrules.CUSTOM_RANGES:
                if isinstance(p.get(f), float) and p[f] == int(p[f]) and f != "round_interval_min":
                    p[f] = int(p[f])
            p["round_interval_min"] = float(p.get("round_interval_min") or 0) if int(p.get("rounds", 1)) > 1 else 0.0
            keep = ("title", "description", "domain_sets", "answer_quality", "http_probes", "http_light_only",
                    "ip_policy", *settingsrules.CUSTOM_RANGES)
            p = {k: p[k] for k in keep if k in p}
            p["title"], p["description"] = "Custom", str(p.get("description") or "A test length set in Settings.")[:200]
            profiles["custom"] = p
        if not profiles:
            main.pop("profile", None)
        return await self._save_then_settings(user)

    async def cmd_analysis_save(self, msg: dict[str, Any]) -> Any:
        """Scoring settings. Every test is judged again by them the next time it is opened."""
        defaults, _ = rconfig.load_raw()
        user = self._user()
        main = user.setdefault("resolvent.toml", {})
        if msg.get("reset"):
            main.pop("analysis", None)
        else:
            a = dict(msg["analysis"])
            self._raise(settingsrules.check_analysis(a))
            pw = round(float(a["popular_weight"]), 3)
            values = {"popular_weight": pw, "uncached_weight": round(1.0 - pw, 3),
                      "reliability_floor": round(float(a["reliability_floor"]), 4),
                      "failure_cost_ms": round(float(a["failure_cost_ms"]), 1), "min_samples": int(a["min_samples"]),
                      "notice_ms": round(float(a.get("notice_ms", 3.0)), 1),
                      "answer_weight": round(float(a.get("answer_weight", 3.0)), 2),
                      "connection_share": round(float(a.get("connection_share", 0.2)), 2)}
            base = defaults["resolvent.toml"]["analysis"]
            over = {k: v for k, v in values.items() if v != base.get(k)}
            main.setdefault("analysis", {}).update(over)
            for k in values:
                if k not in over:
                    main["analysis"].pop(k, None)
            if not main["analysis"]:
                main.pop("analysis")
        return await self._save_then_settings(user)

    async def cmd_set_save(self, msg: dict[str, Any]) -> Any:
        """Add or change a list of names. A built-in list that is changed is kept as your copy over it."""
        s = dict(msg["set"])
        cfg = self.config()
        defaults, _ = rconfig.load_raw()
        built_in = {x["id"] for x in defaults["domains.toml"].get("set", [])}
        sid = str(s.get("id", "")).strip()
        is_new = bool(msg.get("new"))
        taken = set(cfg.domain_sets) if is_new else set()
        self._raise(settingsrules.check_set(s, taken))
        checked = settingsrules.check_names([str(x) for x in s.get("names", [])])
        if checked["errors"]:
            bad = next(x for x in checked["lines"] if x["error"])
            raise ValueError(f"Line {bad['line']}: {bad['error']}" if bad["line"] else bad["error"])
        if not checked["names"]:
            raise ValueError("Add at least 1 domain to the list.")
        user = self._user()
        ds = user.setdefault("domains.toml", {})
        entry = {"id": sid, "description": str(s["description"]).strip()[:200], "steered": bool(s.get("steered", True)),
                 "default": bool(s.get("default", True)), "names": checked["names"]}
        if sid not in built_in and not is_new and sid not in {x.get("id") for x in ds.get("set", [])}:
            raise ValueError(f"No domain list has the ID {sid}.")
        others_default = any(x.default for k, x in cfg.domain_sets.items() if k != sid)
        if not entry["default"] and not others_default:
            raise ValueError("Keep Use in built-in tests on for at least 1 list. Quick, Standard, Thorough and "
                             "Overnight tests look up only those lists.")
        ds["set"] = [x for x in ds.get("set", []) if x.get("id") != sid] + [entry]
        return await self._save_then_settings(user)

    async def cmd_set_remove(self, msg: dict[str, Any]) -> Any:
        """Remove your list, or put a built-in list back as it came. A list the Custom length uses cannot go."""
        sid = msg["id"]
        user = self._user()
        defaults, _ = rconfig.load_raw()
        built_in = {x["id"] for x in defaults["domains.toml"].get("set", [])}
        custom = user.get("resolvent.toml", {}).get("profile", {}).get("custom") or {}
        if sid not in built_in and sid in custom.get("domain_sets", []):
            raise ValueError("The Custom test uses this list. Remove it from the Custom test first.")
        ds = user.setdefault("domains.toml", {})
        ds["set"] = [x for x in ds.get("set", []) if x.get("id") != sid]
        return await self._save_then_settings(user)

    async def cmd_targets_save(self, msg: dict[str, Any]) -> Any:
        """Websites timed over HTTPS and the zones used for names no cache holds. reset=True restores both."""
        user = self._user()
        if msg.get("reset"):
            user.pop("targets.toml", None)
            await self.blocking(self._remove_user_file, "targets.toml")
        else:
            t = {"http": [{"url": str(h["url"]).strip(), "light": bool(h.get("light", False))} for h in msg["http"]],
                 "uncached_zone": [{"zone": str(z["zone"]).strip().rstrip(".").lower(),
                                    "operator": str(z.get("operator") or z["zone"]).strip()[:60],
                                    "expect": z.get("expect", "nxdomain")} for z in msg["uncached_zone"]]}
            self._raise(settingsrules.check_targets(t))
            user["targets.toml"] = t
        return await self._save_then_settings(user)

    async def cmd_devices_save(self, msg: dict[str, Any]) -> Any:
        """The whole device list (devices the verdicts are written for). reset=True restores the built-in one."""
        user = self._user()
        main = user.setdefault("resolvent.toml", {})
        if msg.get("reset"):
            main.pop("device", None)
        else:
            specs = {x["spec"] for x in (await self.blocking(self._settings))["specs"]}
            out, ids = [], set()
            for d in msg["devices"]:
                d = dict(d)
                self._raise(settingsrules.check_device(d, specs))
                did = str(d.get("id") or "").strip() or re.sub(r"[^a-z0-9]+", "-", str(d["name"]).lower()).strip("-")[:40] or "device"
                base, n = did, 2
                while did in ids:
                    did, n = f"{base}-{n}", n + 1
                ids.add(did)
                out.append({"id": did, "name": str(d["name"]).strip()[:60], "protocols": list(d["protocols"]),
                            "slots": int(d["slots"]), "min_operators": int(d["min_operators"]),
                            "current": list(d.get("current") or []), "filtering": list(d["filtering"]),
                            "selection": d.get("selection", "failover")})
            if not out:
                raise ValueError("Keep at least 1 device. Results recommend servers for it.")
            main["device"] = out
        if not main:
            user.pop("resolvent.toml")
            await self.blocking(self._remove_user_file, "resolvent.toml")
        return await self._save_then_settings(user)

    def _remove_user_file(self, fname: str) -> None:
        target = rconfig.user_dir_of() / fname
        if target.exists():
            target.unlink()

    async def cmd_server_check(self, msg: dict[str, Any]) -> Any:
        """Ask the server written in the resolver editor over each of the six protocols."""
        return await servercheck.check(self.config(), str(msg.get("text", "")), str(msg.get("family", "ipv4")))

    async def cmd_detect(self, msg: dict[str, Any]) -> Any:
        self.snapshot = await self.blocking(winnet.snapshot)
        net = await networks.identify(self.snapshot, self.config().settings.get("peak_hours"))
        self.network = net
        w = await self.blocking(wifi.info)
        return {"snapshot": self.snapshot.to_dict(), "network": net.to_dict(), "wifi": w.to_dict(),
                "router": self.router.brief()}

    async def cmd_network_update(self, msg: dict[str, Any]) -> Any:
        """Rename the current network, set its type (home or mobile data), or its peak hours, and save it."""
        net = self.network
        if net is None:
            raise RuntimeError("the network has not been read yet")
        name = str(msg.get("name", net.name)).strip()
        if not name or len(name) > 60:
            raise ValueError("Enter a network name of 1 to 60 characters.")
        kind = str(msg.get("kind", net.kind))
        if kind not in ("home", "mobile"):
            raise ValueError("Choose Home or office, or Mobile data.")
        ph = msg.get("peak_hours", net.peak_hours)
        if (not isinstance(ph, list) or len(ph) != 2 or not all(isinstance(h, (int, float)) for h in ph)
                or not 0 <= int(ph[0]) < int(ph[1]) <= 24):
            raise ValueError("Set peak hours that start before they end, between 0 and 24.")
        net.name, net.kind, net.peak_hours = name, kind, [int(ph[0]), int(ph[1])]
        net.known = True
        await self.blocking(networks.save, net)
        return net.to_dict()

    async def cmd_safety(self, msg: dict[str, Any]) -> Any:
        snap = self.snapshot or await self.blocking(winnet.snapshot)
        rep = await self.blocking(safety.check, snap)
        icpt = await safety.intercept_check()
        return {"report": rep.to_dict(), "intercept": icpt.to_dict()}

    async def cmd_estimate(self, msg: dict[str, Any]) -> Any:
        cfg = self.config()
        choices = plan.Choices(**msg["choices"])
        prof = cfg.profiles[msg.get("profile") or cfg.settings["default_profile"]]
        hosts = {e.host for r in cfg.resolvers for e in r.endpoints if e.host and not e.ips}
        placeholder = {h: ["192.0.2.1", "2001:db8::1"] for h in hosts}   # counts units without network lookups
        dns = (self.snapshot.network_dns if self.snapshot else []) or ["192.0.2.53"]
        pl = plan.build(cfg, prof, choices, network_dns=dns, bootstrap=placeholder, seed=1)
        return {"estimate": pl.estimate, "skipped": [dataclasses.asdict(s) for s in pl.skipped]}

    async def cmd_start(self, msg: dict[str, Any]) -> Any:
        if self.run_task and not self.run_task.done():
            raise RuntimeError("a test is already running")
        cfg = self.config()
        if self.network is None:
            await self.cmd_detect({})
        assert self.network is not None
        if rconfig.SCOPE.get() == "router":
            self.session = await self.router.prepare(msg, cfg)
            self.run_task = self.loop.create_task(self._run_session())
            return self._started(self.session)
        choices = plan.Choices(**msg["choices"])
        profile = msg.get("profile") or cfg.settings["default_profile"]
        prepared = await session.prepare(cfg, profile, choices, self.network, self.snapshot,
                                         safety=msg.get("safety"))
        if not prepared.plan.units:
            raise ValueError("Nothing can be tested. Every selected resolver and protocol was skipped. The Test page lists the reasons.")
        self.session = session.Session(cfg, prepared, emit=lambda ev: self.send({"event": "run", "data": ev}))
        self.run_task = self.loop.create_task(self._run_session())
        return self._started(self.session)

    @staticmethod
    def _started(s: session.Session) -> dict[str, Any]:
        return {"run_dir": str(s.outdir), "estimate": s.prepared.plan.estimate,
                "skipped": s.prepared.meta["plan"]["skipped"], "checks": s.prepared.meta["checks"]}

    async def _run_session(self) -> None:
        assert self.session is not None
        try:
            await self.session.run()
        except Exception as e:  # noqa: BLE001
            self.send({"event": "run", "data": {"type": "failed", "detail": f"{type(e).__name__}: {e}"}})

    async def cmd_stop(self, msg: dict[str, Any]) -> Any:
        if self.session and self.run_task and not self.run_task.done():
            self.session.stop(msg.get("reason") or "you stopped it")
            return {"stopping": True}
        return {"stopping": False}

    async def cmd_runs(self, msg: dict[str, Any]) -> Any:
        cfg = self.config()

        def brief() -> list[dict[str, Any]]:
            out: list[dict[str, Any]] = []
            for r in decide.find_runs():
                try:
                    s = decide.load_summary(r, cfg)
                except Exception as e:  # noqa: BLE001
                    out.append({"run_id": r.name, "path": str(r), "error": f"{type(e).__name__}: {e}"})
                    continue
                out.append({"run_id": s["run_id"], "path": str(r), "profile": s.get("profile"),
                            "profile_title": s.get("profile_title") or str(s.get("profile") or "").title(),
                            "started": s.get("started"), "time_of_day": s.get("time_of_day"),
                            "network": s.get("network"), "imported": bool(s.get("imported")),
                            "headline": (s.get("headline") or [""])[0], "stop_reason": s.get("stop_reason"),
                            "warm": bool((s.get("previous_on_network") or {}).get("warm")),
                            "counted": not decide.not_counted_why(s)})
            return out

        return await self.blocking(brief)

    def _run_path(self, run_id: str) -> Path:
        for r in decide.find_runs():
            if r.name == run_id:
                return r
        raise FileNotFoundError(f"no run named {run_id}")

    async def cmd_summary(self, msg: dict[str, Any]) -> Any:
        return await self.blocking(decide.load_summary, self._run_path(msg["run_id"]), self.config())

    async def cmd_compare(self, msg: dict[str, Any]) -> Any:
        cfg = self.config()
        sums = [await self.blocking(decide.load_summary, self._run_path(r), cfg) for r in msg["run_ids"]]
        return decide.compare(sums)

    async def cmd_decide(self, msg: dict[str, Any]) -> Any:
        cfg = self.config()
        sums = [await self.blocking(decide.load_summary, r, cfg) for r in decide.find_runs()]
        return decide.decision(sums)

    async def cmd_import(self, msg: dict[str, Any]) -> Any:
        done, skipped = await self.blocking(decide.import_runs, Path(msg["path"]), self.config())
        return {"imported": done, "skipped": skipped}

    async def cmd_watch(self, msg: dict[str, Any]) -> Any:
        if self.watch_task is None or self.watch_task.done():
            started = asyncio.Event()
            self.watch_task = self.loop.create_task(self._watch(started))
            await started.wait()
        return {"watching": self.watching}

    async def _watch(self, started: asyncio.Event) -> None:
        """Waits for change notices of the system, then reads the network again after a short settling time
        (DHCP and DNS settle a moment after the link changes). Nothing is polled."""
        changed = asyncio.Event()
        watcher = winnet.ChangeWatcher(lambda: self.loop.call_soon_threadsafe(changed.set))
        self.watching = await self.blocking(watcher.start)
        started.set()
        last = (self.snapshot or await self.blocking(winnet.snapshot)).key()
        try:
            while not self.done.is_set():
                await changed.wait()
                await asyncio.sleep(SETTLE_S)
                changed.clear()
                snap = await self.blocking(winnet.snapshot)
                if snap.key() == last:
                    continue
                running = bool(self.run_task and not self.run_task.done())
                stopped = False
                if running and self.session:
                    state = self.session.link_changed(snap)
                    if state == "other":
                        # Settings can arrive one after the other when a connection returns: look once more.
                        await asyncio.sleep(SETTLE_S * 3)
                        snap = await self.blocking(winnet.snapshot)
                        state = self.session.link_changed(snap)
                    if state == "other":
                        self.session.stop("the network changed during the test")
                        stopped = True
                last = snap.key()
                self.snapshot = snap
                self.network = None       # identify again before the next test
                self.send({"event": "network", "data": {"snapshot": snap.to_dict(), "test_stopped": stopped,
                                                        "test_running": running and not stopped}})
        finally:
            await self.blocking(watcher.stop)

    async def cmd_probe(self, msg: dict[str, Any]) -> Any:
        """One query per protocol to well-known resolvers: a quick check that every transport works here."""
        return await probe_protocols(self.config())

    # ------------------------------------------------------------ the hidden section
    async def cmd_router_state(self, msg: dict[str, Any]) -> Any:
        return self.router.state()

    async def cmd_router_unlock(self, msg: dict[str, Any]) -> Any:
        return await self.router.unlock(str(msg.get("pin", "")))

    async def cmd_router_key(self, msg: dict[str, Any]) -> Any:
        return await self.router.read_key(str(msg.get("host", "")))

    async def cmd_router_setup(self, msg: dict[str, Any]) -> Any:
        return await self.router.set_up(msg)

    async def cmd_router_check(self, msg: dict[str, Any]) -> Any:
        return await self.router.check()

    async def cmd_router_modem(self, msg: dict[str, Any]) -> Any:
        return self.router.set_modem(msg.get("window") or ["", ""])

    async def cmd_router_forget(self, msg: dict[str, Any]) -> Any:
        return await self.router.forget()

    # ------------------------------------------------------------ main
    def run(self) -> int:
        threading.Thread(target=self.reader, daemon=True).start()
        try:
            self.loop.run_until_complete(self.done.wait())
            if self.session:
                self.session.stop("Resolvent was closed")
            if self.run_task and not self.run_task.done():
                self.loop.run_until_complete(asyncio.wait_for(self.run_task, 30))
        except (TimeoutError, KeyboardInterrupt):
            pass
        finally:
            pending = [t for t in asyncio.all_tasks(self.loop) if not t.done()]
            for t in pending:
                t.cancel()
            if pending:
                self.loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
            self.loop.run_until_complete(self.router.close())
            self.loop.close()
        return 0


def catalog(cfg: rconfig.Config) -> dict[str, Any]:
    resolvers = []
    for r in cfg.resolvers:
        ips = [ip for e in r.endpoints for ip in e.ips]
        resolvers.append({"id": r.id, "name": r.name, "operator": r.operator, "kind": r.kind,
                          "filtering": r.filtering, "ecs": r.ecs, "default": r.default, "notes": r.notes,
                          "country": r.country, "protocols": sorted({e.protocol for e in r.endpoints},
                                                                    key=rconfig.PROTOCOLS.index),
                          "ipv4": any(":" not in ip for ip in ips) or r.kind == "network",
                          "ipv6": any(":" in ip for ip in ips) or r.kind == "network",
                          "endpoints": [dataclasses.asdict(e) for e in r.endpoints]})
    return {"version": identity.VERSION, "resolvers": resolvers,
            "profiles": [{"name": p.name, "title": p.title, "description": p.description, "rounds": p.rounds,
                          "round_interval_min": p.round_interval_min} for p in cfg.profiles.values()],
            "devices": [dataclasses.asdict(d) for d in cfg.devices],
            "domain_sets": [{"id": s.id, "description": s.description, "names": len(s.names) + len(s.added),
                             "default": s.default} for s in cfg.domain_sets.values()],
            "settings": cfg.settings, "analysis": cfg.analysis}


PROBES = (("udp", "1.1.1.1", 53, ""), ("tcp", "1.1.1.1", 53, ""), ("dot", "1.1.1.1", 853, "one.one.one.one"),
          ("doh", "1.1.1.1", 443, "cloudflare-dns.com"), ("doh3", "1.1.1.1", 443, "cloudflare-dns.com"),
          ("doq", "94.140.14.140", 853, "unfiltered.adguard-dns.com"))


async def probe_protocols(cfg: rconfig.Config | None = None, timeout: float = 5.0) -> dict[str, Any]:
    from resolvent import transports

    out: dict[str, dict[str, Any]] = {}
    for proto, ip, port, host in PROBES:
        t = transports.make(proto, ip, port, host, "/dns-query", timeout, 1.0)
        try:
            r = await t.query("example.com")
        except Exception as e:  # noqa: BLE001  (one broken protocol must not hide the others)
            r = transports.QResult(False, None, error="error", detail=f"{type(e).__name__}: {e}"[:160])
        finally:
            await t.close()
        out[proto] = {"server": host or ip, "ok": bool(r.ok and r.parsed and r.parsed.answers),
                      "ms": None if r.elapsed_ms is None else round(r.elapsed_ms, 1), "error": r.error,
                      "detail": r.detail}
    return out


LOG_ENV = "RESOLVENT_ENGINE_LOG"


def _open_log() -> None:
    """Send the engine's error output (warnings, tracebacks, a hard crash) to the log file the window named.
    The engine has no console, so without this its errors would be lost."""
    path = os.environ.get(LOG_ENV, "")
    if not path:
        return
    try:
        fh = open(path, "a", buffering=1, encoding="utf-8")    # noqa: SIM115 - open for the engine's lifetime
    except OSError:
        return
    sys.stderr = fh
    import faulthandler
    from datetime import datetime

    from resolvent import __version__
    fh.write(f"Resolvent {__version__} engine started {datetime.now():%Y-%m-%d %H:%M:%S}\n")
    faulthandler.enable(fh)


def run(address: str) -> int:
    _open_log()
    conn = connect_from_engine(address)
    try:
        return Engine(conn).run()
    finally:
        conn.close()
