#!/usr/bin/env python3
"""Normalise `checksum` on field-edit routes and breaks to record-format version 2 (section 5, A6).

Usage:
    python tools/corpus/common/migrate-checksum.py catalog/<fs>/cases.jsonl catalog/<fs>/invariants.jsonl [--check] [--missing FILE]

A `checksum` that starts with recompute(d), stale, leave-stale or none becomes `recompute`, `leave-stale` or `none`; the prose that
followed goes to the end of `how` as "Checksum: <prose>." (unless `how` already holds it). A value that starts with none of them
(for example "stale if the base carries ...") is rewritten the same way by its first word when that word is stale or recompute*,
and listed otherwise. A field-edit route or break with no `checksum` is listed in --missing (default
.corpus-work/<fs>/checksum-missing.tsv; id, where), not guessed. Other bytes of each line are kept except the changed objects, so the
file is rewritten with json.dumps(ensure_ascii=False) of the changed lines only. Prints one line of counts.
"""
import argparse
import json
import re
import sys
from pathlib import Path

ENUM = ("recompute", "leave-stale", "none")
HEAD = re.compile(r"^\s*(recompute[sd]?|leave-stale|stale|none)\b[\s:,;.-]*(.*)$", re.S | re.I)
MAP = {"recompute": "recompute", "recomputed": "recompute", "recomputes": "recompute", "leave-stale": "leave-stale",
       "stale": "leave-stale", "none": "none"}


def fix_route(el, counts, miss, rid, where):
    if not isinstance(el, dict):
        return False
    if "edits" not in el and el.get("by") != "field-edit":
        return False
    if el.get("by", "field-edit") != "field-edit":
        return False
    v = el.get("checksum")
    if v is None:
        miss.append(f"{rid}\t{where}")
        counts["missing"] += 1
        return False
    if v in ENUM:
        return False
    m = HEAD.match(v) if isinstance(v, str) else None
    if not m:
        miss.append(f"{rid}\t{where}\tunparsed: {str(v)[:80]}")
        counts["unparsed"] += 1
        return False
    word = MAP[m.group(1).lower()]
    rest = m.group(2).strip()
    el["checksum"] = word
    if rest:
        how = el.get("how", "") or ""
        snippet = rest.rstrip(".")
        if snippet and snippet not in how:
            el["how"] = (how.rstrip() + (" " if how.strip() else "") + f"Checksum: {snippet}.").strip()
    counts[word] += 1
    return True


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="+")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--missing")
    args = ap.parse_args()
    from collections import Counter
    counts, miss = Counter(), []
    for path in args.files:
        out, changed = [], 0
        with open(path, encoding="utf-8", newline="") as f:
            lines = f.read().split("\n")
        for line in lines:
            if not line.strip():
                out.append(line)
                continue
            r = json.loads(line)
            ch = False
            if "build" in r and r["build"] is not None and "area" in r and "scenario" in r:
                routes = r["build"] if isinstance(r["build"], list) else [r["build"]]
                for i, rt in enumerate(routes):
                    ch |= fix_route(rt, counts, miss, r["id"], f"build[{i}]")
            if "break" in r and r["break"] is not None:
                els = r["break"] if isinstance(r["break"], list) else [r["break"]]
                for i, el in enumerate(els):
                    ch |= fix_route(el, counts, miss, r["id"], f"break[{i}]")
            if ch:
                changed += 1
                line = json.dumps(r, ensure_ascii=False)
            out.append(line)
        if changed and not args.check:
            with open(path, "w", encoding="utf-8", newline="") as f:
                f.write("\n".join(out))
        counts["lines:" + Path(path).name] = changed
    fs_dir = Path(args.files[0]).resolve().parent
    mp = Path(args.missing) if args.missing else fs_dir.parents[1] / ".corpus-work" / fs_dir.name / "checksum-missing.tsv"
    mp.parent.mkdir(parents=True, exist_ok=True)
    mp.write_text("\n".join(miss) + ("\n" if miss else ""), encoding="utf-8")
    print(" ".join(f"{k}={v}" for k, v in counts.items()), f"missing-list={mp}")
    return 1 if args.check and (miss or any(k in counts for k in ENUM)) else 0


if __name__ == "__main__":
    sys.exit(main())
