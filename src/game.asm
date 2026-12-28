; Three-player stock 8080/64KB game with three-plane background restoration.
        .include "build/graphics-format.inc"
.if GAME_BG_PLANE_MASK != 7
        .error "Gameplay assets must provide background planes bit0..bit2"
.endif
KEYROWS EQU 7000h
WORK    EQU 7020h
PX      EQU WORK
PY      EQU WORK+4
VX      EQU WORK+8
VY      EQU WORK+12
ACTION  EQU WORK+16
DIR     EQU WORK+17
READY   EQU WORK+18
ABORTJ  EQU WORK+19
WATER   EQU WORK+20
OLDX    EQU WORK+24
OLDY    EQU WORK+25
OLDHEIGHT EQU WORK+26
OLDSKIP EQU WORK+27
PENDING EQU 7060h
FRACTION EQU 7064h
FRAMES  EQU 7068h
LASTDRAW EQU 706Ah
SPTR    EQU 706Bh
PNUM    EQU 706Dh
INPUTQUEUE EQU 6D00h ; one page per player, indexed by wrapping tick counters
KEYLAYOUT EQU 706Fh
SAMPLEY EQU 7070h
TILECOL EQU 7072h
GL      EQU 7073h
GC      EQU 7074h
GR      EQU 7075h
ICE     EQU 7076h
DIRTYMASK EQU 7090h
OLDXFLAG EQU 709Ah
CONSUMED EQU 7061h
OVERRUN EQU 7062h
RENDERTURN EQU 7077h ; next player prepared by RENDER; 0..PLAYERCOUNT-1
STATES  EQU 7100h
        .include "math.asm"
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
        LXI H,7000h
        LXI B,400h
CLV:    MVI M,0
        INX H
        DCX B
        MOV A,B
        ORA C
        JNZ CLV
        CALL SOUND_SILENCE
        LXI D,INITIAL
        LXI H,STATES
        MVI B,96
        CALL COPY
        CALL BG_SCREEN
        EI
        HLT
        CALL PALETTE
        CALL UI_INIT
        DI
        XRA A
        STA PENDING
        LXI H,0
        SHLD FRACTION
        SHLD FRACTION+2
        EI
; Arm sleep before checking for work. The ISR cancels this one HLT if
; a retrace arrives before we execute it. Keep IRQs enabled throughout.
MAIN:   MVI A,76h           ; HLT
        STA WAIT
        CALL UI_CONTROL
        LDA UIMODE
        CPI 1
        JNZ WAIT
        LDA CONSUMED
        MOV B,A
        LDA PENDING
        CMP B
        JZ WAIT
        ; Copy the whole roster before releasing the slot to the ISR.
        MOV L,B
        MVI H,INPUTQUEUE/256
        MOV A,M
        STA STATES+16
        INR H
        MOV A,M
        STA STATES+48
        LDA PLAYERCOUNT
        CPI 3
        JNZ INPUTREADY
        INR H
        MOV A,M
        STA STATES+80
INPUTREADY:
        MOV A,B
        INR A
        STA CONSUMED
        CALL STEP
        ; Aim for every hardware frame; physics keeps its independent clock.
        ; Queue pressure takes precedence over drawing when the budget is tight.
        LDA LASTDRAW
        MOV B,A
        LDA FRAMES
        SUB B
        CPI 1
        JC MAIN
        LDA CONSUMED
        MOV B,A
        LDA PENDING
        SUB B
        CPI 1
        JNC MAIN
        LDA LASTDRAW
        INR A
        MOV B,A
        LDA FRAMES
        SUB B
        CPI 32
        JC DRAWDEADLINE
        LDA FRAMES
        MOV B,A
DRAWDEADLINE:
        MOV A,B
        STA LASTDRAW
        CALL RENDER
        CALL UI_HUD
        JMP MAIN
