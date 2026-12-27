#!/usr/bin/env python3
"""Diagnose emulated-machine budget, using explicit instrumentation counters.

This is a profiling seam, not a behavioral RAM assertion. The production loop,
map, input and physics remain unchanged; instrumented calls add overhead.
Rates use machine cycles at stock 3MHz, never host execution wall time.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

RATIO=4418232/4107875
FRAME_CYCLES=59904
FRAME_HZ=3000000/FRAME_CYCLES


def fixture(root, output, layout, count):
    source=(root/'src/game.asm').read_text()
    output.mkdir(parents=True,exist_ok=True)
    source=source.replace('        CALL UI_INIT', f'        MVI A,{count}\n        STA PLAYERCOUNT\n        LXI H,UICACHE\n        MVI B,12\nBUDGETHUDINIT: MVI M,255\n        INX H\n        DCR B\n        JNZ BUDGETHUDINIT\n        MVI A,1\n        STA UIMODE\n        CALL RENDER\n        CALL UI_HUD', 1)
    source=source.replace('        LXI D,INITIAL',
        f'        LXI H,7E00h\nSTACKCANARY: MVI M,165\n        INX H\n        MOV A,H\n        CPI 7Fh\n        JNZ STACKCANARY\n        LXI H,0\n        SHLD 7380h\n        SHLD 7382h\n        MVI A,{layout}\n        STA KEYLAYOUT\n        LXI D,INITIAL',1)
    source=source.replace('        CALL STEP\n','        CALL STEP\n        LHLD 7380h\n        INX H\n        SHLD 7380h\n')
    source=source.replace('        CALL RENDER\n','        CALL RENDER\n        LHLD 7382h\n        INX H\n        SHLD 7382h\n')
    for include in ('math.asm','keyboard.asm','physics.asm','interactions.asm'):
        source=source.replace(f'.include "{include}"',f'.include "{root}/src/{include}"')
    path=output/f'budget-{count}-layout-{layout}.asm'
    path.write_text(source)
    rom=path.with_suffix('.rom')
    subprocess.run(['v6asm',str(path),'-c','i8080','-I',str(root/'src'),'-o',str(rom)],cwd=root,check=True,capture_output=True)
    return rom


def memory(emu,addr,length):
    if not 1<=length<=16:
        raise ValueError('Legacy memory protocol supports one short line here')
    data=emu.request(16,dict(addr=addr,len=length))['data']
    return bytes.fromhex(data[:length*3])


def snapshot(emu):
    queue=memory(emu,0x7060,12)
    counters=memory(emu,0x7380,4)
    return dict(produced=queue[0],consumed=queue[1],overrun=queue[2],
                queued=(queue[0]-queue[1])%256,
                fraction=int.from_bytes(queue[4:8],'little'),
                irqs=int.from_bytes(queue[8:10],'little'),
                ticks=int.from_bytes(counters[:2],'little'),
                renders=int.from_bytes(counters[2:],'little'))


class RenderSamples:
    """Track 16-bit pass deltas and gaps between nonempty observations."""

    def __init__(self, counter):
        self.counter = counter
        self.total = self.active = self.multiple = 0
        self.last = self.shortest = self.longest = None
        self.gap_cycles = 0

    def observe(self, counter, cycles):
        delta = (counter - self.counter) % 65536
        if not delta:
            return
        self.counter = counter
        self.total += delta
        self.active += 1
        self.multiple += delta > 1
        if self.last is not None:
            gap = cycles - self.last
            self.gap_cycles += gap
            self.shortest = gap if self.shortest is None else min(self.shortest, gap)
            self.longest = gap if self.longest is None else max(self.longest, gap)
        self.last = cycles

    def report(self):
        gaps = max(0, self.active - 1)
        return dict(completed_renders=self.total, samples_with_renders=self.active,
                    samples_with_multiple_renders=self.multiple, sampled_gap_count=gaps,
                    sampled_gap_ms_min=self.shortest / 3000 if gaps else None,
                    sampled_gap_ms_max=self.longest / 3000 if gaps else None,
                    sampled_gap_ms_mean=self.gap_cycles / (3000 * gaps) if gaps else None,
                    interval_sampling='Gaps between machine-frame samples with RENDER completions '
                                      '(~19.97 ms resolution), not completion times or visible frames. '
                                      'Pass totals include no-op calls.')


def run(root,output,layout,count,frames,Emulator,mapping):
    rom=fixture(root,output,layout,count)
    blocks=[]
    with Emulator(rom) as emu:
        emu.frames(100)
        baseline=previous=snapshot(emu)
        cycles=0
        held=set()
        samples=RenderSamples(baseline['renders'])
        elapsed_cycles=0
        previous_total=0
        max_queue=baseline['queued']
        for phase in range(frames//25):
            direction=(phase//2)%2
            codes={triplet[direction] for triplet in mapping}
            if phase%2==0:
                codes|={triplet[2] for triplet in mapping}
            for code in held-codes:
                emu.request(47,dict(scancode=code,action=0))
            for code in codes-held:
                emu.request(47,dict(scancode=code,action=1))
            held=codes
            for _ in range(25):
                result=emu.frames(1)
                cycles+=result['cc']
                elapsed_cycles+=result['cc']
                sample=snapshot(emu)
                max_queue=max(max_queue,sample['queued'])
                samples.observe(sample['renders'],elapsed_cycles)
            if (phase+1)%4==0:
                current=sample
                ticks=(current['ticks']-previous['ticks'])%65536
                renders=samples.total-previous_total
                previous_total=samples.total
                irqs=(current['irqs']-previous['irqs'])%65536
                blocks.append(dict(machine_frames=cycles/FRAME_CYCLES,cycles=cycles,
                    irqs=irqs,ticks=ticks,renders=renders,queued=current['queued'],overrun=current['overrun']))
                previous=current
                cycles=0
        final=sample
        stack = b''.join(memory(emu, address, 16) for address in range(0x7E00,0x7F00,16))
        touched = [0x7E00+i for i,value in enumerate(stack) if value != 165]
        stack_low = min(touched) if touched else 0x7F00
    total_cycles=sum(b['cycles'] for b in blocks)
    machine_frames=total_cycles/FRAME_CYCLES
    seconds=total_cycles/3000000
    ticks=sum(b['ticks'] for b in blocks)
    irqs=sum(b['irqs'] for b in blocks)
    windows=[b['renders']/(b['cycles']/3000000) for b in blocks]
    return dict(layout=layout,players=count,frames_requested=frames,cycles=total_cycles,
        machine_frames=machine_frames,emulated_seconds=seconds,
        serviced_irqs=irqs,estimated_missed_irqs=machine_frames-irqs,
        completed_physics_ticks=ticks,expected_physics_ticks=machine_frames*RATIO,
        physics_rate_hz=ticks/seconds,expected_physics_rate_hz=FRAME_HZ*RATIO,
        physics_rate_fraction=ticks/(machine_frames*RATIO),
        render_passes_per_second=samples.total/seconds,
        min_100frame_window_passes_per_second=min(windows),
        max_100frame_window_passes_per_second=max(windows),
        initial_queue=baseline['queued'],final_queue=final['queued'],
        max_observed_queue=max_queue,overrun=final['overrun'],
        physics_queue_change=final['queued']-baseline['queued'],
        stack_lowest_observed=hex(stack_low),stack_bytes_observed=0x7F00-stack_low,stack_guard_intact=stack[:128]==bytes([165])*128,
        **samples.report(),
        blocks=blocks,rom_sha256=hashlib.sha256(rom.read_bytes()).hexdigest())


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument('--output',type=Path)
    parser.add_argument('--frames',type=int,default=2000)
    parser.add_argument('--layout',type=int,choices=(0,1),action='append')
    parser.add_argument('--players',type=int,choices=(2,3),action='append')
    args=parser.parse_args()
    if args.frames<100 or args.frames%100:
        parser.error('--frames must be a positive multiple of 100')
    root=args.root.resolve()
    output=(args.output or root/'build/budget').resolve()
    sys.path.insert(0,str(root/'tools'))
    from emulator import Emulator
    from verify_layouts import LAYOUTS
    source_hashes={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest()
                   for p in sorted((root/'src').glob('*.asm'))}
    result=dict(stock_cpu_hz=3000000,cycles_per_machine_frame=FRAME_CYCLES,
                stock_frame_hz=FRAME_HZ,simulation_ratio='4418232/4107875',
                scenario='2/3 players, 25 machine frames per phase: left+jump,left,right+jump,right; repeat',
                source_sha256=source_hashes,instrumentation='7380 completed STEP word;7382 completed RENDER word; overhead included',
                results=[])
    for count in args.players or [2,3]:
        for layout in args.layout or [0,1]:
            result['results'].append(run(root,output,layout,count,args.frames,Emulator,LAYOUTS[layout][:count]))
    result['sources_unchanged_during_run']=all(hashlib.sha256((root/p).read_bytes()).hexdigest()==value for p,value in source_hashes.items())
    output.mkdir(parents=True,exist_ok=True)
    (output/'result.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__':
    main()
