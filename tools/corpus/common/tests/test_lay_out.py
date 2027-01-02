#!/usr/bin/env python3
"""Tests of lay-out.py, and of what verify-manifest.py says of a full path.
Run: python tools/corpus/common/tests/test_lay_out.py   (exit 1 on a failed expectation; standard library only)"""
import hashlib
import importlib.util
import json
import ntpath
import os
import posixpath
import sys
import tempfile
from pathlib import Path

COMMON, failures = Path(__file__).resolve().parents[1], 0


def module(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), COMMON / (name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


lay, ver = module("lay-out"), module("verify-manifest")


def check(name, cond, shown=""):
    global failures
    failures += not cond
    print(f"{'ok  ' if cond else 'FAIL'} {name}" + (f": {shown}" if not cond else ""))


def refusal(call, *a, **k):
    try:
        call(*a, **k)
    except lay.Problem as e:
        return str(e)
    return ""


for folder, encoding, flavour in (("C:\\a b", "utf-16-le", ntpath), ("C:\\", "utf-16-le", ntpath), ("C:\\J\u00fcrgen", "utf-16-le", ntpath), ("/tmp", "ascii", posixpath), ("/", "ascii", posixpath)):
    size = 200 * len("x".encode(encoding))
    made, path = lay.filled(folder, "base/p.vhd", size, encoding)
    check(f"{folder}: the path has the size", len(path.encode(encoding)) == size and path == flavour.join(made, "base", "p.vhd") and flavour.dirname(made) == folder.rstrip("\\/") + ("" if len(folder) > 3 or folder == "/tmp" else flavour.sep), path)
check("the longest folder", len(lay.filled("/" + "d" * 186, "b/p", 200, "ascii")[1]) == 200 and lay.filled("/" + "d" * 193, "b/p", 200, "ascii")[0][-2:] == "/f")
check("a folder one character too long", "1 character(s) too long" in refusal(lay.filled, "/" + "d" * 194, "b/p", 200, "ascii"))
check("a folder that the text cannot hold", "cannot hold" in refusal(lay.filled, "/J\u00fcrgen", "b/p", 200, "ascii"))
check("no full path", "no full path" in refusal(lay.filled, "a/b", "b/p", 200, "ascii"))

with tempfile.TemporaryDirectory(prefix="c-lay-") as t:
    t = Path(t)
    def fixture(form, start, encoding, **change):
        holder = lay.filled(start, "base/p.bin", 200 * len("x".encode(encoding)), encoding, "")[1]
        child = bytes(ver.CHUNK - 100) + holder.encode(encoding) + b"behind"      # over the border of two chunks
        files = {"x-img0.bin": child, "x-img1.bin": bytes(1 << 21) + b"parent"}
        for n, b in files.items():
            (t / n).write_bytes(b)
        entry = lambda n, **more: {"file": n, "container": "none", "bytes": len(files[n]), "sha256": hashlib.sha256(files[n]).hexdigest(), **more}
        full = {"placeholder": holder, "encoding": encoding, "offsets": [ver.CHUNK - 100], "names": "base/p.bin", "form": form, **change}
        m = {"fixture": "x-y-" + form, "images": [entry("x-img0.bin", role="image", place="child/d.bin", full_path=full), entry("x-img1.bin", role="parent", place="base/p.bin")]}
        (t / "m.json").write_text(json.dumps(m))
        return holder, child
    here = "windows" if os.name == "nt" else "native"
    for form, start, encoding in (("native", "/srv/a", "ascii"), ("windows", "X:\\a", "utf-16-le")):
        holder, child = fixture(form, start, encoding)
        check(f"{form}: the manifest is right", ver.verify(t / "m.json") == [], ver.verify(t / "m.json"))
        if form == "native" or here == "windows":
            disk = Path(lay.lay_out(t / "m.json", t / form))
            real = str(disk.parents[1] / "base" / "p.bin")
            got = disk.read_bytes()
            check(f"{form}: the real path is in the file, and nothing else changed", got == child.replace(holder.encode(encoding), real.encode(encoding)) and len(got) == len(child) and real.encode(encoding) in got)
            check(f"{form}: the parent is there", Path(real).read_bytes() == (t / "x-img1.bin").read_bytes())
            check(f"{form}: not twice into one folder", "there already" in refusal(lay.lay_out, t / "m.json", t / form))
        else:
            check("windows: no such path on this system", "--seen-as" in refusal(lay.lay_out, t / "m.json", t / form))
        seen = lay.lay_out(t / "m.json", t / (form + "-guest"), seen_as="C:\\corpus\\r")
        made = ntpath.dirname(ntpath.dirname(seen))
        real = ntpath.join(made, "base", "p.bin")
        check(f"{form}: seen on another system", real.encode(encoding) in (t / (form + "-guest") / ntpath.basename(made) / "child" / "d.bin").read_bytes() and len(real) == 200, seen)
        kept = Path(lay.lay_out(t / "m.json", t / (form + "-stored"), as_stored=True))
        check(f"{form}: as stored", kept.read_bytes() == child)
    for what, change, words in (("another offset", {"offsets": [ver.CHUNK - 100, 7]}, "at [7]"), ("no such place", {"names": "base/q.bin"}, "no other file")):
        fixture("native", "/srv/a", "ascii", **change)
        said = ver.verify(t / "m.json")
        check(f"verify-manifest: {what}", len(said) == 1 and said[0][0] == "full-path" and words in said[0][1], said)
    fixture("native", "/srv/a", "ascii")
    (t / "x-img1.bin").write_bytes(b"another file")
    check("another file than the manifest's", "is not the manifest's" in refusal(lay.lay_out, t / "m.json", t / "bad") and not list((t / "bad").iterdir()))
print(f"test_lay_out: {failures} failure(s)")
sys.exit(1 if failures else 0)
