#!/usr/bin/env python3
"""Tests for apply-answers.py: settled answers become rows of expect.tsv and blocks, on a throw-away repository.
Run: python tools/corpus/common/tests/fixture/test_apply_answers.py   (exit 1 on a failed expectation; the schema part needs jsonschema)"""
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

COMMON = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(COMMON))
import content  # noqa: E402
import expect  # noqa: E402

checks = failures = 0
S = "t-1k-a"
C = "/cases/T-VAL-A-001"
sha = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731
put = lambda p, o: p.write_text(o if isinstance(o, str) else json.dumps(o), encoding="utf-8", newline="\n")  # noqa: E731


def equal(name, got, want):
    global checks, failures
    checks += 1
    if got != want:
        failures += 1
        print(f"FAIL {name}: {got!r}, not {want!r}")


def line(path, kind="file", **more):
    return {"path": path, "type": kind, "size": 3, "mode_octal": "0100644", "mtime": "2026-01-01T00:00:00Z", "atime": None, "xattrs": None,
            "content": {"sha256": sha(b"abc"), "holes": []} if kind == "file" else None, "errors": None, **more}


LINES = [{"fixture": S, "volume": {"format": "t", "label": "L", "uuid": "1"}}, line("/", "dir"), line("/a"), line("/cases", "dir"), line(C, "dir"), line(f"{C}/f"), line(f"{C}/g", size=5000)]
OLD = "# by hand\nfixture\tcase\tkey\tvalue\twhy\n*\tT-VAL-A-001\tbasis\tsingle\tbefore\n*\tT-VAL-A-001\tform\tkept\tbefore\n*\tT-VAL-A-002\tform\tother\tbefore\n"


RECORDS = [f"{a}-00{n}" for a in "ABC" for n in range(1, 10)]


class Repo:
    def __init__(self, root, more=(), view=None, rows=""):
        """more: {fixture: (the cases that it is made for, {case it contains: at}, lines)}; view: that of S; rows: more of expect.tsv."""
        self.root, self.folder, self.catalog = root, root / "images/t", root / "catalog/t"
        self.folder.mkdir(parents=True)
        (self.catalog / "designs").mkdir(parents=True)
        put(self.catalog / "cases.jsonl", "".join(json.dumps({"id": f"T-VAL-{x}", "expected": {"result": "reads-as-valid", "basis": "defined"}}) + "\n" for x in RECORDS))
        put(self.catalog / "expect.tsv", OLD + rows)
        made = ["T-VAL-A-001", "T-VAL-A-002"]
        self.path = self.disk(S, made, {"T-VAL-A-001": C, "T-VAL-A-002": "volume"}, view or LINES)
        for slug, x in dict(more).items():
            self.disk(slug, *x)

    def disk(self, slug, made, held, lines):
        write = ["python3", "content.py", "write", f"$MOUNT{C}/g", "--seed", "s", "--identity", f"{C}/g", "--size", "5000", "--stream", "2"]
        put(self.folder / f"{slug}.build.json", {"log": [{"cases_introduced": made}, {"kind": "run", "on": "build-vm", "argv": write, "exit": 0}]})

        def listed(name, text, **more):
            put(self.folder / name, text)
            return {"file": name, "bytes": len(text.encode()), "sha256": sha(text.encode()), **more}
        path = self.folder / f"{slug}.manifest.json"
        tally = {"cases": {c: {"at": at} for c, at in held.items()}, "images": []}
        put(path, {"$schema": "../../schemas/fixture-manifest-7.schema.json", "fixture": slug, "catalog": "t",
                        "images": [{"file": f"{slug}-img0.vhdx", "role": "image", "container": "vhdx", "bytes": 1, "sha256": "0" * 64}],
                        "views": [listed(f"{slug}.view.jsonl", "".join(json.dumps(x) + "\n" for x in lines), driver="linux")],
                        "dumps": [], "tally": [listed(f"{slug}.tally.json", json.dumps(tally, indent=1))], "dependencies": [{"name": "linux", "version": "7", "role": "driver"}]})
        put(path, expect.dumped(expect.of_fixture(path, expect.open_catalog(self.catalog))[0]))
        return path

    def block(self, slug=S):
        return json.loads((self.folder / f"{slug}.manifest.json").read_text(encoding="utf-8"))["expect"]

    def stale(self):
        """The fixtures whose block is not what the sources give."""
        catalog = expect.open_catalog(self.catalog)
        return [p.name for p in sorted(self.folder.glob("*.manifest.json")) if expect.of_fixture(p, catalog)[0] != json.loads(p.read_text(encoding="utf-8"))]

    def run(self, *rows, case="T-VAL-A-001", write=False, others=(), **more):
        """(exit code, {(fixture, key): value}, the entry of the case, the report) after this answer. others: [(case, row, ...)], more answers."""
        answer = lambda rows: {"outcome": "one", "basis": "written", "answer": "", "rows": [{"fixture": f, "key": k, "value": v} for f, k, v in rows],  # noqa: E731
                               "decided_by": "a.c:1:\tsays\nso", "objection": "", "sure": "high", "disk_ok": True}
        put(self.root / "answers.jsonl", "".join(json.dumps({"format": "t", "case": c, "answer": a}) + "\n" for c, a in
                                                 [(case, {**answer(rows), **more}), *((c, answer(xs)) for c, *xs in others)]))
        done = subprocess.run([sys.executable, str(COMMON / "apply-answers.py"), "t", str(self.root / "answers.jsonl"), "--root", str(self.root), *["--write"] * write],
                              capture_output=True, encoding="utf-8")
        rows = {(r["fixture"], r["key"]): r["value"] for r in expect.table(self.catalog / "expect.tsv") if r["case"] == case}
        entries = {e["id"]: e for e in json.loads(self.path.read_text(encoding="utf-8"))["expect"]["cases"]}
        return done.returncode, rows, entries[case], done.stdout + done.stderr


