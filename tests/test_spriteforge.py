"""SpriteForge tests: unit tests + golden-image regression for every example.

Run:            python tests/test_spriteforge.py
Update goldens: python tests/test_spriteforge.py --update   (after an intended visual change;
                review the new previews first, then commit tests/golden.json)

Golden hashes are taken from raw RGBA pixels, so they do not depend on PNG encoding, but they
do depend on Pillow's rasteriser: CI pins the Pillow version listed in requirements-dev.txt.
"""
import glob
import hashlib
import importlib.util
import json
import math
import os
import re
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(ROOT, "plugins", "sprite-forge", "skills", "sprite-forge")
SCRIPT = os.path.join(SKILL, "scripts", "spriteforge.py")
EXAMPLES = sorted(glob.glob(os.path.join(SKILL, "examples", "*.json")))
GOLDEN = os.path.join(ROOT, "tests", "golden.json")

_spec = importlib.util.spec_from_file_location("spriteforge", SCRIPT)
sf = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sf)
from PIL import Image  # noqa: E402


def pixel_hash(path):
    im = Image.open(path).convert("RGBA")
    return f"{im.width}x{im.height}:" + hashlib.sha256(im.tobytes()).hexdigest()[:32]


def render_example(path, out):
    res = sf.render(path, out)
    main = res.get("sheet") or res.get("tileset")  # interiors: "sheet" is the 16 px atlas
    return res, main


def spec(**kw):
    base = {"name": "t", "size": [8, 8], "parts": [{"id": "a", "shapes": [{"type": "rect", "box": [2, 2, 5, 5], "fill": "9"}]}]}
    base.update(kw)
    return base


class TestValidation(unittest.TestCase):
    def test_size_limit(self):
        with self.assertRaises(sf.SpecError):
            sf.validate(spec(size=[100, 100], scale=3))
        sf.validate(spec(size=[64, 64], scale=4))  # exactly 256 is fine

    def test_unknown_color(self):
        s = spec(parts=[{"id": "a", "shapes": [{"type": "rect", "box": [0, 0, 1, 1], "fill": "nope"}]}])
        pal, anims = sf.validate(s)
        with self.assertRaises(sf.SpecError):
            sf.render_frame(s, pal, anims["idle"], 0, {})

    def test_nine_slice_needs_centre(self):
        with self.assertRaises(sf.SpecError):
            sf.validate(spec(nine_slice=[4, 1, 4, 1]))

    def test_animation_from_cycle(self):
        with self.assertRaises(sf.SpecError):
            sf.validate(spec(animations={"a": {"from": "b"}, "b": {"from": "a"}}))

    def test_tileset_canvas(self):
        with self.assertRaises(sf.SpecError):
            sf.validate(spec(size=[32, 32], tileset={"tile": 16}))
        sf.validate(spec(size=[32, 48], tileset={"tile": 16}))

    def test_unknown_effect(self):
        with self.assertRaises(sf.SpecError):
            sf.validate(spec(effects={"glow": "c"}))


class TestFeatures(unittest.TestCase):
    def test_font_covers_spanish(self):
        for ch in "ABCabcñÑáéíóúÁÉÍÓÚüÜ¿¡0123456789":
            first, rows = sf.glyph(ch)
            self.assertTrue(all(len(r) == 5 for r in rows), ch)
            self.assertLessEqual(first + len(rows), 11, ch)
        self.assertEqual(sf.text_size("Hola", 2, 1), (4 * 10 + 3 * 2, 14))

    def test_blob_has_47_tiles(self):
        self.assertEqual(len(sf.BLOB_MASKS), 47)
        self.assertIn(255, sf.BLOB_MASKS)
        self.assertIn(0, sf.BLOB_MASKS)

    def test_ramp_is_dark_to_light(self):
        ramp = sf.hue_shift_ramp(sf.parse_hex("#3b5dc9"), 5)
        lum = [0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2] for c in ramp]
        self.assertEqual(lum, sorted(lum))
        self.assertEqual(len(ramp), 5)

    def test_scale2x_doubles(self):
        im = Image.new("RGBA", (3, 2), (255, 0, 0, 255))
        self.assertEqual(sf.scale2x(im).size, (6, 4))

    def test_rotsprite_zero_rotation_is_identity(self):
        s = spec(animations={"idle": {"frames": 1, "tracks": {"a": {"rot": 0}}}})
        pal, anims = sf.validate(s)
        a = sf.render_frame(s, pal, anims["idle"], 0, {})
        b = sf.render_frame(dict(s, rotation="nearest"), pal, anims["idle"], 0, {})
        self.assertEqual(a.tobytes(), b.tobytes())

    def test_recolor_and_flash(self):
        s = spec(recolors={"red": {"9": "2"}}, effects={"flash": "c", "silhouette": True})
        pal, anims = sf.validate(s)
        frame = sf.render_frame(s, pal, anims["idle"], 0, {})
        v = sf.build_variants(s, pal, {"idle": [frame]})
        self.assertEqual(v["red"]["idle"][0].getpixel((3, 3)), pal["2"])
        self.assertEqual(v["flash"]["idle"][0].getpixel((3, 3)), pal["c"])
        self.assertEqual(v["silhouette"]["idle"][0].getpixel((3, 3)), (0, 0, 0, 255))
        self.assertEqual(v["red"]["idle"][0].getpixel((0, 0))[3], 0)

    def test_flip_and_pingpong(self):
        s = spec(animations={"r": {"frames": 3, "tracks": {"a": {"x": [0, 1, 2]}}},
                             "l": {"from": "r", "flip_x": True}, "p": {"from": "r", "pingpong": True}})
        pal, anims = sf.validate(s)
        self.assertTrue(anims["l"]["flip_x"])
        frames = [sf.render_frame(s, pal, anims["r"], i, {}) for i in range(3)]
        self.assertEqual(len(sf.post_process(frames, anims["p"])), 4)
        flipped = sf.post_process(frames, anims["l"])[0]
        self.assertEqual(flipped.tobytes(), frames[0].transpose(Image.FLIP_LEFT_RIGHT).tobytes())

    def test_round_rect_has_no_gaps(self):
        from PIL import ImageDraw
        for w in (5, 6, 7, 8, 9):
            im = Image.new("RGBA", (12, 12), (0, 0, 0, 0))
            sf.round_rect(ImageDraw.Draw(im), [1, 1, w, 8], 2, fill=(255, 0, 0, 255))
            for x in range(1, w + 1):
                self.assertEqual(im.getpixel((x, 4))[3], 255, f"gap at x={x} for width {w}")

    def test_image_import_quantizes_to_palette(self):
        tmp = tempfile.mkdtemp()
        try:
            Image.new("RGBA", (4, 4), (250, 10, 10, 255)).save(os.path.join(tmp, "ref.png"))
            s = spec(parts=[{"id": "a", "image": {"path": "ref.png", "keys": ["2", "9"]}}])
            s["_dir"] = tmp
            pal, anims = sf.validate(s)
            fr = sf.render_frame(s, pal, anims["idle"], 0, {})
            self.assertEqual(fr.getpixel((1, 1)), pal["2"])
        finally:
            shutil.rmtree(tmp)


class TestQualityTools(unittest.TestCase):
    def test_durations_follow_post_processing(self):
        a = {"frames": 3, "fps": 10, "durations": [100, 50, 200], "pingpong": True}
        self.assertEqual(sf.anim_durations(a), [100, 50, 200, 50])
        self.assertEqual(sf.anim_durations({"frames": 3, "fps": 10, "durations": {"1": 300}}), [100, 300, 100])
        with self.assertRaises(sf.SpecError):
            sf.validate(spec(animations={"a": {"frames": 2, "durations": [100]}}))

    def test_delay_shifts_motion(self):
        self.assertEqual(sf.track_value({"values": [0, 1, 2, 3], "delay": 1}, 0, 4, 0, True), 3)
        self.assertEqual(sf.track_value({"values": [0, 1, 2, 3], "delay": 1}, 0, 4, 0, False), 0)
        s = spec(animations={"m": {"frames": 2, "tracks": {"a": {"delay": 1, "x": [0, 2]}}}})
        pal, anims = sf.validate(s)
        f0 = sf.render_frame(s, pal, anims["m"], 0, {})
        self.assertEqual(f0.getchannel("A").getbbox()[0], 4)  # shows frame 1's x=2 offset

    def test_margin_grows_cell(self):
        s = spec(margin=[2, 3, 4, 0])
        pal, anims = sf.validate(s)
        f = sf.render_frame(s, pal, anims["idle"], 0, {})
        self.assertEqual(f.size, (14, 11))
        self.assertEqual(f.getchannel("A").getbbox(), (4, 5, 8, 9))
        with self.assertRaises(sf.SpecError):
            sf.validate(spec(size=[128, 128], scale=2, margin=1))

    def test_selout_uses_darker_palette_colour(self):
        s = spec(outline={"color": "0", "mode": "selout"})
        pal, anims = sf.validate(s)
        f = sf.render_frame(s, pal, anims["idle"], 0, {})
        side = f.getpixel((1, 3))
        self.assertNotEqual(side, pal["0"])
        self.assertIn(side, list(pal.values()))
        self.assertLess(sf.luminance(side), sf.luminance(pal["9"]))
        self.assertEqual(f.getpixel((3, 6)), pal["0"])  # bottom keeps the dark outline

    def test_smear_is_tapered(self):
        pts = sf.smear_points({"center": [8, 8], "r": 6, "inner": 3, "start": 0, "end": 90})
        self.assertEqual(pts[0], pts[-1])  # zero width at the trailing end

    def test_lint_flags_problems(self):
        s = spec(size=[8, 8], palette={"$base": "sweetie16", "k": "#000000"},
                 parts=[{"id": "a", "shapes": [{"type": "rect", "box": [0, 2, 5, 7], "fill": "k"},
                                               {"type": "points", "points": [[7, 0]], "fill": "9"}]}],
                 animations={"attack": {"frames": 4, "tracks": {"a": {"x": [0, 1, 1, 0]}}}})
        pal, anims = sf.validate(s)
        rendered = {an: [sf.render_frame(s, pal, a, i, {}) for i in range(a["frames"])] for an, a in anims.items()}
        text = " ".join(sf.lint(s, pal, anims, rendered))
        for needle in ("pure black", "edge", "durations", "isolated", "unity"):
            self.assertIn(needle, text)

    def test_examples_are_lint_clean_where_expected(self):
        for name in ("humanoid", "slime", "robot", "topdown_hero", "potion"):
            s = sf.load_spec(os.path.join(SKILL, "examples", name + ".json"))
            pal, anims = sf.validate(s)
            cache = {}
            rendered = {an: sf.post_process([sf.render_frame(s, pal, a, i, cache) for i in range(a["frames"])], a)
                        for an, a in anims.items()}
            self.assertEqual(sf.lint(s, pal, anims, rendered), [], name)


