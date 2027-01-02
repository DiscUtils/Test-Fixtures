#!/usr/bin/env python3
"""Check a fixture set against its manifests: the way a consumer checks downloaded fixtures (fixture.md section 3).

Usage:
    python verify-manifest.py MANIFEST... [--images DIR]

For each <slug>.manifest.json: a `sector_size` is 512 or 4096 (absent means 512), and every file of its `images`, `views`, `dumps` and `tally` is present, in the manifest's own folder
else in --images, as the plain file or as `<file>.zst` (the published form, zstd seekable format; the plain file is preferred).
Its size equals `bytes` (a plain file of the wrong size is not hashed), its SHA-256 equals `sha256` (hashed in 1 MiB chunks; of a
`.zst` the decompressed stream), and an image starts with the signature of its `container` (a VHDX: `vhdxfile`). A `.zst` that
the entry's `published` describes also has that size and SHA-256. The disk inside a container is never hashed.
An image with `full_path` has its placeholder at each of the offsets, and the placeholder ends with the place of one of the other files.

Prints one line per problem, `<manifest> [code] message` (codes: manifest-json, then per kind image/view/dump/tally: -missing, -bytes,
-sha256; image-container; full-path; sector-size; zst-read, published-bytes, published-sha256), then a one-line summary. Exit 0 when every manifest checks
out, 1 otherwise. Python 3 standard library only, no other file of the repository: copy it anywhere (`zstandard`, or Python 3.14's
own zstd, is needed only when a `.zst` is met). lint-fixture.py and the build's final validation call verify() from here.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

CHUNK = 1 << 20
SEEK_MAGIC = b"\xb1\xea\x92\x8f"   # the last bytes of a zstd file in the seekable format
SIGNATURES = {"vhdx": b"vhdxfile"}   # the first bytes of each container format ([MS-VHDX] 2.2.1, the file type identifier)
KINDS = (("images", "image"), ("views", "view"), ("dumps", "dump"), ("tally", "tally"))


class _Counting:
    """A file object that hashes and counts the bytes read through it (the `.zst` as stored)."""

    def __init__(self, f):
        self.f, self.h, self.n, self.tail = f, hashlib.sha256(), 0, b""

    def read(self, n=-1):
        b = self.f.read(n)
        self.h.update(b)
        self.n += len(b)
        self.tail = (self.tail + b[-4:])[-4:]
        return b

    def drain(self):
        while self.read(CHUNK):
            pass


def unpacking(raw):
    """a reader of the content of an open `.zst`"""
    try:   # only a published or packed file needs it
        import zstandard
    except ImportError:
        from compression import zstd   # Python 3.14
        return zstd.ZstdFile(raw)
    try:
        return zstandard.ZstdDecompressor().stream_reader(raw, read_across_frames=True)
    except TypeError:   # an older zstandard reads across frames by itself
        return zstandard.ZstdDecompressor().stream_reader(raw)


def digest(path, container=None):
    """(size, sha256 hex, first bytes, (zst size, zst sha256) or None) of the file's content as stored: a plain file's own bytes, a
    `.zst`'s decompressed stream."""
    path = Path(path)
    h, n, head = hashlib.sha256(), 0, b""
    if path.suffix != ".zst":
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(CHUNK), b""):
                if not head:
                    head = chunk[:16]
                h.update(chunk)
                n += len(chunk)
        return n, h.hexdigest(), head, None
    with open(path, "rb") as raw:
        counted = _Counting(raw)
        r = unpacking(counted)
        for chunk in iter(lambda: r.read(CHUNK), b""):
            if not head:
                head = chunk[:16]
            h.update(chunk)
            n += len(chunk)
        counted.drain()
        if counted.tail != SEEK_MAGIC:
            raise ValueError("cut off: its seek table does not end as one")
        return n, h.hexdigest(), head, (counted.n, counted.h.hexdigest())