def written(*rows, **more):
    with tempfile.TemporaryDirectory(prefix="corpus-apply-") as tmp:
        return Repo(Path(tmp)).run(*rows, write=True, **more)


def right(*objects, **more):
    """The `right` row that these corrections give."""
    code, rows, _, out = written(("*", "right", list(objects)), **more)
    return json.loads(rows[("*", "right")]) if ("*", "right") in rows else (code, "Refused" in out)


with tempfile.TemporaryDirectory(prefix="corpus-apply-") as tmp:
    r = Repo(Path(tmp))
    state = lambda: ((r.catalog / "expect.tsv").read_bytes(), r.path.read_bytes())  # noqa: E731
    before = state()
    ROW = ("*", "right", [{"path": f"{C}/f", "field": "size", "value": 4}])
    equal("a dry run changes nothing", (r.run(ROW)[0], state()), (0, before))
    code, rows, entry, out = r.run(ROW, write=True)
    equal("the older basis goes, the other rows stay", (code, rows[("*", "basis")], rows[("*", "form")]), (0, "written", "kept"))
    equal("the block has it", r.block()["right"], [{"case": "T-VAL-A-001", **ROW[2][0]}])
    text = (r.catalog / "expect.tsv").read_text(encoding="utf-8")
    equal("a comment and another case's row stay, `why` is one line", ("# by hand\n" in text, "T-VAL-A-002\tform\tother" in text, "\ta.c:1: says so\n" in text), (True, True, True))
    first = state()
    r.run(ROW, write=True)
    equal("a second run changes nothing", state(), first)
    equal("an open case gets no row", (r.run(outcome="open", write=True)[0], state()), (0, first))

code, rows, entry, out = written(not_compared=[{"path": f"{C}/f", "field": "mtime"}])
equal("not compared: a row of its own, and no other answer", (code, json.loads(rows[("*", "not_compared")]), "lenient" in entry), (0, [{"path": f"{C}/f", "field": "mtime"}], False))
equal("not compared: any name", json.loads(written(not_compared=[{"path": f"{C}/f", "field": "name"}])[1][("*", "not_compared")]), [{"path": f"{C}/f", "field": "name"}])
equal("not compared: whether it fails is refused", written(not_compared=[{"path": f"{C}/f", "field": "errors"}])[0], 1)
with tempfile.TemporaryDirectory(prefix="corpus-apply-") as tmp:
    r = Repo(Path(tmp))
    put(r.catalog / "not-compared.tsv", "field\twhere\twhy\nsize\tobject\tx\n")
    rows = r.run(("*", "right", [{"path": f"{C}/f", "field": "size", "value": 3}]), write=True)[1]
    equal("a case about a field that the format leaves out: the listing's own value is kept", json.loads(rows[("*", "right")]), [{"path": f"{C}/f", "field": "size", "value": 3}])
