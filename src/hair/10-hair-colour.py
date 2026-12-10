"""Melody's hair as in her later games (Go! Go! Princess, Princess Maker 3): lavender, a white sheen, a navy-violet
underlayer, instead of magenta. Her eyes stay brown.

Her room sprite (one head per age 10-17, each with two or three body variants, and 8 face changes per age) and her 24 dialogue
portraits share one palette layout: 7 outline and underlayer, 8/13/12 hair light/mid/dark. _remap.py first moves the
brows, irises and sheen off those entries, then the entries change. Everything goes back into its own place in the
ROM, or into spare space no build uses, so the patch works on top of any build.
"""

import struct
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / 'tools' / 'gfx'), str(REPO / 'src' / 'hair')]
from _remap import px_to_tiles, remap, remap_small, tiles_to_px  # noqa: E402
from lz import compress, decompress, decompress2, decompress3  # noqa: E402

ASSETS = 0x090000  # C9:0000, 24-bit pointers
# per age: the heads (16 x 16 tile sheets), the face changes (8 of 4 x 4 tiles), the sheet tile the changes go over, the irises' first row below it
AGES = [
    ((0x024, 0x027), 0x02D, 0x76, 9),
    ((0x06C, 0x06F), 0x075, 0x76, 7),
    ((0x0B4, 0x0B7), 0x0BD, 0x66, 12),
    ((0x0FC, 0x0FF), 0x105, 0x56, 15),
    ((0x144, 0x147), 0x14D, 0x56, 11),
    ((0x1A4, 0x1A7, 0x1AA), 0x1B0, 0x46, 15),
    ((0x207, 0x20A, 0x20D), 0x213, 0x45, 8),
    ((0x26A, 0x26D, 0x270), 0x276, 0x36, 13),
]
ROOM_PALETTE = 0x1A1C5
PORTRAITS = [0x13B247 + n * 0x4A2 for n in range(16)] + [0x140000 + n * 0x4A2 for n in range(8)]  # palette, 06 06, 36 tiles
SPARE, SPARE_END = 0x1B8000, 0x1C0000  # $DB:8000-FFFF, zero in the base game and in every build of this repo
CLOSED = {2, 11, 14, 19, 23}  # portraits with closed eyes: no iris. 0-11 are the younger face, 12-23 the older
OLD = {9: 0x1058, 10: 0x1050, 12: 0x206C, 13: 0x3492}


def bgr(r: int, g: int, b: int) -> int:
    return r >> 3 | g >> 3 << 5 | b >> 3 << 10


NEW = {7: bgr(52, 38, 62), 8: bgr(192, 168, 212), 12: bgr(112, 96, 144), 13: bgr(156, 132, 184)}


# The small sprites (status screen, jobs, classes, festival, endings): entries 5-7 of each palette are her hair, dark to light
SMALL_OLD = struct.pack('<3H', 0x20AD, 0x30B2, 0x5519)
SMALL_NEW = struct.pack('<3H', bgr(80, 64, 112), bgr(136, 112, 168), bgr(200, 176, 220))
# The School and Talk icons of the main screen: entries 11 and 12 of palette row 6 (two copies in the ROM) are her hair
ICON_PALETTES = [0x1A185, 0x1C000]
ICON_HAIR = {11: (0x799E, bgr(200, 176, 220)), 12: (0x4153, bgr(136, 112, 168))}
# The calendar's Free Time icon (the first 16 x 16 of its sheet) draws her hair red and brown (entries 8, 5) and her
# dress in 11 and 12, which are lavender here: the hair takes those and the dress goes rose. Red below row 8 is her brooch.
FREE_TIME_SHEET = 0x21
SMALL_SHEETS = [0x5DC, 0x5E8, 0x600, 0x618, 0x639, 0x657, 0x678, 0x690, 0x6A8, 0x6B7, 0x6C3, 0x6E7, 0x702, 0x729, 0x74A, 0x783, 0x798,
                0x7AD, 0x7C5, 0x7DA, 0x80D, 0x82E, 0xAC8, 0xB04, 0xB0A]
NO_RIBBON = {0x6C3, 0x729}  # the dancer and the bunny girl
SMALL_COUNT = 29


def recolour(rom: bytearray, at: int) -> None:
    if any(struct.unpack_from('<H', rom, at + 2 * k)[0] != v for k, v in OLD.items()):
        raise SystemExit(f"${at:06X} is not Melody's palette")
    for k, v in NEW.items():
        struct.pack_into('<H', rom, at + 2 * k, v)


