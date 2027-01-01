#!/usr/bin/env python3
"""Write catalog/fat/keys.tsv from the recipe lists (record-format section 6).

Run from the repository root (needs only Python 3, no source tree; the lists are already made at the pinned tags):
    python .claude/skills/corpus-fat/scripts/make-keys.py [--lists .corpus-work/fat/lists/recipe] [--out catalog/fat/keys.tsv] [--at-tag TAG]

Columns `key tool kind pointer`. `<tool>:<option>` (kind option) for each option row of tool-options.tsv (group starts with `-` or `/`);
`<tool>:env` (env) for tools with env rows; `mtoolsrc:<key>` (config) for mtoolsrc rows; `mount:<option>` (option) for each mount
option of mount-options.tsv, plus one row `mount`. --at-tag: the lists are those of the pinned tags; accepted for the survey
(the value is only reported). Exits non-zero on a missing/short input or a failed self-check.
"""
import argparse
import sys
from pathlib import Path


def read(path):
    lines = Path(path).read_text(encoding="utf-8").split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    head = lines[0].split("\t")
    return [dict(zip(head, ln.split("\t"))) for ln in lines[1:]], len(lines) - 1


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--lists", default=".corpus-work/fat/lists/recipe")
    ap.add_argument("--out", default="catalog/fat/keys.tsv")
    ap.add_argument("--at-tag", default=None)
    a = ap.parse_args()
    lists = Path(a.lists)
    rows = {}
    tool_rows, n_tool = read(lists / "tool-options.tsv")
    mount_rows, n_mount = read(lists / "mount-options.tsv")
    if n_tool < 100 or n_mount < 10:
        sys.exit("input lists too short")
    for c in tool_rows:
        item, group = c["item"], c["group"]
        if not group:
            sys.exit(f"row without group: {c}")
        if group == "env":
            key, kind, tool = f"{item}:env", "env", item
        elif group == "mtoolsrc":
            key, kind, tool = f"mtoolsrc:{c['value']}", "config", "mtoolsrc"
        elif group[0] in "-/":
            key, kind, tool = f"{item}:{group}", "option", item
        else:
            sys.exit(f"unknown group {group!r} of {item}")
        rows.setdefault(key, (tool, kind, c["ref"]))
    for c in mount_rows:
        if not c["group"]:
            sys.exit(f"mount row without option: {c}")
        rows.setdefault(f"mount:{c['group']}", ("mount", "option", c["ref"]))
    rows["mount"] = ("mount", "option", mount_rows[0]["ref"])
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("key\ttool\tkind\tpointer\n")
        for key in sorted(rows):
            f.write(f"{key}\t" + "\t".join(rows[key]) + "\n")
    # self-check: count distinct (tool, group/value) pairs a second way
    exp = {(c["item"], c["group"]) for c in tool_rows if c["group"] not in ("mtoolsrc",)}
    exp |= {("mtoolsrc", c["value"]) for c in tool_rows if c["group"] == "mtoolsrc"}
    exp_n = len(exp) + len({c["group"] for c in mount_rows}) + 1
    got = sum(1 for _ in open(a.out, encoding="utf-8")) - 1
    if got != exp_n:
        sys.exit(f"self-check failed: wrote {got}, expected {exp_n}")
    kinds = {}
    for _, k, _ in rows.values():
        kinds[k] = kinds.get(k, 0) + 1
    print(f"keys={got} {kinds}" + (f" at-tag={a.at_tag}" if a.at_tag else ""))


if __name__ == "__main__":
    sys.exit(main())
