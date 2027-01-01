#!/usr/bin/env python3
"""Minimal tests of the common tools other than driver.py and lint-catalog.py, on a throw-away repository, source cache and plug-in
folder: gitrel (optional plug-in), unmapped-anchors, spec-anchors, coverage, triage-uncovered, follow-includes, find-dups, set-open,
merge, the scripts from the enumeration passes to the elaboration chunks, results-check, premap-anchors, merge-map, sibling-scan, packets,
variation, change-points, checkpoints and id-census.
Run: python tools/corpus/common/tests/tools/run_tests.py   (stdlib and git; exit 1 on a failed expectation)"""
import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

COMMON = Path(__file__).resolve().parents[2]
T = Path(tempfile.mkdtemp(prefix="corpus-tools-"))
SRC, PLUG, REPO = T / "src", T / "skills", T / "repo"   # PLUG stands for .claude/skills: corpus-<fs>/scripts/plugin.py
CAT = REPO / "catalog" / "t"
ENV = dict(os.environ, CORPUS_SRC=str(SRC), CORPUS_PLUGINS=str(PLUG))
failures = 0


def run(tool, *args):
    return subprocess.run([sys.executable, str(COMMON / tool), *map(str, args)], capture_output=True, text=True, cwd=REPO, env=ENV, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def check(cond, what, p=None):
    global failures
    print(f"{'ok  ' if cond else 'FAIL'} {what}")
    if not cond:
        failures += 1
        if p is not None:
            print(f"     exit {p.returncode}\n{p.stdout[-1500:]}\n{p.stderr[-1500:]}")


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True, capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def put(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def jl(recs):
    return "".join(json.dumps(r) + "\n" for r in recs)


# ---- fixture: a git source with release tags, a document source, a catalog
drv = SRC / "drv" / "v1.3"
drv.mkdir(parents=True)
git(drv, "init", "-q")
for i, tag in enumerate(["v1.0", "v1.1", "v1.2", "v1.3"]):
    put(drv / "fs" / "dir.c", '#include "dir.h"\n#include <lib/util.h>\n' + "".join(f"line {n} dx_root\n" for n in range(20 + i)))
    put(drv / "fs" / "dir.h", "struct dx_root { int a; };\n")
    put(drv / "fs" / "other.c", "nothing here\n")
    put(drv / "fs" / "read.c", "sb_bread(x);\n")
    put(drv / "lib" / "util.h", "int u;\n")
    git(drv, "add", "-A")
    git(drv, "commit", "-qm", tag)
    git(drv, "tag", tag)
put(SRC / "spec" / "2.0" / "spec.txt", "1 Intro\nThe file MUST start with a signature. Readers MAY ignore x.\n"
    "2.1 Header\nSignature (8 bytes): the bytes vhdxfile.\nFlags (4 bytes): flags.\n")
put(CAT / "sources.json", json.dumps({"sources": [
    {"name": "drv", "kind": "git", "repo": "https://x/drv.git", "tag": "v1.3", "paths": ["fs/"]},
    {"name": "spec", "kind": "document", "version": "2.0", "paths": ["spec.txt"]}],
    "survey": {"cutoff": {"drv": "v1.0"}, "releases": []}}))
W = REPO / ".corpus-work" / "t"
LISTS = W / "lists"
put(LISTS / "on-disk" / "structs.tsv", "item\tgroup\tvalue\tkey\tref\thow\tnotes\n"
    "dx_root.a\tdx_root\t0:4\tdx_root.a|dx_root|0:4\tdrv:fs/dir.h:1\tparsed\t\n"
    "dx_root.b\tdx_root\t4:4\tdx_root.b|dx_root|4:4\tdrv:fs/dir.h:1\tparsed\t\n")
put(LISTS / "recipe" / "options.tsv", "item\tgroup\tvalue\tkey\tref\thow\tnotes\nmkfs:-O\topt\tx\tmkfs:-O|opt|x\t\t\t\n")
put(LISTS / "invariant" / "codes.tsv", "item\tgroup\tvalue\tkey\tref\thow\tnotes\nPR_1\tp1\t1\tPR_1|p1|1\t\t\t\n")
put(CAT / "map.tsv", "list\tkey\tcases\tnot_relevant_reason\nstructs\tdx_root.a|dx_root|0:4\tT-VAL-DIR-001\t\n"
    "structs\tdx_root.a|dx_root\tT-VAL-DIR-001\t\ncodes\tPR_1|p1|1\tT-VAL-DIR-001\t\nnolist\tA|b|c\tT-VAL-DIR-001\t\n")
cases = [{"id": "T-VAL-DIR-001", "class": "VAL", "area": "DIR", "scenario": "Hashed directory with one index level", "mistake": "m1",
          "pointers": ["drv:fs/dir.c:3", "drv:fs/dir.c:5"], "build": [{"by": "writer", "writer": "drv driver", "era": "older:drv driver v1.1"}]},
         {"id": "T-VAL-DIR-002", "class": "VAL", "area": "DIR", "scenario": "Hashed directory, newer form", "mistake": "m2",
          "build": [{"by": "writer", "writer": "drv driver", "era": "latest"}]},
         {"id": "T-VAL-DIR-003", "class": "VAL", "area": "DIR", "scenario": "Old directory form", "mistake": "m3",
          "build": [{"by": "writer", "writer": "drv driver", "era": "older:drv driver v1.1"}]},
         {"id": "T-VAL-XA-001", "class": "VAL", "area": "XA", "scenario": "Hashed directory with one index level!", "mistake": "m4",
          "pointers": ["drv:fs/dir.c:4", "fs/dir.c:5"]}]
put(CAT / "cases.jsonl", jl(cases))
COLS = "key\tstate\tclass\tform\tmistake\tpointer\treason\told\tinto"


def cands(*rows):
    """candidates.tsv from rows of (key, state, further columns by name)"""
    return COLS + "\n" + "".join("\t".join({"key": k, "state": s, "form": f"form of {k}", **kw}.get(c, "") for c in COLS.split("\t")) + "\n"
                                 for k, s, kw in rows)


def rows_of(path):
    lines = [l.split("\t") for l in path.read_text(encoding="utf-8").splitlines()]
    return [dict(zip(lines[0], l)) for l in lines[1:]]


def recs_of(path):
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


# ---- gitrel: plug-in optional, a broken plug-in is one line
p = run("unmapped-anchors.py", "--fs", "t")
check(p.returncode == 1 and not p.stdout and len(p.stderr.splitlines()) == 1 and (W / "unmapped-on-disk.txt").is_file(),
      "unmapped-anchors: default output is one summary line, the problems in a report file", p)
p = run("unmapped-anchors.py", "--fs", "t", "--verbose")
check(p.returncode == 1 and "UNMAPPED structs dx_root.b|dx_root|4:4" in p.stdout and "Traceback" not in p.stderr,
      "unmapped-anchors runs with no plug-in and reports an unmapped on-disk key", p)
check("BAD-ROW map.tsv:3: no row dx_root.a|dx_root" in p.stdout, "a map row whose key is not the full key is a BAD-ROW", p)
check("options" not in p.stdout, "recipe lists are never mapped")
check("codes" not in p.stdout and "BAD-ROW map.tsv:5: no row A|b|c in list nolist" in p.stdout,
      "map rows of another lists folder are left to its run; a row of no list is a BAD-ROW", p)
p = run("unmapped-anchors.py", "--fs", "t", "--lists-dir", LISTS / "invariant", "--verbose")
check("UNKNOWN-ID" not in p.stdout and "structs" not in p.stdout, "--lists-dir: the keys of another folder's lists are checked against the same map.tsv", p)
put(CAT / "candidates.tsv", cands(("a wanted form", "wanted", {"into": "T-CHK-DIR-009"}), ("an open form", "open", {}), ("a lost form", "removed", {"into": "an open form"})))
for name, known in (("a wanted form", True), ("T-CHK-DIR-009", True), ("an open form", True), ("a lost form", False), ("no form", False), ("T-VAL-DIR-777", False)):
    old_map = (CAT / "map.tsv").read_text(encoding="utf-8")
    put(CAT / "map.tsv", old_map.replace("PR_1|p1|1\tT-VAL-DIR-001", f"PR_1|p1|1\tT-VAL-DIR-001,{name}"))
    p = run("unmapped-anchors.py", "--fs", "t", "--lists-dir", LISTS / "invariant", "--verbose")
    check((f"UNKNOWN-ID codes PR_1|p1|1 {name}" in p.stdout) != known, f"unmapped-anchors: `{name}` in the map is {'known' if known else 'unknown'}", p)
    put(CAT / "map.tsv", old_map)
(CAT / "candidates.tsv").unlink()
put(LISTS / "on-disk" / "bad.tsv", "item\tgroup\tvalue\tkey\nA\tg\t1\tA|g\n")
p = run("unmapped-anchors.py", "--fs", "t")
check(p.returncode == 1 and "is not item|group|value" in p.stderr and "Traceback" not in p.stderr,
      "a key column that is not item|group|value fails with one line", p)
(LISTS / "on-disk" / "bad.tsv").unlink()
p = run("unmapped-anchors.py", "--fs", "t", "--lists-dir", LISTS / "none")
check(p.returncode == 1 and "run the extract scripts first" in p.stderr, "no lists: says to run the extract scripts", p)
put(PLUG / "corpus-t" / "scripts" / "plugin.py", "raise RuntimeError('boom')\n")
p = run("coverage.py", "--fs", "t")
check(p.returncode == 1 and "cannot load" in p.stderr and "Traceback" not in p.stderr, "a broken plug-in is a one-line error", p)
(PLUG / "corpus-t" / "scripts" / "plugin.py").unlink()

# ---- spec-anchors (no plug-in)
p = run("spec-anchors.py", "--fs", "t", "--source", "spec", "--src-root", SRC)
lay = (LISTS / "on-disk" / "spec-layout.tsv").read_text(encoding="utf-8").splitlines()
rules = (LISTS / "invariant" / "spec-rules.tsv").read_text(encoding="utf-8").splitlines()
check(p.returncode == 0 and lay[0].startswith("item\tgroup\tvalue\tkey") and "Flags\t2.1 Header\t8:4\tFlags|2.1 Header|8:4" in lay[2]
      and len(rules) == 3 and "\tMUST\t" in rules[1], "spec-anchors writes layout rows and rule sentences, with keys, to their homes", p)
(LISTS / "on-disk" / "spec-layout.tsv").unlink()

# ---- coverage: pointed by pointer and anchor ref, read by log line, skipped, uncovered
put(REPO / ".corpus-work" / "t" / "dir" / "a" / "log.md", "READ drv:fs/read.c\nRUN x\nREAD drv:fs/nope.c\nRECORDS 1\n")
put(CAT / "sources-skipped.tsv", "tree\tpath\treason\nspec\tspec.txt\tread whole by the spec unit\n")
p = run("coverage.py", "--fs", "t", "--presort", T / "presort.tsv", "--report-out", T / "cov.tsv")
check(p.returncode == 1 and not p.stdout and "UNCOVERED drv:fs/other.c" in (W / "uncovered.txt").read_text(encoding="utf-8")
      and "uncovered ->" in p.stderr, "coverage: default output is the summary line, the uncovered files in a file", p)
p = run("coverage.py", "--fs", "t", "--presort", T / "presort.tsv", "--report-out", T / "cov.tsv", "--verbose")
rep = (T / "cov.tsv").read_text(encoding="utf-8")
check(p.returncode == 1 and p.stdout.strip() == "UNCOVERED drv:fs/other.c" and "drv\tfs/dir.c\tpointed" in rep
      and "drv\tfs/dir.h\tpointed" in rep and "drv\tfs/read.c\tread" in rep and "spec\tspec.txt\tpointed,skipped" in rep
      and "nope.c matches no file" in p.stderr, "coverage: pointers, anchor refs, READ log lines and set-asides", p)
check("CITATION" not in p.stdout, "coverage reports no citation problems")
put(CAT / "sources-skipped.tsv", "tree\tpath\treason\nspec\tspec.txt\tread whole\ndrv\tfs/\tthe whole folder\n"
    "drv\tlib/\tnot under the paths\n")
p = run("coverage.py", "--fs", "t", "--report-out", T / "cov2.tsv")
rep = (T / "cov2.tsv").read_text(encoding="utf-8")
check(p.returncode == 0 and "drv\tfs/other.c\tskipped" in rep and "drv\tfs/dir.c\tpointed,skipped" in rep
      and "row drv:lib/ matches no file" in p.stderr and "row drv:fs/" not in p.stderr,
      "coverage: a skipped directory covers every file under it; an unused row is warned", p)
put(CAT / "sources-skipped.tsv", "tree\tpath\treason\nspec\tspec.txt\tread whole by the spec unit\n")
put(CAT / "candidates.tsv", cands(("other", "open", {"pointer": "drv:fs/other.c:1 f"})))
p = run("coverage.py", "--fs", "t")
check(p.returncode == 0, "coverage: a candidate's pointer covers its file", p)
(CAT / "candidates.tsv").unlink()

# ---- triage-uncovered and follow-includes, no plug-in
put(REPO / "unc.txt", "UNCOVERED drv:fs/other.c\nUNCOVERED drv:fs/dir.c\n")
p = run("triage-uncovered.py", "--fs", "t", "--uncovered", "unc.txt", "--src-root", SRC)
check(p.returncode == 0 and not p.stdout and len(p.stderr.splitlines()) == 1 and "dx_root" in (W / "triage.tsv").read_text(encoding="utf-8"),
      "triage-uncovered: default output is one summary line, the table in a file", p)
p = run("triage-uncovered.py", "--fs", "t", "--uncovered", "unc.txt", "--src-root", SRC, "--verbose")
check(p.returncode == 0 and "fs/dir.c\t" in p.stdout and "dx_root" in p.stdout, "triage-uncovered flags a file naming an on-disk struct", p)
p = run("follow-includes.py", "--fs", "t", "--src-root", SRC)
check(p.returncode == 1 and not p.stdout and len(p.stderr.splitlines()) == 1 and "lib/util.h" in (W / "includes.tsv").read_text(encoding="utf-8"),
      "follow-includes: default output is one summary line, the list in a file", p)
p = run("follow-includes.py", "--fs", "t", "--src-root", SRC, "--verbose")
check(p.returncode == 1 and "lib/util.h" in p.stdout, "follow-includes runs without a plug-in", p)

# ---- find-dups: text, pointers, decisions, --done, candidates
p = run("find-dups.py", CAT / "cases.jsonl", "--out", T / "dups.tsv")
check(not p.stdout and len(p.stderr.splitlines()) == 1 and "T-VAL-DIR-001\tT-VAL-XA-001\tpointers+text" in (T / "dups.tsv").read_text(encoding="utf-8"),
      "find-dups: default output is one summary line, the pairs in a file", p)
p = run("find-dups.py", CAT / "cases.jsonl", "--verbose")
check("T-VAL-DIR-001\tT-VAL-XA-001\tpointers+text" in p.stdout, "find-dups pairs records on scenario text and overlapping pointers", p)
put(CAT / "dups-decided.tsv", "a\tb\tdecision\n")
check(run("find-dups.py", CAT / "cases.jsonl", "--decisions", CAT / "dups-decided.tsv", "--done").returncode == 1,
      "--done exits 1 on an undecided pair")
put(CAT / "dups-decided.tsv", "a\tb\tdecision\nT-VAL-XA-001\tT-VAL-DIR-001\tkeep-apart\n")
p = run("find-dups.py", CAT / "cases.jsonl", "--decisions", CAT / "dups-decided.tsv", "--done", "--verbose")
check(p.returncode == 0 and "T-VAL-XA-001" not in p.stdout, "a decided pair (either order) is left out and --done passes", p)
put(T / "fd.jsonl", jl([{"id": "T-A-001", "area": "A", "scenario": "Sparse file with a hole at the end"},
                        {"id": "T-A-002", "area": "A", "scenario": "Sparse file with a hole at the end."},
                        {"id": "T-B-001", "area": "B", "scenario": "Sparse file with a hole at the start"},
                        {"id": "T-C-001", "area": "C", "scenario": "Journal checksum v3 in the superblock"}]))
p = run("find-dups.py", T / "fd.jsonl", "--verbose")
pairs = [l.split("\t")[:2] for l in p.stdout.splitlines()[1:]]
check(["T-A-001", "T-A-002"] not in pairs and ["T-A-001", "T-B-001"] in pairs and ["T-A-002", "T-B-001"] in pairs and len(pairs) == 2,
      "find-dups skips a same-area pair before scoring and keeps the cross-area ones", p)
check(run("find-dups.py", T / "fd.jsonl", "--all-areas", "--verbose").stdout == run("find-dups.py", T / "fd.jsonl", "--all-areas",
      "--exhaustive", "--verbose").stdout and "T-A-001\tT-A-002" in run("find-dups.py", T / "fd.jsonl", "--all-areas", "--verbose").stdout,
      "--all-areas lists the same-area pair; the candidate filter equals --exhaustive")
put(T / "fd-new.jsonl", jl([{"id": "T-C-002", "area": "C2", "scenario": "Journal checksum v3 in the super block"}]))
p = run("find-dups.py", T / "fd.jsonl", "--new", T / "fd-new.jsonl", "--verbose")
check(p.returncode == 0 and [l.split("\t")[:2] for l in p.stdout.splitlines()[1:]] == [["T-C-001", "T-C-002"]],
      "find-dups --new lists only pairs with a record of the new file", p)
put(T / "la.jsonl", jl([{"id": "P1-1", "key": "hole at the end", "area": "A", "scenario": "Sparse file with a hole at the end", "mistake": "one"}]))
put(T / "lb.jsonl", jl([{"id": "P1-1", "key": "hole at an end", "area": "B", "scenario": "Sparse file with a hole at the end", "mistake": "two"}]))
p = run("find-dups.py", T / "la.jsonl", T / "lb.jsonl", "--verbose")
check([l.split("\t")[:2] for l in p.stdout.splitlines()[1:]] == [["hole at an end", "hole at the end"]], "find-dups names candidate lines by key: two areas have the same ids", p)
put(T / "cd.tsv", cands(("k one", "open", {"form": "aaa bbb", "mistake": "The reader shows the old name of the file"}),
                        ("k two", "wanted", {"form": "ccc ddd", "mistake": "A reader shows the old name of the file", "into": "T-VAL-B-009"}),
                        ("k three", "removed", {"form": "eee", "mistake": "A reader shows the old name of the file", "into": "k two"})))
p = run("find-dups.py", T / "cd.tsv", "--sentences", "--verbose")
check([l.split("\t")[:2] for l in p.stdout.splitlines()[1:]] == [["k one", "k two"]], "find-dups --sentences compares the mistakes of candidate rows, without removed ones", p)
check(len(run("find-dups.py", T / "cd.tsv", "--verbose").stdout.splitlines()) == 1, "without --sentences the forms are compared")
put(T / "cd.jsonl", jl([{"id": "T-VAL-B-009", "area": "B", "scenario": "ccc ddd", "mistake": "A reader shows the old name of the file"}]))
p = run("find-dups.py", T / "cd.jsonl", T / "cd.tsv", "--sentences", "--verbose")
check([l.split("\t")[:2] for l in p.stdout.splitlines()[1:]] == [["T-VAL-B-009", "k one"]], "a candidate whose record is given is not compared beside it", p)

# ---- set-open
put(T / "q.tsv", "T-VAL-DIR-003\tWhich writer?\nT-R-001\tDoes e2fsck repair it?\n")
shutil.copy(CAT / "cases.jsonl", T / "c.jsonl")
put(T / "i.jsonl", jl([{"id": "T-R-001", "what": "resize"}]))
p = run("set-open.py", T / "c.jsonl", T / "i.jsonl", "--questions", T / "q.tsv", "--kind", "user", "--unit", "orchestrator")
run("set-open.py", T / "c.jsonl", T / "i.jsonl", "--questions", T / "q.tsv", "--kind", "user", "--unit", "orchestrator")
inv = json.loads((T / "i.jsonl").read_text().splitlines()[0])
check(p.returncode == 0 and inv["open"] == [{"question": "Does e2fsck repair it?", "kind": "user", "unit": "orchestrator"}],
      "set-open adds one open entry per question, across files, once", p)
put(T / "q2.tsv", "T-NOPE-001\tq\n")
check(run("set-open.py", T / "c.jsonl", "--questions", T / "q2.tsv", "--kind", "user", "--unit", "u").returncode == 1,
      "set-open refuses an unknown ID")
put(T / "q3.tsv", "T-VAL-DIR-003\tWhich era?\n")
run("set-open.py", T / "c.jsonl", "--questions", T / "q3.tsv", "--kind", "user", "--unit", "u")
p = run("set-open.py", T / "c.jsonl", T / "i.jsonl", "--clear", "T-VAL-DIR-003", "1")
d3 = {json.loads(l)["id"]: json.loads(l) for l in (T / "c.jsonl").read_text().splitlines()}["T-VAL-DIR-003"]
check(p.returncode == 0 and [e["question"] for e in d3["open"]] == ["Which era?"], "set-open --clear removes the N-th open entry", p)
p = run("set-open.py", T / "c.jsonl", T / "i.jsonl", "--clear", "T-VAL-DIR-003", "Which era?")
d3 = {json.loads(l)["id"]: json.loads(l) for l in (T / "c.jsonl").read_text().splitlines()}["T-VAL-DIR-003"]
check(p.returncode == 0 and "open" not in d3, "set-open --clear by question text drops the emptied `open` field", p)
check(run("set-open.py", T / "c.jsonl", "--clear", "T-VAL-DIR-003", "Which era?").returncode == 1,
      "set-open --clear of an entry that is not there exits 1")

# ---- merge: count check, placeholders, resumable, cases given back, gaps
BUILD = [{"by": "writer", "writer": "drv driver", "era": "latest"}]
put(W / "elab" / "u1" / "out.jsonl", jl([{"id": "T-VAL-DIR-004", "scenario": "x", "requires": [{"case": "ref:XA/hashed dir"}]}]))
put(W / "elab" / "u1" / "log.md", "READ drv:fs/dir.c\nRECORDS 2\n")
put(W / "xref" / "xa-001" / "resolved.tsv", "ref:XA/hashed dir\tT-VAL-XA-001\n")
into = T / "m" / "cases.jsonl"
into.parent.mkdir()
shutil.copy(CAT / "cases.jsonl", into)
put(T / "m" / "candidates.tsv", cands(("a form", "wanted", {"into": "T-VAL-DIR-004"}), ("no such dir", "wanted", {"class": "GRD", "into": "T-GRD-DIR-005"}),
                                      ("another", "wanted", {"class": "CHK", "into": "T-CHK-DIR-006"})))
VHEAD, MHEAD = "object\tdimension\tclass\tkind\tbasis\tids\n", "list\tkey\tcases\tnot_relevant_reason\n"
put(T / "m" / "variation.tsv", VHEAD + "d\tordering\ttypical: y\tcase\tp\tT-GRD-DIR-005\nd\tordering\tz\tcase\tp\tT-VAL-DIR-002,T-GRD-DIR-005\n")
put(T / "m" / "map.tsv", MHEAD + "structs\tk1\tT-VAL-DIR-002\t\nstructs\tk2\tT-VAL-DIR-003,T-VAL-XA-001\t\n")
p = run("merge.py", "--fs", "t", "--into", into, W / "elab" / "u1")
check(p.returncode == 1 and "log.md says 2" in p.stderr, "merge stops when out.jsonl and the log's RECORDS line disagree", p)
put(W / "elab" / "u1" / "log.md", "READ drv:fs/dir.c\nRECORDS 1\n")
put(W / "elab" / "u1" / "gaps.tsv", "id\tfield\tnote\nT-VAL-DIR-004\tpointers\tnone found\nT-VAL-DIR-099\tcause\tof no record\n")
put(W / "elab" / "u1" / "back.tsv", cands(("words of the unit", "cannot-build", {"old": "T-GRD-DIR-005", "reason": "no writer"})))
p = run("merge.py", "--fs", "t", "--into", into, W / "elab" / "u1")
got = {r["id"]: r for r in recs_of(into)}
check(got["T-VAL-DIR-004"]["requires"] == [{"case": "T-VAL-XA-001"}] and (W / "elab" / "u1" / "MERGED").is_file()
      and "1 placeholder(s) resolved" in p.stderr, "merge adds the records and resolves the placeholder", p)
c = {r["key"]: r for r in rows_of(T / "m" / "candidates.tsv")}
check(sorted(c) == ["another", "no such dir"] and (c["no such dir"]["state"], c["no such dir"]["old"], c["no such dir"]["into"]) == ("cannot-build", "T-GRD-DIR-005", "")
      and c["another"]["state"] == "wanted", "merge drops the candidate that has its record, and gives a line back under the key that it had", p)
v = rows_of(T / "m" / "variation.tsv")
check([(r["kind"], r["ids"]) for r in v] == [("candidate", "no such dir"), ("case", "T-VAL-DIR-002,no such dir")], "the variation table names the key again, and says that it is a candidate", p)
check([(r["id"], r["field"]) for r in rows_of(T / "m" / "gaps.tsv")] == [("T-VAL-DIR-004", "pointers")], "merge adds the unit's gaps of cases that exist", p)
p = run("merge.py", "--fs", "t", "--into", into, W / "elab" / "u1")
check("already merged" in p.stderr and not (W / "merge.lock").exists(), "a rerun skips merged units and leaves no lock", p)

put(W / "elab" / "u2" / "out.jsonl", jl([{"id": "T-VAL-DIR-005", "scenario": "x", "notes": "n", "requires": [{"case": "T-VAL-DIR-004"}, {"case": "ref:QUOTA/a limit"}]}]))
put(W / "elab" / "u2" / "log.md", "RECORDS 1\n")
put(W / "xref-held.tsv", "ref:QUOTA/a limit\tQUOTA\telab/u2\n")
p = run("merge.py", "--fs", "t", "--into", into, W / "elab" / "u2")
got = {r["id"]: r for r in recs_of(into)}["T-VAL-DIR-005"]
check(got["requires"] == [{"case": "T-VAL-DIR-004"}] and got["notes"] == "n (cross-area QUOTA: a limit)", "merge turns a held reference into a note", p)

given = [r for r in recs_of(into) if r["id"] in ("T-VAL-DIR-003", "T-VAL-DIR-004")]     # a check unit: its records stay in out.jsonl as given
put(W / "elab" / "u3" / "out.jsonl", jl(given))
put(W / "elab" / "u3" / "log.md", "RECORDS 2\n")
before = [(T / "m" / f).read_text(encoding="utf-8") for f in ("cases.jsonl", "candidates.tsv", "map.tsv")]
for what, row in (("without the case's name", {"reason": "r"}), ("with a key that another form has", {"old": "T-VAL-DIR-004", "reason": "r"}), ("without a reason", {"old": "T-VAL-DIR-004"})):
    put(W / "elab" / "u3" / "back.tsv", cands(("another", "open", row)))
    p = run("merge.py", "--fs", "t", "--into", into, W / "elab" / "u3")
    check(p.returncode == 2 and "Traceback" not in p.stderr and before == [(T / "m" / f).read_text(encoding="utf-8") for f in ("cases.jsonl", "candidates.tsv", "map.tsv")],
          f"merge refuses a row of back.tsv {what} and writes nothing", p)
put(W / "elab" / "u3" / "back.tsv", cands(("the old form", "removed", {"old": "T-VAL-DIR-003", "reason": "same", "into": "T-VAL-DIR-002"}), ("a fourth", "open", {"old": "T-VAL-DIR-004", "reason": "unclear"})))
p = run("merge.py", "--fs", "t", "--into", into, W / "elab" / "u3")
c = {r["key"]: r for r in rows_of(T / "m" / "candidates.tsv")}
check(not {"T-VAL-DIR-003", "T-VAL-DIR-004"} & {r["id"] for r in recs_of(into)} and (c["the old form"]["old"], c["a fourth"]["old"]) == ("T-VAL-DIR-003", "T-VAL-DIR-004"),
      "merge moves the cases that a check gave back to the candidates", p)
check([r["cases"] for r in rows_of(T / "m" / "map.tsv")] == ["T-VAL-DIR-002", "T-VAL-DIR-002,T-VAL-XA-001"] and not rows_of(T / "m" / "gaps.tsv"),
      "the map names the case that took over, and the gaps of a case that went back are gone", p)

# ---- from the passes to the elaboration chunks
S2, W2 = REPO / "catalog" / "s2", REPO / ".corpus-work" / "s2"


def line(i, key, scenario, area="DIR", **kw):
    return {"id": i, "key": key, "area": area, "kind": "candidate", "scenario": scenario, "mistake": f"mistake of {key}", "anchors": [], "pointers": [], **kw}


E1 = W2 / "enumerate" / "P1-dir"
RECIPE = {k: v for k, v in line("P1-3", "resize a dir", "The driver grows it", kind="recipe").items() if k != "mistake"}
put(E1 / "out.jsonl", jl([line("P1-1", "one", "a"), line("P1-2", "two", "b"), RECIPE]))
p = run("apply-pass-review.py", E1)
check(p.returncode == 0 and "not re-reviewed" in p.stdout and len(recs_of(E1 / "reviewed.jsonl")) == 3, "apply-pass-review copies a pass no sample drew", p)
check(run("apply-pass-review.py", "--check", E1 / "out.jsonl").returncode == 0, "apply-pass-review --check passes whole lines")
for what, bad, says in (("no mistake", line("P1-1", "k", "s", mistake=""), "no mistake"), ("a ref:", line("P1-1", "k", "as ref:XA/thing"), "holds a ref:"),
                        ("no area", line("P1-1", "k", "s", area=""), "no area"), ("a case name as key", line("P1-1", "T-VAL-DIR-001", "s"), "is a case name"),
                        ("a comma in the key", line("P1-1", "a, b", "s"), "comma"), ("an unknown kind", line("P1-1", "k", "s", kind="case"), "kind 'case'"),
                        ("a class", line("P1-1", "k", "s", **{"class": "VAL"}), "a class"), ("no key", {k: v for k, v in line("P1-1", "k", "s").items() if k != "key"}, "its key")):
    put(T / "bare.jsonl", jl([bad]))
    p = run("apply-pass-review.py", "--check", T / "bare.jsonl")
    check(p.returncode == 1 and says in p.stdout, f"apply-pass-review --check refuses a line with {what}", p)
put(T / "bare.jsonl", jl([line("P1-1", "k", "s"), line("P1-2", "k", "t")]))
check(run("apply-pass-review.py", "--check", T / "bare.jsonl").returncode == 1, "apply-pass-review --check refuses a key used twice")
RV = E1.parent / "P1-dir.re-review-1"
RV.mkdir()
check(run("apply-pass-review.py", E1).returncode == 2, "apply-pass-review refuses an unfinished review")
put(RV / "drop.tsv", "id\treason\nP1-1\tan option\n")
put(RV / "kind.tsv", "P1-3\tcandidate\n")
put(RV / "missing.jsonl", jl([line("P1-4", "four", "d")]))
p = run("apply-pass-review.py", E1)
check(p.returncode == 2 and "P1-3: no mistake" in p.stderr, "a recipe that becomes a candidate needs a mistake", p)
put(RV / "kind.tsv", "P1-2\trecipe\n")
p = run("apply-pass-review.py", E1)
check(p.returncode == 0 and [(s["id"], s["kind"]) for s in recs_of(E1 / "reviewed.jsonl")] == [("P1-2", "recipe"), ("P1-3", "recipe"), ("P1-4", "candidate")],
      "apply-pass-review drops, sorts and adds", p)
put(RV / "missing.jsonl", jl([line("P1-2", "again", "d")]))
p = run("apply-pass-review.py", E1)
check(p.returncode == 2 and "used 2 times" in p.stderr, "apply-pass-review refuses an id used twice", p)

put(T / "p1.jsonl", jl([line("P1-1", "two levels", "Hashed directory with two levels", anchors=["a|b|c"], pointers=["x:1"]), line("P1-2", "empty", "Empty directory", anchors=["d|e|f"]),
                        line("P1-3", "same key", "Something")]))
put(T / "p2.jsonl", jl([line("P2-1", "2 levels", "Hashed directory, two index levels", anchors=["a|b|c", "x|y|z"], pointers=["x:1", "y:2"]),
                        line("P2-2", "inline", "Inline directory", anchors=["g|h|i"]), line("P2-3", "same key", "Quite another text", anchors=["q|q|q"])]))
p = run("union.py", "--pass1", T / "p1.jsonl", "--pass2", T / "p2.jsonl", "--out", T / "union" / "DIR.jsonl", "--report", T / "union" / "DIR.tsv")
u = {r["id"]: r for r in recs_of(T / "union" / "DIR.jsonl")}
check(list(u) == ["P1-1", "P1-2", "P1-3", "P2-2"] and u["P1-1"]["anchors"] == ["a|b|c", "x|y|z"] and u["P1-1"]["pointers"] == ["x:1", "y:2"] and u["P1-3"]["anchors"] == ["q|q|q"]
      and "recall.tsv" in p.stderr, "union matches by key, or by anchor key and text; the line of pass 1 stays, with its id", p)
check((T / "union" / "DIR.tsv").read_text().splitlines()[:2] == ["status\tp1\tp2\tid\tfeature\tscenario", "matched\tP1-1\tP2-1\tP1-1\tDIR\tHashed directory with two levels"]
      and len(p.stderr.splitlines()) == 1 and not p.stdout, "union: the report has the area as feature; the output is one line", p)
put(T / "p1b.jsonl", jl([line("P1-1", "a", "Directory with a deleted entry"), line("P1-2", "b", "Directory with a deleted entry", anchors=["a|b|c"])]))
put(T / "p2b.jsonl", jl([line("P2-1", "c", "Directory with a deleted entry."), line("P2-2", "d", "Directory with one deleted entry", anchors=["q|r|s"])]))
p = run("union.py", "--pass1", T / "p1b.jsonl", "--pass2", T / "p2b.jsonl", "--out", T / "ub.jsonl", "--report", T / "ub.tsv")
check(p.returncode == 0 and [(r["status"], r["p1"], r["p2"]) for r in rows_of(T / "ub.tsv")] == [("matched", "P1-1", "P2-1"), ("only-pass-1", "P1-2", ""), ("only-pass-2", "", "P2-2")],
      "union matches an anchorless pair on near-equal text only, never a line with anchors without a shared key", p)
put(T / "none.jsonl", "")
p = run("union.py", "--pass1", T / "p1b.jsonl", "--pass2", T / "none.jsonl", "--out", T / "uc.jsonl")
check(p.returncode == 0 and recs_of(T / "uc.jsonl") == recs_of(T / "p1b.jsonl"), "union with one pass leaves it as it is", p)
p = run("union.py", "--pass1", T / "p2b.jsonl", "--pass2", T / "p2b.jsonl", "--out", T / "ud.jsonl")
check(p.returncode == 2 and "is not P1-<n>" in p.stderr and "Traceback" not in p.stderr, "union refuses ids of the other pass", p)

# ---- number-stubs keys: provisional ids in the units' tables; merge-map after it
put(S2 / "cases.jsonl", jl([{"id": "S2-VAL-DIR-004", "area": "DIR"}, {"id": "S2-DMG-LOG-001", "area": "LOG"}]))
put(S2 / "candidates.tsv", cands(("went back", "open", {"old": "S2-GRD-DIR-009, S2-OLDER-077"}), ("one", "open", {}), ("gone", "removed", {"into": "two", "reason": "same"})))
put(S2 / "names.tsv", "old\tnumber\tnew\told_image\tnew_image\treason\nS2-X-050\t\tS2-VAL-LOG-003\t\t\t\nS2-DIR-123\t\t-\t\t\tgone\n")
put(W2 / "units" / "v1" / "stubs.jsonl", jl([line("V-vol-1", "a new class", "x")]))
put(W2 / "units" / "v1" / "rows.tsv", VHEAD + "vol\tordering\tc\tcandidate\tp\tV-vol-1,one\n")
put(W2 / "units" / "m1" / "stubs.jsonl", jl([line("K-m1-1", "a key's form", "z")]))
put(W2 / "units" / "m1" / "out.tsv", MHEAD + "structs\tk1\tK-m1-1, V-vol-1\t\nstructs\tk2\tnot-relevant\tpadding\n")
p = run("merge-map.py", "--fs", "s2", W2 / "units" / "m1")
check(p.returncode == 2 and "provisional" in p.stderr, "merge-map refuses a K- id", p)
units = [W2 / "units" / u for u in ("v1", "m1")]
check(run("number-stubs.py", "--fs", "s2", "keys", *units, "--dry-run").returncode == 0 and "K-m1-1" in (units[1] / "out.tsv").read_text(), "number-stubs --dry-run writes nothing")
p = run("number-stubs.py", "--fs", "s2", "keys", *units)
check(p.returncode == 0 and rows_of(units[0] / "rows.tsv")[0]["ids"] == "a new class,one" and rows_of(units[1] / "out.tsv")[0]["cases"] == "a key's form,a new class",
      "number-stubs keys: one map over all units puts the keys into rows.tsv and out.tsv", p)
p = run("merge-map.py", "--fs", "s2", units[1])
check(p.returncode == 0 and [r["cases"] for r in rows_of(S2 / "map.tsv")] == ["a key's form,a new class", "not-relevant"], "merge-map then adds the rows", p)
for what, stub, says in (("an id without a line", line("V-bad-1", "free", "x"), "V-bad-2 with no line"), ("a key that a candidate has", line("V-bad-2", "one", "x"), "its key is taken"),
                         ("a line without mistake", line("V-bad-2", "free", "x", mistake=" "), "no mistake")):
    put(W2 / "units" / "bad" / "stubs.jsonl", jl([stub]))
    put(W2 / "units" / "bad" / "rows.tsv", VHEAD + "vol\tordering\tc\tcandidate\tp\tV-bad-2\n")
    p = run("number-stubs.py", "--fs", "s2", "keys", W2 / "units" / "bad")
    check(p.returncode == 2 and says in p.stderr and "V-bad-2" in (W2 / "units" / "bad" / "rows.tsv").read_text(), f"number-stubs keys refuses {what}", p)

# ---- number-stubs names, assemble-stubs
CC = COLS.split("\t") + ["cause", "cause_key", "guard", "structure", "bound", "check", "sure"]


def judged(*rows):
    return "\t".join(CC) + "\n" + "".join("\t".join({"key": k, "state": s, "form": f"form of {k}", "sure": "yes", "pointer": "drv:fs/dir.c:1",
                                                    **({"mistake": f"sentence of {k}"} if s == "wanted" else {"reason": "r"}), **kw}.get(c, "") for c in CC) + "\n" for k, s, kw in rows)


GRD = {"class": "GRD", "guard": "past", "structure": "entry", "bound": "container"}
put(S2 / "variation.tsv", VHEAD + "vol\tordering\tc\tcandidate\tp\tone,went back\nvol\tordering\td\tcandidate\tp\tgone\nvol\tordering\te\tcandidate\tp\tthree\n")
put(W2 / "judge" / "dir" / "merged.jsonl", jl([line("P1-1", "one", "x", anchors=["a|b|c"], pointers=["drv:fs/dir.h:1"], notes="route"), line("P1-2", "two", "y"), line("P2-9", "three", "z"), RECIPE]))
put(W2 / "judge" / "log" / "merged.jsonl", jl([line("P1-1", "log one", "x", area="LOG"), line("P1-2", "log two", "x", area="LOG")]))
LINES = ["--lines", W2 / "judge" / "dir", W2 / "judge" / "log" / "merged.jsonl"]
ROWS = [("one", "wanted", {"class": "VAL"}), ("two", "wanted", GRD), ("three", "removed", {"into": "two"}),
        ("log one", "wanted", {"class": "DMG", "cause": "a", "cause_key": "torn tail"}), ("log two", "open", {})]
CL = W2 / "classes.tsv"
put(CL, judged(*ROWS))
ASM = ("assemble-stubs.py", "--fs", "s2", "--classes", CL, *LINES, "--name")
p = run(*ASM, "b0")
check(p.returncode == 2 and "number-stubs.py names first" in p.stderr, "assemble-stubs wants the names first", p)
before = (S2 / "candidates.tsv").read_text()
for what, row, says in (("no class", {"class": ""}, "class ''"), ("a field of another class", {"class": "VAL", "check": "magic"}, "VAL has check"),
                        ("a guard without its bound", {**GRD, "bound": ""}, "needs bound"), ("a bound that the guard has not", {**GRD, "guard": "loop"}, "GRD has bound"),
                        ("a cause without key", {"class": "DMG", "cause": "a"}, "needs cause_key"), ("an unknown cause", {"class": "DMG", "cause": "f", "cause_key": "k"}, "cause 'f'"),
                        ("a judge who is not sure", {"class": "VAL", "sure": "no"}, "not sure"), ("no mistake", {"class": "VAL", "mistake": ""}, "no mistake"),
                        ("`into` though wanted", {"class": "VAL", "into": "two"}, "`into` belongs")):
    put(CL, judged(("one", "wanted", row), *ROWS[1:]))
    p = run("number-stubs.py", "--fs", "s2", "names", "--classes", CL, *LINES)
    check(p.returncode == 2 and says in p.stderr and (S2 / "candidates.tsv").read_text() == before, f"number-stubs names refuses a row with {what}", p)
for what, rows, says in (("without a line", [("nowhere", "open", {})], "no candidate line"), ("judged twice", [ROWS[0], ROWS[0]], "judged twice"),
                         ("into nothing", [("three", "removed", {"into": "nowhere"})], "no case and no candidate")):
    put(CL, judged(*rows))
    p = run("number-stubs.py", "--fs", "s2", "names", "--classes", CL, *LINES)
    check(p.returncode == 2 and says in p.stderr and (S2 / "candidates.tsv").read_text() == before, f"number-stubs names refuses a key {what}", p)
put(CL, judged(*ROWS))
p = run("number-stubs.py", "--fs", "s2", "names", "--classes", CL, *LINES)
c = {r["key"]: r for r in rows_of(S2 / "candidates.tsv")}
check(p.returncode == 0 and {k: c[k]["into"] for k in ("one", "two", "log one", "log two", "three", "gone")}
      == {"one": "S2-VAL-DIR-010", "two": "S2-GRD-DIR-011", "log one": "S2-DMG-LOG-004", "log two": "", "three": "S2-GRD-DIR-011", "gone": "S2-GRD-DIR-011"},
      "number-stubs names: numbers go on per area over all classes, past every number that a file shows as used; older names do not count", p)
check(c["one"]["state"] == "wanted" and c["one"]["mistake"] == "sentence of one" and c["log two"]["state"] == "open" and c["went back"]["old"] == "S2-GRD-DIR-009, S2-OLDER-077",
      "the judged rows are in candidates.tsv, the others stay as they were", p)
check([(r["kind"], r["ids"]) for r in rows_of(S2 / "variation.tsv")] == [("case", "S2-VAL-DIR-010,went back"), ("case", "S2-GRD-DIR-011"), ("case", "S2-GRD-DIR-011")],
      "variation.tsv has the names where keys stood, also for a key that is the same as another", p)
before = (S2 / "candidates.tsv").read_text()
p = run("number-stubs.py", "--fs", "s2", "names", "--classes", CL, *LINES)
check(p.returncode == 0 and (S2 / "candidates.tsv").read_text() == before, "a second run keeps the names", p)
put(T / "changed.tsv", judged(("one", "wanted", {"class": "CHK", "check": "magic", "structure": "s"})))
p = run("number-stubs.py", "--fs", "s2", "names", "--classes", T / "changed.tsv", *LINES)
check(p.returncode == 2 and "S2-VAL-DIR-010" in p.stderr, "a named candidate does not change its class", p)

put(S2 / "cases.jsonl", jl([{"id": "S2-VAL-DIR-004", "area": "DIR"}, {"id": "S2-DMG-LOG-001", "area": "LOG"}, {"id": "S2-DMG-LOG-004", "area": "LOG"}]))
p = run(*ASM, "b1", "--chunk", "1")
A = W2 / "stubs"
check(p.returncode == 0 and (A / "chunks-b1.tsv").read_text() == "dir-1\tDIR\t1\ndir-2\tDIR\t1\n" and "1 left out as written" in p.stdout and recs_of(A / "b1-recipe.jsonl") == [RECIPE],
      "assemble-stubs cuts the named cases that have no record into chunks per area, and puts recipes aside", p)
check(recs_of(A / "elab-dir-2.jsonl") == [{"id": "S2-VAL-DIR-010", "class": "VAL", "area": "DIR", "scenario": "form of one", "mistake": "sentence of one", "anchors": ["a|b|c"],
                                           "pointers": ["drv:fs/dir.c:1", "drv:fs/dir.h:1"], "notes": "route"}]
      and recs_of(A / "elab-dir-1.jsonl")[0]["guard"] == {"structure": "entry", "kind": "past", "bound": "container"}, "a chunk's line has the name, the judges' words and the class's field", p)
p = run(*ASM, "b1")
check(p.returncode == 2 and "--force" in p.stderr, "assemble-stubs refuses a batch name already used", p)
p = run(*ASM, "b2")
check(p.returncode == 0 and (A / "chunks-b2.tsv").read_text() == "dir-3\tDIR\t2\n", "chunk numbers go on", p)

# ---- premap-anchors: on-disk and invariant keys of the candidate lines
put(W2 / "lists" / "on-disk" / "s.tsv", "item\tgroup\tvalue\tkey\na\tb\tc\ta|b|c\nk\tk\tk\tk|k|k\n")
put(W2 / "lists" / "invariant" / "i.tsv", "item\tgroup\tvalue\tkey\nr\tr\t1\tr|r|1\n")
put(S2 / "map.tsv", MHEAD + "s\tk|k|k\tnot-relevant\tpadding\n")
put(W2 / "units" / "v1" / "stubs.jsonl", jl([line("V-vol-1", "a new class", "x", anchors=["r|r|1", "k|k|k", "none|of|these"]), line("V-vol-2", "three", "x", anchors=["r|r|1"])]))
p = run("premap-anchors.py", "--fs", "s2")
check(p.returncode == 0 and [(r["list"], r["key"], r["cases"]) for r in rows_of(S2 / "map.tsv")]
      == [("i", "r|r|1", "S2-GRD-DIR-011,a new class"), ("s", "a|b|c", "S2-VAL-DIR-010"), ("s", "k|k|k", "not-relevant")],
      "premap-anchors maps the keys that lines name, to the case where a candidate has its name, and leaves mapped keys alone", p)

# ---- results-check
G1 = W2 / "elaborate" / "dir-2"
ID = [f"S2-VAL-DIR-{n:03d}" for n in (11, 12, 13)]
put(G1 / "given.jsonl", jl([{"id": i} for i in ID]))
put(G1 / "out.jsonl", jl([{"id": ID[0]}]))
put(G1 / "results.tsv", f"{ID[0]}\tok\n{ID[1]}\tback: no writer\n")
p = run("results-check.py", G1 / "out.jsonl")
check(p.returncode == 1 and "2 problem(s)" in p.stdout and f"{ID[2]}: no line" in p.stdout and f"{ID[1]}: back, and no row" in p.stdout, "results-check names a record without a result and one given back without its row", p)
put(G1 / "results.tsv", f"{ID[0]}\tok\n{ID[1]}\tback: no writer\n{ID[2]}\tfixed: size\n")
put(G1 / "back.tsv", cands(("k", "cannot-build", {"old": ID[1], "reason": "no writer"})))
p = run("results-check.py", G1 / "out.jsonl")
check(p.returncode == 1 and f"1 problem(s): {ID[2]}: no record" in p.stdout, "results-check wants a record for a fixed one", p)
put(G1 / "out.jsonl", jl([{"id": ID[0]}, {"id": ID[2]}]))
check(run("results-check.py", G1 / "out.jsonl").returncode == 0, "results-check passes a unit that accounts for every record")
put(G1 / "back.tsv", cands(("k", "cannot-build", {"old": ID[1], "reason": "r"}), ("l", "open", {"old": ID[0], "reason": "r"}), ("m", "open", {"old": "S2-VAL-DIR-099", "reason": "r"})))
p = run("results-check.py", G1 / "out.jsonl")
check(p.returncode == 1 and f"{ID[0]}: a row in back.tsv, but ok" in p.stdout and "S2-VAL-DIR-099: in back.tsv, and not given" in p.stdout, "results-check refuses rows of back.tsv that belong to no `back`", p)
put(G1 / "results.tsv", f"{ID[0]}\tunbuildable\n{ID[1]}\tback\n{ID[2]}\tok\n")
check(f"{ID[0]}: results.tsv says 'unbuildable'" in run("results-check.py", G1 / "out.jsonl").stdout, "results-check refuses another word")

# ---- find-dups without a decisions file; Markdown sections
p = run("find-dups.py", S2 / "cases.jsonl", "--decisions", S2 / "none-yet.tsv")
check("Traceback" not in p.stderr and "no file" in p.stderr and p.returncode in (0, 1), "find-dups takes a missing decisions file as no decisions", p)
MD = T / "src" / "mdspec" / "1"
put(MD / "spec.md", "# 1 Intro\n\n1. A list item\n\n## 2.1 Layout\n\ntext here\n\n2.2 Not a heading\n\n## 2.3 `Next`\n")
put(T / "md" / "sources.json", json.dumps({"sources": [{"name": "MDSPEC", "kind": "document", "version": "1", "paths": ["spec.md"]}]}))
for sec, rc in (("2.1", 0), ("2.3", 0), ("2.2", 1)):
    put(T / "md" / "cases.jsonl", jl([{"id": "S2-DIR-001", "pointers": [f"MDSPEC {sec}"]}]))
    p = run("check-citations.py", T / "md" / "cases.jsonl", "--sources", T / "md" / "sources.json", "--src-root", T / "src", "--report", T / "md" / "r.txt")
    check(p.returncode == rc, f"a section pointer into a Markdown document: {sec} gives exit {rc}", p)

# ---- fetch-sources: one source at a time, from a local repository
bash = next((b for b in (str(Path(shutil.which("git") or "").parent.parent / "bin" / "bash.exe"), shutil.which("bash") or "") if b and Path(b).is_file()), None)
if bash:
    up = T / "up"
    up.mkdir()
    g = lambda *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *a], cwd=up, capture_output=True, text=True)  # noqa: E731
    g("init", "-q")
    put(up / "a.c", "int a;\n")
    g("add", "-A"), g("commit", "-q", "-m", "one"), g("tag", "v1"), g("commit", "-q", "--allow-empty", "-m", "two"), g("tag", "v2")
    g("checkout", "-q", "-b", "side"), g("commit", "-q", "--allow-empty", "-m", "side"), g("tag", "side1")
    fsrc = T / "fetch.json"
    entry = lambda n, repo: {"name": n, "kind": "git", "repo": repo, "tag": "v2", "paths": ["a.c"]}  # noqa: E731
    put(fsrc, json.dumps({"sources": [entry("upsrc", "file://" + up.as_posix()), entry("gone", "file://" + (T / "nowhere").as_posix()), {"name": "doc", "kind": "document"}]}, indent=2))
    env = {**os.environ, "CORPUS_SRC": (T / "cache").as_posix(), "FETCH_PAUSE": "0"}
    fetch = lambda n: subprocess.run([bash, (COMMON / "fetch-sources.sh").as_posix(), "--fs", "x", "--sources", fsrc.as_posix(), "--source", n], capture_output=True, text=True, env=env)  # noqa: E731
    p = fetch("upsrc")
    got = json.loads(fsrc.read_text())["sources"]
    tags = subprocess.run(["git", "-C", str(T / "cache" / "upsrc" / "v2"), "tag"], capture_output=True, text=True).stdout.split()
    check(p.returncode == 0 and got[0].get("commit") and "commit" not in got[1] and tags == ["side1", "v1", "v2"] and (T / "cache/upsrc/v2/a.c").is_file(),
          "fetch-sources --source fetches one source with every tag", p)
    check(fetch("upsrc").returncode == 0 and not (T / "fetch.json.lock").exists(), "a second fetch reuses the checkout")
    check(fetch("doc").returncode == 0 and fetch("nope").returncode == 1, "a source that is not git has nothing to fetch; an unknown one is an error")
    put(T / "nm" / "cases.jsonl", jl([{"id": "S2-DIR-001", "pointers": ["upsrc:a.c:1 a"]}]))
    put(T / "nm" / "sources.json", json.dumps({"sources": got[:1]}))
    p = run("check-citations.py", T / "nm" / "cases.jsonl", "--src-root", T / "cache", "--report", T / "nm" / "r.txt")
    check(p.returncode == 0, "check-citations finds a checkout by the source's name, not the repository's", p)
    p = fetch("gone")
    check(p.returncode == 1 and p.stderr.count("[retry]") == 2 and "clone failed" in p.stderr, "a source that cannot be fetched is tried three times", p)

