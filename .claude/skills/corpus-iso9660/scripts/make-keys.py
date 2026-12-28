#!/usr/bin/env python3
"""Write keys.tsv (columns `key tool kind pointer`) from the recipe lists (rules.md section 4).

Usage: python make-keys.py --lists .corpus-work/iso9660/lists/recipe --out catalog/iso9660/keys.tsv
Needs tool-options.tsv and mount-options.tsv in --lists. Tool options: `<tool>:<option>` (kind option). Mount options:
`mount:<option>` (kind option). Environment variables: `<tool>:env` (kind env; value NAME=value). Configuration keys of the
rc files: `<file>:<KEY>` (kind config). env and config rows are not in the lists: they are fixed below, with their pointers.
Self-check counts the distinct groups a second way; exits non-zero on a mismatch, a missing file or an empty pointer.
"""
import argparse
import csv
import sys
from pathlib import Path

GI = "cdrkit:genisoimage/genisoimage.c"
MK = "schilytools:mkisofs/mkisofs.c"
PX = "libisoburn:xorriso/parse_exec.c"

ENV = [  # tool, pointer (the pointer line reads the variables named in the comment)
    ("genisoimage", GI + ":993"),  # GENISOIMAGERC, MKISOFSRC (995)
    ("mkisofs", MK + ":1529"),     # MKISOFSRC
    ("xorriso", PX + ":2730"),     # SOURCE_DATE_EPOCH, MKISOFSRC (2684)
    ("xorrisofs", PX + ":2684"),   # MKISOFSRC, SOURCE_DATE_EPOCH (2730)
]
RC = ["PREP", "PUBL", "APPI", "COPY", "BIBL", "ABST", "VOLS", "VOLI", "SYSI", "HFS_TYPE", "HFS_CREATOR"]


def rows_of(p):
    with open(p, encoding="utf-8", newline="") as f:
        r = list(csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
    return [dict(zip(r[0], x)) for x in r[1:] if x]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lists", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    L = Path(a.lists)
    files = ("tool-options.tsv", "mount-options.tsv")
    rows = {}
    for name in files:
        for c in rows_of(L / name):
            g = c["group"]
            if ":" not in g:
                print(f"no tool in group {g!r} of {name}")
                return 1
            rows.setdefault(g, (g.split(":", 1)[0], "option", c["ref"]))
    listed = len(rows)
    for tool, ptr in ENV:
        rows[f"{tool}:env"] = (tool, "env", ptr)
    for i, k in enumerate(RC):
        rows[f".genisoimagerc:{k}"] = ("genisoimage", "config", f"{GI}:{275 + i if i < 9 else 285 + i - 9}")
        rows[f".mkisofsrc:{k}"] = ("mkisofs", "config", f"{MK}:{354 + i if i < 9 else 364 + i - 9}")
    seen = {ln.split("\t")[1] for n in files for ln in (L / n).read_text(encoding="utf-8").split("\n")[1:] if ln}
    if len(seen) != listed or any(not r[2] for r in rows.values()):
        print(f"SELF-CHECK FAILED listed={listed} groups={len(seen)}")
        return 1
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("key\ttool\tkind\tpointer\n")
        for k in sorted(rows):
            f.write("\t".join((k,) + rows[k]) + "\n")
    kinds = [r[1] for r in rows.values()]
    print(f"keys={len(rows)} " + " ".join(f"{k}={kinds.count(k)}" for k in ("option", "env", "config")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
