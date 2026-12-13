"""SpriteForge UI kit generator: the "uikit" spec block.

Draws a whole game-UI kit at 1x on a shared material and colour system: pill and round buttons with
normal / hover / pressed / disabled states, icon buttons, toggles with turn-on / turn-off clips,
checkboxes and radios, slanted or capsule bars with fill pieces and pre-filled levels, glowing
9-slice frames and panels, gems, crests and winged badges, stars, hearts, LEDs and loading
spinners. Everything lands in one named-sprite atlas (with 9-slice borders per sprite), one PNG per
piece, animated sheets for spinners and toggles, and a preview with stretched 9-slice tests.
"""

import json
import math
import os

from PIL import Image, ImageDraw

INK = (27, 20, 36, 255)

MATERIALS = {
    "steel": ["m0", "m1", "m2", "m3", "m4"],
    "dark": ["ink", "s0", "s1", "s2", "s3"],
    "bronze": ["w0", "w1", "w2", "w3", "o2"],
    "gold": ["o0", "o1", "o2", "n3", "wh"],
    "wood": ["w0", "d1", "d2", "d3", "n2"],
    "stone": ["s0", "s1", "s2", "s3", "s4"],
}
COLORS = {
    "red": ["c0", "c1", "c2", "c3", "wh"],
    "orange": ["w1", "o0", "o1", "o2", "wh"],
    "yellow": ["o0", "o1", "o2", "n3", "wh"],
    "green": ["e0", "e1", "e2", "e3", "wh"],
    "cyan": ["a0", "a1", "a2", "a3", "wh"],
    "blue": ["b0", "b1", "b2", "b3", "wh"],
    "purple": ["p0", "p1", "p2", "p3", "wh"],
    "white": ["s1", "s2", "s3", "s4", "wh"],
}
DISABLED = ["s0", "s1", "s1", "s2", "s2"]
TRACK = ["ink", "ink", "s0", "s1", "s1"]
GLYPHS = {
    "right": ["X...", "XX..", "XXX.", "XX..", "X..."],
    "left": ["...X", "..XX", ".XXX", "..XX", "...X"],
    "up": ["..X..", ".XXX.", "XXXXX"],
    "down": ["XXXXX", ".XXX.", "..X.."],
    "plus": ["..X..", "..X..", "XXXXX", "..X..", "..X.."],
    "minus": ["XXXXX"],
    "close": ["X...X", ".X.X.", "..X..", ".X.X.", "X...X"],
    "check": [".....X", "....XX", "X..XX.", "XXXX..", ".XX..."],
    "pause": ["XX.XX", "XX.XX", "XX.XX", "XX.XX", "XX.XX"],
    "play": ["X...", "XX..", "XXX.", "XXXX", "XXX.", "XX..", "X..."],
}
SPINNERS = ("segments", "petals", "dots")
BADGES = ("shield", "crest", "wings", "crest_wings")
UIKIT_KEYS = ("materials", "colors", "outline", "buttons", "round_buttons", "icon_buttons", "toggles",
              "checkboxes", "bars", "frames", "panels", "gems", "badges", "stars", "hearts", "leds", "spinners",
              "columns", "reference_resolution", "preview_zoom")
STATES = ("normal", "hover", "pressed", "disabled")


# ---------------------------------------------------------------- masks (sets of pixels)

def rrect(x0, y0, x1, y1, r):
    """Rounded rectangle covering pixels x0..x1, y0..y1 (inclusive), corner radius r."""
    out = set()
    ax0, ay0, ax1, ay1 = x0 + r, y0 + r, x1 + 1 - r, y1 + 1 - r
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            px, py = x + 0.5, y + 0.5
            dx = max(ax0 - px, 0, px - ax1)
            dy = max(ay0 - py, 0, py - ay1)
            if dx * dx + dy * dy <= r * r + 0.3:
                out.add((x, y))
    return out


def ellipse(cx, cy, rx, ry):
    out = set()
    for y in range(int(cy - ry) - 1, int(cy + ry) + 2):
        for x in range(int(cx - rx) - 1, int(cx + rx) + 2):
            u, v = (x + 0.5 - cx) / rx, (y + 0.5 - cy) / ry
            if u * u + v * v <= 1.0:
                out.add((x, y))
    return out


def poly(points, W, H):
    im = Image.new("L", (W, H), 0)
    ImageDraw.Draw(im).polygon(points, fill=255)
    px = im.load()
    return {(x, y) for y in range(H) for x in range(W) if px[x, y]}


def erode(m):
    return {(x, y) for (x, y) in m if (x - 1, y) in m and (x + 1, y) in m and (x, y - 1) in m and (x, y + 1) in m}


def dilate(m, diag=False):
    out = set(m)
    nb = [(1, 0), (-1, 0), (0, 1), (0, -1)] + ([(1, 1), (1, -1), (-1, 1), (-1, -1)] if diag else [])
    for (x, y) in m:
        for dx, dy in nb:
            out.add((x + dx, y + dy))
    return out


def shift(m, dx, dy):
    return {(x + dx, y + dy) for (x, y) in m}


def bbox(m):
    xs = [p[0] for p in m]
    ys = [p[1] for p in m]
    return min(xs), min(ys), max(xs), max(ys)


def put(img, pts, c):
    px = img.load()
    W, H = img.size
    for (x, y) in pts:
        if 0 <= x < W and 0 <= y < H:
            if len(c) == 4 and c[3] < 255 and px[x, y][3]:
                a = c[3] / 255.0
                o = px[x, y]
                px[x, y] = (int(o[0] + (c[0] - o[0]) * a), int(o[1] + (c[1] - o[1]) * a),
                            int(o[2] + (c[2] - o[2]) * a), max(o[3], c[3]))
            else:
                px[x, y] = tuple(c)


