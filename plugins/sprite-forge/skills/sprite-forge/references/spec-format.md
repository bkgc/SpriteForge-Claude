# SpriteForge spec format

```jsonc
{
  "name": "hero",                 // letters, digits, - _ ; used for file names
  "size": [32, 32],               // design canvas in pixels
  "scale": 2,                     // optional nearest-neighbour upscale; size*scale <= 256
  "palette": {"$base": "sweetie16", "x": "#ff00ff"},  // or just "pico8"
  "outline": {"color": "0", "diagonal": false},       // optional auto 1px outline
  "nine_slice": [4, 4, 4, 5],     // optional 9-slice borders [left, top, right, bottom] in design px
  "parts": [ ... ],               // drawn in order: first = back, last = front
  "animations": { ... }           // optional; default is a single still frame "idle"
}
```

Coordinates: integer pixel grid of the design canvas, (0,0) top-left, x right, y down. Pixel `i` spans `[i, i+1]`, so the centre of a 32px canvas is 16.

## Palette

- `"$base"`: `sweetie16` or `pico8`, mapped to keys `0`–`9`, `a`–`f` (`0` is the darkest colour in both).
- Any other key → `#rgb`, `#rrggbb` or `#rrggbbaa` (alpha), or `"transparent"`.
- Keys used inside `pixels.rows` must be one character. Shapes may also use raw `#hex` colours directly.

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
| `bevel` | `box`, `fill`, `light`, `dark`, `size` (bevel px, default 1), `radius`, `inset` (true = pressed look), optional `stroke` |
| `gradient` | `box`, either `colors: [c1, c2, ...]` (equal bands) or `from`, `to`, `steps`; `direction` `vertical`/`horizontal`; `radius` |
| `text` | `text`, `fill`, `pos: [x, y]` (top-left) + `align` `left`/`center`/`right`, **or** `center: [x, y]`; `size` (pixel multiplier), `spacing`, `shadow` colour, `shadow_offset`; optional `font` (path to a .ttf pixel font) + `font_size` |

Common fields: `fill`, `stroke`, `width` (stroke width, default 1). Shapes overwrite pixels (no blending), so `"fill": "transparent"` punches holes (e.g. the hole in a gear).

Built-in text font: 5×7 pixels per glyph + 1px spacing, uppercase only (lowercase is drawn as uppercase): `A–Z 0–9 . , ! ? : - + / % ( ) ' x < > = #` and space. Width = `len*5*size + (len-1)*spacing*size`, height = `7*size`.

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

Track properties (per part): `x`, `y` (offset px), `rot` (degrees, clockwise on screen), `sx`, `sy` (scale), `opacity` (0–1), `visible` (0/1, stepped), `variant` (index into `variants`, stepped).

Keyframe form: `[[t, value], ...]` or `{"keys": [...], "ease": "linear|smooth|in|out|step"}`. When looping, frame `i` samples at `t = i/frames` and the last key interpolates back to the first, so `[[0, a], [0.5, b]]` makes a smooth a→b→a cycle. Non-looping animations sample at `t = i/(frames-1)`.

Transform order per part: scale → rotate around `pivot` → translate by (`x`, `y`) → then the parent's transform.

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
- `<name>_preview.png`, and `frames/` with `--frames`
