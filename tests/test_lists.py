"""The built-in lists: nothing doubled, every address well formed, and the promises of docs/decisions.md kept."""

from __future__ import annotations

import ipaddress
import re
from pathlib import Path

import pytest

from resolvent import config, identity
from resolvent.config import PROTOCOLS

CFG = config.load_defaults()
ROOT = Path(__file__).resolve().parent.parent


def test_every_list_is_on_except_legacy_and_no_name_is_in_two_lists():
    assert [s.id for s in CFG.domain_sets.values() if not s.default] == ["legacy"]
    seen: dict[str, str] = {}
    for s in CFG.domain_sets.values():
        assert s.description.endswith("."), s.id
        for n in s.names:
            assert n not in seen, f"{n} is in {seen[n]} and {s.id}"
            assert re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z][a-z0-9-]*[a-z0-9]", n), n
            seen[n] = s.id
    assert {"ph-services", "ph-popular", "asia-popular", "global", "gambling", "app-backends"} <= set(CFG.domain_sets)


def test_every_address_of_the_catalog_is_public_and_listed_once_per_protocol():
    owner: dict[str, str] = {}
    for r in CFG.resolvers:
        assert len({e.protocol for e in r.endpoints}) == len(r.endpoints), f"{r.id} lists a protocol twice"
        for e in r.endpoints:
            assert e.protocol in PROTOCOLS and len(set(e.ips)) == len(e.ips), r.id
            if e.protocol in config.ENCRYPTED:
                assert e.host and not re.fullmatch(r"[\d.:]+", e.host), f"{r.id} {e.protocol} has no name for its certificate"
            assert e.optional == (e.protocol in ("doh3", "doq")), f"{r.id} {e.protocol}"
            for ip in e.ips:
                assert ipaddress.ip_address(ip).is_global, ip
                assert owner.setdefault(ip, r.id) == r.id, f"{ip} is in {owner[ip]} and {r.id}"


def test_the_sources_page_names_every_public_resolver():
    text = (ROOT / "docs" / "resolver-sources.md").read_text(encoding="utf-8")
    missing = [r.id for r in CFG.resolvers if f"`{r.id}`" not in text]
    assert not missing


@pytest.mark.parametrize("system, name, protocols", [("Windows", "This PC (Windows DNS settings)", ["udp", "doh"]),
                                                     ("Linux", "This PC (network settings)", ["udp", "dot"])])
def test_the_entry_for_this_pc_fits_the_system(monkeypatch, system, name, protocols):
    monkeypatch.setattr(identity, "SYSTEM", system)
    dev = next(d for d in config.load_defaults().devices if d.id == "windows-pc")
    assert (dev.name, dev.protocols) == (name, protocols)
