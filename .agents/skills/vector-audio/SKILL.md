---
name: vector-audio
description: VI53 effect timing or silence for the stock Vector-06C ROM.
---

# VI53 effect timing or silence

1. Trace `src/sound.asm` requests through the IRQ. Exercise jump, water, spring and stomp separately; record timer control and divisor writes, channel, cycle and duration.
2. Trigger simultaneous events, Escape and restart. Check arbitration, expiry and silence. Compare physics backlog and worst IRQ cost against an identical muted trace. Do not block the simulation.
3. Separate observed register activity from captured audible output. Record the emulator audio path and any missing evidence. Do not infer physical sound quality from emulation.
