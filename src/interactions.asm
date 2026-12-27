; MAIN.C pair order and signed 16.16 comparisons. Death pose lasts 5 ticks.
PB EQU 7200h
PAIRA EQU 7220h
PAIRB EQU 7222h
PAIRINDEX EQU 7224h
DELTA EQU 7228h
SWAPVEL EQU 722Ch
DEATH EQU WORK+21
SCORES EQU 7300h ; three 32-bit source-width bump counts
BUMPED EQU 7310h ; 3x3 source-width 32-bit victim counts
BUMPROWOFF EQU 727Ah
RNG EQU 7270h
SPAWNX EQU 7272h
SPAWNY EQU 7274h
RESPTR EQU 7276h
.macro MOV32(dst,src)
        LHLD src
        SHLD dst
        LHLD src+2
        SHLD dst+2
.endmacro
.macro SUB32(dst,src)
        LDA dst
        LXI H,src
        SUB M
        STA dst
        INX H
        LDA dst+1
        SBB M
        STA dst+1
        INX H
        LDA dst+2
        SBB M
        STA dst+2
        INX H
        LDA dst+3
        SBB M
        STA dst+3
.endmacro
.macro NEG32(dst)
        XRA A
        LXI H,dst
        SUB M
        MOV M,A
        INX H
        MVI A,0
        SBB M
        MOV M,A
        INX H
        MVI A,0
        SBB M
        MOV M,A
        INX H
        MVI A,0
        SBB M
        MOV M,A
.endmacro
INTERACTIONS:
        XRA A
        STA PAIRINDEX
PAIRLOOP:
        LDA PAIRINDEX
        ADD A
        ADD A
        MOV E,A
        MVI D,0
        LXI H,PAIRS
        DAD D
        MOV E,M
        INX H
        MOV D,M
        XCHG
        SHLD PAIRA
        SHLD SPTR
        XCHG
        INX H
        MOV E,M
        INX H
        MOV D,M
        XCHG
        SHLD PAIRB
        LDA PLAYERCOUNT
        MOV B,A
        MOV A,L
        RRC
        RRC
        RRC
        RRC
        RRC
        ANI 3
        CMP B
        JNC PAIRNEXT
        CALL PAIRNEAR
        ORA A
        JZ PAIRNEXT
        LHLD PAIRB
        XCHG
        LXI H,PB
        MVI B,22
        CALL COPY
        CALL LOADW
        XRA A
        STA ROLEFLIP
        CALL PAIRCONTACT
        LHLD PAIRA
        SHLD SPTR
        CALL SAVEW
        LHLD PAIRB
        LXI D,PB
        MVI B,16
        CALL COPY
        INX H
        INX D
        MVI B,5
        CALL COPY
PAIRNEXT:
        LDA PAIRINDEX
        INR A
        STA PAIRINDEX
        CPI 3
        JNZ PAIRLOOP
        RET
; Reject only integer highword distances >=13. A fractional distance <12
; can straddle twelve integer boundaries; all ambiguous cases use full 16.16.
PAIRNEAR:
        MVI C,2
        CALL INTEGERGAP
        ORA A
        RZ
        MVI C,6
INTEGERGAP:
        LHLD PAIRA
        MOV E,C
        MVI D,0
        DAD D
        MOV E,M
        INX H
        MOV D,M
        PUSH D
        LHLD PAIRB
        MOV E,C
        MVI D,0
        DAD D
        MOV E,M
        INX H
        MOV D,M
        POP H
        MOV A,L
        SUB E
        MOV L,A
        MOV A,H
        SBB D
        MOV H,A
        ORA A
        JP GAPABS
        XRA A
        SUB L
        MOV L,A
        MVI A,0
        SBB H
        MOV H,A
GAPABS: MOV A,H
        ORA A
        JNZ GAPFAR
        MOV A,L
        CPI 13
        JNC GAPFAR
        MVI A,1
        RET
GAPFAR: XRA A
        RET
PAIRCONTACT:
        MOV32(DELTA,PX)
        SUB32(DELTA,PB)
        LDA DELTA+3
        ORA A
        JP ABSX
        NEG32(DELTA)
ABSX:   CMP32(DELTA,786432)
        RP
        MOV32(DELTA,PY)
        SUB32(DELTA,PB+4)
        LDA DELTA+3
        ORA A
        JP ABSY
        NEG32(DELTA)
ABSY:   CMP32(DELTA,786432)
        RP
        LDA DELTA+2
        CPI 6
        JC SIDECONTACT
        MOV32(DELTA,PY)
        SUB32(DELTA,PB+4)
        LDA DELTA+3
        ORA A
        JM UPPERA
        ; Swap roles for the vertically reversed case; save back in same order.
        CALL SWAPPLAYERS
        CALL UPPERA
        JMP SWAPPLAYERS
