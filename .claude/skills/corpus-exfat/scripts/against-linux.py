#!/usr/bin/env python3
"""The right reader (exfatread.py Reader) against what Linux showed of the same image: the stored view. Compared: mounted or refused, label, clusters and free ones,
the names, what fails, kinds, sizes, the data's SHA-256, attributes, times, and what opens by a name in another case.

    against-linux.py [SLUG|PATTERN* ...]      a line for each difference (all stored images without a name)

catalog/exfat/linux-differs.tsv holds the differences that stay (image, the difference as printed here with `*` for any text, why, who is right); one that is gone is named too.
An image whose design, view or bytes changed since its build ended (wrongreaders.py unfit) is named and fails. Each image is unpacked, read and deleted.
In WSL, from the repository root. Exit 1 when something differs. Python 3.10+, standard library only."""
import fnmatch
import hashlib
import importlib.util
import json
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path[:0] = [str(HERE), str(REPO / "tools" / "corpus" / "phase2"), str(REPO / "tools" / "corpus" / "common")]
import fixturelib as fl  # noqa: E402  (it sets the memory limit)
import phase2  # noqa: E402
spec = importlib.util.spec_from_file_location("make_designs", HERE / "make-designs.py")
md = importlib.util.module_from_spec(spec)
spec.loader.exec_module(md)
from exfatread import Fault, Reader, Vol, text  # noqa: E402
from wrongreaders import unfit  # noqa: E402

TAIL = "-img0.vhdx"
KNOWN = REPO / "catalog" / "exfat" / "linux-differs.tsv"


def plain(s):
    return s.encode("utf-8", "replace").decode("utf-8")


def turned(r, folder, s):
    """What opens by the name with its case turned round, as the view's key other_case_opens says it."""
    name = text(s.listed)
    other = phase2.other_case(name)
    if other == name:
        return None
    hit = r.lookup(folder, other)
    return "ENOENT" if hit is None else "itself" if hit is s else "another"


def data_outside(r, s, holes):
    """The SHA-256 of the file's bytes outside the holes that Linux names, as the view has it; the text `not zero` when the reader has data in one."""
    h, at, holes = hashlib.sha256(), 0, [tuple(x) for x in holes]
    for off, n in r.pieces(s):
        done = 0
        while done < n:
            k = min(1 << 20, n - done)
            here = next((x for x in holes if x[0] <= at < x[0] + x[1]), None)
            nearer = [x[0] - at for x in holes if x[0] > at]
            k = min([k, here[0] + here[1] - at] if here else [k, *nearer])
            b = bytes(k) if off is None else r.v.at(off + done, k)
            if here and any(b):
                return "not zero"
            if not here:
                h.update(b)
            done, at = done + k, at + k
    return h.hexdigest()


def differs(img, slug):
    head, *lines = (json.loads(x) for x in (REPO / "images" / "exfat" / f"{slug}.view.jsonl").read_text(encoding="utf-8").splitlines())
    vol, r, out = head["volume"], Reader(Vol(str(img))), []
    refused = vol.get("state") in ("refused", "hangs", "crashes")
    if refused or r.why:
        return [] if refused and r.why else [f"mount: Linux {'refuses' if refused else 'mounts'}, the reader: {r.why or 'mounts'}"]

    def same(what, a, b):
        if a != b:
            out.append(f"{what}: Linux {a!r}, the reader {b!r}"[:260])
    same("cluster_size", vol["exfat:statfs_bsize"], r.v.cluster)
    same("clusters", vol["exfat:statfs_blocks"], r.v.boot.count)
    same("free", vol["exfat:statfs_bfree"], r.free)
    same("label", vol.get("exfat:label_error") or vol.get("label"), r.label.args[0] if isinstance(r.label, Fault) else r.label and plain(r.label))
    theirs, tree = {}, {}
    for x in lines:
        theirs.setdefault(x["path"], []).append(x)
    for p, s, fault in r.walk():
        tree.setdefault(plain(p), []).append((s, fault))
    try:
        r.children(r.v.root)
        root = None
    except Fault as e:
        root = e
    same("/ fails", bool(theirs["/"][0].get("errors")), root is not None)
    for p in sorted({*theirs, *tree} - {"/"}):
        a, b = theirs.get(p, []), tree.get(p, [])
        if len(a) != len(b):
            out.append(f"{p}: Linux shows {len(a)}, the reader {len(b)}")
            continue
        for x, (s, fault) in zip(a, b):
            if not fault and not s.is_dir:
                try:
                    data = data_outside(r, s, (x.get("content") or {}).get("holes") or [])
                except Fault as e:
                    fault = e
            same(f"{p} fails", bool(x.get("errors")), fault is not None)
            if x.get("mode_octal") is None or fault and fault.args[0] in ("ENOENT", "ELOOP"):
                continue
            if x["type"] == "file" and not fault:
                same(f"{p} data", (x.get("content") or {}).get("sha256"), data)
            same(f"{p} kind", x["type"], "dir" if s.is_dir else "file")
            same(f"{p} size", x["size"], r.size(s))
            same(f"{p} attributes", x.get("exfat:attributes"), [n for b, n in phase2.ATTRS.items() if s.attr & b])
            t = r.times(s)
            for k in ("mtime", "atime", "btime"):
                same(f"{p} {k}", x.get(k), phase2.iso(t[k]))
            same(f"{p} other case", x.get("exfat:other_case_opens"), turned(r, s.folder, s))
    return out