; Exact source-derived DOS/Vector rate ratio = 4418232 / 4107875.
; Simulation ticks accumulate independently from drawing in a bounded queue.
; OVERRUN latches any queue overflow; profiling checks that no ticks are dropped.
IRQ:    PUSH PSW
        PUSH B
        PUSH D
        PUSH H
        CALL SOUND_TICK
        CALL SCANKEYS
        LHLD FRAMES
        INX H
        SHLD FRAMES
        ; Freeze publication at the first Escape edge, even during a long
        ; draw. MAIN can still finish every snapshot preceding this scan.
        LDA UIMODE
        CPI 2
        JZ IRQEND
        ORA A
        JZ IRQCLOCK
        LDA KEYROWS+1
        ANI 4
        MOV B,A
        LDA ESCHELD
        CMP B
        MOV A,B
        STA ESCHELD
        JNC IRQCHECKEND
        MVI A,2
        STA UICMD
IRQCHECKEND:
        LDA UICMD
        CPI 2
        JZ IRQEND
IRQCLOCK:
        INC32(FRACTION,4418232)
IRQ1:   CMP32(FRACTION,4107875)
        JM IRQEND
        INC32(FRACTION,-4107875)
        LDA PENDING
        INR A
        MOV B,A
        LDA CONSUMED
        CMP B
        JZ IRQOVER
        LDA UIMODE
        ORA A
        JZ IRQPUBLISH
        PUSH B
        CALL INPUTS
        POP B
IRQPUBLISH:
        MOV A,B
        STA PENDING
        JMP IRQ1
IRQOVER:MVI A,1
        STA OVERRUN
IRQEND: XRA A               ; NOP: recheck work instead of sleeping
        STA WAIT
        POP H
        POP D
        POP B
        POP PSW
        EI
        RET
WAIT:   HLT
        JMP MAIN
COPY:   LDAX D
        MOV M,A
        INX D
        INX H
        DCR B
        JNZ COPY
        RET
LOADW:  LHLD SPTR
        XCHG
        LXI H,WORK
        JMP COPY22
; Only the tick dispatcher writes ACTION.
SAVEW:  LHLD SPTR
        LXI D,WORK
        CALL COPY16
        INX H
        INX D
        JMP COPY5
COPY22:
        LDAX D
        MOV M,A
        INX D
        INX H
        LDAX D
        MOV M,A
        INX D
        INX H
        LDAX D
        MOV M,A
        INX D
        INX H
        LDAX D
        MOV M,A
        INX D
        INX H
        LDAX D
        MOV M,A
        INX D
        INX H
        LDAX D
        MOV M,A
        INX D
        INX H
        LDAX D
        MOV M,A
        INX D
        INX H
        LDAX D
        MOV M,A
        INX D
        INX H
        LDAX D
        MOV M,A
        INX D
        INX H
        LDAX D
        MOV M,A
        INX D
        INX H
        LDAX D
        MOV M,A
        INX D
        INX H
        LDAX D
        MOV M,A
        INX D
        INX H
        LDAX D
        MOV M,A
        INX D
        INX H
        LDAX D
        MOV M,A
        INX D
        INX H
        LDAX D
        MOV M,A
        INX D
        INX H
        LDAX D
        MOV M,A
        INX D
        INX H
        LDAX D
        MOV M,A
        INX D
        INX H
        LDAX D
        MOV M,A
        INX D
        INX H
        LDAX D
        MOV M,A
        INX D
        INX H
        LDAX D
        MOV M,A
        INX D
        INX H
        LDAX D
        MOV M,A
        INX D
        INX H
        LDAX D
        MOV M,A
        INX D
        INX H
        RET
COPY16:
        LDAX D
        MOV M,A
        INX D
        INX H
        LDAX D
        MOV M,A
        INX D
        INX H
        LDAX D
        MOV M,A
        INX D
        INX H
        LDAX D
        MOV M,A
        INX D
        INX H
        LDAX D
        MOV M,A
        INX D
        INX H
        LDAX D
        MOV M,A
        INX D
        INX H
        LDAX D
        MOV M,A
        INX D
        INX H
        LDAX D
        MOV M,A
        INX D
        INX H
        LDAX D
        MOV M,A
        INX D
        INX H
        LDAX D
        MOV M,A
        INX D
        INX H
        LDAX D
        MOV M,A
        INX D
        INX H
        LDAX D
        MOV M,A
        INX D
        INX H
        LDAX D
        MOV M,A
        INX D
        INX H
        LDAX D
        MOV M,A
        INX D
        INX H
        LDAX D
        MOV M,A
        INX D
        INX H
        LDAX D
        MOV M,A
        INX D
        INX H
        RET
