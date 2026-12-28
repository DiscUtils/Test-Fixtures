#!/usr/bin/env python3
"""Turn the duplicate units' merged stubs of some areas into the elaboration step's input (corpus-discover step 3 to step 4).

Usage, from the repository root:
    python tools/corpus/common/assemble-stubs.py --fs <fs> --name <batch> DUPS_UNIT_DIR [...] [--classes FILE ...] [--chunk 12] [--seed] [--dry-run]

Reads `merged.jsonl` of each duplicate unit folder given. Writes, in <work>/stubs/ (<work> = .corpus-work/<fs>):
  <batch>-<kind>.jsonl       the stubs by `kind` (case, invariant, recipe), sorted by ID
  elab-<chunk>.jsonl         the case stubs of an area in even chunks of at most --chunk, in ID order across its features, named
                             <area lower case>-<n>; the invariant stubs the same, named inv-<area lower case>-<n>; numbered after
                             the chunks of that name already in <work>/stubs/
  chunks-<batch>.tsv         `chunk<TAB>area<TAB>records`, one line per chunk, for `driver.py add --records`
--classes: the `classes.tsv` files of the reader test (kind rule-classes: id, class, verdict keep|prune, why, kept_instead); of two rows
for one ID the later file's holds. A rule marked `prune` is left out everywhere; with --seed it gets a line in catalog/<fs>/pruned.tsv,
and its stub goes to <work>/stubs/pruned.jsonl, which keeps its ID taken.
With --seed every rule stub needs a row there: rules enter the catalog only after the reader test. A case or a rule without `mistake`
is refused. With --seed, appends the case stubs to catalog/<fs>/cases.jsonl and the invariant stubs to catalog/<fs>/invariants.jsonl, each with only
the fields lint-catalog.py accepts in that file (`feature` and `kind` are dropped; an invariant's `scenario` becomes its `rule`); the
merge of elaborated records replaces them by ID; the file is rewritten sorted; an ID already in the catalog is refused, and so
is a stub whose kind and ID form disagree (an invariant ID has `-INV-`). A batch name already used is refused without --force; with --force a stub whose ID is already in the catalog is skipped, not refused. Prints one line: stubs by kind, chunks.
Exit 2 on bad input (duplicate IDs, a missing merged.jsonl). Python 3.9+, stdlib only.
"""
import argparse
import collections
import importlib.util
import json
import re
import sys
from pathlib import Path


def load(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8").splitlines() if l.strip()]


def lint_fields():
    """the field sets lint-catalog.py accepts for a case and an invariant record"""
    here = Path(__file__).resolve().parent
    spec = importlib.util.spec_from_file_location("lint_catalog", here / "lint-catalog.py")
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(here))
    spec.loader.exec_module(mod)
    return {"case": mod.CASE_FIELDS, "invariant": mod.INV_FIELDS, "hedge": mod.hedge_free}


def seeded(stub, kind):
    """a stub as the catalog file takes it: only the fields lint accepts there (an invariant's `scenario` is its `rule`)"""
    keep = FIELDS[kind]
    s = dict(stub)
    if kind == "invariant" and "rule" not in s and s.get("scenario"):
        s["rule"] = s["scenario"]
    return {k: v for k, v in s.items() if k in keep}


def read_classes(files):
    """{id: (class, verdict, why, kept_instead)}; a later file's row replaces an earlier one's"""
    out = {}
    for f in files:
        for n, line in enumerate(Path(f).read_text(encoding="utf-8").splitlines(), 1):
            c = [x.strip() for x in line.split("\t")] + [""]
            if not line.strip() or c[0] == "id":
                continue
            if len(c) < 5 or c[2] not in ("keep", "prune"):
                raise ValueError(f"{f}:{n}: needs id, class, keep or prune, why, kept_instead")
            out[c[0]] = (c[1], c[2], c[3], c[4])
    return out


def add_pruned(path, rows):
    """append rows (first column, class, rule, reason, kept instead) that pruned.tsv does not have yet"""
    if not rows:
        return
    have = path.read_text(encoding="utf-8").splitlines() if path.is_file() else ["ID\tclass\trule in one line (or the edit of a dropped break)\treason\tkept instead"]
    new = ["\t".join(" ".join(str(c).split()) for c in r) for r in rows]
    path.write_text("\n".join(have + [l for l in new if l not in have]) + "\n", encoding="utf-8", newline="\n")


FIELDS = {}


