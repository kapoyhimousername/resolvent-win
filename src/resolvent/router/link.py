"""The connection to the router: SSH with a pinned host key, and AdGuard Home's web interface.

Nothing here changes the router. The commands are fixed texts, and they only read.

The host key comes first. Another router can answer at the same address (the owner's second network uses it
too), so the key is compared before a password is sent. asyncssh does that during the key exchange, which
comes before the login: with a different key the connection ends there.

A refused password is never tried again by itself. AdGuard Home locks its web interface for 15 minutes after 5
wrong ones.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Any

import httpx

from .facts import State, parse_state

PORT = 22
FACTS = r"""echo @@model; cat /tmp/sysinfo/model 2>/dev/null
echo @@system; . /etc/openwrt_release 2>/dev/null; echo "$DISTRIB_DESCRIPTION"
echo @@adguard; /usr/bin/AdGuardHome --version 2>/dev/null
echo @@smartdns; opkg list-installed smartdns 2>/dev/null
echo @@smartdns_uci; uci -q show smartdns
echo @@crontab; cat /etc/crontabs/root 2>/dev/null
echo @@sqm; uci -q get sqm.@queue[0].download; uci -q get sqm.@queue[0].upload
echo @@adguard_yaml; sed -n -e '/^http:/,/^users:/{/^  address:/p}' -e '/^dns:/,/^tls:/{/^  port:/p}' /etc/adguardhome.yaml 2>/dev/null
"""
POLL = r"""echo @@uptime; cut -d' ' -f1 /proc/uptime
echo @@outage; [ -f /tmp/wan_outage ] && echo yes || echo no
echo @@agh; pidof AdGuardHome
echo @@sdns; pidof smartdns
echo @@dnsm; pidof dnsmasq
echo @@epoch; date +%s
echo @@download; uci -q get sqm.@queue[0].download
"""


class LinkError(Exception):
    """The router cannot be reached or gave no useful answer. Trying again later can help."""


class WrongKey(Exception):
    """Another device answers at this address, or the router's key changed. Nothing was sent to it."""


class Refused(Exception):
    """The password was not accepted. It is not tried again by itself."""


async def fingerprints(host: str, port: int = 0, timeout: float = 6.0) -> list[str]:
    """The SHA-256 fingerprints of the device at this address. No login happens."""
    import asyncssh

    out = []
    for alg in ("ssh-ed25519", "rsa-sha2-256"):
        try:
            key = await asyncio.wait_for(asyncssh.get_server_host_key(host, port or PORT, server_host_key_algs=[alg]), timeout)
        except (TimeoutError, OSError, asyncssh.Error):
            continue
        if key is not None:
            out.append(key.get_fingerprint())
    if not out:
        raise LinkError(f"No SSH server answered at {host}.")
    return list(dict.fromkeys(out))


class Link:
    """One SSH connection for as long as it is needed. It opens itself again after a loss."""

    def __init__(self, host: str, pinned: list[str], user: str, password: Callable[[], str], port: int = 0) -> None:
        self.host, self.pinned, self.user, self.port = host, pinned, user, port or PORT
        self.password = password
        self.refused = False
        self._conn: Any = None
        self._lock = asyncio.Lock()

    async def _open(self) -> Any:
        import asyncssh

        if self.refused:
            raise Refused("The router did not accept the password. Enter it again.")
        if self._conn is not None and not self._conn.is_closed():
            return self._conn
        seen: list[str] = []
        pinned = self.pinned

        class Client(asyncssh.SSHClient):
            def validate_host_public_key(self, host: str, addr: str, port: int, key: Any) -> bool:
                seen.append(key.get_fingerprint())
                return seen[-1] in pinned

        try:
            # known_hosts=b"" trusts no key by itself, so validate_host_public_key is asked for every one. Keys,
            # agents and settings of this PC are left out: only the password given here is used.
            self._conn = await asyncio.wait_for(asyncssh.connect(
                self.host, self.port, username=self.user, password=self.password(), client_factory=Client,
                known_hosts=b"", client_keys=None, agent_path=None, config=None, preferred_auth="password",
                keepalive_interval=15, keepalive_count_max=2), 12)
        except asyncssh.HostKeyNotVerifiable:
            raise WrongKey("Another device answers at this address. Its key is " + (seen[-1] if seen else "unknown")
                           + ". No password was sent.") from None
        except asyncssh.PermissionDenied:
            self.refused = True
            raise Refused("The router did not accept the password.") from None
        except (TimeoutError, OSError, asyncssh.Error) as e:
            raise LinkError(f"The router does not answer over SSH ({type(e).__name__}).") from None
        return self._conn

    async def run(self, command: str, timeout: float = 15.0) -> str:
        import asyncssh

        async with self._lock:
            for attempt in (1, 2):          # the connection can be dead without knowing it: open a new one once
                conn = await self._open()
                try:
                    r = await asyncio.wait_for(conn.run(command, check=False), timeout)
                    return str(r.stdout or "")
                except (TimeoutError, OSError, asyncssh.Error) as e:
                    await self._drop()
                    if attempt == 2:
                        raise LinkError(f"The router did not finish a command ({type(e).__name__}).") from None
        raise LinkError("unreachable")

    async def state(self) -> State:
        return parse_state(await self.run(POLL))

    async def _drop(self) -> None:
        conn, self._conn = self._conn, None
        if conn is not None:
            conn.abort()

    async def close(self) -> None:
        conn, self._conn = self._conn, None
        if conn is not None:
            conn.close()
            try:
                await asyncio.wait_for(conn.wait_closed(), 3)
            except Exception:  # noqa: BLE001
                conn.abort()


class AdGuard:
    """AdGuard Home's web interface. Used for its version and for its query log after a test."""

    def __init__(self, host: str, port: int, user: str, password: Callable[[], str]) -> None:
        self.url, self.user, self.password = f"http://{host}:{port}", user, password
        self.refused = False

    async def get(self, path: str, params: dict[str, str] | None = None) -> dict[str, Any]:
        if self.refused:
            raise Refused("AdGuard Home did not accept the password. Enter it again.")
        try:
            # trust_env=False: a proxy set on this PC must not see the password
            async with httpx.AsyncClient(timeout=10.0, trust_env=False) as c:
                r = await c.get(self.url + path, params=params, auth=(self.user, self.password()))
        except httpx.HTTPError as e:
            raise LinkError(f"AdGuard Home does not answer ({type(e).__name__}).") from None
        if r.status_code in (401, 403, 429):
            self.refused = True
            raise Refused("AdGuard Home did not accept the user name or the password." if r.status_code != 429 else
                          "AdGuard Home has locked its login for some minutes after too many wrong passwords.")
        try:
            r.raise_for_status()
            data = r.json()
        except (httpx.HTTPError, ValueError):
            raise LinkError(f"AdGuard Home gave an answer that Resolvent cannot read (HTTP {r.status_code}).") from None
        return data if isinstance(data, dict) else {}

    async def querylog(self, tag: str, pages: int = 60) -> list[dict[str, Any]]:
        """Entries whose name holds the tag of one test."""
        out: list[dict[str, Any]] = []
        older = ""
        for _ in range(pages):
            params = {"search": tag, "limit": "500"} | ({"older_than": older} if older else {})
            d = await self.get("/control/querylog", params)
            data = [e for e in d.get("data") or [] if isinstance(e, dict)]
            out += [e for e in data if tag in str((e.get("question") or {}).get("name", ""))]
            older = str(d.get("oldest") or "")
            if not data or not older:
                break
        return out
