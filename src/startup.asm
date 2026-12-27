; Jump n Bump for stock Vector-06C. Initial display/startup slice.
; Loaded at 0100h; video occupies 8000h..FFFFh; stack grows below 7F00h.
        .org 100h
START:  DI
        LXI SP,7F00h
        XRA A
        OUT 10h
        MVI A,88h
        OUT 0
        XRA A
        OUT 2
        MVI A,0FFh
        OUT 3
        MVI A,0C3h
        STA 38h
        LXI H,IRQ
        SHLD 39h
        LXI H,8000h
        XRA A
CLEAR:  MOV M,A
        INX H
        CMP H
        JNZ CLEAR
; Four equal vertical bands, indices 1,2,4,8, from left to right.
        LXI H,0E000h
        CALL BAND
        LXI H,0A800h
        CALL BAND
        LXI H,0D000h
        CALL BAND
        LXI H,9800h
        CALL BAND
; Palette programming is synchronized with blanking; a short ISR returns.
        EI
        HLT
        CALL PALETTE
IDLE:   EI
        HLT
        JMP IDLE
IRQ:    EI
        RET
BAND:   MVI B,8
        MVI A,0FFh
BAND1:  MOV M,A
        INR L
        JNZ BAND1
        INR H
        DCR B
        JNZ BAND1
        RET
; Conservative repeated writes avoid palette latch exclusion windows.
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
COLORS: .db 0,7,56,63,192,199,248,255,255,7,56,63,192,199,248,255
END:
.if END > 7E00h
        .error "ROM overlaps reserved stack"
.endif