def beside_base(img, slug):
    """Where Linux shows less than there is: the reader's tree of the image against its tree of the volume before the edits, which the
    trial keeps (make-designs.py try). An edit that Linux alone takes amiss changes neither names nor content."""
    design = json.loads((REPO / "catalog" / "exfat" / "designs" / f"{slug}.json").read_text(encoding="utf-8"))
    base = md.base_path(design)
    if not base.is_file():
        return ["no trial base to compare with: run make-designs.py try"]

    def tree(p):
        r = Reader(Vol(str(p)))
        if r.why:
            return {"/": r.why}
        out = {"/": (r.v.boot.count, r.free, r.label if not isinstance(r.label, Fault) else r.label.args[0])}
        for path, s, fault in r.walk():
            out[plain(path)] = (r.size(s), s.attr, fault and fault.args[0], None if s.is_dir or fault else data_outside(r, s, []))
        return out
    a, b = tree(img), tree(base)
    return [f"{p}: before the edits {b.get(p)}, now {a.get(p)}"[:260] for p in sorted({*a, *b}) if a.get(p) != b.get(p)]


def main():
    want = sys.argv[1:]
    slugs = [p.name[:-len(TAIL)] for p in fl.kept_files(fl.image_dir("exfat"), "*" + TAIL)]
    slugs = [s for s in slugs if not want or any(fnmatch.fnmatch(s, w) for w in want)]
    bad, known = 0, {}
    for x in KNOWN.read_text(encoding="utf-8").splitlines()[1:] if KNOWN.is_file() else []:
        known.setdefault(x.split("\t")[0], set()).add(x.split("\t")[1])
    with tempfile.TemporaryDirectory(prefix="against-") as work:
        for s in slugs:
            if why := unfit(s):
                print(f"{s}: not compared, stale: {why}"[:200])
                bad += 1
                continue
            raw = fl.unpack_image(fl.image_dir("exfat") / (s + TAIL), Path(work) / "raw")
            try:
                out = differs(raw, s)
                if any(x.startswith("mount: Linux refuses") or ": Linux shows " in x for x in out):
                    out += beside_base(raw, s)
            except (OSError, LookupError, ValueError) as e:
                out = [f"{type(e).__name__}: {e}"]
            raw.unlink()
            was = known.get(s, set())
            said = {w: re.compile(".*".join(map(re.escape, w.split("*")))) for w in was}
            gone = [w for w, k in said.items() if not any(k.fullmatch(x) for x in out)]
            out = [x for x in out if not any(k.fullmatch(x) for k in said.values())] + [f"no longer so: {x}" for x in sorted(gone)]
            bad += bool(out)
            for x in out[:12]:
                print(f"{s}: {x}")
    print(f"{len(slugs)} images compared, {bad} differ from what is known, {sum(len(known.get(s, ())) for s in slugs)} known difference(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
