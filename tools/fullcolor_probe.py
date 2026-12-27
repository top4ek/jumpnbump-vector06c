#!/usr/bin/env python3
"""Full-color asset feasibility: real 8080 tile decoder, display and cycle probe.

Standalone experiment, not the game renderer. All four planes carry background.
The block codec is byte LZ: control bits LSB first; 0=literal, 1=distance,length.
Each 16x16 tile expands to 128 bytes: bit0..3, byte-column0..1, row0..15.
Offsets index the independently decodable tiles, permitting dirty-region restore.
"""
from pathlib import Path
import io,json,subprocess
from PIL import Image
from assets import original,planes,rle
from color_assets import encode,decode,rgb
from emulator import Emulator
ROOT=Path(__file__).resolve().parents[1]


DECODER='''
; HL compressed tile, expands exactly 128 bytes to 7200h. No full-screen shadow.
LZ_TILE:
        LXI D,7200h
        MVI A,128
        STA 7002h
LZ_GROUP:
        MOV A,M
        INX H
        STA 7000h
        MVI A,8
        STA 7001h
LZ_TOKEN:
        LDA 7000h
        ORA A
        RAR
        STA 7000h
        JC LZ_MATCH
        MOV A,M
        INX H
        STAX D
        INX D
        LDA 7002h
        DCR A
        STA 7002h
        JMP LZ_NEXT
LZ_MATCH:
        MOV C,M
        INX H
        MOV B,M
        INX H
        PUSH H
        MOV H,D
        MOV L,E
        MOV A,L
        SUB C
        MOV L,A
        MOV A,H
        SBI 0
        MOV H,A
        MOV C,B
        LDA 7002h
        SUB C
        STA 7002h
LZ_COPY:
        MOV A,M
        STAX D
        INX H
        INX D
        DCR B
        JNZ LZ_COPY
        POP H
LZ_NEXT:
        LDA 7002h
        ORA A
        RZ
        LDA 7001h
        DCR A
        STA 7001h
        JNZ LZ_TOKEN
        JMP LZ_GROUP
'''
BLIT='''
; TILEPOS is tile index row-major. Tile buffer order matches encoder.
BLIT_TILE:
        LDA TILEPOS
        ANI 15
        ADD A
        ORI 0E0h
        STA 7003h
        LDA TILEPOS
        ANI 0F0h
        CMA
        STA 7004h
        LXI D,7200h
        MVI C,4
BT_PLANE:
        LDA 7003h
        MOV H,A
        LDA 7004h
        MOV L,A
        PUSH H
        MVI B,16
BT_ROWS1:
        LDAX D
        MOV M,A
        INX D
        DCR L
        DCR B
        JNZ BT_ROWS1
        POP H
        INR H
        MVI B,16
BT_ROWS2:
        LDAX D
        MOV M,A
        INX D
        DCR L
        DCR B
        JNZ BT_ROWS2
        LDA 7003h
        SUI 20h
        STA 7003h
        DCR C
        JNZ BT_PLANE
        RET
TILEPOS: .db 0
'''

def assemble(out,name,source):
    path=out/(name+'.asm');path.write_text(source);rom=path.with_suffix('.rom')
    subprocess.run(['v6asm',str(path),'-c','i8080','-o',str(rom)],cwd=ROOT,check=True,capture_output=True)
    return rom

