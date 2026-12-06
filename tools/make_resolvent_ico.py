"""
make_resolvent_ico.py  -  Resolvent icon builder (Windows, Python 3.9+)
by Vince Retutal

Turns one square, transparent PNG master (2048 x 2048 recommended) into:
  <out>/Resolvent.ico        one multi-size icon: 16, 20, 24, 32, 40, 48, 64, 96, 256
  <out>/png/resolvent-N.png  the same sizes as PNG files, plus 512 and 1024 (for the app's own UI)
  <out>/preview.png          every size at 1:1 and 4x zoom, on light and dark backgrounds

Small sizes are tuned automatically:
  - the artwork is trimmed to its visible edge so tiny icons use every pixel
  - faint glow and haze at the edge is removed (it turns into grey fuzz at 16 px)
  - 16 to 32 px get a light contrast lift and sharpening, 40 to 64 px a gentler one

Hand-made overrides: put a file named <master-name>-16.png (or -20, -24, -32, any size in the
list) next to the master. If it is exactly that size and has transparency, it is used as-is
instead of the automatic version.

Usage:
  py make_resolvent_ico.py Resolvent-2048.png
  py make_resolvent_ico.py Resolvent-2048.png --out C:\\path\\to\\folder

Needs:  py -m pip install --upgrade pillow numpy
"""

import argparse
import io
import struct
import sys
from pathlib import Path

try:
    import numpy as np
    from PIL import Image, ImageDraw, ImageEnhance, ImageFilter
except ImportError:
    sys.exit("Missing packages. Run:  py -m pip install --upgrade pillow numpy")

ICO_SIZES = [16, 20, 24, 32, 40, 48, 64, 96, 256]
EXTRA_PNG_SIZES = [512, 1024]
ALPHA_VISIBLE = 10          # alpha above this counts as visible artwork when trimming

# Per-size tuning: (trim margin in px, unsharp radius, unsharp percent, contrast, saturation, alpha floor, alpha ceiling)
TUNING = {
    16:  (0, 0.50, 120, 1.10, 1.10, 28, 228),
    20:  (0, 0.55, 110, 1.08, 1.08, 26, 230),
    24:  (0, 0.60, 100, 1.08, 1.08, 24, 232),
    32:  (0, 0.70,  80, 1.06, 1.06, 20, 236),
    40:  (1, 0.80,  60, 1.04, 1.04, 14, 245),
    48:  (1, 0.80,  50, 1.03, 1.03, 12, 248),
    64:  (1, 0.90,  40, 1.02, 1.02, 10, 250),
}
LARGE = (None, 0.0, 0, 1.0, 1.0, 0, 255)   # 96 px and up: plain high-quality downscale, 2% margin


def fail(msg):
    sys.exit("ERROR: " + msg)


def load_master(path: Path) -> Image.Image:
    if not path.is_file():
        fail(f"file not found: {path}")
    try:
        im = Image.open(path)
        im.load()
    except Exception as e:
        fail(f"cannot open {path.name} as an image ({e})")
    if im.format != "PNG":
        print(f"WARNING: {path.name} is {im.format}, not PNG. Continuing.")
    w, h = im.size
    if w != h:
        fail(f"the master must be square, but it is {w} x {h}")
    if w < 256:
        fail(f"the master is {w} x {h}. It must be at least 256 x 256 (2048 x 2048 recommended)")
    if w != 2048:
        print(f"NOTE: the master is {w} x {h}. 2048 x 2048 is recommended, continuing anyway.")
    im = im.convert("RGBA")
    a = np.asarray(im)[:, :, 3]
    if a.min() == 255:
        print("WARNING: the master has no transparent pixels. The corners will show its background colour.")
    return im


def content_box(im: Image.Image):
    """Square box around the visible artwork, centred, inside the image."""
    a = np.asarray(im)[:, :, 3]
    ys, xs = np.where(a > ALPHA_VISIBLE)
    if len(xs) == 0:
        fail("the master is fully transparent")
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    side = max(x1 - x0, y1 - y0)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    W = im.size[0]
    side = min(side, W)
    left = int(round(min(max(cx - side / 2, 0), W - side)))
    top = int(round(min(max(cy - side / 2, 0), W - side)))
    return left, top, left + side, top + side


