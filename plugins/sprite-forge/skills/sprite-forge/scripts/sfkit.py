"""SpriteForge chibi character kit: hand-drawn pixel pieces (heads, bodies, arms, legs, weapons,
shields) on one shared skeleton, recoloured through colour slots and assembled into a full spec with
idle, walk, jump, attack, hurt and death animations.

Style: side / 3-4 view facing right, big head (~half the height), 1 px ink outline around every
piece (`self_outline`) so overlapping limbs keep their line, 3-step hue-shifted ramps, light from
the top-left, soft ground shadow. Cell 28x28, feet on row 24.

Piece characters (slots are recoloured per character):
  skin  K k j        (shadow, base, light)       hair/hat  h H I
  metal M N O Q      (dark .. glint)             primary   p P R   (cloth / plume / gem)
  secondary s S T                                leather   v l L w (darkest .. light)
  gold  g G          eye   e (ink)  E (white)    bone/white beard  b B
"""
from __future__ import annotations

SLOTS = {
    "skin": {"human": ["k1", "k2", "k3"], "pale": ["k2", "k3", "wh"], "dark": ["k0", "k1", "k2"],
             "goblin": ["e1", "e2", "e3"], "orc": ["e0", "e1", "e2"], "bone": ["n1", "n2", "n3"],
             "demon": ["c1", "c2", "c3"], "undead": ["n0", "n1", "n2"]},
    "hair": {"brown": ["w0", "w1", "w2"], "blonde": ["o0", "o1", "o2"], "red": ["c0", "c1", "c2"],
             "black": ["ink", "s0", "s1"], "white": ["s2", "s3", "s4"], "blue": ["b0", "b1", "b2"],
             "purple": ["p0", "p1", "p2"], "green": ["l1", "l2", "l3"]},
    "primary": {"red": ["c0", "c1", "c2"], "blue": ["b0", "b1", "b2"], "green": ["l1", "l2", "l3"],
                "purple": ["p0", "p1", "p2"], "brown": ["w0", "w1", "w2"], "gold": ["o0", "o1", "o2"],
                "white": ["s3", "s4", "wh"], "grey": ["s0", "s1", "s2"], "teal": ["a0", "a1", "a2"]},
    "metal": {"steel": ["m1", "m2", "m3", "wh"], "dark": ["m0", "m1", "m2", "m3"], "gold": ["o0", "o1", "o2", "wh"],
              "bronze": ["w1", "w2", "w3", "o2"]},
}
SLOTS["secondary"] = SLOTS["primary"]

BASE_CHARS = {"v": "w1", "l": "w1", "L": "w2", "w": "w2", "g": "o1", "G": "o2", "e": "ink", "E": "wh",
              "b": "n2", "B": "n3", "x": "ink"}
SLOT_CHARS = {"skin": "Kkj", "hair": "hHI", "metal": "MNOQ", "primary": "pPR", "secondary": "sST"}

