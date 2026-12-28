#!/usr/bin/env python3
"""Apply the re-review of enumeration passes to their stubs, before union.py (corpus-discover step 3, "Review of the passes").

Usage, from the repository root:
    python tools/corpus/common/apply-pass-review.py UNIT_DIR [...]      (<work>/enumerate/<unit>)
    python tools/corpus/common/apply-pass-review.py --check OUT.jsonl      (gate of an enumeration unit)

For each pass folder, reads `out.jsonl` and the review folders beside it (`<unit>.re-review*`), and writes `reviewed.jsonl` into it, the
input of union.py: the stubs without those of `drop.tsv` (`key<TAB>reason`), with the kinds of `kind.tsv` (`key<TAB>case|invariant|recipe`),
then the stubs of `missing.jsonl`. A pass that no sample drew has no review folder: its stubs are taken as they are. `out.jsonl` stays.
--check reads one out.jsonl and writes nothing: exit 1 on a stub without id, feature, area, kind, scenario or `mistake`, a `ref:`, or a key used twice.
Prints one line per pass. Exit 2, with nothing written, on a review without missing.jsonl and drop.tsv, a key used twice, a key in
drop.tsv or kind.tsv that the pass does not have, an unknown kind, or a case or invariant stub without `mistake`. Python 3.9+, stdlib only.
"""
import argparse
import collections
import json
import re
import sys
from pathlib import Path

KINDS = ("case", "invariant", "recipe")


def load(p):
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()] if p.is_file() else []


def pairs(p, header):
    """[(key, second column)] of a TSV, without a header line"""
    rows = [l.split("\t") for l in p.read_text(encoding="utf-8").splitlines() if l.strip()] if p.is_file() else []
    return [(c[0].strip(), c[1].strip() if len(c) > 1 else "") for c in rows if c[0].strip() not in header]


def apply(unit):
    """(the reviewed stubs, the summary line, [problems])"""
    stubs, bad = load(unit / "out.jsonl"), []
    if not (unit / "out.jsonl").is_file():
        return [], "", [f"{unit}: no out.jsonl"]
    n, dropped, changed, added = len(stubs), 0, 0, 0
    reviews = sorted(p for p in unit.parent.glob(unit.name + ".re-review*") if p.is_dir())
    for r in reviews:
        if not (r / "missing.jsonl").is_file() and not (r / "drop.tsv").is_file():
            bad.append(f"{r.name}: neither missing.jsonl nor drop.tsv: the review is not finished")
            continue
        drop, kind, missing = dict(pairs(r / "drop.tsv", ("key", "id"))), dict(pairs(r / "kind.tsv", ("key", "id"))), load(r / "missing.jsonl")
        have = {s.get("id") for s in stubs}
        bad += [f"{r.name}: {k} is not a stub of the pass" for k in [*drop, *kind] if k not in have]
        bad += [f"{r.name}: kind.tsv: {k} has kind {v!r}" for k, v in kind.items() if v not in KINDS]
        stubs = [dict(s, kind=kind.get(s.get("id"), s.get("kind"))) for s in stubs if s.get("id") not in drop] + missing
        dropped, changed, added = dropped + len(drop), changed + len(kind), added + len(missing)
    bad += [f"{unit.name}: key {k} is used {c} times" for k, c in collections.Counter(s.get("id") for s in stubs).items() if c > 1]
    bad += [f"{unit.name}: {s.get('id')} has no mistake" for s in stubs if s.get("kind") != "recipe" and not str(s.get("mistake") or "").strip()]
    return stubs, f"{unit.name}: {n} -> {len(stubs)} stub(s): dropped {dropped}, kind changed {changed}, added {added}" \
        + ("" if reviews else " (not re-reviewed)"), bad


def check(path):
    stubs, bad = load(path), []
    for n, s in enumerate(stubs, 1):
        lacks = [k for k in ("id", "feature", "area", "scenario") if not s.get(k)] + ([] if s.get("kind") in KINDS else ["kind"]) \
            + ([] if s.get("kind") == "recipe" or str(s.get("mistake") or "").strip() else ["mistake"])
        bad += [f"{s.get('id') or f'line {n}'}: no {', '.join(lacks)}"] if lacks else []
        bad += [f"{s.get('id')}: holds a ref:"] if re.search(r"\bref:[A-Za-z0-9_-]+/", json.dumps(s)) else []
    bad += [f"key {k} is used {c} times" for k, c in collections.Counter(s.get("id") for s in stubs).items() if c > 1]
    print(f"apply-pass-review --check: {len(stubs)} stub(s), {len(bad)} problem(s)" + (": " + "; ".join(bad[:10]) if bad else ""))
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("units", nargs="*")
    ap.add_argument("--check")
    a = ap.parse_args()
    if bool(a.check) == bool(a.units):
        ap.error("give unit folders, or --check and one file")
    try:
        if a.check:
            return check(Path(a.check))
        done = [(Path(u), *apply(Path(u))) for u in a.units]
    except (OSError, json.JSONDecodeError) as e:
        print(f"apply-pass-review: {e}", file=sys.stderr)
        return 2
    bad = [b for *_, bs in done for b in bs]
    if bad:
        print(f"apply-pass-review: {len(bad)} problem(s), nothing written: {'; '.join(bad[:10])}", file=sys.stderr)
        return 2
    for u, stubs, line, _ in done:
        (u / "reviewed.jsonl").write_text("".join(json.dumps(s, ensure_ascii=False) + "\n" for s in stubs), encoding="utf-8", newline="\n")
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