W3 = REPO / ".corpus-work" / "u3"
put(W3 / "driver" / "state.json", json.dumps({"units": {"s/a": {"step": "s", "unit": "a", "model": "sonnet", "status": "done", "kind": "produce"}}}))
put(W3 / "s" / "a" / "run.json", json.dumps({"exit": 0, "turns": 3, "runner": "command",
                                            "usage": {"input_tokens": 11, "output_tokens": 22, "cache_read_input_tokens": 3}}))
p = run("usage-report.py", "--fs", "u3")
rows3 = (W3 / "usage.tsv").read_text().splitlines()
check(p.returncode == 0 and rows3[0].split("\t")[2] == "runner" and rows3[1].split("\t")[:9] == ["s", "sonnet", "command", "1", "3", "11", "22", "3", "0"],
      "usage-report takes usage and runner from run.json", p)

# ---- check-fix-scope: at most a few lines by default, all with --verbose
put(T / "fs-list.txt", "T-A-000\n")
put(T / "fs-before.jsonl", jl([{"id": f"T-A-{n:03d}", "x": 1} for n in range(8)]))
put(T / "fs-after.jsonl", jl([{"id": f"T-A-{n:03d}", "x": 2} for n in range(8)]))
fs_args = ["check-fix-scope.py", "--fix-list", T / "fs-list.txt", "--before", T / "fs-before.jsonl", "--after", T / "fs-after.jsonl"]
p = run(*fs_args)
check(p.returncode == 1 and len((p.stdout + p.stderr).splitlines()) <= 8 and "more (--verbose" in p.stdout, "check-fix-scope: default output is capped", p)
p = run(*fs_args, "--verbose")
check(p.returncode == 1 and p.stdout.count("OUT-OF-SCOPE") == 7, "check-fix-scope --verbose lists every out-of-scope record", p)

