#!/usr/bin/env python3
"""Tests of view.py's parts that run without WSL: what it changes in a manifest.
Run: python tools/corpus/phase2/tests/test_view.py   (stdlib only; exit 1 on a failed expectation)"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parents[1] / "common"))
import formats  # noqa: E402
import view  # noqa: E402

failures = 0


def check(cond, what):
    global failures
    print(f"{'ok  ' if cond else 'FAIL'} {what}")
    failures += 0 if cond else 1


old = {"file": "x.view.jsonl", "bytes": 1, "sha256": "a", "published": {"path": "p"}}
man = {"fixture": "x", "images": [1], "views": [old], "tally": [2]}
new = view.manifest_with(man, {"file": "x.view.jsonl", "bytes": 1, "sha256": "b"})
check(new["views"] == [{"file": "x.view.jsonl", "bytes": 1, "sha256": "b"}] and {**new, "views": man["views"]} == man and list(new) == list(man), "only the view changes, and other bytes are not published")
check(view.manifest_with(man, {k: old[k] for k in ("file", "bytes", "sha256")}) == man, "the same bytes keep what was published")

# what a run alone gave is left out: the clock of the moment and the format's counts of the run
fmt = formats.Format()
fmt.RUN_VALUES = ("x:written",)
since = 1798113600   # 2026-12-24T12:00:00Z
vol, got = fmt.without_run_values(
    {"label": "a", "x:written": 5, "x:first_error_time": 0, "x:last_error_time": since + 3},
    [{"path": "/a", "size": 1, "atime": "2026-01-01T00:00:00.000000000Z", "mtime": "2026-12-24T12:00:01.500000000Z",
      "ctime": "2446-05-10T22:38:55.000000000Z", "btime": "@-5.000000000"}], since, since + 10)
built = fmt.built_at({"log": [{"ended": "2026-12-24T11:59:20.000Z"}, {"ended": "2026-12-24T11:59:30.500Z"}, {}]})
check(built == since - 29.5, "the build ends with its last step")
_, near = fmt.without_run_values({}, [{"path": "/a", "mtime": "2026-12-24T11:59:30.000000000Z", "ctime": "2026-12-24T12:00:01.000000000Z"}],
                                 since, since + 10, built)
check(near == [{"path": "/a", "mtime": "2026-12-24T11:59:30.000000000Z"}], "a time of a build that just ended stays")
check(vol == {"label": "a", "x:first_error_time": 0}, "a count of the run and a time stamped by it leave the volume record")
check(got == [{"path": "/a", "size": 1, "atime": "2026-01-01T00:00:00.000000000Z", "ctime": "2446-05-10T22:38:55.000000000Z",
               "btime": "@-5.000000000"}], "a time of the run leaves the entry; stored times, future ones too, stay")

print(f"{'FAILED' if failures else 'passed'}: {failures} failure(s)")
sys.exit(1 if failures else 0)
