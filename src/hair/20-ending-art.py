"""Her hair in the ending paintings, in the colours of 10-hair-colour.py.

A painting (C9 $0A2F-$0A9E) is three palette rows (the first two are BG rows 2 and 3 on screen), a size (16 x 16 tiles), the
tilemap and its tiles. The first row draws her face and hair, nearly always with the same two or three purples. Those
entries change; pixels outside the hair that used them (eyes, clothes) move to the nearest other colour, and the hair's
highlights, drawn in skin tones, to the lavenders. OPTIONS holds what differs for single paintings.
"""

import importlib.util
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from _remap import px_to_tiles, regions, tiles_to_px  # noqa: E402

_spec = importlib.util.spec_from_file_location('hair_colour', HERE / '10-hair-colour.py')
hair_colour = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hair_colour)

DARK, MID, LIGHT, PALE = (72, 58, 100), (124, 104, 156), (176, 152, 202), (214, 198, 232)
PURPLES = {**dict.fromkeys((0x146C, 0x146A, 0x146B, 0x104D, 0x2069, 0x186F, 0x20CC), DARK),
           **dict.fromkeys((0x2C90, 0x2470, 0x2CB2, 0x306F, 0x28F1), MID), **dict.fromkeys((0x3974, 0x3995, 0x3954), LIGHT)}
RAMP = [(0, (30, 22, 40)), (60, DARK), (115, MID), (160, LIGHT), (235, (236, 228, 244)), (256, (255, 255, 255))]
PAINTINGS = [i for i in range(0xA2F, 0xAA1, 3) if i != 0xA9B]
# hair: entry -> colour, instead of PURPLES; head: box outside which nothing is hair; island: smallest hair region;
# sheen: box in which every skin tone is a highlight; own_row: (box of tiles that get a copy of the first row as the free
# second one, {entry: entry that keeps its old colour there}, the row above which those are used);
# move: (hair boxes, {entry to free: its stand-in}, {entry in the boxes: freed entry}), for hair that shares every colour with the robe
OPTIONS = {
    0xA2F: {'hair': {23: DARK, 22: MID, 21: LIGHT}, 'island': 3, 'own_row': ((40, 32, 96, 80), {22: 29, 23: 30, 21: 29}, 38)},
    0xA35: {'hair': {8: DARK, 7: LIGHT}, 'island': 1, 'move': ([(64, 28, 80, 36), (69, 36, 84, 52), (42, 43, 53, 53), (42, 29, 49, 39)], {7: 14, 8: 1}, {2: 7, 3: 8, 10: 7, 13: 8})},
    0xA3E: {'sheen': (36, 0, 92, 24)},
    0xA41: {'sheen': (38, 4, 78, 24)},
    0xA47: {'sheen': (62, 0, 106, 24)},
    0xA4A: {'hair': {23: DARK, 24: MID, 25: LIGHT}, 'island': 12, 'head': (36, 8, 88, 34), 'own_row': ((40, 8, 80, 40), {}, 0)},
    0xA59: {'head': (30, 8, 102, 92)},
    0xA71: {'hair': {2: DARK, 9: MID, 10: LIGHT}, 'island': 10, 'head': (44, 4, 100, 64)},
    0xA80: {'head': (44, 0, 128, 60)},
    0xA89: {'hair': {5: DARK, 9: MID, 10: LIGHT}, 'island': 10, 'head': (48, 14, 90, 56)},
    0xA8C: {'head': (36, 0, 100, 30), 'island': 1},
    0xA98: {'hair': {8: DARK, 7: MID, 6: LIGHT, 10: (196, 172, 216), 9: PALE}, 'island': 4},
    0xA9E: {'head': (40, 0, 90, 46), 'island': 6, 'sheen': (44, 0, 88, 22)},
}


