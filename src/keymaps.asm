; Fixed prefixes implement 2/3 players. Actions: left/right/jump.
; PC: arrows, A/D/W, J/L/I. Player 1 always uses arrows.
; Vector Cyrillic: arrows, Ф/В/Ц, О/Д/Ш.
; Vector Latin keycap legends: arrows, F/W/C, O/D/[.
; Native letter clusters occupy separate columns 0..2 and 6..8.
; Matrix/scancodes verified against v6emul 2026.04.28; hardware ghosting unverified.
SELECTKEYMAP:
        LXI H,KEYMAP_PC
        LDA KEYLAYOUT
        ANI 1
        RZ
        LXI H,KEYMAP_VECTOR
        RET
KEYMAP_PC:
        .db 0,16,0,64,0,32, 4,2,4,16,6,128, 5,4,5,16,5,2
KEYMAP_VECTOR:
        .db 0,16,0,64,0,32, 4,64,6,128,4,8, 5,128,4,16,7,8
