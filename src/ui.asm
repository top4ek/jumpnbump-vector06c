; UI routines run in MAIN; ISR keeps scanning the matrix during transitions.
; Restore only overlays, through the same four-plane background compositor.
; Poll between restored columns/glyphs: latest count/mode and Tab parity survive
; redraws without repeating held keys. No full-screen restore on menu/restart.
PLAYERCOUNT EQU 7280h
UIMODE EQU 7281h ; 0 menu, 1 match, 2 frozen results
UIPREV EQU 7282h
UICMD EQU 7283h ; 0 none, 1 Enter/start, 2 Escape/results or menu
UITEMP EQU 7284h
UIPLAYER EQU 7285h
UISEL EQU 7286h ; newest queued player-count selection, or zero
UITOGGLE EQU 7287h ; parity of queued Tab edges
UIRESTLEFT EQU 7288h
UIHUDDIRTY EQU 7289h
UICAPFRAME EQU 728Ah
ESCHELD EQU 728Bh ; previous match IRQ sample, bit 2 of row 1
UICACHE EQU 7350h ; twelve cached score bytes
UIHUDCOLS EQU 7D00h ; one damage flag per eight-pixel column
UIHUDDIGITS EQU 7D20h ; cached tens/ones for each unchanged 32-bit score
UIHUDFORCE EQU 7394h ; a changed score repaints its complete name/score slot
UI_INIT:
        MVI A,3
        STA PLAYERCOUNT
        XRA A
        STA UIMODE
        STA UIPREV
        STA KEYLAYOUT
        STA UICMD
        STA UISEL
        STA UITOGGLE
        STA UIHUDDIRTY
        LXI H,UIHUDCOLS
        MVI B,32
UIHUDINITCOL:
        MOV M,A
        INX H
        DCR B
        JNZ UIHUDINITCOL
        JMP UI_MENU
UI_CONTROL:
        CALL UI_CAPTURE
        LDA UIMODE
        ORA A
        JZ UIMENUKEY
        CPI 2
        JZ RESULT_CONTROL
        LDA UICMD
        CPI 2
        RNZ
        LDA CONSUMED
        MOV B,A
        LDA PENDING
        CMP B
        RNZ
        DI
        MVI A,2
        STA UIMODE
        XRA A
        STA UICMD
        CALL SOUND_SILENCE
        EI
        CALL UI_RESTOREPLAYERS
        CALL UI_RESTOREHUD
        JMP RESULTS
UIMENUKEY:
        LDA PENDING
        STA CONSUMED
        LDA UISEL
        ORA A
        JZ UIKEYTAB
        STA PLAYERCOUNT
        XRA A
        STA UISEL
        CALL UI_COUNT
UIKEYTAB:
        LDA UITOGGLE
        ORA A
        JZ UIKEYENTER
        XRA A
        STA UITOGGLE
        LDA KEYLAYOUT
        XRI 1
        STA KEYLAYOUT
        CALL UI_LAYOUT
UIKEYENTER:
        ; A field redraw may have captured another selection before Enter.
        LDA UISEL
        ORA A
        JNZ UIMENUKEY
        LDA UITOGGLE
        ORA A
        JNZ UIMENUKEY
        LDA UICMD
        MOV B,A
        XRA A
        STA UICMD
        MOV A,B
        CPI 1
        JZ UI_START
        RET
; Capture rising edges without dispatching recursively from a redraw.
; The matrix is sampled by IRQ; preserve caller registers and flags.
UI_CAPTURE:
        PUSH PSW
        PUSH B
UICAPSNAPSHOT:
        LDA FRAMES
        STA UICAPFRAME
        LDA KEYROWS+2
        ANI 0Ch
        RRC
        RRC
        MOV B,A
        LDA KEYROWS
        ANI 1
        RRC
        RRC
        RRC
        RRC
        RRC
        ORA B
        MOV B,A
        LDA KEYROWS
        ANI 4
        RLC
        RLC
        ORA B
        MOV B,A
        LDA KEYROWS+1
        ANI 4
        RLC
        RLC
        RLC
        ORA B
        MOV B,A
        LDA UICAPFRAME
        MOV C,A
        LDA FRAMES
        CMP C
        JNZ UICAPSNAPSHOT
        LDA UIPREV
        CMA
        ANA B
        MOV C,A
        MOV A,B
        STA UIPREV
        MOV A,C
        ANI 16
        JZ UICAPESC
        ; Track held Enter in UIPREV, but never displace a match Escape.
        LDA UIMODE
        CPI 1
        JZ UICAPESC
        MVI A,1
        STA UICMD
