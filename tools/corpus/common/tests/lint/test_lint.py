#!/usr/bin/env python3
"""Tests for lint-catalog.py: the made-up catalog in good/ passes; each change below must give exactly the rules beside it.
Each test builds a throw-away repository: good/catalog/ becomes catalog/t/, good/images/ images/t/ and good/lists/ .corpus-work/t/lists/ (the
lists are not kept under a .corpus-work folder, which .gitignore leaves out).
Run: python tools/corpus/common/tests/lint/test_lint.py   (stdlib only; exit 1 on a failed expectation)"""
import json, os, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = HERE.parent.parent / "lint-catalog.py"
GOOD = HERE / "good"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
IMAGES = "--images"      # in a list of flags: replaced by --images and the folder
failures = []


def make_repo(tmp, lists=True):
    """catalog/t of a new repository under tmp, with the lists in .corpus-work/t/lists unless lists is False"""
    repo = Path(tmp) / "r"
    shutil.copytree(GOOD / "catalog", repo / "catalog" / "t")
    shutil.copytree(GOOD / "images", repo / "images" / "t")
    if lists:
        shutil.copytree(GOOD / "lists", repo / ".corpus-work" / "t" / "lists")
    return repo / "catalog" / "t"


def call(*args):
    return subprocess.run([sys.executable, "-I", str(TOOL), *map(str, args)], capture_output=True, text=True, creationflags=NO_WINDOW)


def run(path, *flags):
    flags = [x for f in flags for x in ([f, path.parents[2] / "images" / "t"] if f == IMAGES else [f])]
    p = call(path, "--verbose", *flags)
    rules = sorted({line.rsplit("[", 1)[1].rstrip("]") for line in p.stdout.splitlines() if line.endswith("]")})
    return p.returncode, rules, p.stdout + p.stderr


def expect(name, got, rules):
    if got[1] != sorted(rules) or (got[0] == 0) != (not rules) or "Traceback" in got[2]:
        failures.append(name)
        print(f"FAIL {name}: expected {rules}, got {got[1]} (exit {got[0]})\n{got[2]}")


def load(path):
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines()]


def save(path, recs):
    path.write_text("".join((r if isinstance(r, str) else json.dumps(r)) + "\n" for r in recs), encoding="utf-8")


# ---- changes of a file: a function on the folder
def rec(rid, file="cases.jsonl", **kw):
    """sets fields of a record, dotted with __ (`expected__fails`); None deletes"""
    def f(folder):
        recs = load(folder / file)
        r = next(r for r in recs if r["id"] == rid)
        for k, v in kw.items():
            *way, last = k.split("__")
            at = r
            for part in way:
                at = at[int(part)] if part.isdigit() else at[part]
            if v is None:
                del at[last]
            else:
                at[last] = v
        save(folder / file, recs)
    return f


def recs(fn, file="cases.jsonl"):
    return lambda folder: save(folder / file, fn(load(folder / file)))


def text(file, old, new):
    def f(folder):
        t = (folder / file).read_text(encoding="utf-8")
        assert old in t, (file, old)
        (folder / file).write_text(t.replace(old, new), encoding="utf-8")
    return f


def line(file, *cells):
    def f(folder):
        with (folder / file).open("a", encoding="utf-8", newline="\n") as out:
            out.write("\t".join(cells) + "\n")
    return f


def without(file, *words):
    """drops the lines that hold one of the words"""
    def f(folder):
        t = (folder / file).read_text(encoding="utf-8").splitlines(True)
        (folder / file).write_text("".join(l for l in t if not any(w in l for w in words)), encoding="utf-8")
    return f


def manifest(slug, *ids, name=None):
    """writes the manifest of a fixture with these cases, and takes away that of `name`"""
    def f(folder):
        images = folder.parents[1] / "images" / "t"
        if name:
            (images / f"{name}.manifest.json").unlink()
        if ids or not name:
            (images / f"{slug}.manifest.json").write_text(json.dumps({"fixture": slug, "images": [], "expect": {"open": "ok", "cases": [{"id": i} for i in ids]}}))
    return f


def entry(slug, rid, **kw):
    """sets keys of the case's entry in a fixture's manifest; None deletes"""
    def f(folder):
        path = folder.parents[1] / "images" / "t" / f"{slug}.manifest.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        e = next(c for c in data["expect"]["cases"] if c["id"] == rid)
        for key, v in kw.items():
            e.pop(key, None) if v is None else e.__setitem__(key, v)
        path.write_text(json.dumps(data), encoding="utf-8")
    return f


def expect_rows(*rows):
    """writes catalog/t/expect.tsv with these rows (fixture, case, key, value)"""
    return lambda folder: (folder / "expect.tsv").write_text("fixture\tcase\tkey\tvalue\twhy\n" + "".join("\t".join([*r, "because"]) + "\n" for r in rows), encoding="utf-8")


def copy(rid, new, **kw):
    """a second record, sorted in, that differs from rid in its name, its sentence and kw"""
    def f(folder):
        all_ = load(folder / "cases.jsonl")
        r = json.loads(json.dumps(next(r for r in all_ if r["id"] == rid)))
        r.update({"id": new, "class": new.split("-")[1], "area": new.split("-")[2], "mistake": f"A reader of {new} gets it wrong, and its user sees that"}, **kw)
        save(folder / "cases.jsonl", sorted(all_ + [r], key=lambda r: r["id"]))
        for g in ("image", "readers"):
            line("gaps.tsv", new, g, "")(folder)
    return f


def both(*fns):
    return lambda folder: [f(folder) for f in fns]


LOOP = {"structure": "Block  chain", "kind": "loop"}
D1, D2, F1, DMG, ESC, SEEN, PAST = ("T-VAL-DIR-001", "T-VAL-DIR-002", "T-VAL-FILE-001", "T-DMG-DIR-003", "T-GRD-DIR-004", "T-GRD-DIR-006", "T-GRD-DIR-007")
WRITER = {"by": "writer", "writer": "mkt", "options": [], "era": "latest", "how": "x"}
C, V, M = "cases.jsonl", "variation.tsv", "map.tsv"

