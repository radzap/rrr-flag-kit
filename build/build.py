#!/usr/bin/env python3
"""rrr-flag-kit build.

Reads   svg/*.svg (source of truth), data/countries.csv, data/extra-flags.csv,
        metadata/codepoints.json (stable Private Use Area mapping; new flags are appended)
Writes  dist/fonts/rrr-flag-kit.ttf    COLRv0 colour font (desktop: Windows, Linux, Qt, Electron)
        dist/fonts/rrr-flag-kit.woff2  same font compressed for the web
        dist/css/*.css                 icon classes, emoji polyfill, SVG background classes
        dist/svg/*.svg                 the individual flags
        dist/rrr-flag-kit.json         metadata (names, codes, codepoints, emoji)
        dist/demo.html                 preview page

Usage:  python build/build.py [--check]
        --check  only validate the SVG sources and the mapping, write nothing
"""
import argparse
import csv
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.svgLib.path import parse_path
from fontTools.misc.timeTools import timestampFromString
from fontTools.ttLib import TTFont
from picosvg.svg import SVG
import pathops  # skia-pathops, installed with picosvg

ROOT = Path(__file__).resolve().parent.parent
SVG_DIR = ROOT / "svg"
DATA = ROOT / "data"
MAP_FILE = ROOT / "metadata" / "codepoints.json"
DIST = ROOT / "dist"

FAMILY = "rrr-flag-kit"
AUTHOR = "radzap"
LICENSE = "MIT"
VERSION = "1.1.0"
PUA_START = 0xE001
UPM = 1000
FLAG_HEIGHT_EM = 0.7     # flag height = cap height ("M") of typical UI fonts; width = 1.05em
FLAG_H = round(UPM * FLAG_HEIGHT_EM)   # 700: flag sits on the baseline, from 0 to cap height
FLAG_W = FLAG_H * 3 // 2               # 1050: 3:2
EMOJI_PAD = 60           # side spacing added (GPOS) only to flags produced from emoji sequences
ASCENT = 800             # line metrics (hhea / OS/2): same as a typical text font
DESCENT = 200
RI_BASE = 0x1F1E6        # REGIONAL INDICATOR SYMBOL LETTER A
BLACK_FLAG = 0x1F3F4
TAG_BASE = 0xE0000       # TAG characters: E0020..E007E, CANCEL TAG E007F
REVERSE = True           # reverse contours after the y-flip so outer contours are clockwise (TrueType)


# ---------------------------------------------------------------- data
def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh, delimiter=";"))


def load_entries():
    entries = []
    for r in read_csv(DATA / "countries.csv"):
        entries.append({
            "code": r["Alpha-2"].strip().lower(),
            "name": r["English name"].strip(),
            "localName": r["Local name"].strip(),
            "alpha3": r["Alpha-3"].strip(),
            "numeric": int(r["Numeric"]) if r["Numeric"].strip() else None,
            "isEuVat": r["IsEuVat"].strip().lower() == "true",
            "iso3166": True,
        })
    extra = DATA / "extra-flags.csv"
    if extra.exists():
        for r in read_csv(extra):
            entries.append({
                "code": r["Code"].strip().lower(),
                "name": r["English name"].strip(),
                "localName": r["Local name"].strip(),
                "alpha3": None, "numeric": None, "isEuVat": False, "iso3166": False,
            })
    seen = set()
    for e in entries:
        if e["code"] in seen:
            sys.exit(f"duplicate flag code {e['code']}")
        seen.add(e["code"])
    return entries


def emoji_sequence(code):
    """Unicode emoji sequence for a flag code, or None."""
    if re.fullmatch(r"[a-z]{2}", code):
        return [RI_BASE + ord(c) - 97 for c in code]
    m = re.fullmatch(r"([a-z]{2})-([a-z0-9]{1,3})", code)
    if m:   # subdivision flag: BLACK FLAG + tag letters + CANCEL TAG (only gb-eng/sct/wls are RGI)
        tags = m.group(1) + m.group(2)
        return [BLACK_FLAG] + [TAG_BASE + ord(c) for c in tags] + [TAG_BASE + 0x7F]
    return None


