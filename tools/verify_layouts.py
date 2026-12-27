#!/usr/bin/env python3
"""Keyboard -> running ROM -> visible rabbits, for both predefined layouts.

Fixture ROMs provide a startup layout, isolated spawns and a flat floor; game keyboard,
physics, IRQ and renderer are assembled unchanged. No RAM observation/injection.
"""
from pathlib import Path
import subprocess
from emulator import Emulator
from verify_motion import bounds

ROOT = Path(__file__).resolve().parents[1]
COLORS = [(224,0,0), (224,224,0), (224,0,192)]
# Installed legacy v6emul KeyCode, verified from keyboard.h/keyboard.cpp at
# 22560eb5a6adea3045807d97059b121c77b62d68; tuples are left,right,jump.
LAYOUTS = (
    ((62,63,60), (0,3,22), (9,11,8)),
    ((62,63,60), (5,22,2), (14,3,39)),
)


def fixture(layout, count=3):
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
        check_count(count)
