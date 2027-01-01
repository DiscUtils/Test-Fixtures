#!/usr/bin/env python3
"""Write the brief of a design unit: the planned images it makes, with each case's record, rule and plan row.

Usage (repository root):
  design-brief.py UNIT --like DESIGN[,DESIGN] [--note TEXT] SLUG[=ID,...]...    .corpus-work/xfs/briefs/designs-<UNIT>.md
SLUG alone takes every planned case of the image, SLUG=ID,... those. The method is .claude/skills/corpus-xfs/design-unit.md.
Exit 0, or 1 when a case is not planned for that image. Python 3.9+, stdlib only."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
CAT = ROOT / "catalog" / "xfs"
KEEP = ("scenario", "build", "variants", "requires", "excludes", "expected", "notes")


def table(name):
    lines = [x.split("\t") for x in (CAT / name).read_text(encoding="utf-8").splitlines() if x.strip() and not x.startswith("#")]
    return lines


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("unit")
    ap.add_argument("--like", required=True)
    ap.add_argument("--note", default="")
    ap.add_argument("images", nargs="+")
    a = ap.parse_args()
    plan = {x[0]: x for x in table("fixture-plan.tsv")}
    rules = {x[0]: x[1:] for x in table("tally-rules.tsv")}
    records = {}
    for line in (CAT / "cases.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            records[r["id"]] = r
    images = [x.partition("=")[::2] for x in a.images]
    files = [f"catalog/xfs/designs/{s}.json" for s, _ in images]
    out = [f"# Design unit {a.unit}", "", "kind: design (a kind of this format: the method is `.claude/skills/corpus-xfs/design-unit.md`, read it now)", "fs: xfs", "",
           "Goal: a design for each image below, tried until clean. This unit has no packet: the brief is the packet.", "",
           "You may write these files of the catalog, and no other: " + ", ".join(f"`{f}`" for f in files) + ".",
           "Finished designs as examples: " + ", ".join(f"`catalog/xfs/designs/{x}.json`" for x in a.like.split(",")) + ".", ""]
    if any(plan.get(c, [""] * 5)[4] == "field-edit" for s, ids in images for c in (ids.split(",") if ids else [c for c, x in plan.items() if x[1] == s])):
        out += ["Beside each, `<slug>-fixed.json`, when it is needed (the method says when).", ""]
    if a.note:
        out += [a.note, ""]
    md = (CAT / "fixture-plan.md").read_text(encoding="utf-8").splitlines()
    base = json.loads((CAT / "designs" / "xfs-val-4k-default.json").read_text(encoding="utf-8"))["configuration"]
    wrong = []
    for n, (slug, ids) in enumerate(images):
        ids = ids.split(",") if ids else [c for c, x in plan.items() if x[1] == slug]
        wrong += [f"{c} is not planned for {slug}" for c in ids if plan.get(c, ["", ""])[1] != slug] + ([] if ids else [f"no case is planned for {slug}"])
        conf = json.loads(json.dumps(base).replace(base["format"][base["format"].index("-L") + 1], slug[7:19].strip("-")))
        conf["format"] = [x.replace(x.split("uuid=")[1].split(",")[0], f"5f3b1c2a-0d4e-4a6b-9c11-{abs(hash_of(slug)):012x}") if "uuid=" in x else x for x in conf["format"]]
        out += [f"## Image `{slug}`", "", "Plan (image, format against the default, state, size in MiB, cases, about):", "",
                *[x for x in md if x.startswith(f"| `{slug}` ")], "", "Configuration to start from (the default's; the plan's second column says what to change):", "",
                "```json", json.dumps(conf), "```", ""]
        for c in ids:
            if c not in records or c not in plan:
                continue
            rule = rules.get(c, ["-", ""])
            out += [f"### {c}", "", f"- rule: `{rule[0]}`" + (f"; note: {rule[1]}" if len(rule) > 1 and rule[1] else ""),
                    f"- plan: other forms {plan[c][2]}; needs elsewhere {plan[c][3]}; method {plan[c][4]}" + (f"; {plan[c][5]}" if len(plan[c]) > 5 and plan[c][5] else "")]
            out += [f"- {k}: " + (v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)) for k in KEEP for v in [records[c].get(k)] if v] + [""]
    if wrong:
        print("\n".join(wrong), file=sys.stderr)
        return 1
    to = ROOT / ".corpus-work" / "xfs" / "briefs" / f"designs-{a.unit}.md"
    to.parent.mkdir(parents=True, exist_ok=True)
    to.write_text("\n".join(out), encoding="utf-8", newline="\n")
    print(f"{to.relative_to(ROOT).as_posix()}: {len(images)} images, {to.stat().st_size >> 10} KB")
    return 0


def hash_of(text):
    import hashlib
    return int(hashlib.sha256(text.encode()).hexdigest()[:12], 16)


if __name__ == "__main__":
    sys.exit(main())