def blank(W, H):
    return Image.new("RGBA", (W, H), (0, 0, 0, 0))


def alpha(c, a):
    return (c[0], c[1], c[2], a)


# ---------------------------------------------------------------- shading

def bevel(img, m, R, ol, lip=2, gloss=True):
    """Raised plate: outline, mid body, light top edge, darker lip of `lip` rows at the bottom, gloss streak."""
    inner = erode(m)
    put(img, m - inner, ol)
    put(img, inner, R[2])
    lips = {(x, y) for (x, y) in inner if any((x, y + k) not in inner for k in range(1, lip + 1))} if lip else set()
    face = inner - lips
    put(img, lips, R[1])
    put(img, {(x, y) for (x, y) in lips if (x, y + 1) not in inner}, R[0])
    if not face:
        return
    _, fy0, _, fy1 = bbox(face)
    mid = (fy0 + fy1) / 2
    put(img, {(x, y) for (x, y) in face if (x, y - 1) not in inner}, R[3])
    put(img, {(x, y) for (x, y) in face if (x - 1, y) not in inner and y <= mid}, R[3])
    put(img, {(x, y) for (x, y) in face if (x + 1, y) not in inner and y > mid}, R[1])
    if gloss:
        fx0, _, fx1, _ = bbox(face)
        row = fy0 + 1
        xs = sorted(x for (x, y) in face if y == row)
        if xs and fy1 - fy0 >= 3:
            a = xs[0] + 2
            b = min(xs[-1] - 2, a + max(1, (fx1 - fx0) // 3))
            put(img, {(x, row) for x in range(a, b + 1)}, R[4])


def inset(img, m, R, ol):
    """Sunken well: outline, dark top inner edge, light bottom inner edge."""
    inner = erode(m)
    put(img, m - inner, ol)
    put(img, inner, R[2])
    put(img, {(x, y) for (x, y) in inner if (x, y - 1) not in inner}, R[0])
    put(img, {(x, y) for (x, y) in inner if (x, y + 1) not in inner}, R[3])


def dome(img, m, R, ol, spec=True):
    """Rounded, lit from the top-left: four tones by position plus a specular pixel."""
    inner = erode(m)
    put(img, m - inner, ol)
    if not inner:
        return
    x0, y0, x1, y1 = bbox(inner)
    cx, cy = (x0 + x1 + 1) / 2, (y0 + y1 + 1) / 2
    rx, ry = max(1, (x1 - x0 + 1) / 2), max(1, (y1 - y0 + 1) / 2)
    px = img.load()
    for (x, y) in inner:
        u, v = (x + 0.5 - cx) / rx, (y + 0.5 - cy) / ry
        lit = -0.55 * u - 0.85 * v
        i = 2 + (lit > 0.35) - (lit < -0.45)
        if (x, y + 1) not in inner:
            i = min(i, 1)
        px[x, y] = tuple(R[i])
    if spec:
        sx, sy = int(cx - rx * 0.45), int(cy - ry * 0.5)
        put(img, {(sx, sy)} & inner, R[4])
        if rx >= 4:
            put(img, {(sx + 1, sy)} & inner, R[3])


def facets(img, m, R, ol, cx, cy):
    """Cut gem: four facets around (cx, cy), lit from the top-left, with a bright table in the middle."""
    inner = erode(m)
    put(img, m - inner, ol)
    px = img.load()
    for (x, y) in inner:
        dx, dy = x + 0.5 - cx, y + 0.5 - cy
        if dy < 0 and dx < 0:
            i = 3
        elif dy < 0:
            i = 2
        elif dx < 0:
            i = 2
        else:
            i = 1
        if abs(dx) + abs(dy) < 2.2:
            i = 3 if dx + dy < 0.5 else 2
        px[x, y] = tuple(R[i])
    tl = sorted(inner, key=lambda p: (p[0] + p[1]))[:1]
    for (x, y) in tl:
        put(img, {(x + 1, y + 1)} & inner, R[4])


def glyph(img, name, x, y, c, shadow=None):
    rows = GLYPHS[name]
    pts = {(x + i, y + j) for j, r in enumerate(rows) for i, ch in enumerate(r) if ch == "X"}
    if shadow is not None:
        put(img, shift(pts, 0, 1) - pts, shadow)
    put(img, pts, c)


def glyph_size(name):
    rows = GLYPHS[name]
    return len(rows[0]), len(rows)


# ---------------------------------------------------------------- pieces

def state_ramp(R, state, dis):
    if state == "hover":
        return [R[1], R[2], R[3], R[4], R[4]]
    if state == "disabled":
        return dis
    return R


def pill_button(W, H, R, ol, state, dis, lip=2):
    img = blank(W, H)
    r = (H - lip) / 2
    if state == "pressed":
        m = rrect(0, lip, W - 1, H - 1, r)
        bevel(img, m, R, ol, lip=0, gloss=False)
        put(img, {(x, y) for (x, y) in erode(m) if (x, y - 1) not in erode(m)}, R[1])
    else:
        bevel(img, rrect(0, 0, W - 1, H - 1, r), state_ramp(R, state, dis), ol, lip=lip,
              gloss=state != "disabled")
    return img


def square_button(S, R, ol, state, dis, icon, light, lip=2):
    img = blank(S, S)
    r = 3
    pressed = state == "pressed"
    m = rrect(0, lip if pressed else 0, S - 1, S - 1, r)
    RR = state_ramp(R, state, dis)
    bevel(img, m, R if pressed else RR, ol, lip=0 if pressed else lip, gloss=not pressed and state != "disabled")
    if pressed:
        put(img, {(x, y) for (x, y) in erode(m) if (x, y - 1) not in erode(m)}, R[1])
    if icon:
        gw, gh = glyph_size(icon)
        face_h = S - lip
        gx = (S - gw) // 2
        gy = (face_h - gh) // 2 + (lip if pressed else 0)
        gc = light if state != "disabled" else dis[3]
        glyph(img, icon, gx, gy, gc, shadow=RR[1])
    return img


def round_button(S, R, base, ol, pressed):
    img = blank(S, S + 2)
    rb = S / 2
    dome(img, ellipse(rb, rb + 2, rb, rb - 1.5), base, ol, spec=False)
    cap_y = rb + (1.5 if pressed else 0)
    dome(img, ellipse(rb, cap_y, rb - 2, rb - 3), R if not pressed else [R[0], R[1], R[1], R[2], R[3]], ol,
         spec=not pressed)
    return img


def toggle(W, H, R, track_on, ol, t, trk):
    """t in 0..1: knob position (0 = off, left; 1 = on, right)."""
    img = blank(W, H)
    track = rrect(0, 1, W - 1, H - 2, (H - 2) / 2)
    on = t >= 0.5
    inset(img, track, track_on if on else trk, ol)
    if on:  # little lit mark on the free side
        put(img, {(4, H // 2 - 1), (4, H // 2)}, track_on[4])
    else:
        put(img, ellipse(W - 6, H / 2, 1.6, 1.6), trk[3])
    d = H
    kx = round(t * (W - d))
    dome(img, ellipse(kx + d / 2, d / 2, d / 2, d / 2), R, ol)
    return img


def checkbox(S, trk, color, ol, on, radio=False):
    img = blank(S, S)
    m = ellipse(S / 2, S / 2, S / 2, S / 2) if radio else rrect(0, 0, S - 1, S - 1, 2)
    inset(img, m, trk, ol)
    if on:
        if radio:
            dome(img, ellipse(S / 2, S / 2, S / 2 - 2.5, S / 2 - 2.5), color, ol)
        else:
            gw, gh = glyph_size("check")
            glyph(img, "check", (S - gw) // 2, (S - gh) // 2, color[3], shadow=color[0])
    return img


def bar_mask(L, T, style, vertical):
    if vertical:
        return rrect(0, 0, T - 1, L - 1, T / 2)
    if style == "capsule":
        return rrect(0, 0, L - 1, T - 1, T / 2)
    s = T - 1  # slant: one pixel across per row
    return {(x, y) for y in range(T) for x in range(L) if s - y <= x <= L - 1 - y}


def bar_frame(L, T, M, ol, style, vertical, trk):
    W, H = (T, L) if vertical else (L, T)
    img = blank(W, H)
    m = bar_mask(L, T, style, vertical)
    inner = erode(m)
    put(img, m - inner, ol)
    put(img, inner, trk[1])
    rim = inner - erode(inner)
    put(img, {(x, y) for (x, y) in rim if (x, y - 1) not in inner}, M[3])
    put(img, {(x, y) for (x, y) in rim if (x, y + 1) not in inner}, M[1])
    put(img, {(x, y) for (x, y) in rim if (x, y - 1) in inner and (x, y + 1) in inner}, M[2])
    return img, erode(inner)


def bar_fill(L, T, C, style, vertical, level=1.0, segments=0):
    W, H = (T, L) if vertical else (L, T)
    img = blank(W, H)
    well = erode(erode(bar_mask(L, T, style, vertical)))
    if not well:
        return img
    x0, y0, x1, y1 = bbox(well)
    if vertical:
        cut = y1 + 1 - round((y1 - y0 + 1) * level)
        part = {(x, y) for (x, y) in well if y >= cut}
    else:
        span = x1 - x0 + 1
        cut = x0 + round(span * level)
        sl = 0 if style == "capsule" else 1
        part = {(x, y) for (x, y) in well if x + sl * (y - y0) < cut + sl * (y1 - y0) // 2} if level < 1 else set(well)
    if not part:
        return img
    put(img, part, C[2])
    put(img, {(x, y) for (x, y) in part if (x, y - 1) not in part}, C[3])
    put(img, {(x, y) for (x, y) in part if (x, y + 1) not in part}, C[1])
    if vertical:
        put(img, {(x, y) for (x, y) in part if (x - 1, y) not in part}, C[3])
    else:
        hi = {(x, y) for (x, y) in part if (x, y - 1) not in part}
        xs = sorted(x for x, _ in hi)
        if len(xs) > 6:
            put(img, {(x, y) for (x, y) in hi if xs[1] <= x <= xs[1] + max(2, len(xs) // 5)}, C[4])
        if level < 1:
            put(img, {(x, y) for (x, y) in part if (x + 1, y) not in part}, C[3])
    if segments:
        step = segments
        if vertical:
            put(img, {(x, y) for (x, y) in part if (y1 - y) % step == step - 1 and y != y0}, C[1])
        else:
            put(img, {(x, y) for (x, y) in part if (x - x0 - (y - y0) * (0 if style == "capsule" else 1) + 64) % step
                      == step - 1}, C[1])
    return img


def glow_frame(S, C, corners=True, Sh=None):
    Sh = Sh or S
    img = blank(S, Sh)
    line = rrect(2, 2, S - 3, Sh - 3, 2)
    ring = line - erode(line)
    out1 = dilate(ring) - erode(line) - ring
    out1 = {p for p in out1 if p not in line}
    out2 = dilate(out1, diag=True) - out1 - line
    in1 = {p for p in dilate(ring) if p in erode(line)} - ring
    put(img, out2, alpha(C[1], 70))
    put(img, out1, alpha(C[2], 150))
    put(img, in1, alpha(C[2], 110))
    put(img, ring, C[3])
    if corners:
        n = 3
        br = {(2 + i, 2) for i in range(n)} | {(2, 2 + i) for i in range(n)}
        br |= {(S - 3 - i, Sh - 3) for i in range(n)} | {(S - 3, Sh - 3 - i) for i in range(n)}
        put(img, br, C[4])
    return img


def panel(S, M, ol, screen, trk):
    img = blank(S, S)
    m = rrect(0, 0, S - 1, S - 1, 3)
    bevel(img, m, M, ol, lip=2, gloss=False)
    # rivets
    for (x, y) in ((2, 2), (S - 3, 2), (2, S - 5), (S - 3, S - 5)):
        put(img, {(x, y)}, M[4])
    if screen:
        inset(img, rrect(4, 4, S - 5, S - 7, 2), trk, M[0])
    return img


def gem(S, C, ol, arrow=None):
    img = blank(S, S)
    c = (S - 1) / 2
    m = poly([(c, 0), (S - 1, c), (c, S - 1), (0, c)], S, S)
    facets(img, m, C, ol, c + 0.5, c + 0.5)
    if arrow and arrow != "none":
        gw, gh = glyph_size(arrow)
        glyph(img, arrow, int(c + 0.5 - gw / 2), int(c + 0.5 - gh / 2), C[4], shadow=C[0])
    return img


def orb(S, C, ol):
    img = blank(S, S)
    dome(img, ellipse(S / 2, S / 2, S / 2, S / 2), C, ol)
    return img


def shield_mask(W, H):
    top = rrect(0, 2, W - 1, int(H * 0.55), 4)
    c = (W - 1) / 2
    tip = poly([(0, int(H * 0.45)), (W - 1, int(H * 0.45)), (c + 0.5, H - 1), (c - 0.5, H - 1)], W, H)
    bump = ellipse(W / 2, 3, W * 0.22, 3)
    notch = ellipse(W * 0.22, 1.5, W * 0.13, 1.6) | ellipse(W * 0.78, 1.5, W * 0.13, 1.6)
    return (top | tip | bump) - notch


def shield(W, H, C, ol, filled):
    img = blank(W, H)
    m = shield_mask(W, H)
    if filled:
        facets(img, m, C, ol, W / 2, H * 0.42)
        core = erode(erode(erode(m)))
        put(img, core - erode(core), alpha(C[4], 120))
    else:
        band = m - erode(erode(erode(m)))
        hole = erode(erode(erode(m)))
        inner = band - (m - erode(m))
        put(img, m - erode(m), ol)
        put(img, hole - erode(hole), ol)
        put(img, inner - (hole - erode(hole)), C[2])
        put(img, {(x, y) for (x, y) in inner if (x, y - 1) not in inner and (x, y) not in hole}, C[3])
        put(img, {(x, y) for (x, y) in inner if (x, y + 1) in hole or (x, y + 1) not in m}, C[1])
    return img


def wings(W, H, C, ol):
    """Rank banner: three feathered bands per side, shorter toward the bottom, slanting down and outward."""
    img = blank(W, H)
    c = W / 2
    band_h = max(2, (H - 2) // 3)
    shape = set()
    bands = []
    for i in range(3):
        y0 = 1 + i * band_h
        reach = c - 1 - i * (c * 0.22)
        pts = set()
        for y in range(y0, y0 + band_h):
            k = y - y0
            for x in range(W):
                d = abs(x + 0.5 - c)
                if d <= reach - k * 1.0 and d >= 1:
                    pts.add((x, y))
        bands.append(pts)
        shape |= pts
    outline = dilate(shape, diag=True) - shape
    put(img, outline, ol)
    for i, b in enumerate(bands):
        R = C if i % 2 == 0 else [C[0], C[1], C[1], C[2], C[3]]
        put(img, b, R[2])
        put(img, {(x, y) for (x, y) in b if (x, y - 1) not in b}, R[3])
        put(img, {(x, y) for (x, y) in b if (x, y + 1) not in b}, R[1])
    return img


def crest_wings(W, H, C, ol):
    img = wings(W, H - 4, C, ol)
    out = blank(W, H)
    out.alpha_composite(img, (0, 2))
    sw, sh = max(10, W // 3), H
    out.alpha_composite(shield(sw, sh, C, ol, True), ((W - sw) // 2, 0))
    return out


def star_mask(S, half=None):
    c = (S / 2, S / 2 + 0.4)
    ro, ri = S / 2, S / 2 * 0.5
    pts = []
    for k in range(10):
        a = -math.pi / 2 + k * math.pi / 5
        r = ro if k % 2 == 0 else ri
        pts.append((c[0] + r * math.cos(a), c[1] + r * math.sin(a)))
    return poly(pts, S, S)


def star(S, C, empty, ol, fill):
    img = blank(S, S)
    m = star_mask(S)
    inner = erode(m)
    put(img, m - inner, ol)
    put(img, inner, empty[1])
    if fill > 0:
        cut = fill * S
        part = {(x, y) for (x, y) in inner if x + 0.5 <= cut}
        put(img, part, C[2])
        put(img, {(x, y) for (x, y) in part if (x, y - 1) not in inner or (x - 1, y) not in inner}, C[3])
        put(img, {(x, y) for (x, y) in part if (x, y + 1) not in inner}, C[1])
        if fill >= 1:
            cx, cy = S // 2, S // 2
            put(img, {(cx - 1, cy - 1)} & inner, C[4])
    return img


def heart(S, C, empty, ol, fill):
    img = blank(S, S)
    r = S * 0.27
    m = ellipse(S * 0.29, S * 0.32, r, r) | ellipse(S * 0.71, S * 0.32, r, r) | \
        poly([(0.3, S * 0.42), (S - 0.3, S * 0.42), (S / 2, S - 1)], S, S)
    inner = erode(m)
    put(img, m - inner, ol)
    put(img, inner, empty[1])
    if fill > 0:
        part = {(x, y) for (x, y) in inner if x + 0.5 <= fill * S}
        put(img, part, C[2])
        put(img, {(x, y) for (x, y) in part if (x, y + 1) not in inner or (x + 1, y) not in inner}, C[1])
        put(img, {(int(S * 0.25), int(S * 0.25))} & part, C[4])
        put(img, {(int(S * 0.25) + 1, int(S * 0.25))} & part, C[3])
    return img


def led(W, H, C, ol, on):
    img = blank(W, H)
    R = C if on else [C[0], C[0], C[1], C[1], C[2]]
    dome(img, rrect(0, 0, W - 1, H - 1, H / 2), R, ol, spec=on)
    return img


def spinner_frames(style, S, C, ol, n=None):
    """Loading spinner: n pieces around a ring; the lit piece walks round with a two-step fading trail."""
    n = n or (12 if style == "dots" else 8)
    c = S / 2
    shapes = []
    for k in range(n):
        a0 = 2 * math.pi * k / n - math.pi / 2
        if style == "dots":
            shapes.append(None)
            continue
        ri, ro = (S * 0.25, S * 0.45) if style == "segments" else (S * 0.2, S * 0.45)
        half = math.pi / n * (0.6 if style == "segments" else 0.42)
        m = set()
        for y in range(S):
            for x in range(S):
                dx, dy = x + 0.5 - c, y + 0.5 - c
                d = math.hypot(dx, dy)
                if not ri <= d <= ro:
                    continue
                da = (math.atan2(dy, dx) - a0 + math.pi) % (2 * math.pi) - math.pi
                w = half if style == "segments" else half * (0.5 + 0.7 * (d - ri) / (ro - ri))
                if abs(da) <= w:
                    m.add((x, y))
        shapes.append(m)
    frames = []
    for f in range(n):
        img = blank(S, S)
        fills = []
        for k in range(n):
            lag = (f - k) % n
            colr = C[4] if lag == 0 else C[3] if lag == 1 else C[2] if lag == 2 else C[1]
            m = shapes[k]
            if m is None:
                a0 = 2 * math.pi * k / n - math.pi / 2
                rr = S * (0.085 if lag == 0 else 0.07 if lag < 3 else 0.055)
                m = ellipse(c + S * 0.36 * math.cos(a0), c + S * 0.36 * math.sin(a0), rr + 0.4, rr + 0.4)
            fills.append((m, colr))
        for m, _ in fills:  # every piece keeps its own outline
            put(img, {(x, y) for (x, y) in dilate(m) if 0 <= x < S and 0 <= y < S}, ol)
        for m, colr in fills:
            put(img, m, colr)
            put(img, {(x, y) for (x, y) in m if (x, y + 1) not in m and len(m) > 4}, C[max(0, C.index(colr) - 1)]
                if colr in C else colr)
        frames.append(img)
    return frames


# ---------------------------------------------------------------- spec

def _section(u, key, default):
    v = u.get(key, True)
    if v is False:
        return None
    if v is True or v is None:
        return dict(default)
    if isinstance(v, list):
        return dict(default, list=v)
    if isinstance(v, dict):
        return dict(default, **v)
    raise ValueError(f"uikit.{key}: true, false, a list or an object")


def _ramp(col, name, table):
    if name in table:
        return [tuple(col(k)) for k in table[name]]
    c = tuple(col(name))  # a palette key or #hex
    mix = lambda a, b, t: tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3)) + (255,)  # noqa: E731
    return [mix(c, INK, 0.6), mix(c, INK, 0.3), c, mix(c, (255, 250, 240), 0.35), mix(c, (255, 250, 240), 0.75)]


def validate_uikit(spec, col):
    u = spec["uikit"]
    if not isinstance(u, dict):
        raise ValueError("uikit: give an object (an empty one builds the whole default kit)")
    for k in u:
        if k not in UIKIT_KEYS:
            raise ValueError(f"uikit: unknown key '{k}' ({', '.join(UIKIT_KEYS)})")
    for key, table in (("materials", MATERIALS), ("colors", COLORS)):
        for n in u.get(key, []):
            try:
                _ramp(col, n, table)
            except Exception:
                raise ValueError(f"uikit.{key}: '{n}' is not one of {', '.join(table)}, a palette key or #hex")
    for key in ("buttons", "round_buttons", "icon_buttons", "toggles", "checkboxes", "bars", "frames", "panels",
                "gems", "badges", "stars", "hearts", "leds", "spinners"):
        _section(u, key, {})
    b = _section(u, "buttons", {})
    if b:
        for s in b.get("sizes", []):
            if not (isinstance(s, list) and len(s) == 2 and 16 <= s[0] <= 160 and 8 <= s[1] <= 32):
                raise ValueError("uikit.buttons.sizes: [w, h] with w 16..160 and h 8..32")
        for st in b.get("states", []):
            if st not in STATES:
                raise ValueError(f"uikit.buttons.states: {', '.join(STATES)}")
    ib = _section(u, "icon_buttons", {})
    if ib:
        for g in ib.get("list", ib.get("icons", [])):
            if g not in GLYPHS:
                raise ValueError(f"uikit.icon_buttons: '{g}' is not one of {', '.join(GLYPHS)}")
    br = _section(u, "bars", {})
    if br:
        if br.get("style", "slant") not in ("slant", "capsule"):
            raise ValueError("uikit.bars.style: slant or capsule")
        if not 24 <= br.get("length", 48) <= 160 or not 5 <= br.get("thickness", 7) <= 16:
            raise ValueError("uikit.bars: length 24..160, thickness 5..16")
        for lv in br.get("levels", []):
            if not (isinstance(lv, (int, float)) and 0 <= lv <= 100):
                raise ValueError("uikit.bars.levels: percentages 0..100")
    fr = _section(u, "frames", {})
    if fr:
        for s in fr.get("sizes", []):
            if not (isinstance(s, int) and 12 <= s <= 96):
                raise ValueError("uikit.frames.sizes: 12..96 px")
    sp = _section(u, "spinners", {})
    if sp:
        for s in sp.get("list", sp.get("styles", [])):
            if s not in SPINNERS:
                raise ValueError(f"uikit.spinners: '{s}' is not one of {', '.join(SPINNERS)}")
    bd = _section(u, "badges", {})
    if bd:
        for s in bd.get("list", bd.get("kinds", [])):
            if s not in BADGES:
                raise ValueError(f"uikit.badges: '{s}' is not one of {', '.join(BADGES)}")
    gm = _section(u, "gems", {})
    if gm:
        for a in gm.get("arrows", []):
            if a != "none" and a not in ("up", "down", "left", "right"):
                raise ValueError("uikit.gems.arrows: none, up, down, left, right")


class Kit:
    def __init__(self):
        self.pieces = []  # (name, img, group, extra)

    def add(self, name, img, group, **extra):
        self.pieces.append((name, img, group, extra))


def build_kit(spec, col):
    u = spec["uikit"]
    ol = tuple(col(u.get("outline", "ink")))
    mats = u.get("materials") or ["steel", "dark", "bronze"]
    cols = u.get("colors") or ["red", "yellow", "blue", "green"]
    M = {m: _ramp(col, m, MATERIALS) for m in mats}
    C = {c: _ramp(col, c, COLORS) for c in cols}
    dis = [tuple(col(k)) for k in DISABLED]
    light = tuple(col("n3"))
    trk = [tuple(col(k)) for k in TRACK]
    K = Kit()
    sheets = []

    b = _section(u, "buttons", {"sizes": [[32, 12], [48, 16], [64, 20]], "states": list(STATES)})
    if b:
        for mname, R in M.items():
            for (w, h) in b["sizes"]:
                for st in b["states"]:
                    r = (h - 2) // 2
                    K.add(f"button_{mname}_{w}x{h}_{st}", pill_button(w, h, R, ol, st, dis), "buttons",
                          border=[r + 1, 4, r + 1, 3], material=mname, state=st)
    ib = _section(u, "icon_buttons", {"list": ["left", "right", "up", "down", "plus", "minus", "close", "check"],
                                      "size": 14})
    if ib:
        icons = ib.get("list", ib.get("icons"))
        for mname, R in M.items():
            lc = light if mname in ("dark", "wood") else ol
            for g in icons:
                for st in ("normal", "pressed"):
                    K.add(f"icon_{mname}_{g}_{st}", square_button(ib["size"], R, ol, st, dis, g, lc), "icon_buttons",
                          material=mname, icon=g, state=st)
    rb = _section(u, "round_buttons", {"size": 14})
    if rb:
        base = _ramp(col, "dark" if "dark" in MATERIALS else mats[0], MATERIALS)
        for cname, R in C.items():
            for st in ("normal", "pressed"):
                K.add(f"round_{cname}_{st}", round_button(rb["size"], R, base, ol, st == "pressed"), "round_buttons",
                      color=cname, state=st)
    tg = _section(u, "toggles", {"size": [24, 12], "color": None})
    if tg:
        W, H = tg["size"]
        on_c = C.get(tg.get("color") or ("green" if "green" in C else cols[0]))
        for mname, R in M.items():
            K.add(f"toggle_{mname}_off", toggle(W, H, R, on_c, ol, 0, trk), "toggles", material=mname, state="off")
            K.add(f"toggle_{mname}_on", toggle(W, H, R, on_c, ol, 1, trk), "toggles", material=mname, state="on")
            n = 4
            on = [toggle(W, H, R, on_c, ol, (i + 1) / n, trk) for i in range(n)]
            off = [toggle(W, H, R, on_c, ol, 1 - (i + 1) / n, trk) for i in range(n)]
            sheets.append((f"toggle_{mname}", {"turn_on": on, "turn_off": off},
                           {"turn_on": {"frames": n, "fps": 20, "loop": False},
                            "turn_off": {"frames": n, "fps": 20, "loop": False}}, W, H))
    cb = _section(u, "checkboxes", {"size": 10})
    if cb:
        cc = C.get("green") or next(iter(C.values()))
        for on in (False, True):
            s = "on" if on else "off"
            K.add(f"checkbox_{s}", checkbox(cb["size"], trk, cc, ol, on), "checkboxes", state=s)
            K.add(f"radio_{s}", checkbox(cb["size"], trk, cc, ol, on, radio=True), "checkboxes", state=s)
    br = _section(u, "bars", {"length": 48, "thickness": 7, "style": "slant", "levels": [100, 75, 50, 25, 0],
                              "segments": 0, "vertical": True, "material": None})
    if br:
        L, T, sty = br["length"], br["thickness"], br["style"]
        frame_m = M.get(br.get("material") or mats[0])
        for vertical in ((False, True) if br["vertical"] else (False,)):
            tag = "v" if vertical else "h"
            Lv = L if not vertical else max(24, L * 2 // 3)
            sty_v = "capsule" if vertical else sty
            fimg, _ = bar_frame(Lv, T, frame_m, ol, sty_v, vertical, trk)
            end = T if not vertical else 3
            lbrt = [3, end, 3, end] if vertical else [end, 3, end, 3]
            K.add(f"bar_{tag}_frame", fimg, "bars", border=lbrt, role="frame")
            for cname, R in C.items():
                K.add(f"bar_{tag}_{cname}_fill", bar_fill(Lv, T, R, sty_v, vertical, 1.0, br["segments"]), "bars",
                      border=lbrt, role="fill", color=cname)
                for lv in br["levels"]:
                    im = fimg.copy()
                    im.alpha_composite(bar_fill(Lv, T, R, sty_v, vertical, lv / 100, br["segments"]))
                    K.add(f"bar_{tag}_{cname}_{int(lv)}", im, "bars_levels_" + tag, color=cname, level=lv)
    fr = _section(u, "frames", {"sizes": [16, 24, 32], "colors": None, "corners": True})
    if fr:
        fcols = fr.get("colors") or cols
        for cname in fcols:
            R = C.get(cname) or _ramp(col, cname, COLORS)
            for s in fr["sizes"]:
                K.add(f"frame_{cname}_{s}", glow_frame(s, R, fr["corners"]), "frames", border=[5, 5, 5, 5],
                      color=cname)
    pn = _section(u, "panels", {"size": 32})
    if pn:
        for mname, R in M.items():
            s = pn["size"]
            K.add(f"panel_{mname}", panel(s, R, ol, False, trk), "panels", border=[6, 7, 6, 6], material=mname)
            K.add(f"panel_{mname}_screen", panel(s, R, ol, True, trk), "panels", border=[8, 10, 8, 8], material=mname)
    gm = _section(u, "gems", {"size": 13, "arrows": ["none", "up"], "orbs": True})
    if gm:
        for cname, R in C.items():
            for a in gm["arrows"]:
                nm = f"gem_{cname}" + ("" if a == "none" else f"_{a}")
                K.add(nm, gem(gm["size"], R, ol, a), "gems", color=cname)
            if gm["orbs"]:
                K.add(f"orb_{cname}", orb(gm["size"] - 3, R, ol), "gems", color=cname)
    bd = _section(u, "badges", {"list": list(BADGES)})
    if bd:
        kinds = bd.get("list", bd.get("kinds"))
        for cname, R in C.items():
            for k in kinds:
                if k == "shield":
                    im = shield(20, 22, R, ol, False)
                elif k == "crest":
                    im = shield(20, 22, R, ol, True)
                elif k == "wings":
                    im = wings(34, 11, R, ol)
                else:
                    im = crest_wings(40, 18, R, ol)
                K.add(f"badge_{k}_{cname}", im, "badges", color=cname)
    stc = [tuple(col(k)) for k in COLORS["yellow"]]
    empty = [tuple(col(k)) for k in ("ink", "s0", "s1", "s2", "s3")]
    st = _section(u, "stars", {"size": 13})
    if st:
        for f, nm in ((1, "full"), (0.5, "half"), (0, "empty")):
            K.add(f"star_{nm}", star(st["size"], stc, empty, ol, f), "icons", fill=f)
    ht = _section(u, "hearts", {"size": 11})
    if ht:
        hc = [tuple(col(k)) for k in COLORS["red"]]
        for f, nm in ((1, "full"), (0.5, "half"), (0, "empty")):
            K.add(f"heart_{nm}", heart(ht["size"], hc, empty, ol, f), "icons", fill=f)
    ld = _section(u, "leds", {"size": [7, 4]})
    if ld:
        for cname, R in C.items():
            for on in (True, False):
                K.add(f"led_{cname}_{'on' if on else 'off'}", led(ld["size"][0], ld["size"][1], R, ol, on), "icons",
                      color=cname)
    sp = _section(u, "spinners", {"list": list(SPINNERS), "size": 24, "colors": ["white"]})
    if sp:
        for style in sp.get("list", sp.get("styles")):
            for cname in sp["colors"]:
                R = _ramp(col, cname, COLORS)
                fr_ = spinner_frames(style, sp["size"], R, ol)
                K.add(f"spinner_{style}_{cname}", fr_[0], "spinners", style=style, color=cname)
                sheets.append((f"spinner_{style}_{cname}", {"spin": fr_},
                               {"spin": {"frames": len(fr_), "fps": 12, "loop": True}}, sp["size"], sp["size"]))
    return K, sheets


def pack(pieces, width, pad=2):
    pos, x, y, shelf, last = {}, pad, pad, 0, None
    for name, img, group, _ in pieces:
        w, h = img.size
        if (x + w + pad > width and x > pad) or (group != last and x > pad):
            x, y, shelf = pad, y + shelf + pad, 0
        pos[name] = (x, y)
        x += w + pad
        shelf = max(shelf, h)
        last = group
    return pos, y + shelf + pad


def nine_slice_stretch(img, lbrt, W, H):
    """Stretch a piece with 9-slice borders (L, B, R, T) to W x H, for the preview."""
    L, B, R, T = lbrt
    w, h = img.size
    out = blank(W, H)
    xs = [(0, L, 0, L), (L, w - R, L, W - R), (w - R, w, W - R, W)]
    ys = [(0, T, 0, T), (T, h - B, T, H - B), (h - B, h, H - B, H)]
    for sx0, sx1, dx0, dx1 in xs:
        for sy0, sy1, dy0, dy1 in ys:
            if sx1 <= sx0 or sy1 <= sy0 or dx1 <= dx0 or dy1 <= dy0:
                continue
            part = img.crop((sx0, sy0, sx1, sy1)).resize((dx1 - dx0, dy1 - dy0), Image.NEAREST)
            out.alpha_composite(part, (dx0, dy0))
    return out


def render_uikit(spec, col, out_dir, zoom, helpers):
    u = spec["uikit"]
    name = spec["name"]
    K, sheets = build_kit(spec, col)
    width = int(u.get("columns", 256))
    widest = max(img.width for _, img, _, _ in K.pieces) + 4
    width = max(width, widest)
    pos, height = pack(K.pieces, width)
    atlas = blank(width, height)
    sprites = []
    pdir = os.path.join(out_dir, "pieces")
    os.makedirs(pdir, exist_ok=True)
    for nm, img, group, extra in K.pieces:
        x, y = pos[nm]
        atlas.alpha_composite(img, (x, y))
        sp = dict({"name": f"{name}_{nm}", "x": x, "y": y, "w": img.width, "h": img.height,
                   "pivot": [0.5, 0.5], "group": group}, **{k: v for k, v in extra.items() if k != "border"})
        if extra.get("border"):
            L, B, R, T = extra["border"]
            sp["border"] = [L, B, R, T]
            sp["nine_slice"] = [L, T, R, B]
        sprites.append(sp)
        img.save(os.path.join(pdir, f"{name}_{nm}.png"))
    rr = u.get("reference_resolution", [480, 270])
    png = os.path.join(out_dir, f"{name}_atlas.png")
    atlas.save(png)
    with open(os.path.join(out_dir, f"{name}_atlas.json"), "w", encoding="utf-8") as f:
        json.dump({"sprites": sprites, "meta": {
            "app": "SpriteForge", "version": helpers["VERSION"], "kind": "ui_kit", "image": f"{name}_atlas.png",
            "size": {"w": width, "h": height}, "unity": {"ppu": 100},
            "ui": {"reference_resolution": rr, "grid": 4}}}, f, indent=2)
    out = {"out_dir": out_dir, "sheet": png, "atlas": png, "pieces": len(K.pieces), "sheets": []}
    write_sheet = helpers["write_sheet"]
    for sname, rendered, anims, W, H in sheets:
        p, _ = write_sheet(f"{name}_{sname}", rendered, anims, out_dir, W, H,
                           {"ui": {"reference_resolution": rr, "grid": 4}, "unity": {"ppu": 100, "pivot": [0.5, 0.5]}})
        out["sheets"].append(p)
    out["preview"] = uikit_preview(name, K, sheets, atlas, out_dir, zoom or 3, helpers)
    out["lint"] = ["ui kit generator (check the preview: states, 9-slice stretches, spinner frames)"]
    return out


def uikit_preview(name, K, sheets, atlas, out_dir, zoom, helpers):
    by = {nm: (img, extra) for nm, img, _, extra in K.pieces}

    def first(pred):
        return next((nm for nm in by if pred(nm) and by[nm][1].get("border")), None)

    tiles = []
    for nm, grow in ((first(lambda n: n.startswith("button_") and n.endswith("_normal")), (48, 0)),
                     (first(lambda n: n.startswith("button_") and n.endswith("_pressed")), (48, 0)),
                     (first(lambda n: n.startswith("panel_") and n.endswith("_screen")), (40, 16)),
                     (first(lambda n: n.startswith("frame_")), (40, 16))):
        if nm:
            img, extra = by[nm]
            tiles.append(nine_slice_stretch(img, extra["border"], img.width + grow[0], img.height + grow[1]))
    for tag, grow in (("h", (40, 0)), ("v", (0, 24))):
        fr = by.get(f"bar_{tag}_frame")
        fills = [nm for nm in by if nm.startswith(f"bar_{tag}_") and nm.endswith("_fill")]
        if fr and fills:
            img, extra = fr
            big = nine_slice_stretch(img, extra["border"], img.width + grow[0], img.height + grow[1])
            fimg, fextra = by[fills[0]]
            big.alpha_composite(nine_slice_stretch(fimg, fextra["border"], big.width, big.height))
            tiles.append(big)
    spin = [fr for _, rendered, _, _, _ in sheets for tag, frs in rendered.items() if tag == "spin" for fr in frs]
    pad = 4
    row1_h = max([t.height for t in tiles] or [0])
    row1_w = sum(t.width + pad for t in tiles) + pad
    sp_w = sum(f.width + pad for f in spin) + pad
    W = max(atlas.width, row1_w, sp_w) + 2 * pad
    H = atlas.height + row1_h + (max([f.height for f in spin] or [0]) + pad) + 4 * pad
    canvas = helpers["checkerboard"](W, H)
    canvas.alpha_composite(atlas, (pad, pad))
    x, y = pad, atlas.height + 2 * pad
    for t in tiles:
        canvas.alpha_composite(t, (x, y))
        x += t.width + pad
    x, y = pad, y + row1_h + pad
    for f in spin:
        canvas.alpha_composite(f, (x, y))
        x += f.width + pad
    big = canvas.resize((W * zoom, H * zoom), Image.NEAREST)
    p = os.path.join(out_dir, f"{name}_preview.png")
    big.save(p)
    return p
