#!/usr/bin/env python3
"""Tests of to-format-6.py and rename-cases.py on a small made-up catalog of the older format, with stand-in images. Exit 0 all pass."""
import argparse
import contextlib
import hashlib
import importlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

COMMON = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(COMMON))
import casebook as cb  # noqa: E402

FAILED = []


def check(name, ok, detail=""):
    if not ok:
        FAILED.append(name)
        print(f"FAIL {name} {detail}")


def write(p, text):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(text.encode("utf-8"))


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def tsv(*rows):
    return "".join("\t".join(r) + "\n" for r in rows)


def edit(value):
    return {"edits": [{"structure": "superblock", "field": "size", "offset": 4, "size": 4, "value": value}], "checksum": "none", "how": f"Base Q-SB-001. Set the size to {value}."}


def build(root):
    cat, img, store = root / "catalog/q", root / "images/q", root / "store"
    writer = [{"by": "writer", "writer": "mkfs.q", "options": [], "how": "mkfs.q"}]
    cases = [
        {"id": "Q-SB-001", "status": "ok", "confidence": "high", "area": "sb", "scenario": "a plain volume", "build": writer, "expected": {"reader": "reads-as-valid"}, "pointers": ["q:a.c:1"]},
        {"id": "Q-SB-002", "area": "sb", "scenario": "a volume with a label", "build": writer, "expected": {"reader": "warn-continue"}, "pointers": ["q:a.c:2"],
         "requires": [{"case": "Q-SB-001"}, {"case": "Q-SB-003"}]},
        {"id": "Q-SB-003", "area": "sb", "scenario": "a reserved byte", "build": writer, "expected": {"reader": "reads-as-valid"}, "pointers": ["q:a.c:3"]},
        {"id": "Q-DIR-001", "area": "dir", "scenario": "a folder of two blocks, unlike Q-SB-003", "build": writer, "expected": {"reader": "reads-as-valid"}, "pointers": ["q:d.c:1"]},
    ]
    rules = [
        {"id": "Q-INV-SUPER-001", "rule": "the size is not above the volume", "break": [dict(edit("0"), base="Q-SB-001"), dict(edit("9999"), base="Q-SB-001"), dict(edit("7"), base="Q-SB-003")],
         "expected": {"reader": [{"path": "mount", "action": "refuses", "element": 0}]}, "pointers": ["q:a.c:9"], "notes": "Mistake: divides by the size. Right: refuses."},
        {"id": "Q-INV-SUPER-002", "rule": "the magic is Q", "break": edit("X"), "expected": {"reader": [{"path": "mount", "action": "refuses"}]}, "pointers": ["q:a.c:10"]},
        {"id": "Q-INV-DIR-001", "rule": "a folder is not above itself", "break": edit("loop"), "expected": {"reader": [{"path": "list", "action": "error-on-access"}]}, "pointers": ["q:d.c:2"]},
    ]
    write(cat / "cases.jsonl", "".join(json.dumps(x) + "\n" for x in cases))
    write(cat / "invariants.jsonl", "".join(json.dumps(x) + "\n" for x in rules))
    write(cat / "case-rules.tsv", tsv(("id", "rule", "note"), ("Q-SB-001", "q:sb.plain", ""), ("Q-SB-003", "q:sb.reserved", ""), ("Q-INV-SUPER-001", "q:check.broken~SUPER-001", ""),
                                      ("Q-INV-DIR-001", "q:check.broken~DIR-001", "")))
    write(cat / "locators.tsv", tsv(("structure", "field", "size"), ("superblock", "size", "4")))
    write(cat / "pruned.tsv", tsv(("ID", "class", "rule", "reason", "kept instead"), ("Q-INV-DIR-009", "write-only", "the count is right", "nobody reads it", "Q-INV-DIR-001"), ("whole rule", "write-only", "the time is right", "nobody reads it", "")))
    write(cat / "not-covered.md", "# q\n\nText.\n\n## Forms\n\n- a form that no program\n  makes: it cannot be built\n- another form of Q-SB-001\n\n| Form | Why |\n|---|---|\n| third | late |\n")
    write(cat / "variation.tsv", tsv(cb.VARIATION_COLUMNS, ("superblock", "state", "reserved", "case", "q:a.c", "Q-SB-003,Q-SB-001")))
    write(cat / "map.tsv", tsv(cb.MAP_COLUMNS, ("constants", "Q_MAGIC", "Q-INV-SUPER-001,Q-INV-SUPER-002", ""), ("constants", "Q_PAD", "not-relevant", "padding")))
    write(cat / "proof-kinds.tsv", tsv(("image", "case", "kind"), ("q-inv-super-001-b0", "Q-INV-SUPER-001", "judged"), ("q-old", "Q-SB-003", "judged"), ("q-plain", "Q-SB-001", "judged")))
    write(cat / "break-shows.tsv", tsv(("break", "wrong"), ("SUPER-001-b1", "w"), ("SB-001", "a rule that is not there")))
    write(cat / "linux-differs.tsv", tsv(("case", "why"), ("SUPER-002", "in /cases/Q-SB-001/Q-SB-001.txt and ../Q-SB-001/f"), ("DIR-001", "either")))
    write(cat / "traces/mkfs.q.md", "Q-SB-001 is on q-plain (/cases/Q-SB-001/f); Q-INV-SUPER-001#1 and SUPER-002 and SB-002; DIR-001; /cases/DIR-001/x\n")
    write(cat / "README.md", "Q-SB-003 and Q-INV-SUPER-001 and SHA-256\n")
    disks = {"q-plain": ["Q-SB-001", "Q-SB-002"], "q-dir-001": ["Q-DIR-001"], "q-old": ["Q-SB-003"], "q-inv-super-001-b0": ["Q-INV-SUPER-001"], "q-inv-super-001-b1": ["Q-INV-SUPER-001"],
             "q-inv-super-002": ["Q-INV-SUPER-002"], "q-inv-dir-001": ["Q-INV-DIR-001", "Q-SB-003"], "q-plain-unlocked": [], "q-inv-super-002-unlocked": ["Q-INV-SUPER-002"]}
    for slug, ids in disks.items():
        owner = slug.removesuffix("-unlocked")
        steps = [{"argv": ["mkdir", f"$MOUNT/cases/{i}"], "case": [i]} for i in ids] + [{"argv": ["q-debug", "-f", f"$DESIGNS/{slug}.debugq", "$IMG"], "where": "host"}]
        if owner == slug:
            write(cat / f"designs/{slug}.json", json.dumps({"slug": slug, "purpose": f"for {', '.join(ids)}", "configuration": {"size": "1M"}, "steps": steps, "shows": {i: f"{i} is wrong" for i in ids}}, indent=1) + "\n")
            write(cat / f"designs/{slug}.debugq", f"write {slug} Q-SB-001\n")
            write(store / f"{slug}-img0.vhdx", f"image of {slug}")
        write(img / f"{slug}.view.jsonl", json.dumps({"fixture": slug}) + "\n" + json.dumps({"path": f"/cases/{(ids or ['Q-SB-001'])[0]}/f", "text": slug}) + "\n")
        write(img / f"{slug}.dump.txt", f"# fixture: {slug}\n$ dumpq {owner}-img0.dd\nlabel {slug}\n")
        write(img / f"{slug}.tally.json", json.dumps({"$schema": "x", "cases": {i: {"at": f"/cases/{i}", "count": 1, "file": f"{owner}-img0.vhdx"} for i in ids + ["Q-SB-003"]}, "catalog": "q", "fixture": slug,
                                                       "images": [{"file": f"{owner}-img0.vhdx", "objects": {f"/cases/{i}": 1 for i in ids}}]}))
        write(img / f"{slug}.readme.md", f"# {slug}\n\nShows {' '.join(ids)}.\n")
        write(img / f"{slug}.build.json", json.dumps({"$schema": "../../schemas/fixture-build-4.schema.json", "fixture": slug, "catalog": "q", "dependencies": [],
                                                       "log": [{"argv": ["truncate", f"$WORK/{slug}-img0.dd"], "cases_introduced": ids}]}, indent=2) + "\n")
        write(img / f"{slug}.keys.json", json.dumps({"fixture": slug, "seed": owner}) + "\n") if owner != slug else None
        entry = lambda kind: {"file": f"{slug}{kind}", "bytes": (img / f"{slug}{kind}").stat().st_size, "sha256": sha(img / f"{slug}{kind}"), "published": {"path": "old"}}  # noqa: E731,B023
        write(img / f"{slug}.manifest.json", json.dumps({
            "$schema": "../../schemas/fixture-manifest-6.schema.json", "fixture": slug, "catalog": "q",
            "images": [{"file": f"{owner}-img0.vhdx", "sha256": sha(store / f"{owner}-img0.vhdx"), "published": {"path": f"q-1/{owner}-img0.vhdx.zst", "sha256": "0"}}],
            "views": [dict(entry(".view.jsonl"), **({"keys": f"{slug}.keys.json"} if owner != slug else {}))], "dumps": [entry(".dump.txt")], "tally": [entry(".tally.json")], "dependencies": [],
            "expect": {"open": "ok", "not_compared": ["ctime", *({"case": i, "path": f"/cases/{i}", "field": "size"} for i in ids)], "right": [{"case": i, "path": f"/cases/{i}/f", "field": "size", "value": 1} for i in ids or ["Q-SB-001"]],
                       "cases": [{"id": i, "result": "reads-as-valid" if "INV" not in i else "refuses", "basis": "defined", "proven": True} for i in ids]}}, indent=2) + "\n")
    head = ("set", "case", "stays", "class", "cause", "kind", "bound", "disks", "merged_into", "reason", "sentence")
    write(root / "t/cases.tsv", tsv(
        head, ("q", "Q-SB-001", "yes", "VAL", "", "", "", "q-plain", "", "", "Refuses a plain volume."), ("q", "Q-SB-002", "yes", "VAL", "", "", "", "q-plain", "", "", "Shows no label."),
        ("q", "Q-SB-003", "no", "VAL", "", "", "", "", "Q-SB-001@q-plain", "one mistake", "Refuses the byte."), ("q", "Q-DIR-001", "yes", "VAL", "", "", "", "q-dir-001", "", "", "Stops after a block."),
        ("q", "Q-INV-SUPER-001", "yes", "GRD", "", "superblock size: zero-size", "zero", "q-inv-super-001-b0,q-inv-super-001-b1", "", "", "Divides by the size."),
        ("q", "Q-INV-SUPER-002", "yes", "CHK", "", "magic: Q", "", "q-inv-super-002", "", "", "Mounts anything."), ("q", "Q-INV-DIR-001", "no", "-", "", "", "", "", "", "not a guard", ""),
        ("other", "O-SB-001", "yes", "VAL", "", "", "", "", "", "", "")))
    write(root / "t/disks.tsv", tsv(("set", "disk", "stays", "serves"), *(("q", s, "no" if s in ("q-old", "q-inv-dir-001") else "yes", "") for s in disks)))
    write(root / "t/areas.tsv", tsv(cb.AREA_COLUMNS, ("SUPER", "SB,INV-SUPER", "the superblock"), ("DIR", "DIR,INV-DIR", "folders")))
    write(root / "tools/corpus/common/tally_q.py", 'FORMS = {"SUPER-001": 1, "SUPER-002": 2}  # Q-SB-002\n')
    return cat, img, store


