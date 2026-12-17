# SpriteForge spec format

```jsonc
{
  "name": "hero",                 // letters, digits, - _ ; used for file names
  "size": [32, 32],               // design canvas in pixels
  "scale": 2,                     // optional nearest-neighbour upscale; size*scale <= 256
  "palette": {"$base": "sweetie16", "x": "#ff00ff"},  // or just "pico8"
  "outline": {"color": "0", "diagonal": false, "mode": "solid"},  // optional auto 1px outline; mode "selout" = coloured outline
  "margin": [8, 8, 8, 0],         // optional safety margin [left, top, right, bottom] (or one int) around the canvas
  "drop_shadow": {"color": "0", "offset": [0, 1]},     // optional solid shadow under the whole sprite (UI contrast)
  "ui": {"reference_resolution": [480, 270], "grid": 4, "role": "fill"},  // marks a UI spec (lint + Unity Image clips)
  "vfx": {"blend": "additive", "layer": "front", "energy": true, "impact": true, "hollow": true},  // marks a VFX spec
  "character": {"genre": "platformer", "role": "player", "equipment": true},  // genre-specific character lint
  "layers": {"sword": ["sword", "smear"], "shadow": ["shadow"]},  // export these parts as synced extra sheets
  "background": {"depth": 0.6, "scene": "forest", "haze": {"color": "e", "amount": 0.5}, "role": "layer", "seamless": true, "scroll": 0},  // parallax layer
  "nine_slice": [4, 4, 4, 5],     // optional 9-slice borders [left, top, right, bottom] in design px
  "rotation": "rotsprite",        // or "nearest"; how rotated parts are resampled
  "unity": {"ppu": 16, "pivot": [0.5, 0.06]},          // optional, used by the Unity importer (ppu in design px)
  "recolors": {"red": {"9": "2"}},                     // optional palette-swap variants
  "effects": {"flash": "c", "silhouette": "0"},        // optional effect variants
  "tileset": {"tile": 16},        // optional: makes this spec an autotile tileset (see below)
  "parts": [ ... ],               // drawn in order: first = back, last = front
  "animations": { ... }           // optional; default is a single still frame "idle"
}
```

Coordinates: integer pixel grid of the design canvas, (0,0) top-left, x right, y down. Pixel `i` spans `[i, i+1]`, so the centre of a 32px canvas is 16.

## Palette

- `"$base"`: `sweetie16` or `pico8`, mapped to keys `0`–`9`, `a`–`f` (`0` is the darkest colour in both).
- Any other key → `#rgb`, `#rrggbb` or `#rrggbbaa` (alpha), or `"transparent"`.
- Keys used inside `pixels.rows` must be one character. Shapes may also use raw `#hex` colours directly.
- `"$ramps": {"skin": {"base": "#e0a070", "steps": 5, "hue_shift": 0.12, "value_range": 0.38, "chars": "vwxyz"}}` adds hue-shifted keys `skin0` (darkest) … `skin4` (lightest); `chars` optionally also maps them to single characters for pixel rows. `base` may be a palette key.

sweetie16: 0 #1a1c2c near-black · 1 #5d275d plum · 2 #b13e53 red · 3 #ef7d57 orange · 4 #ffcd75 yellow · 5 #a7f070 light green · 6 #38b764 green · 7 #257179 teal · 8 #29366f navy · 9 #3b5dc9 blue · a #41a6f6 sky · b #73eff7 cyan · c #f4f4f4 white · d #94b0c2 light grey-blue · e #566c86 grey-blue · f #333c57 dark slate

pico8: 0 black · 1 dark blue · 2 dark purple · 3 dark green · 4 brown · 5 dark grey · 6 light grey · 7 white · 8 red · 9 orange · a yellow · b green · c blue · d lavender · e pink · f peach

## Parts

```jsonc
{
  "id": "arm",                   // unique
  "parent": "torso",             // optional: inherits parent's transform, visibility, opacity
  "pivot": [20, 18],             // rotation/scale origin (default: canvas centre)
  "outline": true,               // set false to exclude from the auto outline (shadows, glows, FX)
  "mirror": false,               // true: also draw a horizontally mirrored copy (symmetry)
  "mirror_axis": 15.5,           // x of the mirror axis (default: (width-1)/2)
  "shapes": [ ... ],             // vector shapes, rasterised without anti-aliasing
  "pixels": {"origin": [x, y], "rows": ["..00..", ".0660.", ...]},  // '.' or ' ' = transparent
  "image": {"path": "ref.png", "size": [24, 24], "origin": [4, 2]},  // optional picture, see "Image import"
  "particles": {"count": 12, "origin": [24, 26], "angle": [0, 360], "speed": [2, 3.5], "gravity": 0.3},  // VFX sparks
  "ramp": ["c", "4", "3", "2", "1", "f"],  // VFX: hot -> cool colours used by the "cool" track
  "erode_seed": 1, "erode_grain": 2,     // VFX: pattern and chunk size of the "erode" track
  "variants": [ {"shapes": [...]}, {"pixels": {...}} ]  // optional alternative drawings, picked by a "variant" track
}
```

A part with an empty `shapes` list is a pure transform node (a "bone"), e.g. `hip`.

### Shapes

