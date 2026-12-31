"""Made-up test results for checking the window's layout and taking screenshots.

The layout check fills the Results, Compare, and Decide views with these, so their tables, bars, and long
names are checked at every size. They are written only when RESOLVENT_SAMPLE_RUNS is set, into the reports
folder of RESOLVENT_HOME (CI uses a separate folder), and every run is named "sample-..." and marked as made
up in its headline. They are never written into a real reports folder by the app itself.
"""

from __future__ import annotations

import json
import random
import time
import zlib
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from resolvent import __version__, analyze, paths, report
from resolvent.plan import METHOD, unit_label

RESOLVERS = [  # id, name, kind, ip, filtering, speed factor, how far its answers point (ms of extra distance)
    ("network-default", "Automatic DNS", "network", "94.140.14.49", "none", 1.00, 0),
    ("cloudflare", "Cloudflare", "public", "1.1.1.1", "none", 0.86, 0),
    ("google", "Google Public DNS", "public", "8.8.8.8", "none", 0.92, 0),
    ("quad9", "Quad9", "public", "9.9.9.9", "security", 1.05, 6),
    ("adguard", "AdGuard DNS (blocks ads)", "public", "94.140.14.14", "ads", 0.95, 0),
    ("cloudflare-security", "Cloudflare for Families (malware)", "public", "1.1.1.2", "security", 0.88, 0),
    ("controld", "Control D free (unfiltered)", "public", "76.76.2.0", "none", 1.10, 4),
    ("dnspod", "Tencent DNSPod", "public", "1.12.12.12", "none", 1.45, 38),
]
PROTOCOLS = [("udp", "UDP", 18.0), ("doh", "DoH", 23.0), ("doh3", "DoH3", 21.0), ("dot", "DoT", 22.0)]
PROVIDER = {"key": "pldt", "label": "PLDT", "asn": "9299", "as_name": "PLDT-AS-AP Philippine Long Distance Telephone Company, PH",
            "shown": "PLDT (AS9299)"}
NETWORK = {"id": "sample-pldt-deco", "name": "PLDT Deco (sample)", "kind": "home", "ssid": "PLDTHOMEFIBR_Deco_5G",
           "provider": PROVIDER}
NAMES = ([f"www.{n}.com" for n in ("facebook", "youtube", "google", "shopee", "lazada", "netflix", "tiktok", "instagram",
                                    "spotify", "twitch", "discord", "reddit", "wikipedia", "microsoft", "apple", "amazon",
                                    "steamcommunity", "roblox", "nintendo", "playstation", "x", "linkedin", "zoom", "canva")]
         + [f"{n}.ph" for n in ("gcash.com", "bdo.com", "bpi.com", "pldthome.com", "smart.com", "globe.com",
                                 "abs-cbn.com", "gma.network", "inquirer.net", "rappler.com")]
         + ["discontinued-promo.example.ph"])
ZONES = ["google.com", "wikipedia.org", "iana.org", "microsoft.com", "amazon.com", "akamai.com"]
SITES = ["fonts.gstatic.com", "assets.nflxext.com", "shopee.ph"]


def _plan_units() -> list[dict[str, Any]]:
    units = []
    for rid, name, kind, ip, filt, _speed, _far in RESOLVERS:
        for proto, _pname, _base in PROTOCOLS:
            if kind == "network" and proto != "udp":
                continue
            port = 8443 if rid == "controld" and proto == "doh3" else {"udp": 53, "dot": 853}.get(proto, 443)
            units.append({"uid": f"{rid}@{ip}/{proto}", "label": unit_label(name, proto, ip, port), "port": port,
                          "resolver_id": rid,
                          "name": name, "operator": name.split(" (")[0].replace(" for Families", ""), "kind": kind,
                          "filtering": filt, "ecs": None, "protocol": proto, "ip": ip,
                          "host": "" if proto == "udp" else f"dns.{rid}.example", "family": 4, "optional": False})
    return units


