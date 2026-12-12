---
description: Create and animate a pixel-art sprite or UI element (max 256px) with SpriteForge
argument-hint: <what to draw: sprite, button, panel, icon set... size, animations or states>
---

Use the sprite-forge skill to create this sprite or UI element: $ARGUMENTS

The renderer is at `${CLAUDE_PLUGIN_ROOT}/skills/sprite-forge/scripts/spriteforge.py`.
If the request leaves out size or animations, choose sensible defaults (for example 32px with idle, or normal/hover/pressed/disabled for a button) and say which you chose.
Render, review the preview image, refine it, then report the output files and the import steps for the user's engine.
