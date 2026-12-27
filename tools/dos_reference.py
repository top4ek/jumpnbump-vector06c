#!/usr/bin/env python3
"""Independent ordinary-physics oracle extracted from the pinned DOS C source.

This is a host execution of steer_players, not a DOS runtime measurement.
Only player 0 is enabled; pair collisions, respawn, sound, decoration and cheats
are outside this oracle. Map accesses outside the original array abort explicitly.
CLI: JSON {initial: {x,y,vx,vy,ready,abort,water,direction}, actions: [0..7]}.
Coordinates/velocities are signed 16.16 integers. Bits: left=1,right=2,jump=4.
Output includes the initial state followed by one state per original DOS tick.
"""
from pathlib import Path
from zipfile import ZipFile
import argparse
import hashlib
import json
import re
import subprocess
import sys

SOURCE_SHA256 = '616a4a5a0453ade4ac59acc6da1e0150cf7805dbf4fd885b43ccc8412e0b4101'
FIELDS = ('x', 'y', 'vx', 'vy', 'ready', 'abort', 'water', 'direction')
ROOT = Path(__file__).resolve().parents[1]


def build(archive, output):
    """Build verbatim original control flow, with a checked map adapter and stubs."""
    archive, output = Path(archive), Path(output)
    if hashlib.sha256(archive.read_bytes()).hexdigest() != SOURCE_SHA256:
        raise ValueError('Original archive SHA256 mismatch')
    with ZipFile(archive) as z:
        main = z.read('MAIN.C').decode('cp437').replace('\r\n', '\n')
        globals_h = z.read('GLOBALS.H').decode('cp437').replace('\r\n', '\n')
        dat = z.read('JUMPBUMP.DAT')
    import struct
    entries = {}
    for index in range(struct.unpack_from('<I', dat)[0]):
        name, offset, size = struct.unpack_from('<12sII', dat, 4 + 20 * index)
        entries[name.rstrip(b'\0').decode('ascii')] = dat[offset:offset + size]
    cells = [int(chr(c)) for c in entries['levelmap.txt'] if 48 <= c <= 52]
    if len(cells) != 22 * 16:
        raise ValueError('Expected original 22x16 runtime map')
    # Explicit compatibility map: artwork/source ice/land in arena rows 9..11.
    initializer = re.search(r'char ban_map\[17\]\[22\] = \{(.*?)\};', main, re.S)[1]
    source_cells = list(map(int, re.findall(r'\d+', initializer)))
    assert len(source_cells) == 352
    cells[9*22:12*22] = source_cells[9*22:12*22]
    cells += [1] * 22
    definitions = globals_h.split('// main.c')[0]
    definitions = re.sub(r'^#include[^\n]*\n', '', definitions, flags=re.M)
    physics = main.split('void steer_players(void) {', 1)[1].split('\nvoid position_player(', 1)[0]
    physics = 'void steer_players(void) {' + physics
    # Native long is 64-bit on LP64; use explicitly 32-bit original literals.
    physics = re.sub(r'(\d+)L\b', r'INT32_C(\1)', physics)
    # Preserve every branch, expression and statement; refuse undefined DOS reads.
    physics = re.sub(r'ban_map\[([^\[\]]+)\]\[([^\[\]]+)\]', r'tile(\1, \2)', physics)
    uncommented = re.sub(r'/\*.*?\*/|//[^\n]*', '', physics, flags=re.S)
    if 'ban_map[' in uncommented:
        raise ValueError('Unadapted map access')
    animation = re.search(r'int player_anim_data\[\] = \{.*?\};', main, re.S).group()
    source = '#include <stdio.h>\n#include <stdlib.h>\n#include <stdint.h>\n#include <limits.h>\n' + definitions
    source += '\n_Static_assert(sizeof(int)==4 && CHAR_BIT==8, "DOS int width required");\n'
    source += '_Static_assert((-1 >> 1)==-1, "DOS arithmetic signed right shift required");\n'
    source += 'char ban_map[17][22]={' + ','.join(map(str, cells)) + '};\n'
    source += r'''
char pogostick, bunnies_in_space, jetpack, blood_is_thicker_than_water;
struct { struct { int ticks,image; } frame[10]; } object_anims[8];
static int action, tick_number;
static int tile(int row, int col) {
    if(row<0 || row>=17 || col<0 || col>=22) {
        fprintf(stderr,"DOS reference coverage: map[%d][%d] outside original array at tick %d\n",row,col,tick_number);
        exit(3);
    }
    return ban_map[row][col];
}
int key_pressed(int key) {
    if(key==KEY_PL1_LEFT) return !!(action&1);
    if(key==KEY_PL1_RIGHT) return !!(action&2);
    if(key==KEY_PL1_JUMP) return !!(action&4);
    return 0;
}
void read_mouse(void) {}
void read_joy(void) {}
unsigned short rnd(unsigned short max) { (void)max; return 0; }
void add_object(char t, short x, short y, int32_t vx, int32_t vy, short a, short f) {
    (void)t;(void)x;(void)y;(void)vx;(void)vy;(void)a;(void)f;
}
void dj_play_sfx(int a,int b,int c,int d,int e,int f) {
    (void)a;(void)b;(void)c;(void)d;(void)e;(void)f;
}
void position_player(short n) { (void)n; fputs("respawn outside oracle scope\n",stderr);exit(4); }
'''
    source += '\n#line 689 "vendor/MAIN.C"\n' + physics + '\n#line 1 "dos_reference_driver.c"\n'
    source += r'''
static void emit(void) {
    printf("%d %d %d %d %d %d %d %d\n",player[0].x,player[0].y,
      player[0].x_add,player[0].y_add,player[0].jump_ready,
      player[0].jump_abort,player[0].in_water,player[0].direction);
}
int main(void) {
''' + animation + r'''
    int ready,abort_jump,water,direction;
    for(int a=0;a<7;a++) {
        player_anims[a].num_frames=player_anim_data[a*10];
        player_anims[a].restart_frame=player_anim_data[a*10+1];
        for(int f=0;f<4;f++) {
            player_anims[a].frame[f].image=player_anim_data[a*10+2+f*2];
            player_anims[a].frame[f].ticks=player_anim_data[a*10+3+f*2];
        }
    }
    if(scanf("%d%d%d%d%d%d%d%d",&player[0].x,&player[0].y,
      &player[0].x_add,&player[0].y_add,&ready,&abort_jump,&water,&direction)!=8) return 2;
    player[0].enabled=1;player[0].jump_ready=ready;player[0].jump_abort=abort_jump;
    player[0].in_water=water;player[0].direction=direction;
    emit();
    while(scanf("%d",&action)==1) { tick_number++;steer_players();emit(); }
    return 0;
}
'''
    output.parent.mkdir(parents=True, exist_ok=True)
    c_path = output.with_suffix('.c')
    c_path.write_text(source)
    subprocess.run(['cc', '-std=c11', '-O2', '-fwrapv', '-Werror=implicit-function-declaration', str(c_path), '-o', str(output)], check=True)
    return output


