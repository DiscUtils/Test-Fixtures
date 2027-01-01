#!/usr/bin/env python3
"""Tests of the NTFS tally's boot_facts: a BitLocker OEM id is NTFS-CHK-BOOT-009 (not -DMG-BOOT-007), an image shorter than the volume is NTFS-DMG-BOOT-008.
Run: python tools/corpus/common/tests/fixture/test_ntfs_boot.py   (stdlib only; exit 1 on a failed expectation)"""
import struct
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import tally_ntfs as t  # noqa: E402

failures = 0


def boot(oem=b"NTFS    ", length=64 * 512, sectors=63):
    b = bytearray(512)
    b[3:11] = oem
    struct.pack_into("<HB", b, 11, 512, 1)
    struct.pack_into("<QQQ", b, 40, sectors, 4, 2)
    b[64] = 1
    b[68] = 1
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "x.img"
        p.write_bytes(bytes(b) + bytes(length - 512))
        return t.boot_facts(p)


def broken(r):
    out = r[1] if isinstance(r, tuple) else r
    return set(out) if not isinstance(out, dict) else set(out.get("ntfs:vol.broken", []))


def has(name, r, case, want):
    global failures
    s = repr(r)
    if (case in s) != want:
        failures += 1
        print(f"FAIL {name}: {case} {'missing' if want else 'present'} in {s[:200]}")


has("plain", boot(), "NTFS-CHK-BOOT-009", False)
has("bitlocker id", boot(oem=b"-FVE-FS-"), "NTFS-CHK-BOOT-009", True)
has("bitlocker id is no damaged boot sector", boot(oem=b"-FVE-FS-"), "NTFS-DMG-BOOT-007", False)
has("other id", boot(oem=b"MSDOS5.0"), "NTFS-DMG-BOOT-007", True)
has("whole image", boot(), "NTFS-DMG-BOOT-008", False)
has("cut image", boot(length=40 * 512), "NTFS-DMG-BOOT-008", True)
print("failures" if failures else "ok", failures)
sys.exit(1 if failures else 0)
