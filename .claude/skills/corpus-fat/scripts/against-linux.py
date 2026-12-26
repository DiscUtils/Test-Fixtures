#!/usr/bin/env python3
"""The right reader of the proofs (fatread.py) against what Linux showed of the same image: the stored view. A wrong right reader would make its proofs
worthless. Compared: mounted or refused, the names, what fails, kinds, sizes, the data's SHA-256, short names, attributes, times, the serial number, the
clusters and the free ones; and the label, which that driver does not give, against fatlabel, mlabel and blkid: two of the three must show it.

    against-linux.py [SLUG|PATTERN* ...]      a line for each difference (all stored images without a name)

catalog/fat/linux-differs.tsv holds the differences that stay (image, the difference as printed here, why, who is right); one of them that is gone is named too.
An image whose design, view or bytes changed since its build ended (finished.py) is named and fails.
Each image is unpacked, read and deleted. In WSL, from the repository root. Exit 1 when something differs. Python 3.9+, standard library only."""
import fnmatch
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path[:0] = [str(HERE), str(REPO / "tools" / "corpus" / "phase2"), str(REPO / "tools" / "corpus" / "common")]
import fixturelib as fl  # noqa: E402  (it sets the memory limit)
import labels  # noqa: E402
import phase2  # noqa: E402
import finished  # noqa: E402
from fatread import Reader  # noqa: E402
from wrongreaders import design_options  # noqa: E402

TAIL = "-img0.vhdx"
KNOWN = REPO / "catalog" / "fat" / "linux-differs.tsv"
DESIGNS = REPO / "catalog" / "fat" / "designs"


def differs(img, slug):
    design = json.loads((DESIGNS / f"{slug}.json").read_text(encoding="utf-8"))
    head, *lines = (json.loads(x) for x in (REPO / "images" / "fat" / f"{slug}.view.jsonl").read_text(encoding="utf-8").splitlines())
    vol, mine = head["volume"], Reader(img, design_options(design)).all()
    refused = vol.get("state") in ("refused", "hangs", "crashes")
    if refused or "refused" in mine:
        return [] if refused and "refused" in mine else [f"mount: Linux {'refuses' if refused else 'mounts'}, the reader: {mine.get('refused', 'mounts')}"]
    v, out = mine["volume"], []

    def same(what, a, b):
        if a != b:
            out.append(f"{what}: Linux {a!r}, the reader {b!r}"[:260])
    for key, x in (("fat:volume_id", "serial"), ("fat:statfs_bsize", "cluster_size"), ("fat:statfs_blocks", "clusters"), ("fat:statfs_bfree", "free")):
        same(x, vol.get(key), v[x] if v[x] is not None else "not counted")          # None: a FAT of gigabytes
    said = {t: bytes.fromhex(vol[f"fat:label_{t}_raw"]) if f"fat:label_{t}_raw" in vol else (vol.get(f"fat:label_{t}") or "").encode("utf-8") or None for t in labels.COMMANDS}
    own = bytes.fromhex(v["label"]) if v["label"] else None
    if "fat:label_failed" in vol and labels.agree(own, said) < 2:
        out.append(f"label: the tools {said}, the reader {own}")
    theirs = {}
    for x in lines:
        theirs.setdefault(x["path"], x)
    tree = {(p if p == "/" else p.rstrip("/")).encode("utf-8", "surrogateescape").decode("utf-8", "replace"): o for p, o in mine["tree"].items()}
    root = {p.rstrip("/"): o for p, o in mine["tree"].items() if p.endswith("/")}               # folders whose listing fails
    for p in sorted({*theirs, *tree} - {"/"}):
        a, b = theirs.get(p), tree.get(p)
        if a is None or b is None:
            out.append(f"{p}: only {'Linux' if b is None else 'the reader'} shows it")
            continue
        same(f"{p} fails", bool(a.get("errors")), "error" in b or p in root)
        if a.get("errors") or "error" in b:
            continue
        same(f"{p} kind", a["type"], b["type"])
        if "size" in b:
            same(f"{p} size", a["size"], b["size"])
        if a["type"] == "file" and b.get("sha"):
            same(f"{p} data", (a.get("content") or {}).get("sha256"), b["sha"])
        same(f"{p} attributes", a.get("fat:attributes"), [t for n, t in phase2.ATTRS.items() if b["attr"] & n])
        for k in ("mtime", "atime", "btime"):
            if b.get(k) is not None:
                same(f"{p} {k}", a.get(k), phase2.iso(b[k]))
        if a.get("fat:short_name") is not None and not a.get("fat:short_name_raw"):
            same(f"{p} short name", a["fat:short_name"], b["short"])
    same("/ fails", bool((theirs.get("/") or {}).get("errors")), "" in root)
    return out


def main():
    want = sys.argv[1:]
    slugs = [p.name[:-len(TAIL)] for p in fl.kept_files(fl.image_dir("fat"), "*" + TAIL)]
    slugs = [s for s in slugs if not want or any(fnmatch.fnmatch(s, w) for w in want)]
    bad, known = 0, {}
    for x in KNOWN.read_text(encoding="utf-8").splitlines()[1:]:
        if x.split("\t")[1].startswith("followed: "):               # the reader does as Linux does; the row says that another reader need not
            continue
        known.setdefault(x.split("\t")[0], set()).add(x.split("\t")[1])
    with tempfile.TemporaryDirectory(prefix="against-") as work:
        for s in slugs:
            if why := finished.why_not(s):
                print(f"{s}: not compared, stale: {why}"[:200])
                bad += 1
                continue
            raw = fl.unpack_image(fl.image_dir("fat") / (s + TAIL), Path(work) / "raw")
            try:
                out = differs(raw, s)
            except (OSError, LookupError, ValueError) as e:
                out = [f"{type(e).__name__}: {e}"]
            raw.unlink()
            was = known.get(s, set())
            out = [x for x in out if x not in was] + [f"no longer so: {x}" for x in sorted(was - set(out))]
            bad += bool(out)
            for x in out[:12]:
                print(f"{s}: {x}")
    print(f"{len(slugs)} images compared, {bad} differ from what is known, {sum(len(known.get(s, ())) for s in slugs)} known difference(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
