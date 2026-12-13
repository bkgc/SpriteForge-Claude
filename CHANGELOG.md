# Changelog

## Unreleased
- **Interior room builder** (`"interior"` spec block, `scripts/sfinterior.py`): walls (8 patterns, top trim, baseboard, 1-4 tiles tall, variants), seamless floors (9 patterns), a room border / ceiling 47-tile autotile and 28 furniture and decor kinds in a 3/4 top-down view with one outline colour and shared ramps. Designed on a 16 px grid and exported at every size in `export_scales` (16, 32, 48 px by default) as a named-sprite atlas, a border tileset and an autotiled demo room. New example `interior_home.json`.
- **Unity Rule Tiles**: atlases and tilesets carry `meta.rule_tiles`; the new `SpriteForgeRuleTiles.cs` builds Rule Tile assets (floors random among variants, walls by row, borders by blob mask) when *2D Tilemap Extras* is installed. The importer slices `<name>_atlas.png` with per-sprite pivots.
- **Scenery generator** (`"scenery"` spec block, `scripts/sfscene.py`): side-view terrain autotiles in nine themes (spring, summer, autumn, winter, lava, ice, desert, dungeon, industrial, or custom ones built on a base) from one shared layout, with optional rounded corners; darker or tinted background-layer copies and a seamless far tile per theme; platforms, pillars and a bridge; top-down dirt, sand, water, plateau and stone patches over grass; a dithered sky, skyline parallax layers with a composite and a foreground silhouette; modular facades; 27 props; item icons from 18 base shapes in 18 material tiers; coin and gem pickup loops; and a night version of everything with lights kept bright. New examples `scenery_platformer.json` and `scenery_city.json`.
- **Actor generator** (`"actor"` spec block, `scripts/sfactor.py`): humanoids in side view (with mirrored left versions) or 4 / 8 top-down directions, with hair, hats, eight weapons, shield and cape; seven animals (bunny, bird, boar, fox, deer, wolf, bear) with colour variants and a special move; and a mushroom enemy with stun and a stun attack. Actions take their own frame counts and names; motions include walk, run, jump, attacks with smears, combo, cast and shoot with a projectile, hurt, stun, dash, block, cheer, a disintegrating death and a fall-and-lie death. Outputs synced shadow, hit-flash and stun-star sheets, hit and spawn events, strips named `Name-Action` or `Action_Direction` with shadow strips, one grid per action, GIFs and UI portraits. New examples `actor_topdown_hero.json`, `actor_side_party.json`, `actor_mushroom.json` and `actor_animals.json`.
- **UI kit generator** (`"uikit"` spec block, `scripts/sfui.py`): pill buttons in normal, hover, pressed and disabled states, icon buttons, round buttons, toggles with turn-on and turn-off clips, checkboxes and radios, slanted or capsule bars with fill pieces and pre-filled levels, glowing 9-slice frames, panels, gems, shields, winged badges, stars, hearts, LEDs and three loading spinners, from one material and colour system. Outputs a named-sprite atlas with a 9-slice border per sprite, one PNG per piece, animated sheets and a preview with stretch tests. New example `uikit_scifi.json`.
- The Unity importer applies a per-sprite `border` from atlas JSON as the sprite's 9-slice border.
- **Scenes from pieces, and alive**: skyline layers are assembled from separately drawn, detailed buildings (lit edge, shaded side, cornice, floor ledges, roof kit) that are also exported one by one in the atlas. Trees, bushes, grass, flowers and mushrooms sway, vines and chains swing, torches flicker, lamps buzz, traffic lights cycle and the night skyline switches windows; each living prop gets its own looping sheet and the side demo is also written as a GIF. `animate: false` turns it off.
- Whole-sheet generator specs (`interior`, `scenery`, `actor`, `uikit`) need no `size` or `parts` and default to the `forge` palette.