TOOL_ALONE = text("readers.tsv", "T-VAL-DIR-001\tt-val-basics\tlinux\t6.12\tsystem", "T-VAL-DIR-001\tt-val-basics\tlinux\t6.12\ttool")
EDITED = lambda folder: rec(D1, build=[{**b, "base": "fresh image"} for r in load(folder / "cases.jsonl") if r["id"] == DMG for b in r["build"]])(folder)  # noqa: E731


# (file, change, flags, expected rules)
CASES = [
    # the record: fields and words
    (C, rec(D1, status="proven"), [], ["field-unknown"]),
    (C, rec(D1, confidence="sourced"), [], ["field-unknown"]),
    (C, rec(D1, interacts_with=[D2]), [], ["field-unknown"]),
    (C, rec(D1, **{"class": "GRD"}), [], ["field-missing", "id"]),
    (C, rec(D1, area="FILE"), [], ["id"]),
    (C, rec(D1, scenario="A directory that may be empty"), [], ["hedge"]),
    (C, rec(D1, scenario="Name `may` is quoted"), [], []),
    (C, rec(D1, scenario="two\nlines"), [], ["field-type"]),
    (C, rec(D1, mistake="A reader that ignores the flag: nothing differs on this image."), [], ["no-mistake"]),
    (C, rec(D1, mistake="Needs none of them; a reader reads it the same."), [], ["no-mistake"]),
    (C, rec(D1, mistake="A reader that ignores it gives no wrong result"), [], ["no-mistake"]),
    (C, rec(D1, mistake="Steps by zero and reads the same session for ever: a hang."), [], []),
    (C, rec(D1, mistake="Refuses the volume; refusing is no mistake, listing 'nothing differs' is quoted"), [], []),
    (C, rec(D1, mistake="two\nlines"), [], ["field-type"]),
    (C, rec(D1, notes=1), [], ["field-type"]),
    (C, rec(D1, old=["DIR-001"]), [], []),
    (C, rec(D1, old=["T-INV-DIR-001#2"]), [], []),
    (C, rec(D1, old=["-014"]), [], ["field-type"]),
    (C, rec(D1, pointers=[""]), [], ["field-type"]),
    (C, rec(D1, open=[{"question": "q", "kind": "user", "unit": "u1"}]), [], []),
    (C, rec(D1, open=[{"question": "q", "kind": "user", "unit": "u1"}]), ["--done"], ["open-entry"]),
    (C, rec(D1, open=[{"question": "q", "kind": "maybe"}]), [], ["open"]),
    (C, recs(lambda r: r + [r[0]]), [], ["id-dup", "sort"]),
    (C, recs(lambda r: [r[1], r[0]] + r[2:]), [], ["sort"]),
    (C, recs(lambda r: r + ["not json", "[1, 2]"]), [], ["json"]),
    # check 1: names and numbers
    (C, rec(D1, id="T-INV-DIR-001"), [], ["id", "link-missing"]),
    (C, copy(D2, "T-VAL-INV-001"), [], ["id"]),
    (C, copy(D2, "T-VAL-ZIP-001"), [], ["area"]),
    (C, copy(D2, "T-VAL-DIR-009"), [], []),
    (C, copy(D2, "T-VAL-DIR-007"), [], ["number"]),            # the number of T-GRD-DIR-007
    (C, copy(D2, "T-VAL-DIR-008"), [], ["number"]),            # that of the removed T-GRD-DIR-008
    (C, both(copy(D2, "T-VAL-DIR-008"), text("candidates.tsv", "T-GRD-DIR-008\tT-GRD-DIR-004", "T-GRD-DIR-008\tT-VAL-DIR-008")), [], []),  # a class change keeps its number
    (C, both(copy(D2, "T-VAL-DIR-008"), text("candidates.tsv", "removed\tGRD\tA name holds", "wanted\tVAL\tA name holds"),
             text("candidates.tsv", "T-GRD-DIR-008\tT-GRD-DIR-004", "T-VAL-DIR-008\tT-VAL-DIR-008")), [], []),   # taken back, and written again
    # required fields, and gaps.tsv
    (C, rec(D1, mistake=None), [], ["field-missing"]),
    (C, rec(D1, mistake=" "), [], ["field-missing"]),
    (C, rec(D1, pointers=[]), [], ["field-missing"]),
    (C, rec(D1, build=[]), [], ["field-missing"]),
    (C, rec(D1, expected__basis=None), [], ["field-missing"]),
    (C, both(rec(D1, expected__basis=None), line("gaps.tsv", D1, "expected.basis", "one program")), [], []),
    (C, both(rec(D1, expected=None), line("gaps.tsv", D1, "expected", "")), [], []),
    (C, both(rec(D1, expected__basis=None), line("gaps.tsv", D1, "expected.basis", "")), ["--done"], ["gap-open"]),
    (C, both(rec(D1, expected__basis=None), line("gaps.tsv", D2, "expected.basis", "")), [], ["field-missing", "gap-stale"]),
    (C, line("gaps.tsv", D1, "expected.basis", ""), [], ["gap-stale"]),
    (C, line("gaps.tsv", D1, "colour", ""), [], ["gap-stale"]),
    (C, line("gaps.tsv", "T-VAL-DIR-099", "mistake", ""), [], ["link-missing"]),
    (C, both(rec(D1, mistake=None), line("gaps.tsv", D1, "mistake", ""), line("gaps.tsv", D1, "mistake", "")), [], ["id-dup"]),
    (C, rec(DMG, expected__fails=None), [], ["field-missing"]),
    (C, rec(DMG, expected__still_reads=None), [], ["field-missing"]),
    (C, both(rec(DMG, expected__still_reads=None), line("gaps.tsv", DMG, "expected.still_reads", "")), [], []),
    (C, rec("T-VAL-FILE-001", build__0__how=None), [], ["field-missing"]),
    (C, both(rec("T-VAL-FILE-001", build__0__how=None), line("gaps.tsv", F1, "build.how", "")), [], []),
    # check 2: one sentence, one case
    (C, rec(D1, mistake="A program that unpacks the FOLDER writes a file, beside its target folder and its user has a file where none was asked for"),
     [], ["same-mistake"]),
    # check 3: damage
    (C, rec(DMG, cause=None), [], ["field-missing"]),
    (C, rec(DMG, cause__written=None), [], ["field-missing"]),
    (C, rec(DMG, cause__not_written=None), [], ["field-missing"]),
    (C, rec(DMG, cause__kind="f"), [], ["vocab"]),
    (C, rec(DMG, cause__kind="b"), [], ["cause"]),
    (C, rec(DMG, cause__key="never-heard"), [], ["cause"]),
    (C, rec(DMG, cause__who="x"), [], ["field-unknown"]),
    (C, rec(DMG, cause__reference="mkt 1.2"), [], ["field-class"]),
    (C, lambda folder: (folder / "causes.md").unlink(), [], ["cause"]),
    (C, rec("T-DMG-FILE-002", cause__reference=None), [], ["field-missing"]),
    (C, rec(DMG, build__0__checksum="recompute"), [], []),            # not_written names the checksum
    (C, rec(DMG, build__0__checksum="recompute", cause__not_written="the old entry"), [], ["checksum"]),
    (C, rec("T-DMG-FILE-002", cause__not_written="the high bits"), [], []),
    (C, rec(D1, cause={"kind": "a"}), [], ["field-class"]),
    # check 4: guards
    (C, rec(PAST, guard=None), [], ["field-missing"]),
    (C, rec(PAST, guard__kind="deep"), [], ["vocab"]),
    (C, rec(PAST, guard__bound=None), [], ["field-missing"]),
    (C, rec(PAST, guard__bound="disk"), [], ["vocab"]),
    (C, rec(ESC, guard__bound="volume"), [], ["field-class"]),
    (C, rec(SEEN, guard__reader=None), [], ["field-missing"]),
    (C, rec(SEEN, guard__reader="7-Zip"), [], ["guard"]),
    (C, rec(ESC, guard__reader="7-Zip 24"), [], ["field-class"]),
    (C, rec(PAST, guard__structure="some entry"), [], ["locator"]),
    (C, rec(PAST, build__0__checksum="leave-stale"), [], ["checksum"]),
    (C, copy("T-GRD-FILE-003", "T-GRD-FILE-005", guard=LOOP), [], ["limit"]),
    (C, copy("T-GRD-FILE-004", "T-GRD-FILE-005", guard={"structure": "BLOCK CHAIN", "kind": "outside", "bound": "volume"}), [], ["limit"]),
    (C, copy("T-GRD-FILE-004", "T-GRD-FILE-005", guard={"structure": "block chain", "kind": "outside", "bound": "wrap"}), [], []),
    (C, copy(PAST, "T-GRD-DIR-009", guard={"structure": "directory block", "kind": "past", "bound": "container"}), [], []),
    (C, copy(ESC, "T-GRD-DIR-009", guard={"structure": "superblock", "kind": "escape"}), [], ["limit"]),
    (C, copy(SEEN, "T-GRD-DIR-009", guard={"structure": "directory entry", "kind": "seen", "reader": "other 1.0"}), [], ["limit"]),
    (C, copy(SEEN, "T-GRD-DIR-009", guard={"structure": "directory block", "kind": "seen", "reader": "other 1.0"}), [], []),
    # check 5: checks
    (C, rec("T-CHK-SB-002", check=None), [], ["field-missing"]),
    (C, rec("T-CHK-SB-002", check__of=None), [], ["field-missing"]),
    (C, rec("T-CHK-SB-001", check__of=None), [], []),
    (C, rec("T-CHK-SB-002", check__kind="odd"), [], ["vocab"]),
    (C, rec("T-CHK-DIR-005", expected__lenient_answer=None), [], ["field-missing"]),
    (C, copy("T-CHK-SB-001", "T-CHK-SB-009", check={"kind": "magic", "of": "Superblock"}), [], ["limit"]),
    (C, copy("T-CHK-SB-001", "T-CHK-SB-009", check={"kind": "magic", "of": "second superblock"}), [], []),  # one magic per structure (NOTE-11h 3)
    (C, copy("T-CHK-SB-002", "T-CHK-SB-009", check={"kind": "unknown", "of": "Superblock"}), [], ["limit"]),
    (C, copy("T-CHK-SB-002", "T-CHK-SB-009", check={"kind": "unknown", "of": "directory block"}), [], []),
    (C, copy("T-CHK-DIR-005", "T-CHK-DIR-009", check={"kind": "checksum", "of": "directory block"}), [], ["limit"]),
    # check 6 and 7: readers.tsv
    (C, without("readers.tsv", "t-grd-dir-007\t7-zip"), [], ["readers"]),
    (C, both(without("readers.tsv", "t-grd-dir-007\t7-zip"), line("gaps.tsv", PAST, "readers", "")), [], []),
    (C, both(without("readers.tsv", "t-grd-dir-007\t7-zip"), line("gaps.tsv", PAST, "image", "")), [], []),
    (C, line("gaps.tsv", PAST, "readers", ""), [], ["gap-stale"]),
    (C, text("readers.tsv", "t-grd-dir-007\t7-zip\t24.08\ttool", "t-grd-dir-007\t7-zip\t24.08\tunder-test"), [], ["readers"]),
    (C, text("readers.tsv", "t-grd-dir-007\t7-zip\t24.08\ttool", "t-grd-dir-007\tlinux\t5.4\ttool"), [], ["readers"]),     # one program twice
    (C, text("readers.tsv", "t-chk-dir-005\tlinux\t6.12\tsystem\treader", "t-chk-dir-005\tlinux\t6.12\tsystem\tchecker"), [], ["readers"]),
    (C, text("readers.tsv", "directory block 9: checksum is wrong", ""), [], ["readers"]),                             # a checker that says nothing
    # a valid form that a writer makes: one outside reader of either kind; one that no writer makes: two, or a system where the basis is no agreement
    (C, TOOL_ALONE, [], []),
    (C, text("readers.tsv", "T-VAL-DIR-001\tt-val-basics\tlinux\t6.12\tsystem", "T-VAL-DIR-001\tt-val-basics\tlinux\t6.12\tours"), [], ["readers"]),
    (C, both(EDITED, TOOL_ALONE), [], ["readers"]),
    (C, EDITED, [], []),
    (C, both(EDITED, rec(D1, expected__basis="agreed")), [], ["readers"]),
    (C, text("readers.tsv", "system\treader\treads-as-valid", "system\treader\trefuses"), [], ["readers"]),
    (C, text("readers.tsv", "system\treader\treads-as-valid", "system\treader\twarn-continue"), [], []),
    # check 6 and 8: the images
    (C, manifest("", name="t-grd-dir-007"), [IMAGES], ["image"]),
    (C, manifest("", name="t-grd-dir-007"), [], []),
    (C, both(manifest("", name="t-grd-dir-007"), line("gaps.tsv", PAST, "image", "")), [IMAGES], []),
    (C, line("gaps.tsv", PAST, "image", ""), [IMAGES], ["gap-stale"]),
    (C, both(line("gaps.tsv", PAST, "image", ""), without("readers.tsv", "t-grd-dir-007\t7-zip")), [IMAGES], ["gap-stale"]),
    (C, manifest("t-odd", PAST, name="t-grd-dir-007"), [IMAGES], ["slug"]),
    (C, manifest("t-grd-dir-007-b1", PAST), [IMAGES], ["split"]),
    (C, both(manifest("t-grd-dir-007-b1", PAST), line("gaps.tsv", PAST, "split", "")), [IMAGES], []),
    (C, line("gaps.tsv", PAST, "split", ""), [IMAGES], ["gap-stale"]),
    (C, both(manifest("t-grd-dir-007", PAST, ESC), manifest("", name="t-grd-dir-004")), [IMAGES], ["image", "slug"]),   # two broken cases on one disk
    (C, manifest("t-val-nothing"), [IMAGES], ["image"]),
    (C, manifest("t-val-more", D1, "T-VAL-DIR-099"), [IMAGES], ["link-missing"]),
    (C, manifest("t-val-more", D1), [IMAGES], []),
    # one answer in three places (NOTE-12c 1): the record, each manifest's entry, the rows of expect.tsv
    (C, entry("t-chk-dir-005", "T-CHK-DIR-005", result="refuses"), [IMAGES], ["result-differs"]),
    (C, entry("t-chk-dir-005", "T-CHK-DIR-005", result="refuses"), [], []),
    (C, entry("t-chk-dir-005", "T-CHK-DIR-005", basis="written"), [IMAGES], ["basis-differs"]),
    (C, entry("t-chk-dir-005", "T-CHK-DIR-005", basis=None), [IMAGES], []),
    (C, expect_rows(("*", "T-CHK-DIR-005", "result", '"refuses"')), [], ["result-differs"]),
    (C, expect_rows(("t-chk-dir-005", "T-CHK-DIR-005", "basis", "written")), [], ["basis-differs"]),
    (C, expect_rows(("*", "T-CHK-DIR-005", "result", '"error-on-access"'), ("t-chk-dir-005", "T-CHK-DIR-005", "basis", "defined"),
                    ("x", "T-CHK-DIR-005", "result", "-"), ("*", "T-CHK-DIR-005", "paths", '["/d"]')), [IMAGES], []),
    # the answer
    (C, rec(D1, expected__result="mounts"), [], ["readers", "vocab"]),
    (C, rec(D1, expected__basis="single"), [], ["vocab"]),
    (C, rec(D1, expected__checker="no-change"), [], ["field-unknown"]),
    (C, rec(D1, expected__fails="x"), [], ["field-class"]),
    (C, rec(PAST, expected__still_reads="Nothing."), [], ["expected"]),
    (C, rec(PAST, expected__limit={"seconds": 0}), [], ["expected"]),
    (C, rec(PAST, expected__limit={"minutes": 1}), [], ["expected"]),
    (C, rec(PAST, expected__limit={"memory_mb": 512}), [], []),
    # routes and edits
    (C, rec(D1, build=WRITER), [], ["build"]),
    (C, rec(D1, build=[{"by": "magic"}]), [], ["vocab"]),
    (C, rec(D1, build=[dict(WRITER, writer="nobody")]), [], ["writer"]),
    (C, rec(D1, build=[dict(WRITER, era="oldest")]), [], ["build"]),
    (C, rec(D1, build=[dict(WRITER, era="older:nobody v1")]), [], ["writer"]),
    (C, rec(D1, build=[dict(WRITER, options=["-Z"])]), [], ["option-key"]),
    (C, rec(D1, build=[dict(WRITER, also_breaks=[])]), [], ["field-unknown"]),
    (C, rec(D1, build=[{k: v for k, v in WRITER.items() if k != "options"}]), [], ["field-missing"]),
    (C, rec(DMG, build__0__checksum="stale: not recomputed"), [], ["checksum"]),
    (C, rec(DMG, build__0__checksum=None), [], ["field-missing"]),
    (C, rec(DMG, build__0__base="T-NOPE-001"), [], ["link-id"]),
    (C, rec(DMG, build__0__base="T-VAL-DIR-099"), [], ["link-missing"]),
    (C, rec(DMG, build__0__base=DMG), [], ["link-self"]),
    (C, rec(DMG, build__0__edits__0__offset="0x10"), [], ["field-edit-int"]),
    (C, rec(DMG, build__0__edits__0__size=2.5), [], ["field-edit-int"]),
    (C, rec(DMG, build__0__edits__0__size=0), [], ["field-edit-int"]),
    (C, rec(DMG, build__0__edits__0__extra=1), [], ["field-unknown"]),
    (C, rec(DMG, build__0__edits__0__field=""), [], ["field-edit"]),
    (C, rec(DMG, build__0__edits__0__structure="t of group 3"), [], ["locator"]),
    (C, rec(DMG, build__0__edits__0__offset=31), [], ["locator"]),
    # settings, files and the rest
    (C, rec(D1, requires=[{"option": "mkt", "value": "x"}]), [], ["option-key", "requires"]),
    (C, rec(D1, requires=[{"free": "text"}]), [], ["requires"]),
    (C, rec(D1, requires=[{"option": "mkt:-X", "value": "1"}]), [], ["option-key"]),
    (C, rec(D1, requires=[{"case": "T-VAL-DIR-099"}]), [], ["link-missing"]),
    (C, rec(D1, requires=[{"case": "O-VAL-DIR-001"}]), [], ["link-format"]),
    (C, rec(D1, requires=[{"case": "T-R-001"}]), [], ["link-kind"]),
    (C, rec(D1, requires=[{"case": "ref:DIR/xattr"}]), [], []),
    (C, rec(D1, requires=[{"case": "ref:DIR/xattr"}]), ["--done"], ["placeholder"]),
    (C, both(rec(D1, requires=[{"case": "T-VAL-SB-009"}]), text("candidates.tsv", "original driver\t\t", "original driver\t\tT-VAL-SB-009")), [], []),
    (C, both(rec(D1, requires=[{"case": "T-VAL-SB-009"}]), text("candidates.tsv", "original driver\t\t", "original driver\t\tT-VAL-SB-009")),
     ["--done"], ["link-missing"]),
    (C, rec(D1, requires=[{"option": "mkt:-O", "value": "a,b"}]), [], ["requires-token"]),
    (C, rec(D1, requires=[{"mount": "rw"}]), [], ["requires-token"]),
    (C, rec(D1, requires=[{"mount": "ro,noacl"}]), [], ["requires-token"]),
    (C, rec(D1, requires=[{"option": "mkt:MKT_META", "value": "1"}]), [], ["option-key", "requires-token"]),
    (C, rec(D1, requires=[{"option": "mkt:env", "value": "MKT_META=1"}]), [], []),
    (C, rec(D1, requires=[{"option": "mkt.conf:default_mntopts", "value": "acl"}, {"mount": "ro"}]), [], []),
    (C, rec(DMG, requires=[{"case": D1}]), [], ["base-in-requires"]),
    (C, rec(DMG, build__0__requires=[{"case": D1}]), [], ["base-in-requires"]),
    (C, rec(D1, variants=[{"setting": "mkt:-I", "values": []}]), [], ["variants"]),
    (C, rec(D1, variants=[{"setting": "hash signedness", "values": ["a", "b"]}]), [], ["variants"]),
    (C, rec(D1, variants=[{"setting": "mkt:-I", "prose": "x", "values": ["256"]}]), [], ["variants"]),
    (C, rec(D1, variants=[{"setting": "mkt:-I", "values": ["256", "512"]}]), [], []),
    (C, rec(D1, variants=[{"setting": "mkt:-J", "values": ["256", "512"]}]), [], ["option-key"]),
    (C, rec(D1, variants=[{"see": "leaf layout", "values": ["one leaf (this case)", "two leaves (T-VAL-DIR-002)"]}]), [], []),
    (C, rec(D1, variants=[{"prose": "leaf layout", "values": ["one leaf (this case)", "two (T-VAL-DIR-002)"]}]), [], ["variants"]),
    (C, rec(D1, variants=[{"prose": "hash", "values": ["signed", "unsigned (see T-VAL-DIR-002)"]}]), [], []),
    (C, rec(D1, variants=[{"setting": "mkt:-O", "values": ["dir_index", "^dir_index"]}]), [], ["varied-pinned"]),
    (C, rec(D1, variants=[{"setting": "mkt:-O", "values": ["csum", "^csum"]}]), [], []),
    (C, rec(D1, variants=[{"setting": "mkt:-O", "values": ["dir_index", "extent"]}]), [], ["varied-pinned"]),
    (C, rec(D1, variants=[{"setting": "mount", "values": ["noacl", "acl"]}]), [], ["varied-pinned"]),
    (C, rec(D1, variants=[{"setting": "mount", "values": ["data=journal", "data=ordered"]}], requires=[{"mount": "data=writeback"}]), [], ["varied-pinned"]),
    (C, rec(D1, variants=[{"setting": "mount", "values": ["data=journal", "data=ordered"]}]), [], []),
    (C, rec(D1, files=[{"role": "parent", "case": "T-VAL-DIR-099"}]), [], ["link-missing"]),
    (C, rec(D1, files=[{"role": "sidecar"}]), [], ["files"]),
    (C, rec(D1, files=[{"role": "quota-file"}]), [], []),           # a role that rules.md names
    (C, rec(D1, device={"sector_size": "4096"}), [], ["device"]),
    (C, rec(D1, lookup=[{"name": "a"}]), [], ["lookup"]),
    (C, rec(D1, reader_parameters={}), [], ["field-type"]),
    # writer recipes and the ledger
    ("writer-recipes.jsonl", rec("T-R-001", "writer-recipes.jsonl", forms=["T-VAL-DIR-099"]), [], ["link-missing"]),
    ("writer-recipes.jsonl", rec("T-R-001", "writer-recipes.jsonl", writer="nobody"), [], ["writer"]),
    ("writer-recipes.jsonl", rec("T-R-001", "writer-recipes.jsonl", what=None), [], ["field-missing"]),
    ("writer-recipes.jsonl", rec("T-R-001", "writer-recipes.jsonl", status="proven"), [], ["field-unknown"]),
    ("ledger.jsonl", rec("T-V-001", "ledger.jsonl", recorded_as="maybe"), [], ["vocab"]),
    ("ledger.jsonl", rec("T-V-001", "ledger.jsonl", migration="soon"), [], ["vocab"]),
    ("ledger.jsonl", rec("T-V-001", "ledger.jsonl", extra="x"), [], ["field-unknown"]),
    ("ledger.jsonl", rec("T-V-001", "ledger.jsonl", cases=["T-VAL-DIR-099"]), [], ["link-missing"]),
    ("ledger.jsonl", rec("T-V-001", "ledger.jsonl", cases=[D1, D1]), [], ["link-dup"]),
    ("ledger.jsonl", rec("T-V-001", "ledger.jsonl", notes=None), [], ["field-missing"]),
    ("ledger.jsonl", rec("T-V-001", "ledger.jsonl", recorded_as="none"), [], ["ledger"]),
    ("ledger.jsonl", recs(lambda r: r + [dict(r[0], id="T-V-002")], "ledger.jsonl"), [], ["ledger"]),
    ("ledger.jsonl", rec("T-V-001", "ledger.jsonl", cases=[D2]), ["--done"], ["ledger"]),
    # sources.json
    ("sources.json", text("sources.json", '"foreign-creator"', '"foreign"'), [], ["vocab"]),
    ("sources.json", text("sources.json", '"role": "foreign-creator"', '"kind": "foreign-creator"'), [], ["sources"]),
    ("sources.json", text("sources.json", '"writer": "old t driver"', '"writer": "t driver"'), [], ["id-dup"]),
    ("sources.json", text("sources.json", '"era": "v3.0"', '"era": ""'), [], ["field-missing"]),
    ("sources.json", text("sources.json", '"pointer": "tquota:quota.c:1"', '"pointer": ""'), ["--done"], ["field-missing"]),
    ("sources.json", text("sources.json", '"pointer": "tquota:quota.c:1"', '"pointer": ""'), [], []),
    ("sources.json", text("sources.json", '"via": "through the quota library"', '"via": ""'), [], ["sources"]),
    ("sources.json", text("sources.json", '"via": "through the quota library"', '"through": "the quota library"'), [], ["sources"]),
    ("sources.json", text("sources.json", '"git"', '"svn"'), [], ["vocab"]),
    ("sources.json", text("sources.json", '"name": "linux",\n  "class"', '"name": "bsd",\n  "class"'), [], ["sources"]),
    ("sources.json", text("sources.json", '"commit": "abc",', ""), ["--done"], ["sources"]),
    ("sources.json", text("sources.json", '"commit": "abc",', ""), [], []),
    # variation.tsv
    (V, line(V, "directory", "ordering", "sorted", "case", "x", "T-VAL-DIR-099"), [], ["link-missing", "variation"]),
    (V, text(V, "zero entries\tcase\tt driver\tT-VAL-DIR-001", "zero entries\tcase\tt driver\t"), [], ["variation"]),
    (V, text(V, "typical: one block", "one block"), [], ["variation"]),
    (V, text(V, "zero entries", "typical: zero"), [], ["variation"]),
    (V, text(V, "nothing varies here", "not considered"), [], ["variation"]),
    (V, without(V, "ordering"), [], ["variation"]),
    (V, text(V, "\tnesting-depth\t", "\tdepth\t"), [], ["variation", "vocab"]),
    (V, text(V, "zero entries\tcase", "zero entries\tinvariant"), [], ["vocab"]),
    (V, text(V, "zero entries\tcase", "zero entries\tcandidate"), [], ["variation"]),        # the kind says what the ids are
    (V, text(V, "a name twice\tcandidate", "a name twice\tcase"), [], ["variation"]),
    (V, text(V, "two entries <same name>", "no such key"), [], ["link-missing"]),
    (V, text(V, "two entries <same name>", "name length 17"), [], ["link-removed"]),
    (V, line(V, "x", "y"), [], ["tsv-row"]),
    (V, text(V, "members\tdx_countlimit", "members\tother_struct"), ["--done"], ["variation"]),
    (V, text(V, "members\tdx_countlimit", "members\tother_struct"), [], []),
    (V, text(V, "struct anchors\t", "struct anchors\tT-VAL-DIR-001"), [], ["variation"]),
    # map.tsv
    (M, line(M, "enums", "Z|g|1", "T-VAL-DIR-099", ""), [], ["link-missing"]),
    (M, line(M, "enums", "Z|g|1", "two entries <same name>, T-VAL-DIR-001", ""), [], []),
    (M, line(M, "enums", "Z|g|1", "no such key", ""), [], ["link-missing"]),
    (M, line(M, "enums", "Z|g|1", "", ""), ["--done"], ["map"]),
    (M, line(M, "struct-fields-t", "T_BG_X|bg_flags|0x0002", D2, ""), [], ["id-dup"]),
    (M, text(M, "list\tkey", "list\titem"), [], ["tsv-header"]),
    (M, text(M, "message only", ""), [], ["map"]),
    # areas.tsv, names.tsv, readers.tsv, causes.md
    ("areas.tsv", line("areas.tsv", "dir", "", "x"), [], ["area"]),
    ("areas.tsv", line("areas.tsv", "INV", "", "x"), [], ["area"]),
    ("areas.tsv", line("areas.tsv", "DIR", "", "x"), [], ["id-dup"]),
    ("areas.tsv", line("areas.tsv", "LOG", "INDEX", "x"), [], ["area"]),
    ("areas.tsv", line("areas.tsv", "LOG", "", ""), [], ["field-missing"]),
    ("names.tsv", line("names.tsv", "T-DIR-050", "", "T-VAL-DIR-099", "", "", ""), [], ["link-missing"]),
    ("names.tsv", line("names.tsv", "T-DIR-050", "", "T-GRD-DIR-008", "", "", ""), [], []),      # removed later: candidates.tsv has it
    ("names.tsv", line("names.tsv", "T-DIR-050", "", "-", "", "", ""), [], ["names"]),
    ("names.tsv", line("names.tsv", "T-DIR-050", "b0", D1, "", "", ""), [], ["names"]),
    ("names.tsv", line("names.tsv", "DIR", "", D1, "", "", ""), [], ["names"]),
    ("names.tsv", line("names.tsv", "T-DIR-001", "", D1, "t-basics", "", ""), [], ["id-dup"]),
    ("names.tsv", line("names.tsv", "T-DIR-001", "", D2, "t-basics", "", ""), [], []),          # a case split off another: one old, two new
    ("readers.tsv", text("readers.tsv", "T-VAL-DIR-001", "T-VAL-DIR-099"), [], ["link-missing"]),
    ("readers.tsv", text("readers.tsv", "tool\tchecker", "vendor\tchecker"), [], ["vocab"]),
    ("readers.tsv", text("readers.tsv", "fix-no-loss", "reads-as-valid"), [], ["vocab"]),
    ("readers.tsv", text("readers.tsv", "crashes", "unobserved"), [], ["vocab"]),
    ("readers.tsv", text("readers.tsv", "no return\t5", "no return\t"), [], ["readers"]),
    ("readers.tsv", text("readers.tsv", "no return\t5", "no return\tlong"), [], ["readers"]),
    ("readers.tsv", text("readers.tsv", "24.08", ""), [], ["field-missing"]),
    ("causes.md", text("causes.md", "| `image-cut` | c |", "| `image-cut` | x |"), [], ["vocab"]),
    ("causes.md", text("causes.md", "`image-cut`", "`rename-half`"), [], ["id-dup"]),
    ("causes.md", text("causes.md", "| any format |", "| |"), [], ["cause"]),
    ("causes.md", text("causes.md", "| Key | Kind |", "| Name | Letter |"), [], ["cause"]),
    # README.md and rules.md
    ("README.md", text("README.md", "- `SB`: the superblock and its copy.\n", ""), [], ["readme"]),
    ("README.md", text("README.md", "- `SB`", "- `XA`: attributes.\n- `SB`"), [], ["readme"]),
    ("README.md", both(line("areas.tsv", "XA", "", "attributes"), text("README.md", "- `SB`", "- `XA`: attributes.\n- `SB`")), [], []),
    ("README.md", text("README.md", "- `SB`", "- `DIR`: again.\n- `SB`"), [], ["readme"]),
    ("README.md", text("README.md", "## Known gaps", "## Gaps"), [], ["readme"]),
    ("rules.md", text("rules.md", "**Record format:** version 6. ", ""), [], ["rules-version"]),
    ("rules.md", text("rules.md", "version 6. **Changes", "version 5. **Changes"), [], ["rules-version"]),
    ("rules.md", text("rules.md", "version 6. **Changes", "version 7. **Changes"), [], ["rules-version"]),
]