UICAPESC:
        MOV A,C
        ANI 32
        JZ UICAPSELECT
        MVI A,2
        STA UICMD
UICAPSELECT:
        LDA UIMODE
        ORA A
        JNZ UICAPEND
        MOV A,C
        ANI 3
        JZ UICAPTAB
        MOV A,C
        ANI 1
        MVI A,2
        JNZ UICAPCOUNT
        MOV A,C
        ANI 2
        MVI A,3
UICAPCOUNT:
        STA UISEL
UICAPTAB:
        MOV A,C
        ANI 8
        JZ UICAPEND
        LDA UITOGGLE
        XRI 1
        STA UITOGGLE
UICAPEND:
        POP B
        POP PSW
        RET
UI_START:
        DI
        CALL SOUND_SILENCE
        EI
        CALL UI_RESTOREMENU
UI_NEWROUND:
        LXI H,STATES
        LXI D,INITIAL
        MVI B,96
        CALL COPY
        CALL ANIMRESET
        LXI H,SCORES
        MVI B,12
UIZEROS:MVI M,0
        INX H
        DCR B
        JNZ UIZEROS
        LXI H,BUMPED
        MVI B,36
UIZEROBUMP:
        MVI M,0
        INX H
        DCR B
        JNZ UIZEROBUMP
        LXI H,UICACHE
        MVI B,12
UICACHEINIT:
        MVI M,255
        INX H
        DCR B
        JNZ UICACHEINIT
        CALL RENDER
        CALL UI_CAPTURE
        CALL UI_HUD
        LDA FRAMES
        STA LASTDRAW
        DI ; discard menu ticks and enable input publication atomically
        XRA A
        STA UICMD
        STA UISEL
        STA UITOGGLE
        LDA PENDING
        STA CONSUMED
        LDA KEYROWS+1
        ANI 4
        STA ESCHELD
        MVI A,1
        STA UIMODE
        EI
        RET
UI_MENU:
        LXI H,UITITLE
        MVI B,9
        MVI C,40
        CALL UI_STRING
        LXI H,UIPLAYERS
        MVI B,6
        MVI C,72
        CALL UI_STRING
        CALL UI_COUNT
        LXI H,UILAYOUT
        MVI B,6
        MVI C,88
        CALL UI_STRING
        CALL UI_LAYOUT
        LXI H,UIHELP1
        MVI B,6
        MVI C,120
        CALL UI_STRING
        LXI H,UIHELP2
        MVI B,6
        MVI C,136
        CALL UI_STRING
        LXI H,UIHELP3
        MVI B,6
        MVI C,152
        JMP UI_STRING
UI_COUNT:
        LDA PLAYERCOUNT
        ADI '0'
        MVI B,21
        MVI C,72
        JMP UI_CHAR
UI_LAYOUT:
        LDA KEYLAYOUT
        ORA A
        LXI H,UIPC
        JZ UILABEL
        LXI H,UIVECTOR
UILABEL:MVI B,17
        MVI C,88
        JMP UI_STRING
; Erase the last committed sprite bounds, not newer undrawn physics positions.
UI_RESTOREPLAYERS:
        CALL FIRST
UIRESTPLAYER:
        LHLD SPTR
        LXI D,22
        DAD D
        MOV A,M
        STA COMPPOSE
        INX H
        INX H
        CALL COMPSETRECT
        LDA COMPHEIGHT
        ORA A
        JZ UIRESTNEXT
        MOV E,A
        LDA COMPLEFT
        MOV B,A
        LDA COMPTOP
        MOV C,A
        LDA COMPWIDTH
        MOV D,A
        CALL UI_RESTORESTRIP
UIRESTNEXT:
        CALL NEXT
        JNZ UIRESTPLAYER
        RET
UI_RESTOREHUD:
        MVI B,0
        MVI C,248
        MVI D,32
        MVI E,8
        JMP UI_RESTORESTRIP
UI_RESTOREMENU:
        LXI H,UIRESTROWS