UPPERA: LDA VY+3
        ORA A
        JM RISINGCONTACT
        NEG32(VY)
        CMP32(VY,-262144)
        JM BOUNCEOK
        SET32(VY,-262144)
BOUNCEOK:
        MVI A,1
        STA ABORTJ
        LDA PB+21
        ORA A
        RNZ
        MVI A,1
        STA PB+21
        SOUND_REQUEST(4)
        ; Score guarded by death-animation state, exactly once per victim death.
        ; PAIRA/PAIRB addresses identify original role even after role swap.
        LHLD PAIRA
        LDA ROLEFLIP
        ORA A
        JZ SCOREPTR
        LHLD PAIRB
SCOREPTR:
        MOV A,L
        SUI (STATES & 255)
        RRC
        RRC
        RRC
        ANI 12
        MOV E,A
        MVI D,0
        LXI H,SCORES
        DAD D
        CALL INC_COUNTER32
SCOREBUMPED:
        ; bumped[winner][victim], 32-bit counters in original pair identity.
        LHLD PAIRA
        LDA ROLEFLIP
        ORA A
        JZ BUMPROW
        LHLD PAIRB
BUMPROW:
        MOV A,L
        SUI (STATES & 255)
        RRC
        RRC
        RRC
        ANI 12
        MOV B,A
        ADD A
        ADD B
        STA BUMPROWOFF
        LHLD PAIRB
        LDA ROLEFLIP
        ORA A
        JZ BUMPCOL
        LHLD PAIRA
BUMPCOL:
        MOV A,L
        SUI (STATES & 255)
        RRC
        RRC
        RRC
        ANI 12
        MOV B,A
        LDA BUMPROWOFF
        ADD B
        MOV E,A
        MVI D,0
        LXI H,BUMPED
        DAD D
        ; Fall through: all four little-endian bytes participate in carry.
INC_COUNTER32:
        INR M
        RNZ
        INX H
        INR M
        RNZ
        INX H
        INR M
        RNZ
        INX H
        INR M
        RET
RISINGCONTACT:
        LDA PB+15
        ORA A
        RP
        SET32(PB+12,0)
        RET
SWAPPLAYERS:
        LXI H,WORK
        LXI D,PB
        MVI B,22
SWAPONE:LDAX D
        MOV C,M
        MOV M,A
        MOV A,C
        STAX D
        INX H
        INX D
        DCR B
        JNZ SWAPONE
        LDA ROLEFLIP
        XRI 1
        STA ROLEFLIP
        RET
SIDECONTACT:
        MOV32(DELTA,PX)
        SUB32(DELTA,PB)
        LDA DELTA+3
        ORA A
        JM SIDELEFT
        ; Preserve source's asymmetric position corrections in reversed order.
        CALL VXPOS
        JZ RIGHTTRYB
        MOV32(PB,PX)
        INC32(PB,-786432)
        JMP RIGHTVEL
RIGHTTRYB:
        LDA PB+11
        ORA A
        JP SIDEREWINDR
        MOV32(PX,PB)
        INC32(PX,786432)
        JMP RIGHTVEL
SIDEREWINDR:
        SUB32(PX,VX)
        SUB32(PB,PB+8)
RIGHTVEL:
        CALL SWAPVX
        LDA VX+3
        ORA A
        JP RIGHTB
        NEG32(VX)
RIGHTB: CALL PBVXPOS
        RZ
        NEG32(PB+8)
        RET
SIDELEFT:
        CALL VXPOS
        JZ LEFTTRYB
        MOV32(PX,PB)
        INC32(PX,-786432)
        JMP LEFTVEL
LEFTTRYB:
        LDA PB+11
        ORA A
        JP SIDEREWINDL
        MOV32(PB,PX)
        INC32(PB,786432)
        JMP LEFTVEL
SIDEREWINDL:
        SUB32(PX,VX)
        SUB32(PB,PB+8)
LEFTVEL:
        CALL SWAPVX
        CALL VXPOS
        JZ LEFTB
        NEG32(VX)
LEFTB:  LDA PB+11
        ORA A
        RP
        NEG32(PB+8)
        RET
VXPOS:  LDA VX+3
        ORA A
        JM NOTPOS
        LDA VX
        MOV B,A
        LDA VX+1
        ORA B
        MOV B,A
        LDA VX+2
        ORA B
        MOV B,A
        LDA VX+3
        ORA B
        RET
