"""Look up every name of the built-in domain lists with four large resolvers, and list the names that no longer work.

    python tools/verify_domains.py [--out names.json]

A name without an address at all four counts as gone and gives exit code 1. The list "legacy" is only reported, because it
holds old websites on purpose. The workflow .github/workflows/lists.yml runs this.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from resolvent import config, transports  # noqa: E402

VIA = {"1.1.1.1": "Cloudflare", "8.8.8.8": "Google", "9.9.9.10": "Quad9 unfiltered", "94.140.14.140": "AdGuard unfiltered"}


async def look_up(name: str, ip: str) -> str:
    said = "no answer"
    for _ in range(3):
        t = transports.make("udp", ip, 53, "", "/dns-query", 4.0, 1.0)
        try:
            r = await t.query(name)
        except Exception as e:  # noqa: BLE001
            said = type(e).__name__
            continue
        finally:
            await t.close()
        if r.ok and r.parsed:
            return f"{len(r.parsed.answers)} addresses" if r.parsed.answers else str(r.parsed.outcome)
        said = str(r.error)
    return said


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="")
    out = ap.parse_args().out
    gate = asyncio.Semaphore(20)
    rows = [{"list": s.id, "name": n} for s in config.load_defaults().domain_sets.values() for n in s.names]

    async def one(row: dict) -> None:
        async with gate:
            row["said"] = {VIA[ip]: await look_up(row["name"], ip) for ip in VIA}

    await asyncio.gather(*(one(r) for r in rows))
    bad = 0
    for r in rows:
        r["works"] = any(v.endswith("addresses") for v in r["said"].values())
        if not r["works"] or not all(v.endswith("addresses") for v in r["said"].values()):
            print(f"{'GONE  ' if not r['works'] else 'PARTLY'} {r['list']:14} {r['name']:44} {r['said']}")
            bad += not r["works"] and r["list"] != "legacy"
    if out:
        Path(out).write_text(json.dumps(rows, indent=1), encoding="utf-8")
    print(f"{sum(r['works'] for r in rows)} of {len(rows)} names have an address. {bad} outside 'legacy' do not.")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
