; Restore and compose each final dirty rectangle offscreen before exposing it.
; Scratch is column-major: 24 top-down rows per column, 3 columns per plane.
; B0, B1 and S occupy 7B80h..7C57h; B2 stays immutable in video memory.
COMPSCRATCH EQU 7B80h
COMPLEFT EQU 72D2h
COMPRIGHT EQU 72D3h
COMPTOP EQU 72D4h
COMPBOTTOM EQU 72D5h
COMPHEIGHT EQU 72D6h
COMPWIDTH EQU 72D7h
COMPBASE EQU 72D8h
COMPCOL EQU 72D9h
COMPROWS EQU 72DAh
COMPY EQU 72DBh
COMPX EQU 72DCh
COMPCOLOR EQU 72DDh
COMPPOSE EQU 72DEh
COMPPTR EQU 72E0h
COMPSKIP EQU 72E4h
COMPSTART EQU 72E5h
COMPEND EQU 72E6h
COMPDST EQU 72E8h
COMPBITS EQU 72EAh
COMPPLANES EQU 72EBh
COMPBLITCOLS EQU 72ECh
COMPBLITSRC EQU 72EDh
COMPFASTMASK EQU 72EFh
COMPHITS EQU 72DFh
COMPINTERPTR EQU 72FAh
COMPINTERPNUM EQU 72FCh
COMPCACHEPTR EQU 72FEh
COMPCURRENT EQU 71C0h ; three eight-byte bounds/state-pointer/player records
COMPDONE EQU 7CA0h ; at most six completed old/new rectangles, four bounds each
COMPDONECOUNT EQU 71BDh
COMPROWJUMP EQU 70BEh ; bounded row-dispatch scratch, unused by animation

COMPOSITEDIRTY:
        XRA A
        STA COMPDONECOUNT
        CALL COMPCACHE
        CALL FIRST
COMPDIRTY:
        CALL TESTDIRTY
        JZ COMPNEXT
        LHLD SPTR
        LXI D,22
        DAD D
        MOV A,M
        STA COMPPOSE
        INX H
        INX H
        CALL COMPSETRECT
        LXI D,COMPLEFT
        LXI H,72F0h
        CALL COPY6
        LHLD SPTR
        LXI D,23
        DAD D
        MOV A,M
        STA COMPPOSE
        LXI D,5
        DAD D
        CALL COMPSETRECT
        CALL COMPMERGE
COMPNEXT:
        CALL NEXT
        JNZ COMPDIRTY
        CALL FIRST
COMPCOMMIT:
        CALL TESTDIRTY
        JZ COMPCOMMITNEXT
        LHLD SPTR
        LXI D,28
        DAD D
        XCHG
        LHLD SPTR
        PUSH D
        LXI D,24
        DAD D
        POP D
        CALL COPY4
        LHLD SPTR
        LXI D,23
        DAD D
        MOV A,M
        DCX H
        MOV M,A
COMPCOMMITNEXT:
        CALL NEXT
        JNZ COMPCOMMIT
        RET

; HL -> x,y,height,skip. Pose bit7 means the first mask byte is offscreen.
COMPSETRECT:
        MOV B,M
        INX H
        MOV A,M
        STA COMPTOP
        MOV C,A
        INX H
        MOV A,M
        STA COMPHEIGHT
        ORA A
        RZ
        ADD C
        DCR A
        STA COMPBOTTOM
        LDA COMPPOSE
        ANI 80h
        JNZ COMPRECTLEFT
        MOV A,B
        RRC
        RRC
        RRC
        ANI 31
        STA COMPLEFT
        MOV C,A
        MOV A,B
        ANI 7
        JZ COMPRECTSINGLE
        MOV A,C
        CPI 31
        JZ COMPRECTSINGLE
        INR A
        STA COMPRIGHT
        MVI A,2
        STA COMPWIDTH
        RET
COMPRECTSINGLE:
        MOV A,C
        STA COMPRIGHT
        MVI A,1
        STA COMPWIDTH
        RET
COMPRECTLEFT:
        XRA A
        STA COMPLEFT
        STA COMPRIGHT
        INR A
        STA COMPWIDTH
        RET

