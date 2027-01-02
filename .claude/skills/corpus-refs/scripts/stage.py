#!/usr/bin/env python3
"""Gives Windows a stored volume as a disk: a sparse, dynamic VHDX with one MBR partition at 1 MiB that holds the volume (WSL, as root, repository root).

  stage.py SLUG...        from the image store; writes .corpus-work/refs/p2/stage/SLUG.vhdx and SLUG.sha256 (of the raw volume), and raw/SLUG.img for the
                          outside readers with --raw FOLDER
Nothing is attached.
"""
import json, os, sys
from pathlib import Path
REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO / "tools" / "corpus" / "common"))
import fixturelib as fl
import wrap_vhdx


def main(a):
    out = REPO / ".corpus-work/refs/p2/stage"; out.mkdir(parents=True, exist_ok=True); keep = None
    if "--raw" in a: i = a.index("--raw"); keep = Path(a[i + 1]); a = a[:i] + a[i + 2:]; keep.mkdir(parents=True, exist_ok=True)
    for slug in a:
        design = json.loads((REPO / f"catalog/refs/designs/{slug}.json").read_text(encoding="utf-8")); raw = (keep or Path("/root")) / f"{slug}.img"; raw.unlink(missing_ok=True)
        fl.unpack_image(fl.image_dir("refs") / f"{slug}-img0.vhdx", raw)
        disk = out / f"{slug}.vhdx"; disk.unlink(missing_ok=True); d = wrap_vhdx.wrap(raw, disk, design.get("configuration", {}).get("sector_size", 512), signature=b"refs"); (out / f"{slug}.sha256").write_text(d + "\n"); print(slug, d[:16], os.path.getsize(out / f"{slug}.vhdx") >> 20, "MiB")
        if not keep: raw.unlink()


if __name__ == "__main__": main(sys.argv[1:])
