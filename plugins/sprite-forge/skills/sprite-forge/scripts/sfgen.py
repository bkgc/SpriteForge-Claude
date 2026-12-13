"""SpriteForge material generators: hand-painted-looking pixel art from a few parameters.

Every generator is deterministic (same `seed` -> same pixels), takes its colours as ramps ordered
dark -> light, and lights everything from one direction (`light`, default top-left) so props drawn
separately still match. They are shape types in a spec:

  foliage   clustered leaf clumps (tree crowns, bushes, hedges)
  tree      trunk + roots + foliage crown (round, pine or bush) + soft ground shadow
  rock      faceted boulder / stone with crease lines, ambient occlusion and a highlight
  masonry   bricks, blocks, flagstones, cobbles, planks, roof shingles inside a box
  decor     grass tufts, tiny flowers, pebbles, sparkles scattered with even spacing
  window    framed window with mullions and a glass glint
  door      plank door with frame, hinges and knob
  water     pond / pool / river with bank shadow, foam and ripples (phase for animation)
  fence     picket, rail or low stone fence runs
  crops     tilled furrows with sprouts, cabbages, wheat, carrots, pumpkins or flowers
  building  3/4 house: roof, chimney, plank / block / timber walls, windows, door, footing
  prop      barrel, crate, pot, sack, lamp, sign, stump, well
"""
from __future__ import annotations

import math
import random

from PIL import Image, ImageDraw

LIGHT = {"tl": (-1, -1), "t": (0, -1), "tr": (1, -1), "l": (-1, 0), "r": (1, 0)}


def _light(s):
    lx, ly = LIGHT.get(s.get("light", "tl"), (-1, -1))
    n = math.hypot(lx, ly) or 1
    return lx / n, ly / n


def _ramp(s, col, key="ramp", min_len=3):
    r = [col(k) for k in s[key]]
    if len(r) < min_len:
        raise ValueError(f"'{key}' needs at least {min_len} colours (dark -> light)")
    return r


def _disc(px, W, H, cx, cy, r, c):
    r2 = r * r
    for y in range(int(math.floor(cy - r)), int(math.ceil(cy + r)) + 1):
        for x in range(int(math.floor(cx - r)), int(math.ceil(cx + r)) + 1):
            if (x - cx) ** 2 + (y - cy) ** 2 <= r2 and 0 <= x < W and 0 <= y < H:
                px[x, y] = c


def _edge_outline(layer, c, sides="all"):
    """Paint the silhouette edge of `layer` (pixels touching transparency) with colour c."""
    W, H = layer.size
    px = layer.load()
    a = [[px[x, y][3] > 0 for x in range(W)] for y in range(H)]
    edge = []
    for y in range(H):
        for x in range(W):
            if not a[y][x]:
                continue
            nb = ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1))
            if sides == "bottom":
                nb = ((x, y + 1), (x + 1, y))
            for X, Y in nb:
                if not (0 <= X < W and 0 <= Y < H) or not a[Y][X]:
                    edge.append((x, y))
                    break
    for x, y in edge:
        px[x, y] = c


def _lobed_radius(rnd, r, lobes=6, jitter=0.12):
    phases = [(k, rnd.random() * 2 * math.pi, rnd.uniform(0.5, 1)) for k in range(2, 2 + lobes)]
    tot = sum(a for _, _, a in phases)
    return lambda ang: r * (1 + jitter * sum(a * math.sin(k * ang + p) for k, p, a in phases) / tot)


# ----------------------------------------------------------------------------- foliage / trees

def foliage(img, s, col):
    """Leafy mass made of overlapping round clumps. Each clump has a dark rim on the shadow side, a body
    tone that depends on where it sits relative to the light, and a small highlight on lit clumps.
    Lower clumps are drawn last so they overlap the ones behind them, like real foliage seen from the
    front/top. The silhouette edge gets the darkest ramp colour."""
    W, H = img.size
    cx, cy = s["center"]
    r = float(s["r"])
    sq = float(s.get("squash", 0.85))
    ramp = _ramp(s, col)
    n = len(ramp)
    lx, ly = _light(s)
    rnd = random.Random(s.get("seed", 1))
    cr = float(s.get("clump", max(2.0, r / 3.6)))
    R = _lobed_radius(rnd, r, 5, float(s.get("jitter", 0.14)))
    pts = []
    step = cr * float(s.get("density", 1.05))
    yy = cy - r * sq
    while yy <= cy + r * sq:
        xx = cx - r
        while xx <= cx + r:
            px_, py_ = xx + rnd.uniform(-step / 3, step / 3), yy + rnd.uniform(-step / 3, step / 3)
            dx, dy = px_ - cx, (py_ - cy) / sq
            if math.hypot(dx, dy) <= R(math.atan2(dy, dx)) - cr * 0.55:
                pts.append((px_, py_))
            xx += step
        yy += step * 0.9
    k = max(8, int(2 * math.pi * r / (cr * 1.3)))
    for i in range(k):  # bumpy rim
        ang = 2 * math.pi * i / k + rnd.uniform(-0.1, 0.1)
        rr = R(ang) - cr * 0.65
        pts.append((cx + math.cos(ang) * rr, cy + math.sin(ang) * rr * sq))
    pts.sort(key=lambda p: p[1] + rnd.uniform(-0.6, 0.6))
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    lp = layer.load()
    for x, y in pts:
        proj = -((x - cx) * lx + (y - cy) / sq * ly) / r          # 1 = facing the light
        t = 0.48 + 0.55 * proj + rnd.uniform(-0.07, 0.07)
        b = max(1, min(n - 2, 1 + int(round(t * (n - 3)))))
        rr = cr * rnd.uniform(0.85, 1.15)
        _disc(lp, W, H, x, y, rr, ramp[b - 1])
        _disc(lp, W, H, x + lx * 0.9, y + ly * 0.9, rr - 0.9, ramp[b])
        if t > 0.7:
            _disc(lp, W, H, x + lx * rr * 0.5, y + ly * rr * 0.5, max(0.7, rr * 0.28), ramp[b + 1])
    # leaf specks on the lit side
    for _ in range(int(s.get("specks", r))):
        ang = rnd.uniform(0, 2 * math.pi)
        d = rnd.uniform(0, r * 0.85)
        x, y = int(cx + math.cos(ang) * d), int(cy + math.sin(ang) * d * sq)
        if 0 <= x < W and 0 <= y < H and lp[x, y][3] and -((x - cx) * lx + (y - cy) * ly) > r * 0.1:
            lp[x, y] = ramp[-1]
    _edge_outline(layer, col(s["outline"]) if s.get("outline") else ramp[0])
    img.alpha_composite(layer)