# ---- packets
put(T / "batch.jsonl", jl([cases[0], cases[3], {"id": "T-S-001", "scenario": "s", "pointers": ["spec 2.1"], "anchors": ["dx_root.a|dx_root|0:4"]}]))
put(CAT / "variation.tsv", "object\tdimension\tclass\tkind\tbasis\tids\ndirectory\tlength-count\ttypical: one\tcase\tx\tT-VAL-DIR-001\n")
p = run("packets.py", "--fs", "t", "--records", T / "batch.jsonl", "--out-dir", T / "pk", "--src-root", SRC, "--context", "1")
pk = (T / "pk" / "packet-1.md").read_text(encoding="utf-8")
check(p.returncode == 0 and pk.count("### drv:fs/dir.c:") == 1 and "Signature (8 bytes)" in pk and "typical: one" in pk
      and "structs\tdx_root.a" in pk, "packets: records, joined excerpts once, spec section, anchor and variation rows", p)
p = run("packets.py", "--fs", "t", "--records", T / "batch.jsonl", "--out-dir", T / "pk2", "--src-root", SRC, "--max-lines", "15")
check(len(list((T / "pk2").glob("packet-*.md"))) >= 2, "packets split at the line cap", p)

# unit packets: context.md with rules sections and trace sections
put(CAT / "rules.md", "# Rules for t (version 1)\n\nintro\n\n## 1. Scope\nscope body\n\n## 4. The build recipe\nrecipe body\n\n## 8. Reviewers\nreviewer body\n")
put(CAT / "traces" / "mkfs.md", "# mkfs\n\n## -O bigalloc\nbigalloc body\n### guards\nguard body\n\n## -O extent\nextent body\n\n## base fresh-4k\nbase body\n")
put(T / "unit.jsonl", jl([{"id": "T-U-001", "scenario": "s", "requires": [{"option": "mkfs:-O", "value": "bigalloc"}]},
                          {"id": "T-U-002", "scenario": "s", "pointers": ["traces/mkfs.md:12"]}]))