changes = [{"path": f"{C}/f", "field": "size", "value": 4}, {"path": f"{C}/f", "field": "mode_octal", "value": "0100644"}]
code, rows, entry, out = written(("*", "result", "error-on-access"), ("*", "paths", [f"{C}/f"]), ("*", "lenient", changes))
equal("a lenient answer: what the listing says already is left out", (code, entry["result"], entry["paths"], entry["lenient"]), (0, "error-on-access", [f"{C}/f"], changes[:1]))
code, rows, entry, out = written(("*", "right", changes[:1]), ("*", "result", "error-on-access"), ("*", "paths", [f"{C}/f"]), ("*", "lenient", [{**changes[0], "value": 3}]))
equal("a lenient answer that is Linux's, where `right` has another", (code, entry["lenient"]), (0, [{**changes[0], "value": 3}]))
code, rows, entry, out = written(("*", "result", "refuses"), ("*", "lenient", []))
equal("a lenient answer that is the listing", (code, entry["lenient"], rows[("*", "lenient")]), (0, [], "[]"))
MARK = {"path": f"{C}/f", "optional": True}
code, rows, entry, out = written(("*", "result", "refuses"), ("*", "lenient", [MARK, changes[0]]))
equal("an object that may be missing, with a value", (code, entry["lenient"]), (0, [MARK, changes[0]]))
equal("an object that may be missing and is not there: refused", [written(("*", "result", "refuses"), ("*", "lenient", x))[0] for x in ([{**MARK, "path": f"{C}/none"}], [MARK, {"path": f"{C}/f", "absent": True}])], [1, 1])
code, rows, entry, out = written(("*", "lenient", [{"path": f"{C}/f"}]))
equal("a change without a value: refused, and nothing is written", (code, rows[("*", "basis")], "lenient" in entry), (1, "single", False))
for word, want in (("maybe", 1), ("ok", 0)):
    equal(f"open {word} for a disk that opens and has entries", written(("*", "open", word))[0], want)

f = {"path": f"{C}/f"}
equal("what the listing says already is left out", right({**f, "field": "size", "value": 3}, {**f, "field": "mtime", "value": None}), [{**f, "field": "mtime", "value": None}])
equal("two values for one field: refused", right({**f, "field": "size", "value": 5}, {**f, "field": "size", "value": 4}), (1, True))
equal("a null that has to be filled in is not written", right({**f, "field": "mtime", "value": None}, script="It has to be filled in by the script."), (1, True))
equal("a line without a value: refused", right({"path": f"{C}/n", "line": {}}), (1, True))
n = {"path": f"{C}/n"}
made = right({**n, "line": {**n, "type": "file", "size": 0, "errors": None}})
equal("a line has no path of its own", isinstance(made, list) and "path" not in made[0]["line"], True)
equal("a mode without its leading 0", right({**f, "field": "mode_octal", "value": "100755"})[0]["value"], "0100755")
g = {"path": f"{C}/g", "field": "content", "value": None}
data = content.stream("s", f"{C}/g", 0, 5000, 2)
equal("a content that the build log makes certain", right(g, script=f"Compute it: identity {C}/g, all 5000 bytes")[0]["value"], {"sha256": sha(bytes(data)), "holes": []})
equal("one that nothing makes certain is not made up", right({**f, "field": "content", "value": None}, script="Compute it."), (1, True))
equal("a null that stands for a value is not written", right({**f, "field": "mtime", "value": None}, script="The null is a placeholder."), (1, True))
equal("a null hash inside xattrs, where the listing has none: left out", right({**f, "field": "xattrs", "value": {"user.a": {"bytes": 2, "sha256": None}}}), (0, False))
# ---- the findings of the review: one disk's answer and the other disks, cases and listings
B, D = "t-1k-b", "/cases/T-VAL-B-001"
size = lambda v, path=f["path"]: {"path": path, "field": "size", "value": v}  # noqa: E731
HOLDS = {B: (["T-VAL-B-001"], {"T-VAL-B-001": D, "T-VAL-A-001": D}, [*LINES, line(D, "dir"), line(f"{D}/f")])}   # contains T-VAL-A-001, at another place


def repo(name, *rows, disks=(), view=None, table="", **more):
    """(the repository after the answer, exit code, rows, report); every block has to be what the sources give."""
    tmp = tempfile.TemporaryDirectory(prefix="corpus-apply-")
    KEPT.append(tmp)
    r = Repo(Path(tmp.name), disks, view, table)
    code, rows, _, out = r.run(*rows, write=True, **more)
    equal(f"{name}: the blocks are what the sources give", r.stale(), [])
    return r, code, rows, out


