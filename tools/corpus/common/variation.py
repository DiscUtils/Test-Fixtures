#!/usr/bin/env python3
"""Assemble catalog/<fs>/variation.tsv from the variation units' row files, then check it.

Usage, from the repository root:
    python tools/corpus/common/variation.py --fs <fs> [--work .corpus-work/<fs>] [--repo-root .] [--done] [--verbose]
Output is the lint's one summary line; its problems go to <work>/lint-report.txt (and --check's to variation-check.txt), or to stdout with --verbose.

Reads every <work>/variation/<object>/rows.tsv (header `object<TAB>dimension<TAB>class<TAB>kind<TAB>basis<TAB>ids`, the columns of
record-format section 10). Identical rows are kept once; a row whose object, dimension and class repeat with other content stops the
assembly. Writes catalog/<fs>/variation.tsv sorted by object, dimension (members first, then the slugs in their fixed order) and class,
then runs lint-catalog.py on it, which reports objects missing a dimension row, `n/a` rows without a reason, classes without a case or
candidate, or with one that does not exist, and dimensions without exactly one `typical:` class; with --done also the on-disk structs that are not a
member of exactly one object. Exit: the lint's exit code; 2 on bad input. Python 3.9+, stdlib only.
--check: check the committed catalog/<fs>/variation.tsv as it is, without the row files and without rewriting it: the same
lint, plus what the assembly would refuse or change (header, column count, an object/dimension/class given twice, row order).
Exit 1 on any problem.
"""
import argparse
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
sys.path.insert(0, str(HERE))
import casebook  # noqa: E402
HEADER = list(casebook.VARIATION_COLUMNS)
ORDER = ["members", "length-count", "encoding-case", "representation", "nesting-depth", "ordering", "holes-sparse",
         "version-feature", "redundancy", "damage-interrupted"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fs", required=True)
    ap.add_argument("--work")
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--done", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--verbose", action="store_true")
    a = ap.parse_args()
    out = Path(a.repo_root) / "catalog" / a.fs / "variation.tsv"
    work = Path(a.work or Path(a.repo_root) / ".corpus-work" / a.fs)
    lint = [sys.executable, str(HERE / "lint-catalog.py"), str(out), "--report", str(work / "lint-report.txt")] + (["--done"] if a.done else []) \
        + (["--verbose"] if a.verbose else [])
    if a.check:
        if not out.is_file():
            print(f"error: no {out}", file=sys.stderr)
            return 2
        bad = check_rows(out, work, a.verbose)
        rc = subprocess.run(lint, stdout=sys.stdout, stderr=sys.stderr, creationflags=NO_WINDOW).returncode
        return max(rc, 1 if bad else 0)
    files = sorted((work / "variation").glob("*/rows.tsv"))
    if not files:
        print(f"error: no {work / 'variation'}/<object>/rows.tsv", file=sys.stderr)
        return 2
    rows = {}
    for f in files:
        lines = f.read_text(encoding="utf-8").splitlines()
        if not lines or lines[0].split("\t") != HEADER:
            print(f"error: {f}: header must be {' '.join(HEADER)}", file=sys.stderr)
            return 2
        for n, line in enumerate(lines[1:], 2):
            cells = [c.strip() for c in line.split("\t")]
            if not line.strip():
                continue
            if len(cells) != len(HEADER):
                print(f"error: {f}:{n}: {len(cells)} column(s), expected {len(HEADER)}", file=sys.stderr)
                return 2
            key = tuple(cells[:3])
            if key in rows and rows[key] != cells:
                print(f"error: {f}:{n}: {' / '.join(key)} given twice with different content", file=sys.stderr)
                return 2
            rows[key] = cells
    lost = not_given(out, rows)
    if lost:   # edited in the catalog's table and not in a row file: said, and kept beside the work files
        work.mkdir(parents=True, exist_ok=True)
        (work / "variation-lost.tsv").write_text("".join(x + "\n" for x in lost), encoding="utf-8", newline="\n")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\t".join(HEADER) + "\n" + "".join("\t".join(c) + "\n" for c in sorted(rows.values(), key=rank)),
                   encoding="utf-8", newline="\n")
    note = f"; {len(lost)} line(s) of the old table that no row file gives are dropped, kept in {work / 'variation-lost.tsv'}" if lost else ""
    print(f"{len(rows)} row(s) of {len({k[0] for k in rows})} object(s) from {len(files)} file(s) -> {out}{note}", file=sys.stderr)
    return subprocess.run(lint, stdout=sys.stdout, stderr=sys.stderr, creationflags=NO_WINDOW).returncode


def not_given(path, rows):
    """the lines of the table as it is that the assembly of `rows` does not hold"""
    old = path.read_text(encoding="utf-8").splitlines()[1:] if path.is_file() else []
    new = {"\t".join(c) for c in rows.values()}
    return [x for x in old if x.strip() and "\t".join(c.strip() for c in x.split("\t")) not in new]


def rank(c):
    return c[0], ORDER.index(c[1]) if c[1] in ORDER else len(ORDER), c[1], c[2]


def check_rows(path, work, verbose):
    """--check: what the assembly would refuse or change in a committed table, printed one per line; True when any"""
    lines = path.read_text(encoding="utf-8").splitlines()
    problems, seen, rows = [], {}, []
    if not lines or lines[0].split("\t") != HEADER:
        problems.append(f"{path}:1: header must be {' '.join(HEADER)}")
    for n, line in enumerate(lines[1:], 2):
        if not line.strip():
            continue
        cells = [c.strip() for c in line.split("\t")]
        if len(cells) != len(HEADER):
            problems.append(f"{path}:{n}: {len(cells)} column(s), expected {len(HEADER)}")
            continue
        key = tuple(cells[:3])
        if key in seen:
            problems.append(f"{path}:{n}: {' / '.join(key)} is also on line {seen[key]}")
        seen.setdefault(key, n)
        rows.append(cells)
    if rows != sorted(rows, key=rank):
        problems.append(f"{path}: rows are not in order (object, dimension in the fixed order, class)")
    if problems and verbose:
        print("\n".join(problems))
    elif problems:
        rep = Path(work) / "variation-check.txt"
        rep.parent.mkdir(parents=True, exist_ok=True)
        rep.write_text("\n".join(problems) + "\n", encoding="utf-8")
        print(f"{len(problems)} table problem(s); details in {rep}", file=sys.stderr)
    return bool(problems)


if __name__ == "__main__":
    sys.exit(main())