# ------------------------------------------------------------------ pieces: (origin [x, y], rows)
HEADS = {
    "human": ([8, 7], ["..hhhhhh..",
                       ".hHHIIHHh.",
                       "hHHIHHHHHh",
                       "hHHHHHHHHh",
                       "hHHkkkkkkk",
                       "hHkkkekkek",
                       "hhkkkekkek",
                       ".hkkkkkkkK",
                       "..KKkkkkK."]),
    "long_hair": ([8, 7], ["..hhhhhh..",
                           ".hHHIIHHh.",
                           "hHHIHHHHHh",
                           "hHHHHHHHHh",
                           "hHHHkkkkkk",
                           "hHHkkekkek",
                           "hHhkkekkek",
                           "hHhkkkkkkK",
                           "hHh.KkkkK.",
                           ".hh......."]),
    "knight": ([8, 7], ["...NNNNN..",
                        "..NOOONNN.",
                        ".NOQOONNNM",
                        ".NOONNNNNM",
                        ".NNxxxxxxx",
                        ".NONNNNNNM",
                        ".NONNxNxNM",
                        ".MNNNNNNNM",
                        "..MMMMMMM."]),
    "soldier": ([8, 7], ["...NNNNN..",
                         "..NOOQNNN.",
                         ".NOOONNNNM",
                         ".NNNNNNNNM",
                         "MMkkkkNkkk",
                         "MkkkekNkek",
                         "MkkkekkkeK",
                         ".KkkkkkkkK",
                         "..KKKkkKK."]),
    "horned": ([8, 7], ["...NNNNN..",
                        "..NOOQNNN.",
                        ".NOOONNNNM",
                        "MMMMMMMMMM",
                        ".kkkkkkkkk",
                        ".kkkekkkek",
                        ".kkkekkkek",
                        ".KkkkkkkkK",
                        "..KKkkkKK."]),
    "wizard": ([8, 8], ["..hhhhhh..",
                        "hhhhhhhhhh",
                        ".hkkkkkkk.",
                        ".kkkekkek.",
                        ".kkkekkek.",
                        ".kkbBBBBk.",
                        ".KbBBBBBb.",
                        "..bBBBBb..",
                        "...bBBb..."]),
    "hood": ([8, 7], ["..pppppp..",
                      ".pPPPPPPp.",
                      "pPPRRPPPPp",
                      "pPPPPPPPPp",
                      "pPPxkkkkkk",
                      "pPPkkekkek",
                      "pPPkkekkek",
                      "pPpKkkkkkK",
                      ".pp.KKKK.."]),
    "goblin": ([7, 8], [".....kkkkk...",
                        "....kjjkkkk..",
                        "Kk.kjkkkkkkk.",
                        ".Kkkkkkkkkkkk",
                        "..KkkkEekkEek",
                        "...kkkEekkEek",
                        "...KkkkkkkkkK",
                        "....KkxxxxkK.",
                        ".....KKKKKK.."]),
    "skull": ([8, 7], ["..bbbbbb..",
                       ".bBBBBBBb.",
                       "bBBBBBBBBb",
                       "bBBBBBBBBb",
                       "bBBxxBBxxb",
                       "bBBxxBBxxb",
                       ".bBBBxBBb.",
                       "..bxbxbxb.",
                       "...bbbbb.."]),
}
# hats and plumes sit on top of a head (parent: head)
TOPS = {
    "plume": ([9, 2], ["..RRR.",
                       ".RPPR.",
                       "RPPp..",
                       "Pp....",
                       "p....."]),
    "wizard_hat": ([6, 0], ["......PP....",
                            ".....PRPp...",
                            "....pPRPp...",
                            "....pPPPp...",
                            "...pPPPPPp..",
                            "...pPGGGPp..",
                            "..pPPPPPPPp.",
                            "pPPPPPPPPPPp"]),
    "horns": ([6, 3], ["B............B",
                       "bB..........Bb",
                       ".bB........Bb.",
                       "..bb......bb.."]),
    "crown": ([10, 4], ["G.G.G.",
                        "GgGgGg",
                        "gggggg"]),
}
BODIES = {
    "tunic": ([10, 15], [".PPPPP.",
                         "pPRRPPp",
                         "pPRPPPp",
                         "lLLGLLl",
                         "pPPPPPp",
                         ".pp.pp."]),
    "armor": ([10, 15], [".NNNNN.",
                         "MNOQONM",
                         "MNOONNM",
                         "lLLgLLl",
                         "MNNNNNM",
                         ".MM.MM."]),
    "tabard": ([10, 15], [".NNNNN.",
                          "MPPGPPM",
                          "MPRGPPM",
                          "lLLgLLl",
                          "MpPPPpM",
                          ".pp.pp."]),
    "robe": ([9, 15], ["..PPPPP..",
                       ".pPRRPPp.",
                       ".pPRPPPp.",
                       ".pPPGPPp.",
                       ".pPPPPPp.",
                       "pPRPPPPPp",
                       "pPPPPPPPp",
                       "pPPPPPPPp",
                       ".ppp.ppp."]),
    "ribs": ([10, 15], [".bBBBb.",
                        "b.BxB.b",
                        "bBBxBBb",
                        ".b.x.b.",
                        "..bBb..",
                        ".bb.bb."]),
    "leather": ([10, 15], [".lLLLl.",
                           "lLwwLLl",
                           "lLwLLLl",
                           "vvvGvvv",
                           "lLLLLLl",
                           ".ll.ll."]),
}
ARMS = {  # same rows for the front and back arm; the back one is drawn darker by its position
    "cloth": ["PP", "pP", "pP", "pP", "kk"],
    "armor": ["NO", "MN", "MN", "MN", "MN"],
    "bone": ["bB", ".b", ".B", ".b", "bB"],
    "bare": ["kk", "Kk", "Kk", "Kk", "kk"],
    "leather": ["LL", "lL", "lL", "lL", "kk"],
}
LEGS = {
    "cloth": ["sS", "sS", "lL", "lLL"],
    "armor": ["MN", "MN", "MN", "MNN"],
    "bone": ["bB", ".b", ".B", "bBB"],
    "bare": ["Kk", "Kk", "Kk", "KkK"],
    "none": None,
}
# weapons are drawn around the front hand at (16, 20); pivot = the hand
WEAPONS = {
    "sword": ([15, 8], ["..Q.",
                        ".QO.",
                        ".QO.",
                        ".QO.",
                        ".QO.",
                        ".QO.",
                        ".QO.",
                        ".QN.",
                        ".QN.",
                        ".ON.",
                        "gGGg",
                        ".l..",
                        ".l..",
                        ".G.."]),
    "axe": ([14, 7], ["...NQ.",
                      "..NOOQ",
                      "..NOOO",
                      "..lNOO",
                      "..l.NN",
                      "..L...",
                      "..L...",
                      "..L...",
                      "..L...",
                      "..L...",
                      "..L...",
                      "..L...",
                      "..l...",
                      "..l..."]),
    "staff": ([15, 2], [".RR.",
                        "RTRp",
                        "RRpp",
                        ".pp.",
                        ".lL.",
                        "..L.",
                        "..L.",
                        "..L.",
                        "..L.",
                        "..L.",
                        "..L.",
                        "..L.",
                        "..L.",
                        "..L.",
                        "..L.",
                        "..L.",
                        "..L.",
                        "..L.",
                        "..L.",
                        "..l.",
                        "..l.",
                        "..l."]),
    "spear": ([16, 1], [".Q.",
                        "QON",
                        "QON",
                        ".N.",
                        ".L.",
                        ".L.",
                        ".L.",
                        ".L.",
                        ".L.",
                        ".L.",
                        ".L.",
                        ".L.",
                        ".L.",
                        ".L.",
                        ".L.",
                        ".L.",
                        ".L.",
                        ".L.",
                        ".L.",
                        ".l.",
                        ".l.",
                        ".l.",
                        ".l."]),
    "dagger": ([16, 14], [".Q",
                          "QO",
                          "QN",
                          "gG",
                          "l.",
                          "l."]),
    "bow": ([16, 10], ["Lw..",
                       "L.w.",
                       "l..w",
                       "l..w",
                       "l..w",
                       "l..w",
                       "l..w",
                       "l..w",
                       "L.w.",
                       "Lw.."]),
    "none": None,
}
SHIELDS = {
    "round": ([6, 15], [".lLLl.",
                        "lPPRPl",
                        "lPGGPl",
                        "lPGGPl",
                        "lpPPpl",
                        ".llll."]),
    "kite": ([6, 15], ["NNNNN",
                       "NPRPN",
                       "NGGGN",
                       "NPGPN",
                       ".NPN.",
                       "..N.."]),
    "none": None,
}

