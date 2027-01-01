#!/usr/bin/env python3
"""A wrong MBR reader for PARTITIONS-VAL-MBR-036: it takes every entry with a size as a partition, type 0x00 included, and refuses the table
when two of them overlap (the overlap test of uefi-spec 5.2.1 applied to a record that the same text lets it ignore).
Usage: wrong_zero_type.py RAW_IMAGE   prints the list or the refusal; exit 2 when it refuses."""
import sys

sec = open(sys.argv[1], "rb").read(512)
if sec[510:512] != b"\x55\xaa":
    print("no table"); sys.exit(2)
ents = []
for i in range(4):
    e = sec[446 + 16 * i:462 + 16 * i]
    start, size = int.from_bytes(e[8:12], "little"), int.from_bytes(e[12:16], "little")
    if size:
        ents.append((i + 1, e[4], start, size))
for a in ents:
    for b in ents:
        if a[0] < b[0] and a[2] < b[2] + b[3] and b[2] < a[2] + a[3]:
            print(f"refuses: entries {a[0]} and {b[0]} overlap"); sys.exit(2)
for n, t, s, z in ents:
    print(f"{n}: start {s} size {z} type 0x{t:x}")
