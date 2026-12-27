#!/usr/bin/env python3
"""Check independent three-player movement and a six-key chord in the running ROM."""
from pathlib import Path
from emulator import Emulator
from verify_motion import bounds
ROOT = Path(__file__).resolve().parents[1]
COLORS = [(224,0,0), (224,224,0), (224,0,192)]


def main():
    with Emulator(ROOT / "build/jumpnbump.rom") as emulator:
        emulator.start_match()
        frame = emulator.frame()
        before = [bounds(frame,color) for color in COLORS]
        directions = [63,3,11]  # right, D, L in legacy API
        jumps = [60,22,8]       # up, W, I
        for key in directions:
            emulator.request(47, {"scancode":key,"action":1})
        emulator.frames(12)
        frame = emulator.frame()
        after = [bounds(frame,color) for color in COLORS]
        for index,(old,new) in enumerate(zip(before,after)):
            if not 1 <= new[0] - old[0] <= 14:
                raise AssertionError(f"Player {index+1} direction: {old} -> {new}")
        for key in jumps:
            emulator.request(47, {"scancode":key,"action":1})
        emulator.frames(12)
        jump = bounds(emulator.frame(),COLORS[2])
        if not jump[1] < after[2][1] - 5:
            raise AssertionError("Third player jump lost under six held keys")
        for key in directions + jumps:
            emulator.request(47, {"scancode":key,"action":0})
        emulator.frames(80)
    print("PASS: three independent directions; third jump under six-key chord; all keys released")


if __name__ == "__main__":
    main()
