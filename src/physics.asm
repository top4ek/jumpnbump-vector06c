; HL = integer x; BC = integer y, signed. Clamp only outside arena.
GETTILE:
        MOV A,C
        ORA A
        JM GTZERO
        JNZ GTBOTTOM
        MOV A,B
        ANI 0F0h
        ADD A
        MOV E,A
        MVI D,0
        JNC GTROW
        INR D
        JMP GTROW
GTZERO:LXI D,0
        JMP GTROW
GTBOTTOM:LXI D,512
GTROW: MOV A,H
        ORA A
        JP GTXOK
        LXI H,0
GTXOK: MOV A,L
        RRC
        RRC
        RRC
        RRC
        ANI 15
        MOV L,A
        MOV A,H
        ANI 1
        RLC
        RLC
        RLC
        RLC
        ORA L
        CPI 22
        JC GTCOL
        MVI A,21
GTCOL: ORA E
        MOV E,A
        LXI H,LEVELMAP
        DAD D
        MOV A,M
        RET
SOLID: CPI 1
        RZ
        CPI 3
        RZ
        CPI 4
        RET
; Each generated entry operates on its player state directly.
; Macro expansion trades ROM space for the four per-tick load/save copies.
.macro PLAYERPHYS(base)
PX EQU base+0
PY EQU base+4
VX EQU base+8
VY EQU base+12
ACTION EQU base+16
DIR EQU base+17
READY EQU base+18
ABORTJ EQU base+19
WATER EQU base+20
        JMP PHYSICS
SYNCY: LHLD PY+2
        SHLD SAMPLEY
        JMP CACHEROWS
GROUND:CALL SYNCY
        TILE(0,16)
        STA GL
        TILE(8,16)
        STA GC
        TILE(15,16)
        STA GR
        RET

PHYSICS:
        CALL CACHECOLUMNS
        CALL GROUND
        XRA A
        STA ICE
        LDA GC
        CPI 3
        JNZ ICEEDGE
        MVI A,1
        STA ICE
        JMP INTENT
ICEEDGE:LDA GL
        CPI 1
        JZ ICEOTHER
        LDA GR
        CPI 3
        JZ EDGEYES
ICEOTHER:LDA GL
        CPI 3
        JNZ INTENT
        LDA GR
        CPI 1
        JZ INTENT
EDGEYES:MVI A,2
        STA ICE
INTENT: LDA ACTION
        ANI 3
        JZ FRICTION
        CPI 3
        JNZ SINGLE
        LDA DIR
        ORA A
        JZ RIGHT
        JMP LEFT
SINGLE: CPI 1
        JZ LEFT
RIGHT:  XRA A
        STA DIR
        LDA ICE
        ORA A
        JZ RFAST
        CPI 2
        JZ REDGE
        LDA VX+3
        ORA A
        JM RICE1024
RICE768:INC32(VX,768)
        JMP RCAP
REDGE:  CMP32(VX,1)
        JP RICE1024
        JMP RICE768
RICE1024:INC32(VX,1024)
        JMP RCAP
RFAST: LDA VX+3
        ORA A
        JM RREVERSE
        INC32(VX,12288)
        JMP RCAP
RREVERSE:INC32(VX,16384)
RCAP:   CMP32(VX,98305)
        JM JUMPINPUT
        SET32(VX,98304)
        JMP JUMPINPUT
LEFT:   MVI A,1
        STA DIR
        LDA ICE
        ORA A
        JZ LFAST
        CMP32(VX,1)
        JP LICE1024
        INC32(VX,-768)
        JMP LCAP
LICE1024:INC32(VX,-1024)
        JMP LCAP
LFAST:  CMP32(VX,1)
        JP LREVERSE
        INC32(VX,-12288)
        JMP LCAP
LREVERSE:INC32(VX,-16384)
LCAP:   CMP32(VX,-98304)
        JP JUMPINPUT
        SET32(VX,-98304)
        JMP JUMPINPUT
FRICTION:
        LDA GC
        CPI 1
        JZ BRAKE
        CPI 4
        JZ BRAKE
        LDA GL
        CPI 1
        JZ FLEFT
        CPI 4
        JZ FLEFT
FRIGHT:LDA GR
        CPI 1
        JZ FRIGHT2
        CPI 4
        JNZ JUMPINPUT
FRIGHT2:LDA GL
        CPI 3
        JZ JUMPINPUT
        JMP BRAKE
FLEFT:  LDA GR
        CPI 3
        JZ FRIGHT
BRAKE:  LDA VX+3
        ORA A
        JM BRAKENEG
        INC32(VX,-16384)
        CMP32(VX,0)
        JP JUMPINPUT
        JMP STOPX
BRAKENEG:INC32(VX,16384)
        CMP32(VX,0)
        JM JUMPINPUT
