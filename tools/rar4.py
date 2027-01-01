# -*- coding: utf-8 -*-
"""Minimal RAR4 store-only reader/writer for H&D Deluxe data.dta.

Only handles what data.dta uses: single-volume archive, MAIN_HEAD, FILE_HEAD
entries with method 0x30 (store) or directories, ENDARC block.  For rebuilding
we keep the original raw header bytes of untouched entries and patch
PACK_SIZE / UNP_SIZE / FILE_CRC for replaced entries.
"""
import struct
import zlib

MARKER = b'Rar!\x1a\x07\x00'

# header flag bits
LHD_LONG_BLOCK = 0x8000   # ADD_SIZE present (for files: pack size)
LHD_LARGE = 0x0100        # high 32 bits of pack/unp size follow attr
LHD_DIRECTORY = 0x00E0    # mask: 0xE0 == directory


def _crc16(data):
    return zlib.crc32(data) & 0xFFFF


class Entry(object):
    def __init__(self, name, raw_header, data, is_dir, flags, method, attr,
                 ftime, unp_ver, host_os, file_crc):
        self.name = name
        self.raw_header = raw_header   # bytes exactly as stored (incl. HEAD_CRC)
        self.data = data               # pack data bytes (empty for dirs)
        self.is_dir = is_dir
        self.flags = flags
        self.method = method
        self.attr = attr
        self.ftime = ftime
        self.unp_ver = unp_ver
        self.host_os = host_os
        self.file_crc = file_crc

    def pack_size(self):
        return len(self.data)


class Rar4Archive(object):
    def __init__(self, main_header, entries, end_block):
        self.main_header = main_header
        self.entries = entries
        self.end_block = end_block

    @classmethod
    def parse(cls, raw):
        assert raw[:7] == MARKER, 'not a RAR4 archive'
        p = 7
        # main header
        crc, htype, flags, size = struct.unpack_from('<HBHH', raw, p)
        assert htype == 0x73, 'expected MAIN_HEAD, got %#x' % htype
        main_header = raw[p:p + size]
        p += size
        entries = []
        end_block = None
        while p + 7 <= len(raw):
            crc, htype, flags, size = struct.unpack_from('<HBHH', raw, p)
            if htype == 0x7b:
                end_block = raw[p:p + size]
                break
            if htype != 0x74:
                # skip unknown block (e.g. subblock 0x7a)
                p += size
                continue
            hdr = raw[p:p + size]
            b = p + 7
            pack, unp, host, fcrc, ftime, unpver, method, nsize, attr = \
                struct.unpack_from('<IIBIIBBHI', raw, b)
            b += 25
            if flags & LHD_LARGE:
                hipack, hiunp = struct.unpack_from('<II', raw, b)
                b += 8
                pack |= hipack << 32
                unp |= hiunp << 32
            name = raw[b:b + nsize]
            is_dir = (flags & LHD_DIRECTORY) == LHD_DIRECTORY and pack == 0
            data = raw[p + size:p + size + pack]
            entries.append(Entry(name, hdr, data, is_dir, flags, method, attr,
                                 ftime, unpver, host, fcrc))
            p += size + pack
        return cls(main_header, entries, end_block)

    def build(self, replacements):
        """replacements: dict name(bytes) -> new data(bytes).
        Rebuilds archive with store method for replaced entries."""
        out = bytearray(MARKER)
        out += self.main_header
        for e in self.entries:
            if e.name in replacements:
                data = replacements[e.name]
                assert len(data) <= 0xFFFFFFFF
                hdr = bytearray(e.raw_header)
                # offsets in header (relative to header start):
                # 0 crc, 2 type, 3 flags, 5 size, 7 pack, 11 unp, 15 host,
                # 16 fcrc, 20 ftime, 24 unpver, 25 method, 26 nsize, 28 attr
                struct.pack_into('<I', hdr, 7, len(data))       # PACK_SIZE
                struct.pack_into('<I', hdr, 11, len(data))      # UNP_SIZE
                struct.pack_into('<I', hdr, 16, zlib.crc32(data) & 0xFFFFFFFF)
                hdr[25] = 0x30                                   # method = store
                # recompute HEAD_CRC over header[2:]
                struct.pack_into('<H', hdr, 0, _crc16(hdr[2:]))
                out += hdr
                out += data
            else:
                out += e.raw_header
                out += e.data
        if self.end_block:
            out += self.end_block
        return bytes(out)


if __name__ == '__main__':
    import sys
    raw = open(sys.argv[1], 'rb').read()
    a = Rar4Archive.parse(raw)
    print('entries:', len(a.entries), 'end_block:', bool(a.end_block))
    for e in a.entries:
        if not e.is_dir:
            print('%-40s method=%02x pack=%d unp=%d flags=%04x' % (
                e.name.decode('latin1'), e.method, e.pack_size(), len(e.data), e.flags))
    # self-check: rebuild with no replacements should equal original
    rebuilt = a.build({})
    print('identity rebuild equal:', rebuilt == raw, len(rebuilt), len(raw))
