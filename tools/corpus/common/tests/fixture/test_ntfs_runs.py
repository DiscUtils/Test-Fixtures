#!/usr/bin/env python3
"""Tests of the NTFS tally's `ntfs:run.minus_one`: an offset of a run list that comes to cluster -1.
Run: python tools/corpus/common/tests/fixture/test_ntfs_runs.py   (stdlib only; exit 1 on a failed expectation)"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import tally_ntfs as t  # noqa: E402

checks = 0
failures = 0


def check(name, cond):
    global checks, failures
    checks += 1
    if not cond:
        failures += 1
        print(f"FAIL {name}")


def attr(runs):
    """A non-resident attribute header with the mapping pairs offset 64 and `runs`."""
    head = bytearray(64)
    struct.pack_into("<H", head, 32, 64)
    return bytes(head) + bytes.fromhex(runs) + b"\0"


check("the first run of $Bad on NTFS 1.2", t.minus_one(attr("12 C0 7D FF")))
check("-1 reached by a delta", t.minus_one(attr("11 01 05 11 01 FA")))
check("a hole without an offset", not t.minus_one(attr("02 FF 0F")))
check("an offset of -1 that comes to another cluster", not t.minus_one(attr("11 01 05 11 01 FF")))
check("plain runs", not t.minus_one(attr("21 10 00 01")))

print(f"{checks} checks, {failures} failure(s)")
sys.exit(1 if failures else 0)
