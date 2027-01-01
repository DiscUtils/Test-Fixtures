#!/usr/bin/env python3
"""Apply the re-review of enumeration passes to their candidate lines, before union.py (corpus-discover 3c).

Usage, from the repository root:
    python tools/corpus/common/apply-pass-review.py UNIT_DIR [...]      (<work>/enumerate/<unit>)
    python tools/corpus/common/apply-pass-review.py --check OUT.jsonl      (gate of an enumeration unit)

For each pass folder, reads `out.jsonl` and the review folders beside it (`<unit>.re-review*`), and writes `reviewed.jsonl` into it, the
input of union.py: the lines without those of `drop.tsv` (`id<TAB>reason`), with the kinds of `kind.tsv` (`id<TAB>candidate|recipe`),
then the lines of `missing.jsonl`. A pass that no sample drew has no review folder: its lines are taken as they are. `out.jsonl` stays.
--check reads one out.jsonl and writes nothing: exit 1 on a line without id, key, area, kind, scenario or (a recipe has none) `mistake`,
a key that is a case name or holds a comma, a `ref:`, a class, or an id or key used twice.
Prints one line per pass. Exit 2, with nothing written, on a review without missing.jsonl and drop.tsv, an id in drop.tsv or kind.tsv
that the pass does not have, or a line that --check would refuse. Python 3.9+, stdlib only.
"""
import argparse
import collections
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import casebook  # noqa: E402


def load(p):
    return casebook.read_lines(p) if p.is_file() else []


def pairs(p):
    """{id: second column} of a TSV, without a header line"""
    rows = [l.split("\t") for l in p.read_text(encoding="utf-8").splitlines() if l.strip()] if p.is_file() else []
    return {c[0].strip(): c[1].strip() if len(c) > 1 else "" for c in rows if c[0].strip() != "id"}


def problems(lines):
    bad = []
    for n, s in enumerate(lines, 1):
        lacks = casebook.line_faults(s) + (["a class, which the judges must not see"] if "class" in s else [])
        lacks += ["holds a ref:"] if re.search(r"\bref:[A-Za-z0-9_-]+/", json.dumps(s)) else []
        bad += [f"{s.get('id') or f'line {n}'}: {', '.join(lacks)}"] if lacks else []
    for what in ("id", "key"):
        bad += [f"{what} {k!r} is used {c} times" for k, c in collections.Counter(s.get(what) for s in lines).items() if c > 1]
    return bad


def apply(unit):
    """(the reviewed lines, the summary line, [problems])"""
    if not (unit / "out.jsonl").is_file():
        return [], "", [f"{unit}: no out.jsonl"]
    lines, bad = load(unit / "out.jsonl"), []
    n, dropped, changed, added = len(lines), 0, 0, 0
    reviews = sorted(p for p in unit.parent.glob(unit.name + ".re-review*") if p.is_dir())
    for r in reviews:
        if not (r / "missing.jsonl").is_file() and not (r / "drop.tsv").is_file():
            bad.append(f"{r.name}: neither missing.jsonl nor drop.tsv: the review is not finished")
            continue
        drop, kind, missing = pairs(r / "drop.tsv"), pairs(r / "kind.tsv"), load(r / "missing.jsonl")
        have = {s.get("id") for s in lines}
        bad += [f"{r.name}: {k} is not a line of the pass" for k in [*drop, *kind] if k not in have]
        lines = [dict(s, kind=kind.get(s.get("id"), s.get("kind"))) for s in lines if s.get("id") not in drop] + missing
        dropped, changed, added = dropped + len(drop), changed + len(kind), added + len(missing)
    bad += [f"{unit.name}: {b}" for b in problems(lines)]
    return lines, f"{unit.name}: {n} -> {len(lines)} line(s): dropped {dropped}, kind changed {changed}, added {added}" \
        + ("" if reviews else " (not re-reviewed)"), bad


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("units", nargs="*")
    ap.add_argument("--check")
    a = ap.parse_args()
    if bool(a.check) == bool(a.units):
        ap.error("give unit folders, or --check and one file")
    try:
        if a.check:
            lines = casebook.read_lines(a.check)
            bad = problems(lines)
            print(f"apply-pass-review --check: {len(lines)} line(s), {len(bad)} problem(s)" + (": " + "; ".join(bad[:10]) if bad else ""))
            return 1 if bad else 0
        done = [(Path(u), *apply(Path(u))) for u in a.units]
    except (OSError, ValueError) as e:
        print(f"apply-pass-review: {e}", file=sys.stderr)
        return 2
    bad = [b for *_, bs in done for b in bs]
    if bad:
        print(f"apply-pass-review: {len(bad)} problem(s), nothing written: {'; '.join(bad[:10])}", file=sys.stderr)
        return 2
    for u, lines, line, _ in done:
        (u / "reviewed.jsonl").write_text("".join(json.dumps(s, ensure_ascii=False) + "\n" for s in lines), encoding="utf-8", newline="\n")
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