def tree(img, s, col):
    """Tree prop: soft ground shadow, trunk with flared roots and bark shading, and a foliage crown.
    kind: round (default), pine (stacked tiers), bush (crown on the ground, no trunk)."""
    W, H = img.size
    x, y = s["base"]
    kind = s.get("kind", "round")
    r = float(s.get("r", 10))
    height = float(s.get("height", r * 1.0))
    lx, ly = _light(s)
    rnd = random.Random(s.get("seed", 1))
    leaves = s["leaves"]
    if s.get("shadow"):
        sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(sh)
        sw = r * (1.1 if kind != "pine" else 0.8)
        ox = -lx * r * 0.35
        d.ellipse([x - sw + ox, y - sw * 0.32, x + sw + ox, y + sw * 0.32], fill=col(s["shadow"]))
        img.alpha_composite(sh)
    if kind != "bush":
        tr = _ramp(s, col, "trunk")
        px = img.load()
        tw = int(s.get("trunk_width", max(2, round(r / 4))))
        top = int(y - height)
        for yy in range(top, int(y) + 1):
            flare = 1 if yy >= y - 1 else 0
            w = tw + 2 * flare
            x0 = int(round(x - w / 2))
            for i in range(w):
                xx = x0 + i
                if not (0 <= xx < W and 0 <= yy < H):
                    continue
                c = tr[1]
                if i == 0:
                    c = tr[2] if lx < 0 else tr[0]
                elif i == w - 1:
                    c = tr[0] if lx < 0 else tr[2]
                if i not in (0, w - 1) and rnd.random() < 0.18:
                    c = tr[0]
                px[xx, yy] = c
            for xx in (x0 - 1, x0 + w):  # dark outline at the trunk sides
                if 0 <= xx < W and 0 <= yy < H and px[xx, yy][3] == 0:
                    px[xx, yy] = tr[0]
    lv = dict(s, ramp=leaves)
    if kind == "pine":
        _pine(img, x, y - height, r, int(s.get("tiers", 4)), _ramp(lv, col), lx, rnd)
    elif kind == "bush":
        foliage(img, dict(lv, center=[x, y - r * 0.75], r=r, squash=float(s.get("squash", 0.75))), col)
    else:
        foliage(img, dict(lv, center=[x, y - height - r * float(s.get("squash", 0.85)) * 0.75], r=r,
                          squash=float(s.get("squash", 0.85))), col)


def _pine(img, x, base, r, tiers, ramp, lx, rnd):
    """Conifer: stacked triangular tiers with jagged hems, lit on one side, each tier casting a dark
    band on the one below."""
    W, H = img.size
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    px = layer.load()
    n = len(ramp)
    tier_h = r * 1.05
    total = tier_h * (tiers * 0.62 + 0.38)
    top = base - total
    for t in range(tiers):  # bottom tier first; upper tiers overlap
        f = 1 - t / (tiers + 0.6)
        hw_max = r * f
        y_bot = base - t * tier_h * 0.62
        y_top = y_bot - tier_h * f * 1.05
        for yy in range(int(y_top), int(y_bot) + 1):
            k = (yy - y_top) / max(1, y_bot - y_top)
            hw = hw_max * k
            for xx in range(int(round(x - hw)), int(round(x + hw)) + 1):
                jag = (xx * 7 + t * 3) % 4 == 0
                if yy >= y_bot - (1 if jag else 0) and abs(xx - x) > 1:
                    continue  # jagged hem
                if not (0 <= xx < W and 0 <= yy < H):
                    continue
                side = (xx - x) / max(1.0, hw)  # -1 left .. 1 right
                lit = -side * (1 if lx < 0 else -1)
                v = 0.5 + 0.4 * lit - 0.25 * (1 - k) * 0 + rnd.uniform(-0.05, 0.05)
                if yy >= y_bot - 2:
                    v -= 0.3  # shadow under the hem of the tier above
                idx = max(1, min(n - 1, int(round(v * (n - 1)))))
                px[xx, yy] = ramp[idx]
        for _ in range(int(hw_max)):  # needle highlights on the lit side
            xx = int(x - (1 if lx < 0 else -1) * rnd.uniform(1, hw_max * 0.7))
            yy = int(rnd.uniform(y_top + 2, y_bot - 2))
            if 0 <= xx < W and 0 <= yy < H and px[xx, yy][3]:
                px[xx, yy] = ramp[-1]
    _edge_outline(layer, ramp[0])
    img.alpha_composite(layer)


