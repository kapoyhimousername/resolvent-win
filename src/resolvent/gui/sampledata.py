"""Made-up test results for checking the window's layout and taking screenshots.

The layout check fills the Results, Compare, and Decide views with these, so their tables, bars, and long
names are checked at every size. They are written only when RESOLVENT_SAMPLE_RUNS is set, into the reports
folder of RESOLVENT_HOME (CI uses a separate folder), and every run is named "sample-..." and marked as made
up in its headline. They are never written into a real reports folder by the app itself.
"""

from __future__ import annotations

import json
import random
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from resolvent import __version__, analyze, paths, report

RESOLVERS = [
    ("network", "This network's DNS", "network", "94.140.14.49"),
    ("cloudflare", "Cloudflare", "public", "1.1.1.1"),
    ("google", "Google Public DNS", "public", "8.8.8.8"),
    ("quad9", "Quad9 (9.9.9.9)", "public", "9.9.9.9"),
    ("adguard", "AdGuard DNS (blocks ads)", "public", "94.140.14.14"),
    ("cloudflare-families", "Cloudflare for Families (malware)", "public", "1.1.1.2"),
    ("controld", "Control D free (unfiltered)", "public", "76.76.2.0"),
    ("dnspod", "Tencent DNSPod", "public", "1.12.12.12"),
]
PROTOCOLS = [("udp", "UDP"), ("doh", "DoH"), ("doh3", "DoH3"), ("dot", "DoT")]
NETWORK = {"id": "sample-pldt-deco", "name": "PLDT Deco (sample)", "kind": "home"}


def _units(rng: random.Random, peak: bool) -> list[dict[str, Any]]:
    units: list[dict[str, Any]] = []
    for rid, name, kind, ip in RESOLVERS:
        for proto, pname in PROTOCOLS:
            if kind == "network" and proto != "udp":
                continue
            base = {"udp": 18, "doh": 26, "doh3": 22, "dot": 24}[proto] + (8 if rid == "dnspod" else 0)
            score = round(base * rng.uniform(0.8, 1.5) * (1.25 if peak else 1.0), 1)
            failed = rid == "dnspod" and proto == "doh3"
            port = " port 8443" if rid == "controld" and proto == "doh3" else ""
            # Every field a real test has (the same serializer), so the window and the reports read sample
            # tests exactly as they read real ones.
            full = report.unit_dict(analyze.UnitResult(
                uid=f"{rid}@{ip}/{proto}", label=f"{name} [{pname} {ip}{port}]", resolver_id=rid, name=name,
                operator=name, kind=kind, filtering="", ecs=None, protocol=proto, ip=ip, host=""))
            sent = 600
            success = 0.91 if failed else round(rng.uniform(0.995, 1.0), 4)
            full.update({
                "eligible": not failed,
                "why_not": "reliability too low: 91.0% answered correctly, below 98%" if failed else "",
                "score": None if failed else score,
                "score_ci": [None, None] if failed else [round(score * 0.9, 1), round(score * 1.12, 1)],
                "everyday": None if failed else round(score * 0.92, 1),
                "everyday_ci": [None, None] if failed else [round(score * 0.84, 1), round(score * 1.02, 1)],
                "expected": None if failed else round(score * 0.95, 1),
                "success": success, "success_lo": round(success - 0.004, 4), "sent": sent,
                "correct": round(sent * success), "failures": sent - round(sent * success),
                "popular_p50": None if failed else round(score * 0.7, 1),
                "popular_p90": None if failed else round(score * 1.6, 1),
            })
            units.append(full)
    ranked = sorted((u for u in units if u["eligible"]), key=lambda u: u["score"])
    best_hi = ranked[0]["score_ci"][1]
    for i, u in enumerate(ranked, 1):
        u["rank"] = i
        u["tied_best"] = u["score_ci"][0] <= best_hi
    for u in units:
        u.setdefault("rank", None)
        u.setdefault("tied_best", False)
    return units


