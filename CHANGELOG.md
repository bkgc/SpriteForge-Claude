# Changelog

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

## 0.2.0
- Game UI: `bevel`, `gradient` and `text` (built-in 5x7 pixel font or a .ttf pixel font) shapes.
- 9-slice support (`nine_slice`) with Unity/Godot border metadata and a stretched preview with guides.
- Single-frame animations export one PNG each (button states, icon sets).
- Render several specs at once (UI kits).
- UI examples: button, panel, icon set, banner.

## 0.1.0
- First version: JSON spec → pixel-art sprites and animations up to 256x256 (spritesheet PNG + JSON, GIFs, frames, preview).
