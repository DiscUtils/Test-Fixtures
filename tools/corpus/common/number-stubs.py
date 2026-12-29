#!/usr/bin/env python3
"""Give final IDs to the provisional stubs of the variation and interaction units (corpus-discover steps 5 and 6).

Usage, from the repository root:
    python tools/corpus/common/number-stubs.py --fs <fs> --out DIR UNIT_DIR [...] [--dry-run]

Each UNIT_DIR may hold `stubs.jsonl`, or without one the stubs of its `out.jsonl` (stubs with provisional IDs such as `V-volume-1`, `I-label-2`, `K-<unit>-1`, `R-<unit>-1` or `S-<unit>-1`, a `feature`, an `area` and a
`kind`) and `rows.tsv` (variation rows whose `ids` column may name provisional IDs). Each stub gets the next free number of its
feature (`<FEATURE>-<NNN>`, or `<FS>-INV-<FEATURE without FS>-<NNN>` for kind invariant) after the highest number that an ID has in
catalog/<fs>/cases.jsonl, invariants.jsonl and writer-recipes.jsonl, among the pruned stubs (.corpus-work/<fs>/stubs/pruned.jsonl) and
the recipe stubs there (*-recipe.jsonl), in the order the unit folders are given. Provisional IDs are replaced in the stubs'
`interacts_with` and in every `rows.tsv` and `out.tsv` (a map unit's key-to-IDs file) given (rewritten in place), by one map over all the units given (a stub may link to a stub
of another unit); DIR/merged.jsonl gets all numbered stubs (the input of `assemble-stubs.py`), DIR/ids.tsv the map
`provisional<TAB>final<TAB>unit`. A provisional ID used twice (in one unit or two), a stub without feature, area or id, a case or rule without `mistake`, a provisional
ID in `interacts_with` or in rows.tsv with no stub, or an existing DIR/ids.tsv (the stubs are numbered already: a rerun would number
them again and the rows no longer name provisional IDs) stops the run (exit 2). Prints one line. Python 3.9+,
stdlib only.
"""
import argparse
import json
import re
import sys
from pathlib import Path


def load(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8").splitlines() if l.strip()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fs", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("units", nargs="+")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    cat = Path(f"catalog/{a.fs}")
    top = {}
    for f in (cat / "cases.jsonl", cat / "invariants.jsonl", cat / "writer-recipes.jsonl",
              Path(f".corpus-work/{a.fs}/stubs/pruned.jsonl"), *sorted(Path(f".corpus-work/{a.fs}/stubs").glob("*-recipe.jsonl"))):   # these IDs stay taken
        if f.is_file():
            for r in load(f):
                m = re.match(r"(.+)-(\d+)$", str(r.get("id")))
                if m:
                    top[m.group(1)] = max(top.get(m.group(1), 0), int(m.group(2)))
    d = Path(a.out)
    if (d / "ids.tsv").exists():
        print(f"number-stubs: {d / 'ids.tsv'} exists: the stubs are numbered already (delete it to number again)", file=sys.stderr)
        return 2
    out, ids, bad = [], [], []
    per_unit, local = {}, {}                     # one provisional-ID map for all units: an interaction links across units
    loaded = []
    for u in map(Path, a.units):
        st = u / "stubs.jsonl"
        alone = not st.is_file()   # an inv-map unit writes its stubs as its output
        st = u / "out.jsonl" if alone else st
        try:
            stubs = load(st) if st.is_file() else []
            if alone:
                stubs = [s for s in stubs if re.match(r"[VIKRS]-", str(s.get("id")))]
        except json.JSONDecodeError as e:
            print(f"number-stubs: {st}: {e}", file=sys.stderr)
            return 2
        loaded.append((u, stubs))
        per_unit[u] = local
        for s in stubs:
            pid = s.get("id")
            if not pid or not s.get("feature") or not s.get("area") or pid in local:
                bad.append(f"{u.name}: {pid}")
                continue
            if s.get("kind", "case") != "recipe" and not str(s.get("mistake") or "").strip():
                bad.append(f"{u.name}: {pid} has no mistake")
                continue
            feat = s["feature"]
            pre = feat.replace("-", "-INV-", 1) if s.get("kind") == "invariant" and "-INV-" not in feat else feat   # a feature already named <FS>-INV-<X> is not prefixed again
            top[pre] = top.get(pre, 0) + 1
            local[pid] = f"{pre}-{top[pre]:03d}"
            ids.append((pid, local[pid], u.name))
    prov = re.compile(r"^[VIKRS]-[A-Za-z0-9_.-]+-\d+$")   # V- variation, I- interaction, K- map, R- version-read, S- extractor stubs
    for u, stubs in loaded:
        for s in stubs:
            if s.get("id") in local:
                s = dict(s, id=local[s["id"]])
                if isinstance(s.get("interacts_with"), list):
                    for i in s["interacts_with"]:
                        if isinstance(i, str) and prov.match(i) and i not in local:
                            bad.append(f"{u.name}: {s['id']} interacts_with {i}, which no unit's stubs.jsonl has")
                    s["interacts_with"] = [local.get(i, i) for i in s["interacts_with"]]
                out.append(s)
    rows_new = {}
    for u, local in per_unit.items():
        rf = u / "rows.tsv"
        if not rf.is_file():
            continue
        lines = rf.read_text(encoding="utf-8").splitlines()
        new = []
        for i, line in enumerate(lines):
            c = line.split("\t")
            if i and len(c) >= 6 and c[5].strip():
                parts = [x.strip() for x in c[5].split(",") if x.strip()]
                for x in parts:
                    if prov.match(x) and x not in local:
                        bad.append(f"{u.name}: rows.tsv names {x} with no stub")
                c[5] = ",".join(local.get(x, x) for x in parts)
            new.append("\t".join(c))
        rows_new[rf] = new
    for u, local in per_unit.items():          # a map unit's out.tsv (`<key><TAB><IDs>`): provisional IDs in any cell become final
        of = u / "out.tsv"
        if not of.is_file():
            continue
        new = []
        for line in of.read_text(encoding="utf-8").splitlines():
            cells = []
            for c in line.split("\t"):
                parts = [x.strip() for x in c.split(",")]
                for x in parts:
                    if prov.match(x) and x not in local:
                        bad.append(f"{u.name}: out.tsv names {x} with no stub")
                cells.append(",".join(local.get(x, x) for x in parts) if any(prov.match(x) for x in parts) else c)
            new.append("\t".join(cells))
        rows_new[of] = new
    if bad:
        print(f"number-stubs: {len(bad)} problem(s): {bad[:5]}", file=sys.stderr)
        return 2
    if not a.dry_run:
        d.mkdir(parents=True, exist_ok=True)
        (d / "merged.jsonl").write_text("".join(json.dumps(s, ensure_ascii=False) + "\n" for s in sorted(out, key=lambda s: s["id"])),
                                        encoding="utf-8", newline="\n")
        (d / "ids.tsv").write_text("".join(f"{p}\t{f}\t{u}\n" for p, f, u in ids), encoding="utf-8", newline="\n")
        for rf, new in rows_new.items():
            rf.write_text("\n".join(new) + "\n", encoding="utf-8", newline="\n")
    print(f"number-stubs: {len(out)} stub(s) numbered, {len(rows_new)} rows file(s)" + (" (dry run)" if a.dry_run else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
