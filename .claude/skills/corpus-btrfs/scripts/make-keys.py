#!/usr/bin/env python3
"""Write keys.tsv (record-format section 6) from the recipe lists of btrfs.

Usage (from the repository root): python make-keys.py [--lists .corpus-work/btrfs/lists/recipe] [--out keys.tsv]
Needs: tool-options.tsv and mount-options.tsv (columns item group value key ref how notes) in --lists.
Exits non-zero on a missing or malformed file, or when a tool of TOOLS has no option row.

Columns `key tool kind pointer`. `<tool>:-x` / `<tool>:--long` (kind option) for each program option of the standalone tools and of
`btrfs check` (values such as `-O no-holes` or `-d raid1` are values of the key, not keys); a long alias named in the notes
("long --nodesize") is a key too. The other `btrfs <sub>` commands and their flags are actions, not keys. `mount:<option>`
(kind option) for each mount option name, plus `mount:no<option>` for the negatable ones. No env row, no ioctl row.
"""
import argparse
import csv
import re
import sys
from pathlib import Path

TOOLS = {"mkfs.btrfs", "btrfstune", "btrfs-convert", "btrfs-image", "btrfs-select-super", "btrfs-find-root",
         "btrfs-map-logical", "btrfs-corrupt-block", "btrfs check"}
HEAD = ["item", "group", "value", "key", "ref", "how"]


def read(path):
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
    if not rows or rows[0][:6] != HEAD:
        sys.exit(f"unexpected header in {path}")
    return [r + [""] * (7 - len(r)) for r in rows[1:] if r and r[0]]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--lists", default=".corpus-work/btrfs/lists/recipe")
    ap.add_argument("--out", default="keys.tsv")
    args = ap.parse_args()
    rows = {}
    tool_rows = read(Path(args.lists) / "tool-options.tsv")
    for item, group, value, _, ref, how, notes in tool_rows:
        if item not in TOOLS or not group.startswith("-"):
            continue
        rows.setdefault(f"{item}:{group}", (item, "option", ref))
        m = re.search(r"\blong (--[A-Za-z0-9-]+)", notes)
        if m:
            rows.setdefault(f"{item}:{m.group(1)}", (item, "option", ref))
    missing = TOOLS - {t for t, _, _ in rows.values()}
    if missing:
        sys.exit(f"tools with no option row: {sorted(missing)}")
    n_tool = len(rows)
    names = set()
    for r in read(Path(args.lists) / "mount-options.tsv"):
        name = r[0].rstrip("=")
        names.add(name)
        rows.setdefault(f"mount:{name}", ("mount", "option", r[4]))
        for neg in re.findall(r"also (no\w+)", r[6]):
            names.add(neg)
            rows.setdefault(f"mount:{neg}", ("mount", "option", r[4]))
    n_mount = sum(1 for k in rows if k.startswith("mount:"))
    # self-check: count a second way (set of (item, group) pairs, long aliases apart)
    pairs = {(r[0], r[1]) for r in tool_rows if r[0] in TOOLS and r[1][:1] == "-"}
    pairs |= {(r[0], a) for r in tool_rows if r[0] in TOOLS and r[1][:1] == "-"
              for a in re.findall(r"\blong (--[A-Za-z0-9-]+)", r[6])}
    if len(pairs) != n_tool or len(names) != n_mount:
        sys.exit(f"self-check: tool {len(pairs)} vs {n_tool}, mount {len(names)} vs {n_mount}")
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("key\ttool\tkind\tpointer\n")
        for key in sorted(rows):
            tool, kind, ref = rows[key]
            f.write(f"{key}\t{tool}\t{kind}\t{ref}\n")
    print(f"keys={len(rows)} tool={n_tool} mount={n_mount}")


if __name__ == "__main__":
    main()
