#!/usr/bin/env python3
"""Checks catalog/xfs/word-differs.tsv: every word that the stored observation of an image, or of the try of a break without an image, has and its record does not state stands there with who is
right and why, and nothing else does. Runs no VM.

    python word-differs.py [--write]     from the root of the repo; needs .corpus-work/xfs/observe. Exit 1 when a line is missing, old or without a reason

--write makes the table anew: a line keeps its reason, a new one takes that of the same case, or none.

Column `right`: both (another option, tool call or volume than the record's, or what the unbroken volume does already), record (the observation says
less than happened), image (the record's word is wrong)."""
import csv
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
spec = importlib.util.spec_from_file_location("word_differences", ROOT / "tools/corpus/common/word-differences.py")
wd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wd)


def main():
    records, now, bad = wd.cmp.load_records(ROOT / "catalog/xfs"), {}, []
    images = {p.name[:-len(".manifest.json")] for p in (ROOT / "images/xfs").glob("*.manifest.json")}
    tried = {p.parent.name for p in (ROOT / ".corpus-work/xfs/tries").glob("*-inv-*/observation.json")} - images
    broken = {r[0] for r in csv.reader((ROOT / "catalog/xfs/break-table.tsv").open(encoding="utf-8", newline=""), delimiter="\t")}
    for slug in sorted(images | {t for t in tried if t.split("-inv-", 1)[1].upper() in broken}):
        f = ROOT / (f".corpus-work/xfs/observe/{slug}.observation.json" if slug in images else f".corpus-work/xfs/tries/{slug}/observation.json")
        if not f.is_file():
            bad.append(f"{slug}: not observed")
            continue
        o = json.loads(f.read_text(encoding="utf-8"))
        now.update({r[:3]: r[3:5] for r in wd.rows(o, records, set())})
    path = ROOT / "catalog/xfs/word-differs.tsv"
    if "--write" in sys.argv[1:]:
        given = {}
        old = [x.split("\t") for x in path.read_text(encoding="utf-8").splitlines()[1:]] if path.exists() else []
        given.update({x[0]: tuple(x[5:7]) for x in old if x[6]})
        given.update({(x[0], x[1], x[2]): tuple(x[5:7]) for x in old if x[6]})
        lines = ["\t".join((*k, *map(str, v), *(given.get(k) or given.get(k[1]) or given.get(k[0]) or ("", "")))) for k, v in sorted(now.items())]
        path.write_text("\n".join(["case\timage\trole\tstated\tobserved\tright\twhy", *lines]) + "\n", encoding="utf-8", newline="\n")
    with path.open(encoding="utf-8", newline="") as f:
        table = {(r["case"], r["image"], r["role"]): r for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)}
    bad += [f"{' '.join(k)}: {now[k][0]} -> {now[k][1]} is not in the table" for k in now if k not in table]
    for k, r in table.items():
        if (r["stated"], r["observed"]) != now.get(k):
            bad.append(f"{' '.join(k)}: no longer so ({now.get(k, 'the words agree')})")
        if r["right"] not in ("both", "record", "image") or not (r["why"] or "").strip():
            bad.append(f"{' '.join(k)}: without who is right, or why")
    print(*bad, f"word-differs: {len(now)} words, {len(bad)} problem(s)", sep="\n")
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main())
