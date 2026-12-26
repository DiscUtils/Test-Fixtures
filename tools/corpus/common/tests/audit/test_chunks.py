#!/usr/bin/env python3
"""Tests of audit-chunks.py: full cover, a gap, a chunk far too long, one slightly long, an unfinished auditor, a record auditor.

Usage:  python tools/corpus/common/tests/audit/test_chunks.py     (Python 3.9+; works in a temporary folder)
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "audit-chunks.py"
KEY = "linux:fs/x/a.c:1-900"
CASES = {   # auditor: (chunk lines or None, finished, expected verdict)
    "a01": (["1-250", "251-500", "501-750", "751-900"], True, "ok"),
    "a02": (["1-250", "501-900"], True, "short"),
    "a03": (["1-900"], True, "short"),
    "a04": (["1-300", "301-600", "601-900"], True, "ok"),
    "a05": (["1-250"], False, "unfinished"),
}
with tempfile.TemporaryDirectory() as t:
    wave = Path(t) / ".corpus-work" / "t" / "audit" / "wave-1"
    auditors = [{"auditor": a, "kind": "source", "slices": [KEY]} for a in CASES] + [
        {"auditor": "a06", "kind": "records", "records": ["T-A-001", "T-A-002"]}]
    for a, (chunks, done, _) in CASES.items():
        (wave / a).mkdir(parents=True)
        (wave / a / "chunks.tsv").write_text("".join(f"{KEY}\t{c}\tfields\tT-A-001\n" for c in chunks), encoding="utf-8")
        if done:
            (wave / a / "examined.tsv").write_text(f"{KEY}\tall\t\n", encoding="utf-8")
    (wave / "a06").mkdir()
    (wave / "a06" / "chunks.tsv").write_text("T-A-001\t1-5\tx\tT-A-001\n", encoding="utf-8")
    (wave / "a06" / "examined.tsv").write_text("T-A-001\tall\t\n", encoding="utf-8")
    (wave / "wave.json").write_text(json.dumps({"auditors": auditors}), encoding="utf-8")
    p = subprocess.run([sys.executable, str(SCRIPT), "--fs", "t", "--wave", "1"], cwd=t, capture_output=True, text=True)
    rows = [l.split("\t") for l in (wave / "chunks-report.tsv").read_text(encoding="utf-8").splitlines()[1:]]
got = {r[0]: r[7] for r in rows}
want = {a: v for a, (_, _, v) in CASES.items()} | {"a06": "short"}
bad = [f"{a}: {got.get(a)}, expected {v}" for a, v in want.items() if got.get(a) != v]
if p.returncode != 1 or "resume a02 a03 a06; not finished a05" not in p.stdout:
    bad.append(f"exit {p.returncode}: {p.stdout}{p.stderr}")
print("\n".join(bad) if bad else "ALL PASSED")
sys.exit(1 if bad else 0)