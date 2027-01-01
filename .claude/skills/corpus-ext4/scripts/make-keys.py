#!/usr/bin/env python3
"""Write catalog/ext4/keys.tsv from the recipe lists (record-format section 6, SI-094).

Usage:
    python .claude/skills/corpus-ext4/scripts/make-keys.py [--lists .corpus-work/ext4/lists/recipe] [--out catalog/ext4/keys.tsv] [--used cases.jsonl ...]

Columns `key tool kind pointer`. From the tool-option lists: `<tool>:<option>` (kind option) for a getopt letter or long option,
`<tool>:env` (env) for the tools that read variables, `<file>:<key>` (config) for mke2fs.conf and e2fsck.conf keys. Debugfs
commands are build methods, not keys; e2label's argument is an action. One extra row `mount` (kind option) stands for every mount
option. --used lists the keys the records spell that no row has (to stdout, one line).
"""
import argparse
import json
import re
import sys
from pathlib import Path

SKIP = {("debugfs", "command"), ("e2label", "newlabel")}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--lists", default=".corpus-work/ext4/lists/recipe")
    ap.add_argument("--out", default="catalog/ext4/keys.tsv")
    ap.add_argument("--used", nargs="*", default=[])
    args = ap.parse_args()
    rows = {}
    for name in ("tool-options-mke2fs.tsv", "tool-options-other.tsv"):
        with open(Path(args.lists) / name, encoding="utf-8") as f:
            head = f.readline().rstrip("\n").split("\t")
            for ln in f:
                c = dict(zip(head, ln.rstrip("\n").split("\t")))
                item, group = c["item"], c["group"]
                if (item, group) in SKIP or not group:
                    continue
                if item.endswith(".conf"):
                    key, kind = f"{item}:{group}", "config"
                elif group == "env":
                    key, kind = f"{item}:env", "env"
                elif group.startswith("-"):
                    key, kind = f"{item}:{group}", "option"
                else:
                    continue
                rows.setdefault(key, (item, kind, c["ref"]))
    with open(Path(args.lists) / "mount-options.tsv", encoding="utf-8") as f:
        head = f.readline().rstrip("\n").split("\t")
        ref = next(dict(zip(head, ln.rstrip("\n").split("\t")))["ref"] for ln in f if ln.startswith("mount\t"))
    rows["mount"] = ("mount", "option", ref)
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("key\ttool\tkind\tpointer\n")
        for key in sorted(rows):
            tool, kind, ref = rows[key]
            f.write(f"{key}\t{tool}\t{kind}\t{ref}\n")
    print(f"keys={len(rows)}")
    missing = set()
    for path in args.used:
        for ln in open(path, encoding="utf-8"):
            if not ln.strip():
                continue
            r = json.loads(ln)
            holders = [r] + [b for b in (r.get("build") if isinstance(r.get("build"), list) else [r.get("build")]) if isinstance(b, dict)]
            for h in holders:
                for k in ("requires", "excludes"):
                    for e in h.get(k) or []:
                        if "option" in e and e["option"] not in rows:
                            missing.add(e["option"])
                for v in h.get("variants") or []:
                    if isinstance(v, dict) and isinstance(v.get("setting"), str) and re.match(r"^[^:\s]+:\S+$", v["setting"]) \
                            and v["setting"] not in rows:
                        missing.add(v["setting"])
    if missing:
        print("used-without-row:", " ".join(sorted(missing)))


if __name__ == "__main__":
    sys.exit(main())
