#!/usr/bin/env python3
"""Cut the judged candidates into the elaboration step's input (corpus-discover step 5), after number-stubs.py named them.

Usage, from the repository root:
    python tools/corpus/common/assemble-stubs.py --fs <fs> --name <batch> --classes CLASSES.tsv [...] --lines FILE|UNIT_DIR [...]
           [--chunk 12] [--force] [--dry-run]

Joins the `wanted` rows of the judges' classes.tsv with their candidate lines (JSONL files, or folders with merged.jsonl or stubs.jsonl)
by `key`, and takes each name from `into` of catalog/<fs>/candidates.tsv. A key without a row there has its record (merge.py drops the
row then) and is left out. Writes, in
.corpus-work/<fs>/stubs/:
  elab-<area>-<n>.jsonl   the cases of an area in even chunks of at most --chunk, in ID order: id, class, area, scenario (the judges'
                          form), mistake, the class's own field (`cause` with kind and key, `guard`, or `check`), and anchors, pointers
                          and notes of the line, the judges' pointer first; numbered after the chunks of that area that are there
  chunks-<batch>.tsv      `chunk<TAB>area<TAB>records`, a line per chunk, for `driver.py add --records`
  <batch>-recipe.jsonl    the lines of kind `recipe`, when there are any
A batch name already used is refused without --force. Prints one line. Exit 2, with nothing written, on bad input: a key without line or
without name, or a line at fault. Python 3.9+, stdlib only.
"""
import argparse
import collections
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import casebook  # noqa: E402


def given(row, line, name):
    """the record of an elaboration unit's given.jsonl"""
    out = {"id": name, "class": row["class"], "area": line["area"], "scenario": row["form"], "mistake": row["mistake"]}
    if row["class"] == "DMG":
        out["cause"] = {"kind": row["cause"], "key": row["cause_key"]}
    elif row["class"] == "GRD":
        out["guard"] = {"structure": row["structure"], "kind": row["guard"], **({"bound": row["bound"]} if row["bound"] else {})}
    elif row["class"] == "CHK":
        out["check"] = {"kind": row["check"], "of": row["structure"]}
    out["anchors"] = line.get("anchors") or []
    out["pointers"] = list(dict.fromkeys(([row["pointer"]] if row["pointer"] else []) + (line.get("pointers") or [])))
    return {**out, **({"notes": line["notes"]} if line.get("notes") else {})}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fs", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--classes", nargs="+", required=True)
    ap.add_argument("--lines", nargs="+", required=True)
    ap.add_argument("--chunk", type=int, default=12)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    if a.chunk < 1:
        ap.error("--chunk must be 1 or more")
    out, catalog = Path(f".corpus-work/{a.fs}/stubs"), Path(f"catalog/{a.fs}")
    try:
        lines = casebook.lines_by_key(a.lines)
        wanted = {r["key"]: r for f in a.classes for r in casebook.table(f, casebook.CLASS_COLUMNS) if r["state"] == "wanted"}
        name = {r["key"]: r["into"] for r in casebook.candidates(catalog) if r["state"] == "wanted" and casebook.parse(r["into"])}
        written = casebook.cases(catalog)
    except (OSError, ValueError) as e:
        print(f"assemble-stubs: {e}", file=sys.stderr)
        return 2
    keys = {r["key"] for r in casebook.candidates(catalog)}
    bad = [f"{k}: no candidate line" for k in wanted if k not in lines]
    bad += [f"{k}: no name in candidates.tsv (run number-stubs.py names first)" for k in wanted if k in keys and k not in name]
    bad += [] if keys & set(wanted) else ["none of the wanted keys has a row in candidates.tsv (run number-stubs.py names first)"]
    if bad:
        print(f"assemble-stubs: {len(bad)} problem(s): {'; '.join(bad[:8])}", file=sys.stderr)
        return 2
    table = out / f"chunks-{a.name}.tsv"
    if table.exists() and not (a.force or a.dry_run):
        print(f"assemble-stubs: batch {a.name} exists ({table.name}); --force writes it again as new chunks", file=sys.stderr)
        return 2
    areas = collections.defaultdict(list)
    for k, row in wanted.items():
        if k in name and name[k] not in written:
            areas[lines[k]["area"]].append(given(row, lines[k], name[k]))
    seen = collections.Counter()
    for f in out.glob("elab-*.jsonl"):
        if m := re.match(r"elab-(.+)-(\d+)\.jsonl$", f.name):
            seen[m[1]] = max(seen[m[1]], int(m[2]))
    chunks = []
    for area, v in sorted(areas.items()):
        v.sort(key=lambda r: r["id"])
        n = -(-len(v) // a.chunk)
        for i in range(n):
            seen[area.lower()] += 1
            chunks.append((f"{area.lower()}-{seen[area.lower()]}", area, v[i * len(v) // n:(i + 1) * len(v) // n]))
    recipes = [r for r in lines.values() if r["kind"] == "recipe"]
    if not a.dry_run:
        out.mkdir(parents=True, exist_ok=True)
        w = lambda p, rs: p.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rs), encoding="utf-8", newline="\n")  # noqa: E731
        for c, _, part in chunks:
            w(out / f"elab-{c}.jsonl", part)
        if recipes:
            w(out / f"{a.name}-recipe.jsonl", recipes)
        table.write_text("".join(f"{c}\t{ar}\t{len(p)}\n" for c, ar, p in chunks), encoding="utf-8", newline="\n")
    done = len(wanted) - sum(len(p) for *_, p in chunks)
    print(f"assemble-stubs: {len(wanted) - done} case(s) in {len(chunks)} chunk(s), {done} left out as written, {len(recipes)} recipe(s)"
          + (" (dry run)" if a.dry_run else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
