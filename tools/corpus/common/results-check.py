#!/usr/bin/env python3
"""Gate of a step whose units are given records (elaborate, check): every one of them is accounted for.

Usage (a gate command of the run plan):   python tools/corpus/common/results-check.py {out}

{out} is the unit's out.jsonl. Each ID of the unit's given.jsonl needs a line in its results.tsv (`ID<TAB>ok|fixed|back[: why]`) and a
record in out.jsonl; `back` needs instead a row in back.tsv (the columns of candidates.tsv) with the ID in `old`, and no other ID has one.
A unit without given.jsonl, or with a fix-list.txt (a fix or settle: check-fix-scope.py), passes unchecked.
Prints one line. Exit 1 on a problem. Python 3.9+, stdlib only.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import casebook  # noqa: E402

WORD = re.compile(r"(ok|fixed|back)\b")


def main():
    if len(sys.argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    out = Path(sys.argv[1])
    if out.is_dir():
        sys.exit(f"results-check: {out} is a folder; give the unit's output file")
    unit = out.parent
    if not (unit / "given.jsonl").is_file() or (unit / "fix-list.txt").is_file():
        print("results-check: no records given to this unit, nothing to check")
        return 0
    bad = []
    try:
        given = [r["id"] for r in casebook.read_lines(unit / "given.jsonl")]
        have = {r["id"] for r in casebook.read_lines(out)} if out.is_file() else set()
        back = {r["old"] for r in casebook.table(unit / "back.tsv", casebook.CANDIDATE_COLUMNS)}
    except (KeyError, ValueError) as e:
        print(f"results-check: 1 problem(s): {e}")
        return 1
    results = unit / "results.tsv"
    lines = results.read_text(encoding="utf-8").splitlines() if results.is_file() else []
    said = {c[0].strip(): c[1].strip() for c in (l.split("\t") for l in lines) if len(c) > 1}
    for i in given:
        m = WORD.match(said.get(i, ""))
        if not m:
            bad.append(f"{i}: " + (f"results.tsv says {said[i][:30]!r}" if i in said else "no line in results.tsv"))
        elif m[1] == "back":
            bad += [] if i in back else [f"{i}: back, and no row of back.tsv has it in `old`"]
        else:
            bad += [f"{i}: a row in back.tsv, but {m[1]} in results.tsv"] if i in back else []
            bad += [] if i in have else [f"{i}: no record in out.jsonl"]
    bad += [f"{i or 'a row without `old`'}: in back.tsv, and not given" for i in sorted(back - set(given))]
    print(f"results-check: {len(given)} record(s), {len(bad)} problem(s)" + (": " + "; ".join(bad[:10]) if bad else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
