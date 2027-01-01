#!/usr/bin/env python3
"""Tests for pack.py (corpus-build section 1): greedy placement with requires / excludes, variants as items, own fixtures for
alone items, broken cases, the configuration, stable slugs on a rerun, --check.
Run: python tools/corpus/common/tests/fixture/test_pack.py   (stdlib only; exit 1 on a failed expectation)"""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

COMMON = Path(__file__).resolve().parents[2]
PACK = COMMON / "pack.py"

checks = 0
failures = 0


def check(name, cond, detail=""):
    global checks, failures
    checks += 1
    if not cond:
        failures += 1
        print(f"FAIL {name}" + (f": {detail}" if detail else ""))


def opt(o, v):
    return {"option": f"mkfs.ext4:{o}", "value": v}


def case(cid, req=(), exc=(), area="files", result="reads-as-valid", variants=(), era="latest", **route):
    return {"id": cid, "area": area, "requires": list(req), "excludes": list(exc), "variants": list(variants),
            "build": [{"by": "writer", "writer": "ext4 driver", "options": [], "era": era, "how": "x", **route}],
            "expected": {"result": result}}


CASES = [
    case("EXT4-VAL-A-001", [opt("-O", "extent")]),
    case("EXT4-VAL-A-002", [opt("-I", "256")], [opt("-O", "inline_data")]),
    case("EXT4-VAL-A-003", [opt("-I", "128")]),                                   # clashes with 002: another inode size
    case("EXT4-VAL-A-004", [opt("-O", "inline_data"), {"mount": "user_xattr"}]),  # hit by 002's excludes
    case("EXT4-VAL-A-005", result="refuses"),                                      # alone: refused
    case("EXT4-VAL-J-001", area="journal"),                                        # alone: --own-areas journal
    case("EXT4-VAL-A-006", variants=[{"setting": "mkfs.ext4:-b", "values": ["1024", "4096"]}]),
    case("EXT4-VAL-A-008", era="older:v4.3"),
    case("EXT4-VAL-A-009", variants=[{"prose": "leaf layout", "values": ["one leaf", "two leaves"]}]),
    case("EXT4-VAL-A-010", [{"case": "EXT4-VAL-A-002"}]),                             # takes 002's lists
    case("EXT4-VAL-A-012", variants=[{"prose": "block size", "values": ["1024", "4096"]},       # ties to the configuration's -b 4096
                                 {"prose": "leaf layout", "values": ["one leaf", "two leaves"]}]),   # names no option value
    case("EXT4-VAL-A-013", variants=[{"see": "leaf layout", "values": ["one leaf (this case)", "two leaves (EXT4-VAL-A-001)"]}]),
]
BROKEN = [case("EXT4-DMG-A-001", variants=[{"setting": "mkfs.ext4:-b", "values": ["1024", "4096"]}], by="field-edit", base="EXT4-VAL-A-003")]   # takes 003's lists


