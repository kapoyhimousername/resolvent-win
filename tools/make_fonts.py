"""Make the font files of the window and of report.html from the two variable fonts in assets/fonts.

    python tools/make_fonts.py

Every file holds one weight. Qt picks a weight by the font's name on every system, so text never gets an
artificial bold, which a variable font can get on Windows. The families have names of their own, so a copy of
Google Sans that is installed on the PC cannot take their place:

Resolvent Sans      Google Sans Flex, cut for text of 10 to 16 px
Resolvent Display   Google Sans Flex, cut for headings and large numbers: narrower, and its corners a little round
Resolvent Code      Google Sans Code, for addresses

The report embeds its fonts in every file, so it gets smaller copies (reportkit/fonts, WOFF2) with the letters of the
languages of Europe, punctuation and arrows. A browser takes other letters from the fonts of the system.

Both fonts are under the SIL Open Font License, which allows changed copies. They reserve no font name.
"""

from __future__ import annotations

from pathlib import Path

from fontTools.subset import Options, Subsetter, parse_unicodes
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "assets" / "fonts"
OUT = ROOT / "src" / "resolvent" / "gui" / "fonts"
REPORT = ROOT / "src" / "resolvent" / "reportkit" / "fonts"
REPORT_CUTS = {"sans-400": "ResolventSans-Regular", "sans-600": "ResolventSans-SemiBold", "display-700": "ResolventDisplay-Bold", "code-400": "ResolventCode-Regular"}
REPORT_LETTERS = "U+0020-007E,U+00A0-017F,U+2010-2015,U+2018-201E,U+2022,U+2026,U+2030,U+2039-203A,U+20AC,U+2190-2193,U+2212"
WEIGHTS = {400: "Regular", 500: "Medium", 600: "SemiBold", 700: "Bold", 800: "ExtraBold"}
CUTS = (("GoogleSansFlex.ttf", "Resolvent Sans", {"opsz": 14, "wdth": 100, "ROND": 0, "slnt": 0}, (400, 500, 600, 700)),
        ("GoogleSansFlex.ttf", "Resolvent Display", {"opsz": 40, "wdth": 94, "ROND": 35, "slnt": 0}, (600, 700, 800)),
        ("GoogleSansCode.ttf", "Resolvent Code", {}, (400, 600)))


def rename(font: TTFont, family: str, weight: int) -> None:
    style = WEIGHTS[weight]
    linked = style in ("Regular", "Bold")
    full = f"{family} {style}"
    names = {1: family if linked else full, 2: style if linked else "Regular", 3: f"3.0;{full}", 4: full,
             6: full.replace(" ", ""), 16: family, 17: style}
    table = font["name"]
    table.names = [n for n in table.names if n.nameID in (0, 13, 14)]
    for i, text in names.items():
        table.setName(text, i, 3, 1, 0x409)
        table.setName(text, i, 1, 0, 0)
    os2 = font["OS/2"]
    os2.usWeightClass = weight
    os2.fsSelection = (os2.fsSelection & ~0b1100001) | (0b100000 if style == "Bold" else 0b1000000)
    font["head"].macStyle = 1 if style == "Bold" else 0


def even_numbers(font: TTFont) -> None:
    """Take the kerning out of numbers. The font pulls "1.1" together by a quarter of an em, which makes the dots of
    an IP address hard to see. A subtable of its own at the front holds 0 for each pair of digits and points."""
    from fontTools.ttLib.tables import otTables as ot

    cmap = font.getBestCmap()
    glyphs = [cmap[ord(c)] for c in "0123456789.,:"]
    order = font.getReverseGlyphMap()
    glyphs.sort(key=order.__getitem__)
    st = ot.PairPos()
    st.Format = 1
    st.Coverage = ot.Coverage()
    st.Coverage.glyphs = list(glyphs)
    st.ValueFormat1, st.ValueFormat2 = 4, 0         # 4: the advance width
    st.PairSet = []
    for _ in glyphs:
        ps = ot.PairSet()
        ps.PairValueRecord = []
        for second in glyphs:
            r = ot.PairValueRecord()
            r.SecondGlyph, r.Value1, r.Value2 = second, ot.ValueRecord(), None
            r.Value1.XAdvance = 0
            ps.PairValueRecord.append(r)
        ps.PairValueCount = len(ps.PairValueRecord)
        st.PairSet.append(ps)
    st.PairSetCount = len(st.PairSet)
    gpos = font["GPOS"].table
    kern = {i for fr in gpos.FeatureList.FeatureRecord if fr.FeatureTag == "kern" for i in fr.Feature.LookupListIndex}
    for i in kern:
        lookup = gpos.LookupList.Lookup[i]
        if lookup.LookupType == 9:
            ext = ot.ExtensionPos()
            ext.Format, ext.ExtensionLookupType, ext.ExtSubTable = 1, 2, st
            lookup.SubTable.insert(0, ext)
        elif lookup.LookupType == 2:
            lookup.SubTable.insert(0, st)
        lookup.SubTableCount = len(lookup.SubTable)


def equal_digits_only(font: TTFont) -> None:
    """The font's setting for digits of equal width (tnum) also widens spaces, points and commas, which pulls names and
    numbers apart. Keep it for the ten digits."""
    digits = {font.getBestCmap()[ord(c)] for c in "0123456789"}
    gsub = font["GSUB"].table
    for i in {i for fr in gsub.FeatureList.FeatureRecord if fr.FeatureTag == "tnum" for i in fr.Feature.LookupListIndex}:
        for st in gsub.LookupList.Lookup[i].SubTable:
            st = getattr(st, "ExtSubTable", st)
            st.mapping = {a: b for a, b in st.mapping.items() if a in digits}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for source, family, axes, weights in CUTS:
        for w in weights:
            font = instancer.instantiateVariableFont(TTFont(SOURCE / source, recalcTimestamp=False), {**axes, "wght": w})
            rename(font, family, w)
            if "GPOS" in font:
                even_numbers(font)
            for tag in ("STAT", "avar", "MVAR", "HVAR"):
                if tag in font:
                    del font[tag]
            target = OUT / f"{family.replace(' ', '')}-{WEIGHTS[w]}.ttf"
            font.save(target)
            print(f"{target.relative_to(ROOT)}  {target.stat().st_size // 1024} KB")
    REPORT.mkdir(parents=True, exist_ok=True)
    for name, source in REPORT_CUTS.items():
        font = TTFont(OUT / f"{source}.ttf", recalcTimestamp=False)
        if "GSUB" in font and not name.startswith("code"):
            equal_digits_only(font)
        options = Options(layout_features=["kern", "liga", "mark", "ccmp", "locl", "tnum"], flavor="woff2", hinting=False, name_IDs=[0, 1, 2, 4, 6, 13, 14])
        cut = Subsetter(options)
        cut.populate(unicodes=parse_unicodes(REPORT_LETTERS))
        cut.subset(font)
        font.flavor = "woff2"
        target = REPORT / f"{name}.woff2"
        font.save(target)
        print(f"{target.relative_to(ROOT)}  {target.stat().st_size // 1024} KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
