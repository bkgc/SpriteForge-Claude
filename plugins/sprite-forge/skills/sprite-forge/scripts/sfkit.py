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


# ------------------------------------------------------------------ more pieces (same skeleton)
HEADS.update({
    "elf": ([7, 7], ["...hhhhhh..",
                     "..hHHIIHHh.",
                     ".hHHIHHHHHh",
                     ".hHHHHHHHHh",
                     ".hHHkkkkkkk",
                     "kkhHkkekkek",
                     ".KkhkkekkeK",
                     "..hhkkkkkkK",
                     "...h.KKkkK."]),
    "dwarf": ([8, 7], ["..hhhhhh..",
                       ".hHHIIHHh.",
                       "hHHIHHHHHh",
                       "hHHkkkkkkk",
                       "hHkkkekkek",
                       "hhkkkekkeK",
                       ".hHHHkkHHH",
                       ".hHHHHHHHh",
                       "..hHHHHHh.",
                       "...hHHHh.."]),
    "bald": ([8, 7], ["...kkkkk..",
                      "..kjjkkkk.",
                      ".kjkkkkkkK",
                      ".kkkkkkkkK",
                      "hkkkkkkkkk",
                      "hkkkekkkek",
                      "hhkkekkkek",
                      ".KkkkkkkkK",
                      "..KKkkkKK."]),
    "ninja": ([8, 7], ["..pppppp..",
                       ".pPPPPPPp.",
                       "pPPPPPPPPp",
                       "pPPPPPPPPp",
                       "pPPkkkkkkk",
                       "pPPkkekkek",
                       "pPpPPPPPPP",
                       ".pPPPPPPPp",
                       "..pppppp.."]),
})
TOPS.update({
    "straw_hat": ([6, 4], ["...gGGGGg...",
                           "..gGGGGGGg..",
                           "ggGGGGGGGGgg"]),
    "bandana": ([8, 6], ["..pPPPPp..",
                         ".pPRRPPPPp",
                         "pp........",
                         "p........."]),
    "halo": ([9, 2], [".GGGGGG.",
                      "G......G",
                      ".GGGGGG."]),
    "hood_up": ([7, 5], ["...pppppp...",
                         "..pPPPPPPp..",
                         ".pPPRRPPPPp.",
                         "pPPP........",
                         "pPP.........",
                         "pP.........."]),
})
BODIES.update({
    "apron": ([10, 15], [".PPPPP.",
                         "pPBBBPp",
                         "pPBBBPp",
                         "lLBBBLl",
                         "pBBBBBp",
                         ".pp.pp."]),
    "cloak": ([8, 15], ["..PPPPP..",
                        ".pPPRRPPp",
                        "pp.PRPPPp",
                        "pp.LLGLLl",
                        "pp.PPPPPp",
                        "p...pp.pp"]),
    "vest": ([10, 15], [".BBBBB.",
                        "lBPPPBl",
                        "lBPPPBl",
                        "vvvGvvv",
                        "lsSSSSl",
                        ".ss.ss."]),
})
WEAPONS.update({
    "hammer": ([15, 7], ["NNNNNN",
                         "NOOQON",
                         "NOOOON",
                         "MNNNNM",
                         ".L....",
                         ".L....",
                         ".L....",
                         ".L....",
                         ".L....",
                         ".L....",
                         ".L....",
                         ".L....",
                         ".l....",
                         ".l...."]),
    "mace": ([14, 9], ["..N..",
                       ".NOQN",
                       "NOOQN",
                       ".NNN.",
                       "..L..",
                       "..L..",
                       "..L..",
                       "..L..",
                       "..L..",
                       "..L..",
                       "..l..",
                       "..l.."]),
    "wand": ([15, 11], ["TR.",
                        "RR.",
                        ".L.",
                        ".L.",
                        ".L.",
                        ".L.",
                        ".L.",
                        ".l.",
                        ".l.",
                        ".l."]),
    "scythe": ([6, 4], ["....NNNNNNL",
                        "..NNOOOOQQL",
                        ".NO.......L",
                        "NO........L",
                        "N.........L",
                        "..........L",
                        "..........L",
                        "..........L",
                        "..........L",
                        "..........L",
                        "..........L",
                        "..........L",
                        "..........L",
                        "..........L",
                        "..........L",
                        "..........L",
                        "..........l",
                        "..........l"]),
    "pitchfork": ([14, 2], ["N.N.N",
                            "N.N.N",
                            "NNNNN",
                            "..L..",
                            "..L..",
                            "..L..",
                            "..L..",
                            "..L..",
                            "..L..",
                            "..L..",
                            "..L..",
                            "..L..",
                            "..L..",
                            "..L..",
                            "..L..",
                            "..L..",
                            "..L..",
                            "..L..",
                            "..l..",
                            "..l..",
                            "..l.."]),
})
for _t in (SLOTS["primary"], SLOTS["hair"]):
    _t.setdefault("black", ["ink", "s0", "s1"])
