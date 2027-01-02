#!/usr/bin/env python3
"""A raw volume or disk as a dynamic VHDX that Windows can attach, written block by block: a volume of many GB takes no memory, and its zeros no room.

  wrap_vhdx.py VOLUME.img DISK.vhdx [--sector 4096] [--bare] [--signature HEX]
     a disk with one MBR partition at 1 MiB that holds the volume, and 1 MiB behind it; --bare: the volume is the disk. Prints the volume's SHA-256

The layout of the written file follows SparseVhdx.cs of tools/lab (Lasse D., Olof Lagerkvist), with the sector size as a parameter. The file must not exist.
Exit 0; 2 when the volume is no whole number of sectors. Python 3.9+, standard library only."""
import argparse
import hashlib
import os
import struct
import sys
import uuid

M = 1 << 20
BAT, META = "2DC27766-F623-4200-9D64-115E9BFD4A08", "8B7CA206-4790-4B9A-B8FE-575F050F886E"
ITEMS = [("CAA16737-FA36-4D43-B3B6-33F0AA44E76B", 8, 4), ("2FA54224-CD1B-4876-B211-5DBED83BF4B8", 8, 6), ("8141BF1D-A96F-4709-BA47-F233A8FAAB5F", 4, 6),
         ("CDA348C7-445D-4471-9CC9-E9885251C556", 4, 6), ("BECA12AB-B2E6-4523-93EF-C309E000C746", 16, 6)]
TABLE = []
for _i in range(256):
    for _ in range(8):
        _i = _i >> 1 ^ (0x82F63B78 if _i & 1 else 0)
    TABLE.append(_i)


def sealed(b):
    """The structure with its CRC-32C at 4."""
    c = 0xFFFFFFFF
    for x in b[:4] + bytes(4) + b[8:]:
        c = TABLE[(c ^ x) & 255] ^ c >> 8
    return b[:4] + struct.pack("<I", ~c & 0xFFFFFFFF) + b[8:]


def head(size, sector, bat_length, creator):
    """The first 3 MiB: file type, headers, region tables, an empty log, the metadata."""
    b = bytearray(3 * M)
    b[:8] = b"vhdxfile"
    b[8:8 + 2 * len(creator)] = creator.encode("utf-16-le")
    first, second = uuid.uuid4().bytes_le, uuid.uuid4().bytes_le
    for c in (1, 2):
        b[c << 16:(c << 16) + 4096] = sealed((b"head" + bytes(4) + struct.pack("<Q", c) + first + second + bytes(16) + struct.pack("<HHIQ", 0, 1, M, M)).ljust(4096, b"\0"))
    regions = b"regi" + bytes(4) + struct.pack("<II", 2, 0) + b"".join(uuid.UUID(g).bytes_le + struct.pack("<QII", o, n, 1) for g, o, n in ((BAT, 3 * M, bat_length), (META, 2 * M, M)))
    for o in (192 << 10, 256 << 10):
        b[o:o + (64 << 10)] = sealed(regions.ljust(64 << 10, b"\0"))
    values = [struct.pack("<II", M, 0), struct.pack("<Q", size), struct.pack("<I", sector), struct.pack("<I", sector), uuid.uuid4().bytes_le]
    at, b[2 * M:2 * M + 12] = 0x10000, b"metadata" + struct.pack("<HH", 0, len(ITEMS))
    for k, (g, n, flags) in enumerate(ITEMS):
        b[2 * M + 32 + 32 * k:2 * M + 64 + 32 * k] = uuid.UUID(g).bytes_le + struct.pack("<IIII", at, n, flags, 0)
        b[2 * M + at:2 * M + at + n] = values[k]
        at += n
    return b


def write(dest, size, sector, blocks, creator="corpus"):
    """blocks: the disk's MiB in turn, each of M bytes."""
    count, ratio = -(-size // M), (sector << 23) // M
    length = -(-8 * (count + (count - 1) // ratio) // M) * M
    bat, at, zero = [0] * (length // 8), 3 * M + length, bytes(M)
    with open(dest, "xb") as f:
        f.seek(at)
        for k, b in enumerate(blocks):
            if b != zero:
                bat[k + k // ratio] = at | 6
                f.write(b)
                at += M
        f.truncate(at)
        f.seek(0)
        f.write(head(size, sector, length, creator) + struct.pack("<%dQ" % len(bat), *bat))


def wrap(volume, dest, sector=512, bare=False, signature=None, creator="corpus"):
    """The SHA-256 of the volume."""
    n, seen = os.path.getsize(volume), hashlib.sha256()
    if n % sector:
        raise ValueError("the volume is no whole number of sectors")

    def blocks():
        if not bare:
            first = bytearray(M)
            first[440:444] = signature or os.urandom(4)
            first[446:462] = struct.pack("<B3sB3sII", 0, b"\xfe\xff\xff", 7, b"\xfe\xff\xff", M // sector, n // sector)
            first[510:512] = b"\x55\xaa"
            yield bytes(first)
        with open(volume, "rb") as f:
            for b in iter(lambda: f.read(M), b""):
                seen.update(b)
                yield b.ljust(M, b"\0")
    write(dest, n if bare else -(-(M + n) // M) * M + M, sector, blocks(), creator)
    return seen.hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("volume")
    p.add_argument("disk")
    p.add_argument("--sector", type=int, default=512, choices=(512, 4096))
    p.add_argument("--bare", action="store_true")
    p.add_argument("--signature", type=bytes.fromhex)
    a = p.parse_args()
    try:
        print(wrap(a.volume, a.disk, a.sector, a.bare, a.signature))
    except ValueError as e:
        sys.exit(print(f"wrap_vhdx: {e}", file=sys.stderr) or 2)


if __name__ == "__main__":
    main()
