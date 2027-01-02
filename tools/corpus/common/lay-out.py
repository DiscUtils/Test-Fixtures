#!/usr/bin/env python3
"""Lay a fixture of several files out in a folder, as a reader has to find them: each file unpacked at its `place`, and a full path that names a parent made true.

Usage:
    python lay-out.py MANIFEST FOLDER [--images DIR] [--seen-as PATH] [--as-stored]

Makes one new folder in FOLDER, puts the files there and prints the path of the one to open. A file of the manifest is taken from the manifest's own folder, else from
--images, plain or as `<file>.zst`, and its size and SHA-256 are checked as stored.

A disk may name its parent by a full path alone. Its entry then has `full_path`: the stored file holds a placeholder, and the new folder gets a name filled up so that the parent's
real full path has as many bytes as the placeholder. The real path replaces it byte for byte, so no length, offset or padding changes. --as-stored leaves the
placeholder there, for a reader whose file lookup the test intercepts, or to see that nothing else leads to the parent.

--seen-as: FOLDER as the reader will see it, when the files go to another system afterwards (C:\\corpus\\x for a virtual machine). A format that knows only Windows paths (`form`
`windows`) needs it where this script does not run on Windows.

Exit 0, or 1 with one line that says what is wrong: FOLDER's path is too long, the new folder is there already, a file is missing or another one. Python 3 standard library
only, no other file of the repository: copy it anywhere (`zstandard`, or Python 3.14's own zstd, is needed only for a `.zst`).
"""
import argparse
import hashlib
import json
import ntpath
import os
import posixpath
import shutil
import sys
from pathlib import Path

CHUNK = 1 << 20
LONGEST_NAME = 255


class Problem(Exception):
    pass


def filled(folder, names, size, encoding, start="full-path-"):
    """(the new folder, the full path of `names` in it), in the form that `folder` has; the path takes `size` bytes in `encoding`"""
    windows = bool(ntpath.splitdrive(folder)[0])
    flavour = ntpath if windows else posixpath
    if not flavour.isabs(folder):
        raise Problem(f"{folder} is no full path")
    try:
        unit = len("x".encode(encoding))
        bare = len(flavour.join(folder, "", *names.split("/")).encode(encoding)) + len(flavour.sep.encode(encoding))
    except UnicodeEncodeError as e:
        raise Problem(f"{folder} has characters that the disk's text cannot hold ({encoding})") from e
    left = (size - bare) // unit
    if not windows and '"' in folder:
        raise Problem(f'{folder} has a " in it')
    if left < 1:
        raise Problem(f"the path of {folder} is {1 - left} character(s) too long: the disk has room for a full path of {size // unit}. Take a folder nearer to the root")
    if left > LONGEST_NAME:
        raise Problem(f"{size // unit} characters cannot be reached with one folder name below {folder}")
    made = flavour.join(folder, start[:left].ljust(left, "x"))
    path = flavour.join(made, *names.split("/"))
    assert len(path.encode(encoding)) == size
    return made, path


def content(path):
    """the chunks of a stored file, unpacked"""
    with open(path, "rb") as raw:
        if path.suffix != ".zst":
            yield from iter(lambda: raw.read(CHUNK), b"")
            return
        try:
            import zstandard
        except ImportError:
            try:
                from compression import zstd   # Python 3.14
            except ImportError:
                raise Problem(f"{path.name}: the zstandard package is needed to read a .zst") from None
            r = zstd.ZstdFile(raw)
        else:
            try:
                r = zstandard.ZstdDecompressor().stream_reader(raw, read_across_frames=True)
            except TypeError:   # an older zstandard reads across frames by itself
                r = zstandard.ZstdDecompressor().stream_reader(raw)
        yield from iter(lambda: r.read(CHUNK), b"")


def copy(source, target, entry):
    """unpacks a file with its holes, and checks that it is the manifest's"""
    target.parent.mkdir(parents=True, exist_ok=True)
    h, n = hashlib.sha256(), 0
    with open(target, "xb") as f:
        for b in content(source):
            h.update(b)
            if b.count(0) != len(b):
                f.seek(n)
                f.write(b)
            n += len(b)
        f.truncate(n)
    if (n, h.hexdigest()) != (entry["bytes"], entry["sha256"]):
        raise Problem(f"{source} is not the manifest's {entry['file']}")


def replace(path, full, new):
    old, new = (t.encode(full["encoding"]) for t in (full["placeholder"], new))
    if len(old) != len(new):
        raise Problem(f"{path.name}: the new path takes {len(new)} bytes and the placeholder {len(old)}")
    with open(path, "r+b") as f:
        for at in full["offsets"]:
            f.seek(at)
            if f.read(len(old)) != old:
                raise Problem(f"{path.name}: no placeholder at {at}")
            f.seek(at)
            f.write(new)


def lay_out(manifest, folder, images=None, seen_as=None, as_stored=False):
    """the path to open, as the reader sees it"""
    manifest = Path(manifest)
    m = json.loads(manifest.read_text(encoding="utf-8"))
    entries = m["images"]
    for e in entries:
        if e.get("container") != "none" or "place" not in e:
            raise Problem(f"{e['file']} has no `place`: it is a container that only holds a disk")
    folder = os.path.abspath(folder)
    seen = seen_as or folder
    if ntpath.splitdrive(seen)[0]:
        seen = seen.replace("/", "\\")
    named = [e["full_path"] for e in entries if "full_path" in e]
    flavour = ntpath if ntpath.splitdrive(seen)[0] else posixpath
    if named:
        if any(x["form"] == "windows" for x in named) and flavour is not ntpath and not as_stored:
            raise Problem("the format has only Windows paths: give the folder that the reader will see with --seen-as, or intercept the lookup of the placeholder (--as-stored)")
        first = named[0]
        made = filled(seen, first["names"], len(first["placeholder"].encode(first["encoding"])), first["encoding"])[0] if not as_stored else flavour.join(seen, m["fixture"])
    else:
        made = flavour.join(seen, m["fixture"])
    real = Path(folder, flavour.basename(made))
    sources = {}
    for e in entries:
        places = [d / (e["file"] + end) for d in (manifest.parent, *([Path(images)] if images else [])) for end in ("", ".zst")]
        sources[e["file"]] = next((p for p in places if p.is_file()), None)
        if sources[e["file"]] is None:
            raise Problem(f"{e['file']} is neither beside the manifest nor in --images")
    if real.exists():
        raise Problem(f"{real} is there already")
    real.mkdir(parents=True)
    try:
        for e in entries:
            target = Path(real, *e["place"].split("/"))
            copy(sources[e["file"]], target, e)
            if "full_path" in e and not as_stored:
                full = e["full_path"]
                replace(target, full, flavour.join(made, *full["names"].split("/")))
    except BaseException:
        shutil.rmtree(real, ignore_errors=True)     # it was made here, a moment ago
        raise
    return flavour.join(made, *next(e["place"] for e in entries if e["role"] == "image").split("/"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("manifest")
    ap.add_argument("folder")
    ap.add_argument("--images", help="the folder of the files when they are not beside the manifest")
    ap.add_argument("--seen-as", help="the folder as the reader will see it")
    ap.add_argument("--as-stored", action="store_true", help="leave the placeholder in the file")
    a = ap.parse_args()
    try:
        print(lay_out(a.manifest, a.folder, a.images, a.seen_as, a.as_stored))
    except (Problem, OSError) as e:
        print(f"lay-out: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
