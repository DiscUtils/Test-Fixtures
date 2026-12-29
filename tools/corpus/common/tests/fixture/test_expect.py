#!/usr/bin/env python3
"""Tests for expect.py (the `expect` block: derived, checked, and used for a test's decision), its schema, lint-fixture.py's checks of it
and the readme's paragraph of a refused volume, on a throw-away repository.
Run: python tools/corpus/common/tests/fixture/test_expect.py   (exit 1 on a failed expectation; the schema part needs jsonschema)"""
import copy
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

COMMON = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(COMMON))
import expect  # noqa: E402
import fixturelib as fl  # noqa: E402

checks = failures = 0


def check(name, cond, detail=""):
    global checks, failures
    checks += 1
    if not cond:
        failures += 1
        print(f"FAIL {name}: {detail}")


def equal(name, got, want):
    check(name, got == want, f"{got!r}, not {want!r}")


TMP = tempfile.TemporaryDirectory(prefix="corpus-expect-")
ROOT = Path(TMP.name)


def head(state=None):
    return {"fixture": "x", "volume": {"format": "x", "label": "L", "uuid": "1", **({"state": state} if state else {})}}


def entry(path, content="aa", errors=None, **more):
    return {"path": path, "type": "file", "size": None if errors else 3, "content": None if errors else {"sha256": content}, "errors": errors, **more}


class Repo:
    """A catalog and one fixture of it. view: its lines; rows: {table: text}."""

    def __init__(self, fs, slug, aimed, view, tally=None, design=None, rows=None, cases=(), breaks=(), readme=None):
        self.root = Path(tempfile.mkdtemp(dir=ROOT))
        self.folder, self.catalog = self.root / "images" / fs, self.root / "catalog" / fs
        self.folder.mkdir(parents=True)
        (self.catalog / "designs").mkdir(parents=True)
        self.fs, self.slug = fs, slug
        put = lambda p, o: p.write_text(o if isinstance(o, str) else json.dumps(o), encoding="utf-8", newline="\n")  # noqa: E731
        for name, text in (rows or {}).items():
            put(self.catalog / f"{name}.tsv", text)
        put(self.catalog / "cases.jsonl", "".join(json.dumps(c) + "\n" for c in cases))
        put(self.catalog / "invariants.jsonl", "".join(json.dumps(c) + "\n" for c in breaks))
        put(self.catalog / "designs" / f"{slug}.json", {"slug": slug, **(design or {})})
        put(self.folder / f"{slug}.build.json", {"log": [{"cases_introduced": aimed}]})
        if readme:
            put(self.folder / f"{slug}.readme.md", readme)

        def listed(name, text, **more):
            put(self.folder / name, text)
            raw = text.encode()
            return {"file": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(), **more}
        lines = lambda ls: "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in ls)  # noqa: E731
        cases = {c: {"at": "volume"} for c in aimed} if tally is None else tally
        self.path = self.folder / f"{slug}.manifest.json"
        put(self.path, {"$schema": "../../schemas/fixture-manifest-6.schema.json", "fixture": slug, "catalog": fs,
                        "images": [{"file": f"{slug}-img0.vhdx", "role": "image", "container": "vhdx", "bytes": 1, "sha256": "0" * 64}],
                        "views": [listed(f"{slug}.view.jsonl", lines(view), driver="linux")],
                        "dumps": [], "tally": [listed(f"{slug}.tally.json", json.dumps({"cases": cases, "images": []}, indent=1))],
                        "dependencies": [{"name": "linux", "version": "7", "role": "driver"}]})

    def derive(self):
        """(entries by id, open, report, manifest)"""
        manifest, missing = expect.of_fixture(self.path, expect.open_catalog(self.catalog))
        return {e["id"]: e for e in manifest["expect"]["cases"]}, manifest["expect"]["open"], missing, manifest


SOUND = [head(), entry("/a"), entry("/cases/T-A-001/f"), entry("/cases/T-A-001"), entry("/cases/T-A-0010/f")]

# ---- a valid case: its folder, its rule, no guess where the catalog says nothing
r = Repo("t", "t-1k-a", ["T-A-001", "T-A-002", "T-A-003"], SOUND, {"T-A-001": {"at": "/cases/T-A-001/f"}, "T-A-002": {"at": "volume"}},
         {"shows": {"T-A-001": "reads  only\nthe first"}}, {"case-rules": "id\trule\tnote\nT-A-001\tt:x=1\t\nT-A-002\t-\tno fact\n",
                                                           "checklist": "id\tform\nT-A-002\tA volume with\tx\n"})
by, opens, missing, manifest = r.derive()
equal("open ok", opens, "ok")
equal("a case with its folder, rule and mistake", by["T-A-001"], {"id": "T-A-001", "paths": ["/cases/T-A-001"], "holds": "t:x=1", "result": "reads-as-valid",
                                                                  "mistake": "reads only the first", "proven": False, "unproven": "no-reader"})
equal("a whole-disk case without a rule", by["T-A-002"], {"id": "T-A-002", "volume": True, "form": "A volume with", "result": "reads-as-valid",
                                                          "proven": False, "unproven": "no-reader"})
equal("what is not known is listed", sorted((c, f) for c, f, _ in missing),
      [("T-A-002", "mistake"), ("T-A-003", "form"), ("T-A-003", "mistake"), ("T-A-003", "paths")])

# ---- breaks: an error on an object, a refusal, a break that Linux does not see
BREAK = {"id": "T-INV-A-001", "rule": "x is 1", "expected": {"reader": [{"path": "read", "action": "error-on-access"}]}}
broken = [head(), entry("/a", errors={"read": "EIO"}), entry("/b", errors={"listxattr": "ENOTSUP", "getxattr:user.x": "ERANGE", "FS_IOC_FIEMAP": "EIO"})]
r = Repo("t", "t-1k-inv-a-001", ["T-INV-A-001"], broken, design={"purpose": "Break of T-INV-A-001 (x is 1): x set to 2"}, breaks=[BREAK])
e = r.derive()[0]["T-INV-A-001"]
equal("the failing object is found, and what is no fault of the disk is not", (e["paths"], e["result"], e["edit"]), (["/a"], "error-on-access", "x set to 2"))
for state in ("refused", "hangs", "crashes"):
    r = Repo("t", "t-1k-inv-a-001", ["T-INV-A-001"], [head(state)], breaks=[BREAK])
    by, opens, missing, _ = r.derive()
    equal(f"{state}: a right reader refuses", (opens, by["T-INV-A-001"]["result"], by["T-INV-A-001"]["volume"]), ("refuses", "refuses", True))
check("a break without its edit is listed", ("T-INV-A-001", "edit") in {m[:2] for m in missing})
unseen = dict(BREAK, expected={"reader": [{"path": "read", "action": "not-detected"}]})
r = Repo("t", "t-1k-inv-a-001", ["T-INV-A-001"], broken, breaks=[unseen])
check("a record that contradicts the listing is reported", any(m[1] == "result" for m in r.derive()[2]))
many = [head()] + [entry(f"/d/{n}", errors={"lstat": "EIO"}) for n in range(20)]
r = Repo("t", "t-1k-inv-a-001", ["T-INV-A-001"], many, breaks=[BREAK])
equal("many failing objects: the folder that holds them", r.derive()[0]["T-INV-A-001"]["paths"], ["/d"])

equal("failing objects in two folders: no folder is made up", expect.top_paths([f"/{d}/x/{n}" for d in "ab" for n in range(6)]), None)
check("a refused view of a volume that opens", "expect-open" in {c for c, _ in expect.problems(
    {"open": "ok", "cases": []}, [], expect.Listing([json.dumps(head("refused")).encode()]))})

LIMIT = [head(), entry("/a", errors=None), {**entry("/b"), "errors": {"listxattr": "E2BIG"}}]
r = Repo("t", "t-1k-inv-a-001", ["T-INV-A-001"], LIMIT, breaks=[BREAK])
limit = r.derive()[0]["T-INV-A-001"]
equal("a break that shows as an attribute list too long for the call", (limit["paths"], limit["result"]), (["/b"], "error-on-access"))
LV = {"type": "blockdev", "size": 9, "content": None, "errors": None, "lvm:lv_role": ["public"], "lvm:lv_active": "active"}
SNAP = {**LV, "path": "/vg/snap", "lvm:lv_active": None, "lvm:lv_skip_activation": "skip activation"}
NOT_READ = [head(), {**LV, "path": "/vg/origin"}, SNAP]
r = Repo("t", "t-1k-inv-a-001", ["T-INV-A-001"], NOT_READ, breaks=[dict(BREAK, expected={"reader": [{"path": "attach", "action": "refuses"}]})])
equal("a volume that Linux did not read, and the record says refuses", (r.derive()[0]["T-INV-A-001"]["paths"], r.derive()[0]["T-INV-A-001"]["result"]),
      (["/vg/origin"], "error-on-access"))
