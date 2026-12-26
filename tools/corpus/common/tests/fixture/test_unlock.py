#!/usr/bin/env python3
"""unlock-fixture.py: keys from the seed word of each directory's crypt-dir step. python test_unlock.py"""
import importlib.util
import sys
from pathlib import Path

COMMON = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(COMMON))
import fsop  # noqa: E402

spec = importlib.util.spec_from_file_location("unlock", COMMON / "unlock-fixture.py")
u = importlib.util.module_from_spec(spec)
spec.loader.exec_module(u)

log = [{"argv": ["python3", "fsop.py", "crypt-dir", f"$MOUNT/{d}", "--seed", s, "--version", "2"]}
       for d, s in (("a", "one-volume-slug"), ("b", "second-word"), ("c", "withheld-word"))]
seeds = u.dir_seeds(log)
assert seeds == {"/a": "one-volume-slug", "/b": "second-word", "/c": "withheld-word"}, seeds
keys = u.keys_for("one-volume-slug", {"/a": 1, "/b": 2, "/c": 2, "/d": 2}, seeds)
assert [(k["policy_version"], k["directories"]) for k in keys] == [(1, ["/a"]), (2, ["/d"]), (2, ["/b"])], keys
assert keys[2]["identifier"] == fsop.crypt_keys("second-word")[1]["identifier"]
# one seed word: as before
assert u.keys_for("x-y-z", {"/a": 2}, {}) == [dict(fsop.crypt_keys("x-y-z")[1], directories=["/a"])]
print("ok")
