#!/usr/bin/env python3
"""Merge the `out.tsv` of map units (corpus-discover 3e) into catalog/<fs>/map.tsv.

Usage, from the repository root, after `number-stubs.py keys` has put the keys of the new candidates where their `K-` ids stood:
    python tools/corpus/common/merge-map.py --fs <fs> UNIT_DIR [...] [--dry-run]

Each UNIT_DIR's out.tsv has the header of map.tsv (`list key cases not_relevant_reason`). Its rows are added to map.tsv; a row
with a reason and an empty `cases` gets `not-relevant`. A key already in map.tsv, a key twice in the input, a row with neither
cases nor a reason, or a provisional `K-` ID left in `cases` stops the run (exit 2) and nothing is written. map.tsv is rewritten
sorted by list and key. Prints one line. Python 3.9+, stdlib only.
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import casebook  # noqa: E402

HEAD = list(casebook.MAP_COLUMNS)


def rows(p):
    lines = Path(p).read_text(encoding="utf-8").splitlines()
    if not lines or lines[0].split("\t")[:4] != HEAD:
        raise ValueError(f"{p}: header is not {' '.join(HEAD)}")
    return [(l.split("\t") + ["", "", "", ""])[:4] for l in lines[1:] if l.strip()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fs", required=True)
    ap.add_argument("units", nargs="+")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    mp = Path(f"catalog/{a.fs}/map.tsv")
    try:
        have = rows(mp) if mp.is_file() else []
        new = [(u, r) for u in a.units for r in rows(Path(u) / "out.tsv")]
    except (OSError, ValueError) as e:
        print(f"merge-map: {e}", file=sys.stderr)
        return 2
    seen = {(r[0], r[1]) for r in have}
    bad, added, filled = [], [], 0
    for u, r in new:
        k = (r[0], r[1])
        if k in seen:
            bad.append(f"{Path(u).name}: {r[0]} {r[1]} mapped twice")
            continue
        seen.add(k)
        if not r[2].strip():
            if not r[3].strip():
                bad.append(f"{Path(u).name}: {r[1]} has neither cases nor a reason")
                continue
            r[2] = "not-relevant"
            filled += 1
        if re.search(r"\bK-[A-Za-z0-9_.-]+-\d+\b", r[2]):
            bad.append(f"{Path(u).name}: {r[1]} still names a provisional ID (run number-stubs.py keys first)")
            continue
        added.append(r)
    if bad:
        print(f"merge-map: {len(bad)} problem(s): {bad[:5]}", file=sys.stderr)
        return 2
    if not a.dry_run:
        out = sorted(have + added, key=lambda r: (r[0], r[1]))
        mp.write_text("\t".join(HEAD) + "\n" + "".join("\t".join(r) + "\n" for r in out), encoding="utf-8", newline="\n")
    print(f"merge-map: {len(added)} row(s) added ({filled} marked not-relevant), {len(have) + len(added)} in map.tsv"
          + (" (dry run)" if a.dry_run else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