HAND = "fixture\tcase\tkey\tvalue\twhy\n"
PLAN = "id\timage\tvolume\thow\tproof\tmistakes\tbuilt\tlinux_choice\n"
r = Repo("fat", "fat-inv-a-001-b1", ["FAT-INV-A-001"], broken, breaks=[dict(BREAK, id="FAT-INV-A-001")], rows={
    "fixture-plan": PLAN + "FAT-INV-A-001-b1\tfat-inv-a-001-b1\tF\tedit\ttoo strict\ta\tyes\t\n", "expect": HAND + "*\tFAT-INV-A-001\tlenient\t[]\tw\n"})
strict = r.derive()[0]["FAT-INV-A-001"]
equal("a refusal is right, so a reader that refuses proves nothing", (strict["proven"], strict["unproven"]), (False, "choice"))

LOGGED = dict(BREAK, expected={"reader": [{"path": "read", "action": "error-on-access"}, {"path": "read", "action": "warn-continue"}]})
r = Repo("ext4", "ext4-inv-a-001", ["T-INV-A-001"], SOUND, design={"purpose": "Break of T-INV-A-001 in a tree: x of /a set to 2.",
         "steps": [{"argv": ["debugfs", "-w", "-f", "a.debugfs", "$IMG"], "where": "host", "case": ["T-INV-A-001"]}]}, breaks=[LOGGED])
e = r.derive()[0]["T-INV-A-001"]
equal("ext4: the object that the edit names, and words for a script", (e.get("paths"), "volume" in e, e["edit"]),
      (["/a"], False, "in a tree: x of /a set to 2."))
for at, want in (("volume", None), ("/cases/T-A-003", None), ("/lost", ["/lost"])):
    r = Repo("ext4", "ext4-1k-a", ["T-A-003"], [head(), entry("/cases/T-A-003", type="dir"), entry("/lost")], {"T-A-003": {"at": at}})
    equal(f"ext4: an empty folder of a case is only its mark (tally: {at})", r.derive()[0]["T-A-003"].get("paths"), want)

# ---- the formats' tables
r = Repo("lvm", "lvm-seg-old", ["LVM-SEG-001"], [head(), {"path": "/vg/a", "type": "blockdev", "content": None, "errors": None,
                                                                     "lvm:lv_active": None, "lvm:lv_role": ["public"]}], {"LVM-SEG-001": {"at": "/vg/a#2"}},
         {"wrong": {"LVM-SEG-001": "unchecked"}})
e = r.derive()[0]["LVM-SEG-001"]
equal("LVM: a volume that the driver does not activate", (e["paths"], e["result"], e["proven"]), (["/vg/a"], "error-on-access", True))
for proof, mistakes, want in (("other data", "a", True), ("too strict", "a", True), ("gate", "a", "gate"), ("volume numbers", "dirty-any-bit", "not-in-view"),
                              ("volume numbers", "serial-0", True), ("does not end", "a", "empty-answer"), ("something new", "a", None)):
    r = Repo("fat", "fat-12-a", ["FAT-A-001"], SOUND, rows={"fixture-plan": PLAN + f"FAT-A-001\tfat-12-a\tF\tedit\t{proof}\t{mistakes}\tyes\t\n"})
    e, _, missing, _ = r.derive()
    e = e["FAT-A-001"]
    equal(f"FAT: {proof}, {mistakes}", (e.get("proven"), e.get("unproven")), (want is True if want else None, want if isinstance(want, str) else None))
check("an unknown proof kind is listed", any(m[1] == "proven" for m in missing))
SHOWS, SIBLINGS = "case\tshows\treader\tstale\tno-reader\n", "case\treader\tagrees with the right one on\n"
for near, there, want in (("x\tNO SIBLING\nDIR-001\ty\tNO SIBLING", None, "no-sibling"), ("x\tNO SIBLING\nDIR-001\ty\tthat one", None, True),
                          ("x\tthat one\nDIR-001\ty\tNO SIBLING", ("other data", "nothing"), True), ("x\tthat one\nDIR-001\ty\tNO SIBLING", ("nothing", "other data"), "no-sibling"),
                          ("x\tthat one\nDIR-001\ty\tthat one", ("nothing", "nothing"), "nothing-differs"), ("x\tthat one\nDIR-001\ty\tthat one", ("silent zeros", "nothing"), "empty-answer")):
    rows = {"case-shows": SHOWS + "DIR-001\tw\tx,y\t\t\n", "reader-siblings": SIBLINGS + f"DIR-001\t{near}\n"}
    if there:
        rows["image-proofs"] = "fixture\tcase\treader\tverdict\n" + "".join(f"squashfs-dir-001\tSQUASHFS-DIR-001\t{a}\t{b}\n" for a, b in zip("xy", there))
    p = Repo("squashfs", "squashfs-dir-001", ["SQUASHFS-DIR-001"], SOUND, rows=rows).derive()[0]["SQUASHFS-DIR-001"]
    equal(f"squashfs: a case with two readers, {near!r}, on the image {there}", p.get("unproven", p["proven"]), want)
for said, kind, want in (("no reader is named: every volume has it, so a reader that is wrong here reads none", "plain form", "no-reader"),
                         ("no reader is named: one that gives it is right too", "right data", "choice"), ("the names are the same", "right data", "nothing-differs")):
    r = Repo("squashfs", "squashfs-dir-001", ["SQUASHFS-DIR-001"], SOUND, rows={"case-shows": SHOWS + f"DIR-001\t{said}\t\t\t{kind}\n"})
    equal(f"squashfs: no reader named, {kind}: {want}", r.derive()[0]["SQUASHFS-DIR-001"].get("unproven"), want)
for said, want in (("judged: no reader is named", "judged"), ("no reader is named: it gives the right data", "no-reader")):
    r = Repo("squashfs", "squashfs-inv-data-001-b1", ["SQUASHFS-INV-DATA-001"], broken, breaks=[dict(BREAK, id="SQUASHFS-INV-DATA-001")],
             rows={"break-shows": f"break\tshows\taccept\treader\nDATA-001-b1\t{said}\t\t\n"})
    equal(f"squashfs: a break without a reader: {want}", r.derive()[0]["SQUASHFS-INV-DATA-001"].get("unproven"), want)

for fs, head_row, row, want in (("squashfs", "break\tshows\taccept\treader\n", "DATA-001-b1\tx\t\tused-ignored\n", True),
                                ("udf", "break\tshows\taccept\treader\tmark\n", "DATA-001-b1\tx\t\ta\tchoice; w\n", "choice")):
    inv = f"{fs.upper()}-INV-DATA-001"
    r = Repo(fs, f"{fs}-inv-data-001-b1", [inv], broken, breaks=[dict(BREAK, id=inv)], rows={"break-shows": head_row + row})
    e = r.derive()[0][inv]
    equal(f"{fs}: the proof of a break is found by its name", e.get("unproven", e["proven"]), want)
for name, hand, want in (("not proven", "", "not-in-view"), ("unless the table says so", "*\tSQUASHFS-INV-DATA-001\tproven\ttrue\t\n", True)):
    r = Repo("squashfs", "squashfs-inv-data-001-b1", ["SQUASHFS-INV-DATA-001"], [head(), entry("/a"), {**entry("/b"), "content": None}], breaks=[dict(BREAK, id="SQUASHFS-INV-DATA-001")],
             rows={"break-shows": "break\tshows\taccept\treader\nDATA-001-b1\tx\t\tused-ignored\n", "expect": "fixture\tcase\tkey\tvalue\twhy\n*\tSQUASHFS-INV-DATA-001\tresult\treads-as-valid\t\n*\tSQUASHFS-INV-DATA-001\tpaths\t-\t\n" + hand})
    e = r.derive()[0]["SQUASHFS-INV-DATA-001"]
    equal(f"a break of the whole disk with content that the view does not have: {name}", (e["result"], e.get("unproven", e["proven"])), ("reads-as-valid", want))

