"""Eight-color Vector arena artwork and the LZ codec shared by game and probe.

Game tiles are vertical 8x32 strips: 96 bytes B0/B1/B2, top-down rows.
They match video byte columns and avoid splitting short dirty rectangles
at 16-row boundaries. The fullcolor probe retains its 16x16, 128-byte tiles.
"""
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


def convert_background(tilemap):
    """Paint the collision grid with original procedural textures."""
    pixels = bytearray(256 * 256)
    # Two decorative firs in the lower cavern. Paint terrain over the trees.
    for cx, base, height in ((182, 224, 28), (130, 240, 20)):
        for dy in range(height):
            y = base - height + dy
            width = 1 if dy >= height - 5 else dy // 6 + dy % 8 // 2
            for dx in range(-width, width + 1):
                if abs(dx) <= 1 and dy >= height // 2:
                    color = SOIL_LIGHT if dx < 0 else SOIL_DARK
                else:
                    color = GRASS if dx <= 0 or dy % 8 < 6 else ROCK_DARK
                pixels[y * 256 + cx + dx] = color

    for y in range(256):
        for x in range(256):
            pos = y * 256 + x
            source_x = x * 352 // 256
            tile = tilemap[y // 16][source_x // 16]
            local_x, local_y = source_x % 16, y % 16

            if tile == 2:
                # Recessed pool: bright broken crests over the plain dark sky.
                color = WATER if y % 8 == 0 and (x + y // 8) % 9 < 5 else SKY
            elif tile == 4:
                # Plate and zig-zag coil, confined to the existing spring cell.
                coil = (local_y // 2) % 4
                zig = 4 + 2 * min(coil, 3 - coil)
                if local_y < 2:
                    color = ROCK_LIGHT
                elif abs(local_x - zig) < 2:
                    color = ROCK_DARK
                else:
                    color = SKY
            elif tile == 3:
                # Diagonal glints below a continuous skating surface.
                color = SKY if local_y > 2 and (x + y) % 13 == 0 else ICE
            elif tile == 1:
                row = y // 16
                exposed = not row or tilemap[row - 1][source_x // 16] == 0
                if exposed and local_y < 5 + (x * 3 % 4):
                    color = GRASS
                elif row < 6:
                    # Faceted stone above the soil line.
                    ridge = abs((x + y // 4) % 12 - 6)
                    color = ROCK_LIGHT if ridge + y % 8 < 7 else ROCK_DARK
                else:
                    vein = (y + abs(x % 16 - 8) // 3) % 8
                    color = SOIL_LIGHT if vein < 3 else SOIL_DARK
            else:
                continue
            pixels[pos] = color
    # UI_SMALL restores B1:B0 to 10 and leaves the soil texture in B2.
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