def full_path(m, entry, path):
    """what is wrong with an image's `full_path`, or None"""
    x = entry["full_path"]
    want = x["placeholder"].encode(x["encoding"])
    if x["names"] not in [e.get("place") for e in m["images"] if e is not entry]:
        return f"no other file has the place {x['names']}"
    if not x["placeholder"].replace("\\", "/").endswith("/" + x["names"]):
        return f"the placeholder does not end with {x['names']}"
    at, left, tail = 0, set(x["offsets"]), b""
    with open(path, "rb") as raw:
        r = unpacking(raw) if Path(path).suffix == ".zst" else raw
        for b in iter(lambda: r.read(CHUNK), b""):
            b = tail + b                         # from file offset `at`
            left -= {o for o in left if o >= at and b[o - at:o - at + len(want)] == want}
            tail = b[-len(want):]
            at += len(b) - len(tail)
    return f"no placeholder at {sorted(left)}" if left else None


def verify(manifest_path, images=None):
    """[(code, message)] of one manifest; images: the folder of the files when they are not beside the manifest."""
    mp = Path(manifest_path)
    try:
        m = json.loads(mp.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        return [("manifest-json", f"cannot read: {e}")]
    if not isinstance(m, dict):
        return [("manifest-json", "not a JSON object")]
    out = []
    if "sector_size" in m and m["sector_size"] not in (512, 4096):
        out.append(("sector-size", f"sector_size is 512 or 4096, not {m['sector_size']!r}"))
    folders = [mp.parent] + ([Path(images)] if images else [])
    for key, kind in KINDS:
        for e in m.get(key) or []:
            if not isinstance(e, dict) or not isinstance(e.get("file"), str):
                continue
            name = e["file"]
            f = next((d / name for d in folders if (d / name).is_file()), None) \
                or next((d / (name + ".zst") for d in folders if (d / (name + ".zst")).is_file()), None)
            if f is None:
                out.append((f"{kind}-missing", f"{name} (or {name}.zst) is in the manifest and not in "
                                               f"{' or '.join(str(d) for d in folders)}"))
                continue
            zst = f.suffix == ".zst"
            if not zst and isinstance(e.get("bytes"), int) and f.stat().st_size != e["bytes"]:
                out.append((f"{kind}-bytes", f"{name}: the manifest says {e['bytes']} bytes, the file has {f.stat().st_size}"))
                continue
            try:
                size, sha, head, stored = digest(f)
            except ImportError:
                out.append(("zst-read", f"{f.name}: the zstandard package is needed to read a .zst and is not installed"))
                continue
            except Exception as x:   # a damaged or truncated .zst
                out.append(("zst-read", f"{f.name}: cannot decompress: {x}"))
                continue
            if zst and isinstance(e.get("bytes"), int) and size != e["bytes"]:
                out.append((f"{kind}-bytes", f"{name}: the manifest says {e['bytes']} bytes, {f.name} decompresses to {size}"))
                continue
            sig = SIGNATURES.get(e.get("container")) if kind == "image" else None
            if sig is not None and not head.startswith(sig):
                out.append(("image-container", f"{name}: the manifest says {e['container']}, the file does not start "
                                               f"with {sig.decode()!r}"))
                continue
            if isinstance(e.get("sha256"), str) and sha != e["sha256"]:
                out.append((f"{kind}-sha256", f"{name}: the manifest says {e['sha256'][:12]}..., the file is {sha[:12]}..."))
            elif kind == "image" and "full_path" in e and (wrong := full_path(m, e, f)):
                out.append(("full-path", f"{name}: {wrong}"))
            pub = e.get("published")
            if stored is not None and isinstance(pub, dict):
                if isinstance(pub.get("bytes"), int) and stored[0] != pub["bytes"]:
                    out.append(("published-bytes", f"{f.name}: published says {pub['bytes']} bytes, the file has {stored[0]}"))
                elif isinstance(pub.get("sha256"), str) and stored[1] != pub["sha256"]:
                    out.append(("published-sha256", f"{f.name}: published says {pub['sha256'][:12]}..., the file is {stored[1][:12]}..."))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("manifests", nargs="+")
    ap.add_argument("--images", help="the folder of the files when they are not beside the manifests")
    a = ap.parse_args()
    bad = 0
    for p in a.manifests:
        problems = verify(p, a.images)
        bad += bool(problems)
        for code, msg in problems:
            print(f"{p} [{code}] {msg}")
    print(f"verify-manifest: {len(a.manifests)} manifest(s), {bad} with problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