for word, listed in (("no-change", False), ("unobserved", True)):
    r = Repo("t", "t-1k-a", ["T-A-001"], [head("refused")], cases=[{"id": "T-A-001", "expected": {"reader": "refuses", "checker": word}}])
    equal(f"a valid form that Linux refuses and of which the checker says {word}", any(m[1] == "result" for m in r.derive()[2]), listed)

# ---- the hand table, and writing twice
r = Repo("t", "t-1k-a", ["T-A-001"], SOUND, rows={"expect": HAND + "*\tT-A-001\tbasis\tdefined\tw\nt-1k-a\tT-A-001\tproven\ttrue\tw\nt-1k-a\tT-A-001\tmistake\tcuts it\tw\n"})
e, _, missing, _ = r.derive()
e = e["T-A-001"]
equal("the hand table decides", (e["basis"], e["proven"], e.get("unproven"), e["mistake"]), ("defined", True, None, "cuts it"))
check("and what it says is no longer listed", not any(m[1] == "mistake" for m in missing), missing)
expect.fill(r.path, r.catalog)
once = r.path.read_text(encoding="utf-8")
expect.fill(r.path, r.catalog)
equal("a second run changes nothing", r.path.read_text(encoding="utf-8"), once)
run = lambda *a: subprocess.run([sys.executable, str(COMMON / "expect.py"), str(r.folder), *a], capture_output=True, text=True)  # noqa: E731
equal("--check of what was written", run("--check").returncode, 0)
r.path.write_text(once.replace("cuts it", "by hand"), encoding="utf-8", newline="\n")
equal("--check of a block changed by hand", (run("--check").returncode, "by hand" in r.path.read_text(encoding="utf-8")), (1, True))
(r.folder / "t-1k-a.view.jsonl").write_text("{}\n", encoding="utf-8")
p = run()
check("a view that is not the manifest's: the manifest stays", p.returncode == 0 and "1 fields not derived" in p.stdout and
      "by hand" in r.path.read_text(encoding="utf-8"), p.stdout + p.stderr)
r.path.write_text(json.dumps({**json.loads(once), "views": [{"file": "t-1k-a.view.jsonl", "bytes": 0, "sha256": "<fill>"}], "tally": []}), encoding="utf-8")
p = run()
check("a disk that Linux has not read yet: listed, and no crash", p.returncode == 0 and "1 fields not derived" in p.stdout, p.stdout + p.stderr)
half = json.loads(expect.dumped({"p": "/\ud83d", "q": "é"}))
equal("half of a pair in a path is written as an escape", half["p"], "/\ud83d")
expect.dumped({"p": "/\ud83d"}).encode("utf-8")
# tally.py rematch brings a manifest's hashes up to date; its expect block can hold such a path
mp = r.folder / "half.manifest.json"
(r.folder / "half.tally.json").write_text("{}\n", encoding="utf-8")
mp.write_text(expect.dumped({"tally": [{"file": "half.tally.json", "bytes": 0, "sha256": "0"}], "expect": {"/\ud83d": {}}}), encoding="utf-8")
equal("a manifest with half of a pair is refreshed", fl.refresh_manifest_hashes(mp), True)
got = json.loads(mp.read_text(encoding="utf-8"))
equal("and keeps the path, with the new size", (list(got["expect"]), got["tally"][0]["bytes"]), (["/\ud83d"], (r.folder / "half.tally.json").stat().st_size))

# ---- inconsistent blocks
view = expect.Listing([("\n".join(json.dumps(x) for x in [*broken, entry("/c")]) + "\n").encode()])
good = {"open": "ok", "cases": [{"id": "T-INV-A-001", "paths": ["/a"], "edit": "x", "result": "error-on-access", "proven": True}]}
equal("a good block", expect.problems(good, ["T-INV-A-001"], view), [])
for name, code, change in (
        ("refuses, with a listing", "expect-open", lambda b: b.update(open="refuses")),
        ("what Linux did, twice", "expect-open", lambda b: b.update(linux="ok")),
        ("a path that is not in the view", "expect-path", lambda b: b["cases"][0].update(paths=["/a", "/none"])),
        ("an error where the listing has none", "expect-result", lambda b: b["cases"][0].update(paths=["/c"])),
        ("a refusal of an open volume", "expect-result", lambda b: b["cases"][0].update(result="refuses")),
        ("a case that the disk was not built for", "expect-case", lambda b: b["cases"][0].update(id="T-A-009")),
        ("two entries for a case", "expect-case", lambda b: b["cases"].append(b["cases"][0]))):
    block = copy.deepcopy(good)
    change(block)
    codes = {c for c, _ in expect.problems(block, ["T-INV-A-001"], view)}
    check(name, code in codes, codes)

OPEN = expect.Listing([("\n".join(json.dumps(x) for x in [head(), entry("/a"), entry("/c")]) + "\n").encode()])
MARK = {"path": "/a", "optional": True}
for name, bad, changes in (("a mark", False, [MARK]), ("a mark and a value", False, [MARK, {"path": "/a", "field": "size", "value": 9}]),
                           ("a mark on an object that an answer adds", False, [{**MARK, "path": "/n"}, {"path": "/n", "line": {"type": "file"}}]),
                           ("a mark on the volume", True, [{**MARK, "path": "volume"}]), ("a mark on the root", True, [{**MARK, "path": "/"}]), ("a mark on one of several lines", True, [{**MARK, "nth": 1}]),
                           ("a mark on what is absent", True, [MARK, {"path": "/a", "absent": True}]), ("a mark on what is not there", True, [{**MARK, "path": "/none"}]),
                           ("a mark and a value in one", True, [{**MARK, "field": "size", "value": 9}])):
    for where_, code, block in (
            ("lenient", "expect-lenient", {"open": "refuses", "linux": "ok", "cases": [{"id": "T-INV-A-001", "volume": True, "edit": "x", "result": "refuses", "lenient": changes, "proven": True}]}),
            ("right", "expect-right", {"open": "ok", "right": [{"case": "T-INV-A-001", **x} for x in changes], "cases": [{"id": "T-INV-A-001", "volume": True, "edit": "x", "result": "reads-as-valid", "proven": True}]})):
        equal(f"{name}, in {where_}", {c for c, _ in expect.problems(block, ["T-INV-A-001"], OPEN)}, {code} if bad else set())

# ---- the schema
try:
    import jsonschema
except ImportError:
    print("skipped: the schema (no jsonschema)")
else:
    schema = json.loads((COMMON.parents[2] / "schemas/fixture-manifest-6.schema.json").read_text(encoding="utf-8"))
    valid = jsonschema.Draft202012Validator(schema).is_valid
    base = {k: v for k, v in manifest.items() if k != "expect"}
    check("a manifest without the block is valid", valid(base))
    check("a derived block is valid", valid(manifest))
    equal("the words of schema and tool", (schema["$defs"]["expected-case"]["properties"]["unproven"]["enum"],
                                           schema["$defs"]["expected-case"]["properties"]["result"]["enum"]), (list(expect.UNPROVEN), list(expect.RESULTS)))
    for name, change in (("an unknown result", {"result": "matches"}), ("an unknown reason", {"proven": False, "unproven": "unclear"}),
                         ("unproven without a reason", {"proven": False}), ("proven with a reason", {"unproven": "judged"}),
                         ("paths and the whole disk", {"volume": True}), ("two ways to say what is there", {"holds": "t:x"}),
                         ("a value without its field", {"lenient": [{"path": "/a", "value": 1}]}),
                         ("an object that is optional and absent", {"lenient": [{"path": "/a", "optional": True, "absent": True}]}),
                         ("one of several lines that is optional", {"lenient": [{"path": "/a", "optional": True, "nth": 2}]}),
                         ("an optional volume", {"lenient": [{"path": "volume", "optional": True}]}), ("a mark that is false", {"lenient": [{"path": "/a", "optional": False}]}),
                         ("a lenient answer beside a strict one that is no fault", {"result": "reads-as-valid", "lenient": []})):
        block = copy.deepcopy(good)
        block["cases"][0].update(change)
        check(f"the schema refuses {name}", valid({**base, "expect": good}) and not valid({**base, "expect": block}))
    marked = copy.deepcopy(good)
    marked["cases"][0]["lenient"] = [{"path": "/a", "optional": True}, {"path": "/a", "field": "size", "value": 1}]
    marked["right"] = [{"case": "T-INV-A-001", "path": "/c", "optional": True}]
    check("the schema takes an optional object", valid({**base, "expect": marked}))
    entry_ = json.loads((COMMON.parents[2] / ".claude/skills/_shared/fixture-template/SLUG.manifest.json").read_text(encoding="utf-8"))["views"][0]
    for name, views in (("no view", []), ("two views", base["views"] * 2), ("a view of another name", [{**base["views"][0], "file": "t-1k-a.replayed.view.jsonl"}])):
        check(f"the schema refuses {name}", not valid({**base, "views": views}))
    equal("the template's view has the fields of a real one", entry_.keys(), base["views"][0].keys())