def run(cat, *args):
    p = subprocess.run([sys.executable, "-I", str(PACK), "--catalog", str(cat), *map(str, args)], capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr


def where(plan, cid):
    return [f["slug"] for f in plan["fixtures"] if cid in f["cases"]]


def main():
    with tempfile.TemporaryDirectory() as tmp:
        cat = Path(tmp) / "catalog" / "ext4"
        cat.mkdir(parents=True)
        (cat / "cases.jsonl").write_text("".join(json.dumps(c) + "\n" for c in CASES + BROKEN), encoding="utf-8")
        base = Path(tmp) / "base.json"
        base.write_text(json.dumps([opt("-b", "4096"), opt("-I", "256")]), encoding="utf-8")
        code, out, err = run(cat, "--own-areas", "journal", "--base", base, "--size", "64M")
        check("pack: runs, prints one line", code == 0 and len(out.splitlines()) == 1, out + err)
        plan = json.loads((cat / "packing.json").read_text(encoding="utf-8"))
        fx = {f["slug"]: f for f in plan["fixtures"]}
        first = plan["fixtures"][0]
        check("pack: the first cases share the first fixture", {"EXT4-VAL-A-001", "EXT4-VAL-A-002"} <= set(first["cases"]), str(first["cases"]))
        check("pack: another value of a setting opens another fixture", where(plan, "EXT4-VAL-A-003") != where(plan, "EXT4-VAL-A-002"))
        check("pack: an excludes keeps a case out", where(plan, "EXT4-VAL-A-004") != where(plan, "EXT4-VAL-A-002"))
        check("pack: a refused case gets a fixture of its own",
              len(where(plan, "EXT4-VAL-A-005")) == 1 and fx[where(plan, "EXT4-VAL-A-005")[0]]["kind"] == "own"
              and fx[where(plan, "EXT4-VAL-A-005")[0]]["cases"] == ["EXT4-VAL-A-005"], str(where(plan, "EXT4-VAL-A-005")))
        check("pack: an --own-areas case gets a fixture of its own", fx[where(plan, "EXT4-VAL-J-001")[0]]["kind"] == "own"
              and "journal" in fx[where(plan, "EXT4-VAL-J-001")[0]]["why_own"])
        b = where(plan, "EXT4-VAL-A-006")
        check("pack: each value of a setting variant is placed, in different fixtures", len(b) == 2 and
              sorted(fx[s]["variants"]["EXT4-VAL-A-006"]["mkfs.ext4:-b"] for s in b) == ["1024", "4096"], str(b))
        check("pack: an older era does not share with latest", all(fx[s]["era"] == "older:v4.3" and fx[s]["cases"] == ["EXT4-VAL-A-008"]
                                                                 for s in where(plan, "EXT4-VAL-A-008")))
        p = where(plan, "EXT4-VAL-A-009")
        check("pack: two prose values of one case never share a fixture", len(p) == 2 and len(set(p)) == 2, str(p))
        check("pack: a {case} entry brings that case's lists", where(plan, "EXT4-VAL-A-010")[0] != where(plan, "EXT4-VAL-A-003")[0]
              and where(plan, "EXT4-VAL-A-010")[0] == where(plan, "EXT4-VAL-A-002")[0])
        v12 = {s: fx[s]["variants"].get("EXT4-VAL-A-012") for s in where(plan, "EXT4-VAL-A-012")}
        tied = all(v is None or v["block size"] == fx[s]["configuration"]["format"][fx[s]["configuration"]["format"].index("-b") + 1]
                   for s, v in v12.items())
        check("pack: a prose variant is kept only where it names the configuration's value (or left out), never the leaf layout",
              len(v12) == 2 and tied and all(v is None or list(v) == ["block size"] for v in v12.values()), str(v12))
        check("pack: a see variant gives no item", len(where(plan, "EXT4-VAL-A-013")) == 1
              and "EXT4-VAL-A-013" not in fx[where(plan, "EXT4-VAL-A-013")[0]]["variants"], str(where(plan, "EXT4-VAL-A-013")))
        check("pack: the line says how many prose variants were left out", "untied prose variant" in out, out)
        inv = where(plan, "EXT4-DMG-A-001")
        check("pack: a broken case has one fixture of its own with its name, and the settings of its base", inv == ["ext4-dmg-a-001"] and fx[inv[0]]["kind"] == "own"
              and opt("-I", "128") in fx[inv[0]]["requires"], str(fx.get("ext4-dmg-a-001")))
        check("pack: of a broken case only the first variant value is packed", {"id": "EXT4-DMG-A-001", "k": 1} in plan["variants_left_out"], str(plan.get("variants_left_out")))
        cfg = first["configuration"]
        check("pack: configuration from the requires, base settings explicit, repeated options comma-joined",
              cfg["size"] == "64M" and cfg["format"][0] == "mkfs.ext4" and "-b" in cfg["format"] and
              cfg["format"][cfg["format"].index("-I") + 1] == "256" and cfg["mount"] == [], str(cfg))
        c3 = fx[where(plan, "EXT4-VAL-A-003")[0]]
        check("pack: a base setting a case conflicts with is left out", c3["configuration"]["format"].count("-I") == 1 and
              c3["configuration"]["format"][c3["configuration"]["format"].index("-I") + 1] == "128", str(c3["configuration"]))
        c4 = fx[where(plan, "EXT4-VAL-A-004")[0]]
        check("pack: mount options go to configuration.mount", c4["configuration"]["mount"] == ["user_xattr"], str(c4["configuration"]))
        check("pack: slugs follow the slug rule <fs>-val-<configuration>-<content>, the configuration word the block size",
              all(len(s) <= 40 and re.match(r"^ext4-val-(4k|1k)(-c[0-9]+)?-[a-z0-9-]+$", s) for s in fx if s != "ext4-dmg-a-001")
              and all(s.split("-")[2] == {"1024": "1k", "4096": "4k"}[fx[s]["variants"]["EXT4-VAL-A-006"]["mkfs.ext4:-b"]]
                      for s in where(plan, "EXT4-VAL-A-006")), str(list(fx)))
        # the pilot's shape: a block-size setting variant and a two-value prose variant pack into distinct configurations
        code, out, err = run(cat, "--cases", "EXT4-VAL-A-006,EXT4-VAL-A-009", "--out", Path(tmp) / "dup.json")
        dup = json.loads((Path(tmp) / "dup.json").read_text(encoding="utf-8")) if code == 0 else {"fixtures": []}
        cfgs = [json.dumps(f["configuration"], sort_keys=True) for f in dup["fixtures"]]
        check("pack: a setting variant and a prose variant give no two fixtures the same configuration",
              len(cfgs) == 2 and len(set(cfgs)) == 2, out + err + str(cfgs))
        check("pack: own_areas, base and size are kept in the plan", plan["own_areas"] == ["journal"] and len(plan["base"]) == 2)
        # a pilot: --cases packs only those records into packing-pilot.json and leaves packing.json alone
        full = (cat / "packing.json").read_text(encoding="utf-8")
        code, out, err = run(cat, "--cases", "EXT4-VAL-A-001,EXT4-VAL-A-003,EXT4-DMG-A-001")
        pilot = json.loads((cat / "packing-pilot.json").read_text(encoding="utf-8")) if (cat / "packing-pilot.json").is_file() else {}
        ids = {c for f in pilot.get("fixtures", []) for c in f["cases"]}
        check("pack: --cases packs only the named records into packing-pilot.json",
              code == 0 and ids == {"EXT4-VAL-A-001", "EXT4-VAL-A-003", "EXT4-DMG-A-001"} and (cat / "packing.json").read_text(encoding="utf-8") == full,
              f"{ids} {out}{err}")
        code, out, err = run(cat, "--cases", "EXT4-VAL-A-001", "--out", Path(tmp) / "mine.json")
        check("pack: --cases with --out writes that file", code == 0 and (Path(tmp) / "mine.json").is_file(), out + err)
        code, out, err = run(cat, "--cases", "EXT4-VAL-NOPE-001")
        check("pack: --cases with an ID not in the catalog is exit 2", code == 2 and "EXT4-VAL-NOPE-001" in err, out + err)
        code, out, err = run(cat, "--cases", "EXT4-VAL-A-001,EXT4-VAL-A-003,EXT4-DMG-A-001", "--check")
        check("pack: --check of a current pilot is exit 0", code == 0 and "current" in out, out + err)
        # a rerun with the settings from the plan changes nothing; a renamed slug is kept
        code, out, err = run(cat, "--check")
        check("pack: --check of a current plan is exit 0", code == 0 and "current" in out, out + err)
        plan["fixtures"][0]["slug"] = "ext4-4k-files"
        (cat / "packing.json").write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
        code, out, err = run(cat)
        again = json.loads((cat / "packing.json").read_text(encoding="utf-8"))
        check("pack: a rerun keeps the slugs of the previous plan", code == 0 and again["fixtures"][0]["slug"] == "ext4-4k-files", out + err)
        cases2 = CASES + BROKEN + [case("EXT4-VAL-A-011", [opt("-O", "huge_file")])]
        (cat / "cases.jsonl").write_text("".join(json.dumps(c) + "\n" for c in cases2), encoding="utf-8")
        code, out, err = run(cat, "--check")
        check("pack: --check after a catalog change is exit 1", code == 1 and "stale" in out, out + err)
        code, out, err = run(Path(tmp) / "nope")
        check("pack: no catalog is exit 2", code == 2, out + err)
        # --groups: a hand-picked sample, one fixture per group, the group's settings winning over the record's
        groups = Path(tmp) / "groups.json"
        groups.write_text(json.dumps({
            "one": {"cases": ["EXT4-VAL-A-001", "EXT4-VAL-A-009"], "requires": [opt("-L", "one")]},
            "two": {"cases": ["EXT4-VAL-A-002", "EXT4-VAL-A-006"], "requires": [opt("-L", "two"), opt("-b", "1024")], "size": "48M"}}),
            encoding="utf-8")
        code, out, err = run(cat, "--groups", groups, "--out", Path(tmp) / "sample.json", "--base", base, "--single", "mkfs.ext4:-L")
        sample = json.loads((Path(tmp) / "sample.json").read_text(encoding="utf-8")) if code == 0 else {"fixtures": []}
        sx = {f["slug"]: f for f in sample["fixtures"]}
        check("pack --groups: one fixture per group, named after it, cases of other groups kept apart",
              code == 0 and sorted(sx) == ["ext4-val-1k-two", "ext4-val-4k-one"]
              and sx["ext4-val-4k-one"]["cases"] == ["EXT4-VAL-A-001", "EXT4-VAL-A-009"], out + err + str(list(sx)))
        two = sx.get("ext4-val-1k-two", {"configuration": {"format": [], "size": None}})
        check("pack --groups: the group's setting wins over a setting variant's value, and its size is the configuration's",
              two["configuration"]["format"].count("-b") == 1 and two["configuration"]["format"][two["configuration"]["format"].index("-b") + 1] == "1024"
              and two["configuration"]["size"] == "48M", str(two["configuration"]))
        check("pack --groups: only the first variant value is packed, the others listed",
              {(x["id"], x["k"]) for x in sample.get("variants_left_out", [])} == {("EXT4-VAL-A-009", 1), ("EXT4-VAL-A-006", 1)},
              str(sample.get("variants_left_out")))
        code, out, err = run(cat, "--groups", groups)
        check("pack --groups without --out is exit 2", code == 2, out + err)
    if (Path(__file__).resolve().parents[5] / ".claude/skills/corpus-ext4/scripts/phase2.py").is_file():
        with tempfile.TemporaryDirectory() as tmp:
            cat = Path(tmp) / "catalog" / "ext4"
            cat.mkdir(parents=True)
            big = dict(case("EXT4-VAL-A-020", []), variants=[{"setting": "mkfs.ext4:-I", "values": ["256", "8192"]}])
            paired = dict(case("EXT4-VAL-A-021", []), variants=[{"setting": "mkfs.ext4:-I", "values": ["8192"]},
                                                            {"setting": "mkfs.ext4:-b", "values": ["8192"]}])
            (cat / "cases.jsonl").write_text("".join(json.dumps(c) + "\n" for c in (big, paired)), encoding="utf-8")
            code, out, err = run(cat)
            plan = json.loads((cat / "packing.json").read_text(encoding="utf-8")) if code == 0 else {}
            bad = plan.get("unbuildable") or []
            check("pack: the ext4 plugin leaves out an inode size above the block size, and keeps a paired one",
                  code == 0 and [(u["id"], u["k"]) for u in bad] == [("EXT4-VAL-A-020", 1)] and "1 unbuildable" in out, out + err)
    else:
        print("SKIPPED: the check of the ext4 plug-in, whose corpus is not checked out here")
    print(f"{checks} checks, {failures} failure(s)")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
