"""Eight-color Vector arena artwork and the LZ codec shared by game and probe.

Game tiles are vertical 8x32 strips: 96 bytes B0/B1/B2, top-down rows.
They match video byte columns and avoid splitting short dirty rectangles
at 16-row boundaries. The fullcolor probe retains its 16x16, 128-byte tiles.
"""
from io import BytesIO
import struct
from PIL import Image
# Pack sky/grass, rocks and soil so entire material strips often have one
# zero mutable plane. Foreground indices still expose codes 0..3 for B2=0/1.
# Original sky #006FD7 rounds to stock Vector #0060C0; water stays darker.
GAME_PALETTE = bytes((216, 82, 11, 252, 41, 164, 21, 200,
                      0, 7, 63, 199, 0, 7, 63, 199))


def encode(data):
    """Minimize encoded bytes, including one control byte per eight tokens."""
    size = len(data)
    matches = []
    for pos in range(size):
        best = 0
        distance = 0
        for candidate in range(1, min(pos, 255) + 1):
            count = 0
            while (count < 255 and pos + count < size
                   and data[pos + count] == data[pos + count - candidate]):
                count += 1
            if count > best:
                best, distance = count, candidate
        matches.append((best, distance))
    costs = [[0] * 8 for _ in range(size + 1)]
    choices = [[None] * 8 for _ in range(size)]
    for pos in range(size - 1, -1, -1):
        for bit in range(8):
            next_bit = (bit + 1) % 8
            control = int(bit == 0)
            best_cost = control + 1 + costs[pos + 1][next_bit]
            choice = (1, 0)
            max_length, distance = matches[pos]
            for length in range(3, max_length + 1):
                cost = control + 2 + costs[pos + length][next_bit]
                if cost < best_cost:
                    best_cost, choice = cost, (length, distance)
            costs[pos][bit] = best_cost
            choices[pos][bit] = choice
    output = bytearray()
    pos = bit = 0
    while pos < size:
        if bit == 0:
            control_pos = len(output)
            output.append(0)
        length, distance = choices[pos][bit]
        if distance:
            output[control_pos] |= 1 << bit
            output.extend((distance, length))
        else:
            output.append(data[pos])
        pos += length
        bit = (bit + 1) % 8
    return bytes(output)


def decode(data, size=128):
    """Decode one complete tile; callers select 96 or 128 bytes explicitly."""
    output = bytearray()
    pos = 0
    while len(output) < size:
        control = data[pos]
        pos += 1
        for bit in range(8):
            if len(output) == size:
                break
            if control & (1 << bit):
                distance, count = data[pos:pos + 2]
                pos += 2
                for _ in range(count):
                    output.append(output[-distance])
            else:
                output.append(data[pos])
                pos += 1
    assert len(output) == size and pos == len(data)
    return bytes(output)


def rgb(color):
    """Return the Vector hardware palette byte's displayed RGB value."""
    return ((color & 7) * 32, ((color >> 3) & 7) * 32,
            ((color >> 6) & 3) * 64)


SKY = 0
SOIL_DARK = 2
SOIL_LIGHT = 6
ROCK_DARK = 1
ROCK_LIGHT = 5
GRASS = 4
ICE = 3
WATER = 7


GAME_COLORS = tuple(rgb(color) for color in GAME_PALETTE[:8])


def _nearest(pixel, choices=range(8)):
    return min(choices, key=lambda index: sum(
        (pixel[channel] - GAME_COLORS[index][channel]) ** 2 for channel in range(3)))


def _palette_lut(palette, choices=range(8)):
    """Precompute each indexed source palette entry's nearest game color."""
    choices = tuple(choices)
    return tuple(_nearest(tuple(palette[i:i + 3]), choices)
                 for i in range(0, len(palette), 3))


def _background_lut(palette):
    """Map PCX indices to game colors, folding dark cast shadows into sky.

    The PCX uses dark blue/teal shadows under platforms that have no matching
    RGB332 entry; plain nearest-color matching turns them into gray rock
    fragments, so those shadow tones are removed into the sky instead.
    """
    lut = []
    for i in range(0, len(palette), 3):
        red, green, blue = palette[i:i + 3]
        if blue > red + 15 and green > red + 15 and green < 80 and red < 32:
            lut.append(SKY)
        else:
            lut.append(_nearest((red, green, blue)))
    return tuple(lut)


SPRING_COLORS = {
    ROCK_DARK: ROCK_DARK,
    SOIL_DARK: ROCK_DARK,
    ROCK_LIGHT: ROCK_LIGHT,
    SOIL_LIGHT: ICE,
}


def _spring_sprite(objects_gob, palette):
    """Decode the original resting spring object (OBJ_ANIM_SPRING frame 5)."""
    offset, = struct.unpack_from("<I", objects_gob, 2 + 5 * 4)
    width, height, hotspot_x, hotspot_y = struct.unpack_from("<HHhh", objects_gob, offset)
    raw = objects_gob[offset + 8:offset + 8 + width * height]
    lut = _palette_lut(palette, (ROCK_DARK, SOIL_DARK, ROCK_LIGHT, SOIL_LIGHT))
    rows = []
    for y in range(height):
        row = []
        for x in range(width):
            value = raw[y * width + x]
            if value == 0:
                row.append(None)
            elif value == 79:
                row.append(ROCK_DARK)
            else:
                row.append(SPRING_COLORS[lut[value]])
        rows.append(row)
    return width, height, hotspot_x, hotspot_y, rows


