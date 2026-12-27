; Three background planes; B0/B1 are restored before composing object codes.
; B2 remains immutable. Cache 24 two-plane prefixes, never decoding B2 in play.
BG_CACHE EQU 7400h
BG_MAP EQU 7A00h ; low LZ byte -> candidate slot; full tag rejects collisions
BG_TAGS EQU 7B00h ; 24 full offsets; decoded prefixes end at 79FFh
BG_ZEROTILE EQU 7B40h ; 64 zero bytes shared by uniform B0/B1 prefixes
BG_NEXT EQU 71B9h
BG_TILE EQU 71ACh
BG_SLOT EQU 71AEh
BG_CTL EQU 71A4h
BG_BITS EQU 71A5h
BG_LEFT EQU 71A6h
BG_POS EQU 71A7h
BG_VIDEO EQU 71A8h
BG_VROW EQU 71A9h
BG_INDEX EQU 71AAh
BG_RCOL EQU 71B0h
BG_PLANES EQU 71B1h
BG_MODE EQU 71B2h
BG_STREAMBITS EQU 71B4h
BG_ZERO EQU 71B5h
BG_UNIFORMBITS EQU 71B8h
BG_JUMP EQU 71BEh
BG_COUNT EQU 71B3h
BG_RDST EQU 71B6h
BG_Y EQU 71BAh
BG_SRCPTR EQU BG_VIDEO
BG_DSTPTR EQU BG_INDEX

; HL=compressed input, DE=destination slot. Control bits are LSB-first:
; zero=literal; one=distance,length back-reference, including overlapping runs.
; Every asset block ends at exactly 96 output bytes.
BG_DECODE:
        MVI A,96
        JMP BG_DECODESTART
BG_DECODEPREFIX:
        MVI A,64
BG_DECODESTART:
        STA BG_LEFT
BG_GROUP:
        MOV A,M
        INX H
        STA BG_CTL
        MVI A,8
        STA BG_BITS
BG_TOKEN:
        LDA BG_CTL
        ORA A
        RAR
        STA BG_CTL
        JC BG_MATCH
        MOV A,M
        INX H
        STAX D
        INX D
        LDA BG_LEFT
        DCR A
        STA BG_LEFT
        JMP BG_TOKENNEXT
BG_MATCH:
        MOV C,M
        INX H
        MOV B,M
        INX H
        PUSH H
        MOV H,D
        MOV L,E
        MOV A,L
        SUB C
        MOV L,A
        MOV A,H
        SBI 0
        MOV H,A
        LDA BG_LEFT
        CMP B
        JNC BG_MATCHCOUNT
        MOV B,A
BG_MATCHCOUNT:
        MOV C,B
        SUB C
        STA BG_LEFT
BG_MATCHCOPY:
        MOV A,M
        STAX D
        INX H
        INX D
        DCR B
        JNZ BG_MATCHCOPY
        POP H
BG_TOKENNEXT:
        LDA BG_LEFT
        ORA A
        RZ
        LDA BG_BITS
        DCR A
        STA BG_BITS
        JNZ BG_TOKEN
        JMP BG_GROUP

; Decode all three background planes and clear only the object mask.
BG_SCREEN:
        LXI H,8000h
        MVI B,32
        XRA A
BG_SCREENZERO:
        MOV M,A
        INR L
        JNZ BG_SCREENZERO
        INR H
        DCR B
        JNZ BG_SCREENZERO
        XRA A
        STA BG_POS
        LXI H,TILEINDEX
        SHLD BG_INDEX
BG_SCREENNEXT:
        LHLD BG_INDEX
        MOV E,M
        INX H
        MOV A,M
        ANI 3Fh
        MOV D,A
        INX H
        SHLD BG_INDEX
        LXI H,LEVELTILES
        DAD D
        LXI D,BG_CACHE
        CALL BG_DECODE
        CALL BG_BLITTILE
        LDA BG_POS
        INR A
        STA BG_POS
        JNZ BG_SCREENNEXT
        LXI H,BG_MAP
        MVI A,255
BG_CACHERESET:
        MOV M,A
        INR L
        JNZ BG_CACHERESET
        LXI H,BG_ZEROTILE
        MVI B,64
        XRA A
BG_ZEROSET:
        MOV M,A
        INR L
        DCR B
        JNZ BG_ZEROSET
        XRA A
        STA BG_NEXT
        RET
BG_BLITTILE:
        LDA BG_POS
        ANI 31
        ORI 0E0h
        STA BG_VIDEO
        LDA BG_POS
        ANI 0E0h
        CMA
        STA BG_VROW
        LXI D,BG_CACHE
        MVI C,3
BG_SCREENPLANE:
        LDA BG_VIDEO
        MOV H,A
        LDA BG_VROW
        MOV L,A
        MVI B,32
