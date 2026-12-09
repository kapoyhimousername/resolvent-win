"""Internet providers as families of networks (autonomous systems, ASNs).

A home on DHCP and carrier-grade NAT gets its public address from whichever of its provider's own networks
the provider picks that day: a PLDT line shows up as PLDT (AS9299) one day and as Smart Broadband (AS10139,
also PLDT's) the next. Everything that asks "is this the same provider" asks it of the family, never of the
exact network number, so tests on one line are never taken for tests on two providers.

The families list only networks each company registered itself (from the registries, December 2026). They
are not taken from routing sets such as AS-PLDT, which also list the customers a provider carries (Converge's
AS17639 is in AS-PLDT). A network number that is not listed is its own family, named after its registered
owner, and works the same way.

Sources: bgp.tools, bgpview.io, bgp.he.net, ipinfo.io, whois.ipip.net, Wikipedia (Globe Telecom and DITO
infoboxes, which give their ASNs).
"""
from __future__ import annotations

import re
from dataclasses import dataclass

FAMILIES: dict[str, tuple[str, frozenset[str]]] = {
    # key: (label, ASNs)
    "pldt": ("PLDT", frozenset({
        "9299",     # IPG-AS-AP, Philippine Long Distance Telephone Co.
        "10139",    # SMARTBRO-PH-AP, Smart Broadband, Inc. (PLDT)
        "7629",     # EPLDT-AS-AP, ePLDT, now VITRO Inc. (PLDT)
        "17796",    # PLDT-IP-VPN-AP
        "18114",    # SUBICTEL-AS-AP, PLDT Subic Telecom
        "18396",    # PHILCOMCORP-MND-AS-AP, PLDT-PhilCom
        "23988",    # PLDTGLOBAL-AS-AP, PLDT Global Corporation
    })),
    "globe": ("Globe", frozenset({
        "4775",     # GLOBE-TELECOM-AS, Globe's primary ASN
        "132199",   # GLOBE-MOBILE-5TH-GEN-AS, Globe's secondary ASN
        "6648",     # BAYAN-TELECOMMUNICATIONS, BayanTel (a Globe subsidiary)
    })),
    "converge": ("Converge", frozenset({
        "17639",    # CONVERGE-AS, Converge ICT Solutions
        "56207",    # COMCLARK-PH, ComClark Network & Technology (Converge's parent company)
        "7544",     # COMCLARK-IXG
    })),
    "sky": ("Sky", frozenset({
        "23944", "17970", "6163", "24306", "59348",   # SKYBroadband / Skycable Corporation
        "45622",    # SkyBroadband Provincial Network
    })),
    "dito": ("DITO", frozenset({
        "139831",   # DTC-AS-AP, DITO Telecommunity
    })),
}

_BY_ASN = {asn: key for key, (_, asns) in FAMILIES.items() for asn in asns}


@dataclass(frozen=True)
class Provider:
    key: str        # "pldt", or "asn:12345" for a network number that is not listed
    label: str      # "PLDT", or the registered owner's name
    asn: str        # the network number seen this time
    as_name: str    # its registered name this time ("SMARTBRO-PH-AP - Smart Broadband, Inc.")

    def to_dict(self) -> dict[str, str]:
        return {"key": self.key, "label": self.label, "asn": self.asn, "as_name": self.as_name,
                "shown": self.shown()}

    def shown(self) -> str:
        """'PLDT (AS10139, Smart Broadband, Inc.)': the family, then the network used this time."""
        if not self.key:
            return ""
        owner = owner_name(self.as_name)
        if self.key.startswith("asn:"):
            return f"{self.label} (AS{self.asn})"
        return f"{self.label} (AS{self.asn}{', ' + owner if owner else ''})"


def owner_name(as_name: str) -> str:
    """'SMARTBRO-PH-AP - Smart Broadband, Inc., PH' -> 'Smart Broadband, Inc.'. Team Cymru names start with
    the network's handle (capitals, digits and hyphens) and end with the country after a comma."""
    name = as_name.strip()
    name = re.sub(r",\s*[A-Z]{2}$", "", name)
    name = re.sub(r"^[A-Z0-9][A-Z0-9-]*[A-Z0-9](\s+-\s+|\s+)(?=\S)", "", name) if re.search(r"[a-z]", name) else name
    return name.strip() or as_name.strip()


def of(asn: str, as_name: str = "") -> Provider:
    """The family a network number belongs to. Empty when the provider is not known (the lookup failed)."""
    asn = (asn or "").strip().removeprefix("AS")
    if not asn:
        return Provider("", "", "", "")
    key = _BY_ASN.get(asn)
    if key:
        return Provider(key, FAMILIES[key][0], asn, as_name)
    return Provider(f"asn:{asn}", owner_name(as_name) or f"AS{asn}", asn, as_name)


def same(a: str, b: str) -> bool:
    """Whether two network numbers belong to one provider. Unknown on either side is not a match."""
    pa, pb = of(a), of(b)
    return bool(pa.key) and pa.key == pb.key
