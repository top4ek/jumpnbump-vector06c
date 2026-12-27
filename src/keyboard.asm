; Raw keyboard snapshot. DI caller; preserves display state after PPI mode change.
; Active-high rows at KEYROWS. B,C,D,H,L,A clobbered. Border=0, scroll=255.
SCANKEYS:
        MVI A,8Ah
        OUT 0
        LXI H,KEYROWS
        MVI D,0FEh
        MVI C,8
SK1:    MOV A,D
        OUT 3
        IN 2
        CMA
        MOV M,A
        INX H
        MOV A,D
        RLC
        MOV D,A
        DCR C
        JNZ SK1
        MVI A,88h
        OUT 0
        MVI A,0FFh
        OUT 3
        XRA A
        OUT 2
        RET