u = ["packets.py", "--fs", "t", "--records", T / "unit.jsonl", "--src-root", SRC]
p = run(*u, "--out-dir", T / "u1", "--rules-sections", "1,4", "--traces")
cx = (T / "u1" / "context.md").read_text(encoding="utf-8") if p.returncode == 0 else ""
check(p.returncode == 0 and "## 1. Scope" in cx and "## 4. The build recipe" in cx and "## 8." not in cx and "(version 1)" in cx
      and "## -O bigalloc" in cx and "## base fresh-4k" in cx and "-O extent" not in cx and cx.count("guard body") == 1
      and cx.startswith("Unit context: rules sections 1, 4; 2 trace section(s) from mkfs.md.")
      and "Trace sections: traces/mkfs.md:3-7" in (T / "u1" / "packet-1.md").read_text(encoding="utf-8"),
      "unit packet: context.md has the asked rules sections and the cited/named trace sections once", p)
put(T / "record-format.md", "# Record format\n\n**Version:** 1\n\n## 2. The case record\ncase body\n\n## 7. Expected\nwords body\n")
p = run(*u, "--out-dir", T / "u6", "--rules-sections", "rf7,4", "--record-format", T / "record-format.md")
cx = (T / "u6" / "context.md").read_text(encoding="utf-8") if p.returncode == 0 else ""
check(p.returncode == 0 and "## 7. Expected" in cx and "words body" in cx and "case body" not in cx and "## 4. The build recipe" in cx
      and "**Version:** 1" in cx and cx.startswith("Unit context: rules sections rf7, 4;"),
      "unit packet: rf<n> takes section n of record-format.md beside the rules.md sections", p)