COMPPAINT:
        CALL UI_DAMAGEHUD
        LHLD SPTR
        PUSH H
        LDA PNUM
        PUSH PSW
        CALL COMPSELECT
        CPI 2
        JZ COMPFULL
        CALL COMPZEROMASK
        XRA A
        STA COMPCOLOR
        LDA COMPHITS
        ORA A
        JZ COMPSTREAM
        LHLD COMPINTERPTR
        SHLD SPTR
        LDA COMPINTERPNUM
        STA PNUM
        MVI A,1
        STA COMPFASTMASK
        CALL COMPPLAYER
COMPSTREAM:
        CALL BG_STREAM
        JMP COMPRECTDONE
COMPFULL:
        XRA A
        STA COMPFASTMASK
        CALL BG_RESTORE
        CALL FIRST
COMPALL:
        CALL COMPPLAYER
        CALL NEXT
        JNZ COMPALL
        CALL COMPBLIT
COMPRECTDONE:
        POP PSW
        STA PNUM
        POP H
        SHLD SPTR
        RET

; Cache clipped current bounds once, not once per old/new dirty rectangle.
COMPCACHE:
        CALL FIRST
        LXI H,COMPCURRENT
        SHLD COMPCACHEPTR
COMPCACHENEXT:
        LHLD SPTR
        LXI D,23
        DAD D
        MOV A,M
        ANI 80h
        PUSH PSW
        LXI D,5
        DAD D
        MOV B,M
        INX H
        MOV C,M
        INX H
        MOV D,M
        LHLD COMPCACHEPTR
        POP PSW
        ORA A
        JNZ COMPCACHELEFT
        MOV A,B
        RRC
        RRC
        RRC
        ANI 31
        MOV E,A
        MOV M,A
        INX H
        MOV A,B
        ANI 7
        JZ COMPCACHERIGHT
        MOV A,E
        CPI 31
        JZ COMPCACHERIGHT
        INR E
        JMP COMPCACHERIGHT
COMPCACHELEFT:
        MVI E,0
        MOV M,E
        INX H
COMPCACHERIGHT:
        MOV M,E
        INX H
        MOV M,C
        INX H
        MOV A,C
        ADD D
        DCR A
        MOV M,A
        INX H
        MOV M,D
        INX H
        XCHG
        LHLD SPTR
        XCHG
        MOV M,E
        INX H
        MOV M,D
        INX H
        LDA PNUM
        MOV M,A
        INX H
        SHLD COMPCACHEPTR
        CALL NEXT
        JNZ COMPCACHENEXT
        RET

; 0/1/2 contributors; a single hit also returns its state pointer and player.
COMPSELECT:
        XRA A
        STA COMPHITS
        LDA PLAYERCOUNT
        MOV C,A
        LXI H,COMPCURRENT+4
COMPSELECTNEXT:
        MOV A,M
        ORA A
        JZ COMPSELECTSKIP
        DCX H
        DCX H
        MOV B,M
        LDA COMPBOTTOM
        CMP B
        JC COMPSELECTSKIP
        INX H
        MOV B,M
        LDA COMPTOP
        CMP B
        JC COMPSELECTX
        JNZ COMPSELECTSKIP
COMPSELECTX:
        DCX H
        DCX H
        DCX H
        MOV B,M
        LDA COMPRIGHT
        CMP B
        JC COMPSELECTSKIP
        INX H
        MOV B,M
        LDA COMPLEFT
        CMP B
        JC COMPSELECTHIT
        JNZ COMPSELECTSKIP
COMPSELECTHIT:
        LDA COMPHITS
        ORA A
        MVI A,2
        RNZ
        DCR A
        STA COMPHITS
        MOV A,L
        ANI 0F8h
        ADI 5
        MOV L,A
        MOV E,M
        INX H
        MOV D,M
        INX H
        MOV A,M
        STA COMPINTERPNUM
        XCHG
        SHLD COMPINTERPTR
        XCHG
COMPSELECTSKIP:
        MOV A,L
        ANI 0F8h
        ADI 12
        MOV L,A
        DCR C
        JNZ COMPSELECTNEXT
        LDA COMPHITS
        RET

COMPZEROMASK:
        LDA COMPHEIGHT
        ADD A
        CMA
        INR A
        MOV E,A
        MVI D,255
        LXI H,COMPZEROEND
        DAD D
        SHLD BG_JUMP
        LXI H,COMPSCRATCH
        LDA COMPWIDTH
        MOV C,A
