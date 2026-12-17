# SpriteForge for Claude Code

**Pixel-art sprites, animations, game UI and autotile tilesets, up to 256×256, made by Claude — and imported into Unity automatically.**

SpriteForge is a [Claude Code](https://claude.com/claude-code) plugin. Describe what you need — *"a 32px slime enemy with idle and jump"*, *"a fantasy UI kit with a 9-slice panel, a button and six icons"* — and Claude designs it as a small JSON spec, renders it, looks at the result and refines it. Everything runs locally with Python + Pillow: no accounts, no API keys, no credits.

![Hero attack](samples/hero/hero_attack.gif) ![Hero run](samples/hero/hero_run.gif) ![Top-down walk](samples/topdown_hero/topdown_hero_walk_down.gif) ![Slime jump](samples/slime/slime_jump.gif) ![Potion](samples/potion/potion_idle.gif) ![Gem spin, 256px](samples/gem/gem_spin.gif)

## What it can do

Every row links to a picture made by SpriteForge from one of the specs in [`examples/`](plugins/sprite-forge/skills/sprite-forge/examples).

| What | Example |
|---|---|
| Animated characters (side view, top-down, isometric) | [Characters and animation](#characters-and-animation) |
| Colour variants, hit flash and silhouettes | [Variants](#variants) |
| Chibi characters assembled from pieces | [Chibi kit](#chibi-kit) |
| Villages, farms, houses and props | [Environments](#environments) |
| Parallax backgrounds that move | [Backgrounds](#backgrounds) |
| 47-tile autotile tilesets | [Tilesets](#tilesets) |
| Buttons, panels, bars, icons and cursors | [Game UI](#game-ui) |
| Explosions, fire, slashes, hits and dust | [Effects](#effects) |
| A picture turned into pixel art | [Image import](#image-import) |
| Furnished rooms at 16, 32 and 48 px | [Interiors](#interiors-interior) |
| Level packs by day and night, alive | [Scenery](#scenery-terrain-backgrounds-city-props-and-items-scenery) |
| Heroes, enemies and animals drawn by code | [Actors](#characters-enemies-and-animals-actor) |
| A whole UI kit from one spec | [UI kits](#ui-kits-uikit) |
| A Clash Royale style card hand | [Card games](#card-games-cards) |
| Spells in nine elements | [Magic](#magic-vfx-in-every-element-magic) |
| Animator, triggers and hit events in Unity | [Animator and gameplay events](#animator-and-gameplay-events) |
| Hurtboxes, hitboxes and furniture colliders | [Hitboxes](#hurtboxes-hitboxes-and-footprints) |
| Normal maps for URP 2D lights | [Normal maps](#normal-maps-for-2d-lights) |
| Swappable weapons and equipment | [Equipment layers](#equipment-layers) |
| One palette, scale and size rule for the game | [Game style and audit](#one-style-for-the-whole-game) |
| Phone and PC texture settings | [Mobile and PC](#mobile-and-pc) |

## Gallery

### Characters and animation

![Hero attack](samples/hero/hero_attack.gif) ![Hero hurt](samples/hero/hero_hurt.gif) ![Hero death](samples/hero/hero_death.gif) ![Robot walk](samples/robot/robot_walk.gif) ![Isometric mage walking](samples/iso_mage/iso_mage_walk_front.gif) ![Top-down hero walking left](samples/topdown_hero/topdown_hero_walk_left.gif) ![Slime idle](samples/slime/slime_idle.gif)

`humanoid` (idle, walk, run, jump, attack, hurt, death), `robot`, `iso_mage`, `topdown_hero` and `slime`, each from one spec with parts, pivots and eased keyframes.

### Variants

![Hero colour variants, hit flash and silhouette](samples/hero_variants.png)

Team recolours, a white hit flash and a silhouette, frame-aligned with the base sheet (`humanoid`).

### Chibi kit

![Chibi characters built with the kit](samples/kit_lineup.png)

![Knight attack](samples/kit_knight/kit_knight_attack.gif) ![Wizard attack](samples/kit_wizard/kit_wizard_attack.gif) ![Goblin walk](samples/kit_goblin/kit_goblin_walk.gif) ![Skeleton death](samples/kit_skeleton/kit_skeleton_death.gif) ![Bat attack](samples/kit_bat/kit_bat_attack.gif) ![Slime hurt](samples/kit_slime/kit_slime_hurt.gif)

`spriteforge.py kit --preset knight`: 24 classes and enemies, each fully animated.

### Environments

![Village scene built with the material generators and kit characters](samples/village_scene.png)

![Farm scene: houses, pond, fields, fences and props with kit characters and monsters](samples/farm_scene.png)

`env_village`, `env_farm` and `env_props`: houses, roofs, trees, rocks, ponds, fences, crops and barrels from one shared material palette.

### Backgrounds

![Parallax forest background: sky, clouds, mountains, two forest layers and a foreground, with a waterfall and fireflies](samples/background_scene.png)

![Near forest swaying](samples/forest_near/forest_near_breeze.gif) ![Waterfall](samples/waterfall/waterfall_flow.gif) ![Fireflies](samples/firefly/firefly_blink.gif)

`bg_*`: seamless parallax layers with haze, plus slow loops for wind, water and light.

### Tilesets

![47-tile autotile tileset with an autotiled demo map](samples/grass/grass_preview.png)

`tileset_grass`: 47 tiles from a small drawing, a lookup table and a Unity Rule Tile.

### Game UI

![UI kit: button states with a 9-slice test, 9-slice panel, banner with pixel-font text, icon set](samples/ui_overview.png)

![Button sheen](samples/button/button_shine.gif) ![Banner pulse](samples/banner/banner_pulse.gif) ![Health bar with a damage trail](samples/bar/bar_demo_damage.gif) ![Cursor select](samples/cursor/cursor_select.gif)

`ui_button`, `ui_panel`, `ui_bar`, `ui_banner`, `ui_icons` and `ui_cursor`.

### Effects

![VFX: explosion, fire loop, slash, hit spark and dust](samples/vfx_overview.png)

![Explosion](samples/explosion/explosion_explode.gif) ![Fire](samples/fire/fire_burn.gif) ![Slash](samples/slash/slash_slash.gif) ![Hit spark](samples/hit/hit_hit.gif) ![Dust](samples/dust/dust_puff.gif)

`vfx_explosion`, `vfx_fire`, `vfx_slash`, `vfx_hit`, `vfx_dust` and `vfx_particles`.

### Image import

![Orb imported from a picture and animated](samples/orb/orb_float.gif) ![Gem at 256 px](samples/gem/gem_spin.gif)

`imported_orb`: a reference picture turned into palette pixel art, then animated. `gem_256` shows the largest canvas.

### A living city

![A living city at night: buildings built from pieces, windows switching, lamps and traffic lights](samples/scenery_city_night_alive.gif)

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
- **Card games**: a `cards` block draws a Clash Royale style hand: frames per rarity, cost drops, states, an elixir bar and the tap, deploy and shimmer effects.
- **Spell packs in every element**: a `magic` block draws a spinning nova, a flame flare, a light pillar, a vortex, a ground portal and a projectile once, then recolours them into fire, arcane, ice, nature, earth, wind, spirit, blood, void (plus holy, lightning, poison or your own ramps). One-shots build up, peak and dissipate with one Unity clip per element; vortex, portal and projectile have an intro, a seamless loop and an end or impact, chained in Unity, with an additive prefab you spawn by element.
- **Image import**: turn a reference picture (yours or AI-generated) into palette pixel art and animate it.
- **Unity importer**: drop the output into `Assets/` and get sliced sprites, 9-slice borders, pivots, AnimationClips and an Animator Controller automatically.
- **Engine-ready output**: spritesheet PNG + JSON (Aseprite-style frame tags), one PNG per UI state or icon, GIF previews and optional frames; Godot margins included.
- **Professional pixel-art rules built in**: Claude follows a checklist (silhouette, limited palette, hue shifting, a consistent outline rule, no doubles or pillow shading, anticipation, timing with holds, smear frames, follow-through, constant volume, safety margin and a fixed pivot), and `lint` measures what can be measured on every render.
- **Self-review**: every render also produces a zoomed preview that Claude inspects before handing the art over.

## Whole kits from one spec

Six generator blocks draw a complete, consistent kit from a few lines of JSON. No `size` or `parts` needed, and the palette defaults to `forge`. Each block is documented in [`spec-format.md`](plugins/sprite-forge/skills/sprite-forge/references/spec-format.md), and each example below is in [`examples/`](plugins/sprite-forge/skills/sprite-forge/examples).

### Interiors (`interior`)

Walls with trims and baseboards, seamless floors, a room-border autotile and 28 kinds of furniture in a 3/4 top-down view. Designed on a 16 px grid and exported at 16, 32 and 48 px. Unity gets named sprites with bottom pivots and a **Rule Tile** for every floor, wall and border.

```json
{"name": "home", "palette": "forge", "interior": {
  "export_scales": [1, 2, 3],
  "walls":  {"cream": {"pattern": "panel", "ramp": ["n0", "n1", "n2", "n3"], "rows": 2, "variants": 2}},
  "floors": {"oak":   {"pattern": "planks", "ramp": ["d0", "d1", "d2", "d3"], "variants": 2},
             "tiles": {"pattern": "checker", "ramp": ["m1", "m2", "m3", "m4"]}},
  "props":  {"bed": {"kind": "double_bed"}, "bookshelf": {}, "plant": {}, "window": {}, "rug": {}}
}}
```

![Interior room builder: walls, floors, room border autotile and furniture, exported at 16, 32 and 48 px](samples/interior_home.png)

### Scenery: terrain, backgrounds, city, props and items (`scenery`)

- **Terrain**: side-view autotiles in nine themes (spring, summer, autumn, winter, lava, ice, desert, dungeon, industrial, or your own) from one shared layout, with rounded-corner versions, platforms, pillars and a bridge; top-down dirt, sand, water, plateau and stone patches. Every set is a 47-tile autotile with a Rule Tile.
- **Parallax backgrounds**: a dithered sky, darker or tinted background copies of every terrain set, a seamless far tile, skyline layers and a foreground silhouette. Each layer carries its depth, so Unity builds a pixel-snapped parallax prefab.
- **City**: skylines assembled from separately drawn buildings, modular facades (brick, glass, wood, panel, stone, stucco) and street props (lamp, traffic light, sign, bin, hydrant, bench, cone…).
- **27 props**: trees, bushes, rocks, mushrooms, flowers, vines and chains, barrels, crates, torches, chests and more, with pivots at the feet.
- **Alive**: trees and grass sway, vines and chains swing, torches flicker, lamps buzz, traffic lights cycle and night windows switch on and off. Each living prop gets its own looping clip, and the demo scene is also written as a GIF.
- **Item icons**: 18 base shapes (sword, axe, pickaxe, shield, helmet, armor, ring, potion, book, chest, gem, key, bow, staff, scroll, apple, bread, meat) in material tiers that share the exact silhouette, plus coin and gem pickup loops.
- **Day and night**: `night` writes every output again, darker and cooler, with lamps, windows, torches and lava kept bright.

```json
{"name": "town", "palette": "forge", "scenery": {
  "export_scales": [1, 2, 3],
  "side": {"themes": ["spring", "industrial"], "curves": true, "platforms": true,
           "background": [{"name": "bg", "darken": 0.5}], "far": true},
  "sky": {"ramp": ["p1", "p2", "c2", "c3"], "night_ramp": ["ink", "b0", "p0", "p1"]},
  "skyline": {"layers": 3, "pieces": 6},
  "facades": ["brick", "glass"],
  "props": ["pine", "lamp", "traffic_light", "torch", "bench"],
  "items": {"sword": ["wood", "iron", "gold"], "potion": ["red", "blue"]},
  "pickups": ["coin", "gem"],
  "night": true
}}
```

![Scenery kit: terrain themes, background layers, platforms, props and items, by day and by night](samples/scenery_kit.png)

![A living platformer scene: swaying trees, grass and flowers, flickering torches and swinging chains](samples/scenery_meadow_alive.gif)

![Item icons: 18 shapes in material tiers that share one silhouette](samples/item_icons.png)

### Characters, enemies and animals (`actor`)

Humanoids in side view (with mirrored left versions) or 4 / 8 top-down directions, with hair, hats, eight weapons, shield and cape; seven animals (bunny, bird, boar, fox, deer, wolf, bear) with colour variants and a special move; and a mushroom enemy with stun. Each action has its own frame count, with anticipation, smears, hit events and two kinds of death. You get synced shadow, hit-flash and stun-star sheets, projectiles for casters and archers, strips named per action and direction, grids, GIFs and UI portraits.

```json
{"name": "hero8", "actor": {
  "view": "topdown", "directions": 8,
  "hair": "short", "weapon": "sword",
  "actions": {"idle": 6, "walk": 8, "run": 8, "attack": 6, "hurt": 3, "death": 8},
  "shadow": "separate", "naming": "action_Direction"
}}
```

Side view: `"view": "side", "mirror": true`. Enemies and animals: `{"kind": "mushroom"}` or `{"kind": "animal", "species": "wolf"}`. A list of actors makes a whole party in one spec.

![Actors drawn by code: an 8-direction hero, a side-view party, the mushroom enemy, eight animals and UI portraits](samples/actor_kit.png)

### UI kits (`uikit`)

Pill, icon and round buttons in normal, hover, pressed and disabled states; toggles with switch clips, checkboxes and radios; slanted or capsule bars with fills and pre-filled levels; glowing 9-slice frames and panels; gems, shields, winged badges, stars, hearts, LEDs and loading spinners. Everything shares one material and colour system and is drawn at 1x. Unity gets the atlas sliced with a 9-slice border per sprite.

```json
{"name": "scifi_ui", "palette": "forge", "uikit": {
  "materials": ["steel", "dark", "bronze"],
  "colors": ["red", "yellow", "blue", "green"],
  "bars": {"length": 48, "style": "slant", "levels": [100, 75, 50, 25, 0]},
  "spinners": {"list": ["segments", "petals", "dots"]}
}}
```

![UI kit from one spec: button states, icon buttons, toggles, bars, glow frames, panels, gems, badges and spinners](samples/ui_kit.png)

### Card games (`cards`)

Card frames for common, rare, epic and legendary (iridescent) with a portrait window, a name banner and an elixir-cost drop; a card back; selected, disabled and cooldown states; a segmented elixir bar with every level and a fill clip; a tap ripple, a deploy puff and a legendary shimmer. Give it your cards and their portraits and it draws the whole hand.

```json
{"name": "cards_arena", "cards": {
  "cards": [{"name": "Knight", "cost": 3, "rarity": "common", "portrait": "art/knight.png"},
            {"name": "Dragon", "cost": 4, "rarity": "legendary"}],
  "elixir": {"segments": 10}
}}
```

![Card kit: rarity frames, cost drops, card back, states, sample cards and the elixir bar](samples/cards_kit.png)

### Magic VFX in every element (`magic`)

Each spell is drawn once and recoloured into fire, arcane, ice, nature, earth, wind, spirit, blood and void (plus holy, lightning, poison or your own 6-colour ramps), so every element shares timing and silhouette. One-shots (spinning nova, flame flare, light pillar) build up, peak and dissipate in about 16 frames, with one Unity clip per element. Vortex, portal and projectile have an intro, a seamless loop and an end or impact: Unity chains the intro into the loop and builds an additive prefab you spawn by element.

```json
{"name": "spells", "magic": {
  "elements": ["fire", "arcane", "ice", "nature", "earth", "wind", "spirit", "blood", "void"],
  "effects": [
    {"id": "nova", "style": "pinwheel"},
    {"id": "vortex", "style": "vortex"},
    {"id": "bolt", "style": "projectile", "elements": ["holy", "fire", "ice"]}
  ]
}}
```

![Magic VFX from one spec: spinning nova, flame flare, vortex, portal, holy bolt and light pillar, each in every element](samples/magic_vfx.png)

### Two rules for every scene

- **Built from pieces, like a kit.** Scenes and backgrounds are never painted as one flat picture. Each element (a building, a tree, a lamp, a platform end) is drawn on its own with full detail, then the scene is assembled from those pieces. You can reuse and rearrange every piece in the engine, and the finish looks more professional.
- **Alive where it makes sense.** Scenery and objects get subtle, slow loops: swaying plants, flickering lights, blinking windows. `"animate": false` turns it off for a kit or for one prop.

## Ready for Unity games

These are the parts that turn art into something you can play with in Unity. The pictures come from the `humanoid` and `interior_home` examples; rebuild them with `python tools/build_game_samples.py`.

### Animator and gameplay events

![Animator built on import: Speed for idle, walk and run, triggers for jump, attack and hurt, a Dead bool, and events on their exact frames](samples/game/animator_events.png)

A character sheet gets a game Animator: `Speed` blends idle, walk and run; `Jump`, `Attack` and `Hurt` are triggers from Any State; `Dead` plays the death. The gold frames are AnimationEvents placed by SpriteForge (`takeoff`, `strike`, `hit`, `ground`), and `<name>_Character.prefab` raises them through `onEvent`. Events you list for an animation replace its defaults:

```json
"events": {"attack": [{"frame": 2, "name": "strike"}, {"frame": 1, "name": "whoosh"}],
           "walk": [{"frame": 2, "name": "step"}, {"frame": 6, "name": "step"}]}
```

```csharp
var hero = GetComponent<SpriteForgeCharacter>();
hero.Move(body.linearVelocity, 5f);
if (Input.GetButtonDown("Fire1")) hero.Play("attack");
hero.onEvent.AddListener(e => { if (e == "strike") swordSound.Play(); });
```

### Hurtboxes, hitboxes and footprints

![Hurtbox and hitbox on each attack frame, and the footprint collider of a bed](samples/game/hitboxes.gif)

Each frame stores the body (`hurtbox`) and attack frames store what reaches past it (`hitbox`). The prefab's `BoxCollider2D` follows the body and `SpriteForgeHitboxes` calls `onHit` once per target per swing. Floor furniture gets only its base as the physics shape, so a collider blocks the base and not the whole picture.

### Normal maps for 2D lights

![A sprite, its normal map, and the sprite lit by a moving 2D light; the same for a furnished room](samples/game/normal_lighting.gif)

```
python .../spriteforge.py render examples/humanoid.json --normals
```

or `"normal_map": true` in a spec or the game style. The importer plugs `_sheet_normal.png` and `_atlas_normal.png` into the sprites, so URP 2D lights shade the art with volume. Floors and walls stay seamless.

### Equipment layers

![Attack frames: the body, the sword layer, and both together](samples/game/equipment_layers.png)

`"layers": {"sword": ["sword", "smear"]}` moves those parts to their own synced sheet. Unity keeps the layer in step with the body, so you can swap weapons, hats or shields without new body art.

### One style for the whole game

Put a `game_style.json` at the root of your art folder and every spec below it (up to three folders down) uses it: the palette, Pixels Per Unit, outline, scale, colour budget and the cell size per role (`"role": "enemy"` in a spec, or the character block's role).

```json
{"name": "finger-god", "palette": "sweetie16", "unity": {"ppu": 16, "pivot": [0.5, 0.1]}, "outline": "0",
 "max_colors": 12, "sizes": {"player": [32, 32], "enemy": [32, 32], "prop": [16, 16]}}
```

Values in a spec still win; `"style": "path/to/style.json"` picks another file and `"style": false` opts out. Render lint then warns when a sprite breaks the game's rules, and `spriteforge.py audit <folder>` checks a whole folder at once. This is its real output for a folder with an upscaled slime and a gem left at 100 PPU:

```
$ spriteforge.py audit art
3 SpriteForge file(s) in art, style game_style.json
mixed pixel sizes (mixels) in the world: 32 px/unit: 1 file(s), e.g. enemies/slime/slime_sheet.json; 100 px/unit: 1 file(s), e.g. gem/gem_sheet.json
gem/gem_sheet.json: 100 pixels per unit, the game uses 16
enemies/slime/slime_sheet.json: 32 pixels per unit, the game uses 16
```

Mixed pixel sizes between files (mixels), PPU and cell sizes that differ from the style, and colours outside the game palette are all reported; `--strict` exits with status 1 for CI.

### Mobile and PC

```json
{"unity": {"compression": "auto", "max_size": 2048}}
```

In a spec or the game style, this sets ASTC compression on Android and iOS and wraps long animations onto more rows, so no sheet passes the phone limit. Unity's default size cap never shrinks a big sheet. *Tools → SpriteForge → Build Game Sprite Atlases* packs the whole game into Characters, Environment, UI and VFX atlases.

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
/sprite-forge:sprite a cozy house interior kit at 16, 32 and 48 px
/sprite-forge:sprite a night city platformer kit with animated lamps and traffic lights
/sprite-forge:sprite an 8-direction top-down knight with walk, attack and death
/sprite-forge:sprite a sci-fi UI kit with buttons, bars and loading spinners
/sprite-forge:sprite a vortex spell and a projectile in all nine elements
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
- **Characters are ready to play**: sheets with `idle` (or `stand`) and other actions get a game Animator instead: `Speed` moves idle → walk → run, `DirX`/`DirY` pick the facing (one 2D blend tree per action on top-down and isometric sheets), each one-shot action (`Attack`, `Cast`, `Hurt`, `Jump`…) is a trigger from Any State that returns to idle, looping holds (`Stun`, `Block`) are bools, and `Dead` plays the death. Gameplay events land on their exact frame as AnimationEvents: `strike` where the attack reaches furthest, `spawn` where a projectile leaves, `hit` when hurt starts, `ground` on the last death frame, `takeoff` on jumps, plus your own from the spec's `"events"`. `<name>_Character.prefab` puts it together with `SpriteForgeCharacter`: `Move(velocity, maxSpeed)`, `Play("attack")`, `SetHold("stun", true)`, `Die()` and `onEvent` for the events.
- **Normal maps for 2D lights**: `render --normals` (or `"normal_map": true` in a spec or the game style) also writes `<name>_sheet_normal.png` and `<name>_atlas_normal.png`, one normal per art pixel with a soft bevel from the silhouette and relief from the shading; floors and walls stay seamless. The importer sets them as the sprites' `_NormalMap` secondary texture, so URP 2D lights (torches, spells, day and night) light the art in 3D.
- **Mobile ready**: `"unity": {"compression": "auto", "max_size": 2048}` (or the same in the game style) sets ASTC on Android and iOS and wraps long animations onto more rows so no sheet passes the phone limit; big sheets are never shrunk by Unity's default cap. *Tools → SpriteForge → Build Game Sprite Atlases* packs the whole game into Characters, Environment, UI and VFX atlases.
- **Hurtboxes and hitboxes**: every character frame carries a `hurtbox` (the body, steady during attacks) and attack frames a `hitbox` (what reaches past the body, or an area just ahead of it). The prefab gets a `BoxCollider2D` that follows the body and `SpriteForgeHitboxes`, which checks the attack area on those frames and calls `onHit` once per target per swing. Floor furniture in interior atlases gets its footprint as the physics shape, so a collider blocks the base and not the whole picture.
- UI state PNGs get their 9-slice border and Full Rect mesh: set the `Image` to *Sliced* and use *Sprite Swap* on the Button.
- Tilesets are sliced into 47 named tiles (`<name>_tile_<index>_m<mask>`).
- Kit atlases (`<name>_<size>_atlas.png`) are sliced into named sprites with their own pivots and 9-slice borders; with *2D Tilemap Extras* installed, floors, walls, borders and terrain sets also get **Rule Tiles**.
- Living props and skyline layers get a looping AnimationClip each; phased magic sheets chain `<element>_initial` into `<element>_loop`, and `SpriteForgeVFX.Spawn(prefab, position, element)` plays a spell in any element.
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
python tools/build_game_samples.py           # rebuild samples/game/ and print an audit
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
    scripts/sfcards.py                   card-battle kit (rarity frames, cost drops, states, elixir bar, hand VFX)
    scripts/sfgame.py                    game data (animator layout, events, hitboxes, footprints, normal maps)
    references/spec-format.md            spec reference
    examples/                            example specs (also usable as templates)
    unity/SpriteForgeImporter.cs         Unity importer + UI editor tools
    unity/SpriteForgeRuleTiles.cs        Rule Tiles for floors, walls and autotile borders
    unity/Runtime/                       Unity components (bar trail, UI transitions, bob, VFX player, parallax, equipment, hitstop)
    unity/Shaders/                       additive VFX shader, UV-scroll shader for endless layers
samples/                                 rendered examples (used in this README)
tools/build_game_samples.py              pictures for the Unity game features
tests/                                   unit tests + golden image hashes
```

## Español

SpriteForge es un plugin para Claude Code que crea y anima sprites de pixel art, UI de juegos (botones con estados, paneles 9-slice, iconos, texto con acentos) y tilesets con autotile de hasta 256×256, todo en local y sin claves de API. Incluye personajes con rig completo, rotación RotSprite, variantes de color y destello de daño, sombreado con rampas y tramado, conversión de imágenes a pixel art y un importador para Unity que corta los sprites y crea las animaciones.

**Ejemplos**: la tabla [What it can do](#what-it-can-do) enlaza una imagen de cada cosa que hace: personajes animados, variantes, kit chibi, pueblo y granja, fondos en parallax, tilesets, UI, efectos, imagen importada, interiores, escenarios vivos, actores, kits de interfaz, cartas, magia y, en [Ready for Unity games](#ready-for-unity-games), el Animator con eventos, las hitboxes, la luz 2D con normal maps, las capas de equipo, la revisión de estilo y los ajustes para móvil. `python tools/build_game_samples.py` vuelve a generar esas últimas imágenes.

Con una sola especificación también arma kits completos:

- **Interiores**: paredes, pisos, bordes con autotile y 28 muebles, a 16, 32 y 48 px, con Rule Tiles para Unity.
- **Escenarios**: terreno de plataformas en nueve temas, fondos con parallax, cielo, ciudad con edificios hechos por piezas, fachadas, 27 objetos y versión de día y de noche.
- **Escenarios con vida**: árboles y pasto que se mecen, antorchas que parpadean, faroles, semáforos y ventanas que se encienden y apagan.
- **Iconos de ítems**: 18 formas (espada, escudo, poción, gema…) en niveles de material con la misma silueta.
- **Personajes**: humanoides de vista lateral o de 4 y 8 direcciones, enemigos (hongo) y siete animales, con sombras, destello de daño y retratos.
- **Kit de interfaz**: botones con estados, interruptores, barras, marcos 9-slice, insignias y cargadores.
- **Juegos de cartas**: marcos por rareza (común, rara, épica, legendaria), gota de costo, dorso, estados (seleccionada, bloqueada, en espera), barra de elixir y efectos de toque, despliegue y brillo.
- **Efectos mágicos**: cada hechizo en nueve elementos, con inicio, bucle y final encadenados en Unity.
- **Personajes listos para jugar en Unity**: un Animator con quieto, caminar y correr por velocidad, direcciones, ataques y daño desde cualquier estado y muerte, eventos de golpe en el cuadro exacto (`strike`, `spawn`, `hit`, `ground`) y un prefab con `SpriteForgeCharacter` para moverlo y atacar con una línea.
- **Un estilo para todo el juego**: un `game_style.json` con paleta, PPU, contorno, límite de colores y tamaño por rol que todos los sprites usan, y `spriteforge.py audit <carpeta>` para revisar que todo el juego sea coherente.
- **Normal maps para luces 2D**: con `--normals` cada hoja y atlas trae su normal map y Unity lo asigna solo, para que antorchas y hechizos iluminen los sprites con volumen.
- **Listo para móvil**: `compression` y `max_size` en `unity` (o en el estilo del juego) ponen ASTC en Android e iOS y parten las animaciones largas en más filas; un menú arma los atlas del juego (personajes, escenario, UI y VFX).
- **Hitboxes y colliders**: cada cuadro trae la caja del cuerpo y los cuadros de ataque la caja del golpe; el prefab las usa para detectar impactos (`onHit`), y los muebles traen su base como forma física.
- **Capas de equipo**: `"layers"` separa armas, sombreros o escudos en hojas sincronizadas con el cuerpo, para cambiarlos en Unity sin redibujar al personaje.

Dos reglas guían cada escenario: se arma por piezas, cada una con su propio detalle, y donde tiene sentido se anima para que se sienta vivo. Instálalo con `/plugin marketplace add bkgc/SpriteForge-Claude` y `/plugin install sprite-forge@sprite-forge-marketplace`, y pídele a Claude lo que necesites, por ejemplo: *"un slime de 32px con animación idle y salto"*.

## License

[MIT](LICENSE)