p = run(*u, "--out-dir", T / "u7", "--rules-sections", "rf9", "--record-format", T / "record-format.md")
check(p.returncode == 2 and "no section" in p.stderr, "a missing record-format section exits 2", p)
p = run(*u, "--out-dir", T / "u2", "--traces", "--trace-match", "extent")
check(p.returncode == 0 and "## -O extent" in (T / "u2" / "context.md").read_text(encoding="utf-8"), "--trace-match adds the matching section", p)
p = run(*u, "--out-dir", T / "u3", "--rules-sections", "4,9")
check(p.returncode == 2 and "no section" in p.stderr and "Traceback" not in p.stderr, "a missing rules section exits 2", p)
p = run(*u, "--out-dir", T / "u4", "--traces", "--max-section-lines", "2")
check(p.returncode == 0 and "(cut at 2 lines: read traces/mkfs.md lines 5-7 by range" in (T / "u4" / "context.md").read_text(encoding="utf-8"),
      "a long trace section is cut with a range hint", p)
p = run(*u, "--out-dir", T / "u5")
check(p.returncode == 0 and not (T / "u5" / "context.md").exists(), "no context.md without --rules-sections or --traces", p)

# ---- variation
dims = ["length-count", "encoding-case", "representation", "nesting-depth", "ordering", "holes-sparse", "version-feature", "redundancy"]
rows = "object\tdimension\tclass\tkind\tbasis\tids\ndirectory\tmembers\tdx_root\tn/a\tstruct anchors\t\n" + "".join(
    f"directory\t{d}\ttypical: x\tcase\tdrv driver\tT-VAL-DIR-001\n" for d in dims)