def load(rom: bytearray, index: int) -> tuple[int, int, bytes]:
    """(file offset, packed size, data) of an asset."""
    at = int.from_bytes(rom[ASSETS + index:ASSETS + index + 3], 'little') - 0xC00000
    if rom[at] == 0xA4:
        data, used = decompress(rom, at + 1)
        return at, used + 1, data
    if rom[at] == 0xA0:
        size = int.from_bytes(rom[at + 1:at + 3], 'little')
        return at, size + 3, bytes(rom[at + 3:at + 3 + size])
    if rom[at] == 0xA3:
        data, used = decompress3(rom, at + 1)
        return at, used + 1, data
    if rom[at] == 0xA2:
        data, end = decompress2(rom, at + 1)
        return at, end - at, data
    raise SystemExit(f'asset {index:03X}: format {rom[at]:02X}')


def first_spare(rom: bytearray) -> int:
    """The first free byte of the spare space, past what earlier modules stored (an asset may end in zeros: 16 bytes off)."""
    at = SPARE_END
    while at > SPARE and not rom[at - 1]:
        at -= 1
    return SPARE if at == SPARE else at + 16


def store(rom: bytearray, spare: list[int], index: int, at: int, room: int, data: bytes) -> None:
    packed = b'\xA4' + compress(data)
    if decompress(packed, 1)[0] != data:
        raise SystemExit(f'asset {index:03X}: compression mismatch')
    if len(packed) > room:  # repoint it to the spare space
        at, spare[0] = spare[0], spare[0] + len(packed)
        if spare[0] > SPARE_END or any(rom[at:spare[0]]):
            raise SystemExit(f'asset {index:03X}: no spare space')
        rom[ASSETS + index:ASSETS + index + 3] = (at + 0xC00000).to_bytes(3, 'little')
    rom[at:at + len(packed)] = packed


def apply(rom: bytearray) -> None:
    spare = [SPARE]
    for heads, faces, tile, eyes in AGES:
        fx, fy = tile % 16 * 8, tile // 16 * 8
        where = (fx + 15, fy + 16), fy + eyes, fy + 34
        sheets = {}
        for index in heads:
            at, room, data = load(rom, index)
            sheets[index] = tiles_to_px(data, 16)
            store(rom, spare, index, at, room, px_to_tiles(remap(sheets[index], *where)))
        at, room, data = load(rom, faces)
        out = b''
        for n in range(8):  # each face change is judged on the head it goes over
            px = [row[:] for row in sheets[heads[0]]]
            for y, row in enumerate(tiles_to_px(data[n * 512:n * 512 + 512], 4)):
                px[fy + y][fx:fx + 32] = row
            out += px_to_tiles([row[fx:fx + 32] for row in remap(px, *where)[fy:fy + 32]])
        store(rom, spare, faces, at, room, out)
    for index in SMALL_SHEETS:
        at, room, data = load(rom, index)
        px, changed = remap_small(tiles_to_px(data, 16), ribbon=index not in NO_RIBBON)
        if not changed:
            raise SystemExit(f'asset {index:03X}: no small sprites of hers')
        store(rom, spare, index, at, room, px_to_tiles(px))
    recolour(rom, ROOM_PALETTE)
    for n, at in enumerate(PORTRAITS):
        recolour(rom, at)
        if rom[at + 32:at + 34] != b'\x06\x06':
            raise SystemExit(f'${at:06X}: no portrait')
        px = tiles_to_px(rom[at + 34:at + 34 + 36 * 32], 6)
        rom[at + 34:at + 34 + 36 * 32] = px_to_tiles(remap(px, (23, 33), 48 if n in CLOSED else 27 if n < 12 else 23, 48))
    for at in ICON_PALETTES:
        for entry, (old, new) in ICON_HAIR.items():
            if struct.unpack_from('<H', rom, at + entry * 2)[0] != old:
                raise SystemExit(f'${at:06X}: entry {entry} is not the icons\' hair')
            struct.pack_into('<H', rom, at + entry * 2, new)
    at, room, data = load(rom, FREE_TIME_SHEET)
    px = tiles_to_px(data, 16)
    for y in range(16):
        for x in range(16):
            v = px[y][x]
            px[y][x] = {11: 4, 12: 8}.get(v, {8: 11, 5: 12}.get(v, v) if y <= 8 else v)
    store(rom, spare, FREE_TIME_SHEET, at, room, px_to_tiles(px))
    if rom.count(SMALL_OLD) != SMALL_COUNT:
        raise SystemExit(f'expected {SMALL_COUNT} small-sprite palettes, found {rom.count(SMALL_OLD)}')
    rom[:] = rom.replace(SMALL_OLD, SMALL_NEW)
    print(f'  {spare[0] - SPARE} bytes of spare space used')