| type | fields |
|---|---|
| `rect` | `box: [x0, y0, x1, y1]` (inclusive) |
| `roundrect` | `box`, `radius` |
| `ellipse` | `box` |
| `circle` | `center: [x, y]`, `r` |
| `polygon` | `points: [[x, y], ...]` |
| `line` | `points`, `width` |
| `points` | `points` (single pixels) |
| `arc` | `box`, `start`, `end` (degrees, 0 = right, clockwise), `width` |
| `blob` | `center`, `r`, `lobes` (5), `jitter` (0.22), `squash` (y scale), `spikes` (count, or a list of directions in degrees, -90 = up), `spike_len`, `seed`: an organic, asymmetric shape for blasts, smoke, flames and splashes |
| `ground` | `box`, `ramp` (2–3 tones), `base` (index), `patch` (px), `dither`, `seed`: painted ground variation in soft patches |
| `foliage` | `center`, `r`, `squash`, `ramp` (dark → light, 4–6), `clump`, `density`, `jitter`, `specks`, `outline`, `light`, `seed`: clustered leaf mass |
| `tree` | `base` [x, y] (foot of the trunk), `kind` round/pine/bush, `r`, `height`, `leaves` (ramp), `trunk` (3 colours), `tiers` (pine), `shadow` (colour with alpha), `seed` |
| `rock` | `center`, `r`, `squash`, `ramp` [outline, dark, mid, light, (highlight)], `facets`, `cracks`, `moss`, `jitter`, `seed` |
| `masonry` | `box`, `kind` bricks/blocks/flagstone/cobble/planks/shingles, `size` [w, h], `ramp` [dark, mid, light, (alt)], `mortar` (colour or null = gaps show through), `chip`, `missing`, `cracked`, `moss`, `dir` (planks h/v), `nails`, `seed` |
| `decor` | `box`, `kind` tuft/flower/pebble/sparkle, `colors`, `count`, `spacing`, `only_on` (colours it may cover), `seed` |
| `window` | `box`, `frame` (3), `glass` (2+) |
| `door` | `box`, `wood` (3–4), `arch`, `knob`, `metal`, `seed` |
| `water` | `box`, `ramp` [deep, mid, light, (foam)], `shape` pond/rect, `bank`, `shallow` (px), `lobes`, `ripples`, `phase`, `seed` |
| `fence` | `start` [x, y], `length`, `kind` picket/rail/stone, `height`, `spacing`, `wood` or `stone` (ramp), `shadow` |
| `crops` | `box`, `soil` [dark, mid, light], `plant` sprout/leafy/wheat/carrot/pumpkin/flower, `colors` (plant ramp + fruit colours), `row`, `spacing`, `seed` |
| `building` | `box`, `roof`, `wall`, `wood`, `stone` (ramps), `glass`, `wall_kind` planks/blocks/timber, `roof_height`, `windows`, `door_at`, `door_width`, `chimney`, `arch`, `knob`, `shadow`, `tile`, `seed` |
| `prop` | `at` [x, y] ground point, `kind` barrel/crate/pot/sack/lamp/sign/stump/well, optional `wood`, `metal`, `clay`, `stone`, `cloth`, `glow`, `water`, `shadow` |
| `ridge` | `base` (y of the line), `amp`, `octaves` ([[cycles per width, weight], ...]), `seed`, `fill`, `bottom`, `highlight` (+ `highlight_every`), `trees` {`spacing`, `jitter`, `height` [min,max], `width` [min,max], `shape` pine/round, `sway`, `fill`, `seed`}: seamless silhouette (mountains, hills, tree lines, cloud banks); wraps horizontally |
| `scatter` | `box`, `count`, `seed`, `fill`, `bright`, `period` (3), `phase`, `twinkle`: stars/specks that wrap; every `period`-th one is a 3 px plus, so `phase` variants twinkle |
| `smear` | `center`, `r` (outer radius), `inner` (inner radius), `start` (trailing end), `end` (leading end) in degrees, `taper` (default true: thin at `start`) — a crescent motion smear |
| `bevel` | `box`, `fill`, `light`, `dark`, `size` (bevel px, default 1), `radius`, `inset` (true = pressed look), optional `stroke` |
| `gradient` | `box`, either `colors: [c1, c2, ...]` (equal bands) or `from`, `to`, `steps`; `direction` `vertical`/`horizontal`; `radius`; `dither: true` (ordered dithering between bands) |
| `text` | `text`, `fill`, `pos: [x, y]` (top of the capitals) + `align` `left`/`center`/`right`, **or** `center: [x, y]` (centres the capitals); `size` (pixel multiplier), `spacing`, `shadow` colour, `shadow_offset`; optional `font` (path to a .ttf pixel font) + `font_size` |

Any shape can also take:

- `"shade": {"light": c, "dark": c, "size": 1, "dark_size": 1, "dir": "tl"}`: rim lighting. Pixels within `size` of the edge facing the light get `light`; pixels within `dark_size` of the opposite edge get `dark`. `dir`: `tl t tr l r bl b br`.
- `"dither": {"color": c, "pattern": "50", "region": [x0, y0, x1, y1]}`: overlays a pattern inside the shape. Patterns: `12`, `25`, `50`/`checker`, `75`, `lines_h`, `lines_v`.

Common fields: `fill`, `stroke`, `width` (stroke width, default 1). Shapes overwrite pixels (no blending), so `"fill": "transparent"` punches holes (e.g. the hole in a gear).

Built-in text font: 5 px wide, capitals 7 px tall, 1px spacing. Upper and lower case `A–Z a–z`, digits, Spanish/European accents `áéíóúàèìòùäëïöüâêîôûñãõç` (and capitals), `¿ ¡ . , ; : ! ? - + / % ( ) ' " < > = # * _ $ & ×` and space. Accents on capitals sit 2px above `pos`; descenders (g, j, p, q, y, ç) go 2px below the baseline. Width = `len*5*size + (len-1)*spacing*size`, cap height = `7*size`.

## Animations

```jsonc
"animations": {
  "walk": {
    "frames": 8,                 // 1..64
    "fps": 10,
    "loop": true,                // default true
    "tracks": {
      "leg_l": {
        "rot": {"keys": [[0, 25], [0.5, -25]], "ease": "smooth"},  // keyframes, t in 0..1
        "y":   [0, -1, -1, 0, 0, -1, -1, 0],                        // or one value per frame
        "visible": 1                                                 // or a constant
      }
    }
  }
}
```

