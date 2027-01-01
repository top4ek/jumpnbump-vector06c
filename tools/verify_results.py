"""Compare rendered result cells with the final totals and victim matrix."""
from struct import pack
import subprocess
from assets import ui_fonts
from capture import save, ROOT
from emulator import ENTER, ESCAPE, TAB, Emulator
from verify_ui import press

NAMES = ('DOTT', 'JIFFY', 'FIZZ')
FONT, INDEX, _, _ = ui_fonts()


def check(case, count, matrix):
    scores = [sum(matrix[i:i+3]) for i in (0,3,6)]
    frozen = pack('<3I4x9I', *scores, *matrix)
    # Seed the last completed tick; dispatch the real end-of-round UI.
    source = (ROOT/'src/game.asm').read_text()
    source = source[:source.index('MAIN:')] + f'''MAIN:
        MVI A,{count}
        STA PLAYERCOUNT
        CALL UI_START
        DI
        LXI D,FROZEN
        LXI H,SCORES
        MVI B,{len(frozen)}
        CALL COPY
        LDA PENDING
        STA CONSUMED
        MVI A,2
        STA UICMD
        CALL UI_CONTROL
FINISHED: CALL UI_CONTROL
        HLT
        JMP FINISHED
FROZEN: .db {','.join(map(str,frozen))}
''' + source[source.index('IRQ:'):]
    path = ROOT/'build/result-fixture.asm'
    path.write_text(source)
    rom = path.with_suffix('.rom')
    subprocess.run(['v6asm',str(path),'-c','i8080','-I',str(ROOT/'src'),'-o',str(rom)],
                   cwd=ROOT,check=True)
    with Emulator(rom) as emu:
        emu.frames(250)
        assert bytes(emu.request(93,{'addr':0x7300,'len':52})['data']) == frozen
        save(emu, f'results-{case}.png')
        pixels = emu.frame()['pixels']
        if count == 2:
            # No overlay in the third header, scorer row or victim column.
            for x,y in ((27,56),(6,168),(31,92),(31,136)):
                addr = 0x8000 + 256*x + 248-y
                assert not any(emu.request(93,{'addr':addr,'len':8})['data']), case
        if any(matrix):
            press(emu, ENTER)
            emu.frames(100)
            data = emu.request(93,{'addr':0x7300,'len':52})['data']
            assert not any(data[:12]) and not any(data[16:]), case

    def text(x, y, label):
        for col, char in enumerate(label, x):
            offset = INDEX[ord(char)-32]*8
            for dy, row in enumerate(FONT[offset:offset+8]):
                start = ((y+dy)*512+col*16)*4
                bits = sum((pixels[start+dx*8] == 224) << (7-dx) for dx in range(8))
                assert bits == row, (case,label,col,dy,bits,row)

    text(5,224,'ENTER: PLAY  ESC: MENU')
    active = scores[:count]
    best = max(active)
    if active.count(best) == 1:
        text(9,24,'WINNER:')
        text(17,24,NAMES[active.index(best)])
    else:
        text(14,24,'DRAW')
    for i, total in enumerate(active):
        text(5+11*i,56,NAMES[i])
        text(6,80+44*i,NAMES[i])
        text(24-len(str(total)),80+44*i,str(total))
        for j in range(count):
            value = '-' if i == j else str(matrix[3*i+j])
            text(10+11*j-len(value),92+44*i,value)
    print('PASS: frozen results', case, active)


def replay(count, layout):
    with Emulator(ROOT/'build/jumpnbump.rom') as emu:
        def held(key, mode):
            emu.request(47, dict(scancode=key, action=1))
            emu.frames(120)
            assert list(emu.request(93, dict(addr=0x7280, len=2))['data']) == [count, mode]
            assert emu.request(93, dict(addr=0x706f, len=1))['data'][0] == layout
            emu.request(47, dict(scancode=key, action=0))
            emu.frames(8)

        emu.frames(120)
        press(emu, ord(str(count)))
        if layout:
            press(emu, TAB)
        menu = emu.frame()['pixels']
        held(ENTER, 1)
        spawn = emu.frame()['pixels']
        for _ in range(2):
            press(emu, ord('W' if layout else 'D'))
            assert emu.frame()['pixels'] != spawn
            held(ESCAPE, 2)
            held(ENTER, 1)
            assert emu.frame()['pixels'] == spawn, (count, layout, 'rematch')
            held(ESCAPE, 2)
            held(ESCAPE, 0)
            assert emu.frame()['pixels'] == menu, (count, layout, 'setup')
            held(ENTER, 1)
        print('PASS: two rematches and setup returns', count, layout)


if __name__ == '__main__':
    for count in (2, 3):
        for layout in (0, 1):
            replay(count, layout)
    check('two', 2, (0,101,0, 99,0,0, 999,0,0))
    check('zero', 2, (0,)*9)
    check('three', 3, (0,1,3, 4,0,2, 2,3,0))
    check('shared', 3, (0,4,1, 2,0,3, 1,1,0))
    check('all', 3, (0,1,2, 2,0,1, 1,2,0))
    check('wide', 3, (0,7,0, 7,0,0, 4294967294,1,0))
