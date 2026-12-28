#!/usr/bin/env python3
"""Check visible pair contacts and three-player attribution in fixture ROMs."""
from struct import unpack_from
from pathlib import Path
import subprocess
from emulator import Emulator
from verify_reference import visible_pixels
from assets import animation_silhouette
ROOT = Path(__file__).resolve().parents[1]
COLORS = [(224,0,0),(224,224,0),(224,0,192)]


def fixture(ticks, players=None, count=3, *, snapshot=False, finish_layout=None):
    source = (ROOT/'src/game.asm').read_text()
    source = source.replace('        CALL UI_INIT', f'        MVI A,{count}\n        STA PLAYERCOUNT\n        MVI A,1\n        STA UIMODE\n        CALL RENDER', 1)
    start = source.index('MAIN:')
    end = source.index('IRQ:',start)
    if finish_layout is None:
        source = source[:start] + 'MAIN:\n' + '        CALL STEP\n'*ticks + '        CALL RENDER\n'*count + '        DI\nFIXSTOP: HLT\n        JMP FIXSTOP\n' + source[end:]
    else:
        # A short Escape followed by release before MAIN runs must neither
        # erase a queued stomp nor admit another tick. Exercise counter wrap.
        source = source[:start] + f'''        DI
        MVI A,{finish_layout}
        STA KEYLAYOUT
        MVI A,255
        STA PENDING
        STA CONSUMED
        SET32(SCORES,65535)
        SET32(BUMPED+4,65535)
{'        CALL IRQ' * ticks}
        MVI A,4
        STA KEYROWS+1
        CALL IRQ
        XRA A
        STA KEYROWS+1
        CALL IRQ
''' + source[start:]
        source = source.replace('        CALL SCANKEYS', '', 1)
        source = source.replace('        EI\n        RET\nWAIT:', '        RET\nWAIT:', 1)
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
    if finish_layout is None:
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
            if snapshot:
                # Stock ROM, unbanked RAM: STATES, SCORES and BUMPED.
                return bytes(emulator.request(93, {"addr": 0x7100, "len": 0x234})["data"])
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
                  for dy,row in enumerate(animation_silhouette(pose))
                  for dx,value in enumerate(row) if value}
        if observed[player] == pixels - occluders:
            return True
    return False


def check_three_way():
    arena = (ROOT/'build/level-map.bin').read_bytes()
    chain = [(160,16,0,0), (160,26,0,0), (160,36,0,0)]
    claims = [(152,16,0,0), (160,26,0,0), (168,16,0,0)]
    # Pairs resolve 01, 02, 12. The middle rabbit can stomp in its
    # death tick. Both claimants bounce, but only the first scores.
    for name, players, awards, bouncing in (
        ('chain', chain, [(0,1), (1,2)], (0,1)),
        ('reverse chain', chain[::-1], [(1,0), (2,1)], (1,2)),
        ('claims', claims, [(0,1)], (0,2)),
        ('reverse claims', claims[::-1], [(0,1)], (0,2)),
    ):
        victims = {v for _, v in awards}
        matrix = tuple(int((w,v) in awards) for w in range(3) for v in range(3))
        scores = tuple(sum(matrix[i:i+3]) for i in (0,3,6))
        for tick in (1,6):
            ram = fixture(tick, players, snapshot=True)
            assert unpack_from('<3I', ram, 0x200) == scores, (name, tick, 'scores')
            assert unpack_from('<9I', ram, 0x210) == matrix, (name, tick, 'victim matrix')
            positions = [unpack_from('<ii', ram, i*32) for i in range(3)]
            for i, (x,y) in enumerate(positions):
                assert ram[i*32+21] == int(tick == 1 and i in victims), (name, tick, i, 'death')
                if tick == 1 and i in bouncing:
                    assert unpack_from('<i', ram, i*32+12)[0] == -4*65536, (name, i, 'bounce')
                if tick == 6 and i in victims:
                    col, dx = divmod(x, 16*65536)
                    row, dy = divmod(y, 16*65536)
                    assert not dx and not dy and 0 <= col < 22 and 0 <= row < 16, (name, i, x, y)
                    tile = row*22 + col
                    assert arena[tile] == 0 and arena[tile+22] in (1,3), (name, i, col, row)
                    for j, (px,py) in enumerate(positions):
                        if i != j:
                            assert max(abs(col*16 - (px >> 16)), abs(row*16 - (py >> 16))) >= 32, (name, i, j)
    print('PASS: three-way chains and competing claims in both orders, scores, victims, bounce and respawn')


def check_round_end():
    chain = [(160,16,0,0), (160,26,0,0), (160,36,0,0)]
    for count in (2,3):
        for layout in (0,1):
            for queued in (0,1):
                ram = fixture(queued, chain, count, snapshot=True, finish_layout=layout)
                case = count, layout, queued
                assert ram[0x181] == 2, (case, 'missed results')
                first = 65535 + queued
                second = queued if count == 3 else 0
                assert unpack_from('<3I', ram, 0x200) == (first,second,0), case
                assert unpack_from('<9I', ram, 0x210) == (0,first,0,0,0,second,0,0,0), case
                assert unpack_from('<i', ram, 12)[0] == -4*65536*queued, (case, 'extra tick')
    print('PASS: Escape before/after queued contacts, full totals and matrix, both rosters/layouts')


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
    check_three_way()
    check_round_end()


if __name__ == '__main__':
    main()
