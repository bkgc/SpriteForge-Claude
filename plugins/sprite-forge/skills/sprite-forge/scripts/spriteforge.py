#!/usr/bin/env python3
"""
SpriteForge - render pixel-art sprites and animations (up to 256x256) from a JSON spec.

Usage:
  python spriteforge.py render  <spec.json> [more.json ...] [--out DIR] [--frames] [--zoom N]
  python spriteforge.py validate <spec.json>
  python spriteforge.py palettes
  python spriteforge.py template <out.json>

Outputs (in --out, default: <spec dir>/<name>_out):
  <name>_sheet.png      atlas: one row per animation, one cell per frame (uniform cells)
  <name>_sheet.json     frame rects, durations and tags (Aseprite "array"-style)
  <name>_<anim>.gif     animated preview, upscaled by --zoom (animations with 2+ frames)
  <name>_<anim>.png     one PNG per single-frame animation (UI states, icons, static sprites)
  <name>_preview.png    contact sheet of every animation, upscaled, on a checkerboard
  frames/...            individual frame PNGs (with --frames)

Spec format: see references/spec-format.md next to this script.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:  # pragma: no cover
    sys.stderr.write("SpriteForge needs Pillow. Install it with:  python -m pip install pillow\n")
    sys.exit(2)

MAX_SIZE = 256

PALETTES = {
    # keys 0-9a-f so they can be used directly in pixel rows
    "sweetie16": ["1a1c2c", "5d275d", "b13e53", "ef7d57", "ffcd75", "a7f070", "38b764", "257179",
                  "29366f", "3b5dc9", "41a6f6", "73eff7", "f4f4f4", "94b0c2", "566c86", "333c57"],
    "pico8": ["000000", "1d2b53", "7e2553", "008751", "ab5236", "5f574f", "c2c3c7", "fff1e8",
              "ff004d", "ffa300", "ffec27", "00e436", "29adff", "83769c", "ff77a8", "ffccaa"],
}
HEX_KEYS = "0123456789abcdef"
TRANSPARENT_CHARS = {".", " "}


class SpecError(Exception):
    pass


# ----------------------------------------------------------------------------- colors

def parse_hex(s: str) -> tuple[int, int, int, int]:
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


def build_palette(spec_pal) -> dict[str, tuple[int, int, int, int]]:
    pal: dict[str, tuple[int, int, int, int]] = {}
    if spec_pal is None:
        spec_pal = "sweetie16"
    if isinstance(spec_pal, str):
        spec_pal = {"$base": spec_pal}
    if not isinstance(spec_pal, dict):
        raise SpecError("'palette' must be a palette name or an object")
    base = spec_pal.get("$base")
    if base:
        if base not in PALETTES:
            raise SpecError(f"unknown base palette '{base}'. Available: {', '.join(PALETTES)}")
        for k, hx in zip(HEX_KEYS, PALETTES[base]):
            pal[k] = parse_hex(hx)
    for k, v in spec_pal.items():
        if k == "$base":
            continue
        pal[k] = (0, 0, 0, 0) if v in (None, "transparent") else parse_hex(v)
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


# ----------------------------------------------------------------------------- drawing

# 5x7 pixel font (uppercase; lowercase is mapped to uppercase). '#' = ink.
FONT5X7 = {k: v.split() for k, v in {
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
    "'": "..#.. ..#.. ..... ..... ..... ..... .....", "x": "..... #...# .#.#. ..#.. .#.#. #...# .....",
    "<": "...#. ..#.. .#... #.... .#... ..#.. ...#.", ">": ".#... ..#.. ...#. ....# ...#. ..#.. .#...",
    "=": "..... ..... ##### ..... ##### ..... .....", "#": ".#.#. ##### .#.#. .#.#. .#.#. ##### .#.#.",
}.items()}


def _glyph(ch):
    if ch in FONT5X7:
        return FONT5X7[ch]
    if ch.upper() in FONT5X7:
        return FONT5X7[ch.upper()]
    return FONT5X7["?"]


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
        tw = len(text) * 5 * k + max(0, len(text) - 1) * spacing * k
        th = 7 * k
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
            for gy, row in enumerate(_glyph(ch)):
                for gx, c in enumerate(row):
                    if c == "#":
                        d.rectangle([cx + gx * k, oy + gy * k, cx + gx * k + k - 1, oy + gy * k + k - 1], fill=col)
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
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    for i in range(length):
        c = cols[min(len(cols) - 1, i * len(cols) // length)]
        if vertical:
            ld.line([(x0, y0 + i), (x1, y0 + i)], fill=c)
        else:
            ld.line([(x0 + i, y0), (x0 + i, y1)], fill=c)
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([x0, y0, x1, y1], radius=int(s.get("radius", 0)), fill=255)
    img.paste(layer, (0, 0), mask)


def draw_bevel(d: ImageDraw.ImageDraw, s: dict, pal):
    x0, y0, x1, y1 = s["box"]
    n = int(s.get("size", 1))
    r = int(s.get("radius", 0))
    light, dark = color(pal, s["light"]), color(pal, s["dark"])
    if s.get("inset"):
        light, dark = dark, light
    fill = color(pal, s["fill"])
    d.rounded_rectangle([x0, y0, x1, y1], radius=r, fill=dark)
    d.rounded_rectangle([x0, y0, x1 - n, y1 - n], radius=r, fill=light)
    d.rounded_rectangle([x0 + n, y0 + n, x1 - n, y1 - n], radius=max(0, r - n), fill=fill)
    if s.get("stroke"):
        d.rounded_rectangle([x0, y0, x1, y1], radius=r, outline=color(pal, s["stroke"]), width=int(s.get("width", 1)))


def draw_shapes(img: Image.Image, shapes, pal, where: str):
    d = ImageDraw.Draw(img)
    for i, s in enumerate(shapes or []):
        t = s.get("type")
        fill = color(pal, s.get("fill"))
        stroke = color(pal, s.get("stroke"))
        w = int(s.get("width", 1))
        ctx = f"{where}.shapes[{i}] ({t})"
        try:
            if t == "rect":
                x0, y0, x1, y1 = s["box"]
                d.rectangle([x0, y0, x1, y1], fill=fill, outline=stroke, width=w if stroke else 0)
            elif t == "roundrect":
                x0, y0, x1, y1 = s["box"]
                d.rounded_rectangle([x0, y0, x1, y1], radius=int(s.get("radius", 2)), fill=fill,
                                    outline=stroke, width=w if stroke else 0)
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
            elif t == "bevel":
                draw_bevel(d, s, pal)
            elif t == "gradient":
                draw_gradient(img, s, pal)
            elif t == "text":
                draw_text(img, s, pal, ctx)
            else:
                raise SpecError(f"{ctx}: unknown shape type '{t}' (rect, roundrect, ellipse, circle, "
                                "polygon, line, points, arc, bevel, gradient, text)")
        except KeyError as e:
            raise SpecError(f"{ctx}: missing field {e}")
        except (TypeError, ValueError) as e:
            raise SpecError(f"{ctx}: {e}")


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


def draw_source(size, src, pal, where):
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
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


def outline(frame: Image.Image, mask_src: Image.Image, col, diagonal: bool) -> Image.Image:
    """Draw a 1px outline around the opaque pixels of mask_src onto frame."""
    W, H = frame.size
    src = mask_src.getchannel("A").load()
    out = frame.copy()
    dst = out.load()
    nb = [(-1, 0), (1, 0), (0, -1), (0, 1)]
    if diagonal:
        nb += [(-1, -1), (1, -1), (-1, 1), (1, 1)]
    for y in range(H):
        for x in range(W):
            if src[x, y] != 0:
                continue
            for dx, dy in nb:
                X, Y = x + dx, y + dy
                if 0 <= X < W and 0 <= Y < H and src[X, Y] > 0:
                    dst[x, y] = col
                    break
    return out


# ----------------------------------------------------------------------------- animation

def ease(kind: str, u: float) -> float:
    if kind == "smooth":
        return u * u * (3 - 2 * u)
    if kind == "in":
        return u * u
    if kind == "out":
        return 1 - (1 - u) * (1 - u)
    return u


def track_value(track, i: int, n: int, default, loop: bool, mode="linear"):
    """track: list of per-frame values, or {"keys": [[t, v], ...], "ease": ...} / list of [t, v]."""
    if track is None:
        return default
    ease_kind = mode
    keys = None
    if isinstance(track, dict):
        ease_kind = track.get("ease", mode)
        keys = track.get("keys")
        if keys is None:
            raise SpecError("track object needs 'keys'")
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
        # wrap from last key back to first key at t = 1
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


def apply_matrix(layer: Image.Image, m) -> Image.Image:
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
    # Pillow samples at output pixel centres; coordinates are continuous (pixel i spans [i, i+1])
    return layer.transform(layer.size, Image.AFFINE, (ia, ib, ic, id_, ie, if_), resample=Image.NEAREST)


# ----------------------------------------------------------------------------- spec

def load_spec(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        raise SpecError(f"invalid JSON: {e}")


def validate(spec):
    if not isinstance(spec, dict):
        raise SpecError("spec must be a JSON object")
    name = spec.get("name")
    if not name or not all(c.isalnum() or c in "-_" for c in name):
        raise SpecError("'name' is required and may only use letters, digits, '-' and '_'")
    size = spec.get("size")
    if not (isinstance(size, list) and len(size) == 2 and all(isinstance(v, int) and v > 0 for v in size)):
        raise SpecError("'size' must be [width, height] in pixels")
    scale = spec.get("scale", 1)
    if not isinstance(scale, int) or scale < 1:
        raise SpecError("'scale' must be an integer >= 1")
    ow, oh = size[0] * scale, size[1] * scale
    if ow > MAX_SIZE or oh > MAX_SIZE:
        raise SpecError(f"output size {ow}x{oh} exceeds the {MAX_SIZE}x{MAX_SIZE} limit (size x scale)")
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
    # cycle check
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
    anims = spec.get("animations") or {"idle": {"frames": 1, "fps": 1}}
    for an, a in anims.items():
        n = a.get("frames")
        if not isinstance(n, int) or not 1 <= n <= 64:
            raise SpecError(f"animation '{an}': 'frames' must be an integer 1..64")
        for tid in (a.get("tracks") or {}):
            if tid not in ids:
                raise SpecError(f"animation '{an}': track for unknown part '{tid}'")
    return pal, anims


def render_frame(spec, pal, anim, i, cache):
    W, H = spec["size"]
    n = anim["frames"]
    loop = anim.get("loop", True)
    tracks = anim.get("tracks") or {}
    parts = spec["parts"]
    by_id = {p["id"]: p for p in parts}
    world = {}
    vis = {}
    alpha = {}

    def resolve(pid):
        if pid in world:
            return
        p = by_id[pid]
        tr = tracks.get(pid, {})
        v = lambda k, d, mode="linear": track_value(tr.get(k), i, n, d, loop, mode)
        pivot = p.get("pivot", [W / 2, H / 2])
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

    frame = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    outlined = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    for p in parts:
        pid = p["id"]
        resolve(pid)
        if not vis[pid] or alpha[pid] <= 0:
            continue
        variants = p.get("variants")
        if variants:
            vi = int(round(track_value(tracks.get(pid, {}).get("variant"), i, n, 0, loop, "step")))
            vi = max(0, min(len(variants) - 1, vi))
            key = (pid, vi)
            src, where = variants[vi], f"part '{pid}'.variants[{vi}]"
        else:
            key = (pid, None)
            src, where = p, f"part '{pid}'"
        if key not in cache:
            layer = draw_source((W, H), src, pal, where)
            if p.get("mirror"):
                layer = mirror_layer(layer, p.get("mirror_axis", (W - 1) / 2))
            cache[key] = layer
        layer = apply_matrix(cache[key], world[pid])
        if alpha[pid] < 1:
            a = layer.getchannel("A").point(lambda x: int(x * alpha[pid]))
            layer = layer.copy()
            layer.putalpha(a)
        frame.alpha_composite(layer)
        if p.get("outline", True):
            outlined.alpha_composite(layer)

    ol = spec.get("outline")
    if ol:
        frame = outline(frame, outlined, color(pal, ol.get("color", "0")), bool(ol.get("diagonal", False)))
    sc = spec.get("scale", 1)
    if sc > 1:
        frame = frame.resize((W * sc, H * sc), Image.NEAREST)
    return frame


def checkerboard(w, h, cell=8):
    bg = Image.new("RGBA", (w, h), (200, 200, 200, 255))
    d = ImageDraw.Draw(bg)
    for y in range(0, h, cell):
        for x in range(0, w, cell):
            if (x // cell + y // cell) % 2:
                d.rectangle([x, y, x + cell - 1, y + cell - 1], fill=(160, 160, 160, 255))
    return bg


def nine_slice_stretch(img: Image.Image, border, tw: int, th: int) -> Image.Image:
    """Resize like a 9-slice sprite: corners fixed, edges and centre stretched (nearest)."""
    l, t, r, b = border
    W, H = img.size
    xs_src = [0, l, W - r, W]
    ys_src = [0, t, H - b, H]
    xs_dst = [0, l, tw - r, tw]
    ys_dst = [0, t, th - b, th]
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


def render(spec_path, out_dir=None, write_frames=False, zoom=None):
    spec = load_spec(spec_path)
    pal, anims = validate(spec)
    name = spec["name"]
    out_dir = out_dir or os.path.join(os.path.dirname(os.path.abspath(spec_path)), f"{name}_out")
    os.makedirs(out_dir, exist_ok=True)
    W, H = spec["size"][0] * spec.get("scale", 1), spec["size"][1] * spec.get("scale", 1)
    if zoom is None:
        zoom = max(1, min(8, 160 // max(W, H)))

    cache = {}
    rendered = {}
    for an, a in anims.items():
        rendered[an] = [render_frame(spec, pal, a, i, cache) for i in range(a["frames"])]

    # atlas
    cols = max(len(f) for f in rendered.values())
    rows = len(rendered)
    sheet = Image.new("RGBA", (cols * W, rows * H), (0, 0, 0, 0))
    meta_frames, tags = [], []
    idx = 0
    for r, (an, frames) in enumerate(rendered.items()):
        fps = anims[an].get("fps", 8)
        dur = int(round(1000 / fps))
        start = idx
        for c, fr in enumerate(frames):
            sheet.paste(fr, (c * W, r * H))
            meta_frames.append({"filename": f"{name}_{an}_{c}", "frame": {"x": c * W, "y": r * H, "w": W, "h": H},
                                "duration": dur})
            idx += 1
        tags.append({"name": an, "from": start, "to": idx - 1, "direction": "forward", "fps": fps,
                     "loop": anims[an].get("loop", True), "row": r})
    sheet_png = os.path.join(out_dir, f"{name}_sheet.png")
    sheet.save(sheet_png)
    meta = {"app": "SpriteForge", "image": f"{name}_sheet.png",
            "size": {"w": sheet.width, "h": sheet.height}, "cell": {"w": W, "h": H}, "frameTags": tags}
    border = None
    if spec.get("nine_slice"):
        sc = spec.get("scale", 1)
        border = [v * sc for v in spec["nine_slice"]]
        meta["nine_slice"] = {"left": border[0], "top": border[1], "right": border[2], "bottom": border[3]}
        meta["unity_border_LBRT"] = [border[0], border[3], border[2], border[1]]
        meta["godot_patch_margins"] = {"left": border[0], "top": border[1], "right": border[2], "bottom": border[3]}
    with open(os.path.join(out_dir, f"{name}_sheet.json"), "w", encoding="utf-8") as f:
        json.dump({"frames": meta_frames, "meta": meta}, f, indent=2)

    # single-frame animations (UI states, static sprites, icons) -> one PNG each
    states = []
    for an, frames in rendered.items():
        if len(frames) == 1:
            p = os.path.join(out_dir, f"{name}_{an}.png")
            frames[0].save(p)
            states.append(p)

    # gifs (only for real animations)
    gifs = []
    for an, frames in rendered.items():
        if len(frames) < 2:
            continue
        fps = anims[an].get("fps", 8)
        big = [fr.resize((W * zoom, H * zoom), Image.NEAREST) for fr in frames]
        p = os.path.join(out_dir, f"{name}_{an}.gif")
        big[0].save(p, save_all=True, append_images=big[1:], duration=int(round(1000 / fps)),
                    loop=0 if anims[an].get("loop", True) else 1, disposal=2, optimize=False)
        gifs.append(p)

    # frames
    if write_frames:
        fdir = os.path.join(out_dir, "frames")
        os.makedirs(fdir, exist_ok=True)
        for an, frames in rendered.items():
            for i, fr in enumerate(frames):
                fr.save(os.path.join(fdir, f"{name}_{an}_{i:02d}.png"))

    # preview contact sheet (for visual review)
    per_row = 8
    cw, ch = W * zoom, H * zoom
    label_h, gap = 14, 4
    blocks = []
    for an, frames in rendered.items():
        lines = math.ceil(len(frames) / per_row)
        blocks.append((an, frames, lines))
    pw = gap + min(per_row, cols) * (cw + gap)
    ph = sum(label_h + lines * (ch + gap) for _, _, lines in blocks) + gap
    stretched = None
    if border:
        first = next(iter(rendered.values()))[0]
        sw, sh = int(W * 2), int(H * 1.5)
        bz = [v * zoom for v in border]
        stretched = nine_slice_stretch(first, border, sw, sh).resize((sw * zoom, sh * zoom), Image.NEAREST)
        # draw slice guides on a copy for review
        pw = max(pw, gap + stretched.width + gap + cw + gap)
        ph += label_h + max(stretched.height, ch) + gap
    prev = Image.new("RGBA", (pw, ph), (40, 40, 48, 255))
    d = ImageDraw.Draw(prev)
    font = ImageFont.load_default()
    y = gap
    for an, frames, lines in blocks:
        d.text((gap, y), f"{an}  ({len(frames)}f @ {anims[an].get('fps', 8)}fps)", fill=(235, 235, 235, 255), font=font)
        y += label_h
        for i, fr in enumerate(frames):
            cx = gap + (i % per_row) * (cw + gap)
            cy = y + (i // per_row) * (ch + gap)
            cell = checkerboard(cw, ch, max(4, zoom * 2))
            cell.alpha_composite(fr.resize((cw, ch), Image.NEAREST))
            prev.paste(cell, (cx, cy))
        y += lines * (ch + gap)
    if stretched is not None:
        d.text((gap, y), "9-slice test: stretched to 2x width, 1.5x height  |  slice guides", fill=(235, 235, 235, 255), font=font)
        y += label_h
        cell = checkerboard(stretched.width, stretched.height, max(4, zoom * 2))
        cell.alpha_composite(stretched)
        prev.paste(cell, (gap, y))
        guide = checkerboard(cw, ch, max(4, zoom * 2))
        guide.alpha_composite(next(iter(rendered.values()))[0].resize((cw, ch), Image.NEAREST))
        gd = ImageDraw.Draw(guide)
        l, t, r, b = [v * zoom for v in border]
        for gx in (l, cw - r):
            gd.line([(gx, 0), (gx, ch)], fill=(255, 0, 255, 255))
        for gy in (t, ch - b):
            gd.line([(0, gy), (cw, gy)], fill=(255, 0, 255, 255))
        prev.paste(guide, (gap + stretched.width + gap, y))
        y += max(stretched.height, ch) + gap
    prev_png = os.path.join(out_dir, f"{name}_preview.png")
    prev.save(prev_png)

    res = {"out_dir": out_dir, "sheet": sheet_png, "preview": prev_png, "gifs": gifs, "states": states,
           "cell": [W, H], "animations": {an: len(f) for an, f in rendered.items()}}
    if border:
        res["nine_slice"] = meta["nine_slice"]
    return res


TEMPLATE = {
    "name": "slime",
    "size": [32, 32],
    "scale": 1,
    "palette": {"$base": "sweetie16"},
    "outline": {"color": "0"},
    "parts": [
        {"id": "shadow", "outline": False, "shapes": [{"type": "ellipse", "box": [8, 27, 23, 30], "fill": "#00000055"}]},
        {"id": "body", "pivot": [16, 28], "shapes": [
            {"type": "ellipse", "box": [5, 12, 26, 28], "fill": "6"},
            {"type": "ellipse", "box": [7, 13, 22, 23], "fill": "5"},
            {"type": "rect", "box": [9, 15, 10, 16], "fill": "c"}]},
        {"id": "eyes", "parent": "body", "mirror": True, "mirror_axis": 15.5,
         "variants": [
             {"shapes": [{"type": "rect", "box": [11, 18, 12, 20], "fill": "0"}]},
             {"shapes": [{"type": "rect", "box": [11, 20, 12, 20], "fill": "0"}]}]}
    ],
    "animations": {
        "idle": {"frames": 6, "fps": 8, "tracks": {
            "body": {"sy": {"keys": [[0, 1], [0.5, 0.88]], "ease": "smooth"},
                     "sx": {"keys": [[0, 1], [0.5, 1.08]], "ease": "smooth"}},
            "eyes": {"variant": [0, 0, 0, 0, 1, 0]}}},
        "jump": {"frames": 8, "fps": 12, "loop": True, "tracks": {
            "body": {"y": [0, 0, -5, -9, -10, -8, -3, 0],
                     "sy": [0.8, 1.15, 1.1, 1.0, 1.0, 1.0, 1.05, 0.8],
                     "sx": [1.2, 0.9, 0.92, 1.0, 1.0, 1.0, 0.96, 1.2]},
            "shadow": {"sx": [1, 1, 0.8, 0.65, 0.6, 0.7, 0.9, 1]}}}
    }
}


def main(argv=None):
    ap = argparse.ArgumentParser(description="SpriteForge: JSON spec -> pixel-art sprites & animations")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("render")
    r.add_argument("spec", nargs="+", help="one or more spec files (e.g. a whole UI kit)")
    r.add_argument("--out", help="output folder (with several specs: one subfolder per sprite)")
    r.add_argument("--frames", action="store_true", help="also write one PNG per frame")
    r.add_argument("--zoom", type=int, help="upscale factor for GIF and preview (default: auto)")
    v = sub.add_parser("validate")
    v.add_argument("spec")
    sub.add_parser("palettes")
    t = sub.add_parser("template")
    t.add_argument("out")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "render":
            many = len(a.spec) > 1
            results = []
            for sp in a.spec:
                out = a.out
                if many and out:
                    out = os.path.join(out, load_spec(sp).get("name", os.path.splitext(os.path.basename(sp))[0]))
                results.append(render(sp, out, a.frames, a.zoom))
            print(json.dumps(results if many else results[0], indent=2))
        elif a.cmd == "validate":
            validate(load_spec(a.spec))
            print("OK")
        elif a.cmd == "palettes":
            for nme, cols in PALETTES.items():
                print(nme + ": " + "  ".join(f"{k}=#{c}" for k, c in zip(HEX_KEYS, cols)))
        elif a.cmd == "template":
            with open(a.out, "w", encoding="utf-8") as f:
                json.dump(TEMPLATE, f, indent=2)
            print(a.out)
    except SpecError as e:
        sys.stderr.write(f"SPEC ERROR: {e}\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