def main():
    out=ROOT/'build/fullcolor';out.mkdir(parents=True,exist_ok=True)
    src=Image.open(io.BytesIO(original()['level.pcx'])).convert('RGB')
    image=Image.new('RGB',(256,256));image.putdata([src.getpixel((x*352//256,y)) for y in range(256) for x in range(256)])
    colors=[0,7,63,199,248,255] # Reserve players and HUD in the same 16-color palette.
    q=image.quantize(colors=24);pal=q.getpalette()
    for i in range(24):
        r,g,b=pal[3*i:3*i+3];c=min(7,round(r/32))|(min(7,round(g/32))<<3)|(min(3,round(b/64))<<6)
        if c not in colors:colors.append(c)
        if len(colors)==16:break
    assert len(colors)==16
    palette=Image.new('P',(1,1));palette.putpalette(sum((list(rgb(c)) for c in colors),[])+[0]*720)
    image=image.quantize(palette=palette,dither=Image.Dither.NONE)
    pixels=bytes(n if n<16 else 0 for n in image.tobytes());image.putdata(pixels);image.resize((512,512),Image.Resampling.NEAREST).save(out/'arena.png')
    raw=planes(pixels);(out/'palette.bin').write_bytes(bytes(colors))
    unique={};blocks=[];offsets=[];encoded=bytearray()
    for ty in range(16):
        for tx in range(16):
            tile=bytes(sum(128>>k for k in range(8) if pixels[(ty*16+dy)*256+tx*16+dx+k]&(1<<bit)) for bit in range(4) for dx in (0,8) for dy in range(16))
            block=encode(tile);assert decode(block,128)==tile
            if tile not in unique:unique[tile]=len(encoded);encoded.extend(block);blocks.append((tile,block))
            offsets.append(unique[tile])
    (out/'tiles.lz').write_bytes(encoded)
    (out/'tile-index.bin').write_bytes(b''.join(n.to_bytes(2,'little') for n in offsets))
    game=(ROOT/'src/game.asm').read_text()
    palette_start=game.index('PALETTE:')
    palette_code=game[palette_start:game.index('        .include ',palette_start)]
    header='''        .org 100h
        DI
        LXI SP,7F00h
        XRA A
        OUT 10h
        MVI A,88h
        OUT 0
        XRA A
        OUT 2
        MVI A,255
        OUT 3
        MVI A,0C3h
        STA 38h
        LXI H,IRQ
        SHLD 39h
        EI
        HLT
        CALL PALETTE
        DI
'''
    render='''RENDER_ALL:
        XRA A
        STA TILEPOS
RA_NEXT:
        LDA TILEPOS
        MOV L,A
        MVI H,0
        DAD H
        LXI D,INDEX
        DAD D
        MOV E,M
        INX H
        MOV D,M
        LXI H,TILES
        DAD D
        CALL LZ_TILE
        CALL BLIT_TILE
        LDA TILEPOS
        INR A
        STA TILEPOS
        JNZ RA_NEXT
        RET
'''
    tail=DECODER+BLIT+render+palette_code+'IRQ: EI\n RET\nCOLORS: .incbin "'+str(out/'palette.bin')+'"\nINDEX: .incbin "'+str(out/'tile-index.bin')+'"\nTILES: .incbin "'+str(out/'tiles.lz')+'"\n'
    rom=assemble(out,'fullcolor',header+' CALL RENDER_ALL\nWAIT: EI\n HLT\n JMP WAIT\n'+tail)
    expected=b''.join(bytes((*rgb(colors[n]),255))*2 for n in pixels)
    with Emulator(rom) as emu:
        emu.frames(300)
        frame=emu.frame();assert frame['pixels']==expected, '8080 decoder/display must reproduce every pixel in all four planes'
        Image.frombytes('RGBA',(512,256),frame['pixels']).save(out/'emulator.png')
    results={}
    # Measure an entire 256-tile restore, with setup/baseline subtracted.
    for measured in (False,True):
        fixture=assemble(out,'cost-'+str(int(measured)),header.replace('        EI','        DI').replace('        HLT','        NOP')+(' CALL RENDER_ALL\n' if measured else '')+' HLT\n'+tail)
        with Emulator(fixture) as emu:
            run=emu.request(50,dict(haltExit=True,maxFrames=3000,maxCycles=0));emu.request(2)
        assert run['halted'];results['measured' if measured else 'baseline']=run['cc']
    results['cycles_per_tile_average']=(results['measured']-results['baseline'])/256
    game_assets=sum((ROOT/'build'/name).stat().st_size for name in
                    ('level-tiles.lz','level-tile-index.bin','game-palette.bin'))
    game_size=(ROOT/'build/jumpnbump.rom').stat().st_size
    budget=game_size-game_assets+len(encoded)+512+len(colors)
    result=dict(
        palette=colors,planes_used=[any(raw[n*8192:(n+1)*8192]) for n in range(4)],
        unique_tiles=len(blocks),tile_size=16,raw_bytes=len(raw),simple_rle_bytes=len(rle(raw)),
        lz_tiles_bytes=len(encoded),index_bytes=512,standalone_rom_bytes=rom.stat().st_size,
        game_rom_bytes=game_size,approximate_game_with_probe_assets_bytes=budget,
        game_rom_limit_bytes=0x6f00,approximate_asset_only_overflow_bytes=max(0,budget-0x6f00),
        size_estimate_limits='Asset replacement arithmetic only; LEVELMAP .align 256 can change final ROM size by up to 255 bytes. This is not an integrated memory/code-layout proof.',
        benchmark=results,
        checked='All displayed pixels against independent indexed image; every block host roundtrip; actual 8080 decode and four-plane restore',
        limits='Standalone background probe, not integrated sprite verification. Average whole-map tile cost does not prove dirty-frame cost or 25 FPS. Integrated occlusion, cache behavior and memory/code layout need separate gameplay checks.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