def load_codepoints(codes, check_only):
    mapping = json.loads(MAP_FILE.read_text("utf-8")) if MAP_FILE.exists() else {}
    used = {int(v, 16) for v in mapping.values()}
    nxt = max(used | {PUA_START - 1}) + 1
    added = []
    for c in codes:
        if c not in mapping:
            while nxt in used:
                nxt += 1
            if nxt > 0xF8FF:
                sys.exit("Private Use Area exhausted")
            mapping[c] = f"{nxt:04X}"
            used.add(nxt)
            added.append(c)
    if added and not check_only:
        MAP_FILE.parent.mkdir(parents=True, exist_ok=True)
        ordered = dict(sorted(mapping.items(), key=lambda kv: int(kv[1], 16)))
        MAP_FILE.write_text(json.dumps(ordered, indent=1) + "\n", "utf-8", newline="\n")
    return {c: int(v, 16) for c, v in mapping.items()}, added


# ---------------------------------------------------------------- svg -> layers
COLOR_RE = re.compile(r"#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
NAMED = {"white": "#ffffff", "black": "#000000", "red": "#ff0000", "none": None}


def parse_color(c, opacity):
    c = NAMED.get(c.lower(), c) if c else None
    if c is None:
        return None
    m = COLOR_RE.match(c)
    if not m:
        raise ValueError(f"unsupported colour {c!r} (use #rgb or #rrggbb)")
    h = m.group(1)
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), round(255 * opacity))


def load_svg(path):
    text = path.read_text("utf-8")
    m = re.search(r'viewBox="([^"]+)"', text)
    if not m:
        raise ValueError("missing viewBox")
    x, y, w, h = (float(v) for v in m.group(1).replace(",", " ").split())
    if abs(w / h - 1.5) > 1e-6:
        raise ValueError(f"viewBox must be 3:2, got {w:g}x{h:g}")
    # picosvg only resolves xlink:href in <use>
    text = re.sub(r"(<use\b[^>]*?)\shref=", r"\1 xlink:href=", text)
    if "xlink:href" in text and "xmlns:xlink" not in text:
        text = text.replace("<svg ", '<svg xmlns:xlink="http://www.w3.org/1999/xlink" ', 1)
    pico = SVG.fromstring(text).topicosvg(ndigits=3).clip_to_viewbox()
    layers = []
    for shape in pico.shapes():
        rgba = parse_color(shape.fill, shape.fill_opacity * shape.opacity)
        if rgba is None or rgba[3] == 0 or not shape.d.strip():
            continue
        layers.append((shape.d, rgba))
    if not layers:
        raise ValueError("no painted shapes")
    return (x, y, w, h), layers


def draw_glyph(d_list, vb):
    """SVG path data (viewBox space) -> TrueType glyph in the flag box.

    All paths of one layer are boolean-unioned first, so overlapping shapes of the same
    colour can never cancel each other out (winding) and the outline stays minimal."""
    x0, y0, w, _ = vb
    s = FLAG_W / w
    paths = []
    for d in d_list:
        p = pathops.Path()
        parse_path(d, p.getPen())
        paths.append(p)
    rec = RecordingPen()
    pathops.union(paths, TransformPen(rec, (s, 0, 0, -s, -x0 * s, FLAG_H + y0 * s)))
    tt = TTGlyphPen(None)
    rec.replay(Cu2QuPen(tt, max_err=1.0, reverse_direction=REVERSE))
    return tt.glyph()


def glyph_key(g):
    coords = getattr(g, "coordinates", None)
    if coords is None or g.numberOfContours == 0:
        return "empty"
    data = repr((list(coords), list(g.endPtsOfContours), list(g.flags)))
    return hashlib.sha1(data.encode()).hexdigest()


# ---------------------------------------------------------------- extra glyphs
def rect_glyph(x0, y0, x1, y1, hole=None):
    pen = TTGlyphPen(None)
    for (a, b, c, d), cw in [((x0, y0, x1, y1), True)] + ([(hole, False)] if hole else []):
        pts = [(a, b), (a, d), (c, d), (c, b)] if cw else [(a, b), (c, b), (c, d), (a, d)]
        pen.moveTo(pts[0])
        for p in pts[1:]:
            pen.lineTo(p)
        pen.closePath()
    return pen.glyph()


