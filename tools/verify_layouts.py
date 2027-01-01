#!/usr/bin/env python3
"""Keyboard -> running ROM -> visible rabbits, for both predefined layouts.

The shipping ROM exercises menu selection and restart on the real arena.
Flat-floor fixtures isolate direction conflicts and interrupted catch-up ticks.
"""
from pathlib import Path
import subprocess
from emulator import ENTER, ESCAPE, TAB, LBRACKET, LEFT, RIGHT, UP, Emulator
from verify_ui import press, visible
from verify_motion import bounds

ROOT = Path(__file__).resolve().parents[1]
COLORS = [(224,0,0), (224,224,0), (224,0,192)]
# Per player: left, right, jump.
LAYOUTS = (
    ((LEFT, RIGHT, UP), tuple(b"ADW"), tuple(b"JLI")),
    ((LEFT, RIGHT, UP), tuple(b"FWC"), (ord("O"), ord("D"), LBRACKET)),
)


def fixture(layout, count=3, interrupted=False):
    source = (ROOT / 'src/game.asm').read_text()
    source = source.replace('        CALL UI_INIT', f'        MVI A,{count}\n        STA PLAYERCOUNT\n        MVI A,1\n        STA UIMODE\n        CALL RENDER', 1)
    # Isolate input from original-map walls/ledges and player overlaps.
    # Each player has enough runway and headroom for either six-key chord.
    head, tail = source.split('INITIAL:\n', 1)
    _, assets = tail.split('MASKS:', 1)
    states = []
    for x,y in ((48,208), (128,208), (208,208)):
        state = bytearray(32)
        state[2:4] = x.to_bytes(2,'little')
        state[6:8] = y.to_bytes(2,'little')
        state[18] = 1
        states.append('        .db ' + ','.join(map(str,state)))
    source = head + 'INITIAL:\n' + '\n'.join(states) + '\nMASKS:' + assets
    source = source.replace('        LXI D,INITIAL',
                            f'        MVI A,{layout}\n        STA KEYLAYOUT\n        LXI D,INITIAL', 1)
    floor = bytearray(17*32)
    floor[14*32:] = bytes([1]) * (3*32)
    (ROOT/'build/input-floor.bin').write_bytes(floor)
    source = source.replace('build/level-map-padded.bin', 'build/input-floor.bin')
    if interrupted:
        # Force a real keyboard IRQ between steering and jump for each player.
        physics = (ROOT / 'src/physics.asm').read_text()
        source = source.replace('        .include "physics.asm"',
                                physics.replace('JUMPINPUT:', 'JUMPINPUT: HLT'))
        source = source.replace('        CALL STEP\n', '        CALL STEP\n        HLT\n')
    path = ROOT / f'build/layout-{layout}-fixture.asm'
    path.write_text(source)
    rom = path.with_suffix('.rom')
    subprocess.run(['v6asm', str(path), '-c','i8080','-I',str(ROOT/'src'),'-o',str(rom)],
                   cwd=ROOT, check=True, capture_output=True)
    return rom


def keys(emulator, codes, down):
    for code in codes:
        emulator.request(47, {'scancode':code,'action':int(down)})


def positions(emulator, count=3):
    frame = emulator.frame()
    return [bounds(frame,color) for color in COLORS[:count]]


def check_menu(count, layout):
    mapping = LAYOUTS[layout][:count]
    right = [t[1] for t in mapping]
    jump = [t[2] for t in mapping]
    with Emulator(ROOT / 'build/jumpnbump.rom') as emu:
        emu.frames(120)
        # Compare the title independently of the selected count and layout.
        title_rows = slice(40 * 512 * 4, 48 * 512 * 4)
        title = emu.frame()['pixels'][title_rows]
        press(emu, ord(str(count)))
        if layout:
            press(emu, TAB)
        selected = emu.frame()['pixels']
        press(emu, ENTER)
        emu.frames(100)
        start = emu.frame()
        assert start['pixels'][title_rows] != title, (count, layout, 'start')
        assert not any(visible(emu, color) for color in COLORS[count:]), (count, layout, 'inactive player')
        keys(emu, right, True)
        # Move right until every player has settled on a platform with enough
        # headroom to observe an upward jump step before any top clipping.
        emu.frames(75)
        running = positions(emu, count)
        for color, (x, *_) in zip(COLORS, running):
            assert x > bounds(start, color)[0] + 2, (count, layout, color, 'right')

        keys(emu, jump, True)
        rising = set()
        try:
            for _ in range(12):
                emu.frames(1)
                frame = emu.frame()
                for color, (_, y, *_) in zip(COLORS, running):
                    if color in rising:
                        continue
                    try:
                        top = bounds(frame, color)[1]
                    except AssertionError:
                        # A missing silhouette is never evidence of movement;
                        # the player must have shown an upward step first.
                        continue
                    if top <= y - 3:
                        rising.add(color)
                if len(rising) == count:
                    break
        finally:
            keys(emu, right + jump, False)
        assert len(rising) == count, (count, layout, 'right+jump', rising)

        emu.frames(100)
        settled = positions(emu, count)
        emu.frames(20)
        assert positions(emu, count) == settled, (count, layout, 'release')
        press(emu, ESCAPE)
        emu.frames(100)
        assert emu.frame()['pixels'] != selected, (count, layout, 'missing results')
        press(emu, ESCAPE)
        emu.frames(100)
        assert emu.frame()['pixels'] == selected, (count, layout, 'Escape must restore the selected menu')
        assert not any(visible(emu, color) for color in COLORS[:2]), (count, layout, 'still playing')
        press(emu, ENTER)
        emu.frames(100)
        assert emu.frame()['pixels'] == start['pixels'], (count, layout, 'restart including HUD')
    print(f'PASS: shipping ROM, {count} players, layout {layout}, right+jump, release, Escape, restart')


