#!/usr/bin/env python3
"""Move `not-detected` out of cases (record-format section 7, A3, user 2026-12-12).

Usage:
    python tools/corpus/common/migrate-case-words.py catalog/<fs>/cases.jsonl [--check]

In a case, `expected.reader: not-detected` becomes `reads-as-valid` and `expected.checker: not-detected` becomes `no-change`
(silence is the valid reading; the word `not-detected` is for invariants only). Records of every status are rewritten, changed
lines only. Prints one line of counts and the IDs changed.
"""
import argparse
import json
import sys

MAP = {"reader": "reads-as-valid", "checker": "no-change"}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    out, ids = [], []
    with open(args.file, encoding="utf-8", newline="") as f:
        lines = f.read().split("\n")
    for line in lines:
        if line.strip():
            r = json.loads(line)
            ex = r.get("expected")
            ch = False
            if isinstance(ex, dict):
                for k, w in MAP.items():
                    if ex.get(k) == "not-detected":
                        ex[k] = w
                        ch = True
            if ch:
                ids.append(r["id"])
                line = json.dumps(r, ensure_ascii=False)
        out.append(line)
    if ids and not args.check:
        with open(args.file, "w", encoding="utf-8", newline="") as f:
            f.write("\n".join(out))
    print(f"changed={len(ids)}", " ".join(ids))
    return 1 if args.check and ids else 0


if __name__ == "__main__":
    sys.exit(main())