put(W / "variation" / "directory" / "rows.tsv", rows)
p = run("variation.py", "--fs", "t")
check(p.returncode == 1 and not p.stdout and len(p.stderr.splitlines()) == 2 and (W / "lint-report.txt").is_file(),
      "variation: default output is two lines, the lint's problems in a report file", p)
p = run("variation.py", "--fs", "t", "--verbose")
check(p.returncode == 1 and "damage-interrupted: no row for this dimension" in p.stdout and (CAT / "variation.tsv").is_file(),
      "variation assembles the table and reports an object missing a dimension", p)
put(W / "variation" / "directory" / "rows.tsv", rows + "directory\tdamage-interrupted\tn/a\tn/a\tnot considered\t\n")
p = run("variation.py", "--fs", "t", "--verbose")
check(p.returncode == 1 and "n/a needs a reason" in p.stdout, "variation reports an n/a row without a reason", p)
put(W / "variation" / "directory" / "rows.tsv", rows + "directory\tdamage-interrupted\tn/a\tn/a\tno damage form\t\n")
p = run("variation.py", "--fs", "t", "--done")
check(p.returncode == 0, "a complete object passes, its struct a member once", p)
shutil.rmtree(W / "variation")
p = run("variation.py", "--fs", "t", "--check", "--done")
check(p.returncode == 0, "variation --check passes the committed table without the row files", p)
vt = (CAT / "variation.tsv").read_text(encoding="utf-8")
bad = "".join(l + "\n" for l in vt.splitlines() if "damage-interrupted" not in l)
put(CAT / "variation.tsv", bad + "directory\tlength-count\ttypical: x\tcase\tdrv driver\tT-VAL-DIR-001\n")
p = run("variation.py", "--fs", "t", "--check", "--verbose")
check(p.returncode == 1 and "damage-interrupted: no row for this dimension" in p.stdout and "is also on line" in p.stdout
      and (CAT / "variation.tsv").read_text(encoding="utf-8") == bad + "directory\tlength-count\ttypical: x\tcase\tdrv driver\tT-VAL-DIR-001\n",
      "variation --check reports the lint's problems and a repeated row, and leaves the table as it is", p)

