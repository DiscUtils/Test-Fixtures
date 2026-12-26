#!/usr/bin/env python3
"""Write catalog/udf/keys.tsv from the recipe lists (rules.md section 4).

Usage: python make-keys.py [--lists .corpus-work/udf/lists/recipe] [--out catalog/udf/keys.tsv] [--used cases.jsonl ...]
Columns `key tool kind pointer`. Tool options: `<tool>:<option>` (kind option; wrudf shell commands kind command;
makefs-udf items become tool makefs). Linux mount options: `mount:<option>` (kind option, linux ones only; NetBSD ones
are `mount-netbsd:<option>`). ioctls are kind ioctl, key `ioctl:<name>`. Self-check counts distinct groups a second way.
"""
import argparse, csv, json, re, sys
from pathlib import Path

def rows_of(p):
    with open(p, encoding="utf-8", newline="") as f:
        r = list(csv.reader(f, delimiter="\t"))
    return [dict(zip(r[0], x)) for x in r[1:] if x]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lists", default=".corpus-work/udf/lists/recipe")
    ap.add_argument("--out", default="catalog/udf/keys.tsv")
    ap.add_argument("--used", nargs="*", default=[])
    a = ap.parse_args()
    L = Path(a.lists)
    rows = {}
    for c in rows_of(L / "tool-options.tsv"):
        g = c["group"]
        if not g or ":" not in g:
            continue
        tool, opt = g.split(":", 1)
        tool = {"makefs-udf": "makefs"}.get(tool, tool)
        kind = "command" if tool == "wrudf" else "option"
        rows.setdefault(f"{tool}:{opt}", (tool, kind, c["ref"]))
    for c in rows_of(L / "mount-options.tsv"):
        g = c["group"]
        if ":" not in g:
            continue
        fs, opt = g.split(":", 1)
        key = f"mount:{opt}" if fs == "linux" else f"mount-{fs}:{opt}"
        rows.setdefault(key, ("mount" if fs == "linux" else f"mount-{fs}", "option", c["ref"]))
    for c in rows_of(L / "ioctls.tsv"):
        if c["group"] == "defined":
            rows.setdefault(f"ioctl:{c['item']}", ("ioctl", "ioctl", c["ref"]))
    # self-check: distinct non-empty groups, counted a second way
    n = 0
    seen = set()
    for name in ("tool-options.tsv", "mount-options.tsv"):
        for ln in open(L / name, encoding="utf-8").read().splitlines()[1:]:
            g = ln.split("\t")[1]
            if ":" in g:
                seen.add((name, g.replace("makefs-udf", "makefs")))
    n = len(seen) + sum(1 for ln in open(L / "ioctls.tsv", encoding="utf-8").read().splitlines()[1:] if "\tdefined\t" in ln)
    if n != len(rows):
        print(f"SELF-CHECK FAILED rows={len(rows)} groups={n}")
        return 1
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("key\ttool\tkind\tpointer\n")
        for k in sorted(rows):
            t, kd, ref = rows[k]
            f.write(f"{k}\t{t}\t{kd}\t{ref}\n")
    print(f"keys={len(rows)}")
    missing = set()
    for path in a.used:
        for ln in open(path, encoding="utf-8"):
            if ln.strip():
                r = json.loads(ln)
                for e in (r.get("requires") or []) + (r.get("excludes") or []):
                    if isinstance(e, dict) and "option" in e and e["option"] not in rows:
                        missing.add(e["option"])
    if missing:
        print("used-without-row:", " ".join(sorted(missing)))

if __name__ == "__main__":
    sys.exit(main())
