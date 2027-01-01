#!/usr/bin/env python3
"""unlock-fixture.py: keys from the seed word of each directory's crypt-dir step. python test_unlock.py"""
import importlib.util
import json
import sys
import tempfile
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
# one seed word
assert u.keys_for("x-y-z", {"/a": 2}, {}) == [dict(fsop.crypt_keys("x-y-z")[1], directories=["/a"])]
# an owner that was renamed: the keys are those of the slug it was built under
with tempfile.TemporaryDirectory() as tmp:
    d = Path(tmp)
    put = lambda kind, o: (d / f"x-val-new.{kind}").write_text(json.dumps(o) + "\n", encoding="utf-8")  # noqa: E731
    put("view.jsonl", {"volume": {}})
    with open(d / "x-val-new.view.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"path": "/a", "ext4:statx_attributes": ["encrypted"]}) + "\n")
    put("manifest.json", {"views": [{"file": "x-val-new.view.jsonl"}]})
    put("tally.json", {"images": [{"role": "image", "objects": {"/a": {"ext4:inode.xattrs": {"c": {"bytes": 40}}}}}]})
    for built, seed in (({}, "x-val-new"), ({"built_as": "x-y-z"}, "x-y-z")):
        put("build.json", {"fixture": "x-val-new", "log": [], **built})
        assert u.owner_keys(d, "x-val-new") == (seed, [dict(fsop.crypt_keys(seed)[1], directories=["/a"])], {"/a": 2}), built
        path = u.write_keys(d, "x", "x-val-new-unlocked", "x-val-new")[0]
        assert json.loads(path.read_text(encoding="utf-8"))["seed"] == seed
print("ok")