COMPZEROCOL:
        PUSH H
        PUSH H
        LHLD BG_JUMP
        XTHL
        XRA A
        RET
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
COMPZEROEND:
        POP H
        LXI D,24
        DAD D
        DCR C
        JNZ COMPZEROCOL
        RET

; A completed rectangle already includes every current rabbit. Skip later
; rectangles contained in it; do not enlarge disjoint updates speculatively.
COMPRECT:
        LDA COMPHEIGHT
        ORA A
        RZ
        LDA COMPDONECOUNT
        MOV C,A
        ORA A
        LXI H,COMPDONE
        JZ COMPRECORD
COMPCOVERLOOP:
        LDA COMPLEFT
        CMP M
        JC COMPCOVERNEXT
        INX H
        MOV B,M
        LDA COMPRIGHT
        CMP B
        JC COMPCOVERTOP
        JNZ COMPCOVERNEXT
COMPCOVERTOP:
        INX H
        LDA COMPTOP
        CMP M
        JC COMPCOVERNEXT
        INX H
        MOV B,M
        LDA COMPBOTTOM
        CMP B
        RC
        RZ
COMPCOVERNEXT:
        MOV A,L
        ANI 0FCh
        ADI 4
        MOV L,A
        DCR C
        JNZ COMPCOVERLOOP
COMPRECORD:
        LXI D,COMPLEFT
        CALL COPY4
        LDA COMPDONECOUNT
        INR A
        STA COMPDONECOUNT
        JMP COMPPAINT

; Intersect one current sprite with this rectangle once, before pixel loops.
; Composing FIRST..NEXT makes higher-numbered players win every overlap.
COMPPLAYER:
        LHLD SPTR
        LXI D,28
        DAD D
        MOV A,M
        STA COMPX
        INX H
        MOV A,M
        STA COMPY
        INX H
        MOV A,M
        ORA A
        RZ
        MOV B,A
        INX H
        MOV A,M
        STA COMPSKIP
        LDA COMPY
        ADD B
        DCR A
        STA COMPEND
        MOV B,A
        LDA COMPTOP
        CMP B
        JZ COMPROWHIT
        RNC
COMPROWHIT:
        LDA COMPY
        MOV B,A
        LDA COMPBOTTOM
        CMP B
        RC
        LDA COMPTOP
        CMP B
        JNC COMPSTARTOK
        MOV A,B
COMPSTARTOK:
        STA COMPSTART
        LDA COMPBOTTOM
        MOV B,A
        LDA COMPEND
        CMP B
        JC COMPENDOK
        MOV A,B
COMPENDOK:
        MOV B,A
        LDA COMPSTART
        MOV C,A
        MOV A,B
        SUB C
        INR A
        STA COMPROWS
        LDA COMPY
        MOV B,A
        LDA COMPSTART
        SUB B
        MOV B,A
        LDA COMPSKIP
        ADD B
        STA COMPSKIP
        LHLD SPTR
        LXI D,23
        DAD D
        MOV A,M
        STA COMPPOSE
        ANI 80h
        JNZ COMPPLAYERLEFT
        LDA COMPX
        RRC
        RRC
        RRC
        ANI 31
        JMP COMPPLAYERCOL
COMPPLAYERLEFT:
        MVI A,255
COMPPLAYERCOL:
        STA COMPCOL
        LDA COMPX
        ANI 7
        MOV L,A
        MVI H,0
        DAD H
        DAD H
        DAD H
        MOV E,L
        MOV D,H
        DAD H
        DAD D
        ; Shared poses retain identical pixels without duplicate 192-byte data.
        PUSH H
        LDA COMPPOSE
        ANI 15
        ADD A
        MOV L,A
        MVI H,0
        LXI D,MASKINDEX
        DAD D
        MOV E,M
        INX H
        MOV D,M
        LXI H,MASKS
        DAD D
        POP D
        DAD D
        LDA COMPSKIP
        MOV E,A
        MVI D,0
        DAD D
        DAD D
        SHLD COMPPTR
        ; Palette slots keep the original player RGB independently of background.
        LDA PNUM
        MOV E,A
        MVI D,0
        LXI H,PLAYERCOLORS
        DAD D
        MOV A,M
        STA COMPCOLOR
        CALL COMPBYTE
        LDA COMPX
        ANI 7
        JZ COMPPLAYERDONE
        LHLD COMPPTR
        INX H
        SHLD COMPPTR
        LDA COMPCOL
        INR A
        STA COMPCOL
        CALL COMPBYTE
