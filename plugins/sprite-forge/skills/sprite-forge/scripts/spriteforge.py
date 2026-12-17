#!/usr/bin/env python3
"""
SpriteForge - render pixel-art sprites, animations, game UI and autotile tilesets
(sprites/tiles up to 256x256) from a JSON spec.

Usage:
  python spriteforge.py render   <spec.json> [more.json ...] [--out DIR] [--frames] [--zoom N]
  python spriteforge.py validate <spec.json>
  python spriteforge.py palettes
  python spriteforge.py ramp     <#hex> [--steps N]
  python spriteforge.py template --list | <kind> <out.json>
  python spriteforge.py install-unity <UnityProjectFolder>

Outputs (in --out, default: <spec dir>/<name>_out):
  <name>_sheet.png / .json   atlas: one row per animation, uniform cells; frame tags, fps, 9-slice, unity
  <name>_<anim>.png          one PNG per single-frame animation (UI states, icons, static sprites)
  <name>_<anim>.gif          animated preview of every animation with 2+ frames
  <name>_<variant>_sheet.*   recolours / effects (flash, silhouette...) of the whole sheet
  <name>_preview.png         zoomed contact sheet for review (+ 9-slice test, variants, tileset demo map)
  frames/...                 individual frame PNGs (with --frames)
Tilesets (spec with "tileset"): <name>_tileset.png / .json (47-tile blob autotile) + preview.

Spec format: see references/spec-format.md next to this script.
"""
from __future__ import annotations

import argparse
import colorsys
import json
import math
import os
import random
import shutil
import sys

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:  # pragma: no cover
    sys.stderr.write("SpriteForge needs Pillow. Install it with:  python -m pip install pillow\n")
    sys.exit(2)

VERSION = "0.3.0"
MAX_SIZE = 256
SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sfgen  # noqa: E402  material generators (foliage, tree, rock, masonry, decor, window, door)
import sfgame  # noqa: E402  game pipeline metadata (Animator layout, gameplay events, hitboxes)
EXAMPLES_DIR = os.path.join(SKILL_DIR, "examples")
UNITY_SCRIPT = os.path.join(SKILL_DIR, "unity", "SpriteForgeImporter.cs")

# Material palette: named ramps (dark -> light) that work together, for environments and characters in
# a warm, hand-painted RPG style. Keys are names (use them in shapes, or alias single characters for
# "pixels" rows: {"$base": "forge", "A": "#..."}).
NAMED_PALETTES = {"forge": {
    "ink": "1b1424", "shadow": "1b142466", "wh": "f4efe4",
    "g0": "3d5a2a", "g1": "55752f", "g2": "6f8f34", "g3": "93ab3c", "g4": "b9c55a",
    "l0": "2b3d24", "l1": "3f5a28", "l2": "5d7a2c", "l3": "84a034", "l4": "b4c24a", "l5": "dfe08a",
    "s0": "3a3946", "s1": "5f5d68", "s2": "8b8790", "s3": "b5b0b0", "s4": "d9d3c9",
    "w0": "3b2326", "w1": "6b3d2e", "w2": "9a5f3c", "w3": "c98d55",
    "r0": "4a1f2b", "r1": "7d2c33", "r2": "a8423b", "r3": "cf6a4a",
    "a0": "1e3a5f", "a1": "2f6b9a", "a2": "4fa3c9", "a3": "9fe0e8",
    "k0": "7a3f37", "k1": "c06f52", "k2": "eba77f", "k3": "ffd6ad",
    "m0": "2d2f3e", "m1": "555a6e", "m2": "8d93a8", "m3": "c8cde0", "m4": "f4f6ff",
    "o0": "7a4a1c", "o1": "c5862b", "o2": "f2c650",
    "c0": "4b1a2c", "c1": "8e2638", "c2": "c94448", "c3": "e8806a",
    "b0": "1f2350", "b1": "34408f", "b2": "5571c9", "b3": "8fb0ec",
    "p0": "2e1a45", "p1": "533077", "p2": "8350a8", "p3": "b583d6",
    "d0": "4a3328", "d1": "7a5638", "d2": "a77c52", "d3": "cfa874",
    "n0": "6e6458", "n1": "a89c86", "n2": "ddd3bd", "n3": "f6f0e0",
    "e0": "2f4a24", "e1": "55802c", "e2": "8cb83e", "e3": "c4e070",
}}

PALETTES = {
    # keys 0-9a-f so they can be used directly in pixel rows
    "sweetie16": ["1a1c2c", "5d275d", "b13e53", "ef7d57", "ffcd75", "a7f070", "38b764", "257179",
                  "29366f", "3b5dc9", "41a6f6", "73eff7", "f4f4f4", "94b0c2", "566c86", "333c57"],
    "pico8": ["000000", "1d2b53", "7e2553", "008751", "ab5236", "5f574f", "c2c3c7", "fff1e8",
              "ff004d", "ffa300", "ffec27", "00e436", "29adff", "83769c", "ff77a8", "ffccaa"],
}
HEX_KEYS = "0123456789abcdef"
TRANSPARENT_CHARS = {".", " "}
BAYER4 = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]


class SpecError(Exception):
    pass


# ============================================================================= colours

def parse_hex(s: str) -> tuple:
    h = s.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) not in (6, 8):
        raise SpecError(f"bad color '{s}' (use #rgb, #rrggbb or #rrggbbaa)")
    try:
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        a = int(h[6:8], 16) if len(h) == 8 else 255
    except ValueError:
        raise SpecError(f"bad color '{s}'")
    return (r, g, b, a)


def to_hex(c) -> str:
    return "#%02x%02x%02x" % c[:3]


def hue_shift_ramp(base, steps=5, hue_shift=0.12, value_range=0.38):
    """Hue-shifted ramp, dark -> light: shadows drift to blue/purple, highlights to yellow."""
    if steps < 2:
        return [base]
    r, g, b = [v / 255 for v in base[:3]]
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    mid = (steps - 1) / 2
    out = []
    for i in range(steps):
        t = (i - mid) / mid  # -1 (dark) .. 1 (light)
        target = 0.69 if t < 0 else 0.14
        dh = ((target - h + 0.5) % 1.0) - 0.5
        hh = (h + dh * abs(t) * hue_shift * 2) % 1.0
        if t < 0:
            vv = v * (1 + value_range * t * 1.4)
            ss = min(1.0, s * (1 + 0.25 * -t))
        else:
            vv = v + (1 - v) * value_range * 1.6 * t
            ss = max(0.0, s * (1 - 0.35 * t))
        vv = max(0.0, min(1.0, vv))
        rr, gg, bb = colorsys.hsv_to_rgb(hh, ss, vv)
        out.append((round(rr * 255), round(gg * 255), round(bb * 255), base[3]))
    return out


def build_palette(spec_pal) -> dict:
    pal = {}
    if spec_pal is None:
        spec_pal = "sweetie16"
    if isinstance(spec_pal, str):
        spec_pal = {"$base": spec_pal}
    if not isinstance(spec_pal, dict):
        raise SpecError("'palette' must be a palette name or an object")
    base = spec_pal.get("$base")
    if base:
        if base in NAMED_PALETTES:
            for k, hx in NAMED_PALETTES[base].items():
                pal[k] = parse_hex(hx)
        elif base not in PALETTES:
            raise SpecError(f"unknown base palette '{base}'. Available: {', '.join(list(PALETTES) + list(NAMED_PALETTES))}")
        else:
            for k, hx in zip(HEX_KEYS, PALETTES[base]):
                pal[k] = parse_hex(hx)
    for k, v in spec_pal.items():
        if k in ("$base", "$ramps"):
            continue
        pal[k] = (0, 0, 0, 0) if v in (None, "transparent") else parse_hex(v)
    for rname, rdef in (spec_pal.get("$ramps") or {}).items():
        if not isinstance(rdef, dict) or "base" not in rdef:
            raise SpecError(f"ramp '{rname}' needs at least {{\"base\": \"#hex\"}}")
        bcol = pal[rdef["base"]] if rdef["base"] in pal else parse_hex(rdef["base"])
        cols = hue_shift_ramp(bcol, int(rdef.get("steps", 5)), float(rdef.get("hue_shift", 0.12)),
                              float(rdef.get("value_range", 0.38)))
        chars = rdef.get("chars", "")
        if chars and len(chars) != len(cols):
            raise SpecError(f"ramp '{rname}': 'chars' must have exactly {len(cols)} characters")
        for i, c in enumerate(cols):
            pal[f"{rname}{i}"] = c
            if chars:
                pal[chars[i]] = c
    return pal


def color(pal, c):
    if c is None:
        return None
    if isinstance(c, str):
        if c in pal:
            return pal[c]
        if c.startswith("#"):
            return parse_hex(c)
        if c == "transparent":
            return (0, 0, 0, 0)
    raise SpecError(f"unknown color '{c}' (not in palette and not #hex)")


# ============================================================================= pixel font
# Glyph cell: 5 px wide, 11 rows: rows 0-1 accents over capitals, rows 2-8 cap height, rows 9-10 descenders.
# Stored as (first_row, rows).

def _rows(s):
    return s.split()


_CAPS = {
    "A": ".###. #...# #...# ##### #...# #...# #...#", "B": "####. #...# #...# ####. #...# #...# ####.",
    "C": ".###. #...# #.... #.... #.... #...# .###.", "D": "####. #...# #...# #...# #...# #...# ####.",
    "E": "##### #.... #.... ####. #.... #.... #####", "F": "##### #.... #.... ####. #.... #.... #....",
    "G": ".###. #...# #.... #.### #...# #...# .####", "H": "#...# #...# #...# ##### #...# #...# #...#",
    "I": ".###. ..#.. ..#.. ..#.. ..#.. ..#.. .###.", "J": "..### ...#. ...#. ...#. ...#. #..#. .##..",
    "K": "#...# #..#. #.#.. ##... #.#.. #..#. #...#", "L": "#.... #.... #.... #.... #.... #.... #####",
    "M": "#...# ##.## #.#.# #.#.# #...# #...# #...#", "N": "#...# #...# ##..# #.#.# #..## #...# #...#",
    "O": ".###. #...# #...# #...# #...# #...# .###.", "P": "####. #...# #...# ####. #.... #.... #....",
    "Q": ".###. #...# #...# #...# #.#.# #..#. .##.#", "R": "####. #...# #...# ####. #.#.. #..#. #...#",
    "S": ".#### #.... #.... .###. ....# ....# ####.", "T": "##### ..#.. ..#.. ..#.. ..#.. ..#.. ..#..",
    "U": "#...# #...# #...# #...# #...# #...# .###.", "V": "#...# #...# #...# #...# #...# .#.#. ..#..",
    "W": "#...# #...# #...# #.#.# #.#.# #.#.# .#.#.", "X": "#...# #...# .#.#. ..#.. .#.#. #...# #...#",
    "Y": "#...# #...# .#.#. ..#.. ..#.. ..#.. ..#..", "Z": "##### ....# ...#. ..#.. .#... #.... #####",
    "0": ".###. #...# #..## #.#.# ##..# #...# .###.", "1": "..#.. .##.. ..#.. ..#.. ..#.. ..#.. .###.",
    "2": ".###. #...# ....# ...#. ..#.. .#... #####", "3": "####. ....# ....# .###. ....# ....# ####.",
    "4": "...#. ..##. .#.#. #..#. ##### ...#. ...#.", "5": "##### #.... ####. ....# ....# #...# .###.",
    "6": "..##. .#... #.... ####. #...# #...# .###.", "7": "##### ....# ...#. ..#.. .#... .#... .#...",
    "8": ".###. #...# #...# .###. #...# #...# .###.", "9": ".###. #...# #...# .#### ....# ...#. .##..",
    " ": "..... ..... ..... ..... ..... ..... .....", ".": "..... ..... ..... ..... ..... .##.. .##..",
    ",": "..... ..... ..... ..... .##.. ..#.. .#...", "!": "..#.. ..#.. ..#.. ..#.. ..#.. ..... ..#..",
    "?": ".###. #...# ....# ...#. ..#.. ..... ..#..", ":": "..... .##.. .##.. ..... .##.. .##.. .....",
    "-": "..... ..... ..... ##### ..... ..... .....", "+": "..... ..#.. ..#.. ##### ..#.. ..#.. .....",
    "/": "....# ....# ...#. ..#.. .#... #.... #....", "%": "##..# ##..# ...#. ..#.. .#... #..## #..##",
    "(": "...#. ..#.. .#... .#... .#... ..#.. ...#.", ")": ".#... ..#.. ...#. ...#. ...#. ..#.. .#...",
    "'": "..#.. ..#.. ..... ..... ..... ..... .....", "×": "..... #...# .#.#. ..#.. .#.#. #...# .....",
    "<": "...#. ..#.. .#... #.... .#... ..#.. ...#.", ">": ".#... ..#.. ...#. ....# ...#. ..#.. .#...",
    "=": "..... ..... ##### ..... ##### ..... .....", "#": ".#.#. ##### .#.#. .#.#. .#.#. ##### .#.#.",
    "¡": "..#.. ..... ..#.. ..#.. ..#.. ..#.. ..#..", "¿": "..#.. ..... ..#.. .#... #.... #...# .###.",
    '"': ".#.#. .#.#. ..... ..... ..... ..... .....", ";": "..... .##.. .##.. ..... .##.. ..#.. .#...",
    "_": "..... ..... ..... ..... ..... ..... #####", "*": "..... #.#.# .###. ##### .###. #.#.# .....",
    "$": "..#.. .#### #.#.. .###. ..#.# ####. ..#..", "&": ".##.. #..#. .##.. .#... #.#.# #..#. .##.#",
}
_LOWER = {
    "a": "..... ..... .###. ....# .#### #...# .#### ..... .....",
    "b": "#.... #.... ####. #...# #...# #...# ####. ..... .....",
    "c": "..... ..... .#### #.... #.... #.... .#### ..... .....",
    "d": "....# ....# .#### #...# #...# #...# .#### ..... .....",
    "e": "..... ..... .###. #...# ##### #.... .###. ..... .....",
    "f": "..##. .#... ####. .#... .#... .#... .#... ..... .....",
    "g": "..... ..... .#### #...# #...# #...# .#### ....# .###.",
    "h": "#.... #.... ####. #...# #...# #...# #...# ..... .....",
    "i": "..#.. ..... .##.. ..#.. ..#.. ..#.. .###. ..... .....",
    "j": "...#. ..... ..##. ...#. ...#. ...#. ...#. #..#. .##..",
    "k": "#.... #.... #..#. #.#.. ##... #.#.. #..#. ..... .....",
    "l": ".##.. ..#.. ..#.. ..#.. ..#.. ..#.. .###. ..... .....",
    "m": "..... ..... ##.#. #.#.# #.#.# #.#.# #.#.# ..... .....",
    "n": "..... ..... ####. #...# #...# #...# #...# ..... .....",
    "o": "..... ..... .###. #...# #...# #...# .###. ..... .....",
    "p": "..... ..... ####. #...# #...# #...# ####. #.... #....",
    "q": "..... ..... .#### #...# #...# #...# .#### ....# ....#",
    "r": "..... ..... #.##. ##..# #.... #.... #.... ..... .....",
    "s": "..... ..... .#### #.... .###. ....# ####. ..... .....",
    "t": ".#... .#... ####. .#... .#... .#..# ..##. ..... .....",
    "u": "..... ..... #...# #...# #...# #..## .##.# ..... .....",
    "v": "..... ..... #...# #...# #...# .#.#. ..#.. ..... .....",
    "w": "..... ..... #...# #...# #.#.# #.#.# .#.#. ..... .....",
    "x": "..... ..... #...# .#.#. ..#.. .#.#. #...# ..... .....",
    "y": "..... ..... #...# #...# #...# #...# .#### ....# .###.",
    "z": "..... ..... ##### ...#. ..#.. .#... ##### ..... .....",
}
_ACCENTS = {"acute": ["...#.", "..#.."], "grave": [".#...", "..#.."], "diaeresis": [".....", ".#.#."],
            "tilde": [".##.#", "#..#."], "circumflex": ["..#..", ".#.#."]}
_ACCENTED = {"á": ("a", "acute"), "à": ("a", "grave"), "ä": ("a", "diaeresis"), "â": ("a", "circumflex"),
             "é": ("e", "acute"), "è": ("e", "grave"), "ë": ("e", "diaeresis"), "ê": ("e", "circumflex"),
             "í": ("i", "acute"), "ì": ("i", "grave"), "ï": ("i", "diaeresis"), "î": ("i", "circumflex"),
             "ó": ("o", "acute"), "ò": ("o", "grave"), "ö": ("o", "diaeresis"), "ô": ("o", "circumflex"),
             "ú": ("u", "acute"), "ù": ("u", "grave"), "ü": ("u", "diaeresis"), "û": ("u", "circumflex"),
             "ñ": ("n", "tilde"), "ã": ("a", "tilde"), "õ": ("o", "tilde")}

FONT = {}
for _k, _v in _CAPS.items():
    FONT[_k] = (2, _rows(_v))
for _k, _v in _LOWER.items():
    FONT[_k] = (2, _rows(_v))
for _k, (_base, _acc) in _ACCENTED.items():
    FONT[_k] = (2, _ACCENTS[_acc] + _rows(_LOWER[_base])[2:])
    _up = _k.upper()
    FONT[_up] = (0, _ACCENTS[_acc] + _rows(_CAPS[_base.upper()]))
FONT["ç"] = (2, _rows(_LOWER["c"])[:7] + ["..#..", ".##.."])
FONT["Ç"] = (2, _rows(_CAPS["C"]) + ["..#..", ".##.."])


def glyph(ch):
    if ch in FONT:
        return FONT[ch]
    if ch.upper() in FONT:
        return FONT[ch.upper()]
    return FONT["?"]


def text_size(text, k, spacing):
    return len(text) * 5 * k + max(0, len(text) - 1) * spacing * k, 7 * k


# ============================================================================= drawing

def shape_mask(img: Image.Image):
    return img.getchannel("A").point(lambda a: 255 if a > 0 else 0)


