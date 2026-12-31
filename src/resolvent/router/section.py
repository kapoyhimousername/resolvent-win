"""The commands of the engine for the hidden section "My router".

The section is closed when the app starts. unlock() opens it with the PIN, until the app closes. Everything that was
set up is kept: the key fingerprints and names in router/setup.json, the passwords in the store of the system.
"""

from __future__ import annotations

import asyncio
import dataclasses
import ipaddress
import json
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .. import config, netcheck, plan, safety, session
from . import guard, overlay, schedule, vault
from .facts import Facts, FactsError, State, Upstream, parse
from .gate import Gate
from .link import FACTS, AdGuard, Link, LinkError, Refused, WrongKey, fingerprints

if TYPE_CHECKING:
    from ..engine.main import Engine

DEFAULT_HOST = "192.168.254.1"
DEFAULT_MODEM = ["4:28", "4:40"]
FRESH_S = 60.0                  # a check of the router is used for this long


class Locked(PermissionError):
    pass


def facts_from(d: dict[str, Any]) -> Facts | None:
    """The facts saved with the setup, so the page and its settings work before the router was asked again."""
    try:
        d = dict(d)
        d["upstreams"] = [Upstream(**u) for u in d.get("upstreams", [])]
        d["events"] = [schedule.Event(**e) for e in d.get("events", [])]
        f = Facts(**d)
    except TypeError:
        return None
    return f if f.upstreams and f.smartdns_port else None


