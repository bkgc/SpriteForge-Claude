"""SpriteForge card-battle kit: the "cards" spec block.

Everything a Clash Royale style hand of cards needs, drawn on the same material system as the UI kit:
card frames per rarity (common, rare, epic, legendary) with a portrait window, a name banner and an
elixir-cost drop, a card back, selected / disabled / cooldown states, a segmented elixir bar with
pre-filled levels and a segment-fill clip, and the small effects around a hand: a tap ripple, a
deploy puff for the arena, a legendary shimmer loop and a pulsing selection glow.

Outputs a named-sprite atlas (`<name>_atlas.png/json`, kind "card_kit") with one sprite per piece
and per sample card, one PNG per piece, animated sheets for the clips, and a preview.
"""

import json
import os
import re

from PIL import Image

import sfui
from sfui import INK, blank, bbox, bevel, dilate, dome, ellipse, erode, inset, put, rrect

RARITIES = ("common", "rare", "epic", "legendary")
RARITY_RAMPS = {  # dark -> light, palette keys of the forge palette
    "common": ["m0", "m1", "m2", "m3", "m4"],
    "rare": ["w1", "o0", "o1", "o2", "wh"],
    "epic": ["p0", "p1", "p2", "p3", "wh"],
}
LEGENDARY_BANDS = (["a0", "a1", "a2", "a3", "wh"], ["p0", "p1", "p2", "p3", "wh"], ["o0", "o1", "o2", "n3", "wh"])
CARD_KEYS = ("size", "rarities", "cards", "elixir", "vfx", "back", "states", "outline", "elixir_color",
             "reference_resolution", "columns", "preview_zoom", "portrait_bg")
DEFAULT_CARDS = [{"name": "Knight", "cost": 3, "rarity": "common"}, {"name": "Archers", "cost": 3, "rarity": "rare"},
                 {"name": "Witch", "cost": 5, "rarity": "epic"}, {"name": "Dragon", "cost": 4, "rarity": "legendary"}]

# 3x5 capitals and digits for names on small cards (the 5x7 font is too wide for a 40 px banner)
MINI = {
    "A": ["###", "#.#", "###", "#.#", "#.#"], "B": ["##.", "#.#", "##.", "#.#", "##."],
    "C": [".##", "#..", "#..", "#..", ".##"], "D": ["##.", "#.#", "#.#", "#.#", "##."],
    "E": ["###", "#..", "##.", "#..", "###"], "F": ["###", "#..", "##.", "#..", "#.."],
    "G": [".##", "#..", "#.#", "#.#", ".##"], "H": ["#.#", "#.#", "###", "#.#", "#.#"],
    "I": ["###", ".#.", ".#.", ".#.", "###"], "J": ["..#", "..#", "..#", "#.#", ".#."],
    "K": ["#.#", "#.#", "##.", "#.#", "#.#"], "L": ["#..", "#..", "#..", "#..", "###"],
    "M": ["#...#", "##.##", "#.#.#", "#...#", "#...#"], "N": ["#..#", "##.#", "#.##", "#..#", "#..#"],
    "O": [".#.", "#.#", "#.#", "#.#", ".#."], "P": ["##.", "#.#", "##.", "#..", "#.."],
    "Q": [".#.", "#.#", "#.#", "##.", ".##"], "R": ["##.", "#.#", "##.", "#.#", "#.#"],
    "S": [".##", "#..", ".#.", "..#", "##."], "T": ["###", ".#.", ".#.", ".#.", ".#."],
    "U": ["#.#", "#.#", "#.#", "#.#", "###"], "V": ["#.#", "#.#", "#.#", "#.#", ".#."],
    "W": ["#...#", "#...#", "#.#.#", "##.##", "#...#"], "X": ["#.#", "#.#", ".#.", "#.#", "#.#"],
    "Y": ["#.#", "#.#", ".#.", ".#.", ".#."], "Z": ["###", "..#", ".#.", "#..", "###"],
    "0": ["###", "#.#", "#.#", "#.#", "###"], "1": [".#.", "##.", ".#.", ".#.", "###"],
    "2": ["##.", "..#", ".#.", "#..", "###"], "3": ["##.", "..#", ".#.", "..#", "##."],
    "4": ["#.#", "#.#", "###", "..#", "..#"], "5": ["###", "#..", "##.", "..#", "##."],
    "6": [".##", "#..", "###", "#.#", "###"], "7": ["###", "..#", ".#.", ".#.", ".#."],
    "8": ["###", "#.#", "###", "#.#", "###"], "9": ["###", "#.#", "###", "..#", "##."],
    " ": ["...", "...", "...", "...", "..."], "-": ["...", "...", "###", "...", "..."],
    ".": ["...", "...", "...", "...", ".#."], "!": [".#.", ".#.", ".#.", "...", ".#."],
    "'": [".#.", ".#.", "...", "...", "..."],
}
# 4x7 bold digits for the cost drop
BIG = {
    "0": [".##.", "#..#", "#..#", "#..#", "#..#", "#..#", ".##."], "1": [".##.", "###.", ".##.", ".##.", ".##.",
                                                                       ".##.", "####"],
    "2": [".##.", "#..#", "...#", "..#.", ".#..", "#...", "####"], "3": ["###.", "...#", "...#", ".##.", "...#",
                                                                       "...#", "###."],
    "4": ["#..#", "#..#", "#..#", "####", "...#", "...#", "...#"], "5": ["####", "#...", "###.", "...#", "...#",
                                                                       "#..#", ".##."],
    "6": [".##.", "#...", "###.", "#..#", "#..#", "#..#", ".##."], "7": ["####", "...#", "..#.", "..#.", ".#..",
                                                                       ".#..", ".#.."],
    "8": [".##.", "#..#", "#..#", ".##.", "#..#", "#..#", ".##."], "9": [".##.", "#..#", "#..#", ".###", "...#",
                                                                       "...#", ".##."],
}
ACCENTS = str.maketrans("ÁÉÍÓÚÜÑÀÈÌÒÙ", "AEIOUUNAEIOU")


