#!/usr/bin/env python3
"""Compare the ROM arena frame to an independent projection of the DOS resources."""
from pathlib import Path
from PIL import Image
from emulator import Emulator
from assets import original
import struct
import re
ROOT = Path(__file__).resolve().parents[1]


def main():
    resources = original()
    rows = [[int(c) for c in line.strip()] for line in resources["levelmap.txt"].decode().splitlines() if line.strip()]
    initializer = re.search(rb'char ban_map\[17\]\[22\] = \{(.*?)\};', resources['source/MAIN.C'], re.S)[1]
    # Parse by digit to accept trailing commas without sharing converter code.
    digits = list(map(int,re.findall(rb'\d+',initializer)))
    rows[9:12] = [digits[y*22:(y+1)*22] for y in range(9,12)]
    assert rows[9][12:14] == [3,1] and rows[10][11:15] == [3,1,1,1]
    assert rows[11][10:19] == [3]+[1]*8
    reference = []
    colors = [0, 8, 10, 11, 12]
    for y in range(256):
        for x in range(256):
            tile = rows[y // 16][int(x * 11 / 8) // 16]
            reference.append(9 if tile == 1 and y % 16 < 2 else colors[tile])
    gob = resources["rabbit.gob"]
    offset, = struct.unpack_from("<I", gob, 2)
    width, height, hx, hy = struct.unpack_from("<HHhh", gob, offset)
    raw = gob[offset + 8:offset + 8 + width * height]
    for (sx, sy), color in zip([(46,16), (197,0), (162,80)], [1,2,3]):
        for y in range(16):
            for x in range(12):
                rx, ry = x * 4 // 3 + hx, y + hy
                if 0 <= rx < width and 0 <= ry < height and raw[ry * width + rx]:
                    reference[(sy + y) * 256 + sx + x] = color
    palette = [(0,0,0), (224,0,0), (224,224,0), (224,0,192), (0,224,192),
               (0,0,0), (0,0,0), (0,0,0), (64,64,0), (0,192,0), (0,0,128),
               (224,224,192), (224,128,0), (0,0,0), (0,0,0), (224,224,192)]
    expected = bytearray()
    for index in reference:
        expected.extend(bytes((*palette[index],255)) * 2)
    with Emulator(ROOT / "build/arena-probe.rom") as emulator:
        result = emulator.frames(100)
        frame = emulator.frame()
        if frame["pixels"] != expected:
            bad = sum(a != b for a,b in zip(frame["pixels"],expected))
            Image.frombytes("RGBA", (512,256), frame["pixels"]).save(ROOT / "build/arena-failed.png")
            raise AssertionError(f"Arena frame mismatch: {bad} channels; {result}")
        Image.frombytes("RGBA", (512,256), frame["pixels"]).save(ROOT / "build/arena.png")
    print("PASS: original runtime arena and three rabbits, every displayed pixel")


if __name__ == "__main__":
    main()
