#!/usr/bin/env python3
"""Write bytes into an image file at a computed offset: an invariant break on a file no format tool opens for writing (ext4: the
external journal device, which debugfs refuses, lib/ext2fs/openfs.c:297-300). Nothing is recomputed: a checksum over the edited
bytes is left stale, as a break record with `"checksum": "leave-stale"` says.

Usage:
    poke.py FILE OFFSET HEX [ELSE_HEX]

OFFSET is a decimal or 0x number, or a sum of them (`1024+56`: the superblock's byte 1024 plus the field's offset). HEX is the
bytes to write (`0000`, `0x5a`); with ELSE_HEX, when the stored bytes already equal HEX, ELSE_HEX (of the same length) is written
instead, so the edit always changes the file. The file's size never changes: an edit past its end is refused.

Prints one line: the offset, the old and the new bytes. Exit 0 when written, 2 on bad arguments. Python 3.9+, standard library
only.
"""
import sys


def number(text):
    return sum(int(p, 0) for p in text.split("+"))


def hexbytes(text):
    t = text[2:] if text.lower().startswith("0x") else text
    return bytes.fromhex(t)


def main(argv):
    if len(argv) not in (3, 4):
        print("usage: poke.py FILE OFFSET HEX [ELSE_HEX]", file=sys.stderr)
        return 2
    try:
        path, off, new = argv[0], number(argv[1]), hexbytes(argv[2])
        other = hexbytes(argv[3]) if len(argv) == 4 else None
    except ValueError as e:
        print(f"poke: {e}", file=sys.stderr)
        return 2
    if not new or (other is not None and len(other) != len(new)) or off < 0:
        print("poke: HEX is at least one byte, ELSE_HEX of its length, OFFSET not negative", file=sys.stderr)
        return 2
    with open(path, "r+b") as f:
        f.seek(0, 2)
        if off + len(new) > f.tell():
            print(f"poke: {off}+{len(new)} is past the end of {path} ({f.tell()} bytes)", file=sys.stderr)
            return 2
        f.seek(off)
        old = f.read(len(new))
        if old == new and other is not None:
            new = other
        f.seek(off)
        f.write(new)
    print(f"poke: offset {off}: {old.hex()} -> {new.hex()}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
