"""Cut content: at the start of a birthday month, Raphael or the daughter announces it.

The original holds three finished scenes that nothing calls (82:A631, A77C, AAF8): Raphael announcing her birthday
(C1:431C), her announcing her father's and promising a cake (C1:46C2), and the two of them announcing a joint party
(C1:5F03). The parties themselves do happen (81:89FB). `81:8309` opens each month: it draws the room with the new date, then
runs one task after another; the task at 81:83A8 (82:9A99) now starts with `news`, which plays the scene that fits and goes on to
82:9A99. The dead routines fade the screen out at their end, so the scripts are started here without them, as 82:A60B does.

Her birthday is month $94E6 / day $94E2, his $94E8 / $94E4; the new month is $740C. His is celebrated only while $985A
(her affection) is 60 or more, and jointly when the dates are the same: the same tests as the parties'. No news in the
month the ending starts ($0D66 = 2) or while she is away from home ($9884).
"""

from asm65816 import assemble
from _layout import BIRTHDAY_NEWS_CODE, put, snes_to_rom

QUEUE = 0x8183A9
QUEUE_ORIGINAL = bytes.fromhex('A9999AA08200')  # LDA #$9A99 / LDY #$0082 (then JSL $88A32A: run that task, come back)


def scene(name: str, script: int) -> str:
    return f"""
{name}: JSL $828DAC
        LDA #${script & 0xFFFF:04X}
        STA $7E9FEF
        LDA #${script >> 16:04X}
        STA $7E9FF1
        PHX
        LDA #$8205          ; run the script
        LDY #$0087
        JSL $88A32A
        JSL $828DAC
        JSL $8082D5         ; task done
        RTL
"""


def call(name: str, labels: dict) -> str:
    at = labels.get(name, 0xDB0000)
    return f"""
        PHX
        LDA #${at & 0xFFFF:04X}
        LDY #${at >> 16:04X}
        JSL $88A32A
"""


def source(labels: dict) -> str:
    return f"""
news:   LDA $7E0D66
        CMP #$0002
        BEQ n_out
        LDA $7E9884
        BNE n_out
        LDA $7E740C
        CMP $7E94E6
        BNE n_his
        CMP $7E94E8
        BNE n_hers
        LDA $7E94E2
        CMP $7E94E4
        BNE n_hers
        LDA $7E985A
        CMP #$003C
        BCC n_hers
{call('joint', labels)}
        BRA n_out
n_hers:
{call('hers', labels)}
n_his:  LDA $7E740C
        CMP $7E94E8
        BNE n_out
        LDA $7E985A
        CMP #$003C
        BCC n_out
{call('his', labels)}
n_out:  JML $829A99
{scene('hers', 0xC1431C)}
{scene('his', 0xC146C2)}
{scene('joint', 0xC15F03)}
"""


def apply(rom: bytearray) -> None:
    o = snes_to_rom(QUEUE)
    if rom[o:o + 6] != QUEUE_ORIGINAL:
        raise SystemExit(f'${QUEUE:06X} is not LDA #$9A99 / LDY #$0082')
    _, labels = assemble(BIRTHDAY_NEWS_CODE, source({}))
    code, labels = assemble(BIRTHDAY_NEWS_CODE, source(labels))
    put(rom, BIRTHDAY_NEWS_CODE, code)
    at = labels['news']
    rom[o:o + 6] = bytes([0xA9, at & 0xFF, at >> 8 & 0xFF, 0xA0, at >> 16, 0])
    print(f'  questing: birthday announcements restored ({len(code)} bytes at ${BIRTHDAY_NEWS_CODE:06X})')
