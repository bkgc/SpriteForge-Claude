---
name: sprite-forge
description: Create asset-pack quality pixel art (chibi RPG characters from a hand-drawn kit, trees, rocks, stone, roofs, villages) and pixel-art game sprites, game UI, VFX (explosions, fire, magic, slashes, impacts, smoke, dust), parallax backgrounds and autotile tilesets (sprites/tiles up to 256x256) and animate them, locally and for free. Covers characters with full rigs (idle, walk, run, attack, hurt, death), 4-direction top-down sprites, enemies with colour variants and hit-flash, items, props, effects, UI (buttons with states, 9-slice panels, icons, banners, pixel-font text with Spanish accents), 47-tile blob tilesets, and converting a reference image to palette pixel art. Exports spritesheets + JSON, per-state PNGs, GIFs, and auto-imports into Unity (slicing, 9-slice, AnimationClips, Animator). Use when the user asks to make, draw, design or animate any 2D game art.
---

# SpriteForge

You design the sprite or UI element as a JSON **spec** (parts made of shapes and/or pixel rows, plus animation tracks), and `scripts/spriteforge.py` (in this skill's base directory) renders it with Pillow. Nothing leaves the machine and no account or API key is needed.

Hard limit: final sprite size (`size` × `scale`) is at most **256×256** (for tilesets: one tile).

## Workflow

1. **Clarify briefly** (only what is missing): subject, size (16/32/48/64/128/256), view (side / top-down / 3/4 front), animations wanted, palette or style. If the user gave enough, pick sensible defaults and go.
2. **Write the spec** to `<project>/sprites/<name>.json` (or the folder the user names). Read `references/spec-format.md` the first time in a session; copy patterns from `examples/`:
   - `slime.json`: squash & stretch with volume kept, blink, timed jump, sel-out outline
   - `robot.json`: jointed limbs with `parent` + walk cycle
   - `gem_256.json`: 64px design upscaled to 256 with `scale`
   - `ui_button.json`: 9-slice button with normal/hover/pressed/disabled states and a sheen animation
   - `ui_bar.json` + `ui_bar_fill.json`: 9-slice bar frame with a drop shadow, fills (hp/mp/xp) and a damage trail demo
   - `ui_cursor.json`: selector arrow with a looping 1px bob and a select pop
   - `ui_panel.json`: muted 9-slice window/panel with a drop shadow
   - `ui_icons.json`: an icon set (one PNG per icon) from one spec
   - `ui_banner.json`: dithered gradient banner with pixel-font text (`¡Victoria!`)
   - `humanoid.json`: **full character rig** (idle, walk, walk_left via `flip_x`, run, attack with holds and a smear frame, hurt, death), with a scarf that has follow-through, a safety `margin`, `recolors`, `effects` and a `unity` pivot. Start every side-view character from this (`template humanoid`)
   - `topdown_hero.json`: 4-direction top-down walk (down/up/right + mirrored left)
   - `tileset_grass.json`: 47-tile blob autotile from an RPG Maker A2-style source
   - `potion.json`: hue-shifted `$ramps`, `shade` rim lighting and `dither`
   - `imported_orb.json`: reference PNG converted to palette pixel art (`image`)
   - `kit_knight.json`, `kit_wizard.json`, `kit_goblin.json`, `kit_skeleton.json`, `kit_custom.json`: chibi kit characters
   - `kit_slime.json`, `kit_bat.json`, `kit_farmer.json`: kit monster and villager
   - `env_props.json`, `env_village.json`, `env_farm.json`: material generators (trees, rocks, masonry, roof, decor, window, door)
   - `vfx_explosion.json`: white flash → cooling ramp → eroding violet smoke, shockwave ring, sparks
   - `vfx_fire.json`: seamless additive fire loop (S-flow tongues, looping embers)
   - `vfx_slash.json`, `vfx_hit.json`: additive impact effects (fast-in/slow-out, hollow ring, sparks)
   - `vfx_dust.json`: footstep/landing dust for the back layer (normal blend, dithered fade)
   - `vfx_particles.json`: 1–3 px spark sprites for Unity particle systems

   `python "<skill dir>/scripts/spriteforge.py" template <kind> sprites/<name>.json` copies any example as a starting point (`template --list`).
3. **Render**:
   ```
   python "<skill dir>/scripts/spriteforge.py" render sprites/<name>.json --out sprites/<name>
   ```
   Add `--frames` for one PNG per frame. Several specs can be rendered at once (a whole UI kit): `render sprites/ui/*.json --out sprites/ui`. On `SPEC ERROR`, fix the spec and rerun.
4. **Review it**: fix every warning in the render output's `lint` list, then open `<name>_preview.png` with the Read tool and go through the *Quality rules* below. Is the silhouette readable? Are there doubles or jaggies, pillow shading or banding? Does the outline follow the project's rule? Is there anticipation, are holds timed well, are the arcs right, is follow-through present, is the volume constant? Do the feet stay on the pivot? Does anything get cut at the edges? Are the tiles seamless in the demo map? Fix and re-render, usually 1–3 passes.
5. **Deliver**: list the output files and give engine import notes (below). Show the preview or GIF to the user. If they use Unity, offer the importer (see *Unity*).

If Pillow is missing: `python -m pip install pillow`.

## Asset-pack quality: use the kit and the material generators

For RPG/top-down/side-view games that should look like a commercial asset pack (chibi character rosters, garden ruins, villages, farms), do not draw from bare rectangles. Start from these:

- **Chibi characters**: `spriteforge.py kit <out.json> --preset knight` (classes: knight, soldier, warrior, wizard, rogue, archer, princess, viking, elf, dwarf, paladin, cleric, monk, witch, ninja, pirate, farmer, ranger; enemies: goblin, orc, skeleton, necromancer, reaper, demon; monsters with their own bodies: slime, bat, ghost, mushroom, wisp). Or mix pieces: `--head soldier --top plume --body tabard --arms armor --legs armor --weapon axe --shield round --primary gold --metal steel --skin goblin --role enemy`. `kit --list` shows every piece and colour.
  - Pieces are hand-drawn pixel maps on one 28×28 skeleton (feet on row 24, big head, 3/4 view facing right). Each piece is outlined on its own (`self_outline`), so arms and weapons keep their line over the body.
  - Colour slots (skin, hair, primary, secondary, metal) recolour through the `forge` palette ramps.
  - The kit builds idle (sub-pixel breathing), walk, jump, attack (smear; enemies get a 260 ms wind-up), hurt and death, plus flash and silhouette sheets, and it passes lint.
  - For a new character type, add pieces in the same style to `scripts/sfkit.py` rather than starting from scratch.
- **Environment props and scenes**: use the `forge` palette (`"palette": {"$base": "forge"}`: named ramps `g*` grass, `l*` leaves, `s*` stone, `w*` wood, `r*` roof, `a*` water, `k*` skin, `m*` metal, `o*` gold, `c*` red, `b*` blue, `p*` purple, `d*` dirt, `n*` bone, `e*` goblin, `ink`, `shadow`). Then use the generator shapes:
  - `ground`: soft painted patches, not noise.
  - `tree`: round, pine or bush, with trunk, clustered foliage and a ground shadow.
  - `foliage`: hedges and crowns.
  - `rock`: faceted, with creases, occlusion, a lit rim and moss.
  - `masonry`: bricks, blocks, flagstone, cobble, planks and shingles.
  - `decor`: grass tufts, tiny flowers, pebbles and sparkles, with `only_on` to keep them on grass.
  - `window` and `door`.
  - `water`: ponds and pools whose depth follows the shore, with foam, bank and ripples (animate `phase`).
  - `fence`: picket, rail or low stone runs.
  - `crops`: tilled furrows with sprouts, cabbages, wheat, carrots, pumpkins or flowers.
  - `building`: a whole 3/4 house (roof with ridge and chimney, plank/block/timber walls, windows, door, footing, shadow).
  - `prop`: barrel, crate, pot, sack, lamp, sign, stump, well.
  - See `env_props.json` (one of each), `env_village.json` (a composed scene) and `env_farm.json` (houses, pond, fields, fences, props).

Style rules the references share (check them on every asset):
1. **One light, top-left, everywhere.** Lit edges up/left, dark edges and creases down/right, soft semi-transparent `shadow` under everything that stands on the ground (characters, trees, rocks, walls, houses).
2. **Material ramps of 3–6 hue-shifted steps**, warm lights and cool darks, and the same ramps reused across props so the set looks like one pack.
3. **Ink outline on characters and standing props**; ground surfaces (grass, paths, floors) have no outline. Interior lines between parts come from per-part outlines.
4. **Clusters, not noise**: foliage in round leaf clumps, stone in bevelled blocks, grass variation in big soft patches. Small details (flowers, tufts, pebbles) are sprinkled sparsely with even spacing.
5. **Chibi characters ~16–20 px tall in a 24–32 px cell**: head about half the height, 2 px limbs, weapons oversized and held away from the body, a readable silhouette per class.

## Quality rules (apply them to every sprite and animation)

These are not optional style tips: check each one while writing the spec and again when reviewing the preview. `render` also returns a `lint` list (and `spriteforge.py lint <spec>` prints it) with the rules it can measure; fix every warning or tell the user why it is intentional.

### 1. Static art

- **Readable silhouette.** The sprite must be recognisable filled solid black (look at the `silhouette` effect if you export it). Keep arms and weapons off the body outline in key poses; don't let limbs merge into the torso.
- **Limited palette: 4–16 colours per sprite**, shared across the project. No pure black `#000000` or pure white `#ffffff`: use a very dark blue/purple (sweetie16 `0` = `#1a1c2c`) and a cream/off-white (`c` = `#f4f4f4`). pico8 contains pure black, so avoid its `0` for fills. Lint warns about both rules.
- **Hue shifting, not just brightness.** Build ramps with `"$ramps": {"skin": {"base": "#e0a070", "steps": 5}}` → keys `skin0` (shadow: darker, cooler, toward blue/purple) … `skin4` (light: warmer, toward yellow). `spriteforge.py ramp "#hex"` prints one. Never shade by only darkening the same hue.
- **One outline rule for the whole project**: black/dark (`"outline": {"color": "0"}`), **sel-out** (`"outline": {"color": "0", "mode": "selout"}`: each outline pixel becomes a darker shade of the fill it touches, with the dark colour kept along the bottom) or no outline. Never mix them inside a kit. Shadows, glows, smears and particles opt out with `"outline": false`.
- **Clean lines: no doubles, no jaggies.** A 1px line or edge must be 8-connected with no L-shaped corner pixels ("doubles"); curves must step in regular runs (1-1-2-2-3…, never 2-1-3-1). Lint flags L corners on the outline colour and isolated single pixels. Prefer `ellipse`/`circle`/`roundrect` and integer coordinates, and fix stray steps with `points` or `pixels` rows.
- **No pillow shading, no banding.** Pick one light source (default top-left) and keep it for the whole project. Shade with `"shade": {"light": ..., "dark": ..., "dir": "tl"}` (light on the lit side, shadow on the opposite side, not a concentric ring), and use shapes that follow the volume. Never stack parallel 1px bands of successive ramp colours along an edge.
- **Dither sparingly.** Use `dither` (`checker`/`50`, `25`, `75`, `lines_*`) only on large surfaces, skies, rough textures or big gradients. Lint warns on sprites of 32px or less, where it usually reads as noise.
- **Exaggerated proportions at low resolution.** At 16–32px, make heads, hands, eyes and weapons larger than real proportions (the head is often 1/3–1/2 of the height) so actions and expressions read.
- **Design small, then scale.** For 128–256px output, design at 32–64px and set `scale` 2–8. Only draw true 256px detail when the user asks for high resolution.
- Ground shadow: a semi-transparent ellipse (`#00000050`) as the first part, with `outline: false`.

### 2. Preparing a sprite to animate

- **Separate parts like layers**: head, torso, front/back arm, front/back leg, accessories (sword, scarf, cape, hair), each a part with its `pivot` at the joint and a `parent`, so limbs move without redrawing what is behind them. Draw back limbs first and front limbs last. Start characters from `template humanoid`.
- **Safety margin.** Give moving sprites a `"margin": [left, top, right, bottom]` (design px) so weapon arcs, jumps and falls are not cut. Typical values: `[8, 8, 8, 0]` for a 32px character with a weapon, `[0, 12, 0, 0]` for a jumper. The cell becomes size + margin, and it is still limited to 256 after `scale`. Lint warns when art touches the left, right or top edge.
- **Fixed ground pivot.** Feet rest on the same row in every frame of idle/walk/run (lint checks the lowest pixel), and `"unity": {"ppu": ..., "pivot": [0.5, y]}` puts the pivot between the feet (lint checks that too). The sprite must never float or slide between frames unless the motion is intended (jump, knockback).

### 3. Animation principles

- **Anticipation depends on who presses the button.** Player actions (jump, attack, dash, shoot) react on the **first frame**: at most one short frame (≤ 120 ms in total) before the strike pose, never a long wind-up. The game must feel instant. Enemies and bosses get the long, readable anticipation (a wind-up held 200+ ms) so the player can dodge. Lint checks both, using `character.role`.
- **Timing & spacing**: frames don't all last the same. Use `"durations"`: either one value per frame in ms (`[80, 100, 160, 60, 140, 120]`), or holds on top of `fps` (`{"2": 160}`). Hold key poses (anticipation, impact, apex, landing) for 120–200 ms and keep fast in-betweens at 50–80 ms. Lint reminds you on attack, jump, hit and cast animations with uniform timing.
- **Squash & stretch** with `sx`/`sy` around a pivot at the feet: squash on landing, stretch in the air. **Keep the volume**: when `sx` grows, `sy` shrinks (about `sx * sy ≈ 1`). Lint warns when an animation's pixel count changes by more than 30%.
- **Smear frames**: for very fast swings, replace the weapon for one frame (`"visible"` tracks on the weapon and the smear part) with a `smear` shape, a tapered crescent from the start to the end of the arc (see `attack` in `humanoid.json`).
- **Sub-pixel animation**: to move something by less than a pixel (breathing chest, eye drift, a glint), don't move the whole face up and down. Shift a few pixels one ramp step with the `shade` track (`"ramp": ["9", "8"]` on a small chest/eye part plus `"shade": [0, 0, 1, 1]`; +1 = darker, −1 = lighter) or swap a `variant`. Lint suggests this when an idle bobs the whole head.
- **Follow-through & overlapping action**: hair, capes, scarves and tails start moving 1 frame after the body and stop 1 frame later. Use `"delay": 1` on a part's track (whole part) or on one property (`"rot": {"keys": [...], "delay": 1}`); see `scarf` in `humanoid.json`. Add `overshoot` with an extra key past the rest value.
- **Arcs**: limbs and weapons travel on arcs. Animate with `rot` around joints (rendered with **RotSprite**, so large angles stay clean) rather than sliding with `x`/`y`.
- Typical lengths: idle 4–6 frames @ 6–8 fps; walk/run 6–8 @ 10–12; jump 6–8; attack 4–6 (with holds); pickup/spin 6–8.
- Looping animations wrap automatically when `loop` is true (the default), so don't repeat the first pose at the end. Reuse animations with `"from"` plus `flip_x` (walk_left), `reverse` (get up) or `pingpong` (breathing, hovering).
- **Top-down 4/8 directions**: one `variants` entry per facing and one animation per direction; derive left with `flip_x` (`topdown_hero.json`).
- **Enemy/team variants and hit feedback**: `"recolors": {"red": {"9": "2", "8": "1"}}` and `"effects": {"flash": "c", "silhouette": "0", "outline_only": "4"}` export extra sheets that line up frame by frame with the base sheet.

### 3b. Character type by genre (`"character": {"genre": ..., "role": "player" | "enemy" | "npc"}`)

Every character spec declares its genre. Lint then checks the animation set and the genre's key trick. Design the base first: chibi proportions at 16–32 px (head 1/3–1/2 of the height; lint measures a part named `head`), limbs and weapons apart from the torso, one consistent 1 px outline (dark, or sel-out for a softer look), **6–12 colours** with hue-shifted ramps, and no detail that is hard to keep consistent over 40 frames (buckles, belts, checks, patterns).

- **Platformer / 2D action (side view)**: draw in profile or 3/4 **facing right**; left is `flipX` in Unity (or `flip_x`). Animations: idle 4–6, run 6–8, jump in phases (rise, apex, fall; 1–2 frames each), quick attack 3–5, hurt, death. Lean the torso forward when running, and add a 1-frame `smear` on sword swings and punches.
- **Top-down RPG / adventure / roguelike** (45° from above, top of the head and front both visible): at least **down, up and side** (side flipped for the other). Steps are short from above, so bob the head 1–2 px and swing the shoulders (lint checks the bob).
- **Isometric / tactics** (45° diagonal): two base views, **front diagonal and back diagonal**, flipped for the other two corners. Always add a semi-transparent oval **shadow** under the feet as its own layer (`"layers": {"shadow": ["shadow"]}`) so the tile the character stands on is clear (`iso_mage.json`).
- **Beat 'em up / fighting**: side view with a slight floor perspective and big sprites (**64×64–96×96**) for faces, effort and impact poses. Animations: guard (idle with a constant knee bounce), side walk, a **3-hit combo**, grab, knockdown and getting up. Hold the impact frame (hitstop: 2–3× the other frames) and call `SpriteForgeHitstop.Freeze(0.06f, attacker, victim)` on contact.
- **Mobile / arcade / endless runner (9:16)**: the view depends on the mechanic. Use short, very elastic **2–4 frame cycles** and maximum squash & stretch: about 2 px wider on contact, taller on take-off (`sx`/`sy`), so touch controls feel reactive.
- **Fixed bounding box**: every animation shares one cell, sized for the longest reach (a 32 px hero with a 48 px sword gets `margin` up to a 64 px cell), with the feet on the same row in every frame. SpriteForge always exports a uniform grid.
- **Equipment layers**: when gear can change (sword, helmet, shield), draw and animate the body without it and list the gear parts in `"layers": {"sword": ["sword", "smear"]}`. The base sheet then excludes them, and `<name>_sword_sheet.png` has the same cells, frame names and timing. In Unity, *Tools → SpriteForge → Characters → Add Layer Sheet To Selected Character...* adds a synced child (`SpriteForgeEquipment`), and swapping gear means swapping its sprite array. Previews still show the full character. Set `character.equipment: false` to silence the hint when gear never changes.

### 4. Engine requirements (Unity)

- **Uniform grid**: every cell of a sheet is the same size (size + margin, times scale), even when the art is smaller. SpriteForge always does this; never trim frames.
- **Point filter, compression None, no mipmaps**: the importer sets them. For manual imports, tell the user to set them.
- **One PPU for the whole game**: `"unity": {"ppu": N}` is in design pixels, normally the tile size (16 for 16px tiles), and SpriteForge multiplies it by `scale` for the texture. Use the same `ppu` for every sprite of a project so 1 unit equals 1 tile; lint warns when a game sprite has no `unity` block.

## UI rules (buttons, panels, bars, icons, cursors, HUD)

Apply these to every UI element together with the static-art rules above. `lint` checks the measurable ones for any spec that has a `"ui"` block (always add one to UI specs).

### 1. Scale and resolution: no mixels

- **One pixel size for the whole screen.** Render UI at `"scale": 1`, in the same pixel size as the game art, and let the engine enlarge the whole canvas by an integer factor (1x, 2x, 3x…). Never bake a 2x/4x UI next to 1x sprites, and never let the engine stretch a single element to a free size. Lint warns on UI with `scale > 1` and on a kit rendered with mixed scales.
- **Divisible base resolution.** Pick the game's native UI resolution and record it in every UI spec: `"ui": {"reference_resolution": [480, 270], "grid": 4}`. Good choices are 320×180, 480×270 or 640×360, or 180×320 / 270×480 / 360×640 for portrait mobile; they all scale cleanly to 16:9 / 9:16 screens. Size elements for that resolution (a 480×270 HUD bar is around 48–96 px wide).
- **Grid.** Element sizes, borders and the spacing you suggest for the layout are multiples of 4 (or 8) px (`ui.grid`). Lint warns when a canvas is off-grid. Bar fills and other inner pieces sized by their frame set `"role": "fill"` to skip that check.

### 2. Static design

- **9-slice everything that resizes** (windows, dialogs, buttons, bars, tooltips): `"nine_slice": [l, t, r, b]`. Decorative corners stay inside the borders, and edges and centre are flat or tileable. Check the stretched test and magenta guides in the preview.
- **Contrast against any background**: a dark 1px `outline` and/or a solid 1–2 px `"drop_shadow": {"color": "0", "offset": [0, 1]}` under panels, buttons and bars, so they survive explosions and bright scenes. Leave room for the shadow inside the canvas, below the art. Lint warns when both are missing.
- **Pixel fonts only, at native size.** The built-in font is 5×7: use `size` 1, 2 or 3 (integers only). A `.ttf` must be a pixel font: set `font_native` (its design size) and a `font_size` that is a multiple of it (8 → 8/16/24); lint checks this. Never use vector fonts like Arial on pixel art, and recommend the same rule for engine text (TextMeshPro with a pixel font at its native size multiple, Filter Point).
- **Ultra-readable icons**: 8×8, 12×12 or 16×16 grids (24/32 for large ones) with a bold silhouette (heart, sword, coin) rather than inner detail, a 1px outline and one highlight. Put a set in one spec as variants. Lint warns on other sizes.
- **Colour hierarchy**: menu backgrounds and panels use muted, desaturated colours (slates and greys). The most saturated and brightest colours are reserved for interactive and important things: the active button, bars, alerts. Lint warns on very saturated panels.
- Don't bake localisable text into stretchable backgrounds. Leave labels to the engine; bake text only into logos, titles, badges and numbers on icons.
- **A kit is one family**: same palette, outline, drop shadow, corner radius, bevel size, light direction and scale. Write the whole kit, then render it together (`render ui/*.json`) so the kit checks run.

### 3. States and animation (juice and feedback)

- **Button states, at least normal, hover and pressed** (plus disabled/selected as needed), as single-frame animations:
  - normal: raised bevel, lit top edge.
  - hover/selected: one step brighter, or a cursor next to it.
  - pressed: the face moves down 1–2 px and the bottom lip/shadow disappears (`bevel` with `inset: true`), darker.
  - disabled: desaturated greys, no highlight.
  Lint checks that the states exist and that their brightness and saturation follow this order.
- **Bars with a damage trail**: the frame is a 9-slice sprite; the fill and a white/yellow `trail` are separate sprites (`role: "fill"`, see `ui_bar.json` + `ui_bar_fill.json`). In Unity, `SpriteForgeBar` drops the fill at once and lets the trail follow after a short delay. Add a `demo_*` animation to show the effect in the preview.
- **Transitions in 4–8 frames at ~60 fps** (about 70–130 ms): unfold from the centre, slide from an edge, or blinds. Name them `open`/`close`/`show`/`hide` (lint warns when they are longer than 8 frames or 200 ms). In Unity use `SpriteForgeUITransition`: every step is snapped to whole pixels and there are no half-transparent fades.
- **Attention micro-animations**: a diagonal sheen across important buttons, coins and items every few seconds (an animation with `"sheen": {"color": "c", "width": 3, "opacity": 0.6}` and a long hold on the last frame, e.g. `"durations": {"7": 1500}`). Notification icons float 1 px up and down (an `x`/`y` track, or `SpriteForgeBob` in Unity).
- **Living cursors and selectors**: an arrow, hand or frame that loops a blink or a 1 px bob (`ui_cursor.json`), plus a quick `select` pop. Lint warns when a spec named cursor/selector/pointer has no looping animation.
- UI shapes: `bevel`, `gradient` (banded or dithered), `text`, `smear`. Use `drop_shadow` on the spec and `sheen` on animations.

### 4. Unity

- **Canvas**: *Tools → SpriteForge → UI → Setup Pixel-Perfect Canvas → 480x270* (or another preset) sets the selected or all root Canvases to *Scale With Screen Size* with that reference resolution, *Pixel Perfect* on and Reference PPU 100. Tell the user to keep UI sprites at PPU 100 (the default when the spec has no `unity.ppu`) so 1 texel equals 1 UI pixel.
- **9-slice**: the importer writes the borders. Set the `Image` to *Sliced* (or *Tiled* for patterned centres) and use *Sprite Swap* transitions for button states.
- **Sprite Atlas**: select the UI folder → *Tools → SpriteForge → UI → Create Sprite Atlas From Selected Folder* (Point, compression None, no rotation or tight packing, padding 2).
- **Animations of UI specs** (sheen, cursor) are imported as clips that drive `Image.sprite`. Runtime helpers are installed with `install-unity`: `SpriteForgeBar`, `SpriteForgeUITransition`, `SpriteForgeBob`.

## VFX rules (explosions, fire, magic, smoke, slashes, impacts, water, dust)

Every effect spec gets a `"vfx"` block: `{"blend": "additive" | "normal", "layer": "front" | "back", "energy": true, "impact": true, "hollow": true}`. Lint then runs the VFX checks below. Render VFX at the game's pixel scale (usually `scale` 1), with the same `unity.ppu` as the sprites.

### 1. Shape, silhouette and composition

- **Organic, asymmetric shapes.** No perfect circles or straight edges for blasts, smoke and flames. Use `blob` shapes (broad `lobes` + `jitter` + sharp `spikes`, with directed spikes such as `[-90]` for flames rising), `polygon` and `smear`. Mix wide curves with sharp irregular points. Lint warns when an effect is built only from circles/ellipses.
- **No dark outline on pure energy** (light, fire, lightning, magic, sparks): leave `outline` out so the bright colours melt into the scene. Dense smoke or cartoon liquids may keep one if the game's style has outlines. Lint warns on outlined energy effects.
- **Clean clusters, not noise.** Group pixels into clear solid masses that describe the volume. A few loose pixels are fine only as deliberate sparks; lint counts loose pixels at the peak frame.
- **Reading hierarchy.** An effect must never hide the character or enemy bullets: open the centre with rings, shockwaves and arcs (a `circle` with `stroke` that grows and dither-fades), or let `erode` hollow it out quickly. Lint warns when the centre stays solid. It skips fire, smoke, dust, projectiles and orbs, and `vfx.hollow: false` turns the check off.

### 2. Colour and light

- **White-hot core.** The hottest or most intense point is white or near-white (sweetie16 `c`), surrounded by saturated colours and darker edges. This is the one place where (near) white is correct; lint checks that energy effects have it.
- **Extreme hue shifting with temperature/density**: white → bright yellow → strong orange → dark red → violet-grey smoke (sweetie16 `c 4 3 2 1 f`), or white → cyan → blue → navy for ice/magic (`c b a 9 8`). List the ramp on the part (`"ramp": ["c","4","3","2","1","f"]`) and animate a `cool` track from 0 to 1 so the colours slide down it over time.
- **Transparency, used deliberately.** Prefer dithered transparency (`fade` track: ordered Bayer pixel removal) on edges and for fading smoke/rings. Whole-sprite `opacity` is acceptable for modern-looking smoke and auras. For light and fire, the additive blend in the engine provides the glow.

### 3. Rhythm and animation

- **Fast-in, slow-out.** Explosions, shots and slashes reach (nearly) full size in 1–2 frames, then spread slowly and dissipate. Use `durations` such as `[40, 40, 50, 60, 80, 90, 110, 130, 150]`. Lint checks that early frames are shorter than late ones and that impacts reach 75% of their size by frame 2.
- **No anticipation on impacts**: the hit/explosion frame 0 is already a big flash, on the exact collision frame (lint warns when frame 0 is tiny). Spawn it the frame the collision happens (`SpriteForgeVFX.Spawn`).
- **Erosion and dissipation**: `erode` (0..1) bites clustered holes from the inside out (`erode_grain` sets the chunk size, `erode_seed` the pattern), breaking the mass into wisps and sparks before it vanishes. The last frame should be almost empty; lint warns when more than 25% is left.
- **Direction and flow**: fire, waterfalls and rising auras flow in continuous S-waves upward (flame `variants` with different seeds and spike angles, plus small rising `tongue` parts with `delay` offsets that cool and erode as they rise). **Seamless loops**: the last frame must lead into the first. Use looping keyframes, frame-cycled variants, and `"wrap": true` particles; lint compares the last→first change with the other frames.
- **Secondary particles**: a part with `"particles": {...}` emits 1×1/2×2 sparks and debris that fly out in arcs and vanish. Settings: `count`, `origin`, `angle` range, `speed`, `drag`, `gravity`, `life`, `start`, `colors` (hot → cool by age), `size`, `floor` (die before the ground), `wrap` (for loops), `seed`. Add them to explosions, hits and slashes for scale and force.
- Keep frame counts small: impacts 4–6 frames, explosions 7–10, slashes 4–6, loops 6–8 at 10–12 fps.

### 4. Engine integration (Unity)

- **Blend mode**: `"blend": "additive"` for light, fire, lightning, magic and sparks. The importer builds `<name>_VFX.prefab` with the `SpriteForge/Additive` material (unlit, Point-sampled, works in Built-in and URP). Use `"normal"` for smoke, dust and liquids.
- **Sprites + engine particles**: draw the main shape frame by frame and leave random sparks, residual smoke and footstep dust to Unity's Particle System, using pixel sprites from `vfx_particles.json` (1×1, 2×2, 3×3). Then use *Tools → SpriteForge → VFX → Create Pixel Spark Particles From Selected Sprite* (additive, exact pixel size, no size/colour fades) and parent the result under the VFX prefab.
- **Sorting**: *Tools → SpriteForge → Create Sorting Layers* adds Background < GroundFX < Characters < VFX < Foreground. `"layer": "back"` puts dust and ground effects under the characters and `"front"` puts impacts, slashes and explosions on top. Without those layers the prefab uses sortingOrder −10 / +10.
- The prefab's `SpriteForgeVFX` plays on enable (randomly flipping X for variety), plays child particle systems, and destroys or disables itself when done (or loops for fire/auras).

## Background rules (static and animated backgrounds, parallax layers)

Golden rule: **the background has less contrast and less saturation than the characters**, it is split into **3–5 parallax planes**, and its animation is **subtle, slow and cyclic**. Every background spec gets a `"background"` block: `{"depth": 0..1, "scene": "forest", "haze": {"color": <sky colour>, "amount": 0..1}, "role": "sky" | "layer" | "foreground" | "prop", "seamless": true, "scroll": <px/s>}`. Depth runs from 1 (farthest sky) through 0 (gameplay plane) to −1 (foreground). Lint then runs the background checks below, and rendering all layers of a scene together (`render bg_*.json`) adds the scene checks.

### 1. Visual hierarchy and depth (readability)

- **Low contrast behind, high contrast in front.** Deep blacks, bright whites and very saturated colours are reserved for the player, enemies and solid platforms. Decorative layers use softer, muted, pastel tones. Lint warns about near-black, near-white and high median saturation on layers behind the action, and about contrast above a limit that tightens with depth. A small moon, sun or stars are fine.
- **Atmospheric perspective.** The farther a layer is, the closer its colours sit to the sky/fog colour: set `haze` with more `amount` for farther layers (e.g. mountains 0.6–0.7, far forest 0.3–0.4, near 0.1). Haze remaps each colour once, so the layer keeps its colour count. The scene check warns when a farther layer stands out from the sky more than a nearer one.
- **Parallax layers.** Never one flat picture when the camera moves: draw separate specs for sky, far mountains, mid forest, near structures and a foreground silhouette, all with the same `scene`. Lint warns when a scene has fewer than 3 layers behind the action.
- **No outlines** on clouds, distant trees or background rocks; lint warns when a background has `outline`.

### 2. Composition, tilesets and repetition

- **Seamless looping.** Layers that repeat horizontally must match pixel for pixel from the right edge to the left. `ridge` (mountains, hills, tree lines, cloud banks, city edges) and `scatter` (stars, distant windows) wrap by construction. Keep other shapes (blobs, circles) away from the sides. Lint compares the edge columns, and `"seamless": false` marks a one-off layer.
- **Detail density.** Group details (bricks, leaves, cracks) into a few spots and leave wide flat colour or clean banded gradients so the eye can rest. Lint warns when more than 30% of the pixels sit on a colour change. Prefer banded (non-dithered) sky gradients for big areas.
- **Modular tilesets for the playable terrain** (16×16 or 32×32) with top/bottom edges, corners and fills: use the 47-tile autotile (`tileset`) with `"variants": 2-3`. Variants are alternates of every tile, taken from frames 0..n−1 of the first animation (put the extra details in a part with `variants`). Lint suggests variants when a tileset has none.
- **One light source.** Choose a single main light (sun, moon, torches) and put every highlight (`ridge.highlight`, rim pixels) and shadow on the same side.

### 3. Ambient animation (living backgrounds)

- **Slow, cyclic loops**: 150–300 ms per frame (`durations`); lint warns below 150 ms.
- **Good candidates**:
  - *Water and waterfalls*: 3–4 frame loops that move bright streaks or foam down. Repeat the streak pattern every N px and move it N/frames per frame so the loop is seamless (see `bg_waterfall.json`).
  - *Foliage and grass*: tips sway 1–2 px. Use `ridge.trees.sway` -1/0/1 in `variants` and cycle them `[0, 1, 0, 2]`.
  - *Sky and clouds*: scroll by code (`"scroll": px/s` goes to the Unity prefab; no frames needed). Stars twinkle between 1 and 3 px with `scatter` `phase` variants.
  - *Lights and atmosphere*: distant flickering torches, chimney smoke, light shafts changing opacity slightly (reuse the VFX tools at slow timings).
- **Ambient particles stay separate.** Falling leaves, fireflies and floating dust are not baked into a layer. Draw one small sprite (`bg_fireflies.json`) and use *Tools → SpriteForge → Backgrounds → Create Ambient Particles From Selected Sprite*. Lint warns when a background contains `particles`.

### 4. Engine setup (Unity)

- **No seams between tiles**: *Tools → SpriteForge → Backgrounds → Setup Pixel Perfect Camera* (URP or the 2D Pixel Perfect package, PPU from the selected sprite) plus *Create Sprite Atlas* (2 px padding) for tiles.
- **Pixel-snapped parallax**: every background spec imports as `<name>_BG.prefab` with `SpriteForgeParallax` (parallax = depth, offset from the camera rounded to whole pixels, endless horizontal repeat for seamless layers, `scroll` → auto-scroll). The prefab is drawn Tiled at 3× width and sorted on the Background/Foreground sorting layers by depth.
- **Wrap Mode Repeat + UV offset**: seamless layer textures import with Wrap Mode U = Repeat. For endless sky/clouds/fog on a Quad, use the `SpriteForge/ScrollUV` material, which scrolls whole texels and needs the texture kept out of Sprite Atlases, instead of duplicating objects.
- Example scene: `bg_sky`, `bg_clouds`, `bg_mountains`, `bg_forest_far`, `bg_forest_near` (breeze loop), `bg_foreground`, plus `bg_waterfall` and `bg_fireflies`. All are 256×144 (one screen at 256×144); render them together to get the scene checks.

## Tilesets (autotile)

- Spec with `"tileset": {"tile": 16}` and a canvas of `[2*tile, 3*tile]` in the RPG Maker A2 layout: top-left tile = thumbnail (unused), top-right tile = **inner corners** (each quadrant is the concave corner for that quadrant), bottom 2×2 tiles = an **island** (its corners, edges and centre quadrants are reused).
- Output: `<name>_tileset.png` with the **47 blob tiles**, `<name>_tileset.json` (bitmask per tile + a 256-entry `lookup` from neighbour mask to tile index) and a preview with an autotiled demo map — check it for seams.
- Keep the island centre texture even and small so the repeated quadrants don't show a grid; no `outline` on tilesets; `preview_background` sets the demo map's ground colour.
- The JSON also carries a Unity **Rule Tile** definition (`meta.rule_tiles`); the importer turns it into a Rule Tile asset when *2D Tilemap Extras* is installed.

## Interiors (room builder + furniture)

For top-down / 3/4-view rooms (houses, shops, dungeons with furniture), write a spec with an `"interior"` block instead of `parts`; see `examples/interior_home.json` and the *Interior block* in `references/spec-format.md`.

- Everything is designed on a **16 px tile** and exported at every size in `export_scales` (`[1, 2, 3]` = 16, 32 and 48 px) by nearest-neighbour upscaling, so the three packs match pixel for pixel. Pick the size the game uses; don't mix sizes in one scene.
- One **outline colour** (default `m0`, a dark navy, never pure black) and **ramps dark → light** for every material: walls, floors, wood, cloth, metal. Light comes from the top-left. Reuse the same wood ramp across furniture so a room reads as one set.
- **Walls**: `pattern` (plain, stripes, vstripes, dots, wood, panel, bricks, tiles), `rows` tiles tall (2 is the usual 3/4 view), an outlined top trim and a baseboard. `variants` adds alternates with small details. **Floors**: planks, herringbone, parquet, checker, tiles, bricks, stone, carpet, mosaic; each tile is seamless. Keep floors calm (2-3 values) so furniture stands out.
- **Room border / ceiling**: `border` (`fill`, `line`, `shade`, `inset` for a double line) becomes a 47-tile blob autotile, so any room shape gets correct corners.
- **Props**: give each an id and a `kind` (bed, double_bed, sofa, armchair, chair, table, nightstand, desk, bookshelf, wardrobe, dresser, rug, plant, floor_lamp, table_lamp, tv, fridge, stove, counter, sink, bathtub, toilet, crate, window, door, painting, clock, shelf) plus colour ramps (`color`, `wood`, `metal`, `linen`, `glass`, `leaf`, `pot`, `books`, `accent`, `frame`). Props are whole tiles, outlined, with a bottom pivot so they sort by their feet.
- **Check the demo room** in the preview (an autotiled two-room layout with your props) before handing the pack over: floors must not show a grid, walls must line up, props must sit on the floor.
- **Unity**: copy the output folder into `Assets/`. The atlas is sliced into named sprites, PPU = tile size (one tile = one unit), and with *2D Tilemap Extras* installed every floor, wall and the border get a **Rule Tile** in `<name>_<size>_RuleTiles/`, ready for the Tile Palette.

## Scenery (level kits: terrain, backgrounds, city, props, items, day / night)

For platformer and overworld kits write a spec with a `"scenery"` block; see `examples/scenery_platformer.json`, `examples/scenery_city.json` and the *Scenery block* in `references/spec-format.md`. Same 16 px design grid and `export_scales` as interiors.

Two rules hold for every scene and background:

- **Build it from pieces, like a kit.** Never paint a scene or a background as one flat picture. Draw each element on its own (one building, one tree, one lamp, one platform end) with its own full detail: lit edge, shaded side, trim, roof or top details, a darker base. Then assemble the scene from those pieces. Pieces get more detail than a whole picture would, they can be reused and rearranged in the engine, and the finish looks more professional. The generator works this way: skyline layers are assembled from separate buildings (`skyline.pieces`, each exported as `skyline<i>_building<j>` in the atlas), facades are modular tiles and props are single sprites.
- **Make it alive.** Where it makes sense, scenery and objects move: trees, bushes, grass, flowers and mushrooms sway 1–2 px with their base fixed, vines and chains swing, torches flicker, lamps buzz, traffic lights cycle, and at night the near skyline switches windows on and off and blinks antenna lights. Keep it subtle, slow and looping (2–8 fps). Every living prop gets its own `prop_<id>` sheet with a loop clip, next to the still sprite in the atlas, and the side demo is also written as an animated GIF. `"animate": false` (whole kit or one prop) turns it off.


- **One layout, many themes**: `side.themes` lists terrain themes (spring, summer, autumn, winter, lava, ice, desert, dungeon, industrial) or new ones as `{"rust": {"base": "industrial", "cap": [...], "body": [...]}}`. Every theme is drawn from the same mask, so all sets share their shape and only the materials change. `curves: true` adds a rounded-corner version of each set. Each set is a 47-tile autotile with a Rule Tile.
- **Background layers**: `side.background` makes darker, desaturated copies of every set for a layer behind the gameplay (`darken`, optional `tint` and `amount`, several versions allowed, e.g. a violet one). `far: true` adds a seamless far-background tile per theme. Keep background layers lower in contrast than the gameplay layer.
- **Platforms**: one-way platforms (left / mid / right / single), pillars (top / mid / bottom) and a rope bridge per side theme.
- **Top-down terrain**: `topdown.themes` (dirt, sand, water, plateau, stone) are patches over a grass ground tile, with `curves` for rounded corners; the plateau gets a cliff face on its south side.
- **Sky and city**: `sky` is a dithered gradient strip; `skyline` makes 1-5 seamless layers assembled from separately drawn buildings (`pieces` per layer, default 6) that fade toward a tint with distance, plus a composite; `foreground` is a dark silhouette strip in front. `facades` (brick, wood, glass, panel, stone, stucco) give modular building-front tiles: wall, window, lit window, door, shop window, awning, cornice and base.
- **Props**: trees (pine, round, palm), bushes, rocks, mushrooms, flowers, grass, beehive, hanging vine and chain, barrel, crate, sign, fence, torch, spikes, chest, and street props (lamp, traffic light, pole, street sign, bin, trash bag, hydrant, bench, cone). Pivots at the feet; hanging props pivot at the top.
- **Items**: `items` maps a base shape (sword, axe, pickaxe, shield, helmet, armor, ring, potion, book, chest, gem, key, bow, staff, scroll, apple, bread, meat) to material tiers (wood, leather, bronze, iron, steel, gold, crystal, obsidian, and colours red, crimson, blue, cyan, green, purple, yellow, white, dark). Tiers share the exact silhouette; the atlas has one row per shape and names like `<name>_<S>_item_sword_gold`.
- **Pickups**: `pickups: ["coin", "gem"]` are 8-frame loops (coin spin, gem glint).
- **Day and night**: `night: true` (or `{"darken", "tint", "amount"}`) writes every output again as `<name>_<S>_night_...`: darker and cooler, with lamps, torches, lit windows and lava glow kept bright. `sky.night_ramp` gives the night sky its own colours.
- **Check the demos**: a side-view scene (sky, skyline, background hill, blocks, platform, bridge, props), its animated GIF, and a top-down scene, by day and by night, before handing the kit over. Look for seams, mismatched corners and props floating above the ground.
- **Unity**: tilesets get Rule Tiles, atlases are sliced with their pivots, and sky, skyline, far and foreground sheets carry `meta.background`, so the importer builds a parallax prefab for each.

## Actors (characters, enemies and animals drawn by code)

For a full animated cast without drawing parts by hand, write a spec with an `"actor"` block (one actor or a list); see `examples/actor_topdown_hero.json`, `examples/actor_side_party.json`, `examples/actor_mushroom.json`, `examples/actor_animals.json` and the *Actor block* in `references/spec-format.md`.

- **Kinds**: `humanoid` (hair, hat, weapon, shield, cape, colour slots), `animal` (bunny, bird, boar, fox, deer, wolf, bear, each with colour variants and a special action such as fly, graze, howl or stand) and `mushroom` (an enemy with stun, a stun attack and a death that ends with the cap on the ground).
- **Views**: `side` (faces right; `mirror: true` adds the left versions) or `topdown` with 4 or 8 directions. West-facing directions are mirrored from the east ones, so a character never changes shape when it turns.
- **Actions with their own frame counts**: `actions` is a list or a map such as `{"IDLE": 10, "RUN": 16, "ATTACK": 7, "HURT": 3}`. Names keep your capitalisation; common words (`hit`, `die`, `slash`) map to motions, and `{"frames", "motion", "label", "fps", "loop"}` gives full control. Motions: idle, walk, run, jump, attack, attack2, combo, cast, shoot, hurt, stun, dash, block, cheer, death (disintegrates), death_normal (falls and lies down).
- **The craft is in the motion**: anticipation before attacks, a smear on the swing, a hit frame marked as an event, squash on landing, a knock-back on hurt, a fall that ends low and still. Check the GIFs: a sword should read in one frame, and the body should keep its volume.
- **Layers that stay in sync**: a separate shadow sheet (`shadow: "separate"`, default; `baked` or `none`), a white hit-flash sheet, a looping stun-stars overlay and, for casters and archers, a 16 px projectile with fly and impact clips. All share the cell size and pivot of the main sheet.
- **Files the way engines and asset packs expect**: one strip per action and direction (`Name-Action.png` for side views, `Action_Direction.png` for top-down, or `name_action`), `_Shadow` strips for jumps and deaths, a grid per action with one row per direction, GIFs, and a 48 px portrait plus a framed one for the UI.
- **Unity**: every sheet becomes clips (one per action and direction, looping only where it should) and an Animator Controller; events in `meta.actor.events` name the frames where a hit lands (`strike`), a projectile leaves (`spawn`), damage is taken (`hit`), a jump leaves or lands (`takeoff`, `ground`) and a stun starts (`stun`).

## Card games (a hand of cards from one spec)

For card-battle games (Clash Royale style), write a spec with a `"cards"` block; see `examples/cards_arena.json` and the *Cards block* in `references/spec-format.md`. List the real cards with name, cost and rarity, and point `portrait` at the game's own sprites when they exist so the hand matches the arena. Keep names short enough for the banner (lint says when one is not), and check the preview for the cost numbers and the four rarities.

## UI kits (a whole kit from one spec)

For a full set of game-UI pieces in one style, write a spec with a `"uikit"` block; see `examples/uikit_scifi.json` and the *UI kit block* in `references/spec-format.md`. Every section is on unless set to `false`, so `{"uikit": {}}` builds the default kit. The UI rules above still apply: everything is drawn at 1x on a 4 px grid.

- **One material and colour system**: `materials` (steel, dark, bronze, gold, wood, stone, or a palette key / #hex) give buttons, toggles, panels and bar frames; `colors` (red, orange, yellow, green, cyan, blue, purple, white, or a key / #hex) give fills, gems, badges, LEDs, round buttons and glow frames.
- **Buttons with real states**: pill buttons per size in normal, hover, pressed (the face drops by the lip, no gloss) and disabled; square icon buttons with arrows, plus, minus, close, check, play and pause; domed round buttons.
- **Controls**: toggles with off / on pieces and 4-frame `turn_on` / `turn_off` clips, checkboxes and radios.
- **Bars**: slanted or capsule frames with a separate fill piece (both 9-slice, so they stretch to any length), optional segments, pre-filled levels such as 100 / 75 / 50 / 25 / 0, and vertical bars.
- **Frames and panels**: hollow glowing 9-slice frames with corner accents, and riveted plates with or without a sunken screen.
- **Gems and badges**: cut diamonds with optional arrows, orbs, outline and faceted shields, winged rank banners and a crest with wings; stars and hearts (full, half, empty); LEDs on and off.
- **Spinners**: segments, petals and dots, each a looping sheet where the lit piece walks round with a fading trail.
- **Check the preview**: it shows the atlas, stretched 9-slice tests (buttons, a screen panel, a glow frame, filled bars) and every spinner frame. Look for corners that smear when stretched and states that are hard to tell apart.
- **Unity**: the atlas is sliced into named sprites with their 9-slice borders and PPU 100 (one texel per UI pixel); toggle and spinner sheets get clips that drive a UI Image.

## Magic VFX (one effect, every element)

For spell effects in several elements, write a spec with a `"magic"` block; see `examples/magic_spells.json` and the *Magic block* in `references/spec-format.md`. Each effect is drawn once as a brightness pattern, then recoloured per element from a dark tint to a white-hot core, so every row has the same timing and silhouette. The VFX rules above still apply.

- **Elements**: fire, arcane, ice, nature, earth, wind, spirit, blood and void by default (one row each), plus holy, lightning and poison, or custom ones with their own ramp. An effect can take its own element list.
- **One-shot styles** (build-up, peak, dissipate in one clip; one row and one Unity clip per element, named by element): `pinwheel` (curved blades spinning out of a hot core, collapsing into a twinkle), `burst` (swirling sparks that flare into flame tongues and sink into a glowing crown) and `beam` (a ground line, a glowing disc, a column of light that narrows to a thread, rising sparks).
- **Phased styles** (`<element>_initial` plays once, `<element>_loop` repeats while the spell lives, then `<element>_end` or `<element>_impact`): `vortex` (broken rings around a dark eye), `portal` (the same, tilted flat on the ground, tearing into four lobes at the end) and `projectile` (muzzle flash, a flickering bolt pointing right, then a diamond flash, a cross flare and scattering sparks). The loop turns a whole period, so its last frame flows into its first.
- **Frame counts**: `frames` for one-shots (17 by default for 64 px spells, 16 for beams); `phases` for phased styles, e.g. `{"initial": 2, "loop": 8, "impact": 7}`.
- **Check the preview and the GIFs on a dark background**: the pixels are opaque ramp colours meant for the additive material, so the dark steps read as dim light in the game.
- **Unity**: every sheet is marked additive and front-layer, so it gets a `_VFX` prefab with the additive material. Phased sheets get `initial` chained into `loop` in the controller; call `SpriteForgeVFX.Spawn(prefab, pos, "ice")` to pick an element and `End()` to play the end or impact clip and remove the effect. Beams pivot on the ground line.

## Image import

A part can start from a picture: `"image": {"path": "ref.png", "size": [24, 24], "origin": [4, 2], "resample": "box", "quantize": true, "keys": ["0", "7", "6", "5", "c"]}`. It is resized, snapped to the palette (or to `keys`) and alpha-thresholded, then animated like any other part. Use it to turn the user's art or an AI-generated picture into consistent palette pixel art; clean up afterwards with shapes/pixels.

## Engine import notes

All cells in `<name>_sheet.png` are the same size (`meta.cell` in the JSON): one row per animation, in spec order; `frameTags` lists each animation's frames and fps.

**Lit 2D**: when the game uses URP 2D lights (torches, spells, day and night), render with `--normals` or set `"normal_map": true` (in the game style for every asset); the importer wires the normal maps to the sprites.

**Mobile**: for phone games put `"compression": "auto"` and `"max_size": 2048` in the game style's `unity` block (or a spec's); lint flags sheets over 2048 px. Tell the user about *Tools → SpriteForge → Build Game Sprite Atlases* once the art is in Unity.

**Game style**: for a game with several assets, write one `game_style.json` at the root of its art folder (palette, `unity.ppu`, outline, `max_colors`, `sizes` per role) before drawing, give each spec a `"role"`, and run `python "<skill dir>/scripts/spriteforge.py" audit "<art folder>"` after a batch to catch mixed pixel sizes, wrong sizes and off-palette colours. See `references/spec-format.md` (Game style).

**Unity (automatic)**: set `"unity": {"ppu": <game PPU>, "pivot": [0.5, 0.06]}` in the spec (pivot at the feet for characters), then install the importer once per project:
```
python "<skill dir>/scripts/spriteforge.py" install-unity "<UnityProject>"
```
It needs the *2D Sprite* package. From then on, copying the output folder into `Assets/` imports everything: Point filter, no compression, slicing with stable sprite IDs, 9-slice borders, pivot/PPU, one AnimationClip per animation (fps, loop) in `<name>_Animations/` plus an Animator Controller, and the 47 tileset sprites. Character sheets (an `idle` or `stand` plus other actions) get a game-ready Animator (`Speed` for idle/walk/run, `DirX`/`DirY` facing, a trigger per action, `Dead`), AnimationEvents for `strike`/`spawn`/`hit`/`ground` (move or add them with the spec's `"events"` block) and `<name>_Character.prefab` with `SpriteForgeCharacter` (`Move`, `Play("attack")`, `SetHold`, `Die`, `onEvent`). Name animations `idle`, `walk`, `run`, `attack`, `hurt`, `death`, with `_down`/`_up`/`_left`/`_right` for directions, so this works out of the box. Each frame also carries a `hurtbox` and attack frames a `hitbox`; the prefab gets a `BoxCollider2D` that follows the body and `SpriteForgeHitboxes` (`onHit` once per target per swing). Interior floor props get a `footprint` physics shape. Menu *Tools → SpriteForge → Reimport SpriteForge Assets* re-runs it.

**Unity (manual)**: Texture Type *Sprite (2D and UI)*, Sprite Mode *Multiple*, Filter Mode *Point*, Compression *None*; Sprite Editor → Slice → *Grid By Cell Size* = `meta.cell`.

**Unity UI** (manual): per-state PNGs → Texture Type *Sprite (2D and UI)*, Mesh Type *Full Rect*, Filter *Point*, Compression *None*. For 9-slice, open the Sprite Editor and type the border from `meta.unity_border_LBRT` in the JSON (L, B, R, T order), then on the `Image` component set Image Type *Sliced*. Button → Transition *Sprite Swap*: Highlighted = hover, Pressed = pressed, Disabled = disabled. Canvas Scaler *Scale With Screen Size* and integer multiples keep pixels crisp.

**Godot 4**: import with Filter *Nearest*; use `AnimatedSprite2D` → SpriteFrames → "Add frames from sprite sheet", with horizontal = max frames and vertical = number of animations. UI: `TextureButton` (normal/hover/pressed/disabled textures); 9-slice with `NinePatchRect` or a `StyleBoxTexture` using `meta.godot_patch_margins`.

The JSON follows Aseprite's "array" export layout, so importers that read Aseprite JSON can usually read it.