def black_flag_glyph():
    pen = TTGlyphPen(None)
    for pts in ([(100, 0), (100, FLAG_H), (160, FLAG_H), (160, 0)],
                [(160, 680), (160, 300), (380, 350), (580, 270), (700, 310), (700, 690), (580, 650), (380, 730)]):
        pen.moveTo(pts[0])
        for p in pts[1:]:
            pen.lineTo(p)
        pen.closePath()
    return pen.glyph()


# ---------------------------------------------------------------- font
def build_font(flags, entries, cps):
    glyph_order = [".notdef", "space"]
    glyphs = {".notdef": rect_glyph(50, -150, 950, 750, (130, -70, 870, 670)), "space": TTGlyphPen(None).glyph()}
    advances = {".notdef": 1000, "space": 500}
    palette, pal_index = [], {}
    layer_glyph = {}          # outline hash -> glyph name (shared between flags)
    color_layers = {}
    flag_glyph = {}           # code -> glyph name (identical flags share one glyph)
    by_content = {}

    def pal(rgba):
        if rgba not in pal_index:
            pal_index[rgba] = len(palette)
            palette.append(tuple(v / 255 for v in rgba))
        return pal_index[rgba]

    for code in sorted(flags):
        vb, layers, digest = flags[code]
        if digest in by_content:
            flag_glyph[code] = by_content[digest]
            continue
        gname = "flag_" + code.replace("-", "_")
        by_content[digest] = flag_glyph[code] = gname
        # merge consecutive layers of the same colour
        merged = []
        for d, rgba in layers:
            if merged and merged[-1][1] == rgba:
                merged[-1][0].append(d)
            else:
                merged.append(([d], rgba))
        refs = []
        for ds, rgba in merged:
            g = draw_glyph(ds, vb)
            key = glyph_key(g)
            if key == "empty":
                continue
            if key not in layer_glyph:
                lname = f"layer{len(layer_glyph):04d}"
                layer_glyph[key] = lname
                glyphs[lname] = g
                advances[lname] = FLAG_W
                glyph_order.append(lname)
            refs.append((layer_glyph[key], pal(rgba)))
        # base glyph = silhouette of the bottom layer (what colour-less renderers show)
        glyphs[gname] = draw_glyph(merged[0][0], vb)
        advances[gname] = FLAG_W
        glyph_order.append(gname)
        color_layers[gname] = refs
        # twin glyph used for emoji sequences: same drawing, gets side spacing via GPOS 'dist'
        glyphs[gname + ".e"] = draw_glyph(merged[0][0], vb)
        advances[gname + ".e"] = FLAG_W
        glyph_order.append(gname + ".e")
        color_layers[gname + ".e"] = refs

    # emoji support glyphs
    for i in range(26):
        n = f"ri_{chr(97 + i)}"
        glyphs[n] = rect_glyph(60, 0, 540, FLAG_H, (120, 60, 480, FLAG_H - 60))
        advances[n] = 600
        glyph_order.append(n)
    glyphs["u1F3F4"] = black_flag_glyph()
    advances["u1F3F4"] = 800
    glyph_order.append("u1F3F4")
    tag_names = {}
    for c in range(0x20, 0x80):
        ch = chr(c)
        n = f"tag_{ch}" if ch.isalnum() else ("tag_cancel" if c == 0x7F else "tag")
        tag_names[TAG_BASE + c] = n
        if n not in glyphs:
            glyphs[n] = TTGlyphPen(None).glyph()
            advances[n] = 0
            glyph_order.append(n)

    cmap = {0x20: "space"}
    for code, gname in flag_glyph.items():
        cmap[cps[code]] = gname
    for i in range(26):
        cmap[RI_BASE + i] = f"ri_{chr(97 + i)}"
    cmap[BLACK_FLAG] = "u1F3F4"
    cmap.update(tag_names)

    # ligatures: emoji sequence -> flag
    def seq_glyphs(seq):
        return " ".join(cmap[u] for u in seq)
    subs = []
    for e in entries:
        seq = emoji_sequence(e["code"])
        if seq and e["code"] in flag_glyph:
            subs.append(f"    sub {seq_glyphs(seq)} by {flag_glyph[e['code']]}.e;")
    emoji_glyphs = " ".join(sorted(g + ".e" for g in set(flag_glyph.values())))
    fea = ("languagesystem DFLT dflt;\nlanguagesystem latn dflt;\n"
           "feature ccmp {\n" + "\n".join(subs) + "\n} ccmp;\n"
           f"@EMOJI = [{emoji_glyphs}];\n"
           # 'dist' is always applied by HarfBuzz/DirectWrite/CoreText and cannot be switched off by font-kerning
           f"feature dist {{\n    pos @EMOJI <{EMOJI_PAD} 0 {2 * EMOJI_PAD} 0>;\n}} dist;\n")

    fb = FontBuilder(UPM, isTTF=True)
    fb.setupGlyphOrder(glyph_order)
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(glyphs)
    glyf = fb.font["glyf"]
    metrics = {}
    for gn in glyph_order:
        g = glyf[gn]
        g.recalcBounds(glyf)
        metrics[gn] = (advances[gn], getattr(g, "xMin", 0))
    fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=ASCENT, descent=-DESCENT, lineGap=0)
    fb.setupNameTable({
        "familyName": FAMILY, "styleName": "Regular",
        "uniqueFontIdentifier": f"{FAMILY} {VERSION}", "fullName": f"{FAMILY} Regular",
        "psName": f"{FAMILY}-Regular", "version": f"Version {VERSION}",
        "copyright": f"Copyright (c) 2026 {AUTHOR}", "manufacturer": AUTHOR, "designer": AUTHOR,
        "licenseDescription": f"{LICENSE} License", "licenseInfoURL": "https://opensource.org/license/mit",
        "description": "Colour (COLRv0) country flags, 3:2. Private Use Area codepoints and emoji flag sequences.",
    })
    fb.setupOS2(sTypoAscender=ASCENT, sTypoDescender=-DESCENT, sTypoLineGap=0,
                usWinAscent=ASCENT, usWinDescent=DESCENT, fsType=0, achVendID="RRRF",
                sxHeight=500, sCapHeight=FLAG_H, fsSelection=0x40 | 0x80, usWeightClass=400, version=4)
    fb.setupPost(keepGlyphNames=False)
    stamp = timestampFromString("Mon Jan  5 00:00:00 2026")  # fixed: reproducible builds
    fb.setupHead(unitsPerEm=UPM, fontRevision=float(VERSION.rsplit(".", 1)[0]), created=stamp, modified=stamp)
    fb.setupCOLR(color_layers, version=0)
    fb.setupCPAL([palette])
    addOpenTypeFeaturesFromString(fb.font, fea)
    return fb.font, flag_glyph