SLOTS["primary"].setdefault("orange", ["r1", "r2", "r3"])
SWING = {"sword", "axe", "dagger", "spear", "staff", "hammer", "mace", "scythe", "pitchfork"}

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

PRESETS.update({
    "elf":         dict(head="elf", body="tunic", arms="cloth", legs="cloth", weapon="bow", hair="blonde", primary="green",
                        secondary="brown", skin="pale"),
    "dwarf":       dict(head="dwarf", top="horns", body="armor", arms="armor", legs="armor", weapon="hammer", hair="red",
                        metal="bronze", skin="human"),
    "paladin":     dict(head="knight", top="halo", body="tabard", arms="armor", legs="armor", weapon="mace", shield="kite",
                        primary="gold", metal="steel"),
    "cleric":      dict(head="bald", top="halo", body="robe", arms="cloth", legs="none", weapon="mace", primary="white",
                        skin="human"),
    "monk":        dict(head="bald", body="robe", arms="bare", legs="none", weapon="staff", primary="orange", skin="dark"),
    "witch":       dict(head="long_hair", top="wizard_hat", body="robe", arms="cloth", legs="none", weapon="wand",
                        hair="black", primary="purple", skin="pale"),
    "ninja":       dict(head="ninja", body="leather", arms="leather", legs="cloth", weapon="dagger", primary="black",
                        secondary="black", skin="human"),
    "pirate":      dict(head="human", top="bandana", body="vest", arms="bare", legs="cloth", weapon="sword", hair="brown",
                        primary="red", secondary="brown", skin="human"),
    "farmer":      dict(head="human", top="straw_hat", body="apron", arms="cloth", legs="cloth", weapon="pitchfork",
                        hair="brown", primary="blue", secondary="brown", skin="human"),
    "ranger":      dict(head="hood", body="cloak", arms="leather", legs="cloth", weapon="bow", primary="green",
                        secondary="brown", skin="human"),
    "necromancer": dict(head="hood", body="robe", arms="cloth", legs="none", weapon="wand", primary="purple",
                        skin="undead", role="enemy"),
    "reaper":      dict(head="skull", top="hood_up", body="cloak", arms="bone", legs="none", weapon="scythe",
                        primary="black", skin="bone", metal="steel", role="enemy"),
    "demon":       dict(head="human", top="horns", body="armor", arms="bare", legs="armor", weapon="axe", hair="black",
                        skin="demon", metal="dark", role="enemy"),
})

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
    if preset in MONSTERS:
        return compose_monster(name, preset, **over)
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
    swing = o["weapon"] in SWING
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
            "arm_front": {"rot": [-110, 60, 90, 45, 20]}, "body": {"rot": [-5, 6, 8, 4, 2], "x": [-1, 1, 1, 1, 0]},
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
        "character": {"genre": "platformer", "role": o["role"], "equipment": False, "max_colors": 16,
                      "strike_frame": {act: 1}},
        "size": [28, 28], "scale": 1, "margin": [8, 8, 8, 0],
        "palette": _palette(o), "outline": {"color": "x"},
        "unity": {"ppu": 16, "pivot": [0.5, round(1 / 36, 3)]},
        "kit": {k: o[k] for k in ("head", "top", "body", "arms", "legs", "weapon", "shield", "skin", "hair",
                                  "primary", "secondary", "metal")},
        "parts": parts, "animations": anims,
        "effects": {"flash": "B", "silhouette": "x"},
    }