COPY6:
        LDAX D
        MOV M,A
        INX D
        INX H
COPY5:
        LDAX D
        MOV M,A
        INX D
        INX H
COPY4:
        LDAX D
        MOV M,A
        INX D
        INX H
        LDAX D
        MOV M,A
        INX D
        INX H
        LDAX D
        MOV M,A
        INX D
        INX H
        LDAX D
        MOV M,A
        INX D
        INX H
        RET
FIRST:  LXI H,STATES
        SHLD SPTR
        XRA A
        STA PNUM
        RET
NEXT:   LHLD SPTR
        LXI D,32
        DAD D
        SHLD SPTR
        LDA PNUM
        INR A
        STA PNUM
        MOV B,A
        LDA PLAYERCOUNT
        CMP B
        RET
STEP:   CALL ANIMBEFORE
        CALL FIRST
STEP1:  LHLD SPTR
        LXI D,21
        DAD D
        MOV A,M
        ORA A
        JNZ STEPDEAD
        CALL PHYSPLAYER
        JMP STEPNEXT
STEPDEAD:
        CALL LOADW
        CALL DEATHTICK
        CALL SAVEW
STEPNEXT:
        CALL NEXT
        JNZ STEP1
        CALL INTERACTIONS
        JMP ANIMUPDATE
; Decode the same scanned rows for each tick due on this retrace.
INPUTS: CALL SELECTKEYMAP
        MVI C,0
INPUT1: MVI B,0
        CALL KEYTEST
        JZ INPUT2
        MVI B,1
INPUT2: CALL KEYTEST
        JZ INPUT3
        MOV A,B
        ORI 2
        MOV B,A
INPUT3: CALL KEYTEST
        JZ INPUT4
        MOV A,B
        ORI 4
        MOV B,A
INPUT4: LDA PENDING
        MOV E,A
        MVI A,INPUTQUEUE/256
        ADD C
        MOV D,A
        MOV A,B
        STAX D
        INR C
        LDA PLAYERCOUNT
        CMP C
        JNZ INPUT1
        RET
KEYTEST:MOV E,M
        INX H
        MOV D,M
        INX H
        PUSH H
        LXI H,KEYROWS
        MOV A,E
        ADD L
        MOV L,A
        MOV A,M
        ANA D
        POP H
        RET
; Prepare one clipped player per render pass. Physics still steps every tick;
; each player's old bounds stay pending until that player's turn is drawn.
RENDER:
        XRA A
        STA DIRTYMASK
        LDA RENDERTURN
        STA PNUM
        ADD A
        ADD A
        ADD A
        ADD A
        ADD A
        MOV E,A
        MVI D,0
        LXI H,STATES
        DAD D
        SHLD SPTR
        CALL PREPARE
        LDA RENDERTURN
        INR A
        MOV B,A
        LDA PLAYERCOUNT
        CMP B
        JC RENDERRESET
        JZ RENDERRESET
        JMP RENDERSAVE
RENDERRESET:
        XRA A
        MOV B,A
RENDERSAVE:
        MOV A,B
        STA RENDERTURN
        LDA DIRTYMASK
        ORA A
        RZ
        CALL COMPOSITEDIRTY
        RET
PREPARE:
        LHLD SPTR
        INX H
        INX H
        MOV E,M
        INX H
        MOV D,M
        XCHG
        SHLD PX+2
        XCHG
        INX H
        INX H
        INX H
        MOV E,M
        INX H
        MOV D,M
        XCHG
        LXI D,4
        DAD D
        SHLD PY+2
        XRA A
        STA OLDHEIGHT
        STA OLDSKIP
        STA OLDXFLAG
        STA OLDX
        STA OLDY
        LHLD PY+2
        MOV A,H
        ORA A
        JM CLIPTOP
        JNZ PREPDONE
        MOV A,L
        STA OLDY
        MVI A,12
        MOV B,A
        MOV A,L
        CPI 245
        JC FULLHEIGHT
        XRA A
        SUB L
        MOV B,A