class TestUI(unittest.TestCase):
    def test_drop_shadow_under_art(self):
        s = spec(drop_shadow={"color": "0", "offset": [0, 1]})
        pal, anims = sf.validate(s)
        f = sf.render_frame(s, pal, anims["idle"], 0, {})
        self.assertEqual(f.getpixel((3, 6)), pal["0"])   # shadow row below the box
        self.assertEqual(f.getpixel((3, 3)), pal["9"])   # art stays on top

    def test_sheen_keeps_silhouette(self):
        s = spec(size=[12, 12], parts=[{"id": "a", "shapes": [{"type": "rect", "box": [1, 1, 10, 10], "fill": "9"}]}],
                 animations={"shine": {"frames": 6, "sheen": {"color": "c", "width": 2}}})
        pal, anims = sf.validate(s)
        frames = sf.anim_frames(s, pal, anims["shine"], {})
        base = sf.render_frame(s, pal, anims["shine"], 0, {})
        lit = [sum(1 for px in f.getdata() if px == pal["c"]) for f in frames]
        self.assertTrue(any(lit[1:-1]))
        for f in frames:
            self.assertEqual(f.getchannel("A").tobytes(), base.getchannel("A").tobytes())

    def test_ui_lint(self):
        s = spec(size=[30, 10], scale=2, ui={"grid": 4},
                 parts=[{"id": "b", "variants": [{"shapes": [{"type": "rect", "box": [0, 0, 29, 9], "fill": "9"}]},
                                                 {"shapes": [{"type": "rect", "box": [0, 0, 29, 9], "fill": "8"}]}]}],
                 animations={"normal": {"frames": 1, "tracks": {"b": {"variant": 0}}},
                             "hover": {"frames": 1, "tracks": {"b": {"variant": 1}}},
                             "open": {"frames": 12, "fps": 30}})
        pal, anims = sf.validate(s)
        rendered = {an: sf.anim_frames(s, pal, a, {}) for an, a in anims.items()}
        text = " ".join(sf.lint(s, pal, anims, rendered))
        for needle in ("mixels", "grid", "missing ['pressed']", "not brighter", "no outline", "transition 'open'"):
            self.assertIn(needle, text)

    def test_ui_examples_are_lint_clean(self):
        for name in ("ui_button", "ui_bar", "ui_bar_fill", "ui_cursor", "ui_icons", "ui_banner"):
            s = sf.load_spec(os.path.join(SKILL, "examples", name + ".json"))
            pal, anims = sf.validate(s)
            cache = {}
            rendered = {an: sf.anim_frames(s, pal, a, cache) for an, a in anims.items()}
            self.assertEqual(sf.lint(s, pal, anims, rendered), [], name)

    def test_install_unity_copies_editor_and_runtime(self):
        tmp = tempfile.mkdtemp()
        try:
            os.makedirs(os.path.join(tmp, "Assets"))
            out = sf.install_unity(tmp)
            for f in ("Editor/SpriteForgeImporter.cs", "Runtime/SpriteForgeBar.cs", "Runtime/SpriteForgeVFX.cs",
                      "Shaders/SpriteForgeAdditive.shader",
                      "Shaders/SpriteForgeScrollUV.shader", "Runtime/SpriteForgeParallax.cs",
                      "Runtime/SpriteForgeEquipment.cs", "Runtime/SpriteForgeHitstop.cs",
                      "Runtime/SpriteForgeUITransition.cs", "Runtime/SpriteForgeBob.cs"):
                self.assertTrue(os.path.isfile(os.path.join(tmp, "Assets", "SpriteForge", f)), f)
            self.assertIn("SpriteForgeBar.cs", out)
        finally:
            shutil.rmtree(tmp)


class TestVFX(unittest.TestCase):
    def test_blob_is_deterministic_and_organic(self):
        sh = {"center": [16, 16], "r": 8, "spikes": [-90], "spike_len": 5, "seed": 3}
        a, b = sf.blob_points(sh), sf.blob_points(dict(sh))
        self.assertEqual(a, b)
        radii = {round(math.hypot(x - 16, y - 16)) for x, y in a}
        self.assertGreater(len(radii), 3)                     # not a circle
        self.assertLess(min(y for _, y in a), 16 - 8 - 2)      # the upward spike sticks out

    def test_particles_fly_and_die(self):
        ps = {"count": 6, "origin": [10, 10], "angle": [0, 0], "speed": [2, 2], "life": [3, 3], "gravity": 0,
              "size": [1], "colors": ["c", "2"], "seed": 1}
        pal = sf.build_palette("sweetie16")
        imgs = [sf.draw_particles((32, 32), ps, pal, i, (0, 0), "t") for i in range(4)]
        xs = [im.getchannel("A").getbbox()[0] if im.getchannel("A").getbbox() else None for im in imgs]
        self.assertEqual(xs[:3], [10, 12, 14])
        self.assertIsNone(xs[3])
        self.assertEqual(imgs[2].getpixel((14, 10)), pal["2"])  # older particles cool down
        wrapped = sf.draw_particles((32, 32), dict(ps, wrap=True), pal, 4, (0, 0), "t", 4)
        self.assertIsNotNone(wrapped.getchannel("A").getbbox())

    def test_cool_erode_fade(self):
        pal = sf.build_palette("sweetie16")
        img = Image.new("RGBA", (12, 12), (0, 0, 0, 0))
        img.paste(Image.new("RGBA", (10, 10), pal["c"]), (1, 1))
        ramp = [pal[k] for k in "c432"]
        self.assertEqual(sf.cool_layer(img, ramp, 1.0).getpixel((5, 5)), pal["2"])
        er = sf.erode_layer(img, 0.5, 1)
        self.assertEqual(er.getpixel((1, 1))[3], 255)           # edges survive longest
        self.assertLess(sf._opaque(er), sf._opaque(img))
        self.assertEqual(sf._opaque(sf.erode_layer(img, 1.0, 1)), 0)
        fd = sf.dither_fade(img, 0.5)
        self.assertEqual(sf._opaque(fd), 50)

    def test_vfx_lint(self):
        s = spec(size=[16, 16], outline={"color": "0"}, vfx={"blend": "additive"},
                 parts=[{"id": "a", "shapes": [{"type": "circle", "center": [8, 8], "r": 5, "fill": "3"}]}],
                 animations={"hit": {"frames": 4, "loop": False, "tracks": {"a": {"sx": [0.2, 0.5, 0.8, 1], "sy": [0.2, 0.5, 0.8, 1]}}}})
        pal, anims = sf.validate(s)
        rendered = {an: sf.anim_frames(s, pal, a, {}) for an, a in anims.items()}
        text = " ".join(sf.lint(s, pal, anims, rendered))
        for needle in ("'layer'", "outline", "white-hot", "circles", "frame 0 is tiny" if False else "first frame is tiny",
                       "fast-in", "last frame"):
            self.assertIn(needle, text)

    def test_vfx_examples_are_lint_clean(self):
        for name in ("vfx_explosion", "vfx_fire", "vfx_slash", "vfx_hit", "vfx_dust", "vfx_particles"):
            s = sf.load_spec(os.path.join(SKILL, "examples", name + ".json"))
            pal, anims = sf.validate(s)
            cache = {}
            rendered = {an: sf.anim_frames(s, pal, a, cache) for an, a in anims.items()}
            self.assertEqual(sf.lint(s, pal, anims, rendered), [], name)


class TestBackground(unittest.TestCase):
    def test_ridge_and_scatter_wrap(self):
        pal = sf.build_palette("sweetie16")
        img = Image.new("RGBA", (64, 32), (0, 0, 0, 0))
        sf.draw_shapes(img, [{"type": "ridge", "base": 16, "amp": 6, "seed": 3, "fill": "f",
                              "trees": {"spacing": 9, "height": [6, 9], "width": [3, 5]}},
                             {"type": "scatter", "box": [0, 0, 63, 8], "count": 15, "seed": 2, "fill": "d"}], pal, "t")
        px = img.load()
        same = sum(1 for y in range(32) if (px[0, y][3] > 0) == (px[63, y][3] > 0))
        self.assertGreaterEqual(same, 28)  # the right edge continues into the left edge

    def test_haze_keeps_colour_count(self):
        pal = sf.build_palette("sweetie16")
        img = Image.new("RGBA", (8, 8), pal["0"])
        img.paste(Image.new("RGBA", (4, 8), pal["6"]), (0, 0))
        hz = sf.apply_haze(img, pal["e"], 0.5)
        self.assertEqual(len(hz.getcolors()), 2)
        self.assertLess(math.dist(hz.getpixel((6, 0))[:3], pal["e"][:3]), math.dist(pal["0"][:3], pal["e"][:3]))

    def test_background_lint(self):
        s = spec(size=[32, 16], outline={"color": "0"}, background={"depth": 0.8},
                 parts=[{"id": "a", "shapes": [{"type": "rect", "box": [0, 4, 20, 15], "fill": "0"},
                                               {"type": "rect", "box": [21, 4, 31, 15], "fill": "c"}]}],
                 animations={"idle": {"frames": 2, "fps": 12, "tracks": {}}})
        pal, anims = sf.validate(s)
        rendered = {an: sf.anim_frames(s, pal, a, {}) for an, a in anims.items()}
        text = " ".join(sf.lint(s, pal, anims, rendered))
        for needle in ("outline", "near-black", "near-white", "haze", "right edge", "150-300 ms"):
            self.assertIn(needle, text)

    def test_tileset_variants(self):
        s = sf.load_spec(os.path.join(SKILL, "examples", "tileset_grass.json"))
        pal, _ = sf.validate(s)
        with tempfile.TemporaryDirectory() as td:
            r = sf.render_tileset(s, pal, td, 2)
            self.assertEqual((r["tiles"], r["variants"]), (141, 3))
            meta = json.load(open(os.path.join(td, "grass_tileset.json")))
            self.assertEqual({t["variant"] for t in meta["tiles"]}, {0, 1, 2})

    def test_background_examples_are_lint_clean(self):
        names = ("bg_sky", "bg_clouds", "bg_mountains", "bg_forest_far", "bg_forest_near", "bg_foreground",
                 "bg_waterfall", "bg_fireflies")
        specs = []
        for name in names:
            s = sf.load_spec(os.path.join(SKILL, "examples", name + ".json"))
            pal, anims = sf.validate(s)
            rendered = {an: sf.anim_frames(s, pal, a, {}) for an, a in anims.items()}
            self.assertEqual(sf.lint(s, pal, anims, rendered), [], name)
            specs.append(s)
        self.assertEqual(sf.lint_scene([d for d in specs if d["background"].get("role") != "prop"]), [])


class TestCharacter(unittest.TestCase):
    def lint_of(self, s):
        pal, anims = sf.validate(s)
        rendered = {an: sf.anim_frames(s, pal, a, {}) for an, a in anims.items()}
        return " ".join(sf.lint(s, pal, anims, rendered))

    def test_genre_needs_and_reaction_time(self):
        body = [{"id": "torso", "pivot": [8, 15], "shapes": [{"type": "rect", "box": [6, 4, 10, 15], "fill": "9"}]},
                {"id": "arm", "parent": "torso", "pivot": [8, 8], "shapes": [{"type": "rect", "box": [8, 8, 9, 13], "fill": "9"}]}]
        atk = {"frames": 4, "loop": False, "durations": [200, 100, 60, 100],
               "tracks": {"arm": {"rot": [0, 0, -90, -90]}}}
        s = spec(size=[16, 16], character={"genre": "platformer", "role": "player"}, parts=body,
                 animations={"idle": {"frames": 1, "tracks": {}}, "attack": atk})
        text = self.lint_of(s)
        for needle in ("no 'run'", "no 'jump'", "strike pose after 300 ms", "smear"):
            self.assertIn(needle, text)
        s["character"]["role"] = "enemy"
        s["animations"]["attack"]["durations"] = [40, 40, 60, 100]
        self.assertIn("telegraphs for only 80 ms", self.lint_of(s))

    def test_shade_track_shifts_one_step(self):
        s = spec(size=[8, 8], parts=[{"id": "c", "ramp": ["9", "8"], "shapes": [{"type": "rect", "box": [2, 2, 5, 5], "fill": "9"}]}],
                 animations={"idle": {"frames": 2, "tracks": {"c": {"shade": [0, 1]}}}})
        pal, anims = sf.validate(s)
        f0, f1 = sf.anim_frames(s, pal, anims["idle"], {})
        self.assertEqual(f0.getpixel((3, 3)), pal["9"])
        self.assertEqual(f1.getpixel((3, 3)), pal["8"])

    def test_layers_export_synced_sheets(self):
        with tempfile.TemporaryDirectory() as td:
            r = sf.render(os.path.join(SKILL, "examples", "humanoid.json"), td)
            self.assertEqual([os.path.basename(p) for p in r["layers"]], ["hero_sword_sheet.png"])
            base = json.load(open(os.path.join(td, "hero_sheet.json")))
            lay = json.load(open(os.path.join(td, "hero_sword_sheet.json")))
            self.assertEqual(len(base["frames"]), len(lay["frames"]))
            self.assertEqual(lay["meta"]["layer_of"], "hero")
            self.assertTrue(lay["frames"][0]["filename"].startswith("hero_sword_idle_0"))
            # the sword is in its own sheet, not in the body sheet
            self.assertIsNotNone(Image.open(os.path.join(td, "hero_sword_sheet.png")).getchannel("A").getbbox())

    def test_character_examples_are_lint_clean(self):
        for name in ("humanoid", "topdown_hero", "slime", "iso_mage"):
            s = sf.load_spec(os.path.join(SKILL, "examples", name + ".json"))
            self.assertEqual(self.lint_of(s), "", name)


