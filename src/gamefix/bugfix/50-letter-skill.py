"""The third coming-of-age letter names the skill of the job she really did.

`88:D9A2` picks the words of the letter by her job (X): employer, skill, lesson, role. For the third letter the skill
is read with `LDA $C82385` (AF, no index) instead of `LDA $C82385,X` (BF), so it was always the table's first entry,
"church service", whatever she worked as."""

from _layout import snes_to_rom

AT = 0x88DA13
ORIGINAL = bytes.fromhex('AF8523C8')  # LDA $C82385


def apply(rom: bytearray) -> None:
    o = snes_to_rom(AT)
    if rom[o:o + 4] != ORIGINAL:
        raise SystemExit(f'${AT:06X} is not LDA $C82385')
    rom[o] = 0xBF  # LDA long,X
    print('  bugfix: the third letter names the skill of her own job')