def convert_background(tilemap, entries):
    """Adapt level.pcx and original spring sprites to the 8-color Vector arena.

    Collision and visible material edges come from the target tilemap (the
    source-derived levelmap plus the runtime guard row). PCX shading supplies
    the terrain, grass, rock, trees and background details; water, ice and
    springs are repainted where the source surface differs from the PCX art.
    """
    source_image = Image.open(BytesIO(entries["level.pcx"]))
    palette = source_image.getpalette()
    source_width = source_image.width
    source_raw = source_image.tobytes()
    lut = _background_lut(palette)
    floor_lut = _palette_lut(palette, (ROCK_DARK, SOIL_DARK, ROCK_LIGHT, SOIL_LIGHT))
    spring_width, spring_height, spring_hotspot_x, spring_hotspot_y, spring = (
        _spring_sprite(entries["objects.gob"], palette))

    # Project each of the 256 display columns into the 352-pixel playfield
    # once; quantization and material repainting must use the same grid.
    projection = []
    for x in range(256):
        source_x = x * 352 // 256
        projection.append((source_x, source_x // 16, source_x % 16))

    base = [[0] * 256 for _ in range(256)]
    for y in range(256):
        row = base[y]
        source_row = y * source_width
        for x, (source_x, _, _) in enumerate(projection):
            row[x] = lut[source_raw[source_row + source_x]]

    # Remove isolated one-pixel PCX dithering so the 8x32 LZ tiles fit the
    # remaining ROM budget while preserving silhouettes and larger details.
    for _ in range(3):
        cleaned = [row[:] for row in base]
        for y in range(1, 255):
            for x in range(1, 255):
                counts = [0] * 8
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        counts[base[y + dy][x + dx]] += 1
                majority = max(range(8), key=counts.__getitem__)
                if counts[majority] >= 5 and base[y][x] != majority:
                    cleaned[y][x] = majority
        base = cleaned

    # Render original spring objects once across the logical playfield so
    # their hotspot offset and taller-than-one-tile coil are not clipped by
    # a single tile cell.
    spring_overlay = {}
    for cy in range(16):
        for cx in range(22):
            if tilemap[cy][cx] != 4:
                continue
            left = cx * 16 - spring_hotspot_x
            top = cy * 16 - spring_hotspot_y
            for dy in range(spring_height):
                for dx in range(spring_width):
                    pixel = spring[dy][dx]
                    if pixel is not None:
                        spring_overlay[(left + dx, top + dy)] = pixel

    pixels = bytearray(256 * 256)
    for y in range(256):
        cy = y // 16
        source_row = y * source_width
        for x, (source_x, cx, local_x) in enumerate(projection):
            material = tilemap[cy][cx]
            base_color = base[y][x]
            source_index = source_raw[source_row + source_x]
            local_y = y % 16
            overlay = spring_overlay.get((source_x, y))
            if overlay is not None:
                color = overlay
            elif y >= 248:
                # UI_SMALL restores B1:B0=10 and leaves soil in B2.
                if base_color in (SOIL_DARK, SOIL_LIGHT):
                    color = base_color
                else:
                    quantized = lut[source_index]
                    if quantized in (SOIL_DARK, SOIL_LIGHT):
                        color = quantized
                    else:
                        source = palette[source_index * 3:source_index * 3 + 3]
                        luminance = (source[0] * 3 + source[1] * 6 + source[2]) // 10
                        color = SOIL_LIGHT if luminance >= 90 else SOIL_DARK
            elif material == 2:
                above = tilemap[cy - 1][cx] if cy > 0 else 0
                crest = above != 2 and (
                    (local_y == 0 and (local_x // 2 + cx) % 3 != 1)
                    or (local_y == 1 and local_x % 4 < 2))
                color = ICE if crest else WATER
            elif material == 3:
                if (local_x + local_y) % 11 == 0 or (local_x - local_y) % 13 == 0:
                    color = SKY
                elif local_x % 8 == 0 and local_y % 4 == 0:
                    color = WATER
                else:
                    color = ICE
            elif material == 1 and cy == 15 and cx < 8:
                # DAT bottom row is solid floor even where the PCX paints water.
                color = base_color if base_color in (1, 2, 5, 6) else floor_lut[source_index]
            else:
                color = base_color
            pixels[y * 256 + x] = color

    if any(color not in (2, 6) for color in pixels[248 * 256:]):
        raise ValueError("HUD background requires palette indices 2 and 6")
    return bytes(pixels), GAME_PALETTE

def tile_assets(pixels):
    """Return deduplicated tile LZ and 256 little-endian uint16 offsets.

    Each 8x32 tile is exactly 96 bytes: B0 then B1 then B2, 32 top-down
    rows per plane. Tile ID is ty*32+tx.
    Low 14 bits are LZ offsets; bit14 marks zero B0, bit15 marks zero B1.
    Each zero plane can use mask/zero writes without reading background.
    """
    unique = {}
    cache_keys = set()
    encoded = bytearray()
    index = bytearray()
    for ty in range(8):
        for tx in range(32):
            tile = bytes(
                sum(128 >> k for k in range(8)
                    if pixels[(ty * 32 + dy) * 256 + tx * 8 + k] & (1 << bit))
                for bit in range(3) for dy in range(32))
            zero_planes = (0x4000 if not any(tile[:32]) else 0)
            zero_planes |= 0x8000 if not any(tile[32:64]) else 0
            if tile not in unique:
                # Give cached tiles distinct low offset bytes. The runtime's
                # 256-entry candidate map then cannot thrash on hash collisions.
                if zero_planes != 0xC000:
                    while len(encoded) & 255 in cache_keys:
                        encoded.append(0)
                    cache_keys.add(len(encoded) & 255)
                unique[tile] = len(encoded)
                encoded.extend(encode(tile))
            offset = unique[tile] | zero_planes
            index.extend(offset.to_bytes(2, "little"))
    if len(encoded) > 0x4000:
        raise ValueError("Game tile LZ exceeds the 14-bit index offset range")
    return bytes(encoded), bytes(index)