PBVXPOS:
        LDA PB+11
        ORA A
        JM NOTPOS
        LDA PB+8
        MOV B,A
        LDA PB+9
        ORA B
        MOV B,A
        LDA PB+10
        ORA B
        MOV B,A
        LDA PB+11
        ORA B
        RET
NOTPOS: XRA A
        RET
SWAPVX:
        MOV32(SWAPVEL,VX)
        MOV32(VX,PB+8)
        MOV32(PB+8,SWAPVEL)
        RET
; Called instead of physics for a corpse, before pair processing on each tick.
DEATHTICK:
        LDA DEATH
        INR A
        STA DEATH
        CPI 6
        RC
        JMP RESPAWN
; 16-bit maximal-period LFSR. Random stream differs from DOS libc random().
; Rejection samples exact source tile domain, then exact source spawn predicates.
RANDOM:
        LHLD RNG
        MOV A,H
        ORA L
        JNZ RNGREADY
        LXI H,0ACE1h
RNGREADY:
        MOV A,H
        ORA A
        RAR
        MOV H,A
        MOV A,L
        RAR
        MOV L,A
        JNC RNGSTORE
        MOV A,H
        XRI 0B4h
        MOV H,A
RNGSTORE:
        SHLD RNG
        MOV A,L
        RET
RESPAWN:
        LHLD SPTR
        SHLD RESPTR
SPAWNTRY:
        CALL RANDOM
        ANI 31
        CPI 22
        JNC SPAWNTRY
        RLC
        RLC
        RLC
        RLC
        MOV L,A
        MVI H,0
        JNC SPAWNXOK
        INR H
SPAWNXOK:
        MOV A,L
        ANI 0F0h
        MOV L,A
        SHLD SPAWNX
        CALL RANDOM
        ; Consecutive low bits force y=x/2. Use independent high bits.
        MOV A,H
        ANI 15
        RLC
        RLC
        RLC
        RLC
        STA SPAWNY
        XRA A
        STA SPAWNY+1
        LHLD SPAWNX
        LDA SPAWNY
        MOV B,A
        MVI C,0
        CALL GETTILE
        ORA A
        JNZ SPAWNTRY
        LHLD SPAWNX
        LDA SPAWNY
        ADI 16
        MOV B,A
        MVI C,0
        JNC SPAWNGROUND
        INR C
SPAWNGROUND:
        CALL GETTILE
        CPI 1
        JZ SPAWNCHECK
        CPI 3
        JNZ SPAWNTRY
SPAWNCHECK:
        LXI H,STATES
        SHLD PAIRA
        LDA PLAYERCOUNT
        STA SPAWNCOUNT
SPAWNPLAYER:
        LHLD PAIRA
        XCHG
        LHLD RESPTR
        MOV A,L
        CMP E
        JNZ SPAWNOTHER
        MOV A,H
        CMP D
        JZ SPAWNNEXT
SPAWNOTHER:
        XCHG
        INX H
        INX H
        MOV E,M
        INX H
        MOV D,M
        XCHG
        XCHG
        LHLD SPAWNX
        MOV A,L
        SUB E
        MOV L,A
        MOV A,H
        SBB D
        MOV H,A
        CALL SPAWNDIST
        JNC SPAWNNEXT
        LHLD PAIRA
        LXI D,6
        DAD D
        MOV E,M
        INX H
        MOV D,M
        LHLD SPAWNY
        MOV A,L
        SUB E
        MOV L,A
        MOV A,H
        SBB D
        MOV H,A
        CALL SPAWNDIST
        JC SPAWNTRY
SPAWNNEXT:
        LHLD PAIRA
        LXI D,32
        DAD D
        SHLD PAIRA
        LDA SPAWNCOUNT
        DCR A
        STA SPAWNCOUNT
        JNZ SPAWNPLAYER
        SET32(PX,0)
        SET32(PY,0)
        LHLD SPAWNX
        SHLD PX+2
        LHLD SPAWNY
        SHLD PY+2
        SET32(VX,0)
        SET32(VY,0)
        XRA A
        STA DEATH
        STA DIR
        STA WATER
        MVI A,1
        STA READY
        RET
SPAWNDIST:
        MOV A,H
        ORA A
        JP SPAWNABS
        XRA A
        SUB L
        MOV L,A
        MVI A,0
        SBB H
        MOV H,A
SPAWNABS:
        MOV A,H
        ORA A
        JNZ SPAWNFAR
        MOV A,L
        CPI 32
        RET
SPAWNFAR:
        ORA A
        RET
ROLEFLIP EQU 7278h
SPAWNCOUNT EQU 7279h
PAIRS: .dw STATES,STATES+32,STATES,STATES+64,STATES+32,STATES+64