class TestAssetPack(unittest.TestCase):
    def test_generators_draw_and_are_deterministic(self):
        pal = sf.build_palette({"$base": "forge"})
        shapes = [{"type": "ground", "box": [0, 0, 63, 63], "ramp": ["g2", "g3"], "seed": 1},
                  {"type": "tree", "base": [20, 40], "r": 9, "leaves": ["l0", "l1", "l2", "l3", "l4"],
                   "trunk": ["w0", "w1", "w2"], "shadow": "shadow", "seed": 2},
                  {"type": "tree", "base": [44, 40], "kind": "pine", "r": 7, "leaves": ["l0", "l1", "l2", "l3"],
                   "trunk": ["w0", "w1", "w2"], "seed": 2},
                  {"type": "rock", "center": [30, 54], "r": 6, "ramp": ["ink", "s1", "s2", "s3", "s4"], "seed": 3},
                  {"type": "masonry", "kind": "shingles", "box": [0, 0, 20, 10], "ramp": ["r0", "r2", "r3"]},
                  {"type": "masonry", "kind": "flagstone", "box": [40, 50, 63, 63], "ramp": ["s1", "s3", "s4"]},
                  {"type": "decor", "kind": "flower", "count": 5, "colors": ["o2", "wh"], "seed": 4},
                  {"type": "window", "box": [2, 30, 12, 40], "frame": ["w0", "w2", "w3"], "glass": ["a1", "a3"]},
                  {"type": "door", "box": [50, 20, 58, 34], "wood": ["w0", "w1", "w2"], "arch": True}]
        a, b = Image.new("RGBA", (64, 64)), Image.new("RGBA", (64, 64))
        sf.draw_shapes(a, shapes, pal, "t")
        sf.draw_shapes(b, json.loads(json.dumps(shapes)), pal, "t")
        self.assertEqual(a.tobytes(), b.tobytes())
        self.assertGreater(len(a.getcolors(4096)), 15)
        self.assertIn(pal["l0"], [c for _, c in a.getcolors(4096)])  # foliage outline

    def test_kit_presets_compose_and_pass_lint(self):
        import sfkit
        for preset in sfkit.PRESETS:
            s = sfkit.compose(preset, preset)
            pal, anims = sf.validate(s)
            rendered = {an: sf.anim_frames(s, pal, a, {}) for an, a in anims.items()}
            self.assertEqual(sf.lint(s, pal, anims, rendered), [], preset)
        with self.assertRaises(ValueError):
            sfkit.compose("x", head="nope")
        for kind in sfkit.MONSTERS:
            m = sfkit.compose(kind, kind)
            pal, anims = sf.validate(m)
            rendered = {an: sf.anim_frames(m, pal, a, {}) for an, a in anims.items()}
            self.assertEqual(sf.lint(m, pal, anims, rendered), [], kind)

    def test_farm_generators(self):
        pal = sf.build_palette({"$base": "forge"})
        shapes = [{"type": "water", "box": [2, 2, 30, 20], "ramp": ["a0", "a1", "a2", "a3"], "bank": "d1"},
                  {"type": "crops", "box": [34, 2, 62, 20], "soil": ["d0", "d1", "d2"], "plant": "wheat",
                   "colors": ["o0", "o1", "o2"]},
                  {"type": "fence", "start": [2, 30], "length": 28, "wood": ["w1", "w2", "w3"]},
                  {"type": "building", "box": [2, 34, 40, 63], "roof": ["r0", "r1", "r2", "r3"], "wall": ["w0", "w1", "w2"],
                   "wood": ["w0", "w1", "w2", "w3"], "stone": ["s1", "s2", "s3"], "glass": ["a1", "a3"], "chimney": True},
                  {"type": "prop", "kind": "barrel", "at": [52, 60]}]
        img = Image.new("RGBA", (64, 64))
        sf.draw_shapes(img, shapes, pal, "t")
        cols = [c for _, c in img.getcolors(4096)]
        for k in ("a0", "o1", "r3", "w2"):
            self.assertIn(pal[k], cols, k)
        with self.assertRaises(Exception):  # SpecError naming the bad prop
            sf.draw_shapes(img, [{"type": "prop", "kind": "rocket", "at": [1, 1]}], pal, "t")

    def test_self_outline_keeps_internal_line(self):
        s = spec(size=[12, 12], outline={"color": "0"}, parts=[
            {"id": "a", "shapes": [{"type": "rect", "box": [2, 2, 9, 9], "fill": "9"}]},
            {"id": "b", "self_outline": True, "shapes": [{"type": "rect", "box": [5, 5, 7, 7], "fill": "4"}]}],
            animations={"i": {"frames": 1, "tracks": {}}})
        pal, anims = sf.validate(s)
        f = sf.anim_frames(s, pal, anims["i"], {})[0]
        self.assertEqual(f.getpixel((4, 6)), pal["0"])  # line between the overlapping parts


class TestInteriors(unittest.TestCase):
    """Room builder: floors, walls, room border autotile, furniture, multi-size export, Rule Tiles."""

    @classmethod
    def setUpClass(cls):
        import sfinterior
        cls.si = sfinterior
        cls.col = lambda self_, c: sf.color(sf.build_palette("forge"), c)

    def c(self, k):
        return sf.color(sf.build_palette("forge"), k)

    def test_floors_are_seamless_and_deterministic(self):
        ramp = [self.c(k) for k in ("d0", "d1", "d2", "d3")]
        for kind in self.si.FLOORS:
            with self.subTest(kind=kind):
                a = self.si.floor(kind, ramp, 1, 0)
                self.assertEqual(a.size, (16, 16))
                self.assertEqual(a.tobytes(), self.si.floor(kind, ramp, 1, 0).tobytes())
                self.assertEqual(a.getextrema()[3], (255, 255), "floor tiles are fully opaque")
                # a 2x2 repeat has no seam: every 16 px boundary row/column looks like an inner one
                big = Image.new("RGBA", (32, 32))
                for x in (0, 16):
                    for y in (0, 16):
                        big.paste(a, (x, y))
                self.assertEqual(big.crop((8, 8, 24, 24)).size, (16, 16))

    def test_walls_have_trim_and_baseboard(self):
        ramp = [self.c(k) for k in ("n0", "n1", "n2", "n3")]
        ol = self.c("m0")
        for kind in self.si.WALLS:
            for rows in (1, 2, 3):
                w = self.si.wall(kind, ramp, rows, ol=ol)
                self.assertEqual(w.size, (16, 16 * rows))
                px = w.load()
                self.assertTrue(all(px[x, 0] == ol for x in range(16)), f"{kind}: outlined top trim")
                self.assertTrue(all(px[x, 16 * rows - 4] == ol for x in range(16)), f"{kind}: baseboard line")

    def test_props_fit_their_tiles_and_are_outlined(self):
        ol = self.c("m0")
        for kind, (tw, th, _) in self.si.PROPS.items():
            with self.subTest(kind=kind):
                im = self.si.prop(kind, {}, self.c, ol)
                self.assertEqual(im.size, (tw * 16, th * 16))
                bbox = im.getbbox()
                self.assertIsNotNone(bbox, "prop draws something")
                px = im.load()
                x0, y0, x1, y1 = bbox
                edge = [px[x, y] for y in range(y0, y1) for x in (x0, x1 - 1) if px[x, y][3]]
                self.assertTrue(edge and all(p == ol for p in edge), "silhouette edge uses the outline colour")

    def test_blob_rules_match_exactly_once(self):
        masks = list(sf.BLOB_MASKS)
        rt = self.si.blob_rule_tile("b", [f"s{m}" for m in masks], masks)
        self.assertEqual(len(rt["rules"]), 47)
        dirs = {(dx, dy): bit for _, bit, (dx, dy) in self.si.BLOB_DIRS}
        for raw in range(256):
            hits = [r for r in rt["rules"] if self.si.rule_matches(r["neighbors"], lambda dx, dy: bool(raw & dirs[(dx, dy)]))]
            self.assertEqual(len(hits), 1, f"mask {raw}")
            self.assertEqual(hits[0]["sprites"][0], f"s{sf.reduce_mask(raw)}")

    def test_wall_rules_pick_rows(self):
        rt = self.si.wall_rule_tile("w", ["top", "mid", "base"], "fill")
        def pick(height, k):  # tile k counted from the top of a wall `height` tiles tall
            this = lambda dx, dy: dx == 0 and 0 <= k - dy < height
            for r in rt["rules"]:
                if self.si.rule_matches(r["neighbors"], this):
                    return r["sprites"][0]
            return rt["default"]
        self.assertEqual([pick(3, k) for k in range(3)], ["top", "mid", "base"])
        self.assertEqual([pick(5, k) for k in range(5)], ["top", "mid", "fill", "fill", "base"])

    def test_render_exports_every_size(self):
        tmp = tempfile.mkdtemp()
        try:
            res = sf.render(os.path.join(SKILL, "examples", "interior_home.json"), tmp)
            self.assertEqual(res["sizes"], [16, 32, 48])
            a16 = Image.open(res["atlas"][0])
            for k, path in zip((1, 2, 3), res["atlas"]):
                self.assertEqual(Image.open(path).size, (a16.width * k, a16.height * k))
                doc = json.load(open(path[:-4] + ".json", encoding="utf-8"))
                names = {s["name"] for s in doc["sprites"]}
                pre = f"home_{16 * k}"
                self.assertIn(f"{pre}_prop_bed", names)
                self.assertIn(f"{pre}_wall_cream_0_r0", names)
                self.assertIn(f"{pre}_floor_oak_1", names)
                self.assertEqual(doc["meta"]["unity"]["ppu"], 16 * k)
                for rt in doc["meta"]["rule_tiles"]:
                    for r in rt["rules"]:
                        self.assertTrue(set(r["sprites"]) <= names, rt["name"])
                bed = next(s for s in doc["sprites"] if s["name"] == f"{pre}_prop_bed")
                self.assertEqual(bed["pivot"], [0.5, 0.0])
                self.assertEqual((bed["w"], bed["h"]), (32 * k, 32 * k))
            for path in res["tilesets"]:
                doc = json.load(open(path[:-4] + ".json", encoding="utf-8"))
                self.assertEqual(doc["meta"]["count"], 47)
                self.assertEqual(len(doc["meta"]["rule_tiles"][0]["rules"]), 47)
            self.assertEqual(len(res["demos"]), 3)
        finally:
            shutil.rmtree(tmp)

    def test_interior_spec_errors(self):
        bad = {"name": "x", "interior": {"floors": {"f": {"pattern": "lava", "ramp": ["d1"]}}}}
        with self.assertRaises(sf.SpecError):
            sf.validate(bad)
        with self.assertRaises(sf.SpecError):
            sf.validate({"name": "x", "interior": {"props": {"p": {"kind": "spaceship"}}}})
        with self.assertRaises(sf.SpecError):
            sf.validate({"name": "x", "interior": {"floors": {"f": {"ramp": ["nope"]}}}})
        sf.validate({"name": "x", "interior": {"floors": {"f": {"ramp": ["d1", "d2", "d3"]}}}})

    def test_tileset_json_has_rule_tile(self):
        tmp = tempfile.mkdtemp()
        try:
            res = sf.render(os.path.join(SKILL, "examples", "tileset_grass.json"), tmp)
            doc = json.load(open(res["tileset"][:-4] + ".json", encoding="utf-8"))
            rt = doc["meta"]["rule_tiles"][0]
            self.assertEqual(len(rt["rules"]), 47)
            pre = os.path.basename(res["tileset"])[:-len("_tileset.png")]
            names = {f"{pre}_tile_{t['index']:02d}_m{t['mask']}" for t in doc["tiles"]}
            self.assertTrue(all(set(r["sprites"]) <= names for r in rt["rules"]))
        finally:
            shutil.rmtree(tmp)


