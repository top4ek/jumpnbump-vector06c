---
name: vector-emulator-debug
description: IPC, key injection or frame capture for the stock Vector-06C ROM.
---

# IPC, key injection or frame capture

1. Use `tools/emulator.py` as a context manager with a dedicated loopback port per child. Check GET_SERVER_INFO (-5) before ordinary commands. Compare the advertised protocol and command list with the [server specification](https://github.com/parallelno/v6emul/blob/5db448a/docs/ipc-protocol.md), not a binary date.
2. Start stopped. Send command 47 with v6core KeyCode and action 1, advance a positive number of frames, send action 0 and advance again. Record each edge. Use `make check-input check-layouts` after key changes.
3. Read command 11 for registers and `frame()` for borderless RGBA. Distinguish the cycle delta returned by a run from absolute CPU cycles. Verify `make capture` changes from menu to match; reap only the child you launched.