# ---------------------------------------------------------------- css / json / demo
def css_escape(cp):
    return f'"\\{cp:x}"'


def write_outputs(font, entries, flags, cps, flag_glyph):
    fonts = DIST / "fonts"
    css = DIST / "css"
    svg_out = DIST / "svg"
    for d in (fonts, css):
        d.mkdir(parents=True, exist_ok=True)
    if svg_out.exists():
        shutil.rmtree(svg_out)
    svg_out.mkdir(parents=True)

    shutil.copyfile(ROOT / "LICENSE", DIST / "LICENSE")
    ttf = fonts / f"{FAMILY}.ttf"
    font.save(ttf)
    w2 = TTFont(ttf)
    w2.flavor = "woff2"
    w2.save(fonts / f"{FAMILY}.woff2")

    for e in entries:
        src = SVG_DIR / f"{e['code']}.svg"
        txt = src.read_text("utf-8").strip()
        (svg_out / src.name).write_text(txt, "utf-8", newline="\n")

    font_face = (f'@font-face {{\n  font-family: "{FAMILY}";\n'
                 f'  src: url("../fonts/{FAMILY}.woff2") format("woff2"),\n'
                 f'       url("../fonts/{FAMILY}.ttf") format("truetype");\n'
                 f'  font-display: block;\n}}\n')
    icon = [f"/* {FAMILY} {VERSION} | {LICENSE} License | (c) 2026 {AUTHOR} */",
            f"/* {FAMILY} {VERSION} - colour flag icon font. Usage: <i class=\"fi fi-sk\"></i> */",
            font_face,
            ".fi {\n  font-family: \"" + FAMILY + "\" !important;\n  font-style: normal;\n  font-weight: normal;\n"
            "  font-variant: normal;\n  text-transform: none;\n  line-height: 1;\n  display: inline-block;\n"
            "  vertical-align: baseline;\n  speak: never;\n  -webkit-font-smoothing: antialiased;\n"
            "  -moz-osx-font-smoothing: grayscale;\n}\n.fi::before { display: inline-block; }"]
    for e in entries:
        icon.append(f".fi-{e['code']}::before {{ content: {css_escape(cps[e['code']])}; }}")
    (css / f"{FAMILY}.css").write_text("\n".join(icon) + "\n", "utf-8", newline="\n")

    emoji = (f'/* {FAMILY} {VERSION} - flag emoji polyfill.\n'
             f'   Renders regional-indicator flag emoji (e.g. U+1F1F8 U+1F1F0) and the England/Scotland/Wales tag\n'
             f'   sequences with this font, everything else falls through to the next font in the stack.\n'
             f'   Fixes Chrome/Edge on Windows, which ship no flag emoji. Usage:\n'
             f'     body {{ font-family: "{FAMILY} Emoji", system-ui, sans-serif; }}\n'
             f'   or add class "fi-emoji" to any element. */\n'
             f'@font-face {{\n  font-family: "{FAMILY} Emoji";\n'
             f'  src: url("../fonts/{FAMILY}.woff2") format("woff2"),\n'
             f'       url("../fonts/{FAMILY}.ttf") format("truetype");\n'
             f'  unicode-range: U+1F1E6-1F1FF, U+1F3F4, U+E0062-E007F;\n'
             f'  font-display: swap;\n}}\n'
             f'.fi-emoji {{ font-family: "{FAMILY} Emoji", system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }}\n')
    (css / f"{FAMILY}-emoji.css").write_text(emoji, "utf-8", newline="\n")

    svgcss = [f"/* {FAMILY} {VERSION} - SVG background flags. Usage: <span class=\"fs fs-sk\"></span> */",
              f".fs {{\n  display: inline-block;\n  width: {FLAG_HEIGHT_EM * 1.5:g}em;\n  height: {FLAG_HEIGHT_EM:g}em;\n"
              "  vertical-align: baseline;\n  background: no-repeat center / contain;\n}"]
    for e in entries:
        svgcss.append(f".fs-{e['code']} {{ background-image: url(\"../svg/{e['code']}.svg\"); }}")
    (css / f"{FAMILY}-svg.css").write_text("\n".join(svgcss) + "\n", "utf-8", newline="\n")

    meta = []
    for e in entries:
        seq = emoji_sequence(e["code"])
        same = sorted(c for c, g in flag_glyph.items() if g == flag_glyph[e["code"]] and c != e["code"])
        item = dict(e)
        item.update({
            "codepoint": f"U+{cps[e['code']]:04X}",
            "css": f"fi-{e['code']}",
            "svg": f"svg/{e['code']}.svg",
            "emoji": "".join(chr(u) for u in seq) if seq else None,
            "emojiCodepoints": [f"U+{u:04X}" for u in seq] if seq else None,
            "sameFlagAs": same or None,
        })
        meta.append(item)
    (DIST / f"{FAMILY}.json").write_text(json.dumps({"name": FAMILY, "version": VERSION, "author": AUTHOR, "license": LICENSE, "fontFamily": FAMILY, "flagHeightEm": FLAG_HEIGHT_EM,
                                                     "flags": meta}, ensure_ascii=False, indent=1) + "\n",
                                         "utf-8", newline="\n")

    rows = "\n".join(
        f'<div class="c"><i class="fi fi-{e["code"]}"></i><span class="fs fs-{e["code"]}"></span>'
        f'<span class="fi-emoji e">{m["emoji"] or ""}</span><b>{e["code"]}</b><small>{e["name"]}</small></div>'
        for e, m in zip(entries, meta))
    demo = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>{FAMILY} {VERSION}</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="stylesheet" href="css/{FAMILY}.css">
