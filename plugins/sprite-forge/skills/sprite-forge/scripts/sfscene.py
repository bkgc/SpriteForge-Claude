"""SpriteForge scenery: level-building packs from one `"scenery"` spec.

  terrain    47-tile blob autotiles from a shared layout, in a side view (platformer blocks with a grass,
             snow, sand, lava or metal cap) or a top-down view (dirt, water or raised ground on grass), with
             square or rounded ("curves") corners, in any number of themes / seasons
  platforms  one-way platforms (left / middle / right / single), a bridge and a narrow pillar per side theme
  background darker, tinted copies of every terrain set for a background layer, plus a seamless far tile
  sky        a dithered vertical gradient strip
  skyline    procedural city silhouettes in depth-tinted parallax layers that wrap horizontally, + a composite
  facades    modular building fronts (wall, window, door, shopfront, cornice, base) in several materials
  props      nature, dungeon and street props (trees, bushes, barrels, crates, signs, fence, chain, vine,
             beehive, lamps, traffic lights, bins ...)
  items      item icons: base shapes x material or colour tiers (swords, armour, potions, books, chests, food,
             tools, gems), named for slicing
  pickups    looping pickup animations (coin spin, gem shine)
  night      every output again as a night version: darker, cooler, with lights kept bright

Everything is drawn on a design tile (16 px by default) and exported at each size in `export_scales`.
All drawing is deterministic.
"""
from __future__ import annotations

import json
import math
import os
import random

from PIL import Image, ImageDraw

import sfgame  # normal maps

import sfgen
import sfinterior as si

BAYER4 = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]


def _hash(*v):
    h = 2166136261
    for x in v:
        h = ((h ^ (int(x) & 0xFFFFFFFF)) * 16777619) & 0xFFFFFFFF
    return h


def _mix(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3)) + (a[3],)


# ============================================================================= themes

SIDE_THEMES = {
    # cap: surface ramp dark -> light (None = no cap), body: block ramp, pattern: body texture,
    # deco: tiny details sprinkled on the cap
    "spring": {"cap": ["g1", "g2", "g3", "g4"], "body": ["w0", "w1", "w2", "w3"], "pattern": "dirt",
               "deco": ["o2", "wh", "c3"]},
    "summer": {"cap": ["l1", "l2", "l3", "l4"], "body": ["d0", "d1", "d2", "d3"], "pattern": "dirt"},
    "autumn": {"cap": ["r1", "r2", "o1", "o2"], "body": ["w0", "w1", "w2", "w3"], "pattern": "dirt",
               "deco": ["c2", "o2"]},
    "winter": {"cap": ["m2", "m3", "m4", "wh"], "body": ["s0", "s1", "s2", "s3"], "pattern": "stone"},
    "lava": {"cap": ["r2", "o1", "o2", "wh"], "body": ["p0", "s0", "s1", "s2"], "pattern": "cracks",
             "glow": ["r2", "o1", "o2"]},
    "ice": {"cap": ["b2", "a2", "a3", "wh"], "body": ["b0", "b1", "a1", "a2"], "pattern": "ice"},
    "desert": {"cap": ["d2", "d3", "n2", "n3"], "body": ["d1", "d2", "d3", "n2"], "pattern": "bricks"},
    "dungeon": {"cap": None, "body": ["s0", "s1", "s2", "s3"], "pattern": "bricks"},
    "industrial": {"cap": ["m1", "m2", "m3", "m4"], "body": ["m0", "m1", "m2", "s2"], "pattern": "panels"},
}
TOP_THEMES = {
    # top-down overworld patches laid over a grass ground tile
    "dirt": {"body": ["d0", "d1", "d2", "d3"], "edge": "path", "pattern": "dirt"},
    "sand": {"body": ["d2", "d3", "n2", "n3"], "edge": "path", "pattern": "sand"},
    "water": {"body": ["a0", "a1", "a2", "a3"], "edge": "water", "pattern": "water"},
    "plateau": {"body": ["s0", "s1", "s2", "s3"], "top": ["g2", "g3", "g4", "l5"], "edge": "cliff",
                "pattern": "grass"},
    "stone": {"body": ["s1", "s2", "s3", "s4"], "edge": "path", "pattern": "flagstone"},
}
GROUND = ["g1", "g2", "g3", "g4"]


# ============================================================================= autotile source from a shape mask

def source_mask(T, round_r=0):
    """Mask of the A2 source (2T x 3T): which pixels belong to the patch. Outer corners of the island are
    cut to a quarter circle of radius round_r (curves); the inner-corner tile gets matching bites."""
    W, H = 2 * T, 3 * T
    m = [[True] * W for _ in range(H)]
    r = max(1, round_r)
    # inner corners tile (T..2T-1, 0..T-1): a bite at each corner, where the diagonal neighbour is empty
    for cx, cy, sx, sy in ((T, 0, 1, 1), (2 * T - 1, 0, -1, 1), (T, T - 1, 1, -1), (2 * T - 1, T - 1, -1, -1)):
        for j in range(r):
            for i in range(r):
                if round_r <= 1 or (i + 0.5) ** 2 + (j + 0.5) ** 2 <= r * r:
                    m[cy + sy * j][cx + sx * i] = False
    # island (0..2T-1, T..3T-1): rounded outer corners
    if round_r > 1:
        for cx, cy, sx, sy in ((0, T, 1, 1), (2 * T - 1, T, -1, 1), (0, 3 * T - 1, 1, -1), (2 * T - 1, 3 * T - 1, -1, -1)):
            for j in range(r):
                for i in range(r):
                    if (r - i - 0.5) ** 2 + (r - j - 0.5) ** 2 > r * r:
                        m[cy + sy * j][cx + sx * i] = False
    return m


def _region(T, x, y):
    if y >= T:
        return "island"
    return "thumb" if x < T else "inner"


def edge_distances(m, T, lim=8):
    """Per pixel: distance (1 = touching) to the nearest empty pixel up, down, left, right, and the min
    including diagonals. Outside the island counts as empty; outside the thumbnail / inner tile counts as
    filled (their edges are never patch borders)."""
    W, H = len(m[0]), len(m)

    def filled(x, y, reg):
        if reg == "island":
            if not (0 <= x < W and T <= y < H):
                return False
        elif reg == "inner":
            if not (T <= x < 2 * T and 0 <= y < T):
                return True
        else:
            if not (0 <= x < T and 0 <= y < T):
                return True
        return m[y][x]

    out = {}
    for y in range(H):
        for x in range(W):
            if not m[y][x]:
                continue
            reg = _region(T, x, y)
            d = {}
            for name, dx, dy in (("u", 0, -1), ("d", 0, 1), ("l", -1, 0), ("r", 1, 0)):
                k = 1
                while k <= lim and filled(x + dx * k, y + dy * k, reg):
                    k += 1
                d[name] = k
            ring = lim + 1
            for k in range(1, lim + 1):
                hit = False
                for j in range(-k, k + 1):
                    for i in (-k, k):
                        if not filled(x + i, y + j, reg) or not filled(x + j, y + i, reg):
                            hit = True
                            break
                    if hit:
                        break
                if hit:
                    ring = k
                    break
            d["any"] = ring
            out[(x, y)] = d
    return out


def build_source(T, round_r, fill, edge):
    """A2 source image: `fill(x, y)` colours the patch interior (x, y relative to a T-periodic grid);
    `edge(x, y, d, base)` may replace it near the border (d = distances)."""
    m = source_mask(T, round_r)
    dist = edge_distances(m, T)
    src = Image.new("RGBA", (2 * T, 3 * T), (0, 0, 0, 0))
    px = src.load()
    for (x, y), d in dist.items():
        lx, ly = x % T, (y - T) % T if y >= T else y % T
        base = fill(lx, ly)
        c = edge(lx, ly, d, base)
        if c is not None:
            px[x, y] = c
    return src


# ============================================================================= body patterns (T-periodic)

