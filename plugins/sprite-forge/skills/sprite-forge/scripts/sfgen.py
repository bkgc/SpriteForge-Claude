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


GENERATORS = {"ground": ground, "foliage": foliage, "tree": tree, "rock": rock, "masonry": masonry, "decor": decor,
              "window": window, "door": door}
