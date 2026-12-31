"""Print what the network checks of netcheck.py see on this line: the raw answers, not only the verdict.

    python tools/check_network.py [ipv4|ipv6]

For a report that the redirect check is wrong on some network. It sends about 40 lookups and changes nothing.
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from resolvent import netcheck  # noqa: E402


async def main() -> None:
    family = sys.argv[1] if len(sys.argv) > 1 else "ipv4"
    for ip in netcheck.NOWHERE[family]:
        r = await netcheck._udp_ask(ip, "example.com")
        print(f"{ip:24} example.com      {'no answer, as it should be' if r is None else r.to_text()!r}")
    servers = [ip for ip, _ in netcheck.IDENTITY[family]] + [ips[family == 'ipv6'] for ips in (netcheck._GG, netcheck._AG)]
    for ip in servers:
        for name in ("id.server", "hostname.bind", "version.bind"):
            r = await netcheck._udp_ask(ip, name, "TXT", "CH")
            print(f"{ip:24} CH {name:14} {'no answer' if r is None else (netcheck.dns.rcode.to_text(r.rcode()), netcheck._txt(r))}")
    print("verdict:", await netcheck.redirect(family))
    print(json.dumps((await netcheck.examine(netcheck.REFERENCES, family)).to_dict(), indent=1))


if __name__ == "__main__":
    asyncio.run(main())
