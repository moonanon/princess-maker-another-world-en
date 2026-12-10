#!/usr/bin/env python3
"""The game's LZ formats (asset formats 4, decompressor $80:A493, and 3, $80:A405).

    python3 -I tools/gfx/lz.py C9:3CAF out.bin      # decompress the asset at that address (header byte included)

An asset starts with a format byte (low nibble 4 = LZ), then a 16-bit output size, then the stream. Flag bits are read
low bit first from a flag byte, refilled every 8 bits: 1 = copy one literal byte; 0 1 = long match: two bytes b0 b1,
offset = (b1 >> 3) << 8 | b0 (back from the output position), length = (b1 & 7) + 2, or a third byte + 1 when b1 & 7 is
0; 0 0 = short match: two more flag bits n (first bit high), length n + 3, offset = one byte.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'rom'))


def decompress(data: bytes, at: int) -> tuple[bytes, int]:
    """(output, bytes consumed) for the LZ stream whose 16-bit size word is at data[at]."""
    size = data[at] | data[at + 1] << 8
    p = at + 2
    out = bytearray()
    flags, left = 0, 0

    def bit() -> int:
        nonlocal flags, left, p
        if left == 0:
            flags, left = data[p], 8
            p += 1
        b = flags & 1
        flags >>= 1
        left -= 1
        return b

    while len(out) < size:
        if bit():
            out.append(data[p])
            p += 1
            continue
        if bit():
            b0, b1 = data[p], data[p + 1]
            p += 2
            offset = (b1 >> 3) << 8 | b0
            if b1 & 7:
                length = (b1 & 7) + 2
            else:
                length = data[p] + 1
                p += 1
        else:
            n = bit() << 1
            n |= bit()
            length = n + 3
            offset = data[p]
            p += 1
        start = len(out) - offset
        for i in range(length):
            if len(out) >= size:
                break
            out.append(out[start + i])
    return bytes(out), p - at


def compress(data: bytes) -> bytes:
    """A format 4 stream, close to the smallest, for `data`, its 16-bit size word first (what `decompress` reads)."""
    n = len(data)
    best = [(0, 0)] * n  # longest match: (length, offset) up to 8191 back
    near = [(0, 0)] * n  # the same up to 255 back
    heads: dict[bytes, list[int]] = {}
    for i in range(n):
        key = data[i:i + 3]
        if len(key) < 3:
            break
        spots = heads.setdefault(key, [])
        for j in reversed(spots):
            if i - j > 8191 or best[i][0] == 256:
                break
            longest = best[i][0]
            if longest and (i + longest >= n or data[j + longest] != data[i + longest]):
                continue
            k = 3
            while k < 256 and i + k < n and data[j + k] == data[i + k]:
                k += 1
            if k > best[i][0]:
                best[i] = k, i - j
                if i - j < 256:
                    near[i] = k, i - j
        spots.append(i)
    cost = [0] * (n + 1)  # bits from here to the end
    step = [(1, 0, '')] * n
    for i in range(n - 1, -1, -1):
        cost[i], step[i] = cost[i + 1] + 9, (1, 0, 'literal')
        options = [(12, k, near[i][1], 'short') for k in range(3, min(near[i][0], 6) + 1)]
        options += [(18 if k < 10 else 26, k, best[i][1], 'long') for k in {*range(3, min(best[i][0], 9) + 1), best[i][0]} if k]
        for bits, k, off, kind in options:
            if bits + cost[i + k] < cost[i]:
                cost[i], step[i] = bits + cost[i + k], (k, off, kind)
    out = bytearray(n.to_bytes(2, 'little'))
    flag_at, used = 0, 8

    def bit(b: int) -> None:
        nonlocal flag_at, used
        if used == 8:
            flag_at, used = len(out), 0
            out.append(0)
        out[flag_at] |= b << used
        used += 1

    i = 0
    while i < n:
        k, off, kind = step[i]
        if kind == 'literal':
            bit(1)
            out.append(data[i])
        elif kind == 'short':
            bit(0), bit(0), bit(k - 3 >> 1), bit(k - 3 & 1)
            out.append(off)
        else:
            bit(0), bit(1)
            out.extend((off & 0xFF, off >> 8 << 3 | (k - 2 if k < 10 else 0)))
            if k >= 10:
                out.append(k - 1)
        i += k
    return bytes(out)


def decompress3(data: bytes, at: int) -> tuple[bytes, int]:
    """Format 3 ($80:A405): flag 1 = literal; 0 = match b0 b1, offset = (b1 >> 4) << 8 | b0, length = (b1 & 15) + 3."""
    size = data[at] | data[at + 1] << 8
    p = at + 2
    out = bytearray()
    flags, left = 0, 0
    while len(out) < size:
        if left == 0:
            flags, left = data[p], 8
            p += 1
        b = flags & 1
        flags >>= 1
        left -= 1
        if b:
            out.append(data[p])
            p += 1
            continue
        b0, b1 = data[p], data[p + 1]
        p += 2
        start = len(out) - ((b1 >> 4) << 8 | b0)
        for i in range((b1 & 15) + 3):
            if len(out) >= size:
                break
            out.append(out[start + i])
    return bytes(out), p - at


def main() -> None:
    from RomExtract import rom, snes_to_rom
    data = rom()
    bank, off = sys.argv[1].split(':')
    at = snes_to_rom(int(bank, 16) << 16 | int(off, 16))
    fmt = data[at]
    if fmt & 0x0F not in (3, 4):
        raise SystemExit(f'format byte {fmt:02X}: not LZ (3 or 4)')
    out, used = (decompress if fmt & 0x0F == 4 else decompress3)(data, at + 1)
    Path(sys.argv[2]).write_bytes(out)
    print(f'{sys.argv[1]}: format {fmt:02X}, {used + 1} bytes -> {len(out)}')


def decompress2(data: bytes, at: int) -> tuple[bytes, int]:
    """Format 2 (`80:9CF1`), `at` just past the format byte: word output size, a byte (bit 7: 8 bytes of a 16-nibble
    pixel remap follow; low 7 bits n = bytes per flag bit), then per 32-byte tile 32/(8n) flag bytes, each bit (low
    first) n literal bytes or n zeros; the remap (`80:9DBD`) maps every pixel's 4-bit value through the table; the
    tile is written interleaved (out[2i] = buf[i], out[2i+1] = buf[i+16]). Returns (data, offset past the input)."""
    size = int.from_bytes(data[at:at + 2], 'little')
    mode = data[at + 2]
    n = mode & 0x7F
    p = at + 3
    table = None
    if mode & 0x80:
        table = []
        for b in data[p:p + 8]:
            table += [b >> 4, b & 0x0F]
        p += 8
    groups = {1: 4, 2: 2, 4: 1}[n]
    out = bytearray()
    while len(out) < size:
        buf = bytearray()
        for _ in range(groups):
            flags = data[p]
            p += 1
            for bit in range(8):
                if flags >> bit & 1:
                    buf += data[p:p + n]
                    p += n
                else:
                    buf += bytes(n)
        if table is not None:
            for r in range(8):
                a, b, c, d = buf[r], buf[8 + r], buf[16 + r], buf[24 + r]  # $0C, $14, $1C, $24
                na = nb = nc = nd = 0
                for x in range(8):
                    m = 0x80 >> x
                    v = (bool(d & m) << 3) | (bool(b & m) << 2) | (bool(c & m) << 1) | bool(a & m)
                    v = table[v]
                    na |= m if v & 1 else 0
                    nc |= m if v & 2 else 0
                    nb |= m if v & 4 else 0
                    nd |= m if v & 8 else 0
                buf[r], buf[8 + r], buf[16 + r], buf[24 + r] = na, nb, nc, nd
        for i in range(16):
            out += bytes([buf[i], buf[i + 16]])
    return bytes(out[:size]), p


if __name__ == '__main__':
    main()
