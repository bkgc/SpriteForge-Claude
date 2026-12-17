"""sfactor: procedural actors for SpriteForge.

An `actor` block (one object, or a list for a pack) draws whole characters from a small rig instead of
hand-authored parts:

  humanoid   side view (1 direction, optional mirror) or top-down with 4 / 8 directions; hair, hats,
             weapons, shield, cape; idle / walk / run / jump / attack / attack2 / combo / cast / shoot /
             hurt / stun / dash / block / cheer / death / death_normal
  animal     small side-view animals (bunny, bird, boar, fox, deer, wolf, bear) with colour/shape variants,
             idle / walk / run / attack / hurt / death and a species-specific special row
  mushroom   a walking-mushroom enemy: idle / run / attack / hurt / stun / attack_stun / death

Every action can have its own frame count. Output per actor:
  <actor>_sheet.png/.json        one row per action (and direction), frameTags with loop flags and events
  <actor>_shadow_sheet.png       the ground shadow alone, same cells (jumps shrink it)
  <actor>_flash_sheet.png        white silhouettes of every frame (hit flash)
  <actor>_stunfx_sheet.png       orbiting stars overlay, aligned to the actor's cell
  <actor>_projectile_sheet.png   cast / shoot projectile: fly loop + impact
  <actor>_portrait.png           head-and-shoulders portrait for UI (+ _portrait_framed.png)
  strips/<actor>/...             one PNG strip per action: Name-Action.png, or action_Direction.png
  grids/<actor>_<action>_grid.png  directions x frames grid per action (multi-direction actors)
  gifs/<actor>_<action>.gif      animated previews
"""

import math
import os

from PIL import Image, ImageChops, ImageDraw, ImageOps

DIRS8 = ["S", "SE", "E", "NE", "N", "NW", "W", "SW"]
DIRS4 = ["S", "E", "N", "W"]
DIR_WORDS = {"S": "Down", "SE": "DownRight", "E": "Right", "NE": "UpRight", "N": "Up", "NW": "UpLeft",
             "W": "Left", "SW": "DownLeft"}
BASE_PHI = {"S": 0.0, "SE": 45.0, "E": 90.0, "NE": 135.0, "N": 180.0}
MIRROR_OF = {"W": "E", "NW": "NE", "SW": "SE"}
BAYER4 = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]
INK = (27, 20, 36, 255)
WHITE = (244, 239, 228, 255)

ALIASES = {"hit": "hurt", "damage": "hurt", "die": "death", "dead": "death", "move": "walk", "slash": "attack",
           "attack1": "attack", "spell": "cast", "ranged": "shoot", "guard": "block", "victory": "cheer",
           "attackwithstun": "attack_stun", "stun_attack": "attack_stun", "death_fade": "death"}

HUMAN_MOTIONS = ["idle", "walk", "run", "jump", "attack", "attack2", "combo", "cast", "shoot", "hurt", "stun",
                 "dash", "block", "cheer", "death", "death_normal"]
ANIMAL_MOTIONS = ["idle", "walk", "run", "attack", "hurt", "stun", "death", "special"]
MUSHROOM_MOTIONS = ["idle", "walk", "run", "attack", "combo", "hurt", "stun", "attack_stun", "death"]

FPS = {"idle": 8, "walk": 10, "run": 14, "jump": 12, "attack": 14, "attack2": 14, "combo": 14, "cast": 12,
       "shoot": 12, "hurt": 12, "stun": 8, "dash": 16, "block": 10, "cheer": 10, "death": 10, "death_normal": 10,
       "special": 10, "attack_stun": 12}
NO_LOOP = {"jump", "attack", "attack2", "combo", "cast", "shoot", "hurt", "dash", "death", "death_normal",
           "attack_stun", "cheer"}
DEFAULT_FRAMES = {"idle": 6, "walk": 8, "run": 8, "jump": 6, "attack": 6, "attack2": 6, "combo": 10, "cast": 8,
                  "shoot": 7, "hurt": 3, "stun": 6, "dash": 4, "block": 4, "cheer": 6, "death": 10,
                  "death_normal": 8, "special": 8, "attack_stun": 10}

ELEMENTS = {"fire": ("o", "r"), "ice": ("a", "b"), "poison": ("e", "g"), "arcane": ("p", "b"), "light": ("n", "o"),
            "shadow": ("p", "m"), "nature": ("l", "e"), "water": ("b", "a"), "blood": ("c", "r"),
            "electric": ("o", "a")}

SPECIES = {
    # body (length, height), leg (length, width), head radius, neck (dx, dy) from the body's front-top,
    # snout (length, height), ears, tail, gait, special motion, variants (colours / extras)
    "bunny": dict(size=[24, 24], body=(10, 7), leg=(2, 2), head=3.5, neck=(0, -1), snout=(1, 2), ears="long",
                  tail="puff", gait="hop", special="sniff",
                  variants=[dict(fur="n", belly="n"), dict(fur="s", belly="n"), dict(fur="d", belly="n")]),
    "bird": dict(size=[20, 20], body=(7, 5), leg=(3, 1), head=3, neck=(0, -2), snout=(2, 1), ears="none",
                 tail="fan", gait="hop", special="fly",
                 variants=[dict(fur="a", belly="n", beak="o"), dict(fur="w", belly="r", beak="o"),
                           dict(fur="o", belly="n", beak="w")]),
    "boar": dict(size=[32, 28], body=(15, 9), leg=(4, 3), head=4, neck=(1, 1), snout=(3, 3), ears="small",
                 tail="curl", gait="trot", special="charge", tusks=True, mane=True,
                 variants=[dict(fur="w", belly="w"), dict(fur="d", belly="d"), dict(fur="s", belly="s")]),
    "fox": dict(size=[32, 24], body=(13, 6), leg=(4, 2), head=4, neck=(1, -2), snout=(3, 2), ears="pointy",
                tail="brush", gait="trot", special="pounce",
                variants=[dict(fur="r", belly="n", tip="n"), dict(fur="s", belly="n", tip="n"),
                          dict(fur="n", belly="n", tip="n")]),
    "deer": dict(size=[36, 36], body=(15, 7), leg=(8, 2), head=4, neck=(2, -6), snout=(3, 2), ears="leaf",
                 tail="short", gait="trot", special="graze",
                 variants=[dict(fur="d", belly="n", antlers=True), dict(fur="w", belly="n", spots=True)]),
    "wolf": dict(size=[36, 28], body=(16, 7), leg=(5, 2), head=4, neck=(2, -2), snout=(4, 2), ears="pointy",
                 tail="brush", gait="trot", special="howl", mane=True,
                 variants=[dict(fur="s", belly="n"), dict(fur="m", belly="s"), dict(fur="d", belly="n")]),
    "bear": dict(size=[40, 36], body=(19, 11), leg=(5, 4), head=6, neck=(2, 0), snout=(3, 3), ears="round",
                 tail="short", gait="trot", special="stand",
                 variants=[dict(fur="w", belly="d"), dict(fur="m", belly="s"), dict(fur="n", belly="n")]),
}
MUSHROOM_VARIANTS = [dict(cap="r", spots="n", stem="n"), dict(cap="p", spots="n", stem="n"),
                     dict(cap="a", spots="n", stem="n"), dict(cap="d", spots="n", stem="n")]

HAIRS = ("short", "long", "spiky", "bald", "ponytail")
HATS = ("none", "helmet", "hood", "wizard", "band", "horns")
WEAPONS = {"none": 0, "sword": 9, "axe": 8, "spear": 15, "staff": 15, "dagger": 5, "bow": 8, "hammer": 8}
ACTOR_KEYS = ("name", "kind", "species", "variant", "view", "directions", "mirror", "size", "colors", "hair", "hat",
              "weapon", "shield", "cape", "element", "actions", "shadow", "portrait", "gif", "naming", "outline",
              "dir_names", "slash", "plume")


# ----------------------------------------------------------------------------- small helpers

def _hash(x, y, s=0):
    h = (x * 374761393 + y * 668265263 + s * 974634127) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0


def _clamp(v, a=0.0, b=1.0):
    return a if v < a else b if v > b else v


def _ease(u):
    u = _clamp(u)
    return u * u * (3 - 2 * u)


def _lerp(a, b, u):
    return a + (b - a) * u


def _keys(t, pts):
    """Piecewise-linear value over [(t, v), ...] (t in 0..1)."""
    if t <= pts[0][0]:
        return pts[0][1]
    for (t0, v0), (t1, v1) in zip(pts, pts[1:]):
        if t <= t1:
            return _lerp(v0, v1, (t - t0) / ((t1 - t0) or 1))
    return pts[-1][1]


def _mix(c1, c2, u):
    return tuple(int(round(a + (b - a) * u)) for a, b in zip(c1, c2))


def _sin(d):
    return math.sin(math.radians(d))


def _cos(d):
    return math.cos(math.radians(d))


def pascal(s):
    return "".join(p[:1].upper() + p[1:] for p in str(s).replace("-", "_").split("_") if p)


def make_ramp(col, key):
    """'a' -> the palette ramp a0..a3 (dark to light); 'a2' / '#hex' -> a 4-step ramp around that colour."""
    if isinstance(key, str) and len(key) == 1:
        out = []
        for i in range(8):
            try:
                out.append(tuple(col(f"{key}{i}")))
            except Exception:
                break
        if out:
            return out
    c = tuple(col(key))
    return [_mix(c, INK, 0.55), _mix(c, INK, 0.28), c, _mix(c, WHITE, 0.35)]


def tone(r, t=0):
    b = len(r) // 2
    return r[max(0, min(len(r) - 1, b + t))]


def blank(W, H):
    return Image.new("RGBA", (W, H), (0, 0, 0, 0))


def _shift(m, dx, dy):
    out = Image.new("L", m.size, 0)
    out.paste(m, (dx, dy))
    return out


def paint(img, m, r, t=0, shade=True):
    """Fill mask `m` with ramp `r` (base shade `t`), lit from the top-left: a light rim where the up-left
    neighbour is empty and a dark rim where the down-right neighbour is empty."""
    box = (0, 0) + img.size
    img.paste(tone(r, t), box, m)
    if shade:
        dark = ImageChops.subtract(m, _shift(m, -1, -1))
        light = ImageChops.subtract(ImageChops.subtract(m, _shift(m, 1, 1)), dark)
        img.paste(tone(r, t + 1), box, light)
        img.paste(tone(r, t - 1), box, dark)


class Mask:
    def __init__(self, W, H):
        self.m = Image.new("L", (W, H), 0)
        self.d = ImageDraw.Draw(self.m)
        self.W, self.H = W, H

    def ell(self, cx, cy, rx, ry):
        x0, y0 = int(round(cx - rx)), int(round(cy - ry))
        x1, y1 = int(round(cx + rx)) - 1, int(round(cy + ry)) - 1
        if x1 < x0:
            x1 = x0
        if y1 < y0:
            y1 = y0
        self.d.ellipse([x0, y0, x1, y1], fill=255)

    def rect(self, x0, y0, x1, y1):
        self.d.rectangle([int(round(x0)), int(round(y0)), int(round(x1)), int(round(y1))], fill=255)

    def poly(self, pts):
        self.d.polygon([(int(round(x)), int(round(y))) for x, y in pts], fill=255)

    def dot(self, x, y, w=1):
        o = (w - 1) // 2
        x, y = int(round(x)), int(round(y))
        self.d.rectangle([x - o, y - o, x - o + w - 1, y - o + w - 1], fill=255)

    def line(self, p0, p1, w=1):
        (x0, y0), (x1, y1) = p0, p1
        n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
        for i in range(n + 1):
            u = i / n
            self.dot(x0 + (x1 - x0) * u, y0 + (y1 - y0) * u, w)

    def polyline(self, pts, w=1):
        for a, b in zip(pts, pts[1:]):
            self.line(a, b, w)


def outline(img, col, diagonal=False):
    """Ink outline one pixel outside the opaque shape."""
    a = img.getchannel("A").point(lambda v: 255 if v >= 128 else 0)
    grow = a
    offs = [(1, 0), (-1, 0), (0, 1), (0, -1)] + ([(1, 1), (-1, -1), (1, -1), (-1, 1)] if diagonal else [])
    for dx, dy in offs:
        grow = ImageChops.lighter(grow, _shift(a, dx, dy))
    ring = ImageChops.subtract(grow, a)
    out = img.copy()
    out.paste(col, (0, 0) + img.size, ring)
    return out


def squash(img, sx, sy, px, py):
    if abs(sx - 1) < 0.02 and abs(sy - 1) < 0.02:
        return img
    W, H = img.size
    nw, nh = max(1, int(round(W * sx))), max(1, int(round(H * sy)))
    big = img.resize((nw, nh), Image.NEAREST)
    out = blank(W, H)
    out.alpha_composite(big, (int(round(px - px * sx)), int(round(py - py * sy))))
    return out


def rotate(img, deg, px, py, tx=0, ty=0):
    if abs(deg) < 0.5 and not tx and not ty:
        return img
    return img.rotate(deg, resample=Image.NEAREST, center=(px, py), translate=(tx, ty))


def erode(img, amount, seed=7, rise=6):
    """Disintegrate: pixels vanish in a dithered order; some drift upward as bright motes."""
    if amount <= 0:
        return img
    W, H = img.size
    src = img.load()
    out = blank(W, H)
    dst = out.load()
    for y in range(H):
        for x in range(W):
            c = src[x, y]
            if c[3] == 0:
                continue
            th = (BAYER4[y % 4][x % 4] + 0.5) / 16 * 0.6 + _hash(x, y, seed) * 0.4
            if th >= amount:
                dst[x, y] = c
            elif _hash(x, y, seed + 1) < 0.22 and amount < 1:
                k = amount - th
                nx, ny = x + int(round((_hash(x, y, seed + 2) - 0.5) * 4 * k)), y - int(round(rise * k * 2))
                if 0 <= nx < W and 0 <= ny < H and k < 0.45:
                    dst[nx, ny] = _mix(c, WHITE, 0.5)[:3] + (int(255 * (1 - k * 1.8)),)
    return out