# ---- a test's decision
# ---- exFAT: where linux-differs.tsv gives the right reader right, the block has what that reader says of the stored image
STUB = '''class Fault(Exception):
    pass
class Vol:
    def __init__(self, path):
        self.cluster = 4096
        self.boot = type("B", (), {"count": 10})
    def at(self, off, n):
        return b"abc"
def text(units):
    return "".join(map(chr, units))
class Entry:
    is_dir, attr, listed = False, 0x21, (97,)
class Reader:
    why, label, free = None, "L", 7
    def __init__(self, v):
        self.v = v
    def walk(self):
        yield "/a", Entry(), None
    def size(self, s):
        return 3
    def times(self, s):
        return {"btime": 0, "mtime": 0, "atime": 0}
    def pieces(self, s):
        return [(0, 3)]
'''
DIFFERS = "image\tdifference\twhy\tright\n"


def exfat(slug, view, *rows, stub=STUB):
    r = Repo("exfat", slug, ["EXFAT-A-001"], view, rows={"linux-differs": DIFFERS + "".join(f"{slug}\t{x}\tw\tthe reader\n" for x in rows)})
    store = r.root / "store" / "exfat"
    store.mkdir(parents=True)
    (store / f"{slug}-img0.vhdx").write_bytes(b"disk")
    manifest = json.loads(r.path.read_text(encoding="utf-8"))
    manifest["images"][0]["sha256"] = hashlib.sha256(b"disk").hexdigest()
    r.path.write_text(json.dumps(manifest), encoding="utf-8")
    if stub:
        scripts = r.root / ".claude" / "skills" / "corpus-exfat" / "scripts"
        scripts.mkdir(parents=True)
        (scripts / "exfatread.py").write_text(stub, encoding="utf-8")
    keep = os.environ.get(expect.fl.IMAGE_STORE_ENV), expect.fl.unpack_image
    os.environ[expect.fl.IMAGE_STORE_ENV] = str(store.parent)
    expect.fl.unpack_image = lambda stored, dest: dest
    try:
        return r.derive()
    finally:
        expect.fl.unpack_image = keep[1]
        os.environ.pop(expect.fl.IMAGE_STORE_ENV)
        if keep[0] is not None:
            os.environ[expect.fl.IMAGE_STORE_ENV] = keep[0]


SHOWN = [head(), entry("/a", **{"exfat:attributes": ["arch"]})]
by, opens, missing, manifest = exfat("exfat-a", SHOWN, "/a attributes: Linux ['arch'], the reader ['ro', 'arch']", "free: Linux 1, the reader 7")
equal("exfat: the reader's values are corrections", manifest["expect"]["right"],
      [{"case": "EXFAT-A-001", "path": "/a", "field": "exfat:attributes", "value": ["ro", "arch"]},
       {"case": "EXFAT-A-001", "path": "volume", "field": "exfat:statfs_bfree", "value": 7}])
by, opens, missing, manifest = exfat("exfat-b", SHOWN, "mount: Linux mounts, the reader: boot: X", stub=STUB.replace("why, label, free = None", 'why, label, free = "boot: X"'))
equal("exfat: a volume that has to be refused", (opens, manifest["expect"]["linux"], by["EXFAT-A-001"]["result"]), ("refuses", "ok", "refuses"))
by, opens, missing, manifest = exfat("exfat-c", [head("refused")], "mount: Linux refuses, the reader: mounts")
equal("exfat: a volume that has to open", (opens, manifest["expect"]["linux"], by["EXFAT-A-001"]["result"]), ("unlisted", "refuses", "reads-as-valid"))
equal("exfat: its listing is in the corrections", [x["path"] for x in manifest["expect"]["right"]], ["volume"] * 4 + ["/", "/a"])
by, opens, missing, manifest = exfat("exfat-d", SHOWN, "free: Linux 1, the reader 7", stub=None)
check("exfat: without the reader nothing is corrected, and it is said", "right" not in manifest["expect"] and any(m[1] == "right" for m in missing))
by, opens, missing, manifest = exfat("exfat-f", SHOWN, "/a *", "*: before the edits *")
equal("exfat: `*` for every field of a line, and the remark on the unedited volume corrects nothing",
      ([x["field"] for x in manifest["expect"]["right"]], [m for m in missing if m[1] == "right"]),
      (["errors", "type", "size", "content", "exfat:attributes", "mtime", "atime", "btime"], []))
by, opens, missing, manifest = exfat("exfat-g", [head()], "/a*: Linux shows 0, the reader 1")
equal("exfat: `*` in a path", [x["path"] for x in manifest["expect"]["right"]], ["/a"])
by, opens, missing, manifest = exfat("exfat-e", SHOWN, "/nowhere size: Linux 1, the reader 2")
check("exfat: a difference that no correction can be made of is said", "right" not in manifest["expect"] and any(m[1] == "right" for m in missing))

for fs in ("exfat", "btrfs"):
    for kind, proven in (("other data", True), ("too strict", True), ("gate", "gate"), (None, "no-reader")):
        slug, case = f"{fs}-h", f"{fs.upper()}-A-001"
        lines = f"{slug}\t{case}\tm\t{kind}\ts\n" if kind else ""
        r = Repo(fs, slug, [case], SHOWN, rows={"proof-kinds": "image\tcase\tmistake\tkind\tshows\n" + lines})
        e = r.derive()[0][case]
        equal(f"{fs}: proof kind {kind}", e.get("unproven", e["proven"]), proven)


# ---- partitions: the design's list is right, and Linux's is corrected to it
DISK = bytes(range(256)) * 16


def part(n, start, size, kind="0x83", **more):
    return {"path": f"/{n}", "type": "file", "size": size, "content": {"sha256": "aa", "holes": []}, "errors": None, "partitions:start": start, "partitions:type": kind, **more}


def partitions(view, listing, reason=True, case="PARTITIONS-A-001", state=None, hand=(), table="mbr", also=None):
    slug, volume = "partitions-a", {"format": "partitions", "uuid": None if state else "1", "partitions:table": None if state else table, **({"state": state} if state else {})}
    r = Repo("partitions", slug, [case], [{"volume": volume}, *view], design={"table": table, "disk_id": "1", "listing": listing, **({"also_right": also} if also else {})},
             rows={"linux-differs": DIFFERS + f"{slug}\tx\tw\tthe design\n" * reason, "proof-kinds": f"image\tcase\tmistake\tkind\tshows\n{slug}\t{case}\tm\tother data\ts\n",
                   "expect": "fixture\tcase\tkey\tvalue\twhy\n" + "".join(f"{slug}\t{case}\t{k}\t{v}\tw\n" for k, v in hand)})
    store = r.root / "store" / "partitions"
    store.mkdir(parents=True)
    (store / f"{slug}-img0.vhdx").write_bytes(DISK)
    manifest = json.loads(r.path.read_text(encoding="utf-8"))
    manifest["images"][0]["sha256"] = hashlib.sha256(DISK).hexdigest()
    r.path.write_text(json.dumps(manifest), encoding="utf-8")
    keep = os.environ.get(expect.fl.IMAGE_STORE_ENV), expect.fl.unpack_image
    os.environ[expect.fl.IMAGE_STORE_ENV] = str(store.parent)
    expect.fl.unpack_image = lambda stored, dest: stored
    try:
        by, opens, missing, manifest = r.derive()
        found = by[case], manifest["expect"], [m for m in missing if m[1] == "right"]
        return (*found, [m for m in missing if m[1] == "lenient"]) if also else found
    finally:
        expect.fl.unpack_image = keep[1]
        os.environ.pop(expect.fl.IMAGE_STORE_ENV)
        if keep[0] is not None:
            os.environ[expect.fl.IMAGE_STORE_ENV] = keep[0]


