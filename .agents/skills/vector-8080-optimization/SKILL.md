---
name: vector-8080-optimization
description: Instruction selection or hot loop changes for the stock Vector-06C ROM.
---

# Instruction selection or hot loop changes

1. Freeze the entry registers, outputs, clobbers, stack delta, flags consumed by callers and byte budget. Identify the expensive path with `make profile-cost`.
2. Compare branches, page crossings, carry states and 00h, 01h, 7Fh, 80h, FFh operands where applicable. Check live carry across INR/DCR and register preservation across IRQ entry.
3. Compare listing bytes and emulated cycle deltas on matched paths, including worst cases. Keep only changes preserving visible results and the memory budget. Nominal Intel timings alone are insufficient.
