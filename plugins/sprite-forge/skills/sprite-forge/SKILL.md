---
name: sprite-forge
description: Create pixel-art game sprites, game UI and autotile tilesets (sprites/tiles up to 256x256) and animate them, locally and for free. Covers characters with full rigs (idle, walk, run, attack, hurt, death), 4-direction top-down sprites, enemies with colour variants and hit-flash, items, props, effects, UI (buttons with states, 9-slice panels, icons, banners, pixel-font text with Spanish accents), 47-tile blob tilesets, and converting a reference image to palette pixel art. Exports spritesheets + JSON, per-state PNGs, GIFs, and auto-imports into Unity (slicing, 9-slice, AnimationClips, Animator). Use when the user asks to make, draw, design or animate any 2D game art.
---

# SpriteForge

You design the sprite or UI element as a JSON **spec** (parts made of shapes and/or pixel rows, plus animation tracks), and `scripts/spriteforge.py` (in this skill's base directory) renders it with Pillow. Nothing leaves the machine and no account or API key is needed.

Hard limit: final sprite size (`size` × `scale`) is at most **256×256** (for tilesets: one tile).

## Workflow

1. **Clarify briefly** (only what is missing): subject, size (16/32/48/64/128/256), view (side / top-down / 3/4 front), animations wanted, palette or style. If the user gave enough, pick sensible defaults and go.
2. **Write the spec** to `<project>/sprites/<name>.json` (or the folder the user names). Read `references/spec-format.md` the first time in a session; copy patterns from `examples/`:
   - `slime.json`: squash & stretch + blink
   - `robot.json`: jointed limbs with `parent` + walk cycle
   - `gem_256.json`: 64px design upscaled to 256 with `scale`
   - `ui_button.json`: 9-slice button with normal/hover/pressed/disabled states
   - `ui_panel.json`: 9-slice window/panel
   - `ui_icons.json`: an icon set (one PNG per icon) from one spec
   - `ui_banner.json`: dithered gradient banner with pixel-font text (`¡Victoria!`)
   - `humanoid.json`: **full character rig** (idle, walk, walk_left via `flip_x`, run, attack, hurt, death) with `recolors`, `effects` and `unity` pivot. Start every side-view character from this (`template humanoid`)
   - `topdown_hero.json`: 4-direction top-down walk (down/up/right + mirrored left)
   - `tileset_grass.json`: 47-tile blob autotile from an RPG Maker A2-style source
   - `potion.json`: hue-shifted `$ramps`, `shade` rim lighting and `dither`
   - `imported_orb.json`: reference PNG converted to palette pixel art (`image`)

   `python "<skill dir>/scripts/spriteforge.py" template <kind> sprites/<name>.json` copies any example as a starting point (`template --list`).
3. **Render**:
   ```
   python "<skill dir>/scripts/spriteforge.py" render sprites/<name>.json --out sprites/<name>
   ```
   Add `--frames` for one PNG per frame. Several specs can be rendered at once (a whole UI kit): `render sprites/ui/*.json --out sprites/ui`. On `SPEC ERROR`, fix the spec and rerun.
4. **Look at it**: open `<name>_preview.png` with the Read tool and critique it honestly: silhouette readable? proportions? outline clean? animation arcs and timing believable? pixels stray after rotation? tiles seamless in the demo map? Fix and re-render. Usually 1–3 passes.
5. **Deliver**: list the output files and give engine import notes (below). Show the preview or GIF to the user. If they use Unity, offer the importer (see *Unity*).

If Pillow is missing: `python -m pip install pillow`.

## Pixel-art quality rules

- **Design small, then scale.** For 128–256px output, design at 32–64px and set `scale` 2–8. True 256px detail drawn shape-by-shape is slow and looks less "pixel-art"; only do it when the user wants high-res.
- **Limited palette** (8–16 colours). Default `sweetie16`; `pico8` also built in (`python spriteforge.py palettes`). Add custom keys as needed.
- **Light from top-left**: use `"shade": {"light": ..., "dark": ...}` on a shape for automatic rim lighting (light on the lit edge, dark on the far edge; `dir` changes the light direction), plus one small white highlight.
- **Hue-shifted ramps**: define `"$ramps": {"skin": {"base": "#e0a070", "steps": 5}}` in the palette → keys `skin0` (dark, bluer) … `skin4` (light, warmer). Shadows drift toward blue/purple and highlights toward yellow, which looks far better than darkening/lightening. `spriteforge.py ramp "#hex"` prints one.
- **Dithering** for texture and soft transitions: shape `"dither": {"color": ..., "pattern": "25|50|75|checker|lines_h|lines_v", "region": [x0, y0, x1, y1]}`; gradients take `"dither": true`.
- **1px dark outline** via `"outline": {"color": "0"}`; opt out per part (`"outline": false`) for shadows, glows, particles.
- **Strong silhouette** first, details last. Avoid single stray pixels and 1px lines that wobble.
- Ground shadow: semi-transparent ellipse (`#00000050`) as the first part, `outline: false`.

## Animation rules

- Typical: idle 4–6 frames @ 6–8 fps; walk/run 6–8 @ 10–12; jump 6–8 @ 12; attack 4–6 @ 12–15; pickup/spin 6–8 @ 10–12.
- Use **squash & stretch** (`sx`/`sy` around a pivot at the feet), **anticipation** (squash before a jump), **overshoot** and **follow-through**.
- Looping anims: keyframes interpolate and wrap automatically when `loop` is true (default) — don't repeat the first pose at the end.
- Jointed characters: put the pivot at the joint (shoulder, hip) and use `parent` so limbs follow the body. Rotations use **RotSprite** (default `"rotation": "rotsprite"`), which keeps pixel-art edges clean even at large angles (sword swings, falls). For stylised frame-by-frame poses use `variants` + a `variant` track.
- **Reuse animations**: `"walk_left": {"from": "walk", "flip_x": true}`, `"reverse": true` (e.g. get-up from a fall), `"pingpong": true` (breathing, hovering).
- **Top-down 4/8 directions**: one `variants` entry per facing (down, up, right, …) and one animation per direction; derive left with `flip_x` (see `topdown_hero.json`).
- **Enemy/team variants and hit feedback**: `"recolors": {"red": {"9": "2", "8": "1"}}` exports `<name>_red_sheet.png`; `"effects": {"flash": "c", "silhouette": "0", "outline_only": "4"}` exports a white hit-flash sheet, a shadow silhouette and a selection outline, frame-aligned with the base sheet.
- Prefer integer offsets for `x`/`y` so pixels stay crisp.

## UI rules (buttons, panels, icons, HUD)

- **One spec per element; one single-frame animation per state.** Draw each state as a `variant` and add `"normal"`, `"hover"`, `"pressed"`, `"disabled"` (and `"selected"` if needed) animations with `"frames": 1` → you get `button_normal.png`, `button_hover.png`... ready for sprite swapping.
- **State language**: hover = one step lighter; pressed = darker, bevel `inset: true`, content moved down 1–2px (drop the bottom lip); disabled = greys from the palette, no highlight.
- **9-slice anything that stretches** (buttons, panels, bars, tooltips, dialogue boxes): set `"nine_slice": [left, top, right, bottom]` so corners and the bevel stay inside the borders and the centre is a flat colour or a pattern that survives stretching. Check the magenta guides and the stretched test in the preview.
- **Don't bake localisable text into stretchable backgrounds.** Leave labels to the engine (TextMeshPro / Godot Label with a pixel font). Bake text only into fixed art: logos, titles, banners, badges, numbers on icons.
- **A kit must look like one family**: same palette, outline, corner radius, bevel size and light direction across every element. Write all of a kit's specs before rendering, then render them together.
- **Icons**: 16×16 or 24×24 design (scale 2–4), a readable silhouette, 1px outline, one highlight; put a whole set in one spec as variants.
- **Bars** (health/XP): make the frame (9-slice) and the fill as separate sprites so the engine can scale the fill (Image Type *Filled* in Unity, TextureProgressBar in Godot).
- UI shapes: `bevel` (raised or inset box), `gradient` (banded or dithered, optionally rounded), `text` (built-in 5×7 pixel font with lowercase, accents `áéíóúüñ`, `¿ ¡`, or `font` with a .ttf pixel font).

## Tilesets (autotile)

- Spec with `"tileset": {"tile": 16}` and a canvas of `[2*tile, 3*tile]` in the RPG Maker A2 layout: top-left tile = thumbnail (unused), top-right tile = **inner corners** (each quadrant is the concave corner for that quadrant), bottom 2×2 tiles = an **island** (its corners, edges and centre quadrants are reused).
- Output: `<name>_tileset.png` with the **47 blob tiles**, `<name>_tileset.json` (bitmask per tile + a 256-entry `lookup` from neighbour mask to tile index) and a preview with an autotiled demo map — check it for seams.
- Keep the island centre texture even and small so the repeated quadrants don't show a grid; no `outline` on tilesets; `preview_background` sets the demo map's ground colour.

## Image import

A part can start from a picture: `"image": {"path": "ref.png", "size": [24, 24], "origin": [4, 2], "resample": "box", "quantize": true, "keys": ["0", "7", "6", "5", "c"]}`. It is resized, snapped to the palette (or to `keys`) and alpha-thresholded, then animated like any other part. Use it to turn the user's art or an AI-generated picture into consistent palette pixel art; clean up afterwards with shapes/pixels.

## Engine import notes

All cells in `<name>_sheet.png` are the same size (`meta.cell` in the JSON): one row per animation, in spec order; `frameTags` lists each animation's frames and fps.

**Unity (automatic)**: set `"unity": {"ppu": <game PPU>, "pivot": [0.5, 0.06]}` in the spec (pivot at the feet for characters), then install the importer once per project:
```
python "<skill dir>/scripts/spriteforge.py" install-unity "<UnityProject>"
```
It needs the *2D Sprite* package. From then on, copying the output folder into `Assets/` imports everything: Point filter, no compression, slicing with stable sprite IDs, 9-slice borders, pivot/PPU, one AnimationClip per animation (fps, loop) in `<name>_Animations/` plus an Animator Controller, and the 47 tileset sprites. Menu *Tools → SpriteForge → Reimport SpriteForge Assets* re-runs it.

**Unity (manual)**: Texture Type *Sprite (2D and UI)*, Sprite Mode *Multiple*, Filter Mode *Point*, Compression *None*; Sprite Editor → Slice → *Grid By Cell Size* = `meta.cell`.

**Unity UI**: per-state PNGs → Texture Type *Sprite (2D and UI)*, Mesh Type *Full Rect*, Filter *Point*, Compression *None*. For 9-slice, open the Sprite Editor and type the border from `meta.unity_border_LBRT` in the JSON (L, B, R, T order), then on the `Image` component set Image Type *Sliced*. Button → Transition *Sprite Swap*: Highlighted = hover, Pressed = pressed, Disabled = disabled. Canvas Scaler *Scale With Screen Size* and integer multiples keep pixels crisp.

**Godot 4**: import with Filter *Nearest*; use `AnimatedSprite2D` → SpriteFrames → "Add frames from sprite sheet", with horizontal = max frames and vertical = number of animations. UI: `TextureButton` (normal/hover/pressed/disabled textures); 9-slice with `NinePatchRect` or a `StyleBoxTexture` using `meta.godot_patch_margins`.

The JSON follows Aseprite's "array" export layout, so importers that read Aseprite JSON can usually read it.
