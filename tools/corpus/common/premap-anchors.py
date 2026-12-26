#!/usr/bin/env python3
"""Pre-map on-disk anchor keys from the stubs' anchors (corpus-discover step 7, before the map units).

Usage, from the repository root:
    python tools/corpus/common/premap-anchors.py --fs <fs> [--dry-run]

Elaborated records do not carry their stub's `anchors`; the stub files still do. For every key of the lists in
.corpus-work/<fs>/lists/on-disk/*.tsv that a stub names in `anchors` (or `anchor_keys`), and whose stub ID is a live case of
catalog/<fs>/cases.jsonl (a retired one counts as its live `moved_to`), adds a row `list<TAB>key<TAB>case IDs<TAB>` to
catalog/<fs>/map.tsv unless the key has a row there. Stub files read: .corpus-work/<fs>/dups/*/merged.jsonl,
.corpus-work/<fs>/stubs/*.jsonl and .corpus-work/<fs>/stubs/*/merged.jsonl. Then run unmapped-anchors.py for what is left.
Prints one line. Exit 2 on bad input. Python 3.9+, stdlib only.
"""
import argparse
import collections
import glob
import json
import sys
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fs", required=True)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    work, cat = Path(f".corpus-work/{a.fs}"), Path(f"catalog/{a.fs}")
    keys = {}
    try:
        for f in sorted((work / "lists" / "on-disk").glob("*.tsv")):
            lines = f.read_text(encoding="utf-8").splitlines()
            ki = lines[0].split("\t").index("key")
            for l in lines[1:]:
                c = l.split("\t")
                if len(c) > ki and c[ki]:
                    keys[c[ki]] = f.stem
        recs = [json.loads(l) for l in (cat / "cases.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    except (OSError, ValueError) as e:
        print(f"premap-anchors: {e}", file=sys.stderr)
        return 2
    byid = {r["id"]: r for r in recs}
    live = {}
    for r in recs:
        t, seen = r, set()
        while t.get("status") == "retired" and t.get("moved_to") in byid and t["id"] not in seen:
            seen.add(t["id"])
            t = byid[t["moved_to"]]
        if t.get("status") != "retired":
            live[r["id"]] = t["id"]
    ids = collections.defaultdict(set)
    files = glob.glob(str(work / "dups" / "*" / "merged.jsonl")) + glob.glob(str(work / "stubs" / "*.jsonl")) \
        + glob.glob(str(work / "stubs" / "*" / "merged.jsonl"))
    for f in files:
        for l in Path(f).read_text(encoding="utf-8").splitlines():
            if not l.strip():
                continue
            s = json.loads(l)
            if s.get("id") in live:
                for k in s.get("anchors") or s.get("anchor_keys") or []:
                    if k in keys:
                        ids[k].add(live[s["id"]])
    mp = cat / "map.tsv"
    lines = mp.read_text(encoding="utf-8").splitlines() if mp.is_file() else ["list\tkey\tcases\tnot_relevant_reason"]
    have = {tuple(l.split("\t")[:2]) for l in lines[1:]}
    add = [f"{keys[k]}\t{k}\t{','.join(sorted(v))}\t" for k, v in sorted(ids.items()) if (keys[k], k) not in have]
    if not a.dry_run:
        mp.write_text("\n".join(lines + add) + "\n", encoding="utf-8", newline="\n")
    print(f"premap-anchors: {len(add)} key(s) mapped of {len(keys)}" + (" (dry run)" if a.dry_run else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
