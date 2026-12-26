#!/usr/bin/env python3
"""What the volumes that Linux refuses hold, for a reader that takes them: their view says only `refused`.

    refused-trees.py [--write]      checks catalog/fat/refused-trees.tsv against the stored images; --write writes it

One row a file: image, path, size, SHA-256, and what mtools 4.0.50 gives for it (`same`, `other data` and its SHA-256, `nothing`). The tree is that of the right reader
(fatread.py) with the one leniency that the volume needs (`takes`, a name of mistakes.txt; from siblings.tsv, the rows without a sibling), not of mtools:
mtools rounds the root's sectors down where the format rounds them up, and then reads every file from the wrong place.
Each image is unpacked, read and deleted; one that is not finished is named and left out. In WSL, from the repository root. Exit 1 when the table is not
what the images give, or an image is left out."""
import csv
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path[:0] = [str(HERE), str(REPO / "tools" / "corpus" / "phase2"), str(REPO / "tools" / "corpus" / "common")]
import fixturelib as fl  # noqa: E402  (it sets the memory limit)
import finished  # noqa: E402
from fatread import Reader  # noqa: E402
from wrongreaders import design_options  # noqa: E402

CATALOG = REPO / "catalog" / "fat"
TABLE = CATALOG / "refused-trees.tsv"
MCOPY = "/opt/corpus/tools/mtools-4.0.50/bin/mcopy"
HEAD = "image\ttakes\tpath\tsize\tsha256\tmtools\n"


def rows(slug, mistakes, raw):
    r = Reader(raw, design_options(json.loads((CATALOG / "designs" / f"{slug}.json").read_text(encoding="utf-8"))), mistakes).all()
    if r.get("refused"):
        raise ValueError(f"{slug}: refused with {mistakes}: {r['refused']}")
    for path, o in sorted(r["tree"].items()):
        if o["type"] != "file":
            continue
        if o.get("error"):
            raise ValueError(f"{slug}: {path}: {o['error']}")
        c = subprocess.run([MCOPY, "-i", str(raw), "::" + path, "-"], capture_output=True, env={**os.environ, "MTOOLS_SKIP_CHECK": "1"}).stdout
        other = "nothing" if not c else "same" if hashlib.sha256(c).hexdigest() == o["sha"] else "other data, " + hashlib.sha256(c).hexdigest()
        yield f"{slug}\t{' '.join(mistakes)}\t{path}\t{o['size']}\t{o['sha']}\t{other}\n"


def main():
    with (CATALOG / "siblings.tsv").open(encoding="utf-8", newline="") as f:
        want = {}
        for x in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            if x["sibling"] == "-":
                want.setdefault(x["image"], []).append(x["mistake"])
    out, bad = [], 0
    with tempfile.TemporaryDirectory(prefix="refused-") as work:
        for slug, mistakes in sorted(want.items()):
            if why := finished.why_not(slug):
                print(f"{slug}: left out, {why}"[:160])
                bad += 1
                continue
            raw = fl.unpack_image(fl.image_dir("fat") / f"{slug}-img0.vhdx", Path(work) / "raw")
            got = list(rows(slug, mistakes, raw))
            raw.unlink()
            if not got:
                raise ValueError(f"{slug}: no file in it")
            out += got
    text = HEAD + "".join(out)
    if "--write" in sys.argv:
        TABLE.write_text(text, encoding="utf-8", newline="\n")
    elif not TABLE.is_file() or TABLE.read_text(encoding="utf-8") != text:
        print("refused-trees.tsv is not what the images give")
        bad += 1
    print(f"{len(want)} volumes that Linux refuses, {len(out)} files, {bad} problem(s)")
    return bad > 0


if __name__ == "__main__":
    sys.exit(main())
