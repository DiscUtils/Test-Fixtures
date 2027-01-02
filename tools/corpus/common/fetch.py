#!/usr/bin/env python3
"""Download the published files of a catalog's fixtures: the `<file>.zst` assets their manifests name (fixture.md section 1).

Usage:
    python fetch.py <catalog> [--to DIR] [--manifests DIR] [--only slug,slug...] [--base-url URL] [--workers 4]

For each manifest in images/<catalog>/ (or --manifests), each image, view, dump and tally entry with a `published` is fetched from
`<base-url>/<published.path>` (`<release>/<file>.zst`) into --to (default: the manifests' folder, where `*.zst` is git-ignored), unless
<file>.zst is already there with the published size and SHA-256. A download is checked against both before it is put in place; a
file that does not match is not kept. --base-url defaults to https://github.com/DiscUtils/Test-Fixtures/releases/download; a folder
with the same layout works too (`file:///d:/mirror`). An image shared by several fixtures is fetched once. --only takes slugs.
verify-manifest.py then checks the set (it reads the `.zst` beside the manifests).

Prints one summary line (fetched, present, not published, failed) and a line per failure. Exit 0 when nothing failed, 1 otherwise.
Python 3.9+, standard library only.
"""
import argparse
import hashlib
import json
import os
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
DEFAULT_BASE = "https://github.com/DiscUtils/Test-Fixtures/releases/download"
KEYS = ("images", "views", "dumps", "tally")


def present(path, pub):
    """True when `path` is a file of the published size and SHA-256."""
    if not path.is_file() or path.stat().st_size != pub["bytes"]:
        return False
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest() == pub["sha256"]


def download(url, dest, pub):
    """Fetch `url` to `dest` through a .part file, checking size and SHA-256 before it is renamed; raises on any mismatch."""
    part = dest.with_name(dest.name + ".part")
    h, n = hashlib.sha256(), 0
    try:
        with urllib.request.urlopen(url, timeout=60) as r, open(part, "wb") as f:
            for chunk in iter(lambda: r.read(1 << 20), b""):
                f.write(chunk)
                h.update(chunk)
                n += len(chunk)
        if n != pub["bytes"]:
            raise ValueError(f"{n} bytes, expected {pub['bytes']}")
        if h.hexdigest() != pub["sha256"]:
            raise ValueError(f"SHA-256 {h.hexdigest()[:12]}..., expected {pub['sha256'][:12]}...")
        os.replace(part, dest)
    finally:
        part.unlink(missing_ok=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("catalog")
    ap.add_argument("--to", help="the folder for the .zst files (default: the manifests' folder)")
    ap.add_argument("--manifests", help="the folder of the manifests (default images/<catalog>/ of this checkout)")
    ap.add_argument("--only", help="slugs, comma-separated")
    ap.add_argument("--base-url", default=DEFAULT_BASE, help="where <published.path> is below (default: the releases of DiscUtils/Test-Fixtures)")
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    folder = Path(a.manifests) if a.manifests else REPO / "images" / a.catalog
    to = Path(a.to) if a.to else folder
    only = set(a.only.split(",")) if a.only else None
    base = a.base_url.rstrip("/")
    want, unpublished = {}, 0
    for p in sorted(folder.glob("*.manifest.json")):
        slug = p.name[:-len(".manifest.json")]
        if only is not None and slug not in only:
            continue
        m = json.loads(p.read_text(encoding="utf-8"))
        for k in KEYS:
            for e in m.get(k) or []:
                pub = e.get("published")
                if not pub:
                    unpublished += 1
                else:
                    want[pub["path"].rsplit("/", 1)[1]] = pub
    if only is not None and not want and not unpublished:
        print(f"fetch: no manifest of {a.only} in {folder}", file=sys.stderr)
        return 2
    to.mkdir(parents=True, exist_ok=True)

    def one(item):
        name, pub = item
        dest = to / name
        try:
            if present(dest, pub):
                return "present", None
            download(f"{base}/{pub['path']}", dest, pub)
            return "fetched", None
        except Exception as x:
            return "failed", f"FAIL {name}: {x}"

    count = {"fetched": 0, "present": 0, "failed": 0}
    with ThreadPoolExecutor(a.workers) as ex:
        for state, why in ex.map(one, sorted(want.items())):
            count[state] += 1
            if why:
                print(why)
    print(f"fetch {a.catalog}: {len(want)} file(s): fetched={count['fetched']} present={count['present']} "
          f"not-published={unpublished} failed={count['failed']}")
    return 1 if count["failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
