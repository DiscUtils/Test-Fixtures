#!/usr/bin/env python3
"""Write keys.tsv for SquashFS from the recipe lists (record-format section 6).

Usage (from the repository root):
    python make_keys.py [--lists .corpus-work/squashfs/lists/recipe] [--src SRC_ROOT] [--out keys.tsv] [--used cases.jsonl ...]

Columns `key tool kind pointer`:
  * `<tool>:<option>` (kind option) for the writers mksquashfs, sqfstar, gensquashfs, tar2sqfs and the readers unsquashfs,
    sqfs2tar, rdsquashfs (reader options are reader parameters); sqfsdiff (a reader-side tool in the list) is kept too.
    Compressor options are `mksquashfs:-Xbcj` style (the option as passed), for mksquashfs and sqfstar alike. A getopt
    tool's option has a row for its long form and one for its short letter (`gensquashfs:--pack-dir`, `gensquashfs:-D`).
  * `<tool>:env` (kind env) for tools that read environment variables (list rows, else a capped grep of getenv in the sources).
  * `kconfig:<SYMBOL>` (kind config) for kernel config symbols (CONFIG_ prefix dropped).
  * one row `mount` (kind option) stands for every mount option.
Build vocabulary, NOT keys: mksquashfs pseudo-file type letters, action names (mksquashfs-action), test names and test types,
compressor names (-comp values) and gensquashfs file-list keywords.
--used FILE...  prints the keys the records spell that no row has (one line). Exits non-zero on a missing or empty input.
"""
import argparse
import json
import re
import sys
from pathlib import Path

TOOLS = {"mksquashfs", "sqfstar", "gensquashfs", "tar2sqfs", "unsquashfs", "sqfs2tar", "rdsquashfs", "sqfsdiff"}
# Environment variables seen by a capped grep of getenv in squashfs-tools 4.7.5 and squashfs-tools-ng v1.3.2:
# (tool, pointer)  -- the pointer is the line of the getenv call.
ENV = [
    ("mksquashfs", "squashfs-tools:squashfs-tools/mksquashfs.c:6176 SOURCE_DATE_EPOCH (also SQFS_CMDLINE :6237, PAGER :6224)"),
    ("sqfstar", "squashfs-tools:squashfs-tools/mksquashfs.c:6176 SOURCE_DATE_EPOCH (sqfstar is mksquashfs in tar mode)"),
    ("unsquashfs", "squashfs-tools:squashfs-tools/unsquashfs.c:3810 SQFS_CMDLINE (also PAGER :3797)"),
    ("gensquashfs", "squashfs-tools-ng:lib/util/source_date_epoch.c:18 SOURCE_DATE_EPOCH (via lib/fstree/fstree.c)"),
    ("tar2sqfs", "squashfs-tools-ng:lib/util/source_date_epoch.c:18 SOURCE_DATE_EPOCH (via lib/fstree/fstree.c)"),
]


def table(path):
    p = Path(path)
    if not p.is_file():
        sys.exit(f"make_keys: missing input {p}")
    with open(p, encoding="utf-8") as f:
        head = f.readline().rstrip("\n").split("\t")
        rows = [dict(zip(head, ln.rstrip("\n").split("\t"))) for ln in f if ln.strip()]
    if not rows:
        sys.exit(f"make_keys: empty input {p}")
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--lists", default=".corpus-work/squashfs/lists/recipe")
    ap.add_argument("--src", default="", help="source root (unused: env rows are fixed above, checked by the unit)")
    ap.add_argument("--out", default="keys.tsv")
    ap.add_argument("--used", nargs="*", default=[])
    args = ap.parse_args()
    rows = {}
    for c in table(Path(args.lists) / "tool-options.tsv"):
        item, group = c["item"], c["group"]
        # compressor options are parsed by compressor_options(), which mksquashfs and sqfstar both call
        tools = ["mksquashfs", "sqfstar"] if group.startswith("mksquashfs-comp:") else [group]
        for tool in tools:
            if tool not in TOOLS or not item.startswith("-"):
                continue
            rows.setdefault(f"{tool}:{item}", (tool, "option", c["ref"]))
            # getopt tools: the row is the long form, its short letter is in the value as "(-x)"
            short = re.search(r"\((-[A-Za-z0-9])\)", c.get("value", ""))
            if item.startswith("--") and short:
                rows.setdefault(f"{tool}:{short.group(1)}", (tool, "option", c["ref"] + f" (short form of {item})"))
    for tool, ref in ENV:
        rows[f"{tool}:env"] = (tool, "env", ref)
    mount_ref = None
    for c in table(Path(args.lists) / "kernel-config.tsv"):
        if c["group"] == "kconfig" and c["item"].startswith("CONFIG_"):
            rows[f"kconfig:{c['item'][7:]}"] = ("kconfig", "config", c["ref"])
        elif c["group"] == "mount" and mount_ref is None:
            mount_ref = c["ref"]
    if mount_ref is None:
        sys.exit("make_keys: no mount option row in kernel-config.tsv")
    rows["mount"] = ("mount", "option", mount_ref)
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
