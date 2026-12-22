"""The `E1` wait and the native that keeps English lines from hanging it.

`E1` (wait for the scene's animation) zeroes $7E:A00F when it starts and then waits for an animation to raise it. The
Japanese line before it is short enough that the animation always ends after `E1` has started. An English line takes
longer to type, so the animation can finish first and `E1` waits forever (the day-result scenes hung).

`clear_wait` is a native (`DD <address>`, returns with RTL to $87:97CF) that 20-text.py puts at the start of an English
line of a message that goes on to an `E1`: the first one since the last `E1` zeroes $7E:A00F and sets $7F:F060, the
others do nothing (a "Day 2." line before the day's result line: zeroing at the second line lost the animation's pulse
given during the first, and the chores scene hung). `e1_start` replaces `E1`'s first six bytes
(`STZ $A00F / INC $9FF3`): with $7F:F060 set it clears that flag instead of zeroing $A00F, so a rise that happened
while the English was typing still counts. Any other `E1` behaves as before."""

from asm65816 import assemble
import _layout

from _layout import E1_HOOK_CODE, NATIVE_CLEAR_WAIT, NATIVE_FIT, ROW_FILL_CODE, ROW_PAD_CODE, put, snes_to_rom

E1_START = 0x878FD8
E1_START_ORIGINAL = bytes.fromhex('9C0FA0EEF39F')  # STZ $A00F / INC $9FF3

CLEAR_WAIT = '''
clear_wait:
        PHP
        REP #$20
        LDA $7FF060         ; only the message's first English line clears: a pulse the animation gives while a later
        BNE cw_done         ; line types (or while the first one does) must still count
        STA $7EA00F
        INC A
        STA $7FF060
cw_done:
        PLP
        RTL
'''

E1_START_CODE = '''
e1_start:
        PHP
        REP #$20
        LDA $7FF060
        BEQ e1_zero
        LDA #$0000
        STA $7FF060
        BRA e1_next
e1_zero:
        LDA #$0000
        STA $7EA00F
e1_next:
        LDA $7E9FF3
        INC A
        STA $7E9FF3
        PLP
        RTL
'''

FIT = '''
fit:                        ; DD fit <px> <fallback>: the script pointer is at <px>
        PHP
        REP #$30
        STZ $6C
        LDA $7E9FF1
        AND #$00FF
        STA $6E
        LDA $7E9FEF
        TAY
        LDA $7E9FC5
        TAX
        LDA $7E9F7D,X
        AND #$0040
        BEQ fit_w16
        LDA $7E9FA1,X       ; room left on the line: (characters a line - column) * 12 px; a full line (column at
        SEC                 ; the limit) is a fresh one: the game wraps before the next character
        SBC $7E9FD1,X
        BEQ fit_full
        BPL fit_room
fit_full:
        LDA $7E9FA1,X
fit_room:
        ASL A
        ASL A
        STA $7FF070
        ASL A
        CLC
        ADC $7FF070
        STA $7FF070
fit_px: LDA [$6C],Y         ; the English's width in px
        AND #$00FF
        CMP $7FF070
        BEQ fit_yes
        BCS fit_no
fit_yes:
        TYA
        CLC
        ADC #$0004
        STA $7E9FEF         ; skip <px> <fallback>: the English follows
        PLP
        RTL
fit_w16:                    ; a 16 px window counts its line in columns of 8 px
        LDA $7E9FA1,X
        SEC
        SBC $7E9FD1,X
        BEQ fit_no
        BMI fit_no
        ASL A
        ASL A
        ASL A
        STA $7FF070
        BRA fit_px
fit_no:
        INY
        LDA [$6C],Y         ; the fallback: a copy of the Japanese
        STA $7E9FEF
        INY
        INY
        LDA [$6C],Y
        AND #$00FF
        STA $7E9FF1
        PLP
        RTL
'''

