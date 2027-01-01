#!/usr/bin/env python3
"""Build Vector arena and sprite assets, including the standalone DOS probe."""
from pathlib import Path
from zipfile import ZipFile
import hashlib
import re
import struct
from color_assets import convert_background, tile_assets

ROOT = Path(__file__).resolve().parents[1]
SOURCE_SHA256 = "616a4a5a0453ade4ac59acc6da1e0150cf7805dbf4fd885b43ccc8412e0b4101"
SPAWNS = [(64, 16), (272, 0), (224, 80)]


def original():
    archive = ROOT / "vendor/jnb-src.zip"
    if hashlib.sha256(archive.read_bytes()).hexdigest() != SOURCE_SHA256:
        raise ValueError("Original archive SHA256 mismatch")
    with ZipFile(archive) as z:
        data = z.read("JUMPBUMP.DAT")
        source_main = z.read("MAIN.C")
    entries = {"MAIN.C": source_main}
    count, = struct.unpack_from("<I", data)
    for index in range(count):
        name, offset, size = struct.unpack_from("<12sII", data, 4 + index * 20)
        if offset + size > len(data):
            raise ValueError("DAT entry outside archive")
        key = name.rstrip(b"\0").decode("ascii")
        if key in ("rabbit.gob", "level.pcx", "levelmap.txt", "objects.gob"):
            entries[key] = data[offset:offset + size]
    return entries


def source_level(entries):
    """Return the original 22x16 arena for the Vector collision grid and art.

    DOS read_level() overwrites the initializer with the DAT. For the Vector
    version use the initializer's rows 9..11 to match the island in level.pcx,
    retaining the DAT spring, gap and floor below.
    """
    cells = [value - 48 for value in entries["levelmap.txt"] if 48 <= value <= 52]
    if len(cells) != 22 * 16:
        raise ValueError("Expected the DAT 22x16 levelmap")
    rows = [cells[row * 22:(row + 1) * 22] for row in range(16)]
    initializer = re.search(
        rb"char ban_map\[17\]\[22\]\s*=\s*\{(.*?)\};",
        entries["MAIN.C"], re.S)
    if initializer is None:
        raise ValueError("Missing MAIN.C ban_map initializer")
    source_cells = [int(value) for value in re.findall(rb"\d+", initializer[1])]
    if len(source_cells) != 22 * 16:
        raise ValueError("Expected 22x16 source ban_map initializer")
    for y in (9, 10, 11):
        rows[y] = source_cells[y * 22:(y + 1) * 22]
    return rows


def level(entries=None):
    return source_level(original() if entries is None else entries)


