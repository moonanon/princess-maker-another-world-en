#!/usr/bin/env python3
"""Lists the places where two pieces of English meet on one line with no space between them ("champion is" + a name,
"so well." + "Thank"), and the new lines that cut a sentence in two ("there's" / "a human girl here"): the build glues
what the Japanese printed in pieces.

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
SHOWN = {'name': '\x01', 'num': '\x02', 'soft': '\x03', 'gap': ' ', 'call': '\x04', 'line': '\n'}


def called(rom: bytes, bank: int, off: int) -> tuple | None:
    """What a script called in the middle of a line prints first: ('soft',) when it brings its own space, ('call',) for
    a letter or a choice of words (F0), None when it prints nothing on this line (a new page, a wait, a scene)."""
    for _ in range(12):
        o = ((bank & 0x3F) << 16) + off
        b = rom[o]
        if b == DF:
            off, bank = rom[o + 1] | rom[o + 2] << 8, rom[o + 3]
        elif b in SILENT:
            off += 1 + SILENT[b]
        elif b == 0x01:
            return ('soft',) if rom[o + 1] in (0, SPACE) else ('call',)
        else:
            return ('call',) if b == 0xF0 else None
    return None


def pieces(rom: bytes, bank: int, off: int, lines: bool = False):
    """The text from (bank, off) to the first new line, wait or jump: [('ch', c) | ('name',) | ('num',) | ('soft',) |
    ('call',)]. `lines`: go on over one new line, given as ('line',)."""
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
        elif b == DE and rom[o + 3] in script_vm.TEXT_BANKS:
            first = called(rom, rom[o + 3], rom[o + 1] | rom[o + 2] << 8)
            if not first:
                break
            out.append(first)
            off += 4
        elif b == 0xDB and lines and ('line',) not in out:
            out.append(('line',))
            off += 1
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
    for key, entry in entries.items():
        if entry.get('rows'):  # the opening narration and the credits: laid out row by row
            continue
        bank, off = int(key[:2], 16), int(key[3:], 16)
        if bank not in script_vm.TEXT_BANKS or rom[((bank & 0x3F) << 16) + off] not in (DF, DE):
            continue
        text = ''.join(SHOWN[p[0]] if p[0] != 'ch' else p[1] for p in pieces(rom, bank, off, lines=True))
        line = text.split('\n')[0]
        if (re.search(r"(?<!\.\.)[A-Za-z,.!?]\x01|\x01[A-Za-z]|[A-Za-z,.!?]\x04|[A-Za-z]\x02|[a-z][.!?]+[A-Z]"
                      r"|(?<!Mc)[a-z][A-Z](?!aeaH)", line)
                or re.search(r'[A-Za-z,\x01\x02] *\n[ \x03]*[a-z]', text)):
            bad[key] = (text.replace('\x01', '<NAME>').replace('\x02', '<N>').replace('\x03', '~').replace('\x04', '<CALL>')
                        .replace('\n', ' / '))
    return bad


if __name__ == '__main__':
    path = sys.argv[1] if len(sys.argv) > 1 else REPO / 'build' / 'princess-maker-en.sfc'
    found = faults(Path(path).read_bytes(), json.loads((REPO / 'src/text/script-en.json').read_text())['entries'])
    for k, t in found.items():
        print(k, t)
    print(len(found), 'places where a sentence is glued or cut')
    sys.exit(bool(found))