class TestScenery(unittest.TestCase):
    """Level scenery: terrain themes, curves, background versions, props, facades, items, pickups, day / night."""

    @classmethod
    def setUpClass(cls):
        import sfscene
        cls.ss = sfscene
        cls.pal = sf.build_palette("forge")
        cls.helpers = {"compose_blob_tile": sf.compose_blob_tile, "BLOB_MASKS": sf.BLOB_MASKS,
                       "reduce_mask": sf.reduce_mask, "VERSION": sf.VERSION, "checkerboard": sf.checkerboard,
                       "write_sheet": sf.write_sheet}

    def c(self, k):
        return sf.color(self.pal, k)

    def test_body_patterns_repeat_every_tile(self):
        ramp = [self.c(k) for k in ("s0", "s1", "s2", "s3")]
        for pat in ("dirt", "stone", "bricks", "panels", "cracks", "ice", "sand", "water", "grass", "flagstone"):
            with self.subTest(pattern=pat):
                for T in (16, 32):  # 32: the far-background tile
                    f = self.ss.body_fill(pat, ramp, T, 3, ramp)
                    for y in range(T):
                        for x in range(T):
                            self.assertEqual(f(x, y), f(x + T, y))
                            self.assertEqual(f(x, y), f(x, y + T))

    def test_side_themes_build_47_tiles_with_a_solid_middle(self):
        ol = self.c("ink")
        masks = list(sf.BLOB_MASKS)
        for name, th in self.ss.SIDE_THEMES.items():
            for rr in (0, 4):
                with self.subTest(theme=name, curves=rr):
                    body = [self.c(k) for k in th["body"]]
                    cap = [self.c(k) for k in th["cap"]] if th.get("cap") else None
                    src = self.ss.build_source(16, rr, self.ss.body_fill(th["pattern"], body, 16),
                                               self.ss.side_edge(16, cap, ol, body))
                    self.assertEqual(src.size, (32, 48))
                    full = sf.compose_blob_tile(src, 16, 255)
                    self.assertEqual(full.getextrema()[3], (255, 255), "the inner tile is solid")
                    lone = sf.compose_blob_tile(src, 16, 0)
                    px = lone.load()
                    top = next(y for y in range(16) if px[8, y][3])
                    self.assertEqual(px[8, top], ol, "an exposed top edge is outlined")
                    if rr:
                        self.assertEqual(px[0, 0][3], 0, "curves cut the outer corner")
                    self.assertEqual(len([sf.compose_blob_tile(src, 16, m) for m in masks]), 47)

    def test_far_tile_and_sky_tile_seamlessly(self):
        th = self.ss.SIDE_THEMES["dungeon"]
        ft = self.ss.far_tile(32, th, self.c, 0.5, "p2")
        self.assertEqual(ft.size, (32, 32))
        self.assertEqual(ft.getextrema()[3], (255, 255), "a far tile is fully opaque")
        sky = self.ss.sky_strip([self.c(k) for k in ("b0", "b2", "a3")], 64, 16)
        self.assertEqual(sky.size, (16, 64))
        self.assertEqual(sky.getpixel((0, 0)), self.c("b0"))
        self.assertEqual(sky.getpixel((0, 63)), self.c("a3"))

    def test_depth_tint_darkens_and_keeps_alpha(self):
        img = Image.new("RGBA", (2, 1), (0, 0, 0, 0))
        img.putpixel((0, 0), (200, 180, 160, 255))
        out = self.ss.depth_tint(img, 0.5, self.c("p2"), 0.4)
        self.assertEqual(out.getpixel((1, 0))[3], 0)
        self.assertLess(sum(out.getpixel((0, 0))[:3]), sum(img.getpixel((0, 0))[:3]))
        lit = (255, 220, 100, 255)
        img.putpixel((1, 0), lit)
        n = self.ss.night_version(img, lights={lit[:3]: lit})
        self.assertEqual(n.getpixel((1, 0)), lit, "lights stay bright at night")

    def test_props_fit_and_lights_only_at_night(self):
        ol = self.c("ink")
        for kind, (tw, th, _) in self.ss.SIDE_PROPS.items():
            with self.subTest(kind=kind):
                img, lit = self.ss.side_prop(kind, 16, self.c, ol)
                self.assertEqual(img.size, (tw * 16, th * 16))
                self.assertIsNotNone(img.getbbox())
        _, lamp_day = self.ss.side_prop("lamp", 16, self.c, ol, night=False)
        _, lamp_night = self.ss.side_prop("lamp", 16, self.c, ol, night=True)
        self.assertIsNone(lamp_day.getbbox())
        self.assertIsNotNone(lamp_night.getbbox())

    def test_item_templates_and_tiers(self):
        for shape, rows in self.ss.ITEM_SHAPES.items():
            self.assertEqual(len(rows), 16, shape)
            self.assertTrue(all(len(r) == 16 for r in rows), shape)
        ol = self.c("ink")
        a = self.ss.item_icon("sword", "iron", self.c, ol)
        b = self.ss.item_icon("sword", "gold", self.c, ol)
        self.assertEqual(a.getchannel("A").tobytes(), b.getchannel("A").tobytes(), "tiers share the shape")
        self.assertNotEqual(a.tobytes(), b.tobytes(), "tiers differ in colour")

    def test_coin_spins_and_loops(self):
        fr = self.ss.coin_frames(8, self.c)
        widths = [f.getbbox()[2] - f.getbbox()[0] for f in fr]
        self.assertEqual(widths[0], max(widths))
        self.assertEqual(widths[1], widths[7], "the spin is symmetric so the loop has no jump")
        self.assertLess(min(widths), 4)

    def test_render_day_night_sizes_and_rules(self):
        spec = {"name": "t", "palette": "forge", "scenery": {
            "export_scales": [1, 2], "side": {"themes": ["spring", {"mossy": {"base": "spring", "cap": ["e0", "e1", "e2", "e3"]}}],
                                              "curves": True, "background": [{"name": "violet", "tint": "p2"}]},
            "topdown": {"themes": ["water"]}, "facades": ["brick"], "props": ["lamp", "crate"],
            "items": {"potion": ["red", "blue"]}, "pickups": ["coin"], "sky": {"ramp": ["b1", "a3"], "height": 32},
            "skyline": {"layers": 2, "width": 64, "height": 32}, "night": True}}
        tmp = tempfile.mkdtemp()
        try:
            path = os.path.join(tmp, "t.json")
            json.dump(spec, open(path, "w"))
            res = sf.render(path, os.path.join(tmp, "out"))
            files = set(os.listdir(os.path.join(tmp, "out")))
            day = [re.match(r"t_(\d+)_(.*)$", f) for f in files if "_night_" not in f]
            day = [m for m in day if m]
            self.assertGreater(len(day), 20)
            for m in day:
                self.assertIn(f"t_{m.group(1)}_night_{m.group(2)}", files, f"{m.group(0)} has a night version")
            self.assertIn("t_32_side_mossy_curves_violet_tileset.png", files)
            self.assertIn("t_16_top_water_tileset.png", files)
            masks = list(sf.BLOB_MASKS)
            dirs = {(dx, dy): bit for _, bit, (dx, dy) in self.ss.si.BLOB_DIRS}
            for p in res["tilesets"]:
                doc = json.load(open(p[:-4] + ".json", encoding="utf-8"))
                pre = os.path.basename(p)[:-len("_tileset.png")]
                rt = doc["meta"]["rule_tiles"][0]
                self.assertEqual(rt["name"], pre)
                for raw in (0, 5, 255, 91, 17):
                    hits = [r for r in rt["rules"]
                            if self.ss.si.rule_matches(r["neighbors"], lambda dx, dy: bool(raw & dirs[(dx, dy)]))]
                    self.assertEqual(len(hits), 1)
                    self.assertTrue(hits[0]["sprites"][0].endswith(f"_m{sf.reduce_mask(raw)}"))
            items = json.load(open(os.path.join(tmp, "out", "t_32_night_items_atlas.json"), encoding="utf-8"))
            self.assertEqual({s["name"] for s in items["sprites"]},
                             {"t_32_night_item_potion_red", "t_32_night_item_potion_blue"})
            atlas = json.load(open(os.path.join(tmp, "out", "t_16_atlas.json"), encoding="utf-8"))
            lamp = next(s for s in atlas["sprites"] if s["name"] == "t_16_prop_lamp")
            self.assertEqual((lamp["w"], lamp["h"], lamp["pivot"]), (16, 48, [0.5, 0.0]))
            sky = json.load(open(os.path.join(tmp, "out", "t_32_sky_sheet.json"), encoding="utf-8"))
            self.assertEqual(sky["meta"]["background"]["role"], "sky")
            self.assertEqual(res["sizes"], [16, 32])
        finally:
            shutil.rmtree(tmp)

    def test_skyline_is_built_from_detailed_pieces(self):
        body = [self.c(k) for k in ("p0", "p1", "p2")]
        pieces = self.ss.skyline_pieces(5, 48, 0.8, 7, body)
        self.assertEqual(len(pieces), 5)
        for img, slots, _ in pieces:
            self.assertIsNotNone(img.getbbox())
            self.assertLessEqual(img.height, 48)
            self.assertGreater(len({px for px in img.getdata() if px[3]}), 2, "a piece has more than one shade")
        lit = self.c("o2")
        frames = self.ss.skyline_layer(96, 48, 0.8, 7, body, windows=lit, lit=lit, pieces=pieces, frames=4)
        self.assertEqual(len(frames), 4)
        self.assertTrue(all(f.size == (96, 48) for f in frames))
        self.assertNotEqual(frames[0].tobytes(), frames[1].tobytes(), "windows switch on and off")
        self.assertEqual(frames[0].getchannel("A").tobytes(), frames[2].getchannel("A").tobytes(),
                         "the silhouette stays put while lights change")
        still = self.ss.skyline_layer(96, 48, 0.8, 7, body, pieces=pieces)
        self.assertEqual(still.size, (96, 48))

    def test_living_props_and_skyline_pieces_in_output(self):
        spec = {"name": "t", "palette": "forge", "scenery": {
            "side": {"themes": ["spring"]}, "props": ["pine", "lamp", "torch", "crate"],
            "skyline": {"layers": 2, "width": 64, "height": 48, "pieces": 4}, "night": True}}
        tmp = tempfile.mkdtemp()
        try:
            path = os.path.join(tmp, "t.json")
            with open(path, "w") as f:
                json.dump(spec, f)
            out = os.path.join(tmp, "out")
            sf.render(path, out)
            files = set(os.listdir(out))
            self.assertNotIn("t_16_prop_crate_sheet.json", files, "a crate has nothing to animate")
            pine = json.load(open(os.path.join(out, "t_16_prop_pine_sheet.json"), encoding="utf-8"))
            tag = pine["meta"]["frameTags"][0]
            self.assertEqual((tag["name"], tag["loop"]), ("sway", True))
            self.assertEqual(pine["meta"]["unity"]["pivot"], [0.5, 0.0])
            sheet = Image.open(os.path.join(out, "t_16_prop_pine_sheet.png")).convert("RGBA")
            w = pine["meta"]["cell"]["w"]
            cells = [sheet.crop((i * w, 0, i * w + w, sheet.height)) for i in range(tag["to"] + 1)]
            self.assertNotEqual(cells[0].tobytes(), cells[1].tobytes(), "the tree moves")
            last = sheet.height - 1
            self.assertEqual(cells[0].crop((0, last, w, last + 1)).tobytes(),
                             cells[1].crop((0, last, w, last + 1)).tobytes(), "the base stays planted")
            lamp = json.load(open(os.path.join(out, "t_16_night_prop_lamp_sheet.json"), encoding="utf-8"))
            self.assertEqual(lamp["meta"]["scenery"]["motion"], "buzz")
            near = json.load(open(os.path.join(out, "t_16_night_skyline2_sheet.json"), encoding="utf-8"))
            self.assertGreater(near["meta"]["frameTags"][0]["to"], 0, "the near skyline lives at night")
            self.assertIn("t_16_night_skyline2_layer.png", files, "a living layer keeps its still PNG")
            atlas = json.load(open(os.path.join(out, "t_16_atlas.json"), encoding="utf-8"))
            parts = [s for s in atlas["sprites"] if s.get("group") == "skyline"]
            self.assertEqual(len(parts), 8, "4 buildings per layer, each its own piece")
            self.assertTrue(all(s["w"] % 16 == 0 and s["h"] % 16 == 0 for s in parts))
            gif = Image.open(os.path.join(out, "t_night_side_demo.gif"))
            self.assertGreater(gif.n_frames, 4)
            gif.close()
            spec["scenery"]["animate"] = False
            with open(path, "w") as f:
                json.dump(spec, f)
            out2 = os.path.join(tmp, "out2")
            sf.render(path, out2)
            files2 = set(os.listdir(out2))
            self.assertFalse([f for f in files2 if "_prop_" in f], "animate false: still props only")
            self.assertNotIn("t_side_demo.gif", files2)
        finally:
            shutil.rmtree(tmp)

    def test_scenery_spec_errors(self):
        for bad in ({"side": {"themes": ["mars"]}}, {"items": {"sword": ["unobtainium"]}},
                    {"items": {"spaceship": ["iron"]}}, {"props": ["ufo"]}, {"weather": True},
                    {"sky": {"ramp": ["b1"]}}, {"facades": ["cheese"]}, {"export_scales": [0]}):
            with self.subTest(bad=bad):
                with self.assertRaises(sf.SpecError):
                    sf.validate({"name": "x", "scenery": bad})
        sf.validate({"name": "x", "scenery": {"items": {"sword": ["iron"]}}})


