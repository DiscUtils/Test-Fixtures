#!/usr/bin/env python3
"""Gives a stored VHDX logical sectors of 4096 bytes: qemu-img writes and opens none but 512. The disk's bytes stay the same.

    sector-4k.py FILE.vhdx...     changes each file in place; a file that has 4096-byte sectors already is left as it is

For lvm-label-4k-sectors: run it on the stored image after build-design.sh, then put its new size and SHA-256 into the manifest. The block
table has a sector bitmap entry after every 2^23 * sector / block entries, so its entries move, too. fixturelib.unpack_image reads such a
file when the disk has 64 GiB or more; build-design.sh ends in `qemu-img info`, which does not. Python 3.9+, standard library only."""
import sys
import uuid

BAT, META = "2dc27766-f623-4200-9d64-115e9bfd4a08", "8b7ca206-4790-4b9a-b8fe-575f050f886e"
PARAMS, SIZE = "caa16737-fa36-4d43-b3b6-33f0aa44e76b", "2fa54224-cd1b-4876-b211-5dbed83bf4b8"
LOGICAL, PHYSICAL = "8141bf1d-a96f-4709-ba47-f233a8faab5f", "cda348c7-445d-4471-9cc9-e9885251c556"


def convert(path, to=4096):
    with open(path, "r+b") as f:
        def at(offset, n):
            f.seek(offset)
            return f.read(n)

        def table(offset, magic, head, entry, count):
            raw = at(offset, 0x10000)
            if raw[:len(magic)] != magic:
                raise SystemExit(f"{path}: no {magic!r} at {offset}")
            n = int.from_bytes(raw[count[0]:count[1]], "little")
            return {str(uuid.UUID(bytes_le=raw[i:i + 16])): raw[i + 16:i + entry] for i in range(head, head + 32 * n, 32)}
        for h in (0x10000, 0x20000):
            if any(at(h, 64)[48:64]):
                raise SystemExit(f"{path}: its log is not empty")
        region = table(0x30000, b"regi", 16, 32, (8, 12))
        bat, meta = (int.from_bytes(region[g][:8], "little") for g in (BAT, META))
        length = int.from_bytes(region[BAT][8:12], "little")
        item = {k: meta + int.from_bytes(v[:4], "little") for k, v in table(meta, b"metadata", 32, 32, (10, 12)).items()}
        block, size = int.from_bytes(at(item[PARAMS], 4), "little"), int.from_bytes(at(item[SIZE], 8), "little")
        old = int.from_bytes(at(item[LOGICAL], 4), "little")
        if old == to:
            return False
        if at(item[PARAMS], 8)[4] & 2 or size % to:
            raise SystemExit(f"{path}: has a parent, or is no whole number of sectors")
        count, was, now = -(-size // block), (old << 23) // block, (to << 23) // block
        raw, out = at(bat, length), bytearray(length)
        for i in range(count):
            a, b = 8 * (i + i // was), 8 * (i + i // now)
            out[b:b + 8] = raw[a:a + 8]
        for where, data in ((bat, out), (item[LOGICAL], to.to_bytes(4, "little")), (item[PHYSICAL], to.to_bytes(4, "little"))):
            f.seek(where)
            f.write(data)
    return True


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1].startswith("-"):
        sys.exit(__doc__)
    for p in sys.argv[1:]:
        print(f"{p}: {'4096-byte sectors now' if convert(p) else 'has them already'}")