## 0.3.0
- **Unity importer** (`unity/SpriteForgeImporter.cs`, `spriteforge.py install-unity <project>`): Point filter, no compression, slicing with stable sprite IDs, 9-slice borders, pivot and PPU from the spec, AnimationClips per animation plus an Animator Controller, sliced tilesets.
- **RotSprite** rotation (default) for clean rotated pixel art; `"rotation": "nearest"` keeps the old behaviour.
- **Variants**: `recolors` (palette swaps) and `effects` (`flash`, `silhouette`, `outline_only`) exported as extra sheets.
- **Shading**: hue-shifted `$ramps` in the palette, per-shape `shade` rim lighting, `dither` patterns, dithered gradients.
- **Font**: lowercase, Spanish/European accents, `¿ ¡` and more symbols.
- **Animations**: `from` + `flip_x` / `reverse` / `pingpong`; full humanoid rig template and a 4-direction top-down example.
- **Tilesets**: 47-tile blob autotile from an RPG Maker A2-style source, with lookup table and demo-map preview.
- **Image import**: turn a PNG into palette pixel art inside a part.
- `template <kind>` copies any example; `ramp` prints a hue-shifted ramp.
- Fixed gaps in rounded rectangles with odd widths (own rasteriser instead of Pillow's).
- Tests: unit tests and golden-image regression for every example, run in CI with a pinned Pillow.
- **Pixel-art quality rules** built into the skill (silhouette, palette, hue shifting, outline rule, doubles/jaggies, pillow shading/banding, dithering, proportions, layers, margin, pivot, anticipation, timing, squash & stretch, smears, sub-pixel, follow-through, volume, Unity grid/filter/compression/PPU).
- `lint` (also returned by `render`): flags pure black/white, more than 16 colours, art cut at the edges, volume changes, floating feet, a pivot away from the feet, uniform timing on attacks/jumps, stray pixels, outline doubles, dithering on small sprites, a missing PPU.
- Per-frame `durations` (holds) in the sheet JSON, GIFs and Unity clips; `delay` on tracks for follow-through; `smear` shape; sel-out outlines; safety `margin`; `unity.ppu` in design pixels.
- Examples updated to pass lint: the hero has a scarf with follow-through, attack holds and a smear frame; the slime has a timed jump and a sel-out outline.
- **UI rules** built into the skill: no mixels (UI at scale 1, integer canvas scaling), base resolutions (320x180 / 480x270 / 640x360 and portrait), 4/8 px grid, 9-slice, contrast via outline or drop shadow, pixel fonts at native size, icon grids, colour hierarchy, button states, bars with damage trail, 4-8 frame transitions, sheen and bob micro-animations, living cursors, Unity Canvas/9-slice/Sprite Atlas setup.
- UI lint checks (for specs with a `ui` block) plus a kit check for UI specs rendered with different scales.
- `drop_shadow`, `sheen` animations, `ui` block (`reference_resolution`, `grid`, `role`); clips of UI specs drive `UnityEngine.UI.Image`.
- Unity: *Setup Pixel-Perfect Canvas* presets, *Create Sprite Atlas From Selected Folder*, and runtime components `SpriteForgeBar` (damage trail), `SpriteForgeUITransition` (pixel-stepped open/close) and `SpriteForgeBob` (1px bob/blink), installed by `install-unity`.
- UI examples now render at scale 1; new `ui_bar`, `ui_bar_fill` and `ui_cursor` examples, a button sheen and a panel drop shadow.
- **VFX rules** built into the skill: organic shapes, no outline on energy, clusters not noise, hollow centres, white-hot cores, extreme hue shifting, dithered transparency, fast-in/slow-out, no anticipation on impacts, erosion, S-flow seamless loops, secondary particles, additive blending, sprite + engine particles, sorting layers.
- VFX tools: `blob` shape, `particles` (ballistic sparks/debris/embers, looping with `wrap`), `cool` track with per-part `ramp`, `erode` (inside-out clustered dissolve), `fade` (dithered transparency), `vfx` block and VFX lint checks.
- Unity: `SpriteForge/Additive` shader, an automatic `<name>_VFX.prefab` per VFX spec (material, sorting layer, `SpriteForgeVFX` player), *Create Sorting Layers* and *Create Pixel Spark Particles* menus.
- New examples: explosion, fire loop, slash, hit spark, dust puff and spark sprites.
- **Background rules** built into the skill: low contrast/saturation behind the action, atmospheric perspective, 3-5 parallax layers, no outlines, seamless loops, calm detail density, tile variants, one light source, slow ambient loops (150-300 ms), ambient particles kept separate, pixel-perfect camera, pixel-snapped parallax, Repeat + UV scroll.
- Background tools: seamless `ridge` (mountains, tree lines with `sway`, cloud banks) and `scatter` (twinkling stars) shapes, `background` block with `haze`, background lint and scene checks across layers, `tileset.variants`.
- Unity: `<name>_BG.prefab` per background spec with `SpriteForgeParallax`, `SpriteForge/ScrollUV` shader, Repeat wrap for seamless layers, *Setup Pixel Perfect Camera*, *Create Ambient Particles* and ordered *Create Sorting Layers* (Background ... Foreground) menus.
- **Bigger kit and farm/village generators**: 13 more classes and enemies (elf, dwarf, paladin, cleric, monk, witch, ninja, pirate, farmer, ranger, necromancer, reaper, demon), 5 monsters with their own animations (slime, bat, ghost, mushroom, wisp), new heads/hats/bodies/weapons; `water`, `fence`, `crops`, `building` and `prop` generators; `env_farm` example; lint `strike_frame`, `max_colors` and creature bodies.
- **Asset-pack quality tools**: a hand-drawn chibi character kit (`kit` command: 11 presets, 9 heads, 4 tops, 6 bodies, 6 weapons, 2 shields, recolourable slots, full animation set) and material generators (`ground`, `foliage`, `tree`, `rock`, `masonry`, `decor`, `window`, `door`) with the `forge` material palette; per-part `self_outline`; style rules for pack-quality art in SKILL.md; `env_props`, `env_village` and `kit_*` examples.
- **Character rules by genre** built into the skill: `character` block (platformer, topdown, isometric, brawler, mobile; player/enemy/npc) with lint for the animation set per genre, 6-12 colours, chibi head size, instant player response vs telegraphed enemy attacks, delayed follow-through, sub-pixel idle, top-down head bob, isometric views and shadow, brawler size/combo/hitstop, mobile 2-4 frame loops and squash & stretch.
- `shade` track (sub-pixel breathing: shift pixels one ramp step) and `layers` (export equipment and shadow parts as synced sheets; the base sheet leaves them out).
- Unity: `SpriteForgeEquipment` (layer sheet follows the body's frames, swap gear by swapping sprites), `SpriteForgeHitstop`, *Add Layer Sheet To Selected Character* menu; layer sheets get no controller of their own.
- The hero example now has a 3-phase jump, an attack that strikes within 90 ms, sub-pixel breathing and its sword on a separate layer; new `iso_mage` isometric example with front/back views and a shadow layer.
- New examples: a 6-layer forest parallax scene with a breeze loop, a waterfall loop and a firefly sprite; the grass tileset now has 3 variants.

## 0.2.0
- Game UI: `bevel`, `gradient` and `text` (built-in 5x7 pixel font or a .ttf pixel font) shapes.
- 9-slice support (`nine_slice`) with Unity/Godot border metadata and a stretched preview with guides.
- Single-frame animations export one PNG each (button states, icon sets).
- Render several specs at once (UI kits).
- UI examples: button, panel, icon set, banner.

## 0.1.0
- First version: JSON spec → pixel-art sprites and animations up to 256x256 (spritesheet PNG + JSON, GIFs, frames, preview).