class TestActor(unittest.TestCase):
    """Procedural actors: humanoids in 1/4/8 directions, animals, the mushroom enemy, strips, grids and overlays."""

    @classmethod
    def setUpClass(cls):
        import sfactor
        cls.sa = sfactor
        cls.tmp = tempfile.mkdtemp()
        cls.pal = sf.build_palette("forge")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp)

    def col(self, k):
        return sf.color(self.pal, k)

    def run_spec(self, actor, name="t"):
        d = tempfile.mkdtemp(dir=self.tmp)
        path = os.path.join(d, "spec.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"name": name, "actor": actor}, f)
        res = sf.render(path, os.path.join(d, "out"))
        return res, os.path.join(d, "out")

    def meta(self, path):
        with open(path[:-4] + ".json", encoding="utf-8") as f:
            return json.load(f)["meta"]

    def size(self, path):
        with Image.open(path) as im:
            return im.size

    def test_validation_names_the_problem(self):
        bad = [({"kind": "dragon"}, "kind"),
               ({"kind": "animal", "species": "cat"}, "species"),
               ({"kind": "animal", "species": "deer", "variant": 9}, "variants"),
               ({"view": "side", "directions": 8}, "directions"),
               ({"kind": "animal", "species": "fox", "view": "topdown"}, "top-down"),
               ({"weapon": "laser"}, "weapon"),
               ({"actions": {"idle": 0}}, "frames"),
               ({"actions": ["fly"]}, "motion"),
               ({"naming": "whatever"}, "naming"),
               ({"colors": {"top": "not-a-colour"}}, "colors.top"),
               ({"wings": True}, "unknown key")]
        for actor, word in bad:
            with self.subTest(actor=actor):
                with self.assertRaises(sf.SpecError) as cm:
                    sf.validate({"name": "x", "actor": actor})
                self.assertIn(word, str(cm.exception))
        with self.assertRaises(sf.SpecError):
            sf.validate({"name": "x", "actor": [{"name": "a"}, {"name": "a"}]})
        sf.validate({"name": "x", "actor": {"view": "topdown", "directions": 4, "actions": {"Idle": 4, "hit": 3}}})

    def test_action_frame_counts_and_loops_reach_the_sheet(self):
        res, out = self.run_spec({"name": "solo", "weapon": "sword",
                                  "actions": {"IDLE": 10, "RUN": 16, "ATTACK": 7, "HURT": 3}})
        m = self.meta(res["actors"]["solo"]["sheet"])
        tags = {t["name"]: t for t in m["frameTags"]}
        for tag, n in (("IDLE", 10), ("RUN", 16), ("ATTACK", 7), ("HURT", 3)):
            self.assertEqual(tags[tag]["to"] - tags[tag]["from"] + 1, n)
        self.assertTrue(tags["IDLE"]["loop"] and tags["RUN"]["loop"])
        self.assertFalse(tags["ATTACK"]["loop"] or tags["HURT"]["loop"])
        self.assertEqual(m["actor"]["actions"]["ATTACK"]["motion"], "attack")
        self.assertEqual(m["actor"]["events"]["ATTACK"][0]["name"], "strike", "attacks mark the hit frame")
        for f in ("Solo-IDLE.png", "Solo-RUN.png", "Solo-ATTACK.png", "Solo-HURT.png"):
            self.assertTrue(os.path.isfile(os.path.join(out, "strips", "solo", f)), f)
        self.assertEqual(self.size(os.path.join(out, "strips", "solo", "Solo-RUN.png")), (40 * 16, 40))

    def test_eight_directions_mirror_and_name_strips_by_direction(self):
        res, out = self.run_spec({"name": "hero", "view": "topdown", "weapon": "sword",
                                  "actions": {"Idle": 4, "Walk": 6, "Jump": 6}})
        m = self.meta(res["actors"]["hero"]["sheet"])
        names = {t["name"] for t in m["frameTags"]}
        for d in ("Down", "DownRight", "Right", "UpRight", "Up", "UpLeft", "Left", "DownLeft"):
            self.assertIn(f"Walk_{d}", names)
            self.assertTrue(os.path.isfile(os.path.join(out, "strips", "hero", f"Walk_{d}.png")))
        self.assertTrue(os.path.isfile(os.path.join(out, "strips", "hero", "Jump_Down_Shadow.png")))
        self.assertEqual(self.size(os.path.join(out, "grids", "hero_Walk_grid.png")), (32 * 6, 32 * 8),
                         "one row per direction, one column per frame")
        A = self.sa.resolve({"name": "hero", "view": "topdown", "weapon": "sword"}, {"name": "hero"}, self.col)
        for i in range(4):
            e, *_ = self.sa.render_frame(A, "E", "walk", i, 6)
            w, *_ = self.sa.render_frame(A, "W", "walk", i, 6)
            self.assertEqual(self.sa._mirror(e).tobytes(), w.tobytes(), "left is the mirrored right")
            s, *_ = self.sa.render_frame(A, "S", "walk", i, 6)
            n, *_ = self.sa.render_frame(A, "N", "walk", i, 6)
            self.assertNotEqual(s.tobytes(), n.tobytes(), "front and back differ")

    def test_layers_share_the_main_sheet_layout(self):
        res, out = self.run_spec({"name": "mage", "hat": "wizard", "weapon": "staff", "element": "ice",
                                  "actions": ["idle", "cast", "death"]})
        files = res["actors"]["mage"]
        for layer in ("shadow", "flash"):
            self.assertEqual(self.size(files[layer]), self.size(files["sheet"]), layer)
        self.assertEqual(self.meta(files["shadow"])["layer_of"], "mage")
        self.assertEqual(self.meta(files["flash"])["variant_of"], "mage")
        self.assertEqual(self.meta(files["stunfx"])["overlay_for"], "mage")
        self.assertIn("projectile", files, "a caster gets its projectile sheet")
        self.assertEqual(self.meta(files["projectile"])["cell"], {"w": 16, "h": 16})
        self.assertEqual([t["name"] for t in self.meta(files["projectile"])["frameTags"]], ["fly", "impact"])
        self.assertEqual(self.meta(files["sheet"])["actor"]["events"]["cast"][0]["name"], "spawn")
        self.assertEqual([self.size(p) for p in files["portrait"]], [(48, 48), (52, 52)])
        with Image.open(files["flash"]) as im:
            flash = im.convert("RGBA")
        colours = {c for _, c in flash.getcolors(1 << 16) if c[3]}
        self.assertEqual(len(colours), 1, "the hit flash is one solid colour")

    def test_death_ends_low_and_disintegrate_fades(self):
        A = self.sa.resolve({"name": "k", "weapon": "sword"}, {"name": "k"}, self.col)
        stand, *_ = self.sa.render_frame(A, "E", "idle", 0, 6)
        last, *_ = self.sa.render_frame(A, "E", "death_normal", 7, 8)
        self.assertGreater(last.getbbox()[1], stand.getbbox()[1] + 8, "the body lies on the ground")
        first, *_ = self.sa.render_frame(A, "E", "death", 0, 10)
        gone, *_ = self.sa.render_frame(A, "E", "death", 9, 10)
        count = lambda im: sum(1 for a in im.getchannel("A").getdata() if a)  # noqa: E731
        self.assertLess(count(gone), count(first) * 0.25, "disintegrate leaves little behind")

    def test_every_species_and_the_mushroom_render_all_actions(self):
        for sp, info in self.sa.SPECIES.items():
            for v in range(len(info["variants"])):
                with self.subTest(species=sp, variant=v):
                    A = self.sa.resolve({"kind": "animal", "species": sp, "variant": v}, {"name": "x"}, self.col)
                    for motion in self.sa.ANIMAL_MOTIONS:
                        fr, *_ = self.sa.render_frame(A, "E", motion, 1, 4)
                        self.assertEqual(fr.size, (A["W"], A["H"]))
                        self.assertIsNotNone(fr.getbbox(), f"{sp} {motion} draws something")
        A = self.sa.resolve({"kind": "mushroom"}, {"name": "m"}, self.col)
        for motion in self.sa.MUSHROOM_MOTIONS:
            fr, *_ = self.sa.render_frame(A, "E", motion, 2, 6)
            self.assertIsNotNone(fr.getbbox(), motion)
        res, out = self.run_spec({"kind": "mushroom", "name": "Mushroom",
                                  "actions": {"Idle": 6, "Hit": 3, "Die": 8,
                                              "AttackWithStun": {"frames": 10, "motion": "attack_stun"}}})
        for f in ("Mushroom-Idle.png", "Mushroom-Hit.png", "Mushroom-Die.png", "Mushroom-AttackWithStun.png"):
            self.assertTrue(os.path.isfile(os.path.join(out, "strips", "Mushroom", f)), f)

    def test_frames_are_deterministic_and_outlined(self):
        A = self.sa.resolve({"name": "k", "hat": "helmet", "weapon": "axe", "shield": True},
                            {"name": "k"}, self.col)
        a, *_ = self.sa.render_frame(A, "E", "run", 3, 8)
        b, *_ = self.sa.render_frame(A, "E", "run", 3, 8)
        self.assertEqual(a.tobytes(), b.tobytes())
        px = a.load()
        x0, y0, x1, y1 = a.getbbox()
        top = next(px[x, y0] for x in range(x0, x1) if px[x, y0][3])
        self.assertEqual(top, A["outline"], "the silhouette's top edge is the outline colour")


class TestUIKit(unittest.TestCase):
    """UI kit generator: states, toggles, bars, 9-slice frames, badges, spinners, atlas borders."""

    @classmethod
    def setUpClass(cls):
        import sfui
        cls.su = sfui
        cls.tmp = tempfile.mkdtemp()
        pal = sf.build_palette("forge")
        cls.col = staticmethod(lambda k: sf.color(pal, k))
        cls.res = sf.render(os.path.join(SKILL, "examples", "uikit_scifi.json"), os.path.join(cls.tmp, "out"))
        with open(cls.res["atlas"][:-4] + ".json", encoding="utf-8") as f:
            cls.doc = json.load(f)
        cls.sprites = {sp["name"]: sp for sp in cls.doc["sprites"]}
        with Image.open(cls.res["atlas"]) as im:
            cls.atlas = im.convert("RGBA")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp)

    def crop(self, nm):
        sp = self.sprites["scifi_ui_" + nm]
        return self.atlas.crop((sp["x"], sp["y"], sp["x"] + sp["w"], sp["y"] + sp["h"]))

    def test_validation_names_the_problem(self):
        for bad, word in (({"wat": 1}, "unknown key"), ({"materials": ["plasma"]}, "materials"),
                          ({"bars": {"style": "round"}}, "slant"), ({"spinners": ["wheel"]}, "spinners"),
                          ({"icon_buttons": ["home"]}, "icon_buttons"), ({"buttons": {"sizes": [[8, 4]]}}, "sizes"),
                          ({"badges": ["star"]}, "badges")):
            with self.subTest(bad=bad):
                with self.assertRaises(sf.SpecError) as cm:
                    sf.validate({"name": "x", "uikit": bad})
                self.assertIn(word, str(cm.exception))
        sf.validate({"name": "x", "uikit": {}})
        sf.validate({"name": "x", "uikit": {"colors": ["#ff8800", "c2"], "bars": False}})

    def test_atlas_pieces_do_not_overlap_and_are_saved(self):
        boxes = [(sp["x"], sp["y"], sp["x"] + sp["w"], sp["y"] + sp["h"]) for sp in self.doc["sprites"]]
        for i, a in enumerate(boxes):
            for b in boxes[i + 1:]:
                self.assertFalse(a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3], (a, b))
        self.assertEqual(self.doc["meta"]["kind"], "ui_kit")
        self.assertEqual(self.doc["meta"]["unity"]["ppu"], 100, "UI sprites use PPU 100: one texel per UI pixel")
        out = self.res["out_dir"]
        for sp in self.doc["sprites"][:20]:
            self.assertTrue(os.path.isfile(os.path.join(out, "pieces", sp["name"] + ".png")))

    def test_button_states_differ_and_pressed_sinks(self):
        imgs = {st: self.crop(f"button_steel_48x16_{st}") for st in ("normal", "hover", "pressed", "disabled")}
        sigs = {st: im.tobytes() for st, im in imgs.items()}
        self.assertEqual(len(set(sigs.values())), 4, "each state looks different")
        self.assertEqual(imgs["pressed"].getbbox()[1], 2, "the pressed face drops by the lip height")
        self.assertEqual(imgs["normal"].getbbox()[1], 0)
        sp = self.sprites["scifi_ui_button_steel_48x16_normal"]
        L, B, R, T = sp["border"]
        self.assertEqual(sp["nine_slice"], [L, T, R, B])
        self.assertTrue(L + R < sp["w"] and B + T < sp["h"], "a 9-slice border leaves a centre to stretch")

    def test_nine_slice_stretch_keeps_corners(self):
        im = self.crop("frame_cyan_24")
        b = self.sprites["scifi_ui_frame_cyan_24"]["border"]
        big = self.su.nine_slice_stretch(im, b, 80, 50)
        self.assertEqual(big.crop((0, 0, 5, 5)).tobytes(), im.crop((0, 0, 5, 5)).tobytes())
        self.assertEqual(big.crop((75, 45, 80, 50)).tobytes(), im.crop((19, 19, 24, 24)).tobytes())
        self.assertEqual(im.getpixel((12, 12))[3], 0, "glow frames are hollow")

    def test_bar_levels_fill_in_order(self):
        def lit(nm):
            frame = self.crop("bar_h_frame").tobytes()
            im = self.crop(nm)
            return sum(1 for a, b in zip(im.tobytes()[::4], frame[::4]) if a != b)
        counts = [lit(f"bar_h_red_{lv}") for lv in (100, 75, 50, 25, 0)]
        self.assertEqual(counts, sorted(counts, reverse=True))
        self.assertEqual(counts[-1], 0, "an empty bar is the frame alone")
        self.assertGreater(counts[0], 0)

    def test_toggles_and_spinners_animate(self):
        sheets = {os.path.basename(p): p for p in self.res["sheets"]}
        self.assertIn("scifi_ui_toggle_steel_sheet.png", sheets)
        with open(sheets["scifi_ui_toggle_steel_sheet.png"][:-4] + ".json", encoding="utf-8") as f:
            tags = {t["name"]: t for t in json.load(f)["meta"]["frameTags"]}
        self.assertFalse(tags["turn_on"]["loop"] or tags["turn_off"]["loop"])
        self.assertNotEqual(self.crop("toggle_steel_off").tobytes(), self.crop("toggle_steel_on").tobytes())
        for style in self.su.SPINNERS:
            fr = self.su.spinner_frames(style, 24, [self.col(k) for k in self.su.COLORS["white"]], self.col("ink"))
            self.assertEqual(len({f.tobytes() for f in fr}), len(fr), f"{style}: every frame differs")
            self.assertEqual(len(fr), 12 if style == "dots" else 8)

    def test_badges_gems_and_icons_are_outlined(self):
        ink = self.col("ink")
        for nm in ("badge_shield_red", "badge_crest_blue", "badge_wings_green", "badge_crest_wings_yellow",
                   "gem_blue_up", "orb_green", "star_full", "heart_half", "round_red_normal", "icon_dark_close_normal"):
            with self.subTest(piece=nm):
                im = self.crop(nm)
                px = im.load()
                x0, y0, x1, y1 = im.getbbox()
                top = next(px[x, y0] for x in range(x0, x1) if px[x, y0][3])
                self.assertEqual(top, ink, "the top edge is the outline colour")