# ---- change-points and checkpoints (plug-in with TREES)
# the plug-in's cut-off v1.1 is overridden by survey.cutoff (v1.0) in sources.json
put(PLUG / "corpus-t" / "scripts" / "plugin.py", "TREES = {'drv': {'re': r'^v1\\.\\d+$', 'cutoff': 'v1.1', 'prefix': ''}}\n")
put(W / "ledger-candidates.jsonl", jl([{"case": "hashed dir, newer", "what": "hash was signed before v1.2", "pointers": ["fs/dir.c:1"]}]))
p = run("change-points.py", "--fs", "t", "--list-candidates")
h = p.stdout.split("\t")[0]
check(p.returncode == 0 and "\tM\t" in p.stdout, "change-points lists candidates with their change marker", p)
keys = {"change_points": [{"id": "T-CP-001", "change_key": "dir form", "kind": "new layout", "what": "w",
                           "past_cases": ["T-VAL-DIR-001", "T-VAL-DIR-003"], "current_cases": ["T-VAL-DIR-002"], "at": ["v1.2"],
                           "candidates": [h], "older_form": [{"from": "<= v1.0", "to": "v1.1", "writer": "drv driver"}]}]}
put(T / "keys.json", json.dumps({"change_points": [dict(keys["change_points"][0], past_cases=["T-VAL-DIR-001"])]}))
p = run("change-points.py", "--fs", "t", "--keys", T / "keys.json", "--out", T / "cp", "--src-root", SRC)
check(p.returncode == 1 and "T-VAL-DIR-003 is in no change point" in p.stderr, "a past form (older: era) in no change point fails", p)
put(T / "keys.json", json.dumps(keys))
p = run("change-points.py", "--fs", "t", "--keys", T / "keys.json", "--out", T / "cp", "--src-root", SRC)
cp = json.loads((T / "cp" / "out.jsonl").read_text().splitlines()[0]) if p.returncode == 0 else {}
check(p.returncode == 0 and cp["older_form"]["drv"]["needs_release_in"] == [{"from": "v1.0", "to": "v1.1", "writers": ["drv driver"]},
      {"from": "v1.1", "to": "v1.1", "writers": ["drv driver"]}] and not cp["discrepancies"],
      "change-points: ranges from the older: era and the keys file, release order from the plug-in's TREES, "
      "cut-off from survey.cutoff", p)