class Section:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine
        self.gate = Gate()
        self.vault = vault.Vault()
        self.setup: dict[str, Any] = {}
        self.facts: Facts | None = None
        self.link: Link | None = None
        self.adguard: AdGuard | None = None
        self.last: State | None = None
        self.checked = 0.0
        self.findings: list[dict[str, str]] = []
        self.barred: dict[str, str] = {}        # protocol -> why it cannot be tested on this network

    # ------------------------------------------------------------ state
    def require(self) -> None:
        if not self.gate.open:
            raise Locked("This section is closed.")
        if self.facts is None:
            raise Locked("Set up the router first.")

    def here(self) -> bool:
        """This PC is on the owner's network: the address of the router, and its hardware address once known."""
        snap = self.engine.snapshot
        if not self.setup or snap is None or snap.gateway != self.setup["host"]:
            return False
        known = self.setup.get("mac", "")
        return not known or not snap.gateway_mac or snap.gateway_mac.lower() == known

    def brief(self) -> dict[str, Any]:
        """For the rest of the window. Says nothing while the section is closed."""
        return {"open": self.gate.open, "here": self.gate.open and self.here() and self.facts is not None}

    def state(self) -> dict[str, Any]:
        if not self.gate.open:
            return {"open": False, "wait_s": self.gate.wait_s()}
        snap = self.engine.snapshot
        now = datetime.now()
        events = self._events()
        return {"open": True, "set_up": self.facts is not None, "here": self.here(),
                "host": self.setup.get("host") or (snap.gateway if snap else "") or DEFAULT_HOST,
                "fingerprints": self.setup.get("fingerprints", []), "user": self.setup.get("user", "root"),
                "adguard_user": self.setup.get("adguard_user", "admin"), "kept": bool(self.setup.get("kept")),
                "note": self.vault.note, "facts": self.facts.to_dict() if self.facts else None,
                "modem": self.setup.get("modem", DEFAULT_MODEM), "findings": self.findings, "barred": self.barred,
                "ready": bool(self.findings) and not any(f["level"] == "stop" for f in self.findings)
                         and time.monotonic() - self.checked < 3600,
                "ask_password": bool((self.link and self.link.refused) or (self.adguard and self.adguard.refused)),
                "schedule": [{"label": e.label, "kind": e.kind, "from": a.timestamp(), "to": b.timestamp()}
                             for e, a, b in schedule.upcoming(events, now, now + timedelta(hours=24))]}

    def _events(self) -> list[schedule.Event]:
        out = list(self.facts.events) if self.facts else []
        try:
            modem = schedule.modem_event(self.setup.get("modem", DEFAULT_MODEM))
        except schedule.ScheduleError:
            modem = None
        return out + ([modem] if modem else [])

    # ------------------------------------------------------------ opening
    async def unlock(self, pin: str) -> dict[str, Any]:
        if (wait := self.gate.wait_s()) > 0:
            raise PermissionError(f"Wait {wait} seconds before the next try.")
        if not await asyncio.to_thread(self.gate.enter, pin):
            wait = self.gate.wait_s()
            raise PermissionError("The PIN is not correct." + (f" Wait {wait} seconds before the next try." if wait else ""))
        self.setup = vault.load_setup()
        if self.setup:
            self._use(facts_from(self.setup.get("facts") or {}))
        return self.state()

    def _use(self, facts: Facts | None) -> None:
        """Make the router's settings the catalog of the scope "router"."""
        self.facts = facts
        self.engine.cfgs.pop("router", None)
        if facts is None:
            config.OVERLAYS.pop("router", None)
            return
        host = self.setup["host"]
        config.OVERLAYS["router"] = config.Overlay("router", lambda raw: overlay.apply(raw, facts, host), overlay.keep_current)

    # ------------------------------------------------------------ setup
    async def read_key(self, host: str) -> dict[str, Any]:
        """Step 1: which device answers at this address. Nothing is sent to it but the key exchange."""
        self._open_only()
        host = self._address(host)
        return {"host": host, "fingerprints": await fingerprints(host)}

    def _open_only(self) -> None:
        if not self.gate.open:
            raise Locked("This section is closed.")

    @staticmethod
    def _address(host: str) -> str:
        try:
            ip = ipaddress.ip_address(host.strip())
        except ValueError:
            raise ValueError("Enter the router's IP address, for example 192.168.254.1.") from None
        if not ip.is_private:
            raise ValueError("Enter an address of your own network. Passwords are sent only there.")
        return str(ip)

    async def set_up(self, msg: dict[str, Any]) -> dict[str, Any]:
        """Step 2: log in to the device with the confirmed key, then to AdGuard Home, and read the settings. Nothing
        is saved before all of it worked."""
        self._open_only()
        host = self._address(str(msg.get("host", "")))
        pinned = [str(x) for x in msg.get("fingerprints") or []]
        if not pinned or not msg.get("confirmed"):
            raise ValueError("Compare the fingerprint with the one of your router first.")
        ssh_pw = str(msg.get("ssh_password") or "") or await asyncio.to_thread(self.vault.get, "ssh")
        agh_pw = str(msg.get("adguard_password") or "") or await asyncio.to_thread(self.vault.get, "adguard")
        if not ssh_pw or not agh_pw:
            raise ValueError("Enter both passwords.")
        user, agh_user = str(msg.get("user") or "root").strip(), str(msg.get("adguard_user") or "admin").strip()
        link = Link(host, pinned, user, lambda: ssh_pw)
        try:
            facts = parse(await link.run(FACTS))
            agh = AdGuard(host, facts.adguard_web_port, agh_user, lambda: agh_pw)
            status = await agh.get("/control/status")
        except (LinkError, WrongKey, Refused, FactsError) as e:
            await link.close()
            raise RuntimeError(str(e)) from None
        facts.adguard = str(status.get("version") or facts.adguard).lstrip("v")
        await self._disconnect()
        keep = bool(msg.get("keep", True))
        kept = [await asyncio.to_thread(self.vault.put, k, pw, keep) for k, pw in (("ssh", ssh_pw), ("adguard", agh_pw))]
        snap = self.engine.snapshot
        self.setup = {"host": host, "fingerprints": pinned, "user": user, "adguard_user": agh_user, "kept": all(kept) and keep,
                      "mac": (snap.gateway_mac.lower() if snap and snap.gateway == host else ""),
                      "modem": self.setup.get("modem", DEFAULT_MODEM), "facts": facts.to_dict()}
        await asyncio.to_thread(vault.save_setup, self.setup)
        self._use(facts)
        self.link, self.adguard = link, agh
        return await self.check()

    def set_modem(self, window: list[str]) -> dict[str, Any]:
        self._open_only()
        schedule.modem_event(window)            # raises with the reason when it cannot be read
        self.setup["modem"] = [str(x).strip() for x in window]
        if self.setup.get("fingerprints"):
            vault.save_setup(self.setup)
        return self.state()

    async def forget(self) -> dict[str, Any]:
        """Lock and forget: passwords, key and setup go. The lists and choices for this network stay on this PC."""
        self._open_only()
        await self._disconnect()
        await asyncio.to_thread(self.vault.forget)
        await asyncio.to_thread(vault.remove_setup)
        self.setup, self.findings, self.last, self.checked = {}, [], None, 0.0
        self._use(None)
        self.gate.open = False
        return self.state()

    async def _disconnect(self) -> None:
        link, self.link, self.adguard = self.link, None, None
        if link:
            await link.close()

    async def close(self) -> None:
        await self._disconnect()

    # ------------------------------------------------------------ before a test
    def _connect(self) -> tuple[Link, AdGuard]:
        assert self.facts is not None
        if self.link is None:
            self.link = Link(self.setup["host"], self.setup["fingerprints"], self.setup["user"], lambda: self.vault.get("ssh"))
        if self.adguard is None:
            self.adguard = AdGuard(self.setup["host"], self.facts.adguard_web_port, self.setup["adguard_user"],
                                   lambda: self.vault.get("adguard"))
        return self.link, self.adguard

    async def check(self) -> dict[str, Any]:
        """Everything a test needs: the network, the VPN, both logins, the router's settings and its state."""
        self.require()
        found: list[dict[str, str]] = []

        def say(level: str, text: str) -> None:
            found.append({"level": level, "text": text})

        snap = self.engine.snapshot
        if not self.here():
            say("stop", f"This PC is not on the router's network. Its router is {snap.gateway or 'unknown' if snap else 'unknown'}.")
        # the store of the system can ask the owner to open it, so this must not hold up the engine
        elif not all([await asyncio.to_thread(self.vault.get, k) for k in vault.KINDS]):
            say("stop", "The passwords are not on this PC. Enter them again.")
            self.setup["kept"] = False
        else:
            rep = await asyncio.to_thread(safety.check, snap)
            if rep.vpn_is_route:
                say("stop", "A VPN carries the traffic of this PC. Disconnect it before the test.")
            await self._check_router(say, found)
            res = await netcheck.examine(["dot", "doh", "doh3", "doq"], "ipv4")
            self.barred = {p: why for p, why in res.blocked.items() if "/" not in p}
            if not res.internet and not any(f["level"] == "stop" for f in found):
                say("stop", "The internet cannot be reached from this PC.")
        self.findings, self.checked = found, time.monotonic()
        return self.state()

    async def _check_router(self, say: Any, found: list[dict[str, str]]) -> None:
        assert self.facts is not None
        link, agh = self._connect()
        try:
            fresh = parse(await link.run(FACTS))
            self.last = await link.state()
        except (LinkError, WrongKey, Refused, FactsError) as e:
            say("stop", str(e))
            return
        try:
            status = await agh.get("/control/status")
            fresh.adguard = str(status.get("version") or fresh.adguard).lstrip("v")
            if status.get("protection_enabled") is False:
                say("info", "Protection is turned off in AdGuard Home, so it blocks nothing in this test.")
        except (LinkError, Refused) as e:
            say("stop", str(e))
        if fresh.to_dict() != self.facts.to_dict():
            if [u.to_dict() for u in fresh.upstreams] != [u.to_dict() for u in self.facts.upstreams]:
                say("info", "The servers of SmartDNS changed since the last check. The test uses the new ones.")
            self._use(fresh)
            self.setup["facts"] = fresh.to_dict()
            await asyncio.to_thread(vault.save_setup, self.setup)
        for x in fresh.unread:
            say("info", f"Could not read this entry of the router, so it is left out: {x}.")
        if why := guard.not_ready(self.last):
            say("stop", why)
        if not any(f["level"] == "stop" for f in found):
            say("ok", f"The router is ready. SmartDNS uses {len(fresh.upstreams)} servers.")

    # ------------------------------------------------------------ the test
    async def prepare(self, msg: dict[str, Any], cfg: config.Config) -> session.Session:
        if time.monotonic() - self.checked > FRESH_S or any(f["level"] == "stop" for f in self.findings):
            await self.check()
        stops = [f["text"] for f in self.findings if f["level"] == "stop"]
        if stops:
            raise RuntimeError(stops[0])
        cfg = self.engine.config()              # the check can have changed the catalog
        assert self.engine.network is not None and self.facts is not None
        net = dataclasses.replace(self.engine.network, id=self.engine.network.id + "-router", name="My router", kind="home")
        choices = plan.Choices(**msg["choices"])
        choices.family, choices.budget = "ipv4", "household"
        prepared = await session.prepare(cfg, msg.get("profile") or cfg.settings["default_profile"], choices, net,
                                         self.engine.snapshot, safety=msg.get("safety"))
        if not prepared.plan.units:
            raise ValueError("Nothing can be tested with these choices.")
        prepared.meta["scope"] = "router"
        prepared.meta["devices"] = [dataclasses.asdict(d) for d in cfg.devices]
        prepared.meta["router"] = {k: v for k, v in self.facts.to_dict().items() if k != "events"}
        s = session.Session(cfg, prepared, emit=lambda ev: self.engine.send({"event": "run", "data": ev}))
        link, _ = self._connect()
        s.beside = guard.Guard(link, self._events(), s.runner, self.last).run
        s.collect = lambda out: self._collect(out, prepared.plan.tag)
        return s

    async def _collect(self, out: Path, tag: str) -> None:
        """AdGuard Home's own times for the uncached names of this test, added to the records."""
        _, agh = self._connect()
        rows: list[dict[str, Any]] = []
        try:
            for e in await agh.querylog(tag):
                try:
                    ms = float(e.get("elapsedMs") or "")
                except ValueError:
                    continue
                rows.append({"type": "agh", "q": str((e.get("question") or {}).get("name", "")).rstrip("."), "elapsed_ms": ms,
                             "cached": bool(e.get("cached")), "upstream": e.get("upstream", "")})
            text = f"{len(rows)} entries of AdGuard Home's query log belong to this test"
        except (LinkError, Refused) as e:
            text = f"AdGuard Home's query log was not read. {e}"
        rows.append({"type": "event", "t": time.time(), "what": "Query log", "detail": text, "level": "info"})
        with open(out / "probes.jsonl", "a", encoding="utf-8") as fh:
            fh.writelines(json.dumps(r, separators=(",", ":")) + "\n" for r in rows)
