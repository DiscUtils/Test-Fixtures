#!/usr/bin/env python3
"""The disks of a stored image as sparse raw files: stored.py SLUG DEST[...]   DEST: the path of the image, then one for each further disk. In WSL, from the repository root, with
CORPUS_IMAGE_STORE as build-disk.sh sets it. Python 3.9+, standard library only."""
import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO / "tools" / "corpus" / "common"))
import casebook  # noqa: E402
import fixturelib as fl  # noqa: E402


def folder(case):
    """The folder of a case on the disks: /cases/<the name that it had when they were built>, which names.tsv translates."""
    return "/cases/" + next((r["old"] for r in casebook.names(REPO / "catalog" / "reiser3") if r["new"] == case), case)


def disks(slug, dests):
    """{index: raw file} of the disks that are there."""
    man = json.loads((REPO / "images" / "reiser3" / f"{slug}.manifest.json").read_text(encoding="utf-8"))
    out = {}
    for n, e in enumerate(man["images"]):
        src = fl.image_dir("reiser3") / e["file"]
        if n < len(dests) and not e.get("missing"):
            if os.path.exists(dests[n]):
                os.unlink(dests[n])
            fl.unpack_image(src, Path(dests[n]))
            out[n] = dests[n]
    return out


if __name__ == "__main__":
    disks(sys.argv[1], sys.argv[2:])