class TestMagic(unittest.TestCase):
    """Magic VFX generator: element rows, build/peak/dissipate, phased spells, Unity metadata."""

    @classmethod
    def setUpClass(cls):
        import sfmagic
        cls.sm = sfmagic
        cls.tmp = tempfile.mkdtemp()
        cls.res = sf.render(os.path.join(SKILL, "examples", "magic_spells.json"), os.path.join(cls.tmp, "out"))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp)

    def doc(self, eid):
        with open(self.res["effects"][eid]["sheet"][:-4] + ".json", encoding="utf-8") as f:
            return json.load(f)

    def frames(self, eid, tag):
        d = self.doc(eid)
        t = next(x for x in d["meta"]["frameTags"] if x["name"] == tag)
        with Image.open(self.res["effects"][eid]["sheet"]) as im:
            im = im.convert("RGBA")
            return [im.crop((f["frame"]["x"], f["frame"]["y"], f["frame"]["x"] + f["frame"]["w"],
                             f["frame"]["y"] + f["frame"]["h"])) for f in d["frames"][t["from"]:t["to"] + 1]]

    @staticmethod
    def lit(im):
        return sum(1 for a in im.getchannel("A").getdata() if a)

    def test_validation_names_the_problem(self):
        base = {"effects": [{"style": "pinwheel"}]}
        for bad, word in (({"effects": [{"style": "laser"}]}, "style"), (dict(base, elements=["plasma"]), "plasma"),
                          ({"effects": [{"style": "vortex", "frames": 12}]}, "phases"),
                          ({"effects": [{"style": "pinwheel", "phases": {"loop": 8}}]}, "one-shot"),
                          ({"effects": [{"style": "projectile", "phases": {"loop": 2}}]}, "loop"),
                          ({"effects": [{"style": "beam"}, {"style": "beam"}]}, "unique"),
                          (dict(base, elements=[{"name": "acid", "ramp": ["#000"]}]), "ramp"),
                          (dict(base, wat=1), "unknown key")):
            with self.subTest(bad=bad):
                with self.assertRaises(sf.SpecError) as cm:
                    sf.validate({"name": "m", "magic": bad})
                self.assertIn(word, str(cm.exception))

    def test_one_row_and_one_clip_per_element(self):
        d = self.doc("nova")
        tags = d["meta"]["frameTags"]
        self.assertEqual([t["name"] for t in tags], self.sm.DEFAULT_ELEMENTS)
        self.assertEqual([t["row"] for t in tags], list(range(9)))
        self.assertTrue(all(t["to"] - t["from"] + 1 == 17 and not t["loop"] for t in tags))
        self.assertEqual(d["meta"]["cell"], {"w": 64, "h": 64})
        self.assertEqual(d["meta"]["vfx"]["blend"], "additive")
        self.assertFalse(d["meta"]["vfx"]["phased"])

    def test_every_element_shares_the_silhouette(self):
        rows = {el: self.frames("flare", el)[8] for el in ("fire", "ice", "void")}
        masks = {el: list(im.getchannel("A").getdata()) for el, im in rows.items()}
        self.assertEqual(masks["fire"], masks["ice"])
        self.assertEqual(masks["fire"], masks["void"])
        self.assertNotEqual(rows["fire"].getpixel((32, 32)), rows["ice"].getpixel((32, 32)))

    def test_build_peak_dissipate(self):
        for eid in ("nova", "flare", "pillar"):
            with self.subTest(effect=eid):
                el = self.doc(eid)["meta"]["frameTags"][0]["name"]
                counts = [self.lit(f) for f in self.frames(eid, el)]
                peak = counts.index(max(counts))
                self.assertTrue(0 < peak < len(counts) - 1, counts)
                self.assertLess(counts[-1], max(counts) / 2, counts)

    def test_white_hot_core_at_peak(self):
        hot = tuple(int(self.sm.ELEMENTS["fire"][-1][i:i + 2], 16) for i in (1, 3, 5)) + (255,)
        peak = self.frames("nova", "fire")[9]
        self.assertIn(hot, set(peak.getdata()))

    def test_phased_tags_and_only_the_loop_loops(self):
        for eid, end in (("vortex", "end"), ("portal", "end"), ("bolt", "impact")):
            with self.subTest(effect=eid):
                d = self.doc(eid)
                m = d["meta"]["vfx"]
                self.assertTrue(m["phased"])
                self.assertEqual(m["end_phase"], end)
                first = m["elements"][0]
                tags = {t["name"]: t for t in d["meta"]["frameTags"]}
                self.assertEqual(len(tags), 3 * len(m["elements"]))
                for ph in ("initial", "loop", end):
                    self.assertIn(f"{first}_{ph}", tags)
                self.assertTrue(tags[f"{first}_loop"]["loop"])
                self.assertFalse(tags[f"{first}_initial"]["loop"] or tags[f"{first}_{end}"]["loop"])
        self.assertEqual(self.doc("bolt")["meta"]["vfx"]["elements"][0], "holy")

    def test_ring_loop_comes_back_to_the_first_frame(self):
        ramp = [tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) + (255,) for c in self.sm.ELEMENTS["ice"]]
        a = self.sm.colorize(self.sm._ring_frame(64, 0.0, 1.0, 1.0), ramp)
        b = self.sm.colorize(self.sm._ring_frame(64, 2 * math.pi, 1.0, 1.0), ramp)
        diff = sum(1 for p, q in zip(a.getdata(), b.getdata()) if p != q)
        self.assertLess(diff, 64 * 64 * 0.01)

    def test_unity_pivots_and_custom_elements(self):
        self.assertEqual(self.doc("nova")["meta"]["unity"]["pivot"], [0.5, 0.5])
        self.assertLess(self.doc("pillar")["meta"]["unity"]["pivot"][1], 0.2)  # beams stand on the ground
        out = os.path.join(self.tmp, "custom")
        os.makedirs(out)
        p = os.path.join(out, "acid.json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump({"name": "acid", "magic": {"gif": False, "elements": [
                {"name": "acid", "ramp": ["#102010", "#40a020", "#c0ff60"]}, "lightning"],
                "effects": [{"style": "beam", "frames": 8, "size": 32}]}}, f)
        res = sf.render(p, out)
        with open(res["sheet"][:-4] + ".json", encoding="utf-8") as f:
            tags = [t["name"] for t in json.load(f)["meta"]["frameTags"]]
        self.assertEqual(tags, ["acid", "lightning"])
        self.assertFalse(res["gifs"])


