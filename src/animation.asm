; Visual-only state: pose,facing,timer,run phase,old x32 (three eight-byte slots).
; One update per simulation tick, never per render. All masks mirrored at build.
ANIMSTATES EQU 70A0h
ANIMPREVVEL EQU 70C0h ; previous velocity direction: 0 stopped, 1 left, 2 right
ANIMPOSE EQU 70BBh
ANIMPAUSE EQU 70BCh
ANIMTICKS EQU 6
ANIMRESET:
        LXI H,ANIMSTATES
        MVI B,24
ANIMCLEAR:
        MVI M,0
        INX H
        DCR B
        JNZ ANIMCLEAR
        RET
ANIMSELECT:
        LDA PNUM
        ADD A
        ADD A
        ADD A
        MOV E,A
        MVI D,0
        LXI H,ANIMSTATES
        DAD D
        RET
; Capture actual 16.16 displacement without per-byte record copies.
.macro ANIMSNAP(base,slot,previous)
        LHLD base
        SHLD slot+4
        LHLD base+2
        SHLD slot+6
        LDA base+11
        ORA A
        JM ANIMNEGATIVE
        LXI H,base+8
        ORA M
        INX H
        ORA M
        INX H
        ORA M
        JZ ANIMVELSAVE
        MVI A,2
        JMP ANIMVELSAVE
ANIMNEGATIVE:
        MVI A,1
ANIMVELSAVE:
        STA previous
        RET
.endmacro
ANIMBEFORE:
        CALL ANIMSNAP0
        CALL ANIMSNAP1
        LDA PLAYERCOUNT
        CPI 3
        RNZ
        JMP ANIMSNAP2
ANIMSNAP0:
        ANIMSNAP(STATES,ANIMSTATES,ANIMPREVVEL)
ANIMSNAP1:
        ANIMSNAP(STATES+32,ANIMSTATES+8,ANIMPREVVEL+1)
ANIMSNAP2:
        ANIMSNAP(STATES+64,ANIMSTATES+16,ANIMPREVVEL+2)
; Match PLAYERPHYS: compile direct-state accesses instead of copying a physics
; record into WORK on every visual update. ISR owns ACTION, so snapshot it once.
.macro PLAYERANIM(base,slot,previous)
PX EQU base
PY EQU base+4
VY EQU base+12
ACTION EQU 70BAh
        LDA base+16
        STA ACTION
        XRA A
        STA ANIMPAUSE
        LDA base+21
        ORA A
        JZ ANIMALIVE
        MVI A,1
        STA ANIMPOSE
        JMP ANIMSTATIC
ANIMALIVE:
        LDA ACTION
        ANI 3
        CPI 1
        JZ ANIMLEFT
        CPI 2
        JNZ ANIMVERTICAL
        XRA A
        JMP ANIMFACE
ANIMLEFT:
        MVI A,8
ANIMFACE:
        LXI H,slot+1
        MOV M,A
ANIMVERTICAL:
        ; Physics samples support at integer feet y+16. Its gravity accumulator
        ; can be positive while the feet remain on that row; do not flicker
        ; between fall/run during those subpixel settling ticks.
        LDA VY+3
        ORA A
        JM ANIMAIR
        LDA PY+2
        ANI 15
        JNZ ANIMAIR
        LHLD PY+2
        LXI D,16
        DAD D
        MOV B,L
        MOV C,H
        PUSH B
        LHLD PX+2
        CALL GETTILE
        CALL SOLID
        POP B
        JZ ANIMGROUND
        LHLD PX+2
        LXI D,15
        DAD D
        CALL GETTILE
        CALL SOLID
        JZ ANIMGROUND
ANIMAIR:
        MVI A,6
        STA ANIMPOSE
        LDA VY+3
        ORA A
        JM ANIMSTATIC
        LDA VY
        MOV B,A
        LDA VY+1
        ORA B
        MOV B,A
        LDA VY+2
        ORA B
        MOV B,A
        LDA VY+3
        ORA B
        JZ ANIMSTATIC
        MVI A,7
        STA ANIMPOSE
        JMP ANIMSTATIC
ANIMGROUND:
        XRA A
        STA ANIMPOSE
        LDA ACTION
        ANI 3
        JZ ANIMSTATIC
        ; A collision can correct a fractional x back to the wall. That is
        ; displacement, but not running: the solver has stopped horizontal VX.
        LHLD base+8
        MOV A,H
        ORA L
        MOV B,A
        LHLD base+10
        MOV A,H
        ORA L
        ORA B
        JZ ANIMSTILL
        LXI H,slot+4
        LXI D,PX
        MVI B,4
ANIMCOMPARE:
        LDAX D
        CMP M
        JNZ ANIMRUN
        INX H
        INX D
        DCR B
        JNZ ANIMCOMPARE
ANIMSTILL:
        LDA previous
        ORA A
        JZ ANIMSTATIC
        MOV B,A
        LDA ACTION
        ANI 3
        XRA B
        CPI 3
        JNZ ANIMSTATIC
        ; The exact zero crossing is visibly idle, but its clock continues.
        MVI A,1
        STA ANIMPAUSE
ANIMRUN:
        LXI H,slot+3
        MOV A,M
        ORA A
        JZ ANIMRUNSTART
        STA ANIMPOSE
        LXI H,slot+2
        INR M
        MOV A,M
        CPI ANIMTICKS
        JC ANIMRUNSAVE
        MVI M,0
        LDA ANIMPOSE
        INR A
        CPI 6
        JC ANIMRUNPOSE
        MVI A,2
ANIMRUNPOSE:
        STA ANIMPOSE
        JMP ANIMRUNSAVE
ANIMRUNSTART:
        MVI A,2
        STA ANIMPOSE
        LXI H,slot+2
        MVI M,0
ANIMRUNSAVE:
        LXI H,slot+3
        LDA ANIMPOSE
        MOV M,A
        LDA ANIMPAUSE
        ORA A
        JZ ANIMCOMMIT
        XRA A
        STA ANIMPOSE
        JMP ANIMCOMMIT
ANIMSTATIC:
        LXI H,slot+2
        MVI M,0
        INX H
        MVI M,0
ANIMCOMMIT:
        LXI H,slot+1
        MOV A,M
        MOV B,A
        LDA ANIMPOSE
        ORA B
        DCX H
        MOV M,A
        RET
.endmacro
ANIMUPDATE:
        CALL ANIM0
        CALL ANIM1
        LDA PLAYERCOUNT
        CPI 3
        RNZ
        JMP ANIM2
ANIM0:
        PLAYERANIM(STATES,ANIMSTATES,ANIMPREVVEL)
ANIM1:
        PLAYERANIM(STATES+32,ANIMSTATES+8,ANIMPREVVEL+1)
ANIM2:
        PLAYERANIM(STATES+64,ANIMSTATES+16,ANIMPREVVEL+2)
