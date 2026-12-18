#!/usr/bin/env python3
"""Migrate `variants` to the machine-readable shape of record-format version 2 (section 6, B4), and turn prose variants that name an
option value into setting variants.

Usage:
    python tools/corpus/common/migrate-variants.py catalog/<fs>/cases.jsonl [--keys catalog/<fs>/keys.tsv]
        [--map "<prose name>|<option key>[|<value template>]" ...] [--check]

Each variant is {"setting": <option key or "mount">, "values": [...]} or {"prose": <what varies>, "values": [...]}. A variant whose
`setting` is free text (not `<tool>:<option>`, not `mount`, and not a row of keys.tsv when given) keeps its values and moves its
text under the key `prose`. A `setting` that is already a key stays.

--map names a prose variant that is really an option value: `block size|mkfs.ext4:-b`, or with a template
`group descriptor size|mkfs.ext4:-E|desc_size={}`. A prose variant is converted when its name, with a trailing parenthetical
dropped and case ignored, equals the map's name, and every value is a bare number (`1024`); each value becomes the template filled
with it (the number itself without a template). A value with words in it (`8192 (unobserved)`, `1024 (s_first_data_block 1)`)
keeps the variant prose: the words say something the setting cannot. Record-format section 6: `requires` never lists a setting
that `variants` varies, so a `requires` entry of the key (the record's or a route's) that only pinned a representative, one of the
new values or the bare option name of the template (`desc_size`), is dropped (`requires-unpinned`); one with another value blocks
the conversion (`map-blocked`).
Where a prose variant names no setting no guess is made. Prints one line of counts, and with --map one line per converted record;
rewrites changed lines only. --check writes nothing and exits 1 when a line would change. Variants of retired records are migrated
too.
"""
import argparse
import json
import re
import sys
from collections import Counter

OPTION_KEY = re.compile(r"^[^:\s]+:\S+$")
BARE = re.compile(r"^[0-9]+$")


def norm(name):
    return re.sub(r"\s*\(.*\)\s*$", "", str(name)).strip().lower()


def requires_lists(r):
    lists = [r["requires"]] if isinstance(r.get("requires"), list) else []
    b = r.get("build")
    for route in (b if isinstance(b, list) else [b]):
        if isinstance(route, dict) and isinstance(route.get("requires"), list):
            lists.append(route["requires"])
    return lists


def pinned(r, key, values, name):
    """The `requires` entries of `key`, and whether each is the representative of the new variant: one of its values, or the bare
    option name the template fills (`desc_size` for `desc_size=128`)."""
    found = [e for lst in requires_lists(r) for e in lst if isinstance(e, dict) and e.get("option") == key]
    return found, all(str(e.get("value", "")) in values or (name and str(e.get("value", "")) == name) for e in found)


def unpin(r, key):
    for lst in requires_lists(r):
        lst[:] = [e for e in lst if not (isinstance(e, dict) and e.get("option") == key)]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file")
    ap.add_argument("--keys")
    ap.add_argument("--map", action="append", default=[])
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    keys = None
    if args.keys:
        with open(args.keys, encoding="utf-8") as f:
            keys = {ln.split("\t")[0] for ln in f.read().splitlines()[1:] if ln.strip()}
    maps = {}
    for m in args.map:
        parts = m.split("|")
        if len(parts) not in (2, 3) or not OPTION_KEY.match(parts[1]):
            print(f"error: --map {m!r}: want '<prose name>|<option key>[|<template>]'", file=sys.stderr)
            return 2
        maps[parts[0].strip().lower()] = (parts[1], parts[2] if len(parts) == 3 else "{}")
    counts, out, changed, report = Counter(), [], 0, []
    with open(args.file, encoding="utf-8", newline="") as f:
        lines = f.read().split("\n")
    for line in lines:
        if not line.strip():
            out.append(line)
            continue
        r = json.loads(line)
        vs = r.get("variants")
        if isinstance(vs, list) and vs:
            new, ch = [], False
            for v in vs:
                if isinstance(v, dict) and "setting" in v and isinstance(v["setting"], str):
                    s = v["setting"]
                    ok = s == "mount" or (OPTION_KEY.match(s) and (keys is None or s in keys))
                    if ok:
                        counts["setting"] += 1
                    else:
                        v = {"prose": s, "values": v["values"]}
                        counts["to-prose"] += 1
                        ch = True
                elif isinstance(v, dict) and "prose" in v and norm(v["prose"]) in maps and isinstance(v.get("values"), list):
                    key, tpl = maps[norm(v["prose"])]
                    vals = [tpl.format(x) for x in v["values"]]
                    found, rep = pinned(r, key, vals, tpl.split("=", 1)[0] if "=" in tpl else "")
                    if not all(BARE.match(str(x)) for x in v["values"]):
                        counts["map-worded"] += 1
                    elif found and not rep:
                        counts["map-blocked"] += 1
                        report.append(f"blocked {r.get('id')}: {v['prose']!r} (requires sets {key} to a value the variant lacks)")
                    else:
                        if found:
                            unpin(r, key)
                            counts["requires-unpinned"] += 1
                        v = {"setting": key, "values": vals}
                        counts["prose-to-setting"] += 1
                        report.append(f"converted {r.get('id')}: {key} {' '.join(vals)}"
                                      + (f" (requires {key} {', '.join(str(e.get('value')) for e in found)} dropped)" if found else ""))
                        ch = True
                new.append(v)
            if ch:
                r["variants"] = new
                changed += 1
                line = json.dumps(r, ensure_ascii=False)
        out.append(line)
    if changed and not args.check:
        with open(args.file, "w", encoding="utf-8", newline="") as f:
            f.write("\n".join(out))
    for x in report:
        print(x)
    print(f"records-changed={changed}", " ".join(f"{k}={v}" for k, v in counts.items()))
    return 1 if args.check and changed else 0


if __name__ == "__main__":
    sys.exit(main())
