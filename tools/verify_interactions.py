#!/usr/bin/env python3
"""Observe pair fixtures through the ROM's rendered frame, never CPU memory."""
from pathlib import Path
import subprocess
from emulator import Emulator
from verify_reference import visible_pixels
from assets import animation_silhouette, original
ROOT = Path(__file__).resolve().parents[1]
COLORS = [(224,0,0),(224,224,0),(224,0,192)]


def fixture(ticks, players=None, count=3):
    source = (ROOT/'src/game.asm').read_text()
    source = source.replace('        CALL UI_INIT', f'        MVI A,{count}\n        STA PLAYERCOUNT\n        MVI A,1\n        STA UIMODE\n        CALL RENDER', 1)
    start = source.index('MAIN:')
    end = source.index('IRQ:',start)
    source = source[:start] + 'MAIN:\n' + '        CALL STEP\n'*ticks + '        CALL RENDER\n'*count + '        DI\nFIXSTOP: HLT\n        JMP FIXSTOP\n' + source[end:]
    initial = source.index('INITIAL:\n')
    final = source.index('MASKS:',initial)
    rows = []
    if players is None:
        players = [(160,16,0,0),(160,26,0,0),(224,80,0,0)]
    for x,y,vx,vy in players:
        state = bytearray(32)
        state[0:4]=int(x*65536).to_bytes(4,'little',signed=True)
        state[4:8]=int(y*65536).to_bytes(4,'little',signed=True)
        state[8:12]=int(vx*65536).to_bytes(4,'little',signed=True)
        state[12:16]=int(vy*65536).to_bytes(4,'little',signed=True)
        state[18]=1
        rows.append('        .db '+','.join(map(str,state)))
    source = source[:initial]+'INITIAL:\n'+'\n'.join(rows)+'\n'+source[final:]
    irq = source.index('IRQ:')
    irq_end = source.index('COPY:', irq)
    source = source[:irq] + 'IRQ: EI\n        RET\n' + source[irq_end:]
    path = ROOT/'build/interaction-fixture.asm'
    rom = ROOT/'build/interaction-fixture.rom'
    try:
        path.write_text(source)
        subprocess.run(['v6asm',str(path),'-c','i8080','-I',str(ROOT/'src'),'-I',str(ROOT),'-o',str(rom)],cwd=ROOT,check=True,capture_output=True)
        with Emulator(rom) as emulator:
            emulator.frames(100)
            frame = emulator.frame()
            return [visible_pixels(frame,color) for color in COLORS[:count]]
    finally:
        path.unlink(missing_ok=True)


def at_position(observed, player, x, y, poses=None):
    """Exact origin and visible mask, allowing live poses and later occluders."""
    if poses is None:
        poses = [pose for pose in range(16) if (pose & 7) != 1]
    occluders = set().union(*observed[player+1:])
    for pose in poses:
        pixels = {(int(x)*256//352+2+dx, int(y)+4+dy)
                  for dy,row in enumerate(animation_silhouette(original(),pose))
                  for dx,value in enumerate(row) if value}
        if observed[player] == pixels - occluders:
            return True
    return False


def main():
    two = fixture(2)
    assert at_position(two,0,160,12), 'Upper rabbit bounces after falling stomp'
    assert at_position(two,1,160,26,[1]), 'Victim freezes during five-tick death pose'
    six = fixture(6)
    assert not at_position(six,1,160,26,list(range(16))), 'Victim respawns after five death ticks'
    others = [(224,80,0,0)]
    side = fixture(2,[(160,16,1,0),(170,16,-1,0)]+others)
    assert at_position(side,0,156,16) and at_position(side,1,170,16), 'Side contact separates and exchanges momentum'
    rising = fixture(2,[(160,16,0,-1),(160,26,0,-1)]+others)
    assert at_position(rising,1,160,25), 'Rising upper rabbit cancels lower ascent'
    shallow = fixture(2,[(160,16,0,0),(160,21.999,0,0)]+others)
    deep = fixture(2,[(160,16,0,0),(160,22,0,0)]+others)
    assert at_position(shallow,0,160,16) and at_position(deep,0,160,12), 'Vertical cutoff is 6.0, including fractions'
    inside = fixture(2,[(160,16,0,0),(171.999,26,0,0)]+others)
    outside = fixture(2,[(160,16,0,0),(172,26,0,0)]+others)
    assert at_position(inside,0,160,12) and at_position(outside,0,160,16), 'Horizontal contact is strictly below 12.0'
    for count in (2,3):
        blocked = fixture(6,[(128,54,0,0),(128,64,0,0)]+others,count=count)
        assert not at_position(blocked,1,128,64,list(range(16))), f'Respawn must finish when old two candidates are occupied: {count}'
    print('PASS: visible stomp bounce, five-tick respawn, side exchange, rising contact, fractional cutoffs')


if __name__ == '__main__':
    main()
