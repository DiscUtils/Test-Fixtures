#!/usr/bin/env python3
"""Checks catalog/squashfs/word-differs.tsv: every word that an image's stored observation has and its record does not state stands there with who is
right and why, and nothing else does. Runs no VM.

    python word-differs.py     from the root of the repo; needs .corpus-work/squashfs/observe. Exit 1 when a line is missing, old or without a reason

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
    records, now, bad = wd.cmp.load_records(ROOT / "catalog/squashfs"), {}, []
    for p in sorted((ROOT / "images/squashfs").glob("*.manifest.json")):
        slug = p.name[:-len(".manifest.json")]
        f = ROOT / f".corpus-work/squashfs/observe/{slug}.observation.json"
        if not f.is_file():
            bad.append(f"{slug}: not observed")
            continue
        o = json.loads(f.read_text(encoding="utf-8"))
        now.update({r[:3]: r[3:5] for r in wd.rows(o, records, set())})
    with (ROOT / "catalog/squashfs/word-differs.tsv").open(encoding="utf-8", newline="") as f:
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
