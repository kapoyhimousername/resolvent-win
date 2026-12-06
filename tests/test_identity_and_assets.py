"""Identity values agree everywhere, and the shipped icon and images are what the plan requires."""

from __future__ import annotations

import re
import struct
import tomllib

import numpy as np
from PIL import Image

import resolvent
from resolvent import identity
from tests.conftest import ROOT

ICO_SIZES = [16, 20, 24, 32, 40, 48, 64, 96, 256]


def test_versions_agree():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    assert project["version"] == identity.VERSION == resolvent.__version__
    assert identity.VERSION_TUPLE[:3] == tuple(int(p) for p in identity.VERSION.split("."))


def test_fixed_ids_have_the_right_form():
    assert identity.AUMID == "VinceRetutal.Resolvent"
    assert re.fullmatch(r"\{[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\}",
                        identity.INSTALLER_APP_ID)


def test_installer_uses_the_same_identity():
    iss = (ROOT / "installer" / "resolvent.iss").read_text()
    assert identity.INSTALLER_APP_ID.replace("{", "{{") in iss
    assert identity.AUMID in iss
    assert f'#define AppPublisher "{identity.PUBLISHER}"' in iss


def test_ico_has_all_sizes_with_transparency():
    data = (ROOT / "assets" / "icons" / "Resolvent.ico").read_bytes()
    _, kind, count = struct.unpack_from("<HHH", data, 0)
    assert kind == 1 and count == len(ICO_SIZES)
    sizes = []
    for i in range(count):
        w, _h, _c, _r, planes, bpp, size, offset = struct.unpack_from("<BBBBHHII", data, 6 + 16 * i)
        assert planes == 1 and bpp == 32 and offset + size <= len(data)
        sizes.append(w or 256)
    assert sorted(sizes) == ICO_SIZES
    with Image.open(ROOT / "assets" / "icons" / "Resolvent.ico") as ico:
        for s in ICO_SIZES:
            ico.size = (s, s)
            alpha = np.asarray(ico.convert("RGBA"))[:, :, 3]
            assert alpha.min() == 0, f"{s} px has no transparent corner"


def test_png_icons_have_their_sizes():
    for s in ICO_SIZES + [512, 1024]:
        with Image.open(ROOT / "assets" / "icons" / "png" / f"resolvent-{s}.png") as im:
            assert im.size == (s, s) and im.mode == "RGBA"


def test_about_banner_corner_matches_the_icon():
    """The banner's corner radius is 21.8% of its width, like the icon tile (within 1.5 points)."""
    with Image.open(ROOT / "assets" / "brand" / "about-banner.png") as im:
        alpha = np.asarray(im.convert("RGBA"))[:, :, 3]
    width = alpha.shape[1]
    # Along the 45-degree diagonal, a rounded corner of radius r starts at r * (1 - 1/sqrt(2)).
    diagonal = next(d for d in range(width // 2) if alpha[d, d] > 128)
    radius = diagonal / (1 - 2 ** -0.5)
    ratio = radius / width
    assert 0.203 <= ratio <= 0.233, ratio
    assert alpha[alpha.shape[0] // 2, 0] > 200  # the side edge is solid