UIRESTMENU:
        MOV A,M
        CPI 255
        RZ
        MOV B,A
        INX H
        MOV C,M
        INX H
        MOV D,M
        INX H
        PUSH H
        MVI E,8
        CALL UI_RESTORESTRIP
        POP H
        JMP UIRESTMENU
; B=left byte-column, C=top, D=width, E=height (1..24).
; One column per batch bounds the interval between edge captures, even cold.
UI_RESTORESTRIP:
        MOV A,B
        STA COMPLEFT
        MOV A,C
        STA COMPTOP
        MOV A,D
        STA UIRESTLEFT
        MOV A,E
        STA COMPHEIGHT
        MVI A,1
        STA COMPWIDTH
        CALL COMPZEROMASK
        XRA A
        STA COMPCOLOR
UIRESTCOLUMN:
        LDA COMPLEFT
        STA COMPRIGHT
        CALL BG_STREAM
        CALL UI_CAPTURE
        LDA COMPLEFT
        INR A
        STA COMPLEFT
        LDA UIRESTLEFT
        DCR A
        STA UIRESTLEFT
        JNZ UIRESTCOLUMN
        RET
; Exact byte-cell spans written by UI_MENU, including padded labels.
UIRESTROWS:
        .db 9,40,11,6,72,16,6,88,17
        .db 6,120,11,6,136,12,6,152,12,255
; Zero-terminated ASCII, B=byte column, C=top scanline.
UI_STRING:
        MOV A,M
        ORA A
        RZ
        PUSH H
        PUSH B
        CALL UI_CHAR
        POP B
        POP H
        INR B
        INX H
        JMP UI_STRING
; Shared blank glyph replaces unused ASCII slots without changing text.
UI_FONTADDR:
        SUI 32
        MOV L,A
        MVI H,0
        LXI D,UIFONTINDEX
        DAD D
        MOV L,M
        MVI H,0
        DAD H
        DAD H
        DAD H
        LXI D,UIFONT
        DAD D
        RET
; A=ASCII 32..90. S=1 throughout: pink ink on black, B2 remains arena data.
UI_CHAR:
        CALL UI_FONTADDR
        XCHG
        MOV A,B
        ADI 80h
        MOV H,A
        MOV A,C
        CMA
        MOV L,A
        MVI C,8
UICHROW:
        LDAX D
        MOV B,A
        MVI M,255
        PUSH H
        MOV A,H
        ADI 40h
        MOV H,A
        MOV M,B
        MOV A,H
        ADI 20h
        MOV H,A
        MOV M,B
        POP H
        INX D
        DCR L
        DCR C
        JNZ UICHROW
        JMP UI_CAPTURE
; Record only columns actually overwritten by the final game rectangle.
UI_DAMAGEHUD:
        LDA COMPBOTTOM
        CPI 248
        RC
        MVI A,1
        STA UIHUDDIRTY
        LDA COMPLEFT
        MOV L,A
        MVI H,((UIHUDCOLS >> 8) & 255)
        LDA COMPRIGHT
        SUB L
        INR A
        MOV B,A
        MVI A,1
UIHUDMARK:
        MOV M,A
        INR L
        DCR B
        JNZ UIHUDMARK
        RET
; Repaint scores only when changed or a dirty rectangle touched the HUD.
UI_HUD:
        XRA A
        STA UIPLAYER
UIHUD1: XRA A
        STA UIHUDFORCE
        LDA UIPLAYER
        INR A
        STA HUCODE
        LDA UIPLAYER
        ADD A
        ADD A
        MOV E,A
        MVI D,0
        LXI H,SCORES
        DAD D
        PUSH H
        LXI H,UICACHE
        DAD D
        XCHG
        POP H
        PUSH H
        PUSH D
        MVI C,4
UIHUDCMP:
        MOV B,M
        LDAX D
        CMP B
        JNZ UIHUDDIFF
        INX H
        INX D
        DCR C
        JNZ UIHUDCMP
        POP D
        POP H
        LDA UIHUDDIRTY
        ORA A
        JZ UIHUDNEXT
        JMP UIHUDCACHED
UIHUDDIFF:
        POP D
        POP H
UIHUDCHANGE:
        MVI A,1
        STA UIHUDFORCE
        PUSH H
        MVI C,4
