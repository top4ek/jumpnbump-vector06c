#!/usr/bin/env python3
"""Exercise the emulated keyboard matrix through injection and visible bars, independent of the game roster."""
from pathlib import Path
from emulator import Emulator
ROOT = Path(__file__).resolve().parents[1]


def visible_rows(emulator):
    frame = emulator.frame()
    pixels = frame["pixels"]
    rows = []
    for row in range(8):
        value = 0
        for column in range(8):
            offset = ((16 + row * 24) * 512 + column * 2) * 4
            rgb = pixels[offset:offset+3]
            if rgb == bytes((224, 224, 192)):
                value |= 1 << (7 - column)
            elif rgb != bytes((0, 0, 0)):
                raise AssertionError(f"Corrupt diagnostic color: {rgb!r}")
        rows.append(value)
    return rows


def main():
    # Matrix positions from the Vector keyboard specification, not scanner state.
    scenarios = [
        ([0], [0, 0, 0, 0, 2, 0, 0, 0]),
        ([0, 3, 22, 9, 11, 8, 62, 60], [48, 0, 0, 0, 18, 22, 128, 0]),
        # Raw eight-key matrix chords across columns/rows, not game-player modes.
        ([62,60,0,22,9,8,5,19], [48,0,0,0,66,6,144,0]),
        ([63,60,3,22,11,8,7,19], [96,0,0,0,16,19,144,0]),
        ([62,60,5,2,14,39,0,4], [48,0,0,0,106,128,0,8]),
        ([63,60,22,2,3,39,17,4], [96,0,0,0,56,0,132,8]),
    ]
    with Emulator(ROOT / "build/input-probe.rom") as emulator:
        emulator.frames(30)
        if visible_rows(emulator) != [0] * 8:
            raise AssertionError("Idle keyboard is not empty")
        for keys, expected in scenarios:
            for key in keys:
                emulator.request(47, {"scancode": key, "action": 1})
            emulator.frames(4)
            got = visible_rows(emulator)
            if got != expected:
                raise AssertionError(f"Held keys {keys}: {got}, expected {expected}")
            for key in keys:
                emulator.request(47, {"scancode": key, "action": 0})
            emulator.frames(4)
            if visible_rows(emulator) != [0] * 8:
                raise AssertionError("Released keys remain active")
    print("PASS: visible matrix bars, one and eight held keys, complete release")

if __name__ == "__main__":
    main()
