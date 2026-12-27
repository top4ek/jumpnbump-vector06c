---
name: vector-performance
description: Cycle budget, latency or visible cadence for the stock Vector-06C ROM.
---

# Cycle budget, latency or visible cadence

1. Match build inputs, tool versions, hashes, reset state and key schedule. Use `python3 tools/profile_budget.py --frames 100 --output build/short` for one complete input cycle across both counts and layouts. Use `make profile-budget` for sustained traces.
2. Compare emulated cycles at 3 MHz. Split physics ticks, queued work, interrupts and render completions. A round-robin pass may do nothing; a sampled counter can advance more than once.
3. On the uninstrumented ROM record per-retrace changes to each moving silhouette, key-to-first-displacement and longest gap with scene context. Separate idle and occluded spans. Report changes against the baseline, not a fixed FPS target.
