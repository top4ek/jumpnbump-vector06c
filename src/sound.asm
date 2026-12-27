; VI53/8253 channel0: control08h, countLSB/MSB0Bh (inverted A0/A1).
; Hardware sums all three outputs. Mode0 without count load stops oscillation.
; Mainline only writes one pending byte; the IRQ owns all sequencer state.
SOUND_PENDING EQU 29360
SOUND_PTR EQU 29361
SOUND_LEFT EQU 29363
SFX_JUMP EQU 1
SFX_WATER EQU 2
SFX_SPRING EQU 3
SFX_STOMP EQU 4
.macro SOUND_REQUEST(effect)
        MVI A,effect
        STA SOUND_PENDING
.endmacro
; Call at startup and when leaving/restarting gameplay, while IRQs are disabled.
; Only A is clobbered. Clears pending events as well as the playing effect.
SOUND_SILENCE:
        XRA A
        STA SOUND_PENDING
        STA SOUND_LEFT
        STA SOUND_PTR
        STA SOUND_PTR+1
        MVI A,48
        OUT 8
        MVI A,112
        OUT 8
        MVI A,176
        OUT 8
        RET
; One invocation per hardware frame. All registers are protected by caller IRQ.
; Newest pending event replaces the current tone on the next frame.
SOUND_TICK:
        LDA SOUND_PENDING
        ORA A
        JZ SOUND_CONTINUE
        MOV B,A
        XRA A
        STA SOUND_PENDING
        MOV A,B
        CPI 5
        JNC SOUND_SILENCE
        DCR A
        ADD A
        MOV E,A
        MVI D,0
        LXI H,SOUND_EFFECTS
        DAD D
        MOV E,M
        INX H
        MOV D,M
        XCHG
        SHLD SOUND_PTR
        JMP SOUND_NEXT
SOUND_CONTINUE:
        LDA SOUND_LEFT
        ORA A
        RZ
        DCR A
        STA SOUND_LEFT
        RNZ
SOUND_NEXT:
        LHLD SOUND_PTR
        MOV A,M
        ORA A
        JZ SOUND_SILENCE
        STA SOUND_LEFT
        INX H
        MOV E,M
        INX H
        MOV D,M
        INX H
        SHLD SOUND_PTR
        MVI A,54
        OUT 8
        MOV A,E
        OUT 11
        MOV A,D
        OUT 11
        RET
; Each triple is (hardware frames, divisorLSB, divisorMSB); zero ends effect.
; 1.5MHz timer clock, mode3 square wave. Original effects were PCM samples;
; these short distinct pitch envelopes are an intentional VI53 adaptation.
SOUND_EFFECTS:
        .dw SOUND_JUMP,SOUND_WATER,SOUND_SPRING,SOUND_STOMP
SOUND_JUMP:
        .db 2,196,9, 2,130,7, 2,220,5, 0 ; 600 -> 780 -> 1000Hz,6frames
SOUND_WATER:
        .db 2,136,19, 2,250,10, 2,196,9, 0 ; 300 -> 534 -> 600Hz,6frames
SOUND_SPRING:
        .db 2,136,19, 2,184,11, 2,220,5, 2,232,3, 0 ; 300 ->500 ->1000 ->1500Hz,8frames
SOUND_STOMP:
        .db 2,184,11, 2,112,23, 2,32,46, 0 ; 500 ->250 ->127Hz,6frames