def slug(s):
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_") or "card"


def mini_width(text, spacing=1):
    return sum(len(MINI.get(ch, MINI[" "])[0]) for ch in text) + spacing * max(0, len(text) - 1)


def draw_mini(img, text, x, y, c, shadow=None, spacing=1):
    for ox, oy, cc in (((1, 1, shadow),) if shadow else ()) + ((0, 0, c),):
        cx = x + ox
        for ch in text:
            rows = MINI.get(ch, MINI[" "])
            put(img, {(cx + gx, y + oy + gy) for gy, r in enumerate(rows) for gx, v in enumerate(r) if v == "#"}, cc)
            cx += len(rows[0]) + spacing


def draw_big(img, text, cx, cy, c, ol):
    """Bold digits centred on (cx, cy) with a dark drop shadow so they read on the drop."""
    w = sum(4 for _ in text) + max(0, len(text) - 1)
    x = int(round(cx - w / 2))
    y = int(round(cy - 3.5))
    pts = set()
    for ch in text:
        rows = BIG[ch]
        pts |= {(x + gx, y + gy) for gy, r in enumerate(rows) for gx, v in enumerate(r) if v == "#"}
        x += 5
    shadow = {(x + 1, y + 1) for (x, y) in pts} | {(x, y + 1) for (x, y) in pts}
    put(img, shadow - pts, ol)
    put(img, pts, c)


def card_name(name):
    return str(name).upper().translate(ACCENTS)


# ---------------------------------------------------------------- validation

def _cfg(spec):
    c = spec["cards"]
    if c is True:
        c = {}
    return c


