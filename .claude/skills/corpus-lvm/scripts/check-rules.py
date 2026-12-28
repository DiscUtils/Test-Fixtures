#!/usr/bin/env python3
"""The checks of catalog/lvm/case-rules.tsv that tally.py check-rules cannot make, because they need the cases and the images.

Usage: check-rules.py [--catalog DIR] [--forms]
  --catalog  the folder with cases.jsonl (default: catalog/lvm of this repository; the rules and designs are always this repository's)
  --forms    also print, for every rule marked `partial`, which of its alternatives no image holds

Problems (exit 1):
  alternatives   a rule with ` | ` whose note starts with neither `same` (the alternatives are one form of the case in several places or
                 spellings) nor `partial` (one of them is not the whole case)
  equal          two cases with one rule, unless the note of one says `duplicate of LVM-...`
  unedited       a case that only an edit makes, or that a reader refuses or warns about, held without aim by an image no edit was made on
  no case        a rule of a case the catalog does not have
  elsewhere      a case with a volume or group named after it whose rule holds on other objects only (tally.py elsewhere knows the
                 /cases/<ID>/subject files of a file system only); a line `elsewhere<TAB>LVM-...<TAB>reason` of catalog/lvm/rule-ok.tsv accepts it
  shared         a case without a volume, group or PV of its own in a fixture whose design says `refuses`: its reader word would be that of
                 every volume there; a line `shared<TAB>LVM-...<TAB>reason`
                 of rule-ok.tsv accepts it
Listed, not a problem: cases of the reader word `unobserved` that a writer makes and an image not aiming at them holds.
Python 3.9+, standard library.
"""
import argparse
import json
import sys
from pathlib import Path

REPO = next(p for p in Path(__file__).resolve().parents if (p / "catalog").is_dir() and (p / "tools").is_dir())
sys.path.insert(0, str(REPO / "tools" / "corpus" / "common"))
import tally  # noqa: E402


ap = argparse.ArgumentParser()
ap.add_argument("--catalog", type=Path, default=REPO / "catalog" / "lvm")
ap.add_argument("--forms", action="store_true")
a = ap.parse_args()
cases = {}
for line in (a.catalog / "cases.jsonl").read_text(encoding="utf-8").splitlines():
    c = json.loads(line)
    if c.get("status") != "retired":
        cases[c["id"]] = c
rules = tally.load_rules("lvm")
prefixes = tally.plugin("lvm").VOLUME_PREFIXES
accepted = tally.rules_ok("lvm")
bad, seen, unobserved = [], {}, set()
for cid, (rule, note) in rules.items():
    if cid not in cases:
        bad.append(f"no case: {cid}")
    if " | " in rule and not note.startswith(("same", "partial")):
        bad.append(f"alternatives: {cid} is not marked")
    if rule != "-":
        seen.setdefault(rule, []).append(cid)
for rule, ids in seen.items():
    if sum(1 for i in ids if "duplicate of LVM-" not in rules[i][1]) > 1:
        bad.append(f"equal: {', '.join(ids)}")
forms = {cid: [None] * len(rule.split(" | ")) for cid, (rule, note) in rules.items() if note.startswith("partial")}
images = 0
for p in sorted((REPO / "images" / "lvm").glob("*.tally.json")):
    t = json.loads(p.read_text(encoding="utf-8"))
    log = (REPO / "images" / "lvm" / f"{t['fixture']}.build.json").read_text(encoding="utf-8")
    aimed = set(tally.build_cases("lvm", t["fixture"]))
    facts = next(f for _, f in tally.stored_walk(t) if f)
    images += 1
    design = REPO / "catalog" / "lvm" / "designs" / f"{t['fixture']}.json"
    refuses = design.is_file() and json.loads(design.read_text(encoding="utf-8")).get("refuses") is True
    for cid in sorted(aimed & set(rules)):
        own = tally.plugin("lvm").own_paths(cid, facts["objects"])
        where = tally.evaluate_all(tally.parse(rules[cid][0]), facts, prefixes) if rules[cid][0] != "-" else None
        if own and isinstance(where, list) and not own & set(where) and ("elsewhere", cid) not in accepted:
            bad.append(f"elsewhere: {t['fixture']} makes {cid} on {', '.join(where[:3])}, not on its own volume")
        if refuses and not own and ("shared", cid) not in accepted:
            bad.append(f"shared: {t['fixture']} has no volume or group named after {cid}")
    held = {i for i, (rule, _) in rules.items() if rule != "-" and tally.evaluate_all(tally.parse(rule), facts, prefixes)}
    for cid in sorted(held & set(cases)):
        c = cases[cid]
        routes = c["build"] if isinstance(c["build"], list) else [c["build"]]
        reader = c["expected"].get("reader")
        if cid not in aimed and "lvmedit" not in log and (all(x["by"] != "writer" for x in routes) or reader not in ("reads-as-valid", "unobserved")):
            bad.append(f"unedited: {t['fixture']} holds {cid} ({reader}): {rules[cid][0]}")
        elif reader == "unobserved" and cid not in aimed:
            unobserved.add(cid)
        if cid in forms:
            for i, alt in enumerate(rules[cid][0].split(" | ")):
                if tally.evaluate_all(tally.parse(alt), facts, prefixes):
                    forms[cid][i] = t["fixture"]
for x in bad:
    print(x)
if unobserved:
    print(f"held without aim, reader word unobserved ({len(unobserved)}): " + ", ".join(sorted(unobserved)))
if a.forms:
    for cid, got in forms.items():
        missing = [alt for alt, x in zip(rules[cid][0].split(" | "), got) if x is None]
        if missing:
            print(f"{cid}: no image holds {' | '.join(missing)} ({rules[cid][1]})")
print(f"check-rules: {len(rules)} rules, {len(forms)} partial, {images} images, {len(bad)} problem(s)")
sys.exit(1 if bad else 0)