Track properties (per part): `x`, `y` (offset px), `rot` (degrees, clockwise on screen), `sx`, `sy` (scale), `opacity` (0–1), `visible` (0/1, stepped), `variant` (index into `variants`, stepped), `cool` (0–1: shifts colours down the part's `ramp`), `shade` (whole ramp steps, +1 darker / −1 lighter: sub-pixel breathing and glints), `erode` (0–1: dissolves the part from the inside out in clustered chunks), `fade` (0–1: dithered transparency with Bayer-pattern pixel removal), and `delay` (frames: the whole part repeats its motion that many frames later, which gives follow-through and overlap).

A property can also be `{"keys": [...], "ease": "...", "delay": 1}` or `{"values": [one per frame], "delay": 1}` to delay only that property.

Sheen: an animation with `"sheen": {"color": "c", "width": 2, "opacity": 1.0, "direction": "/"}` sweeps a diagonal light band (`/` or `\\`) across the art from the first to the last frame. Only opaque pixels that are not the outline colour are lit, so the silhouette never changes. Give the last frame a long hold (`"durations": {"7": 1500}`) so the shine repeats every few seconds.

Animation timing: `fps` sets the default frame length. `"durations"` overrides it with one value per frame in ms (`[80, 100, 160, 60]`), one value for every frame, or holds (`{"2": 160, "5": 200}`). Durations go into the sheet JSON (`frames[].duration`), the GIFs and the Unity clips. Keyframe `t` is still measured in frames, not time.

Keyframe form: `[[t, value], ...]` or `{"keys": [...], "ease": "linear|smooth|in|out|step"}`. When looping, frame `i` samples at `t = i/frames` and the last key interpolates back to the first, so `[[0, a], [0.5, b]]` makes a smooth a→b→a cycle. Non-looping animations sample at `t = i/(frames-1)`.

Transform order per part: scale → rotate around `pivot` → translate by (`x`, `y`) → then the parent's transform.

Derived animations: `{"from": "walk", "flip_x": true}` copies another animation (frames, fps, loop, tracks; any key you add overrides it) and then post-processes the frames: `flip_x` mirrors them, `reverse` plays them backwards, `pingpong` appends the reverse (without repeating the ends).

### Gameplay events

Character sheets (any sheet with an `idle` or `stand` animation plus other actions) get `meta.animator`, the Animator layout the Unity importer builds, and `meta.events`, a list of `{"tag", "frame", "name"}`. Events are filled in automatically: `strike` on the attack frame that reaches furthest forward (`attack`, `slash`, `punch`, `kick`, `combo`, `bite`, `smash`…), `spawn` on `shoot`, `cast`, `throw` and `spell`, `hit` on the first frame of `hurt` and `death`, `ground` on the last death frame and `takeoff` on frame 1 of `jump`. Actor specs keep their own `meta.actor.events`. Add or move events in the spec; they win over the defaults for that animation:

```jsonc
"events": {
  "attack": [{"frame": 3, "name": "strike"}, {"frame": 1, "name": "swing_sfx"}],
  "cast":   [{"frame": 4, "name": "spawn"}]
}
```

Animation names decide the Animator role: `idle`, `walk`, `run` (and `stand`, `move`, `sprint`) are locomotion driven by `Speed`; a direction suffix (`_down`, `_up`, `_left`, `_right`, `_side`, diagonals, `N`/`S`/`E`/`W`) groups clips into one state per action; looping actions become bools (`Stun`, `Block`); non-looping ones become triggers (`Attack`, `HeavyAttack`); and `death` / `die` becomes the `Dead` bool.

### Hurtboxes, hitboxes and footprints

Every frame of a character sheet gets `hurtbox: [x, y, w, h]` (cell pixels, top-left origin): the body without thin parts such as weapons, ears or smears. It stays the body of the animation's first frame during attacks and follows each frame in locomotion, jumps and deaths. Frames from each `strike` event (and the next one) get `hitbox`: the opaque pixels past the body's front edge, or an area half the body's size just ahead of it. Floor props in interior atlases get `footprint`, the bottom band of the sprite, which the Unity importer turns into the physics shape.

## Variants: recolours and effects

- `"recolors": {"<name>": {"<palette key>": "<key or #hex>", ...}}` → `<sprite>_<name>_sheet.png/.json` (+ state PNGs). Exact colour swap of the rendered frames, so it also affects shading that used those colours.
- `"effects": {"flash": c, "silhouette": c, "outline_only": c}` (`true` = defaults white / black / white) → hit-flash, solid silhouette and outline-only sheets with the same layout as the base sheet.

The preview shows the first frame of every variant.

## Tilesets

```jsonc
{"name": "grass", "size": [32, 48], "scale": 2, "tileset": {"tile": 16, "columns": 8, "preview_background": "8"}, "parts": [...]}
```

Canvas = `[2*tile, 3*tile]`, RPG Maker A2 layout: `(0,0)` thumbnail, `(1,0)` inner corners, rows 1–2 a 2×2 island. Output: `<name>_tileset.png` (47 blob tiles in `columns` columns), `<name>_tileset.json` with each tile's `mask` (N=1 NE=2 E=4 SE=8 S=16 SW=32 W=64 NW=128; corners count only when both adjacent edges are set) and `meta.lookup` (any 8-neighbour mask 0–255 → tile index), and a preview with an autotiled demo map. Animations are ignored. `meta.rule_tiles` holds a Unity Rule Tile definition (see *Interior block*).

## Interior block

A whole room-builder pack from one spec: walls, floors, the room border (ceiling) autotile and furniture, designed on a 16 px tile and exported at several sizes. No `size` or `parts` needed; the palette defaults to `forge`.

```jsonc
{"name": "home", "palette": "forge", "interior": {
  "export_scales": [1, 2, 3],            // 16, 32 and 48 px tiles (nearest-neighbour upscales of the 16 px design)
  "outline": "m0",                       // one outline colour for every prop and trim
  "border": {"fill": "m1", "line": "m0", "shade": "m2", "inset": 3},   // room border / ceiling, 47-tile blob
  "walls": {"cream": {"pattern": "panel", "ramp": ["n0","n1","n2","n3"], "accent": ["d0","d1","d2","d3"],
                      "trim": ["m0","n3","n2"], "baseboard": ["m0","d1","d2","d3"], "rows": 2, "variants": 2}},
  "floors": {"oak": {"pattern": "planks", "ramp": ["d0","d1","d2","d3"], "variants": 2}},
  "props": {"bed": {"kind": "double_bed", "color": ["b0","b1","b2","b3"]}, "plant": {}},
  "demo": true, "columns": 16
}}
```

- `walls.<id>`: `pattern` plain | stripes | vstripes | dots | wood | panel | bricks | tiles; `ramp` (3-4 colours dark → light, required); optional `accent` (stripes, dots, panel), `trim`, `baseboard`, `rows` (1-4 tiles), `variants`, `seed`.
- `floors.<id>`: `pattern` planks | herringbone | parquet | checker | tiles | bricks | stone | carpet | mosaic; `ramp` (required); optional `accent` (checker, mosaic), `variants`, `seed`. Every floor tile is seamless.
- `props.<id>`: `kind` (defaults to the id) and colour ramps: `color` (cloth or body), `wood`, `metal`, `linen`, `glass`, `leaf`, `pot`, `books` (list of colours), `accent` (handles, frames), `frame`, `top`, `cloth` (tablecloth on a table); `seed` for bookshelves; `tiles: [w, h]` resizes a rug, shelf or counter. Sizes in tiles: bed 1×2, double_bed / sofa / table / desk / wardrobe / dresser / tv / bathtub 2×2, rug 3×2, window / shelf 2×1, nightstand / painting / clock / table_lamp / crate 1×1, the rest 1×2.

Outputs for each export size `S` (16 × scale):

- `<name>_<S>_atlas.png` + `.json`: `sprites[]` with `name`, `x`, `y`, `w`, `h`, `pivot` (props `[0.5, 0]`, tiles centred), `group` (floor / wall / prop), `set`, `variant`, `row` for wall rows, `kind` and `place` (floor or wall) for props; `meta.tile`, `meta.unity.ppu` (= S) and `meta.rule_tiles`. Sprite names: `<name>_<S>_floor_<id>_<v>`, `<name>_<S>_wall_<id>_<v>_r<row>` (row 0 = top trim), `<name>_<S>_wall_<id>_fill` (plain face for taller walls), `<name>_<S>_prop_<id>`.
- `<name>_<S>_border_tileset.png` + `.json`: the 47-tile border in the tileset format, with its own Rule Tile.
- `<name>_<S>_demo.png` (an autotiled two-room layout with the props) and `<name>_preview.png`.

`meta.rule_tiles[]`: `{"name", "kind": "floor" | "wall" | "blob", "default", "rules": [{"sprites": [...], "output": "single" | "random", "neighbors": [dx, dy, type, ...]}]}` with Unity's tilemap axes (y up) and `type` 1 = This, 2 = NotThis. Floors pick randomly among their variants; walls use the top row where nothing is above, the baseboard row where nothing is below, rows in between counted from the top and the plain face for anything taller; the border uses one rule per blob mask.

## Scenery block

A level kit from one spec: terrain autotiles in several themes, background versions, platforms, sky, skyline, facades, props, item icons, pickups and night versions. No `size` or `parts` needed; the palette defaults to `forge`.

```jsonc
{"name": "meadow", "palette": "forge", "scenery": {
  "export_scales": [1, 2, 3],          // 16, 32 and 48 px
  "outline": "ink",
  "side": {"themes": ["spring", "winter", {"rust": {"base": "industrial", "cap": ["r0","w1","r2","r3"]}}],
           "curves": true,              // also a rounded-corner set per theme
           "platforms": true,           // platforms, pillars and a bridge
           "background": [{"name": "bg", "darken": 0.45}, {"name": "violet", "darken": 0.4, "tint": "p2", "amount": 0.45}],
           "far": true},                // seamless far-background tile per theme
  "topdown": {"themes": ["dirt", "water", "plateau"], "curves": true, "ground": ["g1","g2","g3","g4"]},
  "sky": {"ramp": ["b1","b2","a2","a3"], "night_ramp": ["ink","b0","p0","p1"], "height": 160},
  "skyline": {"layers": 3, "width": 256, "height": 96, "ramp": ["p0","p1","m1"], "tint": "c3", "windows": "o1",
              "pieces": 6},              // buildings drawn one by one, then assembled into each layer
  "foreground": {"color": "ink", "width": 256, "height": 48},
  "facades": ["brick", "glass"],        // or {"brick": {"wall": [...], "trim": [...], "awning": [...]}}
  "props": ["pine", "barrel", {"kind": "lamp", "id": "lamp_tall"}, {"kind": "torch", "animate": false}],
  "animate": true,                       // living props and skyline (default true)
  "items": {"sword": ["iron", "gold"], "potion": ["red", "blue"]},
  "pickups": ["coin", "gem"],
  "night": {"darken": 0.42, "tint": "b0", "amount": 0.45},
  "demo": true, "columns": 16
}}
```

- Side theme fields: `cap` (surface ramp, 4 colours, or null for none), `body` (4 colours), `pattern` dirt | stone | bricks | panels | cracks | ice | sand | water | grass | flagstone, `deco` (specks on the cap), `glow` (vein colours that stay lit at night), `seed`. Top-down theme fields: `body`, `edge` path | water | cliff, `top` (plateau grass), `pattern`.
- Props take colour overrides: `wood`, `leaves`, `stone`, `metal`, `glow`, `red`; `seed`; `animate: false` keeps one prop still.
- Living props: pine, round_tree, palm, bush, flowers, grass_tuft and mushroom sway (base fixed), vine and chain swing, torch flickers, lamp buzzes (night, when it is lit) and traffic_light cycles green, amber, red. At night the nearer skyline layers get 4 frames with windows switching and antenna lights blinking.

Outputs for each export size `S` (and again with `_night` after `S` when `night` is set):

- `<name>_<S>_side_<theme>[_curves][_<bg>]_tileset.png` + `.json` and `<name>_<S>_top_<theme>[_curves]_tileset.png` + `.json`: 47-tile sets in the tileset format with `meta.rule_tiles` and `meta.scenery` (view, theme, curves, layer, lighting).
- `<name>_<S>_atlas.png` + `.json`: platforms, pillars, bridge, ground tile, facades, props and every skyline building as its own piece (`skyline<i>_building<j>`, group `skyline`); sprites carry `group`, `set`, `part` / `kind` and `place`.
- `<name>_<S>_items_atlas.png` + `.json`: one row per shape; sprites carry `shape` and `material`.
- `<name>_<S>_prop_<id>_sheet.png` + `.json`: one looping clip per living prop (tag `sway`, `swing`, `flicker`, `buzz` or `signal`), with `meta.scenery` (kind, motion) and the prop's pivot in `meta.unity`.
- `<name>_<S>_sky_sheet`, `_skyline<i>_sheet`, `_far_<theme>_sheet`, `_foreground_sheet` (+ a single still `_layer.png` each; a living skyline sheet has a looping `layer` clip) with `meta.background` (depth, role, seamless) for the parallax prefab; `<name>_<S>_skyline_composite.png`.
- `<name>_<S>_pickups_sheet.png` + `.json`: one row per pickup, 8 looping frames.
- `<name>_<S>_side_demo.png`, `<name>_<S>_top_demo.png`, `<name>_side_demo.gif` (the living side scene, by day and as `<name>_night_side_demo.gif`) and `<name>_preview.png`.

## Actor block

Animated characters, enemies and animals drawn by code. No `size` or `parts` needed; the palette defaults to `forge`. `actor` is one object or a list.

```jsonc
{"name": "party", "actor": [
  {"name": "knight", "kind": "humanoid", "view": "side", "mirror": true,
   "size": [40, 40],                       // cell, 16..96 px (side 40x40, top-down 32x32 by default)
   "hair": "short",                        // short | long | spiky | bald | ponytail
   "hat": "helmet", "plume": true,         // none | helmet | hood | wizard | band | horns
   "weapon": "sword", "shield": true, "cape": true,  // none | sword | axe | spear | staff | dagger | bow | hammer
   "element": "fire",                      // colour of casts and projectiles: fire ice poison arcane light shadow nature water blood electric
   "colors": {"top": "c", "metal": "m", "cape": "r"},   // ramp letters, palette keys or #hex per slot
   "actions": {"IDLE": 10, "RUN": 16, "ATTACK": 7, "HURT": 3,
               "Finisher": {"frames": 10, "motion": "combo", "fps": 16}},
   "slash": "vertical",                    // or horizontal (top-down default)
   "shadow": "separate"},                  // separate | baked | none
  {"name": "hero", "view": "topdown", "directions": 8, "naming": "action_Direction", "dir_names": "words"},
  {"name": "Mushroom", "kind": "mushroom", "variant": 0,
   "actions": {"Idle": 6, "Hit": 3, "Die": 10, "AttackWithStun": {"frames": 10, "motion": "attack_stun"}}},
  {"name": "deer2", "kind": "animal", "species": "deer", "variant": 1}
]}
```

- Humanoid motions: idle, walk, run, jump, attack, attack2, combo, cast, shoot, hurt, stun, dash, block, cheer, death, death_normal. Animal motions: idle, walk, run, attack, hurt, stun, death, special. Mushroom motions: idle, walk, run, attack, combo, hurt, stun, attack_stun, death. Aliases: hit, damage → hurt; die, dead → death; slash → attack; move → walk.
- Colour slots: skin, hair, top, bottom, boots, metal, accent, wood, cape (humanoids); fur, belly, hoof, horn, beak, tusk, tip (animals); cap, spots, stem, feet, spore (mushroom).
- Other keys: `portrait` (humanoids, default true), `gif` (default true), `outline` (palette key), `naming` Name-Action | action_Direction | name_action, `dir_names` words (Down, UpRight...) | compass (S, NE...).

Outputs per actor:

- `<actor>_sheet.png` + `.json`: one row per action (and per direction), `meta.actor` with directions, actions (frames, motion, label, loop) and `events` (`strike`, `spawn`, `hit`, `takeoff`, `ground`, `stun` frames), `meta.unity` with PPU and pivot.
- `<actor>_shadow_sheet` (`layer_of`), `<actor>_flash_sheet` (`variant_of`), `<actor>_stunfx_sheet` (`overlay_for`) and, with cast or shoot, `<actor>_projectile_sheet` (fly, impact).
- `strips/<actor>/…png` per action and direction, with `_Shadow` strips for jump, cheer and deaths; `grids/<actor>_<action>_grid.png` for multi-direction actors; `gifs/<actor>_<action>.gif`; `<actor>_portrait.png` and `_portrait_framed.png`.
- `<name>_preview.png`: every actor and action on one checkerboard.

## UI kit block

A whole UI kit from one spec, drawn at 1x. No `size` or `parts` needed; the palette defaults to `forge`. Every section is on unless set to `false`; a list sets the section's items, an object its options.

```jsonc
{"name": "scifi_ui", "uikit": {
  "materials": ["steel", "dark", "bronze"],      // steel dark bronze gold wood stone, a palette key or #hex
  "colors": ["red", "yellow", "blue", "green"],  // red orange yellow green cyan blue purple white, a key or #hex
  "outline": "ink",
  "buttons": {"sizes": [[32, 12], [48, 16]], "states": ["normal", "hover", "pressed", "disabled"]},
  "icon_buttons": ["left", "right", "up", "down", "plus", "minus", "close", "check", "play", "pause"],
  "round_buttons": {"size": 14},
  "toggles": {"size": [24, 12], "color": "green"},
  "checkboxes": {"size": 10},
  "bars": {"length": 48, "thickness": 7, "style": "slant", "levels": [100, 75, 50, 25, 0],
           "segments": 0, "vertical": true, "material": "steel"},
  "frames": {"sizes": [16, 24, 32], "colors": ["white", "cyan"], "corners": true},
  "panels": {"size": 32},
  "gems": {"size": 13, "arrows": ["none", "up"], "orbs": true},
  "badges": ["shield", "crest", "wings", "crest_wings"],
  "stars": {"size": 13}, "hearts": {"size": 11}, "leds": {"size": [7, 4]},
  "spinners": {"list": ["segments", "petals", "dots"], "size": 24, "colors": ["white"]},
  "reference_resolution": [480, 270], "columns": 256
}}
```

Outputs:

- `<name>_atlas.png` + `.json` (`meta.kind` `ui_kit`, `unity.ppu` 100): every piece as a named sprite `<name>_<piece>` with `group` and its material, colour, state or level. 9-slice pieces (buttons, bar frames and fills, glow frames, panels) carry `border` in Unity order (L, B, R, T) and `nine_slice` as (L, T, R, B).
- `pieces/<name>_<piece>.png`: one PNG per piece, for engines without atlas import.
- `<name>_toggle_<material>_sheet` (`turn_on`, `turn_off`) and `<name>_spinner_<style>_<color>_sheet` (`spin`, looping), with `meta.ui`.
- `<name>_preview.png`: the atlas, stretched 9-slice tests and the spinner frames.

## Cards block

A card-battle hand (Clash Royale style) from one spec: card frames per rarity, cost drops, sample cards with their states, an elixir bar and the effects around a hand. No `size` or `parts` needed; the palette defaults to `forge`.

```jsonc
{"name": "cards_arena", "cards": {
  "size": [40, 52],                                   // card w 32..96, h 40..128, taller than wide
  "rarities": ["common", "rare", "epic", "legendary"],  // frames and banners to draw
  "cards": [{"name": "Knight", "cost": 3, "rarity": "common", "portrait": "art/knight.png"}],
  "elixir": {"segments": 10, "segment_width": 10},   // or false
  "elixir_color": "#c43c9a", "outline": "ink", "portrait_bg": "s0",
  "back": true, "states": true, "vfx": true,
  "reference_resolution": [270, 480], "columns": 256
}}
```

Names use a 3x5 capital font (A-Z, 0-9, space, `- . ! '`, accents dropped); lint warns when a name is wider than the banner. `portrait` is a PNG relative to the spec, cropped to its art and fitted into the window (scaled up by whole steps when small, down when big); cards without one get a placeholder figure in their rarity colour.

Outputs:

- `<name>_atlas.png` + `.json` (`meta.kind` `card_kit`, `unity.ppu` 100, `meta.card` with the window and banner boxes): `frame_<rarity>` (with `window` [x, y, w, h] for your own portraits), `banner_<rarity>`, `cost_drop` and `cost_0`...`cost_10`, `card_back`, the overlays `selected` (3 px larger on each side), `disabled` and `cooldown`, every sample card as `card_<name>` and `card_<name>_disabled` (grey), and the elixir bar: `elixir_bar_frame` (with the `slots` x positions and `slot_y`), `elixir_segment`, `elixir_bar_0`...`elixir_bar_<segments>` and `elixir_drop`.
- `pieces/<name>_<piece>.png`: one PNG per piece.
- Sheets: `selected_pulse` (looping glow), `cooldown` (clock wipe from covered to clear), `elixir_segment_fill` (one segment filling), `elixir_full` (shine on the full bar), `tap_ripple` (screen tap, UI), `deploy_puff` (ground dust where a card lands, world PPU from the spec or game style, pivot at the ground) and `legendary_shimmer` (looping shine over the legendary frame).
- `<name>_preview.png`: the atlas and a hand showing normal, selected, disabled and cooldown cards over a partly filled bar.

## Magic block

Spell effects recoloured per element, drawn at 1x. No `size` or `parts` needed.

```jsonc
{"name": "spells", "magic": {
  "elements": ["fire", "arcane", "ice", "nature", "earth", "wind", "spirit", "blood", "void"],  // default; or "all"
            // presets also include holy, lightning, poison; custom: {"name": "acid", "ramp": ["#102010", "#40a020", "#c0ff60"]}
  "ppu": 32,          // Unity pixels per unit for every sheet
  "gif": true,        // one GIF per effect with every element playing side by side
  "effects": [
    {"id": "nova", "style": "pinwheel", "size": 64, "frames": 17, "fps": 15, "seed": 7},
    {"id": "flare", "style": "burst"},
    {"id": "pillar", "style": "beam", "size": 48, "frames": 16, "elements": ["holy", "ice"]},
    {"id": "vortex", "style": "vortex", "phases": {"initial": 3, "loop": 12, "end": 4}},
    {"id": "portal", "style": "portal", "phases": {"initial": 3, "loop": 12, "end": 5}},
    {"id": "bolt", "style": "projectile", "size": 32, "phases": {"initial": 2, "loop": 8, "impact": 7}}
  ]
}}
```

Outputs, per effect:

- `<name>_<id>_sheet.png` + `.json`: square cells. One-shot styles have one row per element with a tag named by the element (no loop). Phased styles have three rows per element: `<element>_initial`, `<element>_loop` (loops) and `<element>_end` (`<element>_impact` for projectiles). `meta.vfx` holds `blend: additive`, `layer: front`, `phased`, `end_phase` and `elements`; `meta.unity` the PPU and the pivot (centre, or the ground line for beams).
- `<name>_<id>.gif`: every element playing together on a dark background (intro, the loop twice and the end for phased styles).
- `<name>_preview.png`: every sheet on a dark background (phased sheets show their first two elements).


```jsonc
"image": {"path": "ref.png", "crop": [0, 0, 128, 128], "size": [24, 24], "origin": [4, 2],
          "resample": "box", "quantize": true, "keys": ["0", "7", "6", "5", "c"], "alpha_threshold": 128}
```

`path` is relative to the spec file. The picture is cropped, resized (`box` for photos/AI images, `nearest` for pixel art), alpha-thresholded and snapped to the nearest palette colour (or only to `keys`; `quantize: false` keeps its colours). Shapes and pixels of the same part are drawn on top.

## VFX

`"vfx"` marks an effect: lint runs the VFX checks (blend and layer set, no outline on energy, white-hot core, clusters not noise, organic shapes, fast-in/slow-out, no anticipation on impacts, dissipation, seamless loops, hollow centre), `meta.vfx` goes into the JSON, and the Unity importer builds `<name>_VFX.prefab` (additive material, GroundFX/VFX sorting layer, `SpriteForgeVFX` player). For spell packs recoloured per element, use the *Magic block* above.

- `blend`: `additive` (light, fire, magic, sparks) or `normal` (smoke, dust, liquids). `layer`: `front` or `back`.
- `energy` (default: true when additive): requires a white-hot core and no outline. `impact`: applies the fast-in / no-anticipation checks to an animation whatever its name (names like hit, explosion and slash get them anyway). `hollow` (default true): checks that the centre opens up.

Particles (part field `particles`, drawn every frame in the cell, unaffected by the part's transform): `count`, `origin` [x, y], `spread` (random start offset), `angle` [min, max] degrees (0 = right, 90 = down, -90 = up), `speed` [min, max] px/frame, `drag` (0–1 slow-down per frame), `gravity` (px/frame², negative = rising embers), `life` [min, max] frames, `start` [min, max] spawn frame, `size` (list to pick from: 1, 2), `colors` (by age, hot → cool), `floor` (y where they die), `wrap` (cycle for looping animations), `seed`. A part may have `particles` plus shapes.

## Forge palette, kit and per-part outlines

- `"palette": {"$base": "forge"}` loads named material ramps (`g0..g4` grass, `l0..l5` leaves, `s0..s4` stone, `w0..w3` wood, `r0..r3` roof, `a0..a3` water, `k0..k3` skin, `m0..m4` metal, `o0..o2` gold, `c0..c3` red, `b0..b3` blue, `p0..p3` purple, `d0..d3` dirt, `n0..n3` bone, `e0..e3` goblin, `ink`, `wh`, `shadow` = translucent ink). Add single-character aliases for `pixels` rows.
- Part field `"self_outline": true` outlines that part on its own, after its transform, with the spec outline colour, so it keeps a line where it overlaps other parts. Lint skips the "doubles" check for such specs.
- `spriteforge.py kit <out.json> [--preset P] [--head --top --body --arms --legs --weapon --shield --skin --hair --primary --secondary --metal --role --name]` writes a complete chibi spec (`kit --list` for the options). The spec records its choices under `"kit"`. Monster presets (slime, bat, ghost, mushroom, wisp) accept the colour options.
- Character fields used by the kit: `"body": "creature"` (whole-body lunges and floating bobs, so lint skips the smear and head-bob rules), `"max_colors"` (raise the 12-colour hint), `"strike_frame": {"attack": 1}` (mark the hit frame instead of guessing it from the widest frame).

## Character block and layers

`"character": {"genre": "platformer" | "topdown" | "isometric" | "brawler" | "mobile", "role": "player" | "enemy" | "npc"}` turns on the character checks:
- required animations per genre (enemies and NPCs only need idle, a move and hurt/death; an `effects.flash` sheet counts as hurt);
- 6–12 colours, and a chibi head (part `head`) at ≤ 40 px;
- player actions strike within 120 ms, enemy attacks telegraph for 200+ ms;
- scarves, capes, hair and tails use `delay`;
- an idle that bobs the whole head should use `shade` instead;
- genre extras: top-down views and head bob, isometric front/back views and shadow layer, brawler size, 3-hit combo and hitstop, mobile 2–4 frame loops and squash & stretch.

`"layers": {"<name>": [part ids]}` exports `<spec name>_<name>_sheet.png/.json` containing only those parts, with the same cells, frame names (`<spec name>_<name>_<anim>_<i>`) and durations. The base sheet and its recolour variants leave those parts out; the preview and the GIFs keep them. A layer named `shadow` gets no outline. The JSON carries `layer_of` and `layer`.

## Background block

`"background"` marks a backdrop layer: lint runs the background checks (contrast and saturation by depth, haze for far layers, no outline, seamless edges, detail density, slow loops, no baked particles). Specs rendered together with the same `scene` also get scene checks (3–5 layers, colours approach the sky with distance). `meta.background` goes into the JSON, and Unity builds `<name>_BG.prefab`.

- `depth`: 1 = farthest sky … 0 = gameplay plane … −1 = foreground. It is also the parallax factor in Unity.
- `haze`: `{"color": <sky/fog colour>, "amount": 0..1}` pulls every colour toward the sky (atmospheric perspective).
- `role`: `sky` (sky, moon, clouds: no contrast/haze checks), `layer` (default), `foreground` (dark silhouettes allowed), `prop` (waterfall, torch, firefly: no seam or density check, not part of the scene count).
- `seamless` (default true): the layer repeats horizontally (Tiled 3× prefab, Wrap Mode Repeat).
- `scroll`: auto-scroll in px/s for clouds and fog (code, not frames).

Tilesets: `"tileset": {"tile": 16, "variants": 3}` renders every blob tile 3 times from frames 0..2 of the first animation (alternate grass, cracks, flowers). The sheet stacks the variants, and every tile in the JSON has `"variant"`.

## UI block

`"ui"` marks a spec as UI: lint runs the UI checks (scale 1, grid, states, contrast, colour hierarchy, icon sizes, pixel fonts, transition length, cursor animation), `meta.ui` goes into the sheet JSON, and the Unity importer makes its clips drive `UnityEngine.UI.Image` instead of `SpriteRenderer`. `reference_resolution` documents the native UI resolution, `grid` is the alignment step (default 4), and `"role": "fill"` marks inner pieces (bar fills) whose size comes from their frame. A `.ttf` in a `text` shape should give `font_native` (its design pixel size) with `font_size` a multiple of it.

## Drop shadow

`"drop_shadow": {"color": "0", "offset": [0, 1]}` paints the whole silhouette (outline included) in `color`, shifted by `offset`, behind the art. It is drawn inside the canvas, so leave the rows or columns it needs free.

## Margin

`"margin"` adds transparent room around the design canvas: an int, or `[left, top, right, bottom]`. Part coordinates and pivots stay in canvas coordinates, and the output cell is `(size + margin) × scale` (max 256). Parts are still drawn inside the canvas and only moving or rotating content uses the margin. Not available with `nine_slice` or tilesets.

## Normal maps

`"normal_map": true` (or `{"bevel": 3, "relief": 0.35, "strength": 1.6}`; also in the game style, or `render --normals`) writes `<name>_sheet_normal.png` next to each sheet and `<name>_atlas_normal.png` next to interior and scenery atlases. Height comes from the distance to the silhouette edge (`bevel`, 1-8 px) mixed with the colour's brightness (`relief`), then Sobel slopes (`strength`); one normal per art pixel, so `scale` keeps the grid. Repeating floor, wall and ground pieces get no bevel on their border, so tiles stay seamless. Flash, silhouette and shadow sheets get none. The Unity importer imports them as normal maps (Point, no compression) and sets them as the sheet's `_NormalMap` secondary texture for URP 2D lights.

## Game style (`game_style.json`)

A style file shared by every asset of a game. It is picked up automatically from the spec's folder or up to three folders above; `"style": "<path>"` names one, `"style": false` ignores it. Keys: `name`, `palette` (used by plain specs that set none; whole-sheet generators keep the forge palette), `unity` (merged under the spec's `unity`; its `ppu` also applies to actors and to `magic` when they set none), `outline`, `scale`, `drop_shadow`, `margin`, `max_colors` (the character colour budget), `sizes` (role → `[w, h]`), `light` and `notes` (free text for the art direction). Spec values always win.

`"role"` (top level, or `character.role`) names what a sprite is for (`player`, `enemy`, `npc`, `prop`, `icon`...). It goes into the sheet JSON (`meta.role`) with `meta.style`. Lint warns when the cell size differs from `sizes[role]`, when colours exceed `max_colors`, or when a spec with its own palette uses colours outside the style palette. `spriteforge.py audit <folder> [--style file] [--strict]` checks every SpriteForge JSON in a folder: one pixel size for the whole world (PPU divided by `scale`, UI excluded), PPU and cell size against the style, and palette conformity of each base sheet.

## Unity

`"unity": {"ppu": 16, "pivot": [0.5, 0.06]}` → `meta.unity`. `ppu` is in design pixels (use your tile size for every sprite of the game) and is multiplied by `scale` in the JSON. `pivot` is 0–1 of the cell (margin included), with a bottom-left origin, and goes between the feet for characters. The importer (`unity/SpriteForgeImporter.cs`, installed with `spriteforge.py install-unity <project>`) uses both. Without them: PPU 100, pivot at the centre.

Mobile keys (also in the game style, where they reach every generator's JSON too):

- `"compression"`: `"none"` (default: uncompressed, your own platform overrides are left alone), `"auto"` (ASTC 4x4 for textures of 512 px or more, RGBA32 below), `"astc4"`, `"astc6"`, `"etc2"` or `"rgba32"`. The importer writes the Android and iOS overrides.
- `"max_size"`: a power of two (e.g. `1024`, `2048`). Long animations wrap onto more rows so no side of the sheet passes it; the tag keeps its first `row` and gets `"rows"`, and each frame keeps its own rect. Lint warns when a sheet passes 2048 px on a side without it.

The importer always sets the texture's max size to the next power of two of the sheet (2048 at least), so Unity never shrinks a big sheet. *Tools → SpriteForge → Build Game Sprite Atlases* packs every SpriteForge texture into `Assets/SpriteForgeAtlases/Characters`, `Environment`, `UI` and `VFX.spriteatlas` (Point, padding 2, no rotation, 2048 max, the group's compression on Android and iOS); scrolling background layers and sheets over 2048 px stay unpacked. Running it again adds new sprites to the same atlases.

## Lint

`render` adds a `lint` list to its output, and `spriteforge.py lint <spec...>` prints it. It covers more than 16 colours, pure black or white, art touching the left/right/top edge, pixel mass changing between frames, feet leaving the ground row in idle/walk/run, the pivot sitting away from the feet, uniform timing in attack/jump animations, isolated pixels, L-corner doubles on the outline, dithering on small sprites, a missing `unity` block, and sheets over the 2048 px mobile limit or bad `compression` / `max_size` values. Warnings are hints: fix them or say why the case is intentional.

## UI states

Single-frame animations are exported as separate PNGs (`<name>_<anim>.png`), which is how UI states are made:

```jsonc
"parts": [{"id": "bg", "variants": [ {...normal...}, {...hover...}, {...pressed...}, {...disabled...} ]}],
"animations": {
  "normal":   {"frames": 1, "tracks": {"bg": {"variant": 0}}},
  "hover":    {"frames": 1, "tracks": {"bg": {"variant": 1}}},
  "pressed":  {"frames": 1, "tracks": {"bg": {"variant": 2}}},
  "disabled": {"frames": 1, "tracks": {"bg": {"variant": 3}}}
}
```

## 9-slice

`"nine_slice": [left, top, right, bottom]` in design pixels (scaled with `scale` in the outputs). Corners stay fixed; edges and centre stretch. The JSON gets `meta.nine_slice`, `meta.unity_border_LBRT` (Unity's L, B, R, T order) and `meta.godot_patch_margins`; the preview adds a stretched test plus slice guides.

## Outputs

- `<name>_sheet.png` + `<name>_sheet.json`
- `<name>_<anim>.png` for each single-frame animation (states, icons)
- `<name>_<anim>.gif` for each animation with 2+ frames
- `<name>_<variant>_sheet.png` + `.json` for each recolour / effect
- `<name>_preview.png`, and `frames/` with `--frames`
- tilesets: `<name>_tileset.png` + `.json` and `<name>_preview.png`
