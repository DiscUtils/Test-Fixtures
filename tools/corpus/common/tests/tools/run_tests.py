#!/usr/bin/env python3
"""Minimal tests of the common tools other than driver.py and lint-catalog.py, on a throw-away repository, source cache and plug-in
folder: gitrel (optional plug-in), unmapped-anchors, spec-anchors, coverage, triage-uncovered, follow-includes, find-dups, set-open,
merge, union, packets, variation, change-points, checkpoints, renumber and migrate-variants --map.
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
    return subprocess.run([sys.executable, str(COMMON / tool), *map(str, args)], capture_output=True, text=True, cwd=REPO, env=ENV)


def check(cond, what, p=None):
    global failures
    print(f"{'ok  ' if cond else 'FAIL'} {what}")
    if not cond:
        failures += 1
        if p is not None:
            print(f"     exit {p.returncode}\n{p.stdout[-1500:]}\n{p.stderr[-1500:]}")


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True, capture_output=True)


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
put(CAT / "map.tsv", "list\tkey\tcases\tnot_relevant_reason\nstructs\tdx_root.a|dx_root|0:4\tT-DIR-001\t\n"
    "structs\tdx_root.a|dx_root\tT-DIR-001\t\ncodes\tPR_1|p1|1\tT-DIR-001\t\nnolist\tA|b|c\tT-DIR-001\t\n")
cases = [{"id": "T-DIR-001", "feature": "T-DIR", "scenario": "Hashed directory with one index level", "status": "hypothesis",
          "pointers": ["drv:fs/dir.c:3", "drv:fs/dir.c:5"], "superseded_by": "T-DIR-002"},
         {"id": "T-DIR-002", "feature": "T-DIR", "scenario": "Hashed directory, newer form", "status": "hypothesis",
          "supersedes": "T-DIR-001", "build": {"by": "writer", "writer": "drv driver", "era": "latest"}},
         {"id": "T-DIR-003", "feature": "T-DIR", "scenario": "Old directory form", "status": "hypothesis",
          "build": {"by": "writer", "writer": "drv driver", "era": "older:drv driver v1.1"}},
         {"id": "T-XA-001", "feature": "T-XA", "scenario": "Hashed directory with one index level!", "status": "hypothesis",
          "pointers": ["drv:fs/dir.c:4", "fs/dir.c:5"]}]
put(CAT / "cases.jsonl", jl(cases))
put(CAT / "invariants.jsonl", jl([{"id": "T-INV-DIR-001", "rule": "rec_len stays in the block", "pointers": []}]))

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
check("UNKNOWN-ID codes PR_1|p1|1 T-DIR-001" in p.stdout and "structs" not in p.stdout,
      "--lists-dir: invariant list keys are checked against the same map.tsv and must name invariant IDs", p)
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

# ---- find-dups: scenario/rule text, pointers, decisions, --done
p = run("find-dups.py", CAT / "cases.jsonl", CAT / "invariants.jsonl", "--out", T / "dups.tsv")
check(not p.stdout and len(p.stderr.splitlines()) == 1 and "T-DIR-001\tT-XA-001\tpointers+text" in (T / "dups.tsv").read_text(encoding="utf-8"),
      "find-dups: default output is one summary line, the pairs in a file", p)
p = run("find-dups.py", CAT / "cases.jsonl", CAT / "invariants.jsonl", "--verbose")
check("T-DIR-001\tT-XA-001\tpointers+text" in p.stdout, "find-dups pairs records on scenario text and overlapping pointers", p)
put(CAT / "dups-decided.tsv", "a\tb\tdecision\n")
check(run("find-dups.py", CAT / "cases.jsonl", "--decisions", CAT / "dups-decided.tsv", "--done").returncode == 1,
      "--done exits 1 on an undecided pair")
put(CAT / "dups-decided.tsv", "a\tb\tdecision\nT-XA-001\tT-DIR-001\tkeep-apart\n")
p = run("find-dups.py", CAT / "cases.jsonl", "--decisions", CAT / "dups-decided.tsv", "--done", "--verbose")
check(p.returncode == 0 and "T-XA-001" not in p.stdout, "a decided pair (either order) is left out and --done passes", p)
put(T / "fd.jsonl", jl([{"id": "T-A-001", "feature": "T-A", "scenario": "Sparse file with a hole at the end"},
                        {"id": "T-A-002", "feature": "T-A", "scenario": "Sparse file with a hole at the end."},
                        {"id": "T-B-001", "feature": "T-B", "scenario": "Sparse file with a hole at the start"},
                        {"id": "T-C-001", "feature": "T-C", "scenario": "Journal checksum v3 in the superblock"}]))
p = run("find-dups.py", T / "fd.jsonl", "--verbose")
pairs = [l.split("\t")[:2] for l in p.stdout.splitlines()[1:]]
check(["T-A-001", "T-A-002"] not in pairs and ["T-A-001", "T-B-001"] in pairs and ["T-A-002", "T-B-001"] in pairs and len(pairs) == 2,
      "find-dups skips a same-area pair before scoring and keeps the cross-area ones", p)
check(run("find-dups.py", T / "fd.jsonl", "--all-areas", "--verbose").stdout == run("find-dups.py", T / "fd.jsonl", "--all-areas",
      "--exhaustive", "--verbose").stdout and "T-A-001\tT-A-002" in run("find-dups.py", T / "fd.jsonl", "--all-areas", "--verbose").stdout,
      "--all-areas lists the same-area pair; the candidate filter equals --exhaustive")
put(T / "fd-new.jsonl", jl([{"id": "T-C-002", "feature": "T-C2", "scenario": "Journal checksum v3 in the super block"}]))
p = run("find-dups.py", T / "fd.jsonl", "--new", T / "fd-new.jsonl", "--verbose")
check(p.returncode == 0 and [l.split("\t")[:2] for l in p.stdout.splitlines()[1:]] == [["T-C-001", "T-C-002"]],
      "find-dups --new lists only pairs with a record of the new file", p)

# ---- set-open
put(T / "q.tsv", "T-DIR-003\tWhich writer?\nT-INV-DIR-001\tDoes e2fsck repair it?\n")
shutil.copy(CAT / "cases.jsonl", T / "c.jsonl")
shutil.copy(CAT / "invariants.jsonl", T / "i.jsonl")
p = run("set-open.py", T / "c.jsonl", T / "i.jsonl", "--questions", T / "q.tsv", "--kind", "user", "--unit", "orchestrator")
run("set-open.py", T / "c.jsonl", T / "i.jsonl", "--questions", T / "q.tsv", "--kind", "user", "--unit", "orchestrator")
inv = json.loads((T / "i.jsonl").read_text().splitlines()[0])
check(p.returncode == 0 and inv["open"] == [{"question": "Does e2fsck repair it?", "kind": "user", "unit": "orchestrator"}],
      "set-open adds one open entry per question, across files, once", p)
put(T / "q2.tsv", "T-NOPE-001\tq\n")
check(run("set-open.py", T / "c.jsonl", "--questions", T / "q2.tsv", "--kind", "user", "--unit", "u").returncode == 1,
      "set-open refuses an unknown ID")
put(T / "q3.tsv", "T-DIR-003\tWhich era?\n")
run("set-open.py", T / "c.jsonl", "--questions", T / "q3.tsv", "--kind", "user", "--unit", "u")
p = run("set-open.py", T / "c.jsonl", T / "i.jsonl", "--clear", "T-DIR-003", "1")
d3 = {json.loads(l)["id"]: json.loads(l) for l in (T / "c.jsonl").read_text().splitlines()}["T-DIR-003"]
check(p.returncode == 0 and [e["question"] for e in d3["open"]] == ["Which era?"], "set-open --clear removes the N-th open entry", p)
p = run("set-open.py", T / "c.jsonl", T / "i.jsonl", "--clear", "T-DIR-003", "Which era?")
d3 = {json.loads(l)["id"]: json.loads(l) for l in (T / "c.jsonl").read_text().splitlines()}["T-DIR-003"]
check(p.returncode == 0 and "open" not in d3, "set-open --clear by question text drops the emptied `open` field", p)
check(run("set-open.py", T / "c.jsonl", "--clear", "T-DIR-003", "Which era?").returncode == 1,
      "set-open --clear of an entry that is not there exits 1")

# ---- merge: count check, placeholders, resumable, lint after
put(W / "elab" / "u1" / "out.jsonl", jl([{"id": "T-DIR-004", "scenario": "x", "interacts_with": ["ref:xa/hashed dir"]}]))
put(W / "elab" / "u1" / "log.md", "READ drv:fs/dir.c\nRECORDS 2\n")
put(W / "xref" / "xa-001" / "resolved.tsv", "ref:xa/hashed dir\tT-XA-001\n")
into = T / "m" / "cases.jsonl"
into.parent.mkdir()
shutil.copy(CAT / "cases.jsonl", into)
p = run("merge.py", "--fs", "t", "--into", into, W / "elab" / "u1")
check(p.returncode == 1 and "log.md says 2" in p.stderr, "merge stops when out.jsonl and the log's RECORDS line disagree", p)
put(W / "elab" / "u1" / "log.md", "READ drv:fs/dir.c\nRECORDS 1\n")
p = run("merge.py", "--fs", "t", "--into", into, W / "elab" / "u1")
got = {json.loads(l)["id"]: json.loads(l) for l in into.read_text().splitlines()}
check(got["T-DIR-004"]["interacts_with"] == ["T-XA-001"] and (W / "elab" / "u1" / "MERGED").is_file()
      and "1 placeholder(s) resolved" in p.stderr, "merge adds the records and resolves the placeholder", p)
check("T-DIR-004" in got["T-XA-001"].get("interacts_with", []), "merge ends with lint --fix-symmetric (the mirror is added)", p)
p = run("merge.py", "--fs", "t", "--into", into, W / "elab" / "u1")
check("already merged" in p.stderr and not (W / "merge.lock").exists(), "a rerun skips merged units and leaves no lock", p)

put(W / "elab" / "u2" / "out.jsonl", jl([{"id": "T-DIR-005", "scenario": "x", "notes": "n", "interacts_with": ["T-DIR-004", "ref:quota/a limit"]}]))
put(W / "elab" / "u2" / "log.md", "RECORDS 1\n")
put(W / "xref-held.tsv", "ref:quota/a limit\tquota\telab/u2\n")
p = run("merge.py", "--fs", "t", "--into", into, W / "elab" / "u2")
got = {json.loads(l)["id"]: json.loads(l) for l in into.read_text().splitlines()}["T-DIR-005"]
check(got["interacts_with"] == ["T-DIR-004"] and got["notes"] == "n (cross-area quota: a limit)", "merge turns a held reference into a note", p)

# ---- union
put(T / "p1.jsonl", jl([{"id": "P1-1", "feature": "T-DIR", "scenario": "Hashed directory with two levels", "anchors": ["a|b|c"]},
                        {"id": "P1-2", "feature": "T-DIR", "scenario": "Empty directory", "anchors": ["d|e|f"],
                         "interacts_with": ["P1-1"]}]))
put(T / "p2.jsonl", jl([{"id": "P2-1", "feature": "T-DIR", "scenario": "Hashed directory, two index levels", "anchors": ["a|b|c", "x|y|z"]},
                        {"id": "P2-2", "feature": "T-DIR", "scenario": "Inline directory", "anchors": ["g|h|i"]}]))
p = run("union.py", "--fs", "t", "--pass1", T / "p1.jsonl", "--pass2", T / "p2.jsonl", "--out", T / "u.jsonl",
        "--existing", CAT / "cases.jsonl", "--report", T / "u.tsv")
u = {json.loads(l)["id"]: json.loads(l) for l in (T / "u.jsonl").read_text().splitlines()}
check(sorted(u) == ["T-DIR-004", "T-DIR-005", "T-DIR-006"] and u["T-DIR-004"]["anchors"] == ["a|b|c", "x|y|z"]
      and u["T-DIR-005"]["interacts_with"] == ["T-DIR-004"] and "matched" not in p.stderr and "recall.tsv" in p.stderr,
      "union matches by anchor key and text, prints no recall of its own, allocates IDs after the existing ones", p)
put(T / "p1b.jsonl", jl([{"id": "P1-1", "feature": "T-DIR", "scenario": "Directory with a deleted entry"},
                         {"id": "P1-2", "feature": "T-DIR", "scenario": "Directory with a deleted entry", "anchors": ["a|b|c"]}]))
put(T / "p2b.jsonl", jl([{"id": "P2-1", "feature": "T-DIR", "scenario": "Directory with a deleted entry."},
                         {"id": "P2-2", "feature": "T-DIR", "scenario": "Directory with one deleted entry", "anchors": ["q|r|s"]}]))
p = run("union.py", "--fs", "t", "--pass1", T / "p1b.jsonl", "--pass2", T / "p2b.jsonl", "--out", T / "ub.jsonl", "--report", T / "ub.tsv")
rep = (T / "ub.tsv").read_text().splitlines()
check(p.returncode == 0 and "matched\tP1-1\tP2-1\tT-DIR-001" in rep[1] and sorted(r.split("\t")[0] for r in rep[1:]) == ["matched", "only-pass-1", "only-pass-2"],
      "union matches an anchorless pair on near-equal text only, never an anchored stub without a shared key", p)

check(len(p.stderr.splitlines()) == 1 and not p.stdout, "union: default output is one summary line", p)

# ---- assemble-stubs --seed, number-stubs, usage-report
S2, W2 = REPO / "catalog" / "s2", REPO / ".corpus-work" / "s2"
put(S2 / "cases.jsonl", "")
put(W2 / "dups" / "d1" / "merged.jsonl", jl([
    {"id": "S2-DIR-001", "feature": "S2-DIR", "area": "dir", "kind": "case", "scenario": "a form", "mistake": "m", "anchors": ["a|b|c"], "pointers": ["p:1"]},
    {"id": "S2-INV-DIR-001", "feature": "S2-DIR", "area": "dir", "kind": "invariant", "scenario": "a rule", "mistake": "m", "pointers": ["p:2"]}]))
p = run("assemble-stubs.py", "--fs", "s2", "--name", "b1", W2 / "dups" / "d1", "--seed")
check(p.returncode == 2 and "without a class" in p.stderr and not (S2 / "invariants.jsonl").exists(), "assemble-stubs --seed refuses a rule that had no reader test", p)
CL = W2 / "classes.tsv"
put(CL, "id\tclass\tverdict\twhy\tkept_instead\nS2-INV-DIR-001\treads-wrong\tkeep\tw\t\n")
p = run("assemble-stubs.py", "--fs", "s2", "--name", "b1", W2 / "dups" / "d1", "--classes", CL, "--seed")
sc = [json.loads(l) for l in (S2 / "cases.jsonl").read_text().splitlines()]
si = [json.loads(l) for l in (S2 / "invariants.jsonl").read_text().splitlines()]
check(p.returncode == 0 and "kind" not in sc[0] and "feature" in sc[0] and "feature" not in si[0] and "kind" not in si[0]
      and si[0]["rule"] == "a rule" and "scenario" not in si[0], "assemble-stubs --seed writes only the fields lint accepts in each file", p)
p = run("lint-catalog.py", S2 / "cases.jsonl")
check(p.returncode == 0, "the seeded case stub passes lint", p)
p = run("lint-catalog.py", S2 / "invariants.jsonl")
check(p.returncode == 0, "the seeded invariant stub passes lint", p)
ch = (W2 / "stubs" / "chunks-b1.tsv").read_text().splitlines()
check(ch == ["dir-1\tdir\t1", "inv-dir-1\tdir\t1"] and (W2 / "stubs" / "elab-inv-dir-1.jsonl").is_file(),
      "assemble-stubs chunks the invariant stubs too (elab-inv-<area>-<n>)", p)
p = run("assemble-stubs.py", "--fs", "s2", "--name", "b1", W2 / "dups" / "d1", "--classes", CL, "--seed")
check(p.returncode == 2 and "--force" in p.stderr, "assemble-stubs --seed refuses a stub already seeded", p)
p = run("assemble-stubs.py", "--fs", "s2", "--name", "b1", W2 / "dups" / "d1", "--classes", CL, "--seed", "--force")
check(p.returncode == 0 and len((S2 / "cases.jsonl").read_text().splitlines()) == 1
      and len((S2 / "invariants.jsonl").read_text().splitlines()) == 1, "assemble-stubs --force --seed skips the IDs already seeded", p)
put(W2 / "dups" / "d2" / "merged.jsonl", jl([{"feature": "S2-DIR", "area": "dir", "scenario": "no id here"}]))
p = run("assemble-stubs.py", "--fs", "s2", "--name", "b2", W2 / "dups" / "d2")
check(p.returncode == 2 and "Traceback" not in p.stderr and "no id here" in p.stderr, "assemble-stubs reports a stub without an id, not a KeyError", p)

for u, stubs, rows in (("v1", [{"id": "V-vol-1", "feature": "S2-DIR", "area": "dir", "scenario": "x", "mistake": "m", "interacts_with": ["I-res-1"]}],
                        "object\tdim\tclass\tcol4\tcol5\tids\nvol\td\tc\t\t\tV-vol-1\n"),
                       ("i1", [{"id": "I-res-1", "feature": "S2-DIR", "area": "dir", "scenario": "y", "mistake": "m", "interacts_with": ["V-vol-1"]}], None)):
    put(W2 / "units" / u / "stubs.jsonl", jl(stubs))
    if rows:
        put(W2 / "units" / u / "rows.tsv", rows)
nargs = ("number-stubs.py", "--fs", "s2", "--out", W2 / "dups" / "num", W2 / "units" / "v1", W2 / "units" / "i1")
p = run(*nargs)
ms = [json.loads(l) for l in (W2 / "dups" / "num" / "merged.jsonl").read_text().splitlines()]
check(p.returncode == 0 and [m["interacts_with"] for m in ms] == [[ms[1]["id"]], [ms[0]["id"]]]
      and ms[0]["id"].startswith("S2-DIR-") and ms[0]["id"] in (W2 / "units" / "v1" / "rows.tsv").read_text(),
      "number-stubs numbers across units with one map (interacts_with and rows.tsv follow)", p)
p = run(*nargs)
check(p.returncode == 2 and "ids.tsv" in p.stderr, "number-stubs refuses a second run over an existing ids.tsv", p)
put(W2 / "units" / "i2" / "stubs.jsonl", jl([{"id": "I-res-2", "feature": "S2-DIR", "area": "dir", "scenario": "z", "mistake": "m", "interacts_with": ["V-nope-9"]}]))
p = run("number-stubs.py", "--fs", "s2", "--out", W2 / "dups" / "num2", W2 / "units" / "i2")
check(p.returncode == 2 and "V-nope-9" in p.stderr, "number-stubs reports an interacts_with to an unknown provisional ID", p)

put(W2 / "units" / "m1" / "out.jsonl", jl([{"id": "K-m1-1", "feature": "S2-MAP", "area": "dir", "scenario": "z", "mistake": "m"}]))
p = run("number-stubs.py", "--fs", "s2", "--out", W2 / "dups" / "num-map", W2 / "units" / "m1")
check(p.returncode == 0 and "K-m1-1\tS2-MAP-001" in (W2 / "dups" / "num-map" / "ids.tsv").read_text(),
      "number-stubs takes the stubs of a map unit's out.jsonl", p)
put(W2 / "dups" / "h1" / "merged.jsonl", jl([{"id": "S2-MAP-090", "feature": "S2-MAP", "area": "dir", "scenario": "the reader may stop", "mistake": "m"}]))
p = run("assemble-stubs.py", "--fs", "s2", "--name", "h1", W2 / "dups" / "h1", "--seed")
check(p.returncode == 2 and "hedging word" in p.stderr, "assemble-stubs refuses a hedged scenario before it writes", p)

put(W2 / "units" / "i3" / "stubs.jsonl", jl([{"id": "I-res-3", "feature": "S2-DIR", "area": "dir", "scenario": "z"}]))
p = run("number-stubs.py", "--fs", "s2", "--out", W2 / "dups" / "num3", W2 / "units" / "i3")
check(p.returncode == 2 and "I-res-3 has no mistake" in p.stderr, "number-stubs refuses a stub without a mistake", p)

# ---- the reader test's prunes, chunks across features, apply-pass-review, case-to-rule, results-check
stub = lambda i, feature, kind="case", **kw: {"id": i, "feature": feature, "area": "dir", "kind": kind, "scenario": f"text {i}", "mistake": "m", "pointers": ["p:1"], **kw}  # noqa: E731
put(W2 / "dups" / "d3" / "merged.jsonl", jl([stub(f"S2-{f}-{n:03d}", f"S2-{f}") for f in ("HASH", "LIN") for n in range(11, 18)]
                                            + [stub(f"S2-INV-DIR-{n:03d}", "S2-DIR", "invariant") for n in (12, 13)]))
put(W2 / "c1.tsv", "S2-INV-DIR-012\tno-effect\tprune\twhy\tS2-INV-DIR-001\nS2-INV-DIR-013\twrite-only\tprune\twhy\t\n")
put(W2 / "c2.tsv", "id\tclass\tverdict\twhy\tkept_instead\nS2-INV-DIR-013\treads-wrong\tkeep\tafter all\t\n")
p = run("assemble-stubs.py", "--fs", "s2", "--name", "b3", W2 / "dups" / "d3", "--classes", W2 / "c1.tsv", W2 / "c2.tsv", "--chunk", "10", "--seed")
ch = (W2 / "stubs" / "chunks-b3.tsv").read_text().splitlines()
check(p.returncode == 0 and ch == ["dir-3\tdir\t7", "dir-4\tdir\t7", "inv-dir-3\tdir\t1"], "assemble-stubs fills chunks across an area's features", p)
check("S2-INV-DIR-012" not in (S2 / "invariants.jsonl").read_text() and "S2-INV-DIR-013" in (S2 / "invariants.jsonl").read_text()
      and (S2 / "pruned.tsv").read_text().splitlines()[1:] == ["S2-INV-DIR-012\tno-effect\ttext S2-INV-DIR-012\twhy\tS2-INV-DIR-001"],
      "a pruned rule goes to pruned.tsv only; a later classes file puts one back", p)
put(W2 / "units" / "i4" / "stubs.jsonl", jl([{**stub("I-res-4", "S2-DIR", "invariant")}]))
(S2 / "invariants.jsonl").write_text("".join(l + "\n" for l in (S2 / "invariants.jsonl").read_text().splitlines() if "S2-INV-DIR-013" not in l))
p = run("number-stubs.py", "--fs", "s2", "--out", W2 / "dups" / "num4", W2 / "units" / "i4")
check(p.returncode == 0 and "S2-INV-DIR-013" in (W2 / "dups" / "num4" / "ids.tsv").read_text(), "a pruned stub's ID (012) is not given out again", p)
put(W2 / "stubs" / "b9-recipe.jsonl", jl([stub("S2-DIR-500", "S2-DIR", "recipe")]))
put(W2 / "units" / "v1" / "stubs.jsonl", jl([stub("V-dir-1", "S2-DIR")]))
p = run("number-stubs.py", "--fs", "s2", "--out", W2 / "dups" / "num5", W2 / "units" / "v1")
check(p.returncode == 0 and "S2-DIR-501" in (W2 / "dups" / "num5" / "ids.tsv").read_text(), "a recipe stub's ID is not given out again", p)
(W2 / "stubs" / "b9-recipe.jsonl").unlink()
put(W2 / "dups" / "d4" / "merged.jsonl", jl([{**stub("S2-DIR-090", "S2-DIR"), "mistake": " "}]))
p = run("assemble-stubs.py", "--fs", "s2", "--name", "b4", W2 / "dups" / "d4")
check(p.returncode == 2 and "S2-DIR-090" in p.stderr, "assemble-stubs refuses a case without a mistake", p)

E1 = W2 / "enumerate" / "P1-dir"
put(E1 / "out.jsonl", jl([stub("P1-1", "S2-DIR"), stub("P1-2", "S2-DIR"), {**stub("P1-3", "S2-DIR", "recipe"), "mistake": ""}]))
p = run("apply-pass-review.py", E1)
check(p.returncode == 0 and "not re-reviewed" in p.stdout and len((E1 / "reviewed.jsonl").read_text().splitlines()) == 3, "apply-pass-review copies a pass no sample drew", p)
check(run("apply-pass-review.py", "--check", E1 / "out.jsonl").returncode == 0, "apply-pass-review --check passes whole stubs")
put(T / "bare.jsonl", jl([{**stub("P1-1", "S2-DIR"), "mistake": ""}, {**stub("P1-2", "S2-DIR"), "scenario": "as ref:xa/thing"}]))
p = run("apply-pass-review.py", "--check", T / "bare.jsonl")
check(p.returncode == 1 and "P1-1: no mistake" in p.stdout and "P1-2: holds a ref:" in p.stdout, "apply-pass-review --check names a stub without a mistake or with a ref:", p)
RV = E1.parent / "P1-dir.re-review-1"
RV.mkdir()
check(run("apply-pass-review.py", E1).returncode == 2, "apply-pass-review refuses an unfinished review")
put(RV / "drop.tsv", "key\treason\nP1-1\tan option\n")
put(RV / "kind.tsv", "P1-2\tinvariant\n")
put(RV / "missing.jsonl", jl([stub("P1-4", "S2-DIR")]))
p = run("apply-pass-review.py", E1)
check(p.returncode == 0 and [(s["id"], s["kind"]) for s in map(json.loads, (E1 / "reviewed.jsonl").read_text().splitlines())]
      == [("P1-2", "invariant"), ("P1-3", "recipe"), ("P1-4", "case")], "apply-pass-review drops, sorts and adds", p)
put(RV / "missing.jsonl", jl([stub("P1-2", "S2-DIR")]))
p = run("apply-pass-review.py", E1)
check(p.returncode == 2 and "used 2 times" in p.stderr, "apply-pass-review refuses a key used twice", p)

put(T / "leads.tsv", "S2-HASH-011\tthe rule\tthe mistake\nS2-HASH-012\tr\tm\n")
put(T / "lc.tsv", "S2-HASH-011\treads-wrong\tkeep\tw\t\nS2-HASH-012\tno-effect\tprune\tw\t\n")
p = run("case-to-rule.py", "--fs", "s2", "--out", W2 / "dups" / "moved-1", T / "leads.tsv", "--classes", T / "lc.tsv")
c = {r["id"]: r for r in map(json.loads, (S2 / "cases.jsonl").read_text().splitlines())}["S2-HASH-011"]
r = {r["id"]: r for r in map(json.loads, (S2 / "invariants.jsonl").read_text().splitlines())}.get("S2-INV-HASH-001")
check("S2-HASH-012" in p.stdout and p.returncode == 0 and (c["status"], c["moved_to"]) == ("retired", "S2-INV-HASH-001") and r and r["rule"] == "the rule", "case-to-rule numbers the rule and retires the case", p)
p = run("lint-catalog.py", S2 / "cases.jsonl", S2 / "invariants.jsonl")
check(p.returncode == 0, "both files pass lint after case-to-rule", p)
p = run("assemble-stubs.py", "--fs", "s2", "--name", "m1", W2 / "dups" / "moved-1")
check(p.returncode == 0 and "mistake" in (W2 / "stubs" / "elab-inv-dir-4.jsonl").read_text(), "its folder goes through assemble-stubs without --seed or --classes", p)
p = run("case-to-rule.py", "--fs", "s2", "--out", W2 / "dups" / "moved-2", T / "leads.tsv", "--classes", T / "lc.tsv")
check(p.returncode == 2 and "no live case" in p.stderr, "case-to-rule refuses a retired case", p)

G1 = W2 / "elaborate" / "dir-2"
put(G1 / "given.jsonl", jl([{"id": f"S2-LIN-{n:03d}"} for n in (11, 12, 13)]))
put(G1 / "out.jsonl", jl([{"id": "S2-LIN-011"}]))
put(G1 / "results.tsv", "S2-LIN-011\tok\nS2-LIN-012\trule: a check\n")
p = run("results-check.py", G1 / "out.jsonl")
check(p.returncode == 1 and "2 problem(s)" in p.stdout and "S2-LIN-013: no line" in p.stdout, "results-check names a stub without a result and an unlisted lead", p)
put(G1 / "results.tsv", "S2-LIN-011\tok\nS2-LIN-012\trule: a check\nS2-LIN-013\tunbuildable: no\n")
put(G1 / "invariant-leads.md", "S2-LIN-012\tr\tm\n")
put(G1 / "out.jsonl", jl([{"id": "S2-LIN-011"}, {"id": "S2-LIN-013"}]))
check(run("results-check.py", G1 / "out.jsonl").returncode == 0, "results-check passes a unit that accounts for every stub")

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
put(CAT / "variation.tsv", "object\tdimension\tclass\tkind\tbasis\tids\ndirectory\tlength-count\ttypical: one\tcase\tx\tT-DIR-001\n")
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
    f"directory\t{d}\ttypical: x\tcase\tdrv driver\tT-DIR-001\n" for d in dims)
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
put(CAT / "variation.tsv", bad + "directory\tlength-count\ttypical: x\tcase\tdrv driver\tT-DIR-001\n")
p = run("variation.py", "--fs", "t", "--check", "--verbose")
check(p.returncode == 1 and "damage-interrupted: no row for this dimension" in p.stdout and "is also on line" in p.stdout
      and (CAT / "variation.tsv").read_text(encoding="utf-8") == bad + "directory\tlength-count\ttypical: x\tcase\tdrv driver\tT-DIR-001\n",
      "variation --check reports the lint's problems and a repeated row, and leaves the table as it is", p)

# ---- change-points and checkpoints (plug-in with TREES)
# the plug-in's cut-off v1.1 is overridden by survey.cutoff (v1.0) in sources.json
put(PLUG / "corpus-t" / "scripts" / "plugin.py", "TREES = {'drv': {'re': r'^v1\\.\\d+$', 'cutoff': 'v1.1', 'prefix': ''}}\n")
put(W / "ledger-candidates.jsonl", jl([{"case": "T-DIR-002", "what": "hash was signed before v1.2", "pointers": ["fs/dir.c:1"]}]))
p = run("change-points.py", "--fs", "t", "--list-candidates")
h = p.stdout.split("\t")[0]
check(p.returncode == 0 and "\tM\t" in p.stdout, "change-points lists candidates with their change marker", p)
keys = {"change_points": [{"id": "T-CP-001", "change_key": "dir form", "kind": "new layout", "what": "w",
                           "past_cases": ["T-DIR-001", "T-DIR-003"], "current_cases": ["T-DIR-002"], "at": ["v1.2"],
                           "candidates": [h], "older_form": [{"from": "<= v1.0", "to": "v1.1", "writer": "drv driver"}]}]}
put(T / "keys.json", json.dumps({"change_points": [dict(keys["change_points"][0], past_cases=["T-DIR-001"])]}))
p = run("change-points.py", "--fs", "t", "--keys", T / "keys.json", "--out", T / "cp", "--src-root", SRC)
check(p.returncode == 1 and "T-DIR-003 is in no change point" in p.stderr, "a past form (older: era) in no change point fails", p)
put(T / "keys.json", json.dumps(keys))
p = run("change-points.py", "--fs", "t", "--keys", T / "keys.json", "--out", T / "cp", "--src-root", SRC)
cp = json.loads((T / "cp" / "out.jsonl").read_text().splitlines()[0]) if p.returncode == 0 else {}
check(p.returncode == 0 and cp["older_form"]["drv"]["needs_release_in"] == [{"from": "v1.0", "to": "v1.1", "writers": ["drv driver"]},
      {"from": "v1.1", "to": "v1.1", "writers": ["drv driver"]}] and not cp["discrepancies"],
      "change-points: ranges from the older: era and the keys file, release order from the plug-in's TREES, "
      "cut-off from survey.cutoff", p)
p = run("change-points.py", "--fs", "t", "--out", T / "cp-default", "--src-root", SRC)
check(p.returncode == 1 and "change-keys.json" in (p.stderr + p.stdout), "change-points: --keys defaults to catalog/<fs>/change-keys.json", p)
p = run("checkpoints.py", "--fs", "t", "--change-points", T / "cp", "--out", T / "checkpoints.json", "--src", SRC)
ck = json.loads((T / "checkpoints.json").read_text()) if p.returncode == 0 else {}
check(p.returncode == 0 and [r["release"] for r in ck["releases"]] == ["v1.0", "v1.1"] and ck["to_fetch"] == [{"source": "drv", "tag": "v1.0"}, {"source": "drv", "tag": "v1.1"}],
      "checkpoints: the cut-off plus one release per range; uncached tags to fetch", p)
(PLUG / "corpus-t" / "scripts" / "plugin.py").unlink()
p = run("change-points.py", "--fs", "t", "--keys", T / "keys.json", "--out", T / "cp")
check(p.returncode == 2 and "needs TREES" in p.stderr and "Traceback" not in p.stderr, "change-points without TREES says so in one line", p)

# ---- renumber: retired deleted, 001..N per prefix, token-exact single-pass replacement; a mention of a deleted record goes to its
# successor or becomes a neutral phrase, a dangling ID too; the post-check; the id-map outside the catalog
RC = REPO / "catalog" / "r"
RW = REPO / ".corpus-work" / "r"


def rec(rid, **kw):
    return dict({"id": rid, "status": "hypothesis", "scenario": "s " + rid}, **kw)


def renumber_fixture():
    shutil.rmtree(RC, ignore_errors=True)
    shutil.rmtree(RW, ignore_errors=True)
    # live DIR: 001 003 005 010 -> 001 002 003 004; deleted 002 (successor 003), 004 (no successor: its number is reused by old 010)
    put(RC / "cases.jsonl", jl([
        rec("R-BIG-007"), rec("R-BIG-1001"),
        rec("R-DIR-001", notes="Same as R-DIR-003, R-DIR-0050 is a ghost, R-DIR-* stays, R-DIR-002 is merged, R-DIR-004 is gone"),
        rec("R-DIR-002", status="retired", retired_reason="duplicate", moved_to="R-DIR-003", scenario="Old twin of three"),
        rec("R-DIR-003", interacts_with=["R-DIR-002", "R-DIR-005", "R-XA-001", "R-DIR-004"], supersedes="R-DIR-002", moved_to="R-DIR-002"),
        rec("R-DIR-004", status="retired", retired_reason="out-of-scope", moved_to=None,
            scenario='Directory with a "quoted" hashed index and long names in the leaf block'),
        rec("R-DIR-005", interacts_with=["R-DIR-003", "R-DIR-002"], build={"by": "field-edit", "base": "R-DIR-002", "edits": []}),
        rec("R-DIR-010", notes="old R-DIR-005 became R-DIR-003; R-DIR-004 had a dup", build={"by": "field-edit", "base": "R-DIR-004"}),
        rec("R-XA-001", requires=[{"case": "R-DIR-002"}, {"case": "R-DIR-005"}, {"case": "R-DIR-003"}], excludes=[{"case": "R-DIR-004"}],
            interacts_with=["R-DIR-003", "R-DIR-777"])]))
    put(RC / "invariants.jsonl", jl([rec("R-INV-DIR-004", applies_to_cases=["R-DIR-002", "R-DIR-010"], notes="see R-INV-DIR-009"),
                                     rec("R-INV-DIR-009", status="retired", scenario=None, rule="A leaf block MUST end with a terminator entry, always, no matter")]))
    put(RC / "ledger.jsonl", jl([{"id": "R-V-001", "cases": ["R-DIR-005", "R-DIR-004"], "notes": "x"}]))
    put(RC / "map.tsv", "list\tkey\tcases\tnot_relevant_reason\nstructs\ta|b|1\tR-DIR-004, R-DIR-005\t\nstructs\ta|b|2\tR-DIR-004\t\n"
        "structs\ta|b|3\tR-DIR-004\tkept: R-DIR-004 reason\nstructs\ta|b|4\tR-DIR-010\t\nstructs\ta|b|5\tR-DIR-002, R-DIR-003\t\n")
    put(RC / "variation.tsv", "object\tdimension\tclass\tkind\tbasis\tids\nd\tlength-count\ttypical: x\tcase\tp\tR-DIR-004,R-DIR-010\n"
        "d\tordering\ttypical: y\tcase\tsee R-DIR-004\tR-DIR-004\n")
    put(RC / "dups-decided.tsv", "a\tb\tdecision\nR-DIR-001\tR-DIR-002\tkeep-apart\nR-DIR-005\tR-DIR-010\tkeep-apart\n")
    put(RC / "traces" / "t.md", "# t\nR-DIR-005 then R-DIR-010; R-DIR-004 is deleted; R-XA-777 never was.\r\nend\n")
    put(RC / "README.md", "Features: R-DIR, R-XA-001\n")


def jrecs(path):
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def tree(root):
    return {p2.relative_to(root).as_posix(): p2.read_bytes() for p2 in root.rglob("*") if p2.is_file()}


renumber_fixture()
before = tree(RC)
p = run("renumber.py", RC, "--dry-run", "--report", T / "rn-dry.txt")
check(p.returncode == 0 and p.stdout.strip() == "renumber r (dry run): 9 live, 3 deleted, 6 renamed, 16 links removed, 3 to successor, 9 neutral (2 dangling)"
      and before == tree(RC) and not RW.exists() and "RENAMED\tR-DIR-005\tR-DIR-003" in (T / "rn-dry.txt").read_text(encoding="utf-8"),
      "renumber --dry-run prints the counts, changes nothing, writes no id-map, and the report lists the renames", p)
p = run("renumber.py", RC, "--report", T / "rn.txt")
cs = {c["id"]: c for c in jrecs(RC / "cases.jsonl")}
inv = jrecs(RC / "invariants.jsonl")
check(p.returncode == 0 and p.stdout.strip() == "renumber r: 9 live, 3 deleted, 6 renamed, 16 links removed, 3 to successor, 9 neutral (2 dangling)"
      and len(p.stdout.splitlines()) == 1, "renumber: the default output is one line with the counts", p)
check(sorted(cs) == ["R-BIG-001", "R-BIG-002", "R-DIR-001", "R-DIR-002", "R-DIR-003", "R-DIR-004", "R-XA-001"]
      and [c["id"] for c in jrecs(RC / "cases.jsonl")] == sorted(cs) and [i["id"] for i in inv] == ["R-INV-DIR-001"],
      "renumber deletes retired records, numbers each prefix 001..N in the order of the old numbers, pads to 3 digits, keeps the sort")
# the collision case: old 003 is now 002 and old 010 is now 004, so a deleted ID must not keep its number
note1 = cs["R-DIR-001"]["notes"]
check(note1 == "Same as R-DIR-002, an unknown case is a ghost, R-DIR-* stays, R-DIR-002 is merged, "
      "a removed case (Directory with a quoted hashed index ...) is gone",
      "renumber: a deleted ID in prose never keeps a number that now names another record (collision): no successor gives a neutral "
      "phrase, a successor gives its new ID, a dangling ID is neutral, a wildcard is not an ID")
check(cs["R-DIR-004"]["notes"] == "old R-DIR-003 became R-DIR-002; a removed case (Directory with a quoted hashed index ...) had a dup"
      and cs["R-DIR-004"]["build"]["base"] == "a removed case (Directory with a quoted hashed index ...)"
      and cs["R-DIR-003"]["build"]["base"] == "R-DIR-002",
      "renumber replaces in one pass (old 005 to 003 and old 003 to 002 do not chain), puts a successor into a scalar field and a "
      "phrase where there is none")
check(cs["R-DIR-002"]["interacts_with"] == ["R-DIR-003", "R-XA-001"] and cs["R-DIR-003"]["interacts_with"] == ["R-DIR-002"],
      "renumber: a list entry for a deleted record with a successor is replaced by it, or removed when it is the record itself; "
      "an entry without successor is removed")
check(cs["R-DIR-002"]["supersedes"] is None and "moved_to" not in cs["R-DIR-002"],
      "renumber nulls supersedes and drops moved_to when they name a deleted record")
import importlib.util as _ilu
_spec = _ilu.spec_from_file_location("renumber_mod", str(Path(__file__).resolve().parents[2] / "renumber.py"))
_rn = _ilu.module_from_spec(_spec); _spec.loader.exec_module(_rn)
check([m.group() for m in _rn.TOKEN.finditer("| **R-DIR-005** x R-DIR-00* y R-DIR-1-b (R-DIR-012)")] == ["R-DIR-005", "R-DIR-012"],
      "renumber: an ID in Markdown bold (**ID**) is a reference; a single trailing * is a wildcard and is left alone")
check(cs["R-XA-001"]["requires"] == [{"case": "R-DIR-003"}, {"case": "R-DIR-002"}] and cs["R-XA-001"]["excludes"] == []
      and cs["R-XA-001"]["interacts_with"] == ["R-DIR-002"] and inv[0]["applies_to_cases"] == ["R-DIR-002", "R-DIR-004"]
      and inv[0]["notes"] == "see a removed invariant (A leaf block MUST end with ...)"
      and jrecs(RC / "ledger.jsonl")[0]["cases"] == ["R-DIR-003"],
      "renumber: {case} entries and lists take the successor (no duplicate), lose an entry that has no successor or is a dangling ID; "
      "an invariant is a removed invariant with the first words of its rule; an emptied list stays []")
mp = (RC / "map.tsv").read_text(encoding="utf-8")
check(mp == "list\tkey\tcases\tnot_relevant_reason\nstructs\ta|b|1\tR-DIR-003\t\nstructs\ta|b|3\t\tkept: a removed case (Directory with a quoted hashed index ...) reason\n"
      "structs\ta|b|4\tR-DIR-004\t\nstructs\ta|b|5\tR-DIR-002\t\n",
      "renumber removes a deleted entry from a TSV id column, replaces one by its successor without a duplicate, drops a map row left "
      "with no case, and puts the phrase into a reason cell")
vt = (RC / "variation.tsv").read_text(encoding="utf-8").splitlines()
check(vt[1].endswith("\tR-DIR-004") and vt[2].endswith("\tsee a removed case (Directory with a quoted hashed index ...)\t"),
      "renumber leaves an emptied variation ids cell empty and neutralises the mention next to it")
check((RC / "dups-decided.tsv").read_text(encoding="utf-8") == "a\tb\tdecision\nR-DIR-003\tR-DIR-004\tkeep-apart\n",
      "renumber drops a dups-decided row that names a deleted record")
tr = (RC / "traces" / "t.md").read_bytes().decode("utf-8")
check(tr == "# t\nR-DIR-003 then R-DIR-004; a removed case (Directory with a quoted hashed index ...) is deleted; an unknown case never was.\r\nend\n",
      "renumber rewrites a trace, keeps its line endings, and neutralises a deleted and a dangling ID")
rp = (T / "rn.txt").read_text(encoding="utf-8")
check("SUCCESSOR\tcases.jsonl:3\tR-DIR-002 -> R-DIR-002" in rp and "NEUTRAL\tcases.jsonl:3\tR-DIR-004 -> a removed case (Directory" in rp
      and "DANGLING\ttraces/t.md:2\tR-XA-777 -> an unknown case" in rp
      and "REMOVED\tdups-decided.tsv:2\tR-DIR-002 (row of dups-decided.tsv dropped)" in rp
      and "REMOVED\tcases.jsonl:9\tR-DIR-777 (list interacts_with)" in rp,
      "renumber reports each successor and neutral rewrite, a dropped row and a removed list entry, with the line as before the run")
idm = (RW / "id-map.tsv").read_text(encoding="utf-8").splitlines()
check(idm[0] == "old\tnew\tkind" and "R-DIR-005\tR-DIR-003\trenamed" in idm and "R-DIR-001\tR-DIR-001\trenamed" in idm
      and "R-DIR-002\tR-DIR-002\tsuccessor" in idm and "R-DIR-004\t-\tneutral" in idm and "R-XA-777\t-\tdangling" in idm
      and "R-DIR-0050\t-\tdangling" in idm and "R-BIG-1001\tR-BIG-002\trenamed" in idm
      and not (RC / "id-map.tsv").exists() and not list(RC.glob("*.tmp")),
      "renumber writes the id-map (old, new, kind) under <root>/.corpus-work/<fs>/, never into the catalog")
renumber_fixture()
before = tree(RC)
p = run("renumber.py", RC, "--strict")
check(p.returncode == 1 and "without a successor" in p.stderr and tree(RC) == before,
      "renumber --strict exits 1 on a mention without successor and writes nothing", p)

# the post-check: a token of a known prefix that names no live record fails the run and nothing is written
spec = importlib.util.spec_from_file_location("renumber", COMMON / "renumber.py")
rn = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rn)
st_ = rn.number_ids([("R-DIR-001", True, {}), ("R-DIR-002", False, {"scenario": "gone"})])
try:
    rn.post_check({"x.md": "see R-DIR-002 and R-DIR-001 and R-OTHER-001"}, st_)
    ok = False
except rn.Fail as e:
    ok = e.code == 1 and "x.md:1 R-DIR-002" in str(e) and "R-OTHER" not in str(e)
check(ok, "renumber post-check: a deleted or unknown ID of a known prefix fails with exit 1; a token of an unknown prefix is ignored")
rn.substitute = lambda text, st, where_of, json_text=False: text   # a rewrite that forgets to neutralise
renumber_fixture()
before = tree(RC)
try:
    rn.run(argparse.Namespace(catalog=str(RC), root=str(REPO), dry_run=False, report=None, strict=False, follow=[], keep_map=False, leave_outside=False))
    ok = False
except rn.Fail as e:
    ok = e.code == 1 and "name no live record" in str(e)
check(ok and tree(RC) == before and not RW.exists(), "renumber: a failed post-check writes nothing, neither the catalog nor the id-map")

# short forms of IDs: refused with file and line, in the catalog, the format's skill and the --follow files; not in a retired record
SK = REPO / ".claude" / "skills" / "corpus-r"
renumber_fixture()
put(RC / "traces" / "s.md", "R-DIR-003, -005 and DIR-010/005\nINV-DIR-004; see (010), 5010 or 0.010\nbytes 0x010, name f..010, R-XA-001 (2010), 2 081 280 bytes\n")
put(RC / "map.tsv", "list\tkey\tcases\tnot_relevant_reason\ntests\t010|no-damage\tR-DIR-001\t\n")
put(RC / "break-order.tsv", "id\treason\nR-DIR-001\tlike XA-001\n")
put(SK / "x.py", "# ---- 003..005: sizes\ndef sid(n):\n    return f'R-DIR-{n:03d}'\n")
before = tree(RC)
p = run("renumber.py", RC, "--dry-run")
got = [tuple(l.split("\t")[:4]) for l in (RW / "short-forms.tsv").read_text(encoding="utf-8").splitlines()[1:]]
want = [("break-order.tsv", "2", "area", "XA-001"), ("traces/s.md", "1", "list", "-005"), ("traces/s.md", "1", "area", "DIR-010"),
        ("traces/s.md", "1", "list", "005"), ("traces/s.md", "2", "area", "INV-DIR-004"), ("traces/s.md", "2", "bare", "010"),
        ("traces/s.md", "3", "bare", "010"), (".claude/skills/corpus-r/x.py", "1", "bare", "003"),
        (".claude/skills/corpus-r/x.py", "1", "bare", "005"), (".claude/skills/corpus-r/x.py", "3", "built", "R-DIR-{")]
check(p.returncode == 1 and got == want and "10 short form(s) of IDs left (3 area, 2 list, 4 bare, 1 built)" in p.stderr
      and "first: break-order.tsv:2 XA-001" in p.stderr and tree(RC) == before,
      "renumber refuses while short forms of IDs are left and lists each with file, line, kind and context", (p.stderr, got))
put(RC / "not-ids.tsv", "file\ttext\treason\ntraces/s.md\tf..010\ta file name\n")
p = run("renumber.py", RC, "--dry-run")
check(p.returncode == 1 and "9 short form(s)" in p.stderr, "renumber: not-ids.tsv clears the number its text covers, and no other", p)
put(RC / "not-ids.tsv", "file\ttext\treason\n*\tsee (010), 5010\tan octal mode\n")
p = run("renumber.py", RC, "--dry-run")
check(p.returncode == 1 and "9 short form(s)" in p.stderr, "renumber: a not-ids.tsv row for * counts in every file", p)
for row, says in (("*\t(010)", "too short for every file"), ("traces/s.md\t010", "occurs more than once"), ("traces/s.md\tnot in the file", "found nowhere")):
    put(RC / "not-ids.tsv", f"file\ttext\treason\n{row}\ta reason\n")
    p = run("renumber.py", RC, "--dry-run")
    check(p.returncode == 2 and says in p.stderr and "Traceback" not in p.stderr, f"renumber: a not-ids.tsv text that is {says} exits 2", p)
(RC / "not-ids.tsv").unlink()
put(RC / "break-order.tsv", "id\treason\nR-DIR-001\tnone\n")
put(SK / "x.py", "pass\n")
put(RC / "traces" / "s.md", "R-DIR-108, 114 and 121; R-DIR-001 (empty), -003 (long)\nR-DIR-003-005; case #010; R-DIR-01*; R-DIR-0[45]; \"R-DIR-$n\"; {f}-DIR-{n}\n"
    "R-DIR-001 and 512 bytes, **R-DIR-001**, R-DIR-*\n")
p = run("renumber.py", RC, "--dry-run")
got = [tuple(l.split("\t")[1:4]) for l in (RW / "short-forms.tsv").read_text(encoding="utf-8").splitlines()[1:]]
check(p.returncode == 1 and [g[2] for g in got] == ["114", "121", "-003", "R-DIR-003-005", "#010", "R-DIR-01*", "R-DIR-0[", "R-DIR-$", "}-DIR-{"],
      "renumber sees lists past 100, list entries after a word, joined numbers, wildcards and shell variables", (p.stderr, got))
put(RC / "not-ids.tsv", "file\ttext\treason\ntraces/s.md\tf..010\t\n")
p = run("renumber.py", RC, "--dry-run")
check(p.returncode == 2 and "file, text and reason" in p.stderr and "Traceback" not in p.stderr, "renumber: a not-ids.tsv row without a reason exits 2", p)
renumber_fixture()
rows = jrecs(RC / "cases.jsonl")
rows[3]["notes"] = "see DIR-005 and (010)"          # R-DIR-002 is retired: the record goes, its short forms with it
put(RC / "cases.jsonl", jl(rows))
shutil.rmtree(SK)
p = run("renumber.py", RC, "--dry-run")
check(p.returncode == 0, "renumber: short forms inside a retired record do not count", p)
rows[4]["notes"] = "one\\n010 two"
put(RC / "cases.jsonl", jl(rows))
p = run("renumber.py", RC, "--dry-run")
check(p.returncode == 1 and "cases.jsonl:5 010" in p.stderr, "renumber: a number after an escaped line break is seen", p)

# a format with images keeps its IDs
renumber_fixture()
put(REPO / "images" / "r" / "a.build.json", "{}\n")
before = tree(RC)
p = run("renumber.py", RC)
check(p.returncode == 1 and "it has images" in p.stderr and tree(RC) == before, "renumber refuses a format that has images", p)
shutil.rmtree(REPO / "images" / "r")
put(RC / "README.md", "R-DIR. **IDs are\npermanent**, with gaps.\n")
before = tree(RC)
p = run("renumber.py", RC, "--dry-run")
check(p.returncode == 1 and "IDs are permanent" in p.stderr and tree(RC) == before, "renumber refuses when the README says the IDs are permanent", p)

# break files follow their record: 003 takes the name 002 leaves, a deleted record's file goes
def break_fixture(first_id="R-INV-DIR-002-0"):
    renumber_fixture()
    put(RC / "invariants.jsonl", jl([rec("R-INV-DIR-001", status="retired", rule="gone rule"), rec("R-INV-DIR-002"), rec("R-INV-DIR-003")]))
    put(RC / "breaks" / "R-INV-DIR-001-0.json", '{"id": "R-INV-DIR-001-0", "x": "one"}\n')
    put(RC / "breaks" / "R-INV-DIR-002-0.json", '{"id": "%s", "x": "two"}\n' % first_id)
    put(RC / "breaks" / "R-INV-DIR-003-0.json", '{"id": "R-INV-DIR-003-0", "x": "three"}\n')


break_fixture()
before = tree(RC)
p = run("renumber.py", RC, "--dry-run")
check(p.returncode == 0 and tree(RC) == before, "renumber --dry-run leaves the break files alone", p)
p = run("renumber.py", RC)
got = {f.name: json.loads(f.read_text(encoding="utf-8")) for f in (RC / "breaks").iterdir()} if p.returncode == 0 else {}
check(got == {"R-INV-DIR-001-0.json": {"id": "R-INV-DIR-001-0", "x": "two"}, "R-INV-DIR-002-0.json": {"id": "R-INV-DIR-002-0", "x": "three"}},
      "renumber renames break files with their id, also onto a name another one leaves, and drops a deleted record's", (p.stderr, got))
break_fixture("R-INV-DIR-002-7")
before = tree(RC)
p = run("renumber.py", RC)
check(p.returncode == 1 and tree(RC) == before, "renumber: a break file whose id is not its name stops the run, nothing written", p)

# mentions outside the catalog: listed; --follow rewrites them, and refuses a mention of a deleted record; --keep-map
renumber_fixture()
put(SK / "x.py", "a = 'R-DIR-005'\r\nb = 'R-DIR-001'\n")
put(REPO / "tools" / "y.md", "R-DIR-010\n")
before = tree(RC)
p = run("renumber.py", RC)
check(p.returncode == 1 and "1 mention(s) outside the catalog" in p.stderr and "tools/y.md:1 R-DIR-010" in p.stderr and tree(RC) == before,
      "renumber refuses while a file outside keeps an ID that changes, and writes nothing", p)
p = run("renumber.py", RC, "--dry-run", "--leave-outside")
out_ = (RW / "outside.tsv").read_text(encoding="utf-8").splitlines()
check(p.returncode == 0 and out_[1:] == [".claude/skills/corpus-r/x.py\t1\tR-DIR-005\tR-DIR-003", "tools/y.md\t1\tR-DIR-010\tR-DIR-004"]
      and "2 mention(s) that change, 1 in the skill and --follow files, 1 left as they are" in p.stdout,
      "renumber lists the full IDs outside the catalog that change, with file, line and new ID", p)
put(SK / "z.py", "R-DIR-004\n")
before, code = tree(RC), tree(SK)
p = run("renumber.py", RC, "--leave-outside")
check(p.returncode == 1 and "z.py:1 names R-DIR-004" in p.stderr and tree(RC) == before and tree(SK) == code,
      "renumber follows the format's own skill, and refuses a file there that names a deleted record", p)
(SK / "z.py").unlink()
put(RC / "pruned.tsv", "ID\trule\nR-DIR-004 break 1\tx\n")
before = tree(RC)
p = run("renumber.py", RC, "--follow", "tools/y.md")
check(p.returncode == 1 and "pruned.tsv:2: R-DIR-004 is deleted" in p.stderr and tree(RC) == before, "renumber refuses a pruned.tsv row under a deleted ID", p)
(RC / "pruned.tsv").unlink()
p = run("renumber.py", RC, "--follow", "tools/y.md", "--keep-map")
kept = (RC / "renumbered.tsv").read_text(encoding="utf-8").splitlines()
check(p.returncode == 0 and (SK / "x.py").read_bytes() == b"a = 'R-DIR-003'\r\nb = 'R-DIR-001'\n" and (REPO / "tools" / "y.md").read_text() == "R-DIR-004\n"
      and "0 left as they are" in p.stdout and kept[0] == "old\tnew\tkind\trun" and any(l.startswith("R-DIR-005\tR-DIR-003\trenamed\t20") for l in kept)
      and any(l.startswith("R-DIR-004\t-\tneutral\t") for l in kept) and not any("\tdangling" in l for l in kept),
      "renumber --follow rewrites those files and keeps their line endings; --keep-map writes renumbered.tsv without the unknown IDs", p)
kept = (RC / "renumbered.tsv").read_bytes()
p = run("renumber.py", RC)
check(p.returncode == 0 and (RC / "renumbered.tsv").read_bytes() == kept, "renumber: a later run leaves renumbered.tsv alone", p)
p = run("renumber.py", RC, "--keep-map")
check(p.returncode == 0 and (RC / "renumbered.tsv").read_bytes().startswith(kept) and len((RC / "renumbered.tsv").read_bytes()) > len(kept),
      "renumber: --keep-map adds a later run's map to the kept one", p)
put(RC / "a.tmp", "x")
p = run("renumber.py", RC)
check(p.returncode == 2 and "a.tmp: left by a run that broke off" in p.stderr, "renumber: a .tmp file left by a broken run exits 2", p)
(RC / "a.tmp").unlink()
shutil.rmtree(SK)
(REPO / "tools" / "y.md").unlink()

renumber_fixture()
put(RC / "cases.jsonl", jl([rec("R-DIR-001"), rec("R-DIR-001")]))
p = run("renumber.py", RC)
check(p.returncode == 2 and "duplicate ID" in p.stderr and "Traceback" not in p.stderr, "renumber: a duplicate ID exits 2 in one line", p)
shutil.rmtree(RC, ignore_errors=True)
shutil.rmtree(RW, ignore_errors=True)

# ---- migrate-variants --map: a prose variant that names an option value becomes a setting variant
MV = T / "mv.jsonl"
put(MV, jl([
    {"id": "M-1", "variants": [{"prose": "block size", "values": ["1024", "4096"]}, {"see": "x", "values": ["a (M-2)"]}]},
    {"id": "M-2", "variants": [{"prose": "Block size (limit = bs/8)", "values": ["1024 (123)", "4096 (507)"]}]},
    {"id": "M-3", "requires": [{"option": "mkfs.ext4:-b", "value": "4096"}], "variants": [{"prose": "block size", "values": ["1024"]}]},
    {"id": "M-4", "requires": [{"option": "mkfs.ext4:-E", "value": "desc_size"}], "variants": [{"prose": "s_desc_size", "values": ["128", "256"]}]},
    {"id": "M-5", "requires": [{"option": "mkfs.ext4:-b", "value": "4096"}], "variants": [{"prose": "block size", "values": ["2048", "4096"]}]},
]))
maps = ["--map", "block size|mkfs.ext4:-b", "--map", "s_desc_size|mkfs.ext4:-E|desc_size={}"]
p = run("migrate-variants.py", MV, *maps, "--check")
check(p.returncode == 1 and "converted M-1" in p.stdout and "blocked M-3" in p.stdout, "migrate-variants --map --check: names what it would convert, exit 1", p)
p = run("migrate-variants.py", MV, *maps)
recs = {r["id"]: r for r in map(json.loads, MV.read_text(encoding="utf-8").splitlines())}
got = {k: r["variants"] for k, r in recs.items()}
check(p.returncode == 0 and got["M-1"][0] == {"setting": "mkfs.ext4:-b", "values": ["1024", "4096"]} and "see" in got["M-1"][1]
      and "prose" in got["M-2"][0] and "prose" in got["M-3"][0]
      and got["M-4"][0] == {"setting": "mkfs.ext4:-E", "values": ["desc_size=128", "desc_size=256"]} and recs["M-4"]["requires"] == []
      and got["M-5"][0]["setting"] == "mkfs.ext4:-b" and recs["M-5"]["requires"] == [],
      "migrate-variants --map: bare numbers convert (with a template) and a requires pinning a representative is dropped; "
      "worded values and a requires of another value stay prose", p)
p = run("migrate-variants.py", MV, *maps, "--check")
check(p.returncode == 0, "migrate-variants --map: a second run changes nothing", p)

put(T / "rl.jsonl", jl([{"id": "T-OLD-001", "status": "retired", "moved_to": "T-NEW-001"}, {"id": "T-NEW-001"},
                       {"id": "T-INV-001", "applies_to_cases": ["T-OLD-001"], "break": [{"base": "T-OLD-001"}]}]))
put(T / "rl.tsv", "key\tcases\nk\tT-OLD-001\n")
p = run("relink-retired.py", T / "rl.jsonl", "--tsv", T / "rl.tsv")
got = json.loads((T / "rl.jsonl").read_text().splitlines()[0]) if p.returncode == 0 else {}   # sorted by ID
check(got.get("applies_to_cases") == ["T-NEW-001"] and got.get("break") == [{"base": "T-NEW-001"}]
      and "T-NEW-001" in (T / "rl.tsv").read_text(), "relink-retired follows applies_to_cases, a break's base and a cases column", p)

shutil.rmtree(T, ignore_errors=True)
print(f"tool tests: {failures} failure(s)")
sys.exit(1 if failures else 0)