def disk_hash(at, size):
    return {"sha256": hashlib.sha256(DISK[at:at + size]).hexdigest(), "holes": []}


ONE = {"/1": {"start": 512, "length": 1024, "type": "0x83"}}
e, block, lacks = partitions([part(1, 512, 1024)], ONE, reason=False)
equal("partitions: Linux agrees", (block.get("right"), e["proven"], "basis" in e, lacks), (None, True, False, []))
e, block, lacks = partitions([part(1, 512, 512), part(2, 0, 512)], ONE)
equal("partitions: a length that is cut, and an entry that is not there", [{k: v for k, v in x.items() if k != "case"} for x in block["right"]],
      [{"path": "/1", "field": "size", "value": 1024}, {"path": "/1", "field": "content", "value": disk_hash(512, 1024)}, {"path": "/2", "absent": True}])
equal("partitions: a correction takes nothing from the proof, and the answer is what was written", (e["proven"], e["basis"]), (True, "written"))
check("partitions: a difference without a reason is said", partitions([], ONE, reason=False)[2])
check("partitions: a reason without a difference is said", partitions([part(1, 512, 1024)], ONE)[2])
e, block, lacks = partitions([part(1, 512, 1024, None)], ONE, reason=False)
equal("partitions: what Linux does not say needs no reason", ([x["field"] for x in block["right"]], lacks), (["partitions:type"], []))
e, block, lacks = partitions([], ONE, state="refused")
equal("partitions: Linux refuses what has to open", (block["open"], block["linux"], e["result"], [x["path"] for x in block["right"]]), ("ok", "refuses", "reads-as-valid", ["volume", "volume", "/1"]))
e, block, lacks = partitions([], ONE, state="refused", hand=[("result", "refuses")])
equal("partitions: a strict reader refuses too, and a lenient one has the list", (block["open"], block.get("right"), [x["path"] for x in e["lenient"]]), ("refuses", None, ["volume", "volume", "/1"]))
e, block, lacks = partitions([part(1, 512, 9000)], {"/1": {"start": 512, "length": 8192, "type": "0x83"}})
equal("partitions: bytes past the disk's end are not compared", ([x["field"] for x in block["right"]], [x["field"] for x in block["not_compared"]]), (["size"], ["content"]))
e, block, lacks = partitions([part(1, 512, 1 << 60)], {"/1": {"start": 512, "type": "0x83"}}, reason=False)
equal("partitions: an entry without a length of its own", (block.get("right"), [x["field"] for x in block["not_compared"]], lacks), (None, ["size", "content"], []))
e, block, lacks = partitions([part(1, 512, 1024, **{"partitions:id": "made-up"})], ONE, reason=False)
equal("partitions: an ID that an MBR does not store is not compared", (block.get("right"), [x["field"] for x in block["not_compared"]], lacks), (None, ["partitions:id"], []))
APPLE = {"/1": {"start": 512, "length": 1024, "type": "Apple_HFS", "partitions:flags": "0x33"}}
for case, said in (("PARTITIONS-APM-001", None), ("PARTITIONS-APM-014", "0x33")):
    e, block, lacks = partitions([part(1, 512, 1024, "Apple_HFS", **{"partitions:flags": None})], APPLE, reason=False, case=case, table="apm")
    equal(f"partitions: the status word in {case}", [x["value"] for x in block.get("right", [])], [said] if said else [])


MAY = {"/1": ONE["/1"], "/2": {"start": 2048, "length": 512, "type": "0x7"}}
for mark, kind in (([], ["lenient"]), ([{"path": "/2", "optional": True}], [])):
    r = partitions([part(1, 512, 1024), part(2, 2048, 512, "0x7")], ONE, reason=False, hand=[("result", "refuses"), ("lenient", json.dumps(mark))], also=MAY)
    equal(f"partitions: a partition that may be missing, {'marked' if mark else 'without its mark'}", (r[0]["lenient"], r[1].get("right"), [m[1] for m in r[3]]), (mark, None, kind))

# a program that is missing is said, and is no difference
which, unpack = expect.shutil.which, expect.fl.unpack_image


def no_such_program(*_):
    raise FileNotFoundError(2, "No such file or directory")


for has, error in ((None, expect.NoTool), ("/usr/bin/qemu-img", FileNotFoundError)):
    expect.shutil.which, expect.fl.unpack_image = lambda _, has=has: has, no_such_program
    try:
        expect.unpacked(Path("x.vhdx"), Path("raw"))
        said = None
    except (expect.NoTool, FileNotFoundError) as x:
        said = x
    check(f"no qemu-img: {error.__name__}", type(said) is error and (has or "WSL" in str(said)), said)
expect.shutil.which, expect.fl.unpack_image = which, unpack


def decide(block, want, got):
    return [c for c, _ in expect.judge(block, want, got)]


two = {"open": "ok", "cases": [{"id": "ALL", "volume": True, "result": "reads-as-valid"}, {"id": "A", "paths": ["/a"], "result": "reads-as-valid"},
                                          {"id": "C", "paths": ["/cases/T-A-001"], "result": "error-on-access", "lenient": []}]}
change = lambda n, **kw: [dict(x, **kw) if i == n else x for i, x in enumerate(SOUND)]  # noqa: E731
equal("the right reader", decide(two, SOUND, SOUND), [])
equal("other data names the case of the object", decide(two, SOUND, change(1, content={"sha256": "bb"})), ["A"])
equal("elsewhere it is the whole-disk case", decide(two, SOUND, change(4, size=4)), ["ALL"])
equal("a missing object", decide(two, SOUND, SOUND[:1] + SOUND[2:]), ["A"])
equal("an object that is not there", decide(two, SOUND, SOUND + [entry("/a/x")]), ["A"])
equal("a field that is not reported is not compared", decide(two, SOUND, change(1, size=None, content=None)[:1] + [{"path": "/a"}] + SOUND[2:]), [])
equal("an error", decide(two, SOUND, change(1, size=None, content=None, errors={"read": "EIO"})), ["A"])
equal("a refusal", decide(two, SOUND, None), [None])
bad_b = {"open": "ok", "cases": [limit]}
plain = {"open": "ok", "cases": []}
FAILS = [LIMIT[0], LIMIT[1], entry("/b", errors={"listxattr": "EIO"})]
equal("a limit of the call, with an entry that says it fails", (decide(bad_b, LIMIT, FAILS), decide(bad_b, LIMIT, [*LIMIT[:2], entry("/b")])), ([], ["T-INV-A-001"]))
equal("a limit of the call alone is no failure", (decide(plain, LIMIT, FAILS), decide(plain, LIMIT, [*LIMIT[:2], entry("/b")])), ([None], []))
read = [NOT_READ[0], {**LV, "path": "/vg/origin"}, {**SNAP, "content": {"sha256": "aa"}, "lvm:lv_active": "active"}]
equal("what Linux did not read may be read, or fail", (decide(plain, NOT_READ, [read[0], read[1], {**SNAP, "errors": {"read": "EIO"}}]),
                                                      decide(plain, NOT_READ, [read[0], read[1], {**read[2], "lvm:lv_active": None}])), ([], []))
equal("the errno does not count", decide(good, broken, [head(), entry("/a", errors={"open": "EUCLEAN"}), broken[2]]), [])
equal("data for an object that has to fail", decide(good, broken, [head(), entry("/a"), broken[2]]), ["T-INV-A-001"])
gone = {"open": "refuses", "cases": [{"id": "R", "volume": True, "result": "refuses"}]}
equal("a refused volume", (decide(gone, [head("refused")], None), decide(gone, [head("refused")], SOUND)), ([], ["R"]))
gone["cases"][0]["lenient"] = [{"path": x["path"], "line": {k: v for k, v in x.items() if k != "path"}} for x in SOUND[1:]]
equal("a refused volume that a lenient reader reads: whole, and not in part", (decide(gone, [head("refused")], None), decide(gone, [head("refused")], SOUND), decide(gone, [head("refused")], SOUND[:-1]) != []), ([], [], True))
label = [{"fixture": "x", "volume": {**SOUND[0]["volume"], "label": "M"}}, *SOUND[1:]]
equal("a field of the volume", decide(two, SOUND, label), ["ALL"])

