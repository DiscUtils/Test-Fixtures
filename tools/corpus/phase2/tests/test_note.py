#!/usr/bin/env python3
"""A log note longer than one argument may be (128 KiB; the commands of many host steps) reaches the record whole.
Run: python tools/corpus/phase2/tests/test_note.py   (stdlib and jsonschema, no WSL; exit 1 on a failed expectation)"""
import json
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parents[1] / "common"))
import envlib as el  # noqa: E402
el.log_env = lambda e=None: dict(os.environ)   # no env.tsv: the logger needs none for a note

with tempfile.TemporaryDirectory() as d:
    record = Path(d) / "x.build.json"
    text = "host steps: " + "; ".join(f"cmd --offset {n} é" for n in range(20000))
    el.log_note(record, text, case=["NTFS-LOG-005"])
    entry = json.loads(record.read_text(encoding="utf-8"))["log"][-1]
    ok = len(text) > 128 * 1024 and entry["kind"] == "note" and entry["text"] == text
print(f"1 check, {0 if ok else 1} failure(s)")
sys.exit(0 if ok else 1)
