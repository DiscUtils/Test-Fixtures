#!/usr/bin/env python3
"""Point links at retired records to the record that replaced them (after a merge in which units retired records).

Usage, from the repository root:
    python tools/corpus/common/relink-retired.py catalog/<fs>/cases.jsonl [catalog/<fs>/invariants.jsonl ...] [--ref FILE ...] [--dry-run]

Links are the IDs in `interacts_with`, in `applies_to_cases`, in `also_breaks` (top level, or in each element of `break`) and the `base` case of each `build` and `break` element (replaced only by a live case; otherwise left for lint to report). In every live record of the
files given, a link to a retired record is replaced by the end of that record's `moved_to` chain when it is live, of the same kind
as the link field wants (an invariant ID has `-INV-`; `interacts_with` links records of one kind, `also_breaks` names invariants)
and not the record itself; it is kept when the `moved_to` is of that kind but in none of the files (a later merge brings it); else
it is removed. Duplicates are dropped. In every retired record, a `moved_to` naming another retired record is shortened to the
end of the chain, and a `retired_reason` of `duplicate`, `moved-to-case` or `moved-to-invariant` is set by that end's kind.
--tsv files (variation rows: header with an `ids` column of comma-separated IDs; map.tsv: its `cases` column) get the same replacement in that column, and a
`kind` of case, invariant or out-of-limit follows its ids when they are all of one kind (a row of out-of-limit stays out-of-limit
when they are invariants). --ref files are read for the retired records and their `moved_to`, never written (a unit's output relinked against the catalog; a
record of a file given wins over a --ref record with its ID). Each file given is rewritten sorted by ID; then run
`lint-catalog.py --fix-symmetric` on it. Prints one line: links replaced, links removed, chains shortened. Exit 2 on bad input.
Python 3.9+, stdlib only.
"""
import argparse
import json
import sys
from pathlib import Path


def inv(i):
    return "-INV-" in i


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="*")
    ap.add_argument("--ref", nargs="*", default=[])
    ap.add_argument("--tsv", nargs="*", default=[], help="TSV files with an `ids` or `cases` column (variation rows, map.tsv) to relink")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    data, ref = {}, {}
    try:
        for f in a.files:
            data[f] = [json.loads(l) for l in Path(f).read_text(encoding="utf-8").splitlines() if l.strip()]
        for f in a.ref:
            for l in Path(f).read_text(encoding="utf-8").splitlines():
                if l.strip():
                    r = json.loads(l)
                    ref[r["id"]] = r
    except (OSError, json.JSONDecodeError, KeyError) as e:
        print(f"relink-retired: {e}", file=sys.stderr)
        return 2
    rec = dict(ref)
    rec.update({r["id"]: r for rs in data.values() for r in rs})

    def end(i, seen=()):
        """the live end of i's moved_to chain; i itself when i is live or unknown; '?'+id for a moved_to in no file; None if none"""
        r = rec.get(i)
        if r is None or r.get("status") != "retired":
            return i
        m = r.get("moved_to")
        if isinstance(m, str) and m in rec and m not in seen:
            return end(m, seen + (i,))
        if isinstance(m, str) and m and m not in rec:
            return "?" + m
        return None

    n = {"replaced": 0, "removed": 0, "shortened": 0}

    def relink(rid, ids, want_inv):
        out = []
        for i in ids:
            t = end(i)
            if t != i:
                if t is not None and t.startswith("?"):
                    t = i if inv(t[1:]) == want_inv else None      # keep: a later merge brings the moved_to
                    if t is not None:
                        out.append(t) if t not in out else None
                        continue
                if t is None or t == rid or inv(t) != want_inv:
                    n["removed"] += 1
                    continue
                n["replaced"] += 1
            if t not in out:
                out.append(t)
        return out

    for f, rs in data.items():
        for r in rs:
            if r.get("status") == "retired":
                m = r.get("moved_to")
                if isinstance(m, str) and rec.get(m, {}).get("status") == "retired":
                    t = end(m)
                    if t and not t.startswith("?") and t != r["id"]:
                        r["moved_to"] = t
                        n["shortened"] += 1
                        if r.get("retired_reason") in ("duplicate", "moved-to-case", "moved-to-invariant"):
                            r["retired_reason"] = ("duplicate" if inv(t) == inv(r["id"])
                                                   else "moved-to-invariant" if inv(t) else "moved-to-case")
                continue
            if isinstance(r.get("interacts_with"), list):
                r["interacts_with"] = relink(r["id"], r["interacts_with"], inv(r["id"]))
            if isinstance(r.get("applies_to_cases"), list):
                r["applies_to_cases"] = relink(r["id"], r["applies_to_cases"], False)
            if isinstance(r.get("also_breaks"), list):
                r["also_breaks"] = relink(r["id"], r["also_breaks"], True)
            b = r.get("break")
            for el in (b if isinstance(b, list) else [b] if isinstance(b, dict) else []):
                if isinstance(el, dict) and isinstance(el.get("also_breaks"), list):
                    el["also_breaks"] = relink(r["id"], el["also_breaks"], True)
            bl = r.get("build")                      # a field edit's base: a case ID, pointed at the live case that replaced it
            for el in [x for v in (bl, b) for x in (v if isinstance(v, list) else [v])]:
                if isinstance(el, dict) and isinstance(el.get("base"), str) and el["base"] in rec:
                    t = end(el["base"])
                    if t and t != el["base"] and not t.startswith("?") and not inv(t) and t != r["id"]:
                        el["base"] = t
                        n["replaced"] += 1
        if not a.dry_run:
            Path(f).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in sorted(rs, key=lambda r: r["id"])),
                               encoding="utf-8", newline="\n")
    for f in a.tsv:                                  # variation rows: the comma-separated `ids` column
        p = Path(f)
        lines = p.read_text(encoding="utf-8").split("\n")
        head = lines[0].split("\t")
        ix = head.index("ids" if "ids" in head else "cases")
        kx = head.index("kind") if "kind" in head else None
        for k in range(1, len(lines)):
            c = lines[k].split("\t")
            if len(c) > ix and c[ix].strip():
                ids = [x.strip() for x in c[ix].split(",") if x.strip()]
                out = []
                for i in ids:
                    t = end(i)
                    if t is not None and t.startswith("?"):
                        t = i
                    if t != i:
                        n["removed" if t is None else "replaced"] += 1
                    if t is not None and t not in out:
                        out.append(t)
                c[ix] = ",".join(out)
                if kx is not None and out and c[kx] in ("case", "invariant", "out-of-limit") and len({inv(i) for i in out}) == 1:
                    if not inv(out[0]):
                        c[kx] = "case"                          # the row follows its records' kind
                    elif c[kx] == "case":
                        c[kx] = "invariant"
                lines[k] = "\t".join(c)
        if not a.dry_run:
            p.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print(f"relink-retired: {n['replaced']} link(s) replaced, {n['removed']} removed, {n['shortened']} moved_to chain(s) shortened"
          + (" (dry run)" if a.dry_run else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
