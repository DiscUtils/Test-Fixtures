#!/usr/bin/env python3
"""Holds the designs of the built images against their records: what a record's route says and the design does not have.

    record-departures.py [SLUG or pattern ...]

An edit of a record must be in the design's edit step: the same offset in its structure, and the same bytes (that they reached the disk, and the right place, is what the tally's
check.broken and the case rule ask). For a writer's route, every option of the record must be in the format command, the mount or a remount. A case agrees when one of its routes is wholly there.
What departs is held against catalog/btrfs/departures.tsv (record, image, why): a line there settles it, `*` as the image: in all. Exit 1 when one is not settled. Python 3.10+, standard library only."""
import csv
import fnmatch
import json
import re
import sys
from pathlib import Path

CATALOG = Path(__file__).resolve().parents[4] / "catalog" / "btrfs"
REPO = CATALOG.parents[1]


def edits(design):
    """{offset: [VALUE...]} of the edit steps."""
    out = {}
    for s in design["steps"]:
        a = s.get("argv") or []
        if a[:1] != ["$BTRFSEDIT"]:
            continue
        for f, v in zip(a, a[1:]):
            if m := re.fullmatch(r"[\w .]*@(\w+)", f):
                out.setdefault(int(m[1], 0), []).append(v)
    return out


def equal(edit, value):
    want = str(edit["value"]).strip()
    if m := re.fullmatch(r"u\d+ (\w+)", value):
        try:
            return int(want, 0) == int(m[1], 0)
        except ValueError:
            return False
    if m := re.fullmatch(r"u\d+ ([+-])(\w+)", value):            # a change of the value there: the record says `... | 0x..`, `... + N` or `... - N`
        w = re.search(r"([|+-])\s*(\w+)$", want)
        return bool(w) and (w[1] == "-") == (m[1] == "-") and int(w[2], 0) == int(m[2], 0) if w and re.fullmatch(r"0x[0-9a-fA-F]+|\d+", w[2]) else False
    if value == "flip":
        return "xor 0xff" in want.lower()
    if value.startswith("from "):
        return "backup root" in want
    return value.replace(" ", "").lower() == want.replace(" ", "").lower()


def main():
    want, bad, n = sys.argv[1:], 0, 0
    recs = {r["id"]: r for f in ("cases.jsonl", "invariants.jsonl") for r in map(json.loads, (CATALOG / f).read_text(encoding="utf-8").splitlines())}
    p = CATALOG / "departures.tsv"
    settled = {(r["record"], r["image"]): r["why"] for r in csv.DictReader(p.open(encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE)} if p.is_file() else {}
    for m in sorted((REPO / "images" / "btrfs").glob("*.manifest.json")):
        slug = m.name[:-len(".manifest.json")]
        if want and not any(fnmatch.fnmatch(slug, w) for w in want):
            continue
        design = json.loads((CATALOG / "designs" / f"{slug}.json").read_text(encoding="utf-8"))
        have, cfg = edits(design), design["configuration"]
        words = " ".join([*cfg["format"], "-o", ",".join(cfg["mount"]), *[" ".join(s["argv"]) for s in design["steps"] if s.get("argv", [""])[0] == "mount"]])
        for c in design["shows"]:
            r = recs[c]
            routes = r.get("break") or r.get("build") or []
            routes = [routes] if isinstance(routes, dict) else routes
            if k := re.search(r"-b(\d+)$", slug):
                routes = [routes[int(k[1])]]
            said = []
            for x in routes:
                if x.get("edits"):
                    said.append([f"{e['structure']} {e['field']}@{e['offset']} = {e['value']}" for e in x["edits"] if not any(equal(e, v) for v in have.get(int(e["offset"]), []))])
                else:
                    opts = [str(o) for o in x.get("options") or []]
                    said.append([o for o in opts if not all(w in words or w in ("mkfs.btrfs", "-n", "16384", "--csum", "crc32c", "-O", "extref", "no-holes", "-o") for w in re.split(r"[ :]", re.sub(r"^mount:", "", o)))])
            n += 1
            least = min(said, key=len, default=[])
            why = settled.get((c, slug)) or settled.get((c, "*"))
            if least and not why:
                bad += 1
                print(f"{slug}: {c}: {'; '.join(least)}"[:400])
    print(f"{n} case(s) held against their records, {bad} depart without a reason")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
