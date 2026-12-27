# Jump ’n Bump for Vector-06C

## Build and run

1. From the repository root, use GNU Make (4.3+ for grouped targets), Python 3, and the system `v6asm` and `v6emul`. Use Python 3 with Pillow and msgpack and a C11 `cc` for the emulator checks and host-side physics reference. For headless Linux hosts, run emulator commands under `xvfb-run -a` if they need an X display.
2. Prepare `vendor/jnb-src.zip` as described in [README.md](README.md#происхождение) and verify its SHA-256. It is a local input to the asset generator and DOS reference, not a tracked dependency. `vendor/source.txt` records upstream provenance.
3. Run `make all`. Make generates assets from `tools/assets.py` and `tools/color_assets.py`, then assembles `src/game.asm` for the 8080. The output is `build/jumpnbump.rom` with its listing and debug ELF. Keep generated files under `build/` out of commits.
4. Run `make run` for a 120-frame headless CPU dump. The ROM origin is `0100h`; pass decimal `-load-addr 256`, not `100`. A bare ROM invocation can print usage and exit successfully without running. Use `make capture` for visible menu and match evidence.

## Checks and measurements

- Record `v6asm -v`, `v6emul --version`, the ROM hash, and the commands that ran. Use system tools on `PATH`. Direct launch does not prove IPC compatibility: verify the v2 handshake, keyboard matrix, layouts and frame capture after upgrades.
- Use the relevant `make check-*` target for the changed behavior; `make check` is the aggregate. Use `make capture` for menu/game frames, `make profile-cost` for cycle costs, and `make profile-budget` for timed gameplay evidence. For changes to input, timing, or rendering, cover 2 and 3 players and both keyboard layouts where affected. Record the test scenario, observed ROM behavior, and unverified paths in the issue.
- Compare emulated 3 MHz cycles under matched builds and input, not host wall-clock speed. One round-robin `RENDER` pass updates at most one rabbit; report pass rate separately from per-player update intervals and physics cadence.

## Port constraints

- Target a stock Intel 8080-compatible Vector-06C at 3 MHz with 64 KiB RAM. Keep the ROM at `0100h` below runtime RAM at `7000h`, the stack below `7F00h`, and video RAM at `8000h` and above. Check the listing and ROM size for changes that affect layout or assets.
- Preserve the 352×256 logical arena, signed 16.16 physics, and 2–3-player/two-layout contract unless the issue explicitly changes them. The 256×256 display uses `B0/B1/B2/S` at `E000h/C000h/A000h/8000h`. Gameplay redraws restore B0/B1 and S while preserving B2. Keep the VI53 effects nonblocking and the physics clock independent of rendering.
- Emulator evidence does not establish hardware keyboard ghosting, tearing on a real display, or VI53 audio quality. Hardware acceptance is not currently scheduled.
- Use GitHub Issues for new work. Keep private notes, original DOS archive, generated builds, and local captures out of published changes.
