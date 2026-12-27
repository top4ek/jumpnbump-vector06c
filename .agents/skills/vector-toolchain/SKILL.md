---
name: vector-toolchain
description: Assembler, listing or ROM startup for the stock Vector-06C ROM.
---

# Assembler, listing or ROM startup

1. Prepare the local ZIP as in README.md in each new worktree. Record `v6asm -v`, `v6emul --version` and `sha256sum vendor/jnb-src.zip`. Use the system PATH, not private binaries.
2. Run `make all` without inherited build products. Check `sha256sum build/jumpnbump.rom` and the matching listing. Resolve generated includes via Make, not copied output.
3. Run `make run`: expect 120 frames with PC inside the program and a valid SP. Use decimal `-load-addr 256` for origin 0100h. Bare `100` loads elsewhere. A zero exit with usage text is not a launch. Run `make check-startup` for reproducibility and pixel bands.