def write(count: int = 6) -> list[str]:
    """Write `count` sample runs (Standard at peak and off-peak over three days, plus one Quick)."""
    root = paths.reports_dir() / "runs"
    rng = random.Random(7)
    start = datetime(2026, 12, 1, 20, 15)
    made = []
    for i in range(count):
        when = start + timedelta(days=i // 2, hours=0 if i % 2 == 0 else -9)
        peak = i % 2 == 0
        profile = "quick" if i == count - 1 else "standard"
        run_id = f"sample-{when:%Y%m%d-%H%M}-{profile}"
        d = Path(root, run_id)
        d.mkdir(parents=True, exist_ok=True)
        units = _units(rng, peak)
        best = next(u for u in units if u["rank"] == 1)
        summary = {
            "analyzed_by": __version__, "format": 2, "run_id": run_id, "started": when.timestamp(),
            "finished": when.timestamp() + 660, "stop_reason": "", "profile": profile,
            "profile_title": profile.title(), "time_of_day": "peak" if peak else "off-peak", "network": NETWORK,
            "mode": "home",
            "local": {"ping_available": True, "ping_usual_ms": 3.0, "spikes": rng.randint(0, 4), "unstable": False},
            "units": units,
            "headline": [f"Made-up sample results for checking the window. Best single server: {best['label']}, "
                         f"score {best['score']} ms per everyday lookup."],
            "devices": [{"device_id": "windows-pc", "name": "This PC (Windows DNS settings)",
                         "verdict": f"Use: {best['label']}",
                         "lines": [f"primary: {best['label']}, score {best['score']} ms (tied with the best)",
                                   "secondary: Google Public DNS [UDP 8.8.8.8], from a different company"],
                         "same_company": {"company": best["name"], "verdict": f"Use: {best['label']} + a second address",
                                          "lines": [f"primary: {best['label']}", "secondary: the same company's second address"]}}],
            "events": [], "skipped": [], "checks": {},
        }
        (d / "run.json").write_text(json.dumps({"run_id": run_id, "sample": True}), encoding="utf-8")
        (d / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
        made.append(run_id)
    return made


def _adapter(kind: str, name: str, dns: list[str], dhcp: list[str], manual: bool,
             gateway: str = "192.168.254.1") -> dict[str, Any]:
    return {"index": 7, "guid": "{SAMPLE}", "name": name, "description": name, "if_type": 71 if kind == "wifi" else 6,
            "kind": kind, "up": True, "mac": "", "ipv4": [gateway.rsplit(".", 1)[0] + ".131"], "ipv6": [], "dns": dns,
            "gateways": [gateway], "dhcp": True, "dns_manual": manual, "dns_dhcp": dhcp,
            "dns_encrypted": [], "dns_profile": "", "metric": 25, "speed_mbps": 1200}


def _detected(kind: str, name: str, as_name: str, *, dns: list[str], dhcp: list[str], manual: bool = False,
              locked: bool = False, net_kind: str = "home", wifi_access: str = "ok",
              gateway: str = "192.168.254.1", hotspot: str = "") -> dict[str, Any]:
    ad = _adapter(kind, "Wi-Fi" if kind == "wifi" else "Ethernet", dns, dhcp, manual, gateway)
    return {
        "snapshot": {"ok": True, "adapter": ad, "adapters": [ad], "ipv4": True, "ipv6": False,
                     "gateway": gateway, "gateway_mac": "", "dns": dns, "network_dns": dhcp or dns,
                     "hotspot": hotspot, "note": ""},
        "network": {"id": "sample-" + name.lower().replace(" ", "-"), "name": name, "kind": net_kind,
                    "adapter": kind, "gateway": gateway, "gateway_mac": "", "dns": dns, "ipv4": True,
                    "ipv6": False, "public4": {"ip": "", "asn": "9299", "as_name": as_name, "country": "PH"},
                    "public6": {"ip": "", "asn": "", "as_name": "", "country": ""}, "locked": locked,
                    "lock_reason": "This is the Converge and Flint 2 network, where testing is turned off." if locked else "",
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
    prompt, a long provider name, mobile data, and the locked Converge and Flint 2 network."""
    pldt = "PLDT-AS-AP Philippine Long Distance Telephone Company, PH"
    return [
        ("wifi-typed-dns", _detected("wifi", "PLDT Deco (sample)", pldt, dns=["8.8.4.4", "1.1.1.1"],
                                     dhcp=["94.140.14.49", "94.140.14.59"], manual=True)),
        ("wifi-no-location", _detected("wifi", "PLDT Deco (sample)", pldt, dns=["94.140.14.49", "94.140.14.59"],
                                       dhcp=["94.140.14.49", "94.140.14.59"], wifi_access="denied")),
        ("mobile", _detected("wifi", "iPhone hotspot (sample)", "GLOBE-TELECOM-AS Globe Telecoms, PH",
                             dns=["172.20.10.1"], dhcp=["172.20.10.1"], net_kind="mobile",
                             gateway="172.20.10.1", hotspot="iPhone hotspot")),
        ("locked", _detected("ethernet", "Converge and Flint 2 (sample)",
                             "CONVERGE-AS Converge ICT Solutions Inc., PH", dns=["192.168.254.1"],
                             dhcp=["192.168.254.1"], locked=True)),
    ]