def bleed_colour(im: Image.Image) -> Image.Image:
    """Fill fully transparent pixels with nearby colour so sharpening never pulls dark fringes in."""
    arr = np.asarray(im).astype(np.float32)
    rgb, a = arr[:, :, :3], arr[:, :, 3:4] / 255.0
    pm = Image.fromarray(np.clip(rgb * a, 0, 255).astype(np.uint8), "RGB").filter(ImageFilter.GaussianBlur(2))
    aa = Image.fromarray((a[:, :, 0] * 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(2))
    pm_a = np.asarray(pm).astype(np.float32)
    aa_a = np.asarray(aa).astype(np.float32)[:, :, None] / 255.0
    bled = np.where(aa_a > 0.001, pm_a / np.maximum(aa_a, 0.001), 0)
    out_rgb = np.where(a > 0, rgb, bled)
    return Image.fromarray(np.dstack([np.clip(out_rgb, 0, 255), arr[:, :, 3]]).astype(np.uint8), "RGBA")


def render_size(master: Image.Image, box, size: int) -> Image.Image:
    margin, radius, percent, contrast, saturation, a_floor, a_ceil = TUNING.get(size, LARGE)
    if margin is None:
        margin = round(size * 0.02)
    inner = size - 2 * margin
    art = master.crop(box)
    # Pillow premultiplies alpha internally for RGBA resizes, so edges stay clean.
    art = art.resize((inner, inner), Image.LANCZOS, reducing_gap=3.0)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.paste(art, (margin, margin))
    im = canvas

    if radius > 0 or contrast != 1.0 or saturation != 1.0:
        im = bleed_colour(im)
        r, g, b, a = im.split()
        rgb = Image.merge("RGB", (r, g, b))
        if contrast != 1.0:
            rgb = ImageEnhance.Contrast(rgb).enhance(contrast)
        if saturation != 1.0:
            rgb = ImageEnhance.Color(rgb).enhance(saturation)
        if radius > 0:
            rgb = rgb.filter(ImageFilter.UnsharpMask(radius=radius, percent=percent, threshold=0))
        im = Image.merge("RGBA", (*rgb.split(), a))

    if a_floor > 0 or a_ceil < 255:
        arr = np.asarray(im).copy()
        alpha = arr[:, :, 3].astype(np.float32)
        alpha = np.where(alpha <= a_floor, 0, alpha)
        alpha = np.where(alpha >= a_ceil, 255, alpha)
        arr[:, :, 3] = alpha.astype(np.uint8)
        arr[arr[:, :, 3] == 0, :3] = 0
        im = Image.fromarray(arr, "RGBA")
    return im


def load_override(master_path: Path, size: int):
    p = master_path.with_name(f"{master_path.stem}-{size}.png")
    if not p.is_file():
        return None
    im = Image.open(p)
    im.load()
    if im.size != (size, size):
        print(f"WARNING: {p.name} is {im.size[0]} x {im.size[1]}, not {size} x {size}. Ignored, using automatic.")
        return None
    im = im.convert("RGBA")
    if np.asarray(im)[:, :, 3].min() == 255:
        print(f"WARNING: {p.name} has no transparency. Ignored, using automatic.")
        return None
    print(f"  {size:>4} px: using your hand-made {p.name}")
    return im


def bmp_entry(im: Image.Image) -> bytes:
    """32-bit BGRA DIB with AND mask, the classic format every Windows version reads for small sizes."""
    w, h = im.size
    arr = np.asarray(im)
    bgra = arr[:, :, [2, 1, 0, 3]][::-1]            # bottom-up rows, BGRA
    xor = bgra.tobytes()
    row_bytes = ((w + 31) // 32) * 4
    mask_rows = []
    for y in range(h - 1, -1, -1):                   # bottom-up, 1 = transparent
        row = bytearray(row_bytes)
        for x in range(w):
            if arr[y, x, 3] == 0:
                row[x // 8] |= 0x80 >> (x % 8)
        mask_rows.append(bytes(row))
    and_mask = b"".join(mask_rows)
    header = struct.pack("<IiiHHIIiiII", 40, w, h * 2, 1, 32, 0, len(xor) + len(and_mask), 0, 0, 0, 0)
    return header + xor + and_mask


def png_bytes(im: Image.Image) -> bytes:
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    return buf.getvalue()


def write_ico(path: Path, images: dict):
    sizes = sorted(images)
    blobs = [png_bytes(images[s]) if s >= 256 else bmp_entry(images[s]) for s in sizes]
    offset = 6 + 16 * len(sizes)
    out = bytearray(struct.pack("<HHH", 0, 1, len(sizes)))
    for s, blob in zip(sizes, blobs):
        dim = 0 if s >= 256 else s
        out += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(blob), offset)
        offset += len(blob)
    for blob in blobs:
        out += blob
    path.write_bytes(bytes(out))


def preview_sheet(images: dict, path: Path):
    sizes = sorted(images)
    pad = 16
    zooms = {s: max(1, min(4, 256 // s)) for s in sizes}          # 4x for small sizes, capped at 256 px
    col_w = [max(s * zooms[s], 64) + pad for s in sizes]
    width = sum(col_w) + pad
    band = 20 + max(sizes) + pad + max(s * zooms[s] for s in sizes) + pad
    sheet = Image.new("RGBA", (width, band * 2), (0, 0, 0, 255))
    draw = ImageDraw.Draw(sheet)
    for i, bg in enumerate([(243, 243, 243, 255), (32, 32, 32, 255)]):
        y0 = i * band
        draw.rectangle([0, y0, width, y0 + band], fill=bg)
        ink = (40, 40, 40, 255) if i == 0 else (220, 220, 220, 255)
        x = pad
        for s, cw in zip(sizes, col_w):
            im = images[s]
            draw.text((x, y0 + 4), f"{s}px  (x{zooms[s]} below)", fill=ink)
            sheet.alpha_composite(im, (x, y0 + 20))
            big = im.resize((s * zooms[s], s * zooms[s]), Image.NEAREST)
            sheet.alpha_composite(big, (x, y0 + 20 + max(sizes) + pad))
            x += cw
    sheet.convert("RGB").save(path)


def verify_ico(path: Path, expected):
    data = path.read_bytes()
    _, kind, count = struct.unpack_from("<HHH", data, 0)
    if kind != 1 or count != len(expected):
        fail(f"verification failed: header says type {kind}, {count} images")
    found = []
    for i in range(count):
        w, h, _, _, planes, bpp, size, off = struct.unpack_from("<BBBBHHII", data, 6 + 16 * i)
        w = w or 256
        if off + size > len(data) or bpp != 32 or planes != 1:
            fail(f"verification failed on entry {i}")
        found.append(w)
    if sorted(found) != sorted(expected):
        fail(f"verification failed: sizes {found}")
    with Image.open(path) as im:                     # Pillow must be able to read it back too
        im.load()
    return found, len(data)


def main():
    ap = argparse.ArgumentParser(description="Build Resolvent.ico from a transparent square PNG.")
    ap.add_argument("master", help="transparent square PNG, 2048 x 2048 recommended")
    ap.add_argument("--out", help="output folder (default: <master-name>-icon next to the master)")
    args = ap.parse_args()

    master_path = Path(args.master).resolve()
    out = Path(args.out).resolve() if args.out else master_path.with_name(master_path.stem + "-icon")
    (out / "png").mkdir(parents=True, exist_ok=True)

    print(f"Master: {master_path}")
    master = load_master(master_path)
    box = content_box(master)
    print(f"Visible artwork: {box[2] - box[0]} x {box[3] - box[1]} px of {master.size[0]} x {master.size[1]}")

    images = {}
    for s in ICO_SIZES:
        im = load_override(master_path, s) or render_size(master, box, s)
        images[s] = im
        im.save(out / "png" / f"resolvent-{s}.png", optimize=True)
    for s in EXTRA_PNG_SIZES:
        if s <= master.size[0]:
            render_size(master, box, s).save(out / "png" / f"resolvent-{s}.png", optimize=True)

    ico_path = out / "Resolvent.ico"
    write_ico(ico_path, images)
    found, nbytes = verify_ico(ico_path, ICO_SIZES)
    preview_sheet(images, out / "preview.png")

    print(f"\nDone. {ico_path}")
    print(f"  sizes inside: {', '.join(str(s) for s in sorted(found))} px  ({nbytes / 1024:.0f} KB)")
    print(f"  PNG copies:   {out / 'png'}")
    print(f"  Preview:      {out / 'preview.png'}  (open it and check the 16 to 32 px versions)")


if __name__ == "__main__":
    main()
