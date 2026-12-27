#!/usr/bin/env python3
"""Jump and release through the same key-injection / rendered-frame boundary."""
from pathlib import Path
from emulator import Emulator
from verify_motion import bounds
ROOT = Path(__file__).resolve().parents[1]


def main():
    with Emulator(ROOT / "build/jumpnbump.rom") as emulator:
        emulator.start_match()
        start = bounds(emulator.frame(), (224,0,192))
        emulator.request(47, {"scancode": 8, "action": 1})  # I: FIZZ jump
        emulator.frames(12)
        rise = bounds(emulator.frame(), (224,0,192))
        if not 5 <= start[1] - rise[1] <= 55:
            raise AssertionError(f"Jump did not lift rabbit: {start} -> {rise}")
        emulator.request(47, {"scancode": 8, "action": 0})
        emulator.frames(60)
        land = bounds(emulator.frame(), (224,0,192))
        if land != start:
            raise AssertionError(f"Rabbit failed to land on the same platform: {start} -> {land}")
    print("PASS: visible jump, release and landing on original platform")


if __name__ == "__main__":
    main()