STOPX:  SET32(VX,0)
JUMPINPUT:
        LDA ACTION
        ANI 4
        JZ RELEASEJ
        LDA READY
        ORA A
        JZ MOVEX
        LDA GL
        CPI 1
        JZ LEAP
        CPI 3
        JZ LEAP
        LDA GR
        CPI 1
        JZ LEAP
        CPI 3
        JNZ WATERJUMP
LEAP:   SET32(VY,-280000)
        SOUND_REQUEST(1)
        XRA A
        STA READY
        INR A
        STA ABORTJ
WATERJUMP:
        TILE(0,7)
        ORA A
        JZ WJLOW
        TILE(15,7)
        ORA A
        JNZ MOVEX
WJLOW:  TILE(0,8)
        CPI 2
        JZ WLEAP
        TILE(15,8)
        CPI 2
        JNZ MOVEX
WLEAP:  SET32(VY,-196608)
        SOUND_REQUEST(2)
        XRA A
        STA WATER
        STA READY
        INR A
        STA ABORTJ
        JMP MOVEX
RELEASEJ:
        MVI A,1
        STA READY
        LDA WATER
        ORA A
        JNZ MOVEX
        LDA ABORTJ
        ORA A
        JZ MOVEX
        LDA VY+3
        ORA A
        JP MOVEX
        INC32(VY,32768)
        CMP32(VY,0)
        JM MOVEX
        SET32(VY,0)
MOVEX:  ADD32(PX,VX)
        CMP32(PX,0)
        JP XRIGHT
        SET32(PX,0)
        SET32(VX,0)
XRIGHT: CMP32(PX,22085632)
        JM XWALLS
        SET32(PX,22020096)
        SET32(VX,0)
XWALLS: CALL CACHECOLUMNS
        CMP32(PY,1)
        JP XTOPS
        LXI H,0
        SHLD SAMPLEY
XTOPS:  TILE(0,0)
        CALL SOLID
        JZ XHITLEFT
        TILE(0,15)
        CALL SOLID
        JNZ XCHECKRIGHT
XHITLEFT:
        LHLD PX+2
        LXI D,16
        DAD D
        MOV A,L
        ANI 0F0h
        MOV L,A
        SHLD PX+2
        LXI H,0
        SHLD PX
        SET32(VX,0)
        CALL CACHECOLUMNS
XCHECKRIGHT:
        TILE(15,0)
        CALL SOLID
        JZ XHITRIGHT
        TILE(15,15)
        CALL SOLID
        JNZ MOVEY
XHITRIGHT:
        LHLD PX+2
        MOV A,L
        ANI 0F0h
        MOV L,A
        SHLD PX+2
        LXI H,0
        SHLD PX
        SET32(VX,0)
        CALL CACHECOLUMNS
MOVEY:  ADD32(PY,VY)
        CALL SYNCY
        TILE(8,15)
        CPI 4
        JZ SPRING
        TILE(0,15)
        CPI 4
        JNZ SPRINGRIGHT
        TILE(15,15)
        CPI 1
        JNZ SPRING
SPRINGRIGHT:
        TILE(15,15)
        CPI 4
        JNZ HEAD
        TILE(0,15)
        CPI 1
        JZ HEAD
SPRING: LHLD PY+2
        MOV A,L
        ANI 0F0h
        MOV L,A
        SHLD PY+2
        LXI H,0
        SHLD PY
        SET32(VY,-400000)
        SOUND_REQUEST(3)
        XRA A
        STA READY
        STA ABORTJ
        CALL SYNCY
HEAD:   LHLD PY+2
        MOV A,H
        ORA A
        JP HEADY
        LXI H,0
HEADY:  SHLD SAMPLEY
        TILE(0,0)
        CALL SOLID
        JZ HEADHIT
        TILE(15,0)
        CALL SOLID
        JNZ VERTICAL
HEADHIT:
        LHLD SAMPLEY
        LXI D,16
        DAD D
        MOV A,L
        ANI 0F0h
        MOV L,A
        SHLD PY+2
        LXI H,0
        SHLD PY
        SET32(VY,0)
        CALL SYNCY
VERTICAL:
        LHLD PY+2
        MOV A,H
        ORA A
        JP VERTY
        LXI H,0
VERTY:  SHLD SAMPLEY
        TILE(8,8)
        CPI 2
        JNZ DRYFEET
        MVI A,1
        STA WATER
        INC32(VY,-1536)
        CMP32(VY,-65536)
        JP WATERCAP
        SET32(VY,-65536)
WATERCAP:
        CMP32(VY,65536)
        JM WATERLAND
        SET32(VY,65535)
WATERLAND:
        TILE(0,15)
        CPI 1
        JZ LAND
        CPI 3
        JZ LAND
        TILE(15,15)
        CPI 1
        JZ LAND
        CPI 3
        JZ LAND
        RET
