#!/usr/bin/env python3
"""Render a C9-table asset's 4bpp tiles as a sheet (16 tiles per row) in one palette row, to read sprite layouts.

    /usr/bin/python3 tools/gfx/asset_sheet.py ASSET_INDEX OUT.png [--row-offset 0x1A1C5] [--scale 3]

The palette row is 16 BGR555 words at the given ROM file offset (default: Melody's main row, 0x1A1C5). Needs Pillow.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'rom'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import find_asset  # noqa: E402
from PIL import Image  # noqa: E402


def tile_pixels(t: bytes):
    for y in range(8):
        a, b, c, d = t[2 * y], t[2 * y + 1], t[16 + 2 * y], t[17 + 2 * y]
        yield [((a >> (7 - x)) & 1) | (((b >> (7 - x)) & 1) << 1) | (((c >> (7 - x)) & 1) << 2) | (((d >> (7 - x)) & 1) << 3) for x in range(8)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('index', type=lambda s: int(s, 0))
    ap.add_argument('out')
    ap.add_argument('--row-offset', type=lambda s: int(s, 0), default=0x1A1C5)
    ap.add_argument('--scale', type=int, default=3)
    a = ap.parse_args()
    r = open(Path(__file__).resolve().parents[2] / 'roms' / 'base.sfc', 'rb').read()
    data = next(d for i, _, d in find_asset.assets(r) if i == a.index)
    pal = [int.from_bytes(r[a.row_offset + 2 * k:a.row_offset + 2 * k + 2], 'little') for k in range(16)]
    rgb = [(((v & 31) << 3) | ((v & 31) >> 2), (((v >> 5) & 31) << 3) | (((v >> 5) & 31) >> 2), (((v >> 10) & 31) << 3) | (((v >> 10) & 31) >> 2)) for v in pal]
    n = len(data) // 32
    cols = 16
    im = Image.new('RGB', (cols * 8, ((n + cols - 1) // cols) * 8), (40, 40, 40))
    for k in range(n):
        for y, row in enumerate(tile_pixels(data[k * 32:k * 32 + 32])):
            for x, p in enumerate(row):
                if p:
                    im.putpixel(((k % cols) * 8 + x, (k // cols) * 8 + y), rgb[p])
    im.resize((im.width * a.scale, im.height * a.scale), Image.NEAREST).save(a.out)
    print(n, 'tiles', im.size)


if __name__ == "__main__":
    main()
