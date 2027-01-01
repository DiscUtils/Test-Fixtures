#!/usr/bin/env python3
"""Change bytes of a partition table on an unmounted disk, and correct the CRCs of a GPT after it.

Usage: partedit.py IMAGE [--crc primary|backup|both] [--header-crc primary|backup|both] [SECTOR+BYTE=HEX | SECTOR+BYTE=HEXxN] ...
A place is a 512-byte sector and a byte behind its start (1+16, 32768+462); HEXxN is the bytes N times. --crc: the CRC of the entries of these copies,
then that of their headers, as the headers then say; --header-crc: the header's alone. The backup is the header at the last sector.
Prints one line. Exit 1 when an edit changes nothing or lies outside the disk. Python 3.9+, standard library."""
import re
import struct
import sys
import zlib


def crc(f, end, which, header_only):
    for lba in {"primary": [1], "backup": [end // 512 - 1], "both": [1, end // 512 - 1]}[which]:
        f.seek(lba * 512)
        h = bytearray(f.read(512))
        if h[:8] != b"EFI PART":
            raise ValueError(f"no GPT header at {lba}")
        array, n, size = struct.unpack("<QII", h[72:88])
        if not header_only:
            f.seek(array * 512)
            h[88:92] = struct.pack("<I", zlib.crc32(f.read(n * size)))
        length = struct.unpack("<I", h[12:16])[0]
        h[16:20] = bytes(4)
        h[16:20] = struct.pack("<I", zlib.crc32(h[:length]))
        f.seek(lba * 512)
        f.write(h)


def main():
    if len(sys.argv) < 3:
        print(__doc__, file=sys.stderr)
        return 2
    args, sums, done = sys.argv[2:], [], 0
    with open(sys.argv[1], "r+b") as f:
        end = f.seek(0, 2)
        while args:
            a = args.pop(0)
            if a in ("--crc", "--header-crc"):
                sums.append((args.pop(0), a == "--header-crc"))
                continue
            m = re.fullmatch(r"(\d+)\+(\d+)=((?:[0-9a-f]{2})+)(?:x(\d+))?", a)
            if not m:
                raise ValueError(f"not an edit: {a}")
            at, data = int(m[1]) * 512 + int(m[2]), bytes.fromhex(m[3]) * int(m[4] or 1)
            f.seek(at)
            old = f.read(len(data))
            if at + len(data) > end or old == data:
                print(f"partedit: {a[:80]}: " + ("the disk holds these bytes already" if old == data else "outside the disk"))
                return 1
            f.seek(at)
            f.write(data)
            done += 1
        for which, header_only in sums:
            crc(f, end, which, header_only)
    print(f"partedit: {done} edit(s)" + "".join(f", CRC of {w}{' (header)' if h else ''}" for w, h in sums))
    return 0


if __name__ == "__main__":
    sys.exit(main())
