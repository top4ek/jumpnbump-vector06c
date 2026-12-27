#!/usr/bin/env python3
"""Animation behavior observed only in the ROM's final rendered pixels."""
from pathlib import Path
import subprocess
from emulator import Emulator
from assets import original, animation_silhouette

ROOT = Path(__file__).resolve().parents[1]


def fixture(actions, players=None, render_every=1, ice=False, count=3, death_tick=None):
    """Run deterministic simulation input snapshots, then expose the real renderer."""
    if players is None:
        players = [(176, 224, 0, 0), (64, 224, 0, 0), (272, 224, 0, 0)]
    source = (ROOT / 'src/game.asm').read_text()
    source = source.replace('        CALL UI_INIT', f'        MVI A,{count}\n        STA PLAYERCOUNT\n        MVI A,1\n        STA UIMODE', 1)
    # Collision-only arena isolates animation from unrelated platforms/water.
    cells = bytes((3 if ice else 1) if y >= 15 else (1 if x in (0,21) else 0)
                  for y in range(17) for x in range(32))
    map_path = ROOT/'build/animation-map.bin'
    map_path.write_bytes(cells)
    source = source.replace('build/level-map-padded.bin', 'build/animation-map.bin')
    start, end = source.index('MAIN:'), source.index('IRQ:')
    records = []
    for tick, values in enumerate(actions):
        flags = int(bool(render_every and (tick + 1) % render_every == 0))
        flags |= 2 if tick == death_tick else 0
        records.extend((*values, flags))
    # Interpret input records instead of expanding one instruction sequence per
    # tick; long behavioral scenarios must fit the same stock 64KB machine.
    script = '''MAIN:
        LXI H,ANIMINPUTS
ANIMFIXNEXT:
        MOV A,M
        CPI 255
        JZ ANIMFIXDONE
        STA STATES+16
        INX H
        MOV A,M
        STA STATES+48
        INX H
        MOV A,M
        STA STATES+80
        INX H
        MOV A,M
        PUSH H
        PUSH PSW
        ANI 2
        JZ ANIMFIXSTEP
        MVI A,1
        STA STATES+21
ANIMFIXSTEP:
        CALL STEP
        POP PSW
        ANI 1
        JZ ANIMFIXSKIP
        CALL RENDER
ANIMFIXSKIP:
        POP H
        INX H
        JMP ANIMFIXNEXT
ANIMFIXDONE:
        CALL RENDER
        DI
ANIMSTOP: HLT
        JMP ANIMSTOP
ANIMINPUTS:
        .db ''' + ','.join(map(str, (*records, 255))) + '\n'
    script = script.replace('        CALL RENDER\n', '        CALL RENDER\n' * count)
    source = source[:start] + script + source[end:]
    start, end = source.index('IRQ:'), source.index('COPY:')
    source = source[:start] + 'IRQ: EI\n        RET\n' + source[end:]
    start, end = source.index('INITIAL:\n'), source.index('MASKS:')
    rows = []
    for x, y, vx, vy in players:
        state = bytearray(32)
        for offset, value in zip((0, 4, 8, 12), (x, y, vx, vy)):
            state[offset:offset+4] = int(value*65536).to_bytes(4, 'little', signed=True)
        state[18] = 1
        rows.append('        .db ' + ','.join(map(str, state)))
    source = source[:start] + 'INITIAL:\n' + '\n'.join(rows) + '\n' + source[end:]
    path, rom = ROOT/'build/animation-fixture.asm', ROOT/'build/animation-fixture.rom'
    try:
        path.write_text(source)
        subprocess.run(['v6asm', str(path), '-c', 'i8080', '-I', str(ROOT/'src'), '-I', str(ROOT), '-o', str(rom)], cwd=ROOT, check=True, capture_output=True)
        with Emulator(rom) as emulator:
            emulator.frames(500)
            return emulator.frame()
    finally:
        path.unlink(missing_ok=True)
        rom.unlink(missing_ok=True)
        map_path.unlink(missing_ok=True)


def shape(frame, color=(224, 0, 0)):
    points = set()
    for y in range(248):
        for x in range(256):
            offset = (y*512+x*2)*4
            if tuple(frame['pixels'][offset:offset+3]) == color:
                points.add((x, y))
    assert points, f'Missing rabbit color {color}'
    left, top = min(x for x,y in points), min(y for x,y in points)
    return {(x-left, y-top) for x,y in points}


def silhouette_shape(rows):
    points = {(x,y) for y,row in enumerate(rows) for x,value in enumerate(row) if value}
    left, top = min(x for x,y in points), min(y for x,y in points)
    return {(x-left,y-top) for x,y in points}


