#!/usr/bin/env python3
"""The stored images (kept plain or as .zst) through this format's own readers, which read raw disks: each is unpacked, looked at and deleted.

Usage (in WSL, from the repository root):
  stored.py [--store DIR] [--jobs N] [SLUG...]     against-linux.py and the named wrong readers over each image; a line per image with something to say
  stored.py --unpack DIR [--store DIR] SLUG...     only the raw disks, as DIR/SLUG.raw

Without SLUG every image; of the broken forms (break-plan.tsv) only against-linux.py (the wrong readers need the volume before the break:
wrongreaders.py --unbroken). Exit 0, or 1 when an
image could not be read or a reader said something."""
import argparse
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3] / "tools" / "corpus" / "common"))
import fixturelib as fl  # noqa: E402
sys.path.insert(0, str(HERE))
import wrongreaders  # noqa: E402

TAIL = "-img0.vhdx"


def look(path, work):
    """What the readers say of one stored image that is not as it should be."""
    slug = path.name.removesuffix(TAIL)
    raw = fl.unpack_image(path, Path(work) / f"{slug}.raw")
    try:
        said = []
        for script, fine in (("against-linux.py", lambda x: x.startswith("1 compared, 0 ")), ("wrongreaders.py", lambda x: "THE SAME" not in x and "Error" not in x)):
            if script == "wrongreaders.py" and slug in wrongreaders.breaks():
                continue
            r = subprocess.run([sys.executable, "-B", str(HERE / script), str(raw)], capture_output=True, text=True, encoding="utf-8")
            lines = r.stdout.splitlines()
            said += [x for x in lines if not fine(x)] + ([] if lines else [f"{script} said nothing: {(r.stderr.strip().splitlines() or ['no message'])[-1]}"])
        return said
    finally:
        raw.unlink()


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--store", type=Path, default=fl.image_dir("udf"))
    a.add_argument("--unpack", type=Path)
    a.add_argument("--jobs", type=int, default=4)
    a.add_argument("slugs", nargs="*")
    a = a.parse_args()
    paths = [a.store / (s + TAIL) for s in a.slugs] or list(fl.kept_files(a.store, "*" + TAIL))
    if a.unpack:
        a.unpack.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="stored-") as work:
            for p in paths:                                     # here first: a Windows drive takes no holes
                raw = fl.unpack_image(p, Path(work) / (p.name.removesuffix(TAIL) + ".raw"))
                if raw.stat().st_size > 64 << 30:
                    print(f"{raw.name}: {raw.stat().st_size >> 30} GiB, left packed")
                else:
                    shutil.copyfile(raw, a.unpack / raw.name)
                raw.unlink()
        return 0
    bad = 0

    def one(p):
        try:
            return p, look(p, work)
        except (fl.Fatal, OSError, subprocess.CalledProcessError) as x:
            return p, [f"cannot be read: {x}"]
    with tempfile.TemporaryDirectory(prefix="stored-") as work, ThreadPoolExecutor(a.jobs) as pool:
        for p, said in pool.map(one, paths):
            if said:
                bad += 1
                print(p.name.removesuffix(TAIL), " / ".join(said)[:600], flush=True)
    print(f"{len(paths)} images looked at, {bad} with something to say")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
