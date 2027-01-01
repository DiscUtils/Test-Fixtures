#!/usr/bin/env python3
"""The up-case tables that designs give to `mkfs.exfat --upcase=$UPCASE/<name>.bin`, written to scripts/upcase/ and compared with the checksums that
the records state: make-upcase.py EXFATPROGS_SOURCE [FATFS_TABLE_BIN]. The recommended table comes from exfatprogs include/upcase_table.h; fatfs.bin is
the table that FatFs R0.16 f_mkfs makes, and is only checked. Python 3.9+, standard library only."""
import re
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
OUT = HERE / "upcase"


def words(*x):
    return struct.pack(f"<{len(x)}H", *x)


def main():
    text = (Path(sys.argv[1]) / "include" / "upcase_table.h").read_text(encoding="utf-8")
    body = text[text.index("{") + 1:text.index("}", text.index("{"))]
    t = bytes(int(x, 16) for x in re.findall(r"0x([0-9A-Fa-f]{2})\b", body))
    OUT.mkdir(exist_ok=True)
    (OUT / "recommended.bin").write_bytes(t)
    from exfatread import expand, sum32
    full = expand(t)[0]
    e9, split = list(full), list(full[:0x800])
    e9[0xE9], split[0xA1] = 0xE9, 0xA2
    at = 0                                                     # the byte of a literal mapping: the runs before it are 4 bytes each
    w = struct.unpack(f"<{len(t) // 2}H", t)
    i = k = 0
    while i < 0xE9:
        i, k = (i + w[k + 1], k + 2) if w[k] == 0xFFFF else (i + 1, k + 1)
    at = 2 * k
    made = {"recommended": (t, 0xE619D30D), "literal": (words(*full), None), "e9": (t[:at] + words(0xE9) + t[at + 2:], None),
            "scattered": (words(*split, 0xFFFF, 0xF741, 0xFF21, 0xFFFF, 0x00BE), None),
            "run-of-none": (t[:196] + words(0xFFFF, 0) + t[196:], 0x1841D30E), "run-first": (words(0xFFFF, 0x61) + t[194:], 0x4F772863),
            "run-over-sectors": (words(*[0xFFFF, 1] * 63) + words(*full[0x3F:0xC0]) + words(0xFFFF, 0x20) + t[448:], 0x44198974)}
    if len(sys.argv) > 2:
        (OUT / "fatfs.bin").write_bytes(Path(sys.argv[2]).read_bytes())
    if (OUT / "fatfs.bin").is_file():
        made["fatfs"] = ((OUT / "fatfs.bin").read_bytes(), 0x38F509B0)
    bad = 0
    for name, (b, want) in made.items():
        (OUT / f"{name}.bin").write_bytes(b)
        s, faults = sum32(b), expand(b)[1]
        wrong = want is not None and s != want or faults
        bad += bool(wrong)
        print(f"{name}\t{len(b)} bytes\t{s:08x}" + (f"\tWRONG: {want} {faults}" if wrong else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
