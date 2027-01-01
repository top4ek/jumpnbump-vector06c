; Results own the HUD cache until UI_START invalidates it.
RESVALUE EQU UICACHE
RESBEST EQU UICACHE+4 ; low address of leading score in page 73h
RESTIE EQU UICACHE+5
RESROW EQU UICACHE+6
RESCOL EQU UICACHE+7

RESULT_CONTROL:
        LDA UICMD
        ORA A
        RZ
        CPI 1
        JNZ RESSETUP
        LXI H,RESSTRIPS
        CALL UIRESTMENU
        JMP UI_NEWROUND
RESSETUP:
        XRA A
        STA UICMD
        STA UIMODE
        LXI H,RESSTRIPS
        CALL UIRESTMENU
        JMP UI_MENU

RESULTS:
        XRA A
        STA RESTIE
        STA RESBEST
        MVI L,4
        CALL RESCOMPARE
        LDA PLAYERCOUNT
        CPI 3
        JNZ RESOUTCOME
        MVI L,8
        CALL RESCOMPARE
RESOUTCOME:
        MVI C,24
        LDA RESTIE
        ORA A
        JZ RESWINNER
        LXI H,RESDRAW
        MVI B,14
        CALL UI_STRING
        JMP RESHEAD
RESWINNER:
        LXI H,RESWIN
        MVI B,9
        CALL UI_STRING
        LDA RESBEST
        RRC
        RRC
        MVI B,17
        CALL RESNAME
RESHEAD:
        LXI H,RESMENU
        MVI B,5
        MVI C,224
        CALL UI_STRING
        XRA A
        STA RESROW
        MVI C,56
RESHEADER:
        LDA RESROW
        CALL RESX
        MOV A,B
        SUI 4
        MOV B,A
        LDA RESROW
        CALL RESNAME
        CALL RESNEXT
        JNZ RESHEADER
        XRA A
        STA RESROW
        MVI C,80
RESPLAYER:
        LXI H,RESLABEL
        MVI B,6
        CALL UI_STRING
        LDA RESROW
        MVI B,6
        CALL RESNAME
        LDA RESROW
        RLC
        RLC
        MOV L,A
        MVI H,SCORES/256
        MVI B,23
        CALL RESNUMBER
        MOV A,C
        ADI 12
        MOV C,A
        XRA A
        STA RESCOL
RESVICTIM:
        LDA RESCOL
        CALL RESX
        PUSH D
        PUSH B
        MOV A,B
        SUI 9
        MOV B,A
        LXI H,RESBLANK
        CALL UI_STRING
        POP B
        POP D
        LDA RESROW
        CMP D
        JNZ RESFRAGS
        MVI A,'-'
        PUSH B
        CALL UI_CHAR
        POP B
        JMP RESADVANCE
RESFRAGS:
        ; BUMPED has a fixed stride of three even for two players.
        MOV E,A
        ADD A
        ADD E
        ADD D
        RLC
        RLC
        LXI H,BUMPED
        ADD L
        MOV L,A
        CALL RESNUMBER
RESADVANCE:
        LXI H,RESCOL
        INR M
        LDA PLAYERCOUNT
        CMP M
        JNZ RESVICTIM
        MOV A,C
        ADI 32
        MOV C,A
        CALL RESNEXT
        JNZ RESPLAYER
        RET
RESNEXT:
        LXI H,RESROW
        INR M
        LDA PLAYERCOUNT
        CMP M
        RET
; A = victim index. D = index, B = right edge (9,20,31).
RESX:   MOV D,A
        ADD A
        MOV E,A
        ADD A
        ADD A
        ADD E
        ADD D
        ADI 9
        MOV B,A
        RET
RESNAME:
        ADD A
        MOV E,A
        MVI D,0
        LXI H,UINAMES
        DAD D
        MOV E,M
        INX H
        MOV D,M
        XCHG
        JMP UI_STRING

; Unsigned, most significant byte first. A new leader clears earlier ties.
RESCOMPARE:
        MOV C,L
        MVI H,SCORES/256
        MOV D,H
        LDA RESBEST
        ADI 3
        MOV E,A
        MOV A,L
        ADI 3
        MOV L,A
        MVI B,4
RESCMPBYTE:
        LDAX D
        CMP M
        JC RESLEAD
        RNZ
        DCR L
        DCR E
        DCR B
        JNZ RESCMPBYTE
        MVI A,1
        STA RESTIE
        RET
RESLEAD:
        MOV A,C
        STA RESBEST
        XRA A
        STA RESTIE
        RET

; HL points to a frozen uint32. Divide a private copy by ten, drawing
; remainders right to left until the quotient is zero. Preserve scanline C.
RESNUMBER:
        XCHG
        LXI H,RESVALUE
        PUSH B
        MVI B,4
        CALL COPY
        POP B
RESDIGIT:
        PUSH B
        MVI B,32
        XRA A
RESBIT:
        MOV C,A
        LXI H,RESVALUE
        ORA A
        MVI D,4
RESSHIFT:
        MOV A,M
        RAL
        MOV M,A
        INX H
        DCR D
        JNZ RESSHIFT
        MOV A,C
        RAL
        CPI 10
        JC RESLOW
        SUI 10
        LXI H,RESVALUE
        INR M
RESLOW: DCR B
        JNZ RESBIT
        ADI '0'
        POP B
        PUSH B
        CALL UI_CHAR
        POP B
        DCR B
        LHLD RESVALUE
        MOV A,H
        ORA L
        LHLD RESVALUE+2
        ORA H
        ORA L
        JNZ RESDIGIT
        RET

RESLABEL: .db 32,32,32,32,32,32,58,32
RESBLANK: .db 32,32,32,32,32,32,32,32,32,32,0
RESWIN: .db 87,73,78,78,69,82,58,0
RESDRAW: .db 68,82,65,87,0
RESMENU: .db 69,78,84,69,82,58,32,80,76,65,89,32,32,69,83,67,58,32,77,69,78,85,0
RESSTRIPS:
        .db 9,24,13,5,56,26,5,224,22
        .db 6,80,18,0,92,32,6,124,18,0,136,32
        .db 6,168,18,0,180,32,255
