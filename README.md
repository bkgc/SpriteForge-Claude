# SpriteForge for Claude Code

**Pixel-art sprites, animations, game UI and autotile tilesets, up to 256×256, made by Claude — and imported into Unity automatically.**

SpriteForge is a [Claude Code](https://claude.com/claude-code) plugin. Describe what you need — *"a 32px slime enemy with idle and jump"*, *"a fantasy UI kit with a 9-slice panel, a button and six icons"* — and Claude designs it as a small JSON spec, renders it, looks at the result and refines it. Everything runs locally with Python + Pillow: no accounts, no API keys, no credits.

![Hero attack](samples/hero/hero_attack.gif) ![Hero run](samples/hero/hero_run.gif) ![Top-down walk](samples/topdown_hero/topdown_hero_walk_down.gif) ![Slime jump](samples/slime/slime_jump.gif) ![Potion](samples/potion/potion_idle.gif) ![Gem spin, 256px](samples/gem/gem_spin.gif)

![Hero colour variants, hit flash and silhouette](samples/hero_variants.png)

![47-tile autotile tileset with an autotiled demo map](samples/grass/grass_preview.png)

![Interior room builder: walls, floors, room border autotile and furniture, exported at 16, 32 and 48 px](samples/interior_home.png)

![Scenery kit: terrain themes, background layers, platforms, props and items, by day and by night](samples/scenery_kit.png)

![Actors drawn by code: an 8-direction hero, a side-view party, the mushroom enemy, eight animals and UI portraits](samples/actor_kit.png)

![UI kit from one spec: button states, icon buttons, toggles, bars, glow frames, panels, gems, badges and spinners](samples/ui_kit.png)

![Magic VFX from one spec: spinning nova, flame flare, vortex, portal, holy bolt and light pillar, each in every element](samples/magic_vfx.png)

![VFX: explosion, fire loop, slash, hit spark and dust](samples/vfx_overview.png)

![Chibi characters built with the kit](samples/kit_lineup.png)

![Village scene built with the material generators and kit characters](samples/village_scene.png)

![Farm scene: houses, pond, fields, fences and props with kit characters and monsters](samples/farm_scene.png)

![Parallax forest background: sky, clouds, mountains, two forest layers and a foreground, with a waterfall and fireflies](samples/background_scene.png)

![UI kit: button states with a 9-slice test, 9-slice panel, banner with pixel-font text, icon set](samples/ui_overview.png)

## Features

- **Sprites up to 256×256**: draw with shapes or pixel rows, or design small and upscale crisply (`scale`).
- **Animation**: move, rotate and squash & stretch parts, jointed limbs (`parent`), frame-by-frame variants (blinks, poses), easing and opacity, **RotSprite** rotation for clean rotated pixel art, per-frame timing (holds), follow-through delays, smear frames, and derived animations (`flip_x`, `reverse`, `pingpong`).
- **Ready-made rigs**: a humanoid template with idle, walk, run, attack, hurt and death, and a 4-direction top-down character.
- **Variants for games**: palette-swap recolours (enemy tiers, teams), white hit-flash, silhouettes and selection outlines, frame-aligned with the base sheet.
- **Shading tools**: hue-shifted colour ramps, automatic rim lighting and ordered dithering.
- **Game UI done right**: buttons with normal / hover / pressed / disabled states, 9-slice panels and bars with a damage trail, icon sets, animated cursors, sheen and bob micro-animations, drop shadows, bevels, dithered gradients and a built-in pixel font with lowercase and Spanish accents (`¿ ¡ á é ñ …`). UI is drawn at 1x on a 4px grid for a native resolution such as 480×270 (no mixels), and lint checks states, contrast, colour hierarchy, icon sizes, fonts and transition timing.
- **VFX that follow the craft**: explosions, fire loops, slashes, hits, smoke and dust built from organic `blob` shapes, white-hot cores that cool down a hue-shifted ramp, inside-out erosion, dithered fades, ballistic spark particles and fast-in/slow-out timing. Lint checks each of these, and Unity gets an additive pixel shader and a ready-to-spawn prefab per effect.
- **Asset-pack quality characters and environments**: `spriteforge.py kit --preset knight` builds a fully animated chibi character from hand-drawn pieces (24 classes and enemies plus slimes, bats, ghosts, mushrooms and fire spirits), and generator shapes paint trees, foliage, faceted rocks, stone, roofs, whole houses, ponds, fences, crop fields, barrels, wells and grass detail from one shared material palette.
- **Characters built for their genre**: a `character` block (platformer, top-down, isometric, beat 'em up, mobile) checks the animation set, proportions, colour count and timing (players react on frame 0, enemies telegraph), and `layers` exports swappable equipment and shadows as synced sheets that Unity keeps in step with the body.
- **Backgrounds that never fight the gameplay**: seamless parallax layers (`ridge`, `scatter`) with atmospheric haze, slow ambient loops (breeze, water, twinkling stars) and lint for contrast, saturation, seams and busy textures across the whole scene. Unity gets a pixel-snapped parallax prefab per layer, a UV-scroll shader and a Pixel Perfect Camera setup.
- **Autotile tilesets**: 47-tile blob sets from a small RPG Maker A2-style drawing, with a lookup table, a demo-map preview and a Unity Rule Tile.
- **Interior room builder**: walls with trims and baseboards, seamless floors, a room-border autotile and 28 kinds of furniture from one `interior` spec, designed on a 16 px grid and exported at 16, 32 and 48 px with an autotiled demo room. Unity gets named sprites with bottom pivots and Rule Tiles for every floor, wall and border.
- **Scenery kits**: platformer terrain in nine themes (seasons, lava, ice, desert, dungeon, industrial) from one layout, with rounded-corner versions, tinted background layers and a far tile; platforms and bridges; top-down terrain with water and cliffs; sky, skyline parallax layers built from separate buildings and modular facades; 27 props, with trees, lights and signals that move; item icons in material tiers; coin and gem loops; and a night version of everything.
- **Animated actors without drawing**: an `actor` block draws humanoids (hair, hats, eight weapons, shield, cape) in side view or 4 / 8 top-down directions, seven animals with variants and a special move, and a mushroom enemy with stun. Each action has its own frame count, with anticipation, smears, hit events and two kinds of death. You get synced shadow, hit-flash and stun-star sheets, projectiles for casters and archers, strips named per action and direction, grids, GIFs and UI portraits.
- **Whole UI kits from one spec**: a `uikit` block draws pill, icon and round buttons in four states, toggles with switch clips, checkboxes, slanted or capsule bars with fills and levels, glowing 9-slice frames, panels, gems, shields and winged badges, stars, hearts, LEDs and loading spinners, all in one material and colour system. Unity gets the atlas sliced with a 9-slice border per sprite.
- **Spell packs in every element**: a `magic` block draws a spinning nova, a flame flare, a light pillar, a vortex, a ground portal and a projectile once, then recolours them into fire, arcane, ice, nature, earth, wind, spirit, blood, void (plus holy, lightning, poison or your own ramps). One-shots build up, peak and dissipate with one Unity clip per element; vortex, portal and projectile have an intro, a seamless loop and an end or impact, chained in Unity, with an additive prefab you spawn by element.
- **Image import**: turn a reference picture (yours or AI-generated) into palette pixel art and animate it.
- **Unity importer**: drop the output into `Assets/` and get sliced sprites, 9-slice borders, pivots, AnimationClips and an Animator Controller automatically.
- **Engine-ready output**: spritesheet PNG + JSON (Aseprite-style frame tags), one PNG per UI state or icon, GIF previews and optional frames; Godot margins included.
- **Professional pixel-art rules built in**: Claude follows a checklist (silhouette, limited palette, hue shifting, a consistent outline rule, no doubles or pillow shading, anticipation, timing with holds, smear frames, follow-through, constant volume, safety margin and a fixed pivot), and `lint` measures what can be measured on every render.
- **Self-review**: every render also produces a zoomed preview that Claude inspects before handing the art over.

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
/sprite-forge:sprite a 32px knight from the humanoid rig with red and green team variants and a hit flash
/sprite-forge:sprite a 16px sand-and-water autotile tileset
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

Install the importer once per project (it needs the *2D Sprite* package, included in the 2D templates):

```
python plugins/sprite-forge/skills/sprite-forge/scripts/spriteforge.py install-unity "C:/path/to/MyUnityProject"
```

or copy [`SpriteForgeImporter.cs`](plugins/sprite-forge/skills/sprite-forge/unity/SpriteForgeImporter.cs) into any `Editor` folder. Then copy SpriteForge output folders into `Assets/`:

- `<name>_sheet.png` is sliced into sprites (stable IDs, so references survive re-renders), with Point filter, no compression, pivot and Pixels Per Unit from the spec's `"unity"` block.
- Each animation becomes an AnimationClip (fps, loop) in `<name>_Animations/`, plus an Animator Controller with one state per clip.
- UI state PNGs get their 9-slice border and Full Rect mesh: set the `Image` to *Sliced* and use *Sprite Swap* on the Button.
- Tilesets are sliced into 47 named tiles (`<name>_tile_<index>_m<mask>`).
- VFX specs get `<name>_VFX.prefab` (additive material for light/fire/magic, GroundFX/VFX sorting layer, a player that plays once and cleans up); *Tools → SpriteForge → VFX* creates pixel spark particle systems.
- Background specs get `<name>_BG.prefab` (pixel-snapped parallax, endless repeat, sorted by depth); *Tools → SpriteForge → Backgrounds* sets up a Pixel Perfect Camera and ambient particles, and *Tools → SpriteForge → Create Sorting Layers* adds Background < GroundFX < Characters < VFX < Foreground.
- UI: *Tools → SpriteForge → UI → Setup Pixel-Perfect Canvas* (480×270 and other presets) configures the Canvas Scaler + Pixel Perfect, and *Create Sprite Atlas From Selected Folder* packs your UI with Point filtering and no compression. Runtime components: `SpriteForgeBar` (health bar with damage trail), `SpriteForgeUITransition` (snappy pixel-stepped open/close) and `SpriteForgeBob` (1px bob/blink for cursors and notifications).
- *Tools → SpriteForge → Reimport SpriteForge Assets* re-runs the import.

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

- This is not an image-generation model: Claude draws with shapes and pixels, so it shines at stylised sprites, items, creatures, UI and tiles, less so at highly detailed illustration (image import helps there).
- Rule Tiles need Unity's *2D Tilemap Extras* package (included in the 2D templates); without it the sprites still import and the console says what to install.

## Development

```
python -m pip install -r requirements-dev.txt
python tests/test_spriteforge.py            # unit tests + golden images
python tests/test_spriteforge.py --update   # after an intended visual change
```

CI runs the same tests with the Pillow version pinned in `requirements-dev.txt`, because golden hashes depend on Pillow's rasteriser.

## Repository layout

```
.claude-plugin/marketplace.json          marketplace entry
plugins/sprite-forge/
  .claude-plugin/plugin.json             plugin manifest
  commands/sprite.md                     /sprite-forge:sprite
  skills/sprite-forge/
    SKILL.md                             instructions Claude follows
    scripts/spriteforge.py               the renderer
    scripts/sfinterior.py                interior room builder (walls, floors, border autotile, furniture)
    scripts/sfscene.py                   scenery kits (terrain themes, backgrounds, facades, props, items, night)
    scripts/sfactor.py                   procedural actors (humanoids in 1/4/8 directions, animals, mushroom enemy)
    scripts/sfui.py                      UI kits (buttons, toggles, bars, frames, badges, spinners)
    scripts/sfmagic.py                   magic VFX per element (one-shot spells, phased spells, projectiles, beams)
    references/spec-format.md            spec reference
    examples/                            example specs (also usable as templates)
    unity/SpriteForgeImporter.cs         Unity importer + UI editor tools
    unity/SpriteForgeRuleTiles.cs        Rule Tiles for floors, walls and autotile borders
    unity/Runtime/                       Unity components (bar trail, UI transitions, bob, VFX player, parallax, equipment, hitstop)
    unity/Shaders/                       additive VFX shader, UV-scroll shader for endless layers
samples/                                 rendered examples (used in this README)
tests/                                   unit tests + golden image hashes
```

## Español

SpriteForge es un plugin para Claude Code que crea y anima sprites de pixel art, UI de juegos (botones con estados, paneles 9-slice, iconos, texto con acentos) y tilesets con autotile de hasta 256×256, todo en local y sin claves de API. Incluye personajes con rig completo, rotación RotSprite, variantes de color y destello de daño, sombreado con rampas y tramado, conversión de imágenes a pixel art y un importador para Unity que corta los sprites y crea las animaciones. Instálalo con `/plugin marketplace add bkgc/SpriteForge-Claude` y `/plugin install sprite-forge@sprite-forge-marketplace`, y pídele a Claude lo que necesites, por ejemplo: *"un slime de 32px con animación idle y salto"*.

## License

[MIT](LICENSE)
