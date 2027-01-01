#!/usr/bin/env python3
"""Union of the two enumeration passes of an area: joins the candidate lines worded alike. Recall is not measured here.

Usage:
    python tools/corpus/common/union.py --pass1 P1.jsonl [...] --pass2 P2.jsonl [...] --out <area>.jsonl [--report <area>.tsv]
           [--ratio 0.6] [--verbose]

The lines are those of corpus-unit, kinds/enumerate.md, with the ids `P1-<n>` and `P2-<n>`. A line of pass 1 and one of pass 2 match when
they have the same key, when they share an anchor key and their scenarios are similar (difflib ratio of the lower-cased text >= --ratio),
or when their scenarios are near equal (>= 0.9) with no anchors; each matches at most one, best first. A matched pair becomes one line: that
of pass 1, with the anchors and pointers of both. A pass 2 without lines (an empty file) leaves pass 1 as it is.
  --out      the lines left, with their ids: those of pass 1 in their order, then those that only pass 2 has
  --report   `status<TAB>p1<TAB>p2<TAB>id<TAB>feature<TAB>scenario`, status matched | only-pass-1 | only-pass-2; feature holds the area
  stderr     one summary line; --verbose adds the counts per area. No recall: independently worded lines rarely reach --ratio, so it is
             counted after the decisions of the judge units (their recall.tsv)
Exit 2 on bad input. Python 3.9+, stdlib only.
"""
import argparse
import difflib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import casebook  # noqa: E402


def load(files, prefix):
    out, seen = [], set()
    for f in files:
        for r in casebook.read_lines(f):
            faults = casebook.line_faults(r)
            faults += [] if re.fullmatch(prefix + r"-\d+", str(r.get("id", ""))) else [f"its id is not {prefix}-<n>"]
            faults += [f"{r.get(k)!r} is there twice" for k in ("id", "key") if (k, r.get(k)) in seen]
            if faults:
                raise ValueError(f"{f}: {r.get('id')}: {', '.join(faults)}")
            seen |= {("id", r["id"]), ("key", r["key"])}
            out.append(r)
    return out


def matches(p1, p2, ratio):
    """{id of pass 1: line of pass 2}"""
    pairs = []
    an1, an2 = [set(x.get("anchors") or []) for x in p1], [set(y.get("anchors") or []) for y in p2]
    t1, t2 = [x["scenario"].lower() for x in p1], [y["scenario"].lower() for y in p2]
    by_key = defaultdict(set)                    # anchor key -> pass-1 indexes; only pairs that share a key are scored
    for i, ks in enumerate(an1):
        for k in ks:
            by_key[k].add(i)
    bare1 = [i for i, ks in enumerate(an1) if not ks]
    named = {x["key"]: i for i, x in enumerate(p1)}
    sm = difflib.SequenceMatcher(None)           # seq2 (the pass-2 line) is set once per y: difflib caches its index
    for j, y in enumerate(p2):
        if y["key"] in named:
            pairs.append((0, 0, 0, p1[named[y["key"]]]["id"], y["id"]))
            continue
        if an2[j]:
            cands, need = sorted(set().union(*(by_key.get(k, ()) for k in an2[j]))), ratio
        else:
            cands, need = bare1, 0.9             # anchorless pairs: near-equal text only
        if not cands:
            continue
        sm.set_seq2(t2[j])
        for i in cands:
            sm.set_seq1(t1[i])
            if sm.real_quick_ratio() >= need and sm.quick_ratio() >= need and (got := sm.ratio()) >= need:
                pairs.append((1, -len(an1[i] & an2[j]), -got, p1[i]["id"], y["id"]))
    match, used2, by2 = {}, set(), {y["id"]: y for y in p2}
    for *_, i, j in sorted(pairs):
        if i not in match and j not in used2:
            used2.add(j)
            match[i] = by2[j]
    return match


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pass1", nargs="+", required=True)
    ap.add_argument("--pass2", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--report")
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--ratio", type=float, default=0.6)
    a = ap.parse_args()
    try:
        p1, p2 = load(a.pass1, "P1"), load(a.pass2, "P2")
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    match = matches(p1, p2, a.ratio)
    used2 = {y["id"] for y in match.values()}
    left, rows, stats = [], [], {}
    for r in p1 + [y for y in p2 if y["id"] not in used2]:
        other = match.get(r["id"])
        if other:
            r = dict(r, anchors=sorted({*(r.get("anchors") or []), *(other.get("anchors") or [])}),
                     pointers=list(dict.fromkeys((r.get("pointers") or []) + (other.get("pointers") or []))))
        first = r["id"].startswith("P1")
        status = "matched" if other else "only-pass-1" if first else "only-pass-2"
        rows.append({"status": status, "p1": r["id"] if first else "", "p2": other["id"] if other else "" if first else r["id"],
                     "id": r["id"], "feature": r["area"], "scenario": r["scenario"]})
        stats.setdefault(r["area"], {"matched": 0, "only-pass-1": 0, "only-pass-2": 0})[status] += 1
        left.append(r)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in left), encoding="utf-8", newline="\n")
    if a.report:
        Path(a.report).write_text(casebook.table_text(("status", "p1", "p2", "id", "feature", "scenario"), rows), encoding="utf-8", newline="\n")
    if a.verbose:
        for f, c in sorted(stats.items()):
            print(f"{f}: matched {c['matched']}, only-pass-1 {c['only-pass-1']}, only-pass-2 {c['only-pass-2']}", file=sys.stderr)
    print(f"{len(left)} line(s) from {len(p1)} of pass 1 and {len(p2)} of pass 2 -> {a.out}; recall: the judge units' recall.tsv", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