BG_SCREENROW0:
        LDAX D
        MOV M,A
        INX D
        DCR L
        DCR B
        JNZ BG_SCREENROW0
        LDA BG_VIDEO
        SUI 20h
        STA BG_VIDEO
        DCR C
        JNZ BG_SCREENPLANE
        RET

; DE=LZ offset. Return HL=decoded tile, using only bounded free runtime RAM.
BG_GETTILE:
        MOV A,D
        ANI 0C0h
        STA BG_ZERO
        CPI 0C0h
        JNZ BG_GETCACHED
        LXI H,BG_ZEROTILE
        RET
BG_GETCACHED:
        MOV A,D
        ANI 3Fh
        MOV D,A
        MOV B,D
        MOV C,E
        XCHG
        SHLD BG_TILE
        MVI H,7Ah
        MOV L,C
        MOV A,M
        CPI 24
        JNC BG_CACHEMISS
        STA BG_SLOT
        ADD A
        MOV L,A
        MVI H,7Bh
        MOV A,M
        CMP C
        JNZ BG_CACHEMISS
        INX H
        MOV A,M
        CMP B
        JNZ BG_CACHEMISS
        LDA BG_SLOT
        JMP BG_CACHEADDR
BG_CACHEMISS:
        LDA BG_NEXT
        STA BG_SLOT
        INR A
        CPI 24
        JC BG_CACHESLOT
        XRA A
BG_CACHESLOT:
        STA BG_NEXT
        LDA BG_SLOT
        CALL BG_CACHEADDR
        XCHG
        LHLD BG_TILE
        LXI B,LEVELTILES
        DAD B
        CALL BG_DECODEPREFIX
        LDA BG_SLOT
        ADD A
        MOV L,A
        MVI H,0
        LXI D,BG_TAGS
        DAD D
        XCHG
        LHLD BG_TILE
        MOV A,L
        STAX D
        INX D
        MOV A,H
        STAX D
        LHLD BG_TILE
        MVI H,7Ah
        LDA BG_SLOT
        MOV M,A
BG_CACHEADDR:
        MOV L,A
        MVI H,0
        DAD H
        DAD H
        DAD H
        DAD H
        DAD H
        DAD H
        LXI D,BG_CACHE
        DAD D
        RET

; Restore B0/B1 and clear S in scratch, never exposing an erase-only region.
; Scratch has three 72-byte planes: B0, B1, S; columns have a 24-row stride.
BG_STREAM:
        MVI A,1
        JMP BG_RECTSTART
BG_RESTORE:
        XRA A
BG_RECTSTART:
        STA BG_MODE
        LDA COMPLEFT
        STA BG_RCOL
        LXI H,COMPSCRATCH
        SHLD BG_RDST
BG_RECTCOL:
        LDA COMPTOP
        STA BG_Y
        LDA COMPHEIGHT
        STA BG_COUNT
BG_RECTTILE:
        LDA BG_Y
        ANI 0E0h
        MOV L,A
        MVI H,0
        DAD H
        LDA BG_RCOL
        ADD A
        MOV E,A
        MVI D,0
        DAD D
        LXI D,TILEINDEX
        DAD D
        MOV E,M
        INX H
        MOV D,M
        CALL BG_GETTILE
        SHLD BG_SRCPTR
        LDA BG_Y
        ANI 31
        MOV B,A
        MOV E,A
        MVI D,0
        LHLD BG_SRCPTR
        DAD D
        SHLD BG_SRCPTR
        MVI A,32
        SUB B
        MOV B,A
        LDA BG_COUNT
        CMP B
        JNC BG_SEGMENTREADY
        MOV B,A
BG_SEGMENTREADY:
        MOV A,B
        STA BG_BITS
        LDA BG_MODE
        ORA A
        JNZ BG_STREAMSEGMENT
        LHLD BG_RDST
        SHLD BG_DSTPTR
        MVI C,3
BG_RECTPLANE:
        PUSH B
        LHLD BG_SRCPTR
        XCHG
        LHLD BG_DSTPTR
        LDA BG_BITS
        MOV B,A
        MOV A,C
        CPI 1
        JZ BG_RECTZERO
        LDA BG_BITS
        ADD A
        ADD A
        CMA
        INR A
        MOV C,A
        MVI B,255
        PUSH H
        LXI H,BG_RECTCOPYEND
        DAD B
        XTHL
        RET
.macro BG_COPYROW()
        LDAX D
        MOV M,A
        INX D
        INX H