# ------------------------------------------------------------------ monsters (own bodies, same cell and style)
MONSTERS = {
    "slime": dict(primary="green", parts=[
        ("body", [7, 13], [14, 23], ["....pppppp....",
                                     "..ppPPPPPPpp..",
                                     ".pPPPRRPPPPPp.",
                                     ".pPPRRPPPPPPp.",
                                     "pPPPRPPPPPPPPp",
                                     "pPPPPPPEePPEep",
                                     "pPPPPPPEePPEep",
                                     "pPPPPPPPPPPPPp",
                                     "pPPPPPPPPPPPPp",
                                     ".ppPPPPPPPPpp.",
                                     "...pppppppp..."], None)]),
    "bat": dict(primary="purple", fly=True, parts=[
        ("wing_back", [5, 9], [11, 11], ["P.....",
                                          "PP..P.",
                                          "pPPPPP",
                                          ".ppPPP",
                                          "...p.p"], "body"),
        ("body", [11, 8], [14, 13], [".P..P.",
                                     "pPPPPp",
                                     "pRPPRp",
                                     "pPPPPp",
                                     ".pBBp.",
                                     "..pp.."], None),
        ("wing_front", [17, 9], [16, 11], [".....P",
                                           ".P..PP",
                                           "PPPPPp",
                                           "PPPpp.",
                                           "p.p..."], "body")]),
    "ghost": dict(primary="white", fly=True, parts=[
        ("body", [8, 6], [14, 19], ["...pppppp...",
                                    "..pPPPPPPp..",
                                    ".pPPRRPPPPp.",
                                    ".pPRRPPPPPp.",
                                    "pPPPPPPPPPPp",
                                    "pPPPPxPPxPPp",
                                    "pPPPPxPPxPPp",
                                    "pPPPPPPPPPPp",
                                    "pPPPPPxxPPPp",
                                    "pPPPPPPPPPPp",
                                    "pPPPPPPPPPPp",
                                    "pPPPPPPPPPPp",
                                    "pPpPPpPPpPPp",
                                    ".p..p..p..p."], None)]),
    "mushroom": dict(primary="red", skin="pale", parts=[
        ("stem", [10, 15], [14, 23], [".kkkkkk.",
                                      "kkkekkek",
                                      "kkkekkek",
                                      "kkkkkkkk",
                                      "Kkkkxxkk",
                                      ".KkkkkK.",
                                      ".ll..ll.",
                                      ".ll..ll."], None),
        ("cap", [7, 9], [14, 15], ["....pppppp....",
                                   "..pPPBBPPPPp..",
                                   ".pPPBBPPPPBPp.",
                                   "pPPPPPPPBBPPPp",
                                   "pPBPPPPPPPPPPp",
                                   "pppppppppppppp"], "stem")]),
    "wisp": dict(primary="orange", fly=True, parts=[
        ("body", [9, 6], [14, 18], ["....R.....",
                                    "...RR..R..",
                                    "..RRP.RR..",
                                    "..RPPRRP..",
                                    ".RPPPPPPR.",
                                    ".RPPGGPPR.",
                                    "RPPGGGGPPR",
                                    "RPPGEGEGPR",
                                    "RPPGEGEGPR",
                                    "pPPGGGGPPp",
                                    ".pPPGGPPp.",
                                    "..pPPPPp..",
                                    "...pppp..."], None)]),
}