def ground(img, s, col):
    """Ground fill with soft, large patches (not noise): 2-4 tones from `ramp` laid out by smooth value
    noise, with an ordered-dither seam between tones so the patches read as painted variation."""
    W, H = img.size
    x0, y0, x1, y1 = s.get("box", [0, 0, W - 1, H - 1])
    ramp = [col(k) for k in s["ramp"]]
    rnd = random.Random(s.get("seed", 1))
    cell = float(s.get("patch", 24))
    gw, gh = int((x1 - x0) / cell) + 3, int((y1 - y0) / cell) + 3
    grid = [[rnd.random() for _ in range(gw)] for _ in range(gh)]
    bayer = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]
    base = int(s.get("base", len(ramp) // 2))
    px = img.load()
    for y in range(max(0, y0), min(H, y1 + 1)):
        for x in range(max(0, x0), min(W, x1 + 1)):
            fx, fy = (x - x0) / cell, (y - y0) / cell
            ix, iy = int(fx), int(fy)
            tx, ty = fx - ix, fy - iy
            tx, ty = tx * tx * (3 - 2 * tx), ty * ty * (3 - 2 * ty)
            a = grid[iy][ix] * (1 - tx) + grid[iy][ix + 1] * tx
            b = grid[iy + 1][ix] * (1 - tx) + grid[iy + 1][ix + 1] * tx
            v = a * (1 - ty) + b * ty
            v += (bayer[y % 4][x % 4] / 16 - 0.5) * float(s.get("dither", 0.12))
            k = base + (1 if v > 0.66 else -1 if v < 0.3 else 0)
            px[x, y] = ramp[max(0, min(len(ramp) - 1, k))]


# ----------------------------------------------------------------------------- rocks

def rock(img, s, col):
    """Faceted boulder: an irregular silhouette split into flat facets (Voronoi), each lit by its
    direction, with darker creases between facets, ambient occlusion along the ground and a bright
    rim on the lit edge. ramp: [outline, dark, mid, light, (highlight)]."""
    W, H = img.size
    cx, cy = s["center"]
    r = float(s["r"])
    sq = float(s.get("squash", 0.72))
    ramp = _ramp(s, col, min_len=4)
    lx, ly = _light(s)
    rnd = random.Random(s.get("seed", 1))
    R = _lobed_radius(rnd, r, 3, float(s.get("jitter", 0.16)))
    N = max(16, int(2 * math.pi * r))
    poly = []
    for i in range(N):
        a = 2 * math.pi * i / N
        rr = R(a)
        px_, py_ = cx + math.cos(a) * rr, cy + math.sin(a) * rr * sq
        poly.append((px_, min(py_, cy + r * sq * 0.78)))  # flat-ish base sits on the ground
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).polygon(poly, fill=ramp[2])
    lp = layer.load()
    seeds = [(cx + rnd.uniform(-r, r) * 0.8, cy + rnd.uniform(-r, r) * sq * 0.8) for _ in range(int(s.get("facets", 5)))]
    seeds.append((cx - lx * r * 0.35, cy - r * sq * 0.45))  # the top face
    tone = []
    tones = ramp[1:] if len(ramp) > 4 else ramp[1:]
    for fx, fy in seeds:
        proj = -((fx - cx) * lx + (fy - cy) / sq * ly) / r - 0.35 * (fy - cy) / (r * sq)
        t = max(0, min(len(tones) - 1, int(round((0.42 + 0.55 * proj + rnd.uniform(-0.18, 0.18)) * (len(tones) - 1)))))
        tone.append(t)
    owner = {}
    for y in range(H):
        for x in range(W):
            if lp[x, y][3] == 0:
                continue
            k = min(range(len(seeds)), key=lambda j: (x - seeds[j][0]) ** 2 + ((y - seeds[j][1]) * 1.2) ** 2)
            owner[x, y] = k
            lp[x, y] = tones[tone[k]]
    for (x, y), k in owner.items():  # creases: shadow side of facet borders
        for X, Y in ((x + 1, y), (x, y + 1)):
            k2 = owner.get((X, Y))
            if k2 is not None and k2 != k and tone[k2] < tone[k]:
                lp[X, Y] = tones[max(0, tone[k2] - 1)]
    bottom = max(y for (_, y) in owner) if owner else 0
    for (x, y) in owner:  # ambient occlusion on the ground line
        if y >= bottom - 1:
            lp[x, y] = tones[0]
    _edge_outline(layer, ramp[0])
    for (x, y) in owner:  # lit rim just inside the outline, on the side facing the light
        nx, ny = x + int(round(lx)), y + int(round(ly))
        if lp[x, y] != ramp[0] and 0 <= nx < W and 0 <= ny < H and lp[nx, ny] == ramp[0] \
                and -((x - cx) * lx + (y - cy) * ly) > 0 and rnd.random() < 0.8:
            lp[x, y] = ramp[-1]
    for _ in range(int(s.get("cracks", 0))):
        x, y = cx + rnd.uniform(-r, r) * 0.4, cy + rnd.uniform(-r, r) * sq * 0.3
        for _ in range(int(r * 0.6)):
            xi, yi = int(x), int(y)
            if (xi, yi) in owner:
                lp[xi, yi] = tones[0]
            x += rnd.choice((-1, 0, 1)) * 0.8 + 0.4
            y += rnd.uniform(0.3, 1)
    if s.get("moss"):
        mc = col(s["moss"])
        for (x, y) in owner:
            if y < cy - r * sq * 0.3 and rnd.random() < 0.35 and lp[x, y] != ramp[0]:
                lp[x, y] = mc
    img.alpha_composite(layer)


# ----------------------------------------------------------------------------- masonry

def _bevel_block(px, W, H, x0, y0, x1, y1, dark, mid, light, chip, rnd, gap_col, lx, ly):
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            if not (0 <= x < W and 0 <= y < H):
                continue
            c = mid
            lit = (x == x0 and lx < 0) or (x == x1 and lx > 0) or (y == y0 and ly < 0)
            shade = (x == x1 and lx <= 0) or (x == x0 and lx > 0) or y == y1
            if shade:
                c = dark
            elif lit:
                c = light
            px[x, y] = c
    if chip:  # worn corners
        for (x, y) in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)):
            if rnd.random() < chip and 0 <= x < W and 0 <= y < H:
                px[x, y] = gap_col