def run(script, *args):
    r = subprocess.run([sys.executable, str(COMMON / script), *map(str, args)], capture_output=True, text=True, encoding="utf-8")
    return r.returncode, r.stdout + r.stderr


def tables(root):
    return ["--root", root, "--table", root / "t/cases.tsv", "--disks", root / "t/disks.tsv", "--areas", root / "t/areas.tsv"]


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        cat, img, store = build(root)
        code, out = run("to-format-6.py", "q", *tables(root))
        check("convert", code == 0, out)
        new = root / ".corpus-work/q/format6"
        recs, names = cb.cases(new), cb.table(new / "names.tsv", cb.NAME_COLUMNS)
        check("names", sorted(recs) == ["Q-CHK-SUPER-005", "Q-GRD-SUPER-003", "Q-GRD-SUPER-004", "Q-VAL-DIR-001", "Q-VAL-SUPER-001", "Q-VAL-SUPER-002"], sorted(recs))
        slugs = {r["old_image"]: r["new_image"] for r in names if r["old_image"]}
        check("image names", slugs == {"q-inv-super-002-unlocked": "q-chk-super-005-unlocked", "q-plain": "q-val-plain", "q-plain-unlocked": "q-val-plain-unlocked", "q-dir-001": "q-val-dir-001", "q-old": "", "q-inv-dir-001": "",
                                       "q-inv-super-001-b0": "q-grd-super-003", "q-inv-super-001-b1": "q-grd-super-004", "q-inv-super-002": "q-chk-super-005"}, slugs)
        g = recs["Q-GRD-SUPER-004"]
        check("the image's own break", g["build"][0]["edits"][0]["value"] == "9999" and g["old"] == ["Q-INV-SUPER-001#1"] and g["build"][0]["base"] == "Q-VAL-SUPER-001", g)
        check("guard", recs["Q-GRD-SUPER-003"]["guard"] == {"structure": "superblock size", "kind": "zero"}, recs["Q-GRD-SUPER-003"]["guard"])
        check("check", recs["Q-CHK-SUPER-005"]["check"] == {"kind": "magic", "of": "Q"}, recs["Q-CHK-SUPER-005"]["check"])
        check("fields dropped", not {"status", "confidence"} & set(recs["Q-VAL-SUPER-001"]))
        check("setting of a merged case", recs["Q-VAL-SUPER-002"]["requires"] == [{"case": "Q-VAL-SUPER-001"}], recs["Q-VAL-SUPER-002"]["requires"])
        gaps = {(r["id"], r["field"]) for r in cb.table(new / "gaps.tsv", cb.GAP_COLUMNS)}
        check("gaps", ("Q-GRD-SUPER-004", "mistake") in gaps and ("Q-GRD-SUPER-003", "mistake") not in gaps and ("Q-VAL-SUPER-001", "readers") in gaps, gaps)
        cands = cb.candidates(new)
        check("a merged case", any(c["old"] == "Q-SB-003" and c["into"] == "Q-VAL-SUPER-001" and c["state"] == "removed" for c in cands), cands)
        check("older lists", {c["state"] for c in cands if "that no program makes" in c["form"]} == {"cannot-build"} and any("another form of Q-VAL-SUPER-001" in c["form"] for c in cands)
              and any("Form: third; Why: late" in c["form"] for c in cands) and any(c["form"] == "the time is right" and not c["old"] for c in cands), [c["form"] for c in cands])
        check("keys", len({c["key"] for c in cands}) == len(cands) and not any(cb.key_fault(c["key"]) for c in cands))
        rows = {r["key"]: r["cases"] for r in cb.table(new / "map.tsv", cb.MAP_COLUMNS)}
        check("map", rows == {"Q_MAGIC": "Q-GRD-SUPER-003,Q-GRD-SUPER-004,Q-CHK-SUPER-005", "Q_PAD": ""} or rows["Q_PAD"] == "not-relevant", rows)

        before = {p: sha(p) for p in root.rglob("*") if p.is_file() and ".corpus-work" not in p.parts}
        code, out = run("rename-cases.py", "q", "--root", root, "--images", store)
        check("dry run", code == 0, out)
        check("dry run changes nothing", before == {p: sha(p) for p in root.rglob("*") if p.is_file() and ".corpus-work" not in p.parts})
        code, out = run("rename-cases.py", "q", "--root", root, "--images", store)
        check("a second dry run", code == 0, out)
        plan = json.loads((root / ".corpus-work/q/rename/plan.json").read_text())
        check("old release files", "q-1/q-plain-img0.vhdx.zst" in plan["assets"], plan["assets"])
        images = {sha(p) for p in store.iterdir()}
        code, out = run("rename-cases.py", "q", "--root", root, "--images", store, "--apply")
        check("apply", code == 0, out)
        check("no image changed", images == {sha(p) for p in store.iterdir()})
        check("images", sorted(p.name for p in store.iterdir()) == ["q-chk-super-005-img0.vhdx", "q-grd-super-003-img0.vhdx", "q-grd-super-004-img0.vhdx", "q-inv-dir-001-img0.vhdx", "q-old-img0.vhdx",
                                                                    "q-val-dir-001-img0.vhdx", "q-val-plain-img0.vhdx"], sorted(p.name for p in store.iterdir()))
        after = {p: sha(p) for p in root.rglob("*") if p.is_file()}
        code, out = run("rename-cases.py", "q", "--root", root, "--images", store, "--apply")
        check("a second run finds it done", code == 0 and " 0 file(s)" in out and after == {p: sha(p) for p in root.rglob("*") if p.is_file()}, out)
        check("records in place", not (cat / "invariants.jsonl").exists() and (root / ".corpus-work/q/removed/catalog/q/invariants.jsonl").is_file() and not (cat / "case-rules.tsv").exists())
        sys.path.insert(0, str(COMMON))
        rows = cb.names(cat)
        fl = importlib.import_module("fixturelib")
        check("what a log aimed at", fl.todays_cases({"fixture": "q-val-dir-001"}, ["Q-DIR-001", "Q-SB-003", "Q-INV-SUPER-002"], rows) == ["Q-VAL-DIR-001"]
              and fl.todays_cases({"fixture": "q-chk-super-005"}, ["Q-INV-SUPER-002"], rows) == ["Q-CHK-SUPER-005"])
        rules = [tuple(r.values())[:2] for r in cb.table(cat / "tally-rules.tsv")]
        check("tally rules", rules == [("Q-VAL-SUPER-001", "q:sb.plain"), ("Q-GRD-SUPER-003", "q:check.broken~SUPER-001"), ("Q-GRD-SUPER-004", "q:check.broken~SUPER-001")], rules)
        check("plug-in", (root / "tools/corpus/common/tally_q.py").read_text() == 'FORMS = {"SUPER-001": 1, "Q-CHK-SUPER-005": 2}  # Q-VAL-SUPER-002\n', (root / "tools/corpus/common/tally_q.py").read_text())
        check("rows by image", [tuple(r.values()) for r in cb.table(cat / "proof-kinds.tsv")] == [("q-grd-super-003", "Q-GRD-SUPER-003", "judged"), ("q-val-plain", "Q-VAL-SUPER-001", "judged")])
        text = (cat / "traces/mkfs.q.md").read_text()
        check("a rules file means rules", (cat / "break-shows.tsv").read_text() == "break\twrong\nQ-GRD-SUPER-004\tw\nSB-001\ta rule that is not there\n", (cat / "break-shows.tsv").read_text())
        text2 = (cat / "linux-differs.tsv").read_text()
        check("names on a disk", text2 == "case\twhy\nQ-CHK-SUPER-005\tin /cases/Q-SB-001/Q-SB-001.txt and ../Q-SB-001/f\nDIR-001\teither\n", text2)
        twin = json.loads((img / "q-chk-super-005-unlocked.manifest.json").read_text())
        none = json.loads((img / "q-val-plain-unlocked.manifest.json").read_text())["expect"]
        check("an unlocked fixture without cases", none["cases"] == [] and none["right"][0]["case"] == "Q-VAL-SUPER-001", none)
        check("an unlocked twin", [c["id"] for c in twin["expect"]["cases"]] == ["Q-CHK-SUPER-005"] and twin["views"][0]["keys"] == "q-chk-super-005-unlocked.keys.json"
              and twin["images"][0]["file"] == "q-chk-super-005-img0.vhdx" and (img / "q-chk-super-005-unlocked.keys.json").is_file(), twin)
        check("prose", text == "Q-VAL-SUPER-001 is on q-val-plain (/cases/Q-SB-001/f); Q-GRD-SUPER-004 and Q-CHK-SUPER-005 and Q-VAL-SUPER-002; DIR-001; /cases/DIR-001/x\n", text)
        check("one name for several", (cat / "README.md").read_text() == "Q-VAL-SUPER-001 and Q-GRD-SUPER-003, Q-GRD-SUPER-004 and SHA-256\n", (cat / "README.md").read_text())
        left = (root / ".corpus-work/q/rename/left.tsv").read_text()
        check("what stayed is listed", "SUPER-001\tseveral" in left and "DIR-001\tshort name of a case and a rule" in left, left)
        d = json.loads((cat / "designs/q-grd-super-004.json").read_text())
        check("design", d["slug"] == "q-grd-super-004" and d["steps"][0] == {"argv": ["mkdir", "$MOUNT/cases/Q-INV-SUPER-001"], "case": ["Q-GRD-SUPER-004"]}
              and d["steps"][1]["argv"][2] == "$DESIGNS/q-grd-super-004.debugq" and list(d["shows"]) == ["Q-GRD-SUPER-004"], d)
        check("a design's file", (cat / "designs/q-grd-super-004.debugq").read_text() == "write q-inv-super-001-b1 Q-SB-001\n")
        b = json.loads((img / "q-grd-super-004.build.json").read_text())
        check("build record", b["fixture"] == "q-grd-super-004" and b["built_as"] == "q-inv-super-001-b1" and b["$schema"].endswith("build-5.schema.json")
              and b["log"] == [{"argv": ["truncate", "$WORK/q-inv-super-001-b1-img0.dd"], "cases_introduced": ["Q-INV-SUPER-001"]}], b)
        view = (img / "q-grd-super-004.view.jsonl").read_text()
        check("view", view.splitlines() == ['{"fixture": "q-grd-super-004"}', '{"path": "/cases/Q-INV-SUPER-001/f", "text": "q-inv-super-001-b1"}'], view)
        check("dump", (img / "q-val-plain-unlocked.dump.txt").read_text() == "# fixture: q-val-plain-unlocked\n$ dumpq q-val-plain-img0.dd\nlabel q-plain-unlocked\n")
        t = json.loads((img / "q-grd-super-004.tally.json").read_text())
        check("tally's files", t["cases"]["Q-GRD-SUPER-004"]["file"] == "q-grd-super-004-img0.vhdx", t)
        check("tally", list(t["cases"]) == ["Q-GRD-SUPER-004"] and t["images"] == [{"file": "q-grd-super-004-img0.vhdx", "objects": {"/cases/Q-INV-SUPER-001": 1}}], t)
        for p in img.glob("*.manifest.json"):
            m = json.loads(p.read_text())
            for e in m["views"] + m["dumps"] + m["tally"]:
                q = img / e["file"]
                check(f"hash of {e['file']}", q.is_file() and e["sha256"] == sha(q) and e["bytes"] == q.stat().st_size and "published" not in e)
            for e in m["images"]:
                check(f"image of {p.name}", sha(store / e["file"]) == e["sha256"] and e["published"]["path"] == f"q-1/{e['file']}.zst", e)
        m = json.loads((img / "q-grd-super-004.manifest.json").read_text())["expect"]
        check("manifest cases", m["cases"] == [{"id": "Q-GRD-SUPER-004", "class": "GRD", "result": "refuses", "basis": "defined", "proven": True}] and m["right"][0]["case"] == "Q-GRD-SUPER-004", m)
        check("what is not compared", m["not_compared"] == ["ctime", {"case": "Q-GRD-SUPER-004", "path": "/cases/Q-INV-SUPER-001", "field": "size"}], m)
        check("a disk's path stays", m["right"][0]["path"] == "/cases/Q-INV-SUPER-001/f")

    conv = importlib.import_module("to-format-6")
    c = conv.Convert.__new__(conv.Convert)
    c.gaps, c.report, c.locators = [], [], set()
    for text, bound, want in (("length-past: count of zero-filled entries", "C", {"structure": "count of zero-filled entries", "kind": "past", "bound": "container"}),
                              ("chunk size: zero-size", "W", {"structure": "chunk size", "kind": "zero"}), ("a link: pointer-outside", "V", {"structure": "a link", "kind": "outside", "bound": "volume"}),
                              ("name with a separator: leads out of its folder", "name", {"structure": "name with a separator", "kind": "escape"})):
        got = c.guard("Q", {"kind": text, "bound": bound})
        check(f"guard {text}", got == want, got)
    check("a bound that the kind has not", len(c.report) == 1, c.report)

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        cat, img, store = build(root)
        write(root / "t/areas.tsv", tsv(cb.AREA_COLUMNS, ("SUPER", "SB", "the superblock"), ("DIR", "DIR,INV-DIR", "folders")))
        code, out = run("to-format-6.py", "q", *tables(root))
        check("an old word without an area", code == 1 and "no area for INV-SUPER" in out and not (root / ".corpus-work").exists(), out)
        write(root / "t/areas.tsv", tsv(cb.AREA_COLUMNS, ("SUPER", "SB,INV-SUPER", "the superblock"), ("LABEL", "Q-SB-002", "the label"), ("DIR", "DIR,INV-DIR", "folders")))
        code, out = run("to-format-6.py", "q", *tables(root))
        check("a case that goes elsewhere than its word", code == 0 and "Q-VAL-LABEL-001" in cb.cases(root / ".corpus-work/q/format6"), out)
        run("rename-cases.py", "q", "--root", root, "--images", store)
        write(img / "q-plain.readme.md", "changed since\n")
        code, out = run("rename-cases.py", "q", "--root", root, "--images", store, "--apply")
        check("a file changed since the plan stops it", code == 1 and (cat / "invariants.jsonl").is_file() and (store / "q-plain-img0.vhdx").is_file(), out)
        text = (root / "t/disks.tsv").read_text()
        write(root / "t/disks.tsv", text.replace("q-dir-001\tyes", "q-dir-001\tno"))
        code, out = run("to-format-6.py", "q", *tables(root))
        check("a case in an image that goes", code == 1 and "its image q-dir-001 does not stay" in out, out)
        (store / "q-plain-img0.vhdx").rename(store / "q-plain-img0.vhdx.zst")
        ren = importlib.import_module("rename-cases")
        real, ren.fl.sha256_file = ren.fl.sha256_file, lambda p: sha(ren.fl.kept(p))        # the packer is not needed to rename a packed image
        work = argparse.Namespace(fs="q", root=root, source=root / ".corpus-work/q/format6", images=store, rules=[], cases=[])
        shutil.rmtree(work.source)
        write(root / "t/disks.tsv", text)
        run("to-format-6.py", "q", *tables(root))
        with contextlib.redirect_stdout(io.StringIO()) as said:
            codes = ren.Rename(work).plan(), ren.Rename(work).apply()
        ren.fl.sha256_file = real
        check("a packed image", codes == (0, 0) and (store / "q-val-plain-img0.vhdx.zst").is_file(), said.getvalue())

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        cat, img, store = build(root)
        run("to-format-6.py", "q", *tables(root))
        write(store / "q-plain-img0.vhdx", "another image")
        code, out = run("rename-cases.py", "q", "--root", root, "--images", store)
        check("another image in the store", code == 1 and "is not the image of its manifest" in out, out)
    print(f"test_convert: {'all passed' if not FAILED else f'{len(FAILED)} failed'}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