.endmacro
        BG_COPYROW()
        BG_COPYROW()
        BG_COPYROW()
        BG_COPYROW()
        BG_COPYROW()
        BG_COPYROW()
        BG_COPYROW()
        BG_COPYROW()
        BG_COPYROW()
        BG_COPYROW()
        BG_COPYROW()
        BG_COPYROW()
        BG_COPYROW()
        BG_COPYROW()
        BG_COPYROW()
        BG_COPYROW()
        BG_COPYROW()
        BG_COPYROW()
        BG_COPYROW()
        BG_COPYROW()
        BG_COPYROW()
        BG_COPYROW()
        BG_COPYROW()
        BG_COPYROW()
BG_RECTCOPYEND:
        JMP BG_RECTPLANENEXT
BG_RECTZERO:
        LDA BG_BITS
        ADD A
        CMA
        INR A
        MOV C,A
        MVI B,255
        PUSH H
        LXI H,BG_RECTZEROEND
        DAD B
        XTHL
        XRA A
        RET
.macro BG_ZEROROW()
        MOV M,A
        INX H
.endmacro
        BG_ZEROROW()
        BG_ZEROROW()
        BG_ZEROROW()
        BG_ZEROROW()
        BG_ZEROROW()
        BG_ZEROROW()
        BG_ZEROROW()
        BG_ZEROROW()
        BG_ZEROROW()
        BG_ZEROROW()
        BG_ZEROROW()
        BG_ZEROROW()
        BG_ZEROROW()
        BG_ZEROROW()
        BG_ZEROROW()
        BG_ZEROROW()
        BG_ZEROROW()
        BG_ZEROROW()
        BG_ZEROROW()
        BG_ZEROROW()
        BG_ZEROROW()
        BG_ZEROROW()
        BG_ZEROROW()
        BG_ZEROROW()
BG_RECTZEROEND:
BG_RECTPLANENEXT:
        LHLD BG_SRCPTR
        LXI D,32
        DAD D
        SHLD BG_SRCPTR
        LHLD BG_DSTPTR
        LXI D,72
        DAD D
        SHLD BG_DSTPTR
        POP B
        DCR C
        JNZ BG_RECTPLANE
BG_SEGMENTNEXT:
        LDA BG_BITS
        MOV E,A
        MVI D,0
        LHLD BG_RDST
        DAD D
        SHLD BG_RDST
        LDA BG_Y
        ADD E
        STA BG_Y
        LDA BG_COUNT
        SUB E
        STA BG_COUNT
        JNZ BG_RECTTILE
        LDA COMPHEIGHT
        MOV E,A
        MVI A,24
        SUB E
        MOV E,A
        LHLD BG_RDST
        DAD D
        SHLD BG_RDST
        LDA BG_RCOL
        INR A
        STA BG_RCOL
        MOV B,A
        LDA COMPRIGHT
        CMP B
        JNC BG_RECTCOL
        RET

; Isolated rectangle: combine saved background with its one mask directly.
; BC=video, DE=mask, HL=background; B2 is never copied or written.
BG_STREAMSEGMENT:
        LDA BG_ZERO
        RLC
        RLC
        ANI 3
        ORI 4
        STA BG_UNIFORMBITS
        LDA COMPCOLOR
        ORI 4
        STA BG_STREAMBITS
        MVI A,3
        STA BG_PLANES
        LDA BG_RCOL
        ORI 0E0h
        MOV B,A
BG_STREAMPLANE:
        LDA BG_Y
        CMA
        MOV C,A
        LDA BG_UNIFORMBITS
        ORA A
        RAR
        STA BG_UNIFORMBITS
        JC BG_STREAMUNIFORM
        LDA BG_STREAMBITS
        ORA A
        RAR
        STA BG_STREAMBITS
        JC BG_STREAMORSELECT
        LDA BG_BITS
        MOV E,A
        ADD A
        ADD A
        ADD A
        SUB E
        LXI H,BG_STREAMANDEND
        JMP BG_STREAMDISPATCH
BG_STREAMORSELECT:
        LDA BG_BITS
        ADD A
        MOV E,A
        ADD A
        ADD E
        LXI H,BG_STREAMOREND
        JMP BG_STREAMDISPATCH
BG_STREAMUNIFORM:
        LDA BG_STREAMBITS
        ORA A
        RAR
        STA BG_STREAMBITS
        JNC BG_STREAMZEROSELECT
        LDA BG_BITS
        ADD A
        ADD A
        LXI H,BG_STREAMMASKEND
        JMP BG_STREAMMASKDISPATCH
BG_STREAMZEROSELECT:
        LDA BG_BITS
        ADD A
        LXI H,BG_STREAMZEROROWEND
BG_STREAMMASKDISPATCH:
        CMA
        INR A
        MOV E,A
        MVI D,255
        DAD D
        PUSH H
        LHLD BG_RDST
        XRA A
        RET
BG_STREAMDISPATCH:
        CMA
        INR A
        MOV E,A
        MVI D,255
        DAD D
        PUSH H
        LHLD BG_RDST
        XCHG
        LHLD BG_SRCPTR
        RET