def round_rect(d: ImageDraw.ImageDraw, box, radius, fill=None, outline=None, width=0):
    """Rounded rectangle without Pillow's odd-size gaps: built from rectangles and corner ellipses."""
    x0, y0, x1, y1 = [int(round(v)) for v in box]
    if x1 < x0 or y1 < y0:
        return

    def solid(bx0, by0, bx1, by1, r, col):
        if bx1 < bx0 or by1 < by0:
            return
        r = max(0, min(int(r), (bx1 - bx0 + 1) // 2, (by1 - by0 + 1) // 2))
        if r == 0:
            d.rectangle([bx0, by0, bx1, by1], fill=col)
            return
        d.rectangle([bx0 + r, by0, bx1 - r, by1], fill=col)
        d.rectangle([bx0, by0 + r, bx1, by1 - r], fill=col)
        e = 2 * r - 1
        for cx, cy in ((bx0, by0), (bx1 - e, by0), (bx0, by1 - e), (bx1 - e, by1 - e)):
            d.ellipse([cx, cy, cx + e, cy + e], fill=col)

    if outline is not None and width > 0:
        solid(x0, y0, x1, y1, radius, outline)
        if fill is not None:
            solid(x0 + width, y0 + width, x1 - width, y1 - width, max(0, radius - width), fill)
        else:
            # hollow: punch the inside back to transparent
            solid(x0 + width, y0 + width, x1 - width, y1 - width, max(0, radius - width), (0, 0, 0, 0))
    elif fill is not None:
        solid(x0, y0, x1, y1, radius, fill)


def draw_text(img: Image.Image, s: dict, pal, ctx: str):
    text = str(s.get("text", ""))
    fill = color(pal, s.get("fill", "c"))
    shadow = color(pal, s.get("shadow")) if s.get("shadow") else None
    sox, soy = s.get("shadow_offset", [1, 1])
    k = int(s.get("size", 1))
    spacing = int(s.get("spacing", 1))
    d = ImageDraw.Draw(img)
    font = None
    if s.get("font"):
        try:
            font = ImageFont.truetype(s["font"], int(s.get("font_size", 8)))
        except OSError as e:
            raise SpecError(f"{ctx}: cannot load font '{s['font']}': {e}")
        d.fontmode = "1"  # no anti-aliasing: crisp pixels
        x0b, y0b, x1b, y1b = d.textbbox((0, 0), text, font=font)
        tw, th = x1b - x0b, y1b - y0b
    else:
        tw, th = text_size(text, k, spacing)
    if "center" in s:
        cx, cy = s["center"]
        x, y = int(round(cx - tw / 2)), int(round(cy - th / 2))
    else:
        x, y = s.get("pos", [0, 0])
        al = s.get("align", "left")
        if al == "center":
            x = int(round(x - tw / 2))
        elif al == "right":
            x = x - tw

    def put(ox, oy, col):
        if font is not None:
            d.text((ox - x0b, oy - y0b), text, fill=col, font=font)
            return
        cx = ox
        for ch in text:
            first, rows = glyph(ch)
            for gy, row in enumerate(rows):
                yy = oy + (first + gy - 2) * k  # row 2 of the cell = top of capitals
                for gx, c in enumerate(row):
                    if c == "#":
                        d.rectangle([cx + gx * k, yy, cx + gx * k + k - 1, yy + k - 1], fill=col)
            cx += 5 * k + spacing * k

    if shadow:
        put(x + sox, y + soy, shadow)
    put(x, y, fill)


def draw_gradient(img: Image.Image, s: dict, pal):
    x0, y0, x1, y1 = s["box"]
    vertical = s.get("direction", "vertical") == "vertical"
    length = (y1 - y0 + 1) if vertical else (x1 - x0 + 1)
    if s.get("colors"):
        cols = [color(pal, c) for c in s["colors"]]
    else:
        a, b = color(pal, s["from"]), color(pal, s["to"])
        n = max(2, int(s.get("steps", 4)))
        cols = [tuple(int(round(a[j] + (b[j] - a[j]) * i / (n - 1))) for j in range(4)) for i in range(n)]
    n = len(cols)
    dither = bool(s.get("dither", False))
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    lp = layer.load()
    W, H = img.size
    for yy in range(max(0, y0), min(H, y1 + 1)):
        for xx in range(max(0, x0), min(W, x1 + 1)):
            i = (yy - y0) if vertical else (xx - x0)
            pos = i * n / length
            if dither:
                pos += (BAYER4[yy % 4][xx % 4] + 0.5) / 16 - 0.5
            lp[xx, yy] = cols[max(0, min(n - 1, int(math.floor(pos))))]
    mask = Image.new("L", img.size, 0)
    round_rect(ImageDraw.Draw(mask), [x0, y0, x1, y1], int(s.get("radius", 0)), fill=255)
    img.paste(layer, (0, 0), mask)


def draw_bevel(d: ImageDraw.ImageDraw, s: dict, pal):
    x0, y0, x1, y1 = s["box"]
    n = int(s.get("size", 1))
    r = int(s.get("radius", 0))
    light, dark = color(pal, s["light"]), color(pal, s["dark"])
    if s.get("inset"):
        light, dark = dark, light
    fill = color(pal, s["fill"])
    round_rect(d, [x0, y0, x1, y1], r, fill=dark)
    round_rect(d, [x0, y0, x1 - n, y1 - n], r, fill=light)
    round_rect(d, [x0 + n, y0 + n, x1 - n, y1 - n], max(0, r - n), fill=fill)
    if s.get("stroke"):
        sw = int(s.get("width", 1))
        ring = Image.new("L", d.im.size, 0)
        rd = ImageDraw.Draw(ring)
        round_rect(rd, [x0, y0, x1, y1], r, fill=255)
        round_rect(rd, [x0 + sw, y0 + sw, x1 - sw, y1 - sw], max(0, r - sw), fill=0)
        d.bitmap((0, 0), ring, fill=color(pal, s["stroke"]))


LIGHT_DIRS = {"tl": (-1, -1), "t": (0, -1), "tr": (1, -1), "l": (-1, 0), "r": (1, 0),
              "bl": (-1, 1), "b": (0, 1), "br": (1, 1)}
DITHER_PATTERNS = {"25": lambda x, y: BAYER4[y % 4][x % 4] < 4, "50": lambda x, y: (x + y) % 2 == 0,
                   "checker": lambda x, y: (x + y) % 2 == 0, "75": lambda x, y: BAYER4[y % 4][x % 4] < 12,
                   "12": lambda x, y: BAYER4[y % 4][x % 4] < 2, "lines_h": lambda x, y: y % 2 == 0,
                   "lines_v": lambda x, y: x % 2 == 0}


def apply_shade_dither(tmp: Image.Image, s: dict, pal, ctx: str):
    """Post-process a single shape drawn alone on tmp: dither fill, then rim shading."""
    W, H = tmp.size
    mask = tmp.getchannel("A").load()
    px = tmp.load()
    inside = lambda x, y: 0 <= x < W and 0 <= y < H and mask[x, y] > 0
    dit = s.get("dither")
    if isinstance(dit, dict):
        pat = DITHER_PATTERNS.get(str(dit.get("pattern", "50")))
        if pat is None:
            raise SpecError(f"{ctx}: unknown dither pattern (use {', '.join(DITHER_PATTERNS)})")
        dc = color(pal, dit["color"])
        region = dit.get("region")  # optional [x0, y0, x1, y1] restriction
        for y in range(H):
            for x in range(W):
                if mask[x, y] > 0 and pat(x, y):
                    if region and not (region[0] <= x <= region[2] and region[1] <= y <= region[3]):
                        continue
                    px[x, y] = dc
    sh = s.get("shade")
    if sh:
        lx, ly = LIGHT_DIRS.get(sh.get("dir", "tl"), (-1, -1))
        light = color(pal, sh.get("light")) if sh.get("light") else None
        dark = color(pal, sh.get("dark")) if sh.get("dark") else None
        ls = int(sh.get("size", 1))
        ds = int(sh.get("dark_size", ls))
        changes = []
        for y in range(H):
            for x in range(W):
                if mask[x, y] == 0:
                    continue
                if dark and any(not inside(x - lx * i, y - ly * i) for i in range(1, ds + 1)):
                    changes.append((x, y, dark))
                if light and any(not inside(x + lx * i, y + ly * i) for i in range(1, ls + 1)):
                    changes.append((x, y, light))
        for x, y, c in changes:
            px[x, y] = c


def draw_shapes(img: Image.Image, shapes, pal, where: str):
    d = ImageDraw.Draw(img)
    for i, s in enumerate(shapes or []):
        t = s.get("type")
        ctx = f"{where}.shapes[{i}] ({t})"
        if s.get("shade") or isinstance(s.get("dither"), dict):
            base = {k: v for k, v in s.items() if k != "shade" and not (k == "dither" and isinstance(v, dict))}
            tmp = Image.new("RGBA", img.size, (0, 0, 0, 0))
            draw_shapes(tmp, [base], pal, where)
            apply_shade_dither(tmp, s, pal, ctx)
            img.paste(tmp, (0, 0), shape_mask(tmp))
            d = ImageDraw.Draw(img)
            continue
        fill = color(pal, s.get("fill"))
        stroke = color(pal, s.get("stroke"))
        w = int(s.get("width", 1))
        try:
            if t == "rect":
                x0, y0, x1, y1 = s["box"]
                d.rectangle([x0, y0, x1, y1], fill=fill, outline=stroke, width=w if stroke else 0)
            elif t == "roundrect":
                x0, y0, x1, y1 = s["box"]
                round_rect(d, [x0, y0, x1, y1], int(s.get("radius", 2)), fill=fill, outline=stroke,
                           width=w if stroke else 0)
            elif t == "ellipse":
                d.ellipse(s["box"], fill=fill, outline=stroke, width=w if stroke else 0)
            elif t == "circle":
                cx, cy = s["center"]
                r = s["r"]
                d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=fill, outline=stroke, width=w if stroke else 0)
            elif t == "polygon":
                pts = [tuple(p) for p in s["points"]]
                d.polygon(pts, fill=fill, outline=stroke, width=w if stroke else 0)
            elif t == "line":
                pts = [tuple(p) for p in s["points"]]
                d.line(pts, fill=stroke or fill, width=w)
            elif t == "points":
                c = fill or stroke
                for p in s["points"]:
                    d.point(tuple(p), fill=c)
            elif t == "arc":
                d.arc(s["box"], s.get("start", 0), s.get("end", 180), fill=stroke or fill, width=w)
            elif t == "smear":
                d.polygon(smear_points(s), fill=fill or stroke)
            elif t == "blob":
                d.polygon(blob_points(s), fill=fill, outline=stroke)
            elif t == "ridge":
                draw_ridge(img, s, pal)
                d = ImageDraw.Draw(img)
            elif t == "scatter":
                draw_scatter(img, s, pal)
                d = ImageDraw.Draw(img)
            elif t in sfgen.GENERATORS:
                sfgen.GENERATORS[t](img, s, lambda k: color(pal, k))
                d = ImageDraw.Draw(img)
            elif t == "bevel":
                draw_bevel(d, s, pal)
            elif t == "gradient":
                draw_gradient(img, s, pal)
            elif t == "text":
                draw_text(img, s, pal, ctx)
            else:
                raise SpecError(f"{ctx}: unknown shape type '{t}' (rect, roundrect, ellipse, circle, "
                                "polygon, line, points, arc, smear, blob, ridge, scatter, foliage, tree, rock, masonry, decor, "
                                "window, door, water, fence, crops, building, prop, bevel, gradient, text)")
        except KeyError as e:
            raise SpecError(f"{ctx}: missing field {e}")
        except (TypeError, ValueError) as e:
            raise SpecError(f"{ctx}: {e}")


def smear_points(s: dict):
    """Crescent-shaped motion smear: arc band from `start` to `end` degrees (0 = right, clockwise)
    between radius `r` and `inner`; with taper (default) it is thin at `start` (the trailing end)
    and full width at `end` (where the weapon/fist is now)."""
    cx, cy = s["center"]
    r = float(s["r"])
    inner = float(s.get("inner", r * 0.6))
    a0, a1 = float(s.get("start", 0)), float(s.get("end", 90))
    taper = s.get("taper", True)
    steps = max(6, int(abs(a1 - a0) / 6))
    outer_pts, inner_pts = [], []
    for k in range(steps + 1):
        u = k / steps
        a = math.radians(a0 + (a1 - a0) * u)
        ri = r - (r - inner) * (u if taper else 1.0)
        outer_pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        inner_pts.append((cx + ri * math.cos(a), cy + ri * math.sin(a)))
    return [(round(x), round(y)) for x, y in outer_pts + inner_pts[::-1]]


def periodic_noise(n, seed, octaves):
    """1D noise of length n that wraps (value at n == value at 0): a sum of sines with whole-number
    frequencies, so terrain and cloud lines drawn with it tile horizontally without a seam."""
    rnd = random.Random(seed)
    vals, tot = [0.0] * n, 0.0
    for k, amp in octaves:
        ph = rnd.random() * 2 * math.pi
        tot += amp
        for x in range(n):
            vals[x] += amp * math.sin(2 * math.pi * k * x / n + ph)
    return [v / (tot or 1) for v in vals]


def draw_ridge(img: Image.Image, s: dict, pal):
    """Seamless background silhouette (mountains, hills, forest edge, city, cloud bank): fills from a wavy
    top line down to `bottom` (default: canvas bottom). The line wraps, so the left and right edges match.
    Optional `trees` are pine/round crowns standing on the line; `sway` bends their tips (1-2 px) for
    breeze frames; `highlight` paints the lit top edge."""
    W, H = img.size
    px = img.load()
    fill = color(pal, s["fill"])
    base, amp = s["base"], s.get("amp", 6)
    octaves = s.get("octaves", [[1, 1], [2, 0.5], [5, 0.22], [11, 0.1]])
    line = [round(base - amp * v) for v in periodic_noise(W, s.get("seed", 1), octaves)]
    bottom = int(s.get("bottom", H - 1))
    for x in range(W):
        for y in range(max(0, line[x]), min(H, bottom + 1)):
            px[x, y] = fill
    tr = s.get("trees")
    if tr:
        rnd = random.Random(tr.get("seed", s.get("seed", 1)) * 31 + 7)
        tfill = color(pal, tr.get("fill", s["fill"]))
        sp = max(2, int(tr.get("spacing", 8)))
        jit = int(tr.get("jitter", sp // 3))
        h0, h1 = tr.get("height", [8, 14])
        w0, w1 = tr.get("width", [5, 7])
        sway = tr.get("sway", 0)
        kind = tr.get("shape", "pine")
        for i in range(max(1, W // sp)):
            cx = i * sp + rnd.randint(-jit, jit)
            h, w = rnd.randint(h0, h1), rnd.randint(w0, w1)
            gy = line[cx % W] + 2
            for r in range(h):  # r = 0 at the tip
                t = r / max(1, h - 1)
                if kind == "round":  # round crown on top, narrow trunk below
                    rad = w / 2
                    dy = r - rad
                    hw = math.sqrt(max(0.0, rad * rad - dy * dy)) if r <= 2 * rad else 0.6
                else:
                    hw = (w / 2) * t
                    if r % 4 == 3 and r < h - 2:
                        hw -= 1  # tiered pine branches
                off = round(sway * (1 - t) ** 2)
                y = gy - h + r
                if not 0 <= y < H:
                    continue
                for xx in range(round(cx - hw + off), round(cx + hw + off) + 1):
                    px[xx % W, y] = tfill
    hl = s.get("highlight")
    if hl:  # lit top edge on the ridge line (keep the light coming from one side of the scene)
        hc = color(pal, hl)
        every = int(s.get("highlight_every", 1))
        for x in range(W):
            if 0 <= line[x] < H and (every <= 1 or x % every) and px[x, line[x]] == fill:
                px[x, line[x]] = hc


def draw_scatter(img: Image.Image, s: dict, pal):
    """Stars, distant windows, specks: `count` points in `box` (seeded, wraps horizontally). Every
    `period`-th point (shifted by `phase`) is drawn as a 3-pixel plus with a `bright` centre, so variants
    with phase 0, 1, 2 make stars twinkle between 1 and 3 pixels."""
    W, H = img.size
    px = img.load()
    x0, y0, x1, y1 = s.get("box", [0, 0, W - 1, H - 1])
    rnd = random.Random(s.get("seed", 1))
    fill = color(pal, s["fill"])
    bright = color(pal, s.get("bright", s["fill"]))
    period, phase = max(1, int(s.get("period", 3))), int(s.get("phase", 0))
    for i in range(int(s.get("count", 20))):
        x, y = rnd.randint(x0, x1), rnd.randint(y0, y1)
        if not 0 <= y < H:
            continue
        if (i + phase) % period == 0 and s.get("twinkle", True):
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                if 0 <= y + dy < H:
                    px[(x + dx) % W, y + dy] = fill
            px[x % W, y] = bright
        else:
            px[x % W, y] = fill


def blob_points(s: dict):
    """Organic, asymmetric shape for VFX (explosions, smoke, flames, splashes): a wobbly outline made
    of broad lobes plus optional sharp spikes. Deterministic for a given `seed`."""
    cx, cy = s["center"]
    r = float(s["r"])
    sy = float(s.get("squash", 1.0))
    rng = random.Random(s.get("seed", 1))
    lobes = int(s.get("lobes", 5))
    jitter = float(s.get("jitter", 0.22))
    p1, p2 = rng.uniform(0, 6.28), rng.uniform(0, 6.28)
    spike_len = float(s.get("spike_len", r * 0.6))
    sp_def = s.get("spikes", 0)
    if isinstance(sp_def, list):  # explicit directions in degrees (0 = right, -90 = up)
        spikes = [(math.radians(a_), spike_len * rng.uniform(0.75, 1.0)) for a_ in sp_def]
    else:
        spikes = [(rng.uniform(0, 2 * math.pi), spike_len * rng.uniform(0.6, 1.0)) for _ in range(int(sp_def))]
    N = max(24, int(2 * math.pi * r * 1.5))
    pts = []
    for k in range(N):
        th = 2 * math.pi * k / N
        rr = r * (1 + jitter * (0.6 * math.sin(lobes * th + p1) + 0.4 * math.sin((lobes + 2) * th + p2)))
        for sa, sl in spikes:
            dth = abs((th - sa + math.pi) % (2 * math.pi) - math.pi)
            w = 0.22
            if dth < w:
                rr += sl * (1 - dth / w) ** 2
        pts.append((round(cx + rr * math.cos(th)), round(cy + rr * math.sin(th) * sy)))
    return pts


def draw_particles(size, ps: dict, pal, i: int, offset, where: str, n: int = 0) -> Image.Image:
    """Secondary particles (sparks, debris, embers): ballistic 1x1/2x2 pixels flying out in arcs.
    Deterministic (`seed`); each particle has a start frame, lifetime, speed and angle; colour follows
    age through `colors` (hot -> cool); it dies at the end of its life or when it reaches `floor`."""
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    rng = random.Random(ps.get("seed", 1))
    ox, oy = ps.get("origin", [size[0] / 2, size[1] / 2])
    ox, oy = ox + offset[0], oy + offset[1]
    a0, a1 = ps.get("angle", [0, 360])
    s0, s1 = ps.get("speed", [1.0, 2.5])
    l0, l1 = ps.get("life", [3, 6])
    st0, st1 = ps.get("start", [0, 0])
    g = float(ps.get("gravity", 0.25))
    drag = float(ps.get("drag", 0.0))
    sizes = ps.get("size", [1, 1, 2])
    cols = [color(pal, c) for c in ps.get("colors", ["c", "4", "3"])]
    floor = ps.get("floor")
    spread = float(ps.get("spread", 0))
    for _ in range(int(ps.get("count", 8))):
        ang = math.radians(rng.uniform(a0, a1))
        sp = rng.uniform(s0, s1)
        life = rng.randint(int(l0), int(l1))
        start = rng.randint(int(st0), int(st1))
        sz = int(rng.choice(sizes))
        jx, jy = rng.uniform(-spread, spread), rng.uniform(-spread, spread)
        t = i - start
        if ps.get("wrap") and n:  # looping effects: particles keep cycling across the loop seam
            t %= n
        if t < 0 or t >= life:
            continue
        dist = sp * (t if drag <= 0 else (1 - (1 - drag) ** t) / drag)
        x = ox + jx + math.cos(ang) * dist
        y = oy + jy + math.sin(ang) * dist + 0.5 * g * t * t
        if floor is not None and y >= floor + offset[1]:
            continue
        age = t / max(1, life - 1)
        c = cols[min(len(cols) - 1, int(age * len(cols)))]
        if age > 0.66 and sz > 1:
            sz -= 1  # shrink before vanishing
        X, Y = int(round(x - sz / 2 + 0.01)), int(round(y - sz / 2 + 0.01))
        d.rectangle([X, Y, X + sz - 1, Y + sz - 1], fill=c)
    return img


def cool_layer(layer: Image.Image, ramp, amount: float) -> Image.Image:
    """Temperature shift for fire/explosions: move every colour of `ramp` (hot -> cool) down the ramp by
    `amount` (0..1 of its length): white core -> yellow -> orange -> red -> smoke."""
    if amount <= 0 or not ramp:
        return layer
    idx = {c: k for k, c in enumerate(ramp)}
    steps = amount * (len(ramp) - 1)
    out = layer.copy()
    px = out.load()
    W, H = out.size
    for y in range(H):
        for x in range(W):
            c = px[x, y]
            if c[3] == 0:
                continue
            k = idx.get(c[:3] + (255,))
            if k is None:
                continue
            nk = min(len(ramp) - 1, int(round(k + steps)))
            px[x, y] = ramp[nk][:3] + (c[3],)
    return out


def erode_layer(layer: Image.Image, amount: float, seed=1, grain=2) -> Image.Image:
    """Dissipation: bite holes from the inside out in clustered chunks (not single-pixel noise), so a
    solid blob breaks into wisps and sparks before vanishing. amount 0 = intact, 1 = gone."""
    if amount <= 0:
        return layer
    W, H = layer.size
    a = layer.getchannel("A").load()
    INF = 10 ** 6
    dist = [[INF] * W for _ in range(H)]
    queue = []
    for y in range(H):
        for x in range(W):
            if a[x, y] == 0:
                continue
            if x in (0, W - 1) or y in (0, H - 1) or any(a[x + dx, y + dy] == 0 for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                dist[y][x] = 1
                queue.append((x, y))
    qi = 0
    while qi < len(queue):
        x, y = queue[qi]
        qi += 1
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            X, Y = x + dx, y + dy
            if 0 <= X < W and 0 <= Y < H and a[X, Y] and dist[Y][X] > dist[y][x] + 1:
                dist[Y][X] = dist[y][x] + 1
                queue.append((X, Y))
    maxd = max([dist[y][x] for x, y in queue] or [1])
    out = layer.copy()
    px = out.load()
    g = max(1, int(grain))
    for x, y in queue:
        h = random.Random((int(seed) * 73856093) ^ ((x // g) * 19349663) ^ ((y // g) * 83492791)).random()
        score = 0.55 * (dist[y][x] / maxd) + 0.45 * h  # interior + clustered noise go first
        if score > 1 - amount:
            px[x, y] = (0, 0, 0, 0)
    return out


def dither_fade(layer: Image.Image, amount: float) -> Image.Image:
    """Transparency without semi-transparent pixels: remove pixels in an ordered (Bayer) pattern."""
    if amount <= 0:
        return layer
    out = layer.copy()
    px = out.load()
    W, H = out.size
    for y in range(H):
        for x in range(W):
            if px[x, y][3] and (BAYER4[y % 4][x % 4] + 0.5) / 16 < amount:
                px[x, y] = (0, 0, 0, 0)
    return out


def draw_pixels(img: Image.Image, px, pal, where: str):
    if not px:
        return
    ox, oy = px.get("origin", [0, 0])
    rows = px.get("rows")
    if not isinstance(rows, list):
        raise SpecError(f"{where}.pixels.rows must be a list of strings")
    load = img.load()
    W, H = img.size
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in TRANSPARENT_CHARS:
                continue
            if ch not in pal:
                raise SpecError(f"{where}.pixels row {y} col {x}: char '{ch}' not in palette")
            X, Y = ox + x, oy + y
            if 0 <= X < W and 0 <= Y < H:
                load[X, Y] = pal[ch]


def nearest_palette(c, choices):
    best, bd = None, None
    for pc in choices:
        dd = (c[0] - pc[0]) ** 2 * 3 + (c[1] - pc[1]) ** 2 * 4 + (c[2] - pc[2]) ** 2 * 2
        if bd is None or dd < bd:
            best, bd = pc, dd
    return best


def draw_image(img: Image.Image, spec_im, pal, where: str, base_dir: str):
    path = spec_im.get("path")
    if not path:
        raise SpecError(f"{where}.image needs a 'path'")
    full = path if os.path.isabs(path) else os.path.join(base_dir, path)
    try:
        src = Image.open(full).convert("RGBA")
    except OSError as e:
        raise SpecError(f"{where}.image: cannot open '{full}': {e}")
    if spec_im.get("crop"):
        src = src.crop(tuple(spec_im["crop"]))
    if spec_im.get("size"):
        w, h = spec_im["size"]
        rs = {"nearest": Image.NEAREST, "box": Image.BOX, "bilinear": Image.BILINEAR,
              "lanczos": Image.LANCZOS}.get(spec_im.get("resample", "box"), Image.BOX)
        src = src.resize((int(w), int(h)), rs)
    thr = int(spec_im.get("alpha_threshold", 128))
    q = spec_im.get("quantize", True)
    choices = None
    if q:
        keys = spec_im.get("keys") or [k for k, v in pal.items() if v[3] == 255]
        try:
            choices = [pal[k] for k in keys]
        except KeyError as e:
            raise SpecError(f"{where}.image.keys: unknown palette key {e}")
        choices = list(dict.fromkeys(choices))
    sp = src.load()
    cache = {}
    for y in range(src.height):
        for x in range(src.width):
            c = sp[x, y]
            if c[3] < thr:
                sp[x, y] = (0, 0, 0, 0)
            elif choices:
                key = c[:3]
                if key not in cache:
                    cache[key] = nearest_palette(c, choices)
                sp[x, y] = cache[key]
            else:
                sp[x, y] = (c[0], c[1], c[2], 255)
    ox, oy = spec_im.get("origin", [0, 0])
    img.alpha_composite(src, (int(ox), int(oy)))


def draw_source(size, src, pal, where, base_dir):
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    if src.get("image"):
        draw_image(layer, src["image"], pal, where, base_dir)
    draw_shapes(layer, src.get("shapes"), pal, where)
    draw_pixels(layer, src.get("pixels"), pal, where)
    return layer


def mirror_layer(layer: Image.Image, axis_x: float) -> Image.Image:
    W = layer.size[0]
    flipped = layer.transpose(Image.FLIP_LEFT_RIGHT)  # x -> W-1-x
    shift = int(round(2 * axis_x - (W - 1)))           # want x -> 2a - x
    moved = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    moved.paste(flipped, (shift, 0))
    out = layer.copy()
    out.alpha_composite(moved)
    return out


def luminance(c):
    return 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]


def selout_color(c, choices, fallback):
    """Sel-out: a darker, cooler shade of the neighbouring fill, snapped to the palette."""
    if c[3] < 128:
        return fallback
    target = hue_shift_ramp(c, 5, hue_shift=0.15, value_range=0.5)[1]  # one step darker
    darker = [k for k in choices if luminance(k) < luminance(c) * 0.82 and k[3] == 255]
    if not darker:
        return target
    return min(darker, key=lambda k: sum((k[j] - target[j]) ** 2 for j in range(3)))


def outline(frame: Image.Image, mask_src: Image.Image, col, diagonal: bool, mode="solid",
            choices=None) -> Image.Image:
    """Draw a 1px outline around the opaque pixels of mask_src onto frame.
    mode "solid": every outline pixel is `col`. mode "selout": each outline pixel is a darker shade
    of the fill it touches (coloured outline), except along the bottom, which keeps `col`."""
    W, H = frame.size
    src = mask_src.getchannel("A").load()
    fpx = frame.load()
    out = frame.copy()
    dst = out.load()
    nb = [(-1, 0), (1, 0), (0, -1), (0, 1)]
    if diagonal:
        nb += [(-1, -1), (1, -1), (-1, 1), (1, 1)]
    cache = {}
    for y in range(H):
        for x in range(W):
            if src[x, y] != 0:
                continue
            for dx, dy in nb:
                X, Y = x + dx, y + dy
                if 0 <= X < W and 0 <= Y < H and src[X, Y] > 0:
                    if mode == "selout" and dy != -1:
                        c = fpx[X, Y]
                        if c not in cache:
                            cache[c] = selout_color(c, choices or [], col)
                        dst[x, y] = cache[c]
                    else:
                        dst[x, y] = col
                    break
    return out


# ============================================================================= RotSprite

def scale2x(img: Image.Image) -> Image.Image:
    """EPX / Scale2x: doubles the image while keeping pixel-art edges sharp."""
    W, H = img.size
    src = list(img.getdata())
    out = [None] * (4 * W * H)
    W2 = 2 * W
    for y in range(H):
        row = y * W
        for x in range(W):
            P = src[row + x]
            A = src[row - W + x] if y > 0 else P
            D = src[row + W + x] if y < H - 1 else P
            C = src[row + x - 1] if x > 0 else P
            B = src[row + x + 1] if x < W - 1 else P
            e0 = A if (C == A and C != D and A != B) else P
            e1 = B if (A == B and A != C and B != D) else P
            e2 = C if (D == C and D != B and C != A) else P
            e3 = D if (B == D and B != A and D != C) else P
            o = (2 * y) * W2 + 2 * x
            out[o], out[o + 1], out[o + W2], out[o + W2 + 1] = e0, e1, e2, e3
    res = Image.new("RGBA", (W2, 2 * H))
    res.putdata(out)
    return res


def rotsprite_source(layer: Image.Image):
    """Returns (upscaled 8x crop, crop origin) used for RotSprite sampling, or None if empty."""
    bb = layer.getbbox()
    if not bb:
        return None
    x0, y0 = max(0, bb[0] - 1), max(0, bb[1] - 1)
    x1, y1 = min(layer.width, bb[2] + 1), min(layer.height, bb[3] + 1)
    crop = layer.crop((x0, y0, x1, y1))
    up = scale2x(scale2x(scale2x(crop)))
    return up, (x0, y0)


# ============================================================================= animation

def ease(kind: str, u: float) -> float:
    if kind == "smooth":
        return u * u * (3 - 2 * u)
    if kind == "in":
        return u * u
    if kind == "out":
        return 1 - (1 - u) * (1 - u)
    return u


def shift_frame(i: int, n: int, delay, loop: bool) -> int:
    """Frame index `delay` frames earlier (follow-through: the part repeats what it did before)."""
    d = int(delay or 0)
    if not d:
        return i
    return (i - d) % n if loop else max(0, min(n - 1, i - d))


def track_value(track, i: int, n: int, default, loop: bool, mode="linear"):
    """track: per-frame list, constant, keyframes [[t, v], ...] or {"keys": [...], "ease": ..., "delay": frames}."""
    if track is None:
        return default
    ease_kind = mode
    keys = None
    if isinstance(track, dict):
        ease_kind = track.get("ease", mode)
        i = shift_frame(i, n, track.get("delay"), loop)
        if "values" in track:
            vals = track["values"]
            if len(vals) != n:
                raise SpecError(f"per-frame track has {len(vals)} values but animation has {n} frames")
            return vals[i]
        keys = track.get("keys")
        if keys is None:
            raise SpecError("track object needs 'keys' (keyframes) or 'values' (one per frame)")
    elif isinstance(track, list) and track and isinstance(track[0], list):
        keys = track
    elif isinstance(track, list):
        if len(track) != n:
            raise SpecError(f"per-frame track has {len(track)} values but animation has {n} frames")
        return track[i]
    else:
        return track  # constant
    keys = sorted(keys, key=lambda k: k[0])
    t = i / n if loop else (i / (n - 1) if n > 1 else 0.0)
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t0 <= t <= t1:
            if ease_kind == "step" or not isinstance(v0, (int, float)) or isinstance(v0, bool):
                return v0 if t < t1 else v1
            u = 0.0 if t1 == t0 else (t - t0) / (t1 - t0)
            return v0 + (v1 - v0) * ease(ease_kind, u)
    if loop and len(keys) > 1 and isinstance(keys[0][1], (int, float)) and ease_kind != "step":
        t0, v0 = keys[-1]
        t1, v1 = 1.0 + keys[0][0], keys[0][1]
        u = (t - t0) / (t1 - t0) if t1 != t0 else 0.0
        return v0 + (v1 - v0) * ease(ease_kind, u)
    return keys[-1][1]


def mat_mul(a, b):
    return [[sum(a[r][k] * b[k][c] for k in range(3)) for c in range(3)] for r in range(3)]


def local_matrix(pivot, tx, ty, rot_deg, sx, sy):
    px, py = pivot
    th = math.radians(rot_deg)
    c, s = math.cos(th), math.sin(th)
    T1 = [[1, 0, -px], [0, 1, -py], [0, 0, 1]]
    S = [[sx, 0, 0], [0, sy, 0], [0, 0, 1]]
    R = [[c, -s, 0], [s, c, 0], [0, 0, 1]]
    T2 = [[1, 0, px + tx], [0, 1, py + ty], [0, 0, 1]]
    return mat_mul(T2, mat_mul(R, mat_mul(S, T1)))


def is_identity_linear(m):
    return abs(m[0][0] - 1) < 1e-9 and abs(m[1][1] - 1) < 1e-9 and abs(m[0][1]) < 1e-9 and abs(m[1][0]) < 1e-9


def has_rotation(m):
    return abs(m[0][1]) > 1e-6 or abs(m[1][0]) > 1e-6


def apply_matrix(layer: Image.Image, m, rot_src=None) -> Image.Image:
    if is_identity_linear(m):
        dx, dy = int(round(m[0][2])), int(round(m[1][2]))
        if dx == 0 and dy == 0:
            return layer
        out = Image.new("RGBA", layer.size, (0, 0, 0, 0))
        out.paste(layer, (dx, dy))
        return out
    a, b, c = m[0]
    d, e, f = m[1]
    det = a * e - b * d
    if abs(det) < 1e-9:
        return Image.new("RGBA", layer.size, (0, 0, 0, 0))
    ia, ib = e / det, -b / det
    id_, ie = -d / det, a / det
    ic = -(ia * c + ib * f)
    if_ = -(id_ * c + ie * f)
    if rot_src is not None:
        up, (ox, oy) = rot_src
        # sample the 8x Scale2x'd source at the inverse-mapped output pixel centre (RotSprite)
        return up.transform(layer.size, Image.AFFINE,
                            (8 * ia, 8 * ib, 8 * (ic - ox), 8 * id_, 8 * ie, 8 * (if_ - oy)),
                            resample=Image.NEAREST)
    # Pillow samples at output pixel centres; coordinates are continuous (pixel i spans [i, i+1])
    return layer.transform(layer.size, Image.AFFINE, (ia, ib, ic, id_, ie, if_), resample=Image.NEAREST)


# ============================================================================= spec

def load_spec(path):
    try:
        with open(path, encoding="utf-8") as f:
            spec = json.load(f)
    except json.JSONDecodeError as e:
        raise SpecError(f"invalid JSON: {e}")
    except OSError as e:
        raise SpecError(f"cannot read spec: {e}")
    if isinstance(spec, dict):
        spec["_dir"] = os.path.dirname(os.path.abspath(path))
        apply_style(spec)
    return spec


# ============================================================================= game style profile
# One game_style.json shared by every asset of a game: palette, PPU, outline, scale, colour budget and the
# cell size per role. A spec uses it with "style": "path/to/game_style.json", or automatically when a
# game_style.json sits in the spec's folder or up to three folders above. "style": false opts out.
# Spec values always win over the style.

STYLE_FILE = "game_style.json"
STYLE_KEYS = ("name", "palette", "unity", "outline", "scale", "drop_shadow", "margin", "max_colors", "sizes",
              "light", "notes", "normal_map")


def find_style(spec_dir, explicit=None):
    if explicit is False:
        return None
    if isinstance(explicit, str):
        p = explicit if os.path.isabs(explicit) else os.path.join(spec_dir, explicit)
        if not os.path.isfile(p):
            raise SpecError(f"style: cannot find '{explicit}'")
        return os.path.abspath(p)
    d = os.path.abspath(spec_dir)
    for _ in range(4):
        p = os.path.join(d, STYLE_FILE)
        if os.path.isfile(p):
            return p
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    return None


def load_style(path):
    try:
        with open(path, encoding="utf-8") as f:
            st = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        raise SpecError(f"style '{path}': {e}")
    if not isinstance(st, dict):
        raise SpecError(f"style '{path}' must be a JSON object")
    bad = [k for k in st if k not in STYLE_KEYS and not k.startswith("$")]
    if bad:
        raise SpecError(f"style: unknown key(s) {', '.join(bad)} ({', '.join(STYLE_KEYS)})")
    sizes = st.get("sizes") or {}
    if not isinstance(sizes, dict) or not all(isinstance(v, list) and len(v) == 2 for v in sizes.values()):
        raise SpecError("style: 'sizes' maps a role to [width, height], e.g. {\"player\": [32, 32]}")
    return st


def normal_opts(spec):
    """None, or the options for sfgame.normal_map: "normal_map": true or {"bevel": 3, "relief": 0.35, "strength": 1.6}."""
    nm = spec.get("normal_map")
    if not nm:
        return None
    if nm is True:
        return {}
    if not isinstance(nm, dict) or any(k not in ("bevel", "relief", "strength") for k in nm):
        raise SpecError("'normal_map' is true or {\"bevel\": px, \"relief\": 0-1, \"strength\": n}")
    if "bevel" in nm and (not isinstance(nm["bevel"], int) or not 1 <= nm["bevel"] <= 8):
        raise SpecError("'normal_map.bevel' must be an integer from 1 to 8")
    return dict(nm)


def spec_role(spec):
    ch = spec.get("character") or {}
    if spec.get("role"):
        return spec["role"]
    if ch.get("role"):
        return ch["role"]
    if spec.get("ui") or spec.get("uikit") or spec.get("cards"):
        return "ui"
    if spec.get("vfx") or spec.get("magic"):
        return "vfx"
    if spec.get("background"):
        return "background"
    return None


def apply_style(spec):
    path = find_style(spec["_dir"], spec.get("style"))
    if not path:
        return spec
    st = load_style(path)
    gen = generator_block(spec)
    # generators draw with named colour keys of the forge palette: only plain specs take the style palette
    if "palette" in st and "palette" not in spec and not gen:
        spec["palette"] = st["palette"]
    if isinstance(st.get("unity"), dict):
        spec["unity"] = dict(st["unity"], **(spec.get("unity") or {}))
        if spec.get("magic") is not None and isinstance(spec["magic"], dict) and "ppu" in st["unity"]:
            spec["magic"].setdefault("ppu", st["unity"]["ppu"])
    for k in ("outline", "scale", "drop_shadow", "margin"):
        if k in st and k not in spec and not gen:
            spec[k] = st[k]
    if "normal_map" in st and "normal_map" not in spec and not (spec.get("ui") or spec.get("uikit") or spec.get("cards")):
        spec["normal_map"] = st["normal_map"]
    if "max_colors" in st and isinstance(spec.get("character"), dict):
        spec["character"].setdefault("max_colors", st["max_colors"])
    spec["_style"] = dict(st, _path=path)
    return spec


def style_palette_rgb(st):
    """Opaque RGB colours of the style's palette (named base, hex dict, or $base + overrides)."""
    if not st or "palette" not in st:
        return None
    try:
        pal = build_palette(st["palette"])
    except SpecError:
        return None
    out = set()
    for v in pal.values():
        if isinstance(v, tuple) and len(v) == 4 and v[3] > 0:
            out.add(v[:3])
    return out


def audit(folder, style_path=None):
    """Check a whole asset folder (a game's Assets/Art, an output folder) for consistency.
    Returns (report lines, issue count)."""
    folder = os.path.abspath(folder)
    st_path = find_style(folder, style_path) if style_path else find_style(folder)
    st = load_style(st_path) if st_path else None
    pal = style_palette_rgb(st)
    style_ppu = ((st or {}).get("unity") or {}).get("ppu")
    sizes = (st or {}).get("sizes") or {}
    lines, issues = [], 0
    density = {}
    files = 0
    for root, _, names in os.walk(folder):
        for fn in sorted(names):
            if not fn.endswith(".json") or fn == STYLE_FILE:
                continue
            jp = os.path.join(root, fn)
            try:
                with open(jp, encoding="utf-8") as f:
                    doc = json.load(f)
            except (OSError, json.JSONDecodeError):
                continue
            meta = doc.get("meta") if isinstance(doc, dict) else None
            if not isinstance(meta, dict) or meta.get("app") != "SpriteForge":
                continue
            files += 1
            if meta.get("variant_of") or meta.get("overlay_for") or meta.get("layer_of"):
                continue  # flash, silhouette, shadow and gear sheets follow their base sheet
            rel = os.path.relpath(jp, folder)
            ui = bool(meta.get("ui")) or meta.get("kind") == "ui_kit" or meta.get("role") == "ui"
            ppu = (meta.get("unity") or {}).get("ppu")
            if ppu and not ui:
                dppu = ppu / (meta.get("scale") or 1)
                density.setdefault(round(dppu, 3), []).append(rel)
                if style_ppu and abs(dppu - style_ppu) > 1e-6:
                    lines.append(f"{rel}: {dppu:g} pixels per unit, the game uses {style_ppu}")
                    issues += 1
            role = meta.get("role")
            cell = meta.get("cell")
            if role in sizes and cell and [cell["w"], cell["h"]] != list(sizes[role]):
                w, h = sizes[role]
                lines.append(f"{rel}: {role} cells are {cell['w']}x{cell['h']}, the game uses {w}x{h}")
                issues += 1
            png = os.path.join(root, meta.get("image") or "")
            if pal and meta.get("image") and os.path.isfile(png) and not meta.get("background"):
                im = Image.open(png).convert("RGBA")
                off, total = 0, 0
                offc = set()
                for cnt, c in im.getcolors(im.width * im.height) or []:
                    if c[3] < 128:
                        continue
                    total += cnt
                    if c[:3] not in pal:
                        off += cnt
                        offc.add(c[:3])
                if off:
                    lines.append(f"{rel}: {len(offc)} colour(s) outside the game palette on "
                                 f"{100 * off / max(total, 1):.0f}% of its pixels")
                    issues += 1
    if len(density) > 1:
        groups = "; ".join(f"{k:g} px/unit: {len(v)} file(s), e.g. {v[0]}" for k, v in sorted(density.items()))
        lines.insert(0, f"mixed pixel sizes (mixels) in the world: {groups}")
        issues += 1
    head = f"{files} SpriteForge file(s) in {folder}" + (f", style {os.path.relpath(st_path, folder)}" if st_path else
                                                          ", no game_style.json found")
    return [head] + (lines or ["no problems found"]), issues


def lint_style(spec, frames_by_anim, used, W, H):
    """Checks against the game's style profile: cell size for the role, colour budget, palette."""
    st = spec.get("_style")
    if not st:
        return []
    warns = []
    name = st.get("name") or os.path.basename(st["_path"])
    role = spec_role(spec)
    want = (st.get("sizes") or {}).get(role) if role else None
    if want and [W, H] != list(want):
        warns.append(f"style {name}: {role} sprites are {want[0]}x{want[1]} in this game, this one is {W}x{H}")
    mc = st.get("max_colors")
    if mc and len(used) > mc and role not in ("background",):
        warns.append(f"style {name}: {len(used)} colours, the game's budget is {mc}")
    pal = style_palette_rgb(st)
    if pal and "palette" in spec and spec["palette"] != st.get("palette"):
        off = sorted(c for c in used if c not in pal)
        if off:
            sample = ", ".join("#%02x%02x%02x" % c for c in off[:3])
            warns.append(f"style {name}: {len(off)} colour(s) outside the game palette ({sample}...)")
    return warns


COMPRESSIONS = ("none", "auto", "astc4", "astc6", "etc2", "rgba32")
MOBILE_SIDE = 2048  # older phones refuse textures past this


def lint_mobile(spec, frames_by_anim, W, H):
    """Sheet size against the mobile texture limit, and the unity mobile keys."""
    warns = []
    u = spec.get("unity") or {}
    comp = u.get("compression")
    if comp is not None and comp not in COMPRESSIONS:
        warns.append(f"unity.compression '{comp}' is not one of {', '.join(COMPRESSIONS)}")
    ms = u.get("max_size")
    if ms is not None and (not isinstance(ms, int) or ms < 32 or ms & (ms - 1)):
        warns.append(f"unity.max_size {ms} should be a power of two of at least 32 (e.g. 1024, 2048)")
        ms = None
    if not frames_by_anim:
        return warns
    sc = spec.get("scale", 1)
    cw, ch = W * sc, H * sc
    cols = max(len(f) for f in frames_by_anim.values())
    if ms and cw > ms:
        warns.append(f"unity.max_size {ms} is smaller than one {cw}px frame")
        return warns
    per_row = max(1, ms // cw) if ms and cols * cw > ms else cols
    rows = sum(-(-len(f) // per_row) for f in frames_by_anim.values())
    sw, sh = min(cols, per_row) * cw, rows * ch
    if max(sw, sh) > MOBILE_SIDE:
        hint = "set unity.max_size to wrap long animations onto more rows" if sw > MOBILE_SIDE and not ms \
            else "split the animations over two specs or lower 'scale'"
        warns.append(f"sheet is {sw}x{sh}px, over the {MOBILE_SIDE}px mobile limit: {hint}")
    return warns


POST_KEYS = ("from", "flip_x", "reverse", "pingpong")


def resolve_animations(spec):
    raw = spec.get("animations") or {"idle": {"frames": 1, "fps": 1}}
    out = {}

    def res(name, stack=()):
        if name in out:
            return out[name]
        if name not in raw:
            raise SpecError(f"animation '{stack[-1] if stack else name}' copies unknown animation '{name}'")
        if name in stack:
            raise SpecError(f"animation 'from' cycle: {' -> '.join(stack + (name,))}")
        a = raw[name]
        if a.get("from"):
            base = dict(res(a["from"], stack + (name,)))
            base = {k: v for k, v in base.items() if k not in POST_KEYS}
            base.update({k: v for k, v in a.items() if k != "from"})
            a = base
        out[name] = a
        return a

    for n in raw:
        res(n)
    return {n: out[n] for n in raw}


import sfinterior  # noqa: E402  (room builder + furniture)
import sfscene  # noqa: E402  (level scenery: terrain themes, backgrounds, props, items, day / night)
import sfactor  # noqa: E402  (procedural actors: humanoids in 1/4/8 directions, animals, mushroom enemy)
import sfui  # noqa: E402  (UI kit: buttons, toggles, bars, frames, badges, spinners)
import sfmagic  # noqa: E402  (magic VFX: one effect recoloured per element, phased spells)
import sfcards  # noqa: E402  (card-battle kit: card frames, cost drops, elixir bar, hand VFX)

# whole-sheet generators: spec key -> (validate(spec, col), render(spec, col, out_dir, zoom, helpers)).
# Their specs need no 'size' and their 'parts' may be empty.
GENERATOR_BLOCKS = {
    "interior": (sfinterior.validate_interior, sfinterior.render_interior),
    "scenery": (sfscene.validate_scenery, sfscene.render_scenery),
    "actor": (sfactor.validate_actor, sfactor.render_actor),
    "uikit": (sfui.validate_uikit, sfui.render_uikit),
    "magic": (sfmagic.validate_magic, sfmagic.render_magic),
    "cards": (sfcards.validate_cards, sfcards.render_cards),
}


def generator_block(spec):
    return next((k for k in GENERATOR_BLOCKS if isinstance(spec, dict) and spec.get(k) is not None), None)


def validate(spec):
    if not isinstance(spec, dict):
        raise SpecError("spec must be a JSON object")
    name = spec.get("name")
    if not name or not all(c.isalnum() or c in "-_" for c in name):
        raise SpecError("'name' is required and may only use letters, digits, '-' and '_'")
    size = spec.get("size")
    if generator_block(spec) and size is None:
        size = spec["size"] = [16, 16]  # whole-sheet generators size their own pieces
    if not (isinstance(size, list) and len(size) == 2 and all(isinstance(v, int) and v > 0 for v in size)):
        raise SpecError("'size' must be [width, height] in pixels")
    scale = spec.get("scale", 1)
    if not isinstance(scale, int) or scale < 1:
        raise SpecError("'scale' must be an integer >= 1")
    gen = generator_block(spec)
    if gen:
        pal = build_palette(spec.get("palette", "forge"))  # generators draw with the forge ramps by default
        try:
            GENERATOR_BLOCKS[gen][0](spec, lambda c: color(pal, c))
        except ValueError as e:
            raise SpecError(str(e))
        return pal, {}
    ts = spec.get("tileset")
    if ts:
        T = ts.get("tile") if isinstance(ts, dict) else None
        if not isinstance(T, int) or T < 2 or T % 2:
            raise SpecError("'tileset.tile' must be an even integer (tile size in design pixels)")
        if size != [2 * T, 3 * T]:
            raise SpecError(f"a tileset canvas must be [2*tile, 3*tile] = [{2 * T}, {3 * T}] (RPG Maker A2 layout)")
        if T * scale > MAX_SIZE:
            raise SpecError(f"tile size {T * scale} exceeds the {MAX_SIZE}px limit (tile x scale)")
        nv = ts.get("variants", 1)
        if not isinstance(nv, int) or not 1 <= nv <= 4:
            raise SpecError("'tileset.variants' must be 1-4 (alternate versions of every tile, from frames 0..n-1 "
                            "of the first animation)")
    else:
        m = spec.get("margin", 0)
        if not (isinstance(m, int) and m >= 0 or isinstance(m, list) and len(m) == 4
                and all(isinstance(v, int) and v >= 0 for v in m)):
            raise SpecError("'margin' must be an integer or [left, top, right, bottom] in design pixels")
        if m and spec.get("nine_slice"):
            raise SpecError("'margin' cannot be combined with 'nine_slice'")
        cw, ch = cell_size(spec)
        ow, oh = cw * scale, ch * scale
        if ow > MAX_SIZE or oh > MAX_SIZE:
            raise SpecError(f"output size {ow}x{oh} exceeds the {MAX_SIZE}x{MAX_SIZE} limit ((size + margin) x scale)")
    if spec.get("rotation", "rotsprite") not in ("rotsprite", "nearest"):
        raise SpecError("'rotation' must be 'rotsprite' or 'nearest'")
    pal = build_palette(spec.get("palette"))
    parts = spec.get("parts")
    if not isinstance(parts, list) or not parts:
        raise SpecError("'parts' must be a non-empty list")
    ids = set()
    for i, p in enumerate(parts):
        pid = p.get("id")
        if not pid:
            raise SpecError(f"parts[{i}] needs an 'id'")
        if pid in ids:
            raise SpecError(f"duplicate part id '{pid}'")
        ids.add(pid)
    for p in parts:
        par = p.get("parent")
        if par and par not in ids:
            raise SpecError(f"part '{p['id']}' has unknown parent '{par}'")
    parent = {p["id"]: p.get("parent") for p in parts}
    for pid in parent:
        seen, cur = set(), pid
        while cur:
            if cur in seen:
                raise SpecError(f"parent cycle involving '{pid}'")
            seen.add(cur)
            cur = parent.get(cur)
    ns = spec.get("nine_slice")
    if ns is not None:
        if not (isinstance(ns, list) and len(ns) == 4 and all(isinstance(v, int) and v >= 0 for v in ns)):
            raise SpecError("'nine_slice' must be [left, top, right, bottom] in design pixels")
        if ns[0] + ns[2] >= size[0] or ns[1] + ns[3] >= size[1]:
            raise SpecError("'nine_slice' borders leave no stretchable centre (left+right < width, top+bottom < height)")
    anims = resolve_animations(spec)
    for an, a in anims.items():
        if not all(c.isalnum() or c in "-_" for c in an):
            raise SpecError(f"animation name '{an}' may only use letters, digits, '-' and '_'")
        n = a.get("frames")
        if not isinstance(n, int) or not 1 <= n <= 64:
            raise SpecError(f"animation '{an}': 'frames' must be an integer 1..64")
        d = a.get("durations")
        if d is not None:
            if isinstance(d, list):
                if len(d) != n or not all(isinstance(x, (int, float)) and x >= 10 for x in d):
                    raise SpecError(f"animation '{an}': 'durations' needs {n} values in ms (>= 10)")
            elif isinstance(d, dict):
                for k, x in d.items():
                    if not (str(k).isdigit() and int(k) < n and isinstance(x, (int, float)) and x >= 10):
                        raise SpecError(f"animation '{an}': 'durations' holds must be {{\"frame\": ms>=10}} "
                                        f"with frame < {n}")
            elif not (isinstance(d, (int, float)) and d >= 10):
                raise SpecError(f"animation '{an}': 'durations' must be ms per frame (list, number or holds)")
        for tid in (a.get("tracks") or {}):
            if tid not in ids:
                raise SpecError(f"animation '{an}': track for unknown part '{tid}'")
    for an, a in anims.items():
        sh = a.get("sheen")
        if sh is not None and not isinstance(sh, dict):
            raise SpecError(f"animation '{an}': 'sheen' must be an object like {{\"color\": \"c\", \"width\": 2}}")
    ds = spec.get("drop_shadow")
    if ds is not None:
        if not isinstance(ds, dict) or not (isinstance(ds.get("offset", [0, 1]), list) and len(ds.get("offset", [0, 1])) == 2):
            raise SpecError("'drop_shadow' must be {\"color\": c, \"offset\": [dx, dy]}")
        color(pal, ds.get("color", "0"))
    ch = spec.get("character")
    if ch is not None:
        if not isinstance(ch, dict) or ch.get("genre", "platformer") not in GENRES:
            raise SpecError("'character.genre' must be one of " + ", ".join(GENRES))
        if ch.get("role", "player") not in ("player", "enemy", "npc"):
            raise SpecError("'character.role' must be player, enemy or npc")
    lay = spec.get("layers")
    if lay is not None:
        ids = {pp["id"] for pp in parts}
        if not isinstance(lay, dict) or not all(isinstance(v, list) and v for v in lay.values()):
            raise SpecError("'layers' must map a layer name to a list of part ids, e.g. {\"sword\": [\"sword\", \"smear\"]}")
        for ln, pids in lay.items():
            for pid in pids:
                if pid not in ids:
                    raise SpecError(f"layers.{ln}: unknown part '{pid}'")
    bg = spec.get("background")
    if bg is not None:
        if not isinstance(bg, dict) or not isinstance(bg.get("depth", 0.5), (int, float)) \
                or not -1 <= bg.get("depth", 0.5) <= 1:
            raise SpecError("'background' must be an object with 'depth' from -1 (foreground) through 0 (gameplay "
                            "plane) to 1 (farthest sky), e.g. {\"depth\": 0.6, \"haze\": {\"color\": \"b\", \"amount\": 0.4}}")
        hz = bg.get("haze")
        if hz is not None:
            if not isinstance(hz, dict) or "color" not in hz or not 0 <= hz.get("amount", 0.5) <= 1:
                raise SpecError("'background.haze' must be {\"color\": <sky/fog colour>, \"amount\": 0..1}")
            color(pal, hz["color"])
        if bg.get("role", "layer") not in ("sky", "layer", "foreground", "prop"):
            raise SpecError("'background.role' must be sky, layer, foreground or prop")
    vfx = spec.get("vfx")
    if vfx is not None:
        if not isinstance(vfx, dict):
            raise SpecError("'vfx' must be an object, e.g. {\"blend\": \"additive\", \"layer\": \"front\"}")
        if vfx.get("blend", "normal") not in ("normal", "additive"):
            raise SpecError("'vfx.blend' must be 'normal' or 'additive'")
        if vfx.get("layer", "front") not in ("front", "back"):
            raise SpecError("'vfx.layer' must be 'front' (impacts, slashes, explosions) or 'back' (dust, ground FX)")
    for pp in parts:
        ps = pp.get("particles")
        if ps is not None:
            if not isinstance(ps, dict):
                raise SpecError(f"part '{pp['id']}': 'particles' must be an object")
            for c in ps.get("colors", []):
                color(pal, c)
        for c in pp.get("ramp", []) or []:
            color(pal, c)
    ui = spec.get("ui")
    if ui is not None:
        rr = ui.get("reference_resolution") if isinstance(ui, dict) else None
        if rr is not None and not (isinstance(rr, list) and len(rr) == 2 and all(isinstance(v, int) and v > 0 for v in rr)):
            raise SpecError("'ui.reference_resolution' must be [width, height], e.g. [480, 270]")
    for vname, mapping in (spec.get("recolors") or {}).items():
        if not isinstance(mapping, dict):
            raise SpecError(f"recolor '{vname}' must map palette keys to colours")
        for k, v in mapping.items():
            color(pal, k)
            color(pal, v)
    for ename, val in (spec.get("effects") or {}).items():
        if ename not in ("flash", "silhouette", "outline_only"):
            raise SpecError(f"unknown effect '{ename}' (flash, silhouette, outline_only)")
        if not isinstance(val, (str, bool)):
            raise SpecError(f"effect '{ename}' takes a colour (or true for the default)")
    return pal, anims


def drop_shadow(frame: Image.Image, col, offset) -> Image.Image:
    """Solid shadow of the whole silhouette, shifted by `offset` px, behind the art (UI contrast)."""
    dx, dy = int(offset[0]), int(offset[1])
    mask = frame.getchannel("A").point(lambda a: 255 if a >= 128 else 0)
    sh = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    sh.paste(Image.new("RGBA", frame.size, col), (dx, dy), mask)
    sh.alpha_composite(frame)
    return sh


def apply_sheen(frames, sheen, pal, scale, outline_col):
    """Diagonal light band sweeping across the art over the animation (UI attention micro-animation).
    Only opaque, non-outline pixels are lit, so the silhouette never changes."""
    col = color(pal, sheen.get("color", "c"))
    width = int(sheen.get("width", 2))
    op = float(sheen.get("opacity", 1.0))
    direction = sheen.get("direction", "/")
    n = len(frames)
    out = []
    for k, fr in enumerate(frames):
        W, H = fr.width // scale, fr.height // scale
        span = W + H + 2 * width
        pos = -width + (span - width) * (k / (n - 1) if n > 1 else 0.5)
        f = fr.copy()
        px = f.load()
        for y in range(fr.height):
            for x in range(fr.width):
                c = px[x, y]
                if c[3] < 255 or c == outline_col:
                    continue
                X, Y = x // scale, y // scale
                d = X + Y if direction == "/" else X - Y + H  # "/" band: constant x+y; "\\" band: x-y
                if pos <= d < pos + width:
                    px[x, y] = tuple(round(c[j] + (col[j] - c[j]) * op) for j in range(3)) + (255,)
        out.append(f)
    return out


def anim_frames(spec, pal, anim, cache):
    """Render one animation: frames, post-processing (flip/reverse/pingpong) and sheen."""
    frames = post_process([render_frame(spec, pal, anim, i, cache) for i in range(anim["frames"])], anim)
    hz = (spec.get("background") or {}).get("haze")
    if hz:
        frames = [apply_haze(f, color(pal, hz["color"]), hz.get("amount", 0.5)) for f in frames]
    if anim.get("sheen"):
        ol = spec.get("outline")
        oc = color(pal, ol.get("color", "0")) if ol and ol.get("mode", "solid") == "solid" else None
        frames = apply_sheen(frames, anim["sheen"], pal, spec.get("scale", 1), oc)
    return frames


def apply_haze(img, haze, amount):
    """Atmospheric perspective: pull every colour toward the sky/fog colour. Each colour maps to exactly
    one new colour, so the layer keeps its colour count (no gradients or noise are introduced)."""
    out = img.copy()
    px = out.load()
    cache = {}
    for y in range(out.height):
        for x in range(out.width):
            c = px[x, y]
            if c[3] == 0:
                continue
            if c not in cache:
                cache[c] = tuple(int(round(c[j] + (haze[j] - c[j]) * amount)) for j in range(3)) + (c[3],)
            px[x, y] = cache[c]
    return out


def margins(spec):
    """Safety margin around the design canvas: int or [left, top, right, bottom] (design px)."""
    m = spec.get("margin", 0)
    if isinstance(m, int):
        return [m, m, m, m]
    return list(m)


def cell_size(spec):
    """Design-pixel size of one output cell (canvas + margin), before `scale`."""
    ml, mt, mr, mb = margins(spec)
    return spec["size"][0] + ml + mr, spec["size"][1] + mt + mb


def render_frame(spec, pal, anim, i, cache):
    W, H = spec["size"]
    ml, mt, _, _ = margins(spec)
    CW, CH = cell_size(spec)
    n = anim["frames"]
    loop = anim.get("loop", True)
    tracks = anim.get("tracks") or {}
    parts = spec["parts"]
    by_id = {p["id"]: p for p in parts}
    rot_mode = spec.get("rotation", "rotsprite")
    base_dir = spec.get("_dir", ".")
    world, vis, alpha = {}, {}, {}

    def resolve(pid):
        if pid in world:
            return
        p = by_id[pid]
        tr = tracks.get(pid, {})
        fi = shift_frame(i, n, tr.get("delay"), loop)
        v = lambda k, d, mode="linear": track_value(tr.get(k), fi, n, d, loop, mode)
        pv = p.get("pivot", [W / 2, H / 2])
        pivot = [pv[0] + ml, pv[1] + mt]
        m = local_matrix(pivot, v("x", 0), v("y", 0), v("rot", 0), v("sx", 1), v("sy", 1))
        visible = bool(round(v("visible", 1, "step")))
        op = float(v("opacity", 1))
        par = p.get("parent")
        if par:
            resolve(par)
            m = mat_mul(world[par], m)
            visible = visible and vis[par]
            op *= alpha[par]
        world[pid], vis[pid], alpha[pid] = m, visible, op

    frame = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    outlined = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    hide, only = spec.get("_hide") or (), spec.get("_only")
    for p in parts:
        pid = p["id"]
        resolve(pid)
        if not vis[pid] or alpha[pid] <= 0 or pid in hide or (only is not None and pid not in only):
            continue
        ptr_fx = tracks.get(pid, {})
        fx_i = shift_frame(i, n, ptr_fx.get("delay"), loop)
        fxv = lambda k: float(track_value(ptr_fx.get(k), fx_i, n, 0, loop))
        if p.get("particles"):
            layer = draw_particles((CW, CH), p["particles"], pal, i, (ml, mt), f"part '{pid}'.particles", n)
            layer = dither_fade(layer, fxv("fade"))
            frame.alpha_composite(layer)
            if p.get("outline", True):
                outlined.alpha_composite(layer)
            if not (p.get("shapes") or p.get("pixels") or p.get("variants") or p.get("image")):
                continue
        variants = p.get("variants")
        if variants:
            ptr = tracks.get(pid, {})
            vi = int(round(track_value(ptr.get("variant"), shift_frame(i, n, ptr.get("delay"), loop), n, 0, loop,
                                       "step")))
            vi = max(0, min(len(variants) - 1, vi))
            key = (pid, vi)
            src, where = variants[vi], f"part '{pid}'.variants[{vi}]"
        else:
            key = (pid, None)
            src, where = p, f"part '{pid}'"
        if key not in cache:
            layer = draw_source((W, H), src, pal, where, base_dir)
            if p.get("mirror"):
                layer = mirror_layer(layer, p.get("mirror_axis", (W - 1) / 2))
            if (CW, CH) != (W, H):
                padded = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
                padded.paste(layer, (ml, mt))
                layer = padded
            cache[key] = layer
        m = world[pid]
        rot_src = None
        if rot_mode == "rotsprite" and has_rotation(m):
            rkey = ("rot",) + key
            if rkey not in cache:
                cache[rkey] = rotsprite_source(cache[key])
            rot_src = cache[rkey]
            if rot_src is None:
                continue
        layer = apply_matrix(cache[key], m, rot_src)
        if p.get("ramp"):
            rc = [color(pal, c) for c in p["ramp"]]
            layer = cool_layer(layer, rc, fxv("cool"))
            sh = fxv("shade")  # sub-pixel: +1 = one ramp step darker, -1 = one step lighter
            if sh and len(rc) > 1:
                layer = cool_layer(layer, rc if sh > 0 else rc[::-1], abs(sh) / (len(rc) - 1))
        if fxv("erode") > 0:
            layer = erode_layer(layer, fxv("erode"), p.get("erode_seed", 1), p.get("erode_grain", 2))
        if fxv("fade") > 0:
            layer = dither_fade(layer, fxv("fade"))
        if p.get("self_outline") and spec.get("outline"):
            # outline this part on its own, after the transform, so arms over the body keep a line
            layer = outline(layer, layer, color(pal, spec["outline"].get("color", "0")), False)
        if alpha[pid] < 1:
            a = layer.getchannel("A").point(lambda x: int(x * alpha[pid]))
            layer = layer.copy()
            layer.putalpha(a)
        frame.alpha_composite(layer)
        if p.get("outline", True):
            outlined.alpha_composite(layer)

    ol = spec.get("outline")
    if ol:
        frame = outline(frame, outlined, color(pal, ol.get("color", "0")), bool(ol.get("diagonal", False)),
                        ol.get("mode", "solid"), list(dict.fromkeys(pal.values())))
    ds = spec.get("drop_shadow")
    if ds:
        frame = drop_shadow(frame, color(pal, ds.get("color", "0")), ds.get("offset", [0, 1]))
    sc = spec.get("scale", 1)
    if sc > 1:
        frame = frame.resize((CW * sc, CH * sc), Image.NEAREST)
    return frame


def anim_durations(anim):
    """Milliseconds per output frame (after reverse/pingpong). `durations`: one value per frame,
    a single value, or {"frame index": ms} holds on top of the fps default."""
    n = anim["frames"]
    base = int(round(1000 / anim.get("fps", 8)))
    d = anim.get("durations")
    if d is None:
        ds = [base] * n
    elif isinstance(d, (int, float)):
        ds = [int(d)] * n
    elif isinstance(d, dict):
        ds = [int(d.get(str(i), base)) for i in range(n)]
    else:
        ds = [int(v) for v in d]
    if anim.get("reverse"):
        ds = ds[::-1]
    if anim.get("pingpong") and len(ds) > 2:
        ds = ds + ds[-2:0:-1]
    return ds


def post_process(frames, anim):
    if anim.get("flip_x"):
        frames = [f.transpose(Image.FLIP_LEFT_RIGHT) for f in frames]
    if anim.get("reverse"):
        frames = frames[::-1]
    if anim.get("pingpong") and len(frames) > 2:
        frames = frames + frames[-2:0:-1]
    return frames


# ============================================================================= variants (recolours, effects)

def recolor_frame(img: Image.Image, cmap: dict) -> Image.Image:
    data = []
    for px in img.getdata():
        dst = cmap.get(px[:3] + (255,)) if px[3] else None
        data.append((dst[0], dst[1], dst[2], px[3]) if dst else px)
    out = Image.new("RGBA", img.size)
    out.putdata(data)
    return out


def solid_frame(img: Image.Image, col) -> Image.Image:
    out = Image.new("RGBA", img.size)
    out.putdata([(col[0], col[1], col[2], px[3]) if px[3] else px for px in img.getdata()])
    return out


def outline_only_frame(img: Image.Image, col) -> Image.Image:
    empty = Image.new("RGBA", img.size, (0, 0, 0, 0))
    return outline(empty, img, col, False)


def build_variants(spec, pal, rendered):
    out = {}
    for vname, mapping in (spec.get("recolors") or {}).items():
        cmap = {}
        for k, v in mapping.items():
            src = color(pal, k)
            cmap[src[:3] + (255,)] = color(pal, v)
        out[vname] = {an: [recolor_frame(f, cmap) for f in fr] for an, fr in rendered.items()}
    defaults = {"flash": "#ffffff", "silhouette": "#000000", "outline_only": "#ffffff"}
    for ename, val in (spec.get("effects") or {}).items():
        col = color(pal, val if isinstance(val, str) else defaults[ename])
        if ename == "outline_only":
            out[ename] = {an: [outline_only_frame(f, col) for f in fr] for an, fr in rendered.items()}
        else:
            out[ename] = {an: [solid_frame(f, col) for f in fr] for an, fr in rendered.items()}
    return out


# ============================================================================= 9-slice

def nine_slice_stretch(img: Image.Image, border, tw: int, th: int) -> Image.Image:
    """Resize like a 9-slice sprite: corners fixed, edges and centre stretched (nearest)."""
    l, t, r, b = border
    W, H = img.size
    xs_src, ys_src = [0, l, W - r, W], [0, t, H - b, H]
    xs_dst, ys_dst = [0, l, tw - r, tw], [0, t, th - b, th]
    out = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    for iy in range(3):
        for ix in range(3):
            sw, sh = xs_src[ix + 1] - xs_src[ix], ys_src[iy + 1] - ys_src[iy]
            dw, dh = xs_dst[ix + 1] - xs_dst[ix], ys_dst[iy + 1] - ys_dst[iy]
            if sw <= 0 or sh <= 0 or dw <= 0 or dh <= 0:
                continue
            piece = img.crop((xs_src[ix], ys_src[iy], xs_src[ix + 1], ys_src[iy + 1]))
            out.paste(piece.resize((dw, dh), Image.NEAREST), (xs_dst[ix], ys_dst[iy]))
    return out


# ============================================================================= tilesets (47-tile blob autotile)

N, NE, E, SE, S, SW, W_, NW = 1, 2, 4, 8, 16, 32, 64, 128


def reduce_mask(m):
    """Drop corner bits whose two adjacent edges are not both set (standard 47-tile blob)."""
    if not (m & N and m & E):
        m &= ~NE
    if not (m & S and m & E):
        m &= ~SE
    if not (m & S and m & W_):
        m &= ~SW
    if not (m & N and m & W_):
        m &= ~NW
    return m


BLOB_MASKS = sorted({reduce_mask(m) for m in range(256)})  # 47 masks


def compose_blob_tile(src: Image.Image, T: int, mask: int) -> Image.Image:
    """Build one tile from an RPG Maker A2-style source (2T x 3T)."""
    h = T // 2
    tile = Image.new("RGBA", (T, T), (0, 0, 0, 0))
    quads = {(0, 0): (N, W_, NW), (1, 0): (N, E, NE), (0, 1): (S, W_, SW), (1, 1): (S, E, SE)}
    for (px, py), (vb, hb, db) in quads.items():
        v, hz, dg = bool(mask & vb), bool(mask & hb), bool(mask & db)
        if v and hz and dg:
            qx, qy, oy = (2 if px == 0 else 1), (2 if py == 0 else 1), T
        elif v and hz:
            # inner corner: quadrant (px, py) of the tile at (1, 0)
            qx, qy, oy = 2 + px, py, 0
        elif v:
            qx, qy, oy = (0 if px == 0 else 3), (2 if py == 0 else 1), T
        elif hz:
            qx, qy, oy = (2 if px == 0 else 1), (0 if py == 0 else 3), T
        else:
            qx, qy, oy = (0 if px == 0 else 3), (0 if py == 0 else 3), T
        piece = src.crop((qx * h, oy + qy * h, qx * h + h, oy + qy * h + h))
        tile.paste(piece, (px * h, py * h))
    return tile


DEMO_MAP = [
    "..............",
    ".####.....###.",
    ".######..####.",
    ".##..##..##.#.",
    ".######..####.",
    "..####...###..",
    "......##......",
    "..........#...",
]


def tileset_rule_tile(name, nv):
    """Unity Rule Tile for a blob tileset; with variants each rule picks randomly among the alternates."""
    n = len(BLOB_MASKS)
    rt = sfinterior.blob_rule_tile(name, [f"{name}_tile_{j:02d}_m{m}" for j, m in enumerate(BLOB_MASKS)],
                                   list(BLOB_MASKS))
    if nv > 1:
        for r in rt["rules"]:
            j = next(j for j, m in enumerate(BLOB_MASKS) if r["sprites"][0].endswith(f"_m{m}") and
                     r["sprites"][0] == f"{name}_tile_{j:02d}_m{m}")
            r["sprites"] = [f"{name}_tile_{v * n + j:02d}_m{BLOB_MASKS[j]}" for v in range(nv)]
            r["output"] = "random"
    return rt


def render_tileset(spec, pal, out_dir, zoom):
    name = spec["name"]
    T = spec["tileset"]["tile"]
    sc = spec.get("scale", 1)
    nv = int(spec["tileset"].get("variants", 1))
    anims_ = spec.get("animations") or {}
    first = next(iter(anims_.values()), None)
    srcs = []
    for v in range(nv):
        if first and nv > 1:
            a_ = dict(first, frames=max(nv, first.get("frames", 1)))
            srcs.append(render_frame(dict(spec, scale=1), pal, a_, v, {}))
        else:
            srcs.append(render_frame(dict(spec, scale=1), pal, {"frames": 1, "fps": 1}, 0, {}))
    src = srcs[0]
    var_tiles = [[compose_blob_tile(sv, T, m) for m in BLOB_MASKS] for sv in srcs]
    tiles = var_tiles[0]
    cols = int(spec["tileset"].get("columns", 8))
    rows = math.ceil(len(tiles) / cols)
    TS = T * sc
    sheet = Image.new("RGBA", (cols * TS, rows * TS * nv), (0, 0, 0, 0))
    meta_tiles = []
    for v, vt in enumerate(var_tiles):
        for j, (m, t) in enumerate(zip(BLOB_MASKS, vt)):
            i = v * len(BLOB_MASKS) + j
            x, y = (j % cols) * TS, (v * rows + j // cols) * TS
            sheet.paste(t.resize((TS, TS), Image.NEAREST), (x, y))
            meta_tiles.append({"index": i, "mask": m, "variant": v, "x": x, "y": y, "w": TS, "h": TS})
    sheet_png = os.path.join(out_dir, f"{name}_tileset.png")
    sheet.save(sheet_png)
    lookup = {str(m): BLOB_MASKS.index(reduce_mask(m)) for m in range(256)}
    with open(os.path.join(out_dir, f"{name}_tileset.json"), "w", encoding="utf-8") as f:
        json.dump({"tiles": meta_tiles,
                   "meta": {"app": "SpriteForge", "version": VERSION, "image": f"{name}_tileset.png",
                            "size": {"w": sheet.width, "h": sheet.height},
                            "tile": {"w": TS, "h": TS}, "columns": cols, "count": len(tiles),
                            "bitmask": "8-neighbour blob: N=1 NE=2 E=4 SE=8 S=16 SW=32 W=64 NW=128; "
                                       "corner bits only count when both adjacent edges are set",
                            "lookup": lookup, "variants": nv, "unity": spec.get("unity"),
                            "rule_tiles": [tileset_rule_tile(name, nv)]}}, f, indent=2)
    # demo map preview
    grid = [[c == "#" for c in row] for row in DEMO_MAP]
    gh, gw = len(grid), len(grid[0])
    demo = Image.new("RGBA", (gw * T, gh * T), (0, 0, 0, 0))
    for y in range(gh):
        for x in range(gw):
            if not grid[y][x]:
                continue
            m = 0
            for bit, dx, dy in ((N, 0, -1), (NE, 1, -1), (E, 1, 0), (SE, 1, 1), (S, 0, 1), (SW, -1, 1),
                                (W_, -1, 0), (NW, -1, -1)):
                X, Y = x + dx, y + dy
                if 0 <= X < gw and 0 <= Y < gh and grid[Y][X]:
                    m |= bit
            v = ((x * 7 + y * 13) ^ (x * y)) % 5 % nv if nv > 1 else 0  # sprinkle the alternates
            demo.paste(var_tiles[v][BLOB_MASKS.index(reduce_mask(m))], (x * T, y * T))
    z = max(1, zoom)
    bg_col = spec["tileset"].get("preview_background")
    bgc = color(pal, bg_col) if bg_col else None
    demo_big = demo.resize((demo.width * z, demo.height * z), Image.NEAREST)
    src_big = src.resize((src.width * z, src.height * z), Image.NEAREST)
    sheet_prev = sheet.resize((sheet.width * max(1, z // sc), sheet.height * max(1, z // sc)), Image.NEAREST)
    gap, label = 6, 14
    pw = gap * 3 + max(demo_big.width + gap + src_big.width, sheet_prev.width)
    ph = gap * 3 + label * 2 + max(demo_big.height, src_big.height) + sheet_prev.height
    prev = Image.new("RGBA", (pw, ph), (40, 40, 48, 255))
    d = ImageDraw.Draw(prev)
    font = ImageFont.load_default()
    d.text((gap, gap), "demo map (autotiled)  |  source (A2 layout)", fill=(235, 235, 235, 255), font=font)
    y = gap + label
    for img, x in ((demo_big, gap), (src_big, gap * 2 + demo_big.width)):
        cell = Image.new("RGBA", img.size, bgc) if bgc else checkerboard(img.width, img.height, max(4, z * 2))
        cell.alpha_composite(img)
        prev.paste(cell, (x, y))
    y += max(demo_big.height, src_big.height) + gap
    d.text((gap, y), f"{len(tiles)} blob tiles" + (f" x {nv} variants" if nv > 1 else ""), fill=(235, 235, 235, 255), font=font)
    y += label
    cell = checkerboard(sheet_prev.width, sheet_prev.height, 8)
    cell.alpha_composite(sheet_prev)
    prev.paste(cell, (gap, y))
    prev_png = os.path.join(out_dir, f"{name}_preview.png")
    prev.save(prev_png)
    return {"out_dir": out_dir, "tileset": sheet_png, "preview": prev_png, "tiles": len(meta_tiles), "variants": nv,
            "tile": [TS, TS]}


# ============================================================================= output

def checkerboard(w, h, cell=8):
    bg = Image.new("RGBA", (w, h), (200, 200, 200, 255))
    d = ImageDraw.Draw(bg)
    for y in range(0, h, cell):
        for x in range(0, w, cell):
            if (x // cell + y // cell) % 2:
                d.rectangle([x, y, x + cell - 1, y + cell - 1], fill=(160, 160, 160, 255))
    return bg


def write_sheet(prefix, rendered, anims, out_dir, W, H, meta_extra):
    meta_extra = dict(meta_extra)
    spec_events = meta_extra.pop("_spec_events", None)
    want_normals = meta_extra.pop("_normal_map", None)
    cols = max(len(f) for f in rendered.values())
    # unity.max_size: long animations wrap onto extra rows so no side of the sheet passes the mobile limit
    max_size = int(((meta_extra.get("unity") or {}).get("max_size")) or 0)
    per_row = max(1, max_size // W) if max_size and cols * W > max_size else cols
    rows_of = {an: -(-len(f) // per_row) for an, f in rendered.items()}
    cols = min(cols, per_row)
    sheet = Image.new("RGBA", (cols * W, sum(rows_of.values()) * H), (0, 0, 0, 0))
    meta_frames, tags = [], []
    idx = 0
    r = 0
    for an, frames in rendered.items():
        fps = anims[an].get("fps", 8)
        durs = anim_durations(anims[an])
        start = idx
        for c, fr in enumerate(frames):
            x, y = (c % per_row) * W, (r + c // per_row) * H
            sheet.paste(fr, (x, y))
            meta_frames.append({"filename": f"{prefix}_{an}_{c}", "frame": {"x": x, "y": y, "w": W, "h": H},
                                "duration": durs[c]})
            idx += 1
        tag = {"name": an, "from": start, "to": idx - 1, "direction": "forward", "fps": fps,
               "loop": anims[an].get("loop", True), "row": r}
        if rows_of[an] > 1:
            tag["rows"] = rows_of[an]
        tags.append(tag)
        r += rows_of[an]
    png = os.path.join(out_dir, f"{prefix}_sheet.png")
    sheet.save(png)
    meta = {"app": "SpriteForge", "version": VERSION, "image": f"{prefix}_sheet.png",
            "size": {"w": sheet.width, "h": sheet.height}, "cell": {"w": W, "h": H}, "frameTags": tags}
    meta.update(meta_extra)
    # flash and silhouette variants and drop shadows are flat colours: lighting them makes no sense
    if want_normals is not None and not (meta_extra.get("variant_of") or meta_extra.get("overlay_for")
                                         or meta_extra.get("layer") == "shadow"):
        nsheet = Image.new("RGBA", sheet.size, (128, 128, 255, 0))
        sc = int(meta_extra.get("scale") or 1)
        fi = 0
        for an, frames in rendered.items():
            for fr in frames:
                # one normal per art pixel: compute at design size, then scale up like the sheet
                small = fr.resize((max(1, W // sc), max(1, H // sc)), Image.NEAREST) if sc > 1 else fr
                nm = sfgame.normal_map(small, **(want_normals if isinstance(want_normals, dict) else {}))
                rect = meta_frames[fi]["frame"]
                fi += 1
                nsheet.paste(nm.resize((W, H), Image.NEAREST) if sc > 1 else nm, (rect["x"], rect["y"]))
        nsheet.save(os.path.join(out_dir, f"{prefix}_sheet_normal.png"))
        meta["normal_map"] = f"{prefix}_sheet_normal.png"
    sfgame.enrich_sheet_meta(meta, rendered, anims, spec_events, {an: anim_durations(anims[an]) for an in rendered},
                            meta_frames)
    with open(os.path.join(out_dir, f"{prefix}_sheet.json"), "w", encoding="utf-8") as f:
        json.dump({"frames": meta_frames, "meta": meta}, f, indent=2)
    states = []
    for an, frames in rendered.items():
        if len(frames) == 1:
            p = os.path.join(out_dir, f"{prefix}_{an}.png")
            frames[0].save(p)
            states.append(p)
    return png, states


# ============================================================================= quality lint

GENRES = ("platformer", "topdown", "isometric", "brawler", "mobile")
# animation name keywords each genre needs (any keyword of a group satisfies it)
GENRE_NEEDS = {
    "platformer": [("idle",), ("run", "walk"), ("jump", "rise", "fall"), ("attack", "slash", "punch", "shoot", "cast"),
                   ("hurt", "hit", "damage"), ("death", "die", "dead")],
    "topdown": [("idle",), ("walk", "run")],
    "isometric": [("idle",), ("walk", "move", "run")],
    "brawler": [("guard", "idle"), ("walk",), ("grab", "throw"), ("knockdown", "fall", "down"),
                ("getup", "get_up", "rise", "stand")],
    "mobile": [("idle", "run")],
}
EQUIP_WORDS = ("sword", "shield", "helmet", "weapon", "axe", "bow", "staff", "hat", "armor", "gun")
FOLLOW_WORDS = ("scarf", "cape", "cloak", "hair", "tail", "ponytail", "ribbon", "braid")


def _bbox_frames(frames):
    return [f.getchannel("A").point(lambda v: 255 if v >= 128 else 0).getbbox() for f in frames]


def lint_character(spec, pal, anims, frames, spec_txt, used_colours):
    """Checks from the character guide that depend on the game genre and on who controls the character."""
    warns = []
    ch = spec["character"]
    genre, role = ch.get("genre", "platformer"), ch.get("role", "player")
    names = list(anims)
    W, H = spec["size"]
    big = max(W, H)

    def has(*words):
        return [an for an in names if any(w in an for w in words)]
    needs = GENRE_NEEDS[genre] if role == "player" else \
        [("idle", "guard"), ("walk", "run", "move", "jump", "hop", "fly"), ("hurt", "hit", "damage", "death", "die")]
    for group in needs:
        if group[0] == "hurt" and (spec.get("effects") or {}).get("flash"):
            continue  # the flash sheet is the hit feedback
        if not has(*group):
            warns.append(f"{genre}: no '{group[0]}' animation (or {', '.join(group[1:]) or 'equivalent'}); "
                         f"a {genre} {role} needs it")
    if len(used_colours) > int(ch.get("max_colors", 12)):
        warns.append(f"character: {len(used_colours)} colours; 6-12 per character keeps it readable and easy to animate "
                     "(hue-shift a few ramps instead of adding colours)")
    # big head at small sizes
    head = next((pp for pp in spec["parts"] if pp["id"] in ("head", "face")), None)
    first = frames[names[0]][0]
    bb = first.getchannel("A").getbbox()
    if head and bb and big <= 40 and genre != "brawler":
        only = dict(spec, _only={head["id"]} | {pp["id"] for pp in spec["parts"] if pp.get("parent") == head["id"]})
        hb = render_frame(dict(only, scale=1), pal, anims[names[0]], 0, {}).getchannel("A").getbbox()
        if hb and (hb[3] - hb[1]) / max(1, bb[3] - bb[1]) < 0.3:
            warns.append(f"character: the head is {(hb[3] - hb[1]) / (bb[3] - bb[1]):.0%} of the height; at "
                         f"{W}x{H} make it 1/3-1/2 (chibi) so the eyes and facing read instantly")
    # who reacts when: player instant, enemy telegraphs
    for an in has("attack", "slash", "punch", "kick", "shoot", "jump", "dash", "combo"):
        a = anims[an]
        if a["frames"] < 2 or "land" in an or "fall" in an:
            continue
        durs = anim_durations(a)
        widths = [(b[2] - b[0]) if b else 0 for b in _bbox_frames(frames[an])]
        # strike pose = the widest frame after the first one (frame 0 may be a wind-up)
        strike = 1 + widths[1:].index(max(widths[1:])) if "jump" not in an and "dash" not in an else 1
        if isinstance(ch.get("strike_frame"), dict) and an in ch["strike_frame"]:
            strike = int(ch["strike_frame"][an])  # the author marks the hit frame explicitly
        t = sum(durs[:strike])
        if role == "player" and t > 120:
            warns.append(f"{an}: the player's action reaches its strike pose after {t} ms; respond on the first "
                         "frame (0-1 short frames before the hit, <= 120 ms) and keep long anticipation for enemies")
        if role == "enemy" and any(w in an for w in ("attack", "slash", "punch", "kick", "shoot")) and t < 200:
            warns.append(f"{an}: an enemy attack telegraphs for only {t} ms; give it 200+ ms of readable "
                         "anticipation (wind-up hold) so the player can react")
        if genre in ("platformer", "brawler") and any(w in an for w in ("attack", "slash", "punch", "kick", "combo")):
            if '"smear"' not in spec_txt and genre == "platformer" and ch.get("body") != "creature":
                warns.append(f"{an}: add a 1-frame smear (light trail) on the swing to sell the speed")
            if genre == "brawler" and max(durs) < 2 * sorted(durs)[len(durs) // 2]:
                warns.append(f"{an}: hold the impact frame (hitstop, 2-3x the other frames) so hits land with weight; "
                             "SpriteForgeHitstop.Freeze() can also pause the animator on contact")
    # follow-through on scarves, capes, hair, tails
    followers = [pp["id"] for pp in spec["parts"] if any(w in pp["id"] for w in FOLLOW_WORDS)]
    if followers and not any(isinstance((a.get("tracks") or {}).get(f), dict) and "delay" in json.dumps(a["tracks"][f])
                             for a in anims.values() for f in followers):
        warns.append(f"character: {', '.join(followers)} never lag behind the body; add \"delay\": 1 to their tracks "
                     "for weight and air")
    # sub-pixel idle
    for an in has("idle", "guard", "breath"):
        tops = [b[1] for b in _bbox_frames(frames[an]) if b]
        trk = json.dumps(anims[an].get("tracks") or {})
        if genre != "topdown" and ch.get("body") != "creature" and tops and max(tops) - min(tops) >= 1 and '"shade"' not in trk \
                and '"variant"' not in trk and genre != "brawler":
            warns.append(f"{an}: the whole head bobs {max(tops) - min(tops)} px; for a soft breath, shift chest/eye pixels "
                         "one ramp step with a 'shade' track (sub-pixel) and keep the head still or move it rarely")
    # genre specifics
    if genre == "topdown":
        for grp, label in ((("down", "front", "south"), "down/front"), (("up", "back", "north"), "up/back"),
                           (("side", "right", "left", "east", "west"), "side")):
            if not has(*grp):
                warns.append(f"topdown: no {label} view; draw at least down, up and side (flip the side for the other)")
        for an in has("walk", "run"):
            tops = [b[1] for b in _bbox_frames(frames[an]) if b]
            if tops and max(tops) - min(tops) < 1:
                warns.append(f"{an}: steps are tiny from above; bob the head 1-2 px and swing the shoulders so the walk reads")
    if genre == "isometric":
        if not has("front", "se", "sw", "down") or not has("back", "ne", "nw", "up"):
            warns.append("isometric: draw two diagonal views (front and back) and flip them for the other two corners")
        if not (spec.get("layers") or {}).get("shadow") and not any("shadow" in pp["id"] for pp in spec["parts"]):
            warns.append("isometric: add a semi-transparent oval shadow under the feet (a 'shadow' layer) so the player "
                         "sees which tile the character stands on")
    if genre == "brawler":
        if big < 64:
            warns.append(f"brawler: {W}x{H} is small for a fighter; use 64x64-96x96 for faces, muscles and impact poses")
        combo = has("attack", "punch", "kick", "combo", "jab", "hook")
        if len(combo) < 3:
            warns.append("brawler: give the character a 3-hit combo (attack1, attack2, attack3)")
    if genre == "mobile":
        for an, a in anims.items():
            if a.get("loop", True) and a["frames"] > 4:
                warns.append(f"{an}: mobile loops should be 2-4 elastic frames ({a['frames']} now)")
        for an in has("jump", "land", "bounce", "hop"):
            trk = json.dumps(anims[an].get("tracks") or {})
            if '"sx"' not in trk and '"sy"' not in trk:
                warns.append(f"{an}: squash ~2 px wide on contact and stretch tall on take-off (sx/sy tracks) so touch "
                             "controls feel reactive")
    if any(w in pp["id"] for pp in spec["parts"] for w in EQUIP_WORDS) and not spec.get("layers") \
            and ch.get("equipment", True) and role == "player":
        warns.append("character: if gear can change, put it in 'layers' (e.g. {\"sword\": [\"sword\", \"smear\"]}) "
                     "to export the base body and each item as synced sheets; set character.equipment: false otherwise")
    return warns


FIXED_BASELINE = ("idle", "walk", "run", "stand", "talk", "breath", "blink")


def lint(spec, pal, anims, rendered):
    """Automatic checks for the pixel-art rules that can be measured. Returns warning strings."""
    warns = []
    sc = spec.get("scale", 1)
    W, H = cell_size(spec)
    small = [{an: [f.resize((W, H), Image.NEAREST) if sc > 1 else f for f in fr]} for an, fr in rendered.items()]
    frames_by_anim = {k: v for d in small for k, v in d.items()}

    # palette: colour count and pure black / white
    used = set()
    for frs in frames_by_anim.values():
        for f in frs:
            for cnt, c in f.getcolors(W * H * 2) or []:
                if c[3] == 255:
                    used.add(c[:3])
    if len(used) > 16 and not spec.get("background"):  # scenes and backdrops combine several material ramps
        warns.append(f"palette: {len(used)} opaque colours (aim for 4-16 per sprite; reuse ramp steps)")
    if (0, 0, 0) in used:
        warns.append("palette: pure black #000000 used; prefer a dark blue/purple (sweetie16 '0' = #1a1c2c)")
    if (255, 255, 255) in used:
        warns.append("palette: pure white #ffffff used; prefer a cream/off-white (sweetie16 'c' = #f4f4f4)")
    warns += lint_style(spec, frames_by_anim, used, W, H)
    warns += lint_mobile(spec, frames_by_anim, W, H)

    is_ui = bool(spec.get("nine_slice")) or all(a["frames"] == 1 for a in anims.values())
    is_vfx = bool(spec.get("vfx"))
    is_bg = bool(spec.get("background"))
    spec_txt = json.dumps({k: v for k, v in spec.items() if k != "_dir"})
    ui_like = bool(spec.get("ui")) or (not is_vfx and not is_bg and (is_ui or any(f'"type": "{t}"' in spec_txt
                                                              for t in ("text", "bevel", "gradient"))))
    pivot = (spec.get("unity") or {}).get("pivot")
    for an, frs in frames_by_anim.items():
        counts, bottoms, edge = [], [], False
        for f in frs:
            a = f.getchannel("A")
            bb = a.getbbox()
            if not bb:
                continue
            counts.append(sum(1 for v in a.getdata() if v >= 128))
            bottoms.append(bb[3] - 1)
            if not ui_like and (bb[0] == 0 or bb[1] == 0 or bb[2] == W):
                edge = True
        if edge and len(frs) > 1 and not is_bg:
            warns.append(f"{an}: art touches the left/right/top edge of the cell and may be cut off; add a "
                         "'margin' (e.g. [8, 8, 8, 0]) so swings, jumps and falls fit")
        if not ui_like and not is_vfx and not is_bg and len(counts) > 1 and min(counts) > 0 and max(counts) / min(counts) > 1.3 \
                and not any(k in an for k in ("death", "die", "spawn", "appear", "vanish", "fade", "pickup", "spin",
                                             "turn", "flip", "coin")):
            warns.append(f"{an}: pixel mass varies {min(counts)}..{max(counts)} between frames; keep volume "
                         "roughly constant with squash & stretch")
        if len(bottoms) > 1 and not is_bg and any(k in an for k in FIXED_BASELINE) and max(bottoms) - min(bottoms) > 0:
            warns.append(f"{an}: lowest pixel moves between rows {min(bottoms)}..{max(bottoms)}; the feet should "
                         "stay on the ground (pivot) so the sprite does not float")
        if pivot and bottoms and not is_ui and not is_bg and pivot[1] < 0.35:
            feet = (H - 1 - bottoms[0]) / H
            if abs(feet - pivot[1]) * H > 2.5:
                warns.append(f"{an}: unity pivot y={pivot[1]} is {abs(feet - pivot[1]) * H:.0f}px away from the "
                             f"feet (feet at y~{feet:.2f}); put the pivot between the feet")
        a = anims[an]
        n = a["frames"]
        if n >= 4 and a.get("durations") is None and any(k in an for k in ("attack", "jump", "slash", "hit", "cast")):
            warns.append(f"{an}: every frame lasts the same; hold key poses longer (anticipation/impact 120-200 ms) "
                         "and make fast frames short (50-80 ms) with 'durations'")

    # stray pixels (any sprite) and doubles in the outline (outlined sprites) on each animation's first frame
    ol = spec.get("outline")
    ol_col = color(pal, ol.get("color", "0")) if ol and ol.get("mode", "solid") == "solid" else None
    stray, doubles = 0, 0
    for an, frs in frames_by_anim.items():
        f = frs[0]
        px = f.load()

        def op(x, y):
            return 0 <= x < W and 0 <= y < H and px[x, y][3] >= 128
        for y in range(H):
            for x in range(W):
                if not op(x, y):
                    continue
                if not any(op(x + dx, y + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy):
                    stray += 1
                    continue
                c = px[x, y]
                if c != ol_col:
                    continue
                same = lambda X, Y: 0 <= X < W and 0 <= Y < H and px[X, Y] == c
                for hx, vy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
                    # an L corner on a 1px edge whose arms do not both run straight (a square corner
                    # of a frame does): the corner pixel thickens the diagonal
                    if same(x + hx, y) and same(x, y + vy) and not same(x + hx, y + vy) \
                            and not op(x - hx, y) and not op(x, y - vy) and not same(x - hx, y - vy) \
                            and not (same(x + 2 * hx, y) and same(x, y + 2 * vy)):
                        doubles += 1
                        break
    if stray and not is_vfx and not is_bg:
        warns.append(f"{stray} isolated single pixel(s) (noise); remove them unless they are sparkles/particles")
    if doubles and not any(pp.get("self_outline") for pp in spec["parts"]):  # internal lines are deliberate
        warns.append(f"{doubles} possible 'double' corner pixel(s) on 1px lines/edges; thin L-corners to clean diagonals")
    if spec["size"][0] <= 32 and spec["size"][1] <= 32 and not spec.get("tileset"):
        if '"dither"' in json.dumps({k: v for k, v in spec.items() if k != "_dir"}):
            warns.append("dithering on a <=32px sprite often reads as noise; keep it for large surfaces/textures")
    if not spec.get("unity") and not ui_like and not is_vfx and not spec.get("tileset"):
        warns.append("no 'unity' block: set {\"ppu\": <game PPU, e.g. tile size>, \"pivot\": [0.5, feet]} "
                     "so every sprite shares one PPU and stands on its pivot")
    if ui_like and not spec.get("tileset"):
        warns += lint_ui(spec, pal, anims, frames_by_anim, spec_txt)
    if is_vfx:
        warns += lint_vfx(spec, pal, anims, frames_by_anim, spec_txt)
    if is_bg:
        warns += lint_background(spec, pal, anims, frames_by_anim, spec_txt)
    if spec.get("character"):
        warns += lint_character(spec, pal, anims, frames_by_anim, spec_txt, used)
    return warns


def _hsl_stats(img):
    """(luminance list, saturation list) of the opaque pixels."""
    lums, sats = [], []
    for r, g, b, a in img.getdata():
        if a < 128:
            continue
        mx, mn = max(r, g, b) / 255, min(r, g, b) / 255
        lums.append(luminance((r, g, b)) / 255)
        l_ = (mx + mn) / 2
        sats.append(0 if mx == mn else (mx - mn) / (1 - abs(2 * l_ - 1)))
    return lums, sats


def bg_contrast(img):
    lums, _ = _hsl_stats(img)
    if not lums:
        return 0.0
    lums.sort()
    return lums[int(len(lums) * 0.97) - 1 if len(lums) > 30 else -1] - lums[int(len(lums) * 0.03)]


def lint_background(spec, pal, anims, frames, spec_txt):
    """Checks for background layers: readability (low contrast and saturation behind the action,
    haze toward the sky with distance, no outlines), seamless edges, calm detail, slow ambient loops."""
    warns = []
    bg = spec["background"]
    depth = bg.get("depth", 0.5)
    role = bg.get("role", "layer")
    behind = depth > 0 and role != "foreground"
    f0 = next(iter(frames.values()))[0]
    W, H = f0.size
    if spec.get("outline"):
        warns.append("background: no dark outlines on background art (clouds, far trees, rocks); outlines are for "
                     "interactive sprites and make the scenery compete with them")
    if behind:
        lums, sats = _hsl_stats(f0)
        if lums:
            n = len(lums)
            dark = sum(1 for v in lums if v < 0.13) / n
            light = sum(1 for v in lums if v > 0.9) / n
            if dark > 0.01 and depth >= 0.15:
                warns.append(f"background: {dark:.0%} near-black pixels at depth {depth}; keep deep blacks for the "
                             "characters, enemies and solid platforms")
            if light > 0.01:
                warns.append(f"background: {light:.0%} near-white pixels; keep bright whites for the characters, "
                             "pickups and effects (a small moon/sun or stars are fine)")
            sat = sorted(sats)[n // 2]
            if sat > 0.55 and depth >= 0.15:
                warns.append(f"background: median saturation {sat:.2f}; use muted, softer colours behind the action "
                             "(saturated colours belong to the player, enemies and hazards)")
            con = bg_contrast(f0)
            limit = 0.65 - 0.35 * depth
            if con > limit and role != "sky":
                warns.append(f"background: contrast {con:.2f} is high for depth {depth} (aim < {limit:.2f}); far layers "
                             "need less contrast than near ones")
        if depth >= 0.4 and role not in ("sky",) and not bg.get("haze"):
            warns.append(f"background: depth {depth} without 'haze'; pull distant layers toward the sky/fog colour "
                         "(\"haze\": {\"color\": <sky>, \"amount\": 0.3-0.6}) for atmospheric perspective")
    if bg.get("seamless", True) and role != "prop":
        px = f0.load()

        def diff(xa, xb):
            return sum(1 for y in range(H) if (px[xa, y][3] >= 128) != (px[xb, y][3] >= 128)
                       or (px[xa, y][3] >= 128 and px[xa, y][:3] != px[xb, y][:3])) / H
        inner = sum(diff(x, x + 1) for x in range(0, W - 1, max(1, W // 32))) / len(range(0, W - 1, max(1, W // 32)))
        seam = diff(W - 1, 0)
        if seam > max(0.08, 3 * inner):
            warns.append(f"background: the right edge does not continue into the left edge ({seam:.0%} of rows differ, "
                         f"{inner:.0%} between neighbouring columns); the layer will show a seam when it repeats. Use "
                         "'ridge'/'scatter' (they wrap) and keep other shapes away from the sides, or set "
                         "\"seamless\": false for a one-off layer")
    # detail density: share of opaque pixels whose right/bottom neighbour has another colour
    px = f0.load()
    edges = tot = 0
    for y in range(H - 1 if role != "prop" else 0):
        for x in range(W - 1):
            c = px[x, y]
            if c[3] < 128:
                continue
            tot += 1
            if px[x + 1, y] != c or px[x, y + 1] != c:
                edges += 1
    if tot and edges / tot > 0.3:
        warns.append(f"background: {edges / tot:.0%} of pixels sit on a colour change (busy texture); group details "
                     "(bricks, leaves, cracks) into a few spots and leave wide flat areas for the eye to rest")
    for an, a in anims.items():
        if a["frames"] > 1:
            durs = anim_durations(a)
            if min(durs) < 150:
                warns.append(f"{an}: ambient background loops should be slow, 150-300 ms per frame (now "
                             f"{min(durs)} ms); fast motion behind the player distracts")
    if '"particles"' in spec_txt:
        warns.append("background: falling leaves, fireflies and floating dust should be separate engine particles "
                     "(Tools > SpriteForge > Backgrounds > Create Ambient Particles), not baked into the layer")
    return warns


def lint_scene(specs):
    """Checks across the layers of one parallax scene (same background.scene)."""
    warns = []
    layers = [(d["background"].get("depth", 0.5), d) for d in specs if d["background"].get("depth", 0.5) > 0
              and d["background"].get("role", "layer") not in ("foreground", "prop")]
    if len(layers) < 3:
        warns.append(f"scene: {len(layers)} layer(s) behind the action; split the background into 3-5 parallax "
                     "layers (sky, far mountains, mid forest, near structures, foreground) so depth reads")
    hazes = [d["background"]["haze"]["color"] for _, d in layers if d["background"].get("haze")]
    if not hazes:
        return warns + ["scene: no layer has 'haze'; pull distant layers toward the sky colour so depth reads"]
    rated = []
    for depth, d in sorted(layers, key=lambda t: t[0]):
        if d["background"].get("role") == "sky":
            continue
        pal, anims = validate(d)
        fr = anim_frames(d, pal, next(iter(anims.values())), {})[0]
        sky = color(pal, hazes[0])
        ops = [c for c in fr.getdata() if c[3] >= 128]
        if not ops:
            continue
        mean = [sum(c[j] for c in ops) / len(ops) for j in range(3)]
        rated.append((depth, d["name"], math.dist(mean, sky[:3])))
    for (d1, n1, c1), (d2, n2, c2) in zip(rated, rated[1:]):
        if c2 > c1 + 6:
            warns.append(f"scene: '{n2}' (depth {d2}) stands out more from the sky colour ({c2:.0f}) than the nearer "
                         f"'{n1}' (depth {d1}, {c1:.0f}); colours must approach the sky/fog colour with distance "
                         "(raise its haze amount)")
    return warns


IMPACT_WORDS = ("hit", "impact", "explosion", "explode", "burst", "slash", "cut", "shot", "blast", "pop")
NO_HOLLOW_WORDS = ("fire", "flame", "smoke", "dust", "projectile", "bolt", "orb", "ball", "puff", "torch", "water")


def _opaque(img):
    return sum(1 for v in img.getchannel("A").getdata() if v >= 128)


def lint_vfx(spec, pal, anims, frames, spec_txt):
    """VFX checks: no outline on energy, white-hot core, clusters not noise, organic shapes, fast-in /
    slow-out timing, no anticipation on impacts, dissipation, seamless loops, hollow centre, blend/layer."""
    warns = []
    vfx = spec["vfx"]
    energy = vfx.get("energy", vfx.get("blend") == "additive")
    if "blend" not in vfx:
        warns.append("vfx: set 'blend' ('additive' for light, fire, magic and sparks; 'normal' for smoke, dust, "
                     "liquids) so the engine material matches")
    if "layer" not in vfx:
        warns.append("vfx: set 'layer' ('back' for footstep dust and ground effects under characters, 'front' for "
                     "impacts, slashes and explosions)")
    if energy and spec.get("outline"):
        warns.append("vfx: energy effects (light, fire, lightning, magic) read better without a dark outline; drop "
                     "'outline' (keep it only for dense smoke or cartoon liquids)")
    allpx = [f for fr in frames.values() for f in fr]
    if energy:
        top = max((0.299 * r + 0.587 * g + 0.114 * b) for f in allpx for (r, g, b, a) in f.getdata() if a >= 128)             if any(_opaque(f) for f in allpx) else 0
        if top < 225:
            warns.append("vfx: no white-hot core; give the most intense point a white or near-white colour, then "
                         "saturated colours and darker edges")
    filled = [t for t in ("circle", "ellipse") if f'"type": "{t}"' in spec_txt]
    organic = any(f'"type": "{t}"' in spec_txt for t in ("blob", "polygon", "smear")) or '"pixels"' in spec_txt
    if filled and not organic:
        warns.append("vfx: built only from circles/ellipses; use 'blob' (lobes + spikes), polygons or smears so "
                     "flames, smoke and blasts look organic and asymmetric")
    for an, fr in frames.items():
        a = anims[an]
        n = len(fr)
        if n < 3:
            continue
        cnt = [_opaque(f) for f in fr]
        peak = max(cnt)
        if peak == 0:
            continue
        noise = 0
        f = fr[cnt.index(peak)]
        W, H = f.size
        al = f.getchannel("A").load()
        for y in range(H):
            for x in range(W):
                if al[x, y] >= 128 and not any(0 <= x + dx < W and 0 <= y + dy < H and al[x + dx, y + dy] >= 128
                                               for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy):
                    noise += 1
        if noise > max(12, peak * 0.08):
            warns.append(f"{an}: {noise} loose single pixels at the peak frame read as noise; group pixels into "
                         "clean clusters (keep loose pixels for a few deliberate sparks)")
        durs = anim_durations(a)
        if not a.get("loop", True):
            if any(w in an for w in IMPACT_WORDS) or vfx.get("impact"):
                near = next(k for k, c in enumerate(cnt) if c >= 0.75 * peak)
                if near > 2:
                    warns.append(f"{an}: only reaches its size on frame {near}; impacts should hit (nearly) full size in "
                                 "1-2 frames (fast-in) and then spread and fade slowly")
                if cnt[0] < 0.25 * peak:
                    warns.append(f"{an}: the first frame is tiny; impacts need no anticipation, so show a big flash on "
                                 "the exact collision frame")
            third = max(1, n // 3)
            if sum(durs[:third]) / third >= sum(durs[-third:]) / third:
                warns.append(f"{an}: early frames last as long as late ones; use fast-in/slow-out 'durations' "
                             "(e.g. 40-60 ms for the first frames, 90-150 ms while it dissipates)")
            if cnt[-1] > 0.25 * peak:
                warns.append(f"{an}: the last frame still has {cnt[-1]} of {peak} pixels; erode it into wisps/sparks "
                             "('erode', 'fade', 'cool' tracks) until it is almost gone")
        else:
            diffs = [sum(1 for p, q in zip(fr[k].getdata(), fr[(k + 1) % n].getdata()) if p != q) for k in range(n)]
            inner = sorted(diffs[:-1])
            med = inner[len(inner) // 2] if inner else 0
            if med and diffs[-1] > 2.0 * med:
                warns.append(f"{an}: the jump from the last frame back to the first is {diffs[-1]} px vs ~{med} "
                             "between other frames; match the last frame's shapes to the first so the loop has no seam")
        if vfx.get("hollow", True) and not any(w in an or w in spec["name"] for w in NO_HOLLOW_WORDS) and n >= 3:
            covered = 0
            for f in fr[1:]:
                W, H = f.size
                box = f.crop((int(W * 0.38), int(H * 0.38), int(W * 0.62), int(H * 0.62)))
                tot = box.width * box.height
                if tot and _opaque(box) / tot > 0.9:
                    covered += 1
            if covered > (n - 1) / 2:
                warns.append(f"{an}: the centre stays solid; open it up (rings, shockwaves, arcs) so the player can "
                             "still see the character and bullets underneath, or set vfx.hollow false")
    return warns


TRANSITION_WORDS = ("open", "close", "show", "hide", "appear", "enter", "exit", "popup", "unfold")
STATE_NAMES = ("normal", "hover", "pressed", "disabled", "selected")


def _stats(img):
    lum = sat = n = 0
    for r, g, b, a in img.getdata():
        if a < 128:
            continue
        mx, mn = max(r, g, b), min(r, g, b)
        lum += 0.299 * r + 0.587 * g + 0.114 * b
        sat += (mx - mn) / mx if mx else 0
        n += 1
    return (lum / n, sat / n) if n else (0, 0)


def lint_ui(spec, pal, anims, frames, spec_txt):
    """UI-specific checks: mixels, grid, states, contrast, colour hierarchy, icon grid, fonts, timing."""
    warns = []
    role = (spec.get("ui") or {}).get("role")  # "fill": bar fills/inner pieces sized by their frame
    sc = spec.get("scale", 1)
    if sc > 1:
        warns.append(f"ui: 'scale' {sc} bakes bigger pixels into the texture (mixels next to 1x art); render UI at "
                     "scale 1 and let the Canvas Scaler enlarge the whole UI by an integer factor")
    grid = int((spec.get("ui") or {}).get("grid", 4))
    W, H = spec["size"]
    if role != "fill" and (W % grid or H % grid):
        warns.append(f"ui: canvas {W}x{H} is not on the {grid}px grid; use sizes that are multiples of {grid} so "
                     "elements line up without half-pixel offsets")
    names = set(anims)
    if names & {"hover", "pressed", "disabled", "selected"}:
        missing = [n for n in ("normal", "hover", "pressed") if n not in names]
        if missing:
            warns.append(f"ui: button states missing {missing}; every button needs normal, hover and pressed")
        st = {n: _stats(frames[n][0]) for n in STATE_NAMES if n in frames}
        if "normal" in st and "hover" in st and st["hover"][0] <= st["normal"][0]:
            warns.append("ui: hover is not brighter than normal; make it one step lighter (or add a cursor)")
        if "normal" in st and "pressed" in st:
            if frames["pressed"][0].tobytes() == frames["normal"][0].tobytes():
                warns.append("ui: pressed looks identical to normal; move the face down 1-2px and remove the bottom lip")
            elif st["pressed"][0] > st["normal"][0] + 4:
                warns.append("ui: pressed is brighter than normal; pressed should read as pushed in (darker, inset)")
        if "normal" in st and "disabled" in st and st["disabled"][1] >= st["normal"][1] * 0.8:
            warns.append("ui: disabled is still saturated; use greys/desaturated colours and drop the highlight")
    if role != "fill" and not spec.get("outline") and not spec.get("drop_shadow"):
        warns.append("ui: no outline and no drop_shadow; add a dark 1px outline or a 1-2px solid 'drop_shadow' so "
                     "the element stays readable over bright or busy backgrounds")
    if spec.get("nine_slice") and not (names & set(STATE_NAMES[1:])):
        first = next(iter(frames.values()))[0]
        if _stats(first)[1] > 0.5:
            warns.append("ui: this panel/background is very saturated; keep menu backgrounds muted and save saturated, "
                         "bright colours for interactive elements, bars and alerts")
    single = all(a["frames"] == 1 for a in anims.values())
    if single and role != "fill" and not spec.get("nine_slice") and '"type": "text"' not in spec_txt \
            and "bevel" not in spec_txt:
        if max(W, H) not in (8, 12, 16, 24, 32):
            warns.append(f"ui: icon canvas {W}x{H}; draw icons on an 8, 12, 16 (or 24/32) px grid with a bold silhouette")
    if '"font"' in spec_txt:
        def walk(o):
            if isinstance(o, dict):
                if o.get("type") == "text" and o.get("font"):
                    yield o
                for v in o.values():
                    yield from walk(v)
            elif isinstance(o, list):
                for v in o:
                    yield from walk(v)
        for t in walk(spec.get("parts")):
            nat = t.get("font_native")
            if not nat:
                warns.append(f"ui: text '{t.get('text', '')}' uses a .ttf without 'font_native'; pixel fonts must be "
                             "used at their native size or an integer multiple (set font_native and font_size)")
            elif t.get("font_size", nat) % nat:
                warns.append(f"ui: font_size {t.get('font_size')} is not a multiple of the font's native {nat}px; "
                             "it will render blurry/deformed")
    for an, a in anims.items():
        total = sum(anim_durations(a))
        if any(w in an for w in TRANSITION_WORDS) and (a["frames"] > 8 or total > 200):
            warns.append(f"ui: transition '{an}' takes {a['frames']} frames / {total} ms; keep menu transitions to "
                         "4-8 frames at ~60 fps (about 70-130 ms) so they feel snappy")
    if any(w in spec["name"] for w in ("cursor", "selector", "pointer")) and \
            not any(a["frames"] > 1 and a.get("loop", True) for a in anims.values()):
        warns.append("ui: a cursor/selector should loop a small animation (blink or 1px bob) to show what is active")
    return warns


MOBILE_KEYS = ("compression", "max_size")


def _json_stamps(out_dir):
    return {f: os.path.getmtime(os.path.join(out_dir, f)) for f in os.listdir(out_dir) if f.endswith(".json")}


def stamp_mobile(out_dir, before, spec):
    """Generators write their own unity block; copy the spec's (or game style's) mobile import keys into
    every SpriteForge JSON this render wrote, so the Unity importer compresses those textures too."""
    keys = {k: v for k, v in (spec.get("unity") or {}).items() if k in MOBILE_KEYS}
    if not keys:
        return
    for f, t in _json_stamps(out_dir).items():
        if before.get(f) == t:
            continue
        path = os.path.join(out_dir, f)
        try:
            with open(path, encoding="utf-8") as fh:
                doc = json.load(fh)
        except (OSError, ValueError):
            continue
        meta = doc.get("meta") if isinstance(doc, dict) else None
        if not isinstance(meta, dict) or meta.get("app") != "SpriteForge":
            continue
        u = meta.setdefault("unity", {})
        for k, v in keys.items():
            u.setdefault(k, v)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(doc, fh, indent=2)


def render(spec_path, out_dir=None, write_frames=False, zoom=None, normals=None):
    spec = load_spec(spec_path)
    if normals:
        spec["normal_map"] = spec.get("normal_map") or True
    pal, anims = validate(spec)
    name = spec["name"]
    out_dir = out_dir or os.path.join(os.path.dirname(os.path.abspath(spec_path)), f"{name}_out")
    os.makedirs(out_dir, exist_ok=True)
    gen = generator_block(spec)
    if gen:
        helpers = {"compose_blob_tile": compose_blob_tile, "BLOB_MASKS": BLOB_MASKS, "reduce_mask": reduce_mask,
                   "VERSION": VERSION, "checkerboard": checkerboard, "write_sheet": write_sheet, "pal": pal,
                   "ppu": (spec.get("unity") or {}).get("ppu"), "normal_map": normal_opts(spec)}
        if helpers["normal_map"] is not None:
            helpers["write_sheet"] = lambda *a: write_sheet(*a[:-1], dict(a[-1], _normal_map=helpers["normal_map"]))
        before = _json_stamps(out_dir)
        res = GENERATOR_BLOCKS[gen][1](spec, lambda c: color(pal, c), out_dir, zoom or 3, helpers)
        stamp_mobile(out_dir, before, spec)
        return res
    if spec.get("tileset"):
        T = spec["tileset"]["tile"] * spec.get("scale", 1)
        before = _json_stamps(out_dir)
        res = render_tileset(spec, pal, out_dir, zoom or max(1, min(6, 96 // T)))
        stamp_mobile(out_dir, before, spec)
        return res
    W, H = cell_size(spec)[0] * spec.get("scale", 1), cell_size(spec)[1] * spec.get("scale", 1)
    if zoom is None:
        zoom = max(1, min(8, 160 // max(W, H)))

    cache = {}
    rendered = {}
    for an, a in anims.items():
        rendered[an] = anim_frames(spec, pal, a, cache)

    meta_extra = {"_spec_events": spec.get("events"), "_normal_map": normal_opts(spec)}
    if spec.get("scale", 1) != 1:
        meta_extra["scale"] = spec["scale"]
    if spec.get("_style"):
        meta_extra["style"] = spec["_style"].get("name") or os.path.basename(spec["_style"]["_path"])
    if spec_role(spec):
        meta_extra["role"] = spec_role(spec)
    border = None
    if spec.get("nine_slice"):
        sc = spec.get("scale", 1)
        border = [v * sc for v in spec["nine_slice"]]
        meta_extra["nine_slice"] = {"left": border[0], "top": border[1], "right": border[2], "bottom": border[3]}
        meta_extra["unity_border_LBRT"] = [border[0], border[3], border[2], border[1]]
        meta_extra["godot_patch_margins"] = dict(meta_extra["nine_slice"])
    if spec.get("ui"):
        meta_extra["ui"] = spec["ui"]
    if spec.get("vfx"):
        meta_extra["vfx"] = spec["vfx"]
    if spec.get("background"):
        meta_extra["background"] = dict({"depth": 0.5, "role": "layer", "seamless": True}, **spec["background"])
    if spec.get("unity"):
        u = dict(spec["unity"])
        if "ppu" in u:  # spec PPU is in design pixels; the texture is `scale` times larger
            u["ppu"] = u["ppu"] * spec.get("scale", 1)
        meta_extra["unity"] = u

    layer_files = []
    sheet_rendered = rendered  # previews, GIFs and lint keep the full character
    if spec.get("layers"):
        # equipment / shadow layers: the base sheet without them, plus one sheet per layer with the same
        # cells, frame names and timing, so the engine can swap gear while the body animation plays
        all_layer_parts = {pid for v in spec["layers"].values() for pid in v}
        base_spec = dict(spec, _hide=all_layer_parts)
        sheet_rendered = {an: anim_frames(base_spec, pal, a, {}) for an, a in anims.items()}
        for ln, pids in spec["layers"].items():
            lspec = dict(spec, _only=set(pids), drop_shadow=None)
            if ln == "shadow" or (spec.get("character") or {}).get("shadow_layer") == ln:
                lspec["outline"] = None
            lr = {an: anim_frames(lspec, pal, a, {}) for an, a in anims.items()}
            p_, _ = write_sheet(f"{name}_{ln}", lr, anims, out_dir, W, H,
                                dict(meta_extra, layer_of=name, layer=ln))
            layer_files.append(p_)
        meta_extra["layers"] = list(spec["layers"])
    sheet_png, states = write_sheet(name, sheet_rendered, anims, out_dir, W, H, meta_extra)
    variants = build_variants(spec, pal, sheet_rendered)
    variant_files = []
    for vname, vr in variants.items():
        p, st = write_sheet(f"{name}_{vname}", vr, anims, out_dir, W, H, dict(meta_extra, variant_of=name))
        variant_files.append(p)
        states += st

    gifs = []
    for an, frames in rendered.items():
        if len(frames) < 2:
            continue
        big = [fr.resize((W * zoom, H * zoom), Image.NEAREST) for fr in frames]
        p = os.path.join(out_dir, f"{name}_{an}.gif")
        big[0].save(p, save_all=True, append_images=big[1:], duration=anim_durations(anims[an]),
                    loop=0 if anims[an].get("loop", True) else 1, disposal=2, optimize=False)
        gifs.append(p)

    if write_frames:
        fdir = os.path.join(out_dir, "frames")
        os.makedirs(fdir, exist_ok=True)
        for an, frames in rendered.items():
            for i, fr in enumerate(frames):
                fr.save(os.path.join(fdir, f"{name}_{an}_{i:02d}.png"))

    prev_png = write_preview(name, rendered, anims, variants, border, out_dir, W, H, zoom)
    res = {"out_dir": out_dir, "sheet": sheet_png, "preview": prev_png, "gifs": gifs, "states": states,
           "variants": variant_files, "cell": [W, H], "animations": {an: len(f) for an, f in rendered.items()},
           "lint": lint(spec, pal, anims, rendered)}
    if layer_files:
        res["layers"] = layer_files
    if border:
        res["nine_slice"] = meta_extra["nine_slice"]
    return res


def write_preview(name, rendered, anims, variants, border, out_dir, W, H, zoom):
    per_row = 8
    cw, ch = W * zoom, H * zoom
    label_h, gap = 14, 4
    cols = max(len(f) for f in rendered.values())
    blocks = [(an, frames, math.ceil(len(frames) / per_row)) for an, frames in rendered.items()]
    pw = gap + min(per_row, cols) * (cw + gap)
    ph = sum(label_h + lines * (ch + gap) for _, _, lines in blocks) + gap
    stretched = None
    if border:
        first = next(iter(rendered.values()))[0]
        sw, sh = int(W * 2), int(H * 1.5)
        stretched = nine_slice_stretch(first, border, sw, sh).resize((sw * zoom, sh * zoom), Image.NEAREST)
        pw = max(pw, gap + stretched.width + gap + cw + gap)
        ph += label_h + max(stretched.height, ch) + gap
    if variants:
        pw = max(pw, gap + (len(variants) + 1) * (cw + gap))
        ph += label_h + ch + gap
    prev = Image.new("RGBA", (pw, ph), (40, 40, 48, 255))
    d = ImageDraw.Draw(prev)
    font = ImageFont.load_default()
    y = gap

    def cell_img(fr):
        c = checkerboard(cw, ch, max(4, zoom * 2))
        c.alpha_composite(fr.resize((cw, ch), Image.NEAREST))
        return c

    for an, frames, lines in blocks:
        durs = anim_durations(anims[an])
        timing = f"{anims[an].get('fps', 8)}fps" if len(set(durs)) == 1 else "ms " + "/".join(map(str, durs))
        d.text((gap, y), f"{an}  ({len(frames)}f @ {timing})", fill=(235, 235, 235, 255), font=font)
        y += label_h
        for i, fr in enumerate(frames):
            prev.paste(cell_img(fr), (gap + (i % per_row) * (cw + gap), y + (i // per_row) * (ch + gap)))
        y += lines * (ch + gap)
    if stretched is not None:
        d.text((gap, y), "9-slice test: stretched to 2x width, 1.5x height  |  slice guides", fill=(235, 235, 235, 255), font=font)
        y += label_h
        cell = checkerboard(stretched.width, stretched.height, max(4, zoom * 2))
        cell.alpha_composite(stretched)
        prev.paste(cell, (gap, y))
        guide = cell_img(next(iter(rendered.values()))[0])
        gd = ImageDraw.Draw(guide)
        l, t, r, b = [v * zoom for v in border]
        for gx in (l, cw - r):
            gd.line([(gx, 0), (gx, ch)], fill=(255, 0, 255, 255))
        for gy in (t, ch - b):
            gd.line([(0, gy), (cw, gy)], fill=(255, 0, 255, 255))
        prev.paste(guide, (gap + stretched.width + gap, y))
        y += max(stretched.height, ch) + gap
    if variants:
        first_anim = next(iter(rendered))
        d.text((gap, y), "variants: base  " + "  ".join(variants), fill=(235, 235, 235, 255), font=font)
        y += label_h
        prev.paste(cell_img(rendered[first_anim][0]), (gap, y))
        for i, (vn, vr) in enumerate(variants.items()):
            prev.paste(cell_img(vr[first_anim][0]), (gap + (i + 1) * (cw + gap), y))
    prev_png = os.path.join(out_dir, f"{name}_preview.png")
    prev.save(prev_png)
    return prev_png


# ============================================================================= CLI helpers

def list_templates():
    if not os.path.isdir(EXAMPLES_DIR):
        return []
    return sorted(os.path.splitext(f)[0] for f in os.listdir(EXAMPLES_DIR) if f.endswith(".json"))


def write_template(kind, out):
    src = os.path.join(EXAMPLES_DIR, f"{kind}.json")
    if not os.path.isfile(src):
        raise SpecError(f"unknown template '{kind}'. Available: {', '.join(list_templates())}")
    with open(src, encoding="utf-8") as f:
        spec = json.load(f)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    img = None
    for p in spec.get("parts", []):
        for srcdef in [p] + list(p.get("variants") or []):
            if srcdef.get("image") and not os.path.isabs(srcdef["image"].get("path", "/")):
                img = os.path.join(EXAMPLES_DIR, srcdef["image"]["path"])
                dst = os.path.join(os.path.dirname(os.path.abspath(out)), srcdef["image"]["path"])
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copyfile(img, dst)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(spec, f, indent=2, ensure_ascii=False)


def install_unity(project):
    assets = os.path.join(project, "Assets")
    if not os.path.isdir(assets):
        raise SpecError(f"'{project}' is not a Unity project (no Assets folder)")
    copied = []
    for sub_src, sub_dst in (("", "Editor"), ("Runtime", "Runtime"), ("Shaders", "Shaders")):
        src_dir = os.path.join(SKILL_DIR, "unity", sub_src)
        dst_dir = os.path.join(assets, "SpriteForge", sub_dst)
        for fn in sorted(os.listdir(src_dir)):
            if fn.endswith((".cs", ".shader")):
                os.makedirs(dst_dir, exist_ok=True)
                shutil.copyfile(os.path.join(src_dir, fn), os.path.join(dst_dir, fn))
                copied.append(os.path.join(dst_dir, fn))
    return "\n".join(copied)


def main(argv=None):
    ap = argparse.ArgumentParser(description="SpriteForge: JSON spec -> pixel-art sprites, animations, UI, tilesets")
    ap.add_argument("--version", action="version", version=VERSION)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("render")
    r.add_argument("spec", nargs="+", help="one or more spec files (e.g. a whole UI kit)")
    r.add_argument("--out", help="output folder (with several specs: one subfolder per sprite)")
    r.add_argument("--frames", action="store_true", help="also write one PNG per frame")
    r.add_argument("--zoom", type=int, help="upscale factor for GIF and preview (default: auto)")
    r.add_argument("--normals", action="store_true", help="also write normal maps for 2D lights (<name>_sheet_normal.png)")
    v = sub.add_parser("validate")
    v.add_argument("spec")
    li = sub.add_parser("lint", help="render in memory and report pixel-art quality warnings")
    li.add_argument("spec", nargs="+")
    sub.add_parser("palettes")
    rp = sub.add_parser("ramp", help="print a hue-shifted colour ramp")
    rp.add_argument("color")
    rp.add_argument("--steps", type=int, default=5)
    t = sub.add_parser("template")
    t.add_argument("args", nargs="*", help="<kind> <out.json>  (or just <out.json> for the slime)")
    t.add_argument("--list", action="store_true")
    k = sub.add_parser("kit", help="build a chibi character spec from the hand-drawn kit (presets or pieces)")
    k.add_argument("out", nargs="?", help="spec file to write")
    k.add_argument("--list", action="store_true", help="list presets, pieces and colours")
    k.add_argument("--name")
    for opt in ("preset", "head", "top", "body", "arms", "legs", "weapon", "shield", "skin", "hair", "primary",
                "secondary", "metal", "role"):
        k.add_argument("--" + opt)
    u = sub.add_parser("install-unity", help="copy the Unity importer into a Unity project")
    u.add_argument("project")
    au = sub.add_parser("audit", help="check a whole asset folder against the game style (PPU, sizes, palette)")
    au.add_argument("folder")
    au.add_argument("--style", help="game_style.json (default: found in the folder or above)")
    au.add_argument("--strict", action="store_true", help="exit with status 1 when problems are found")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "render":
            many = len(a.spec) > 1
            results = []
            for sp in a.spec:
                out = a.out
                if many and out:
                    out = os.path.join(out, load_spec(sp).get("name", os.path.splitext(os.path.basename(sp))[0]))
                results.append(render(sp, out, a.frames, a.zoom, a.normals))
            if many:
                # UI kit: every UI element rendered together must share one pixel scale
                specs_ = {sp: load_spec(sp) for sp in a.spec}
                scales = {sp: d.get("scale", 1) for sp, d in specs_.items() if d.get("ui")}
                if len(set(scales.values())) > 1:
                    msg = ("kit: UI specs rendered together use different scales " +
                           ", ".join(f"{os.path.basename(k)}={v}" for k, v in scales.items()) +
                           " -> mixed pixel sizes (mixels); give every element of a game the same pixel scale")
                    for sp, r_ in zip(a.spec, results):
                        if sp in scales:
                            r_.setdefault("lint", []).append(msg)
                scenes = {}
                for sp, d in specs_.items():
                    if d.get("background") and d["background"].get("scene"):
                        scenes.setdefault(d["background"]["scene"], []).append(sp)
                for scene, sps in scenes.items():
                    if sum(1 for sp in sps if specs_[sp]["background"].get("role", "layer") != "prop") < 2:
                        continue  # a single layer or props rendered on their own
                    ws = lint_scene([specs_[sp] for sp in sps])
                    for sp, r_ in zip(a.spec, results):
                        if sp in sps:
                            r_.setdefault("lint", []).extend(ws)
            print(json.dumps(results if many else results[0], indent=2))
        elif a.cmd == "audit":
            report, n = audit(a.folder, a.style)
            print("\n".join(report))
            if n and a.strict:
                return 1
        elif a.cmd == "lint":
            total = 0
            for sp in a.spec:
                spec = load_spec(sp)
                pal, anims = validate(spec)
                if generator_block(spec):
                    print(f"{sp}: {generator_block(spec)} generator (check the demo and the preview)")
                    continue
                if spec.get("tileset"):
                    hint = "" if spec["tileset"].get("variants", 1) > 1 else \
                        "; add \"variants\": 2-3 (alternate details) to break visible repetition"
                    print(f"{sp}: tileset (check the demo map in the preview{hint})")
                    continue
                cache = {}
                rendered = {an: anim_frames(spec, pal, an_, cache) for an, an_ in anims.items()}
                ws = lint(spec, pal, anims, rendered)
                total += len(ws)
                print(f"{sp}: " + ("OK" if not ws else f"{len(ws)} warning(s)"))
                for w in ws:
                    print("  - " + w)
        elif a.cmd == "validate":
            validate(load_spec(a.spec))
            print("OK")
        elif a.cmd == "palettes":
            for nme, cols in PALETTES.items():
                print(nme + ": " + "  ".join(f"{k}=#{c}" for k, c in zip(HEX_KEYS, cols)))
        elif a.cmd == "ramp":
            print("  ".join(to_hex(c) for c in hue_shift_ramp(parse_hex(a.color), a.steps)))
        elif a.cmd == "kit":
            import sfkit
            if a.list or not a.out:
                print("presets: " + ", ".join(sfkit.PRESETS))
                for label, table in (("head", sfkit.HEADS), ("top", sfkit.TOPS), ("body", sfkit.BODIES),
                                     ("arms", sfkit.ARMS), ("legs", sfkit.LEGS), ("weapon", sfkit.WEAPONS),
                                     ("shield", sfkit.SHIELDS)):
                    print(f"{label}: " + ", ".join(table))
                for slot, cols in sfkit.SLOTS.items():
                    print(f"{slot} colours: " + ", ".join(cols))
            else:
                opts = {o: getattr(a, o) for o in ("head", "top", "body", "arms", "legs", "weapon", "shield", "skin",
                                                   "hair", "primary", "secondary", "metal", "role")}
                name = a.name or a.preset or os.path.splitext(os.path.basename(a.out))[0]
                try:
                    spec_ = sfkit.compose(name, a.preset, **opts)
                except ValueError as e:
                    raise SpecError(str(e))
                with open(a.out, "w", encoding="utf-8", newline="\n") as f:
                    json.dump(spec_, f, indent=1)
                    f.write("\n")
                print(json.dumps({"spec": a.out, "kit": spec_["kit"]}))
        elif a.cmd == "template":
            if a.list or not a.args:
                print("\n".join(list_templates()))
            else:
                kind, out = (a.args[0], a.args[1]) if len(a.args) > 1 else ("slime", a.args[0])
                write_template(kind, out)
                print(out)
        elif a.cmd == "install-unity":
            print(install_unity(a.project))
    except SpecError as e:
        sys.stderr.write(f"SPEC ERROR: {e}\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