def check_catchup(count, layout):
    mapping = LAYOUTS[layout][:count]
    right = [r for _,r,_ in mapping]
    reverse = [key for left,_,jump in mapping for key in (left,jump)]
    with Emulator(fixture(layout, count, interrupted=True)) as emu:
        def memory(addr, size):
            return bytes(emu.request(93, {'addr':addr, 'len':size})['data'])

        def wait_tick(tick):
            for _ in range(120):
                emu.frames(1)
                if memory(0x7061, 1)[0] == tick:
                    return
            raise AssertionError(('tick timeout', count, layout, tick))

        keys(emu, right, True)
        wait_tick(1)
        keys(emu, right, False)
        keys(emu, reverse, True)
        emu.frames(1)
        keys(emu, reverse, False)
        keys(emu, right, True)
        for tick in (1, 2, 3):
            if tick > 1:
                wait_tick(tick)
            emu.frames(count - (tick == 1))
            for player in range(count):
                state = memory(0x7100 + player*32, 19)
                vx = int.from_bytes(state[8:12], 'little', signed=True)
                vy = int.from_bytes(state[12:16], 'little', signed=True)
                assert (state[17], vx < 0, vy < 0) == (tick == 2, tick == 2, tick >= 2), (
                    count, layout, tick, player, state[17], vx, vy)
        keys(emu, right, False)
    print(f'PASS: {count} players, layout {layout}, interrupted reversal+jump and release')


def check_count(count):
    for layout, full_mapping in enumerate(LAYOUTS):
        mapping = full_mapping[:count]
        rom = fixture(layout, count)
        for direction in (0,1):
            with Emulator(rom) as emu:
                emu.frames(100)
                before = positions(emu, count)
                chord = [triplet[direction] for triplet in mapping]
                keys(emu,chord,True)
                emu.frames(12)
                running = positions(emu, count)
                for player,(old,new) in enumerate(zip(before,running)):
                    delta = new[0] - old[0]
                    assert delta * (-1 if direction == 0 else 1) > 0, (layout,player,'direction',old,new)
                keys(emu,[triplet[2] for triplet in mapping],True)
                emu.frames(16)
                jumped = positions(emu, count)
                for player,(old,new) in enumerate(zip(running,jumped)):
                    assert new[1] < old[1] - 5, (layout,direction,player,'direction+jump chord',old,new)
                keys(emu,chord + [t[2] for t in mapping],False)
                emu.frames(80)
                settled = positions(emu, count)
                emu.frames(20)
                assert positions(emu, count) == settled, (layout,'release')
                # A second jump proves release rearmed each player's jump input.
                keys(emu,[t[2] for t in mapping],True)
                emu.frames(16)
                for player,(old,new) in enumerate(zip(settled,positions(emu, count))):
                    assert new[1] < old[1] - 5, (layout,player,'jump after release',old,new)
                keys(emu,[t[2] for t in mapping],False)
                emu.frames(80)
                before = positions(emu,count)
                reverse = [t[1-direction] for t in mapping]
                keys(emu,reverse,True)
                emu.frames(16)
                for player,(old,new) in enumerate(zip(before,positions(emu,count))):
                    delta = new[0]-old[0]
                    assert delta * (1 if direction==0 else -1) > 0, (layout,player,'change direction after release',old,new)
                keys(emu,reverse,False)
        # Both directions use the previously selected facing, for every player.
        for facing in (0,1):
            with Emulator(rom) as emu:
                emu.frames(100)
                keys(emu,[t[facing] for t in mapping],True)
                emu.frames(12)
                before = positions(emu, count)
                keys(emu,[t[1-facing] for t in mapping],True)
                emu.frames(16)
                after = positions(emu, count)
                for player,(old,new) in enumerate(zip(before,after)):
                    delta = new[0] - old[0]
                    assert delta * (-1 if facing == 0 else 1) > 0, (layout,player,'both directions',old,new)
                keys(emu,[key for t in mapping for key in t[:2]],False)
                emu.frames(80)
                settled = positions(emu, count)
                emu.frames(20)
                assert positions(emu, count) == settled, (layout,'both release')
    print(f'PASS: {count} players, both layouts, {2*count}-key direction+jump chords, both directions, complete releases (visible ROM frames)')


if __name__ == '__main__':
    for count in (2,3):
        for layout in (0, 1):
            check_catchup(count, layout)
        for layout in range(len(LAYOUTS)):
            check_menu(count, layout)
        check_count(count)