def trace(initial, actions, executable):
    """Run explicit state/actions, returning original fixed-point states."""
    state = dict(x=64 << 16, y=16 << 16, vx=0, vy=0, ready=1, abort=0, water=0, direction=0)
    if set(initial) - set(FIELDS):
        raise ValueError('Unknown initial state fields')
    state.update(initial)
    for name, value in state.items():
        if type(value) is not int or not -(1 << 31) <= value < (1 << 31):
            raise ValueError(f'{name} must be signed int32')
    for name in ('ready', 'abort', 'water', 'direction'):
        if state[name] not in (0, 1):
            raise ValueError(f'{name} must be 0 or 1')
    if any(type(a) is not int or not 0 <= a <= 7 for a in actions):
        raise ValueError('Actions must be integers 0..7')
    lines = [' '.join(str(state[f]) for f in FIELDS)] + [str(a) for a in actions]
    result = subprocess.run([str(Path(executable).resolve())], input='\n'.join(lines)+'\n', text=True, capture_output=True)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or f'oracle exit {result.returncode}')
    states = [dict(zip(FIELDS, map(int, row.split()))) for row in result.stdout.splitlines()]
    if len(states) != len(actions)+1:
        raise ValueError('Incomplete reference trace')
    return states


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path, default=ROOT/'vendor/jnb-src.zip')
    parser.add_argument('--output', type=Path, default=ROOT/'build/dos-reference')
    parser.add_argument('--build-only', action='store_true')
    args = parser.parse_args()
    executable = build(args.archive, args.output)
    if not args.build_only:
        scenario = json.load(sys.stdin)
        json.dump(trace(scenario.get('initial', {}), scenario['actions'], executable), sys.stdout)
        print()

if __name__ == '__main__':
    main()
