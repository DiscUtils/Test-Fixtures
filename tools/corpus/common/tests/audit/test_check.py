#!/usr/bin/env python3
"""Tests of audit-check.py's quote check: a quote that holds "..." in the source is kept, a shortened or a wrong quote is dropped.

Usage:  python tools/corpus/common/tests/audit/test_check.py     (Python 3.9+; works in a temporary folder)
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "audit-check.py"
SOURCE = ["00086000: 4c41 4245 4c31  LABEL1  .....", "int read_label(void)", "{", "    return check_label(buffer, size);", "}",
          "\f" * 9 + "page two", "the value shall be 260"]   # a form feed (a page of a PDF text) starts no line, as in Read and grep
CASES = [   # quote, cited line, expected status
    ("4c41 4245 4c31  LABEL1  .....", 1, "kept"),
    ("return check_label(buffer, size);", 4, "kept"),
    ("return check_label(...);", 4, "dropped"),
    ("return check_label(\u2026);", 4, "dropped"),
    ("return other_label(buffer);", 4, "dropped"),
    ("the value shall be 260", 7, "kept"),
]
with tempfile.TemporaryDirectory() as t:
    root = Path(t)
    cat, wave = root / "catalog" / "t", root / ".corpus-work" / "t" / "audit" / "wave-1"
    (root / "src" / "x" / "v1").mkdir(parents=True)
    (root / "src" / "x" / "v1" / "a.c").write_text("\n".join(SOURCE) + "\n", encoding="utf-8")
    cat.mkdir(parents=True)
    (cat / "sources.json").write_text(json.dumps({"sources": [{"name": "x", "tag": "v1"}]}), encoding="utf-8")
    (cat / "cases.jsonl").write_text("", encoding="utf-8")
    (wave / "a01").mkdir(parents=True)
    (wave / "a01" / "DONE").write_text("", encoding="utf-8")
    (wave / "a01" / "examined.tsv").write_text("x:a.c:1-5\tall\t\n", encoding="utf-8")
    (wave / "a01" / "findings.jsonl").write_text("".join(json.dumps(
        {"kind": "missing", "source": f"x:a.c:{n}", "quote": q, "problem": "p", "test_impact": "t"}) + "\n" for q, n, _ in CASES), encoding="utf-8")
    (wave / "wave.json").write_text(json.dumps({"auditors": [
        {"auditor": "a01", "kind": "source", "lens": "l", "slices": ["x:a.c:1-5"]}]}), encoding="utf-8")
    p = subprocess.run([sys.executable, str(SCRIPT), "--fs", "t", "--wave", "1", "--repo-root", t, "--src-root", str(root / "src")],
                       cwd=t, capture_output=True, text=True)
    out = wave / "checked.jsonl"
    got = [json.loads(x)["status"] for x in out.read_text(encoding="utf-8").splitlines()] if out.exists() else []
bad = [f"{q!r}: {g}, expected {w}" for (q, _, w), g in zip(CASES, got) if g != w]
if len(got) != len(CASES):
    bad.append(f"{len(got)} findings checked, expected {len(CASES)}: {p.stdout}{p.stderr}")
print("\n".join(bad) if bad else "ALL PASSED")
sys.exit(1 if bad else 0)