UIHUDCOPY:
        MOV A,M
        STAX D
        INX H
        INX D
        DCR C
        JNZ UIHUDCOPY
        POP H
        INX H
        INX H
        INX H
        ; Unsigned 32-bit modulo 100, bounded to exactly 32 bit steps.
        ; B is remainder 0..99; consume the count most-significant byte first.
        MVI B,0
        MVI D,4
UIHBYTE:
        MOV E,M
        MVI C,8
UIHBIT:
        MOV A,E
        RAL
        MOV E,A
        MOV A,B
        RAL
        CPI 100
        JC UIHREM
        SUI 100
UIHREM:
        MOV B,A
        DCR C
        JNZ UIHBIT
        DCX H
        DCR D
        JNZ UIHBYTE
        MOV L,B
UIHDIGITS:
        MVI D,0
        MOV A,L
UIHTENS:CPI 10
        JC UIHONES
        SUI 10
        INR D
        JMP UIHTENS
UIHONES:ADI '0'
        STA UITEMP
        MOV A,D
        ADI '0'
        PUSH PSW
        LDA UIPLAYER
        ADD A
        MOV L,A
        MVI H,0
        LXI D,UIHUDDIGITS
        DAD D
        POP PSW
        MOV M,A
        INX H
        LDA UITEMP
        MOV M,A
        DCX H
        MOV A,M
        JMP UIHDRAW
UIHUDCACHED:
        LDA UIPLAYER
        ADD A
        MOV L,A
        MVI H,0
        LXI D,UIHUDDIGITS
        DAD D
        MOV A,M
        PUSH PSW
        INX H
        MOV A,M
        STA UITEMP
        POP PSW
UIHDRAW:
        PUSH PSW
        LDA UIPLAYER
        MOV E,A
        MVI D,0
        LXI H,UISCOREX
        DAD D
        MOV B,M
        POP PSW
        PUSH B
        CALL UI_SMALL
        POP B
        MOV A,B
        ADI 6
        MOV B,A
        LDA UITEMP
        CALL UI_SMALL
        LDA UIPLAYER
        ADD A
        MOV L,A
        MVI H,0
        LXI D,UINAMES
        DAD D
        MOV E,M
        INX H
        MOV D,M
        PUSH D
        LDA UIPLAYER
        MOV E,A
        MVI D,0
        LXI H,UINAMEX
        DAD D
        MOV B,M
        POP H
        CALL UI_SSTRING
UIHUDNEXT:
        LDA UIPLAYER
        INR A
        STA UIPLAYER
        MOV B,A
        LDA PLAYERCOUNT
        CMP B
        JNZ UIHUD1
        LDA UIHUDDIRTY
        ORA A
        RZ
        XRA A
        STA UIHUDDIRTY
        LXI H,UIHUDCOLS
        MVI B,32
UIHUDCLEARCOL:
        MOV M,A
        INX H
        DCR B
        JNZ UIHUDCLEARCOL
        RET
; Bottom HUD uses six-pixel cells for the three remaining names and scores.
; Keep the established locations; the former fourth-player area is background.
UINAMEX: .db 2,68,140
UISCOREX: .db 32,104,170
HUFONT EQU 7390h
HUDST EQU 7392h
HUMASK EQU 7395h
HUPIX EQU 7397h
HUROWS EQU 7399h
HUCODE EQU 739Ah ; 1=DOTT, 2=JIFFY, 3=FIZZ under S=1
UI_SSTRING:
        MOV A,M
        ORA A
        RZ
        PUSH H
        PUSH B
        CALL UI_SMALL
        POP B
        POP H
        MOV A,B
        ADI 6
        MOV B,A
        INX H
        JMP UI_SSTRING
; HUD-only ASCII, even pixel X in B. Replace a six-pixel cell at Y=248.
; Used glyphs and all four even shifts are prepared by the asset generator.
UI_SMALL:
        PUSH PSW
        LDA UIHUDFORCE
        ORA A
        JNZ HU_DRAWCELL
        MOV A,B
        RRC
        RRC
        RRC
        ANI 31
        MOV L,A
        MVI H,((UIHUDCOLS >> 8) & 255)
        MOV A,M
        ORA A
        JNZ HU_DRAWCELL
        MOV A,B
        ANI 7
        CPI 3
        JC HU_SKIPCELL
        INR L
        MOV A,M
        ORA A
        JNZ HU_DRAWCELL
