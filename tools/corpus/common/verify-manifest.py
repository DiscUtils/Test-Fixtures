#!/usr/bin/env python3
"""Check a fixture set against its manifests: the way a consumer checks downloaded fixtures (fixture.md section 3).

Usage:
    python verify-manifest.py MANIFEST... [--images DIR]

For each <slug>.manifest.json: every file of its `images` is present (in the manifest's own folder, else in --images), its size
equals `bytes` (checked first: a file of the wrong size is not hashed), it starts with the signature of its `container` (a VHDX:
`vhdxfile`), and its SHA-256 equals `sha256` (hashed in 1 MiB chunks: the container file as stored, never the disk inside it);
the views and dumps the manifest names exist beside it, and so does its tally.

Prints one line per problem, `<manifest> [code] message` (codes: manifest-json, image-missing, image-bytes, image-container,
image-sha256, view-missing, dump-missing, tally-missing), then a one-line summary. Exit 0 when every manifest checks out, 1 otherwise.
Python 3 standard library only, no other file of the repository: copy it anywhere. lint-fixture.py and the build's final
validation call verify() from here.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

CHUNK = 1 << 20
SIGNATURES = {"vhdx": b"vhdxfile"}   # the first bytes of each container format ([MS-VHDX] 2.2.1, the file type identifier)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(CHUNK), b""):
            h.update(chunk)
    return h.hexdigest()


def verify(manifest_path, images=None):
    """[(code, message)] of one manifest; images: the folder of the images when they are not beside the manifest."""
    mp = Path(manifest_path)
    try:
        m = json.loads(mp.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        return [("manifest-json", f"cannot read: {e}")]
    if not isinstance(m, dict):
        return [("manifest-json", "not a JSON object")]
    out = []
    folders = [mp.parent] + ([Path(images)] if images else [])
    for e in m.get("images") or []:
        if not isinstance(e, dict) or not isinstance(e.get("file"), str):
            continue
        f = next((d / e["file"] for d in folders if (d / e["file"]).is_file()), None)
        if f is None:
            out.append(("image-missing", f"{e['file']} is in the manifest and not in {' or '.join(str(d) for d in folders)}"))
            continue
        size = f.stat().st_size
        if isinstance(e.get("bytes"), int) and size != e["bytes"]:
            out.append(("image-bytes", f"{e['file']}: the manifest says {e['bytes']} bytes, the file has {size}"))
            continue
        sig = SIGNATURES.get(e.get("container"))
        if sig is not None:
            with open(f, "rb") as fh:
                if fh.read(len(sig)) != sig:
                    out.append(("image-container", f"{e['file']}: the manifest says {e['container']}, the file does not start "
                                                   f"with {sig.decode()!r}"))
                    continue
        if isinstance(e.get("sha256"), str):
            got = sha256_file(f)
            if got != e["sha256"]:
                out.append(("image-sha256", f"{e['file']}: the manifest says {e['sha256'][:12]}..., the file is {got[:12]}..."))
    for key, code in (("views", "view-missing"), ("dumps", "dump-missing"), ("tally", "tally-missing")):
        for e in m.get(key) or []:
            if isinstance(e, dict) and isinstance(e.get("file"), str) and not (mp.parent / e["file"]).is_file():
                out.append((code, f"{e['file']} is in the manifest and not beside it"))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("manifests", nargs="+")
    ap.add_argument("--images", help="the folder of the images when they are not beside the manifests")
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
