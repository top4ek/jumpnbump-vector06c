#!/usr/bin/env python3
"""User-visible movement: a held direction moves one rabbit and restores its old pixels."""
from pathlib import Path
from emulator import Emulator
ROOT = Path(__file__).resolve().parents[1]


def bounds(frame, rgb):
    points = []
    data = frame["pixels"]
    for y in range(248):  # The bottom eight rows are the score overlay.
        for x in range(0,512,2):
            offset = (y * 512 + x) * 4
            if data[offset:offset+3] == bytes(rgb):
                points.append((x // 2,y))
    if not points:
        raise AssertionError(f"Rabbit {rgb} disappeared")
    return min(x for x,y in points), min(y for x,y in points), max(x for x,y in points), max(y for x,y in points)


def main():
    with Emulator(ROOT / "build/jumpnbump.rom") as emulator:
        emulator.start_match()
        before = emulator.frame()
        red0 = bounds(before, (224,0,0))
        emulator.request(47, {"scancode": 63, "action": 1})  # Right arrow in installed legacy API
        emulator.frames(20)
        after = emulator.frame()
        red1 = bounds(after, (224,0,0))
        if not 8 <= red1[0] - red0[0] <= 25:
            raise AssertionError(f"Held right did not move rabbit: {red0} -> {red1}")
        for rgb in [(224,224,0), (224,0,192)]:
            if bounds(before,rgb) != bounds(after,rgb):
                raise AssertionError("Another player moved in response to right arrow")
        emulator.request(47, {"scancode": 63, "action": 0})
        emulator.frames(20)
        stopped = emulator.frame()
        final = bounds(stopped,(224,0,0))
        emulator.frames(20)
        if bounds(emulator.frame(),(224,0,0)) != final:
            raise AssertionError("Rabbit did not stop after release on solid ground")
    print("PASS: held direction, independent players and release through visible ROM frames")


if __name__ == "__main__":
    main()