def rgb(v: int) -> tuple:
    return tuple((v >> s & 31) * 255 // 31 for s in (0, 5, 10))


def luma(c: tuple) -> float:
    return c[0] * .3 + c[1] * .59 + c[2] * .11


def lavender(level: float) -> tuple:
    for (a, low), (b, high) in zip(RAMP, RAMP[1:]):
        if level < b:
            return tuple(x + (y - x) * (level - a) / (b - a) for x, y in zip(low, high))
    return RAMP[-1][1]


def nearest(colour: tuple, entries, palette: list) -> int:
    return min(entries, key=lambda j: sum((a - b) ** 2 for a, b in zip(palette[j], colour)))


def inside(x: int, y: int, box: tuple) -> bool:
    return box[0] <= x < box[2] and box[1] <= y < box[3]


def recolour(px: list, old: list, opt: dict) -> tuple[list, list]:
    """(picture, palette) with lavender hair; entries are 0-31, two rows."""
    purples = {rgb(v): c for v, c in PURPLES.items()}
    hair = opt.get('hair') or {j: purples[old[j]] for j in range(1, 16) if old[j] in purples}
    new = [hair.get(j, c) for j, c in enumerate(old)]
    out = [row[:] for row in px]
    everywhere = (0, 0, 128, 128)
    head, sheen = opt.get('head', everywhere), opt.get('sheen', (0, 0, 0, 0))

    def row_of(v: int) -> range:
        return range(v // 16 * 16 + 1, v // 16 * 16 + 16)

    for cells, _ in regions(px, set(hair), *everywhere):
        for x, y in cells:
            if len(cells) < opt.get('island', 30) or not inside(x, y, head):
                out[y][x] = nearest(old[px[y][x]], [j for j in row_of(px[y][x]) if j not in hair], old)
    warm = {j for j in range(1, 32) if j % 16 and j not in hair and old[j][0] > old[j][2] + 15 and luma(old[j]) > 70}
    for cells, border in regions(px, warm, *everywhere):
        closed = len(cells) <= 90 and sum(v in hair for v in border) * 10 >= len(border) * 6 and max(y for _, y in cells) < 75
        for x, y in cells:
            if closed and inside(x, y, head) or inside(x, y, sheen):
                out[y][x] = nearest(lavender(luma(old[px[y][x]])), row_of(px[y][x]), new)
    return out, new


def apply(rom: bytearray) -> None:
    spare = [hair_colour.first_spare(rom)]
    start = spare[0]
    for index in PAINTINGS:
        opt = OPTIONS.get(index, {})
        at, room, data = hair_colour.load(rom, index)
        if data[96:98] != b'\x10\x10':
            raise SystemExit(f'asset {index:03X} is not a painting')
        words = list(struct.unpack_from('<48H', data, 0))
        cells = list(struct.unpack_from('<256H', data, 98))
        chars = tiles_to_px(data[610:], 1)
        if 'own_row' in opt:
            box, keep, above = opt['own_row']
            words[16:32] = words[:16]
            for j, k in keep.items():
                if k != 29 or j == 22:
                    words[k] = words[j]
        old = [rgb(v) for v in words[:32]]
        px = [[0] * 128 for _ in range(128)]
        for n, cell in enumerate(cells):
            row = (cell >> 10 & 7) - 2
            if 'own_row' in opt and inside(n % 16 * 8, n // 16 * 8, box):
                row = 1
            for y in range(8):
                for x in range(8):
                    v = chars[(cell & 0x3FF) * 8 + (7 - y if cell & 0x8000 else y)][7 - x if cell & 0x4000 else x]
                    v += row * 16
                    if 'own_row' in opt and row and n // 16 * 8 + y < above:
                        v = keep.get(v, v)
                    px[n // 16 * 8 + y][n % 16 * 8 + x] = v
        if 'move' in opt:
            boxes, free, moved = opt['move']
            px = [[moved.get(v, free.get(v, v)) if any(inside(x, y, b) for b in boxes) else free.get(v, v) for x, v in enumerate(row)]
                  for y, row in enumerate(px)]
        if 'own_row' in opt and keep:  # the cloak's greys, whose entries now hold the hat's reds
            spares = [j for j in range(17, 32) if j not in keep and j not in keep.values()]
            greys = {k: nearest(rgb(words[k - 16]), spares, old) for k in keep.values()}
            px = [[greys.get(v, v) if y >= above else v for v in row] for y, row in enumerate(px)]
        px, new = recolour(px, old, opt)
        chars, seen, cells_out = [], {}, []
        for n, cell in enumerate(cells):
            tile = [px[n // 16 * 8 + y][n % 16 * 8:n % 16 * 8 + 8] for y in range(8)]
            raw = px_to_tiles([[v & 15 for v in r] for r in tile])
            if raw not in seen:
                seen[raw] = len(chars)
                chars.append(raw)
            cells_out.append(cell & 0x2000 | (tile[0][0] // 16 + 2) << 10 | seen[raw])
        if len(chars) > 256:
            raise SystemExit(f'painting {index:03X}: {len(chars)} tiles')
        words[:32] = [words[j] if new[j] == old[j] else hair_colour.bgr(*new[j]) for j in range(32)]
        hair_colour.store(rom, spare, index, at, room, struct.pack('<48H', *words) + b'\x10\x10' + struct.pack('<256H', *cells_out) + b''.join(chars))
    print(f'  {len(PAINTINGS)} ending paintings, {spare[0] - start} bytes of spare space')
