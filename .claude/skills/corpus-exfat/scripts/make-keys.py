#!/usr/bin/env python3
"""Write keys.tsv (key tool kind pointer) from the recipe lists of the exFAT catalog.

Usage: python make-keys.py --lists <dir holding recipe/> --out <keys.tsv>
Needs: Python 3.10+, recipe/tool-options.tsv and recipe/mount-options.tsv. Exits non-zero on any unreadable or unexpected input.
Keys: <tool>:<option> (short and long spellings), mount:<option> (Linux), <tool>:env. Operands and ioctls are actions, not keys.
"""
import argparse
import csv
import re
import sys
from pathlib import Path

# environment variables read by exfatprogs (lib/libexfat.c get_intbool_envvar and the callers of its two users)
ENV = [
    ("mkfs.exfat", "exfatprogs:lib/libexfat.c:2382"),
    ("fsck.exfat", "exfatprogs:fsck/fsck.c:2300"),
    ("dump.exfat", "exfatprogs:dump/dump.c:990"),
    ("exfat2img", "exfatprogs:exfat2img/exfat2img.c:1000"),
    ("defrag.exfat", "exfatprogs:defrag/defrag.c:1161"),
]
NEGATED = {"discard": "nodiscard", "zero_size_dir": "nozero_size_dir"}


def fail(msg):
    sys.exit(f"make-keys: {msg}")


def read(path):
    if not path.is_file():
        fail(f"missing {path}")
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
    if not rows or not {"item", "group", "value", "ref", "notes"} <= set(rows[0]):
        fail(f"unexpected columns or no rows in {path}")
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lists", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()
    out = {}

    def add(key, tool, kind, pointer):
        if key in out:
            fail(f"duplicate key {key}")
        out[key] = (key, tool, kind, pointer)

    options = read(a.lists / "recipe" / "tool-options.tsv")
    for r in options:
        if r["group"] == "operand":
            continue
        if r["group"] != "option":
            fail(f"unknown group {r['group']!r}")
        tool, opt = r["item"], r["value"]
        add(f"{tool}:{opt}", tool, "option", r["ref"])
        long = re.match(r"long (--[A-Za-z0-9-]+)", r["notes"])
        if long and long.group(1) != opt:
            add(f"{tool}:{long.group(1)}", tool, "option", r["ref"])
    for r in read(a.lists / "recipe" / "mount-options.tsv"):
        if r["item"] == "mount":
            add(f"mount:{r['value']}", "mount", "option", r["ref"])
            if r["value"] in NEGATED:
                add(f"mount:{NEGATED[r['value']]}", "mount", "option", r["ref"])
        else:
            add(f"{r['item']}:{r['value']}", r["item"], "option", r["ref"])
    for tool, pointer in ENV:
        add(f"{tool}:env", tool, "env", pointer)

    # self-check, counted a second way: every option row of both lists has its key
    want = {f"{r['item']}:{r['value']}" for r in options if r["group"] == "option"}
    want |= {f"{r['item']}:{r['value']}" for r in read(a.lists / "recipe" / "mount-options.tsv")}
    if want - set(out):
        fail(f"keys missing: {sorted(want - set(out))[:5]}")
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with a.out.open("w", encoding="utf-8", newline="\n") as f:
        f.write("key\ttool\tkind\tpointer\n")
        f.writelines("\t".join(v) + "\n" for v in out.values())
    kinds = [v[2] for v in out.values()]
    print(f"keys {len(out)}: option {kinds.count('option')}, env {kinds.count('env')}")


if __name__ == "__main__":
    main()