# The ending's stats page fills each row with blanks: $88:C3B9 looks up (columns a row - column) in the word table
# C8:6D9A, one word per two columns, and jumps to that many blanks. Japanese text is always two columns wide; an English
# label can end on an odd column, and half of one word and half of the next is an address in the bank's code.
ROW_PAD = 0x88C3B9
ROW_PAD_ORIGINAL = bytes.fromhex('E220A9DF8D33A6A9C88D36A6C220AFC59F7EAABFA19F7E38FFD19F7EAABF9A6DC8')
ROW_PAD_SCRIPT = 0x7FF080  # the little script it runs: [01 08: an 8 px blank] DF <blanks>, C8
ROW_PAD_MAX = 38  # the table's last entry (20 words)
ROW_PAD_NEW = f'''
row_pad:
        PHP
        REP #$30
        LDA $7E9FC5
        TAX
        LDA $7E9FA1,X
        SEC
        SBC $7E9FD1,X
        BPL rp_some
        LDA #$0000          ; past the end of the row already: nothing to fill
rp_some:
        CMP #{ROW_PAD_MAX + 2}
        BCC rp_ok
        LDA #{ROW_PAD_MAX}
rp_ok:
        PHA
        AND #$FFFE
        TAX
        LDA $C86D9A,X
        STA $7FF083
        SEP #$20
        .M8
        LDA #$01
        STA $7FF080
        LDA #$08
        STA $7FF081
        LDA #$DF
        STA $7FF082
        LDA #$C8
        STA $7FF085
        REP #$20
        .M16
        JSL $878F42         ; the caller's place, to come back to
        PLA
        AND #$0001          ; an odd column: the 8 px blank first
        EOR #$0001
        ASL A
        CLC
        ADC #{ROW_PAD_SCRIPT & 0xFFFF}
        STA $7E9FEF
        LDA #$007F
        STA $7E9FF1
        PLP
        RTL
'''

# An item list has no new line between its rows: a name must take its row to the very end, and the next one starts a
# fresh row. The same names are drawn in the shops' lists (7 cells) and the equipment list (6), so the blanks are
# measured when they are drawn, from the pen the last letter left: to one column past the line, the last blank being
# the only one that crosses it (a letter past the limit starts a new line first).
ROW_FILL = f'''
row_fill:
        PHP
        REP #$30
        JSL $878F42         ; the caller's place, to come back to
        LDA $7E9FC5
        TAX
        LDA $7E9FA1,X       ; characters a line * 12 px, + the margin
        ASL A
        ASL A
        STA $7FF0C0
        ASL A
        CLC
        ADC $7FF0C0
        CLC
        ADC #$0002
        SEC
        SBC $7FF000         ; - the pen
        BPL rf_some
        LDA #$0000
rf_some:
        LDX #$0000
rf_next:
        CMP #$000B
        BCC rf_last
        PHA
        LDA #$0801          ; 01 08: a tile column each, so that every one is redrawn (a scrolled row held other letters)
        STA $7FF090,X
        PLA
        SEC
        SBC #$0008
        INX
        INX
        BRA rf_next
rf_last:
        CMP #$0000
        BEQ rf_end
        XBA
        ORA #$0001
        STA $7FF090,X
        INX
        INX
rf_end: LDA #$00FC
        STA $7FF090,X
        LDA #$F090
        STA $7E9FEF
        LDA #$007F
        STA $7E9FF1
        PLP
        RTL
'''


def apply(rom: bytearray) -> None:
    code, _ = assemble(ROW_FILL_CODE, ROW_FILL)
    put(rom, ROW_FILL_CODE, code)
    off = snes_to_rom(ROW_PAD)
    if rom[off:off + len(ROW_PAD_ORIGINAL)] != ROW_PAD_ORIGINAL:
        raise SystemExit(f'${ROW_PAD:06X} is not the stats page\'s row fill')
    code, labels = assemble(ROW_PAD_CODE, ROW_PAD_NEW)
    put(rom, ROW_PAD_CODE, code)
    rom[off:off + 4] = bytes([0x5C]) + labels['row_pad'].to_bytes(3, 'little')
    code, labels = assemble(NATIVE_FIT, FIT)
    put(rom, NATIVE_FIT, code)
    _layout.FIT_NO = labels['fit_no']  # 20-text.py writes it to build/fit-gates.json for the drive's fallback log
    code, _ = assemble(NATIVE_CLEAR_WAIT, CLEAR_WAIT)
    put(rom, NATIVE_CLEAR_WAIT, code)
    code, labels = assemble(E1_HOOK_CODE, E1_START_CODE)
    put(rom, E1_HOOK_CODE, code)
    off = snes_to_rom(E1_START)
    if rom[off:off + 6] != E1_START_ORIGINAL:
        raise SystemExit(f'${E1_START:06X} is not the expected STZ $A00F / INC $9FF3')
    rom[off:off + 6] = bytes([0x22]) + labels['e1_start'].to_bytes(3, 'little') + b'\xEA\xEA'
