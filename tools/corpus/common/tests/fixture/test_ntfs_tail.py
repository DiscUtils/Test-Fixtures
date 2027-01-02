#!/usr/bin/env python3
"""Tests of the NTFS tally's `ntfs:log.tail_newer`: a tail copy page of a 1.1 log that is newer than its home page.
Run: python tools/corpus/common/tests/fixture/test_ntfs_tail.py   (stdlib only; exit 1 on a failed expectation)"""
import struct
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import tally_ntfs as t  # noqa: E402

PAGE = 4096
v = types.SimpleNamespace(unfix=lambda b: True)
checks = 0
failures = 0


def check(name, cond):
    global checks, failures
    checks += 1
    if not cond:
        failures += 1
        print(f"FAIL {name}")


def log(*pages):
    """8 pages; each of `pages` is (page number, offset 8 (the home of a tail copy), last end LSN)."""
    data = bytearray(8 * PAGE)
    for n, home, lsn in pages:
        at = n * PAGE
        data[at:at + 4] = b"RCRD"
        struct.pack_into("<Q", data, at + 8, home)
        struct.pack_into("<Q", data, at + 32, lsn)
    return bytes(data)


HOME = 5 * PAGE
check("newer than its home page", t.tail_newer(v, log((2, HOME, 200), (5, 0, 100)), PAGE))
check("the second tail page counts too", t.tail_newer(v, log((3, HOME, 200), (5, 0, 100)), PAGE))
check("home page not written", t.tail_newer(v, log((2, HOME, 200)), PAGE))
check("the same as home", not t.tail_newer(v, log((2, HOME, 100), (5, 0, 100)), PAGE))
check("older than home", not t.tail_newer(v, log((2, HOME, 50), (5, 0, 100)), PAGE))
check("no tail page", not t.tail_newer(v, log((5, 0, 100)), PAGE))
check("a home that is no record page", not t.tail_newer(v, log((2, 2 * PAGE, 200)), PAGE))
check("a home past the end", not t.tail_newer(v, log((2, 8 * PAGE, 200)), PAGE))

print(f"{checks} checks, {failures} failure(s)")
sys.exit(1 if failures else 0)
