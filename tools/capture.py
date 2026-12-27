#!/usr/bin/env python3
"""Capture the startup menu and default match of the actual ROM."""
from pathlib import Path
from PIL import Image
from emulator import ENTER, Emulator
ROOT=Path(__file__).resolve().parents[1]
def save(emu,name):
    f=emu.frame()
    Image.frombytes('RGBA',(f['width'],f['height']),f['pixels']).save(ROOT/'build'/name)
def main():
    with Emulator(ROOT/'build/jumpnbump.rom') as emu:
        emu.frames(120)
        save(emu,'menu.png')
        emu.request(47,{'scancode':ENTER,'action':1})
        emu.frames(8)
        emu.request(47,{'scancode':ENTER,'action':0})
        emu.frames(100)
        save(emu,'game.png')
    print('Captured build/menu.png and build/game.png')
if __name__=='__main__':
    main()
