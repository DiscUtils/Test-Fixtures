#!/usr/bin/env python3
"""Tests for written.py: what a build log asked for, held against a made-up view.
Run: python tools/corpus/common/tests/fixture/test_written.py   (exit 1 on a failed expectation; standard library only)"""
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import written  # noqa: E402
import content  # noqa: E402

PLUGINS = tempfile.TemporaryDirectory()   # a made-up format, all defaults
(Path(PLUGINS.name) / "corpus-t" / "scripts").mkdir(parents=True)
(Path(PLUGINS.name) / "corpus-t" / "scripts" / "phase2.py").write_text("import formats\nclass T(formats.Format):\n    KERNEL_PROBLEMS = 'T error'\nFORMAT = T()\n", encoding="utf-8")
os.environ["CORPUS_PLUGINS"] = PLUGINS.name
written.start("t")
checks = failures = 0
S = "t-1k-a"
C = "/cases/T-VAL-A-001"
sha = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731


def check(name, cond, detail=""):
    global checks, failures
    checks += 1
    if not cond:
        failures += 1
        print(f"FAIL {name}: {detail}")


def rows(folder, argvs, lines, entry=None, on="build-vm", edits=()):
    """The rows for a fixture with these commands and this view."""
    text = "".join(json.dumps(x) + "\n" for x in [{"fixture": S, "volume": {}}, *lines])
    (folder / f"{S}.view.jsonl").write_bytes(text.encode())
    log = [{"kind": "run", "on": o, "argv": a, "exit": 0} for o, x in ((on, argvs), ("linux-host", edits)) for a in x]
    (folder / f"{S}.build.json").write_text(json.dumps({"log": log}), encoding="utf-8")
    (folder / f"{S}.manifest.json").write_text(json.dumps({
        "images": [{"file": f"{S}-img0.vhdx"}], "views": [{"file": f"{S}.view.jsonl", "bytes": len(text.encode()), "sha256": sha(text.encode())}],
        "expect": {"open": "ok", "cases": [entry or {"id": "T-VAL-A-001", "paths": [C], "result": "reads-as-valid"}]}}), encoding="utf-8")
    return written.of_fixture(folder / f"{S}.manifest.json", [folder])


def line(path, kind="file", **more):
    return {"path": path, "type": kind, "size": 0, "mode_octal": "0100644", "owner": {"uid": 0, "gid": 0}, "mtime": "2026-01-01T00:00:00.000000000Z", "atime": None,
            "xattrs": None, "target": None, "content": {"sha256": sha(b""), "holes": []} if kind == "file" else None, "category": "ordinary", "errors": None, **more}


M, F = "$MOUNT" + C, "$MOUNT" + C + "/f"
BYTES = content.stream(S, C + "/f", 0, 5000)
MAKE = [["mkdir", "$MOUNT/cases"], ["mkdir", M], ["python3", "$REPO/tools/corpus/common/content.py", "write", F, "--seed", S, "--identity", C + "/f", "--size", "5000"],
        ["chown", "7:8", F], ["chmod", "0751", F], ["setfattr", "-n", "user.a", "-v", "0x0001", F], ["ln", "-s", "to", M + "/s"], ["mknod", M + "/c", "c", "1", "3"],
        ["touch", "-d", "1950-06-15T00:00:00Z", F], ["touch", "-d", "2020-01-01 00:00:00", M + "/s2"]]
GOOD = [line("/cases", "dir"), line(C, "dir"), line(C + "/c", "chardev"),
        line(C + "/f", size=5000, mode_octal="0100751", owner={"uid": 7, "gid": 8}, mtime="1950-06-15T00:00:00.000000000Z", content={"sha256": sha(BYTES), "holes": []},
             xattrs={"user.a": {"bytes": 2, "sha256": sha(b"\0\1")}}), line(C + "/s", "symlink", target="to"), line(C + "/s2")]

