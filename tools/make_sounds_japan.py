# -*- coding: utf-8 -*-
"""Build out/sounds_japan.dta from the original sounds_english.dta.

Why: the game picks language-specific sounds by the language folder name
(language index 5 = Japan -> "Sounds\\japan", see hde.exe 0x4bbacf/0x4bbad7
format "Sounds\\%s").  The original sounds_english.dta stores its entries as
"sounds\\english\\{briefing,speaks,voices}\\*.ogg", so a plain copy named
sounds_japan.dta is never found -> no squadmate voices ("Missing voice %s",
0x4b5a46 / 0x4bb480) and no briefing voice-overs.

This script rebuilds the RAR4 (store) archive with every entry renamed
"sounds\\english\\..." -> "sounds\\japan\\..." and the same English OGG data.

Usage: python -I -X utf8 tools/make_sounds_japan.py
"""
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rar4

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = os.environ.get('HDD_GAME_DIR', r'D:\Games\Steam\steamapps\common\Hidden and Dangerous\HD Deluxe')
SRC = os.path.join(GAME, 'data', 'sounds_english.dta')
ORIG_BAK = os.path.join(ROOT, '_orig', 'sounds_english.dta.orig')
OUT = os.path.join(ROOT, 'out', 'sounds_japan.dta')
OLD = b'sounds\\english\\'
NEW = b'sounds\\japan\\'


def rename_entry(e):
    """Return (raw_header, data) with the entry name renamed OLD -> NEW."""
    hdr = bytearray(e.raw_header)
    flags = struct.unpack_from('<H', hdr, 3)[0]
    nsize = struct.unpack_from('<H', hdr, 26)[0]
    name_off = 32
    if flags & rar4.LHD_LARGE:
        name_off += 8
    name = bytes(hdr[name_off:name_off + nsize])
    if not name.startswith(OLD):
        raise AssertionError('unexpected entry name %r' % name)
    newname = NEW + name[len(OLD):]
    new_hdr = bytes(hdr[:name_off]) + newname + bytes(hdr[name_off + nsize:])
    new_hdr = bytearray(new_hdr)
    struct.pack_into('<H', new_hdr, 26, len(newname))               # NAME_SIZE
    struct.pack_into('<H', new_hdr, 5, len(new_hdr))                # HEAD_SIZE
    struct.pack_into('<H', new_hdr, 0, zlib.crc32(bytes(new_hdr[2:])) & 0xFFFF)  # HEAD_CRC
    return bytes(new_hdr), e.data


def main():
    if not os.path.exists(ORIG_BAK):
        os.makedirs(os.path.dirname(ORIG_BAK), exist_ok=True)
        raw = open(SRC, 'rb').read()
        open(ORIG_BAK, 'wb').write(raw)
        print('backed up sounds_english.dta -> _orig/sounds_english.dta.orig (%d bytes)' % len(raw))
    raw = open(ORIG_BAK, 'rb').read()
    a = rar4.Rar4Archive.parse(raw)
    out = bytearray(rar4.MARKER)
    out += a.main_header
    for e in a.entries:
        hdr, data = rename_entry(e)
        out += hdr + data
    if a.end_block:
        out += a.end_block
    out = bytes(out)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, 'wb').write(out)

    # verify
    b = rar4.Rar4Archive.parse(out)
    assert len(b.entries) == len(a.entries)
    for ea, eb in zip(a.entries, b.entries):
        assert eb.name == NEW + ea.name[len(OLD):], (ea.name, eb.name)
        assert eb.data == ea.data
        assert eb.is_dir == ea.is_dir
    assert not any(e.name.startswith(OLD) for e in b.entries)
    print('wrote %s (%d bytes, %d entries, %d dirs, %d files)'
          % (OUT, len(out), len(b.entries),
             sum(1 for e in b.entries if e.is_dir),
             sum(1 for e in b.entries if not e.is_dir)))
    print('sample:', b.entries[3].name.decode('latin1'))


if __name__ == '__main__':
    main()
