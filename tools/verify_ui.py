#!/usr/bin/env python3
"""Menu, start and restart via keyboard and visible ROM frames only."""
from pathlib import Path
from emulator import ENTER, ESCAPE, TAB, Emulator
from verify_motion import bounds
ROOT = Path(__file__).resolve().parents[1]
COLORS = [(224,0,0), (224,224,0), (224,0,192), (0,224,192)]


def press(emu,key):
    emu.request(47,{'scancode':key,'action':1})
    emu.frames(8)
    emu.request(47,{'scancode':key,'action':0})
    emu.frames(8)


def visible(emu,color):
    try:
        frame = emu.frame()
        frame['pixels'] = frame['pixels'][:248*512*4] + bytes(8*512*4)
        bounds(frame,color)
        return True
    except AssertionError:
        return False


def main():
    with Emulator(ROOT/'build/jumpnbump.rom') as emu:
        emu.frames(120)
        assert not any(visible(emu,c) for c in (COLORS[0],COLORS[1],COLORS[3])), 'Startup must show menu, not active rabbits'
        menu = emu.frame()['pixels']
        clean_hud = menu[248*512*4:]
        press(emu, ord("2"))
        press(emu, TAB)  # Native layout
        selected = emu.frame()['pixels']
        assert selected != menu, 'Menu must visibly report count and layout'
        press(emu, ENTER)
        emu.frames(100)
        assert all(visible(emu,c) for c in COLORS[:2]), 'Two-player start missing rabbits'
        assert not any(visible(emu,c) for c in COLORS[2:]), 'Inactive rabbits must stay hidden'
        # Native second-player right=W, PC right=D. The first player always uses arrows.
        before = bounds(emu.frame(),COLORS[1])
        emu.request(47,{'scancode':ord("W"),'action':1})
        emu.frames(16)
        after = bounds(emu.frame(),COLORS[1])
        assert after[0] > before[0], (before,after,'native layout movement')
        emu.request(47,{'scancode':ord("W"),'action':0})
        press(emu, ESCAPE)
        emu.frames(60)
        assert not any(visible(emu,c) for c in (COLORS[0],COLORS[1],COLORS[3])), 'Results must hide rabbits'
        press(emu, ESCAPE)
        emu.frames(100)
        press(emu, ord("3"))
        press(emu, ENTER)
        emu.frames(100)
        assert all(visible(emu,c) for c in COLORS[:3]), 'Three-player start missing rabbits'
        assert not visible(emu,COLORS[3]), 'Fourth rabbit must stay hidden'
        press(emu, ESCAPE)
        emu.frames(60)
        press(emu, ESCAPE)
        emu.frames(100)
        press(emu, ord("4"))  # Must not change the selected three-player mode.
        press(emu, TAB)  # PC layout
        press(emu, ENTER)
        emu.frames(100)
        assert all(visible(emu,c) for c in COLORS[:3]), 'Three-player restart missing rabbits'
        assert not visible(emu,COLORS[3]), 'Removed fourth-player selection must be ignored'
        before = [bounds(emu.frame(),c) for c in COLORS[:3]]
        for key in b"FHT":  # Former PC fourth player.
            emu.request(47,dict(scancode=key,action=1))
        emu.frames(16)
        assert [bounds(emu.frame(),c) for c in COLORS[:3]] == before, 'Removed fourth-player keys must not control the remaining rabbits'
        for key in b"FHT":
            emu.request(47,dict(scancode=key,action=0))
    print('PASS: visible startup menu, player count, layout, start and restart')
    return clean_hud


def check_hud_damage(emu, logical_x):
    left = logical_x * 256 // 352 + 2

    def red(frame, top):
        data = frame['pixels']
        return {(x,y) for y in range(top,256) for x in range(left,left+8)
                if data[(y*512+x*2)*4:(y*512+x*2)*4+3] == bytes(COLORS[0])}

    baseline = red(emu.frame(), 248)
    if logical_x == 31:
        assert {x for x,y in baseline} == {24}, 'Expected only the last T right column'

    def advance(action):
        emu.request(47, dict(scancode=ENTER, action=action))
        emu.frames(16)
        return emu.frame()

    entry = advance(1)
    overlap = advance(0)
    departure = advance(1)
    restored = advance(0)
    assert any(y < 248 for x,y in red(entry,244)), (left,'rabbit never entered')
    assert red(entry,248) - baseline, (left,'rabbit did not overlap HUD')
    assert baseline <= red(overlap,248), (left,'missing HUD strokes during overlap')
    assert baseline - red(departure,248), (left,'departure did not expose damage')
    assert red(restored,244) == baseline, (left,'missing HUD repair or stale rabbit')
    return restored


