"""A date with its ordinal suffix: "the 21st", "the 3rd", "the 12th".

The script prints a number with `DD 69 89 88 <addr24>`: the native at 88:8969 turns the word at <addr24> into up to two
digit codes in the buffer at $7E:A027 and starts that buffer as a one-line sub-script (FC ends it). `ordinal` is the same
native plus the suffix: it lets 88:8969 build the buffer, then writes two letters over the FC and puts the FC after
them. The letters are name-grid codes, which the VWF draws as ASCII like the digits ($7E:A028-A030, 15-vwf.py `name_map`).
A sentence uses it by giving its `subst` `DD <ORDINAL_NATIVE> <addr24>` in place of `DD 69 89 88 <addr24>`."""

import importlib.util
from pathlib import Path

from asm65816 import assemble

from _layout import ORDINAL_NATIVE, put

DIGIT_1 = 0x5D  # the code of the digit 1 ($C7:03B2: 5C-65 are 0-9)

SOURCE = '''
ordinal:
        JSL $888969         ; the number into $7E:A027 (consumes the address)
        PHP
        SEP #$20
        .m8
        REP #$10
        .x16
        LDX #$0000
find:   LDA $7EA027,X
        CMP #$FC
        BEQ found
        INX
        CPX #$0007
        BCC find
        PLP
        RTL
found:  CPX #$0000
        BEQ done
        CPX #$0003
        BCS done
        CPX #$0002
        BNE one
        LDA $7EA025,X       ; the tens digit: 11, 12 and 13 take th
        CMP #${one:02X}
        BEQ th
one:    LDA $7EA026,X       ; the last digit
        CMP #${one:02X}
        BEQ st
        CMP #${two:02X}
        BEQ nd
        CMP #${three:02X}
        BEQ rd
th:     LDA #${t:02X}
        STA $7EA027,X
        LDA #${h:02X}
        BRA put2
st:     LDA #${s:02X}
        STA $7EA027,X
        LDA #${t:02X}
        BRA put2
nd:     LDA #${n:02X}
        STA $7EA027,X
        LDA #${d:02X}
        BRA put2
rd:     LDA #${r:02X}
        STA $7EA027,X
        LDA #${d:02X}
put2:   STA $7EA028,X
        LDA #$FC
        STA $7EA029,X
        LDA #$00
        STA $7EA02A,X
done:   PLP
        RTL
'''


def apply(rom: bytearray) -> None:
    spec = importlib.util.spec_from_file_location('vwf', Path(__file__).with_name('15-vwf.py'))
    vwf = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(vwf)
    code = dict(zip(vwf.GRID_LETTERS, vwf.GRID_CODES))
    src = SOURCE
    for k, v in {'one': DIGIT_1, 'two': DIGIT_1 + 1, 'three': DIGIT_1 + 2, **{c: code[c] for c in 'stndrh'}}.items():
        src = src.replace('${%s:02X}' % k, '$%02X' % v)
    out, _ = assemble(ORDINAL_NATIVE, src)
    put(rom, ORDINAL_NATIVE, out)
    print(f'  ordinal native: {len(out)} bytes at ${ORDINAL_NATIVE:06X}')
