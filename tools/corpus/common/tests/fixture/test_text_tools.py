#!/usr/bin/env python3
"""Tests for build-text.py and shows-text.py (texts of a record compared with its disk, and rewritten where the log and the view settle
them), on a throw-away worktree with one fixture.
Run: python tools/corpus/common/tests/fixture/test_text_tools.py   (stdlib only; exit 1 on a failed expectation)"""
import csv
import json
import subprocess
import sys
import tempfile
from pathlib import Path

COMMON = Path(__file__).resolve().parents[2]
checks = failures = 0


def check(name, cond, detail=""):
    global checks, failures
    checks += 1
    if not cond:
        failures += 1
        print(f"FAIL {name}: {detail}")


def equal(name, got, want):
    check(name, got == want, f"{got!r}, not {want!r}")


TMP = tempfile.TemporaryDirectory(prefix="corpus-text-")
ROOT = Path(TMP.name) / "wt"
CAT, IMG = ROOT / "catalog" / "t", ROOT / "images" / "t"
(CAT / "designs").mkdir(parents=True)
IMG.mkdir(parents=True)
SLUG = "t-val-a-001"


def put(path, obj):
    path.write_text(obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False), encoding="utf-8", newline="\n")


A = {"id": "T-VAL-A-001", "class": "VAL", "area": "A", "scenario": "/a.bin is a file of 3 clusters", "mistake": "A reader drops /a.bin, and its user misses it",
     "build": [{"by": "writer", "writer": "mkfs.t", "options": ["-x"], "era": "latest",
                "how": "truncate -s 64M disk; mkfs.t on a 64 MiB image; write /a.bin of 3 clusters and /gone.txt"}],
     "expected": {"result": "reads-as-valid", "basis": "written", "shows": "/a.bin of 4000 bytes is listed; inode 99"}}
B = {"id": "T-VAL-B-002", "class": "VAL", "area": "B", "scenario": "naïve /x", "mistake": "m", "build": [{"by": "writer", "how": "on a 64 MiB image"}],
     "expected": {"result": "reads-as-valid", "basis": "written"}}
B_LINE = json.dumps(B, ensure_ascii=False)
put(CAT / "cases.jsonl", json.dumps(A, ensure_ascii=False) + "\n" + B_LINE + "\n")
put(CAT / "case-shows.tsv", "case\tmistakes\tshows\nT-VAL-A-001\t-\treads /a.bin whole\n")
put(CAT / "designs" / f"{SLUG}.json", {"slug": SLUG, "shows": {"T-VAL-A-001": "reads /a.bin, not /nowhere"}})
put(CAT / "sources.json", {"writers": [{"writer": "mkfs.t"}, {"writer": "t driver"}]})
put(IMG / f"{SLUG}.build.json", {"fixture": SLUG, "catalog": "t", "log": [
    {"on": "linux-host", "kind": "run", "argv": ["truncate", "-s", "16M", f"$WORK/{SLUG}-img0.dd"], "cases_introduced": ["T-VAL-A-001"]},
    {"on": "linux-host", "kind": "run", "argv": ["mkfs.t", "-y", f"$WORK/{SLUG}-img0.dd"]},
    {"on": "build-vm", "kind": "run", "argv": ["mkdir", "$MOUNT/cases/T-A-001"]}]})
VIEW = [{"fixture": SLUG, "volume": {}}, {"path": "/", "type": "dir", "size": 4096, "object": 1},
        {"path": "/cases", "type": "dir", "size": 4096, "object": 2}, {"path": "/cases/T-A-001", "type": "dir", "size": 4096, "object": 3},
        {"path": "/cases/T-A-001/a.bin", "type": "file", "size": 12288, "object": 12}]
put(IMG / f"{SLUG}.view.jsonl", "".join(json.dumps(x) + "\n" for x in VIEW))
put(IMG / f"{SLUG}.dump.txt", f"# fixture: {SLUG}\n$ tdump\ninode 12 cluster 5\n")
put(IMG / f"{SLUG}.manifest.json", {"fixture": SLUG, "catalog": "t", "expect": {"open": "ok", "cases": [{"id": "T-VAL-A-001", "paths": ["/cases/T-A-001"]}]}})