COMPPLAYERDONE:
        RET

; Replace B0/B1 under each silhouette and OR its mask into S.
; Restored background outside silhouettes and immutable B2 remain intact.
COMPBYTE:
        LDA COMPCOL
        CPI 32
        RNC
        MOV B,A
        LDA COMPLEFT
        CMP B
        JZ COMPBYTELEFT
        RNC
COMPBYTELEFT:
        LDA COMPRIGHT
        CMP B
        RC
        LDA COMPLEFT
        MOV C,A
        MOV A,B
        SUB C
        MOV L,A
        MVI H,0
        DAD H
        DAD H
        DAD H
        MOV E,L
        MOV D,H
        DAD H
        DAD D
        LDA COMPTOP
        MOV B,A
        LDA COMPSTART
        SUB B
        MOV E,A
        MVI D,0
        DAD D
        LXI D,COMPSCRATCH
        DAD D
        SHLD COMPDST
        LDA COMPFASTMASK
        ORA A
        JNZ COMPSTOREMASK
        LDA COMPCOLOR
        ORI 4
        STA COMPBITS
        MVI A,3
        STA COMPPLANES
COMPBYTEPLANE:
        LHLD COMPPTR
        XCHG
        LHLD COMPDST
        LDA COMPROWS
        MOV B,A
        LDA COMPBITS
        ORA A
        RAR
        STA COMPBITS
        JC COMPORROWS
COMPANDROWS:
COMPANDROWLOOP:
        LDAX D
        CMA
        ANA M
        MOV M,A
        INX D
        INX D
        INX H
        DCR B
        JNZ COMPANDROWLOOP
        JMP COMPBYTENEXT
COMPORROWS:
COMPORROWLOOP:
        LDAX D
        ORA M
        MOV M,A
        INX D
        INX D
        INX H
        DCR B
        JNZ COMPORROWLOOP
COMPBYTENEXT:
        LHLD COMPDST
        LXI D,72
        DAD D
        SHLD COMPDST
        LDA COMPPLANES
        DCR A
        STA COMPPLANES
        JNZ COMPBYTEPLANE
        RET

COMPSTOREMASK:
        LHLD COMPPTR
        XCHG
        LHLD COMPDST
        LDA COMPROWS
        MOV B,A
        CPI 12
        JZ COMPSTOREMASK12
COMPSTOREMASKROW:
        LDAX D
        MOV M,A
        INX D
        INX D
        INX H
        DCR B
        JNZ COMPSTOREMASKROW
        RET
.macro COMPSTOREONEROW()
        LDAX D
        MOV M,A
        INX D
        INX D
        INX H
.endmacro
COMPSTOREMASK12:
        COMPSTOREONEROW()
        COMPSTOREONEROW()
        COMPSTOREONEROW()
        COMPSTOREONEROW()
        COMPSTOREONEROW()
        COMPSTOREONEROW()
        COMPSTOREONEROW()
        COMPSTOREONEROW()
        COMPSTOREONEROW()
        COMPSTOREONEROW()
        COMPSTOREONEROW()
        COMPSTOREONEROW()
        RET

; Expose final B0/B1/S bytes on E000h/C000h/8000h, never writing B2.
COMPBLIT:
        ; Bounded suffix dispatch avoids a counter for every exposed row.
        LDA COMPHEIGHT
        ADD A
        ADD A
        CMA
        INR A
        MOV E,A
        MVI D,255
        LXI H,COMPBLITROWEND
        DAD D
        SHLD COMPROWJUMP
        LXI H,COMPSCRATCH
        SHLD COMPBLITSRC
        MVI A,0E0h
        STA COMPBASE
        MVI C,3
COMPBLITPLANE:
        LHLD COMPBLITSRC
        XCHG
        LDA COMPBASE
        MOV B,A
        LDA COMPLEFT
        ADD B
        MOV H,A
        LDA COMPWIDTH
        STA COMPBLITCOLS
COMPBLITCOL:
        LDA COMPTOP
        CMA
        MOV L,A
        PUSH D
        PUSH H
        LHLD COMPROWJUMP
        XTHL
        RET
.macro COMPBLITONEROW()
        LDAX D
        MOV M,A
        INX D
        DCR L
