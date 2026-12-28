#!/usr/bin/env python3
"""Gate of an elaborate or inv-elaborate step: every stub the unit was given is accounted for.

Usage (a gate command of the run plan):   python tools/corpus/common/results-check.py {out}

{out} is the unit's out.jsonl. Each ID of the unit's given.jsonl needs a line in its results.tsv
(`ID<TAB>ok|fixed|unbuildable|retired|rule[: why]`) and a record in out.jsonl; `rule` (a case stub that is a rule) is instead named in
invariant-leads.md. A unit without given.jsonl, or with a fix-list.txt (a fix or settle: check-fix-scope.py), passes unchecked.
Prints one line. Exit 1 on a problem. Python 3.9+, stdlib only.
"""
import json
import re
import sys
from pathlib import Path

WORD = re.compile(r"(ok|fixed|unbuildable|retired|rule)\b")


def main():
    if len(sys.argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    out = Path(sys.argv[1])
    unit = out.parent
    if not (unit / "given.jsonl").is_file() or (unit / "fix-list.txt").is_file():
        print("results-check: no stubs given to this unit, nothing to check")
        return 0
    ids = lambda p: [json.loads(l)["id"] for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]  # noqa: E731
    text = lambda n: (unit / n).read_text(encoding="utf-8") if (unit / n).is_file() else ""  # noqa: E731
    given, have = ids(unit / "given.jsonl"), set(ids(out)) if out.is_file() else set()
    said = {c[0].strip(): c[1].strip() for c in (l.split("\t") for l in text("results.tsv").splitlines()) if len(c) > 1}
    leads, bad = text("invariant-leads.md"), []
    for i in given:
        m = WORD.match(said.get(i, ""))
        if not m:
            bad.append(f"{i}: " + (f"results.tsv says {said[i][:30]!r}" if i in said else "no line in results.tsv"))
        elif m[1] == "rule" and not re.search(re.escape(i) + r"(?!\d)", leads):
            bad.append(f"{i}: a rule, and not in invariant-leads.md")
        elif m[1] != "rule" and i not in have:
            bad.append(f"{i}: no record in out.jsonl")
    print(f"results-check: {len(given)} stub(s), {len(bad)} problem(s)" + (": " + "; ".join(bad[:10]) if bad else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