def run(tool, *more):
    out = Path(TMP.name) / f"{tool}.tsv"
    p = subprocess.run([sys.executable, str(COMMON / tool), "t", "--root", str(ROOT), "--out", str(out), *more], capture_output=True, text=True)
    rows = list(csv.DictReader(out.open(encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE)) if out.is_file() else []
    return p, rows


# ---- build-text: what the log settles is proposed, the rest is for a person
p, rows = run("build-text.py")
equal("build-text runs", (p.returncode, p.stderr), (0, ""))
by = {(r["what"], r["field"]): r for r in rows}
equal("what differs", sorted(by), [("option", "build.0.options"), ("path", "build.0.how"), ("path-moved", "build.0.how"), ("path-shown-moved", "mistake"),
                                   ("path-shown-moved", "scenario"), ("size", "build.0.how")])
equal("the sizes and the log's", (by["size", "build.0.how"]["text_says"], by["size", "build.0.how"]["disk_has"]), ("64M, 64 MiB", "16 MiB"))
equal("the build text with the log's size and the path on the disk", by["path-moved", "build.0.how"]["proposed"],
      "truncate -s 16M disk; mkfs.t on a 16 MiB image; write /cases/T-A-001/a.bin of 3 clusters and /gone.txt")
equal("a path that is nowhere is for a person", (by["path", "build.0.how"]["text_says"], by["path", "build.0.how"]["proposed"]), ("/gone.txt", ""))
equal("an option that no command has is for a person", (by["option", "build.0.options"]["text_says"], by["option", "build.0.options"]["proposed"]), ("-x", ""))
check("nothing is written without --write", (CAT / "cases.jsonl").read_text(encoding="utf-8").startswith(json.dumps(A, ensure_ascii=False)))

# ---- shows-text
p, rows = run("shows-text.py")
equal("shows-text runs", (p.returncode, p.stderr), (0, ""))
got = sorted((r["source"], r["what"]) for r in rows)
equal("what the shows texts get wrong", got, [("case-shows.tsv", "path-moved"), ("cases.jsonl", "inode"), ("cases.jsonl", "path-moved"), ("cases.jsonl", "size"),
                                              (f"designs/{SLUG}.json", "path"), (f"designs/{SLUG}.json", "path-moved")])
mine = next(r for r in rows if r["source"] == "cases.jsonl")
equal("the record's shows with the path, size and inode of the disk", mine["proposed"], "/cases/T-A-001/a.bin of 12288 bytes is listed; inode 12")

# ---- --write: only the settled rows, only their lines
p, _ = run("shows-text.py", "--write")
equal("shows-text --write", p.returncode, 0)
p, _ = run("build-text.py", "--write")
equal("build-text --write", p.returncode, 0)
lines = (CAT / "cases.jsonl").read_text(encoding="utf-8").split("\n")
a = json.loads(lines[0])
equal("the record rewritten", (a["build"][0]["how"], a["scenario"], a["expected"]["shows"]),
      ("truncate -s 16M disk; mkfs.t on a 16 MiB image; write /cases/T-A-001/a.bin of 3 clusters and /gone.txt", "/cases/T-A-001/a.bin is a file of 3 clusters",
       "/cases/T-A-001/a.bin of 12288 bytes is listed; inode 12"))
equal("another record's line stays as it was", lines[1], B_LINE)
equal("the design rewritten", json.loads((CAT / "designs" / f"{SLUG}.json").read_text(encoding="utf-8"))["shows"]["T-VAL-A-001"], "reads /cases/T-A-001/a.bin, not /nowhere")
equal("case-shows.tsv rewritten", (CAT / "case-shows.tsv").read_text(encoding="utf-8"), "case\tmistakes\tshows\nT-VAL-A-001\t-\treads /cases/T-A-001/a.bin whole\n")
p, rows = run("build-text.py")
equal("after --write only what a person decides is left", sorted(r["what"] for r in rows if r["proposed"] or r["what"] != "path" and r["what"] != "option"), [])
p, rows = run("shows-text.py")
equal("shows: only the path that is nowhere is left", [(r["what"], r["text_says"]) for r in rows], [("path", "/nowhere")])

# ---- no image with a view: exit 2, not an empty result
(IMG / f"{SLUG}.view.jsonl").unlink()
equal("no view: exit 2", (run("build-text.py")[0].returncode, run("shows-text.py")[0].returncode), (2, 2))
equal("no catalog: exit 2", subprocess.run([sys.executable, str(COMMON / "build-text.py"), "nofs", "--root", str(ROOT)], capture_output=True).returncode, 2)

TMP.cleanup()
print(f"test_text_tools: {checks} checks, {failures} failures")
sys.exit(1 if failures else 0)
