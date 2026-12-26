#!/usr/bin/env python3
"""Gate of an inv-enumerate pass-1 unit: every row of its invariant lists is accounted for.

A row (its `key` column) is accounted for when a stub in <dir>/out.jsonl names it in `anchors`, or <dir>/rows.tsv has a line
`key<TAB>what` (an existing invariant ID, `other-area:<area>`, `memory`, or `not-relevant: <reason>`).

Usage:  python tools/corpus/common/inv-rows-check.py --dir <unit folder> LIST.tsv [LIST.tsv ...]
Prints one line: `rows: <n> listed, <k> accounted for` and exit 0, or the first 10 unaccounted keys and exit 1.
"""
import argparse
import csv
import json
import sys
from pathlib import Path


def keys_of(path):
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f, delimiter="\t"))
    if not rows or "key" not in rows[0]:
        sys.exit(f"{path}: no header with a `key` column")
    k = rows[0].index("key")
    return [r[k] for r in rows[1:] if len(r) > k and r[k].strip()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("lists", nargs="+")
    a = ap.parse_args()
    d = Path(a.dir)
    listed = [k for p in a.lists for k in keys_of(p)]
    named = set()
    out = d / "out.jsonl"
    if out.is_file():
        for line in out.read_text(encoding="utf-8").splitlines():
            if line.strip():
                named.update(json.loads(line).get("anchors", []))
    rows = d / "rows.tsv"
    if rows.is_file():
        for line in rows.read_text(encoding="utf-8").splitlines():
            parts = line.split("\t", 1)
            if len(parts) == 2 and parts[1].strip():
                named.add(parts[0])
    missing = [k for k in dict.fromkeys(listed) if k not in named]
    total = len(set(listed))
    if missing:
        print(f"rows: {total} listed, {total - len(missing)} accounted for, {len(missing)} not (a stub's anchors or rows.tsv):")
        for k in missing[:10]:
            print(f"  {k}")
        sys.exit(1)
    print(f"rows: {total} listed, {total} accounted for")


if __name__ == "__main__":
    main()
