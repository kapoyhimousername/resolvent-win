"""Ask every resolver of the catalog, and the candidates in resolver_candidates.toml, over every protocol they may offer.

    python tools/verify_resolvers.py [--out results.json] [--family ipv4|ipv6] [--only id,id]

Each server gets a common name and a random .org name that nobody owns, up to three times. "ok" means that the first
had an address and the second was reported as missing. DoH3 is also tried where only DoH is listed, and DoQ where only DoT is listed, to find protocols that a provider
has added. Run it on an open network: the workflow .github/workflows/resolvers.yml does so, over IPv4. IPv6 needs a PC
with working IPv6.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import secrets
import sys
import tomllib
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from resolvent import config, networks, transports  # noqa: E402

KNOWN = "example.com"


async def ask(protocol: str, ip: str, port: int, host: str, path: str) -> tuple[str, float | None]:
    """("ok", ms) or (reason, None)."""
    why = ""
    for _ in range(3):
        t = transports.make(protocol, ip, port, host, path, 5.0, 1.0)
        try:
            a = await asyncio.wait_for(t.query(KNOWN), 12)
            b = await asyncio.wait_for(t.query(f"rv{secrets.token_hex(8)}.org"), 12) if a.ok else a
        except Exception as e:  # noqa: BLE001
            why = type(e).__name__
            continue
        finally:
            try:
                await asyncio.wait_for(t.close(), 3)
            except Exception:  # noqa: BLE001
                pass
        if not a.ok:
            why = f"{a.error} {a.detail}".strip()[:90]
        elif not (a.parsed and a.parsed.answers):
            why = f"no address for {KNOWN} ({a.parsed.outcome if a.parsed else ''})"
        elif not (b.ok and b.parsed and b.parsed.outcome == "nxdomain"):
            why = f"a missing name gave {b.parsed.outcome if b.ok and b.parsed else b.error}"
        else:
            return "ok", round(b.elapsed_ms or 0, 1)
    return why, None


async def addresses(host: str, family: str) -> list[str]:
    v6 = family == "ipv6"
    out: list[str] = []
    for via in ("1.1.1.1", "8.8.8.8"):
        t = transports.make("doh", via, 443, "cloudflare-dns.com" if via == "1.1.1.1" else "dns.google", "/dns-query", 5.0)
        try:
            r = await t.query(host, "AAAA" if v6 else "A")
            out += [x for x in (r.parsed.answers if r.ok and r.parsed else []) if x not in out]
        except Exception:  # noqa: BLE001
            pass
        finally:
            await t.close()
    return out


async def wanted(family: str, only: set[str]) -> list[dict[str, Any]]:
    rows: dict[tuple, dict[str, Any]] = {}
    names: dict[str, list[str]] = {}

    async def lookup(host: str) -> list[str]:
        if host not in names:
            names[host] = await addresses(host, family)
        return names[host]

    def add(rid: str, protocol: str, ip: str, port: int, host: str, path: str, kind: str) -> None:
        if (":" in ip) == (family == "ipv6"):
            rows.setdefault((protocol, ip, port, host, path), {"id": rid, "protocol": protocol, "ip": ip, "port": port,
                                                               "host": host, "path": path, "listed": kind})

    twin = {"doh": "doh3", "dot": "doq"}
    for r in config.load_defaults().resolvers:
        if r.kind != "public" or only and r.id not in only:
            continue
        for e in r.endpoints:
            for ip in e.ips or await lookup(e.host):
                add(r.id, e.protocol, ip, e.effective_port(), e.host, e.path, "catalog")
        for e in r.endpoints:
            if e.protocol in twin:
                for ip in e.ips or await lookup(e.host):
                    add(r.id, twin[e.protocol], ip, config.DEFAULT_PORTS[twin[e.protocol]], e.host, e.path, "not listed")
    for c in tomllib.loads((ROOT / "tools" / "resolver_candidates.toml").read_text(encoding="utf-8"))["candidate"]:
        if only and c["id"] not in only:
            continue
        ips = list(c.get("ips", []))
        for h in c.get("hosts", []):
            ips += [ip for ip in await lookup(h) if ip not in ips]
        for ip in ips:
            if c.get("plain"):
                add(c["id"], "udp", ip, 53, "", "/dns-query", "candidate")
                add(c["id"], "tcp", ip, 53, "", "/dns-query", "candidate")
            if c.get("dot"):
                add(c["id"], "dot", ip, 853, c["dot"], "/dns-query", "candidate")
                add(c["id"], "doq", ip, 853, c["dot"], "/dns-query", "candidate")
            if c.get("doh"):
                host, _, path = c["doh"].partition("/")
                add(c["id"], "doh", ip, 443, host, "/" + path, "candidate")
                add(c["id"], "doh3", ip, 443, host, "/" + path, "candidate")
    return list(rows.values())


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="")
    ap.add_argument("--family", default="ipv4", choices=("ipv4", "ipv6"))
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    rows = await wanted(a.family, {x for x in a.only.split(",") if x})
    gate = asyncio.Semaphore(12)

    async def one(row: dict[str, Any]) -> None:
        async with gate:
            row["result"], row["ms"] = await ask(row["protocol"], row["ip"], row["port"], row["host"], row["path"])
            row["owner"] = (await networks.asn_of(row["ip"], "8.8.8.8")).as_name

    await asyncio.gather(*(one(r) for r in rows))
    rows.sort(key=lambda r: (r["id"], config.PROTOCOLS.index(r["protocol"]), r["ip"]))
    print("| Resolver | Protocol | Address | Name | Listed | Result | ms | Network of the address |\n| --- | --- | --- | --- | --- | --- | --- | --- |")
    for r in rows:
        print(f"| {r['id']} | {r['protocol']} | {r['ip']} | {r['host']}{r['path'] if r['protocol'] in ('doh', 'doh3') else ''} | "
              f"{r['listed']} | {r['result']} | {r['ms'] if r['ms'] is not None else ''} | {r['owner']} |")
    if a.out:
        Path(a.out).write_text(json.dumps(rows, indent=1), encoding="utf-8")
    bad = [r for r in rows if r["listed"] == "catalog" and r["result"] != "ok"]
    print(f"\n{sum(1 for r in rows if r['result'] == 'ok')} of {len(rows)} answered. {len(bad)} catalog entries did not.")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