def validate_cards(spec, col):
    c = _cfg(spec)
    if not isinstance(c, dict):
        raise ValueError("cards: give an object (an empty one builds the default kit)")
    for k in c:
        if k not in CARD_KEYS:
            raise ValueError(f"cards: unknown key '{k}' ({', '.join(CARD_KEYS)})")
    W, H = c.get("size", [40, 52])
    if not (isinstance(W, int) and isinstance(H, int) and 32 <= W <= 96 and 40 <= H <= 128 and H > W):
        raise ValueError("cards.size: [w, h] with w 32..96, h 40..128 and taller than wide")
    rar = c.get("rarities", list(RARITIES))
    for r in rar:
        if r not in RARITIES:
            raise ValueError(f"cards.rarities: '{r}' is not one of {', '.join(RARITIES)}")
    for i, cd in enumerate(c.get("cards", DEFAULT_CARDS)):
        if not isinstance(cd, dict) or not cd.get("name"):
            raise ValueError(f"cards.cards[{i}]: an object with at least a 'name'")
        nm = card_name(cd["name"])
        bad = sorted({ch for ch in nm if ch not in MINI})
        if bad:
            raise ValueError(f"cards.cards[{i}].name: the card font has no {''.join(bad)!r}")
        cost = cd.get("cost", 3)
        if not (isinstance(cost, int) and 0 <= cost <= 10):
            raise ValueError(f"cards.cards[{i}].cost: a whole number 0..10")
        if cd.get("rarity", "common") not in RARITIES:
            raise ValueError(f"cards.cards[{i}].rarity: one of {', '.join(RARITIES)}")
        if cd.get("portrait") is not None and not isinstance(cd["portrait"], str):
            raise ValueError(f"cards.cards[{i}].portrait: a PNG path relative to the spec")
    el = c.get("elixir", {})
    if el not in (True, False) and not isinstance(el, dict):
        raise ValueError("cards.elixir: true, false or an object")
    if isinstance(el, dict):
        seg = el.get("segments", 10)
        sw = el.get("segment_width", 10)
        if not (isinstance(seg, int) and 1 <= seg <= 20) or not (isinstance(sw, int) and 4 <= sw <= 24):
            raise ValueError("cards.elixir: segments 1..20, segment_width 4..24")
    for key in ("elixir_color", "outline", "portrait_bg"):
        if key in c:
            try:
                col(c[key])
            except Exception:
                raise ValueError(f"cards.{key}: '{c[key]}' is not a palette key or #hex")


# ---------------------------------------------------------------- pieces

def ramp(col, keys):
    return [tuple(col(k)) for k in keys]


def card_mask(W, H):
    return rrect(0, 0, W - 1, H - 1, 3)


def layout(W, H):
    """Window and banner boxes (inclusive pixel coords) inside a W x H card."""
    banner_h = 9
    win = (3, 3, W - 4, H - banner_h - 4)
    ban = (2, H - banner_h - 3, W - 3, H - 4)
    return win, ban