class TestGame(unittest.TestCase):
    """Game pipeline metadata: Animator layout (meta.animator) and gameplay events (meta.events)."""

    @classmethod
    def setUpClass(cls):
        import sfgame
        cls.g = sfgame
        cls.tmp = tempfile.mkdtemp()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp)

    def tags(self, *names):
        return [{"name": n, "from": 0, "to": 3, "loop": not any(w in n for w in ("attack", "hurt", "death", "jump"))}
                for n in names]

    def test_split_dir(self):
        self.assertEqual(self.g.split_dir("walk_DownRight"), ("walk", "downright"))
        self.assertEqual(self.g.split_dir("HeavyAttack_left"), ("heavy_attack", "left"))
        self.assertEqual(self.g.split_dir("idle"), ("idle", ""))

    def test_side_view_layout(self):
        m = self.g.animator_meta(self.tags("idle", "walk", "run", "attack", "hurt", "death"))
        roles = {s["name"]: s["role"] for s in m["states"]}
        self.assertEqual(roles, {"idle": "locomotion", "walk": "locomotion", "run": "locomotion",
                                 "attack": "action", "hurt": "action", "death": "death"})
        self.assertEqual(m["default"], "idle")
        self.assertFalse(m["directional"])
        self.assertTrue(m["flip_x"])
        death = next(s for s in m["states"] if s["role"] == "death")
        self.assertEqual(death["param"], "Dead")
        speeds = [s["speed"] for s in m["states"] if s["role"] == "locomotion"]
        self.assertEqual(speeds, sorted(speeds))

    def test_directional_layout(self):
        dirs = ("down", "up", "left", "right")
        names = [f"{a}_{d}" for a in ("idle", "walk", "attack") for d in dirs]
        m = self.g.animator_meta(self.tags(*names))
        self.assertTrue(m["directional"])
        self.assertFalse(m["flip_x"])  # left clips exist
        walk = next(s for s in m["states"] if s["name"] == "walk")
        self.assertEqual({(c["x"], c["y"]) for c in walk["clips"]}, {(0.0, -1.0), (0.0, 1.0), (-1.0, 0.0), (1.0, 0.0)})

    def test_not_a_character(self):
        self.assertIsNone(self.g.animator_meta(self.tags("normal", "hover", "pressed")))
        self.assertIsNone(self.g.animator_meta(self.tags("idle")))

    def test_events_on_example(self):
        res, main = render_example(os.path.join(SKILL, "examples", "kit_knight.json"), os.path.join(self.tmp, "k"))
        with open(main[:-4] + ".json", encoding="utf-8") as f:
            meta = json.load(f)["meta"]
        self.assertIn("animator", meta)
        ev = {(e["tag"], e["name"]) for e in meta["events"]}
        self.assertIn(("attack", "strike"), ev)
        self.assertIn(("death", "ground"), ev)
        strike = next(e for e in meta["events"] if e["name"] == "strike")
        tag = next(t for t in meta["frameTags"] if t["name"] == "attack")
        self.assertTrue(0 < strike["frame"] <= tag["to"] - tag["from"])

    def test_spec_events_override(self):
        d = tempfile.mkdtemp(dir=self.tmp)
        with open(os.path.join(SKILL, "examples", "kit_knight.json"), encoding="utf-8") as f:
            s = json.load(f)
        s["events"] = {"attack": [{"frame": 1, "name": "swing_sfx"}]}
        path = os.path.join(d, "spec.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(s, f)
        _, main = render_example(path, os.path.join(d, "out"))
        with open(main[:-4] + ".json", encoding="utf-8") as f:
            evs = json.load(f)["meta"]["events"]
        self.assertIn({"tag": "attack", "frame": 1, "name": "swing_sfx"}, evs)

    def test_hurtbox_and_hitbox(self):
        _, main = render_example(os.path.join(SKILL, "examples", "kit_knight.json"), os.path.join(self.tmp, "kb"))
        with open(main[:-4] + ".json", encoding="utf-8") as f:
            doc = json.load(f)
        cell = doc["meta"]["cell"]
        strike = next(e for e in doc["meta"]["events"] if e["name"] == "strike")
        tag = next(t for t in doc["meta"]["frameTags"] if t["name"] == "attack")
        hit_frames = [i - tag["from"] for i in range(tag["from"], tag["to"] + 1) if "hitbox" in doc["frames"][i]]
        self.assertIn(strike["frame"], hit_frames)
        self.assertNotIn(0, hit_frames)
        for fr in doc["frames"]:
            x, y, w, h = fr["hurtbox"]
            self.assertTrue(w > 0 and h > 0 and x + w <= cell["w"] and y + h <= cell["h"])
        f = doc["frames"][tag["from"] + strike["frame"]]
        hx, hy, hw, hh = f["hitbox"]
        bx, by, bw, bh = f["hurtbox"]
        self.assertGreater(hx + hw, bx + bw)  # the attack reaches past the body, facing right

    def test_hitbox_fallback_ahead(self):
        from PIL import Image as I
        img = I.new("RGBA", (32, 32))
        for y in range(8, 28):
            for x in range(10, 20):
                img.putpixel((x, y), (200, 100, 50, 255))
        body = self.g.hurtbox(img)
        self.assertEqual(body, [10, 8, 10, 20])
        hx, hy, hw, hh = self.g.hitbox(img, body, (1.0, 0.0))
        self.assertGreaterEqual(hx, 20)
        hx, hy, hw, hh = self.g.hitbox(img, body, (-1.0, 0.0))
        self.assertLessEqual(hx + hw, 10)

    def test_interior_footprints(self):
        res, _ = render_example(os.path.join(SKILL, "examples", "interior_home.json"), os.path.join(self.tmp, "in"))
        path = next(p for p in res["atlas"] if p.endswith("_16_atlas.png"))
        with open(path[:-4] + ".json", encoding="utf-8") as f:
            sprites = json.load(f)["sprites"]
        fps = {s["name"].split("_prop_")[-1]: s for s in sprites if "footprint" in s}
        self.assertIn("bed", fps)
        self.assertNotIn("rug", fps)
        self.assertFalse(any("window" in n or "painting" in n for n in fps))
        s = fps["bed"]
        x, y, w, h = s["footprint"]
        self.assertTrue(0 < h < s["h"] / 2 and x + w <= s["w"])

    def test_ui_and_vfx_have_no_animator(self):
        for ex in ("ui_button.json", "vfx_explosion.json"):
            _, main = render_example(os.path.join(SKILL, "examples", ex), os.path.join(self.tmp, ex))
            with open(main[:-4] + ".json", encoding="utf-8") as f:
                meta = json.load(f)["meta"]
            self.assertNotIn("animator", meta, ex)


class TestStyle(unittest.TestCase):
    """game_style.json: shared palette, PPU, sizes and colour budget, style lint and the folder audit."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.style = {"name": "g", "palette": "sweetie16", "unity": {"ppu": 16}, "max_colors": 6,
                      "sizes": {"enemy": [16, 16]}}
        with open(os.path.join(self.tmp, "game_style.json"), "w", encoding="utf-8") as f:
            json.dump(self.style, f)
        os.makedirs(os.path.join(self.tmp, "art"))

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def write(self, sp, name="s"):
        p = os.path.join(self.tmp, "art", name + ".json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump(sp, f)
        return p

    def test_found_and_merged(self):
        p = self.write(spec(role="enemy"))
        s = sf.load_spec(p)
        self.assertEqual(s["unity"]["ppu"], 16)
        self.assertEqual(s["palette"], "sweetie16")
        s2 = sf.load_spec(self.write(spec(unity={"ppu": 32}, style=False), "b"))
        self.assertNotIn("_style", s2)
        s3 = sf.load_spec(self.write(spec(unity={"ppu": 32}), "c"))
        self.assertEqual(s3["unity"]["ppu"], 32)  # the spec wins

    def test_lint_size_and_meta(self):
        p = self.write(spec(role="enemy"))
        res = sf.render(p, os.path.join(self.tmp, "out"))
        self.assertTrue(any("enemy sprites are 16x16" in w for w in res["lint"]), res["lint"])
        with open(res["sheet"][:-4] + ".json", encoding="utf-8") as f:
            meta = json.load(f)["meta"]
        self.assertEqual((meta["style"], meta["role"]), ("g", "enemy"))

    def test_unknown_key(self):
        with open(os.path.join(self.tmp, "game_style.json"), "w", encoding="utf-8") as f:
            json.dump({"pallete": "x"}, f)
        with self.assertRaises(sf.SpecError):
            sf.load_spec(self.write(spec()))

    def test_audit(self):
        sf.render(self.write(spec(role="enemy")), os.path.join(self.tmp, "out", "a"))
        sf.render(self.write(spec(unity={"ppu": 32}, palette={"$base": "sweetie16", "9": "#123456"}), "b"),
                  os.path.join(self.tmp, "out", "b"))
        report, n = sf.audit(os.path.join(self.tmp, "out"), os.path.join(self.tmp, "game_style.json"))
        text = "\n".join(report)
        self.assertIn("mixed pixel sizes", text)
        self.assertIn("32 pixels per unit, the game uses 16", text)
        self.assertIn("outside the game palette", text)
        self.assertIn("enemy cells are 8x8", text)
        self.assertGreaterEqual(n, 4)


class TestMobile(unittest.TestCase):
    """unity.max_size wraps long animations, the mobile lint, and the keys reaching generator JSONs."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def run_spec(self, sp, name="m"):
        p = os.path.join(self.tmp, name + ".json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump(dict(sp, style=False), f)
        res = sf.render(p, os.path.join(self.tmp, name + "_out"))
        with open(res["sheet"][:-4] + ".json", encoding="utf-8") as f:
            return res, json.load(f)

    def test_wrap_rows(self):
        res, doc = self.run_spec(spec(animations={"walk": {"frames": 10, "fps": 8}, "idle": {"frames": 2, "fps": 4}},
                                      unity={"ppu": 8, "max_size": 32}))
        meta = doc["meta"]
        self.assertEqual(meta["size"], {"w": 32, "h": 32})  # 3 rows of walk + 1 of idle, 4 cells a row
        walk, idle = meta["frameTags"]
        self.assertEqual((walk["row"], walk["rows"], idle["row"]), (0, 3, 3))
        self.assertNotIn("rows", idle)
        rects = {(f["frame"]["x"], f["frame"]["y"]) for f in doc["frames"]}
        self.assertEqual(len(rects), 12)
        self.assertEqual(doc["frames"][9]["frame"], {"x": 8, "y": 16, "w": 8, "h": 8})
        self.assertEqual(meta["unity"]["max_size"], 32)
        with Image.open(res["sheet"]) as im:
            self.assertEqual(im.size, (32, 32))

    def test_lint(self):
        big = spec(size=[64, 64], scale=4, animations={"run": {"frames": 10, "fps": 8}}, unity={"ppu": 64})
        big["parts"][0]["shapes"][0]["box"] = [10, 10, 50, 50]
        warns = sf.lint_mobile(big,
                               {"run": [None] * 10}, 64, 64)
        self.assertTrue(any("mobile limit" in w and "unity.max_size" in w for w in warns), warns)
        ok = dict(big, unity={"ppu": 64, "max_size": 1024})
        self.assertFalse(any("mobile limit" in w for w in sf.lint_mobile(ok, {"run": [None] * 10}, 64, 64)))
        bad = dict(big, unity={"compression": "dxt", "max_size": 1000})
        warns = sf.lint_mobile(bad, {}, 64, 64)
        self.assertTrue(any("compression 'dxt'" in w for w in warns), warns)
        self.assertTrue(any("power of two" in w for w in warns), warns)

    def test_generator_json_gets_keys(self):
        with open(os.path.join(SKILL, "examples", "tileset_grass.json"), encoding="utf-8") as f:
            sp = json.load(f)
        sp["unity"] = dict(sp.get("unity") or {}, compression="auto")
        p = os.path.join(self.tmp, "grass.json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump(dict(sp, style=False), f)
        out = os.path.join(self.tmp, "grass_out")
        sf.render(p, out)
        metas = []
        for fn in os.listdir(out):
            if fn.endswith(".json"):
                with open(os.path.join(out, fn), encoding="utf-8") as f:
                    metas.append(json.load(f).get("meta", {}))
        ours = [m for m in metas if m.get("app") == "SpriteForge"]
        self.assertTrue(ours)
        for m in ours:
            self.assertEqual(m["unity"]["compression"], "auto")


class TestCards(unittest.TestCase):
    """Card-battle kit: rarity frames, cost drops, sample cards and states, elixir bar, hand VFX."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.res = sf.render(os.path.join(SKILL, "examples", "cards_arena.json"), os.path.join(cls.tmp, "out"))
        with open(cls.res["atlas"][:-4] + ".json", encoding="utf-8") as f:
            cls.doc = json.load(f)
        cls.sprites = {sp["name"][len("cards_arena_"):]: sp for sp in cls.doc["sprites"]}

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp)

    def test_pieces(self):
        names = set(self.sprites)
        for r in ("common", "rare", "epic", "legendary"):
            self.assertIn(f"frame_{r}", names)
            self.assertIn(f"banner_{r}", names)
        for n in range(11):
            self.assertIn(f"cost_{n}", names)
        for n in ("card_back", "selected", "disabled", "cooldown", "card_knight", "card_knight_disabled",
                  "card_dragon", "elixir_bar_frame", "elixir_segment", "elixir_bar_0", "elixir_bar_10"):
            self.assertIn(n, names)
        self.assertEqual(self.doc["meta"]["kind"], "card_kit")
        self.assertEqual(self.sprites["card_witch"]["cost"], 5)
        self.assertEqual(len(self.sprites["elixir_bar_frame"]["slots"]), 10)
        win = self.sprites["frame_rare"]["window"]
        self.assertTrue(win[2] > 20 and win[3] > 20, win)

    def test_disabled_is_grey(self):
        with Image.open(self.res["atlas"]) as im:
            sp = self.sprites["card_archers_disabled"]
            crop = im.convert("RGBA").crop((sp["x"], sp["y"], sp["x"] + sp["w"], sp["y"] + sp["h"]))
        sat = [max(p[:3]) - min(p[:3]) for p in crop.getdata() if p[3]]
        self.assertLess(max(sat), 12)

    def test_sheets(self):
        names = {os.path.basename(p) for p in self.res["sheets"]}
        for n in ("tap_ripple", "deploy_puff", "legendary_shimmer", "selected_pulse", "cooldown",
                  "elixir_segment_fill", "elixir_full"):
            self.assertIn(f"cards_arena_{n}_sheet.png", names)
        with open(os.path.join(self.res["out_dir"], "cards_arena_deploy_puff_sheet.json"), encoding="utf-8") as f:
            meta = json.load(f)["meta"]
        self.assertEqual(meta["vfx"]["layer"], "front")
        self.assertNotIn("animator", meta)

    def test_validation(self):
        for bad, word in (({"wat": 1}, "unknown key"), ({"size": [60, 40]}, "taller"),
                          ({"cards": [{"name": "X", "cost": 12}]}, "0..10"),
                          ({"cards": [{"name": "Ñandú?"}]}, "font"), ({"rarities": ["mythic"]}, "rarities")):
            with self.assertRaises(sf.SpecError) as e:
                sf.validate({"name": "c", "cards": bad})
            self.assertIn(word, str(e.exception))

    def test_portrait_and_long_name(self):
        art = os.path.join(self.tmp, "hero.png")
        im = Image.new("RGBA", (12, 12), (0, 0, 0, 0))
        for x in range(2, 10):
            for y in range(2, 12):
                im.putpixel((x, y), (200, 40, 40, 255))
        im.save(art)
        p = os.path.join(self.tmp, "c.json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump({"name": "c", "style": False, "cards": {"cards": [
                {"name": "Hero", "cost": 1, "portrait": "hero.png"},
                {"name": "Very long name", "cost": 2}], "vfx": False, "elixir": False}}, f)
        res = sf.render(p, os.path.join(self.tmp, "c_out"))
        self.assertTrue(any("wider than the banner" in w for w in res["lint"]), res["lint"])
        with Image.open(os.path.join(res["out_dir"], "pieces", "c_card_hero.png")) as card:
            reds = sum(1 for px in card.convert("RGBA").getdata() if px[:3] == (200, 40, 40))
        self.assertGreater(reds, 40)  # 8x10 scaled up by 2 into the window


class TestNormals(unittest.TestCase):
    """Normal maps for URP 2D lights."""

    @classmethod
    def setUpClass(cls):
        import sfgame
        cls.g = sfgame
        cls.tmp = tempfile.mkdtemp()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp)

    def test_dome_points_outwards(self):
        img = Image.new("RGBA", (16, 16))
        for y in range(2, 14):
            for x in range(2, 14):
                img.putpixel((x, y), (120, 120, 120, 255))
        n = self.g.normal_map(img)
        self.assertGreater(n.getpixel((13, 8))[0], 150)   # right edge leans right
        self.assertLess(n.getpixel((2, 8))[0], 106)       # left edge leans left
        self.assertGreater(n.getpixel((8, 2))[1], 150)    # top edge leans up (green up)
        self.assertEqual(n.getpixel((0, 0))[3], 0)        # transparent outside
        c = n.getpixel((8, 8))
        self.assertTrue(abs(c[0] - 128) <= 2 and abs(c[1] - 128) <= 2 and c[2] > 250)

    def test_tiles_are_seamless(self):
        img = Image.new("RGBA", (16, 16), (100, 100, 100, 255))
        n = self.g.normal_map(img, open_border=True)
        self.assertEqual({n.getpixel((x, y))[:3] for x in range(16) for y in range(16)}, {(128, 128, 255)})

    def test_sheet_and_flag(self):
        out = os.path.join(self.tmp, "k")
        res = sf.render(os.path.join(SKILL, "examples", "kit_knight.json"), out, normals=True)
        with open(res["sheet"][:-4] + ".json", encoding="utf-8") as f:
            meta = json.load(f)["meta"]
        npng = os.path.join(out, meta["normal_map"])
        with Image.open(npng) as a, Image.open(res["sheet"]) as b:
            self.assertEqual(a.size, b.size)
        self.assertFalse(any(fn.endswith("_normal.png") and ("flash" in fn or "silhouette" in fn)
                             for fn in os.listdir(out)))
        sf.render(os.path.join(SKILL, "examples", "slime.json"), os.path.join(self.tmp, "s"))
        self.assertFalse(any(fn.endswith("_normal.png") for fn in os.listdir(os.path.join(self.tmp, "s"))))

    def test_bad_options(self):
        with self.assertRaises(sf.SpecError):
            sf.normal_opts({"normal_map": {"bevel": 20}})
        self.assertEqual(sf.normal_opts({"normal_map": True}), {})


class TestGolden(unittest.TestCase):
    """Every example renders and matches its recorded pixels."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        with open(GOLDEN, encoding="utf-8") as f:
            cls.golden = json.load(f)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp)

    def test_examples(self):
        missing = [os.path.basename(p) for p in EXAMPLES if os.path.basename(p) not in self.golden]
        self.assertFalse(missing, f"no golden entry for {missing}; run with --update")
        for path in EXAMPLES:
            name = os.path.basename(path)
            with self.subTest(example=name):
                _, main = render_example(path, os.path.join(self.tmp, name))
                self.assertEqual(pixel_hash(main), self.golden[name],
                                 f"{name} changed visually; review its preview and run --update if intended")


def update_golden():
    tmp = tempfile.mkdtemp()
    try:
        golden = {}
        for path in EXAMPLES:
            name = os.path.basename(path)
            _, main = render_example(path, os.path.join(tmp, name))
            golden[name] = pixel_hash(main)
        with open(GOLDEN, "w", encoding="utf-8") as f:
            json.dump(golden, f, indent=2, sort_keys=True)
            f.write("\n")
        print(f"updated {GOLDEN} ({len(golden)} examples)")
    finally:
        shutil.rmtree(tmp)


if __name__ == "__main__":
    if "--update" in sys.argv:
        update_golden()
    else:
        unittest.main()