def silhouette(entries):
    gob = entries["rabbit.gob"]
    offset, = struct.unpack_from("<I", gob, 2)
    width, height, hotspot_x, hotspot_y = struct.unpack_from("<HHhh", gob, offset)
    pixels = gob[offset + 8:offset + 8 + width * height]
    canvas = [[0] * 16 for _ in range(16)]
    for y in range(height):
        for x in range(width):
            cx, cy = x - hotspot_x, y - hotspot_y
            if 0 <= cx < 16 and 0 <= cy < 16:
                canvas[cy][cx] = int(pixels[y * width + x] != 0)
    return [[canvas[y][x * 16 // 12] for x in range(12)] for y in range(16)]


# Original Vector artwork, drawn directly on an 8x12 grid for this project.
# Columns: idle/run entry, dead, remaining run phases, rise, fall.
# As before, entering a run is visually stationary until the first stride.
_RABBIT_ROWS = (
    "..#..#.. ........ ........ ........ ..#..#.. ...#.#.. .#....#.",
    "..#..#.. ........ #..#.... ........ ..#..#.. ...#.#.. .#....#.",
    "..#.##.. ........ .#..#... ##..#... ..#.##.. ...###.. ..#..##.",
    "...####. ........ ..##.#.. ..##.#.. ...####. ...####. ...####.",
    "...##.#. ........ ...####. ...####. ...##.#. ...##.#. ...##.#.",
    "..###### ........ ...##.#. ...##.#. ..###### ..###### ..######",
    "..#####. ........ ..###### ..###### .######. ..#####. ..#####.",
    ".####... ........ .######. .######. .####... .####... .####..#",
    "######.. ........ #####... #####... #####... #####.#. #####.#.",
    "######.. .#....#. #######. #######. ######.. ######.. #####...",
    ".##.#... ..####.. .##..### .##..#.. ..##.#.. .##..... .##..#..",
    ".###.##. ######## ##...... ..###.## ..###.## ##...... .##..##.",
)
_SILHOUETTES = tuple(zip(*(line.split() for line in _RABBIT_ROWS)))
RABBIT_POSES = tuple(_SILHOUETTES[i] for i in (0, 1, 0, 2, 3, 4, 5, 6))


def animation_silhouette(pose):
    """Precompute facing for the 8080; the flattened pose is symmetric."""
    rows = RABBIT_POSES[pose & 7]
    return [[pixel == '#' for pixel in (row[::-1] if pose & 8 else row)] for row in rows]


def background(tilemap):
    pixels = bytearray(256 * 256)
    colors = [0, 8, 10, 11, 12]
    for y in range(256):
        for x in range(256):
            tile = tilemap[y // 16][(x * 352 // 256) // 16]
            color = colors[tile]
            if tile == 1 and y % 16 < 2:
                color = 9
            pixels[y * 256 + x] = color
    return pixels


def planes(pixels):
    data = bytearray(32768)
    for y in range(256):
        for x in range(256):
            color = pixels[y * 256 + x]
            for bit in range(4):
                if color & (1 << bit):
                    data[(3 - bit) * 8192 + (x // 8) * 256 + 255 - y] |= 128 >> (x % 8)
    return bytes(data)


def rle(data):
    output = bytearray()
    pos = 0
    while pos < len(data):
        count = 1
        while pos + count < len(data) and data[pos + count] == data[pos] and count < 255:
            count += 1
        output.extend((count, data[pos]))
        pos += count
    return output


def ui_fonts():
    """Menu and results glyphs; bake the HUD's four even-pixel shifts."""
    glyphs = {
        " ": (0,0,0,0,0,0,0,0),
        "-": (0,0,0,124,0,0,0,0),
        "W": (68,68,68,84,84,108,68,0),
        "0": (56,68,76,84,100,68,56,0),
        "1": (16,48,16,16,16,16,56,0),
        "2": (56,68,4,8,16,32,124,0),
        "3": (120,4,4,56,4,4,120,0),
        "4": (8,24,40,72,124,8,8,0),
        "5": (124,64,64,120,4,4,120,0),
        "6": (56,64,64,120,68,68,56,0),
        "7": (124,4,8,16,32,32,32,0),
        "8": (56,68,68,56,68,68,56,0),
        "9": (56,68,68,60,4,4,56,0),
        ":": (0,16,16,0,16,16,0,0),
        "A": (56,68,68,124,68,68,68,0),
        "B": (120,68,68,120,68,68,120,0),
        "C": (56,68,64,64,64,68,56,0),
        "D": (120,68,68,68,68,68,120,0),
        "E": (124,64,64,120,64,64,124,0),
        "F": (124,64,64,120,64,64,64,0),
        "I": (56,16,16,16,16,16,56,0),
        "J": (28,8,8,8,8,72,48,0),
        "L": (64,64,64,64,64,64,124,0),
        "M": (68,108,84,84,68,68,68,0),
        "N": (68,100,84,76,68,68,68,0),
        "O": (56,68,68,68,68,68,56,0),
        "P": (120,68,68,120,64,64,64,0),
        "R": (120,68,68,120,80,72,68,0),
        "S": (60,64,64,56,4,4,120,0),
        "T": (124,16,16,16,16,16,16,0),
        "U": (68,68,68,68,68,68,56,0),
        "V": (68,68,68,68,68,40,16,0),
        "Y": (68,68,40,16,16,16,16,0),
        "Z": (124,4,8,16,32,64,124,0),
    }
    menu_ids = {char: i for i, char in enumerate(glyphs)}
    menu_index = bytes(menu_ids.get(chr(code), 0) for code in range(32, 91))
    menu_font = bytes(value for rows in glyphs.values() for value in rows)
    hud_chars = " 0123456789DFIJOTYZ"
    hud_ids = {char: i for i, char in enumerate(hud_chars)}
    hud_index = bytes(hud_ids.get(chr(code), 0) for code in range(32, 91))
    hud_font = b"".join(((row << 9) >> shift).to_bytes(2, "little")
                        for char in hud_chars for shift in (0, 2, 4, 6)
                        for row in glyphs[char])
    return menu_font, menu_index, hud_font, hud_index


def main():
    entries = original()
    tilemap = source_level(entries)
    rabbit = silhouette(entries)
    masks = bytearray()
    for shift in range(8):
        for row in rabbit:
            value = sum((1 << (23 - shift - x)) for x, pixel in enumerate(row) if pixel)
            masks.extend(value.to_bytes(3, "big"))
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    font, font_index, hud_font, hud_index = ui_fonts()
    (build / "ui-font.bin").write_bytes(font)
    (build / "ui-font-index.bin").write_bytes(font_index)
    (build / "ui-hud-font.bin").write_bytes(hud_font)
    (build / "ui-hud-font-index.bin").write_bytes(hud_index)
    (build / "level.rle").write_bytes(rle(planes(background(tilemap))))
    mono = bytearray(256 * 256)
    for y in range(256):
        for x in range(256):
            tile = tilemap[y // 16][(x * 352 // 256) // 16]
            visible = tile == 1
            if tile == 2:
                visible = y % 4 == 0
            elif tile == 3:
                visible = (x + y) % 4 < 2
            elif tile == 4:
                visible = (x + y) % 6 < 3 or y % 16 == 15
            mono[y * 256 + x] = 8 if visible else 0
    (build / "level-mono.rle").write_bytes(rle(planes(mono)))
    pixels, palette = convert_background(tilemap, entries)
    tiles, tile_index = tile_assets(pixels)
    (build / "level-tiles.lz").write_bytes(tiles)
    (build / "level-tile-index.bin").write_bytes(tile_index)
    (build / "game-palette.bin").write_bytes(palette)
    art_planes = planes(pixels)
    (build / "level-art.rle").write_bytes(rle(art_planes))
    plane_mask = sum(1 << (3-i) for i in range(4) if any(art_planes[i*8192:(i+1)*8192]))
    (build / 'graphics-format.inc').write_text(f'; Generated from actual background bytes.\nGAME_BG_PLANE_MASK EQU {plane_mask}\n')
    (build / "rabbit-mask.bin").write_bytes(masks)
    small = bytearray()
    pose_index = bytearray()
    unique_poses = {}
    for pose in range(16):
        block = bytearray()
        rows = animation_silhouette(pose)
        for shift in range(8):
            for row in rows:
                value = sum(1 << (15 - shift - x) for x, pixel in enumerate(row) if pixel)
                block.extend(value.to_bytes(2, 'big'))
        block = bytes(block)
        if block not in unique_poses:
            unique_poses[block] = len(small)
            small.extend(block)
        pose_index.extend(unique_poses[block].to_bytes(2, 'little'))
    (build / 'rabbit-game-mask.bin').write_bytes(small)
    (build / 'rabbit-game-mask-index.bin').write_bytes(pose_index)
    (build / "level-map.bin").write_bytes(bytes(sum(tilemap, []) + [1] * 22))
    (build / "level-map-padded.bin").write_bytes(bytes(sum((row + [1] * 10 for row in tilemap), []) + [1] * 32))
    (build / "x-scale.bin").write_bytes(bytes((x * 256 // 352 + 2) & 255 for x in range(-16,368)))
    print(f"Converted runtime map, {len(masks)} sprite-mask bytes, "
          f"{len(tiles)} LZ tile bytes and {len(tile_index)} tile-index bytes")


if __name__ == "__main__":
    main()
