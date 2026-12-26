#!/usr/bin/env python3
"""Union of the two enumeration passes: match their stubs, measure recall, allocate the IDs.

Usage:
    python tools/corpus/common/union.py --fs <FS> --pass1 P1.jsonl [...] --pass2 P2.jsonl [...] --out union.jsonl [--report FILE] [--verbose]
    (one summary line on stderr; --verbose adds the matched/only-pass counts per feature file)
           [--existing catalog/<fs>/cases.jsonl] [--feature <FS>-<FEATURE>] [--report union.tsv] [--ratio 0.6]

Stubs carry a provisional key (`P1-<n>` in pass 1, `P2-<n>` in pass 2) as `id`, a one-line `scenario`, their anchor keys in `anchors`
(or `anchor_keys`), `pointers`, and `feature` (or --feature for the whole run, when one area is one feature). A pass-1 and a pass-2
stub match when they share an anchor key and their scenarios are similar (difflib ratio of the lower-cased text >= --ratio), or when
their scenarios are near equal (>= 0.9) with no anchors; each stub matches at most one, best first. A matched pair becomes one
record: pass 1's, with the union of both anchors and pointers. Output:
  --out      the stubs with final IDs `<FEATURE>-<NNN>`, a stub of `kind` invariant `<FS>-INV-<FEATURE without FS>-<NNN>`
             (numbered per feature, after the highest number in --existing (give invariants.jsonl too); pass-1 order
             first, then pass-2-only stubs), provisional keys inside records (interacts_with, ...) replaced; sorted by ID
  --report   `status<TAB>p1<TAB>p2<TAB>id<TAB>feature<TAB>scenario`, status matched | only-pass-1 | only-pass-2
  stderr     per feature: matched, only-pass-1, only-pass-2 (not the recall measure: independently worded stubs rarely reach --ratio;
             the per-area counts after the duplicate units' decisions are, corpus-discover step 3)
IDs may be renumbered until Phase 1 is done, so a rerun from the same passes gives the same IDs. Exit 2 on bad input. Stdlib only.
"""
import argparse
import difflib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path