FULLHEIGHT:
        MOV A,B
        STA OLDHEIGHT
        JMP SCALEX
CLIPTOP:
        MOV A,H
        CPI 0FFh
        JNZ PREPDONE
        MOV A,L
        CPI 245
        JC PREPDONE
        CMA
        INR A
        STA OLDSKIP
        MOV B,A
        MVI A,12
        SUB B
        STA OLDHEIGHT
SCALEX: LHLD PX+2
        MOV A,H
        ORA A
        JM CLIPLEFTX
        CPI 2
        JNC CLIPOUTX
        ORA A
        JZ XLOOKUP
        MOV A,L
        CPI 94
        JNC CLIPOUTX
        JMP XLOOKUP
CLIPLEFTX:
        CPI 0FFh
        JNZ CLIPOUTX
        MOV A,L
        CPI 244
        JC CLIPOUTX
XLOOKUP:
        LXI D,16
        DAD D
        LXI D,XSCALE
        DAD D
        MOV A,M
        STA OLDX
        ; Visible negative screen x is modulo256 plus pose bit7.
        LHLD PX+2
        MOV A,H
        ORA A
        JP PREPDONE
        LDA OLDX
        CPI 249
        JC PREPDONE
        MVI A,80h
        STA OLDXFLAG
        JMP PREPDONE
CLIPOUTX:
        XRA A
        STA OLDHEIGHT
PREPDONE:
        LHLD SPTR
        LXI D,24
        DAD D
        LXI D,OLDX
        MVI B,4
        MVI C,0
COMPARE:
        LDAX D
        XRA M
        ORA C
        MOV C,A
        INX H
        INX D
        DCR B
        JNZ COMPARE
        ; Compare the complete visual pose, even when its bounds did not move.
        PUSH H
        LHLD SPTR
        LXI D,21
        DAD D
        MOV A,M
        ORA A
        MVI A,1
        JNZ POSEZERO
        PUSH H
        CALL ANIMSELECT
        MOV A,M
        POP H
POSEZERO:
        MOV E,A
        LDA OLDXFLAG
        ORA E
        INX H
        MOV E,M
        INX H
        MOV M,A
        XRA E
        ORA C
        MOV C,A
        POP H
        PUSH B
        LXI D,OLDX
        CALL COPY4
        POP B
        MOV A,C
        ORA A
        RZ
        CALL MARKDIRTY
        RET
; Mark/test helpers preserve neither H,L nor B,C.
PLAYERBIT:
        LXI H,MASKBITS
        LDA PNUM
        ADD L
        MOV L,A
        JNC BITOK
        INR H
BITOK:  MOV B,M
        RET
MARKDIRTY:
        CALL PLAYERBIT
        LDA DIRTYMASK
        ORA B
        STA DIRTYMASK
        RET
TESTDIRTY:
        CALL PLAYERBIT
        LDA DIRTYMASK
        ANA B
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

        .include "background.asm"
        .include "animation.asm"
        .include "composite.asm"
        .include "ui.asm"
        .include "keyboard.asm"
        .include "sound.asm"
        .include "physics.asm"
        .include "interactions.asm"
PLAYERCOLORS: .db 1,2,3
MASKBITS: .db 1,2,4
        .include "keymaps.asm"
COLORS: .incbin "build/game-palette.bin"
INITIAL:
        .db 0,0,64,0,0,0,16,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0
        .db 0,0,16,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0
        .db 0,0,224,0,0,0,80,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0
MASKS: .incbin "build/rabbit-game-mask.bin"
LEVELTILES: .incbin "build/level-tiles.lz"
TILEINDEX: .incbin "build/level-tile-index.bin"
        .align 256
LEVELMAP: .incbin "build/level-map-padded.bin"
XSCALE: .incbin "build/x-scale.bin"
MASKINDEX: .incbin "build/rabbit-game-mask-index.bin"
END:
.if END > INPUTQUEUE
        .error "ROM overlaps runtime data"
.endif
