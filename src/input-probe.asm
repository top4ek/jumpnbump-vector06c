; Diagnostic ROM: show the eight raw keyboard rows as eight white/black bit bars.
KEYROWS EQU 7000h
        .org 100h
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
        LXI H,8000h
        XRA A
CLR:    MOV M,A
        INX H
        CMP H
        JNZ CLR
        EI
        HLT
        CALL PAL
MAIN:   DI
        CALL SCANKEYS
        LXI D,KEYROWS
        LXI H,0E0EFh
        MVI C,8
ROW:    LDAX D
        MVI B,8
LINE:   MOV M,A
        DCR L
        DCR B
        JNZ LINE
        MOV A,L
        SUI 16
        MOV L,A
        INX D
        DCR C
        JNZ ROW
        EI
        HLT
        JMP MAIN
IRQ:    EI
        RET
PAL:    MVI A,0
        OUT 2
        XRA A
        CALL COMMIT
        MVI A,1
        OUT 2
        MVI A,255
        CALL COMMIT
        XRA A
        OUT 2
        RET
COMMIT: OUT 0Ch
        OUT 0Ch
        OUT 0Ch
        OUT 0Ch
        OUT 0Ch
        OUT 0Ch
        RET
        .include "keyboard.asm"