PRESETS = {
    "knight":   dict(head="knight", top="plume", body="tabard", arms="armor", legs="armor", weapon="sword",
                     shield="kite", primary="red", metal="steel"),
    "soldier":  dict(head="soldier", body="armor", arms="armor", legs="armor", weapon="spear", primary="blue",
                     metal="steel", skin="human"),
    "warrior":  dict(head="human", body="leather", arms="bare", legs="cloth", weapon="axe", hair="red",
                     secondary="brown", skin="human"),
    "wizard":   dict(head="wizard", top="wizard_hat", body="robe", arms="cloth", legs="none", weapon="staff",
                     primary="blue", skin="human"),
    "rogue":    dict(head="hood", body="leather", arms="leather", legs="cloth", weapon="dagger", primary="green",
                     secondary="brown", skin="human"),
    "archer":   dict(head="long_hair", body="tunic", arms="cloth", legs="cloth", weapon="bow", hair="blonde",
                     primary="green", secondary="brown", skin="human"),
    "princess": dict(head="long_hair", top="crown", body="robe", arms="cloth", legs="none", weapon="none",
                     hair="red", primary="purple", skin="pale"),
    "viking":   dict(head="horned", top="horns", body="leather", arms="bare", legs="cloth", weapon="axe",
                     shield="round", primary="red", secondary="brown", metal="steel", skin="human"),
    "goblin":   dict(head="goblin", body="leather", arms="bare", legs="bare", weapon="dagger", skin="goblin",
                     secondary="brown", role="enemy"),
    "orc":      dict(head="horned", top="horns", body="armor", arms="bare", legs="armor", weapon="axe",
                     skin="orc", metal="dark", role="enemy"),
    "skeleton": dict(head="skull", body="ribs", arms="bone", legs="bone", weapon="sword", shield="round",
                     skin="bone", primary="brown", metal="dark", role="enemy"),
}

