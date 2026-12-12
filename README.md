# SpriteForge for Claude Code

**Pixel-art sprites, animations and game UI, up to 256×256, made by Claude.**

SpriteForge is a [Claude Code](https://claude.com/claude-code) plugin. Describe what you need — *"a 32px slime enemy with idle and jump"*, *"a fantasy UI kit with a 9-slice panel, a button and six icons"* — and Claude designs it as a small JSON spec, renders it, looks at the result and refines it. Everything runs locally with Python + Pillow: no accounts, no API keys, no credits.

![Robot walk](samples/robot/robot_walk.gif) ![Slime jump](samples/slime/slime_jump.gif) ![Gem spin, 256px](samples/gem/gem_spin.gif)

![UI kit: button states with a 9-slice test, 9-slice panel, banner with pixel-font text, icon set](samples/ui_overview.png)

## Features

- **Sprites up to 256×256**: draw with shapes or pixel rows, or design small and upscale crisply (`scale`).
- **Animation**: move, rotate and squash & stretch parts, jointed limbs (`parent`), frame-by-frame variants (blinks, poses), easing and opacity.
- **Game UI**: buttons with normal / hover / pressed / disabled states, 9-slice panels and frames, icon sets, banners, bevels, banded gradients and a built-in 5×7 pixel font.
- **Engine-ready output**: spritesheet PNG with uniform cells + JSON (Aseprite-style frame tags), one PNG per UI state or icon, GIF previews, optional individual frames, and 9-slice borders for Unity and Godot.
- **Self-review**: every render also produces a zoomed preview that Claude inspects before handing the art over.
- Built-in palettes: `sweetie16` and `pico8`, or your own.

## Requirements

- Claude Code
- Python 3.9+ with Pillow: `python -m pip install pillow`

## Install

Inside Claude Code:

```
/plugin marketplace add bkgc/SpriteForge-Claude
/plugin install sprite-forge@sprite-forge-marketplace
```

Or from a terminal:

```
claude plugin marketplace add bkgc/SpriteForge-Claude
claude plugin install sprite-forge@sprite-forge-marketplace
```

Start a new session after installing.

## Usage

Ask in plain language, or use the command:

```
/sprite-forge:sprite a 48px robot with idle and walk cycles
/sprite-forge:sprite a sci-fi button (normal, hover, pressed, disabled) that can be 9-sliced
/sprite-forge:sprite six 16px inventory icons: sword, shield, potion, key, scroll, gem
```

Output for a sprite named `button`:

| File | What it is |
|---|---|
| `button_sheet.png` / `.json` | atlas: one row per animation, uniform cells; frame tags, fps, 9-slice borders |
| `button_normal.png`, `button_hover.png`, … | one PNG per single-frame animation (UI states, icons) |
| `<name>_<anim>.gif` | animated preview of each multi-frame animation |
| `button_preview.png` | zoomed contact sheet (+ 9-slice stretch test) |
| `frames/` | one PNG per frame, with `--frames` |

### Using the results in Unity

1. Copy the PNGs into `Assets/`. Texture Type *Sprite (2D and UI)*, Filter Mode *Point (no filter)*, Compression *None*.
2. Spritesheets: Sprite Mode *Multiple* → Sprite Editor → Slice → *Grid By Cell Size* with the cell size from the JSON (`meta.cell`).
3. 9-slice: type `meta.unity_border_LBRT` into the Sprite Editor border fields, then use Image Type *Sliced*.
4. Buttons: Transition *Sprite Swap* with the hover / pressed / disabled PNGs.

Godot 4: import with Filter *Nearest*; use `AnimatedSprite2D`, `TextureButton` and `NinePatchRect` (`meta.godot_patch_margins`).

## Using the renderer without Claude

```
python plugins/sprite-forge/skills/sprite-forge/scripts/spriteforge.py template my_sprite.json
python plugins/sprite-forge/skills/sprite-forge/scripts/spriteforge.py render my_sprite.json --frames
python plugins/sprite-forge/skills/sprite-forge/scripts/spriteforge.py render ui/*.json --out out/ui
python plugins/sprite-forge/skills/sprite-forge/scripts/spriteforge.py palettes
```

The spec format is documented in [`spec-format.md`](plugins/sprite-forge/skills/sprite-forge/references/spec-format.md), with examples in [`examples/`](plugins/sprite-forge/skills/sprite-forge/examples).

## Limitations

- This is not an image-generation model: Claude draws with shapes and pixels, so it shines at stylised sprites, items, creatures and UI, less so at highly detailed illustration.
- Large rotations (over ~35°) of pixel art get jaggy because rotation uses nearest-neighbour sampling.
- The built-in font is uppercase-only; use `font` with a `.ttf` pixel font for anything else.

## Repository layout

```
.claude-plugin/marketplace.json          marketplace entry
plugins/sprite-forge/
  .claude-plugin/plugin.json             plugin manifest
  commands/sprite.md                     /sprite-forge:sprite
  skills/sprite-forge/
    SKILL.md                             instructions Claude follows
    scripts/spriteforge.py               the renderer
    references/spec-format.md            spec reference
    examples/                            example specs
samples/                                 rendered examples (used in this README)
```

## Español

SpriteForge es un plugin para Claude Code que crea y anima sprites de pixel art y UI de juegos (botones con estados, paneles 9-slice, iconos, banners) de hasta 256×256, todo en local y sin claves de API. Instálalo con `/plugin marketplace add bkgc/SpriteForge-Claude` y `/plugin install sprite-forge@sprite-forge-marketplace`, y pídele a Claude lo que necesites, por ejemplo: *"un slime de 32px con animación idle y salto"*.

## License

[MIT](LICENSE)
