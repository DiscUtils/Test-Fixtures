#!/usr/bin/env python3
"""Tests of names a writer or lint must not trip over: an unpaired UTF-16 surrogate (an NTFS name may hold one) in what
fixturelib writes, and a `$` name in a case rule copied into a manifest's `expect`.
Run: python tools/corpus/common/tests/fixture/test_names.py   (stdlib and jsonschema; exit 1 on a failed expectation)"""
import importlib.util
import json
import sys
import tempfile
from pathlib import Path

COMMON = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(COMMON))
import fixturelib as fl  # noqa: E402
spec = importlib.util.spec_from_file_location("lint_fixture", COMMON / "lint-fixture.py")
lf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lf)

checks = 0
failures = 0


def check(name, cond, detail=""):
    global checks, failures
    checks += 1
    if not cond:
        failures += 1
        print(f"FAIL {name}" + (f": {detail}" if detail else ""))


with tempfile.TemporaryDirectory() as d:
    f = Path(d) / "x.json"
    value = {"/a\ud800\u00e9\\b": "\udc00"}   # a lone surrogate, other non-ASCII text and a backslash
    text = json.dumps(value, ensure_ascii=False) + "\n"
    want = text.replace("\ud800", "\\ud800").replace("\udc00", "\\udc00").encode("utf-8")
    for how, write in (("atomic_write_text", lambda: fl.atomic_write_text(f, text)),
                       ("write_json", lambda: fl.write_json(f, value, ensure_ascii=False)),
                       ("write_lines", lambda: fl.write_lines(f, [text]))):
        write()
        check(f"{how}: surrogates as escapes, the rest as it is", f.read_bytes() == want, f.read_bytes())
        check(f"{how}: reads back", fl.load_json(f) == value)

    rule = "ntfs:data.streams~$Bad."
    found = []
    lint = lf.Lint.__new__(lf.Lint)
    lint.add = lambda slug, code, msg: found.append((code, msg))
    manifest = {"expect": {"cases": [{"id": "NTFS-A-001", "holds": rule}]}}
    (Path(d) / "s.readme.md").write_text("# s\n\nNTFS-A-001: " + rule + "\n", encoding="utf-8")
    lint.paths(Path(d), "s", {"manifest": manifest})
    check("a `$` name in a copied rule is no placeholder", not found, found)
    check("the manifest is not changed", manifest["expect"]["cases"][0]["holds"] == rule)
    target = "C:\\target"   # a junction target the image holds
    held = {"expect": {"cases": [{"id": "NTFS-A-002", "mistake": f"gives {target} instead."}]}}
    (Path(d) / "s.readme.md").write_text(f"# s\n\nNTFS-A-002: The mistake it shows: gives {target} instead.\n", encoding="utf-8")
    lint.paths(Path(d), "s", {"manifest": held})
    check("a path the image holds, in `expect` and quoted by the readme, is none of this machine", not found, found)
    lint.paths(Path(d), "s", {"manifest": {**held, "note": target}})
    check("a path elsewhere still is one", [c for c, _ in found] == ["machine-path"], found)
    found.clear()
    (Path(d) / "s.readme.md").write_text("# s\n", encoding="utf-8")

    lint.paths(Path(d), "s", {"manifest": {**manifest, "note": "$Bad"}})
    check("a `$NAME` elsewhere still is one", [c for c, _ in found] == ["placeholder-unknown"], found)

# the checklist: a form with a lone surrogate is written as its escape, over the old file
import checklist  # noqa: E402

with tempfile.TemporaryDirectory() as d:
    out = Path(d) / "catalog" / "ntfs" / "checklist.tsv"
    out.parent.mkdir(parents=True)
    out.write_text("old\n", encoding="utf-8")
    checklist.REPO = Path(d)
    checklist.rows = lambda fs: [dict({c: "-" for c in checklist.COLUMNS}, id="NTFS-NAME-001", form="name a\ud800b")]
    checklist.write_checklist("ntfs")
    check("checklist: the surrogate as an escape", "\tname a\\ud800b\t" in out.read_text(encoding="utf-8"), out.read_bytes())
    check("checklist: no temporary file left", [p.name for p in out.parent.iterdir()] == ["checklist.tsv"])

print(f"{checks} checks, {failures} failure(s)")
sys.exit(1 if failures else 0)