def masonry(img, s, col):
    """Stone, brick and wood surfaces inside `box`. kind:
      bricks / blocks  running-bond rows of bevelled blocks (walls, ruins)
      flagstone        square slabs with gaps (paths; `mortar: null` lets the ground show through)
      cobble           smaller jittered stones
      planks           boards with seams, grain and nails (`dir`: h or v)
      shingles         overlapping roof tiles, rows offset by half a tile
    ramp: [dark, mid, light] (+ optional alt mid for variation); size: [w, h] of one unit."""
    W, H = img.size
    x0, y0, x1, y1 = s["box"]
    ramp = _ramp(s, col)
    dark, mid, light = ramp[0], ramp[1], ramp[2]
    alt = ramp[3] if len(ramp) > 3 else mid
    gap = col(s["mortar"]) if s.get("mortar") else (0, 0, 0, 0)
    kind = s.get("kind", "bricks")
    bw, bh = s.get("size", [8, 4] if kind in ("bricks", "blocks") else [6, 6])
    rnd = random.Random(s.get("seed", 1))
    chip = float(s.get("chip", 0.25))
    lx, ly = _light(s)
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    px = layer.load()
    if gap[3]:
        ImageDraw.Draw(layer).rectangle([x0, y0, x1, y1], fill=gap)
    moss = col(s["moss"]) if s.get("moss") else None
    if kind in ("bricks", "blocks"):
        row, y = 0, y0
        while y <= y1:
            x = x0 - (bw // 2 if row % 2 else 0) - rnd.randint(0, 1)
            while x <= x1:
                w = bw + rnd.randint(-1, 1) if kind == "blocks" else bw
                b = alt if rnd.random() < 0.3 else mid
                _bevel_block(px, W, H, max(x, x0), y, min(x + w - 2, x1), min(y + bh - 2, y1), dark, b, light,
                             chip, rnd, gap, lx, ly)
                x += w
            y += bh
            row += 1
    elif kind in ("flagstone", "cobble"):
        y = y0
        while y <= y1:
            x = x0
            h = bh + (rnd.randint(-1, 1) if kind == "cobble" else 0)
            while x <= x1:
                w = bw + (rnd.randint(-1, 1) if kind == "cobble" else 0)
                if rnd.random() > float(s.get("missing", 0)):
                    b = alt if rnd.random() < 0.35 else mid
                    _bevel_block(px, W, H, x, y, min(x + w - 2, x1), min(y + h - 2, y1), dark, b, light,
                                 1.0 if kind == "cobble" else chip, rnd, gap, lx, ly)
                    if rnd.random() < float(s.get("cracked", 0.06)):
                        cx_ = x + rnd.randint(1, max(1, w - 3))
                        for yy in range(y + 1, y + h - 2):
                            if 0 <= cx_ < W and 0 <= yy < H:
                                px[cx_, yy] = dark
                            cx_ += rnd.choice((-1, 0, 1))
                x += w
            y += h
    elif kind == "planks":
        vertical = s.get("dir", "v") == "v"
        n0, n1 = (x0, x1) if vertical else (y0, y1)
        pos = n0
        while pos <= n1:
            w = bw
            b = alt if rnd.random() < 0.35 else mid
            for a in range(pos, min(pos + w, n1 + 1)):
                for t in range(y0 if vertical else x0, (y1 if vertical else x1) + 1):
                    x, y = (a, t) if vertical else (t, a)
                    if not (0 <= x < W and 0 <= y < H):
                        continue
                    c = b
                    if a == pos + w - 1:
                        c = dark  # seam
                    elif a == pos:
                        c = light
                    elif (t * 13 + a * 7 + s.get("seed", 1)) % 23 < 2 and a not in (pos + 1,):
                        c = alt if alt != b else dark  # grain streak
                    px[x, y] = c
            if s.get("nails", True):
                for t in ((y0 + 1, y1 - 1) if vertical else (x0 + 1, x1 - 1)):
                    x, y = (pos + w // 2 - 1, t) if vertical else (t, pos + w // 2 - 1)
                    if 0 <= x < W and 0 <= y < H:
                        px[x, y] = light
            pos += w
    elif kind == "shingles":
        row, y = 0, y0
        while y <= y1:
            x = x0 - (bw // 2 if row % 2 else 0)
            while x <= x1:
                b = alt if rnd.random() < 0.25 else mid
                for yy in range(y, min(y + bh, y1 + 1)):
                    for xx in range(x, x + bw):
                        if not (x0 <= xx <= x1 and 0 <= xx < W and 0 <= yy < H):
                            continue
                        dx, dy = xx - x, yy - y
                        c = b
                        if dy == 0:
                            c = dark          # shadow under the row above
                        elif dx == 0:
                            c = light         # lit edge of the tile
                        elif dy == bh - 1 and dx in (1, bw - 1):
                            c = dark          # rounded tile end
                        elif dy == 1:
                            c = light if dx < bw // 2 else b
                        px[xx, yy] = c
                x += bw
            y += bh
            row += 1
    else:
        raise ValueError(f"unknown masonry kind '{kind}' (bricks, blocks, flagstone, cobble, planks, shingles)")
    if moss:
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                if 0 <= x < W and 0 <= y < H and px[x, y][3] and px[x, y] == dark and rnd.random() < 0.3:
                    px[x, y] = moss
    img.alpha_composite(layer)


# ----------------------------------------------------------------------------- decor

def decor(img, s, col):
    """Small details sprinkled with even spacing (no clumps, no grid): grass tufts, flowers (tiny 2-3 px
    clusters), pebbles, sparkles. colors: kind-specific, dark -> light."""
    W, H = img.size
    x0, y0, x1, y1 = s.get("box", [0, 0, W - 1, H - 1])
    rnd = random.Random(s.get("seed", 1))
    kind = s.get("kind", "tuft")
    cs = [col(c) for c in s["colors"]]
    md = float(s.get("spacing", 6))
    pts = []
    tries = 0
    while len(pts) < int(s.get("count", 12)) and tries < 4000:
        tries += 1
        p = (rnd.randint(x0, x1), rnd.randint(y0, y1))
        if all((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 >= md * md for q in pts):
            pts.append(p)
    px = img.load()

    def put(x, y, c):
        if 0 <= x < W and 0 <= y < H and (not s.get("only_on") or px[x, y][:3] in only):
            px[x, y] = c
    only = {col(c)[:3] for c in s.get("only_on", [])}
    for (x, y) in pts:
        if kind == "tuft":   # three blades, dark base
            d, l = cs[0], cs[-1]
            for p, c in (((x - 1, y), d), ((x, y), d), ((x + 1, y), d), ((x - 2, y - 1), l), ((x, y - 1), l),
                         ((x, y - 2), l), ((x + 2, y - 1), l)):
                if rnd.random() < 0.85 or p == (x, y - 2):
                    put(*p, c)
        elif kind == "flower":
            petal, centre = cs[-1], cs[0]
            for p in rnd.choice((((x, y), (x + 1, y)), ((x, y), (x, y - 1), (x + 1, y - 1)), ((x, y),))):
                put(*p, petal)
            if len(cs) > 2:
                put(x, y + 1, cs[1])
            put(x - 1, y + 1, centre) if rnd.random() < 0.5 else None
        elif kind == "pebble":
            put(x, y, cs[1] if len(cs) > 1 else cs[0])
            put(x + 1, y, cs[0])
            put(x, y - 1, cs[-1])
        elif kind == "sparkle":
            put(x, y, cs[-1])
            for p in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                put(*p, cs[0])
        else:
            raise ValueError(f"unknown decor kind '{kind}' (tuft, flower, pebble, sparkle)")


# ----------------------------------------------------------------------------- building parts

def window(img, s, col):
    """Window: dark outline, wooden frame (frame ramp), glass with a diagonal glint, a cross mullion and
    a sill."""
    x0, y0, x1, y1 = s["box"]
    fr = _ramp(s, col, "frame")
    gl = _ramp(s, col, "glass", 2)
    d = ImageDraw.Draw(img)
    d.rectangle([x0, y0, x1, y1], fill=fr[0])
    d.rectangle([x0 + 1, y0 + 1, x1 - 1, y1 - 1], fill=fr[1])
    d.rectangle([x0 + 2, y0 + 2, x1 - 2, y1 - 2], fill=gl[0])
    mx, my = (x0 + x1) // 2, (y0 + y1) // 2
    if x1 - x0 >= 6:
        d.line([mx, y0 + 2, mx, y1 - 2], fill=fr[1])
    if y1 - y0 >= 6:
        d.line([x0 + 2, my, x1 - 2, my], fill=fr[1])
    for i in range(0, 3):  # glint
        x, y = x0 + 3 + i, y0 + 4 - i
        if x0 + 2 <= x <= x1 - 2 and y0 + 2 <= y <= y1 - 2:
            d.point((x, y), fill=gl[-1])
    d.line([x0 + 1, y0 + 1, x1 - 1, y0 + 1], fill=fr[2])
    d.rectangle([x0 - 1, y1, x1 + 1, y1 + 1], fill=fr[2])
    d.line([x0 - 1, y1 + 1, x1 + 1, y1 + 1], fill=fr[0])


def door(img, s, col):
    """Plank door with a frame, iron hinges and a knob; `arch` rounds the top."""
    x0, y0, x1, y1 = s["box"]
    wd = _ramp(s, col, "wood")
    d = ImageDraw.Draw(img)
    d.rectangle([x0, y0, x1, y1], fill=wd[0])
    if s.get("arch"):
        w = x1 - x0
        d.ellipse([x0, y0 - w // 2, x1, y0 + w // 2], fill=wd[0])
    sub = Image.new("RGBA", img.size, (0, 0, 0, 0))
    masonry(sub, {"box": [x0 + 1, y0 + 1, x1 - 1, y1], "kind": "planks", "dir": "v", "size": [3, 3],
                  "ramp": s["wood"], "seed": s.get("seed", 1), "nails": False}, col)
    if s.get("arch"):
        w = x1 - x0
        m = Image.new("L", img.size, 0)
        ImageDraw.Draw(m).ellipse([x0 + 1, y0 + 1 - w // 2, x1 - 1, y0 - 1 + w // 2], fill=255)
        ImageDraw.Draw(m).rectangle([x0 + 1, y0, x1 - 1, y1], fill=255)
        sub.putalpha(Image.composite(sub.getchannel("A"), Image.new("L", img.size, 0), m))
    img.alpha_composite(sub)
    metal = col(s.get("metal", s["wood"][0]))
    for yy in (y0 + 2, y1 - 3):
        d.line([x0 + 1, yy, x0 + 3, yy], fill=metal)
    knob = col(s["knob"]) if s.get("knob") else wd[-1]
    d.point((x1 - 2, (y0 + y1) // 2 + 1), fill=knob)



# ----------------------------------------------------------------------------- water, fences, crops

def water(img, s, col):
    """Pond, river or pool seen from above. `shape`: pond (lobed oval in `box`) or rect. Deep colour
    toward the middle, the far bank casts a dark band on the top edge, a light foam line on the near
    shore, and short ripple glints that slide with `phase` (animate it 0..3 with variants for a loop).
    ramp: [deep, mid, light, foam]; bank: colour of the ground lip around it."""
    W, H = img.size
    x0, y0, x1, y1 = s["box"]
    ramp = _ramp(s, col, min_len=3)
    deep, mid, light = ramp[0], ramp[1], ramp[2]
    foam = ramp[3] if len(ramp) > 3 else light
    rnd = random.Random(s.get("seed", 1))
    cx, cy, rx, ry = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
    R = _lobed_radius(rnd, 1.0, int(s.get("lobes", 5)), float(s.get("jitter", 0.1)))
    pond = s.get("shape", "pond") == "pond"

    def inside(x, y):
        if not (x0 <= x <= x1 and y0 <= y <= y1):
            return False
        if not pond:
            return True
        dx, dy = (x - cx) / rx, (y - cy) / ry
        return math.hypot(dx, dy) <= R(math.atan2(dy, dx))
    mask = {(x, y) for y in range(max(0, y0), min(H, y1 + 1)) for x in range(max(0, x0), min(W, x1 + 1)) if inside(x, y)}
    px = img.load()
    bank = col(s["bank"]) if s.get("bank") else None
    # distance from the shore (BFS), so depth follows the outline instead of a perfect circle
    dist, frontier = {}, [p for p in mask if any(q not in mask for q in
                                                  ((p[0] + 1, p[1]), (p[0] - 1, p[1]), (p[0], p[1] + 1), (p[0], p[1] - 1)))]
    for p in frontier:
        dist[p] = 0
    while frontier:
        nxt = []
        for (x, y) in frontier:
            for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if q in mask and q not in dist:
                    dist[q] = dist[(x, y)] + 1
                    nxt.append(q)
        frontier = nxt
    band = int(s.get("shallow", max(3, min(rx, ry) * 0.3)))
    for (x, y) in mask:
        up = sum(1 for k in range(1, 4) if (x, y - k) not in mask)
        dd = dist[(x, y)]
        c = deep if dd > band else mid
        if dd == band and (x + y) % 2 == 0:
            c = deep  # dithered depth edge
        if up:
            c = deep  # shadow of the far bank
        if (x, y + 1) not in mask:
            c = foam  # near-shore foam line
        elif (x, y + 2) not in mask:
            c = light
        px[x, y] = c
    ph = int(s.get("phase", 0))
    pts = sorted(mask)
    for _ in range(int(s.get("ripples", max(3, len(mask) // 90)))):
        if not pts:
            break
        x, y = rnd.choice(pts)
        ln = rnd.randint(2, 4)
        for i in range(ln):
            X = x + i + ph
            if (X, y) in mask and (X, y + 1) in mask and (X, y - 1) in mask:
                px[X, y] = light
    if bank:
        for (x, y) in mask:
            for X, Y in ((x, y - 1), (x - 1, y), (x + 1, y), (x, y + 1)):
                if (X, Y) not in mask and 0 <= X < W and 0 <= Y < H:
                    px[X, Y] = bank


def fence(img, s, col):
    """Fence run from `start` [x, y] (bottom of the first post) along +x for `length` px.
    kind: picket (pointed boards), rail (posts + two rails), stone (low stone wall with caps).
    wood: [dark, mid, light]; outline: ink colour; shadow: translucent colour drawn under it."""
    W, H = img.size
    x0, yb = s["start"]
    L = int(s["length"])
    kind = s.get("kind", "picket")
    h = int(s.get("height", 9))
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    if kind == "stone":
        sub = Image.new("RGBA", img.size, (0, 0, 0, 0))
        masonry(sub, {"box": [x0, yb - h + 2, x0 + L - 1, yb], "kind": "blocks", "size": [6, 4],
                      "ramp": s["stone"], "mortar": s["stone"][0], "seed": s.get("seed", 1)}, col)
        layer.alpha_composite(sub)
        st = _ramp(s, col, "stone")
        d.rectangle([x0, yb - h, x0 + L - 1, yb - h + 1], fill=st[-1])
    else:
        wd = _ramp(s, col, "wood")
        sp = int(s.get("spacing", 4 if kind == "picket" else 12))
        if kind == "rail":
            for yy in (yb - h + 2, yb - h // 2):
                d.rectangle([x0, yy, x0 + L - 1, yy + 1], fill=wd[1])
                d.line([x0, yy, x0 + L - 1, yy], fill=wd[2])
        else:
            d.rectangle([x0, yb - h + 3, x0 + L - 1, yb - h + 3], fill=wd[0])
            d.rectangle([x0, yb - 3, x0 + L - 1, yb - 3], fill=wd[0])
        x = x0
        while x <= x0 + L - 2:
            top = yb - h - (1 if kind == "rail" else 0)
            d.rectangle([x, top, x + 1, yb], fill=wd[1])
            d.line([x, top, x, yb], fill=wd[2])
            if kind == "picket":
                d.point((x, top - 1), fill=wd[2])
            x += sp
    _edge_outline(layer, col(s.get("outline", "ink")))
    if s.get("shadow"):
        sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rectangle([x0 + 1, yb + 1, x0 + L, yb + 2], fill=col(s["shadow"]))
        img.alpha_composite(sh)
    img.alpha_composite(layer)


def crops(img, s, col):
    """Tilled field in `box`: soil furrows (soil: [dark, mid, light]) with a plant every `spacing` px.
    plant: sprout, leafy (cabbage/lettuce), wheat, carrot, pumpkin, flower. colors: plant colours
    dark -> light (+ fruit colours for pumpkin/carrot)."""
    W, H = img.size
    x0, y0, x1, y1 = s["box"]
    soil = _ramp(s, col, "soil")
    pc = [col(c) for c in s["colors"]]
    rnd = random.Random(s.get("seed", 1))
    rowh = int(s.get("row", 6))
    sp = int(s.get("spacing", 6))
    plant = s.get("plant", "sprout")
    px = img.load()

    def put(x, y, c):
        if 0 <= x < W and 0 <= y < H:
            px[x, y] = c
    for y in range(y0, y1 + 1):
        k = (y - y0) % rowh
        for x in range(x0, x1 + 1):
            c = soil[1]
            if k == 0:
                c = soil[2]   # furrow ridge catches the light
            elif k == rowh - 1:
                c = soil[0]   # furrow shadow
            elif rnd.random() < 0.05:
                c = soil[0]
            put(x, y, c)
    for ry in range(y0 + rowh - 2, y1 + 1, rowh):
        for x in range(x0 + sp // 2, x1 - 1, sp):
            x_ = x + rnd.randint(-1, 1)
            dk, md, lt = pc[0], pc[min(1, len(pc) - 1)], pc[min(2, len(pc) - 1)]
            if plant == "sprout":
                for p_, c in (((x_, ry), dk), ((x_ - 1, ry - 1), md), ((x_ + 1, ry - 1), lt), ((x_, ry - 1), md)):
                    put(*p_, c)
            elif plant == "leafy":
                for dx in range(-2, 3):
                    for dy in range(-3, 1):
                        if abs(dx) + abs(dy + 1.5) <= 3:
                            put(x_ + dx, ry + dy, md if dx + dy < 0 else dk)
                put(x_ - 1, ry - 2, lt)
                put(x_, ry - 1, lt)
            elif plant == "wheat":
                for i, dx in enumerate((-1, 0, 1)):
                    hgt = 5 + (i == 1)
                    for dy in range(hgt):
                        put(x_ + dx, ry - dy, md if dy < hgt - 2 else lt)
                    put(x_ + dx, ry, dk)
            elif plant == "carrot":
                for p_, c in (((x_, ry - 3), lt), ((x_ - 1, ry - 2), md), ((x_ + 1, ry - 2), md), ((x_, ry - 2), dk)):
                    put(*p_, c)
                put(x_, ry - 1, pc[-1])
                put(x_, ry, pc[-2] if len(pc) > 3 else pc[-1])
            elif plant == "pumpkin":
                fr = pc[3:] or [pc[-1]]
                for dx in range(-2, 3):
                    for dy in range(-3, 1):
                        if (dx * dx) / 6.5 + ((dy + 1.5) ** 2) / 3 <= 1:
                            put(x_ + dx, ry + dy, fr[-1] if dx < 0 and dy < -1 else fr[0])
                put(x_ - 1, ry - 2, fr[-1])
                put(x_, ry - 4, md)
                put(x_ + 1, ry - 4, lt)
            elif plant == "flower":
                put(x_, ry, dk)
                put(x_, ry - 1, md)
                for p_ in ((x_ - 1, ry - 2), (x_ + 1, ry - 2), (x_, ry - 3)):
                    put(*p_, pc[-1])
                put(x_, ry - 2, lt)
            else:
                raise ValueError(f"unknown plant '{plant}' (sprout, leafy, wheat, carrot, pumpkin, flower)")


# ----------------------------------------------------------------------------- buildings and props

def building(img, s, col):
    """Top-down 3/4 house in `box`: roof (upper part, shingles with a lit ridge, dark eaves and gable
    edges, optional chimney), front wall (planks, blocks or timber-framed plaster) on a stone footing,
    windows, a door and a soft shadow. roof/wall/wood/stone are ramps; glass: [dark, light]."""
    W, H = img.size
    x0, y0, x1, y1 = s["box"]
    rnd = random.Random(s.get("seed", 1))
    roof_h = int(s.get("roof_height", round((y1 - y0) * 0.55)))
    ry1 = y0 + roof_h
    ink = col(s.get("outline", "ink"))
    d = ImageDraw.Draw(img)
    if s.get("shadow"):
        sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rectangle([x0 + 3, y1 - 1, x1 + 4, y1 + 4], fill=col(s["shadow"]))
        img.alpha_composite(sh)
    wall = s.get("wall_kind", "planks")
    wy0 = ry1 + 1
    d.rectangle([x0 + 2, wy0, x1 - 2, y1], fill=ink)
    sub = Image.new("RGBA", img.size, (0, 0, 0, 0))
    if wall == "timber":
        pl = _ramp(s, col, "wall")
        wd = _ramp(s, col, "wood")
        ImageDraw.Draw(sub).rectangle([x0 + 3, wy0, x1 - 3, y1 - 4], fill=pl[1])
        dd = ImageDraw.Draw(sub)
        for yy in range(wy0, y1 - 3):  # plaster texture
            for xx in range(x0 + 3, x1 - 2):
                if rnd.random() < 0.05:
                    sub.putpixel((xx, yy), pl[0] if rnd.random() < 0.5 else pl[2])
        bx = x0 + 3
        step = int(s.get("beam_spacing", 12))
        while bx <= x1 - 3:
            dd.rectangle([bx, wy0, bx + 1, y1 - 4], fill=wd[1])
            dd.line([bx, wy0, bx, y1 - 4], fill=wd[2])
            if bx + step <= x1 - 3 and rnd.random() < 0.5:
                dd.line([bx + 2, y1 - 5, bx + step - 1, wy0 + 2], fill=wd[1])
            bx += step
        dd.rectangle([x0 + 3, wy0, x1 - 3, wy0 + 1], fill=wd[1])
        dd.rectangle([x0 + 3, (wy0 + y1 - 4) // 2, x1 - 3, (wy0 + y1 - 4) // 2], fill=wd[0])
    else:
        masonry(sub, {"box": [x0 + 3, wy0, x1 - 3, y1 - 4], "kind": "planks" if wall == "planks" else "blocks",
                      "dir": "v", "size": [5, 5] if wall == "planks" else [8, 5], "nails": False,
                      "ramp": s["wall"], "mortar": s["wall"][0] if wall != "planks" else None,
                      "seed": s.get("seed", 1)}, col)
    img.alpha_composite(sub)
    sub = Image.new("RGBA", img.size, (0, 0, 0, 0))
    masonry(sub, {"box": [x0 + 2, y1 - 3, x1 - 2, y1], "kind": "blocks", "size": [6, 4], "ramp": s["stone"],
                  "mortar": s["stone"][0], "seed": s.get("seed", 1) + 3}, col)
    img.alpha_composite(sub)
    d.rectangle([x0 + 3, wy0, x1 - 3, wy0], fill=ink)  # shadow under the eaves
    n_win = int(s.get("windows", 2))
    door_w = int(s.get("door_width", 9))
    dxm = int(x0 + (x1 - x0) * float(s.get("door_at", 0.5)))
    wy = wy0 + 4
    wh = max(6, min(10, y1 - 8 - wy))
    slots = [x0 + 6 + i * ((x1 - x0 - 18) // max(1, n_win - 1 if n_win > 1 else 1)) for i in range(n_win)]
    for wx in slots:
        if abs(wx + 5 - dxm) < door_w:
            continue
        window(img, {"box": [wx, wy, wx + 9, wy + wh], "frame": s["wood"], "glass": s["glass"]}, col)
    door(img, {"box": [dxm - door_w // 2, y1 - min(16, y1 - wy0 - 2) - 3, dxm + door_w // 2, y1 - 3],
               "wood": s["wood"], "arch": s.get("arch", True), "knob": s.get("knob"), "seed": s.get("seed", 1)}, col)
    # roof
    d.rectangle([x0, y0, x1, ry1], fill=ink)
    sub = Image.new("RGBA", img.size, (0, 0, 0, 0))
    masonry(sub, {"box": [x0 + 1, y0 + 3, x1 - 1, ry1 - 1], "kind": "shingles", "size": s.get("tile", [6, 4]),
                  "ramp": s["roof"], "seed": s.get("seed", 1)}, col)
    img.alpha_composite(sub)
    rf = _ramp(s, col, "roof")
    d.rectangle([x0 + 1, y0 + 1, x1 - 1, y0 + 2], fill=rf[-1])          # lit ridge
    d.line([x0 + 1, ry1 - 1, x1 - 1, ry1 - 1], fill=rf[0])               # eave
    d.line([x0 + 1, y0 + 3, x0 + 1, ry1 - 1], fill=rf[min(2, len(rf) - 1)])
    d.line([x1 - 1, y0 + 3, x1 - 1, ry1 - 1], fill=rf[0])
    if s.get("chimney"):
        cx = int(x0 + (x1 - x0) * 0.75)
        st = _ramp(s, col, "stone")
        d.rectangle([cx - 1, y0 - 6, cx + 6, y0 + 5], fill=ink)
        d.rectangle([cx, y0 - 5, cx + 5, y0 + 4], fill=st[1])
        d.line([cx, y0 - 5, cx, y0 + 4], fill=st[2])
        d.rectangle([cx, y0 - 5, cx + 5, y0 - 4], fill=st[0])


def prop(img, s, col):
    """Small props standing on `at` [x, y] (the ground point): barrel, crate, pot, sack, lamp, sign,
    well, stump. Colours come from the forge palette names unless overridden (wood, metal, clay,
    stone, cloth, glow); every prop gets an ink outline and a soft shadow."""
    W, H = img.size
    x, y = s["at"]
    kind = s["kind"]
    C = lambda k, d: [col(c) for c in s.get(k, d)]
    wd = C("wood", ["w0", "w1", "w2", "w3"])
    mt = C("metal", ["m0", "m1", "m2"])
    cl = C("clay", ["r0", "r1", "r2", "r3"])
    st = C("stone", ["s1", "s2", "s3", "s4"])
    cloth = C("cloth", ["d1", "d2", "d3"])
    glow = C("glow", ["o1", "o2", "wh"])
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    sw = 6
    if kind == "barrel":
        d.rounded_rectangle([x - 5, y - 13, x + 4, y], radius=2, fill=wd[2])
        for xx, c in ((x - 4, wd[3]), (x + 2, wd[1]), (x + 3, wd[1]), (x - 1, wd[1])):
            d.line([xx, y - 12, xx, y - 1], fill=c)
        for yy in (y - 10, y - 3):
            d.line([x - 5, yy, x + 4, yy], fill=mt[1])
        d.ellipse([x - 5, y - 15, x + 4, y - 11], fill=wd[1])
        d.ellipse([x - 4, y - 14, x + 3, y - 12], fill=wd[3])
        sw = 6
    elif kind == "crate":
        d.rectangle([x - 6, y - 11, x + 5, y], fill=wd[2])
        d.rectangle([x - 6, y - 13, x + 5, y - 11], fill=wd[3])
        d.rectangle([x - 6, y - 11, x - 5, y], fill=wd[1])
        d.rectangle([x + 4, y - 11, x + 5, y], fill=wd[1])
        d.line([x - 4, y - 9, x + 3, y - 2], fill=wd[1])
        d.line([x - 4, y - 2, x + 3, y - 9], fill=wd[1])
        d.line([x - 6, y - 6, x + 5, y - 6], fill=wd[0])
        sw = 7
    elif kind == "pot":
        d.ellipse([x - 5, y - 10, x + 5, y], fill=cl[2])
        d.rectangle([x - 2, y - 13, x + 2, y - 9], fill=cl[2])
        d.rectangle([x - 3, y - 14, x + 3, y - 13], fill=cl[3])
        d.arc([x - 5, y - 10, x + 5, y], 20, 160, fill=cl[1])
        d.point((x - 3, y - 7), fill=cl[3])
        d.point((x - 3, y - 6), fill=cl[3])
        d.line([x - 1, y - 12, x - 1, y - 10], fill=cl[1])
        sw = 5
    elif kind == "sack":
        d.ellipse([x - 6, y - 10, x + 5, y], fill=cloth[1])
        d.polygon([(x - 2, y - 13), (x + 1, y - 13), (x + 2, y - 9), (x - 3, y - 9)], fill=cloth[1])
        d.line([x - 3, y - 10, x + 2, y - 10], fill=cloth[0])
        d.arc([x - 6, y - 10, x + 5, y], 200, 290, fill=cloth[2])
        d.arc([x - 6, y - 10, x + 5, y], 20, 120, fill=cloth[0])
        sw = 6
    elif kind == "lamp":
        d.rectangle([x - 1, y - 18, x, y], fill=mt[0])
        d.rectangle([x - 3, y - 24, x + 2, y - 18], fill=mt[1])
        d.rectangle([x - 2, y - 23, x + 1, y - 19], fill=glow[1])
        d.point((x - 1, y - 22), fill=glow[2])
        d.line([x - 4, y - 25, x + 3, y - 25], fill=mt[0])
        sw = 3
    elif kind == "sign":
        d.rectangle([x - 1, y - 10, x, y], fill=wd[1])
        d.rectangle([x - 7, y - 16, x + 6, y - 9], fill=wd[2])
        d.line([x - 7, y - 16, x + 6, y - 16], fill=wd[3])
        d.line([x - 7, y - 9, x + 6, y - 9], fill=wd[0])
        for i in range(3):
            d.line([x - 5, y - 14 + i * 2, x + 3 - i * 2, y - 14 + i * 2], fill=wd[0])
        sw = 5
    elif kind == "stump":
        d.rectangle([x - 5, y - 7, x + 4, y], fill=wd[1])
        d.line([x - 5, y - 6, x - 5, y], fill=wd[2])
        d.ellipse([x - 5, y - 9, x + 4, y - 5], fill=wd[3])
        d.ellipse([x - 3, y - 8, x + 2, y - 6], fill=wd[2])
        d.point((x - 1, y - 7), fill=wd[1])
        d.point((x - 6, y), fill=wd[1])
        d.point((x + 5, y), fill=wd[1])
        sw = 6
    elif kind == "well":
        sub = Image.new("RGBA", img.size, (0, 0, 0, 0))
        masonry(sub, {"box": [x - 9, y - 9, x + 8, y], "kind": "blocks", "size": [6, 4],
                      "ramp": s.get("stone", ["s1", "s2", "s3", "s4"]), "mortar": s.get("stone", ["s1"])[0]}, col)
        layer.alpha_composite(sub)
        d.ellipse([x - 9, y - 13, x + 8, y - 6], fill=st[2])
        d.ellipse([x - 7, y - 12, x + 6, y - 7], fill=col(s.get("water", "a0")))
        d.rectangle([x - 9, y - 26, x - 8, y - 9], fill=wd[1])
        d.rectangle([x + 7, y - 26, x + 8, y - 9], fill=wd[1])
        d.polygon([(x - 12, y - 25), (x, y - 32), (x + 11, y - 25)], fill=wd[2])
        d.line([x - 12, y - 25, x + 11, y - 25], fill=wd[0])
        d.line([x - 8, y - 20, x + 7, y - 20], fill=wd[0])
        sw = 10
    else:
        raise ValueError(f"unknown prop '{kind}' (barrel, crate, pot, sack, lamp, sign, stump, well)")
    _edge_outline(layer, col(s.get("outline", "ink")))
    if s.get("shadow", "shadow"):
        sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).ellipse([x - sw, y - 2, x + sw + 1, y + 2], fill=col(s.get("shadow", "shadow")))
        img.alpha_composite(sh)
    img.alpha_composite(layer)

GENERATORS = {"ground": ground, "foliage": foliage, "tree": tree, "rock": rock, "masonry": masonry, "decor": decor,
              "window": window, "door": door, "water": water, "fence": fence, "crops": crops,
              "building": building, "prop": prop}
