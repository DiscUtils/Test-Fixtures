#!/usr/bin/env python3
"""Turn catalog cases that are rules, not forms, into invariant stubs, and retire the cases (corpus-discover step 4).

Usage, from the repository root:
    python tools/corpus/common/case-to-rule.py --fs <fs> --out DIR LEADS.tsv [--classes FILE ...] [--dry-run]

LEADS.tsv: `case ID<TAB>rule<TAB>mistake` per line (the units' invariant-leads.md files). --classes: the reader test of these leads (kind
rule-classes, `id` the case ID; a later file's row holds): one marked `prune` is left as it is and named, for a fix unit; every lead needs a
row. Each other lead gets the next free
`<FS>-INV-<FEATURE>-<NNN>`: a stub in catalog/<fs>/invariants.jsonl with the case's area, pointers and anchors, its `notes` naming the
case. The case is retired as `moved-to-invariant` with `moved_to`, and relink-retired.py then follows it in cases.jsonl,
invariants.jsonl and variation.tsv. DIR/merged.jsonl gets the full stubs: `assemble-stubs.py --fs <fs> --name <batch> DIR`, without
--seed, cuts them into elaboration chunks. Prints one line. Exit 2, with nothing written, on an ID that is no live case, one named
twice, an empty column, or an existing DIR/merged.jsonl. Python 3.9+, stdlib only.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(p):
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()] if p.is_file() else []


def save(p, recs):
    p.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in sorted(recs, key=lambda r: r["id"])), encoding="utf-8", newline="\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fs", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("leads")
    ap.add_argument("--classes", nargs="+", required=True)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    cat, out = Path("catalog") / a.fs, Path(a.out)
    try:
        cases, invs = load(cat / "cases.jsonl"), load(cat / "invariants.jsonl")
        classes = {}
        for f in a.classes:
            for l in Path(f).read_text(encoding="utf-8").splitlines():
                c = [x.strip() for x in l.split("\t")]
                if l.strip() and c[0] != "id":
                    classes[c[0]] = c[2] if len(c) > 2 else ""
        pruned_ids = load(Path(".corpus-work") / a.fs / "stubs" / "pruned.jsonl")   # their IDs stay taken
        rows = [[c.strip() for c in l.split("\t")] for l in Path(a.leads).read_text(encoding="utf-8").splitlines() if l.strip()]
    except (OSError, json.JSONDecodeError) as e:
        print(f"case-to-rule: {e}", file=sys.stderr)
        return 2
    by, top, seen, bad, stubs = {c["id"]: c for c in cases}, {}, set(), [], []
    for r in invs + pruned_ids:
        m = re.match(r"(.+)-(\d+)$", r["id"])
        if m:
            top[m[1]] = max(top.get(m[1], 0), int(m[2]))
    if (out / "merged.jsonl").exists():
        bad.append(f"{out / 'merged.jsonl'} exists")
    bad += [f"{r[0]}: no keep or prune in --classes" for r in rows if classes.get(r[0]) not in ("keep", "prune")]
    pruned = [r[0] for r in rows if classes.get(r[0]) == "prune"]
    rows = [r for r in rows if r[0] not in pruned]
    for row in rows:
        c = by.get(row[0])
        if len(row) != 3 or not all(row):
            bad.append(f"{row[0]}: needs case ID, rule and mistake")
        elif c is None or c.get("status") == "retired" or row[0] in seen:
            bad.append(f"{row[0]}: " + ("named twice" if row[0] in seen else "no live case"))
        else:
            seen.add(row[0])
            feature = c.get("feature") or re.sub(r"-\d+$", "", row[0])
            pre = feature.replace("-", "-INV-", 1)
            top[pre] = top.get(pre, 0) + 1
            stubs.append({"id": f"{pre}-{top[pre]:03d}", "feature": feature, "area": c.get("area"), "kind": "invariant", "scenario": row[1],
                          "mistake": row[2], "pointers": c.get("pointers") or [], **({"anchors": c["anchors"]} if c.get("anchors") else {}),
                          "notes": f"(moved from {row[0]})"})
            c.update(status="retired", retired_reason="moved-to-invariant", moved_to=stubs[-1]["id"])
    if pruned and not bad:
        print(f"case-to-rule: {len(pruned)} lead(s) pruned, for a fix unit to retire as out-of-scope: {', '.join(pruned)}")
    if pruned and not rows and not bad:
        return 0
    if bad or not rows:
        print(f"case-to-rule: nothing written: {'; '.join(bad[:10]) or 'no lead'}", file=sys.stderr)
        return 2
    if not a.dry_run:
        out.mkdir(parents=True, exist_ok=True)
        save(out / "merged.jsonl", stubs)
        save(cat / "invariants.jsonl", invs + [{"rule": s["scenario"], **{k: v for k, v in s.items() if k not in ("feature", "kind", "scenario", "mistake")}}
                                               for s in stubs])
        save(cat / "cases.jsonl", cases)
        tsv = ["--tsv", str(cat / "variation.tsv")] if (cat / "variation.tsv").is_file() else []
        p = subprocess.run([sys.executable, str(HERE / "relink-retired.py"), str(cat / "cases.jsonl"), str(cat / "invariants.jsonl"), *tsv],
                           capture_output=True, text=True)
        if p.returncode:
            print(f"case-to-rule: relink-retired failed: {(p.stderr or p.stdout).strip()[:300]}", file=sys.stderr)
            return 1
    print(f"case-to-rule: {len(stubs)} case(s) retired: " + ", ".join(f"{s['notes'][12:-1]} -> {s['id']}" for s in stubs[:5])
          + (" ..." if len(stubs) > 5 else "") + (" (dry run)" if a.dry_run else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