DRYFEET:
        TILE(0,15)
        CALL SOLID
        JZ DRYLAND
        TILE(15,15)
        CALL SOLID
        JZ DRYLAND
        LDA WATER
        ORA A
        JNZ SURFACE
        INC32(VY,12288)
        CMP32(VY,327681)
        JM CLEARDAMP
        SET32(VY,327680)
        JMP CLEARDAMP
SURFACE:LHLD PY+2
        INX H
        SHLD PY+2
        LXI H,0
        SHLD PY
        SET32(VY,0)
CLEARDAMP:
        XRA A
        STA WATER
        RET
DRYLAND:XRA A
        STA WATER
LAND:   LHLD SAMPLEY
        MOV A,L
        ANI 0F0h
        MOV L,A
        SHLD PY+2
        LXI H,0
        SHLD PY
        SET32(VY,0)
        RET

; Cache floor(x/16), floor((x+8)/16), floor((x+15)/16).
; A pair separation may briefly place x outside [0,336]; preserve GETTILE clamps.
CACHECOLUMNS:
        LHLD PX+2
        MOV A,H
        ORA A
        JM CCFALLBACK
        CPI 2
        JNC CCFALLBACK
        MOV A,L
        ANI 15
        STA COLNIBBLE
        MOV A,L
        RRC
        RRC
        RRC
        RRC
        ANI 15
        MOV E,A
        MOV A,H
        ANI 1
        RLC
        RLC
        RLC
        RLC
        ORA E
        CPI 22
        JC CCLEFT
        MVI A,21
CCLEFT: STA COLLEFT
        MOV B,A
        LDA COLNIBBLE
        CPI 8
        MOV A,B
        JC CCMID
        INR A
        CPI 22
        JC CCMID
        MVI A,21
CCMID:  STA COLMID
        LDA COLNIBBLE
        ORA A
        MOV A,B
        JZ CCRIGHT
        INR A
        CPI 22
        JC CCRIGHT
        MVI A,21
CCRIGHT:STA COLRIGHT
        RET
CCFALLBACK:
        CALL GETCOLUMN
        STA COLLEFT
        LHLD PX+2
        LXI D,8
        DAD D
        CALL GETCOLUMN
        STA COLMID
        LHLD PX+2
        LXI D,15
        DAD D
        CALL GETCOLUMN
        STA COLRIGHT
        RET
GETCOLUMN:
        MOV A,H
        ORA A
        JP CCNONNEG
        XRA A
        RET
CCNONNEG:
        MOV A,L
        RRC
        RRC
        RRC
        RRC
        ANI 15
        MOV E,A
        MOV A,H
        ANI 1
        RLC
        RLC
        RLC
        RLC
        ORA E
        CPI 22
        RC
        MVI A,21
        RET

; Cache row addresses used repeatedly by TILE. Outside-map y clamps exactly as
; GETTILE; negative y+dy can only reach the first row for dy<=16.
CACHEROWS:
        LHLD SAMPLEY
        MOV A,H
        ORA A
        JM RCZERO
        JNZ RCBOTTOM
        MOV A,L
        ANI 15
        MOV B,A
        MOV A,L
        ANI 0F0h
        ADD A
        MOV L,A
        MVI H,((LEVELMAP >> 8) & 255)
        JNC RCBASE
        INR H
RCBASE: SHLD ROW0
        XCHG
        LXI H,32
        DAD D
        SHLD ROW16
        MOV A,B
        ORA A
        JZ RC15BASE
        SHLD ROW15
        JMP RC8
RC15BASE:
        XCHG
        SHLD ROW15
        XCHG
RC8:    MOV A,B
        CPI 8
        JC RC8BASE
        SHLD ROW8
        JMP RC7
RC8BASE:XCHG
        SHLD ROW8
        XCHG
RC7:    MOV A,B
        CPI 9
        JC RC7BASE
        SHLD ROW7
        RET
RC7BASE:XCHG
        SHLD ROW7
        RET
RCZERO: LXI H,LEVELMAP
        JMP RCALL
RCBOTTOM:
        LXI H,LEVELMAP+512
RCALL:  SHLD ROW0
        SHLD ROW7
        SHLD ROW8
        SHLD ROW15
        SHLD ROW16
        RET

.endmacro
PHYSPLAYER:
        LDA PNUM
        ADD A
        MOV E,A
        MVI D,0
        LXI H,PHYSTABLE
        DAD D
        MOV E,M
        INX H
        MOV D,M
        XCHG
        PCHL
PHYSTABLE: .dw PHYS0,PHYS1,PHYS2
PHYS0:
        PLAYERPHYS(STATES+0)
PHYS1:
        PLAYERPHYS(STATES+32)
PHYS2:
        PLAYERPHYS(STATES+64)
