#!/usr/bin/env python3
"""Subtract matched ROM fixture baselines to measure stock Vector call cost."""
from pathlib import Path
import argparse
import hashlib
import json
import re
import subprocess
import sys


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument('--output',type=Path)
    parser.add_argument('--repeat',type=int,default=4)
    args=parser.parse_args()
    root=args.root.resolve()
    output=(args.output or root/'build/cost').resolve()
    output.mkdir(parents=True,exist_ok=True)
    sys.path.insert(0,str(root/'tools'))
    from emulator import Emulator
    original=(root/'src/game.asm').read_text()
    hashes={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((root/'src').glob('*.asm'))}
    prefix,tail=original.split('MAIN:',1)
    prefix=prefix.replace('        HLT','        NOP').replace('        EI','        DI')
    # Set actions after state copy, which would otherwise overwrite them.
    prefix=prefix.replace('        CALL BG_SCREEN','        MVI A,6\n'+'\n'.join(f'        STA STATES+{p*32+16}' for p in range(3))+'\n        CALL BG_SCREEN',1)
    suffix='COPY:'+tail.split('COPY:',1)[1]
    results={}
    for operation in ('STEP','RENDER'):
        results[operation]={}
        for measured in (False,True):
            blocks=['MAIN: DI']
            for _ in range(args.repeat):
                if operation=='RENDER':
                    for p in range(3):
                        address=f'STATES+{p*32+2}'
                        blocks += [f' LDA {address}',' XRI 1',f' STA {address}']
                if measured:
                    blocks += [f' CALL {operation}']
            blocks += [' HLT','IRQ: RET']
            source=prefix+'\n'.join(blocks)+'\n'+suffix
            for include in ('math.asm','keyboard.asm','physics.asm','interactions.asm'):
                source=source.replace(f'.include "{include}"',f'.include "{root}/src/{include}"')
            path=output/f'{operation.lower()}-{int(measured)}.asm'
            path.write_text(source)
            rom=path.with_suffix('.rom')
            subprocess.run(['v6asm',str(path),'-c','i8080','-I',str(root/'src'),'-o',str(rom)],cwd=root,check=True,capture_output=True)
            with Emulator(rom) as emu:
                run=emu.request(50,dict(haltExit=True,maxFrames=3000,maxCycles=0))
                emu.request(2)
            if not run['halted']:
                raise RuntimeError(f'{operation} fixture did not halt')
            results[operation]['measured' if measured else 'baseline']=run['cc']
        cycles=(results[operation]['measured']-results[operation]['baseline'])/args.repeat
        results[operation].update(cycles_per_call=cycles,machine_frames_per_call=cycles/59904,milliseconds_per_call=cycles/3000)
    result=dict(source_sha256=hashes,repeat=args.repeat,
        scenario='STEP: three action=right+jump on actual map, interrupts disabled; RENDER: each player integer x toggles bit0, ensuring dirty regions; baseline retains same state changes',
        results=results,sources_unchanged=all(hashlib.sha256((root/p).read_bytes()).hexdigest()==h for p,h in hashes.items()))
    (output/'result.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__':
    main()
