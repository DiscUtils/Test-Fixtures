#!/usr/bin/env python3
"""Map the anchor keys that candidate lines name, before the map units (corpus-discover 3e).

Usage, from the repository root:
    python tools/corpus/common/premap-anchors.py --fs <fs> [--lines FILE ...] [--dry-run]

For every key of the on-disk and invariant lists in .corpus-work/<fs>/lists/ that a candidate line names in `anchors`, adds a row
`list<TAB>key<TAB>candidate keys<TAB>` to catalog/<fs>/map.tsv, unless the key has a row there. A candidate that has a case name by now, or
is the same as another one, is named by what candidates.tsv has in `into`. --lines: the JSONL files to read; default are the lines that
the judge units left and the stubs of the other units, .corpus-work/<fs>/*/*/{merged,stubs}.jsonl; where an area has no judge unit for
pairs, name its reviewed.jsonl. Then run unmapped-anchors.py for what is left.
Prints one line. Exit 2 on bad input. Python 3.9+, stdlib only.
"""
import argparse
import collections
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import casebook  # noqa: E402
import gitrel  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fs", required=True)
    ap.add_argument("--lines", nargs="+")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    work, cat = Path(f".corpus-work/{a.fs}"), Path(f"catalog/{a.fs}")
    lists, found = {}, collections.defaultdict(set)      # anchor key -> its lists, and what covers it
    try:
        for f in gitrel.list_files(gitrel.lists_dir(cat, "on-disk")) + sorted(gitrel.lists_dir(cat, "invariant").glob("*.tsv")):
            for _, row in gitrel.read_list(f)[1]:
                lists.setdefault(row["key"], set()).add(f.stem)
        stands = casebook.standing(casebook.candidates(cat))
        for f in a.lines or sorted(p for n in ("merged", "stubs") for p in work.glob(f"*/*/{n}.jsonl")):
            for s in casebook.read_lines(f):
                for k in s.get("anchors") or []:
                    if k in lists and s.get("key"):
                        found[k].add(stands.get(s["key"], s["key"]))
        rows = casebook.table(cat / "map.tsv", casebook.MAP_COLUMNS)
    except (gitrel.Fail, OSError, ValueError) as e:
        print(f"premap-anchors: {e}", file=sys.stderr)
        return 2
    have = {(r["list"], r["key"]) for r in rows}
    add = [{"list": n, "key": k, "cases": ",".join(sorted(v))} for k, v in sorted(found.items()) for n in sorted(lists[k]) if (n, k) not in have]
    if add and not a.dry_run:
        (cat / "map.tsv").write_text(casebook.table_text(casebook.MAP_COLUMNS, sorted(rows + add, key=lambda r: (r["list"], r["key"]))),
                                     encoding="utf-8", newline="\n")
    print(f"premap-anchors: {len(add)} key(s) mapped of {sum(map(len, lists.values()))}" + (" (dry run)" if a.dry_run else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
