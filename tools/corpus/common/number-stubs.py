#!/usr/bin/env python3
"""Put lasting names where the units wrote provisional ones: candidate keys for ids, case names for the keys of judged candidates.

Usage, from the repository root:
    python tools/corpus/common/number-stubs.py --fs <fs> keys UNIT_DIR [...] [--dry-run]
    python tools/corpus/common/number-stubs.py --fs <fs> names --classes CLASSES.tsv [...] --lines FILE|UNIT_DIR [...] [--dry-run]

keys (step 3): in rows.tsv and out.tsv of the units, each id of a line in their stubs.jsonl (such as `V-volume-1` or
`K-<unit>-2`) becomes the line's `key`, by one map over all the units given. Then variation.py and merge-map.py can take the files.
names (after step 4): each `wanted` row of the judges' classes.tsv gets the case name TARGET-CLASS-AREA-NNN. The area comes from the
candidate line with its key (--lines: JSONL files, or folders with merged.jsonl or stubs.jsonl). Numbers go on per area over all classes,
after the highest that cases.jsonl, candidates.tsv (`old`, `into`) or names.tsv has. All rows of classes.tsv go to
catalog/<fs>/candidates.tsv: a `wanted` one has its name in `into` until merge.py finds its record written, a `removed` one there what has
the same sentence. In variation.tsv and map.tsv the name replaces the key. A key that has its name keeps it.
Stops with nothing written (exit 2): an id or key used twice, a line that apply-pass-review.py --check would refuse, a provisional id
without a line, a judged key without a line, a row whose fields do not fit its class, one that the judges are not sure of, or an `into`
that is no case and no candidate. Prints one line. Python 3.9+, stdlib only.
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import casebook  # noqa: E402

PROVISIONAL = re.compile(r"^(?:P[12]|[DVIKRS])-(?:[A-Za-z0-9_.-]+-)?\d+$")
OWN = {"VAL": set(), "DMG": {"cause", "cause_key"}, "GRD": {"guard", "structure", "bound"}, "CHK": {"check", "structure"}}
FIELDS = ("cause", "cause_key", "guard", "structure", "bound", "check")


class Bad(Exception):
    pass


def refuse(bad):
    if bad:
        raise Bad(f"{len(bad)} problem(s): {'; '.join(bad[:8])}")


# ---- keys
def keys(units, taken, dry):
    ids, seen, files, bad = {}, set(taken), {}, []
    for u in units:
        for s in casebook.read_lines(u / "stubs.jsonl") if (u / "stubs.jsonl").is_file() else []:
            faults = casebook.line_faults(s) + (["its id is used twice"] if s.get("id") in ids else []) + (["its key is taken"] if s.get("key") in seen else [])
            bad += [f"{u.name}: {s.get('id')}: {', '.join(faults)}"] if faults else []
            ids[s.get("id")] = s.get("key")
            seen.add(s.get("key"))
    for u in units:
        for f in (u / n for n in ("rows.tsv", "out.tsv")):
            if not f.is_file():
                continue
            text = f.read_text(encoding="utf-8")
            new = []
            for line in text.splitlines():
                cells = line.split("\t")
                bad += [f"{u.name}: {f.name} names {x} with no line in a stubs.jsonl" for c in cells for x in casebook.listed(c)
                        if PROVISIONAL.match(x) and x not in ids]
                new.append("\t".join(casebook.swap(c, ids) for c in cells))
            if new != text.splitlines():
                files[f] = "\n".join(new) + "\n"
    refuse(bad)
    for f, text in files.items() if not dry else ():
        f.write_text(text, encoding="utf-8", newline="\n")
    return f"{len(ids)} id(s) are keys now, {len(files)} file(s) changed"


# ---- names
def faults(r):
    """what does not fit in a judged row"""
    if r["state"] not in ("wanted", "open", "removed"):
        return [f"state {r['state']!r}"]
    out = ["not sure: the decide unit rules or leaves it open"] if r["state"] == "wanted" and r["sure"] == "no" else []
    out += ["`into` belongs to a removed row, and only there"] if bool(r["into"]) != (r["state"] == "removed") else []
    out += [f"no {c}" for c in ("form", *(("reason",) if r["state"] == "removed" else ())) if not r[c]]
    if r["state"] != "wanted":
        return out
    if r["class"] not in casebook.CLASSES:
        return out + [f"class {r['class']!r}"]
    want = OWN[r["class"]] - (set() if r["guard"] in casebook.BOUNDED else {"bound"})
    has = {f for f in FIELDS if r[f]}
    out += ["no mistake"] if not r["mistake"] else []
    out += [f"{r['class']} needs {', '.join(sorted(want - has))}"] if want - has else []
    out += [f"{r['class']} has {', '.join(sorted(has - want))}"] if has - want else []
    for field, words in (("cause", casebook.CAUSES), ("guard", casebook.GUARD_KINDS), ("bound", casebook.BOUNDS), ("check", casebook.CHECK_KINDS)):
        out += [f"{field} {r[field]!r}"] if r[field] and r[field] not in words else []
    return out


def used(catalog, rows):
    """{area: the highest number that a name in the catalog has or had}"""
    cells = [*casebook.cases(catalog), *(r[c] for r in rows for c in ("old", "into")), *(r["new"] for r in casebook.names(catalog))]
    top = {}
    for text in cells:
        for word in re.split(r"[\s,;#]+", text):
            if p := casebook.parse(word):
                top[p[2]] = max(top.get(p[2], 0), p[3])
    return top


def names(fs, catalog, classes, line_files, dry):
    lines, judged, bad = casebook.lines_by_key(line_files), {}, []
    for f in classes:
        for r in casebook.table(f, casebook.CLASS_COLUMNS):
            why = faults(r) + ([] if r["key"] in lines else ["no candidate line has this key"]) + (["judged twice"] if r["key"] in judged else [])
            bad += [f"{r['key']}: {', '.join(why)}"] if why else []
            judged[r["key"]] = r
    if not judged:
        bad.append("no judged rows")
    rows = {r["key"]: r for r in casebook.candidates(catalog)}
    cases, top, new = casebook.cases(catalog), used(catalog, rows.values()), {}
    bad += [f"{k}: into {r['into']!r} is no case and no candidate" for k, r in judged.items()
            if r["into"] and r["into"] not in cases and r["into"] not in judged and r["into"] not in rows]
    refuse(bad)
    for key, r in judged.items():
        row = {c: r[c] for c in casebook.CANDIDATE_COLUMNS}
        row["old"] = row["old"] or rows.get(key, {}).get("old", "")
        has = casebook.parse(rows[key]["into"]) if rows.get(key, {}).get("state") == "wanted" else None
        if has and r["state"] != "wanted":
            bad.append(f"{key}: has the name {rows[key]['into']}, and is judged {r['state']} now")
        if r["state"] == "wanted":
            if has:
                row["into"] = rows[key]["into"]
                bad += [f"{key}: has the name {row['into']}, and is judged {r['class']} in {lines[key]['area']} now"] \
                    if has[1:3] != (r["class"], lines[key]["area"]) else []
            else:
                area = lines[key]["area"]
                top[area] = top.get(area, 0) + 1
                row["into"] = f"{fs.upper()}-{r['class']}-{area}-{top[area]:03d}"
                if not casebook.parse(row["into"]):
                    bad.append(f"{key}: {row['into']} is no case name (area {area!r})")
            new[key] = row["into"]
        rows[key] = row
    refuse(bad)
    stands = casebook.standing(rows.values())
    for r in rows.values():
        if r["state"] == "removed" and r["into"] in new:
            r["into"] = new[r["into"]]
    if not dry:
        (catalog / "candidates.tsv").write_text(casebook.table_text(casebook.CANDIDATE_COLUMNS, rows.values()), encoding="utf-8", newline="\n")
        casebook.rename_in_tables(catalog, {k: v for k, v in stands.items() if k != v})
    count = lambda s: sum(r["state"] == s for r in judged.values())  # noqa: E731
    return f"{len(new)} case(s) named, {count('open')} open, {count('removed')} removed"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fs", required=True)
    sub = ap.add_subparsers(dest="what", required=True)
    k, n = sub.add_parser("keys"), sub.add_parser("names")
    k.add_argument("units", nargs="+", type=Path)
    n.add_argument("--classes", nargs="+", required=True)
    n.add_argument("--lines", nargs="+", required=True)
    for p in (k, n):
        p.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    catalog = Path("catalog") / a.fs
    try:
        said = keys(a.units, [r["key"] for r in casebook.candidates(catalog)], a.dry_run) if a.what == "keys" \
            else names(a.fs, catalog, a.classes, a.lines, a.dry_run)
    except (Bad, OSError, ValueError) as e:
        print(f"number-stubs: {e}", file=sys.stderr)
        return 2
    print(f"number-stubs: {said}" + (" (dry run)" if a.dry_run else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
