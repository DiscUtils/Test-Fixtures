#!/usr/bin/env python3
"""Write keys.tsv (record-format section 6) for lvm.

Usage: python make-keys.py [--lists .corpus-work/lvm/lists] [--out keys.tsv]
Needs only the lists/recipe/*.tsv files. Columns: key tool kind pointer.
Keys: `<command>:<option>` (lvm2 commands, from command-lines.in rows), `lvm.conf:<section>/<setting>`,
`<tool>:<option>` for thin-provisioning-tools and vdo. Positional args, (section) rows, dm table parameters and
segment types (values of lvcreate:--type) are not keys. The (args.h) rows define options without a command: not keys.
Exits non-zero on a missing list or a self-check mismatch.
"""
import argparse, csv, sys
from pathlib import Path


def rows(p):
    with open(p, newline="", encoding="utf-8") as f:
        r = csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE)
        head = next(r)
        return [dict(zip(head, x)) for x in r if x]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lists", default=".corpus-work/lvm/lists")
    ap.add_argument("--out", default="keys.tsv")
    a = ap.parse_args()
    rec = Path(a.lists) / "recipe"
    out = {}

    def add(key, tool, kind, ptr):
        out.setdefault(key, (tool, kind, ptr))

    for r in rows(rec / "lvm-commands.tsv"):
        if r["item"] == "(args.h)" or not r["group"].startswith("-"):
            continue
        add(f"{r['item']}:{r['group']}", r["item"], "option", r["ref"])
    for r in rows(rec / "lvm-config.tsv"):
        if r["value"] == "(section)" or r["group"].endswith("/"):
            continue
        add(f"lvm.conf:{r['item']}/{r['group']}", "lvm.conf", "config", r["ref"])
    for fn in ("tpt-options.tsv", "vdo-options.tsv"):
        for r in rows(rec / fn):
            if not r["group"].startswith("-"):
                continue
            tool = "thin-provisioning-tools" if r["item"] == "(engine)" else r["item"]
            add(f"{tool}:{r['group']}", tool, "option", r["ref"])
    if not out:
        sys.exit("no keys written")
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        f.write("key\ttool\tkind\tpointer\n")
        for k in sorted(out):
            f.write("\t".join((k,) + out[k]) + "\n")
    lines = Path(a.out).read_text(encoding="utf-8").splitlines()[1:]
    if len(lines) != len(out) or len({l.split("\t")[0] for l in lines}) != len(out):
        sys.exit("self-check failed")
    kinds = {}
    for v in out.values():
        kinds[v[1]] = kinds.get(v[1], 0) + 1
    print(f"keys {len(out)} {kinds}")


main()
