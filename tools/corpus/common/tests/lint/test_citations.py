#!/usr/bin/env python3
"""Tests for check-citations.py on a throw-away source root: a git checkout with two tags a
plain-folder source and a document source. Run: python tools/corpus/common/tests/lint/test_citations.py (stdlib and git)"""
import json, os, subprocess, sys, tempfile
from pathlib import Path

TOOL = Path(__file__).resolve().parent.parent.parent / "check-citations.py"


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True, capture_output=True)


def main():
    failures = 0
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        root, cat = tmp / "src", tmp / "catalog"
        repo = root / "drv" / "main"
        (repo / "fs").mkdir(parents=True)
        git(repo, "init", "-q")
        (repo / "fs" / "a.c").write_text("1\n2\n3\n", encoding="utf-8")
        (repo / "fs" / "old.c").write_text("x\n", encoding="utf-8")
        git(repo, "add", "-A"); git(repo, "commit", "-qm", "one"); git(repo, "tag", "v1")
        (repo / "fs" / "a.c").write_text("1\n2\n3\n4\n5", encoding="utf-8")   # last line without newline
        (repo / "fs" / "new.c").write_text("n\n", encoding="utf-8")
        git(repo, "add", "-A"); git(repo, "commit", "-qm", "two"); git(repo, "tag", "v2")
        (root / "tools" / "v1" / "lib").mkdir(parents=True)
        (root / "tools" / "v1" / "lib" / "a.c").write_text("a\nb\n", encoding="utf-8")
        (root / "tools" / "v1" / "fs").mkdir()
        (root / "tools" / "v1" / "fs" / "a.c").write_text("a\n", encoding="utf-8")   # same path as in drv: ambiguous
        (root / "ms-spec" / "2.0").mkdir(parents=True)
        (root / "ms-spec" / "2.0" / "spec.txt").write_text("1 Intro\ntext\n2.2.2 Header\nfield\n3 1 byte of data\n", encoding="utf-8")
        cat.mkdir()
        (cat / "sources.json").write_text(json.dumps({"sources": [
            {"name": "drv", "kind": "git", "repo": "https://x/drv.git", "tag": "v2", "paths": ["fs/"]},
            {"name": "tools", "kind": "archive", "tag": "v1", "paths": ["lib/", "fs/"]},
            {"name": "MS-SPEC", "kind": "document", "version": "2.0", "paths": ["spec.txt"]},
            {"name": "windows", "kind": "observed", "builds": []}],
            "writers": [{"writer": "drv driver", "option": "", "role": "reference-writer", "era": "v1", "pointer": "drv:fs/a.c:1"},
                        {"writer": "mkfs", "option": "-O", "role": "common-writer", "era": "v1", "pointer": "drv:fs/a.c:7"}]}),
            encoding="utf-8")
        good = ["drv:fs/a.c:5 last line", "drv:fs/a.c:2-4", "fs/new.c:1", "fs/old.c:1@v1 tag override", "drv:fs/a.c:3@v1", "lib/a.c:2",
                "tools:fs/a.c:1", "MS-SPEC 2.2.2 Header", "MS-SPEC:spec.txt:5", "1da177e4c3f4 a commit", "commit 1da177e4c3f4", "item|group|value"]
        bad = {"drv:fs/a.c:6": "beyond", "fs/a.c:1": "several sources", "drv:fs/a.c:4@v1": "beyond", "fs/missing.c:1": "not found",
               "fs/a.c": "needs :line", "drv:fs/a.c:3-2": "backwards", "nosuch:fs/a.c:1": "unknown source",
               "fs/a.c:1@v9": "tag v9 not found", "MS-SPEC 9.9": "not a numbered heading", "MS-SPEC 1": "", "": "empty",
               "drv:fs/a.c:0": "", "lib/a.c:3": "beyond"}
        bad.pop("MS-SPEC 1")   # heading "1 Intro" exists: passes
        bad.pop("drv:fs/a.c:0")  # reported below, as a non-string-safe extra
        extra = ["drv:fs/a.c:0"]
        (cat / "cases.jsonl").write_text("\n".join(
            [json.dumps({"id": "T-A-001", "pointers": good}), json.dumps({"id": "T-A-002", "pointers": list(bad) + extra}),
             "not json", "[1]", json.dumps({"id": "T-A-003", "pointers": "x"}), json.dumps({"id": "T-A-004"})]) + "\n", encoding="utf-8")
        lists = tmp / "lists"
        lists.mkdir()
        (lists / "e.tsv").write_text("item\tgroup\tvalue\tref\nA\tg\t1\tdrv:fs/a.c:2\nB\tg\t2\tdrv:fs/a.c:9\n", encoding="utf-8")
        p = subprocess.run([sys.executable, "-I", str(TOOL), str(cat / "cases.jsonl"), str(cat / "sources.json"), str(lists),
                            "--src-root", str(root), "--verbose"], capture_output=True, text=True, cwd=tmp)
        out = p.stdout
        # default output: the summary line only, the problems in the report file
        q = subprocess.run([sys.executable, "-I", str(TOOL), str(cat / "cases.jsonl"), str(cat / "sources.json"), str(lists),
                            "--src-root", str(root), "--report", str(tmp / "rep.txt")], capture_output=True, text=True, cwd=tmp)
        if q.returncode != 1 or q.stdout or len(q.stderr.splitlines()) != 1 or "T-A-002" not in (tmp / "rep.txt").read_text(encoding="utf-8"):
            failures += 1; print("FAIL default output is not one line plus a report file", q.stdout, q.stderr)
        for g in good:
            if f"'{g[:70]}'" in out:
                failures += 1; print("FAIL good pointer reported:", g)
        for b, word in bad.items():
            line = [l for l in out.splitlines() if f"'{b}'" in l and "T-A-002" in l]
            if not line or word not in line[0]:
                failures += 1; print("FAIL bad pointer not reported as expected:", repr(b), word, line)
        for need in (f"T-A-002: pointers[{len(bad)}] 'drv:fs/a.c:0'", "not JSON", "not a JSON object", "pointers must be a list", "e.tsv:3",
                     "sources.json:1 mkfs: writers[1].pointer"):
            if need not in out:
                failures += 1; print("FAIL missing report:", need)
        if "e.tsv:2" in out or "writers[0]" in out or p.returncode != 1 or "Traceback" in p.stderr:
            failures += 1; print("FAIL exit/ traceback", p.returncode, p.stderr)
        # missing checkout fails cleanly
        p = subprocess.run([sys.executable, "-I", str(TOOL), str(cat / "cases.jsonl"), "--src-root", str(tmp / "nowhere")],
                           capture_output=True, text=True, cwd=tmp)
        if p.returncode != 2 or "no checkout" not in p.stderr:
            failures += 1; print("FAIL missing root", p.returncode, p.stderr)
    print(f"citation tests: {failures} failure(s)")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
