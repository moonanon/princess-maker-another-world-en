"""Separate Melody's hair from her face in a 4bpp picture, so the hair palette entries can change without her eyes.

In the original art entries 8/12/13 (hair light/dark/mid) also draw her eyebrows and irises, and the hair's sheen uses
skin entries. `remap` moves brow and iris pixels to the outline (7) and the browns (6, 5) and the sheen to the pale lavender (14) and white (15).
A picture is a list of rows of palette indices.
"""

HAIR = {8, 12, 13}
SKIN = {1, 2, 3, 4, 14, 15}
MIN_HAIR = 40  # connected hair pixels: the brows and irises are smaller islands
MAX_SHEEN = 90


def tiles_to_px(data: bytes, cols: int) -> list[list[int]]:
    rows = len(data) // 32 // cols
    px = [[0] * (cols * 8) for _ in range(rows * 8)]
    for t in range(rows * cols):
        for y in range(8):
            b = [data[t * 32 + o + 2 * y] for o in (0, 1, 16, 17)]
            for x in range(8):
                px[t // cols * 8 + y][t % cols * 8 + x] = sum((b[p] >> (7 - x) & 1) << p for p in range(4))
    return px


def px_to_tiles(px: list[list[int]]) -> bytes:
    cols = len(px[0]) // 8
    out = bytearray(len(px) // 8 * cols * 32)
    for y, row in enumerate(px):
        for x, v in enumerate(row):
            for p, o in enumerate((0, 1, 16, 17)):
                if v >> p & 1:
                    out[(y // 8 * cols + x // 8) * 32 + o + y % 8 * 2] |= 0x80 >> x % 8
    return bytes(out)


def regions(px, member, x0, y0, x1, y1):
    """4-connected regions of pixels whose entry is in `member`, inside the box: (pixels, entries along the border)."""
    seen = set()
    for sy in range(y0, y1):
        for sx in range(x0, x1):
            if (sx, sy) in seen or px[sy][sx] not in member:
                continue
            seen.add((sx, sy))
            todo, border = [(sx, sy)], []
            for x, y in todo:
                for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                    if not (x0 <= nx < x1 and y0 <= ny < y1):
                        border.append(-1)
                    elif px[ny][nx] not in member:
                        border.append(px[ny][nx])
                    elif (nx, ny) not in seen:
                        seen.add((nx, ny))
                        todo.append((nx, ny))
            yield todo, border


def remap(px: list[list[int]], nose: tuple, eyes: int, bottom: int) -> list[list[int]]:
    """A recoloured copy. `nose` is any skin pixel (x, y) in the middle of the face;
    brows end and irises start at row `eyes`; rows from `bottom` down are left alone."""
    out = [row[:] for row in px]
    box = (0, 0, len(px[0]), bottom)
    face = max((cells for cells, _ in regions(px, SKIN | {5}, *box)), key=lambda c: sum(abs(x - nose[0]) < 8 and abs(y - nose[1]) < 8 for x, y in c))
    span = {}
    for x, y in face:
        a, b = span.get(y, (x, x))
        span[y] = min(a, x), max(b, x)
    for y in sorted(span):  # a brow splits the skin: its row is as wide as the eyelids just below
        if y < nose[1]:
            near = [span[k] for k in range(y, y + 5) if k in span]
            span[y] = min(a for a, _ in near), max(b for _, b in near)

    def in_face(cells) -> bool:
        return sum(y in span and span[y][0] <= x <= span[y][1] for x, y in cells) * 10 >= len(cells) * 6

    def share(border, member) -> float:
        return sum(b in member for b in border) / len(border)

    for cells, border in regions(px, SKIN, *box):
        if len(cells) <= MAX_SHEEN and not in_face(cells) and share(border, HAIR) >= 0.5:
            for x, y in cells:
                out[y][x] = 14 if px[y][x] == 4 else 15
    for cells, border in regions(px, {5, 6}, *box):  # brown strands and specks in the hair
        if not in_face(cells) and share(border, HAIR | {7}) >= 0.7:
            for x, y in cells:
                out[y][x] = {5: 12, 6: 7}[px[y][x]]
    for cells, _ in regions(px, HAIR, *box):
        if len(cells) < MIN_HAIR and in_face(cells):
            top = eyes if max(y for _, y in cells) >= eyes + 3 else bottom  # else a brow's tail
            for x, y in cells:
                out[y][x] = 7 if y < top else {12: 6, 13: 5, 8: 4}[px[y][x]]
    return out


def remap_small(px: list[list[int]], ribbon: bool = True) -> tuple[list[list[int]], int]:
    """A sheet of small sprites: in the hair (5-7) of a girl with a red ribbon (11), the highlights drawn in her dress's pink
    (10) become the light hair shade (7), and her irises (6, apart from the hair) dark brown (1)."""
    out = [row[:] for row in px]
    size = (0, 0, len(px[0]), len(px))
    heads = []
    for cells, border in regions(px, {5, 6, 7}, *size):
        if len(cells) >= 12 and (border.count(11) >= 2 or not ribbon):
            xs, ys = [x for x, _ in cells], [y for _, y in cells]
            heads.append((min(xs), min(ys), max(xs), max(ys)))

    def near(cells) -> bool:
        return any(all(a <= x <= c and b <= y <= d for x, y in cells) for a, b, c, d in heads)

    n = 0
    for cells, border in regions(px, {10}, *size):
        if len(cells) <= 6 and near(cells) and sum(v in (5, 6, 7) for v in border) * 2 > len(border):
            n += len(cells)
            for x, y in cells:
                out[y][x] = 7
    for cells, _ in regions(px, {6}, *size):
        if len(cells) <= 3 and near(cells) and not any(px[y + dy][x + dx] in (5, 7) for x, y in cells for dx, dy in ((0, 1), (1, 0), (-1, 0), (0, -1)) if 0 <= y + dy < len(px) and 0 <= x + dx < len(px[0])):
            n += len(cells)
            for x, y in cells:
                out[y][x] = 1
    return out, n
