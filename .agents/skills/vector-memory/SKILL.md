---
name: vector-memory
description: ROM size, stack or RAM layout for the stock Vector-06C ROM.
---

# ROM size, stack or RAM layout

1. Map half-open ranges from the listing and actual generated sizes. The direct ROM starts at 0100h; subtract its length from 6F00h for current free bytes before runtime RAM. Do not count listing columns.
2. Account for runtime state, cache, tags, scratch, deepest calls and interrupt pushes below SP=7F00h. Video starts at 8000h. Check both ends of each changed range against its neighbours.
3. Inspect stack guard, lowest observed SP and overrun in the budget profile. Include overlap, cold tiles and menu transitions. Report unvisited paths, not a sampled depth as an absolute bound.