<link rel="stylesheet" href="css/{FAMILY}-svg.css">
<link rel="stylesheet" href="css/{FAMILY}-emoji.css">
<style>
body{{font:14px system-ui,sans-serif;margin:24px;color:#222}}
.g{{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px}}
.c{{border:1px solid #ddd;border-radius:6px;padding:8px;font-size:22px;display:flex;flex-wrap:wrap;gap:6px;align-items:center}}
.c b{{font-size:12px;width:100%}} .c small{{font-size:11px;color:#777;width:100%;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.e{{font-size:22px}} code{{background:#f3f3f3;padding:1px 4px}}
</style></head><body>
<h1>{FAMILY} {VERSION}</h1>
<p>Each card: <code>&lt;i class="fi fi-xx"&gt;</code> (font, Private Use Area) &middot;
<code>&lt;span class="fs fs-xx"&gt;</code> (SVG) &middot; the flag emoji rendered through <code>{FAMILY}-emoji.css</code>.</p>
<p class="fi-emoji" style="font-size:28px">Emoji in text: Hello 🇸🇰 🇨🇿 🇩🇪 🇺🇸 🇯🇵 🇪🇺 🇺🇳 🏴󠁧󠁢󠁥󠁮󠁧󠁿 🏴󠁧󠁢󠁳󠁣󠁴󠁿 🏴󠁧󠁢󠁷󠁬󠁳󠁿 and ordinary text 😀 stays intact.</p>
<div class="g">
{rows}
</div></body></html>
"""
    (DIST / "demo.html").write_text(demo, "utf-8", newline="\n")
    return ttf


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="validate only, write nothing")
    args = ap.parse_args()

    entries = load_entries()
    codes = [e["code"] for e in entries]
    errors = []
    flags = {}
    for c in codes:
        p = SVG_DIR / f"{c}.svg"
        if not p.exists():
            errors.append(f"{c}: missing svg/{c}.svg")
            continue
        try:
            vb, layers = load_svg(p)
        except Exception as ex:  # noqa: BLE001
            errors.append(f"{c}: {ex}")
            continue
        digest = hashlib.sha1(repr((vb, layers)).encode()).hexdigest()
        flags[c] = (vb, layers, digest)
    orphans = sorted({p.stem for p in SVG_DIR.glob("*.svg")} - set(codes))
    for o in orphans:
        print(f"warning: svg/{o}.svg is not listed in data/*.csv and is ignored")
    if errors:
        print("\n".join(errors), file=sys.stderr)
        sys.exit(1)

    # first-time assignment order: ISO codes alphabetically, then extras; existing codes never move
    order = sorted(e["code"] for e in entries if e["iso3166"]) + [e["code"] for e in entries if not e["iso3166"]]
    cps, added = load_codepoints(order, args.check)
    if added:
        print(f"{'would assign' if args.check else 'assigned'} new codepoints: {', '.join(added)}")
    if args.check:
        print(f"ok: {len(flags)} flags valid")
        return

    font, flag_glyph = build_font(flags, entries, cps)
    ttf = write_outputs(font, entries, flags, cps, flag_glyph)
    w2 = ttf.with_suffix(".woff2")
    uniq = len(set(flag_glyph.values()))
    print(f"built {len(flags)} flags ({uniq} unique designs)")
    print(f"  {ttf.relative_to(ROOT)}  {ttf.stat().st_size / 1024:.1f} KiB")
    print(f"  {w2.relative_to(ROOT)}  {w2.stat().st_size / 1024:.1f} KiB")


if __name__ == "__main__":
    main()