def _records(rng: random.Random, t0: float, dur: float, peak: bool, units: list[dict[str, Any]]) -> tuple[list, list]:
    """Made-up lookups and monitor records in the format the engine writes (raw.jsonl and probes.jsonl)."""
    info = {r[0]: r for r in RESOLVERS}
    base = {p: b for p, _n, b in PROTOCOLS}
    load = 1.22 if peak else 1.0
    raw: list[dict[str, Any]] = []
    probes: list[dict[str, Any]] = []
    jobs = []
    for u in units:
        jobs += [(u, "popular", q) for q in NAMES for _ in range(3)]
        jobs += [(u, "repeat", NAMES[i % 8]) for i in range(30)]
        jobs += [(u, "uncached", ZONES[i % len(ZONES)]) for i in range(18)]
        if u["protocol"] != "udp":
            jobs += [(u, "fresh", NAMES[i]) for i in range(4)]
        jobs += [(u, "http-dns", s) for s in SITES]
    rng.shuffle(jobs)
    step = dur / max(1, len(jobs))
    for i, (u, kind, q) in enumerate(jobs):
        t = t0 + i * step
        r = info[u["resolver_id"]]
        speed = r[5] * load
        ms = base[u["protocol"]] * speed * rng.lognormvariate(0, 0.28)
        broken = u["resolver_id"] == "dnspod" and u["protocol"] == "doh3" and rng.random() < 0.12
        rec = {"t": round(t, 3), "round": 0, "unit": u["uid"], "kind": kind, "q": q, "qt": "A", "set": "global",
               "zone": "", "ok": True, "ms": round(ms, 2), "outcome": "answer", "ans": [], "ttl": 60}
        if kind == "repeat":
            rec["ms"] = round(ms * 0.45, 2)
        if kind == "fresh":
            rec["ms"] = round(ms * 2.6 + 18, 2)
        if kind == "uncached":
            rec.update(q=f"rv-{rng.getrandbits(40):010x}.{q}", zone=q, outcome="nxdomain", ms=round(ms * 3.1 + 25, 2))
        if kind in ("popular", "repeat", "fresh", "http-dns"):
            if q.startswith("discontinued"):
                rec.update(outcome="nxdomain")
            else:
                far = r[6]
                rec["ans"] = [f"203.0.113.{(zlib.crc32(q.encode()) % 50) + (100 if far > 20 else 0)}"]
        if broken:
            rec.update(ok=False, ms=None, outcome="timeout", ans=[])
        raw.append(rec)
    # the router ping every second, with a few slow moments
    for k in range(int(dur)):
        slow = rng.random() < 0.006
        probes.append({"type": "ping", "t": round(t0 + k, 3), "ms": round(rng.uniform(70, 140) if slow else rng.uniform(2, 4.5), 2)})
    for n in range(50):
        probes.append({"type": "connect", "ip": f"203.0.113.{n}", "ms": round(rng.uniform(5, 9), 2)})
        probes.append({"type": "connect", "ip": f"203.0.113.{n + 100}", "ms": round(rng.uniform(42, 60), 2)})
    for u in units:
        for s in SITES:
            ip = f"203.0.113.{(zlib.crc32(s.encode()) % 50) + (100 if info[u['resolver_id']][6] > 20 else 0)}"
            probes.append({"type": "http", "host": s, "ip": ip, "unit": u["uid"], "ms": round(rng.uniform(30, 45) + (60 if "100" in ip else 0), 1),
                           "status": 200})
    probes.append({"type": "event", "t": t0 + dur * 0.4, "what": "Paused Tencent DNSPod 1.12.12.12 (DoH3)",
                   "detail": "3 or more errors in 30 seconds, more than 5% of its answers. Testing resumes in 60 seconds. "
                             "The DNS provider may limit how many lookups it answers.", "level": "warn"})
    return raw, probes


