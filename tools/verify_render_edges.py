#!/usr/bin/env python3
"""Observe pair fixtures through the ROM's rendered frame, never CPU memory."""
from pathlib import Path
import subprocess
from emulator import Emulator
from verify_motion import bounds
from assets import animation_silhouette
from color_assets import GAME_PALETTE, GRASS, ICE, ROCK_DARK, ROCK_LIGHT, SKY, WATER, rgb
ROOT = Path(__file__).resolve().parents[1]
COLORS = [(224,0,0),(224,224,0),(224,0,192)]


def _vram_indices(emulator, points):
    result = {}
    for x, y in points:
        mask = 128 >> (x % 8)
        offset = (x // 8) * 256 + 255 - y
        index = 0
        for bit, base in enumerate((0xE000, 0xC000, 0xA000)):
            byte = emulator.request(93, {'addr': base + offset, 'len': 1})['data'][0]
            if byte & mask:
                index |= 1 << bit
        sprite = bool(emulator.request(
            93, {'addr': 0x8000 + offset, 'len': 1})['data'][0] & mask)
        result[(x, y)] = (index, sprite)
    return result


def fixture(players, final=None, reveal_background=False, background=None, visual=None, final_visual=None, trail=None, sample_pixels=()):
    source = (ROOT/'src/game.asm').read_text()
    source = source.replace('        CALL UI_INIT', '        MVI A,3\n        STA PLAYERCOUNT\n        MVI A,1\n        STA UIMODE\n        CALL RENDER', 1)
    def move(snapshot):
        return ''.join(
            f'        SET32(STATES+{index*32},{int(x*65536)})\n        SET32(STATES+{index*32+4},{int(y*65536)})\n        MVI A,{pose}\n        STA STATES+{index*32+21}\n'
            for index, (x,y,vx,vy,pose) in enumerate(snapshot))
    render_pass = '        CALL RENDER\n        CALL RENDER\n        CALL RENDER\n'
    updates = ''.join(move(snapshot)+render_pass for snapshot in trail or [])
    if final is not None:
        updates += move(final)
    def poses(values):
        return ''.join(f'        MVI A,{pose}\n        STA ANIMSTATES+{index*8}\n'
                       for index,pose in enumerate(values or []))
    source = source.replace('        CALL RENDER', poses(visual)+render_pass, 1)
    updates += poses(final_visual)
    if background is not None:
        from color_assets import tile_assets
        tiles, index = tile_assets(background)
        (ROOT/'build/palette-tiles.lz').write_bytes(tiles)
        (ROOT/'build/palette-index.bin').write_bytes(index)
        source = source.replace('build/level-tiles.lz', 'build/palette-tiles.lz')
        source = source.replace('build/level-tile-index.bin', 'build/palette-index.bin')
    if reveal_background:
        # Expose the one immutable B2 bit independently of S and player id.
        palette = (ROOT/'build/game-palette.bin').read_bytes()
        (ROOT/'build/reveal-palette.bin').write_bytes(
            bytes(palette[4 if index & 4 else 0] for index in range(16)))
        source = source.replace('build/game-palette.bin', 'build/reveal-palette.bin')
    start = source.index('MAIN:')
    end = source.index('IRQ:',start)
    source = source[:start] + 'MAIN:\n' + updates + render_pass + '        DI\nFIXSTOP: HLT\n        JMP FIXSTOP\n' + source[end:]
    initial = source.index('INITIAL:\n')
    final = source.index('MASKS:',initial)
    rows = []
    if players is None:
        players = [(160,16,0,0,0),(160,26,0,0,0),(224,80,0,0,0)]
    for x,y,vx,vy,pose in players:
        state = bytearray(32)
        state[0:4]=int(x*65536).to_bytes(4,'little',signed=True)
        state[4:8]=int(y*65536).to_bytes(4,'little',signed=True)
        state[8:12]=int(vx*65536).to_bytes(4,'little',signed=True)
        state[12:16]=int(vy*65536).to_bytes(4,'little',signed=True)
        state[18]=1
        state[21]=pose
        rows.append('        .db '+','.join(map(str,state)))
    source = source[:initial]+'INITIAL:\n'+'\n'.join(rows)+'\n'+source[final:]
    irq = source.index('IRQ:')
    irq_end = source.index('COPY:', irq)
    source = source[:irq] + 'IRQ: EI\n        RET\n' + source[irq_end:]
    path = ROOT/'build/edge-fixture.asm'
    rom = ROOT/'build/edge-fixture.rom'
    try:
        path.write_text(source)
        subprocess.run(['v6asm',str(path),'-c','i8080','-I',str(ROOT/'src'),'-I',str(ROOT),'-o',str(rom)],cwd=ROOT,check=True,capture_output=True)
        with Emulator(rom) as emulator:
            # Wait for cold full-screen tile decode and a complete dirty blit.
            emulator.frames(300)
            frame = emulator.frame()
            if sample_pixels:
                return frame, _vram_indices(emulator, sample_pixels)
            return frame
    finally:
        path.unlink(missing_ok=True)



def reference(players, background=None, visual=None, reveal_background=False):
    # Renderer oracle: decode its input asset, then independently compose sprites.
    # Artwork conversion itself is covered by source provenance/build reproducibility.
    encoded = (ROOT/'build/level-art.rle').read_bytes()
    data = b''.join(bytes([value])*count for count,value in zip(encoded[::2],encoded[1::2]))
    assert len(data) == 32768
    palette = (ROOT/'build/game-palette.bin').read_bytes()
    from color_assets import rgb
    def color(x, y):
        if background is not None:
            index = background[y*256+x]
            return rgb(palette[(index & 4) if reveal_background else index])
        mask = 128 >> (x % 8)
        offset = (x // 8) * 256 + 255 - y
        index = sum((1 << bit) for bit in range(4)
                    if data[(3-bit)*8192+offset] & mask)
        value = palette[(index & 4) if reveal_background else index]
        return ((value & 7)*32, ((value >> 3) & 7)*32, ((value >> 6) & 3)*64)
    pixels = [color(x,y) for y in range(256) for x in range(256)]
    for index, (x,y,vx,vy,pose) in enumerate([] if reveal_background else players):
        sprite_pose = 1 if pose else (visual[index] if visual is not None else 0)
        for dy,row in enumerate(animation_silhouette(sprite_pose)):
            for dx,value in enumerate(row):
                sx,sy=int(x)*256//352+2+dx, int(y)+4+dy
                if value and 0<=sx<256 and 0<=sy<256:
                    pixels[sy*256+sx]=COLORS[index]
    return b''.join(bytes((*rgb,255))*2 for rgb in pixels)


def check_production_spring():
    """The shipping ROM must show the restored spring at its trigger edge."""
    with Emulator(ROOT / 'build/jumpnbump.rom') as emulator:
        emulator.start_match()
        frame = emulator.frame()
        indices = _vram_indices(emulator, [(x, y) for y in (222, 224)
                                            for x in range(105, 117)])
    def pixel(x, y):
        offset = (y * 512 + x * 2) * 4
        return tuple(frame['pixels'][offset:offset + 3])
    # Logical x=144..160 projects to display columns 105..116. The spring
    # coil must be visible above the trigger surface, not clipped to one tile.
    assert all(indices[(x, 224)] == (ICE, False) for x in range(105, 115)), (
        'Spring trigger edge must show the bright coil across its surface', indices)
    assert all(indices[(x, 222)] == (ICE, False) for x in range(107, 115)), (
        'Spring coil must extend above the trigger cell', indices)
    assert pixel(110, 224) == rgb(GAME_PALETTE[ICE]), (
        'Production frame spring edge color must match the ice/coil index',
        pixel(110, 224))


def main():
    ordinary=[(160,16,0,0,0),(224,80,0,0,0),(80,112,0,0,0)]
    frame, vram = fixture(ordinary, sample_pixels=[
        (190,225), (8,2), (145,16), (35,0), (60,230)])
    frame = frame['pixels']
    def pixel(x,y):
        offset = (y*512+x*2)*4
        return tuple(frame[offset:offset+3])
    ice, rock, grass, sky = pixel(190,225), pixel(8,2), pixel(145,16), pixel(35,0)
    water = pixel(60,230)
    assert ice[1] > ice[0] and ice[2] > ice[0] and rock[0] == rock[1] == rock[2], 'Ice must be cyan and rock neutral gray, never the same material color'
    assert grass[1] > max(grass[0],grass[2]) and len({ice,rock,grass,sky,water}) == 5, 'Ice, water, rock, grass and sky must remain distinguishable'
    # Record the sampled bitplane indices separately from displayed RGB: an
    # index change paired with a palette remap must not pass as the same art.
    assert vram[(60,230)] == (WATER, False), 'DAT water cells must use the dark water bitplane index'
    assert vram[(190,225)][0] == ICE, 'DAT ice cells must use the ice bitplane index'
    assert vram[(145,16)][0] == GRASS, 'Grass surface must use the grass bitplane index'
    assert vram[(35,0)][0] == SKY, 'Open sky must use the sky bitplane index'
    assert vram[(8,2)][0] in (ROCK_DARK, ROCK_LIGHT), 'Rock must use a rock bitplane index'
    assert water == (0,32,192), 'DAT water cells must display the dark water RGB'
    assert sky == (0,96,192), 'Original #006FD7 sky must use the nearest stock RGB332 #0060C0'
    background = fixture(ordinary, reveal_background=True)['pixels']
    assert background == reference([], reveal_background=True), 'Rabbit composition must preserve B2'
    assert pixel(98,222) == rgb(GAME_PALETTE[GRASS]), (
        'Tree foliage above the bottom water must not be erased by adjacent air')
    assert pixel(130,226) != sky, 'Foreground tree trunk detail must remain visible'
    assert pixel(185,116) == sky, (
        'PCX dark cast shadows must not quantize into stale gray fragments')
    check_production_spring()
    for name,initial,final in [
        ('fully offscreen left', [(-40,224,0,0,0)]+ordinary[1:], None),
        ('fully offscreen right', [(360,224,0,0,0)]+ordinary[1:], None),
        ('left edge', [(-4,224,0,0,0)]+ordinary[1:], None),
        ('right edge', [(344,224,0,0,0)]+ordinary[1:], None),
        ('within byte movement', ordinary, [(161,16,0,0,0)]+ordinary[1:]),
        ('across byte movement', ordinary, [(164,16,0,0,0)]+ordinary[1:]),
        ('maximum merged extent', ordinary, [(176,28,0,0,0)]+ordinary[1:]),
        ('separate tall updates', ordinary, [(176,29,0,0,0)]+ordinary[1:]),
        ('separate wide updates', ordinary, [(200,28,0,0,0)]+ordinary[1:]),
        ('negative top', [(160,-8,0,0,0)]+ordinary[1:], None),
        ('bottom edge', [(160,248,0,0,0)]+ordinary[1:], None),
        ('left corpse erase', [(-4,224,0,0,1)]+ordinary[1:], ordinary),
        ('right corpse erase', [(344,224,0,0,1)]+ordinary[1:], ordinary),
        ('overlap priority', [(160,16,0,0,0),(164,18,0,0,1)]+ordinary[2:], None),
        ('overlap erase', [(160,16,0,0,0),(164,18,0,0,1)]+ordinary[2:], ordinary),
        ('tree trunk restoration', [(246,196,0,0,0),(176,218,0,0,0)]+ordinary[2:], ordinary),
        ('unchanged neighbor redraw', ordinary, [(168,16,0,0,0),(170,16,0,0,0)]+ordinary[2:]),
        ('three overlapping rabbits', [(160,16,0,0,0),(164,18,0,0,1),(168,20,0,0,0)], None),
        ('three overlap separation', [(160,16,0,0,0),(164,18,0,0,1),(168,20,0,0,0)], ordinary),
    ]:
        frame=fixture(initial,final)
        expected=reference(final if final is not None else initial)
        assert frame['pixels']==expected, f'{name}: {sum(a!=b for a,b in zip(frame["pixels"],expected))} differing channels'
    # Every opaque player and silhouette hole crosses all eight B indices.
    stripes = bytes(y % 8 for y in range(256) for x in range(256))
    players = [(64,48,0,0,0),(160,48,0,0,0),(272,48,0,0,0)]
    frame = fixture(players, background=stripes)['pixels']
    assert frame == reference(players, stripes), 'Three constant player colors on all eight background colors'
    assert len({frame[y*512*4:y*512*4+3] for y in range(8)}) == 8, 'All eight background colors must remain distinct on screen'
    assert fixture(players, reveal_background=True, background=stripes)['pixels'] == reference([], stripes, reveal_background=True), 'B2 preserved under every player'
    removed = [(-40,224,0,0,0)] * 3
    assert fixture(players, final=removed, background=stripes)['pixels'] == reference([], stripes), 'All eight background indices restored after every player leaves'
    # Revisit many distinct backgrounds after eviction/reuse, not just one
    # old/new rectangle. Sparse markers keep this real ROM within stock RAM.
    textured = bytearray(256*256)
    for y in range(256):
        for x in range(256):
            code = ((x//8)+(y//32)*32) % 64
            marker = y % 32 == 3 and x % 8 < 6
            textured[y*256+x] = (4 | (3 if code & (1 << (x % 8)) else 0)) if marker else (x+y) % 4
    trail = [[(8+(step*27+player*87)%330, (step*31+player*53)%228, 0,0,0)
              for player in range(3)] for step in range(16)]
    assert fixture(players, final=removed, background=textured, trail=trail)['pixels'] == reference([], textured), 'Revisited backgrounds must survive cache eviction and slot reuse without stale pixels'
    # Pose-only changes must erase old feet/ears and preserve all neighbours,
    # including negative-x clipping and either side of an eight-pixel boundary.
    for pose in range(16):
        if pose in (1,9):
            continue  # Death is selected by lifecycle, covered above.
        for name,players in [
            ('stationary overlap', [(160,16,0,0,0),(164,18,0,0,0),(168,20,0,0,0)]),
            ('left clipping', [(-4,224,0,0,0)]+ordinary[1:]),
            ('right clipping', [(344,224,0,0,0)]+ordinary[1:]),
            ('top clipping', [(160,-8,0,0,0)]+ordinary[1:]),
            ('bottom clipping', [(160,248,0,0,0)]+ordinary[1:]),
        ]:
            final_poses = [pose,(pose+2)&7,(pose+4)&7]
            # Avoid the lifecycle-only corpse indices in live visual entries.
            final_poses = [0 if p == 1 else p for p in final_poses]
            frame = fixture(players, visual=[6,7,0], final_visual=final_poses)
            expected = reference(players, visual=final_poses)
            assert frame['pixels'] == expected, f'{name}, animation {pose}: stale or clipped pixels'
    print('PASS: horizontal/vertical clipping, corpse erase, overlaps and stable sprite priority; every pixel')


if __name__ == '__main__':
    main()
