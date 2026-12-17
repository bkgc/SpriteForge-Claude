"""SpriteForge interiors: a room builder (walls, floors, room border / ceiling autotile) and furniture,
drawn on a 16 px design grid in a 3/4 top-down view and exported at several pixel sizes (16, 32, 48...).

Everything here is deterministic (same spec -> same pixels) and drawn from palette ramps ordered
dark -> light, with one outline colour and light from the top-left, so walls, floors and props made
separately still belong to the same pack.

  floor(kind, ramp, seed)    one seamless 16x16 floor tile: planks, herringbone, parquet, checker, tiles,
                             bricks, stone, carpet, mosaic
  wall(kind, ramp, rows)     one seamless 16 px wide column of wall, `rows` tiles tall, with a top trim and
                             a baseboard: plain, stripes, vstripes, dots, wood, panel, bricks, tiles
  border_source(...)         RPG Maker A2-style source (32x48) for the room border / ceiling blob autotile
  prop(kind, ...)            furniture and props sized in whole tiles (see PROPS)

The renderer (spriteforge.py) packs them into an atlas per export size, autotiles the border into 47 tiles,
writes Unity Rule Tile definitions and a demo room.
"""
from __future__ import annotations

import json
import math
import os
import random

from PIL import Image, ImageDraw

import sfgame  # collision footprints

T = 16  # design tile size; exports are integer upscales of it (16, 32, 48 ...)

# kind -> (tiles wide, tiles tall, needs) ; "wall" props hang on a wall, the others stand on the floor
PROPS = {
    "bed": (1, 2, "floor"), "double_bed": (2, 2, "floor"), "sofa": (2, 2, "floor"), "armchair": (1, 2, "floor"),
    "chair": (1, 2, "floor"), "table": (2, 2, "floor"), "nightstand": (1, 1, "floor"), "desk": (2, 2, "floor"),
    "bookshelf": (1, 2, "floor"), "wardrobe": (2, 2, "floor"), "dresser": (2, 2, "floor"), "rug": (3, 2, "floor"),
    "plant": (1, 2, "floor"), "floor_lamp": (1, 2, "floor"), "table_lamp": (1, 1, "floor"), "tv": (2, 2, "floor"),
    "fridge": (1, 2, "floor"), "stove": (1, 2, "floor"), "counter": (1, 2, "floor"), "sink": (1, 2, "floor"),
    "bathtub": (2, 2, "floor"), "toilet": (1, 2, "floor"), "crate": (1, 1, "floor"),
    "window": (2, 1, "wall"), "door": (1, 2, "wall"), "painting": (1, 1, "wall"), "clock": (1, 1, "wall"),
    "shelf": (2, 1, "wall"),
}
FLOORS = ("planks", "herringbone", "parquet", "checker", "tiles", "bricks", "stone", "carpet", "mosaic")
WALLS = ("plain", "stripes", "vstripes", "dots", "wood", "panel", "bricks", "tiles")

# default ramps (forge palette names, dark -> light)
WOOD = ["d0", "d1", "d2", "d3"]
DARK_WOOD = ["w0", "w1", "w2", "w3"]
CLOTH = ["c0", "c1", "c2", "c3"]
LINEN = ["n0", "n1", "n2", "n3"]
METAL = ["m1", "m2", "m3", "m4"]
GLASS = ["a1", "a2", "a3"]
LEAF = ["l1", "l2", "l3", "l4"]
CLAY = ["r1", "r2", "r3", "k2"]
BOOKS = ["c2", "b2", "e2", "o1", "p2", "k1", "a1"]


def _hash(*v):
    h = 2166136261
    for x in v:
        h = ((h ^ (int(x) & 0xFFFFFFFF)) * 16777619) & 0xFFFFFFFF
    return h


class Pen:
    """Small pixel-drawing helper on an RGBA layer (clipped)."""

    def __init__(self, img):
        self.img = img
        self.px = img.load()
        self.W, self.H = img.size

    def p(self, x, y, c):
        if 0 <= x < self.W and 0 <= y < self.H and c is not None:
            self.px[x, y] = c

    def rect(self, x0, y0, x1, y1, c):
        for y in range(max(0, y0), min(self.H, y1 + 1)):
            for x in range(max(0, x0), min(self.W, x1 + 1)):
                self.px[x, y] = c

    def h(self, x0, x1, y, c):
        self.rect(x0, y, x1, y, c)

    def v(self, x, y0, y1, c):
        self.rect(x, y0, x, y1, c)

    def ellipse(self, x0, y0, x1, y1, c):
        ImageDraw.Draw(self.img).ellipse([x0, y0, x1, y1], fill=c)

    def get(self, x, y):
        return self.px[x, y] if 0 <= x < self.W and 0 <= y < self.H else (0, 0, 0, 0)


def outline(layer, c):
    """Paint the silhouette edge of `layer` (opaque pixels touching transparency or the canvas edge) with c."""
    W, H = layer.size
    px = layer.load()
    a = [[px[x, y][3] > 0 for x in range(W)] for y in range(H)]
    for y in range(H):
        for x in range(W):
            if a[y][x] and any(not (0 <= X < W and 0 <= Y < H) or not a[Y][X]
                               for X, Y in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1))):
                px[x, y] = c


def block(P: Pen, x0, y0, x1, y1, top, r, ol=None):
    """A piece of furniture seen in 3/4 view: a lit top face `top` px deep over a front face. r = ramp
    [dark, mid-dark, mid, light]; the outer 1 px ring is left for the outline pass."""
    P.rect(x0, y0, x1, y1, r[2])
    P.rect(x0, y0, x1, y0 + top - 1, r[3])                 # top face
    P.h(x0, x1, y0 + top, r[1])                            # lip shadow under the top
    P.v(x1 - 1, y0 + top + 1, y1, r[1])                    # shaded right side of the front
    P.h(x0, x1, y1 - 1, r[1])                              # bottom shade
    P.h(x0 + 1, x1 - 2, y0 + 1, _lighter(r))               # rim light on the top edge
    if ol is not None:
        P.h(x0, x1, y0 + top, ol)


def _lighter(r):
    return r[-1]


def legs(P: Pen, xs, y0, y1, c, ol):
    for x in xs:
        P.rect(x, y0, x + 1, y1, c)
        P.p(x + 1, y1, ol)


# ============================================================================= floors