put(T / "keys2.json", json.dumps({"change_points": [dict(keys["change_points"][0], other_cases=["T-VAL-XA-001"])]}))
p = run("change-points.py", "--fs", "t", "--keys", T / "keys2.json", "--out", T / "cp2", "--src-root", SRC)
check(p.returncode == 1 and "several areas ['DIR', 'XA']" in p.stderr, "change-points: cases of several areas need a reason", p)
p = run("change-points.py", "--fs", "t", "--out", T / "cp-default", "--src-root", SRC)
check(p.returncode == 1 and "change-keys.json" in (p.stderr + p.stdout), "change-points: --keys defaults to catalog/<fs>/change-keys.json", p)
p = run("checkpoints.py", "--fs", "t", "--change-points", T / "cp", "--out", T / "checkpoints.json", "--src", SRC)
ck = json.loads((T / "checkpoints.json").read_text()) if p.returncode == 0 else {}
check(p.returncode == 0 and [r["release"] for r in ck["releases"]] == ["v1.0", "v1.1"] and ck["to_fetch"] == [{"source": "drv", "tag": "v1.0"}, {"source": "drv", "tag": "v1.1"}],
      "checkpoints: the cut-off plus one release per range; uncached tags to fetch", p)
(PLUG / "corpus-t" / "scripts" / "plugin.py").unlink()
p = run("change-points.py", "--fs", "t", "--keys", T / "keys.json", "--out", T / "cp")
check(p.returncode == 2 and "needs TREES" in p.stderr and "Traceback" not in p.stderr, "change-points without TREES says so in one line", p)

# ---- sibling-scan: text that a fix took out of one record and another still has
SB = T / "sib"
put(SB / "catalog" / "s" / "cases.jsonl", jl([{"id": "S-VAL-A-001", "notes": "use the option -O old_name=4 here"}, {"id": "S-VAL-A-002", "notes": "again the option -O old_name=4 here"},
                                              {"id": "S-VAL-A-003", "notes": "nothing"}]))
git(T, "init", "-q", "sib")
git(SB, "add", "-A")
git(SB, "-c", "commit.gpgsign=false", "commit", "-qm", "one")
put(SB / "catalog" / "s" / "cases.jsonl", (SB / "catalog" / "s" / "cases.jsonl").read_text().replace("use the option -O old_name=4 here", "use the option -O new_name=4 here"))
p = run("sibling-scan.py", SB / "catalog" / "s", "--since", "HEAD", "--verbose")
check(p.returncode == 0 and "removed from S-VAL-A-001" in p.stdout and "still in S-VAL-A-002: notes" in p.stdout and "S-VAL-A-003" not in p.stdout, "sibling-scan names the record that still has the old text", p)

# ---- id-census: a renaming with a merge, a split and a removed case; then what goes wrong in one
IC = T / "ic"


def census(name, files):
    shutil.rmtree(IC, ignore_errors=True)
    for f, text in files.items():
        put(IC / f, text)
    return run("id-census.py", "count", IC, T / f"{name}.tsv")


NAMES = ("old\tnumber\tnew\told_image\tnew_image\treason\nT-OLD-001\t\tT-VAL-DIR-001\t\t\t\nT-OLD-002\t\tT-VAL-DIR-001\t\t\t\n"
         "T-INV-DIR-003\t1\tT-GRD-DIR-003\t\t\t\nT-INV-DIR-003\t2\tT-CHK-DIR-004\t\t\t\nT-OLD-009\t\t-\t\t\tno mistake\n")
put(T / "names.tsv", NAMES)
OLD = {"cases.jsonl": jl([{"id": "T-OLD-001", "notes": "beside T-INV-DIR-003"}, {"id": "T-OLD-009", "notes": "as T-OLD-001"}]),
       "map.tsv": MHEAD + "s\tk\tT-OLD-001,T-OLD-002\t\n", "README.md": "T-OLD-002 and T-OLD-001; images/T-OLD-001/x\n"}
p = census("before", OLD)
check(p.returncode == 0 and "images" not in (T / "before.tsv").read_text() and "README.md\t1\t-\tT-OLD-001\t1" in (T / "before.tsv").read_text(), "id-census counts names, but not in a path", p)
GOOD = {"cases.jsonl": jl([{"id": "T-VAL-DIR-001", "old": ["T-OLD-001", "T-OLD-002"], "notes": "beside T-GRD-DIR-003"}]), "candidates.tsv": cands(("k", "removed", {"old": "T-OLD-009"})),
        "map.tsv": MHEAD + "s\tk\tT-VAL-DIR-001\t\n", "names.tsv": NAMES, "README.md": "T-VAL-DIR-001 and T-VAL-DIR-001; images/T-OLD-001/x\n"}
for what, change, says in (("is right", {}, "OK"), ("left an old name", {"README.md": "T-VAL-DIR-001 and T-OLD-001\n"}, "1 old name(s) left"),
                           ("lost a mention", {"README.md": "T-VAL-DIR-001\n"}, "1 count(s) differ"), ("named the wrong case", {"map.tsv": MHEAD + "s\tk\tT-CHK-DIR-004\t\n"}, "2 count(s) differ")):
    census("after", {**GOOD, **change})
    p = run("id-census.py", "check", T / "before.tsv", T / "after.tsv", T / "names.tsv", "--details", T / "ic.txt")
    check(p.returncode == (says != "OK") and says in p.stdout, f"id-census: a renaming that {what}", p)

shutil.rmtree(T, ignore_errors=True)
print(f"tool tests: {failures} failure(s)")
sys.exit(1 if failures else 0)