def legendary_frame(W, H, col, ol):
    """Iridescent frame: the bevel drawn in three ramps, picked per pixel along diagonal bands."""
    m = card_mask(W, H)
    layers = []
    for keys in LEGENDARY_BANDS:
        im = blank(W, H)
        bevel(im, m, ramp(col, keys), ol, lip=2)
        layers.append(im.load())
    out = blank(W, H)
    px = out.load()
    band = max(6, (W + H) // 6)
    for (x, y) in m:
        px[x, y] = layers[((x + y) // band) % 3][x, y]
    return out


def frame(W, H, rarity, col, ol, window_bg):
    R = ramp(col, RARITY_RAMPS.get(rarity, RARITY_RAMPS["common"]))
    if rarity == "legendary":
        img = legendary_frame(W, H, col, ol)
        R = ramp(col, LEGENDARY_BANDS[1])
    else:
        img = blank(W, H)
        bevel(img, card_mask(W, H), R, ol, lip=2)
    (wx0, wy0, wx1, wy1), _ = layout(W, H)
    well = rrect(wx0, wy0, wx1, wy1, 1)
    inset(img, well, window_bg, ol)
    # soft light from the top of the window
    inner = erode(well)
    if inner:
        _, y0, _, _ = bbox(inner)
        put(img, {(x, y) for (x, y) in inner if y <= y0 + 2 and (x, y - 1) in inner}, window_bg[3])
    return img, R


def banner(W, H, R, ol):
    img = blank(W, H)
    _, (bx0, by0, bx1, by1) = layout(W, H)
    m = rrect(bx0, by0, bx1, by1, 2)
    bevel(img, m, [R[0], R[0], R[1], R[2], R[3]], ol, lip=1, gloss=False)
    return img


def name_on(img, name, W, H, light, dark):
    _, (bx0, by0, bx1, by1) = layout(W, H)
    nm = card_name(name)
    sp = 1 if mini_width(nm) <= bx1 - bx0 - 3 else 0
    tw = mini_width(nm, sp)
    x = (bx0 + bx1 + 1) // 2 - tw // 2
    draw_mini(img, nm, x, by0 + 2, light, shadow=dark, spacing=sp)
    return tw <= bx1 - bx0 - 1


def drop_mask(S):
    """Elixir drop: a circle with a point on top."""
    r = (S - 1) / 2
    cy = S + 2 - r - 1
    m = ellipse(S / 2, cy, r, r)
    for y in range(0, int(cy)):
        half = (y + 1) * r / (cy + 0.5) * 0.9
        m |= {(x, y) for x in range(S) if abs(x + 0.5 - S / 2) <= half}
    return {(x, y) for (x, y) in m if 0 <= x < S and 0 <= y < S + 2}


def drop(S, E, ol, cost=None, num=None):
    img = blank(S, S + 2)
    dome(img, drop_mask(S), E, ol)
    if cost is not None:
        draw_big(img, str(cost), S / 2, S / 2 + 2, num, ol)
    return img


def portrait_placeholder(W, H, R, ol):
    """A hooded figure in the window, tinted by rarity, for sample cards without a portrait."""
    (wx0, wy0, wx1, wy1), _ = layout(W, H)
    img = blank(W, H)
    ww, wh = wx1 - wx0 + 1, wy1 - wy0 + 1
    cx = wx0 + ww / 2
    body = ellipse(cx, wy1 + wh * 0.15, ww * 0.38, wh * 0.45)
    head = ellipse(cx, wy0 + wh * 0.42, ww * 0.2, wh * 0.22)
    inside = erode(rrect(wx0, wy0, wx1, wy1, 1))
    fig = (body | head) & inside
    dome(img, fig, R, ol)
    return img


def fit_portrait(path, W, H):
    (wx0, wy0, wx1, wy1), _ = layout(W, H)
    ww, wh = wx1 - wx0 - 1, wy1 - wy0 - 1
    with Image.open(path) as src:
        im = src.convert("RGBA")
    bb = im.getbbox()
    if bb:
        im = im.crop(bb)
    k = min(ww / im.width, wh / im.height)
    if k >= 1:
        k = int(k)
    nw, nh = max(1, int(im.width * k)), max(1, int(im.height * k))
    im = im.resize((nw, nh), Image.NEAREST if k >= 1 else Image.BOX)
    a = im.getchannel("A").point(lambda v: 255 if v >= 128 else 0)  # keep hard pixel edges
    im.putalpha(a)
    out = blank(W, H)
    out.alpha_composite(im, (wx0 + 1 + (ww - nw) // 2, wy0 + 1 + wh - nh))
    return out


def card_back(W, H, col, ol):
    img = blank(W, H)
    m = card_mask(W, H)
    D = ramp(col, ["b0", "b0", "b1", "b2", "b3"])
    bevel(img, m, D, ol, lip=2)
    well = rrect(3, 3, W - 4, H - 4, 2)
    inset(img, well, ramp(col, ["ink", "b0", "b1", "b1", "b2"]), ol)
    inner = erode(well)
    x0, y0, x1, y1 = bbox(inner)
    cx, cy = (x0 + x1 + 1) / 2, (y0 + y1 + 1) / 2
    put(img, {(x, y) for (x, y) in inner if (x + y) % 6 == 0}, D[1])  # diagonal weave
    G = ramp(col, ["o0", "o0", "o1", "o2", "n3"])
    S = min(W, H) // 2 | 1
    gm = sfui.gem(S, G, ol)
    img.alpha_composite(gm, (int(cx - S / 2), int(cy - S / 2)))
    return img


def selected_ring(W, H, col, t=1.0, pad=3):
    """Glow around the card: a bright inner ring and a fainter outer one; t (0..1) scales the glow."""
    img = blank(W + 2 * pad, H + 2 * pad)
    m = {(x + pad, y + pad) for (x, y) in card_mask(W, H)}
    r1 = dilate(m, diag=True) - m
    r2 = dilate(r1 | m, diag=False) - r1 - m
    r3 = dilate(r2 | r1 | m, diag=True) - r2 - r1 - m
    Y = ramp(col, ["o0", "o1", "o2", "n3", "wh"])
    put(img, r1, Y[4] if t > 0.66 else Y[3])
    put(img, r2, Y[2])
    if t > 0.33:
        put(img, r3, (Y[1][0], Y[1][1], Y[1][2], int(110 + 100 * t)))
    return img


def dim_overlay(W, H, a=150):
    img = blank(W, H)
    put(img, card_mask(W, H), (INK[0], INK[1], INK[2], a))
    return img


def cooldown_overlay(W, H, t, a=170):
    """Dark clock sweep over the card: t=0 fully covered, t=1 clear, revealed clockwise from 12 o'clock."""
    import math
    img = blank(W, H)
    cx, cy = W / 2, H / 2
    pts = set()
    for (x, y) in card_mask(W, H):
        ang = (math.degrees(math.atan2(x + 0.5 - cx, -(y + 0.5 - cy))) + 360) % 360
        if ang >= t * 360:
            pts.add((x, y))
    put(img, pts, (INK[0], INK[1], INK[2], a))
    # bright edge on the sweep line
    edge = {(x, y) for (x, y) in pts if any(n not in pts and n in card_mask(W, H)
                                             for n in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)))}
    if 0 < t < 1:
        put(img, edge, (244, 239, 228, 140))
    return img


def desaturate(img, dark=0.7):
    out = img.copy()
    px = out.load()
    for y in range(out.height):
        for x in range(out.width):
            r, g, b, a = px[x, y]
            if a:
                v = int((r * 0.3 + g * 0.59 + b * 0.11) * dark)
                px[x, y] = (v, v, int(v * 1.05) if v < 243 else v, a)
    return out


def elixir_parts(seg, sw, E, col, ol):
    """Bar frame, one segment fill, and the x of every slot (inside the frame)."""
    T = 10
    L = seg * sw + 4
    img = blank(L, T)
    m = rrect(0, 0, L - 1, T - 1, 3)
    inset(img, m, ramp(col, ["ink", "ink", "s0", "s1", "s1"]), ol)
    slots = [2 + i * sw for i in range(seg)]
    dv = ramp(col, ["s0"])[0]
    for x in slots[1:]:
        put(img, {(x - 1, y) for y in range(2, T - 2)}, dv)
    fill = blank(sw - 1, T - 4)
    fm = {(x, y) for x in range(sw - 1) for y in range(T - 4)}
    put(fill, fm, E[2])
    put(fill, {(x, 0) for x in range(sw - 1)}, E[3])
    put(fill, {(x, 1) for x in range(1, max(2, sw // 2))}, E[4])
    put(fill, {(x, T - 5) for x in range(sw - 1)}, E[1])
    return img, fill, slots


def elixir_bar(frame_img, fill, slots, n):
    out = frame_img.copy()
    for x in slots[:n]:
        out.alpha_composite(fill, (x, 2))
    return out


def segment_fill_frames(fill, E, n=6):
    """One segment filling from the bottom, ending with a bright flash."""
    w, h = fill.size
    frames = []
    for i in range(n):
        im = blank(w, h)
        lvl = min(h, round(h * (i + 1) / (n - 1))) if i < n - 1 else h
        part = fill.crop((0, h - lvl, w, h))
        im.alpha_composite(part, (0, h - lvl))
        if 0 < lvl < h:
            put(im, {(x, h - lvl) for x in range(w)}, E[4])
        if i == n - 1:
            put(im, {(x, y) for x in range(w) for y in range(h) if (x + y) % 2 == 0}, E[4][:3] + (160,))
        frames.append(im)
    return frames


def full_bar_frames(bar, E, n=8):
    """A shine sliding across the full bar, then a pause."""
    frames = []
    w, h = bar.size
    for i in range(n):
        im = bar.copy()
        x0 = int(-6 + (w + 12) * i / (n - 3)) if i < n - 2 else None
        if x0 is not None:
            px = bar.load()
            pts = {(x, y) for y in range(2, h - 2) for x in range(x0 + (h - y) // 2, x0 + (h - y) // 2 + 3)
                   if 0 <= x < w and px[x, y][3] and px[x, y][:3] == E[2][:3]}
            put(im, pts, E[4])
        frames.append(im)
    return frames


def ripple_frames(S, col, n=8):
    W_ = ramp(col, ["wh", "a3", "a2"])
    frames = []
    c = S / 2
    for i in range(n):
        im = blank(S, S)
        r = 2 + (S / 2 - 3) * i / (n - 1)
        ring = ellipse(c, c, r, r) - ellipse(c, c, max(0.5, r - (2 if i < n // 2 else 1)), max(0.5, r - (2 if i < n // 2 else 1)))
        if i >= n - 3:  # break up the ring as it fades
            ring = {(x, y) for (x, y) in ring if (x + y + i) % (n - i + 1) != 0 and (x * 3 + y) % 3 != 0}
        put(im, ring, W_[0] if i < n // 2 else W_[1])
        if i < 2:
            put(im, ellipse(c, c, 2 - i, 2 - i), W_[0])
        frames.append(im)
    return frames


def puff_frames(W, H, col, ol, n=8):
    """Deploy dust: round clouds bursting out along the ground, swelling, rising and thinning out, with sparks."""
    import math
    G = ramp(col, ["s1", "s2", "s3", "s4", "wh"])
    frames = []
    gy = H - 5
    for i in range(n):
        im = blank(W, H)
        t = i / (n - 1)
        blobs = set()
        for k in range(7):
            a = math.pi * (k / 6)
            d = 2 + (W / 2 - 8) * math.sqrt(t)
            bx = W / 2 + math.cos(a) * d
            by = gy - math.sin(a) * d * 0.5 - t * 5
            rr = (2.2 + 2.6 * math.sin(math.pi * min(1.0, 0.25 + t * 1.1))) * (1.15 if k in (2, 3, 4) else 0.9)
            blobs |= ellipse(bx, by, rr, rr * 0.85)
        if i >= n - 3:  # thin out with a growing checker
            keep = (2, 3, 5)[i - (n - 3)]
            blobs = {(x, y) for (x, y) in blobs if (x + 2 * y) % keep != 0} if i < n - 1 else \
                {(x, y) for (x, y) in blobs if (x + y) % 3 == 0}
        if i < n - 3:
            dome(im, blobs, G, ol, spec=False)
        else:
            put(im, blobs, G[2] if i < n - 1 else G[1])
        if 1 <= i <= 4:
            for k in range(4):
                a = math.pi * (0.18 + 0.21 * k)
                d = 7 + i * 3
                put(im, {(int(W / 2 + math.cos(a) * d * (-1 if k % 2 else 1)), int(gy - 4 - math.sin(a) * d * 0.6))},
                    G[4])
        frames.append(im)
    return frames


def shimmer_frames(W, H, col, n=12):
    """A white band sweeping over the frame border (not the portrait), then a rest; loops."""
    m = card_mask(W, H)
    (wx0, wy0, wx1, wy1), _ = layout(W, H)
    border = {(x, y) for (x, y) in m if not (wx0 <= x <= wx1 and wy0 <= y <= wy1)}
    wh = tuple(col("wh"))
    frames = []
    sweep = n - 4
    for i in range(n):
        im = blank(W, H)
        if i < sweep:
            p = -8 + (W + H + 16) * i / (sweep - 1)
            put(im, {(x, y) for (x, y) in border if 0 <= (x + y) - p < 3}, wh[:3] + (200,))
            put(im, {(x, y) for (x, y) in border if 3 <= (x + y) - p < 5}, wh[:3] + (90,))
        frames.append(im)
    return frames


# ---------------------------------------------------------------- build

def build(spec, col, helpers):
    c = _cfg(spec)
    W, H = c.get("size", [40, 52])
    ol = tuple(col(c.get("outline", "ink")))
    E = sfui._ramp(col, c.get("elixir_color", "#c43c9a"), {})
    wbg = ramp(col, ["ink", "s0", "s1", "s1", "s2"]) if "portrait_bg" not in c else \
        sfui._ramp(col, c["portrait_bg"], {})
    light, dark = tuple(col("wh")), ol
    num = tuple(col("wh"))
    K = sfui.Kit()
    sheets = []
    notes = []
    rar = c.get("rarities", list(RARITIES))
    frames, ramps = {}, {}
    win, ban = layout(W, H)
    window = [win[0], win[1], win[2] - win[0] + 1, win[3] - win[1] + 1]
    for r in rar:
        fr, R = frame(W, H, r, col, ol, wbg)
        bn = banner(W, H, R, ol)
        frames[r], ramps[r] = fr, R
        K.add(f"frame_{r}", fr, "frames", rarity=r, window=window)
        K.add(f"banner_{r}", bn, "frames", rarity=r)
    DS = 13 if W < 56 else 15
    K.add("cost_drop", drop(DS, E, ol), "cost")
    for n in range(11):
        K.add(f"cost_{n}", drop(DS, E, ol, n, num), "cost", cost=n)
    if c.get("back", True):
        K.add("card_back", card_back(W, H, col, ol), "frames")
    states = c.get("states", True)
    if states:
        K.add("selected", selected_ring(W, H, col), "states", pad=3)
        K.add("disabled", dim_overlay(W, H), "states")
        K.add("cooldown", cooldown_overlay(W, H, 0.0), "states")
        sheets.append(("selected_pulse", {"pulse": [selected_ring(W, H, col, t) for t in (1.0, 0.8, 0.5, 0.3, 0.5, 0.8)]},
                       {"pulse": {"frames": 6, "fps": 8, "loop": True}}, W + 6, H + 6, "ui"))
        sheets.append(("cooldown", {"cooldown": [cooldown_overlay(W, H, i / 11) for i in range(12)]},
                       {"cooldown": {"frames": 12, "fps": 12, "loop": False}}, W, H, "ui"))
    base_dir = spec.get("_dir", ".")
    samples = []
    for cd in c.get("cards", DEFAULT_CARDS):
        r = cd.get("rarity", "common")
        if r not in frames:
            fr, R = frame(W, H, r, col, ol, wbg)
            frames[r], ramps[r] = fr, R
        R = ramps[r]
        img = frames[r].copy()
        if cd.get("portrait"):
            p = cd["portrait"] if os.path.isabs(cd["portrait"]) else os.path.join(base_dir, cd["portrait"])
            if not os.path.exists(p):
                raise ValueError(f"cards: portrait '{cd['portrait']}' not found")
            img.alpha_composite(fit_portrait(p, W, H))
        else:
            img.alpha_composite(portrait_placeholder(W, H, R, ol))
        img.alpha_composite(banner(W, H, R, ol))
        if not name_on(img, cd["name"], W, H, light, dark):
            notes.append(f"card '{cd['name']}': the name is wider than the banner; shorten it or make the card wider")
        cost = cd.get("cost", 3)
        img.alpha_composite(drop(DS, E, ol, cost, num), (0, 0))
        s = slug(cd["name"])
        K.add(f"card_{s}", img, "cards", rarity=r, cost=cost, title=cd["name"])
        if states:
            K.add(f"card_{s}_disabled", desaturate(img), "cards", rarity=r, cost=cost, title=cd["name"])
        samples.append((s, img, r))
    el = c.get("elixir", True)
    if el:
        el = el if isinstance(el, dict) else {}
        seg, sw = el.get("segments", 10), el.get("segment_width", 10)
        bar, fill, slots = elixir_parts(seg, sw, E, col, ol)
        K.add("elixir_bar_frame", bar, "elixir", slots=slots, slot_y=2)
        K.add("elixir_segment", fill, "elixir")
        for n in range(seg + 1):
            K.add(f"elixir_bar_{n}", elixir_bar(bar, fill, slots, n), "elixir", level=n)
        K.add("elixir_drop", drop(DS, E, ol), "elixir")
        sf = segment_fill_frames(fill, E)
        sheets.append(("elixir_segment_fill", {"fill": sf}, {"fill": {"frames": len(sf), "fps": 12, "loop": False}},
                       fill.width, fill.height, "ui"))
        fb = full_bar_frames(elixir_bar(bar, fill, slots, seg), E)
        sheets.append(("elixir_full", {"shine": fb}, {"shine": {"frames": len(fb), "fps": 12, "loop": True}},
                       bar.width, bar.height, "ui"))
    if c.get("vfx", True):
        rp = ripple_frames(24, col)
        sheets.append(("tap_ripple", {"tap": rp}, {"tap": {"frames": len(rp), "fps": 16, "loop": False}}, 24, 24,
                       "ui_vfx"))
        pf = puff_frames(32, 24, col, ol)
        sheets.append(("deploy_puff", {"deploy": pf}, {"deploy": {"frames": len(pf), "fps": 14, "loop": False}},
                       32, 24, "world_vfx"))
        if "legendary" in rar or any(cd.get("rarity") == "legendary" for cd in c.get("cards", DEFAULT_CARDS)):
            sh = shimmer_frames(W, H, col)
            sheets.append(("legendary_shimmer", {"shimmer": sh},
                           {"shimmer": {"frames": len(sh), "fps": 12, "loop": True}}, W, H, "ui"))
    return K, sheets, samples, notes


def render_cards(spec, col, out_dir, zoom, helpers):
    c = _cfg(spec)
    name = spec["name"]
    K, sheets, samples, notes = build(spec, col, helpers)
    widest = max(img.width for _, img, _, _ in K.pieces) + 4
    width = max(int(c.get("columns", 256)), widest)
    pos, height = sfui.pack(K.pieces, width)
    atlas = blank(width, height)
    sprites = []
    pdir = os.path.join(out_dir, "pieces")
    os.makedirs(pdir, exist_ok=True)
    for nm, img, group, extra in K.pieces:
        x, y = pos[nm]
        atlas.alpha_composite(img, (x, y))
        sprites.append(dict({"name": f"{name}_{nm}", "x": x, "y": y, "w": img.width, "h": img.height,
                             "pivot": [0.5, 0.5], "group": group}, **extra))
        img.save(os.path.join(pdir, f"{name}_{nm}.png"))
    rr = c.get("reference_resolution", [270, 480])
    ui_meta = {"reference_resolution": rr, "grid": 4}
    W, H = c.get("size", [40, 52])
    png = os.path.join(out_dir, f"{name}_atlas.png")
    atlas.save(png)
    with open(os.path.join(out_dir, f"{name}_atlas.json"), "w", encoding="utf-8") as f:
        json.dump({"sprites": sprites, "meta": {
            "app": "SpriteForge", "version": helpers["VERSION"], "kind": "card_kit", "image": f"{name}_atlas.png",
            "size": {"w": width, "h": height}, "unity": {"ppu": 100}, "role": "ui",
            "card": {"size": [W, H], "window": list(layout(W, H)[0]), "banner": list(layout(W, H)[1])},
            "ui": ui_meta}}, f, indent=2)
    out = {"out_dir": out_dir, "sheet": png, "atlas": png, "pieces": len(K.pieces), "sheets": []}
    write_sheet = helpers["write_sheet"]
    world_ppu = helpers.get("ppu") or 16
    for sname, rendered, anims, w, h, kind in sheets:
        if kind == "world_vfx":
            extra = {"vfx": {"blend": "normal", "layer": "front"}, "role": "vfx",
                     "unity": {"ppu": world_ppu, "pivot": [0.5, 3 / h]}}
        elif kind == "ui_vfx":
            extra = {"vfx": {"blend": "normal", "layer": "front"}, "ui": ui_meta, "role": "ui",
                     "unity": {"ppu": 100, "pivot": [0.5, 0.5]}}
        else:
            extra = {"ui": ui_meta, "role": "ui", "unity": {"ppu": 100, "pivot": [0.5, 0.5]}}
        p, _ = write_sheet(f"{name}_{sname}", rendered, anims, out_dir, w, h, extra)
        out["sheets"].append(p)
    out["preview"] = preview(name, K, sheets, samples, atlas, out_dir, zoom or 3, helpers)
    out["lint"] = ["card kit generator (check the preview: rarities, names in the banners, cost numbers)"] + notes
    return out


def preview(name, K, sheets, samples, atlas, out_dir, zoom, helpers):
    by = {nm: img for nm, img, _, _ in K.pieces}
    pad = 6
    hand = []
    for i, (s, img, r) in enumerate(samples):
        if i == 1 and "selected" in by:
            ring = by["selected"].copy()
            ring.alpha_composite(img, (3, 3))
            hand.append(ring)
        elif i == 2 and f"card_{s}_disabled" in by:
            hand.append(by[f"card_{s}_disabled"])
        elif i == 3 and "cooldown" in by:
            cd = img.copy()
            cdf = next((rd["cooldown"] for nm, rd, *_ in sheets if nm == "cooldown"), None)
            if cdf:
                cd.alpha_composite(cdf[5])
            hand.append(cd)
        else:
            hand.append(img)
    bar = by.get("elixir_bar_6")
    row_h = max([h.height for h in hand] or [0])
    W = max(atlas.width, sum(h.width + pad for h in hand) + pad, (bar.width if bar else 0) + 2 * pad) + 2 * pad
    H = atlas.height + row_h + (bar.height + pad if bar else 0) + 5 * pad
    canvas = helpers["checkerboard"](W, H)
    canvas.alpha_composite(atlas, (pad, pad))
    x, y = pad, atlas.height + 2 * pad
    for h in hand:
        canvas.alpha_composite(h, (x, y + row_h - h.height))
        x += h.width + pad
    if bar:
        canvas.alpha_composite(bar, (pad, y + row_h + pad))
    big = canvas.resize((W * zoom, H * zoom), Image.NEAREST)
    p = os.path.join(out_dir, f"{name}_preview.png")
    big.save(p)
    return p