def main():
    resources = original()
    def expect(name, actions, pose, players=None, **kwargs):
        frame = fixture(actions, players, **kwargs)
        observed = shape(frame)
        expected = silhouette_shape(animation_silhouette(resources, pose))
        assert observed == expected, f'{name}: expected pose {pose}; missing {expected-observed}, extra {observed-expected}'
        return frame
    expect('idle', [(0,0,0)], 0)
    expect('run entry', [(2,0,0)], 2)
    expect('left run entry', [(1,0,0)], 10)
    for ticks,pose in [(6,2),(7,3),(13,4),(19,5),(25,2)]:
        expect(f'constant run clock at {ticks}', [(2,0,0)]*ticks, pose)
    expect('release stops run despite inertia', [(2,0,0)]*8+[(0,0,0)], 0)
    expect('new run starts first frame', [(2,0,0)]*8+[(0,0,0),(2,0,0)], 2)
    # At the speed cap, six reverse ticks decelerate exactly to zero. That
    # single idle tick must not restart the cycle when movement resumes.
    reverse = [(2,0,0)]*9+[(1,0,0)]*6
    expect('zero-speed reversal is visibly idle', reverse, 8)
    expect('reversal resumes original phase', reverse+[(1,0,0)], 12)
    expect('reversal preserves run phase', [(2,0,0)]*7+[(1,0,0)], 11)
    expect('both directions retain left facing', [(1,0,0)]*7+[(3,0,0)], 11)
    expect('release retains left facing', [(1,0,0)]*7+[(0,0,0)], 8)
    expect('wall idle', [(1,0,0)], 8, [(16,224,0,0),(64,224,0,0),(272,224,0,0)])
    expect('both held at wall must not prepare a hidden run', [(1,0,0)]+[(3,0,0)]*7+[(2,0,0)], 2,
           [(16,224,0,0),(64,224,0,0),(272,224,0,0)])
    expect('right wall fractional collision settling stays idle', [(2,0,0)]*20, 0,
           [(320,224,0,0),(64,224,0,0),(272,224,0,0)])
    for speed in (.25,1.4):
        expect(f'ice run clock speed {speed}', [(2,0,0)]*7, 3,
               [(176,224,speed,0),(64,224,0,0),(272,224,0,0)], ice=True)
    expect('ice inertia without input is idle', [(0,0,0)]*7, 0,
           [(176,224,1,0),(64,224,0,0),(272,224,0,0)], ice=True)
    expect('reverse look against ice inertia', [(1,0,0)], 10,
           [(176,224,1,0),(64,224,0,0),(272,224,0,0)], ice=True)
    expect('jump immediately rises', [(6,0,0)], 6)
    air = [(176,160,0,-.1875),(64,224,0,0),(272,224,0,0)]
    expect('zero velocity apex retains ascent', [(0,0,0)], 6, air)
    expect('first positive vertical speed falls', [(0,0,0)]*2, 7, air)
    expect('air direction mirrors ascent', [(1,0,0)], 14, air)
    expect('air direction never runs', [(2,0,0)]*2, 7, air)
    expect('walk off support falls', [(2,0,0)], 7,
           [(176,160,0,0),(64,224,0,0),(272,224,0,0)])
    expect('landing immediately runs', [(2,0,0)], 2,
           [(176,223,0,2),(64,224,0,0),(272,224,0,0)])
    expect('landing immediately idles', [(0,0,0)], 0,
           [(176,223,0,2),(64,224,0,0),(272,224,0,0)])
    expect('legacy corpse during left-facing death', [(1,0,0)]*7+[(0,0,0)], 1, death_tick=7)
    respawn = shape(fixture([(1,0,0)]*7+[(0,0,0)]*5, death_tick=7))
    assert respawn in [silhouette_shape(animation_silhouette(resources,p)) for p in (8,14,15)], 'Respawn without direction must retain the last facing, not a corpse or old run frame'
    for count in (2,3):
        actions = [(2,0,0)]*7+[(2,1,0)]*3
        frame = expect('independent phase', actions, 3, count=count)
        assert shape(frame,(224,224,0)) == silhouette_shape(animation_silhouette(resources,10)), 'Second rabbit must start its own run cycle'
        if count == 3:
            assert shape(frame,(224,0,192)) == silhouette_shape(animation_silhouette(resources,0)), 'Third rabbit remains idle'
    fast = expect('frequent drawing', [(2,0,0)]*19, 5)
    sparse = expect('sparse drawing', [(2,0,0)]*19, 5, render_every=0)
    assert fast['pixels'] == sparse['pixels'], 'Animation and final composition must not depend on render cadence'
    print('PASS: ROM poses, run clock, wall/ice, immediate transitions, facing, independent players and render cadence')


if __name__ == '__main__':
    main()