def body_fill(pattern, r, T, seed=1, glow=None):
    """Return fill(x, y) for a block body; r = ramp dark -> light (4 colours)."""
    def f(x, y):
        x, y = x % T, y % T
        if pattern == "dirt":
            c = r[2]
            h = _hash(seed, (x // 3) % (T // 3 or 1), (y // 3) % (T // 3 or 1)) % 9
            if h == 0 and x % 3 != 2 and y % 3 != 2:
                c = r[3] if (x % 3 == 0 and y % 3 == 0) else r[1]          # embedded pebble
            elif _hash(seed + 7, x, y) % 23 == 0:
                c = r[1]
            return c
        if pattern == "stone":
            row = y // (T // 2)
            lx = (x + (T // 4 if row % 2 else 0)) % (T // 2)
            ly = y % (T // 2)
            c = r[2] if _hash(seed, ((x + (T // 4 if row % 2 else 0)) // (T // 2)) % 2, row) % 3 else r[1]
            if lx == T // 2 - 1 or ly == T // 2 - 1:
                return r[0]
            if lx == 0 or ly == 0:
                return r[3]
            return c
        if pattern == "bricks":
            bh = max(3, T // 4)
            row = y // bh
            bw = T // 2
            lx = (x + (bw // 2 if row % 2 else 0)) % bw
            if y % bh == bh - 1 or lx == bw - 1:
                return r[0]
            if y % bh == 0 and lx < bw - 2:
                return r[3]
            return r[2] if _hash(seed, ((x + (bw // 2 if row % 2 else 0)) // bw) % (T // bw), row) % 4 else r[1]
        if pattern == "panels":
            ps = T // 2
            lx, ly = x % ps, y % ps
            if lx == ps - 1 or ly == ps - 1:
                return r[0]
            if lx == 0 or ly == 0:
                return r[3]
            if (lx, ly) in ((2, 2), (ps - 3, 2), (2, ps - 3), (ps - 3, ps - 3)):
                return r[3]                                              # rivets
            return r[2] if (x // ps + y // ps) % 2 else r[1]
        if pattern == "cracks":
            c = r[1] if _hash(seed, x // 4, y // 4) % 3 else r[2]
            g = glow or [r[3], r[3], r[3]]
            # thin glowing veins along a T-periodic zigzag
            v1 = (x + (y // 3) * 2) % T
            v2 = (y + (x // 4) * 3) % T
            if v1 == 0 and _hash(seed, y) % 3:
                return g[1]
            if v2 == T // 2 and _hash(seed + 1, x) % 2:
                return g[0]
            return c
        if pattern == "ice":
            c = r[2]
            if (x + y) % T in (2, 3) and (x // 4) % 2 == 0:
                return r[3]                                              # diagonal glints
            if (x - y) % T == 5 and y % 4 != 0:
                return r[1]
            return c
        if pattern == "sand":
            return r[3] if _hash(seed, x, y) % 17 == 0 else (r[1] if _hash(seed + 3, x, y) % 19 == 0 else r[2])
        if pattern == "water":
            c = r[1]
            if (x + 2 * (y // 4)) % 8 in (0, 1) and y % 4 == 1:
                return r[2]                                              # ripple dashes
            if _hash(seed, x, y) % 61 == 0:
                return r[3]
            return c
        if pattern == "grass":
            g = glow or r
            return g[3] if _hash(seed, x, y) % 13 == 0 else (g[1] if _hash(seed + 2, x, y) % 11 == 0 else g[2])
        if pattern == "flagstone":
            s = T // 2
            lx, ly = (x + (2 if (y // s) % 2 else 0)) % s, y % s
            if lx == s - 1 or ly == s - 1:
                return r[0]
            if lx == 0 or ly == 0:
                return r[3]
            return r[2]
        raise ValueError(f"unknown pattern '{pattern}'")
    return f


def side_edge(T, cap, ol, body, deco=None, seed=1):
    """Side-view block: an outlined silhouette, a lit cap on top with drips hanging down, a lit left side
    and a darker bottom inside the outline."""
    capH = max(3, T // 4)

    def drip(x):
        return (_hash(seed, x % T) % 3) + (1 if x % 4 == 1 else 0)

    def e(x, y, d, base):
        if d["any"] == 1:
            return ol
        if cap and d["u"] <= capH + 3:
            k = d["u"] - 1                                               # 0 = just under the outline
            if k == 1:
                if deco and _hash(seed + 5, x) % 7 == 0:
                    return deco[_hash(seed + 9, x) % len(deco)]
                return cap[3]
            if k <= 2:
                return cap[3] if k == 1 else cap[2]
            if k < capH:
                return cap[2] if (x + k) % 3 else cap[1]
            if k < capH + drip(x):
                return cap[1] if k < capH + drip(x) - 1 else cap[0]
        if d["l"] == 2 and d["u"] > 2:
            return body[3]
        if d["d"] == 2 or d["r"] == 2:
            return body[1]
        return base
    return e


def top_edge(T, kind, body, ol, ground, top=None, seed=1):
    """Top-down patch borders: `path` (dark rim + shade), `water` (foam line, shallow band, dark bank on
    top), `cliff` (grass top with a stone face on the south side)."""
    face = T // 2 - 2

    def e(x, y, d, base):
        if kind == "path":
            if d["any"] == 1:
                return body[0]
            if d["any"] == 2:
                return body[1] if (x + y) % 2 else base
            return base
        if kind == "water":
            if d["any"] == 1:
                return ground[0] if d["u"] == 1 else body[3]             # bank on top, foam elsewhere
            if d["any"] == 2:
                return body[3] if d["u"] == 2 and (x % 3) else body[2]
            if d["any"] == 3:
                return body[2]
            return base
        if kind == "cliff":
            if d["any"] == 1:
                return ol
            if d["d"] <= face:                                           # stone face towards the viewer
                k = face - d["d"]
                c = body[2] if (x // 3 + (1 if k > face // 2 else 0)) % 2 else body[1]
                if k == 0:
                    return body[3]
                if x % 5 == 0:
                    return body[0]
                return c
            if d["d"] == face + 1:
                return ol
            if d["u"] == 2 or d["l"] == 2:
                return top[3]
            if d["r"] == 2:
                return top[1]
            return base
        return base
    return e


# ============================================================================= small pieces

def platform_piece(T, which, th, col, ol):
    """One-way platform tile: cap + a thin body band at the top of the tile; which = left, mid, right, single."""
    cap = [col(c) for c in th["cap"]] if th.get("cap") else None
    body = [col(c) for c in th["body"]]
    img = Image.new("RGBA", (T, T), (0, 0, 0, 0))
    P = si.Pen(img)
    h = max(5, T // 2 - 1)
    x0 = 1 if which in ("left", "single") else 0
    x1 = T - 2 if which in ("right", "single") else T - 1
    fill = body_fill(th.get("pattern", "dirt"), body, T, 3, [col(c) for c in th["glow"]] if th.get("glow") else None)
    for y in range(h):
        for x in range(x0, x1 + 1):
            P.p(x, y, fill(x, y))
    if cap:
        P.h(x0, x1, 0, cap[3])
        P.h(x0, x1, 1, cap[2])
        for x in range(x0, x1 + 1):
            if (x * 7 + 3) % 5 < 2:
                P.p(x, 2, cap[1])
    P.h(x0, x1, h - 1, body[1])
    # underside teeth / supports
    for x in range(x0 + 1, x1, 4):
        P.p(x, h, body[1])
    si.outline(img, ol)
    return img


def bridge_piece(T, col, ol, wood=("w0", "w1", "w2", "w3"), rope=("d1", "d3")):
    img = Image.new("RGBA", (T, T), (0, 0, 0, 0))
    P = si.Pen(img)
    w = [col(c) for c in wood]
    r = [col(c) for c in rope]
    y0 = T // 2 - 1
    for x in range(T):
        P.v(x, y0, y0 + 3, w[2] if (x // 4) % 2 else w[3])
        if x % 4 == 3:
            P.v(x, y0, y0 + 3, w[1])
    P.h(0, T - 1, y0 + 4, w[0])
    for x in range(T):                                                   # sagging hand rope
        yy = 3 + int(round(1.5 * math.sin(math.pi * x / T)))
        P.p(x, yy, r[0])
        if x % 8 == 1:
            P.v(x, yy, y0 - 1, r[1])
    si.outline(img, ol)
    return img


def pillar_piece(T, which, th, col, ol):
    body = [col(c) for c in th["body"]]
    cap = [col(c) for c in th["cap"]] if th.get("cap") else body
    img = Image.new("RGBA", (T, T), (0, 0, 0, 0))
    P = si.Pen(img)
    x0, x1 = T // 4, T - T // 4 - 1
    P.rect(x0, 0, x1, T - 1, body[2])
    P.v(x0 + 1, 0, T - 1, body[3])
    P.v(x1 - 1, 0, T - 1, body[1])
    for y in range(2, T, 5):
        P.h(x0 + 2, x1 - 2, y, body[1])
    if which == "top":
        P.rect(x0 - 1, 0, x1 + 1, 3, cap[2])
        P.h(x0 - 1, x1 + 1, 0, cap[3])
    if which == "bottom":
        P.rect(x0 - 1, T - 3, x1 + 1, T - 1, body[1])
    si.outline(img, ol)
    if which != "top":
        for x in range(x0, x1 + 1):
            if img.getpixel((x, 0))[3]:
                img.putpixel((x, 0), body[2] if x not in (x0, x1) else ol)
    if which != "bottom":
        for x in range(x0, x1 + 1):
            if img.getpixel((x, T - 1))[3]:
                img.putpixel((x, T - 1), body[2] if x not in (x0, x1) else ol)
    return img


def far_tile(size, th, col, darken=0.55, tint=None, seed=1):
    """Seamless far-background tile: the theme's body pattern, low contrast and pushed toward the tint."""
    body = [col(c) for c in th["body"]]
    flat = [body[1], body[1], body[2], body[2]]
    fill = body_fill(th.get("pattern", "dirt") if th.get("pattern") != "cracks" else "stone", flat, size, seed)
    img = Image.new("RGBA", (size, size))
    px = img.load()
    for y in range(size):
        for x in range(size):
            px[x, y] = fill(x, y)
    return depth_tint(img, darken, col(tint) if tint else None, 0.35)


def depth_tint(img, darken=0.45, tint=None, amount=0.35, desat=0.3):
    """Background-layer version of a sprite: darker, less saturated and pushed toward `tint`."""
    out = img.copy()
    px = out.load()
    for y in range(out.height):
        for x in range(out.width):
            r, g, b, a = px[x, y]
            if not a:
                continue
            l = 0.3 * r + 0.59 * g + 0.11 * b
            r, g, b = (r + (l - r) * desat, g + (l - g) * desat, b + (l - b) * desat)
            r, g, b = r * (1 - darken), g * (1 - darken), b * (1 - darken)
            if tint:
                r, g, b = r + (tint[0] * (1 - darken * 0.5) - r) * amount, g + (tint[1] * (1 - darken * 0.5) - g) * amount, \
                    b + (tint[2] * (1 - darken * 0.5) - b) * amount
            px[x, y] = (int(round(max(0, min(255, r)))), int(round(max(0, min(255, g)))),
                        int(round(max(0, min(255, b)))), a)
    return out


def night_version(img, darken=0.42, tint=(31, 35, 80, 255), amount=0.45, lights=None):
    """Night copy: darker and cooler; colours listed in `lights` ({rgba: rgba}) become lit and stay bright."""
    lights = lights or {}
    out = img.copy()
    px = out.load()
    for y in range(out.height):
        for x in range(out.width):
            c = px[x, y]
            if not c[3]:
                continue
            if c[:3] in lights:
                px[x, y] = lights[c[:3]][:3] + (c[3],)
                continue
            r, g, b = c[0] * (1 - darken), c[1] * (1 - darken), c[2] * (1 - darken)
            r, g, b = r + (tint[0] - r) * amount, g + (tint[1] - g) * amount, b + (tint[2] - b) * amount
            px[x, y] = (int(round(r)), int(round(g)), int(round(b)), c[3])
    return out


def sky_strip(ramp, height, width=16):
    """Vertical gradient through `ramp` (top -> bottom) with 4x4 ordered dither between bands."""
    img = Image.new("RGBA", (width, height))
    px = img.load()
    n = len(ramp) - 1
    for y in range(height):
        t = y / max(1, height - 1) * n
        i = min(n - 1, int(t))
        f = t - i
        for x in range(width):
            px[x, y] = ramp[i + 1] if f * 16 > BAYER4[y % 4][x % 4] + 0.5 else ramp[i]
    return img


def skyline_building(rnd, height, depth, body):
    """One city silhouette piece, drawn on its own with full detail: lit edge, shaded side, cornice, roof
    kit (antenna, stepped top, water tank, spire) and a darker street band. Returns (image, window slots,
    antenna tip or None). Windows are placed later so each frame of a layer can switch some on or off."""
    bw = rnd.randint(8, 14) + int(10 * depth)
    minh, maxh = int(height * (0.25 + 0.2 * depth)), int(height * (0.5 + 0.4 * depth))
    bh = rnd.randint(minh, maxh)
    roof_h = 10
    img = Image.new("RGBA", (bw, bh + roof_h), (0, 0, 0, 0))
    P = si.Pen(img)
    top = roof_h
    H = bh + roof_h
    P.rect(0, top, bw - 1, H - 1, body[1])
    P.v(0, top, H - 1, body[2])                                          # lit edge
    if bw > 6:
        P.v(bw - 1, top + 1, H - 1, body[0])                             # shaded side
        P.h(0, bw - 1, top, body[2])                                     # cornice
    if depth > 0.5 and bh > 12:
        P.rect(1, H - 3, bw - 2, H - 1, body[0])                         # street-level band
    if depth > 0.3 and bh > 20:                                          # floor ledges every few storeys
        for y in range(top + 9, H - 4, 9):
            P.h(1, bw - 2, y, body[0])
    tip = None
    roof = rnd.random()
    if roof < 0.22 and bw > 6:                                           # antenna (blinks at night)
        ax = bw // 2
        ah = rnd.randint(4, 9)
        P.v(ax, top - ah, top - 1, body[1])
        tip = (ax, top - ah)
    elif roof < 0.42 and bw > 8:                                         # stepped top
        P.rect(2, top - 3, bw - 3, top - 1, body[1])
        P.h(2, bw - 3, top - 3, body[2])
    elif roof < 0.58 and bw > 8:                                         # water tank on legs
        P.rect(2, top - 5, 5, top - 3, body[0])
        P.p(2, top - 2, body[0])
        P.p(5, top - 2, body[0])
    elif roof < 0.68 and bw > 10:                                        # spire
        for i in range(4):
            P.h(bw // 2 - 3 + i, bw // 2 + 2 - i, top - 1 - i, body[1])
        P.v(bw // 2, top - 8, top - 5, body[1])
    slots = []
    if depth > 0.3:
        for wy in range(top + 3, H - (4 if depth > 0.5 else 2), 4):
            for wx in range(2, bw - 2, 3):
                slots.append((wx, wy))
    return img, slots, tip


def skyline_pieces(count, height, depth, seed, body):
    rnd = random.Random(seed)
    return [skyline_building(rnd, height, depth, body) for _ in range(count)]


def skyline_layer(width, height, depth, seed, body, windows=None, lit=None, pieces=None, frames=1):
    """One horizontally seamless layer assembled from building pieces (skyline_pieces). Buildings never
    cross the wrap point; leftover width goes into the gaps, so the layer tiles. With `frames` > 1 the
    layer becomes a slow loop: a few windows switch on and off and antenna lights blink."""
    rnd = random.Random(seed * 7 + 1)
    pieces = pieces or skyline_pieces(6, height, depth, seed, body)
    order, used = [], 0
    while True:
        pi = rnd.randrange(len(pieces))
        gap = rnd.randint(0, 3) if depth < 0.5 else rnd.randint(1, 4)
        w = pieces[pi][0].width
        if used + w > width:
            break
        order.append([pi, gap])
        used += w + gap
    if not order:
        order = [[0, 0]]
    over = used - width                     # the last gap can overshoot by at most itself; spare width goes
    order[-1][1] -= max(0, over)            # into the gaps round robin so the layer is exactly `width` wide
    for i in range(max(0, -over)):
        order[i % len(order)][1] += 1
    out = []
    for f in range(frames):
        img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        P = si.Pen(img)
        x = 0
        for n, (pi, gap) in enumerate(order):
            bimg, slots, tip = pieces[pi]
            y0 = height - bimg.height
            img.alpha_composite(bimg, (x, y0)) if y0 >= 0 else img.alpha_composite(bimg.crop((0, -y0, bimg.width, bimg.height)), (x, 0))
            if windows:
                for wx, wy in slots:
                    h = _hash(seed, x + wx, wy) % 10
                    on = h < 3
                    if frames > 1 and _hash(seed + 31 * f, x + wx, wy) % 17 == 0:
                        on = not on                                      # a window switches as time passes
                    if on and 0 <= y0 + wy + 1 < height:
                        P.rect(x + wx, y0 + wy, x + wx, y0 + wy + 1, lit if lit and h == 0 else windows)
            if tip and lit and (f // 2 + n) % 2 == 0 and y0 + tip[1] >= 0:
                P.p(x + tip[0], y0 + tip[1], lit)                        # antenna light, blinking
            x += bimg.width + gap
        out.append(img)
    return out if frames > 1 else out[0]


# ============================================================================= props (side view)
# kind -> (tiles wide, tiles tall, group). Each draws on a w*T x h*T canvas, standing on the bottom edge
# (hanging props hang from the top edge). draw(P, L, W, H, C, night) where L is the lit layer's Pen:
# pixels drawn on L stay bright in the night version.

SIDE_PROPS = {
    "pine": (1, 2, "nature"), "round_tree": (2, 2, "nature"), "palm": (2, 3, "nature"), "bush": (1, 1, "nature"),
    "rock": (1, 1, "nature"), "mushroom": (1, 1, "nature"), "flowers": (1, 1, "nature"), "grass_tuft": (1, 1, "nature"),
    "beehive": (1, 2, "nature"), "vine": (1, 2, "hanging"), "chain": (1, 2, "hanging"),
    "barrel": (1, 1, "objects"), "crate": (1, 1, "objects"), "sign": (1, 1, "objects"), "fence": (1, 1, "objects"),
    "torch": (1, 1, "objects"), "spikes": (1, 1, "objects"), "chest": (1, 1, "objects"),
    "lamp": (1, 3, "street"), "traffic_light": (1, 3, "street"), "bin": (1, 1, "street"), "trash_bag": (1, 1, "street"),
    "hydrant": (1, 1, "street"), "bench": (2, 1, "street"), "cone": (1, 1, "street"), "street_sign": (1, 2, "street"),
    "pole": (1, 3, "street"),
}


def _prop_canvas(kind, T):
    w, h, _ = SIDE_PROPS[kind]
    return Image.new("RGBA", (w * T, h * T), (0, 0, 0, 0)), Image.new("RGBA", (w * T, h * T), (0, 0, 0, 0))


def side_prop(kind, T, col, ol, night=False, p=None):
    """Draw one side-view prop at the design tile size. Returns (image, lit layer)."""
    p = p or {}
    C = lambda key, d: [col(c) for c in p.get(key, d)]
    wd = C("wood", ["w0", "w1", "w2", "w3"])
    lv = C("leaves", ["g0", "g1", "g2", "g3", "g4"])
    st = C("stone", ["s0", "s1", "s2", "s3"])
    mt = C("metal", ["m0", "m1", "m2", "m3"])
    gl = C("glow", ["o1", "o2", "n3"])
    rd = C("red", ["r0", "r1", "r2", "r3"])
    img, lit = _prop_canvas(kind, T)
    P, L = si.Pen(img), si.Pen(lit)
    W, H = img.size
    cx = W // 2
    seed = int(p.get("seed", 1))
    rnd = random.Random(seed * 31 + len(kind))
    if kind in ("round_tree", "bush", "pine"):
        if kind == "pine":
            P.rect(cx - 1, H - 5, cx, H - 1, wd[1])
            P.v(cx - 1, H - 5, H - 1, wd[2])
            tiers = 4
            top = 1
            for t in range(tiers):
                y0 = top + t * (H - 8) // tiers
                y1 = y0 + (H - 8) // tiers + 3
                for y in range(y0, min(H - 4, y1 + 1)):
                    half = 1 + (y - y0) * (3 + t) // max(1, (y1 - y0))
                    for x in range(cx - half - 1, cx + half + 1):
                        c = lv[3] if x < cx - half // 2 else lv[2] if x < cx + half // 2 else lv[1]
                        if y == y1 and (x + t) % 2:
                            continue
                        P.p(x, y, c)
                P.h(cx - 1, cx, y0, lv[4])
        else:
            if kind == "round_tree":
                P.rect(cx - 2, H - 9, cx + 1, H - 1, wd[1])
                P.v(cx - 2, H - 9, H - 1, wd[2])
                P.h(cx - 3, cx + 2, H - 1, wd[1])
                ccx, ccy, r = cx, H // 2 - 2, T - 3
            else:
                ccx, ccy, r = cx, H - 6, T // 2 - 2
            for (ox, oy, rr) in ((0, 0, r), (-r // 2, r // 3, r * 2 // 3), (r // 2, r // 3, r * 2 // 3),
                                 (-r // 3, -r // 3, r * 2 // 3)):
                for y in range(int(ccy + oy - rr), int(ccy + oy + rr) + 1):
                    for x in range(int(ccx + ox - rr), int(ccx + ox + rr) + 1):
                        if (x - ccx - ox) ** 2 + ((y - ccy - oy) * 1.15) ** 2 <= rr * rr:
                            P.p(x, y, lv[2])
            # light from the top-left, shade bottom-right, a few leaf clusters
            for y in range(H):
                for x in range(W):
                    c = P.get(x, y)
                    if c[3] and c[:3] == lv[2][:3]:
                        dx, dy = x - ccx, y - ccy
                        if dx + dy < -r * 0.6:
                            P.p(x, y, lv[3])
                        elif dx + dy > r * 0.7 or (y > ccy + r * 0.55):
                            P.p(x, y, lv[1])
                        if _hash(seed, x // 3, y // 3) % 7 == 0 and (x + y) % 3 == 0:
                            P.p(x, y, lv[4] if dx + dy < 0 else lv[1])
        si.outline(img, ol)
    elif kind == "palm":
        # curved trunk with ring marks, a crown of fronds and two coconuts
        bx = cx - 4
        for y in range(H - 1, T - 2, -1):
            t = (H - 1 - y) / (H - T)
            x = int(bx + 6 * t * t)
            P.rect(x - 1, y, x + 1, y, wd[2])
            P.p(x - 1, y, wd[3])
            if y % 3 == 0:
                P.h(x - 1, x + 1, y, wd[1])
        tx, ty = bx + 6, T - 2
        for ang, ln in ((200, 13), (160, 13), (235, 10), (125, 10), (270, 7), (95, 8), (300, 9)):
            a = math.radians(ang)
            for i in range(ln):
                droop = (i / ln) ** 2 * 5
                x = int(round(tx + math.cos(a) * i))
                y = int(round(ty - math.sin(a) * i * 0.55 + droop))
                P.p(x, y, lv[2])
                P.p(x, y + 1, lv[1])
                if i % 2 == 0 and i > 2:
                    P.p(x, y + 2, lv[1])
                if i < ln - 2:
                    P.p(x, y - 1, lv[3])
        P.rect(tx - 1, ty + 1, tx, ty + 2, wd[0])
        P.rect(tx + 1, ty + 2, tx + 2, ty + 3, wd[1])
        si.outline(img, ol)
    elif kind == "rock":
        P.ellipse(1, H - 10, W - 2, H + 3, st[2])
        P.ellipse(3, H - 9, W - 6, H - 3, st[3])
        P.h(2, W - 3, H - 1, st[1])
        P.p(W - 5, H - 6, st[1])
        P.p(W - 6, H - 5, st[1])
        si.outline(img, ol)
    elif kind == "mushroom":
        P.rect(cx - 2, H - 6, cx + 1, H - 1, col("n3"))
        P.v(cx + 1, H - 6, H - 1, col("n1"))
        P.ellipse(cx - 6, H - 12, cx + 5, H - 4, rd[2])
        P.h(cx - 5, cx + 4, H - 6, rd[1])
        P.ellipse(cx - 4, H - 11, cx - 2, H - 9, col("wh"))
        P.p(cx + 2, H - 10, col("wh"))
        P.p(cx + 3, H - 8, col("wh"))
        si.outline(img, ol)
    elif kind == "flowers":
        for i, x in enumerate(range(2, W - 2, 4)):
            h = 4 + (_hash(seed, i) % 4)
            P.v(x, H - h, H - 1, lv[1])
            P.p(x + 1, H - 3, lv[2])
            fc = [rd[3], col("o2"), col("p3"), col("wh")][_hash(seed + 1, i) % 4]
            P.p(x - 1, H - h, fc)
            P.p(x + 1, H - h, fc)
            P.p(x, H - h - 1, fc)
            P.p(x, H - h + 1, fc)
            P.p(x, H - h, col("o2"))
    elif kind == "grass_tuft":
        for i, x in enumerate(range(2, W - 2, 2)):
            h = 3 + (_hash(seed, i) % 5)
            P.v(x, H - h, H - 1, lv[2] if i % 2 else lv[3])
            P.p(x, H - 1, lv[1])
        si.outline(img, ol)
    elif kind == "beehive":
        P.rect(cx - 1, T - 2, cx, H - 1, wd[1])
        P.v(cx - 1, T - 2, H - 1, wd[2])
        P.h(cx - 4, cx + 3, T - 2, wd[1])
        hy = T - 3
        for i, (w, c) in enumerate(((3, col("o1")), (5, col("o2")), (6, col("o1")), (6, col("o2")), (5, col("o1")))):
            y = hy - 10 + i * 2
            P.rect(cx - w, y, cx + w - 1, y + 1, c)
            P.h(cx - w, cx + w - 1, y + 1, col("o0"))
        P.rect(cx - 1, hy - 4, cx, hy - 3, col("ink"))
        P.p(cx - 5, hy - 9, col("wh"))
        si.outline(img, ol)
        for x, y in ((cx + 6, hy - 12), (cx - 7, hy - 7)):               # bees
            P.p(x, y, col("o2"))
            P.p(x + 1, y, col("ink"))
            P.p(x, y - 1, col("wh"))
    elif kind == "vine":
        x = cx
        for y in range(H - 3):
            x = cx + int(round(1.5 * math.sin(y / 3.0)))
            P.p(x, y, lv[1])
            if y % 4 == 2:
                side = 1 if (y // 4) % 2 else -1
                P.p(x + side, y, lv[2])
                P.p(x + 2 * side, y - 1, lv[3])
                P.p(x + side, y - 1, lv[2])
        P.p(x, H - 3, lv[3])
    elif kind == "chain":
        for i, y in enumerate(range(0, H - 1, 3)):
            if i % 2:
                P.rect(cx - 1, y, cx, y + 3, mt[2])
                P.p(cx - 1, y, mt[3])
            else:
                P.rect(cx - 2, y, cx + 1, y + 3, mt[1])
                P.rect(cx - 1, y + 1, cx, y + 2, (0, 0, 0, 0))
                P.p(cx - 2, y, mt[3])
    elif kind == "barrel":
        P.rect(3, H - 13, W - 4, H - 1, wd[2])
        P.v(4, H - 13, H - 1, wd[3])
        P.v(W - 6, H - 13, H - 1, wd[1])
        P.v(cx, H - 13, H - 1, wd[1])
        for y in (H - 11, H - 4):
            P.h(3, W - 4, y, mt[1])
        P.h(4, W - 5, H - 13, wd[3])
        si.outline(img, ol)
    elif kind == "crate":
        P.rect(1, H - 14, W - 2, H - 1, wd[2])
        P.rect(1, H - 14, W - 2, H - 13, wd[3])
        P.rect(1, H - 2, W - 2, H - 1, wd[1])
        P.v(1, H - 14, H - 1, wd[3])
        P.v(W - 2, H - 14, H - 1, wd[1])
        for i in range(W - 6):
            P.p(3 + i, H - 4 - i * 9 // (W - 6), wd[1])
        si.outline(img, ol)
    elif kind == "sign":
        P.rect(cx - 1, H - 6, cx, H - 1, wd[1])
        P.rect(2, H - 13, W - 3, H - 6, wd[2])
        P.h(2, W - 3, H - 13, wd[3])
        P.h(2, W - 3, H - 6, wd[1])
        for i in range(2):
            P.h(4, W - 6 - i * 3, H - 11 + i * 2, wd[0])
        P.p(W - 5, H - 10, wd[0])
        si.outline(img, ol)
    elif kind == "fence":
        for x in (2, W - 4):
            P.rect(x, H - 12, x + 1, H - 1, wd[2])
            P.p(x, H - 12, wd[3])
        for y in (H - 10, H - 5):
            P.rect(0, y, W - 1, y + 1, wd[2])
            P.h(0, W - 1, y, wd[3])
        si.outline(img, ol)
        for y in (H - 10, H - 9, H - 5, H - 4):                           # rails stay open at the tile sides
            P.p(0, y, wd[3] if y in (H - 10, H - 5) else wd[2])
            P.p(W - 1, y, wd[3] if y in (H - 10, H - 5) else wd[2])
    elif kind == "torch":
        P.rect(cx - 1, H - 8, cx, H - 1, wd[1])
        P.rect(cx - 2, H - 9, cx + 1, H - 8, mt[1])
        si.outline(img, ol)
        for Q in (P, L):
            Q.rect(cx - 2, H - 13, cx + 1, H - 10, gl[0])
            Q.rect(cx - 1, H - 14, cx, H - 11, gl[1])
            Q.p(cx, H - 15, gl[1])
            Q.p(cx - 1, H - 11, gl[2])
    elif kind == "spikes":
        for x in range(0, W, 4):
            for i in range(4):
                h = 6 - abs(2 * i - 3) * 2
                P.v(x + i, H - 1 - h, H - 1, mt[2] if i < 2 else mt[1])
        P.h(0, W - 1, H - 1, mt[0])
        si.outline(img, ol)
    elif kind == "chest":
        P.rect(2, H - 11, W - 3, H - 1, wd[2])
        P.rect(2, H - 12, W - 3, H - 8, wd[3])
        P.h(2, W - 3, H - 7, wd[1])
        for x in (2, W - 4):
            P.rect(x, H - 12, x + 1, H - 1, col("o1"))
        P.rect(cx - 1, H - 8, cx, H - 6, col("o2"))
        si.outline(img, ol)
    elif kind in ("lamp", "pole"):
        P.rect(cx - 1, 6, cx, H - 1, mt[1])
        P.v(cx - 1, 6, H - 1, mt[2])
        P.rect(cx - 2, H - 3, cx + 1, H - 1, mt[0])
        if kind == "lamp":
            P.h(cx - 1, cx + 5, 5, mt[1])
            P.rect(cx + 3, 6, cx + 7, 7, mt[0])
            si.outline(img, ol)
            for Q in (P, L) if night else (P,):
                Q.rect(cx + 4, 8, cx + 6, 9, gl[2] if night else col("n2"))
            if night:                                                    # soft cone of light below the lamp
                for y in range(10, 22):
                    for x in range(cx + 5 - (y - 8) // 3, cx + 6 + (y - 8) // 3):
                        if BAYER4[y % 4][x % 4] < 5 - (y - 10) // 3:
                            L.p(x, y, gl[1][:3] + (110,))
        else:
            P.rect(cx - 3, 4, cx + 2, 5, mt[2])
            si.outline(img, ol)
    elif kind == "traffic_light":
        P.rect(cx - 1, T, cx, H - 1, mt[1])
        P.rect(cx - 3, 3, cx + 2, T + 2, mt[0])
        P.v(cx - 3, 3, T + 2, mt[1])
        si.outline(img, ol)
        lamps = [(rd[3], col("r1")), (col("o2"), col("o0")), (col("e3"), col("e1"))]
        on = p.get("on", 0 if night else 2)
        for i, (bright, dim) in enumerate(lamps):
            y = 5 + i * 4
            Q = L if i == on else P
            Q.rect(cx - 2, y, cx + 1, y + 2, bright if i == on else dim)
    elif kind == "bin":
        P.rect(3, H - 12, W - 4, H - 1, col("e1"))
        P.v(4, H - 12, H - 1, col("e2"))
        P.rect(2, H - 14, W - 3, H - 12, col("e0"))
        P.h(cx - 2, cx + 1, H - 15, col("e0"))
        for x in range(6, W - 6, 3):
            P.v(x, H - 10, H - 3, col("e0"))
        si.outline(img, ol)
    elif kind == "trash_bag":
        P.ellipse(1, H - 11, W - 2, H, col("ink"))
        P.ellipse(3, H - 10, W - 8, H - 4, mt[0])
        P.rect(cx - 1, H - 13, cx + 1, H - 10, col("ink"))
        P.p(cx - 2, H - 14, col("ink"))
        P.p(cx + 2, H - 14, col("ink"))
        P.p(4, H - 8, mt[1])
        si.outline(img, ol)
    elif kind == "hydrant":
        P.rect(cx - 3, H - 10, cx + 2, H - 1, rd[2])
        P.v(cx - 3, H - 10, H - 1, rd[3])
        P.rect(cx - 2, H - 12, cx + 1, H - 11, rd[2])
        P.rect(cx - 5, H - 7, cx + 4, H - 6, rd[1])
        P.h(cx - 4, cx + 3, H - 1, rd[1])
        si.outline(img, ol)
    elif kind == "bench":
        for x in (3, W - 5):
            P.rect(x, H - 5, x + 1, H - 1, mt[1])
        P.rect(1, H - 7, W - 2, H - 6, wd[2])
        P.h(1, W - 2, H - 7, wd[3])
        P.rect(1, H - 12, W - 2, H - 11, wd[2])
        P.h(1, W - 2, H - 12, wd[3])
        for x in (4, W - 6):
            P.v(x, H - 11, H - 8, mt[1])
        si.outline(img, ol)
    elif kind == "cone":
        for y in range(H - 12, H - 1):
            w = 1 + (y - (H - 12)) // 2
            P.h(cx - w, cx + w - 1, y, col("o1") if (y // 3) % 2 else col("wh"))
        P.rect(cx - 6, H - 2, cx + 5, H - 1, col("o0"))
        si.outline(img, ol)
    elif kind == "street_sign":
        P.rect(cx - 1, 8, cx, H - 1, mt[1])
        P.rect(cx - 6, 1, cx + 5, 9, col("b2"))
        P.rect(cx - 5, 2, cx + 4, 8, col("b1"))
        P.h(cx - 4, cx + 2, 4, col("wh"))
        P.h(cx - 4, cx + 1, 6, col("wh"))
        P.p(cx + 3, 5, col("wh"))
        si.outline(img, ol)
    return img, lit


# ============================================================================= facades (modular building fronts)

FACADES = {
    # material -> wall ramp, trim ramp, wall pattern, window style
    "brick": {"wall": ["r0", "r1", "r2", "r3"], "trim": ["s1", "s2", "s3", "s4"], "pattern": "bricks"},
    "wood": {"wall": ["w0", "w1", "w2", "w3"], "trim": ["d1", "d2", "d3", "n2"], "pattern": "boards"},
    "glass": {"wall": ["m0", "m1", "m2", "m3"], "trim": ["s0", "s1", "s2", "s3"], "pattern": "curtain"},
    "panel": {"wall": ["c0", "c1", "c2", "c3"], "trim": ["n0", "n1", "n2", "n3"], "pattern": "panels"},
    "stone": {"wall": ["s0", "s1", "s2", "s3"], "trim": ["n0", "n1", "n2", "n3"], "pattern": "stone"},
    "stucco": {"wall": ["d1", "d2", "d3", "n2"], "trim": ["w0", "w1", "w2", "w3"], "pattern": "plain"},
}
FACADE_PIECES = ("wall", "window", "window_lit", "door", "shop", "awning", "cornice", "base")


def _facade_wall(T, pattern, r, seed):
    if pattern == "boards":
        f = lambda x, y: r[0] if y % 4 == 3 else (r[3] if y % 4 == 0 else r[2] if (_hash(seed, y // 4, x // 8) % 3) else r[1])
    elif pattern == "curtain":
        f = lambda x, y: r[0] if x % 8 == 7 or y % 8 == 7 else (r[1] if (x + y) % 8 < 4 else r[2])
    elif pattern == "plain":
        f = lambda x, y: r[3] if _hash(seed, x, y) % 29 == 0 else r[2]
    else:
        f = body_fill(pattern, r, T, seed)
    img = Image.new("RGBA", (T, T))
    px = img.load()
    for y in range(T):
        for x in range(T):
            px[x, y] = f(x, y)
    return img


def facade_piece(material, piece, T, col, ol, night=False, f=None, seed=1):
    """One T x T building-front tile. Windows show glass by day and lit rooms at night (on the lit layer)."""
    f = dict(FACADES.get(material, {}), **(f or {}))
    wall = [col(c) for c in f["wall"]]
    trim = [col(c) for c in f["trim"]]
    glass = [col(c) for c in f.get("glass", ["a0", "a1", "a2", "a3"])]
    light = [col(c) for c in f.get("light", ["o1", "o2", "n3"])]
    img = _facade_wall(T, f.get("pattern", "plain"), wall, seed)
    lit = Image.new("RGBA", (T, T), (0, 0, 0, 0))
    P, L = si.Pen(img), si.Pen(lit)

    def window(x0, y0, x1, y1, on):
        P.rect(x0 - 1, y0 - 1, x1 + 1, y1 + 1, trim[1])
        P.h(x0 - 1, x1 + 1, y1 + 1, trim[3])                             # sill
        P.h(x0 - 2, x1 + 2, y1 + 2, trim[0])
        if on:
            L.rect(x0, y0, x1, y1, light[1])
            L.rect(x0, y0, x1, y0 + (y1 - y0) // 3, light[2])
            L.v((x0 + x1) // 2, y0, y1, light[0])
        else:
            P.rect(x0, y0, x1, y1, glass[1])
            P.rect(x0, y0, x1, y0 + (y1 - y0) // 3, glass[2])
            P.p(x0 + 1, y0 + 1, glass[3])
            P.v((x0 + x1) // 2, y0, y1, trim[2])
    if piece in ("window", "window_lit"):
        window(4, 3, T - 5, T - 5, night and piece == "window_lit")
    elif piece == "door":
        P.rect(3, 2, T - 4, T - 1, trim[1])
        P.rect(4, 3, T - 5, T - 1, wall[0] if material != "wood" else trim[0])
        P.rect(5, 4, T - 6, 8, glass[1])
        P.p(T - 7, 11, col("o2"))
        P.h(2, T - 3, 1, trim[3])
        if night:
            L.rect(5, 4, T - 6, 8, light[1])
    elif piece == "shop":
        P.rect(0, 2, T - 1, T - 1, trim[1])
        P.rect(1, 3, T - 2, T - 3, glass[1])
        P.rect(1, 3, T - 2, 5, glass[2])
        P.h(0, T - 1, T - 2, trim[0])
        P.p(3, 4, glass[3])
        if night:
            L.rect(1, 3, T - 2, T - 3, light[1])
            L.rect(1, 3, T - 2, 5, light[2])
        for x in range(3, T - 3, 5):                                     # goods on display
            (L if night else P).rect(x, T - 6, x + 2, T - 4, col("c2") if x % 2 else col("e2"))
    elif piece == "awning":
        stripe = [col(c) for c in f.get("awning", ["c1", "c2", "n3"])]
        for y in range(2, T - 4):
            for x in range(T):
                P.p(x, y, stripe[1] if (x // 4) % 2 else stripe[2])
        P.h(0, T - 1, 2, stripe[0])
        for x in range(T):                                               # scalloped hem
            yy = T - 4 + (1 if x % 4 in (1, 2) else 0)
            P.v(x, T - 4, yy, stripe[1] if (x // 4) % 2 else stripe[2])
            P.p(x, yy + 1, stripe[0])
    elif piece == "cornice":
        P.rect(0, 0, T - 1, 5, (0, 0, 0, 0))
        P.rect(0, 6, T - 1, 9, trim[2])
        P.h(0, T - 1, 6, trim[3])
        P.h(0, T - 1, 9, trim[0])
        for x in range(1, T, 4):
            P.rect(x, 10, x + 1, 11, trim[1])
        P.h(0, T - 1, 5, ol)
    elif piece == "base":
        P.rect(0, T - 5, T - 1, T - 1, trim[1])
        P.h(0, T - 1, T - 5, trim[3])
        P.h(0, T - 1, T - 1, trim[0])
    return img, lit


# ============================================================================= item icons: base shapes x material tiers
# Templates are 16 x 16. '.' empty, 'o' outline, 0-3 material ramp (dark -> light), g/G gem dark/light,
# h/H handle (wood) dark/light, k/K leather dark/light, w white highlight, l glass.

ITEM_SHAPES = {
    "sword": [
        "..............oo",
        ".............o3o",
        "............o32o",
        "...........o32o.",
        "..........o32o..",
        ".........o32o...",
        "........o32o....",
        ".......o32o.....",
        "..oo..o32o......",
        "..o3oo32o.......",
        "...o3o2o........",
        "....ogo.........",
        "...ohoo3o.......",
        "..oHho.o1o......",
        ".oHho...oo......",
        ".ooo............"],
    "axe": [
        "................",
        "......ooo.......",
        ".....o232o......",
        "....o23332oo....",
        "....o2331ohho...",
        "....o231oHho....",
        ".....o1oHho.....",
        "......oHho......",
        ".....oHhoo......",
        "....oHho........",
        "...oHho.........",
        "..oHho..........",
        ".oHho...........",
        ".oho............",
        "..o.............",
        "................"],
    "pickaxe": [
        "................",
        "...ooooo........",
        "..o33322oo......",
        ".o3oooo211o.....",
        ".oo....oHo1o....",
        "......oHho.o1o..",
        ".....oHho...oo..",
        "....oHho........",
        "...oHho.........",
        "..oHho..........",
        ".oHho...........",
        ".oho............",
        "..o.............",
        "................",
        "................",
        "................"],
    "shield": [
        "................",
        "..oooooooooooo..",
        "..o3333332222o..",
        "..o3222222211o..",
        "..o3221gg1211o..",
        "..o321gGGg111o..",
        "..o321gGgg111o..",
        "..o3221gg1211o..",
        "...o32222211o...",
        "...o32222211o...",
        "....o322211o....",
        "....o322211o....",
        ".....o3211o.....",
        "......o21o......",
        ".......oo.......",
        "................"],
    "helmet": [
        "................",
        "................",
        ".....oooooo.....",
        "....o333222o....",
        "...o33222221o...",
        "..o3322222211o..",
        "..o3222gG22211o.",
        "..o3222222221o..",
        "..o322oooo221o..",
        "..o32o....o21o..",
        "..o32o....o21o..",
        "..o32o....o21o..",
        "..o321o..o211o..",
        "...ooo....ooo...",
        "................",
        "................"],
    "armor": [
        "................",
        "...ooo....ooo...",
        "..o332oooo221o..",
        ".o33322kk22211o.",
        ".o3322kKKk2211o.",
        ".o322o3222o211o.",
        "..oo.o3222o.oo..",
        ".....o32g2o.....",
        ".....o3222o.....",
        ".....o3222o.....",
        ".....o32221o....",
        ".....oo32211o...",
        "....okkkkkkko...",
        ".....o321211o...",
        "......oooooo....",
        "................"],
    "ring": [
        "................",
        "................",
        "......oooo......",
        ".....ogGGgo.....",
        "......oggo......",
        ".....o3oo3o.....",
        "....o3o..o2o....",
        "...o3o....o2o...",
        "...o3o....o1o...",
        "...o3o....o1o...",
        "....o2o..o1o....",
        ".....o2211o.....",
        "......oooo......",
        "................",
        "................",
        "................"],
    "potion": [
        "................",
        ".......oo.......",
        "......okko......",
        "......oKko......",
        ".....oooooo.....",
        "......ollo......",
        "......ollo......",
        ".....oollloo....",
        "....ol3wll3lo...",
        "...ol33w22222o..",
        "...o3333222221o.",
        "...o3322222211o.",
        "...o3222222111o.",
        "....o2222211lo..",
        ".....oooooooo...",
        "................"],
    "book": [
        "................",
        "...oooooooooo...",
        "..o3333333332o..",
        "..o3o222222o2ow.",
        "..o3o22gg22o2ow.",
        "..o3o2gGGg2o2ow.",
        "..o3o2gGgg2o2ow.",
        "..o3o22gg22o2ow.",
        "..o3o222222o2ow.",
        "..o3o222222o2ow.",
        "..o3o111111o2ow.",
        "..o3oooooooo2ow.",
        "..o3wwwwwwwww1o.",
        "..oo11111111ooo.",
        "...ooooooooo....",
        "................"],
    "chest": [
        "................",
        "................",
        "...oooooooooo...",
        "..ohhhhhhhhhho..",
        ".o3HHHHHHHHHH3o.",
        ".o3HHHHHHHHHH3o.",
        ".o2hhhhhhhhhh2o.",
        ".oooooogGoooooo.",
        ".o3hhhhggHhhh3o.",
        ".o3HHHHHHHHHH3o.",
        ".o2HHHHHHHHHH2o.",
        ".o2hhhhhhhhhh2o.",
        ".o1hhhhhhhhhh1o.",
        ".oooooooooooooo.",
        "................",
        "................"],
    "gem": [
        "................",
        "................",
        "................",
        ".....oooooo.....",
        "....o333322o....",
        "...o3w33322o....",
        "..o333222221o...",
        "..oooooooooooo..",
        "...o32222211o...",
        "....o222211o....",
        ".....o2211o.....",
        "......o21o......",
        ".......oo.......",
        "................",
        "................",
        "................"],
    "key": [
        "................",
        "................",
        "...oooo.........",
        "..o3332o........",
        ".o3o..o2o.......",
        ".o3o..o1o.......",
        "..o2211ooooooo..",
        "...oooo3333322o.",
        "......oooo2o2oo.",
        ".........o1o1o..",
        "..........o.o...",
        "................",
        "................",
        "................",
        "................",
        "................"],
    "bow": [
        "................",
        "....oo..........",
        "...o32o.........",
        "...o2o.o........",
        "...o2o..o.......",
        "...o2o...o......",
        "..okKo....o.....",
        "..okKo....o.....",
        "..okKo....o.....",
        "...o2o...o......",
        "...o2o..o.......",
        "...o2o.o........",
        "...o21o.........",
        "....oo..........",
        "................",
        "................"],
    "staff": [
        "...........ooo..",
        "..........ogGgo.",
        "..........oGGgo.",
        ".........oo2go..",
        "........oHho....",
        ".......oHho.....",
        "......oHho......",
        ".....o3ho.......",
        "....oHho........",
        "...oHho.........",
        "..oHho..........",
        ".oHho...........",
        ".oho............",
        "..o.............",
        "................",
        "................"],
    "scroll": [
        "................",
        "...oooooooooo...",
        "..o3o3333333o...",
        "..o2o3w2w2w2o...",
        "...oo3333333o...",
        "....o2w2w2w2o...",
        "....o3333333o...",
        "....o2w2w2w2o...",
        "....o3333333o...",
        "....o2w2w2w2o...",
        "....o3333333oo..",
        "....o3333333o2o.",
        "....ooooooooo2o.",
        "............oo..",
        "................",
        "................"],
    "apple": [
        "................",
        "........oo......",
        ".......ohho.....",
        "....ooo.oo.oo...",
        "...o332oo2321o..",
        "..o3w322222211o.",
        "..o3w222222211o.",
        "..o32222222211o.",
        "..o32222222111o.",
        "..o22222222111o.",
        "...o222222111o..",
        "...o2221111111o.",
        "....o1111o111o..",
        ".....ooo.oooo...",
        "................",
        "................"],
    "bread": [
        "................",
        "................",
        "................",
        ".....oooooo.....",
        "...oo333333oo...",
        "..o3w3w33w33o...",
        ".o33w33w33w332o.",
        ".o3333333333322o",
        ".o2333333333221o",
        ".o2222222222211o",
        "..o111111111111o",
        "...oooooooooooo.",
        "................",
        "................",
        "................",
        "................"],
    "meat": [
        "................",
        "................",
        "......ooooo.....",
        "....oo33322oo...",
        "...o3w3322221o..",
        "..o33322222211o.",
        "..o3322222221o..",
        "..o322222211o...",
        "...o2222111o....",
        "...oo111oooo....",
        "..owwoo.........",
        ".owwwo..........",
        ".owwo...........",
        "..oo............",
        "................",
        "................"],
}
ITEM_MATERIALS = {
    # metals and woods for weapons, armour, tools, chests, rings
    "wood": {"ramp": ["w0", "w1", "w2", "w3"], "gem": ["e1", "e3"]},
    "leather": {"ramp": ["d0", "d1", "d2", "d3"], "gem": ["r1", "r3"]},
    "bronze": {"ramp": ["w1", "o0", "o1", "d3"], "gem": ["e1", "e3"]},
    "iron": {"ramp": ["m1", "s1", "s2", "s3"], "gem": ["b1", "b3"]},
    "steel": {"ramp": ["m1", "m2", "m3", "m4"], "gem": ["a1", "a3"]},
    "gold": {"ramp": ["o0", "o1", "o2", "n3"], "gem": ["r2", "r3"]},
    "crystal": {"ramp": ["a1", "a2", "a3", "wh"], "gem": ["p2", "p3"]},
    "obsidian": {"ramp": ["ink", "p0", "p1", "p2"], "gem": ["c2", "c3"]},
    # colours for potions, books, gems, food
    "red": {"ramp": ["r0", "r1", "r2", "r3"], "gem": ["o1", "o2"]},
    "crimson": {"ramp": ["c0", "c1", "c2", "c3"], "gem": ["o1", "o2"]},
    "blue": {"ramp": ["b0", "b1", "b2", "b3"], "gem": ["o1", "o2"]},
    "cyan": {"ramp": ["a0", "a1", "a2", "a3"], "gem": ["o1", "o2"]},
    "green": {"ramp": ["e0", "e1", "e2", "e3"], "gem": ["o1", "o2"]},
    "purple": {"ramp": ["p0", "p1", "p2", "p3"], "gem": ["o1", "o2"]},
    "yellow": {"ramp": ["o0", "o1", "o2", "n3"], "gem": ["r1", "r3"]},
    "white": {"ramp": ["n0", "n1", "n2", "n3"], "gem": ["a1", "a3"]},
    "dark": {"ramp": ["ink", "m0", "m1", "m2"], "gem": ["c2", "c3"]},
    "bread": {"ramp": ["w1", "w2", "w3", "d3"], "gem": ["o1", "o2"]},
}


def item_icon(shape, material, col, ol, mat=None):
    """16 x 16 item icon: the shape template painted with the material's ramp."""
    m = mat or ITEM_MATERIALS[material]
    r = [col(c) for c in m["ramp"]]
    g = [col(c) for c in m.get("gem", ["r1", "r3"])]
    fixed = {"o": ol, "h": col("w1"), "H": col("w2"), "k": col("d1"), "K": col("d2"), "w": col("wh"),
             "l": col(m.get("glass", "m3")), "g": g[0], "G": g[1]}
    img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    px = img.load()
    for y, row in enumerate(ITEM_SHAPES[shape]):
        for x, ch in enumerate(row):
            if ch == ".":
                continue
            px[x, y] = r[int(ch)] if ch.isdigit() else fixed[ch]
    return img


# ============================================================================= pickups (looping animations)

def coin_frames(n, col, ramp=("o0", "o1", "o2", "n3"), ol="ink", size=16):
    """Spinning coin: the disc narrows to its edge and widens again; the face shows a mark when wide."""
    r = [col(c) for c in ramp]
    o = col(ol)
    frames = []
    for i in range(n):
        a = 2 * math.pi * i / n
        w = abs(math.cos(a))
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        P = si.Pen(img)
        R = size // 2 - 2
        hw = max(0.6, R * w)
        cx, cy = (size - 1) / 2, (size - 1) / 2
        for y in range(size):
            for x in range(size):
                dx, dy = (x - cx) / max(hw, 0.6), (y - cy) / R
                if dx * dx + dy * dy <= 1.0:
                    c = r[2]
                    if w > 0.3:
                        if dx * dx + dy * dy > 0.55:
                            c = r[1] if dx > 0 else r[3]
                        elif abs(dx) < 0.25 and abs(dy) < 0.45:
                            c = r[1]                                     # the mark on the face
                    else:
                        c = r[1] if x > cx else r[3]
                    P.p(x, y, c)
        si.outline(img, o)
        if w > 0.5:
            P.p(int(cx - hw * 0.5), int(cy - R * 0.5), col("wh"))
        frames.append(img)
    return frames


def gem_frames(n, col, ramp=("a0", "a1", "a2", "a3"), ol="ink"):
    """A gem pickup that bobs 1 px and sends a glint across its face."""
    mat = {"ramp": list(ramp), "gem": ["wh", "wh"]}
    base = item_icon("gem", None, col, col(ol), mat)
    frames = []
    for i in range(n):
        img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
        img.alpha_composite(base, (0, -1 if i < n // 2 else 0))
        P = si.Pen(img)
        gx = 3 + i * 10 // max(1, n - 1)
        for k in range(3):
            x, y = gx + k, 5 - k + (-1 if i < n // 2 else 0)
            if img.getpixel((x, y))[3] and img.getpixel((x, y))[:3] != col(ol)[:3]:
                P.p(x, y, col("wh"))
        if i == n // 2:
            P.p(12, 3, col("wh"))
            P.p(13, 2, col("wh"))
        frames.append(img)
    return frames


# ============================================================================= spec checks

SCENERY_KEYS = ("export_scales", "tile", "outline", "side", "topdown", "sky", "skyline", "foreground", "facades",
                "props", "items", "pickups", "night", "demo", "columns", "animate")
NIGHT_DEFAULT = {"darken": 0.42, "tint": "b0", "amount": 0.45}


def _theme(table, name, val, where):
    if isinstance(val, dict):
        base = val.get("base", name if name in table else None)
        if base is not None and base not in table:
            raise ValueError(f"{where}: unknown base theme '{base}' ({', '.join(table)})")
        th = dict(table.get(base, {}), **{k: v for k, v in val.items() if k != "base"})
    elif name in table:
        th = dict(table[name])
    else:
        raise ValueError(f"{where}: unknown theme '{name}' ({', '.join(table)}); or give an object with 'base'")
    return th


def themes_of(block, table, where):
    """`themes` as a list of names or {name: overrides}; returns [(name, theme dict)]."""
    t = block.get("themes", [])
    if isinstance(t, list):
        out = []
        for n in t:
            if isinstance(n, dict):
                out += [(k, _theme(table, k, v or {}, f"{where}.themes.{k}")) for k, v in n.items()]
            else:
                out.append((n, _theme(table, n, None, f"{where}.themes")))
        return out
    if isinstance(t, dict):
        return [(n, _theme(table, n, v or {}, f"{where}.themes.{n}")) for n, v in t.items()]
    raise ValueError(f"{where}.themes: a list of names or an object of name -> overrides")


def bg_versions(side):
    b = side.get("background")
    if not b:
        return []
    if b is True:
        return [{"name": "bg", "darken": 0.45, "tint": None, "amount": 0.35}]
    if isinstance(b, dict):
        b = [b]
    out = []
    for i, v in enumerate(b):
        out.append({"name": v.get("name", "bg" if i == 0 else f"bg{i + 1}"), "darken": float(v.get("darken", 0.45)),
                    "tint": v.get("tint"), "amount": float(v.get("amount", 0.35))})
    return out


def validate_scenery(spec, col):
    sc = spec["scenery"]
    if not isinstance(sc, dict):
        raise ValueError("'scenery' must be an object")
    for k in sc:
        if k not in SCENERY_KEYS:
            raise ValueError(f"scenery: unknown key '{k}' ({', '.join(SCENERY_KEYS)})")
    scales = sc.get("export_scales", [1, 2, 3])
    if not scales or any(not isinstance(s, int) or not 1 <= s <= 8 for s in scales):
        raise ValueError("scenery.export_scales: whole numbers 1..8, e.g. [1, 2, 3] for 16/32/48 px tiles")
    if sc.get("tile", 16) not in (16,):
        raise ValueError("scenery.tile: the design tile is 16 px; use export_scales for 32 / 48 px")
    if not any(sc.get(k) for k in ("side", "topdown", "sky", "skyline", "foreground", "facades", "props", "items",
                                   "pickups")):
        raise ValueError("scenery: give at least one of side, topdown, sky, skyline, foreground, facades, props, "
                         "items or pickups")
    colours = []
    if sc.get("side"):
        s = sc["side"]
        for n, th in themes_of(s, SIDE_THEMES, "scenery.side"):
            colours += list(th.get("cap") or []) + th["body"] + list(th.get("deco") or []) + list(th.get("glow") or [])
            body_fill(th.get("pattern", "dirt"), [(0, 0, 0, 255)] * 4, 16)(0, 0)
        for v in bg_versions(s):
            if v["tint"]:
                colours.append(v["tint"])
            if not 0 <= v["darken"] <= 0.9:
                raise ValueError("scenery.side.background.darken: 0 .. 0.9")
    if sc.get("topdown"):
        t = sc["topdown"]
        for n, th in themes_of(t, TOP_THEMES, "scenery.topdown"):
            colours += th["body"] + list(th.get("top") or [])
            if th.get("edge", "path") not in ("path", "water", "cliff"):
                raise ValueError(f"scenery.topdown.themes.{n}.edge: path, water or cliff")
        colours += t.get("ground", GROUND)
    for key in ("sky",):
        if sc.get(key):
            if len(sc[key].get("ramp", [])) < 2:
                raise ValueError("scenery.sky.ramp: at least 2 colours, top -> bottom")
            colours += sc[key]["ramp"] + sc[key].get("night_ramp", [])
    if sc.get("skyline"):
        k = sc["skyline"]
        if not 1 <= int(k.get("layers", 3)) <= 5:
            raise ValueError("scenery.skyline.layers: 1..5")
        colours += k.get("ramp", ["p0", "p1", "p2"]) + [k.get("windows", "o1"), k.get("tint", "p2")]
    if sc.get("facades"):
        for m in sc["facades"]:
            if m not in FACADES and not (isinstance(sc["facades"], dict) and isinstance(sc["facades"][m], dict)
                                         and sc["facades"][m].get("wall")):
                raise ValueError(f"scenery.facades: unknown material '{m}' ({', '.join(FACADES)}), or give "
                                 "{\"wall\": [...], \"trim\": [...]}")
    if sc.get("props"):
        for p in sc["props"]:
            kind = p if isinstance(p, str) else p.get("kind")
            if kind not in SIDE_PROPS:
                raise ValueError(f"scenery.props: unknown kind '{kind}' ({', '.join(sorted(SIDE_PROPS))})")
    if sc.get("items"):
        if not isinstance(sc["items"], dict):
            raise ValueError("scenery.items: an object of shape -> [materials], e.g. {\"sword\": [\"iron\", \"gold\"]}")
        for shape, mats in sc["items"].items():
            if shape not in ITEM_SHAPES:
                raise ValueError(f"scenery.items: unknown shape '{shape}' ({', '.join(ITEM_SHAPES)})")
            for m in mats:
                if m not in ITEM_MATERIALS:
                    raise ValueError(f"scenery.items.{shape}: unknown material '{m}' ({', '.join(ITEM_MATERIALS)})")
    if sc.get("pickups"):
        for p in sc["pickups"]:
            if p not in ("coin", "gem"):
                raise ValueError("scenery.pickups: coin and / or gem")
    n = sc.get("night")
    if n:
        nd = dict(NIGHT_DEFAULT, **(n if isinstance(n, dict) else {}))
        colours.append(nd["tint"])
    colours.append(sc.get("outline", "m0"))
    for c in colours:
        col(c)
    return sc


# ============================================================================= living props
# Subtle, slow, cyclic loops so a level never looks frozen: foliage sways 1-2 px at the tips, hanging
# props swing at the bottom, flames flicker, lamps buzz at night and traffic lights cycle.

PROP_MOTIONS = {
    "pine": ("sway", 1), "round_tree": ("sway", 1), "palm": ("sway", 2), "bush": ("sway", 1),
    "flowers": ("sway", 1), "grass_tuft": ("sway", 1), "mushroom": ("sway", 1),
    "vine": ("swing", 1), "chain": ("swing", 1),
    "torch": ("flicker", 0), "lamp": ("buzz", 0), "traffic_light": ("signal", 0),
}


def _row_shift(img, offsets):
    out = Image.new("RGBA", img.size, (0, 0, 0, 0))
    for y, dx in enumerate(offsets):
        row = img.crop((0, y, img.width, y + 1))
        out.alpha_composite(row, (dx, y)) if dx >= 0 else out.alpha_composite(row.crop((-dx, 0, img.width, 1)), (0, y))
    return out


def _sway_offsets(img, amp, hang):
    bb = img.getchannel("A").getbbox()
    if not bb:
        return [[0] * img.height]
    top, bot = bb[1], bb[3] - 1
    span = max(1, bot - top)
    seq = [0, 1, 0, -1] if amp == 1 else [0, 1, 2, 1, 0, -1, -2, -1]
    frames = []
    for a in seq:
        offs = []
        for y in range(img.height):
            w = (y - top) / span if hang else (bot - y) / span          # the free end moves most
            w = max(0.0, min(1.0, w)) ** 1.5
            offs.append(int(round(a * w)))
        frames.append(offs)
    return frames


def _shift_lights(lit, k):
    """Move every lit colour k steps along the lit ramp (sorted by brightness): +1 brighter, -1 dimmer."""
    cols = sorted({c for c in lit.getdata() if c[3]}, key=lambda c: c[0] * 3 + c[1] * 6 + c[2])
    out = lit.copy()
    if not cols:
        return out
    by_rgb = {}
    for c in cols:
        by_rgb.setdefault(c[:3], c)
    rgbs = list(by_rgb)
    px = out.load()
    for y in range(out.height):
        for x in range(out.width):
            c = px[x, y]
            if c[3]:
                i = rgbs.index(c[:3])
                n = rgbs[max(0, min(len(rgbs) - 1, i + k))]
                px[x, y] = n + (c[3],)
    return out


def prop_frames(kind, motion, img, litl, T, col, ol, night, pd, nd):
    """Frames for a living prop (already night-processed like the still piece). Returns (frames, fps)."""
    m, amp = motion

    def finish(base, lit):
        base = _night(base, night, nd, col) if night else base.copy()
        base.alpha_composite(lit)
        return base

    if m in ("sway", "swing"):
        offs = _sway_offsets(img, amp, m == "swing")
        return [finish(_row_shift(img, o), _row_shift(litl, o)) for o in offs], 4 if amp == 1 else 6
    if m == "signal":                                                    # green, amber, red, held like a street
        out = []
        for on, n in ((2, 4), (1, 1), (0, 3)):
            pi, pl = side_prop(kind, T, col, ol, night, dict(pd, on=on))
            out += [finish(pi, pl)] * n
        return out, 1
    if not any(a for a in litl.getchannel("A").getdata()):
        return None, None                                                # nothing lit (a lamp by day)
    lit_mask = litl.getchannel("A").point(lambda a: 255 if a == 255 else 0)
    base = img.copy()
    base.paste((0, 0, 0, 0), mask=lit_mask)                              # the flame is redrawn from the lit layer
    if m == "flicker":
        bb = lit_mask.getbbox()
        tip = litl.crop((0, bb[1], litl.width, bb[1] + 1))
        def lean(dx):
            l2 = litl.copy()
            l2.paste((0, 0, 0, 0), (0, bb[1], l2.width, bb[1] + 1))
            l2.alpha_composite(tip, (dx, bb[1])) if dx >= 0 else l2.alpha_composite(tip.crop((-dx, 0, tip.width, 1)), (0, bb[1]))
            return l2
        seq = [litl, _shift_lights(lean(-1), 1), _shift_lights(litl, -1), lean(1)]
        return [finish(base, l) for l in seq], 8
    # buzz: a lamp that mostly holds and dips once in a while
    seq = [litl, litl, litl, _shift_lights(litl, -1), litl, _shift_lights(litl, -1)]
    return [finish(base, l) for l in seq], 4


# ============================================================================= build (design size)

class Build:
    """Everything at the 16 px design size for one lighting (day or night)."""

    def __init__(self):
        self.tilesets = []   # (set name, [47 tiles], rule kind, meta extra)
        self.pieces = []     # (sprite suffix, image, group, info dict)
        self.items = []      # (sprite suffix, image, shape, material)
        self.sheets = []     # (prefix suffix, {anim: frames}, anims, meta_extra, cell w, cell h)
        self.images = []     # (file suffix, image) one-off images: composites, demos
        self.anims = {}      # piece or layer suffix -> (frames, fps): the living version used by the demo GIF


def _night(img, night, nd, col, lights=None):
    if not night:
        return img
    return night_version(img, nd["darken"], col(nd["tint"]), nd["amount"], lights)


def build_scenery(spec, col, helpers, night=False):
    sc = spec["scenery"]
    T = 16
    ol = col(sc.get("outline", "m0"))
    nd = dict(NIGHT_DEFAULT, **(sc["night"] if isinstance(sc.get("night"), dict) else {}))
    animate = sc.get("animate", True)
    compose, masks = helpers["compose_blob_tile"], helpers["BLOB_MASKS"]
    B = Build()
    side_srcs = {}
    if sc.get("side"):
        s = sc["side"]
        rounds = [("", 0)] + ([("_curves", max(2, T // 4))] if s.get("curves") else [])
        for name, th in themes_of(s, SIDE_THEMES, "side"):
            cap = [col(c) for c in th["cap"]] if th.get("cap") else None
            body = [col(c) for c in th["body"]]
            glow = [col(c) for c in th["glow"]] if th.get("glow") else None
            deco = [col(c) for c in th["deco"]] if th.get("deco") else None
            seed = int(th.get("seed", 1))
            lights = {g[:3]: g for g in glow} if glow else None
            for sfx, rr in rounds:
                src = build_source(T, rr, body_fill(th.get("pattern", "dirt"), body, T, seed, glow),
                                   side_edge(T, cap, ol, body, deco, seed))
                side_srcs[name + sfx] = src
                tiles = [_night(compose(src, T, m), night, nd, col, lights) for m in masks]
                B.tilesets.append((f"side_{name}{sfx}", tiles, {"view": "side", "theme": name, "curves": bool(rr)}))
                for v in bg_versions(s):
                    tint = col(v["tint"]) if v["tint"] else None
                    bt = [depth_tint(t, v["darken"], tint, v["amount"]) for t in tiles]
                    B.tilesets.append((f"side_{name}{sfx}_{v['name']}", bt,
                                       {"view": "side", "theme": name, "curves": bool(rr), "layer": "background",
                                        "background": {"depth": 0.3, "role": "layer"}}))
            if s.get("platforms", True):
                for w in ("left", "mid", "right", "single"):
                    B.pieces.append((f"platform_{name}_{w}", _night(platform_piece(T, w, th, col, ol), night, nd, col,
                                                                    lights), "platforms", {"set": name, "part": w}))
                for w in ("top", "mid", "bottom"):
                    B.pieces.append((f"pillar_{name}_{w}", _night(pillar_piece(T, w, th, col, ol), night, nd, col),
                                     "platforms", {"set": name, "part": f"pillar_{w}"}))
            if s.get("far", True):
                ft = far_tile(2 * T, th, col, float(s.get("far_darken", 0.55)), s.get("far_tint"), seed)
                ft = _night(ft, night, nd, col)
                B.sheets.append((f"far_{name}", {"layer": [ft]}, {"layer": {"frames": 1, "fps": 1, "loop": False}},
                                 {"background": {"depth": 0.8, "role": "layer", "seamless": True},
                                  "scenery": {"part": "far_tile", "theme": name}}, 2 * T, 2 * T))
        if s.get("platforms", True):
            B.pieces.append(("bridge", _night(bridge_piece(T, col, ol), night, nd, col), "platforms",
                             {"set": "bridge", "part": "bridge"}))
    if sc.get("topdown"):
        t = sc["topdown"]
        ground = [col(c) for c in t.get("ground", GROUND)]
        gfill = body_fill("grass", ground, T, 5, ground)
        gtile = Image.new("RGBA", (T, T))
        for y in range(T):
            for x in range(T):
                gtile.putpixel((x, y), gfill(x, y))
        gtile = _night(gtile, night, nd, col)
        B.pieces.append(("ground_grass", gtile, "ground", {"set": "grass", "part": "ground"}))
        rounds = [("", 0)] + ([("_curves", max(2, T // 4))] if t.get("curves") else [])
        for name, th in themes_of(t, TOP_THEMES, "topdown"):
            body = [col(c) for c in th["body"]]
            top = [col(c) for c in th["top"]] if th.get("top") else None
            seed = int(th.get("seed", 1))
            for sfx, rr in rounds:
                src = build_source(T, rr, body_fill(th.get("pattern", "dirt"), body, T, seed, top),
                                   top_edge(T, th.get("edge", "path"), body, ol, ground, top, seed))
                tiles = []
                for m in masks:
                    tl = gtile.copy()
                    tl.alpha_composite(_night(compose(src, T, m), night, nd, col))
                    tiles.append(tl)
                B.tilesets.append((f"top_{name}{sfx}", tiles, {"view": "top", "theme": name, "curves": bool(rr),
                                                                "over": "ground_grass"}))
    if sc.get("sky"):
        k = sc["sky"]
        ramp = k.get("night_ramp") if night and k.get("night_ramp") else k["ramp"]
        img = sky_strip([col(c) for c in ramp], int(k.get("height", 128)), int(k.get("width", 16)))
        if night and not k.get("night_ramp"):
            img = _night(img, night, nd, col)
        B.sheets.append(("sky", {"layer": [img]}, {"layer": {"frames": 1, "fps": 1, "loop": False}},
                         {"background": {"depth": 1.0, "role": "sky", "seamless": True},
                          "scenery": {"part": "sky"}}, img.width, img.height))
    if sc.get("skyline"):
        k = sc["skyline"]
        n = int(k.get("layers", 3))
        w, h = int(k.get("width", 256)), int(k.get("height", 96))
        ramp = [col(c) for c in k.get("ramp", ["p0", "p1", "p2"])]
        tint = col(k.get("tint", "p2"))
        win, lit = col(k.get("windows", "o1")), col("o2")
        layers = []
        for i in range(n):
            depth = 0.9 - 0.5 * i / max(1, n - 1) if n > 1 else 0.6
            near = 1 - (depth - 0.4) / 0.5
            body = [_mix(c, tint, 0.55 * (1 - near)) for c in (ramp[0], ramp[1], ramp[min(2, len(ramp) - 1)])]
            seed = int(k.get("seed", 3)) + i * 17
            pieces = skyline_pieces(int(k.get("pieces", 6)), h, near, seed, body)
            living = bool(night and animate and near > 0.3)
            nfr = 4 if living else 1
            fr = skyline_layer(w, h, near, seed, body,
                               windows=(lit if night else _mix(win, body[1], 0.5)) if near > 0.3 else None,
                               lit=lit if night else None, pieces=pieces, frames=nfr)
            fr = fr if nfr > 1 else [fr]
            if night:
                fr = [night_version(f, nd["darken"] * 0.6, col(nd["tint"]), nd["amount"] * 0.6, {lit[:3]: lit})
                      for f in fr]
            img = fr[0]
            layers.append((depth, img))
            B.anims[f"skyline{i + 1}"] = (fr, 2)
            B.sheets.append((f"skyline{i + 1}", {"layer": fr}, {"layer": {"frames": nfr, "fps": 2, "loop": nfr > 1}},
                             {"background": {"depth": round(depth, 2), "role": "layer", "seamless": True},
                              "scenery": {"part": "skyline", "layer": i + 1, "pieces": len(pieces)}}, w, h))
            for j, (bimg, _, _) in enumerate(pieces):                    # each building as its own piece
                pw, ph = -(-bimg.width // T) * T, -(-bimg.height // T) * T
                canvas = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
                canvas.alpha_composite(bimg, ((pw - bimg.width) // 2, ph - bimg.height))
                if night:
                    canvas = night_version(canvas, nd["darken"] * 0.6, col(nd["tint"]), nd["amount"] * 0.6)
                B.pieces.append((f"skyline{i + 1}_building{j + 1}", canvas, "skyline",
                                 {"set": f"skyline{i + 1}", "part": "building", "depth": round(depth, 2)}))
        comp = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        if sc.get("sky"):
            k2 = sc["sky"]
            ramp2 = k2.get("night_ramp") if night and k2.get("night_ramp") else k2["ramp"]
            skyimg = sky_strip([col(c) for c in ramp2], h, w)
            comp.alpha_composite(_night(skyimg, night and not k2.get("night_ramp"), nd, col))
        for _, img in layers:
            comp.alpha_composite(img)
        B.images.append(("skyline_composite", comp))
    if sc.get("foreground"):
        fg = sc["foreground"]
        w, h = int(fg.get("width", 256)), int(fg.get("height", 48))
        c0 = col(fg.get("color", "ink"))
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        P = si.Pen(img)
        for x in range(w):
            yy = h - 10 - int(4 * math.sin(2 * math.pi * x / w * 3) + 3 * math.sin(2 * math.pi * x / w * 7))
            P.v(x, yy, h - 1, c0)
            if _hash(7, x) % 3 == 0:
                P.v(x, yy - 1 - _hash(9, x) % 5, yy, c0)
        B.sheets.append(("foreground", {"layer": [img]}, {"layer": {"frames": 1, "fps": 1, "loop": False}},
                         {"background": {"depth": -0.4, "role": "foreground", "seamless": True},
                          "scenery": {"part": "foreground"}}, w, h))
    if sc.get("facades"):
        f = sc["facades"]
        mats = f.items() if isinstance(f, dict) else [(m, {}) for m in f]
        for m, over in mats:
            for piece in FACADE_PIECES:
                img, litl = facade_piece(m, piece, T, col, ol, night, over or None)
                if night:
                    img = _night(img, night, nd, col)
                    img.alpha_composite(litl)
                B.pieces.append((f"facade_{m}_{piece}", img, "facades", {"set": m, "part": piece}))
    if sc.get("props"):
        for p in sc["props"]:
            pd = {"kind": p} if isinstance(p, str) else dict(p)
            kind = pd["kind"]
            pid = pd.get("id", kind)
            img, litl = side_prop(kind, T, col, ol, night, pd)
            motion = PROP_MOTIONS.get(kind) if animate and pd.get("animate", True) else None
            frames, fps = (prop_frames(kind, motion, img, litl, T, col, ol, night, pd, nd) if motion
                           else (None, None))
            if night:
                img = _night(img, night, nd, col)
                img.alpha_composite(litl)
            place = "ceiling" if SIDE_PROPS[kind][2] == "hanging" else "ground"
            B.pieces.append((f"prop_{pid}", img, "props", {"set": SIDE_PROPS[kind][2], "kind": kind, "place": place}))
            if frames and len(frames) > 1:
                B.anims[f"prop_{pid}"] = (frames, fps)
                B.sheets.append((f"prop_{pid}", {motion[0]: frames},
                                 {motion[0]: {"frames": len(frames), "fps": fps, "loop": True}},
                                 {"scenery": {"part": "prop", "kind": kind, "motion": motion[0]},
                                  "unity": {"pivot": _pivot("props", {"place": place})}}, img.width, img.height))
    if sc.get("items"):
        for shape, mats in sc["items"].items():
            for m in mats:
                B.items.append((f"{shape}_{m}", _night(item_icon(shape, m, col, ol), night, nd, col), shape, m))
    if sc.get("pickups"):
        rendered, anims = {}, {}
        for p in sc["pickups"]:
            fr = coin_frames(8, col) if p == "coin" else gem_frames(8, col)
            rendered[p] = [_night(x, night, nd, col) for x in fr]
            anims[p] = {"frames": 8, "fps": 10, "loop": True}
        B.sheets.append(("pickups", rendered, anims, {"scenery": {"part": "pickups"}}, 16, 16))
    return B, side_srcs


# ============================================================================= demo scenes

SIDE_DEMO = [
    "....................",
    "....................",
    "....................",
    "............LMR.....",
    "....................",
    "......##............",
    "......##.......###..",
    "###...##..===.#####.",
    "####..##......######",
    "####################",
]
TOP_DEMO = [
    "..............",
    ".AAAA....WWW..",
    ".AAAAA..WWWWW.",
    ".AA.AA..WWWWW.",
    ".AAAAA...WWW..",
    "..AAA.........",
    "......PPPPP...",
    "......PPPPP...",
    "..............",
]


def _blob_at(grid, x, y, ch, reduce, floor=True):
    gh, gw = len(grid), len(grid[0])
    cell = lambda X, Y: grid[Y][X] if 0 <= X < gw and 0 <= Y < gh else (ch if floor and Y >= gh else ".")
    m = 0
    for _, bit, (dx, dy) in si.BLOB_DIRS:
        if cell(x + dx, y - dy) == ch:
            m |= bit
    return reduce(m)


def side_demo(B, helpers, theme, sky_img=None, far=None, layers=(), t=None):
    """A small platformer scene: sky, skyline / far layer, the first theme's blocks, platforms, a bridge and props.
    With a time `t` (seconds) the living pieces in B.anims (props, skyline layers) show their frame at t."""
    def at(key, still):
        if t is None or key not in B.anims:
            return still
        fr, fps = B.anims[key]
        return fr[int(t * fps) % len(fr)]
    T = 16
    masks, reduce = list(helpers["BLOB_MASKS"]), helpers["reduce_mask"]
    gh, gw = len(SIDE_DEMO), len(SIDE_DEMO[0])
    img = Image.new("RGBA", (gw * T, gh * T), (0, 0, 0, 0))
    if sky_img is not None:
        sk = sky_img.resize((sky_img.width, gh * T), Image.NEAREST)
        for x in range(0, gw * T, sk.width):
            img.alpha_composite(sk, (x, 0))
    for i, li in enumerate(layers):
        li = at(f"skyline{i + 1}", li)
        for x in range(0, gw * T, li.width):
            img.alpha_composite(li, (x, gh * T - li.height - T))
    if far is not None and sky_img is None and not layers:
        for y in range(0, gh * T, far.height):
            for x in range(0, gw * T, far.width):
                img.alpha_composite(far, (x, y))
    tiles = dict((n, t) for n, t, _ in B.tilesets)
    bg = next((t for n, t, m in B.tilesets if m.get("theme") == theme and m.get("layer") == "background"), None)
    fg = tiles.get(f"side_{theme}_curves") or tiles.get(f"side_{theme}")
    if bg:                                                                # a background-layer hill behind
        hill = ["...####...", "..######..", ".########."]
        for yy, row in enumerate(hill):
            for xx, ch in enumerate(row):
                if ch == "#":
                    m = _blob_at([r.ljust(gw, ".") for r in hill], xx, yy, "#", reduce)
                    img.alpha_composite(bg[masks.index(m)], ((xx + 4) * T, (gh - 4 + yy) * T))
    pieces = {p[0]: p[1] for p in B.pieces}
    for y in range(gh):
        for x in range(gw):
            ch = SIDE_DEMO[y][x]
            if ch == "#" and fg:
                img.alpha_composite(fg[masks.index(_blob_at(SIDE_DEMO, x, y, "#", reduce))], (x * T, y * T))
            elif ch in "LMR" and f"platform_{theme}_left" in pieces:
                img.alpha_composite(pieces[f"platform_{theme}_" + {"L": "left", "M": "mid", "R": "right"}[ch]],
                                    (x * T, y * T))
            elif ch == "=" and "bridge" in pieces:
                img.alpha_composite(pieces["bridge"], (x * T, y * T - T // 2))
    spots = [(1, 7), (3, 8), (15, 6), (17, 6), (19, 6), (13, 3), (7, 5)]
    props = [p for p in B.pieces if p[2] == "props" and p[3]["place"] == "ground"][:len(spots)]
    for (sx, sy), (sfx, pim, _, _) in zip(spots, props):
        pim = at(sfx, pim)
        if sx * T + pim.width <= img.width:
            img.alpha_composite(pim, (sx * T, sy * T - pim.height))
    return img


def top_demo(B, helpers):
    T = 16
    masks, reduce = list(helpers["BLOB_MASKS"]), helpers["reduce_mask"]
    sets = [(n, t) for n, t, m in B.tilesets if m.get("view") == "top"]
    if not sets:
        return None
    pick = {}
    for ch, want in (("A", 0), ("W", 1), ("P", 2)):
        cands = [s for s in sets if not s[0].endswith("_curves")]
        cur = [s for s in sets if s[0].endswith("_curves")]
        pool = (cur if ch == "W" and cur else cands) or sets
        pick[ch] = pool[min(want, len(pool) - 1)][1]
    ground = next(p[1] for p in B.pieces if p[0] == "ground_grass")
    gh, gw = len(TOP_DEMO), len(TOP_DEMO[0])
    img = Image.new("RGBA", (gw * T, gh * T))
    for y in range(gh):
        for x in range(gw):
            ch = TOP_DEMO[y][x]
            if ch in pick:
                m = _blob_at([''.join(c if c == ch else "." for c in r) for r in TOP_DEMO], x, y, ch, reduce, False)
                img.paste(pick[ch][masks.index(m)], (x * T, y * T))
            else:
                img.paste(ground, (x * T, y * T))
    return img


# ============================================================================= render

def _up(img, k):
    return img if k == 1 else img.resize((img.width * k, img.height * k), Image.NEAREST)


def _write_blob(out_dir, setpre, tiles, k, helpers, extra):
    T = tiles[0].width
    TS = T * k
    masks = list(helpers["BLOB_MASKS"])
    cols = 8
    rows = math.ceil(len(tiles) / cols)
    sheet = Image.new("RGBA", (cols * TS, rows * TS), (0, 0, 0, 0))
    meta_tiles = []
    for j, (m, t) in enumerate(zip(masks, tiles)):
        x, y = (j % cols) * TS, (j // cols) * TS
        sheet.paste(_up(t, k), (x, y))
        meta_tiles.append({"index": j, "mask": m, "variant": 0, "x": x, "y": y, "w": TS, "h": TS})
    png = os.path.join(out_dir, f"{setpre}_tileset.png")
    sheet.save(png)
    names = [f"{setpre}_tile_{j:02d}_m{m}" for j, m in enumerate(masks)]
    meta = {"app": "SpriteForge", "version": helpers["VERSION"], "image": f"{setpre}_tileset.png",
            "size": {"w": sheet.width, "h": sheet.height}, "tile": {"w": TS, "h": TS}, "columns": cols,
            "count": len(meta_tiles),
            "bitmask": "8-neighbour blob: N=1 NE=2 E=4 SE=8 S=16 SW=32 W=64 NW=128; "
                       "corner bits only count when both adjacent edges are set",
            "lookup": {str(m): masks.index(helpers["reduce_mask"](m)) for m in range(256)}, "variants": 1,
            "unity": {"ppu": TS}, "rule_tiles": [si.blob_rule_tile(setpre, names, masks)], "scenery": extra}
    with open(os.path.join(out_dir, f"{setpre}_tileset.json"), "w", encoding="utf-8") as f:
        json.dump({"tiles": meta_tiles, "meta": meta}, f, indent=2)
    return png


def pack_pieces(pieces, cols):
    order = [(p[0], p[1].width // 16, p[1].height // 16, p[2]) for p in pieces]
    pos, rows = si.shelf_pack(order, cols)
    atlas = Image.new("RGBA", (cols * 16, max(1, rows) * 16), (0, 0, 0, 0))
    for p in pieces:
        tx, ty = pos[p[0]]
        atlas.alpha_composite(p[1], (tx * 16, ty * 16))
    return atlas, pos


def items_grid(items):
    shapes = []
    for _, _, shape, _ in items:
        if shape not in shapes:
            shapes.append(shape)
    cols = max(sum(1 for it in items if it[2] == s) for s in shapes)
    pos = {}
    img = Image.new("RGBA", (cols * 16, len(shapes) * 16), (0, 0, 0, 0))
    for r, s in enumerate(shapes):
        row = [it for it in items if it[2] == s]
        for c, it in enumerate(row):
            pos[it[0]] = (c, r)
            img.alpha_composite(it[1], (c * 16, r * 16))
    return img, pos


def _pivot(group, info):
    if group == "props":
        return [0.5, 1.0] if info.get("place") == "ceiling" else [0.5, 0.0]
    return [0.5, 0.5]


def render_scenery(spec, col, out_dir, zoom, helpers):
    sc = spec["scenery"]
    name = spec["name"]
    scales = list(sc.get("export_scales", [1, 2, 3]))
    cols = int(sc.get("columns", 16))
    lightings = [("", False)] + ([("_night", True)] if sc.get("night") else [])
    out = {"out_dir": out_dir, "atlas": [], "items": [], "tilesets": [], "sheets": [], "images": [], "demos": [],
           "sizes": [T * 16 for T in scales]}
    previews = []
    first_side = None
    if sc.get("side"):
        first_side = themes_of(sc["side"], SIDE_THEMES, "side")[0][0]
    for lsfx, night in lightings:
        B, _ = build_scenery(spec, col, helpers, night)
        atlas, apos = pack_pieces(B.pieces, cols) if B.pieces else (None, {})
        items_img, ipos = items_grid(B.items) if B.items else (None, {})
        demos = []
        if first_side:
            sky = next((s[1]["layer"][0] for s in B.sheets if s[0] == "sky"), None)
            layers = [s[1]["layer"][0] for s in B.sheets if s[0].startswith("skyline")]
            far = next((s[1]["layer"][0] for s in B.sheets if s[0] == f"far_{first_side}"), None)
            demos.append(("side_demo", side_demo(B, helpers, first_side, sky, far, layers[:2])))
            if B.anims and sc.get("animate", True):                      # the living scene, 4 s at 8 fps
                living = [side_demo(B, helpers, first_side, sky, far, layers[:2], t=i / 8) for i in range(32)]
                gp = os.path.join(out_dir, f"{name}{lsfx}_side_demo.gif")
                z = max(1, min(zoom, 3))
                living[0].resize((living[0].width * z, living[0].height * z), Image.NEAREST).save(
                    gp, save_all=True, loop=0, duration=125, disposal=2,
                    append_images=[f.resize((f.width * z, f.height * z), Image.NEAREST) for f in living[1:]])
                out.setdefault("gifs", []).append(gp)
        td = top_demo(B, helpers)
        if td is not None:
            demos.append(("top_demo", td))
        for k in scales:
            TS = 16 * k
            pre = f"{name}_{TS}{lsfx}"
            for setname, tiles, extra in B.tilesets:
                out["tilesets"].append(_write_blob(out_dir, f"{pre}_{setname}", tiles, k, helpers,
                                                   dict(extra, lighting="night" if night else "day")))
            if atlas is not None:
                sprites = []
                for sfx, im, group, info in B.pieces:
                    tx, ty = apos[sfx]
                    sprites.append(dict({"name": f"{pre}_{sfx}", "x": tx * TS, "y": ty * TS, "w": im.width * k,
                                         "h": im.height * k, "pivot": _pivot(group, info), "group": group}, **info))
                png = os.path.join(out_dir, f"{pre}_atlas.png")
                _up(atlas, k).save(png)
                if helpers.get("normal_map") is not None:  # lit 2D: ground pieces stay seamless, props are bevelled
                    sfgame.normal_atlas(atlas.size, [(im, (apos[sfx][0] * 16, apos[sfx][1] * 16),
                                                      group in ("ground", "platforms", "facades"))
                                                     for sfx, im, group, _ in B.pieces], helpers["normal_map"], k).save(
                        os.path.join(out_dir, f"{pre}_atlas_normal.png"))
                with open(os.path.join(out_dir, f"{pre}_atlas.json"), "w", encoding="utf-8") as f:
                    json.dump({"sprites": sprites, "meta": {
                        "app": "SpriteForge", "version": helpers["VERSION"], "kind": "scenery_atlas",
                        "image": f"{pre}_atlas.png", "size": {"w": atlas.width * k, "h": atlas.height * k},
                        "tile": {"w": TS, "h": TS}, "design_tile": 16, "scale": k, "unity": {"ppu": TS},
                        "lighting": "night" if night else "day"}}, f, indent=2)
                out["atlas"].append(png)
            if items_img is not None:
                sprites = []
                for sfx, im, shape, mat in B.items:
                    c, r = ipos[sfx]
                    sprites.append({"name": f"{pre}_item_{sfx}", "x": c * TS, "y": r * TS, "w": TS, "h": TS,
                                    "pivot": [0.5, 0.5], "group": "item", "shape": shape, "material": mat})
                png = os.path.join(out_dir, f"{pre}_items_atlas.png")
                _up(items_img, k).save(png)
                with open(os.path.join(out_dir, f"{pre}_items_atlas.json"), "w", encoding="utf-8") as f:
                    json.dump({"sprites": sprites, "meta": {
                        "app": "SpriteForge", "version": helpers["VERSION"], "kind": "item_atlas",
                        "image": f"{pre}_items_atlas.png", "size": {"w": items_img.width * k, "h": items_img.height * k},
                        "tile": {"w": TS, "h": TS}, "design_tile": 16, "scale": k, "unity": {"ppu": TS},
                        "lighting": "night" if night else "day"}}, f, indent=2)
                out["items"].append(png)
            for sfx, rendered, anims, meta_extra, W, H in B.sheets:
                up = {a: [_up(f, k) for f in fr] for a, fr in rendered.items()}
                png, _ = helpers["write_sheet"](f"{pre}_{sfx}", up, anims, out_dir, W * k, H * k,
                                                dict(meta_extra, unity=dict(meta_extra.get("unity", {}), ppu=TS),
                                                     lighting="night" if night else "day"))
                out["sheets"].append(png)
                if len(up.get("layer", [])) > 1:                         # a living layer keeps its still PNG too
                    up["layer"][0].save(os.path.join(out_dir, f"{pre}_{sfx}_layer.png"))
            for sfx, im in B.images:
                p = os.path.join(out_dir, f"{pre}_{sfx}.png")
                _up(im, k).save(p)
                out["images"].append(p)
            for sfx, im in demos:
                p = os.path.join(out_dir, f"{pre}_{sfx}.png")
                _up(im, k).save(p)
                out["demos"].append(p)
        label = "night" if night else "day"
        for sfx, im in demos:
            previews.append((f"{sfx.replace('_', ' ')} ({label})", im))
        if not night:
            if atlas is not None:
                previews.append((f"atlas: {len(B.pieces)} sprites (platforms, facades, props)", atlas))
            if items_img is not None:
                previews.append((f"items: {len(B.items)} icons, one row per shape", items_img))
            sets = [t for t in B.tilesets]
            if sets:
                strip = Image.new("RGBA", (min(len(sets), 8) * 16 * 4, math.ceil(len(sets) / 8) * 16 * 4))
                show = [masks_i for masks_i in (0, 5, 46, 20)]
                for i, (_, tiles, _) in enumerate(sets):
                    x0, y0 = (i % 8) * 64, (i // 8) * 64
                    for j, ti in enumerate(show):
                        strip.alpha_composite(tiles[min(ti, len(tiles) - 1)], (x0 + (j % 2) * 16 + 8, y0 + (j // 2) * 16 + 8))
                previews.append((f"{len(sets)} autotile sets (47 tiles each, Rule Tiles in the JSON)", strip))
            sheets_strip = [s for s in B.sheets if s[0] == "pickups"]
            if sheets_strip:
                fr = [f for a in sheets_strip[0][1].values() for f in a]
                st = Image.new("RGBA", (16 * 8, 16 * math.ceil(len(fr) / 8)), (0, 0, 0, 0))
                for i, f in enumerate(fr):
                    st.alpha_composite(f, ((i % 8) * 16, (i // 8) * 16))
                previews.append(("pickups (8-frame loops)", st))
    z = max(1, min(zoom, 3))
    gap, label = 6, 14
    parts = [(t, im.resize((im.width * z, im.height * z), Image.NEAREST)) for t, im in previews]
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
    pp = os.path.join(out_dir, f"{name}_preview.png")
    prev.save(pp)
    out["preview"] = pp
    out["sheet"] = (out["atlas"] or out["tilesets"] or out["sheets"] or out["items"])[0]
    return out
