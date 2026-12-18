#!/usr/bin/env python3
"""Migrate the reader words of record-format version 1 to version 2 (record-format section 14, SI-024).

Usage:
    python tools/corpus/common/migrate-reader-words.py catalog/<fs>/cases.jsonl catalog/<fs>/invariants.jsonl [--check] [--verbose]

Rewrites each `"reader"` or `"action"` value that is a version 1 word in place, as text, so every other byte of the line stays:
refuse-mount and refuses-attach become refuses, mount-ro-only and attaches-read-only read-only-only, remount-ro goes-read-only,
read-range-fails error-on-access. An invariant entry whose path is still implied by the old word (refuses-attach without a path)
gets no path added: the lint and the fix pass decide that. --check changes nothing and exits 1 when a word is left.
Prints one line: the words changed per file; --verbose adds one line per change.
"""
import argparse
import re
import sys
from collections import Counter

OLD = {"refuse-mount": "refuses", "refuses-attach": "refuses", "mount-ro-only": "read-only-only",
       "attaches-read-only": "read-only-only", "remount-ro": "goes-read-only", "read-range-fails": "error-on-access"}
WORD = re.compile(r'("(?:reader|action)"\s*:\s*)"(' + "|".join(map(re.escape, OLD)) + r')"')


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="+")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()
    summary = []
    for path in args.files:
        with open(path, encoding="utf-8", newline="") as f:
            text = f.read()
        counts = Counter(m.group(2) for m in WORD.finditer(text))
        if args.verbose:
            for n, line in enumerate(text.splitlines(), 1):
                for m in WORD.finditer(line):
                    print(f"{path}:{n}: {m.group(2)} -> {OLD[m.group(2)]}")
        if counts and not args.check:
            with open(path, "w", encoding="utf-8", newline="") as f:
                f.write(WORD.sub(lambda m: f'{m.group(1)}"{OLD[m.group(2)]}"', text))
        summary.append(f"{path}: {sum(counts.values())}")
    print(("left: " if args.check else "changed: ") + "; ".join(summary))
    return 1 if args.check and any(not s.endswith(": 0") for s in summary) else 0


if __name__ == "__main__":
    sys.exit(main())