# ---- lint and readme
spec = importlib.util.spec_from_file_location("lint_fixture", COMMON / "lint-fixture.py")
lf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lf)


def linted(repo):
    lint = lf.Lint(fl.Schemas(COMMON.parents[2] / "schemas"), repo.root, None)
    lint.fixture(repo.folder, repo.slug, [repo.slug])
    return {c for _, c, _ in lint.problems if c.startswith("expect")}


r = Repo("t", "t-1k-a", ["T-A-001"], SOUND)
equal("lint: no block in the folder", linted(r), set())
(r.folder / "t-1k-b.manifest.json").write_text('{\n  "expect": {\n', encoding="utf-8")
equal("lint: another manifest has one", linted(r), {"expect-missing"})
expect.fill(r.path, r.catalog)
equal("lint: the derived block", linted(r), set())
r.path.write_text(r.path.read_text(encoding="utf-8").replace('"open": "ok"', '"open": "refuses"'), encoding="utf-8")
equal("lint: refuses with a listing", linted(r), {"expect-open", "expect-result"})
r.path.write_text(r.path.read_text(encoding="utf-8").replace('"cases": [', '"cases": 3, "x": ['), encoding="utf-8")
equal("lint: not of the shape", linted(r), set())

# ---- where Linux is wrong: the table's `right`, `open`, `not_compared` and `basis`
ROWS = "fixture\tcase\tkey\tvalue\twhy\n"
fix = [{"path": "/cases/T-A-001/f", "field": "size", "value": 5}, {"path": "/a", "absent": True}, {"path": "/b", "line": {"type": "file", "size": 1}}]
r = Repo("t", "t-1k-c", ["T-A-001"], SOUND, rows={"case-rules": "id\trule\tnote\nT-A-001\tt:x=1\t\n", "expect": ROWS
         + f"*\tT-A-001\tright\t{json.dumps(fix)}\tthe specification\nt-1k-c\tT-A-001\tbasis\tdefined\t\n"
         + 't-1k-c\tT-B-009\tnot_compared\t[{"path": "/cases/T-A-0010/f", "field": "size"}]\tonly contained\nother\tT-A-001\tnot_compared\t["x"]\tanother disk\n'})
expect.fill(r.path, r.catalog)
block = json.loads(r.path.read_text(encoding="utf-8"))["expect"]
equal("right and not_compared name their case", ([x["case"] for x in block["right"]], block["not_compared"]),
      (["T-A-001"] * 3, [{"case": "T-B-009", "path": "/cases/T-A-0010/f", "field": "size"}]))
equal("basis", block["cases"][0]["basis"], "defined")
equal("lint: a corrected block", linted(r), set())
mine = [SOUND[0], {**SOUND[2], "size": 5}, SOUND[3], SOUND[4], {"path": "/b", "type": "file", "size": 1}]
equal("judge: the right answer passes", expect.judge(block, SOUND, mine), [])
check("judge: Linux's answer does not", len(expect.judge(block, SOUND, SOUND)) == 3)
equal("judge: a field that is not compared", expect.judge(block, SOUND, [*mine[:3], {**mine[3], "size": 77}, mine[4]]), [])
check("lint: a correction of nothing", "expect-right" in {c for c, _ in expect.problems({**block, "right": [{"case": "T-A-001", "path": "/no", "absent": True}]},
                                                                                       ["T-A-001"], expect.Listing([json.dumps(x).encode() + b"\n" for x in SOUND]))})
r = Repo("t", "t-1k-e", ["T-A-001"], SOUND, {"T-A-001": {"at": "volume"}, "T-B-009": {"at": "/a"}}, rows={
    "case-rules": "id\trule\tnote\nT-A-001\tt:x=1\t\n", "not-compared": "field\twhere\twhy\nt:free\tvolume\ta free count\n",
    "expect": ROWS + '*\tT-B-009\tright\t[{"path": "/a", "field": "size", "value": 4}]\t\n*\tT-B-009\tnot_compared\t[{"path": "/a", "field": "mtime"}]\t\n'
    '*\tT-C-001\tnot_compared\t[{"path": "/a", "field": "atime"}]\t\n*\tT-A-001\tright\t[{"path": "/a", "field": "size", "value": 5}]\t\n'})
expect.fill(r.path, r.catalog)
block = json.loads(r.path.read_text(encoding="utf-8"))["expect"]
equal("a * row: not compared where the disk contains the case, corrected only where it was made for it; and the format's fields", ([x["case"] for x in block["right"]], block["not_compared"]),
      (["T-A-001"], ["t:free", {"case": "T-B-009", "path": "/a", "field": "mtime"}]))
equal("lint: the schema has not_compared", linted(r), set())
codes = lambda b: {c for c, _ in expect.problems(b, ["T-A-001"], expect.Listing([json.dumps(x).encode() + b"\n" for x in SOUND]))}  # noqa: E731
A5 = {"case": "T-A-001", "path": "/a", "field": "size", "value": 5}
for name, other, bad in (("another value", {**A5, "value": 6}, True), ("the same", A5, False), ("null", {**A5, "value": None}, True), ("another field", {**A5, "field": "mtime"}, False),
                         ("no object", {"case": "T-A-001", "path": "/a", "absent": True}, True)):
    said = [m for _, m in expect.problems({**block, "right": [A5, {**other, "case": "T-B-009"}]}, ["T-A-001"], expect.Listing([json.dumps(x).encode() + b"\n" for x in SOUND]))
            if "do not agree" in m]
    equal(f"lint: two corrections of one field, {name}", [m.split(":")[0] for m in said], ["T-A-001 and T-B-009"] if bad else [])
DOUBLE = [*SOUND, {**next(x for x in SOUND if x.get("path") == "/a"), "size": 8}]   # /a, twice
for name, right, bad in (("the second line", [{**A5, "nth": 2}], None), ("a third that is not there", [{**A5, "nth": 3}], "no line 3"),
                         ("each its value", [{**A5, "nth": 1}, {**A5, "nth": 2, "value": 6}], None), ("the second, and all", [A5, {**A5, "nth": 2, "value": 6}], "do not agree"),
                         ("one line goes", [{"case": "T-A-001", "path": "/a", "absent": True, "nth": 2}], None), ("a third line", [{"case": "T-A-001", "path": "/a", "line": {"size": 1}, "nth": 3}], None),
                         ("a fourth", [{"case": "T-A-001", "path": "/a", "line": {"size": 1}, "nth": 4}], "is the next one"),
                         ("two lines for a new path", [{"case": "T-A-001", "path": "/n", "line": {"size": n}, "nth": n} for n in (1, 2)], None),
                         ("a line for a path that is there", [{"case": "T-A-001", "path": "/a", "line": {"size": 1}}], "is in the")):
    said = [m for c, m in expect.problems({**block, "right": right}, ["T-A-001"], expect.Listing([json.dumps(x).encode() + b"\n" for x in DOUBLE])) if c == "expect-right"]
    check(f"lint: nth, {name}", bool(said) == bool(bad) and (not bad or bad in said[0]), said)
equal("many failing objects of many folders, in good time", expect.top_paths([f"/a/{n}/{m}" for n in range(300) for m in range(200)] + ["/a/7"]), ["/a"])
r = Repo("t", "t-1k-d", ["T-A-001"], [head("refused")], rows={"case-rules": "id\trule\tnote\nT-A-001\tt:x=1\t\n", "expect": ROWS
         + '*\tT-A-001\topen\tunlisted\tthe specification\n*\tT-A-001\tresult\treads-as-valid\t\n'
         + '*\tT-A-001\tright\t[{"path": "/a", "line": {"type": "file", "size": 3}}]\t\n'})
expect.fill(r.path, r.catalog)
block, refused = json.loads(r.path.read_text(encoding="utf-8"))["expect"], [head("refused")]
equal("what Linux did is kept", (block["open"], block["linux"]), ("unlisted", "refuses"))
equal("lint: a volume that Linux refuses wrongly", linted(r), set())
said_of = lambda got: [m for _, m in expect.judge(block, refused, got)]  # noqa: E731
check("judge: refusing it is wrong", said_of(None) != [])
equal("judge: opening it is right, whatever else it shows", said_of([head(), entry("/a"), entry("/more")]), [])
check("judge: without the known object it is not", said_of([head(), entry("/more")]) != [])

