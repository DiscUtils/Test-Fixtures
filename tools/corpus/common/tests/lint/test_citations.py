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
        # a folder: candidates.tsv may hold several pointers in a cell or none, a table without a pointer column is passed over
        fold = tmp / "fold"
        fold.mkdir()
        (fold / "sources.json").write_text((cat / "sources.json").read_text(encoding="utf-8").replace("fs/a.c:7", "fs/a.c:1"), encoding="utf-8")
        (fold / "candidates.tsv").write_text("key\tpointer\none\tdrv:fs/a.c:2 x; drv:fs/a.c:9 y\ntwo\t\n", encoding="utf-8")
        (fold / "gaps.tsv").write_text("id\tfield\tnote\nT-VAL-A-001\timage\t\n", encoding="utf-8")
        p = subprocess.run([sys.executable, "-I", str(TOOL), str(fold), "--src-root", str(root), "--verbose"], capture_output=True, text=True, cwd=tmp)
        if p.returncode != 1 or len(p.stdout.splitlines()) != 1 or "candidates.tsv:2 one: pointer 'drv:fs/a.c:9 y'" not in p.stdout:
            failures += 1; print("FAIL folder with candidates.tsv", p.stdout, p.stderr)
        p = subprocess.run([sys.executable, "-I", str(TOOL), str(fold / "gaps.tsv"), "--src-root", str(root), "--verbose"], capture_output=True, text=True, cwd=tmp)
        if p.returncode != 1 or "no ref or pointer column" not in p.stdout:
            failures += 1; print("FAIL a named table without a pointer column", p.stdout, p.stderr)
        # --sites: a code pointer names a check site
        site = tmp / "sitesrc" / "sitedrv" / "v1"
        (site / "fs").mkdir(parents=True)
        (site / "fs" / "s.c").write_text("\n".join([
            "/* header */",                                  # 1 comment
            "static int check_sb(struct sb *sb,",            # 2 definition
            "\t\t    int flags)",                            # 3 part of the definition
            "{",                                             # 4 brace
            "\tif (sb->magic != MAGIC ||",                   # 5 if: a check site
            "\t    sb->size < 512) {",                       # 6 inside the condition: passes
            "\t\tlog_error(\"bad superblock magic %x\",",    # 7 error call: a check site
            "\t\t\t  sb->magic);",                           # 8 continues line 7
            "\t\treturn -EINVAL;",                           # 9
            "\t}",                                           # 10 brace
            "\treturn 0;",                                   # 11
            "}", ""]), encoding="utf-8")
        (site / "fs" / "s.rs").write_text("pub fn check(x: u32) -> Result<()> {\n    if x > 8 {\n        return Err(anyhow!(\n"
                                          "            \"too big\"));\n    }\n    Ok(())\n}\n", encoding="utf-8")
        (site / "doc.txt").write_text("text\n\n", encoding="utf-8")
        (site / "fs" / "g.c").write_text("\n".join([
            "STATIC int",                                    # 1
            "xfs_check(",                                    # 2 GNU-style definition
            "\tstruct sb *sb)",                              # 3
            "{",                                             # 4
            "\tprintk(\"(open\");",                          # 5 a bracket inside a string
            "\tif (sb->a)",                                  # 6
            "\t\treturn 1;",                                 # 7
            "\telse if (sb->b > 5)",                         # 8 else if: a check site
            "\t\t*errp = -EINVAL;",                          # 9 not a comment
            "\text4_msg(sb, KERN_ERR,",                      # 10 error call
            "\t\t \"bad geometry: block count\");",          # 11 its message line
            "\treturn 0;", "}", ""]), encoding="utf-8")
        (site / "fs" / "c.rs").write_text("fn f(x: u32) -> Result<u32> {\n    let v = read(x)\n        .context(\"bad magic value\")?;\n"
                                          "    Ok(v)\n}\n", encoding="utf-8")
        sgood2 = ["sitedrv:fs/g.c:7", "sitedrv:fs/g.c:8 else if", "sitedrv:fs/g.c:9 errp", "sitedrv:fs/g.c:10 \"bad geometry: block count\"",
                  "sitedrv:fs/g.c:11 \"bad geometry: block count\"", "sitedrv:fs/c.rs:3 .context(\"bad magic value\")",
                  "sitedrv:fs/s.c:5 \"x\" greater than five returns \"y\""]
        sbad2 = {"sitedrv:fs/g.c:2": "definition of xfs_check", "sitedrv:fs/g.c:3": "part of the definition of xfs_check"}
        scat = tmp / "scat"
        scat.mkdir()
        (scat / "sources.json").write_text(json.dumps({"sources": [{"name": "sitedrv", "kind": "archive", "tag": "v1",
                                                                    "paths": ["fs/"]}]}), encoding="utf-8")
        sgood = ["sitedrv:fs/s.c:5 check_sb", "sitedrv:fs/s.c:6 size check", "sitedrv:fs/s.c:7 log_error(\"bad superblock magic",
                 "sitedrv:fs/s.c:9", "sitedrv:fs/s.c:4-6 range with code", "sitedrv:fs/s.rs:2 check", "sitedrv:doc.txt:2 not code"]
        sbad = {"sitedrv:fs/s.c:1": "blank or a comment", "sitedrv:fs/s.c:2 check_sb": "definition of check_sb",
                "sitedrv:fs/s.c:3": "part of the definition of check_sb", "sitedrv:fs/s.c:10": "only a brace",
                "sitedrv:fs/s.c:8": "starts at line 7", "sitedrv:fs/s.rs:1": "definition of check",
                "sitedrv:fs/s.rs:4": "starts at line 3", "sitedrv:fs/s.c:5 \"bad superblock magic\"": "it is on line 7"}
        sgood += sgood2
        sbad.update(sbad2)
        (scat / "cases.jsonl").write_text(json.dumps({"id": "S-1", "pointers": sgood}) + "\n" +
                                               json.dumps({"id": "S-2", "pointers": list(sbad)}) + "\n", encoding="utf-8")
        p = subprocess.run([sys.executable, "-I", str(TOOL), str(scat / "cases.jsonl"), "--src-root", str(tmp / "sitesrc"),
                            "--sites", "--verbose"], capture_output=True, text=True, cwd=tmp)
        for g in sgood:
            if f"'{g[:70]}'" in p.stdout:
                failures += 1; print("FAIL --sites reported a check site:", g, p.stdout)
        for b, word in sbad.items():
            line = [l for l in p.stdout.splitlines() if f"'{b}'" in l]
            if not line or word not in line[0]:
                failures += 1; print("FAIL --sites missed:", repr(b), word, line)
        q = subprocess.run([sys.executable, "-I", str(TOOL), str(scat / "cases.jsonl"), "--src-root", str(tmp / "sitesrc"),
                            "--verbose"], capture_output=True, text=True, cwd=tmp)
        if q.returncode != 0 or q.stdout:
            failures += 1; print("FAIL without --sites the site problems are reported", q.stdout)
        # missing checkout fails cleanly
        p = subprocess.run([sys.executable, "-I", str(TOOL), str(cat / "cases.jsonl"), "--src-root", str(tmp / "nowhere")],
                           capture_output=True, text=True, cwd=tmp)
        if p.returncode != 2 or "no checkout" not in p.stderr:
            failures += 1; print("FAIL missing root", p.returncode, p.stderr)
    print(f"citation tests: {failures} failure(s)")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