def one(n):
    name, change, flags, rules = CASES[n]
    with tempfile.TemporaryDirectory() as tmp:
        folder = make_repo(tmp)
        change(folder)
        return run(folder / name, *flags)


def main():
    checks = len(CASES)
    with ThreadPoolExecutor(8) as pool:
        for n, got in enumerate(pool.map(one, range(len(CASES)))):
            expect(f"#{n} {CASES[n][0]} {CASES[n][2]}", got, CASES[n][3])

    def that(ok, name, *what):
        nonlocal checks
        checks += 1
        if not ok:
            failures.append(name)
            print("FAIL", name, *what)

    with tempfile.TemporaryDirectory() as tmp:      # the good catalog, as a folder and file by file
        folder = make_repo(tmp)
        p = call(folder, "--done", "--images", folder.parents[1] / "images" / "t", "--verbose")
        that(p.returncode == 0 and "0 problem(s)" in p.stderr and "note:" not in p.stderr, "the good catalog", p.stdout, p.stderr)
        for f in sorted(folder.iterdir()):
            if f.name not in ("candidates.tsv", "gaps.tsv", "keys.tsv", "locators.tsv", "tally-rules.tsv"):
                that(run(f, "--done")[0] == 0, f"good/{f.name}", run(f, "--done"))
        that("images not checked" in run(folder / C, "--done")[2], "--done without --images says so")
        p = call(folder / C, "--near", "0.3")
        that(p.returncode == 0 and "T-GRD-DIR-006\tT-GRD-SB-004\t" in p.stdout and len(p.stdout.splitlines()) < 5, "--near lists alike sentences", p.stdout)
        that(call(folder / C, "--near").stdout == "", "--near: none that are nearly the same")
        that(call(folder / "keys.tsv").returncode == 2 and call(folder / "none.jsonl").returncode == 2, "a file it does not know")
        (folder / "gaps.tsv").write_text("id\twhat\nx\ty\n", encoding="utf-8")
        p = call(folder / C)
        that(p.returncode == 2 and "Traceback" not in p.stderr and "columns are id what" in p.stderr, "a table with other columns", p.stderr)

    with tempfile.TemporaryDirectory() as tmp:      # without the lists the checks that need them are skipped, not failed
        folder = make_repo(tmp, lists=False)
        got = run(folder / V, "--done")
        that(got[0] == 0 and "run the extract scripts first" in got[2], "variation.tsv without lists", got)

    with tempfile.TemporaryDirectory() as tmp:      # a unit's file is counted together with the catalog's, and has a gaps.tsv of its own
        folder = make_repo(tmp)
        unit = Path(tmp) / "unit"
        unit.mkdir()
        old = {r["id"]: r for r in load(folder / C)}
        new = dict(old["T-GRD-FILE-003"], id="T-GRD-FILE-009", mistake="A new sentence", guard={"structure": "superblock", "kind": "loop"})
        flags = ("--kind", "cases", "--catalog", str(folder))
        for name, recs_, gaps, rules in (("a new case, without image or readers", [new], "", []),
                                         ("a guard that the catalog has", [dict(new, guard=LOOP)], "", ["limit"]),
                                         ("a sentence that the catalog has", [dict(new, mistake=old[D1]["mistake"])], "", ["same-mistake"]),
                                         ("a number that the catalog has", [dict(new, id="T-GRD-FILE-001")], "", ["number"]),
                                         ("a new version of a case of the catalog", [dict(old["T-GRD-FILE-003"], notes="x")], "", []),
                                         ("a gap in the unit's own file", [{k: v for k, v in new.items() if k != "pointers"}], "T-GRD-FILE-009\tpointers\t\n", []),
                                         ("a gap without need", [new], "T-GRD-FILE-009\tpointers\t\n", ["gap-stale"])):
            save(unit / "out.jsonl", recs_)
            (unit / "gaps.tsv").write_text("id\tfield\tnote\n" + gaps, encoding="utf-8")
            checks += 1
            expect(f"unit: {name}", run(unit / "out.jsonl", *flags), rules)
        line("gaps.tsv", "T-GRD-FILE-003", "guard", "")(folder)      # the catalog's row goes when the unit is merged
        save(unit / "out.jsonl", [old["T-GRD-FILE-003"]])
        (unit / "gaps.tsv").unlink()
        checks += 1
        expect("unit: fills a gap of the catalog", run(unit / "out.jsonl", *flags), [])

    with tempfile.TemporaryDirectory() as tmp:      # without keys, locators and areas nothing is checked against them
        folder = make_repo(tmp)
        for n in ("keys.tsv", "locators.tsv", "areas.tsv"):
            (folder / n).unlink()
        rec(D1, requires=[{"option": "mkt:-X", "value": "1"}])(folder)
        rec(PAST, guard__structure="some entry", build__0__edits__0__structure="x")(folder)
        checks += 1
        expect("without keys.tsv, locators.tsv and areas.tsv", run(folder / C), [])

    # STRUCT_COLUMN: a format whose struct-field lists name the structure in `item` and the field in `group`
    with tempfile.TemporaryDirectory() as tmp:
        folder = make_repo(tmp)
        anchors = folder.parents[1] / ".corpus-work" / "t" / "lists" / "on-disk" / "struct-fields-t.tsv"
        rows = [l.split("\t") for l in anchors.read_text(encoding="utf-8").splitlines()]
        for r in rows[1:]:
            if ":" in r[2]:
                r[0], r[1] = r[1], "linux:" + r[0].split(".")[1]
        anchors.write_text("\n".join("\t".join(r) for r in rows) + "\n", encoding="utf-8")
        plugin = Path(tmp) / "skills" / "corpus-t" / "scripts" / "plugin.py"
        plugin.parent.mkdir(parents=True)
        os.environ["CORPUS_PLUGINS"] = str(Path(tmp) / "skills")
        try:
            for text_, ok, rules in (("", False, ["variation"]), ('STRUCT_COLUMN = "group"\n', False, ["variation"]),
                                     ('STRUCT_COLUMN = "item"\n', True, []), ('STRUCT_COLUMN = "value"\n', False, [])):
                plugin.write_text(text_, encoding="utf-8")
                code, got, out = run(folder / V, "--done")
                that((code == 0) == ok and got == rules and "Traceback" not in out, f"STRUCT_COLUMN {text_!r}", got, out)
        finally:
            del os.environ["CORPUS_PLUGINS"]

    # default output: no per-problem lines, one summary line, the problems in the report file
    with tempfile.TemporaryDirectory() as tmp:
        folder = make_repo(tmp)
        rec(D1, status="bogus")(folder)
        rep = Path(tmp) / "rep.txt"
        p = call(folder / C, "--report", rep)
        that(p.returncode == 1 and not p.stdout and len(p.stderr.splitlines()) == 1 and rep.is_file() and "field-unknown" in rep.read_text(encoding="utf-8"),
             "default output is one line with a report file", p.stdout, p.stderr)
    # a format with one reader (NOTE-11h 1): the working system with the expected word is enough for a broken case
    os.environ["LINT_ONE_READER"] = "t"
    for name, new, rules in (("one reader: linux with the expected word", "", []),
                             ("one reader: linux with another word", "T-GRD-DIR-007\tt-grd-dir-007\tlinux\t6.12\tsystem\treader\tnot-detected\t\t1\t40\tr1\n", ["readers"])):
        with tempfile.TemporaryDirectory() as tmp:
            cat = make_repo(tmp)
            f = cat / "readers.tsv"
            lines = f.read_text(encoding="utf-8").splitlines(keepends=True)
            at = next(n for n, x in enumerate(lines) if x.startswith("T-GRD-DIR-007\t"))
            keep = "T-GRD-DIR-007\tt-grd-dir-007\tlinux\t6.12\tsystem\treader\terror-on-access\t\t1\t40\tr1\n"
            f.write_text("".join(lines[:at] + [new or keep] + [x for x in lines[at:] if not x.startswith("T-GRD-DIR-007\t")]), encoding="utf-8")
            expect(name, run(cat / "cases.jsonl"), rules)
        checks += 1
    del os.environ["LINT_ONE_READER"]
    print(f"{checks} checks, {len(failures)} failure(s)")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