# ---- one strict and one lenient answer
BAD = [head(), entry("/a", errors={"read": "EIO"}), entry("/b")]
VALUES = [{"path": "/a", "field": "errors", "value": None}, {"path": "/a", "field": "size", "value": 3}, {"path": "/a", "field": "content", "value": {"sha256": "aa"}}]
RULE = {"case-rules": "id\trule\tnote\nT-A-001\tt:x=1\t\n"}


def split(view, *rows, tally=None):
    """(the repository, its block, what keeps it from one answer) with these rows (key, value) of expect.tsv."""
    text = ROWS + "".join(f"*\tT-A-001\t{k}\t{v if isinstance(v, str) else json.dumps(v)}\t\n" for k, v in rows)
    r = Repo("t", "t-1k-s", ["T-A-001"], view, tally or {"T-A-001": {"at": "/a"}}, rows={**RULE, "expect": text})
    expect.fill(r.path, r.catalog)
    found = []
    block = expect.of_fixture(r.path, expect.open_catalog(r.catalog), found=found)[0]["expect"]
    return r, block, [kind for _, kind, _ in found]


r, block, kinds = split(BAD, ("lenient", VALUES))
equal("a lenient answer has all values", (block["cases"][0]["result"], block["cases"][0]["lenient"], kinds), ("error-on-access", VALUES, []))
equal("lint: a lenient answer", linted(r), set())
equal("answer: strict and lenient", (expect.answer(block, BAD) == BAD, expect.answer(block, BAD, True)[1]), (True, {**BAD[1], "errors": None, "size": 3, "content": {"sha256": "aa"}}))
for name, rows, want in (("no value for the content", [("lenient", VALUES[:2])], ["values"]), ("still an error", [("lenient", VALUES[1:])], ["values"]), ("nothing at all", [("lenient", [])], ["values"]),
                         ("one answer", [], [])):
    equal(f"one answer: {name}", split(BAD, *rows)[2], want)
r, block, kinds = split(SOUND, ("result", "error-on-access"), ("lenient", []))
equal("a strict error where the listing has the data", (linted(r), kinds, [x["path"] for x in expect.answer(block, SOUND)[1:] if x["errors"]]), (set(), [], block["cases"][0]["paths"]))
equal("lint: and no object that fails", "expect-lenient" in linted(split(SOUND, ("result", "error-on-access"), ("lenient", []), ("volume", "true"))[0]), True)
r, block, kinds = split(SOUND, ("result", "refuses"), ("lenient", []))
equal("a strict refusal of a volume that Linux opens", (block["open"], block["linux"], linted(r), kinds), ("refuses", "ok", set(), []))
LISTED = [{"path": p, "line": {k: v for k, v in entry(p).items() if k != "path"}} for p in ("/d", "/d/a")]
for name, rows, want in (("every line", LISTED, []), ("a line without its folder", LISTED[1:], ["values"]), ("no line", [], ["values"])):
    r, _, kinds = split([head("refused")], ("lenient", rows))
    equal(f"a volume that Linux refuses, {name}", (linted(r), kinds), (set(), want))
for name, rows, bad in (("beside no fault", [("result", "reads-as-valid"), ("lenient", [])], True), ("a line that is there", [("lenient", [{"path": "/a", "line": {"size": 1}}])], True),
                        ("a field of nothing", [("lenient", [{"path": "/no", "field": "size", "value": 1}])], True), ("one more object", [("lenient", [*VALUES, {"path": "/n", "line": {"size": 1}}])], False)):
    equal(f"lint: lenient, {name}", "expect-lenient" in linted(split(BAD, *rows)[0]), bad)
SHUT = [*SOUND, entry("/d", type="dir"), entry("/d/x", size=4)]
for name, item, bad in (("errors", {"path": "/a", "field": "errors"}, True), ("everything below the root", {"path": "/", "below": True, "field": "size"}, True), ("a name", {"path": "/a", "field": "name"}, False),
                        ("the names below a folder", {"path": "/", "below": True, "field": "name"}, True), ("every name", {"field": "name", "type": "file"}, True),
                        ("the names below a file", {"path": "/a", "below": True, "field": "name"}, None)):
    r, _, kinds = split(SOUND, ("not_compared", [item]))
    equal(f"not compared, {name}", ("expect-not-compared" in linted(r), kinds), (bad is not False, ["several"] if bad else []))
r, block, kinds = split(SHUT, ("not_compared", [{"path": "/d", "below": True, "field": "name"}]))
equal("not compared: the names below a folder", (linted(r), kinds, expect.judge(block, SHUT, [*SHUT[:-1], {**SHUT[-1], "path": "/d/zz"}])), (set(), [], []))
NAMES = ("not_compared", [{"path": "/d", "below": True, "field": "name"}])
for name, line, bad in (("a lenient answer adds", {"path": "/d/x", "line": {"type": "file", "size": 0, "content": {"sha256": "aa"}}}, False), ("no answer adds", {"path": "/n", "line": {"type": "file", "size": 0, "content": {"sha256": "aa"}}}, True)):
    r, _, _ = split([*SOUND, entry("/d", type="dir", errors={"readdir": "EIO"})], ("result", "error-on-access"), ("paths", ["/d"]), ("lenient", [{"path": "/d", "field": "errors", "value": None}, line]), NAMES)
    equal(f"lint: the names below a folder that {name}", "expect-not-compared" in linted(r), bad)
TWOBAD = [head(), entry("/", type="dir"), entry("/a", errors={"read": "EIO"}), entry("/b", errors={"read": "EIO"})]
for name, paths, views_, bad in (("the folder of what fails", ["/"], TWOBAD, True), ("the objects", ["/a", "/b"], TWOBAD, False), ("two lines with one path", ["/b"], [*BAD, entry("/b")], True),
                                 ("the volume without a value", ["volume"], SOUND, True)):
    equal(f"lint: a lenient entry's path is one object, {name}", "expect-lenient" in linted(split(views_, ("result", "error-on-access"), ("paths", paths), ("lenient", []))[0]), bad)
for name, value, bad in (("sound", None, False), ("with another error", {"read": "EIO"}, True)):
    r, _, _ = split([head(), entry("/", type="dir"), entry("/d", type="dir"), entry("/d/x", errors={"lstat": "EIO"})], ("result", "error-on-access"), ("paths", ["/d"]),
                    ("lenient", [{"path": "/d", "field": "errors", "value": None}]), ("right", [{"path": "/d/x", "field": "errors", "value": value}, {"path": "/d/x", "field": "size", "value": 0}]))
    equal(f"lint: a lenient entry's folder, and what fails below it for Linux is {name}", "expect-lenient" in linted(r), bad)
r, block, kinds = split(SOUND, ("result", "error-on-access"), ("paths", ["volume"]), ("lenient", [{"path": "volume", "field": "label", "value": "R"}]))
equal("a fault in a field of the volume", (linted(r), kinds, expect.answer(block, SOUND)[0]["volume"]["label"], expect.answer(block, SOUND, True)[0]["volume"]["label"]), (set(), [], None, "R"))
FAILS = ("right", [{"path": "/a", "field": "errors", "value": {"read": "EIO"}}])
STILL = {"path": "/a", "field": "errors", "value": {"read": "EIO"}}
r, block, kinds = split(BAD, ("lenient", [STILL]))
equal("an object that fails for a lenient reader too is an exact answer", (linted(r), kinds), (set(), []))
equal("lint: an error that no test counts is none", "expect-lenient" in linted(split(BAD, ("lenient", [{**STILL, "value": {"read": "ENOTSUP"}}]))[0]), True)
for name, line, want in (("with its type", {"type": "file", "errors": {"read": "EIO"}}, []), ("without its type", {"errors": {"read": "EIO"}}, ["values"])):
    equal(f"a refused volume whose object fails, {name}", split([head("refused")], ("lenient", [{"path": "/a", "line": line}]))[2], want)
two = {"open": "ok", "right": [{"case": "T-B-002", "path": "/g/v", "line": {"type": "file", "errors": {"read": "EIO"}}}],
       "cases": [{"id": "T-A-001", "paths": ["/a"], "result": "error-on-access", "lenient": VALUES}, {"id": "T-B-002", "paths": ["/g"], "result": "error-on-access", "lenient": []}]}
