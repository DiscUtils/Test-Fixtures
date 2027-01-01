#!/usr/bin/env python3
"""Tests for tally_btrfs.py: the helpers and vocabulary, on bytes made here; nothing reads an image.
Run: python tools/corpus/common/tests/fixture/test_tally_btrfs.py   (stdlib only; exit 1 on a failed expectation)"""
import struct
import sys
from pathlib import Path

COMMON = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(COMMON))
import tally_btrfs as tb  # noqa: E402

failed = []


def check(what, got, want):
    if got != want:
        failed.append(f"{what}: {got!r}, wanted {want!r}")


def acl(version, *entries):
    return struct.pack("<I", version) + b"".join(struct.pack("<HHI", tag, perm, qid) for tag, perm, qid in entries)


sound = acl(2, (1, 6, 0xFFFFFFFF), (2, 6, 1001), (4, 4, 0xFFFFFFFF), (8, 4, 2002), (16, 6, 0xFFFFFFFF), (32, 0, 0xFFFFFFFF))
check("a sound ACL", tb.acl_unknown_tags([sound]), 0)
check("first entry's tag 64", tb.acl_unknown_tags([acl(2, (64, 6, 0xFFFFFFFF), (32, 0, 0xFFFFFFFF))]), 1)
check("two unknown tags over two values", tb.acl_unknown_tags([acl(2, (0, 6, 0)), acl(2, (3, 6, 0), (1, 6, 0))]), 2)
check("another version is not counted (its own check)", tb.acl_unknown_tags([acl(3, (64, 6, 0))]), 0)
check("a value of broken length is not counted", tb.acl_unknown_tags([acl(2, (64, 6, 0)) + b"\0\0"]), 0)
check("an empty value", tb.acl_unknown_tags([b""]), 0)
check("vocabulary names the fact for objects", [(scope, src) for n, scope, src, _ in tb.VOCABULARY if n == "btrfs:xattr.acl_unknown_tag"], [("object", "computed")])

print("test_tally_btrfs: " + ("ok" if not failed else f"{len(failed)} failed"))
for f in failed:
    print("  " + f)
sys.exit(1 if failed else 0)