HU_SKIPCELL:
        POP PSW
        RET
HU_DRAWCELL:
        POP PSW
        SUI 32
        MOV L,A
        MVI H,0
        LXI D,UIHUDFONTINDEX
        DAD D
        MOV L,M
        MVI H,0
        DAD H
        DAD H
        DAD H
        DAD H
        DAD H
        DAD H
        MOV A,B
        ANI 6
        RLC
        RLC
        RLC
        MOV E,A
        MVI D,0
        DAD D
        LXI D,UIHUDFONT
        DAD D
        SHLD HUFONT
        MOV A,B
        ANI 6
        MOV L,A
        MVI H,0
        LXI D,HU_CELLMASKS
        DAD D
        MOV E,M
        INX H
        MOV D,M
        XCHG
        SHLD HUMASK
        MOV A,B
        RRC
        RRC
        RRC
        ANI 31
        ADI 80h
        MOV H,A
        MVI L,7
        SHLD HUDST
        MVI A,8
        STA HUROWS
HU_ROW:
        LHLD HUFONT
        MOV E,M
        INX H
        MOV D,M
        INX H
        SHLD HUFONT
        XCHG
        SHLD HUPIX
        LHLD HUDST
        LDA HUMASK+1
        ANA M
        MOV B,A
        LDA HUPIX+1
        ORA B
        MOV M,A
        INR H
        LDA HUMASK
        ANA M
        MOV B,A
        LDA HUPIX
        ORA B
        MOV M,A
        ; The arena's bottom eight rows use soil indices 2/6. Restore
        ; B1:B0=10 inside the cell; B2 already holds the soil texture.
        LHLD HUDST
        MOV A,H
        ADI 40h
        MOV H,A
        LDA HUMASK+1
        CMA
        ORA M
        MOV M,A
        INR H
        LDA HUMASK
        CMA
        ORA M
        MOV M,A
        MOV A,H
        ADI 31
        MOV H,A
        LDA HUMASK+1
        ANA M
        MOV M,A
        INR H
        LDA HUMASK
        ANA M
        MOV M,A
        LDA HUCODE
        CPI 2
        JZ HU_CODEDONE
        DCR H
        LDA HUPIX+1
        ORA M
        MOV M,A
        INR H
        LDA HUPIX
        ORA M
        MOV M,A
        LDA HUCODE
        CPI 1
        JNZ HU_CODEDONE
        LHLD HUDST
        MOV A,H
        ADI 40h
        MOV H,A
        LDA HUPIX+1
        CMA
        ANA M
        MOV M,A
        INR H
        LDA HUPIX
        CMA
        ANA M
        MOV M,A
HU_CODEDONE:
        LHLD HUDST
        DCR L
        SHLD HUDST
        LDA HUROWS
        DCR A
        STA HUROWS
        JNZ HU_ROW
        JMP UI_CAPTURE
HU_CELLMASKS:
        .dw 03FFh,0C0FFh,0F03Fh,0FC0Fh
UINAMES: .dw UIDOTT,UIJIFFY,UIFIZZ
UIDOTT: .db 68,79,84,84,0
UIJIFFY: .db 74,73,70,70,89,0
UIFIZZ: .db 70,73,90,90,0
UITITLE: .db 74,85,77,80,32,78,32,66,85,77,80,0
UIPLAYERS: .db 80,76,65,89,69,82,83,32,50,32,51,58,32,32,32,0
UILAYOUT: .db 76,65,89,79,85,84,58,32,32,32,32,0
UIPC: .db 80,67,32,32,32,32,0
UIVECTOR: .db 86,69,67,84,79,82,0
UIHELP1: .db 84,65,66,58,32,76,65,89,79,85,84,0
UIHELP2: .db 69,78,84,69,82,58,32,83,84,65,82,84,0
UIHELP3: .db 69,83,67,58,32,82,69,83,85,76,84,83,0
UIFONTINDEX:
        .incbin "build/ui-font-index.bin"
UIFONT:
        .incbin "build/ui-font.bin"
UIHUDFONTINDEX:
        .incbin "build/ui-hud-font-index.bin"
UIHUDFONT:
        .incbin "build/ui-hud-font.bin"
        .include "results.asm"

