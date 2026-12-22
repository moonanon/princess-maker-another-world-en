#!/usr/bin/env python3
"""Lists the places where two pieces of English meet on one line with no space between them ("champion is" + a name,
"so well." + "Thank"): the build glues what the Japanese printed in pieces.

    /usr/bin/python3 -I tools/text/joins.py [rom]     # default build/princess-maker-en.sfc; exits 1 when it finds any
"""

import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import script_vm  # noqa: E402

DF, DE, DD, SPACE = 0xDF, 0xDE, 0xDD, 0x20
NUMBERS = (b'\x69\x89\x88', b'\x87\x89\x88', b'\xAB\x89\x88', b'\x00\x7F\xDB')
SILENT = {0xD0: 0, 0xD1: 0, 0xD2: 0, 0xD4: 1, 0xE0: 2, 0xE1: 0, 0xE3: 2}


def pieces(rom: bytes, bank: int, off: int):
    """The text from (bank, off) to the first new line, wait or jump: [('ch', c) | ('name',) | ('num',) | ('soft',)]."""
    out = []
    for _ in range(400):
        o = ((bank & 0x3F) << 16) + off
        b = rom[o]
        if b == DF:
            off, bank = rom[o + 1] | rom[o + 2] << 8, rom[o + 3]
        elif b == 0x01:
            c = rom[o + 1]
            out.append(('soft',) if c == 0 else ('gap',) if c < SPACE else ('ch', chr(c)))
            off += 2
        elif b == DE and rom[o + 3] == 0x7E:  # a name printed from memory
            out.append(('name',))
            off += 4
        elif b == DD and rom[o + 1:o + 4] in NUMBERS:
            out.append(('num',))
            off += 7
        elif b == DD and rom[o + 1:o + 4] == b'\x00\x09\xDB':  # clear_wait
            off += 4
        elif b in SILENT:
            off += 1 + SILENT[b]
        else:
            break
    return out


def faults(rom: bytes, entries: dict) -> dict[str, str]:
    bad = {}
    for key in entries:
        bank, off = int(key[:2], 16), int(key[3:], 16)
        if bank not in script_vm.TEXT_BANKS or rom[((bank & 0x3F) << 16) + off] not in (DF, DE):
            continue
        ps = pieces(rom, bank, off)
        text = ''.join(p[1] if p[0] == 'ch' else {'name': '\x01', 'num': '\x02', 'soft': '\x03', 'gap': ' '}[p[0]] for p in ps)
        m = re.search(r"(?<!\.\.)[A-Za-z,.!?]\x01|\x01[A-Za-z]|[A-Za-z]\x02|[a-z][.!?]+[A-Z]|(?<!Mc)[a-z][A-Z](?!aeaH)", text)
        if m:
            bad[key] = text.replace('\x01', '<NAME>').replace('\x02', '<N>').replace('\x03', '~')
    return bad


if __name__ == '__main__':
    path = sys.argv[1] if len(sys.argv) > 1 else REPO / 'build' / 'princess-maker-en.sfc'
    found = faults(Path(path).read_bytes(), json.loads((REPO / 'src/text/script-en.json').read_text())['entries'])
    for k, t in found.items():
        print(k, t)
    print(len(found), 'joins without a space')
    sys.exit(bool(found))
