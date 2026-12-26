#!/usr/bin/env python3
"""Print the on-disk fields of a UDF image that the older-release smoke checks look at, one descriptor per line: every block that
holds a descriptor tag whose checksum and location fit. Usage: udfdump.py IMAGE [BLOCKSIZE]; without one, the size at which block 256 holds the anchor."""
import struct
import sys


def main():
    data = open(sys.argv[1], "rb").read()
    bs = int(sys.argv[2]) if len(sys.argv) > 2 else next(
        (s for s in (2048, 512, 1024, 4096) if data[256 * s:256 * s + 2] == b"\2\0"), 2048)
    u16 = lambda b, o: struct.unpack_from("<H", b, o)[0]
    u32 = lambda b, o: struct.unpack_from("<I", b, o)[0]
    part = next((u32(data, a + 188) for a in range(0, len(data), bs) if u16(data, a) == 5), 0)
    for n in range(len(data) // bs):
        b = data[n * bs:(n + 1) * bs]
        tag, ver = u16(b, 0), u16(b, 2)
        if not tag or sum(b[0:4] + b[5:16]) % 256 != b[4] or ver > 3:
            continue
        loc = u32(b, 12)
        if loc not in (n, n - part):
            continue
        line = f"block {n} tag {tag} version {ver} crclen {u16(b, 10)}"
        if tag in (261, 266):
            ext = tag == 266
            la, le = u32(b, 208 if ext else 168), u32(b, 212 if ext else 172)
            start = (216 if ext else 176) + la
            flags, links = u16(b, 34), u16(b, 48)
            size = {0: 8, 1: 16}.get(flags & 7)
            ads = []
            if size:
                for o in range(start, start + le, size):
                    w = u32(b, o)
                    ads.append(f"{w >> 30}:{w & 0x3fffffff}@{u32(b, o + 4)}")
            line += f" filetype {b[27]} checkpoint {u32(b, 128 if ext else 108)}"
            line += f" perms 0x{u32(b, 44):08x} links {links} infolen {struct.unpack_from('<Q', b, 56)[0]} ads {','.join(ads) or '-'}"
            if b[27] == 4 and (flags & 7) == 3:
                line += fids(b[start:start + le])
        elif tag == 257:
            line += fids(b)
        elif tag == 9:
            np = u32(b, 72)
            iu = 80 + 8 * np
            line += f" type {u32(b, 28)} numfiles {u32(b, iu + 32)} numdirs {u32(b, iu + 36)}"
        elif tag == 256:
            d = b[304:432]
            line += f" fsd_byte431 {b[431]} fileset_ident31 {d[31]}"
        elif tag == 1:
            line += f" volsetident {bytes(b[73:73 + 40])!r} len {b[199]}"
        print(line)


def fids(area):
    """The names of the File Identifier Descriptors at the start of `area`."""
    out, o = "", 0
    while o + 38 <= len(area) and struct.unpack_from("<H", area, o)[0] == 257:
        li, iu = area[o + 19], struct.unpack_from("<H", area, o + 36)[0]
        out += f" fid {area[o + 38 + iu:o + 38 + iu + li].hex() or 'parent'}"
        o += (38 + li + iu + 3) & ~3
    return out


main()