def white(img, col=(255, 255, 255, 255)):
    out = blank(*img.size)
    a = img.getchannel("A").point(lambda v: 255 if v >= 128 else 0)
    out.paste(col, (0, 0) + img.size, a)
    return out


def fade(img, alpha):
    out = img.copy()
    a = out.getchannel("A").point(lambda v: int(v * alpha))
    out.putalpha(a)
    return out


def tint(img, c, amount=0.6):
    out = img.copy()
    px = out.load()
    for y in range(out.height):
        for x in range(out.width):
            p = px[x, y]
            if p[3]:
                q = _mix(p[:3], c[:3], amount)
                px[x, y] = q + (p[3],)
    return out


# ----------------------------------------------------------------------------- shared effects

def draw_stars(img, cx, cy, t, col, n=3, rx=6, ry=2):
    """Dizzy stars orbiting an ellipse around (cx, cy); the back half is drawn small."""
    gold, light = tone(col["accent"], 1), WHITE
    for k in range(n):
        a = 2 * math.pi * (t + k / n)
        x, y = cx + rx * math.cos(a), cy + ry * math.sin(a)
        x, y = int(round(x)), int(round(y))
        m = Mask(*img.size)
        if math.sin(a) >= 0:
            m.dot(x, y)
            m.dot(x - 1, y)
            m.dot(x + 1, y)
            m.dot(x, y - 1)
            m.dot(x, y + 1)
            img.paste(gold, (0, 0) + img.size, m.m)
            img.paste(light, (x, y, x + 1, y + 1))
        else:
            img.paste(tone(col["accent"], 0), (x, y, x + 1, y + 1))


def draw_glow(img, x, y, r, er, phase=0.0):
    m = Mask(*img.size)
    m.ell(x, y, r + 1, r + 1)
    img.paste(tone(er, 0)[:3] + (150,), (0, 0) + img.size, m.m)
    m2 = Mask(*img.size)
    m2.ell(x, y, max(1, r - 0.5 + 0.5 * math.sin(phase)), max(1, r - 0.5 + 0.5 * math.sin(phase)))
    img.paste(tone(er, 1), (0, 0) + img.size, m2.m)
    img.paste(WHITE, (int(round(x)), int(round(y)), int(round(x)) + 1, int(round(y)) + 1))


def draw_spores(img, cx, cy, u, r_spore, r_glow):
    """A ring of spores puffing out from (cx, cy); u in 0..1."""
    if u <= 0 or u >= 1:
        return
    R = 3 + u * 11
    for k in range(10):
        a = 2 * math.pi * k / 10 + u * 0.8
        x, y = cx + R * math.cos(a), cy + R * math.sin(a) * 0.55
        m = Mask(*img.size)
        rr = 1.6 * (1 - u) + 0.6
        m.ell(x, y, rr, rr)
        img.paste(tone(r_spore, 1 if k % 2 else 0)[:3] + (int(255 * (1 - u * 0.6)),), (0, 0) + img.size, m.m)
    if u < 0.4:
        m = Mask(*img.size)
        m.ell(cx, cy, 2 + u * 10, 1 + u * 5)
        img.paste(tone(r_glow, 1)[:3] + (int(120 * (1 - u / 0.4)),), (0, 0) + img.size, m.m)


def shadow_img(W, H, x, y, w, h, col):
    img = blank(W, H)
    m = Mask(W, H)
    m.ell(x, y, max(1.5, w / 2), max(1, h / 2))
    img.paste(col, (0, 0, W, H), m.m)
    return img


# ----------------------------------------------------------------------------- humanoid rig