def floor(kind, ramp, seed=1, variant=0, accent=None):
    """One seamless 16x16 floor tile. ramp: 3-4 colours dark -> light. accent: optional second ramp
    (checker, mosaic). Variants change only small details so a floor stays calm."""
    r = list(ramp) + [ramp[-1]] * (4 - len(ramp))
    a = list(accent or ramp)
    a = a + [a[-1]] * (4 - len(a))
    img = Image.new("RGBA", (T, T), r[2])
    P = Pen(img)
    rnd = random.Random(_hash(seed, variant, len(kind)))
    if kind == "planks":
        # 4 boards of 4 px: lit top edge, body, seam; one staggered butt joint per board, a little grain
        for row in range(4):
            y0 = row * 4
            joint = (row * 9 + seed * 5) % 16
            P.h(0, T - 1, y0, r[3])
            P.h(0, T - 1, y0 + 3, r[1])
            P.v(joint, y0, y0 + 2, r[1])
            P.p(joint, y0 + 3, r[0])
            P.p((joint + 1) % 16, y0, r[2])
            gx = (joint + 4 + rnd.randint(0, 6)) % 16
            P.p(gx, y0 + 1 + (row % 2), r[1])
            P.p((gx + 1) % 16, y0 + 1 + (row % 2), r[1])
        if variant:
            x, y = rnd.randint(2, 12), rnd.choice((1, 5, 9, 13))
            P.p(x, y, r[0])
            P.p(x + 1, y, r[1])                                      # knot
    elif kind in ("herringbone", "parquet"):
        for y in range(T):
            for x in range(T):
                col = x // 4
                lx = x % 4
                if kind == "herringbone":
                    t = (y - lx) % 16 if col % 2 == 0 else (y + lx) % 16
                    piece = ((y - lx) // 8) if col % 2 == 0 else ((y + lx) // 8)
                    seam = t % 8 == 0
                else:  # parquet: 8x8 squares of 2px slats, alternating direction
                    bx, by = x // 8, y // 8
                    vert = (bx + by) % 2 == 0
                    t = (x % 8) if vert else (y % 8)
                    piece = (bx + by * 2) + (t // 2)
                    seam = t % 2 == 1 and t != 7
                    if (x % 8 == 7) or (y % 8 == 7):
                        seam = True
                c = r[2] if (piece + col) % 2 else (r[3] if kind == "herringbone" else r[2])
                if kind == "parquet":
                    c = r[2] if ((x // 8 + y // 8) % 2) else r[3]
                if seam:
                    c = r[1]
                if kind == "herringbone" and lx == 3:
                    c = r[1]
                P.p(x, y, c)
        if variant:
            P.p(rnd.randint(1, 14), rnd.randint(1, 14), r[1])
    elif kind == "checker":
        for y in range(T):
            for x in range(T):
                on = (x // 8 + y // 8) % 2 == 0
                c = a[3] if on else r[1]
                if x % 8 == 0 or y % 8 == 0:
                    c = a[-1] if on else r[2]          # bevel highlight on the top-left of each square
                if x % 8 == 7 or y % 8 == 7:
                    c = a[1] if on else r[0]
                P.p(x, y, c)
    elif kind == "tiles":
        for y in range(T):
            for x in range(T):
                c = r[2]
                if x % 8 == 7 or y % 8 == 7:
                    c = r[1]                           # grout
                elif x % 8 == 0 or y % 8 == 0:
                    c = r[3]
                P.p(x, y, c)
        for cx, cy in ((2, 2), (10, 10)):
            P.p(cx, cy, r[3])
            P.p(cx + 1, cy, r[3])
        if variant:
            x0, y0 = rnd.choice((0, 8)), rnd.choice((0, 8))
            P.p(x0 + 4, y0 + 3, r[1])
            P.p(x0 + 5, y0 + 4, r[1])                  # hairline crack
    elif kind == "bricks":
        for row in range(4):
            y0 = row * 4
            off = 4 if row % 2 else 0
            for x in range(T):
                for dy in range(4):
                    y = y0 + dy
                    lx = (x + off) % 8
                    c = r[2] if (_hash(seed, (x + off) // 8, row) % 3) else r[3]
                    if dy == 3 or lx == 7:
                        c = r[1]
                    elif dy == 0 and lx < 6:
                        c = r[3]
                    P.p(x, y, c)
        if variant:
            P.p(rnd.randint(1, 14), rnd.choice((1, 5, 9, 13)), r[1])
    elif kind == "stone":
        # large slabs 8x8 offset by half on odd rows, with a soft bevel
        for y in range(T):
            for x in range(T):
                row = y // 8
                lx = (x + (4 if row % 2 else 0)) % 8
                ly = y % 8
                c = r[2] if _hash(seed, (x + (4 if row % 2 else 0)) // 8, row) % 4 else r[1]
                if lx == 7 or ly == 7:
                    c = r[0]
                elif lx == 0 or ly == 0:
                    c = r[3]
                P.p(x, y, c)
        if variant:
            x, y = rnd.randint(2, 12), rnd.randint(2, 12)
            P.p(x, y, r[1])
            P.p(x + 1, y + 1, r[1])
    elif kind == "carpet":
        # soft pile: an even, periodic sprinkle of lighter and darker fibres (no clumps)
        for y in range(T):
            for x in range(T):
                h = _hash(seed + variant, x, y) % 40
                c = r[2]
                if h == 0 and (x + y) % 2 == 0:
                    c = r[3]
                elif h == 1 and (x + y) % 2 == 1:
                    c = r[1]
                P.p(x, y, c)
    elif kind == "mosaic":
        for y in range(T):
            for x in range(T):
                lx, ly = x % 8 - 3.5, y % 8 - 3.5
                d = math.hypot(lx, ly)
                c = r[2]
                if 2.2 < d < 3.4:
                    c = a[1]
                elif d <= 2.2:
                    c = a[3] if lx + ly < -1 else a[2]
                if x % 8 == 7 or y % 8 == 7:
                    c = r[1]
                P.p(x, y, c)
    else:
        raise ValueError(f"unknown floor kind '{kind}' ({', '.join(FLOORS)})")
    return img


# ============================================================================= walls

def wall(kind, ramp, rows=2, seed=1, variant=0, trim=None, base=None, ol=None, accent=None):
    """One 16 px wide, seamless wall column `rows` tiles tall: an outlined top trim, the wall face and a
    baseboard. ramp: 3-4 colours dark -> light for the face; trim / base: ramps for the trim and the
    baseboard; accent: second ramp (stripes, panel)."""
    r = list(ramp) + [ramp[-1]] * (4 - len(ramp))
    tr = list(trim or ramp)
    bs = list(base or r)
    ac = list(accent or r)
    ac = ac + [ac[-1]] * (4 - len(ac))
    H = rows * T
    img = Image.new("RGBA", (T, H), r[2])
    P = Pen(img)
    rnd = random.Random(_hash(seed, variant, len(kind)))
    top, bot = 3, H - 4                      # face spans rows top..bot-1
    for y in range(top, bot):
        for x in range(T):
            c = r[2]
            fy = y - top
            if kind == "stripes":
                band = fy % 8
                c = r[2] if band not in (0, 1, 5) else (ac[1] if band == 5 else ac[3])
            elif kind == "vstripes":
                c = ac[3] if x % 8 in (0, 1) else (ac[1] if x % 8 == 2 else r[2])
            elif kind == "dots":
                c = ac[1] if (x % 8 == 3 and fy % 8 == 3) or (x % 8 == 7 and fy % 8 == 7) else r[2]
            elif kind == "wood":
                lx = x % 4
                c = r[3] if lx == 0 else (r[1] if lx == 3 else r[2])
                if lx in (1, 2) and _hash(seed + variant, x // 4, fy // 5) % 7 == 0 and fy % 5 == 2:
                    c = r[1]
            elif kind == "panel":
                split = top + (bot - top) * 5 // 9
                if y >= split:
                    ly = y - split
                    c = ac[2]
                    if ly == 0:
                        c = ac[3]                                  # chair rail
                    elif ly == 1:
                        c = ac[0]
                    elif x % 8 in (1, 6) and 3 <= ly < bot - split - 2:
                        c = ac[1]                                  # raised panel edges
                    elif x % 8 in (2, 3, 4, 5) and ly in (3, bot - split - 3):
                        c = ac[1]
                    elif x % 8 in (2, 3, 4, 5) and 3 < ly < bot - split - 3:
                        c = ac[3] if ly == 4 else ac[2]
            elif kind == "bricks":
                row = fy // 4
                lx = (x + (4 if row % 2 else 0)) % 8
                c = r[2] if _hash(seed + variant, (x + (4 if row % 2 else 0)) // 8, row) % 4 else r[3]
                if fy % 4 == 3 or lx == 7:
                    c = r[1]
            elif kind == "tiles":
                c = r[3] if x % 8 == 0 or fy % 8 == 0 else r[2]
                if x % 8 == 7 or fy % 8 == 7:
                    c = r[1]
            elif kind != "plain":
                raise ValueError(f"unknown wall kind '{kind}' ({', '.join(WALLS)})")
            P.p(x, y, c)
    for y in range(bot - 2, bot):              # soft ambient shade just above the baseboard
        for x in range(T):
            if (x + y) % 2 == 0 or y == bot - 1:
                cur = P.get(x, y)
                if cur in (r[2], r[3]):
                    P.p(x, y, r[1])
    # top trim: outline, two light rows, a shade row
    P.h(0, T - 1, 0, ol or tr[0])
    P.h(0, T - 1, 1, tr[-1])
    P.h(0, T - 1, 2, tr[-2] if len(tr) > 1 else tr[-1])
    # baseboard: dark line, board, lit edge
    P.h(0, T - 1, bot, ol or bs[0])
    P.h(0, T - 1, bot + 1, bs[-1])
    P.h(0, T - 1, bot + 2, bs[-2] if len(bs) > 1 else bs[-1])
    P.h(0, T - 1, bot + 3, bs[1] if len(bs) > 2 else bs[0])
    if variant and kind in ("plain", "stripes", "vstripes", "dots"):
        # a small detail on alternate columns: a nail / scuff
        P.p(rnd.randint(3, 12), top + rnd.randint(3, max(4, (bot - top) // 2)), r[1])
    return img


# ============================================================================= room border / ceiling

def border_source(fill, line, shade=None, inset=0):
    """A2 source (2T x 3T) for the room border: `fill` with a `line` outline where it meets the room,
    a `shade` ring just inside it and, with inset > 0, a second line `inset` px in (double wall line)."""
    src = Image.new("RGBA", (2 * T, 3 * T), (0, 0, 0, 0))
    P = Pen(src)
    P.rect(0, 0, T - 1, T - 1, fill)            # thumbnail
    P.rect(T, 0, 2 * T - 1, T - 1, fill)        # inner corners
    P.rect(0, T, 2 * T - 1, 3 * T - 1, fill)    # outer block
    rings = [(0, line)]
    if shade is not None:
        rings.append((1, shade))
    if inset:
        rings.append((inset, line))
        if shade is not None:
            rings.append((inset + 1, shade))
    x0, y0, x1, y1 = 0, T, 2 * T - 1, 3 * T - 1
    for k, c in sorted(rings, key=lambda kc: -kc[0]):
        P.h(x0 + k, x1 - k, y0 + k, c)
        P.h(x0 + k, x1 - k, y1 - k, c)
        P.v(x0 + k, y0 + k, y1 - k, c)
        P.v(x1 - k, y0 + k, y1 - k, c)
    # inner corners: L-shaped joins at the 4 corners of the inner-corner tile
    for k, c in sorted(rings, key=lambda kc: -kc[0]):
        for cx, cy, sx, sy in ((T, 0, 1, 1), (2 * T - 1, 0, -1, 1), (T, T - 1, 1, -1), (2 * T - 1, T - 1, -1, -1)):
            for i in range(k + 1):
                P.p(cx + sx * k, cy + sy * i, c)
                P.p(cx + sx * i, cy + sy * k, c)
    return src


# ============================================================================= props

def _ramp(spec, key, default, col):
    names = spec.get(key, default)
    r = [col(n) for n in names]
    return r + [r[-1]] * (4 - len(r))


def prop(kind, spec, col, ol):
    """Draw prop `kind` on a canvas of whole tiles (see PROPS). spec: colour options (`color`, `wood`,
    `metal`, `linen`, `glass`, `leaf`, `pot`, `books`, `accent`, `seed`, `size` for rugs/shelves)."""
    if kind not in PROPS:
        raise ValueError(f"unknown prop '{kind}' ({', '.join(sorted(PROPS))})")
    tw, th, _ = PROPS[kind]
    if kind in ("rug", "shelf", "counter") and spec.get("tiles"):
        tw, th = spec["tiles"]
    W, H = tw * T, th * T
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    P = Pen(img)
    wd = _ramp(spec, "wood", WOOD, col)
    cl = _ramp(spec, "color", CLOTH, col)
    ln = _ramp(spec, "linen", LINEN, col)
    mt = _ramp(spec, "metal", METAL, col)
    gl = _ramp(spec, "glass", GLASS, col)
    lf = _ramp(spec, "leaf", LEAF, col)
    pot = _ramp(spec, "pot", CLAY, col)
    acc = _ramp(spec, "accent", ["o0", "o1", "o2"], col)
    rnd = random.Random(spec.get("seed", 1))
    post = []  # details drawn after the outline (internal lines, glints)

    if kind in ("bed", "double_bed"):
        x1 = W - 1
        block(P, 0, 0, x1, 9, 3, wd)                                   # headboard
        P.rect(1, 9, x1 - 1, H - 5, ln[3])                             # sheet
        P.v(x1 - 1, 9, H - 5, ln[2])
        pillows = [(2, x1 - 2)] if kind == "bed" else [(2, W // 2 - 2), (W // 2 + 1, x1 - 2)]
        for a, b in pillows:
            P.rect(a, 10, b, 14, ln[3])
            P.h(a, b, 15, ln[1])
            P.h(a + 1, b - 1, 10, ln[2])
            P.v(b, 11, 14, ln[2])
        P.rect(1, 17, x1 - 1, H - 5, cl[2])                            # blanket
        P.rect(1, 17, x1 - 1, 19, cl[3])                               # folded edge
        P.h(1, x1 - 1, 20, cl[1])
        P.v(x1 - 1, 20, H - 5, cl[1])
        for y in range(23, H - 6, 4):
            P.p(3 + (y % 3), y, cl[1])
        block(P, 0, H - 5, x1, H - 1, 1, wd)                           # footboard
        post += [("h", 0, x1, 9, ol), ("h", 0, x1, H - 5, ol), ("h", 1, x1 - 1, 16, ln[1])]
    elif kind == "sofa":
        y0 = 10
        P.rect(0, y0 + 3, W - 1, H - 3, cl[1])                         # body
        block(P, 2, y0, W - 3, y0 + 9, 3, cl)                          # backrest
        for i, (a, b) in enumerate(((3, W // 2 - 1), (W // 2, W - 4))):   # seat cushions
            block(P, a, y0 + 9, b, y0 + 17, 4, cl)
        for a in (0, W - 4):                                           # arms
            block(P, a, y0 + 5, a + 3, H - 3, 3, cl)
        legs(P, (2, W - 4), H - 3, H - 1, wd[1], ol)
        post += [("v", W // 2 - 1, y0 + 9, y0 + 17, cl[0]), ("h", 4, W - 5, y0 + 9, cl[0])]
    elif kind == "armchair":
        y0 = 12
        P.rect(0, y0 + 3, W - 1, H - 3, cl[1])
        block(P, 2, y0, W - 3, y0 + 8, 3, cl)
        block(P, 3, y0 + 8, W - 4, y0 + 15, 4, cl)
        for a in (0, W - 4):
            block(P, a, y0 + 5, a + 3, H - 3, 3, cl)
        legs(P, (2, W - 4), H - 3, H - 1, wd[1], ol)
        post += [("h", 4, W - 5, y0 + 8, cl[0])]
    elif kind == "chair":
        y0 = 12
        P.rect(3, y0, W - 4, y0 + 9, wd[2])                            # back (seen from the front)
        P.rect(4, y0 + 1, W - 5, y0 + 2, wd[3])
        for x in range(5, W - 5, 3):
            P.v(x, y0 + 4, y0 + 8, wd[1])
        block(P, 2, y0 + 9, W - 3, y0 + 15, 3, wd)                     # seat
        legs(P, (3, W - 5), y0 + 15, H - 1, wd[1], ol)
    elif kind == "table":
        y0 = 10
        block(P, 0, y0, W - 1, y0 + 15, 11, wd)                        # top + apron
        for y in (y0 + 4, y0 + 8):
            P.h(2, W - 3, y, wd[2])                                    # plank seams on the top
        legs(P, (1, W - 3), y0 + 15, H - 1, wd[1], ol)
        if spec.get("cloth"):
            cc = _ramp(spec, "cloth", LINEN, col)
            P.rect(4, y0 + 2, W - 5, y0 + 9, cc[3])
            P.h(4, W - 5, y0 + 10, cc[2])
    elif kind == "nightstand":
        block(P, 1, 1, W - 2, H - 3, 4, wd)
        P.rect(4, 8, W - 5, 10, wd[1])                                 # drawer
        P.h(5, W - 6, 8, wd[3])
        P.p(W // 2, 9, acc[2])
        legs(P, (2, W - 4), H - 3, H - 1, wd[1], ol)
    elif kind == "desk":
        y0 = 10
        block(P, 0, y0, W - 1, y0 + 13, 9, wd)
        block(P, W - 12, y0 + 9, W - 1, H - 2, 1, wd)                  # drawer pedestal
        for y in (y0 + 13, y0 + 17):
            P.h(W - 10, W - 3, y, wd[1])
            P.p(W - 7, y + 2, acc[2])
        legs(P, (1,), y0 + 13, H - 1, wd[1], ol)
        if spec.get("items", True):
            P.rect(3, y0 + 2, 9, y0 + 6, ln[3])                       # papers
            P.h(4, 8, y0 + 4, ln[1])
            P.rect(12, y0 + 1, 15, y0 + 5, mt[2])                      # mug / lamp base
            P.p(13, y0 + 2, mt[3])
    elif kind == "bookshelf":
        block(P, 0, 0, W - 1, H - 1, 3, wd)
        P.rect(2, 4, W - 3, H - 4, wd[0])                              # dark inside
        books = [col(c) for c in spec.get("books", BOOKS)]
        for sy in (5, 14, 23):
            x = 2
            while x < W - 2:
                bw = 1 + (rnd.random() < 0.4)
                bh = rnd.randint(5, 7)
                c = books[rnd.randrange(len(books))]
                if rnd.random() < 0.12:
                    x += 1
                    continue
                P.rect(x, sy + 7 - bh, min(x + bw - 1, W - 3), sy + 6, c)
                P.p(x, sy + 7 - bh, _lift(c))
                x += bw
            P.h(1, W - 2, sy + 7, wd[3])                               # shelf board
            P.h(1, W - 2, sy + 8, wd[1])
    elif kind == "wardrobe":
        block(P, 0, 0, W - 1, H - 3, 4, wd)
        P.v(W // 2 - 1, 6, H - 5, wd[0])
        for a, b in ((3, W // 2 - 3), (W // 2 + 1, W - 4)):            # door panels
            P.rect(a, 7, b, H - 7, wd[1])
            P.rect(a + 1, 8, b - 1, H - 8, wd[2])
            P.h(a + 1, b - 1, 8, wd[3])
        P.p(W // 2 - 3, 16, acc[2])
        P.p(W // 2 + 2, 16, acc[2])
        legs(P, (1, W - 3), H - 3, H - 1, wd[1], ol)
    elif kind == "dresser":
        y0 = 10
        block(P, 0, y0, W - 1, H - 3, 4, wd)
        for row in range(2):
            y = y0 + 6 + row * 7
            for a, b in ((3, W // 2 - 2), (W // 2 + 1, W - 4)):
                P.rect(a, y, b, y + 4, wd[1])
                P.rect(a + 1, y + 1, b - 1, y + 3, wd[2])
                P.p((a + b) // 2, y + 2, acc[2])
        legs(P, (1, W - 3), H - 3, H - 1, wd[1], ol)
        if spec.get("items", True):
            P.rect(4, y0 - 4, 7, y0 + 1, gl[1])                        # vase / mirror
            P.p(5, y0 - 3, gl[-1])
    elif kind == "rug":
        P.rect(0, 0, W - 1, H - 1, cl[1])
        P.rect(2, 2, W - 3, H - 3, acc[2])                             # border band
        P.rect(4, 4, W - 5, H - 5, cl[2])                              # field
        for x in range(5, W - 5, 4):
            P.p(x, 3, cl[1])
            P.p(x, H - 4, cl[1])
        for y in range(5, H - 5, 4):
            P.p(3, y, cl[1])
            P.p(W - 4, y, cl[1])
        cx, cy = W // 2, H // 2                                        # medallion
        for y in range(H):
            for x in range(W):
                if abs(x - cx + 0.5) / max(2, (W - 12) / 2) + abs(y - cy + 0.5) / max(2, (H - 12) / 2) <= 1:
                    P.p(x, y, cl[3] if (x + y) % 2 else acc[1])
        P.h(1, W - 2, 1, cl[3])
    elif kind == "plant":
        P.rect(4, 24, W - 5, H - 2, pot[2])                            # pot
        P.rect(3, 22, W - 4, 24, pot[3])
        P.v(W - 5, 25, H - 2, pot[1])
        P.h(4, W - 5, 22, pot[1])
        leaves = [(8, 8, 5), (4, 13, 4), (12, 13, 4), (7, 17, 4), (10, 5, 3), (5, 6, 3)]
        for i, (cx, cy, rr) in enumerate(leaves):
            P.ellipse(cx - rr, cy - rr, cx + rr, cy + rr, lf[1])
            P.ellipse(cx - rr + 1, cy - rr + 1, cx + rr - 2, cy + rr - 2, lf[2])
            P.p(cx - 1, cy - rr + 2, lf[3])
            P.p(cx, cy - rr + 2, lf[3])
        P.v(8, 19, 22, lf[0])
    elif kind == "floor_lamp":
        P.rect(4, H - 3, W - 5, H - 1, mt[1])                          # base
        P.h(5, W - 6, H - 3, mt[3])
        P.v(7, 9, H - 4, mt[1])
        P.v(8, 9, H - 4, mt[2])
        P.rect(3, 1, W - 4, 9, ln[3])                                  # shade
        P.h(2, W - 3, 9, ln[1])
        P.v(W - 4, 2, 8, ln[2])
        P.rect(5, 2, 7, 4, acc[2])                                     # warm glow
    elif kind == "table_lamp":
        P.rect(4, 12, W - 5, H - 1, mt[1])
        P.h(5, W - 6, 12, mt[3])
        P.v(7, 7, 11, mt[2])
        P.rect(3, 1, W - 4, 7, ln[3])
        P.h(3, W - 4, 7, ln[1])
        P.rect(5, 2, 6, 3, acc[2])
    elif kind == "tv":
        y0 = 4
        P.rect(1, y0, W - 2, y0 + 15, mt[0])                           # screen bezel
        P.rect(3, y0 + 2, W - 4, y0 + 13, gl[0])
        for i in range(4):                                             # reflection streak
            P.p(5 + i, y0 + 6 - i, gl[2])
            P.p(6 + i, y0 + 6 - i, gl[1])
        P.rect(W // 2 - 2, y0 + 16, W // 2 + 1, y0 + 17, mt[1])
        block(P, 2, y0 + 18, W - 3, H - 1, 3, wd)                      # stand
        P.v(W // 2, y0 + 22, H - 3, wd[1])
    elif kind == "fridge":
        block(P, 0, 0, W - 1, H - 1, 3, _ramp(spec, "color", LINEN, col))
        fr = _ramp(spec, "color", LINEN, col)
        P.h(1, W - 2, 12, fr[1])                                       # freezer door split
        P.v(W - 4, 6, 10, mt[1])                                       # handles
        P.v(W - 4, 15, 21, mt[1])
        P.v(2, 4, H - 3, fr[3])
    elif kind == "stove":
        y0 = 9
        block(P, 0, y0, W - 1, H - 1, 7, _ramp(spec, "color", LINEN, col))
        for cx, cy in ((4, y0 + 2), (11, y0 + 2), (4, y0 + 5), (11, y0 + 5)):
            P.rect(cx - 1, cy - 1, cx + 1, cy, mt[0])
        P.rect(3, y0 + 10, W - 4, H - 4, mt[0])                        # oven window
        P.rect(4, y0 + 11, W - 5, H - 5, acc[0] if spec.get("on") else gl[0])
        P.h(3, W - 4, y0 + 9, mt[2])
    elif kind in ("counter", "sink"):
        y0 = 9
        top = _ramp(spec, "top", METAL if kind == "sink" else LINEN, col)
        block(P, 0, y0 + 6, W - 1, H - 1, 1, wd)                       # cabinet
        P.rect(0, y0, W - 1, y0 + 6, top[3])                           # counter top
        P.h(0, W - 1, y0 + 6, top[1])
        P.h(0, W - 1, y0 + 7, top[0])
        P.v(W // 2, y0 + 9, H - 3, wd[1])
        P.p(W // 2 - 2, y0 + 12, acc[2])
        P.p(W // 2 + 2, y0 + 12, acc[2])
        if kind == "sink":
            P.rect(3, y0 + 1, W - 4, y0 + 5, mt[1])
            P.rect(4, y0 + 2, W - 5, y0 + 4, gl[1])
            P.v(W // 2, y0 - 3, y0, mt[2])
            P.h(W // 2 - 2, W // 2, y0 - 3, mt[2])
    elif kind == "bathtub":
        y0 = 6
        tub = _ramp(spec, "color", LINEN, col)
        block(P, 0, y0, W - 1, H - 2, 18, tub)
        P.rect(3, y0 + 3, W - 4, y0 + 15, gl[1])                       # water
        P.h(3, W - 4, y0 + 3, tub[1])
        for i in range(3):
            P.p(6 + i * 6, y0 + 7 + (i % 2) * 3, gl[2])
            P.p(7 + i * 6, y0 + 7 + (i % 2) * 3, gl[2])
        P.v(W - 6, y0 - 4, y0 + 1, mt[2])
        legs(P, (1, W - 3), H - 2, H - 1, mt[1], ol)
    elif kind == "toilet":
        tw_ = _ramp(spec, "color", LINEN, col)
        P.rect(3, 6, W - 4, 13, tw_[3])                                # tank
        P.h(3, W - 4, 13, tw_[1])
        P.rect(2, 14, W - 3, 24, tw_[3])                               # bowl
        P.ellipse(4, 15, W - 5, 22, tw_[1])
        P.ellipse(5, 16, W - 6, 21, gl[1])
        P.rect(4, 25, W - 5, H - 2, tw_[2])
        P.v(W - 5, 25, H - 2, tw_[1])
    elif kind == "crate":
        block(P, 1, 1, W - 2, H - 1, 4, wd)
        for i in range(W - 7):
            P.p(3 + i, 7 + i * (H - 10) // max(1, W - 8), wd[1])
    elif kind == "window":
        fr = _ramp(spec, "frame", LINEN, col)
        P.rect(1, 1, W - 2, H - 3, fr[2])
        P.rect(3, 3, W - 4, H - 5, gl[0])
        P.rect(3, 3, W - 4, 6, gl[1])                                  # sky gradient
        P.v(W // 2 - 1, 3, H - 5, fr[2])
        P.v(W // 2, 3, H - 5, fr[1])
        for i in range(3):
            P.p(5 + i, 9 - i, gl[2])
            P.p(W // 2 + 4 + i, 9 - i, gl[2])
        P.rect(0, H - 3, W - 1, H - 1, fr[3])                          # sill
        P.h(0, W - 1, H - 1, fr[1])
        if spec.get("curtains", True):
            cc = cl
            for a, b in ((0, 3), (W - 4, W - 1)):
                P.rect(a, 0, b, H - 2, cc[2])
                P.v(a + 1, 1, H - 3, cc[3])
                P.v(b - 1, 1, H - 3, cc[1])
    elif kind == "door":
        P.rect(0, 1, W - 1, H - 1, wd[1])                              # frame
        P.rect(2, 3, W - 3, H - 1, wd[2])
        P.h(2, W - 3, 3, wd[3])
        for y0, y1 in ((6, 14), (17, H - 4)):
            P.rect(4, y0, W - 5, y1, wd[1])
            P.rect(5, y0 + 1, W - 6, y1 - 1, wd[2])
            P.h(5, W - 6, y0 + 1, wd[3])
        P.p(W - 5, 16, acc[2])
        P.p(W - 5, 17, acc[1])
    elif kind == "painting":
        fr = _ramp(spec, "frame", ["o0", "o1", "o2", "o2"], col)
        P.rect(1, 2, W - 2, H - 3, fr[1])
        P.rect(3, 4, W - 4, H - 5, gl[1])                              # sky
        P.rect(3, 9, W - 4, H - 5, lf[2])                              # hill
        P.p(5, 8, lf[2])
        P.p(6, 8, lf[2])
        P.p(10, 6, acc[2])                                             # sun
        P.h(2, W - 3, 2, fr[2])
    elif kind == "clock":
        P.ellipse(1, 1, W - 2, W - 2, wd[1])
        P.ellipse(3, 3, W - 4, W - 4, ln[3])
        P.v(W // 2 - 1, 5, W // 2 - 1, ln[0])
        P.h(W // 2 - 1, W // 2 + 2, W // 2 - 1, ln[0])
    elif kind == "shelf":
        y0 = 9
        P.rect(0, y0, W - 1, y0 + 3, wd[2])
        P.h(0, W - 1, y0, wd[3])
        P.p(3, y0 + 4, wd[1])
        P.p(W - 4, y0 + 4, wd[1])
        books = [col(c) for c in spec.get("books", BOOKS)]
        x = 3
        while x < W - 8:
            c = books[rnd.randrange(len(books))]
            bh = rnd.randint(5, 7)
            P.rect(x, y0 - bh, x + 1, y0 - 1, c)
            x += 2 + (rnd.random() < 0.3)
        P.rect(W - 7, y0 - 4, W - 3, y0 - 1, pot[2])                   # small pot
        P.ellipse(W - 8, y0 - 9, W - 2, y0 - 3, lf[2])
    outline(img, ol)
    for op in post:  # internal lines drawn after the outline pass (inside the silhouette)
        if op[0] == "h":
            P.h(op[1], op[2], op[3], op[4])
        else:
            P.v(op[1], op[2], op[3], op[4])
    return img


def _lift(c):
    r, g, b, a = c
    return (min(255, r + 40), min(255, g + 40), min(255, b + 40), a)


# ============================================================================= Unity Rule Tile definitions
# Neighbour offsets use Unity's tilemap axes (y up). 1 = This, 2 = NotThis (RuleTile.TilingRule.Neighbor).

BLOB_DIRS = (("N", 1, (0, 1)), ("NE", 2, (1, 1)), ("E", 4, (1, 0)), ("SE", 8, (1, -1)),
             ("S", 16, (0, -1)), ("SW", 32, (-1, -1)), ("W", 64, (-1, 0)), ("NW", 128, (-1, 1)))
CORNER_EDGES = {2: (1, 4), 8: (16, 4), 32: (16, 64), 128: (1, 64)}


def blob_rule_neighbors(mask):
    """Flat [dx, dy, type, ...] for one reduced 47-blob mask: every edge is This / NotThis, a corner only
    counts when both of its edges are set (exactly one rule matches any 8-neighbourhood)."""
    out = []
    for _, bit, (dx, dy) in BLOB_DIRS:
        if bit in CORNER_EDGES:
            a, b = CORNER_EDGES[bit]
            if not (mask & a and mask & b):
                continue
        out += [dx, dy, 1 if mask & bit else 2]
    return out


def blob_rule_tile(name, sprite_names, masks, default=None):
    """Rule Tile definition for a 47-tile blob set. sprite_names[i] is the sprite for masks[i]."""
    full = max(masks)
    rules = [{"sprites": [sprite_names[i]], "output": "single", "neighbors": blob_rule_neighbors(m)}
             for i, m in enumerate(masks) if m != full]
    rules.append({"sprites": [sprite_names[masks.index(full)]], "output": "single",
                  "neighbors": blob_rule_neighbors(full)})
    return {"name": name, "kind": "blob", "default": default or sprite_names[masks.index(full)], "rules": rules}


def rule_matches(neighbors, is_this):
    """True when a flat neighbour list matches; is_this(dx, dy) -> bool (used by the tests)."""
    for i in range(0, len(neighbors), 3):
        dx, dy, t = neighbors[i:i + 3]
        if is_this(dx, dy) != (t == 1):
            return False
    return True


def wall_rule_tile(name, row_sprites, fill_sprite):
    """Rule Tile for a wall painted as a vertical strip: the top row where nothing of this wall is above,
    the baseboard row where nothing is below, the in-between rows counted from the top, the plain face
    (`fill_sprite`) for anything taller than the drawn wall."""
    R = len(row_sprites)
    rules = [{"sprites": [row_sprites[0]], "output": "single", "neighbors": [0, 1, 2]},
             {"sprites": [row_sprites[-1]], "output": "single", "neighbors": [0, -1, 2]}]
    for i in range(1, R - 1):
        nb = []
        for k in range(1, i + 1):
            nb += [0, k, 1]
        rules.append({"sprites": [row_sprites[i]], "output": "single", "neighbors": nb + [0, i + 1, 2]})
    return {"name": name, "kind": "wall", "default": fill_sprite, "rules": rules}


def floor_rule_tile(name, sprites):
    return {"name": name, "kind": "floor", "default": sprites[0],
            "rules": [{"sprites": list(sprites), "output": "random" if len(sprites) > 1 else "single",
                       "neighbors": []}]}


# ============================================================================= packing + demo room

def shelf_pack(items, cols):
    """items: [(key, w_tiles, h_tiles)] in order -> {key: (tx, ty)}, rows used. Greedy shelf packing in
    whole tiles; a new shelf starts when the next item does not fit or its group changes."""
    pos, x, y, shelf_h, last_group = {}, 0, 0, 0, None
    for key, w, h, group in items:
        if x + w > cols or (group != last_group and x > 0):
            x, y, shelf_h = 0, y + shelf_h, 0
        pos[key] = (x, y)
        x += w
        shelf_h = max(shelf_h, h)
        last_group = group
    return pos, y + shelf_h


DEMO_ROOM = [
    "BBBBBBBBBBBBBBBBBBBB",
    "BwwwwwwwwwBvvvvvvvvB",
    "BwwwwwwwwwBvvvvvvvvB",
    "BfffffffffBggggggggB",
    "BfffffffffBggggggggB",
    "BffffffffffggggggggB",
    "BfffffffffBggggggggB",
    "BfffffffffBggggggggB",
    "BfffffffffBggggggggB",
    "BBBBBBBBBBBBBBBBBBBB",
]
# (kind, x, y of the bottom-left tile) - drawn only when the spec has a prop of that kind
DEMO_PROPS = [
    ("window", 2, 1), ("painting", 6, 1), ("bookshelf", 9, 3), ("double_bed", 1, 4), ("bed", 1, 4),
    ("nightstand", 3, 3), ("wardrobe", 7, 3), ("dresser", 7, 3), ("rug", 4, 7), ("plant", 1, 8), ("crate", 9, 8),
    ("clock", 14, 1), ("shelf", 12, 1), ("window", 16, 1), ("door", 13, 2), ("tv", 11, 3), ("sofa", 11, 8),
    ("table", 15, 6), ("chair", 17, 6), ("floor_lamp", 18, 4), ("armchair", 14, 4), ("fridge", 18, 3),
    ("counter", 17, 3), ("stove", 16, 3), ("sink", 15, 3), ("desk", 15, 8), ("table_lamp", 18, 8),
]


# ============================================================================= spec checks + render

def validate_interior(spec, col):
    """Raise ValueError with a readable message for a bad `interior` block."""
    it = spec["interior"]
    if not isinstance(it, dict):
        raise ValueError("'interior' must be an object")
    for k in it:
        if k not in ("export_scales", "outline", "border", "walls", "floors", "props", "demo", "columns"):
            raise ValueError(f"interior: unknown key '{k}'")
    sc = it.get("export_scales", [1, 2, 3])
    if not sc or any(not isinstance(s, int) or s < 1 or s > 8 for s in sc):
        raise ValueError("interior.export_scales: whole numbers 1..8, e.g. [1, 2, 3] for 16/32/48 px tiles")
    if not (it.get("walls") or it.get("floors") or it.get("props")):
        raise ValueError("interior: give at least one of 'walls', 'floors' or 'props'")
    for g, w in (it.get("walls") or {}).items():
        if w.get("pattern", "plain") not in WALLS:
            raise ValueError(f"interior.walls.{g}.pattern: one of {', '.join(WALLS)}")
        if not 1 <= int(w.get("rows", 2)) <= 4:
            raise ValueError(f"interior.walls.{g}.rows: 1..4 tiles")
        if not w.get("ramp"):
            raise ValueError(f"interior.walls.{g}: needs a 'ramp' (3-4 colours dark -> light)")
    for g, f in (it.get("floors") or {}).items():
        if f.get("pattern", "planks") not in FLOORS:
            raise ValueError(f"interior.floors.{g}.pattern: one of {', '.join(FLOORS)}")
        if not f.get("ramp"):
            raise ValueError(f"interior.floors.{g}: needs a 'ramp' (3-4 colours dark -> light)")
    for pid, p in (it.get("props") or {}).items():
        kind = p.get("kind", pid)
        if kind not in PROPS:
            raise ValueError(f"interior.props.{pid}: unknown kind '{kind}' ({', '.join(sorted(PROPS))})")
    # resolve every colour once so a typo fails here, not half-way through a render
    def walk(v, where):
        if isinstance(v, str):
            col(v)
        elif isinstance(v, list):
            for x in v:
                walk(x, where)
        elif isinstance(v, dict):
            for k, x in v.items():
                if k not in ("pattern", "kind", "rows", "variants", "seed", "tiles", "items", "curtains", "on",
                             "cloth", "inset", "demo") or k == "cloth" and isinstance(x, list):
                    walk(x, f"{where}.{k}")
    for key in ("border", "walls", "floors", "props"):
        if it.get(key):
            walk(it[key], key)
    walk(it.get("outline", "m0"), "outline")
    return it


def build_pieces(spec, col):
    """Design-size (16 px) pieces: [(sprite_suffix, image, group, kind, variant, row)], wall rule data, border
    source, prop pivots."""
    it = spec["interior"]
    ol = col(it.get("outline", "m0"))
    pieces = []
    floors_by_group, walls_by_group = {}, {}
    for g, f in (it.get("floors") or {}).items():
        ramp = [col(c) for c in f["ramp"]]
        acc = [col(c) for c in f["accent"]] if f.get("accent") else None
        names = []
        for v in range(int(f.get("variants", 1))):
            im = floor(f.get("pattern", "planks"), ramp, int(f.get("seed", 1)), v, acc)
            pieces.append((f"floor_{g}_{v}", im, "floors", g, v, None, None))
            names.append(f"floor_{g}_{v}")
        floors_by_group[g] = names
    for g, w in (it.get("walls") or {}).items():
        R = int(w.get("rows", 2))
        kw = dict(trim=[col(c) for c in w["trim"]] if w.get("trim") else None,
                  base=[col(c) for c in w["baseboard"]] if w.get("baseboard") else None,
                  accent=[col(c) for c in w["accent"]] if w.get("accent") else None, ol=ol)
        ramp = [col(c) for c in w["ramp"]]
        rows_names = []
        for v in range(int(w.get("variants", 1))):
            im = wall(w.get("pattern", "plain"), ramp, R, int(w.get("seed", 1)), v, **kw)
            names = []
            for r in range(R):
                pieces.append((f"wall_{g}_{v}_r{r}", im.crop((0, r * T, T, (r + 1) * T)), "walls", g, v, r,
                               (f"wallcol_{g}_{v}", R, r)))
                names.append(f"wall_{g}_{v}_r{r}")
            rows_names.append(names)
        tall = wall(w.get("pattern", "plain"), ramp, R + 2, int(w.get("seed", 1)), 0, **kw)
        pieces.append((f"wall_{g}_fill", tall.crop((0, T, T, 2 * T)), "walls", g, 0, "fill", None))
        walls_by_group[g] = (rows_names, f"wall_{g}_fill")
    props = {}
    for pid, p in (it.get("props") or {}).items():
        kind = p.get("kind", pid)
        im = prop(kind, p, col, ol)
        pieces.append((f"prop_{pid}", im, "props", kind, 0, None, None))
        props[pid] = kind
    b = it.get("border") or {}
    src = border_source(col(b.get("fill", "m1")), col(b.get("line", it.get("outline", "m0"))),
                        col(b["shade"]) if b.get("shade") else None, int(b.get("inset", 0)))
    return pieces, floors_by_group, walls_by_group, props, src


def demo_room(pieces, floors_by_group, walls_by_group, props, src, helpers):
    """Autotiled demo room at the design size: border ring, walls, two floors and the props."""
    compose, masks, reduce = helpers["compose_blob_tile"], helpers["BLOB_MASKS"], helpers["reduce_mask"]
    byname = {p[0]: p[1] for p in pieces}
    gh, gw = len(DEMO_ROOM), len(DEMO_ROOM[0])
    img = Image.new("RGBA", (gw * T, gh * T), (0, 0, 0, 0))
    fl = list(floors_by_group)
    wl = list(walls_by_group)
    cell = lambda x, y: DEMO_ROOM[y][x] if 0 <= x < gw and 0 <= y < gh else "B"
    blob_cache = {}
    for y in range(gh):
        for x in range(gw):
            c = cell(x, y)
            if c == "B":
                m = 0
                for _, bit, (dx, dy) in BLOB_DIRS:
                    if cell(x + dx, y - dy) == "B":
                        m |= bit
                m = reduce(m)
                if m not in blob_cache:
                    blob_cache[m] = compose(src, T, m)
                img.alpha_composite(blob_cache[m], (x * T, y * T))
            elif c in "fg" and fl:
                names = floors_by_group[fl[min(len(fl) - 1, "fg".index(c))]]
                img.alpha_composite(byname[names[((x * 7 + y * 13) ^ (x * y)) % 5 % len(names)]], (x * T, y * T))
            elif c in "wv":
                if wl:
                    rows_names, fill = walls_by_group[wl[min(len(wl) - 1, "wv".index(c))]]
                    above = 0
                    while cell(x, y - above - 1) == c:
                        above += 1
                    below = 0
                    while cell(x, y + below + 1) == c:
                        below += 1
                    R = len(rows_names[0])
                    names = rows_names[x % len(rows_names) if len(rows_names) > 1 and x % 3 == 0 else 0]
                    nm = names[0] if above == 0 else names[-1] if below == 0 else (names[above] if above < R - 1 else fill)
                    img.alpha_composite(byname[nm], (x * T, y * T))
                elif fl:
                    img.alpha_composite(byname[floors_by_group[fl[0]][0]], (x * T, y * T))
    used = set()
    kinds = {}
    for pid, kind in props.items():
        kinds.setdefault(kind, pid)
    taken = set()
    for kind, tx, ty in DEMO_PROPS:
        pid = kinds.get(kind)
        if pid is None or (kind in used and kind not in ("window",)):
            continue
        im = byname[f"prop_{pid}"]
        tw, th = im.width // T, im.height // T
        cells = {(tx + i, ty - j) for i in range(tw) for j in range(th)}
        if cells & taken or tx + tw > gw:
            continue
        if kind == "bed" and "double_bed" in used:
            continue
        taken |= cells
        used.add(kind)
        img.alpha_composite(im, (tx * T, (ty + 1) * T - im.height))
    return img


def render_interior(spec, col, out_dir, zoom, helpers):
    """Render an interior spec. helpers: compose_blob_tile, BLOB_MASKS, reduce_mask, VERSION, checkerboard."""
    it = spec["interior"]
    name = spec["name"]
    scales = list(it.get("export_scales", [1, 2, 3]))
    pieces, floors_by_group, walls_by_group, props, src = build_pieces(spec, col)
    masks = helpers["BLOB_MASKS"]
    blob = [helpers["compose_blob_tile"](src, T, m) for m in masks]
    cols = int(it.get("columns", 16))
    order, seen = [], set()
    for p in pieces:  # a wall column packs as one block so its rows stay stacked in the atlas
        key, h = (p[6][0], p[6][1]) if p[6] else (p[0], p[1].height // T)
        if key not in seen:
            seen.add(key)
            order.append((key, p[1].width // T, h, p[2]))
    bpos, rows_used = shelf_pack(order, cols)
    pos = {}
    for p in pieces:
        if p[6]:
            bx, by = bpos[p[6][0]]
            pos[p[0]] = (bx, by + p[6][2])
        else:
            pos[p[0]] = bpos[p[0]]
    atlas = Image.new("RGBA", (cols * T, rows_used * T), (0, 0, 0, 0))
    for p in pieces:
        tx, ty = pos[p[0]]
        atlas.alpha_composite(p[1], (tx * T, ty * T))
    demo = demo_room(pieces, floors_by_group, walls_by_group, props, src, helpers) if it.get("demo", True) else None

    out = {"out_dir": out_dir, "atlas": [], "tilesets": [], "demos": [], "sizes": []}
    for k in scales:
        TS = T * k
        pre = f"{name}_{TS}"
        sprites = []
        rule_tiles = []
        for sfx, im, group, sub, var, row, _ in pieces:
            tx, ty = pos[sfx]
            pivot = [0.5, 0.0] if group == "props" else [0.5, 0.5]
            ent = {"name": f"{pre}_{sfx}", "x": tx * TS, "y": ty * TS, "w": im.width * k, "h": im.height * k,
                   "pivot": pivot, "group": group[:-1], "set": sub, "variant": var}
            if row is not None:
                ent["row"] = row
            if group == "props":
                ent["kind"] = sub
                ent["place"] = PROPS[sub][2]
                fp = sfgame.footprint(im) if PROPS[sub][2] == "floor" and sub != "rug" else None
                if fp:  # collision base (top-left, sprite pixels): the Unity importer makes it the physics shape
                    ent["footprint"] = [v * k for v in fp]
            sprites.append(ent)
        for g, names in floors_by_group.items():
            rule_tiles.append(floor_rule_tile(f"{pre}_floor_{g}", [f"{pre}_{n}" for n in names]))
        for g, (rows_names, fill) in walls_by_group.items():
            # variants of a row share a rule: the first variant is used, the rest are alternates
            rt = wall_rule_tile(f"{pre}_wall_{g}", [f"{pre}_{n}" for n in rows_names[0]], f"{pre}_{fill}")
            if len(rows_names) > 1:
                for i, r in enumerate(rt["rules"]):
                    idx = 0 if i == 0 else (len(rows_names[0]) - 1 if i == 1 else i - 1)
                    r["sprites"] = [f"{pre}_{rn[idx]}" for rn in rows_names]
                    r["output"] = "random"
            rule_tiles.append(rt)
        a_img = atlas.resize((atlas.width * k, atlas.height * k), Image.NEAREST)
        a_png = os.path.join(out_dir, f"{pre}_atlas.png")
        a_img.save(a_png)
        if helpers.get("normal_map") is not None:  # lit 2D: floors and walls stay seamless, furniture is bevelled
            sfgame.normal_atlas(atlas.size, [(p[1], (pos[p[0]][0] * T, pos[p[0]][1] * T), p[2] != "props")
                                             for p in pieces], helpers["normal_map"], k).save(
                os.path.join(out_dir, f"{pre}_atlas_normal.png"))
        with open(os.path.join(out_dir, f"{pre}_atlas.json"), "w", encoding="utf-8") as f:
            json.dump({"sprites": sprites,
                       "meta": {"app": "SpriteForge", "version": helpers["VERSION"], "kind": "interior_atlas",
                                "image": f"{pre}_atlas.png", "size": {"w": a_img.width, "h": a_img.height},
                                "tile": {"w": TS, "h": TS}, "design_tile": T, "scale": k,
                                "unity": {"ppu": TS}, "rule_tiles": rule_tiles}}, f, indent=2)
        # border / ceiling blob tileset in the existing tileset format, plus its Rule Tile
        bcols = 8
        brows = math.ceil(len(blob) / bcols)
        sheet = Image.new("RGBA", (bcols * TS, brows * TS), (0, 0, 0, 0))
        tiles = []
        for j, (m, t) in enumerate(zip(masks, blob)):
            x, y = (j % bcols) * TS, (j // bcols) * TS
            sheet.paste(t.resize((TS, TS), Image.NEAREST), (x, y))
            tiles.append({"index": j, "mask": m, "variant": 0, "x": x, "y": y, "w": TS, "h": TS})
        bpre = f"{pre}_border"
        b_png = os.path.join(out_dir, f"{bpre}_tileset.png")
        sheet.save(b_png)
        lookup = {str(m): masks.index(helpers["reduce_mask"](m)) for m in range(256)}
        bnames = [f"{bpre}_tile_{j:02d}_m{m}" for j, m in enumerate(masks)]
        with open(os.path.join(out_dir, f"{bpre}_tileset.json"), "w", encoding="utf-8") as f:
            json.dump({"tiles": tiles,
                       "meta": {"app": "SpriteForge", "version": helpers["VERSION"], "image": f"{bpre}_tileset.png",
                                "size": {"w": sheet.width, "h": sheet.height}, "tile": {"w": TS, "h": TS},
                                "columns": bcols, "count": len(tiles),
                                "bitmask": "8-neighbour blob: N=1 NE=2 E=4 SE=8 S=16 SW=32 W=64 NW=128; "
                                           "corner bits only count when both adjacent edges are set",
                                "lookup": lookup, "variants": 1, "unity": {"ppu": TS},
                                "rule_tiles": [blob_rule_tile(f"{bpre}", bnames, list(masks))]}}, f, indent=2)
        out["atlas"].append(a_png)
        out["tilesets"].append(b_png)
        out["sizes"].append(TS)
        if demo is not None:
            d_png = os.path.join(out_dir, f"{pre}_demo.png")
            demo.resize((demo.width * k, demo.height * k), Image.NEAREST).save(d_png)
            out["demos"].append(d_png)
    # preview: demo room + atlas at the design size, zoomed
    z = max(1, zoom)
    parts = []
    if demo is not None:
        parts.append(("demo room (autotiled border, walls, floors, props)", demo.resize((demo.width * z, demo.height * z), Image.NEAREST)))
    parts.append((f"atlas: {len(pieces)} sprites, exported at {', '.join(str(T * k) for k in scales)} px",
                  atlas.resize((atlas.width * z, atlas.height * z), Image.NEAREST)))
    gap, label = 6, 14
    pw = gap * 2 + max(p[1].width for p in parts)
    ph = gap + sum(label + p[1].height + gap for p in parts)
    prev = Image.new("RGBA", (pw, ph), (40, 40, 48, 255))
    d = ImageDraw.Draw(prev)
    y = gap
    for text, im in parts:
        d.text((gap, y), text, fill=(235, 235, 235, 255))
        y += label
        cell = helpers["checkerboard"](im.width, im.height, max(4, z * 2))
        cell.alpha_composite(im)
        prev.paste(cell, (gap, y))
        y += im.height + gap
    prev_png = os.path.join(out_dir, f"{name}_preview.png")
    prev.save(prev_png)
    out["preview"] = prev_png
    out["sheet"] = out["atlas"][0]
    out["pieces"] = len(pieces)
    return out
