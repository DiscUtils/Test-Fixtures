#!/usr/bin/env python3
"""Count every case name in a catalog, and check a renaming against the counts. Shares no code with the script that renames.

    id-census.py count CATALOG_DIR OUT.tsv                     before the renaming, and again after it
    id-census.py check BEFORE.tsv AFTER.tsv CATALOG_DIR/names.tsv [--details FILE]

count: a row per file, line and name with the number of mentions: `file line owner id count`; owner is the record of a .jsonl line, else
  `-`. A name is counted in any text file, but not inside a path, in names.tsv, or where a renamed case keeps its older names (`old` of a
  record and of candidates.tsv).
check: names.tsv says what each old name became. An old name must be gone. Old and new names that belong together (several cases may have
  become one, and one several) are one group: per file and in all, the mentions of the group's new names must be as many as its old and new
  names had before. Lines of removed cases do not count. In map.tsv and variation.tsv a line names a case once, so there a group counts once
  per line. A name before that names.tsv does not have must be there as often as before.
Prints one line; --details lists what differs. Exit 1 on any difference, 2 on bad input. Python 3.9+, stdlib only.
"""
import argparse
import collections
import json
import re
import sys
from pathlib import Path

TEXT = {".jsonl", ".tsv", ".md", ".json", ".txt"}
NAME = re.compile(r"(?<![A-Za-z0-9_./-])[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-\d{3,}(?![A-Za-z0-9_-]|\.[a-z])")
ONCE = ("map.tsv", "variation.tsv")


def texts(file):
    """(line number, owner, the text without the older names) of each line"""
    head = None
    for i, line in enumerate(file.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        owner = "-"
        if file.suffix == ".jsonl" and line.strip():
            r = json.loads(line)
            owner = r.get("id") or "-"
            line = json.dumps({k: v for k, v in r.items() if k != "old"}, ensure_ascii=False)
        elif file.name == "candidates.tsv":
            cells = line.split("\t")
            head = head or cells
            line = "\t".join(c for k, c in zip(head, cells) if k != "old")
        yield i, owner, line


def count(catalog, out):
    rows = []
    for f in sorted(p for p in catalog.rglob("*") if p.is_file() and p.suffix in TEXT and p.name != "names.tsv"):
        for i, owner, text in texts(f):
            for name, n in collections.Counter(NAME.findall(text)).items():
                rows.append((f.relative_to(catalog).as_posix(), i, owner, name, n))
    out.write_text("file\tline\towner\tid\tcount\n" + "".join("\t".join(map(str, r)) + "\n" for r in rows), encoding="utf-8", newline="\n")
    print(f"census {catalog.name}: {sum(r[4] for r in rows)} mentions of {len({r[3] for r in rows})} names in {len({r[0] for r in rows})} files")
    return 0


def rows_of(path, columns):
    lines = [x.split("\t") for x in path.read_text(encoding="utf-8").splitlines() if x]
    if not lines or lines[0][:len(columns)] != columns:
        raise ValueError(f"{path}: the header does not start with {' '.join(columns)}")
    return lines[1:]


def check(before, after, names, details):
    group, old = {}, set()

    def top(x):
        while group.setdefault(x, x) != x:
            x = group[x]
        return x

    for a, _, b, *_ in rows_of(names, ["old", "number", "new"]):
        old.add(a)
        if b not in ("", "-"):
            group[top(a)] = top(b)
    new = {r[2] for r in rows_of(names, ["old", "number", "new"])}
    removed = {a for a in old if a not in group}

    def counts(rows, skip):
        got, seen = collections.Counter(), set()
        for file, line, owner, name, n in rows:
            g = top(name) if name in group else name
            if owner in skip or name in skip or (Path(file).name in ONCE and (file, line, g) in seen):
                continue
            seen.add((file, line, g))
            got[file, g] += 1 if Path(file).name in ONCE else int(n)
        return got

    head = ["file", "line", "owner", "id", "count"]
    was, now = rows_of(before, head), rows_of(after, head)
    want, got = counts(was, removed), counts(now, set())
    left = sorted({f"{r[0]}:{r[1]}: {r[3]}" for r in now if r[3] in old and r[3] not in new})
    differ = sorted(k for k in set(want) | set(got) if want[k] != got[k] and k[1] not in removed)
    if details:
        members = collections.defaultdict(list)
        for x in list(group):
            members[top(x)].append(x)
        details.write_text("".join(f"OLD\t{x}\n" for x in left) + "".join(
            f"COUNT\t{f}\t{', '.join(sorted(members.get(g, [g])))}\texpected {want[f, g]}\tgot {got[f, g]}\n" for f, g in differ), encoding="utf-8", newline="\n")
    print(f"check: {sum(want.values())} mentions expected; {len(left)} old name(s) left, {len(differ)} count(s) differ -> {'FAIL' if left or differ else 'OK'}")
    return 1 if left or differ else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="what", required=True)
    c, k = sub.add_parser("count"), sub.add_parser("check")
    for name in ("catalog", "out"):
        c.add_argument(name, type=Path)
    for name in ("before", "after", "names"):
        k.add_argument(name, type=Path)
    k.add_argument("--details", type=Path)
    a = ap.parse_args()
    try:
        return count(a.catalog, a.out) if a.what == "count" else check(a.before, a.after, a.names, a.details)
    except (OSError, ValueError) as e:
        print(f"id-census: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