DEFAULTS = dict(head="human", top=None, body="tunic", arms="cloth", legs="cloth", weapon="sword", shield="none",
                skin="human", hair="brown", primary="blue", secondary="brown", metal="steel", role="player")


def _palette(o):
    pal = {"$base": "forge"}
    for ch, key in BASE_CHARS.items():
        pal[ch] = "#" + _hex(key)
    for slot, chars in SLOT_CHARS.items():
        ramp = SLOTS[slot][o[slot]]
        for ch, key in zip(chars, ramp):
            pal[ch] = "#" + _hex(key)
    return pal


def _hex(key):
    from spriteforge import NAMED_PALETTES  # late import: spriteforge imports this module lazily
    return NAMED_PALETTES["forge"][key]


def _piece(origin, rows):
    return {"pixels": {"origin": origin, "rows": rows}}


def compose(name="hero", preset=None, **over):
    """Build a SpriteForge spec for a chibi character from a preset and/or explicit pieces."""
    o = dict(DEFAULTS)
    if preset:
        if preset not in PRESETS:
            raise ValueError(f"unknown preset '{preset}' ({', '.join(PRESETS)})")
        o.update(PRESETS[preset])
    o.update({k: v for k, v in over.items() if v is not None})
    for k, table in (("head", HEADS), ("body", BODIES), ("arms", ARMS), ("legs", LEGS), ("weapon", WEAPONS),
                     ("shield", SHIELDS)):
        if o[k] not in table:
            raise ValueError(f"unknown {k} '{o[k]}' ({', '.join(table)})")
    if o["top"] and o["top"] not in TOPS:
        raise ValueError(f"unknown top '{o['top']}' ({', '.join(TOPS)})")
    for slot in SLOT_CHARS:
        if o[slot] not in SLOTS[slot]:
            raise ValueError(f"unknown {slot} colour '{o[slot]}' ({', '.join(SLOTS[slot])})")
    parts = [{"id": "shadow", "outline": False, "shapes": [{"type": "ellipse", "box": [8, 23, 20, 26], "fill": "shadow"}]}]
    if o["shield"] != "none":
        org, rows = SHIELDS[o["shield"]]
        parts.append(dict({"id": "shield", "parent": "arm_back", "pivot": [9, 18], "self_outline": True},
                          **_piece(org, rows)))
    arm = ARMS[o["arms"]]
    parts.append(dict({"id": "arm_back", "parent": "body", "pivot": [10, 16], "self_outline": True},
                      **_piece([9, 16], arm)))
    if LEGS[o["legs"]]:
        parts.append(dict({"id": "leg_back", "pivot": [12, 21], "self_outline": True}, **_piece([11, 21], LEGS[o["legs"]])))
        parts.append(dict({"id": "leg_front", "pivot": [15, 21], "self_outline": True}, **_piece([14, 21], LEGS[o["legs"]])))
    borg, brows = BODIES[o["body"]]
    parts.append(dict({"id": "body", "pivot": [13, 21], "self_outline": True}, **_piece(borg, brows)))
    # sub-pixel breathing: one fold on the chest steps one ramp shade darker
    parts.append({"id": "chest", "parent": "body", "pivot": [13, 17], "ramp": ["R", "P", "p"] if o["body"] in
                  ("tunic", "robe", "tabard") else ["O", "N", "M"],
                  "shapes": [{"type": "points", "points": [[12, 17], [13, 17]],
                              "fill": "P" if o["body"] in ("tunic", "robe", "tabard") else "N"}]})
    horg, hrows = HEADS[o["head"]]
    parts.append(dict({"id": "head", "parent": "body", "pivot": [13, 15], "self_outline": True}, **_piece(horg, hrows)))
    if o["top"]:
        torg, trows = TOPS[o["top"]]
        tid = "plume" if o["top"] == "plume" else "hat"
        parts.append(dict({"id": tid, "parent": "head", "pivot": [torg[0] + 2, torg[1] + len(trows)],
                           "self_outline": True}, **_piece(torg, trows)))
    parts.append(dict({"id": "arm_front", "parent": "body", "pivot": [16, 16], "self_outline": True},
                      **_piece([15, 16], arm)))
    if WEAPONS[o["weapon"]]:
        worg, wrows = WEAPONS[o["weapon"]]
        parts.append(dict({"id": "weapon", "parent": "arm_front", "pivot": [16, 20], "self_outline": True},
                          **_piece(worg, wrows)))
    swing = o["weapon"] in ("sword", "axe", "dagger", "spear", "staff")
    if swing:
        sr = 9 if o["weapon"] == "dagger" else 13
        parts.append({"id": "smear", "outline": False, "shapes": [
            {"type": "smear", "center": [15, 18], "r": sr, "inner": sr - 3, "start": 250, "end": 390, "fill": "B"},
            {"type": "smear", "center": [15, 18], "r": sr, "inner": sr - 1, "start": 300, "end": 390, "fill": "E"}]})
    has_legs = bool(LEGS[o["legs"]])
    act = "attack" if swing else ("shoot" if o["weapon"] == "bow" else "cast")
    legs = lambda a, b: ({"leg_front": {"rot": a}, "leg_back": {"rot": b}} if has_legs else {})
    follow = {"delay": 1}
    anims = {
        "idle": {"frames": 4, "durations": [260, 200, 260, 200], "tracks": {
            "chest": {"shade": [0, 0, 1, 1]}, "arm_front": {"rot": [0, 0, 3, 3]}, "arm_back": {"rot": [0, 0, -3, -3]},
            **({"plume": dict(follow, rot=[0, 0, -8, -8])} if o["top"] == "plume" else {})}},
        "walk": {"frames": 6, "fps": 10, "tracks": {
            "body": {"y": [0, -1, 0, 0, -1, 0]},
            **legs({"keys": [[0, 30], [0.5, -30]], "ease": "smooth"}, {"keys": [[0, -30], [0.5, 30]], "ease": "smooth"}),
            "arm_front": {"rot": {"keys": [[0, -25], [0.5, 25]], "ease": "smooth"}},
            "arm_back": {"rot": {"keys": [[0, 25], [0.5, -25]], "ease": "smooth"}},
            **({"plume": dict(follow, rot={"keys": [[0, -10], [0.5, 0]], "ease": "smooth"})} if o["top"] == "plume" else {})}},
        "jump": {"frames": 5, "loop": False, "durations": [80, 80, 140, 80, 80], "tracks": {
            "body": {"y": [-2, -4, -5, -4, -2], "sy": [1.08, 1.04, 1, 1, 1]},
            **legs([-20, -35, -45, -25, 10], [20, 35, 45, 25, -10]),
            "arm_front": {"rot": [-15, -25, -20, -10, -5]}, "arm_back": {"rot": [-60, -80, -70, -40, -20]}}},
        # players strike within ~90 ms; enemies hold a readable wind-up so the player can react
        act: {"frames": 5, "loop": False,
              "durations": [40, 50, 160, 100, 100] if o["role"] == "player" else [260, 50, 160, 100, 100], "tracks": {
            "arm_front": {"rot": [-110, 50, 80, 50, 20]}, "body": {"rot": [-5, 6, 8, 4, 2], "x": [-1, 1, 1, 1, 0]},
            **({"weapon": {"visible": [1, 0, 1, 1, 1]}, "smear": {"visible": [0, 1, 0, 0, 0]}} if swing else {}),
            **({"plume": dict(follow, rot=[10, -15, -20, -10, -5])} if o["top"] == "plume" else {})}},
        "hurt": {"frames": 3, "loop": False, "durations": [80, 120, 120], "tracks": {
            "body": {"rot": [-12, -8, -3], "x": [-2, -1, 0]}, "head": {"rot": [-8, -5, 0]}}},
        "death": {"frames": 5, "loop": False, "durations": [100, 100, 120, 140, 400], "tracks": {
            "body": {"rot": [-10, -30, -60, -85, -90], "x": [1, 2, 3, 4, 4], "y": [0, 0, 1, 2, 2]},
            "arm_front": {"rot": [20, 40, 60, 70, 70]}}},
    }
    for a in anims.values():  # noqa: keep the smear hidden outside the swing
        tr = a["tracks"]
        if swing and "smear" not in tr:
            tr["smear"] = {"visible": 0}
    return {
        "name": name,
        # armoured, multi-material chibis need a few more colours than the 6-12 ideal
        "character": {"genre": "platformer", "role": o["role"], "equipment": False, "max_colors": 16},
        "size": [28, 28], "scale": 1, "margin": [8, 8, 8, 0],
        "palette": _palette(o), "outline": {"color": "x"},
        "unity": {"ppu": 16, "pivot": [0.5, round(1 / 36, 3)]},
        "kit": {k: o[k] for k in ("head", "top", "body", "arms", "legs", "weapon", "shield", "skin", "hair",
                                  "primary", "secondary", "metal")},
        "parts": parts, "animations": anims,
        "effects": {"flash": "B", "silhouette": "x"},
    }