def compose_monster(name, kind, **over):
    """Build a spec for a small monster (slime, bat, ghost, mushroom, wisp) in the kit style."""
    m = MONSTERS[kind]
    o = dict(DEFAULTS, role="enemy")
    o.update({k: v for k, v in m.items() if k in SLOTS})
    o.update({k: v for k, v in over.items() if v is not None and k in SLOTS})
    fly = m.get("fly", False)
    parts = [{"id": "shadow", "outline": False, "shapes": [{"type": "ellipse", "box": [9 if fly else 8, 23, 19 if fly else 20, 26],
                                                            "fill": "shadow"}]}]
    for pid, org, pivot, rows, parent in m["parts"]:
        part = dict({"id": pid, "pivot": pivot, "self_outline": True}, **_piece(org, rows))
        if parent:
            part["parent"] = parent
        parts.append(part)
    if kind == "slime":
        anims = {
            "idle": {"frames": 4, "durations": [220, 180, 220, 180], "tracks": {
                "body": {"sy": [1, 0.92, 0.88, 0.94], "sx": [1, 1.06, 1.1, 1.04]}}},
            "walk": {"frames": 6, "fps": 10, "tracks": {
                "body": {"y": [0, -2, -5, -6, -3, 0], "sy": [0.8, 1.15, 1.1, 1, 1.05, 0.85], "sx": [1.2, 0.9, 0.92, 1, 0.95, 1.15]}}},
            "attack": {"frames": 5, "loop": False, "durations": [260, 60, 120, 100, 100], "tracks": {
                "body": {"sy": [0.75, 1.2, 1, 0.9, 1], "sx": [1.25, 0.85, 1.05, 1.05, 1], "x": [-2, 4, 5, 2, 0],
                         "y": [0, -4, -1, 0, 0]}}},
            "hurt": {"frames": 3, "loop": False, "durations": [80, 120, 120], "tracks": {
                "body": {"sx": [1.2, 0.9, 1], "sy": [0.8, 1.1, 1], "x": [-2, -1, 0]}}},
            "death": {"frames": 5, "loop": False, "durations": [100, 100, 120, 140, 300], "tracks": {
                "body": {"sy": [0.8, 0.6, 0.4, 0.25, 0.2], "sx": [1.2, 1.35, 1.5, 1.6, 1.6], "erode": [0, 0.2, 0.45, 0.7, 0.95]}}},
        }
    elif kind == "bat":
        flap = {"wing_back": {"rot": [30, -20, -40, -10]}, "wing_front": {"rot": [-30, 20, 40, 10]}}
        anims = {
            "idle": {"frames": 4, "fps": 10, "tracks": dict(flap, body={"y": [-6, -7, -8, -7]})},
            "walk": {"frames": 4, "fps": 14, "tracks": dict(flap, body={"y": [-6, -8, -7, -6], "rot": [10, 10, 10, 10]})},
            "attack": {"frames": 5, "loop": False, "durations": [260, 60, 120, 100, 100], "tracks": {
                "wing_back": {"rot": [40, -40, -40, 0, 20]}, "wing_front": {"rot": [-40, 40, 40, 0, -20]},
                "body": {"y": [-8, -4, -3, -5, -7], "x": [-2, 3, 3, 1, 0], "rot": [-15, 25, 25, 10, 0]}}},
            "hurt": {"frames": 3, "loop": False, "durations": [80, 120, 120], "tracks": {
                "wing_back": {"rot": [40, 10, 0]}, "wing_front": {"rot": [-40, -10, 0]},
                "body": {"y": [-6, -5, -6], "x": [-2, -1, 0], "rot": [-15, -8, 0]}}},
            "death": {"frames": 5, "loop": False, "durations": [100, 100, 100, 120, 300], "tracks": {
                "body": {"y": [-6, -4, -1, 0, 0], "rot": [30, 90, 150, 180, 180]},
                "wing_back": {"rot": [0, 30, 60, 60, 60]}, "wing_front": {"rot": [0, -30, -60, -60, -60]}}},
        }
    elif kind == "ghost":
        anims = {
            "idle": {"frames": 4, "durations": [240, 200, 240, 200], "tracks": {
                "body": {"y": [-2, -3, -4, -3], "rot": [0, -3, 0, 3], "opacity": [0.9, 0.9, 0.9, 0.9]}}},
            "walk": {"frames": 6, "fps": 10, "tracks": {
                "body": {"y": [-2, -3, -4, -4, -3, -2], "rot": [8, 8, 8, 8, 8, 8], "x": [0, 0, 1, 1, 0, 0]}}},
            "attack": {"frames": 5, "loop": False, "durations": [260, 60, 120, 100, 100], "tracks": {
                "body": {"sx": [0.9, 1.2, 1.15, 1, 1], "sy": [1.1, 0.9, 0.95, 1, 1], "x": [-3, 4, 5, 2, 0], "y": [-3, -2, -2, -3, -3]}}},
            "hurt": {"frames": 3, "loop": False, "durations": [80, 120, 120], "tracks": {
                "body": {"x": [-3, -1, 0], "fade": [0.4, 0.2, 0]}}},
            "death": {"frames": 5, "loop": False, "durations": [100, 100, 120, 140, 300], "tracks": {
                "body": {"y": [-3, -5, -7, -9, -10], "fade": [0.1, 0.3, 0.55, 0.8, 0.95]}}},
        }
    elif kind == "mushroom":
        anims = {
            "idle": {"frames": 4, "durations": [240, 200, 240, 200], "tracks": {
                "cap": {"y": [0, 0, 1, 1], "delay": 1}, "stem": {"sy": [1, 1, 0.95, 0.95]}}},
            "walk": {"frames": 6, "fps": 10, "tracks": {
                "stem": {"y": [0, -2, -3, -2, 0, 0], "rot": [-5, 0, 5, 0, -5, 0]}, "cap": {"rot": [5, 0, -5, 0, 5, 0]}}},
            "attack": {"frames": 5, "loop": False, "durations": [260, 60, 120, 100, 100], "tracks": {
                "stem": {"rot": [-15, 20, 25, 10, 0], "x": [-2, 3, 4, 1, 0]}, "cap": {"rot": [-10, 15, 20, 5, 0]}}},
            "hurt": {"frames": 3, "loop": False, "durations": [80, 120, 120], "tracks": {
                "stem": {"rot": [-12, -6, 0], "x": [-2, -1, 0]}}},
            "death": {"frames": 5, "loop": False, "durations": [100, 100, 120, 140, 300], "tracks": {
                "stem": {"sy": [0.9, 0.7, 0.5, 0.35, 0.3], "sx": [1.1, 1.2, 1.3, 1.3, 1.3]},
                "cap": {"y": [1, 3, 5, 6, 6], "rot": [0, -10, -20, -25, -25]}}},
        }
    else:  # wisp
        anims = {
            "idle": {"frames": 4, "fps": 8, "tracks": {
                "body": {"y": [-3, -4, -5, -4], "sy": [1, 1.08, 1, 0.94], "sx": [1, 0.95, 1, 1.05]}}},
            "walk": {"frames": 4, "fps": 12, "tracks": {
                "body": {"y": [-3, -5, -4, -3], "rot": [10, 12, 8, 10], "sy": [1.05, 1.1, 1, 1.05]}}},
            "attack": {"frames": 5, "loop": False, "durations": [260, 60, 120, 100, 100], "tracks": {
                "body": {"sy": [0.85, 1.25, 1.15, 1, 1], "sx": [1.15, 0.9, 0.95, 1, 1], "x": [-2, 4, 5, 2, 0], "y": [-3, -4, -4, -3, -3]}}},
            "hurt": {"frames": 3, "loop": False, "durations": [80, 120, 120], "tracks": {
                "body": {"x": [-2, -1, 0], "sy": [0.8, 0.95, 1]}}},
            "death": {"frames": 5, "loop": False, "durations": [100, 100, 120, 140, 300], "tracks": {
                "body": {"sy": [1.2, 1.3, 1.1, 0.8, 0.5], "sx": [0.9, 0.8, 0.7, 0.6, 0.5], "erode": [0, 0.25, 0.5, 0.75, 0.95],
                         "y": [-4, -6, -8, -9, -10]}}},
        }
    return {
        "name": name,
        # creatures lunge with their whole body (no smear) and may float/bob freely
        "character": {"genre": "platformer", "role": "enemy", "body": "creature", "equipment": False, "max_colors": 16,
                      "strike_frame": {"attack": 1}},
        "size": [28, 28], "scale": 1, "margin": [8, 8, 8, 0],
        "palette": _palette(o), "outline": {"color": "x"},
        "unity": {"ppu": 16, "pivot": [0.5, round(1 / 36, 3)]},
        "kit": {"monster": kind, **{k: o[k] for k in SLOT_CHARS}},
        "parts": parts, "animations": anims,
        "effects": {"flash": "B", "silhouette": "x"},
    }
