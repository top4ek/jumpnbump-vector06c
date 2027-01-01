#!/usr/bin/env python3
"""Compare the collision grid to the source archive and the probe to its projection."""
from pathlib import Path
import struct
from PIL import Image
from emulator import Emulator
from assets import SPAWNS, original
ROOT = Path(__file__).resolve().parents[1]


def source_arena(resources):
    """Read rows directly, independently of the generator's digit scanner."""
    rows = [list(map(int, line.decode("ascii")))
            for line in resources["levelmap.txt"].splitlines()]
    initializer = resources["MAIN.C"].split(b"char ban_map[17][22] = {", 1)[1]
    lines = initializer.split(b"};", 1)[0].strip().splitlines()
    for y in (9, 10, 11):
        rows[y] = list(map(int, lines[y].rstrip(b",").split(b",")))
    assert len(rows) == 16 and all(len(row) == 22 for row in rows)
    return rows


def spawn_regions(grid):
    """Cells accepted by the source air-over-ground-or-ice spawn predicate."""
    return {(x, y) for y in range(16) for x in range(22)
            if grid[y][x] == 0 and grid[y + 1][x] in (1, 3)}


def main():
    resources = original()
    rows = source_arena(resources)
    # Guard row 16 is the runtime floor below the 16-row playfield.
    source_grid = rows + [[1] * 22]
    padded = b"".join(bytes(row) + b"\x01" * 10 for row in rows) + b"\x01" * 32
    build_map = (ROOT / "build/level-map.bin").read_bytes()
    assert len(build_map) == 17 * 22
    built_grid = [list(build_map[row * 22:(row + 1) * 22]) for row in range(17)]
    assert built_grid[:16] == rows, "Collision map does not match the source archive"
    assert built_grid[16] == [1] * 22, "Runtime guard row must be solid"

    source_spawns = spawn_regions(source_grid)
    runtime = (ROOT / "build/level-map-padded.bin").read_bytes()
    assert runtime == padded
    # Vector RESPAWN samples the same full tile grid through its padded
    # runtime map and GETTILE bottom clamp; derive that set independently.
    vector_spawns = {
        (x, y) for y in range(16) for x in range(22)
        if runtime[y * 32 + x] == 0 and runtime[(y + 1) * 32 + x] in (1, 3)}
    assert source_spawns == vector_spawns, "Full eligible spawn regions must match the source rule"
    assert source_spawns, "Source arena must contain playable spawn regions"
    # Retain the three fixed Vector starts as a separate check.
    for x, y in SPAWNS:
        if (x // 16, y // 16) not in source_spawns:
            raise AssertionError(f"Invalid source spawn region at {(x, y)}")

    # Probe frame must match an independent projection of the source arena
    # and the original rabbit.gob silhouette.
    rabbit = resources["rabbit.gob"]
    reference = []
    colors = [0, 8, 10, 11, 12]
    for y in range(256):
        for x in range(256):
            tile = rows[y // 16][int(x * 11 / 8) // 16]
            reference.append(9 if tile == 1 and y % 16 < 2 else colors[tile])
    offset, = struct.unpack_from("<I", rabbit, 2)
    width, height, hx, hy = struct.unpack_from("<HHhh", rabbit, offset)
    raw = rabbit[offset + 8:offset + 8 + width * height]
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
    print("PASS: source arena, guard row, full spawn regions, three starts and probe pixels")


if __name__ == "__main__":
    main()
