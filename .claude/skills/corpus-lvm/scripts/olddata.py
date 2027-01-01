#!/usr/bin/env python3
"""Checks a design's `"old_data"`: the old data that a wrong reader would show must really lie where a right one reads something else.

    olddata.py SLUG       reads the stored images of the fixture; exit 1 and `SLUG: NOT CLEAN` when a place does not hold it

`"old_data": {"/VG/LV@OFF+LEN": "<what lay there>"}` (without @: the whole LV). Not the engine's `"stale"` (exposes.py), which names a line of
the view and asks for any old byte: this one asks for the named identity in a place that may be in no view. LV is the volume that holds the raw bytes, often a hidden one
(`x_fast_cvol`, `x_pool_tdata`); `disk0@...` is a disk. At least half of the 4 KiB blocks must hold old bytes: those of the identity
`/old/...` that the text names, else any byte that is not zero. try-design.py checks each try, `try-design.py --final SLUG` builds and checks
the stored images. In WSL as root, from the repository root."""
import json
import re
import shutil
import sys
from pathlib import Path

REPO = next(p for p in Path(__file__).resolve().parents if (p / "tools" / "corpus").is_dir())
sys.path.insert(0, str(REPO / "tools" / "corpus" / "common"))
import fixturelib as fl  # noqa: E402
import lvmdisk as ld  # noqa: E402


def problems(design, disks):
    want = design.get("old_data") or {}
    if not want:
        return []
    out, stack = [], ld.Stack([ld.Disk(str(d)) for d in disks])
    try:
        for path, what in want.items():
            m = re.fullmatch(r"(?:disk(\d+)|/([^/@]+)/([^/@]+))(?:@(\d+)\+(\d+))?", path)
            if not m:
                out.append(f"stale data: {path}: not /VG/LV@OFF+LEN or diskN@OFF+LEN")
                continue
            try:
                dev = stack.pvs[int(m[1])].disk if m[1] else stack.plain(stack.vgs[m[2]], m[3])
            except (KeyError, IndexError, ld.Unsupported, ld.Bad) as e:
                out.append(f"stale data: {path}: no such volume ({e})")
                continue
            old = re.search(r"/old/[^\s,;]+", what)
            at, n = (int(m[4]), int(m[5])) if m[4] else (0, dev.size)
            blocks = [dev.read(a, min(4096, at + n - a)) for a in range(at, at + n, 4096)]
            held = sum((old[0].encode() in b) if old else bool(b.strip(b"\0")) for b in blocks)
            if not blocks or held * 2 < len(blocks):
                out.append(f"stale data: {path}: {held} of {len(blocks)} blocks hold old bytes")
    finally:
        for p in stack.pvs:
            close = getattr(p.disk, "close", None)
            if close:
                close()
    return out


def stored(slug, work):
    """The problems of the stored images, unpacked under `work`."""
    design = json.loads((REPO / "catalog" / "lvm" / "designs" / f"{slug}.json").read_text(encoding="utf-8"))
    if not design.get("old_data"):
        return None
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    try:
        disks = []
        for n in range(1 + len(design["configuration"].get("devices") or [])):
            disks.append(work / f"{n}.dd")
            fl.unpack_image(fl.image_dir("lvm") / f"{slug}-img{n}.vhdx", disks[-1])
        return problems(design, disks)
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    bad = stored(sys.argv[1], Path("/root") / f"stale-{sys.argv[1]}")
    print("\n".join([*bad, f"{sys.argv[1]}: NOT CLEAN"]) if bad else "stale data: " + ("none named" if bad is None else "in place"))
    sys.exit(1 if bad else 0)