def main():
    FIELDS.update(lint_fields())
    ap = argparse.ArgumentParser()
    ap.add_argument("--fs", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("dups", nargs="+")
    ap.add_argument("--classes", nargs="+", default=[])
    ap.add_argument("--chunk", type=int, default=12)
    ap.add_argument("--seed", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    if a.chunk < 1:
        print("assemble-stubs: --chunk must be 1 or more", file=sys.stderr)
        return 2
    work, cat = Path(f".corpus-work/{a.fs}"), Path(f"catalog/{a.fs}")
    try:
        stubs = [s for d in a.dups for s in load(Path(d) / "merged.jsonl")]
    except (OSError, json.JSONDecodeError) as e:
        print(f"assemble-stubs: {e}", file=sys.stderr)
        return 2
    bad = [s.get("id") or f"(no id: {str(s.get('scenario'))[:40]})" for s in stubs
           if not s.get("id") or not re.match(r"[A-Z0-9]+-[A-Z0-9]", s.get("feature") or "")
           or not s.get("area") or (s.get("kind") == "invariant") != ("-INV-" in s["id"])]
    if bad:
        print(f"assemble-stubs: stubs without id, feature or area, or whose kind and ID form disagree (an invariant ID has "
              f"-INV-; renumber first): {bad[:5]}", file=sys.stderr)
        return 2
    dup = [i for i, n in collections.Counter(s["id"] for s in stubs).items() if n > 1]
    if dup:
        print(f"assemble-stubs: duplicate IDs: {dup[:5]}", file=sys.stderr)
        return 2
    bare = [s["id"] for s in stubs if s.get("kind", "case") != "recipe" and not str(s.get("mistake") or "").strip()]
    if bare:
        print(f"assemble-stubs: {len(bare)} stub(s) without a mistake: {bare[:10]}", file=sys.stderr)
        return 2
    hedged = [f"{s['id']} ('{w}')" for s in stubs if s.get("kind", "case") != "recipe" and (w := FIELDS["hedge"](str(s.get("scenario") or "")))]
    if hedged:   # the lint refuses the seeded record, and the run then stops with the merge half done
        print(f"assemble-stubs: {len(hedged)} stub(s) with a hedging word in the scenario: {hedged[:10]}", file=sys.stderr)
        return 2
    try:
        classes = read_classes(a.classes)
    except (OSError, ValueError) as e:
        print(f"assemble-stubs: {e}", file=sys.stderr)
        return 2
    rules = [s for s in stubs if s.get("kind") == "invariant"]
    untested = [s["id"] for s in rules if s["id"] not in classes]
    if untested and (a.seed or a.classes):
        print(f"assemble-stubs: {len(untested)} rule stub(s) without a class (--classes, kind rule-classes): {untested[:10]}", file=sys.stderr)
        return 2
    pruned = [s for s in rules if s["id"] in classes and classes[s["id"]][1] == "prune"]
    gone = {s["id"] for s in pruned}
    lost = [i for i, c in classes.items() if c[1] == "prune" and c[3] in gone]
    if lost:
        print(f"assemble-stubs: kept_instead names a pruned rule: {lost[:10]}", file=sys.stderr)
        return 2
    stubs = [s for s in stubs if s["id"] not in gone]
    if (work / "stubs" / f"chunks-{a.name}.tsv").exists() and not (a.force or a.dry_run):
        print(f"assemble-stubs: batch {a.name} exists (chunks-{a.name}.tsv); --force writes it again as new chunks", file=sys.stderr)
        return 2
    if a.seed and not cat.is_dir():
        print(f"assemble-stubs: no {cat}", file=sys.stderr)
        return 2
    by = collections.defaultdict(list)
    for s in sorted(stubs, key=lambda s: s["id"]):
        by[s.get("kind", "case")].append(s)
    out = work / "stubs"
    seen = collections.Counter()
    for f in out.glob("elab-*.jsonl"):
        m = re.match(r"elab-(.+)-(\d+)\.jsonl$", f.name)
        if m:
            seen[m.group(1)] = max(seen[m.group(1)], int(m.group(2)))
    chunks = []
    for kind, prefix in (("case", ""), ("invariant", "inv-")):
        areas = collections.defaultdict(list)
        for s in by[kind]:
            areas[s["area"]].append(s)
        for area, v in sorted(areas.items()):
            n = -(-len(v) // a.chunk)
            key = prefix + re.sub(r"[^a-z0-9]+", "-", area.lower()).strip("-")
            for i in range(n):
                chunks.append((f"{key}-{seen[key] + 1}", area, v[i * len(v) // n:(i + 1) * len(v) // n]))
                seen[key] += 1
    to_seed = {}
    if a.seed:
        for kind, fname in (("case", "cases.jsonl"), ("invariant", "invariants.jsonl")):
            have = {r["id"] for r in load(cat / fname)} if (cat / fname).is_file() else set()
            clash = [s["id"] for s in by[kind] if s["id"] in have]
            if clash and not a.force:
                print(f"assemble-stubs: already in {cat / fname}: {clash[:5]} (--force skips them)", file=sys.stderr)
                return 2
            to_seed[kind] = [s for s in by[kind] if s["id"] not in have]
    if not a.dry_run:
        out.mkdir(parents=True, exist_ok=True)
        w = lambda p, rs: p.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rs), encoding="utf-8", newline="\n")
        for k, v in by.items():
            w(out / f"{a.name}-{k}.jsonl", v)
        for name, _, part in chunks:
            w(out / f"elab-{name}.jsonl", part)
        (out / f"chunks-{a.name}.tsv").write_text("".join(f"{n}\t{ar}\t{len(p)}\n" for n, ar, p in chunks), encoding="utf-8",
                                                  newline="\n")
        if a.seed:
            for kind, fname in (("case", "cases.jsonl"), ("invariant", "invariants.jsonl")):
                if to_seed[kind]:
                    old = load(cat / fname) if (cat / fname).is_file() else []
                    w(cat / fname, sorted(old + [seeded(s, kind) for s in to_seed[kind]], key=lambda r: r["id"]))
            if pruned:   # the numbering scripts read it, so that no ID is given out twice
                old = load(out / "pruned.jsonl") if (out / "pruned.jsonl").is_file() else []
                w(out / "pruned.jsonl", old + [s for s in pruned if s["id"] not in {o["id"] for o in old}])
            add_pruned(cat / "pruned.tsv", [(s["id"], classes[s["id"]][0], s["scenario"], *classes[s["id"]][2:]) for s in pruned])
    print(f"assemble-stubs: {', '.join(f'{k} {len(v)}' for k, v in sorted(by.items()))}; {len(chunks)} chunk(s)"
          + (f"; pruned {len(pruned)}" if pruned else "")
          + (" (dry run)" if a.dry_run else "") + (", seeded" if a.seed and not a.dry_run else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
