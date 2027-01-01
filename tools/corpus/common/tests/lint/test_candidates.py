#!/usr/bin/env python3
"""Tests for candidates.py on copies of the made-up catalog in good/.
Run: python tools/corpus/common/tests/lint/test_candidates.py   (stdlib only; exit 1 on a failed expectation)"""
import json, re, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
COMMON = HERE.parent.parent
sys.path.insert(0, str(COMMON))
import casebook

HEAD = "\t".join(casebook.CANDIDATE_COLUMNS)
failures = checks = 0


def that(ok, name, *what):
    global failures, checks
    checks += 1
    if not ok:
        failures += 1
        print("FAIL", name, *what)


def run(root, *args):
    p = subprocess.run([sys.executable, "-I", str(COMMON / "candidates.py"), "t", *map(str, args), "--repo-root", str(root)], capture_output=True,
                       text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    that("Traceback" not in p.stderr, f"{args}: no traceback", p.stderr)
    return p


def repo(tmp, name):
    shutil.copytree(HERE / "good" / "catalog", Path(tmp) / name / "catalog" / "t")
    return Path(tmp) / name, Path(tmp) / name / "catalog" / "t" / "candidates.tsv"


def rows(path):
    return {r["key"]: r for r in casebook.table(path, casebook.CANDIDATE_COLUMNS)}


def text_of(markdown):
    """the text as a reader sees it: without the escapes"""
    return re.sub(r"\\([\\<*\[\]~&_])", r"\1", markdown)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root, path = repo(tmp, "add")
        new = Path(tmp) / "new"
        good = path.read_text(encoding="utf-8")
        that(run(root, "check").returncode == 0, "the good table passes")

        # add: a table with some columns, one with those of the judges, candidate lines
        new.with_suffix(".tsv").write_text("key\tform\nname length 17\tanother form\nnew one\tA new form\n", encoding="utf-8")
        p = run(root, "add", new.with_suffix(".tsv"))
        r = rows(path)
        that(p.returncode == 0 and "1 added, 1 changed" in p.stderr, "add says what it did", p.stderr)
        that(r["name length 17"]["form"] == "another form" and r["name length 17"]["into"] == "T-GRD-DIR-007", "only the columns of the file change", r)
        that(r["new one"]["state"] == "open" and list(r)[-1] == "new one", "a new key is open and stands last", r["new one"])
        judged = {**dict.fromkeys(casebook.CLASS_COLUMNS, ""), "key": "two entries <same name>", "state": "wanted", "class": "DMG", "form": "f", "mistake": "m",
                  "cause": "a", "sure": "yes"}
        new.with_suffix(".tsv").write_text(casebook.table_text(casebook.CLASS_COLUMNS, [judged, {**judged, "key": "name with a slash", "old": "T-DIR-077"}]), encoding="utf-8")
        that(run(root, "add", new.with_suffix(".tsv")).returncode == 0, "the table of the judges is taken")
        r = rows(path)
        that(r["two entries <same name>"]["class"] == "DMG" and r["two entries <same name>"]["reason"] == "", "an empty cell empties", r)
        that(r["name with a slash"]["old"] == "T-GRD-DIR-008, T-DIR-077" and r["name with a slash"]["into"] == "", "old names are never lost", r["name with a slash"])
        new.with_suffix(".jsonl").write_text("".join(json.dumps(x) + "\n" for x in (
            {"id": "P1-1", "key": "two entries <same name>", "area": "DIR", "kind": "candidate", "scenario": "s", "mistake": "n", "pointers": ["a.c:1 x", "b.c:2"]},
            {"id": "P1-2", "key": "line", "area": "DIR", "kind": "candidate", "scenario": "s2", "mistake": "n2", "pointers": ["a.c:1"]},
            {"id": "P1-3", "area": "DIR", "kind": "recipe", "scenario": "grow"})), encoding="utf-8")
        that(run(root, "add", new.with_suffix(".jsonl")).returncode == 0, "candidate lines are taken")
        r = rows(path)
        that(r["two entries <same name>"]["state"] == "wanted" and r["two entries <same name>"]["form"] == "s", "a line keeps the judgment", r)
        that(r["line"]["state"] == "open" and r["two entries <same name>"]["pointer"] == "a.c:1 x; b.c:2" and "" not in r, "the lines are rows, a recipe is none", r)

        # add writes nothing when something is wrong
        before = path.read_bytes()
        for name, body, code in (("a state", "key\tstate\tform\nx\tmaybe\tf\n", 1), ("a key twice", "key\tform\nx\tf\nx\tg\n", 2),
                                 ("no key", "form\nf\n", 2), ("too many cells", "key\tform\nx\tf\tmore\n", 2)):
            new.with_suffix(".tsv").write_text(body, encoding="utf-8")
            p = run(root, "add", new.with_suffix(".tsv"))
            that(p.returncode == code and path.read_bytes() == before, f"add refuses {name}", p.returncode, p.stderr)
        that(run(root, "add").returncode == 2 and run(root, "check", "x").returncode == 2, "FILE goes with add alone")

        # check: one row that is wrong
        def row(**kw):
            return "\t".join({**dict.fromkeys(casebook.CANDIDATE_COLUMNS, ""), "key": "k", "state": "open", "form": "f", **kw}[c] for c in casebook.CANDIDATE_COLUMNS) + "\n"
        for add_, say in ((row(state="maybe"), "state 'maybe'"), (row(key="T-VAL-DIR-050"), "case name"), (row(key="T-DIR-050"), "case name"), (row(key="a, b"), "comma"),
                          (row(key=""), "the key is empty"), (row(key="Name length 17"), "twice"), (row(form=""), "no form"), (row(**{"class": "XXX"}), "class 'XXX'"),
                          (row(state="wanted", mistake="m"), "without a class"), (row(state="wanted", **{"class": "VAL"}), "without a mistake"),
                          (row(state="cannot-build"), "without a reason"), (row(state="removed"), "without a reason"), (row(old="-014"), "no name in full"),
                          (row(into="T-GRD-DIR-007"), "open with into"), (row(state="removed", reason="r", into="T-VAL-DIR-099"), "no case and no candidate"),
                          (row(state="removed", reason="r", into="k"), "back to itself"),
                          (row(state="wanted", mistake="m", into="k2", **{"class": "VAL"}), "no case name")):
            path.write_text(good + add_, encoding="utf-8")
            p = run(root, "check", "--verbose")
            that(p.returncode == 1 and say in p.stdout and len(p.stdout.splitlines()) == 1, f"check: {say}", p.stdout, p.stderr)
        for add_ in (row(state="removed", reason="r", into="name length 17"), row(state="wanted", mistake="m", into="T-VAL-DIR-050", **{"class": "VAL"}),
                     row(state="removed", reason="r"), row(**{"class": "GRD"})):
            path.write_text(good + add_, encoding="utf-8")
            that(run(root, "check").returncode == 0, "check passes", add_)
        path.write_text(good + row(state="maybe"), encoding="utf-8")
        p = run(root, "check")
        that(not p.stdout and len(p.stderr.splitlines()) == 1 and "maybe" in (root / ".corpus-work/t/candidates-report.txt").read_text(encoding="utf-8"), "one line and a report file", p.stderr)
        that(run(root, "report").returncode == 1 and not (root / "catalog/t/not-covered.md").exists(), "report writes nothing about a table with problems")
        for body, say in ((good + row().rstrip("\n") + "\tmore\n", "more cells"), (good.replace("form", "shape", 1), "columns are")):
            path.write_text(body, encoding="utf-8")
            p = run(root, "check")
            that(p.returncode == 2 and say in p.stderr, f"check: {say}", p.stderr)

        # report: every cell of every row is in the text of its own entry
        odd = row(key="odd *signs*", form="a <b> __le32__ [x](y) \\n `co*de` & more", mistake="m_1 ~~z~~", reason="why; and, why", pointer="a.c:1 x; b.c:2", old="T-DIR-010, T-INV-INDEX-002#3")
        path.write_text(good + odd + row(key="LOG thing", form="nothing known"), encoding="utf-8")
        that(run(root, "report").returncode == 0, "report runs")
        text = (root / "catalog/t/not-covered.md").read_text(encoding="utf-8")
        entries = {}
        for part in re.split(r"^(?=- \*\*|#)", text, flags=re.MULTILINE):
            m = re.match(r"- \*\*(.*?)\*\*(?=:| \()", part)
            if m:
                entries[text_of(m[1])] = text_of(part)
        table = rows(path)
        that(set(entries) == set(table), "one entry per row", set(entries) ^ set(table))
        for key, r in table.items():
            for column, cell in r.items():
                want = {"state": "", "class": casebook.CLASS_WORDS.get(cell, "")}.get(column, cell)
                that(want in entries.get(key, ""), f"the {column} of {key!r} is in the text", want, entries.get(key))
        order = [l for l in text.splitlines() if l.startswith("#")]
        that(order == ["# What the `t` collection does not cover", "## To become a case", "### Other", "## Cannot be built", "### Other", "## Not decided",
                       "### DIR: directory block and its entries", "### Other", "## Left out", "### DIR: directory block and its entries", "### SB: superblock"],
             "by state and area", order)
        sections = re.split(r"^## ", text, flags=re.MULTILINE)
        for state, title in (("wanted", "To become"), ("cannot-build", "Cannot"), ("open", "Not decided"), ("removed", "Left out")):
            part = text_of(next(s for s in sections if s.startswith(title)))
            that(all((f"**{k}**" in part) == (r["state"] == state) for k, r in table.items()), f"{state} is in its own part")
        that("`co*de`" in text and "\\<b>" in text, "what is in backticks is left alone", text)
    print(f"candidates tests: {checks} checks, {failures} failure(s)")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
