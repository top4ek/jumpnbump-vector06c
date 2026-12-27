---
name: vector-rendering
description: Bitplanes, sprite overlap, pose or HUD damage for the stock Vector-06C ROM.
---

# Bitplanes, sprite overlap, pose or HUD damage

1. Use `make capture` for menu and match. Distinguish 352×256 logical coordinates, 256×256 display and the doubled horizontal pixels in a 512×256 IPC frame.
2. For the current compositor inspect B0/B1/B2/S at E000h/C000h/A000h/8000h. Compare background, entry, overlap and departure. B2 stays unchanged; restore B0/B1 and S including holes, shifted columns and vacated HUD strokes.
3. Run `make check-scene check-render-edges check-animation check-ui`. Confirm the affected player actually got a render turn. Record palette indices separately from final RGB.
