#!/usr/bin/env python3
"""Tests of rule-check.py on a made-up catalog. Run: python tools/corpus/common/tests/fixture/test_rule_check.py   (stdlib only;
exit 1 on a failed expectation)"""
import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import types
from pathlib import Path

COMMON = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(COMMON))
import tally as tl  # noqa: E402

spec = importlib.util.spec_from_file_location("rule_check", COMMON / "rule-check.py")
rc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rc)
failures = 0


def check(cond, what, detail=""):
    global failures
    print(f"{'ok  ' if cond else 'FAIL'} {what}" + (f": {detail}" if detail and not cond else ""))
    failures += 0 if cond else 1


always = lambda rule: rc.covers_all(tl.parse(rule)) is not None  # noqa: E731
check(always("a | !a") and always("t=dir & x | t=dir & !x") and always("a>=5 | a<5") and always("a & b | a & !b | !a"), "always: every alternative there is")
check(not always("a | b") and not always("a") and not always("a>=5 | a<4") and not always("a & b | !a & !b"), "always: not every OR")

with tempfile.TemporaryDirectory() as tmp:
    tl.REPO = Path(tmp)
    tl.plugin = lambda fs: types.SimpleNamespace(VOLUME_PREFIXES=("f:sb.",))
    cat, img, base = (tl.REPO / x for x in ("catalog/f", "images/f", ".corpus-work/f/base"))
    for d in (cat / "designs", img, base):
        d.mkdir(parents=True)
    rules = {"F-EDIT-001": "f:sb.bad", "F-EDIT-002": "f:odd", "F-EDIT-003": "f:sb.size>=1", "F-REF-001": "f:sb.old", "F-OK-001": "f:type=file", "F-OR-001": "f:a | f:b",
             "F-OR-002": "f:a | f:c", "F-ALL-001": "f:x | !f:x", "F-SAME-001": "f:b | f:a", "F-HAND-001": "-"}
    notes = {"F-OR-002": "partial: either", "F-ALL-001": "partial", "F-SAME-001": "partial", "F-HAND-001": "not visible"}
    (cat / "case-rules.tsv").write_text("id\trule\tnote\n" + "".join(f"{c}\t{r}\t{notes.get(c, '')}\n" for c, r in rules.items()))
    recs = [{"id": c, "expected": {"reader": "refuses" if "REF" in c else "reads-as-valid"},
             "build": [{"by": "field-edit" if c == "F-EDIT-003" else "writer"}]} for c in [*rules, "F-NEW-001"]]
    recs.append({"id": "F-GONE-001", "status": "retired"})
    (cat / "cases.jsonl").write_text("".join(json.dumps(r) + "\n" for r in recs))
    (cat / "designs" / "f-a-b.json").write_text(json.dumps({"steps": [{"case": ["F-OK-001"], "argv": ["touch"]},
                                                                      {"where": "host", "case": ["F-EDIT-001", "F-EDIT-002"], "argv": ["poke"]}]}))

    def tally(slug, objects, aimed, **volume):
        facts = {"volume": volume, "objects": objects}
        walked = [(f"{slug}-img0.vhdx", dict(facts, objects=[dict(o, path=p) for p, o in sorted(objects.items())]))]
        (img / f"{slug}.build.json").write_text(json.dumps({"catalog": "f", "fixture": slug, "log": [{"cases_introduced": aimed}]}))
        tl.write_tally("f", slug, [{"file": walked[0][0], "role": "image", "tallied": True, **facts}], tl.compute_cases("f", slug, walked, tl.load_rules("f"), aimed))

    def run(*argv):
        old, sys.argv = sys.argv, ["rule-check.py", "f", *map(str, argv)]
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = rc.main()
        sys.argv = old
        lines = out.getvalue().splitlines()
        return code, {tuple(x.split("\t")[:2]) for x in lines[:-1]}, out.getvalue()

    own = {"/cases/F-EDIT-002/subject": {"f:type": "file"}, "/cases/F-OK-001/subject": {"f:type": "dir", "f:odd": True}}
    tally("f-a-b", own, ["F-OK-001", "F-EDIT-001"], **{"f:sb.bad": True, "f:sb.old": True})
    first = {("not-aimed", "F-REF-001"), ("not-aimed", "F-EDIT-002"), ("elsewhere", "F-OK-001"), ("always", "F-ALL-001"), ("or-no-note", "F-OR-001"),
             ("same-rule", "F-OR-001"), ("no-rule", "F-NEW-001"), ("unbuilt", "F-OR-001"), ("unbuilt", "F-OR-002"), ("unbuilt", "F-SAME-001"), ("unbuilt", "F-ALL-001")}
    code, found, text = run()
    check(code == 1 and found == first and "1 more cases" in text, "one line per finding, the harmless ones counted", text)
    check("unbuilt\tF-OR-001\tnone of its 2 forms" in text and "unbuilt\tF-ALL-001\tin no image: f:x\n" in text, "unbuilt: the forms in no image", text)
    check("unbuilt\t" not in run("--no-forms")[2] and "unbuilt not checked" in run("--no-forms")[2], "--no-forms: left out, and said")
    tally("f-b-more", {"/b": {"f:b": True}}, [])
    text = run()[2]
    check("unbuilt\tF-OR-001\tin no image: f:a\n" in text and "in no image: f:b\n" not in text and "unbuilt\tF-OR-002\tnone" in text, "unbuilt: over all images", text)
    for p in img.glob("f-b-more.*"):
        p.unlink()
    check(run("--all")[1] == first | {("not-aimed", "F-ALL-001")}, "--all lists them")
    plain = tl.REPO / "plain.json"
    plain.write_text(json.dumps({"volume": {"f:sb.size": 4}, "objects": [{"path": "/", "f:type": "file"}]}))
    code, found, text = run("--plain", plain)
    check(found - first == {("plain", "F-EDIT-003")}, "plain: a rule of an edit case that a facts file meets, no other case's", text)
    code, found, text = run("--plain", img / "f-a-b.tally.json")
    check(found - first == {("plain", "F-EDIT-002")}, "plain: a tally, without the cases its build aims at", text)
    bases = lambda **volume: (base / "f-a-b.json").write_text(json.dumps({"fixture": "f-a-b", "bases": [{  # noqa: E731
        "cases": ["F-EDIT-001", "F-EDIT-002"], "folders": {c: c for c in rules}, "facts": {"volume": volume, "objects": [dict(o, path=p) for p, o in own.items()]}}]}))
    bases()
    check(run()[1] == first, "held-before: a rule that another case's object meets is no finding", run()[2])
    bases(**{"f:sb.bad": True})
    code, found, text = run()
    check(found - first == {("held-before", "F-EDIT-001")}, "held-before: a rule its own base meets", text)
    (cat / "rule-ok.tsv").write_text("check\tid\treason\nheld-before\tF-EDIT-001\tr\nelsewhere\tF-OK-001\tr\nalways\tF-OR-001\tr\nplain\tF-EDIT-003\tnot run here\n")
    code, found, text = run()
    check(code == 0 and found == first - {("elsewhere", "F-OK-001")} | {("stale", "F-OR-001")} and "2 accepted" in text, "rule-ok.tsv: accepted, and a line that accepts nothing", text)
    # LVM-like: one route that is no list, objects that are no files, several to a volume, no /cases
    recs = [dict(r, build=r["build"][0]) if "build" in r else r for r in recs]
    (cat / "cases.jsonl").write_text("".join(json.dumps(r) + "\n" for r in recs))
    (cat / "rule-ok.tsv").unlink()
    bases()
    tally("f-a-b", {"/vg/ok": {"f:type": "seg"}, "/vg/ok#2": {"f:type": "seg"}, "/vg/x": {"f:type": "file"}}, ["F-OK-001"])
    code, found, text = run()
    check(code == 0 and "elsewhere not checked in 1 tallies" in text and "cases made by an edit" in text and "3 cases" in text, "one route, no /cases: not checked, and said", text)
    tl.plugin = lambda fs: types.SimpleNamespace(VOLUME_PREFIXES=("f:sb.",), own_paths=lambda c, objects: [o["path"] for o in objects if o["path"].startswith("/vg/ok")])
    code, found, text = run()
    check(code == 1 and ("elsewhere", "F-OK-001") in found and "at /vg/x" in text and "not checked" not in text, "own_paths: the case's own volume lacks the form", text)
    (cat / "rule-ok.tsv").write_text("check\tid\treason\nnonsense\tF-EDIT-001\tr\n")
    check(run()[0] == 2, "rule-ok.tsv: an unknown check")

print(f"{'FAILED' if failures else 'passed'}: {failures} failure(s)")
sys.exit(1 if failures else 0)
