---
name: sprite-forge
description: Create pixel-art game sprites and game UI up to 256x256 and animate them, locally and for free. Covers characters, enemies, items, props and effects (idle, walk, jump, attack, spin...) and UI (buttons with normal/hover/pressed/disabled states, 9-slice panels and frames, icons, banners, bars, pixel-font labels). Exports spritesheet PNG + JSON, per-state PNGs, GIFs and frames ready for Unity, Godot or any engine. Use when the user asks to make, draw, design or animate a sprite, character, icon, button, panel, HUD or other 2D game art.
---

# SpriteForge

You design the sprite or UI element as a JSON **spec** (parts made of shapes and/or pixel rows, plus animation tracks), and `scripts/spriteforge.py` (in this skill's base directory) renders it with Pillow. Nothing leaves the machine and no account or API key is needed.

Hard limit: final sprite size (`size` × `scale`) is at most **256×256**.

## Workflow

1. **Clarify briefly** (only what is missing): subject, size (16/32/48/64/128/256), view (side / top-down / 3/4 front), animations wanted, palette or style. If the user gave enough, pick sensible defaults and go.
2. **Write the spec** to `<project>/sprites/<name>.json` (or the folder the user names). Read `references/spec-format.md` the first time in a session; copy patterns from `examples/`:
   - `slime.json`: squash & stretch + blink
   - `robot.json`: jointed limbs with `parent` + walk cycle
   - `gem_256.json`: 64px design upscaled to 256 with `scale`
   - `ui_button.json`: 9-slice button with normal/hover/pressed/disabled states
   - `ui_panel.json`: 9-slice window/panel
   - `ui_icons.json`: an icon set (one PNG per icon) from one spec
   - `ui_banner.json`: gradient banner with pixel-font text and a small animation
3. **Render**:
   ```
   python "<skill dir>/scripts/spriteforge.py" render sprites/<name>.json --out sprites/<name>
   ```
   Add `--frames` for one PNG per frame. Several specs can be rendered at once (a whole UI kit): `render sprites/ui/*.json --out sprites/ui`. On `SPEC ERROR`, fix the spec and rerun.
4. **Look at it**: open `<name>_preview.png` with the Read tool and critique it honestly: silhouette readable? proportions? outline clean? animation arcs and timing believable? pixels stray after rotation? Fix and re-render. Usually 1–3 passes.
5. **Deliver**: list the output files and give engine import notes (below). Show the preview or GIF to the user.

If Pillow is missing: `python -m pip install pillow`.

## Pixel-art quality rules

- **Design small, then scale.** For 128–256px output, design at 32–64px and set `scale` 2–8. True 256px detail drawn shape-by-shape is slow and looks less "pixel-art"; only do it when the user wants high-res.
- **Limited palette** (8–16 colours). Default `sweetie16`; `pico8` also built in (`python spriteforge.py palettes`). Add custom keys as needed.
- **Light from top-left**: a lighter shape on the upper-left of each volume, a darker one lower-right; one small white highlight sells it.
- **1px dark outline** via `"outline": {"color": "0"}`; opt out per part (`"outline": false`) for shadows, glows, particles.
- **Strong silhouette** first, details last. Avoid single stray pixels and 1px lines that wobble.
- Ground shadow: semi-transparent ellipse (`#00000050`) as the first part, `outline: false`.

## Animation rules

- Typical: idle 4–6 frames @ 6–8 fps; walk/run 6–8 @ 10–12; jump 6–8 @ 12; attack 4–6 @ 12–15; pickup/spin 6–8 @ 10–12.
- Use **squash & stretch** (`sx`/`sy` around a pivot at the feet), **anticipation** (squash before a jump), **overshoot** and **follow-through**.
- Looping anims: keyframes interpolate and wrap automatically when `loop` is true (default) — don't repeat the first pose at the end.
- Jointed characters: put the pivot at the joint (shoulder, hip) and use `parent` so limbs follow the body. Keep rotations moderate (≤35°): nearest-neighbour rotation of pixel art gets jaggy at large angles. For stylised frame-by-frame poses use `variants` + a `variant` track instead.
- Prefer integer offsets for `x`/`y` so pixels stay crisp.

## UI rules (buttons, panels, icons, HUD)

- **One spec per element; one single-frame animation per state.** Draw each state as a `variant` and add `"normal"`, `"hover"`, `"pressed"`, `"disabled"` (and `"selected"` if needed) animations with `"frames": 1` → you get `button_normal.png`, `button_hover.png`... ready for sprite swapping.
- **State language**: hover = one step lighter; pressed = darker, bevel `inset: true`, content moved down 1–2px (drop the bottom lip); disabled = greys from the palette, no highlight.
- **9-slice anything that stretches** (buttons, panels, bars, tooltips, dialogue boxes): set `"nine_slice": [left, top, right, bottom]` so corners and the bevel stay inside the borders and the centre is a flat colour or a pattern that survives stretching. Check the magenta guides and the stretched test in the preview.
- **Don't bake localisable text into stretchable backgrounds.** Leave labels to the engine (TextMeshPro / Godot Label with a pixel font). Bake text only into fixed art: logos, titles, banners, badges, numbers on icons.
- **A kit must look like one family**: same palette, outline, corner radius, bevel size and light direction across every element. Write all of a kit's specs before rendering, then render them together.
- **Icons**: 16×16 or 24×24 design (scale 2–4), a readable silhouette, 1px outline, one highlight; put a whole set in one spec as variants.
- **Bars** (health/XP): make the frame (9-slice) and the fill as separate sprites so the engine can scale the fill (Image Type *Filled* in Unity, TextureProgressBar in Godot).
- UI shapes: `bevel` (raised or inset box), `gradient` (banded, optionally rounded), `text` (built-in 5×7 pixel font, or `font` with a .ttf pixel font).

## Engine import notes

All cells in `<name>_sheet.png` are the same size (`meta.cell` in the JSON): one row per animation, in spec order; `frameTags` lists each animation's frames and fps.

**Unity**: copy the PNG into `Assets/`. Inspector → Texture Type *Sprite (2D and UI)*, Sprite Mode *Multiple*, Pixels Per Unit = cell width (or your game's PPU), Filter Mode *Point (no filter)*, Compression *None* → Apply. Sprite Editor → Slice → *Grid By Cell Size* = cell w×h → Apply. Select one row's sprites and drag them into the Scene to create an AnimationClip, then set the sample rate to the animation's fps.

**Unity UI**: per-state PNGs → Texture Type *Sprite (2D and UI)*, Mesh Type *Full Rect*, Filter *Point*, Compression *None*. For 9-slice, open the Sprite Editor and type the border from `meta.unity_border_LBRT` in the JSON (L, B, R, T order), then on the `Image` component set Image Type *Sliced*. Button → Transition *Sprite Swap*: Highlighted = hover, Pressed = pressed, Disabled = disabled. Canvas Scaler *Scale With Screen Size* and integer multiples keep pixels crisp.

**Godot 4**: import with Filter *Nearest*; use `AnimatedSprite2D` → SpriteFrames → "Add frames from sprite sheet", with horizontal = max frames and vertical = number of animations. UI: `TextureButton` (normal/hover/pressed/disabled textures); 9-slice with `NinePatchRect` or a `StyleBoxTexture` using `meta.godot_patch_margins`.

The JSON follows Aseprite's "array" export layout, so importers that read Aseprite JSON can usually read it.