def humanoid_pose(motion, t, i, n, A):
    """Pose for frame i of n (t = i / n). Angles in degrees; positive limb swing = forward."""
    P = dict(dx=0.0, dy=0.0, bob=0, lean=0.0, legs=[(0, 0), (0, 0)], arms=[6, -6], wa=None, plane="v",
             smear=None, rot=0.0, erode=0.0, fx=[], eyes="open", sq=(1.0, 1.0), ghosts=0, glow=None, event=None,
             head=(0, 0), knock=0.0, lie=0.0, alpha=1.0)
    s2 = math.sin(2 * math.pi * t)
    topdown = A["view"] == "topdown"
    slash_h = A["slash"] == "horizontal" if A.get("slash") else topdown
    rest = A["rest"]
    wkind = A["weapon"]
    thrust = wkind in ("spear", "dagger")
    if motion == "idle":
        P["bob"] = -1 if (i * 2 // max(1, n)) % 2 else 0
        P["arms"] = [5 + 4 * s2, -5 - 4 * s2]
        if n >= 6 and i == n - 2:
            P["eyes"] = "closed"
    elif motion in ("walk", "run"):
        sw, lift, asw = (28, 1.0, 26) if motion == "walk" else (44, 2.2, 55)
        P["legs"] = [(sw * s2, max(0.0, s2) * lift), (-sw * s2, max(0.0, -s2) * lift)]
        P["arms"] = [-asw * s2, asw * s2]
        P["bob"] = -int(round(abs(s2) * (1 if motion == "walk" else 1.6)))
        P["lean"] = 0.0 if motion == "walk" else 1.5
        if motion == "run" and wkind != "none":
            P["arms"][0] = 20 - 20 * s2
            P["wa"] = rest + 10 if rest > 90 else rest - 20
    elif motion == "jump":
        if t < 0.17:
            P["sq"] = (1.15, 0.85)
            P["legs"] = [(20, 0), (-20, 0)]
            P["arms"] = [-30, -30]
        elif t < 0.83:
            u = (t - 0.17) / 0.66
            h = math.sin(math.pi * u) * 7
            P["dy"] = -h
            P["legs"] = [(40, 3), (-25, 2)] if u < 0.5 else [(15, 1), (-10, 1)]
            P["arms"] = [150, 140] if u < 0.5 else [100, 90]
            P["sq"] = (0.92, 1.08) if u < 0.3 else (1.0, 1.0)
            P["shadow"] = 1 - 0.55 * h / 7
        else:
            P["sq"] = (1.15, 0.85)
            P["legs"] = [(15, 0), (-15, 0)]
            P["arms"] = [40, 30]
        if i == 1 or (n <= 3 and i == 0):
            P["event"] = "takeoff"
    elif motion in ("attack", "attack2", "combo"):
        sub, u = motion, t
        if motion == "combo":
            sub, u = ("attack", t * 2) if t < 0.5 else ("attack2", (t - 0.5) * 2)
        P.update(_attack_pose(sub, u, n if motion != "combo" else max(2, n // 2), A, slash_h, thrust, rest))
    elif motion == "cast":
        up = _keys(t, [(0, 0), (0.3, 120), (0.55, 150), (0.75, 95), (1, 10)])
        P["arms"] = [up, up * 0.9]
        P["lean"] = _keys(t, [(0, 0), (0.3, -1), (0.6, 1.5), (1, 0)])
        if wkind in ("staff", "spear"):
            P["wa"] = _keys(t, [(0, rest), (0.4, -10), (0.6, 40), (1, rest)])
            P["arms"][0] = 180 - P["wa"] if P["wa"] < 150 else 20
        if 0.25 <= t < 0.75:
            P["glow"] = 1.5 + 1.5 * _clamp((t - 0.25) / 0.3)
        if abs(t - 0.6) < 0.5 / n + 1e-6 and P["event"] is None:
            P["event"] = "spawn"
        P["bob"] = -1 if 0.3 < t < 0.7 else 0
    elif motion == "shoot":
        P["arms"] = [_keys(t, [(0, 20), (0.25, 80), (0.55, 85), (0.7, 70), (1, 20)]),
                     _keys(t, [(0, 10), (0.25, 90), (0.8, 90), (1, 10)])]
        P["draw"] = _keys(t, [(0, 0), (0.25, 0.4), (0.5, 1.0), (0.56, 0), (1, 0)])
        P["lean"] = _keys(t, [(0, 0), (0.5, -1), (0.6, 0.5), (1, 0)])
        if abs(t - 0.56) < 0.5 / n + 1e-6:
            P["event"] = "spawn"
        P["wa"] = None
    elif motion == "hurt":
        k = 1 - t
        P["knock"] = 2.0 * k
        P["lean"] = -2.0 * k
        P["arms"] = [-35 * k + 5, 45 * k - 5]
        P["eyes"] = "hurt"
        P["head"] = (0, -1 if i == 0 else 0)
        if i == 0:
            P["event"] = "hit"
    elif motion == "stun":
        P["dx"] = round(math.sin(2 * math.pi * t))
        P["lean"] = math.sin(2 * math.pi * t) * 0.8
        P["arms"] = [14, -14]
        P["eyes"] = "dizzy"
        P["fx"] = [("stars", t)]
        P["bob"] = 0 if i % 2 else -1
    elif motion == "dash":
        P["lean"] = 2.5
        P["legs"] = [(60, 2), (-50, 1)]
        P["arms"] = [-55, -40]
        P["ghosts"] = 2 if t < 0.75 else 1
        P["fx"] = [("dust", t)]
        if wkind != "none":
            P["wa"] = rest + 20 if rest > 90 else 100
    elif motion == "block":
        P["arms"] = [40, 85]
        P["lean"] = -0.8
        P["legs"] = [(15, 0), (-15, 0)]
        if A["shield"]:
            P["shield_up"] = True
        elif wkind != "none":
            P["wa"] = 20
            P["arms"][0] = 100
        P["sq"] = (1.04, 0.96) if i == 0 else (1.0, 1.0)
    elif motion == "cheer":
        up = _keys(t, [(0, 10), (0.3, 165), (0.7, 165), (1, 40)])
        P["arms"] = [up, up]
        P["dy"] = -math.sin(math.pi * _clamp((t - 0.15) / 0.6)) * 4
        P["shadow"] = 1 + P["dy"] / 10
        if wkind != "none":
            P["wa"] = 0 if 0.2 < t < 0.85 else rest
    elif motion in ("death", "death_normal"):
        if t < 0.2:
            k = t / 0.2
            P["knock"] = 1.5 * k
            P["lean"] = -2 * k
            P["eyes"] = "hurt"
        else:
            P["eyes"] = "x"
            P["lie"] = _ease((t - 0.2) / 0.45)
            P["knock"] = 1.5
        P["arms"] = [-60, 50]
        P["legs"] = [(-10, 0), (15, 0)]
        if motion == "death":
            P["erode"] = _clamp((t - 0.62) / 0.38 * 1.05)
        if P["lie"] >= 1 and P["event"] is None and _keys((i - 1) / n, [(0, 0), (1, 1)]) < 0.65:
            P["event"] = "ground"
        if i == 0:
            P["event"] = "hit"
    return P


def _attack_pose(sub, u, n, A, slash_h, thrust, rest):
    P = {}
    if thrust:
        reach = _keys(u, [(0, 30), (0.3, 10), (0.45, 100), (0.65, 95), (1, 30)])
        P["arms"] = [reach, -10]
        P["wa"] = 90 if sub == "attack" else 70
        P["lean"] = _keys(u, [(0, 0), (0.3, -1), (0.45, 2), (1, 0)])
        P["dx_f"] = _keys(u, [(0, 0), (0.3, -1), (0.45, 3), (0.7, 2), (1, 0)])
        P["thrust"] = reach > 60 and 0.35 < u < 0.7
        P["plane"] = "v"
        if 0.38 <= u < 0.38 + 1.0 / n:
            P["event"] = "strike"
        return P
    if sub == "attack":
        if slash_h:
            a = _keys(u, [(0, 20), (0.3, -50), (0.42, 70), (0.56, 210), (0.8, 200), (1, 120)])
            P["plane"] = "h"
        else:
            a = _keys(u, [(0, rest), (0.3, -45), (0.42, 70), (0.56, 175), (0.8, 165), (1, rest)])
            P["plane"] = "v"
    else:  # attack2: upward / reverse sweep
        if slash_h:
            a = _keys(u, [(0, 200), (0.3, 230), (0.42, 120), (0.56, -20), (0.8, -10), (1, 40)])
            P["plane"] = "h"
        else:
            a = _keys(u, [(0, 170), (0.3, 185), (0.42, 100), (0.56, -10), (0.8, 10), (1, rest)])
            P["plane"] = "v"
    P["wa"] = a
    P["lean"] = _keys(u, [(0, 0), (0.3, -1), (0.48, 2), (0.8, 1), (1, 0)])
    P["dx_f"] = _keys(u, [(0, 0), (0.3, -1), (0.5, 2), (1, 0)])
    P["arms"] = [None, -20]
    return P


def _attack_angle(sub, u, slash_h, rest):
    if sub == "attack":
        if slash_h:
            return _keys(u, [(0, 20), (0.3, -50), (0.42, 70), (0.56, 210), (0.8, 200), (1, 120)])
        return _keys(u, [(0, rest), (0.3, -45), (0.42, 70), (0.56, 175), (0.8, 165), (1, rest)])
    if slash_h:
        return _keys(u, [(0, 200), (0.3, 230), (0.42, 120), (0.56, -20), (0.8, -10), (1, 40)])
    return _keys(u, [(0, 170), (0.3, 185), (0.42, 100), (0.56, -10), (0.8, 10), (1, rest)])


def humanoid_frame(A, d, motion, i, n):
    """One frame of a humanoid for an un-mirrored direction d (S, SE, E, NE, N)."""
    W, H = A["W"], A["H"]
    C = A["colors"]
    t = i / n
    P = humanoid_pose(motion, t, i, n, A)
    topdown = A["view"] == "topdown"
    phi = BASE_PHI[d] if topdown else 90.0
    fx_, fy_ = (_sin(phi), 0.5 * _cos(phi)) if topdown else (1.0, 0.0)
    rx_, ry_ = (-_cos(phi), 0.5 * _sin(phi)) if topdown else (0.0, 0.35)
    wkind = A["weapon"]
    slash_h = (A["slash"] == "horizontal") if A.get("slash") else topdown
    thrust = wkind in ("spear", "dagger")

    # weapon angle and smear for slashes (recomputed here so the previous frame's angle is known)
    sub, u, uprev = motion, t, (i - 1) / n
    if motion == "combo":
        half = max(2, n // 2)
        if i < half:
            sub, u, uprev = "attack", i / half, (i - 1) / half
        else:
            sub, u, uprev = "attack2", (i - half) / (n - half), (i - half - 1) / (n - half)
    if sub in ("attack", "attack2") and wkind not in ("none", "bow") and not thrust:
        P["wa"] = _attack_angle(sub, u, slash_h, A["rest"])
        a_prev = _attack_angle(sub, uprev, slash_h, A["rest"]) if uprev >= 0 else P["wa"]
        P["plane"] = "h" if slash_h else "v"
        if abs(P["wa"] - a_prev) > 60:
            P["smear"] = (a_prev, P["wa"])
            if P.get("event") is None and abs(a_prev - _attack_angle(sub, max(0, uprev - 1 / n), slash_h,
                                                                       A["rest"])) <= 60:
                P["event"] = "strike"
    elif sub in ("attack", "attack2") and wkind in ("none", "bow"):  # punch
        reach = _keys(u, [(0, 20), (0.3, 0), (0.45, 95), (0.7, 90), (1, 20)])
        P["arms"] = [reach, -10]
        P["wa"] = None
        P["punch"] = 0.38 <= u < 0.62
        if 0.38 <= u < 0.38 + 1.0 / n:
            P["event"] = "strike"
    if P.get("wa") is None and wkind not in ("none", "bow") and motion not in ("cast", "cheer"):
        P["wa"] = A["rest"]
    if P.get("wa") == A["rest"] and wkind in ("spear", "staff") and P["arms"][0] is not None:
        P["arms"][0] += 45  # upright poles are held out in front, clear of the face

    k = A["k"]
    ox = A["cx"] + P["dx"] + (P.get("dx_f", 0) - P["knock"]) * fx_
    oy = A["gy"] + P["dy"] + (P.get("dx_f", 0) - P["knock"]) * fy_
    leg_len = 5 * k
    hip_x, hip_y = ox, oy - leg_len
    lean_x = P["lean"] * fx_
    st_x, st_y = hip_x + lean_x, hip_y - 6 * k + P["bob"]
    tw = (6 + 2 * abs(_cos(phi))) * k if topdown else 6 * k
    hr = 6 * k
    hx, hy = st_x + lean_x * 0.3 + P["head"][0], st_y - 5 * k + P["head"][1]
    body = blank(W, H)
    parts = []

    # legs
    for j, al in enumerate((-90, 90)):
        sw, lift = P["legs"][j]
        jx = hip_x + 2 * k * _sin(phi + al)
        dep = -0.5 + 0.2 * _cos(phi + al)
        fxp = jx + leg_len * _sin(sw) * fx_
        fyp = hip_y + leg_len * (_cos(sw) + _sin(sw) * fy_ * 2 * 0.5) - lift
        parts.append((dep, "leg", (jx, hip_y, fxp, fyp, dep)))
    # torso
    parts.append((0.0, "torso", None))
    # arms
    hands = {}
    for j, al in enumerate((-90, 90)):
        sx = st_x + (tw / 2 + 0.5) * _sin(phi + al)
        sy = st_y + 1
        dep = _cos(phi + al) * 0.8 + 0.05
        sw = P["arms"][j]
        if sw is None:  # follows the weapon
            a = P["wa"]
            if P["plane"] == "v":
                sw = 180 - a if -60 <= 180 - a <= 200 else (200 if 180 - a > 200 else -60)
            else:
                sw = 70
        if P["plane"] == "h" and j == 0 and P.get("wa") is not None and motion in ("attack", "attack2", "combo"):
            a = P["wa"]
            dx_, dy_ = _cos(a) * rx_ + _sin(a) * fx_, _cos(a) * ry_ + _sin(a) * fy_
            hxp, hyp = sx + 3.5 * k * dx_, sy + 2.5 * k + 3.5 * k * dy_
        else:
            al_ = 5 * k
            hxp = sx + al_ * _sin(sw) * fx_
            hyp = sy + al_ * (_cos(sw) + _sin(sw) * fy_)
            if topdown and abs(_cos(phi)) > 0.5:  # facing the camera / away: arms hang a little outward
                hxp += 0.8 * _sin(phi + al) * abs(_sin(sw)) * 0
        if P.get("draw") and j == 0:
            hxp -= fx_ * 3 * P["draw"]
            hyp -= fy_ * 3 * P["draw"]
        hands[j] = (hxp, hyp, dep)
        parts.append((dep, "arm", (sx, sy, hxp, hyp, dep, j)))
    # head (+ long hair behind, hat on top)
    if A["hair"] in ("long", "ponytail") and A["hat"] not in ("helmet", "hood"):
        parts.append((-0.95 if _cos(phi) > -0.3 else 0.9, "hairback", None))
    parts.append((1.0, "head", None))
    if A["cape"]:
        parts.append((-0.97 * _cos(phi) if topdown else -0.97, "cape", None))
    if A["shield"]:
        hx1, hy1, dep1 = hands[1]
        parts.append((dep1 + 0.03 if not P.get("shield_up") else max(dep1, 0.5) + 0.06, "shield", None))
    if P.get("wa") is not None and wkind not in ("none", "bow"):
        hxp, hyp, dep0 = hands[0]
        wdep = _sin(phi) + 0.6 * _cos(phi) if topdown else 1.05
        if P["plane"] == "h":
            a = P["wa"]
            wdep = 0.9 if (_cos(a) * ry_ + _sin(a) * fy_) >= -0.05 else -0.9
        if topdown and wdep > 0.3:
            wdep = 1.05  # held in front: drawn over the head too (upright spears and staves)
        parts.append((wdep, "weapon", None))
    if wkind == "bow":
        parts.append((hands[1][2] + 0.04, "bow", None))

    parts.sort(key=lambda p: p[0])
    for dep, kind, data in parts:
        m = Mask(W, H)
        if kind == "leg":
            jx, jy, fxp, fyp, dp = data
            m.line((jx, jy), (fxp, fyp - 1), max(2, int(round(2.4 * k))))
            paint(body, m.m, C["bottom"], -1 if dp < -0.6 else 0)
            b = Mask(W, H)
            bx0 = fxp - 1 + (0.5 * fx_ if abs(fx_) > 0.3 else 0)
            b.rect(bx0, fyp - 1, bx0 + 2 * k, fyp)
            paint(body, b.m, C["boots"], -1 if dp < -0.6 else 0, shade=False)
        elif kind == "torso":
            top, bot = st_y - 1, hip_y + 1
            pts = [(st_x - tw / 2, top + 1), (st_x - tw / 2 + 1, top), (st_x + tw / 2 - 2, top),
                   (st_x + tw / 2 - 1, top + 1), (hip_x + tw / 2 - 1, bot), (hip_x - tw / 2, bot)]
            m.poly(pts)
            paint(body, m.m, C["top"])
            belt = Mask(W, H)
            belt.rect(hip_x - tw / 2, hip_y - 1, hip_x + tw / 2 - 1, hip_y - 1)
            belt.m = ImageChops.multiply(belt.m, m.m)
            paint(body, belt.m, C["accent"], -1, shade=False)
            if topdown and _cos(phi) > 0.3:
                bx = int(round(hip_x - 0.5 + (tw / 2 - 1) * 0.6 * _sin(phi)))
                body.paste(tone(C["accent"], 1), (bx, int(round(hip_y - 1)), bx + 1, int(round(hip_y))))
                cx_ = int(round(st_x - 0.5 + (tw / 2 - 1) * 0.6 * _sin(phi)))
                body.paste(tone(C["top"], -1), (cx_, int(round(top + 1)), cx_ + 1, int(round(top + 3))))
        elif kind == "arm":
            sx, sy, hxp, hyp, dp, j = data
            m.line((sx, sy), (hxp, hyp), max(2, int(round(2 * k))))
            paint(body, m.m, C["top"], -1 if dp < -0.3 else 0)
            hm = Mask(W, H)
            hm.dot(hxp, hyp, max(2, int(round(2 * k))))
            paint(body, hm.m, C["skin"], -1 if dp < -0.3 else 0, shade=False)
            if P.get("punch") and j == 0:
                P["fx"] = P["fx"] + [("speed", hxp, hyp)]
        elif kind == "hairback":
            # un-mirrored views face right or toward / away from the camera: in profile only the back
            # half of the head carries the long hair
            m.rect(hx - hr + 1, hy, hx + hr - 2 - fx_ * (hr - 1), hy + hr + 2 * k)
            if A["hair"] == "ponytail":
                m = Mask(W, H)
                m.line((hx - fx_ * (hr - 1), hy - 1), (hx - fx_ * (hr + 2), hy + hr), 2)
            paint(body, m.m, C["hair"], -1)
        elif kind == "head":
            draw_head(body, A, hx, hy, hr, phi if topdown else 90.0, P["eyes"])
        elif kind == "cape":
            top = st_y
            flut = 1 + (2 if motion in ("run", "dash") else 0) + (1 if motion == "jump" else 0)
            pts = [(st_x - tw / 2 - fx_, top), (st_x + tw / 2 - 1 - fx_, top),
                   (hip_x + tw / 2 + 1 - fx_ * (1 + flut), hip_y + 3 * k), (hip_x - tw / 2 - 1 - fx_ * (1 + flut),
                                                                           hip_y + 3 * k)]
            m.poly(pts)
            paint(body, m.m, C["cape"], -1 if _cos(phi) > 0 else 0)
        elif kind == "shield":
            hx1, hy1, _ = hands[1]
            if P.get("shield_up"):
                hx1, hy1 = hx1 + fx_ * 2, hy1 - 2
            w_ = 2.5 * k * (0.5 + 0.5 * abs(_cos(phi))) if topdown else 1.5 * k
            m.ell(hx1 + 0.5, hy1 + 0.5, w_ + 0.5, 3 * k)
            paint(body, m.m, C["metal"], 0)
            boss = int(round(hx1)), int(round(hy1))
            body.paste(tone(C["accent"], 1), boss + (boss[0] + 1, boss[1] + 1))
        elif kind == "weapon":
            draw_weapon(body, A, hands[0][0], hands[0][1], P["wa"], P["plane"], fx_, fy_, rx_, ry_, k)
        elif kind == "bow":
            hx1, hy1, _ = hands[1]
            pts = [(hx1 + fx_ * 2 * _cos(a) - 0, hy1 - 4 * k * _sin(a) * -1) for a in range(-75, 76, 15)]
            pts = [(hx1 + 2.5 * fx_ * _cos(a), hy1 + 4 * k * _sin(a)) for a in range(-80, 81, 20)]
            m.polyline(pts, 1)
            paint(body, m.m, C["wood"], 0, shade=False)
            s = Mask(W, H)
            dr = P.get("draw", 0)
            mid = (hx1 - fx_ * 2.5 * dr, hy1)
            s.polyline([pts[0], mid, pts[-1]], 1)
            body.paste(tone(C["metal"], 1), (0, 0, W, H), ImageChops.subtract(s.m, m.m))
            if motion == "shoot" and dr > 0.05:
                ar = Mask(W, H)
                ar.line(mid, (mid[0] + fx_ * 7, mid[1] + fy_ * 7), 1)
                paint(body, ar.m, C["wood"], 1, shade=False)

    body = outline(body, A["outline"])
    # whole-body transforms
    body = squash(body, P["sq"][0], P["sq"][1], ox, A["gy"] + P["dy"])
    if P["lie"] > 0:
        body = lie_down(body, P["lie"], ox, A["gy"] + P["dy"], fx_ if abs(fx_) > 0.2 else 1.0, topdown, phi)
    if P["erode"] > 0:
        body = erode(body, P["erode"], seed=3)
    frame = blank(W, H)
    if P["ghosts"]:
        gc = tone(A["elem"], 1)
        for g in range(P["ghosts"], 0, -1):
            gh = tint(body, gc, 0.7)
            gh = fade(gh, 0.45 / g)
            frame.alpha_composite(gh, (int(round(-fx_ * 4 * g)), int(round(-fy_ * 4 * g))))
    frame.alpha_composite(body)
    # effects on top (not outlined)
    if P["smear"] and P.get("wa") is not None:
        draw_smear(frame, A, hands[0][0], hands[0][1], P["smear"], P["plane"], fx_, fy_, rx_, ry_, k)
    if P.get("thrust"):
        tip = (hands[0][0] + fx_ * WEAPONS[wkind] * k, hands[0][1] + fy_ * WEAPONS[wkind] * k)
        sl = Mask(W, H)
        for o in (-1, 1):
            sl.line((tip[0] - fx_ * 6 + ry_ * o * 2 * 0, tip[1] - fy_ * 6 + o * 1.5),
                    (tip[0] - fx_ * 2, tip[1] - fy_ * 2 + o * 1.5), 1)
        frame.paste(WHITE[:3] + (200,), (0, 0, W, H), sl.m)
    if P["glow"]:
        for j in (0, 1):
            draw_glow(frame, hands[j][0], hands[j][1] - 1, P["glow"], A["elem"], phase=i)
    for fx in P["fx"]:
        if fx[0] == "stars":
            draw_stars(frame, hx, hy - hr - 1, fx[1], C)
        elif fx[0] == "speed":
            sl = Mask(W, H)
            for o in (-1, 1):
                sl.line((fx[1] - fx_ * 5, fx[2] + o * 2), (fx[1] - fx_ * 2, fx[2] + o * 2), 1)
            frame.paste(WHITE[:3] + (190,), (0, 0, W, H), sl.m)
        elif fx[0] == "dust":
            dm = Mask(W, H)
            for q in range(3):
                dxq = -fx_ * (3 + q * 3 + fx[1] * 4)
                dm.ell(ox + dxq, A["gy"] - 1 - q % 2, 1.5 - q * 0.3, 1.2)
            frame.paste(tone(C["dust"], 1)[:3] + (170,), (0, 0, W, H), dm.m)
    sh = None
    if A["shadow"] != "none":
        ssc = P.get("shadow", 1.0) if P["lie"] <= 0 else 1.0 + 0.5 * P["lie"]
        sw_ = (10 * k) * ssc
        sh = shadow_img(W, H, A["cx"] + P["dx"] + (P.get("dx_f", 0) - P["knock"]) * fx_
                        - (fx_ * 5 * P["lie"] if not topdown else 0),
                        A["gy"] + 1, sw_, 3 * k * min(1.0, ssc), A["shadow_col"])
        if P["erode"] > 0:
            sh = fade(sh, 1 - P["erode"])
    return frame, sh, P.get("event"), (hx, hy - hr)


def lie_down(img, u, px, py, fsign, topdown, phi):
    """Fall backwards: rotate about the feet, then slide so the body rests on the ground line."""
    sgn = 1 if fsign >= 0 else -1
    deg = 90 * u * sgn
    W, H = img.size
    if topdown and abs(_cos(phi)) > 0.6:  # facing the camera or away: fall sideways, to the left
        deg = 90 * u
        sgn = 1
    out = img.rotate(deg, resample=Image.NEAREST, center=(px, py))
    return out.transform(out.size, Image.AFFINE, (1, 0, -sgn * 7 * u, 0, 1, -2 * u), resample=Image.NEAREST)


def draw_head(img, A, hx, hy, r, phi, eyes):
    C = A["colors"]
    W, H = img.size
    hat = A["hat"]
    hair = A["hair"]
    lam_f = phi  # face longitude: 0 = toward the camera
    skin = Image.new("L", (W, H), 0)
    hairm = Image.new("L", (W, H), 0)
    sp, hp = skin.load(), hairm.load()
    win = 50 if hat == "helmet" else (55 if hat == "hood" else 68)
    for y in range(int(hy - r - 2), int(hy + r + 2)):
        for x in range(int(hx - r - 2), int(hx + r + 2)):
            if not (0 <= x < W and 0 <= y < H):
                continue
            nx, ny = (x + 0.5 - hx) / r, (y + 0.5 - hy) / r
            d2 = nx * nx + ny * ny
            extra = 0.0
            if hat == "hood":
                extra = 0.12
            if hair == "spiky" and hat in ("none", "band") and ny < -0.2:
                ang = math.atan2(nx, -ny)
                extra = 0.28 * max(0.0, math.cos(ang * 5 + 0.6)) ** 2
            if d2 > (1 + extra) ** 2:
                continue
            z = math.sqrt(max(0.0, 1 - min(1.0, d2)))
            lam = math.degrees(math.atan2(nx, z))
            dl = abs((lam - lam_f + 180) % 360 - 180)
            face = dl < win and ny > (-0.28 if hat == "none" or hat == "band" or hat == "horns" else -0.1) and d2 <= 1
            if hat == "helmet":
                face = face and ny < 0.55
            if hair == "bald" and hat in ("none", "band", "horns"):
                face = d2 <= 1
            if face:
                sp[x, y] = 255
            else:
                hp[x, y] = 255
    paint(img, skin, C["skin"])
    if hat == "helmet":  # visor slit across the face opening
        y = int(math.floor(hy + r * 0.12))
        slit = Mask(W, H)
        slit.rect(hx - r, y, hx + r, y + 1)
        img.paste(tone(C["metal"], -2), (0, 0, W, H), ImageChops.multiply(slit.m, skin))
        sp2 = skin.load()
        for yy in range(H):
            for xx in range(W):
                if sp2[xx, yy] and abs(yy - y - 0.5) > 1:
                    hp[xx, yy] = 255
        skin = ImageChops.subtract(skin, hairm)
    hr_ramp = C["metal"] if hat == "helmet" else (C["cape"] if hat == "hood" else C["hair"])
    paint(img, hairm, hr_ramp)
    # eyes
    for s in (-1, 1):
        lam = lam_f + s * 28
        if _cos(lam) < 0.2 or (hat == "helmet" and _cos(lam) < 0.35):
            continue
        ex = hx + r * 0.78 * _sin(lam)
        ey = hy + r * 0.12
        ex, ey = int(math.floor(ex)), int(math.floor(ey))
        if eyes == "open":
            img.paste(A["eye"], (ex, ey, ex + 1, ey + 2))
        elif eyes == "closed":
            img.paste(A["eye"], (ex, ey + 1, ex + 1, ey + 2))
        elif eyes == "hurt":
            img.paste(A["eye"], (ex - (1 if s < 0 else 0), ey + 1, ex + (1 if s > 0 else 0) + 1, ey + 2))
        elif eyes == "x":
            img.paste(A["eye"], (ex, ey, ex + 1, ey + 1))
            img.paste(A["eye"], (ex + 1, ey + 1, ex + 2, ey + 2))
            img.paste(A["eye"], (ex - 1, ey + 1, ex, ey + 2))
        elif eyes == "dizzy":
            img.paste(A["eye"], (ex, ey, ex + 1, ey + 1))
            img.paste(tone(C["skin"], -1), (ex, ey + 1, ex + 1, ey + 2))
    if hat == "band":
        y = int(round(hy - r * 0.35))
        m = Mask(W, H)
        m.rect(hx - r, y, hx + r - 1, y)
        m.m = ImageChops.multiply(m.m, ImageChops.lighter(skin, hairm))
        paint(img, m.m, C["accent"], 0, shade=False)
    if hat == "horns":
        for s in (-1, 1):
            lam = lam_f + s * 70
            if _cos(lam) < -0.5:
                continue
            bx = hx + r * 0.7 * _sin(lam)
            m = Mask(W, H)
            m.polyline([(bx, hy - r * 0.6), (bx + s * 1.5 * (0.4 + abs(_cos(lam))), hy - r - 2),
                        (bx + s * 2.5 * (0.3 + abs(_cos(lam))), hy - r - 3)], 2)
            paint(img, m.m, C["horn"], 1)
    if hat == "wizard":
        bx = hx - _sin(phi) * 1.5
        m = Mask(W, H)
        m.ell(hx, hy - r * 0.55, r + 2, 1.6)
        paint(img, m.m, C["cape"], -1)
        m2 = Mask(W, H)
        m2.poly([(hx - r + 1, hy - r * 0.55), (hx + r - 1, hy - r * 0.55), (bx - _sin(phi) * 3, hy - r - 7)])
        paint(img, m2.m, C["cape"], 0)
        m3 = Mask(W, H)
        m3.rect(hx - r + 2, hy - r * 0.55 - 1, hx + r - 2, hy - r * 0.55 - 1)
        m3.m = ImageChops.multiply(m3.m, m2.m)
        paint(img, m3.m, C["accent"], 1, shade=False)
    if hat == "helmet" and A.get("plume"):
        m = Mask(W, H)
        bx = hx - _sin(phi) * 1
        m.polyline([(bx, hy - r), (bx - _sin(phi) * 2, hy - r - 3), (bx - _sin(phi) * 5, hy - r - 2)], 2)
        paint(img, m.m, C["cape"], 0)


def _wdir(a, plane, fx_, fy_, rx_, ry_):
    if plane == "h":
        return _cos(a) * rx_ + _sin(a) * fx_, _cos(a) * ry_ + _sin(a) * fy_
    # raised weapons lean a little toward the hand's side so they don't cover the face in top-down views
    lean = 0.35 * max(0.0, _cos(a)) if fy_ else 0.0
    return _sin(a) * fx_ + lean * rx_, -_cos(a) + _sin(a) * fy_


def draw_weapon(img, A, hx, hy, a, plane, fx_, fy_, rx_, ry_, k):
    W, H = img.size
    C = A["colors"]
    w = A["weapon"]
    L = WEAPONS[w] * k
    dx, dy = _wdir(a, plane, fx_, fy_, rx_, ry_)
    nrm = math.hypot(dx, dy) or 1
    ux, uy = dx / nrm, dy / nrm
    flat = 0.55 + 0.45 * nrm if plane == "h" else 1.0  # foreshortening in the ground plane
    tip = (hx + dx * L, hy + dy * L)
    if w in ("sword", "dagger"):
        g0 = (hx + ux * 1.2 - uy * 1.6, hy + uy * 1.2 + ux * 1.6)
        g1 = (hx + ux * 1.2 + uy * 1.6, hy + uy * 1.2 - ux * 1.6)
        bl = Mask(W, H)
        bl.line((hx + ux * 1.5, hy + uy * 1.5), tip, 2 if w == "sword" and flat > 0.7 else 1)
        paint(img, bl.m, C["metal"], 1)
        gm = Mask(W, H)
        gm.line(g0, g1, 1)
        paint(img, gm.m, C["accent"], 0, shade=False)
        pm = Mask(W, H)
        pm.line((hx - ux * 1.5, hy - uy * 1.5), (hx, hy), 1)
        paint(img, pm.m, C["wood"], -1, shade=False)
    elif w in ("axe", "hammer"):
        sh = Mask(W, H)
        sh.line((hx - ux * 1.5, hy - uy * 1.5), tip, 1)
        paint(img, sh.m, C["wood"], 0, shade=False)
        hd = Mask(W, H)
        bx, by = hx + dx * (L - 1.5), hy + dy * (L - 1.5)
        if w == "axe":
            hd.poly([(bx - ux * 1.5, by - uy * 1.5), (bx + ux * 1.5, by + uy * 1.5),
                     (bx + ux * 2.5 - uy * 3.5, by + uy * 2.5 + ux * 3.5),
                     (bx - ux * 2.5 - uy * 3.5, by - uy * 2.5 + ux * 3.5)])
        else:
            hd.line((bx - uy * 2.5, by + ux * 2.5), (bx + uy * 2.5, by - ux * 2.5), 3)
        paint(img, hd.m, C["metal"], 0)
    elif w in ("spear", "staff"):
        sh = Mask(W, H)
        sh.line((hx - ux * 3, hy - uy * 3), tip, 1)
        paint(img, sh.m, C["wood"], 0, shade=False)
        if w == "spear":
            tm = Mask(W, H)
            tm.line((tip[0] - ux * 2, tip[1] - uy * 2), (tip[0] + ux * 1, tip[1] + uy * 1), 2)
            paint(img, tm.m, C["metal"], 1, shade=False)
        else:
            om = Mask(W, H)
            om.ell(tip[0] + 0.5, tip[1] + 0.5, 1.6 * k, 1.6 * k)
            paint(img, om.m, A["elem"], 0)


def draw_smear(img, A, hx, hy, arc, plane, fx_, fy_, rx_, ry_, k):
    """A crescent of the weapon's sweep between the previous and current angle."""
    W, H = img.size
    a0, a1 = arc
    L = WEAPONS[A["weapon"]] * k
    steps = max(3, int(abs(a1 - a0) / 8))
    outer, inner = [], []
    for s in range(steps + 1):
        a = _lerp(a0, a1, s / steps)
        dx, dy = _wdir(a, plane, fx_, fy_, rx_, ry_)
        w = 0.25 + 0.75 * (s / steps)
        outer.append((hx + dx * (L + 0.5), hy + dy * (L + 0.5)))
        inner.append((hx + dx * (L - 1.5 - 3 * w), hy + dy * (L - 1.5 - 3 * w)))
    m = Mask(W, H)
    m.poly(outer + inner[::-1])
    m.polyline(outer, 1)
    edge = Mask(W, H)
    edge.polyline(outer[len(outer) // 3:], 1)
    img.paste(tone(A["elem"], 1)[:3] + (210,), (0, 0, W, H), m.m)
    img.paste(WHITE, (0, 0, W, H), edge.m)


# ----------------------------------------------------------------------------- animal rig

def animal_pose(motion, t, i, n, A):
    P = dict(dx=0.0, dy=0.0, pitch=0.0, head=(0.0, 0.0), legs=[0, 0, 0, 0], lift=[0, 0, 0, 0], eyes="open",
             mouth=0, tail=0.0, ear=0.0, sq=(1.0, 1.0), fx=[], event=None, wing=0.0, fold=0.0, rear=0.0,
             shadow=1.0, erode=0.0)
    sp = A["species"]
    gait = A["gait"]
    s2 = math.sin(2 * math.pi * t)
    if motion == "idle":
        P["sq"] = (1.0, 1.0 if (i * 2 // max(1, n)) % 2 == 0 else 0.94)
        P["tail"] = s2
        P["ear"] = 1.0 if i == n // 2 else 0.0
        P["head"] = (0, 0.5 if (i * 2 // max(1, n)) % 2 else 0)
        if n >= 6 and i == n - 1:
            P["eyes"] = "closed"
        if sp == "bird":
            P["head"] = (1 if i % 4 == 2 else 0, 1 if i % 4 == 2 else 0)
    elif motion in ("walk", "run"):
        fast = motion == "run"
        if gait == "hop" or sp == "bird":
            u = (t * (2 if fast and sp == "bird" else 1)) % 1
            h = math.sin(math.pi * u) * (3 if not fast else 4)
            P["dy"] = -h
            P["shadow"] = 1 - 0.08 * h
            sw = 35 * math.cos(2 * math.pi * u)
            P["legs"] = [sw, sw, -sw, -sw]
            P["sq"] = (1.08, 0.92) if u < 0.12 or u > 0.88 else (0.96, 1.05)
            P["ear"] = -0.6 * math.sin(math.pi * u)
        else:
            amp = 32 if fast else 24
            ph = [0.0, 0.5, 0.5, 0.0] if not fast else [0.0, 0.12, 0.5, 0.62]
            P["legs"] = [amp * math.sin(2 * math.pi * (t + p)) for p in ph]
            P["lift"] = [max(0.0, math.sin(2 * math.pi * (t + p))) * (1.5 if fast else 1) for p in ph]
            P["dy"] = -abs(s2) * (1.2 if fast else 0.6)
            if fast:
                P["pitch"] = 1.0 * math.sin(2 * math.pi * t)
                P["head"] = (0.5, 0.5 * math.sin(2 * math.pi * t))
        P["tail"] = s2 * (1.5 if fast else 1)
        if sp == "bird" and fast:
            P["wing"] = 0.6 + 0.4 * s2
    elif motion == "attack":
        if sp == "bear":
            up = _keys(t, [(0, 0), (0.35, 1), (0.55, 0.3), (1, 0)])
            P["rear"] = up * 0.45
            P["paw"] = _keys(t, [(0, 0), (0.35, -60), (0.5, 80), (1, 0)])
            P["mouth"] = 1 if 0.2 < t < 0.6 else 0
            if 0.45 <= t < 0.45 + 1 / n:
                P["event"] = "strike"
            P["smear_paw"] = 0.4 <= t < 0.62
        else:
            P["dx"] = _keys(t, [(0, 0), (0.3, -1.5), (0.45, 3.5), (0.7, 2.5), (1, 0)])
            P["head"] = (_keys(t, [(0, 0), (0.3, -1), (0.45, 2), (1, 0)]),
                         _keys(t, [(0, 0), (0.3, -1), (0.45, 1.5 if sp in ("boar", "deer") else 0.5), (1, 0)]))
            P["mouth"] = 1 if 0.35 < t < 0.65 and sp not in ("boar", "deer") else 0
            P["pitch"] = _keys(t, [(0, 0), (0.3, -1), (0.45, 1.5), (1, 0)])
            P["legs"] = [_keys(t, [(0, 0), (0.3, -15), (0.45, 30), (1, 0)])] * 2 + \
                        [_keys(t, [(0, 0), (0.3, 20), (0.45, -30), (1, 0)])] * 2
            if 0.4 <= t < 0.4 + 1 / n:
                P["event"] = "strike"
            P["bite"] = 0.4 <= t < 0.62
    elif motion == "hurt":
        kk = 1 - t
        P["dx"] = -2.5 * kk
        P["head"] = (-1 * kk, -1 * kk)
        P["eyes"] = "hurt"
        P["ear"] = -1
        P["sq"] = (0.94, 1.04) if i == 0 else (1.0, 1.0)
        if i == 0:
            P["event"] = "hit"
    elif motion == "stun":
        P["dx"] = round(math.sin(2 * math.pi * t))
        P["eyes"] = "dizzy"
        P["fx"] = [("stars", t)]
        P["ear"] = -1
        P["head"] = (0, 1)
    elif motion == "death":
        u = _ease(t / 0.6)
        P["fold"] = u
        P["dy"] = 0.0
        P["head"] = (-0.5 * u, 2.5 * u)
        P["eyes"] = "hurt" if t < 0.15 else "x"
        P["ear"] = -1
        P["tail"] = -1
        if i == 0:
            P["event"] = "hit"
        if u >= 1 and _ease((i - 1) / n / 0.6) < 1:
            P["event"] = "ground"
    elif motion == "special":
        sp_m = A["special"]
        if sp_m == "fly":
            P["dy"] = -6 - 1.5 * s2
            P["wing"] = s2
            P["legs"] = [60, 60, 60, 60]
            P["shadow"] = 0.55
        elif sp_m == "sniff":
            P["head"] = (0.5 if i % 2 else 0, 0.5 if i % 2 else 0)
            P["ear"] = 0.8 * s2
            P["sq"] = (1.0, 0.96)
        elif sp_m == "charge":
            amp = 36
            ph = [0.0, 0.12, 0.5, 0.62]
            P["legs"] = [amp * math.sin(2 * math.pi * (t + p)) for p in ph]
            P["lift"] = [max(0.0, math.sin(2 * math.pi * (t + p))) * 1.5 for p in ph]
            P["head"] = (1.5, 2.0)
            P["pitch"] = 1.0
            P["fx"] = [("dust", t)]
        elif sp_m == "pounce":
            if t < 0.3:
                P["sq"] = (1.08, 0.86)
                P["head"] = (0, 1)
            else:
                u = (t - 0.3) / 0.7
                P["dy"] = -math.sin(math.pi * u) * 6
                P["dx"] = u * 4
                P["legs"] = [50, 50, -50, -50] if u < 0.6 else [30, 30, -10, -10]
                P["pitch"] = 1 if u < 0.5 else -1
                P["shadow"] = 1 - 0.07 * -P["dy"]
        elif sp_m == "graze":
            down = _keys(t, [(0, 0), (0.25, 1), (0.8, 1), (1, 0)])
            P["graze"] = down
            P["mouth"] = 1 if (0.3 < t < 0.8 and i % 2) else 0
        elif sp_m == "howl":
            up = _keys(t, [(0, 0), (0.25, 1), (0.85, 1), (1, 0)])
            P["howl"] = up
            P["mouth"] = 1 if 0.25 < t < 0.85 else 0
            P["sq"] = (0.97, 1.03) if up > 0.5 else (1.0, 1.0)
            P["fx"] = [("notes", t)] if 0.3 < t < 0.85 else []
        elif sp_m == "stand":
            up = _keys(t, [(0, 0), (0.3, 1), (0.75, 1), (1, 0)])
            P["rear"] = up
            P["mouth"] = 1 if 0.35 < t < 0.75 else 0
    return P


def animal_frame(A, motion, i, n):
    W, H = A["W"], A["H"]
    C = A["colors"]
    sp = SPECIES[A["species"]]
    t = i / n
    P = animal_pose(motion, t, i, n, A)
    bl, bh = sp["body"]
    ll, lw = sp["leg"]
    r = sp["head"]
    bird = A["species"] == "bird"
    gy = A["gy"]
    bx = A["cx"] - 1 + P["dx"] - (2 if A["species"] in ("deer", "wolf") else 0)
    fold = P["fold"]
    by = gy - ll - bh / 2 + 1 + P["dy"] + fold * (ll - 0.5)
    body = blank(W, H)
    fur, belly = C["fur"], C["belly"]
    parts = []
    rear = P["rear"]
    # legs: 0 front-near, 1 front-far, 2 back-near, 3 back-far
    fxj, bxj = bx + bl / 2 - 3, bx - bl / 2 + 3
    jy = by + bh / 2 - 2
    for j in range(4 if not bird else 2):
        front = j in (0, 1)
        near = j in (0, 2)
        x0 = (fxj if front else bxj) + (0 if near else 1)
        if bird:
            x0 = bx + (0 if j == 0 else -1)
        y0 = jy
        sw = P["legs"][j]
        if fold > 0:
            sw = _lerp(sw, (75 if front else -75), fold)
        lift = P["lift"][j]
        L = ll * (1 - 0.4 * fold)
        if rear > 0 and front:
            sw = _lerp(sw, 100, rear)
            L = ll * 0.8
        xf = x0 + L * _sin(sw)
        yf = y0 + L * _cos(sw) - lift
        dep = 0.5 if near else -0.5
        parts.append((dep, "leg", (x0, y0, xf, yf, near, front)))
    parts.append((0.0, "body", None))
    parts.append((0.6, "head", None))
    parts.append((-0.6 if not bird else 0.7, "tail", None))
    if bird:
        parts.append((0.65, "wing", None))
    parts.sort(key=lambda p: p[0])

    pitch = P["pitch"]
    # head position
    graze = P.get("graze", 0.0)
    howl = P.get("howl", 0.0)
    ndx, ndy = sp["neck"]
    hx = bx + bl / 2 + ndx + P["head"][0] + graze * 2
    hy = by - bh / 2 + ndy + P["head"][1] + pitch + graze * (ll + bh / 2 + 1 - ndy) - howl * 3
    rot_body = 0.0
    if rear > 0:
        rot_body = 50 * rear
    for dep, kind, data in parts:
        m = Mask(W, H)
        if kind == "leg":
            x0, y0, xf, yf, near, front = data
            if bird:
                m.line((x0, y0), (xf, yf), 1)
                paint(body, m.m, C["beak"], 0, shade=False)
                body.paste(tone(C["beak"], -1), (int(round(xf)), int(round(yf)), int(round(xf)) + 2,
                                                 int(round(yf)) + 1))
                continue
            kx = (x0 + xf) / 2 + (0.6 if front else -0.8)
            ky = (y0 + yf) / 2
            m.polyline([(x0, y0), (kx, ky), (xf, yf)], lw)
            paint(body, m.m, fur, 0 if near else -1)
            hoof = Mask(W, H)
            hoof.rect(xf - lw / 2, yf - 0.5, xf - lw / 2 + lw - 1 + (1 if lw >= 3 else 0), yf)
            paint(body, hoof.m, C["hoof"], -1 if not near else 0, shade=False)
        elif kind == "body":
            top = by - bh / 2
            m.ell(bx + 0.5, by + 0.5 - pitch * 0.3, bl / 2, bh / 2)
            if A["species"] in ("boar", "bear"):
                m.ell(bx - bl * 0.12, by - pitch * 0.2, bl * 0.42, bh * 0.52)
            paint(body, m.m, fur)
            bm = Mask(W, H)
            bm.ell(bx + 1, by + bh * 0.35, bl * 0.38, bh * 0.28)
            bm.m = ImageChops.multiply(bm.m, m.m)
            if C["belly"] is not C["fur"]:
                paint(body, bm.m, belly, 1, shade=False)
            if A.get("spots"):
                for q in range(5):
                    sx = int(round(bx - bl / 2 + 3 + q * (bl - 6) / 4))
                    sy = int(round(top + 2 + (q % 2)))
                    body.paste(tone(C["belly"], 1), (sx, sy, sx + 1, sy + 1))
            if sp.get("mane"):
                mm = Mask(W, H)
                for q in range(int(bl * 0.6)):
                    x = bx + bl / 2 - 2 - q
                    if q % 2 == 0:
                        mm.dot(x, top - 0.5 + pitch * 0.2)
                paint(body, mm.m, fur, -1, shade=False)
        elif kind == "head":
            draw_animal_head(body, A, sp, hx, hy, r, P, bx, by, bl, bh)
        elif kind == "tail":
            draw_tail(body, A, sp, bx - bl / 2, by - bh / 4 + pitch * 0.3, P)
        elif kind == "wing":
            w = P["wing"]
            wx, wy = bx - 1, by - 1
            if abs(w) < 0.01 and motion != "special":
                m.ell(wx - 0.5, wy + 0.5, 3, 2)
            else:
                tipy = wy - 4 * w
                m.poly([(wx + 2, wy - 1), (wx - 2, wy), (wx - 3, tipy), (wx + 1, tipy - 1 if w > 0 else tipy + 1)])
            paint(body, m.m, fur, -1)
    if P.get("paw") is not None and A["species"] == "bear":
        pass
    body = outline(body, A["outline"])
    if rot_body:
        body = rotate(body, rot_body, bx - bl / 2 + 2, gy)
    body = squash(body, P["sq"][0], P["sq"][1], bx, gy)
    frame = blank(W, H)
    frame.alpha_composite(body)
    if P.get("bite"):
        sm = Mask(W, H)
        cx_, cy_ = hx + r + sp["snout"][0] + 1, hy + 1
        sm.polyline([(cx_, cy_ - 3), (cx_ + 2, cy_ - 1), (cx_ + 2, cy_ + 1), (cx_, cy_ + 3)], 1)
        frame.paste(WHITE[:3] + (220,), (0, 0, W, H), sm.m)
    if P.get("smear_paw"):
        sm = Mask(W, H)
        cx_, cy_ = hx + 2, hy + 3
        for q in range(3):
            sm.line((cx_ + q * 2, cy_ - 4 + q), (cx_ + 3 + q * 2, cy_ + 3 + q), 1)
        frame.paste(WHITE[:3] + (220,), (0, 0, W, H), sm.m)
    for fx in P["fx"]:
        if fx[0] == "stars":
            draw_stars(frame, hx, hy - r - 2, fx[1], C, rx=max(4, r + 1))
        elif fx[0] == "dust":
            dm = Mask(W, H)
            for q in range(3):
                dm.ell(bx - bl / 2 - 2 - q * 3 - fx[1] * 3, gy - 1 - q % 2, 1.6 - q * 0.3, 1.2)
            frame.paste(tone(C["dust"], 1)[:3] + (170,), (0, 0, W, H), dm.m)
        elif fx[0] == "notes":
            u = (fx[1] - 0.3) / 0.55
            for q in range(2):
                uu = (u + q * 0.5) % 1
                x, y = int(round(hx + 3 + uu * 4)), int(round(hy - r - 2 - uu * 6))
                if 0 <= x < W - 1 and 0 <= y < H - 2:
                    frame.paste(tone(C["accent"], 1)[:3] + (int(255 * (1 - uu)),), (x, y, x + 1, y + 2))
    sh = shadow_img(W, H, bx, gy + 1, (bl + 2) * P["shadow"], 3 * min(1.0, P["shadow"]), A["shadow_col"])
    return frame, sh, P.get("event"), (hx, hy - r)


def draw_animal_head(img, A, sp, hx, hy, r, P, bx, by, bl, bh):
    W, H = img.size
    C = A["colors"]
    fur = C["fur"]
    kind = A["species"]
    howl = P.get("howl", 0.0)
    # neck
    nm = Mask(W, H)
    nm.line((bx + bl / 2 - 2, by - bh / 2 + 2), (hx, hy + 1), max(2, int(r * 1.3)))
    paint(img, nm.m, fur, 0)
    # ears behind the head
    ear = P["ear"]
    em = Mask(W, H)
    et = sp["ears"]
    if et == "long":
        for s, off in ((0, 0), (1, -1.5)):
            tilt = -1.5 + ear * 1.5
            em.line((hx - 1 + off, hy - r + 1), (hx - 2 + off + tilt, hy - r - 5), 2)
    elif et == "pointy":
        for off in (0, -2):
            em.poly([(hx - 1 + off, hy - r + 2), (hx + 1.5 + off, hy - r + 1), (hx + off - ear, hy - r - 2.5)])
    elif et == "round":
        em.ell(hx - 1, hy - r + 1, 1.8, 1.8)
        em.ell(hx - 3.5, hy - r + 1.5, 1.6, 1.6)
    elif et == "small":
        em.poly([(hx - 2, hy - r + 2), (hx + 0.5, hy - r + 1), (hx + 1.5 + ear, hy - r - 1.5)])
    elif et == "leaf":
        em.poly([(hx - 2, hy - r + 2), (hx - 1, hy - r + 0.5), (hx - 5 - ear, hy - r - 1.5), (hx - 5, hy - r)])
    paint(img, em.m, fur, -1)
    if et == "long":
        inner = Mask(W, H)
        inner.line((hx - 1, hy - r), (hx - 2.5 + ear * 1.5, hy - r - 4), 1)
        img.paste(tone(C["inner"], 1), (0, 0, W, H), ImageChops.multiply(inner.m, em.m))
    if A.get("antlers"):
        am = Mask(W, H)
        bx_, by_ = hx - 1, hy - r + 1
        am.polyline([(bx_, by_), (bx_ - 1, by_ - 4), (bx_ - 3, by_ - 7)], 1)
        am.polyline([(bx_ - 1, by_ - 4), (bx_ + 1, by_ - 6)], 1)
        am.polyline([(bx_ - 2, by_ - 6), (bx_ - 4, by_ - 6)], 1)
        paint(img, am.m, C["horn"], 1, shade=False)
    # skull
    hm = Mask(W, H)
    hm.ell(hx + 0.5, hy + 0.5, r, r * 0.9)
    paint(img, hm.m, fur)
    # snout (points up when howling)
    sl, sh_ = sp["snout"]
    sm = Mask(W, H)
    if kind == "bird":
        sm.poly([(hx + r - 0.5, hy - 1), (hx + r + sl + 0.5, hy + (0.5 if not P["mouth"] else 0)), (hx + r - 0.5,
                                                                                                    hy + 1)])
        paint(img, sm.m, C["beak"], 0, shade=False)
    else:
        sx = hx + r - 1 + sl / 2 - howl * 1.5
        sy = hy + 1 - howl * (r * 0.7)
        sm.ell(sx + 0.5, sy + 0.5, sl / 2 + 1.2, sh_ / 2 + 0.2)
        paint(img, sm.m, C["belly"] if kind not in ("boar", "bear") else fur, 0 if kind != "bear" else 1)
        nx, ny = int(round(sx + sl / 2 + 0.7)), int(round(sy - 0.2))
        img.paste(C["nose"], (nx, ny, nx + 1, ny + (2 if kind == "boar" else 1)))
        if P["mouth"]:
            mx = int(round(sx - sl / 2))
            img.paste(C["mouth"], (mx, int(round(sy + sh_ / 2)), int(round(sx + sl / 2 + 1)), int(round(sy + sh_ / 2))
                                   + 1))
        if sp.get("tusks"):
            tx, ty = int(round(sx + sl / 2 - 1)), int(round(sy + sh_ / 2))
            img.paste(tone(C["tusk"], 1), (tx, ty - 2, tx + 1, ty + 1))
            img.paste(tone(C["tusk"], 1), (tx + 1, ty - 3, tx + 2, ty - 2))
    # eye
    ex, ey = int(math.floor(hx + r * 0.35)), int(math.floor(hy - r * 0.25))
    eye = P["eyes"]
    eh = 2 if r >= 5 else 1
    if eye == "open":
        img.paste(A["eye"], (ex, ey, ex + 1, ey + eh))
    elif eye in ("closed", "hurt"):
        img.paste(A["eye"], (ex - (1 if eye == "hurt" else 0), ey + eh - 1, ex + 1, ey + eh))
    elif eye == "x":
        img.paste(A["eye"], (ex - 1, ey - 1, ex, ey))
        img.paste(A["eye"], (ex + 1, ey + 1, ex + 2, ey + 2))
        img.paste(A["eye"], (ex, ey, ex + 1, ey + 1))
    elif eye == "dizzy":
        img.paste(A["eye"], (ex, ey, ex + 1, ey + 1))


def draw_tail(img, A, sp, tx, ty, P):
    W, H = img.size
    C = A["colors"]
    tt = sp["tail"]
    w = P["tail"]
    m = Mask(W, H)
    if tt == "puff":
        m.ell(tx - 0.5, ty + 0.5 + w * 0.3, 2, 2)
        paint(img, m.m, C["belly"], 1)
    elif tt == "brush":
        pts = [(tx + 1, ty), (tx - 3, ty + 1 + w * 0.5), (tx - 6, ty - 1 + w), (tx - 8, ty - 3 + w * 1.5)]
        if w < -0.9:
            pts = [(tx + 1, ty), (tx - 3, ty + 2), (tx - 6, ty + 3), (tx - 8, ty + 3)]
        m.polyline(pts, 3)
        paint(img, m.m, C["fur"], 0)
        tm = Mask(W, H)
        tm.dot(pts[-1][0], pts[-1][1], 2)
        img.paste(tone(C["tip"], 1), (0, 0, W, H), ImageChops.multiply(tm.m, m.m))
    elif tt == "curl":
        m.polyline([(tx, ty), (tx - 2, ty - 1 + w * 0.5), (tx - 2, ty + 1)], 1)
        paint(img, m.m, C["fur"], -1, shade=False)
    elif tt == "short":
        m.ell(tx, ty + w * 0.3, 1.6, 1.6)
        paint(img, m.m, C["fur"], 0)
    elif tt == "fan":
        m.poly([(tx + 1, ty), (tx - 4, ty - 1 + w), (tx - 4, ty + 2 + w)])
        paint(img, m.m, C["fur"], -1)


# ----------------------------------------------------------------------------- mushroom rig

def mushroom_pose(motion, t, i, n):
    P = dict(dx=0.0, dy=0.0, cap=(0.0, 0.0), csq=(1.0, 1.0), ssq=(1.0, 1.0), feet=(0.0, 0.0), eyes="open",
             lean=0.0, fx=[], event=None, fall=0.0, puff=0.0)
    s2 = math.sin(2 * math.pi * t)
    if motion == "idle":
        up = (i * 2 // max(1, n)) % 2
        P["cap"] = (0, 1 if up else 0)
        P["ssq"] = (1.0, 0.92 if up else 1.0)
        if n >= 6 and i == n - 1:
            P["eyes"] = "closed"
    elif motion in ("walk", "run"):
        fast = motion == "run"
        P["feet"] = (2 * s2 * (1.4 if fast else 1), -2 * s2 * (1.4 if fast else 1))
        P["dy"] = -abs(s2) * (1.5 if fast else 1)
        P["lean"] = 1.5 if fast else 0.5
        P["cap"] = (0.5 * s2, 0)
    elif motion in ("attack", "combo"):
        u = (t * 2) % 1 if motion == "combo" else t
        P["dx"] = _keys(u, [(0, 0), (0.3, -2), (0.45, 4), (0.65, 3), (1, 0)])
        P["lean"] = _keys(u, [(0, 0), (0.3, -2), (0.45, 3), (1, 0)])
        P["cap"] = (_keys(u, [(0, 0), (0.3, -1), (0.45, 2), (1, 0)]), _keys(u, [(0, 0), (0.45, 1), (1, 0)]))
        P["csq"] = (1.1, 0.88) if 0.42 <= u < 0.6 else (1.0, 1.0)
        P["ssq"] = (1.12, 0.85) if 0.2 <= u < 0.35 else (1.0, 1.0)
        P["eyes"] = "angry"
        if 0.42 <= u < 0.42 + (1 / n) * (2 if motion == "combo" else 1):
            P["event"] = "strike"
            P["fx"] = [("impact",)]
    elif motion == "hurt":
        kk = 1 - t
        P["dx"] = -2.5 * kk
        P["lean"] = -2 * kk
        P["eyes"] = "hurt"
        P["csq"] = (1.08, 0.92) if i == 0 else (1.0, 1.0)
        if i == 0:
            P["event"] = "hit"
    elif motion == "stun":
        P["dx"] = round(math.sin(2 * math.pi * t))
        P["lean"] = 0.8 * s2
        P["eyes"] = "dizzy"
        P["fx"] = [("stars", t)]
    elif motion == "attack_stun":
        P["ssq"] = (_keys(t, [(0, 1), (0.3, 1.15), (0.42, 0.9), (1, 1)]), _keys(t, [(0, 1), (0.3, 0.82),
                                                                                (0.42, 1.12), (1, 1)]))
        P["csq"] = (_keys(t, [(0, 1), (0.3, 1.0), (0.42, 1.2), (0.6, 1.05), (1, 1)]),
                    _keys(t, [(0, 1), (0.3, 0.9), (0.42, 1.15), (0.6, 1.0), (1, 1)]))
        P["dy"] = -_keys(t, [(0, 0), (0.3, 0), (0.42, 3), (0.6, 0), (1, 0)])
        P["eyes"] = "angry" if t < 0.42 else "closed"
        P["puff"] = _clamp((t - 0.38) / 0.62)
        if 0.38 <= t < 0.38 + 1 / n:
            P["event"] = "stun"
    elif motion == "death":
        u = _ease(t / 0.7)
        P["fall"] = u
        P["eyes"] = "hurt" if t < 0.15 else "x"
        if i == 0:
            P["event"] = "hit"
        if u >= 1 and _ease((i - 1) / n / 0.7) < 1:
            P["event"] = "ground"
    return P


def mushroom_frame(A, motion, i, n):
    W, H = A["W"], A["H"]
    C = A["colors"]
    t = i / n
    P = mushroom_pose(motion, t, i, n)
    gy = A["gy"]
    cx = A["cx"] + P["dx"]
    fall = P["fall"]
    # stem
    stem = blank(W, H)
    sw, sh = 9, 8
    sx0 = cx - sw / 2 + P["lean"] * 0.5
    sy1 = gy - 1 + P["dy"]
    m = Mask(W, H)
    for f, fx_ in enumerate(P["feet"]):
        fm = Mask(W, H)
        x = cx + (-2 if f == 0 else 2) + fx_
        lift = max(0.0, -fx_ if f == 0 else fx_) * 0.5 if motion in ("walk", "run") else 0
        fm.ell(x + 0.5, gy - 0.5 - lift + P["dy"] * 0.3, 1.8, 1.2)
        paint(stem, fm.m, C["feet"], -1 if f else 0, shade=False)
    m.poly([(sx0 + 1, sy1 - sh), (sx0 + sw - 1, sy1 - sh), (sx0 + sw, sy1 - 2), (sx0 + sw - 1, sy1),
            (sx0 + 1, sy1), (sx0, sy1 - 2)])
    paint(stem, m.m, C["stem"])
    # face on the stem
    ey = int(round(sy1 - sh + 3))
    for s in (-1, 1):
        ex = int(round(cx + P["lean"] * 0.5 + 1 + s * 1.5))
        e = P["eyes"]
        if e == "open":
            stem.paste(A["eye"], (ex, ey, ex + 1, ey + 2))
        elif e == "angry":
            stem.paste(A["eye"], (ex, ey, ex + 1, ey + 2))
            stem.paste(A["eye"], (ex - s, ey - 1, ex - s + 1, ey))
        elif e in ("closed", "hurt"):
            stem.paste(A["eye"], (ex, ey + 1, ex + 1, ey + 2))
            if e == "hurt":
                stem.paste(A["eye"], (ex + s, ey, ex + s + 1, ey + 1))
        elif e == "x":
            stem.paste(A["eye"], (ex - 1, ey, ex, ey + 1))
            stem.paste(A["eye"], (ex + 1, ey + 2, ex + 2, ey + 3))
            stem.paste(A["eye"], (ex, ey + 1, ex + 1, ey + 2))
        elif e == "dizzy":
            stem.paste(A["eye"], (ex, ey + (i % 2), ex + 1, ey + (i % 2) + 1))
    stem = squash(stem, P["ssq"][0], P["ssq"][1], cx, gy)
    if fall > 0:
        stem = squash(stem, 1 + 0.25 * fall, 1 - 0.45 * fall, cx, gy)
    # cap
    capi = blank(W, H)
    cw, ch = 17, 9
    ccx = cx + P["lean"] + P["cap"][0] + 0.5
    ccy = sy1 - sh - ch / 2 + 2 + P["cap"][1]
    if fall > 0:
        ccx += -6 * fall
        ccy = _lerp(ccy, gy - 3, fall)
    cm = Mask(W, H)
    cm.ell(ccx, ccy, cw / 2, ch / 2)
    cm.rect(ccx - cw / 2 + 1, ccy, ccx + cw / 2 - 2, ccy + ch / 2 - 1.5)
    paint(capi, cm.m, C["cap"])
    rim = Mask(W, H)
    rim.rect(ccx - cw / 2 + 1, ccy + ch / 2 - 1.5, ccx + cw / 2 - 2, ccy + ch / 2 - 1.5)
    rim.m = ImageChops.multiply(rim.m, cm.m)
    paint(capi, rim.m, C["cap"], -2, shade=False)
    for q, (ox, oy, rr) in enumerate(((-4, -1, 1.5), (2, -2.5, 1.2), (5, 0, 1.0), (-1, 1, 0.8))):
        spm = Mask(W, H)
        spm.ell(ccx + ox, ccy + oy, rr, rr)
        capi.paste(tone(C["spots"], 1), (0, 0, W, H), ImageChops.multiply(spm.m, cm.m))
    capi = squash(capi, P["csq"][0], P["csq"][1], ccx, ccy + ch / 2)
    if fall > 0:
        capi = rotate(capi, 25 * fall, ccx, ccy + ch / 2)
    body = blank(W, H)
    body.alpha_composite(stem)
    body.alpha_composite(capi)
    body = outline(body, A["outline"])
    frame = blank(W, H)
    frame.alpha_composite(body)
    head_top = (cx, ccy - ch / 2)
    for fx in P["fx"]:
        if fx[0] == "stars":
            draw_stars(frame, ccx, ccy - ch / 2 - 1, fx[1], C, rx=7)
        elif fx[0] == "impact":
            im = Mask(W, H)
            x = ccx + cw / 2 + 1
            for o in (-3, 0, 3):
                im.line((x, ccy + o * 0.8), (x + 3, ccy + o * 1.3), 1)
            frame.paste(WHITE[:3] + (220,), (0, 0, W, H), im.m)
    if P["puff"] > 0:
        draw_spores(frame, ccx, ccy, P["puff"], C["spore"], C["cap"])
    sh_ = shadow_img(W, H, cx, gy + 1, 12 if fall <= 0 else 12 + 6 * fall, 3, A["shadow_col"])
    return frame, sh_, P.get("event"), head_top


# ----------------------------------------------------------------------------- projectile + portrait

def projectile_frames(A, n_fly=4, n_hit=4):
    er = A["elem"]
    S = 16
    fly, hit = [], []
    for i in range(n_fly):
        img = blank(S, S)
        ph = i / n_fly
        for q in range(3):  # trail
            m = Mask(S, S)
            m.ell(8 - 3 - q * 2.2, 8 + (1 if (i + q) % 2 else 0) * 0.5, 2 - q * 0.5, 1.6 - q * 0.4)
            img.paste(tone(er, 0)[:3] + (int(200 - q * 60),), (0, 0, S, S), m.m)
        m = Mask(S, S)
        rr = 3 + 0.5 * math.sin(2 * math.pi * ph)
        m.ell(9, 8, rr, rr)
        paint(img, m.m, er, 1)
        img.paste(WHITE, (9, 7, 10, 8))
        fly.append(img)
    for i in range(n_hit):
        img = blank(S, S)
        u = (i + 1) / n_hit
        m = Mask(S, S)
        m.ell(8, 8, 2 + u * 6, 2 + u * 6)
        inner = Mask(S, S)
        inner.ell(8, 8, max(0.5, u * 6 - 1.5), max(0.5, u * 6 - 1.5))
        ring = ImageChops.subtract(m.m, inner.m)
        img.paste(tone(er, 1 if u < 0.6 else 0)[:3] + (int(255 * (1 - u * 0.5)),), (0, 0, S, S), ring)
        if u < 0.5:
            c = Mask(S, S)
            c.ell(8, 8, 2.5 * (1 - u), 2.5 * (1 - u))
            img.paste(WHITE, (0, 0, S, S), c.m)
        for q in range(6):
            a = q * math.pi / 3 + 0.3
            x, y = int(round(8 + math.cos(a) * (3 + u * 6))), int(round(8 + math.sin(a) * (3 + u * 6)))
            if 0 <= x < S and 0 <= y < S:
                img.paste(tone(er, 1), (x, y, x + 1, y + 1))
        hit.append(img)
    return fly, hit


def portrait(A, framed=False):
    """A 48x48 head-and-shoulders bust in the actor's colours, looking slightly to the right."""
    S = 48
    C = A["colors"]
    img = blank(S, S)
    sh = Mask(S, S)
    sh.ell(24, 50, 18, 12)
    paint(img, sh.m, C["top"])
    col = Mask(S, S)
    col.poly([(19, 38), (29, 38), (24, 44)])
    paint(img, col.m, C["accent"], 0, shade=False)
    nk = Mask(S, S)
    nk.rect(21, 33, 27, 39)
    paint(img, nk.m, C["skin"], -1, shade=False)
    if A["kind"] == "humanoid" and A["hair"] in ("long", "ponytail") and A["hat"] not in ("helmet", "hood"):
        hb = Mask(S, S)
        hb.rect(11, 20, 37, 40)
        paint(img, hb.m, C["hair"], -1)
    sub = dict(A)
    hy = 25 if A["hat"] == "wizard" else 22
    draw_head(img, sub, 24, hy, 13, 20.0, "open")
    # bigger eyes with a highlight, mouth, cheeks
    for s in (-1, 1):
        lam = 20 + s * 28
        if _cos(lam) < 0.2 or A["hat"] == "helmet":
            continue
        ex = int(math.floor(24 + 13 * 0.78 * _sin(lam)))
        ey = int(math.floor(hy + 13 * 0.12))
        img.paste(A["eye"], (ex - 1, ey - 1, ex + 1, ey + 3))
        img.paste(WHITE, (ex - 1, ey - 1, ex, ey))
        img.paste(tone(C["skin"], -1)[:3] + (170,), (ex - 1, ey + 4, ex + 1, ey + 5))
    mx = int(round(24 + 13 * 0.6 * _sin(20)))
    if A["hat"] != "helmet":
        img.paste(tone(C["skin"], -2), (mx - 1, hy + 8, mx + 2, hy + 9))
    img = outline(img, A["outline"])
    if not framed:
        return img
    F = 52
    fr = blank(F, F)
    m = Mask(F, F)
    m.rect(0, 0, F - 1, F - 1)
    paint(fr, m.m, C["metal"], 0)
    m2 = Mask(F, F)
    m2.rect(2, 2, F - 3, F - 3)
    paint(fr, m2.m, C["bg"], -1, shade=False)
    bg = Mask(F, F)
    bg.ell(F / 2, F / 2 - 4, 18, 16)
    fr.paste(tone(C["bg"], 0), (0, 0, F, F), ImageChops.multiply(bg.m, m2.m))
    inner = blank(F, F)
    inner.alpha_composite(img, (2, 2))
    a = inner.getchannel("A")
    a = ImageChops.multiply(a, m2.m)
    inner.putalpha(a)
    fr.alpha_composite(inner)
    for x, y in ((1, 1), (F - 2, 1), (1, F - 2), (F - 2, F - 2)):
        fr.paste(tone(C["accent"], 1), (x, y, x + 1, y + 1))
    return fr


# ----------------------------------------------------------------------------- spec handling

def _actors(spec):
    a = spec["actor"]
    return a if isinstance(a, list) else [a]


def _actions(a):
    kind = a.get("kind", "humanoid")
    acts = a.get("actions")
    if acts is None:
        acts = {"humanoid": ["idle", "walk", "run", "attack", "hurt", "death"],
                "animal": ["idle", "walk", "run", "attack", "hurt", "death", "special"],
                "mushroom": ["idle", "run", "attack", "hurt", "stun", "attack_stun", "death"]}[kind]
    out = []
    items = acts.items() if isinstance(acts, dict) else [(x, None) for x in acts]
    for name, v in items:
        motion = ALIASES.get(str(name).lower(), str(name).lower())
        cfg = {"frames": None, "label": None, "fps": None, "loop": None}
        if isinstance(v, int):
            cfg["frames"] = v
        elif isinstance(v, dict):
            cfg.update({k: v.get(k) for k in ("frames", "label", "fps", "loop")})
            motion = ALIASES.get(str(v.get("motion", motion)).lower(), str(v.get("motion", motion)).lower())
        elif v is not None:
            raise ValueError(f"actor.actions.{name}: give a frame count or {{frames, label, fps, loop, motion}}")
        out.append((str(name), motion, cfg))
    return out


def validate_actor(spec, col):
    actors = _actors(spec)
    if not actors:
        raise ValueError("actor: give an object or a list of objects")
    names = set()
    for a in actors:
        if not isinstance(a, dict):
            raise ValueError("actor: each actor is an object")
        for k in a:
            if k not in ACTOR_KEYS:
                raise ValueError(f"actor: unknown key '{k}' ({', '.join(ACTOR_KEYS)})")
        kind = a.get("kind", "humanoid")
        if kind not in ("humanoid", "animal", "mushroom"):
            raise ValueError(f"actor.kind '{kind}': humanoid, animal or mushroom")
        nm = a.get("name") or (a.get("species") if kind == "animal" else None) or spec["name"]
        if not all(c.isalnum() or c in "-_" for c in nm):
            raise ValueError(f"actor.name '{nm}': letters, digits, '-' and '_' only")
        if nm in names:
            raise ValueError(f"actor: two actors are named '{nm}'")
        names.add(nm)
        if kind == "animal":
            if a.get("species") not in SPECIES:
                raise ValueError(f"actor '{nm}': species must be one of {', '.join(SPECIES)}")
            nv = len(SPECIES[a["species"]]["variants"])
            if not isinstance(a.get("variant", 0), int) or not 0 <= a.get("variant", 0) < nv:
                raise ValueError(f"actor '{nm}': {a['species']} has variants 0..{nv - 1}")
        if kind == "mushroom" and not 0 <= a.get("variant", 0) < len(MUSHROOM_VARIANTS):
            raise ValueError(f"actor '{nm}': mushroom variants 0..{len(MUSHROOM_VARIANTS) - 1}")
        view = a.get("view", "side")
        if view not in ("side", "topdown"):
            raise ValueError(f"actor '{nm}': view is 'side' or 'topdown'")
        if kind != "humanoid" and view != "side":
            raise ValueError(f"actor '{nm}': only humanoids have a top-down view")
        dirs = a.get("directions", 8 if view == "topdown" else 1)
        if dirs not in (1, 4, 8) or (view == "side" and dirs != 1):
            raise ValueError(f"actor '{nm}': directions is 4 or 8 for topdown, 1 for side (use mirror for left)")
        size = a.get("size")
        if size is not None and not (isinstance(size, list) and len(size) == 2 and all(
                isinstance(v, int) and 16 <= v <= 96 for v in size)):
            raise ValueError(f"actor '{nm}': size is [w, h], 16..96 px")
        if a.get("hair", "short") not in HAIRS:
            raise ValueError(f"actor '{nm}': hair is one of {', '.join(HAIRS)}")
        if a.get("hat", "none") not in HATS:
            raise ValueError(f"actor '{nm}': hat is one of {', '.join(HATS)}")
        if a.get("weapon", "none") not in WEAPONS:
            raise ValueError(f"actor '{nm}': weapon is one of {', '.join(WEAPONS)}")
        if a.get("element", "fire") not in ELEMENTS:
            raise ValueError(f"actor '{nm}': element is one of {', '.join(ELEMENTS)}")
        if a.get("shadow", "separate") not in ("separate", "baked", "none"):
            raise ValueError(f"actor '{nm}': shadow is separate, baked or none")
        if a.get("slash") not in (None, "vertical", "horizontal"):
            raise ValueError(f"actor '{nm}': slash is vertical or horizontal")
        if a.get("naming") not in (None, "Name-Action", "action_Direction", "name_action"):
            raise ValueError(f"actor '{nm}': naming is Name-Action, action_Direction or name_action")
        if a.get("dir_names", "words") not in ("words", "compass"):
            raise ValueError(f"actor '{nm}': dir_names is words (Down, UpLeft...) or compass (S, NW...)")
        vocab = {"humanoid": HUMAN_MOTIONS, "animal": ANIMAL_MOTIONS, "mushroom": MUSHROOM_MOTIONS}[kind]
        acts = _actions(a)
        if not acts:
            raise ValueError(f"actor '{nm}': actions is empty")
        for name, motion, cfg in acts:
            if motion not in vocab:
                raise ValueError(f"actor '{nm}': action '{name}' has no {kind} motion (use one of "
                                 f"{', '.join(vocab)}, or {{\"motion\": ...}})")
            fr = cfg["frames"]
            if fr is not None and (not isinstance(fr, int) or not 1 <= fr <= 32):
                raise ValueError(f"actor '{nm}': action '{name}' frames 1..32")
        for slot, key in (a.get("colors") or {}).items():
            try:
                make_ramp(col, key)
            except Exception:
                raise ValueError(f"actor '{nm}': colors.{slot} '{key}' is not a palette ramp letter, key or #hex")


def resolve(a, spec, col):
    kind = a.get("kind", "humanoid")
    view = a.get("view", "side")
    A = {"kind": kind, "view": view}
    A["name"] = a.get("name") or (a.get("species") if kind == "animal" else None) or spec["name"]
    defaults = {"skin": "k", "hair": "d", "top": "a", "bottom": "w", "boots": "d", "metal": "m", "accent": "o",
                "wood": "w", "cape": "c", "dust": "n", "horn": "n", "bg": "b", "inner": "c", "hoof": "d",
                "fur": "d", "belly": "n", "beak": "o", "tusk": "n", "tip": "n", "cap": "r", "spots": "n",
                "stem": "n", "feet": "d", "spore": "e"}
    var = {}
    if kind == "animal":
        sp = SPECIES[a["species"]]
        var = dict(sp["variants"][a.get("variant", 0)])
        A.update(species=a["species"], gait=sp["gait"], special=sp["special"], antlers=var.pop("antlers", False),
                 spots=var.pop("spots", False))
        size = a.get("size") or sp["size"]
    elif kind == "mushroom":
        var = dict(MUSHROOM_VARIANTS[a.get("variant", 0)])
        size = a.get("size") or [32, 32]
    else:
        size = a.get("size") or ([32, 32] if view == "topdown" else [40, 40])
    keys = dict(defaults, **var, **(a.get("colors") or {}))
    C = {k: make_ramp(col, v) for k, v in keys.items()}
    C["nose"] = tuple(col("ink"))
    C["mouth"] = tone(make_ramp(col, "c"), -1)
    C["accent"] = C["accent"] if "accent" in C else make_ramp(col, "o")
    A["colors"] = C
    A["W"], A["H"] = size
    A["cx"] = A["W"] // 2
    A["gy"] = A["H"] - max(3, A["H"] // 10)
    A["k"] = 1.0
    A["hair"] = a.get("hair", "short")
    A["hat"] = a.get("hat", "none")
    A["plume"] = a.get("plume", False)
    A["weapon"] = a.get("weapon", "none") if kind == "humanoid" else "none"
    A["rest"] = 15 if A["weapon"] in ("spear", "staff") else 150
    A["shield"] = bool(a.get("shield", False))
    A["cape"] = bool(a.get("cape", False))
    A["slash"] = a.get("slash")
    el = ELEMENTS[a.get("element", "fire")]
    A["element"] = a.get("element", "fire")
    A["elem"] = make_ramp(col, el[0])
    A["elem2"] = make_ramp(col, el[1])
    A["outline"] = tuple(col(a.get("outline", "ink")))
    A["eye"] = tuple(col("ink"))
    sc = tuple(col("shadow"))
    A["shadow_col"] = sc
    A["shadow"] = a.get("shadow", "separate")
    dirs = a.get("directions", 8 if view == "topdown" else 1)
    if view == "topdown":
        A["dirs"] = DIRS8 if dirs == 8 else DIRS4
    else:
        A["dirs"] = ["E"] + (["W"] if a.get("mirror") else [])
    A["dir_names"] = a.get("dir_names", "words")
    A["naming"] = a.get("naming") or ("action_Direction" if len(A["dirs"]) > 1 and view == "topdown"
                                      else "Name-Action")
    A["portrait"] = a.get("portrait", kind == "humanoid")
    A["gif"] = a.get("gif", True)
    A["actions"] = []
    for name, motion, cfg in _actions(a):
        n = cfg["frames"] or DEFAULT_FRAMES.get(motion, 6)
        A["actions"].append(dict(name=name, motion=motion, frames=n, label=cfg["label"] or pascal(name),
                                 fps=cfg["fps"] or FPS.get(motion, 10),
                                 loop=cfg["loop"] if cfg["loop"] is not None else motion not in NO_LOOP))
    return A


def dir_label(A, d):
    return DIR_WORDS[d] if A["dir_names"] == "words" else d


def render_frame(A, d, motion, i, n):
    base = MIRROR_OF.get(d, d)
    if A["kind"] == "humanoid":
        fr, sh, ev, head = humanoid_frame(A, base, motion, i, n)
    elif A["kind"] == "animal":
        fr, sh, ev, head = animal_frame(A, motion, i, n)
    else:
        fr, sh, ev, head = mushroom_frame(A, motion, i, n)
    if A["shadow"] == "baked" and sh is not None:
        out = sh.copy()
        out.alpha_composite(fr)
        fr = out
    if d in MIRROR_OF:
        W = fr.width
        fr = _mirror(fr)
        sh = _mirror(sh) if sh is not None else None
        head = (W - 1 - head[0], head[1])
    return fr, sh, ev, head


def _mirror(img):
    m = ImageOps.mirror(img)
    out = blank(*img.size)
    out.alpha_composite(m, (1, 0) if img.width % 2 == 0 else (0, 0))
    return out


def render_actor_sheets(A, out_dir, helpers, zoom):
    name = A["name"]
    W, H = A["W"], A["H"]
    rendered, shadows, flashes, anims, events = {}, {}, {}, {}, {}
    strips = []
    multi = len(A["dirs"]) > 1
    head_ref = None
    for act in A["actions"]:
        for d in A["dirs"]:
            tag = f"{act['name']}_{dir_label(A, d)}" if multi else act["name"]
            frames, shs, evs = [], [], []
            for i in range(act["frames"]):
                fr, sh, ev, head = render_frame(A, d, act["motion"], i, act["frames"])
                frames.append(fr)
                shs.append(sh if sh is not None else blank(W, H))
                if ev:
                    evs.append({"frame": i, "name": ev})
                if head_ref is None and act["motion"] in ("idle", "walk", "run") and d == A["dirs"][0]:
                    head_ref = head
            rendered[tag] = frames
            shadows[tag] = shs
            flashes[tag] = [white(f) for f in frames]
            anims[tag] = {"frames": len(frames), "fps": act["fps"], "loop": act["loop"]}
            if evs:
                events[tag] = evs
    if head_ref is None:
        head_ref = (W / 2, H / 3)
    meta = {"actor": {"kind": A["kind"], "view": A["view"], "directions": [dir_label(A, d) for d in A["dirs"]],
                      "actions": {a["name"]: {"frames": a["frames"], "loop": a["loop"], "motion": a["motion"],
                                              "label": a["label"]} for a in A["actions"]},
                      "events": events, "shadow": A["shadow"]},
            "unity": {"ppu": helpers.get("ppu") or 16, "pivot": [0.5, round((H - A["gy"] - 0.5) / H, 4)]}}
    if A["kind"] == "animal":
        meta["actor"]["species"] = A["species"]
    write_sheet = helpers["write_sheet"]
    sheet, _ = write_sheet(name, rendered, anims, out_dir, W, H, meta)
    files = {"sheet": sheet}
    if A["shadow"] == "separate":
        files["shadow"], _ = write_sheet(f"{name}_shadow", shadows, anims, out_dir, W, H,
                                         dict(meta, layer_of=name, layer="shadow"))
    files["flash"], _ = write_sheet(f"{name}_flash", flashes, anims, out_dir, W, H, dict(meta, variant_of=name))
    # stun overlay: stars around the head of the first idle / walk pose, same cell
    n_st = 8
    st = []
    for i in range(n_st):
        img = blank(W, H)
        draw_stars(img, head_ref[0], head_ref[1] - 1, i / n_st, A["colors"],
                   rx=max(5, W // 6), ry=2)
        st.append(img)
    files["stunfx"], _ = write_sheet(f"{name}_stunfx", {"stun_fx": st}, {"stun_fx": {"frames": n_st, "fps": 10,
                                                                                      "loop": True}},
                                     out_dir, W, H, {"overlay_for": name, "unity": meta["unity"]})
    if any(a["motion"] in ("cast", "shoot") for a in A["actions"]):
        fly, hit = projectile_frames(A)
        files["projectile"], _ = write_sheet(f"{name}_projectile", {"fly": fly, "impact": hit},
                                             {"fly": {"frames": 4, "fps": 12, "loop": True},
                                              "impact": {"frames": 4, "fps": 14, "loop": False}},
                                             out_dir, 16, 16, {"element": A["element"],
                                                               "unity": {"ppu": helpers.get("ppu") or 16, "pivot": [0.5, 0.5]}})
    if A["portrait"] and A["kind"] == "humanoid":
        p = os.path.join(out_dir, f"{name}_portrait.png")
        portrait(A).save(p)
        pf = os.path.join(out_dir, f"{name}_portrait_framed.png")
        portrait(A, framed=True).save(pf)
        files["portrait"] = [p, pf]
    # strips, grids, gifs
    sdir = os.path.join(out_dir, "strips", name)
    os.makedirs(sdir, exist_ok=True)
    for act in A["actions"]:
        for d in A["dirs"]:
            tag = f"{act['name']}_{dir_label(A, d)}" if multi else act["name"]
            frames = rendered[tag]
            strip = blank(W * len(frames), H)
            for c, fr in enumerate(frames):
                strip.alpha_composite(fr, (c * W, 0))
            if A["naming"] == "action_Direction":
                fn = f"{act['label']}_{dir_label(A, d)}.png" if multi else f"{act['label']}.png"
            elif A["naming"] == "name_action":
                fn = f"{name}_{act['name']}" + (f"_{dir_label(A, d)}" if multi else "") + ".png"
            else:
                fn = f"{pascal(name)}-{act['label']}" + (f"-{dir_label(A, d)}" if multi else "") + ".png"
            p = os.path.join(sdir, fn)
            strip.save(p)
            strips.append(p)
            if A["shadow"] == "separate" and act["motion"] in ("jump", "cheer", "death", "death_normal"):
                sstrip = blank(W * len(frames), H)
                for c, fr in enumerate(shadows[tag]):
                    sstrip.alpha_composite(fr, (c * W, 0))
                sp = os.path.join(sdir, fn[:-4] + "_Shadow.png")
                sstrip.save(sp)
                strips.append(sp)
    grids = []
    if multi:
        gdir = os.path.join(out_dir, "grids")
        os.makedirs(gdir, exist_ok=True)
        for act in A["actions"]:
            g = blank(W * act["frames"], H * len(A["dirs"]))
            for r_, d in enumerate(A["dirs"]):
                for c, fr in enumerate(rendered[f"{act['name']}_{dir_label(A, d)}"]):
                    g.alpha_composite(fr, (c * W, r_ * H))
            p = os.path.join(gdir, f"{name}_{act['name']}_grid.png")
            g.save(p)
            grids.append(p)
    gifs = []
    if A["gif"]:
        gdir = os.path.join(out_dir, "gifs")
        os.makedirs(gdir, exist_ok=True)
        d0 = A["dirs"][0]
        for act in A["actions"]:
            tag = f"{act['name']}_{dir_label(A, d0)}" if multi else act["name"]
            frames = rendered[tag]
            if len(frames) < 2:
                continue
            bigs = []
            for fr, sh in zip(frames, shadows[tag]):
                c = blank(W, H)
                if A["shadow"] == "separate":
                    c.alpha_composite(sh)
                c.alpha_composite(fr)
                bigs.append(c.resize((W * zoom, H * zoom), Image.NEAREST))
            p = os.path.join(gdir, f"{name}_{act['name']}.gif")
            kw = {"loop": 0} if act["loop"] else {}  # no loop field: one-shot actions play once
            bigs[0].save(p, save_all=True, append_images=bigs[1:], duration=int(1000 / act["fps"]),
                         disposal=2, optimize=False, **kw)
            gifs.append(p)
    return dict(files=files, strips=strips, grids=grids, gifs=gifs, rendered=rendered, shadows=shadows,
                anims=anims, events=events)


def actor_preview(A, R, zoom):
    """Rows: every action in the first direction; for multi-direction actors also one idle frame per direction."""
    W, H = A["W"], A["H"]
    multi = len(A["dirs"]) > 1
    d0 = A["dirs"][0]
    rows = []
    for act in A["actions"]:
        tag = f"{act['name']}_{dir_label(A, d0)}" if multi else act["name"]
        rows.append([(f, s) for f, s in zip(R["rendered"][tag], R["shadows"][tag])])
    if multi:
        first = A["actions"][0]
        rows.insert(0, [(R["rendered"][f"{first['name']}_{dir_label(A, d)}"][0],
                         R["shadows"][f"{first['name']}_{dir_label(A, d)}"][0]) for d in A["dirs"]])
    cols = max(len(r) for r in rows)
    img = Image.new("RGBA", (cols * W, len(rows) * H), (0, 0, 0, 0))
    for r, row in enumerate(rows):
        for c, (f, s) in enumerate(row):
            cell = blank(W, H)
            if A["shadow"] == "separate":
                cell.alpha_composite(s)
            cell.alpha_composite(f)
            img.alpha_composite(cell, (c * W, r * H))
    return img


def render_actor(spec, col, out_dir, zoom, helpers):
    actors = [resolve(a, spec, col) for a in _actors(spec)]
    name = spec["name"]
    out = {"out_dir": out_dir, "actors": {}, "strips": [], "grids": [], "gifs": []}
    previews = []
    zoom = max(1, min(4, zoom))
    for A in actors:
        R = render_actor_sheets(A, out_dir, helpers, zoom)
        out["actors"][A["name"]] = dict(R["files"], cell=[A["W"], A["H"]],
                                        animations={k: len(v) for k, v in R["rendered"].items()},
                                        events=R["events"])
        out["strips"] += R["strips"]
        out["grids"] += R["grids"]
        out["gifs"] += R["gifs"]
        out.setdefault("sheet", R["files"]["sheet"])
        previews.append(actor_preview(A, R, zoom))
    # stacked preview on a checkerboard
    pad = 4
    Wp = max(p.width for p in previews) + pad * 2
    Hp = sum(p.height for p in previews) + pad * (len(previews) + 1)
    canvas = helpers["checkerboard"](Wp, Hp, 4)
    y = pad
    for p in previews:
        canvas.alpha_composite(p, (pad, y))
        y += p.height + pad
    big = canvas.resize((Wp * zoom, Hp * zoom), Image.NEAREST)
    pp = os.path.join(out_dir, f"{name}_preview.png")
    big.save(pp)
    out["preview"] = pp
    out["lint"] = ["actor generator (check the preview, the GIFs and the strips)"]
    return out