.macro BG_STREAMORROW()
        LDAX D
        ORA M
        STAX B
        INX D
        INX H
        DCR C
.endmacro
        BG_STREAMORROW()
        BG_STREAMORROW()
        BG_STREAMORROW()
        BG_STREAMORROW()
        BG_STREAMORROW()
        BG_STREAMORROW()
        BG_STREAMORROW()
        BG_STREAMORROW()
        BG_STREAMORROW()
        BG_STREAMORROW()
        BG_STREAMORROW()
        BG_STREAMORROW()
        BG_STREAMORROW()
        BG_STREAMORROW()
        BG_STREAMORROW()
        BG_STREAMORROW()
        BG_STREAMORROW()
        BG_STREAMORROW()
        BG_STREAMORROW()
        BG_STREAMORROW()
        BG_STREAMORROW()
        BG_STREAMORROW()
        BG_STREAMORROW()
        BG_STREAMORROW()
BG_STREAMOREND:
        JMP BG_STREAMNEXT
.macro BG_STREAMANDROW()
        LDAX D
        CMA
        ANA M
        STAX B
        INX D
        INX H
        DCR C
.endmacro
        BG_STREAMANDROW()
        BG_STREAMANDROW()
        BG_STREAMANDROW()
        BG_STREAMANDROW()
        BG_STREAMANDROW()
        BG_STREAMANDROW()
        BG_STREAMANDROW()
        BG_STREAMANDROW()
        BG_STREAMANDROW()
        BG_STREAMANDROW()
        BG_STREAMANDROW()
        BG_STREAMANDROW()
        BG_STREAMANDROW()
        BG_STREAMANDROW()
        BG_STREAMANDROW()
        BG_STREAMANDROW()
        BG_STREAMANDROW()
        BG_STREAMANDROW()
        BG_STREAMANDROW()
        BG_STREAMANDROW()
        BG_STREAMANDROW()
        BG_STREAMANDROW()
        BG_STREAMANDROW()
        BG_STREAMANDROW()
BG_STREAMANDEND:
        JMP BG_STREAMNEXT
.macro BG_STREAMMASKROW()
        MOV A,M
        STAX B
        INX H
        DCR C
.endmacro
        BG_STREAMMASKROW()
        BG_STREAMMASKROW()
        BG_STREAMMASKROW()
        BG_STREAMMASKROW()
        BG_STREAMMASKROW()
        BG_STREAMMASKROW()
        BG_STREAMMASKROW()
        BG_STREAMMASKROW()
        BG_STREAMMASKROW()
        BG_STREAMMASKROW()
        BG_STREAMMASKROW()
        BG_STREAMMASKROW()
        BG_STREAMMASKROW()
        BG_STREAMMASKROW()
        BG_STREAMMASKROW()
        BG_STREAMMASKROW()
        BG_STREAMMASKROW()
        BG_STREAMMASKROW()
        BG_STREAMMASKROW()
        BG_STREAMMASKROW()
        BG_STREAMMASKROW()
        BG_STREAMMASKROW()
        BG_STREAMMASKROW()
        BG_STREAMMASKROW()
BG_STREAMMASKEND:
        JMP BG_STREAMNEXT

.macro BG_STREAMZEROROW()
        STAX B
        DCR C
.endmacro
        BG_STREAMZEROROW()
        BG_STREAMZEROROW()
        BG_STREAMZEROROW()
        BG_STREAMZEROROW()
        BG_STREAMZEROROW()
        BG_STREAMZEROROW()
        BG_STREAMZEROROW()
        BG_STREAMZEROROW()
        BG_STREAMZEROROW()
        BG_STREAMZEROROW()
        BG_STREAMZEROROW()
        BG_STREAMZEROROW()
        BG_STREAMZEROROW()
        BG_STREAMZEROROW()
        BG_STREAMZEROROW()
        BG_STREAMZEROROW()
        BG_STREAMZEROROW()
        BG_STREAMZEROROW()
        BG_STREAMZEROROW()
        BG_STREAMZEROROW()
        BG_STREAMZEROROW()
        BG_STREAMZEROROW()
        BG_STREAMZEROROW()
        BG_STREAMZEROROW()
BG_STREAMZEROROWEND:
BG_STREAMNEXT:
        LDA BG_PLANES
        DCR A
        STA BG_PLANES
        JZ BG_SEGMENTNEXT
        LHLD BG_SRCPTR
        LXI D,32
        DAD D
        SHLD BG_SRCPTR
        LDA BG_PLANES
        CPI 2
        MVI B,0C0h
        JZ BG_NEXTCOLUMN
        MVI B,80h
BG_NEXTCOLUMN:
        LDA BG_RCOL
        ORA B
        MOV B,A
        JMP BG_STREAMPLANE