with tempfile.TemporaryDirectory(prefix="corpus-written-") as tmp:
    d = Path(tmp)
    r = rows(d, MAKE, GOOD)
    check("all that was asked for is there", len(r) == 1 and r[0][2] == "agrees" and r[0][3] == 10, r)
    for field, new in (("size", {"size": 4999}), ("content", {"content": {"sha256": sha(b"x"), "holes": []}}), ("uid", {"owner": {"uid": 1, "gid": 8}}), ("mode", {"mode_octal": "0100755"}),
                       ("mtime", {"mtime": "2358-10-04T19:24:48.000000000Z"}), ("xattr user.a", {"xattrs": {"user.a": {"bytes": 2, "sha256": sha(b"zz")}}}), ("type", {"type": "fifo", "content": None})):
        r = rows(d, MAKE, [{**x, **new} if x["path"] == C + "/f" else x for x in GOOD])
        check(f"another {field} is found", r[0][2] == "differs" and field in [x[5] for x in r], r)
    r = rows(d, MAKE, [x for x in GOOD if x["path"] != C + "/s"] + [line(C + "/new")])
    check("a missing and an unasked name", sorted((x[4], x[7]) for x in r) == [(C + "/new", "in the view"), (C + "/s", "not in the view")], r)
    r = rows(d, [*MAKE, ["mv", F, M + "/g"], ["ln", M + "/g", M + "/h"], ["rm", M + "/c"]], [x for x in GOOD if x["path"] not in (C + "/c", C + "/f")] + [
        {**GOOD[3], "path": C + "/g"}, {**GOOD[3], "path": C + "/h"}])
    check("moved, linked and removed", r[0][2] == "agrees", r)
    r = rows(d, [*MAKE, ["python3", "$REPO/x/unknown.py", M + "/c"]], [x for x in GOOD if x["path"] != C + "/c"])
    check("what an unknown program had is not compared", r[0][2] == "agrees", r)
    r = rows(d, MAKE, GOOD[:3], edits=[["debugfs", "-w", "-R", "rm f", f"$WORK/{S}-img0.dd"]])
    check("a disk that was edited afterwards", {x[2] for x in r} == {"edited"}, r)
    r = rows(d, MAKE[:2], GOOD[:2], {"id": "T-VAL-B-001", "paths": ["/other"], "result": "reads-as-valid"})
    check("an entry of which nothing was asked", r[0][2] == "unasked", r)
    r = rows(d, MAKE[:2], GOOD[:2])
    check("a folder of which only the name was asked", r[0][2] == "named", r)
    r = rows(d, MAKE, GOOD, {"id": "T-VAL-B-001", "volume": True, "result": "reads-as-valid"})
    check("an entry about the volume is not vouched for by its files", r[0][2] == "unasked" and "agree" in r[0][8], r)
    r = rows(d, [*MAKE, ["python3", "$REPO/x/unknown.py", "$MOUNT"]], GOOD)
    check("an unknown program at the root: nothing is known", r[0][2] == "unfollowed", r)
    (d / f"{S}.build.json").write_text(json.dumps({"log": [], "closed": {"writer": "w"}}), encoding="utf-8")
    r = written.of_fixture(d / f"{S}.manifest.json", [d])
    check("a closed writer's disk: nothing is known", [x[2] for x in r] == ["unfollowed"], r)
    (d / f"{S}-2.build.json").write_text(json.dumps({"log": [], "base_fixture": {"slug": S}}), encoding="utf-8")
    check("nor of a disk that was made from it", written.closed(json.loads((d / f"{S}-2.build.json").read_text()), d) and not written.closed({"log": []}, d))
    r = rows(d, MAKE, [{**x, "content": {**x["content"], "ranges": [{"offset": 0, "length": 5000, "kind": "undefined"}], "sha256": sha(b"x")}} if x["path"] == C + "/f" else x for x in GOOD])
    check("the ranges of the view are not believed", r[0][2] == "differs", r)
    V = [["btrfs", "subvolume", "create", M + "/v"], ["touch", M + "/v/a"], ["btrfs", "subvolume", "create", M + "/v/in"], ["touch", M + "/v/in/b"], ["btrfs", "subvolume", "snapshot", M + "/v", M + "/w"],
         ["btrfs", "balance", "start", "$MOUNT"]]
    seen = [line("/cases", "dir"), line(C, "dir"), *(line(C + x, "dir") for x in ("/v", "/v/in", "/w", "/w/in")), *(line(C + x) for x in ("/v/a", "/v/in/b", "/w/a"))]
    r = rows(d, [*MAKE[:2], *V], seen)
    check("a snapshot has the files of its subvolume, and none of a subvolume in that one", r[0][2] == "agrees", r)
    r = rows(d, [*MAKE[:2], *V], [*seen, line(C + "/w/in/b")])
    check("a file too many in a snapshot is found", r[0][2] == "differs", r)
check("a time before 1970 and one without a zone", (written.time_of("1901-12-13T20:45:51Z"), written.time_of("2020-01-01 00:00:00")) == ((-2147483649, 0), None))
check("a fraction of a second before 1970", [written.time_of(x) for x in ("@-0.5", "@-1.25", "@-3", "@1.5")] == [(-1, 500000000), (-2, 750000000), (-3, 0), (1, 500000000)])
check("a value of setfattr", [written.value_of(x) for x in ("0x00ff", "0sYWI=", '"a\\"b"', "v\\0011")] == [b"\0\xff", b"ab", b'a"b', b"v\x011"])
check("a format that counts in steps", [written.in_steps(*x) for x in (((5, 0), (4, 0), 2), ((5, 0), (6, 0), 2), ((5, 9), (5, 0), 1), ((5, 9), (5, 0), 0))] == [True, False, True, False])
print(f"test_written: {checks} checks, {failures} failures")
sys.exit(1 if failures else 0)
