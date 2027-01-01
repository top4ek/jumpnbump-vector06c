#!/usr/bin/env python3
"""Compare displayed ROM trajectories to original DOS steer_players C.

Fixtures only replace the scheduler and initial states: the production STEP,
physics and renderer execute unchanged. This checks pixels, never runtime RAM.
It proves per-tick ordinary mechanics, not live timing/input or DOS execution.
"""
from pathlib import Path
import re
import struct
import subprocess
from assets import SPAWNS, animation_silhouette
from dos_reference import build, trace
from emulator import Emulator

ROOT = Path(__file__).resolve().parents[1]
RGB = [(224,0,0), (224,224,0), (224,0,192)]


def fixture(name, initial, actions, target=2):
    source = (ROOT/'src/game.asm').read_text()
    source = source.replace('        CALL UI_INIT', '        MVI A,3\n        STA PLAYERCOUNT\n        MVI A,1\n        STA UIMODE\n        CALL RENDER', 1)
    steps = ['MAIN: DI']
    if actions:
        steps += [f' MVI B,{len(actions)}', ' LXI H,ACTIONTRACE', 'TRACENEXT:',
                  ' MOV A,M', ' INX H', ' PUSH B', ' PUSH H',
                  f' STA STATES+{target*32+16}', ' CALL STEP',
                  ' POP H', ' POP B', ' DCR B', ' JNZ TRACENEXT']
    steps += [' CALL RENDER', ' CALL RENDER', ' CALL RENDER', 'FIXDONE: EI', ' HLT', ' JMP FIXDONE',
              'IRQ: EI', ' RET', 'ACTIONTRACE: .db '+','.join(map(str, actions or [0]))]
    source = re.sub(r'MAIN:.*?(?=COPY:)', '\n'.join(steps)+'\n', source, count=1, flags=re.S)
    for name_asm in ('math.asm','keyboard.asm','physics.asm','interactions.asm','keymaps.asm','ui.asm'):
        source = source.replace(f'.include "{name_asm}"', f'.include "{ROOT}/src/{name_asm}"')
    initial_data=[]
    for p,(x,y) in enumerate(SPAWNS):
        state=dict(x=x<<16,y=y<<16,vx=0,vy=0,ready=1,abort=0,water=0,direction=0)
        if p == target:
            state.update(initial)
        data=struct.pack('<iiiiBBBBBB',state['x'],state['y'],state['vx'],state['vy'],0,state['direction'],state['ready'],state['abort'],state['water'],0)
        initial_data.append(' .db '+','.join(str(n) for n in data+bytes(32-len(data))))
    source = re.sub(r'INITIAL:\n.*?(?=MASKS:|END:)', 'INITIAL:\n'+'\n'.join(initial_data)+'\n',source,count=1,flags=re.S)
    path=ROOT/f'build/reference-{name}.asm'
    path.write_text(source)
    rom=path.with_suffix('.rom')
    subprocess.run(['v6asm',str(path),'-I',str(ROOT/'src'),'-c','i8080','-o',str(rom)],cwd=ROOT,check=True,capture_output=True,text=True)
    return rom


def visible_pixels(frame, rgb):
    pixels=frame['pixels']
    color=bytes(rgb)
    return {(x//2,y) for y in range(256) for x in range(0,512,2)
            if pixels[(y*512+x)*4:(y*512+x)*4+3]==color}


def expected_pixels(state, mask):
    left=(state['x']>>16)*256//352+2
    top=(state['y']>>16)+4
    return {(left+x,top+y) for y,row in enumerate(mask) for x,bit in enumerate(row)
            if bit and 0<=left+x<256 and 0<=top+y<256}


def check_case(name, initial, actions, checkpoints, executable, mask, target=2):
    defaults=dict(x=SPAWNS[target][0]<<16,y=SPAWNS[target][1]<<16)
    defaults.update(initial)
    states=trace(defaults,actions,executable)
    for tick in checkpoints:
        rom=fixture(f'{name}-{tick}',defaults,actions[:tick],target)
        with Emulator(rom) as emulator:
            # Allow cold tile decode and the complete fixture sequence to finish.
            emulator.frames(300)
            actual=visible_pixels(emulator.frame(),RGB[target])
        # Physics fixes the logical origin, not the animated silhouette. Any
        # live pose must appear at that exact C-derived origin; pose transitions
        # have their own ROM regression, independent of this physics oracle.
        expected = [expected_pixels(states[tick], candidate) for candidate in mask]
        if actual not in expected:
            raise AssertionError(f'{name} tick {tick}: no live pose at DOS origin {states[tick]}')
    print(f'PASS reference: {name}, displayed checkpoints {checkpoints}')


def main():
    executable=build(ROOT/'vendor/jnb-src.zip',ROOT/'build/dos-reference')
    mask=[animation_silhouette(pose) for pose in range(16) if (pose & 7) != 1]
    check_case('ground-right-release',{},[2]*20+[0]*20,[1,8,20,25,40],executable,mask,target=0)
    check_case('ground-reversal',{},[2]*12+[1]*16+[3]*10,[12,16,28,38],executable,mask,target=0)
    check_case('full-jump',{},[4]*45+[0]*20,[1,8,16,23,35,45,65],executable,mask)
    check_case('short-jump',{},[4]*3+[0]*35,[3,8,15,25,38],executable,mask)
    check_case('ice',dict(x=272<<16,y=208<<16),[2]*20+[0]*20,[10,20,40],executable,mask)
    check_case('water',dict(x=48<<16,y=224<<16,water=1),[0]*20+[4]*10,[1,10,20,21,30],executable,mask)
    check_case('spring',dict(x=136<<16,y=208<<16),[0]*20,[1,2,8,20],executable,mask)
    # Restored original-map boundaries: centre ice/earth, the bottom gap and
    # the bottom spring launching across that gap.
    check_case('center-ice',dict(x=176<<16,y=96<<16),[0]*50,[1,10,20,30,40],executable,mask)
    check_case('center-ground',dict(x=208<<16,y=96<<16),[0]*50,[1,10,20,30,40],executable,mask)
    check_case('gap-landing',dict(x=176<<16,y=192<<16),[0]*40,[1,5,10,20,30,40],executable,mask)
    check_case('spring-gap-crossing',dict(x=128<<16,y=208<<16),[2]*50,
               [1,10,15,20,30,40,50],executable,mask)
    print('PASS: exact displayed origins against extracted DOS C, with valid live poses; no DOS runtime or scheduler proof')

if __name__=='__main__':
    main()
