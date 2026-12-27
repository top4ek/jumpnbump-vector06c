; Static geometry probe: original runtime map and three scaled silhouettes.
        .org 100h
START:  DI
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
        LXI H,8000h
        LXI D,LEVELRLE
DECODE: LDAX D
        INX D
        MOV B,A
        LDAX D
        INX D
RUN:    MOV M,A
        INX H
        DCR B
        JNZ RUN
        MOV A,H
        ORA A
        JNZ DECODE
        EI
        HLT
        CALL PALETTE
        MVI B,46
        MVI A,16
        MVI C,1
        CALL DRAW
        MVI B,197
        MVI A,0
        MVI C,2
        CALL DRAW
        MVI B,162
        MVI A,80
        MVI C,3
        CALL DRAW
IDLE:   EI
        HLT
        JMP IDLE
IRQ:    EI
        RET
; A=y, B=screen x, C=color. 12x16 masks with sub-byte positioning.
DRAW:   CMA
        STA DY
        MOV A,C
        STA DCOLOR
        MOV A,B
        ANI 7
        MOV L,A
        MVI H,0
        DAD H
        DAD H
        DAD H
        DAD H
        MOV E,L
        MOV D,H
        DAD H
        DAD D
        LXI D,MASKS
        DAD D
        SHLD MASKPTR
        MOV A,B
        RRC
        RRC
        RRC
        ANI 31
        ORI 0E0h
        STA DX
        MVI A,4
        STA PLANES
PLANE:  LHLD MASKPTR
        XCHG
        LDA DX
        MOV H,A
        LDA DY
        MOV L,A
        LDA DCOLOR
        RAR
        STA DCOLOR
        MVI B,16
        JC SETROWS
CLRROWS:LDAX D
        INX D
        CMA
        ANA M
        MOV M,A
        INR H
        LDAX D
        INX D
        CMA
        ANA M
        MOV M,A
        INR H
        LDAX D
        INX D
        CMA
        ANA M
        MOV M,A
        DCR H
        DCR H
        DCR L
        DCR B
        JNZ CLRROWS
        JMP NEXTPL
SETROWS:LDAX D
        INX D
        ORA M
        MOV M,A
        INR H
        LDAX D
        INX D
        ORA M
        MOV M,A
        INR H
        LDAX D
        INX D
        ORA M
        MOV M,A
        DCR H
        DCR H
        DCR L
        DCR B
        JNZ SETROWS
NEXTPL: LDA DX
        SUI 20h
        STA DX
        LDA PLANES
        DCR A
        STA PLANES
        JNZ PLANE
        RET
PALETTE:LXI H,COLORS
        MVI B,0
PAL1:   MOV A,B
        OUT 2
        MOV A,M
        OUT 0Ch
        OUT 0Ch
        OUT 0Ch
        OUT 0Ch
        OUT 0Ch
        OUT 0Ch
        INX H
        INR B
        MOV A,B
        CPI 16
        JNZ PAL1
        XRA A
        OUT 2
        RET
DX:     .db 0
DY:     .db 0
DCOLOR: .db 0
PLANES: .db 0
MASKPTR:.dw 0
COLORS: .db 0,7,63,199,248,0,0,0,18,48,128,255,39,0,0,255
MASKS:  .incbin "build/rabbit-mask.bin"
LEVELRLE:.incbin "build/level.rle"
LEVELMAP:.incbin "build/level-map.bin"
XSCALE: .incbin "build/x-scale.bin"
END:
.if END > 7000h
        .error "ROM overlaps runtime data"
.endif