def write(count: int = 6) -> list[str]:
    """Write sample tests: Standard at peak and off-peak over three days, then one Quick, then one Custom
    (count + 1 tests in all when count >= 6). Each goes through the real analysis, so the window reads every
    field a real test has."""
    from resolvent import config

    cfg = config.load()
    root = paths.reports_dir() / "runs"
    rng = random.Random(7)
    start = datetime(2026, 12, 1, 20, 15)
    made = []
    units = _plan_units()
    plan_profiles = ["standard"] * (count - 1) + ["quick"] + (["custom"] if count >= 6 else [])
    prev_finished = None
    whens = [start + timedelta(days=2, hours=1, minutes=30) if p == "custom"
             else start + timedelta(days=i // 2, hours=0 if i % 2 == 0 else -9) for i, p in enumerate(plan_profiles)]
    for when, profile in sorted(zip(whens, plan_profiles, strict=True)):
        peak = when.hour >= 19
        run_id = f"sample-{when:%Y%m%d-%H%M}-{profile}"
        d = Path(root, run_id)
        d.mkdir(parents=True, exist_ok=True)
        t0 = when.timestamp()
        dur = 300.0 if profile == "quick" else 660.0
        raw, probes = _records(rng, t0, dur, peak, units)
        previous = None
        if prev_finished is not None and prev_finished < t0:
            gap = round((t0 - prev_finished) / 60.0, 1)
            previous = {"run_id": made[-1], "finished": prev_finished, "gap_minutes": gap, "warm": gap < 360}
        meta = {"format": 2, "method": METHOD, "version": __version__, "sample": True, "profile": profile,
                "profile_title": {"standard": "Standard", "quick": "Quick", "custom": "Custom"}[profile],
                "choices": {"protocols": ["udp", "doh", "doh3", "dot"], "family": "ipv4", "budget": "household"},
                "time_of_day": "peak" if peak else "off-peak", "network": NETWORK, "mode": "windows",
                "previous_on_network": previous, "analysis": cfg.analysis,
                "plan": {"units": units, "skipped": [], "steered_sets": ["global"]},
                "result": {"started": t0, "finished": t0 + dur, "stop_reason": "",
                           "disturbed": [[t0 + dur * 0.7, t0 + dur * 0.7 + 4, "the app was paused for 2300 ms (busy PC or sleep)"]],
                           "unit_status": {}},
                "checks": {}}
        (d / "run.json").write_text(json.dumps(meta), encoding="utf-8")
        (d / "raw.jsonl").write_text("\n".join(json.dumps(r) for r in raw) + "\n", encoding="utf-8")
        (d / "probes.jsonl").write_text("\n".join(json.dumps(p) for p in probes) + "\n", encoding="utf-8")
        report.write_all(d, analyze.analyze(d), cfg)     # marked as made up in the headline (meta "sample")
        prev_finished = t0 + dur
        made.append(run_id)
    return made


def _adapter(kind: str, name: str, dns: list[str], dhcp: list[str], manual: bool,
             gateway: str = "192.168.254.1") -> dict[str, Any]:
    return {"index": 7, "guid": "{SAMPLE}", "name": name, "description": name, "if_type": 71 if kind == "wifi" else 6,
            "kind": kind, "up": True, "mac": "", "ipv4": [gateway.rsplit(".", 1)[0] + ".131"], "ipv6": [], "dns": dns,
            "gateways": [gateway], "dhcp": True, "dns_manual": manual, "dns_dhcp": dhcp,
            "dns_encrypted": [], "dns_profile": "", "metric": 25, "speed_mbps": 1200}


def _detected(kind: str, name: str, as_name: str, *, dns: list[str], dhcp: list[str], manual: bool = False,
              net_kind: str = "home", wifi_access: str = "ok",
              gateway: str = "192.168.254.1", hotspot: str = "") -> dict[str, Any]:
    ad = _adapter(kind, "Wi-Fi" if kind == "wifi" else "Ethernet", dns, dhcp, manual, gateway)
    return {
        "snapshot": {"ok": True, "adapter": ad, "adapters": [ad], "ipv4": True, "ipv6": False,
                     "gateway": gateway, "gateway_mac": "", "dns": dns, "network_dns": dhcp or dns,
                     "hotspot": hotspot, "note": ""},
        "network": {"id": "sample-" + name.lower().replace(" ", "-"), "name": name, "kind": net_kind,
                    "adapter": kind, "gateway": gateway, "gateway_mac": "", "dns": dns, "ipv4": True,
                    "ipv6": False, "public4": {"ip": "", "asn": "9299", "as_name": as_name, "country": "PH"},
                    "public6": {"ip": "", "asn": "", "as_name": "", "country": ""},
                    "known": True, "peak_hours": [19, 23], "hotspot": hotspot, "windows_name": "",
                    "cloudflare_site": "MNL"},
        "wifi": {"present": kind == "wifi", "access": wifi_access, "interface": "Wi-Fi",
                 "ssid": "PLDTHOMEFIBR_Deco_5G_with_a_rather_long_name" if wifi_access == "ok" else "",
                 "bssid": "", "signal_quality": 86 if wifi_access == "ok" else None,
                 "rssi_dbm": -52 if wifi_access == "ok" else None, "channel": 149 if wifi_access == "ok" else None,
                 "band": "5 GHz" if wifi_access == "ok" else "", "phy": "802.11ax", "rx_mbps": 1201, "tx_mbps": 1201,
                 "detail": "" if wifi_access == "ok" else "Windows needs location access to show Wi-Fi details."},
    }


def networks() -> list[tuple[str, dict[str, Any]]]:
    """Network details for the Test page, covering every card: typed-in DNS, Wi-Fi details or the location
    prompt, a long provider name, mobile data and a cable connection."""
    pldt = "PLDT-AS-AP Philippine Long Distance Telephone Company, PH"
    return [
        ("wifi-typed-dns", _detected("wifi", "PLDT Deco (sample)", pldt, dns=["8.8.4.4", "1.1.1.1"],
                                     dhcp=["94.140.14.49", "94.140.14.59"], manual=True)),
        ("wifi-no-location", _detected("wifi", "PLDT Deco (sample)", pldt, dns=["94.140.14.49", "94.140.14.59"],
                                       dhcp=["94.140.14.49", "94.140.14.59"], wifi_access="denied")),
        ("mobile", _detected("wifi", "iPhone hotspot (sample)", "GLOBE-TELECOM-AS Globe Telecoms, PH",
                             dns=["172.20.10.1"], dhcp=["172.20.10.1"], net_kind="mobile",
                             gateway="172.20.10.1", hotspot="iPhone hotspot")),
        ("cable", _detected("ethernet", "Converge (sample)",
                             "CONVERGE-AS Converge ICT Solutions Inc., PH", dns=["192.168.254.1"],
                             dhcp=["192.168.254.1"])),
    ]


def router_states() -> list[tuple[str, dict[str, Any]]]:
    """States of the hidden section, as router/section.py gives them, with made-up values."""
    now = time.time()
    facts = {"model": "GL.iNet GL-MT6000", "system": "OpenWrt 24.10.8 r29233-443ec4032a", "adguard": "0.107.78", "smartdns": "1.2026.08.05-1",
             "download": "340000", "upload": "300000", "upstreams": [
                 {"name": "AdGuard_Unfiltered", "ip": "203.0.113.140", "host": "unfiltered.adguard-dns.example.com", "path": "/dns-query"},
                 {"name": "Google", "ip": "203.0.113.4", "host": "dns.example.net", "path": "/dns-query"}]}
    full = {"open": True, "set_up": True, "here": True, "host": "192.168.254.1", "fingerprints": ["SHA256:" + "aB3+" * 10 + "x/w"],
            "user": "root", "adguard_user": "admin", "kept": True, "note": "", "ready": True, "ask_password": False, "facts": facts,
            "modem": ["4:28", "4:40"], "findings": [{"level": "ok", "text": "The router is ready. SmartDNS uses 2 servers."}],
            "barred": {"dot": "This network refuses DoT on TCP port 853.", "doq": "This network refuses DoQ on UDP port 853."},
            "schedule": [{"label": "The router changes its speed limit", "kind": "speed", "from": now + 9000, "to": now + 9480},
                         {"label": "The modem's power is cut", "kind": "modem", "from": now + 52000, "to": now + 52720}]}
    trouble = dict(full, ready=False, kept=False, ask_password=True,
                   note="The password store of this PC cannot be used (NoKeyringError). The passwords stay until Resolvent closes.",
                   findings=[{"level": "stop", "text": "Another device answers at this address. Its key is SHA256:" + "aB3+" * 10
                              + "x/w. No password was sent."}, {"level": "info", "text": "The servers of SmartDNS changed since the last check. The test uses the new ones."}])
    return [("setup", dict(full, set_up=False, facts=None, findings=[])), ("ready", full), ("trouble", trouble)]
