; Working player at 7020h. Values are signed DOS-compatible 16.16.
.macro SET32(dst,value)
        LXI H,(value & 0FFFFh)
        SHLD dst
        LXI H,((value >> 16) & 0FFFFh)
        SHLD dst+2
.endmacro
.macro ADD32(dst,src)
        LHLD dst
        XCHG
        LHLD src
        DAD D
        SHLD dst
        LHLD dst+2
        XCHG
        LHLD src+2
        MOV A,L
        ADC E
        MOV L,A
        MOV A,H
        ADC D
        MOV H,A
        SHLD dst+2
.endmacro
.macro INC32(dst,value)
        LHLD dst
        LXI D,(value & 0FFFFh)
        DAD D
        SHLD dst
        LHLD dst+2
        MOV A,L
        ACI ((value >> 16) & 255)
        MOV L,A
        MOV A,H
        ACI ((value >> 24) & 255)
        MOV H,A
        SHLD dst+2
.endmacro
.macro CMP32(src,value)
        LDA src
        SUI (value & 255)
        LDA src+1
        SBI ((value >> 8) & 255)
        LDA src+2
        SBI ((value >> 16) & 255)
        LDA src+3
        SBI ((value >> 24) & 255)
.endmacro
; Cached horizontal columns belong to the current working player.
COLLEFT EQU 7290h
COLMID EQU 7291h
COLRIGHT EQU 7292h
COLNIBBLE EQU 7293h
ROW0 EQU 7294h
ROW7 EQU 7296h
ROW8 EQU 7298h
ROW15 EQU 729Ah
ROW16 EQU 729Ch
.macro TILE(dx,dy)
.if dy == 0
        LHLD ROW0
.endif
.if dy == 7
        LHLD ROW7
.endif
.if dy == 8
        LHLD ROW8
.endif
.if dy == 15
        LHLD ROW15
.endif
.if dy == 16
        LHLD ROW16
.endif
.if dx == 0
        LDA COLLEFT
.endif
.if dx == 8
        LDA COLMID
.endif
.if dx == 15
        LDA COLRIGHT
.endif
        ORA L
        MOV L,A
        MOV A,M
.endmacro
