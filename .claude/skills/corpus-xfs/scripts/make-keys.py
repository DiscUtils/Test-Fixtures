#!/usr/bin/env python3
"""Write catalog/xfs/keys.tsv from the recipe lists (record-format section 6).

Usage: python make-keys.py [--lists .corpus-work/xfs/lists/recipe] [--out catalog/xfs/keys.tsv]
Needs: mount-options.tsv and tool-options.tsv (columns item group value key ref how notes) in --lists. Exits non-zero on a missing or malformed file.

Columns `key tool kind pointer`. `<tool>:-x` (kind option) for each program option of a tool (mkfs.xfs: the getopt letters and
--unsupported; suboptions such as `-d agcount=4` are values of the key `mkfs.xfs:-d`, not keys). `mkfs.xfs.conf:<section>/<key>`
(kind config) for the mkfs.xfs config-file keys. Subcommand rows (xfs_db, xfs_io, xfs_quota, xfs_spaceman commands and their own
flags) are actions, not keys. The recipe lists have no environment variable row, so no `:env` row. `mount:<option>` (kind option) for each row of
mount-options.tsv (duplicate names such as dax flag/enum are one key). Ioctls are not keys (xfs_io commands name them). Self-check: counts the expected rows a second way (awk-like filter) and compares.
"""
import argparse
import csv
import sys
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--lists", default=".corpus-work/xfs/lists/recipe")
    ap.add_argument("--out", default="catalog/xfs/keys.tsv")
    args = ap.parse_args()
    rows = {}
    with open(Path(args.lists) / "tool-options.tsv", encoding="utf-8", newline="") as f:
        rd = list(csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
    head = rd[0]
    if head[:6] != ["item", "group", "value", "key", "ref", "how"]:
        sys.exit(f"unexpected header {head}")
    for r in rd[1:]:
        c = dict(zip(head, r + [""] * (len(head) - len(r))))
        item, group, value, how, ref = c["item"], c["group"], c["value"], c["how"], c["ref"]
        if item == "mkfs.xfs:config":
            if group and value:
                rows.setdefault(f"mkfs.xfs.conf:{group}/{value}", ("mkfs.xfs.conf", "config", ref))
        elif item == "mkfs.xfs" and how == "define":
            rows.setdefault(f"mkfs.xfs:-{group}", (item, "option", ref))
        elif item == "mkfs.xfs" and group.startswith("--"):
            rows.setdefault(f"mkfs.xfs:{group}", (item, "option", ref))
        elif how == "getopt" and group.startswith("-") and not value:
            rows.setdefault(f"{item}:{group}", (item, "option", ref))
    mp = Path(args.lists) / "mount-options.tsv"
    with open(mp, encoding="utf-8", newline="") as f:
        mrd = list(csv.reader(f, delimiter="	", quoting=csv.QUOTE_NONE))
    if not mrd or mrd[0][:6] != ["item", "group", "value", "key", "ref", "how"]:
        sys.exit(f"unexpected header in {mp}")
    for r in mrd[1:]:
        if r and r[0]:
            rows.setdefault(f"mount:{r[0]}", ("mount", "option", r[4] if len(r) > 4 else ""))
    n_mount = len({r[0] for r in mrd[1:] if r and r[0]})
    if n_mount != sum(1 for k in rows if k.startswith("mount:")):
        sys.exit("self-check: mount rows differ")
    # self-check: count a second way
    n_conf = sum(1 for r in rd[1:] if r[0] == "mkfs.xfs:config" and r[1] and len(r) > 2 and r[2])
    n_conf_rows = sum(1 for k in rows if k.startswith("mkfs.xfs.conf:"))
    if n_conf != n_conf_rows:
        sys.exit(f"self-check: config rows {n_conf} vs {n_conf_rows} (duplicate keys?)")
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("key\ttool\tkind\tpointer\n")
        for key in sorted(rows):
            tool, kind, ref = rows[key]
            f.write(f"{key}\t{tool}\t{kind}\t{ref}\n")
    print(f"keys={len(rows)} config={n_conf_rows} mount={n_mount}")


if __name__ == "__main__":
    main()
