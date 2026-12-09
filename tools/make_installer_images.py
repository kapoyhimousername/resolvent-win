"""Make the installer's wizard images from the brand images (requirement R28).

The large image (left side of the first and last pages) shows the complete logo on the app's dark canvas.
The small image (top right of the other pages) is the app icon. Inno Setup 6.5 and later takes PNG files
and picks the one that best fits the image area at the current display scaling, so each image is made at
the sizes Inno Setup's help lists for 100% to 250% (Inno Setup 6.6 and later).

Run it after changing a brand image: python tools/make_installer_images.py
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "installer"
LARGE = [(202, 386), (269, 515), (336, 643), (403, 772), (430, 824), (498, 953), (534, 1022)]
SMALL = [58, 77, 97, 116, 124, 143, 159]
CANVAS = (11, 18, 32)        # theme "win" color in dark mode, #0b1220


def large(w: int, h: int) -> Image.Image:
    logo = Image.open(ROOT / "assets" / "brand" / "source" / "resolvent-complete-2048.png").convert("RGBA")
    img = Image.new("RGBA", (w, h), CANVAS + (255,))
    # a soft vertical glow behind the logo, in the accent blue at low strength
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    for y in range(h):
        a = int(40 * max(0.0, 1 - abs(y - h * 0.42) / (h * 0.5)))
        for x in range(w):
            glow.putpixel((x, y), (40, 110, 220, a))
    img = Image.alpha_composite(img, glow)
    side = int(w * 0.88)
    logo = logo.resize((side, side), Image.LANCZOS)
    img.alpha_composite(logo, ((w - side) // 2, int(h * 0.42 - side / 2)))
    return img.convert("RGB")


def small(s: int) -> Image.Image:
    icon = Image.open(ROOT / "assets" / "icons" / "png" / "resolvent-1024.png").convert("RGBA")
    return icon.resize((s, s), Image.LANCZOS)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for w, h in LARGE:
        large(w, h).save(OUT / f"wizard-{w}x{h}.png", optimize=True)
    for s in SMALL:
        small(s).save(OUT / f"wizard-small-{s}.png", optimize=True)
    print(f"wrote {len(LARGE) + len(SMALL)} images to {OUT}")


if __name__ == "__main__":
    main()
