#!/usr/bin/env python3
"""keys.tsv from lists/recipe/tool-options.tsv (rules.md section 4).

Run:  python make-keys.py --lists <lists/recipe folder> --out keys.tsv
Keys: <tool>:<option> for every option row; sfdisk:<header> for the header lines rules.md section 4 names.
Commands, flags and per-partition fields are actions or arguments and get no key. Exits non-zero on anything missing.
"""
import argparse
import csv
import pathlib
import sys

HEADERS = ["label", "label-id", "first-lba", "last-lba", "table-length", "sector-size", "grain"]
TOOLS = ["sfdisk", "sgdisk", "parted", "pdisk"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lists", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    p = pathlib.Path(a.lists) / "tool-options.tsv"
    if not p.is_file():
        sys.exit(f"make-keys: missing {p}")
    with p.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
    keys, headers = [], set()
    for r in rows:
        if r["group"] == "option":
            keys.append((f"{r['item']}:{r['value']}", r["item"], "option", r["ref"]))
        elif r["group"] == "header" and r["value"] in HEADERS:
            headers.add(r["value"])
            keys.append((f"{r['item']}:{r['value']}", r["item"], "option", r["ref"]))
    missing = [h for h in HEADERS if h not in headers] + [t for t in TOOLS if not any(k[1] == t for k in keys)]
    if missing:
        sys.exit(f"make-keys: no rows for {missing}")
    # second count, from the list text
    second = sum(1 for r in rows if "|option|" in r["key"]) + len(headers)
    if second != len(keys) or len({k[0] for k in keys}) != len(keys):
        sys.exit(f"make-keys: count mismatch or duplicate key ({len(keys)} vs {second})")
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("key\ttool\tkind\tpointer\n")
        f.writelines("\t".join(k) + "\n" for k in keys)
    print(f"{len(keys)} keys: " + ", ".join(f"{t}={sum(k[1] == t for k in keys)}" for t in TOOLS))


if __name__ == "__main__":
    main()