def score_fixture(initial_score=1233, restart=False, winner=0, hud_redraw_x=None,
                  pending_escape=False, clean_hud=None):
    """A real falling stomp increments a source-width count and updates HUD."""
    import subprocess
    source = (ROOT/'src/game.asm').read_text()
    start = source.index('MAIN:')
    end = source.index('IRQ:',start)
    # Hold each picture until the host captures it. A full rotation gives
    # player zero a turn regardless of the initial render cursor.
    redraw = f'''        CALL WAITPRESS
        SET32(STATES,{hud_redraw_x}*65536)
        SET32(STATES+4,240*65536)
        CALL ROTATEPLAYERS
        CALL WAITRELEASE
        CALL UI_HUD
        CALL WAITPRESS
        SET32(STATES,160*65536)
        SET32(STATES+4,16*65536)
        CALL ROTATEPLAYERS
        CALL WAITRELEASE
        CALL UI_HUD
        DI
        JMP UISCOREDONE
ROTATEPLAYERS:
        CALL RENDER
        CALL RENDER
        JMP RENDER
''' if hud_redraw_x is not None else ''
    if clean_hud is not None:
        redraw = f'''        CALL WAITPRESS
        MVI A,2
        STA SCORES+{winner*4}
        CALL UI_HUD
        JMP UISCOREDONE
'''
    if redraw:
        redraw += '''WAITPRESS:
        EI
        HLT
        DI
        CALL SCANKEYS
        LDA KEYROWS
        ANI 4
        JZ WAITPRESS
        RET
WAITRELEASE:
        EI
        HLT
        DI
        CALL SCANKEYS
        LDA KEYROWS
        ANI 4
        JNZ WAITRELEASE
        RET
'''
    # Freeze matrix samples across the real score repaint and next dispatch.
    # Escape is sampled by the glyph painter, Enter by UI_CONTROL.
    if pending_escape:
        restart = True
        redraw = '''        DI
        LDA PENDING
        STA CONSUMED
        MVI A,4
        STA KEYROWS+1
        CALL UI_HUD
        XRA A
        STA KEYROWS+1
        MVI A,4
        STA KEYROWS
        CALL UI_CONTROL
''' + redraw
    else:
        redraw = '        CALL UI_HUD\n' + redraw
    idle = '''UISCOREDONE: LDA PENDING
        STA CONSUMED
        CALL UI_CONTROL
        EI
        HLT
        JMP UISCOREDONE
''' if restart else '''        DI
UISCOREDONE: HLT
        JMP UISCOREDONE
'''
    source = source[:start] + f'''MAIN:
        MVI A,3
        STA PLAYERCOUNT
        CALL UI_START
        SET32(SCORES+{winner*4},{initial_score})
        CALL STEP
        CALL STEP
        CALL RENDER
{redraw}
{idle}
''' + source[end:]
    start = source.index('INITIAL:\n')
    end = source.index('MASKS:',start)
    rows = []
    spawns=[(64,16),(272,0),(224,80)]
    spawns[winner]=(160,16)
    spawns[(winner+1)%3]=(160,26)
    for x,y in spawns:
        state = bytearray(32)
        state[2:4] = x.to_bytes(2,'little')
        state[6:8] = y.to_bytes(2,'little')
        state[18] = 1
        rows.append('        .db '+','.join(map(str,state)))
    source = source[:start]+'INITIAL:\n'+'\n'.join(rows)+'\n'+source[end:]
    if not restart:
        irq = source.index('IRQ:')
        irq_end = source.index('COPY:',irq)
        source = source[:irq]+'IRQ: EI\n        RET\n'+source[irq_end:]
    path = ROOT/'build/ui-score-fixture.asm'
    path.write_text(source)
    rom = path.with_suffix('.rom')
    subprocess.run(['v6asm',str(path),'-c','i8080','-I',str(ROOT/'src'),'-o',str(rom)],
                   cwd=ROOT,check=True,capture_output=True)
    frames = []
    with Emulator(rom) as emu:
        # Include cold startup and the falling stomp, then inspect nonzero HUD.
        emu.frames(300)
        if pending_escape:
            assert not any(visible(emu,c) for c in COLORS[:2]), 'Enter displaced match Escape'
        elif hud_redraw_x is not None:
            frames.append((check_hud_damage(emu, hud_redraw_x), (initial_score+1)%100))
        else:
            frames.append((emu.frame(), (initial_score+1)%100))
            if clean_hud is not None:
                press(emu, ENTER)
                frames.append((emu.frame(), 2))
        if restart:
            if not pending_escape:
                press(emu, ESCAPE)
                emu.frames(60)
            press(emu, ESCAPE)
            emu.frames(100)
            press(emu, ENTER)
            frames.append((emu.frame(), 0))
    # A compact public image oracle for conventional 5x7 numeral shapes.
    glyphs = {
        0:(14,17,19,21,25,17,14), 1:(4,12,4,4,4,4,14),
        3:(30,1,1,14,1,1,30), 4:(2,6,10,18,31,2,2),
        6:(14,16,16,30,17,17,14), 7:(31,1,2,4,8,8,8),
    }
    letters = {
        'D':(30,17,17,17,17,17,30), 'O':(14,17,17,17,17,17,14),
        'T':(31,4,4,4,4,4,4), 'J':(7,2,2,2,2,18,12),
        'I':(14,4,4,4,4,4,14), 'F':(31,16,16,30,16,16,16),
        'Y':(17,17,10,4,4,4,4), 'Z':(31,1,2,4,8,16,31),
    }
    glyphs.update({2:(14,17,1,2,4,8,31),5:(31,16,16,30,1,1,30),8:(14,17,17,14,17,17,14),9:(14,17,17,15,1,1,14)})
    letters.update({str(n):rows for n,rows in glyphs.items()})
    def normalized(points):
        left = min(x for x,y in points)
        return frozenset((x-left,y) for x,y in points)
    alphabet = {
        normalized({(x,y) for y,row in enumerate(rows) for x in range(5) if row & (16>>x)}):char
        for char,rows in letters.items()
    }
    names = ('DOTT','JIFFY','FIZZ')
    for frame,score in frames:
        # Recognize glyphs from the final picture, without fixing HUD X
        # positions or exact separator widths. Names and numeric values matter.
        columns = {}
        player_colors = {(224,0,0), (224,224,0), (224,0,192)}
        for y in range(248,256):
            for x in range(256):
                offset = (y*512+x*2)*4
                if tuple(frame['pixels'][offset:offset+3]) in player_colors:
                    columns.setdefault(x,set()).add((x,y-248))
                elif clean_hud is not None:
                    pos = offset - 248*512*4
                    assert frame['pixels'][offset:offset+8] == clean_hud[pos:pos+8], (
                        winner, score, x, y, 'HUD background differs from clean arena')
        text = ''
        previous = -1
        points = set()
        for x in sorted(columns):
            if points and x > previous+1:
                text += alphabet[normalized(points)]
                points = set()
                if x-previous >= 4:
                    text += ' '
            points.update(columns[x])
            previous = x
        if points:
            text += alphabet[normalized(points)]
        expected = ' '.join(f'{name} {score if player==winner else 0:02d}' for player,name in enumerate(names))
        assert text == expected, (text,expected,'readable names and score after stomp, redraw or keyboard restart')
        for player,color in enumerate(((224,0,0),(224,224,0),(224,0,192))):
            hits = 0
            for y in range(248,256):
                for x in range(256):
                    offset = (y*512+x*2)*4
                    if tuple(frame['pixels'][offset:offset+3]) == color:
                        hits += 1
            assert hits, (player,color,'HUD slot must use the matching rabbit color')
    print(f'PASS: visible score {initial_score}->{initial_score+1}, HUD carries, restart via keyboard={restart}, HUD redraw X={hud_redraw_x}')


if __name__ == '__main__':
    clean_hud = main()
    for winner in range(3):
        score_fixture(0, winner=winner, clean_hud=clean_hud)
    score_fixture()
    score_fixture(65535)
    score_fixture(16777215)
    score_fixture(2147483646)
    score_fixture(65535,restart=True)
    score_fixture(pending_escape=True)
    score_fixture(65535,winner=2)
    score_fixture(hud_redraw_x=0)
    score_fixture(hud_redraw_x=31)  # Only the right byte of a shifted HUD cell.