equal("the error of another case is not this one's", [c for c, _, _ in expect.answers(two, expect.Listing([("".join(json.dumps(x) + "\n" for x in BAD)).encode()]))], ["T-B-002"])
for name, values, want in (("not made good", [], ["values"]), ("made good", [{"path": "/a", "field": "errors", "value": None}], [])):
    equal(f"one answer: an error that `right` gives, {name}", split(SOUND, FAILS, ("result", "error-on-access"), ("paths", ["/a"]), ("lenient", values))[2], want)
r, block, _ = split(SOUND, ("result", "refuses"), ("lenient", []))
equal("a lenient answer of a form that is not an INV stands", (linted(r), block["cases"][0]["holds"]), (set(), "t:x=1"))
for p in r.folder.glob("*.view.jsonl"):
    p.unlink()
ran = lambda *more: subprocess.run([sys.executable, str(COMMON / "expect.py"), str(r.path), "--check", *more], capture_output=True, text=True)  # noqa: E731
equal("--one-answer fails where the listing is not found", (ran().returncode, ran("--one-answer").returncode, "1 fixtures not checked" in ran().stdout), (0, 1, True))
r, _, _ = split(SOUND)
(r.catalog / "not-compared.tsv").write_text("field\twhere\twhy\nmtime\t/\tno times\nsize\tdir\tstored as 0\nt:x\tvolume\ta count\n", encoding="utf-8")
expect.fill(r.path, r.catalog)
equal("the format's fields of one object and of one type", (json.loads(r.path.read_text(encoding="utf-8"))["expect"]["not_compared"], linted(r)), ([{"path": "/", "field": "mtime"}, {"field": "size", "type": "dir"}, "t:x"], set()))
(r.catalog / "not-compared.tsv").write_text("field\twhere\twhy\twhen\nmtime\tobject\tno times\tlabel=K|L\nsize\tdir\tstored as 0\tlabel=M\nt:x\tvolume\ta count\t\n", encoding="utf-8")
expect.fill(r.path, r.catalog)
equal("the format's fields on the disks of one kind", (json.loads(r.path.read_text(encoding="utf-8"))["expect"]["not_compared"], linted(r)), (["mtime", "t:x"], set()))
r, block, kinds = split(SOUND, ("not_compared", [{"path": "/a", "field": "size"}]))
equal("a field that nothing defines leaves the comparison", (block["not_compared"], kinds, linted(r), expect.judge(block, SOUND, [SOUND[0], {**SOUND[1], "size": 9}, *SOUND[2:]])),
      ([{"case": "T-A-001", "path": "/a", "field": "size"}], [], set(), []))
r, _, _ = split(BAD, ("lenient", []))
ran = lambda *more: subprocess.run([sys.executable, str(COMMON / "expect.py"), str(r.path), "--check", *more], capture_output=True, text=True)  # noqa: E731
equal("--check counts, and --one-answer fails", (ran().returncode, "1 lenient without exact values" in ran().stdout, ran("--one-answer").returncode), (0, True, 1))
said = fl.readme_refused({"open": "refuses", "cases": [{"id": "X-1", "result": "refuses", "lenient": []}]})
check("readme: the strict answer, and the lenient one", "That is the strict answer. A lenient reader opens it" in said, said)

said = fl.readme_refused({"open": "refuses", "cases": [
    {"id": "X-1", "edit": "a set to 2.", "result": "refuses", "mistake": "reads on"}]})
check("readme: how and why", all(x in said for x in ("X-1: a set to 2.", "The mistake it shows: reads on.")), said)
equal("readme: nothing for a volume that opens", fl.readme_refused({"open": "ok", "cases": []}), None)
once = fl.readme_with_facts("# a\n\nWhy it is here.\n", "a", "**Facts** f.", said)
equal("readme: written twice", fl.readme_with_facts(once, "a", "**Facts** f.", said), once)
equal("readme: the paragraph goes when the volume opens", fl.readme_with_facts(once, "a", "**Facts** f."), "# a\n\n**Facts** f.\n\nWhy it is here.\n")

# ---- an object that fails, and is there for Linux alone
LOOP = [head(), entry("/a", type="dir"), entry("/a/b", errors={"readdir": "ELOOP"})]
FOLDER = (("paths", ["/a"]), ("result", "error-on-access"), ("lenient", []))
equal("lint: a failure below that is the folder's own", "expect-lenient" in linted(split(LOOP, *FOLDER)[0]), True)
equal("lint: what fails below is not there for a right reader", linted(split(LOOP, *FOLDER, ("right", [{"path": "/a/b", "absent": True}]))[0]), set())

# ---- a fault of the boot catalog, which the listing does not show
BOOTS = [head(), {"boot": 0}, {"boot": 1}, entry("/a")]
r, block, kinds = split(BOOTS, ("boot", "true"), ("result", "error-on-access"))
case = block["cases"][0]
equal("boot catalog: rejected, and the listing is whole", (case["boot"], case["volume"], "paths" in case, linted(r), kinds), (True, True, False, set(), []))
equal("boot catalog: the listing is the answer, and refusing the volume is not", (expect.judge(block, BOOTS, BOOTS, True), expect.judge(block, BOOTS, None) != []), ([], True))
r, block, kinds = split(BOOTS, ("boot", [1]), ("result", "error-on-access"), ("lenient", []))
equal("boot entry: a strict and a lenient answer", (block["cases"][0]["boot"], linted(r), kinds), ([1], set(), []))
equal("boot entry: both readers pass", [expect.judge(block, BOOTS, BOOTS, strict) for strict in (False, True)], [[], []])
equal("lint: a boot entry that the view does not have", linted(split(BOOTS, ("boot", [2]), ("result", "error-on-access"))[0]), {"expect-boot"})
equal("lint: a boot fault needs an error", "expect-boot" in linted(split(BOOTS, ("boot", "true"))[0]), True)
equal("lint: `boot` that is neither true nor a list", "expect-boot" in linted(split(BOOTS, ("boot", "false"), ("result", "error-on-access"))[0]), True)
# a disk whose other fault is in the listing
both = {"open": "ok", "cases": [{"id": "T-A-001", "volume": True, "boot": True, "result": "error-on-access"}, {"id": "T-B-002", "paths": ["/a"], "result": "error-on-access"}]}
equal("boot fault: the listing's errors are the other entry's", expect.strict_faults(both["cases"][0], [head(), entry("/a", errors={"read": "EIO"})], both["cases"]), set())
# ---- the ISO 9660 table of proofs
for name, rows, want in (("no table yet", {}, (False, "no-reader")), ("a proof", {"proof-kinds": "image\tcase\tmistake\tkind\tshows\nt-1k-s\tISO9660-A-001\tm\tother data\ts\n"}, (True, None))):
    r = Repo("iso9660", "t-1k-s", ["ISO9660-A-001"], SOUND, {"ISO9660-A-001": {"at": "/a"}}, rows=rows)
    e = r.derive()[0]["ISO9660-A-001"]
    equal(f"iso9660: {name}", (e["proven"], e.get("unproven")), want)
for name, extra, want in (("a refusal is one of the right answers", "", (False, "choice")), ("a refusal for a boot fault is wrong", "iso9660-b\tISO9660-A-001\tboot\ttrue\t\n", (True, None))):
    r = Repo("iso9660", "iso9660-b", ["ISO9660-A-001"], BOOTS, {"ISO9660-A-001": {"at": "/a"}},
             rows={"proof-kinds": "image\tcase\tmistake\tkind\tshows\niso9660-b\tISO9660-A-001\tm\ttoo strict\ts\n",
                   "expect": ROWS + "iso9660-b\tISO9660-A-001\tresult\terror-on-access\t\niso9660-b\tISO9660-A-001\tlenient\t[]\t\n" + extra})
    e = r.derive()[0]["ISO9660-A-001"]
    equal(f"iso9660: {name}", (e["proven"], e.get("unproven")), want)
equal("iso9660 has its adapter", type(expect.open_catalog(r.catalog)).__name__, "Iso9660")

TMP.cleanup()
print(f"test_expect: {checks} checks, {failures} failures")
sys.exit(1 if failures else 0)
