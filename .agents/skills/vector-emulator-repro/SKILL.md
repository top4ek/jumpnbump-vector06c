---
name: vector-emulator-repro
description: Gameplay bug, collision or input regression for the stock Vector-06C ROM.
---

# Gameplay bug, collision or input regression

1. Record ROM hash, count, layout, initial screen and key edges in retraces. Drive 2 or 3, Tab if needed, Enter, then Escape for restart. Save the last correct and first divergent frames locally.
2. Isolate a boundary with `make check-motion check-jump check-players`, `make check-reference check-interactions` or `make check-ui` as appropriate. The C reference exercises selected physics paths, not a DOS session.
3. Repeat the failing trace and adjacent cases after the fix. Confirm on the production ROM; a flat-map fixture cannot establish menu selection or live IRQ timing.
