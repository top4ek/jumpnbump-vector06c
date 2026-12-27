# Jump ’n Bump for Vector-06C

## Build and run

1. From the repository root, use GNU Make (4.3+ for grouped targets), Python 3, and the system `v6asm` and `v6emul`. Use Python 3 with Pillow and msgpack and a C11 `cc` for the emulator checks and host-side physics reference. For headless Linux hosts, run emulator commands under `xvfb-run -a` if they need an X display.
2. Prepare `vendor/jnb-src.zip` as described in [README.md](README.md#происхождение) and verify its SHA-256. It is a local input to the asset generator and DOS reference, not a tracked dependency. `vendor/source.txt` records upstream provenance.
3. Run `make all`. Make generates assets from `tools/assets.py` and `tools/color_assets.py`, then assembles `src/game.asm` for the 8080. The output is `build/jumpnbump.rom` with its listing and debug ELF. Keep generated files under `build/` out of commits.
4. Launch the direct-load ROM with `v6emul -rom build/jumpnbump.rom -load-addr 256 -speed 100%` or `make run`. The assembly origin is `0100h`; pass its decimal value `256`. The installed `v6emul 1.1.0.r0.g5db448a` also accepts `0x100`, but bare `100` loads at the wrong address despite the help text. No boot ROM, disk image, or EDD is needed for this port. In the menu, press `2` or `3` for player count, `Tab` for layout, `Enter` to start, and `Escape` to return.

## Checks and measurements

- Record `v6asm -v`, `v6emul --version`, the ROM hash, and the commands that ran. A successful direct launch does not prove IPC compatibility: `tools/emulator.py` explicitly requires `v6emul 2026.04.28` for its MessagePack protocol and key codes. Select that binary on `PATH` for existing checks until the adapter has been migrated and verified; do not bypass the guard.
- Use the relevant `make check-*` target for the changed behavior; `make check` is the aggregate. Use `make capture` for menu/game frames, `make profile-cost` for cycle costs, and `make profile-budget` for timed gameplay evidence. For changes to input, timing, or rendering, cover 2 and 3 players and both keyboard layouts where affected. Record the test scenario, observed ROM behavior, and unverified paths in the issue.
- Compare emulated 3 MHz cycles under matched builds and input, not host wall-clock speed. One round-robin `RENDER` pass updates at most one rabbit; report pass rate separately from per-player update intervals and physics cadence.

## Port constraints

- Target a stock Intel 8080-compatible Vector-06C at 3 MHz with 64 KiB RAM. Keep the ROM at `0100h` below runtime RAM at `7000h`, the stack below `7F00h`, and video RAM at `8000h` and above. Check the listing and ROM size for changes that affect layout or assets.
- Preserve the 352×256 logical arena, signed 16.16 physics, and 2–3-player/two-layout contract unless the issue explicitly changes them. The 256×256 display uses `B0/B1/B2/S` at `E000h/C000h/A000h/8000h`. Gameplay redraws restore B0/B1 and S while preserving B2. Keep the VI53 effects nonblocking and the physics clock independent of rendering.
- Emulator evidence does not establish hardware keyboard ghosting, tearing on a real display, or VI53 audio quality. Hardware acceptance is not currently scheduled.
- Use GitHub Issues for new work. Keep private notes, original DOS archive, generated builds, and local captures out of published changes.
