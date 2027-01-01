"""Check packed arena strips against the pre-compression palette image."""

from pathlib import Path
from struct import unpack

from assets import original, source_level
from color_assets import convert_background


def expand(stream):
    data = iter(stream)
    output = bytearray()
    while len(output) < 96:
        control = next(data)
        for _ in range(8):
            if control & 1:
                distance, count = next(data), next(data)
                if not 1 <= distance <= len(output) or not 1 <= count <= 96 - len(output):
                    raise ValueError(f'invalid match {distance=}, {count=} at byte {len(output)}')
                for _ in range(count):
                    output.append(output[-distance])
            else:
                output.append(next(data))
            if len(output) == 96:
                # Alignment gaps before the next cached strip are zero-filled.
                if any(data):
                    raise ValueError('nonzero trailing data')
                return output
            control >>= 1


def verify(blob, index, pixels):
    if len(index) != 512 or len(blob) > 0x4000:
        raise ValueError('invalid arena index or stream size')
    words = unpack('<256H', index)
    starts = sorted({word & 0x3fff for word in words})
    if starts[0] != 0 or starts[-1] >= len(blob):
        raise ValueError('invalid tile offset range')
    strips = {}
    view = memoryview(blob)
    for start, end in zip(starts, starts[1:] + [len(blob)]):
        try:
            strips[start] = expand(view[start:end])
        except StopIteration as exc:
            raise ValueError(f'truncated tile at offset {start}') from exc
        except ValueError as exc:
            raise ValueError(f'tile at offset {start}: {exc}') from exc

    for number, word in enumerate(words):
        planes = strips[word & 0x3fff]
        for plane in range(2):
            empty = not any(planes[32 * plane:32 * (plane + 1)])
            if bool(word & (0x4000 << plane)) != empty:
                raise ValueError(f'tile {number}: wrong B{plane} zero flag')
        ty, tx = divmod(number, 32)
        for row in range(32):
            y = ty * 32 + row
            for col in range(8):
                x = tx * 8 + col
                color = sum(((planes[row + 32 * p] >> (7 - col)) & 1) << p for p in range(3))
                expected = pixels[y * 256 + x]
                if color != expected:
                    raise ValueError(f'tile {number} ({x},{y}): got {color}, expected {expected}')


if __name__ == '__main__':
    entries = original()
    pixels, _ = convert_background(source_level(entries), entries)
    verify(Path('build/level-tiles.lz').read_bytes(),
           Path('build/level-tile-index.bin').read_bytes(), pixels)
    print('256 arena tiles: bounds, zero flags and 65536 palette indices OK')