def load(files, prefix):
    out = []
    for f in files:
        for n, line in enumerate(Path(f).read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            r = json.loads(line)
            if not re.fullmatch(prefix + r"-\d+", str(r.get("id", ""))) or not str(r.get("scenario", "")).strip():
                raise SystemExit(f"error: {f}:{n}: a stub needs id {prefix}-<n> and a scenario")
            out.append(r)
    return out


def anchors(r):
    return set(r.get("anchors") or r.get("anchor_keys") or [])


def swap(value, table):
    if isinstance(value, str):
        return table.get(value, value)
    if isinstance(value, list):
        return [swap(v, table) for v in value]
    if isinstance(value, dict):
        return {k: swap(v, table) for k, v in value.items()}
    return value


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fs", required=True)
    ap.add_argument("--pass1", nargs="+", required=True)
    ap.add_argument("--pass2", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--existing", nargs="*", default=[])
    ap.add_argument("--feature")
    ap.add_argument("--report")
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--ratio", type=float, default=0.6)
    a = ap.parse_args()
    try:
        p1, p2 = load(a.pass1, "P1"), load(a.pass2, "P2")
    except (OSError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    for r in p1 + p2:
        r.setdefault("feature", a.feature)
        if not r["feature"] or not r["feature"].startswith(a.fs.upper() + "-"):
            print(f"error: {r['id']}: feature {r['feature']!r} is not {a.fs.upper()}-<FEATURE> (give `feature` or --feature)",
                  file=sys.stderr)
            return 2
    pairs = []
    an1, an2 = [anchors(x) for x in p1], [anchors(y) for y in p2]
    t1, t2 = [x["scenario"].lower() for x in p1], [y["scenario"].lower() for y in p2]
    by_key = defaultdict(set)                    # anchor key -> pass-1 indexes; only pairs that share a key are scored
    for i, ks in enumerate(an1):
        for k in ks:
            by_key[k].add(i)
    bare1 = [i for i, ks in enumerate(an1) if not ks]
    sm = difflib.SequenceMatcher(None)           # seq2 (the pass-2 stub) is set once per y: difflib caches its index
    for j, y in enumerate(p2):
        if an2[j]:
            cands, need = sorted(set().union(*(by_key.get(k, ()) for k in an2[j]))), a.ratio
        else:
            cands, need = bare1, 0.9             # anchorless pairs: near-equal text only
        if not cands:
            continue
        sm.set_seq2(t2[j])
        for i in cands:
            sm.set_seq1(t1[i])
            if sm.real_quick_ratio() < need or sm.quick_ratio() < need:
                continue
            ratio = sm.ratio()
            if ratio >= need:
                pairs.append((-len(an1[i] & an2[j]), -ratio, p1[i]["id"], y["id"]))
    used1, used2, match = set(), set(), {}
    for _, _, i, j in sorted(pairs):
        if i not in used1 and j not in used2:
            used1.add(i)
            used2.add(j)
            match[i] = j
    by2 = {r["id"]: r for r in p2}
    last = {}
    for ex in [p for p in a.existing if Path(p).is_file()]:
        for line in Path(ex).read_text(encoding="utf-8").splitlines():
            m = re.fullmatch(r"(.+)-(\d{3,})", json.loads(line)["id"]) if line.strip() else None
            if m:
                last[m.group(1)] = max(last.get(m.group(1), 0), int(m.group(2)))
    table, merged, rows, stats = {}, [], [], {}
    for r in p1 + [r for r in p2 if r["id"] not in used2]:
        f = r["feature"]
        # an invariant stub is numbered in its invariant area: <FS>-<FEATURE> -> <FS>-INV-<FEATURE>
        pre = f.replace("-", "-INV-", 1) if r.get("kind") == "invariant" and "-INV-" not in f else f   # a feature already named <FS>-INV-<X> is not prefixed again
        last[pre] = last.get(pre, 0) + 1
        rid = f"{pre}-{last[pre]:03d}"
        rec = dict(r, id=rid)
        other = by2.get(match.get(r["id"]))
        if other:
            rec["anchors"] = sorted(anchors(r) | anchors(other))
            rec["pointers"] = list(dict.fromkeys((r.get("pointers") or []) + (other.get("pointers") or [])))
            rec.pop("anchor_keys", None)
            table[other["id"]] = rid
        table[r["id"]] = rid
        status = "matched" if other else ("only-pass-1" if r["id"].startswith("P1") else "only-pass-2")
        rows.append((status, r["id"] if r["id"].startswith("P1") else "", other["id"] if other else
                     (r["id"] if r["id"].startswith("P2") else ""), rid, f, r["scenario"]))
        stats.setdefault(f, {"matched": 0, "only-pass-1": 0, "only-pass-2": 0})[status] += 1
        merged.append(rec)
    merged = sorted((swap(r, table) for r in merged), key=lambda r: r["id"])
    Path(a.out).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in merged), encoding="utf-8", newline="\n")
    if a.report:
        Path(a.report).write_text("status\tp1\tp2\tid\tfeature\tscenario\n" + "".join("\t".join(r) + "\n" for r in rows),
                                  encoding="utf-8", newline="\n")
    if a.verbose:
        for f, c in sorted(stats.items()):
            print(f"{f}: matched {c['matched']}, only-pass-1 {c['only-pass-1']}, only-pass-2 {c['only-pass-2']}", file=sys.stderr)
    tot = {k: sum(c[k] for c in stats.values()) for k in ("matched", "only-pass-1", "only-pass-2")}
    print(f"{len(merged)} record(s) from {len(p1)} pass-1 and {len(p2)} pass-2 stub(s) (matched {tot['matched']}, only-pass-1 "
          f"{tot['only-pass-1']}, only-pass-2 {tot['only-pass-2']}) -> {a.out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
