#!/usr/bin/env python3
"""Compare the probe frame to an independent projection of the Vector arena."""
from pathlib import Path
from PIL import Image
from emulator import Emulator
from assets import ARENA, original
import struct
ROOT = Path(__file__).resolve().parents[1]


def main():
    resources = original()
    ids = {".": 0, "#": 1, "~": 2, "=": 3, "*": 4}
    rows = [[ids[cell] for cell in row] for row in ARENA]
    padded = b"".join(bytes(row) + b"\x01" * 10 for row in rows) + b"\x01" * 32
    assert (ROOT / "build/level-map-padded.bin").read_bytes() == padded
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
    print("PASS: Vector collision map and arena probe with three rabbits, every displayed pixel")


if __name__ == "__main__":
    main()
