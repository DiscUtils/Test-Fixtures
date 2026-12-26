#!/usr/bin/env python3
"""The planned images whose edit cases get in each other's way. The rules that a volume nobody edited meets are rule-check.py's
(tools/corpus/common, `--make-plain`).

For each planned image that several edit cases share, every case's edits are made alone on a volume of that image's
format (recordedits.py: each object case has a directory and an object of its own), and a case's rule is tried on the volume with all the
others' edits but its own. It must not hold there, or hold only at another case's object, which is printed as `elsewhere` (the engine
does not count such an object for the case). Two cases whose edits change the same byte differently are printed too. A case whose edits
cannot be read from its record, or after whose own edits its rule does not hold, is not tried and is no neighbour: it is counted, and named
with --verbose.

Usage (in WSL as root, the pinned udftools on PATH): neighbour-rules.py [--catalog DIR] [--verbose]
exit 1 when a rule is met or two cases collide"""
import argparse
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "tools" / "corpus" / "common"))
import tally  # noqa: E402
import tally_udf as tu  # noqa: E402

sys.path.insert(0, str(HERE))
import recordedits as re_  # noqa: E402

spec = importlib.util.spec_from_file_location("make_plan", HERE / "make-plan.py")
mp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mp)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--catalog", type=Path, default=ROOT / "catalog" / "udf")
    ap.add_argument("--verbose", action="store_true")
    a = ap.parse_args()
    live, cases = mp.load(a.catalog)
    rules = tally.load_rules("udf")
    texts = {c: x[0] for c, x in rules.items()}
    return 1 if neighbours(a, cases, rules, texts) else 0


def neighbours(a, cases, rules, texts):
    _, _, _, rows, fixtures, _ = mp.plan(a.catalog)
    homes = {}
    by_hand = {x.split("\t")[1] for x in (ROOT / "catalog" / "udf" / "fixture-plan-overrides.tsv").read_text(encoding="utf-8").splitlines()[1:]}
    for c, (home, method, _) in rows.items():
        if method == "field-edit" and "volume" not in fixtures.get(home, {}).get("opts", {}) and not fixtures[home].get("designed"):
            homes.setdefault(home, []).append(c)
    env = {**os.environ, "TZ": "UTC"}
    tried = wrong = 0
    left = []
    with tempfile.TemporaryDirectory(prefix="udf-near-") as d:
        for home, ids in sorted(homes.items()):
            if len(ids) < 2 or home in by_hand:                # by hand: one edit that is several cases
                continue
            opts, img = fixtures[home]["opts"], Path(d) / "base.img"
            todo = [(c, first_edit(cases[c]), texts.get(c, "-")) for c in ids]
            objects = [x for x in todo if x[0].split("-")[1] in mp.OBJECTS]
            try:
                re_.format_volume(img, opts, env)
                own = re_.make_subjects(img, objects or [("", {"edits": []}, "")] * 3, "fe" if opts.get("--udfrev", "0x0201") < "0x0200" else "efe")
            except re_.Cannot as x:
                left += [(c, f"no model of {home}: {x}") for c in ids]
                continue
            base = img.read_bytes()
            patches = {}
            for c, b, rule in todo:
                try:
                    p = re_.patch(img, b, bases(b, cases), own.get(c))
                    hit = held(d, base, [p], {c: rules.get(c, ("-", ""))}).get(c)
                    if not hit:
                        raise re_.Cannot("its rule does not hold after its own edits" if rule != "-" else "no rule")
                    patches[c] = p
                except re_.Cannot as x:
                    left.append((c, str(x)))
            for c in patches:
                others = {k: p for k, p in patches.items() if k != c}
                clash = [k for k, p in others.items() if any(p.get(o, v) != v for o, v in patches[c].items())]
                for k in clash:
                    if c < k:
                        print(f"collide\t{home}\t{c}\t{k}")
                        wrong += 1
                tried += 1
                where = held(d, base, list(others.values()), {c: rules[c]}).get(c)
                if where and where != "volume" and not any(w.startswith(own.get(c, ("//",))[0] + "/") or w == own.get(c, ("//",))[0] for w in where):
                    if a.verbose:
                        print(f"elsewhere\t{home}\t{c}\t{where[0]}\t{rules[c][0]}")
                elif where:
                    print(f"neighbour\t{home}\t{c}\t{where if where == 'volume' else where[0]}\t{rules[c][0]}")
                    wrong += 1
    if a.verbose:
        for c, why in left:
            print(f"not tried\t{c}\t{why}")
    print(f"neighbour-rules: {tried} edit cases of shared images tried beside their neighbours, {wrong} met or colliding, {len(left)} not tried")
    return wrong


def first_edit(r):
    return next(b for b in mp.builds(r) if b.get("by") == "field-edit")


def bases(b, cases, depth=0):
    """The edits of the cases this one starts from, the first one first"""
    base = cases.get(b.get("base"))
    b = mp.builds(base)[0] if base and mp.builds(base) else None
    return bases(b, cases, depth + 1) + [b] if b and b.get("by") == "field-edit" and depth < 5 else []


def held(folder, base, patches, rules):
    """{case: 'volume' or the paths} of the rules met on the volume with these patches"""
    data = bytearray(base)
    for p in patches:
        for o, v in p.items():
            data[o] = v
    img = Path(folder) / "try.img"
    img.write_bytes(data)
    f = tu.facts(str(img))
    return tally.found_all(dict(f, objects=re_.listed(f)), rules, tu.VOLUME_PREFIXES)


if __name__ == "__main__":
    sys.exit(main())