KEPT = []
own = lambda block: [{k: v for k, v in x.items() if k != "case"} for x in block.get("right", [])]  # noqa: E731

r, code, rows, out = repo("1", ("*", "right", [size(4), {"path": C, "field": "mode_octal", "value": "0040700"}]), disks=HOLDS)
equal("1: a * correction is for the disk made for the case", (code, len(own(r.block())), own(r.block(B))), (0, 2, []))
equal("1: the disk that contains it and shows the same is reported", (f"T-VAL-A-001: size 3: {B} {f['path']}" in out, f"{B} {D}" in out), (True, True))
other = {B: (*HOLDS[B][:2], [x if x.get("path") != f["path"] else {**x, "size": 9} for x in HOLDS[B][2]])}
equal("1: one that shows something else is not", f"T-VAL-A-001: size 3: {B}" in repo("1, other", ("*", "right", [size(4)]), disks=other)[3], False)
r, code, rows, out = repo("1, two cases", ("*", "right", [size(4)]), others=[("T-VAL-A-002", (S, "right", [size(5)]))])
equal("1: two cases that correct one field differently are both refused", (code, "refused 2" in out, own(r.block())), (1, True, []))
r, code, rows, out = repo("1, two that agree", ("*", "right", [size(4)]), others=[("T-VAL-A-002", (S, "right", [size(4)]))])
equal("1: two that agree are not", (code, own(r.block())), (0, [size(4)] * 2))

r, code, rows, out = repo("6", (S, "right", [size(4)]), disks=HOLDS)
equal("6: a row for the made disk reaches no other", (code, own(r.block()), own(r.block(B))), (0, [size(4)], []))
NONE, lines = [{"fixture": S, "volume": {"state": "refused"}}], [{**f, "line": {"type": "dir", "size": 0}}, {"path": "volume", "field": "label", "value": "R"}]
r, code, rows, out = repo("8", ("*", "right", lines), view=NONE)
equal("8: corrections of a refused volume are left out, and listed", (code, own(r.block()), f"T-VAL-A-001: {S} {f['path']}" in out, f"{S} volume label" in out), (0, [], True, True))
r, code, rows, out = repo("8, lenient", ("*", "right", lines), ("*", "lenient", []), view=NONE, disks={B: (["T-VAL-B-001"], {"T-VAL-B-001": "/"}, LINES)})
equal("8: where a reader may open it, they stay", (code, own(r.block()), "left out" in out), (0, lines, False))

shut = {B: (["T-VAL-B-001", "T-VAL-B-002"], {"T-VAL-B-001": "volume", "T-VAL-B-002": "volume", "T-VAL-A-001": C}, NONE)}
r, code, rows, out = repo("5", ("*", "right", [size(4)]), disks=shut, others=[("T-VAL-B-001", (B, "open", "unlisted"), (B, "result", "reads-as-valid"))])
equal("5: an answer that contradicts an entry without one is refused, and not those of cases that the disk only contains", (code, "refused 1" in out, own(r.block())), (1, True, [size(4)]))

PAIR, g = [*LINES, line(f"{C}/f", size=8)], {"path": f"{C}/f"}
equal("nth: two lines and a correction without it are refused", (lambda x: (x[1], "two lines with one path" in x[3]))(repo("nth, without", ("*", "right", [size(4)]), view=PAIR)), (1, True))
r, code, rows, out = repo("nth", ("*", "right", [{**size(4), "nth": 2}, {**g, "nth": 1, "line": {"type": "file", "size": 6}}, {**g, "nth": 3, "line": {"type": "file", "size": 9}}]),
                          view=PAIR)
right = {x["nth"]: x for x in own(r.block())}
equal("nth: a value, a line that is there, and one more", (code, right[2], right[1].get("value"), right[3]["line"]["size"]), (0, {**size(4), "nth": 2}, 6, 9))
r, code, rows, out = repo("nth, one goes", ("*", "right", [{**g, "absent": True, "nth": 2}]), view=PAIR)
equal("nth: one goes", (code, own(r.block())), (0, [{**g, "absent": True, "nth": 2}]))
equal("nth: a field of a line that is not there is refused", repo("nth, beyond", ("*", "right", [{**size(4), "nth": 3}]), view=PAIR)[1], 1)

for tmp in KEPT:
    tmp.cleanup()
print(f"test_apply_answers: {checks} checks, {failures} failures")
sys.exit(1 if failures else 0)
