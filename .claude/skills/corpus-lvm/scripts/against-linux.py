#!/usr/bin/env python3
"""The right reader (lvmcheck.Checked) against what Linux read of the same volumes (the view in images/lvm), valid images and breaks alike: whether each
volume of the text has content, which of its ranges, and the SHA-256. A wrong right reader would make the proofs of wrong.py worthless.

    against-linux.py [SLUG...]          the volumes where they differ in more or less than catalog/lvm/linux-differs.tsv says (image, object, what Linux
                                        has, what the reader has, why, who is right); exit 1 when there is one, or when an image cannot be compared
    against-linux.py --all [SLUG...]    every difference, as the first four columns of that table, and the reader's error behind it

A volume over 8 GiB is compared where the driver's nine samples of 64 KiB are (`lvm:samples`); the last line names those. Without a slug every image with a view is compared. In WSL, from the root of the repo;
it unpacks one image at a time to $CORPUS_UNPACK_DIR (or /root)."""
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[3] / "tools" / "corpus" / "common")]
import fixturelib as fl      # noqa: E402
import lvmcheck as lc        # noqa: E402
import lvmdisk as ld         # noqa: E402
import wrong                 # noqa: E402

BIG = 1 << 33      # a volume up to this size is read whole
KNOWN = Path("catalog/lvm/linux-differs.tsv")


def word(s):
    return "nothing" if s is None else "reads" if s[0] else "reads a part"


def reason(dev, why):
    """The error behind what the reader does not read."""
    for at in range(0, dev.size if dev is not None and why is None else 0, 65536):
        try:
            dev.read(at, min(65536, dev.size - at))
        except Exception as e:
            why = e
            break
    return " ".join(str(why).split()) if why is not None else ""


def differs(slug, work):
    """([(object, what Linux has, what the reader has, the reader's error)], volumes compared, those compared by samples)"""
    design = json.loads(Path(f"catalog/lvm/designs/{slug}.json").read_text(encoding="utf-8"))
    lines = (json.loads(x) for x in Path(f"images/lvm/{slug}.view.jsonl").read_text(encoding="utf-8").splitlines())
    view = {e["path"]: e for e in lines if "path" in e}
    disks = []
    for n in range(1 + len(design["configuration"].get("devices") or [])):
        fl.unpack_image(fl.image_dir("lvm") / f"{slug}-img{n}.vhdx", work / f"{n}.dd")
        disks.append(ld.Disk(str(work / f"{n}.dd")))
    try:
        s, why, out, tried, large = lc.Checked(disks), {}, [], 0, []
        volumes = wrong.shown(s, why)
        for g, e in s.refused.items():
            if any(p.startswith(f"/{g}/") and view[p].get("content") for p in view):
                out.append((f"/{g}", "reads", "refuses the group", str(e)))
        for p, dev in volumes.items():
            tried += 1
            line = view.get(p) or {}
            if dev is not None and dev.size > BIG:
                theirs = sorted(map(tuple, line.get("lvm:samples") or [])) or None
                places = [at for at, _ in theirs or [(0, "")]]
                try:
                    mine = [(at, hashlib.sha256(dev.read(at, 65536)).hexdigest()) for at in places]
                except wrong.FAILS as e:
                    mine, why[p] = None, e
                large.append(f"{slug} {p} ({len(theirs) if theirs else 'the driver has none'})")
            else:
                mine, theirs = wrong.summary(dev), wrong.driver(line)
            if mine != theirs:
                a, b = word(theirs), word(mine)
                out.append((p, a, b if a != b else "other data", reason(dev if dev is None or dev.size <= BIG else None, why.get(p))))
        return out, tried, large
    finally:
        for d in disks:
            d.f.close()


def main():
    every, slugs = "--all" in sys.argv, [x for x in sys.argv[1:] if not x.startswith("--")]
    slugs = sorted(slugs or (p.name[:-11] for p in Path("images/lvm").glob("lvm-*.view.jsonl")))
    known = [tuple(x.split("\t")[:4]) for x in KNOWN.read_text(encoding="utf-8").splitlines()[1:]] if KNOWN.is_file() and not every else []
    work = Path(os.environ.get("CORPUS_UNPACK_DIR") or "/root") / f"against-linux-{os.getpid()}"
    tried = found = 0
    large = []
    for slug in slugs:
        work.mkdir()
        try:
            d, n, big = differs(slug, work)
        except Exception as e:
            print(slug, "", "", "NOT COMPARED", f"{type(e).__name__} {e}", sep="\t", flush=True)
            found += 1
            continue
        finally:
            shutil.rmtree(work)
        tried += n
        large += big
        mine, table = {(slug, *x[:3]): x[3] for x in d}, [x for x in known if x[0] == slug]
        lines = [(*x, e) for x, e in mine.items() if x not in table] + [(slug, x[1], "in the table", "no longer so") for x in table if x not in mine]
        found += len(lines)
        for x in lines:
            print(*x, sep="\t", flush=True)
    for x in sorted({x[0] for x in known} - {p.name[:-11] for p in Path("images/lvm").glob("lvm-*.view.jsonl")}):
        print(x, "", "in the table", "no such image", sep="\t")
        found += 1
    print(f"{len(slugs)} images, {tried} volumes compared, {found} differ {'' if every else 'from the table'}".rstrip())
    print(f"{len(large)} over {BIG >> 30} GiB compared by samples: {', '.join(large)}" if large else "none too large")
    return 1 if found and not every else 0


if __name__ == "__main__":
    sys.exit(main())