.endmacro
        COMPBLITONEROW()
        COMPBLITONEROW()
        COMPBLITONEROW()
        COMPBLITONEROW()
        COMPBLITONEROW()
        COMPBLITONEROW()
        COMPBLITONEROW()
        COMPBLITONEROW()
        COMPBLITONEROW()
        COMPBLITONEROW()
        COMPBLITONEROW()
        COMPBLITONEROW()
        COMPBLITONEROW()
        COMPBLITONEROW()
        COMPBLITONEROW()
        COMPBLITONEROW()
        COMPBLITONEROW()
        COMPBLITONEROW()
        COMPBLITONEROW()
        COMPBLITONEROW()
        COMPBLITONEROW()
        COMPBLITONEROW()
        COMPBLITONEROW()
        COMPBLITONEROW()
COMPBLITROWEND:
        POP D
        PUSH H
        LXI H,24
        DAD D
        XCHG
        POP H
        INR H
        LDA COMPBLITCOLS
        DCR A
        STA COMPBLITCOLS
        JNZ COMPBLITCOL
        LHLD COMPBLITSRC
        LXI D,72
        DAD D
        SHLD COMPBLITSRC
        DCR C
        RZ
        LDA COMPBASE
        SUI 20h
        STA COMPBASE
        MOV A,C
        CPI 1
        JNZ COMPBLITPLANE
        MVI A,80h
        STA COMPBASE
        JMP COMPBLITPLANE

; Merge only unions fitting the bounded 3-column x24-row scratch rectangle.
; Distant respawns retain two independent, fully recomposed updates.
COMPMERGE:
        LDA 72F4h
        ORA A
        JZ COMPRECT
        LDA COMPHEIGHT
        ORA A
        JZ COMPRESTORE
        LDA 72F0h
        MOV B,A
        LDA COMPLEFT
        CMP B
        JC COMPMINLEFT
        MOV A,B
COMPMINLEFT:
        STA 72F6h
        LDA 72F1h
        MOV B,A
        LDA COMPRIGHT
        CMP B
        JNC COMPMAXRIGHT
        MOV A,B
COMPMAXRIGHT:
        STA 72F7h
        MOV B,A
        LDA 72F6h
        MOV C,A
        MOV A,B
        SUB C
        CPI 3
        JNC COMPTWO
        LDA 72F2h
        MOV B,A
        LDA COMPTOP
        CMP B
        JC COMPMINTOP
        MOV A,B
COMPMINTOP:
        STA 72F8h
        LDA 72F3h
        MOV B,A
        LDA COMPBOTTOM
        CMP B
        JNC COMPMAXBOTTOM
        MOV A,B
COMPMAXBOTTOM:
        STA 72F9h
        MOV B,A
        LDA 72F8h
        MOV C,A
        MOV A,B
        SUB C
        CPI 24
        JNC COMPTWO
        INR A
        MOV D,A
        ; Avoid painting a large empty union just to save one rectangle setup.
        ; Eight byte-rows account conservatively for the extra setup cost.
        LDA 72F5h
        MOV B,A
        LDA 72F4h
        MOV C,A
        CALL COMPAREA
        MOV E,A
        LDA COMPWIDTH
        MOV B,A
        LDA COMPHEIGHT
        MOV C,A
        CALL COMPAREA
        ADD E
        ADI 8
        MOV E,A
        LDA 72F7h
        MOV B,A
        LDA 72F6h
        MOV C,A
        MOV A,B
        SUB C
        INR A
        MOV B,A
        MOV C,D
        CALL COMPAREA
        CMP E
        JC COMPCOSTOK
        JNZ COMPTWO
COMPCOSTOK:
        MOV A,D
        STA COMPHEIGHT
        LXI D,72F6h
        LXI H,COMPLEFT
        CALL COPY4
        LDA COMPRIGHT
        MOV B,A
        LDA COMPLEFT
        MOV C,A
        MOV A,B
        SUB C
        INR A
        STA COMPWIDTH
        JMP COMPRECT
COMPTWO:
        CALL COMPRECT
COMPRESTORE:
        LXI D,72F0h
        LXI H,COMPLEFT
        CALL COPY6
        JMP COMPRECT

; B=width, C=height; bounded byte-row area, preserving D/E.
COMPAREA:
        XRA A
COMPAREAROW:
        ADD C
        DCR B
        JNZ COMPAREAROW
        RET
