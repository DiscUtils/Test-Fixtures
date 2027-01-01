#!/usr/bin/env python3
"""Whether a careless reader is caught by a fixture's answer: each mistake of catalog/exfat/reader-mistakes.tsv is run on the stored image, what it changes for
exfatread.py's reader is put into the right answer of the manifest's `expect`, and expect.judge has to find fault with that at the case.

    judged.py [SLUG|PATTERN* ...]     a line for each mistake; without a name all, and the column `caught` is written anew

reader-mistakes.tsv: fixture, case, mistake (a name of mistakes.py), caught (`yes: what judge says`, or `no`). A row of expect.tsv with `proven` rests on it.
wrongreaders.py compares two readers; this one compares a reader with the answer, so it is for the cases whose answer or mistake was changed, and for the disks
that hold several cases. In WSL, from the repository root. Exit 1 when a mistake is not caught. Python 3.10+, standard library only."""
import csv
import fnmatch
import hashlib
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from wrongreaders import CATALOG, REPO, TAIL, fl, mistakes, module, phase2  # noqa: E402
import expect  # noqa: E402

TABLE = CATALOG / "reader-mistakes.tsv"
FIELDS = ("fixture", "case", "mistake", "caught")


def content(x, r, s):
    """The SHA-256 of the file's bytes."""
    h = hashlib.sha256()
    for off, n in r.pieces(s):
        while n:
            k = min(n, 1 << 20)
            h.update(bytes(k) if off is None else r.v.at(off, k).ljust(k, b"\0"))
            off, n = None if off is None else off + k, n - k
    return {"sha256": h.hexdigest()}


def shown(x, img):
    """What a reader shows, {"volume": {field: value}, (path, how often it stood before): {field: value}}; None: refused."""
    try:
        v = x.Vol(str(img))
        if not v.folders:
            return None
        r = x.Reader(v)
        if r.why:
            return None
        out = {"volume": {"label": None if isinstance(r.label, x.Fault) else r.label, "uuid": r.guid, "exfat:serial": f"{v.boot.serial:08x}", "exfat:statfs_bfree": r.free,
                          "exfat:statfs_blocks": v.boot.count, "exfat:statfs_bsize": v.cluster}}
        for n, (path, s, fault) in enumerate(r.walk()):
            if n > 60000:
                return None
            o = {"type": "dir" if s.is_dir else "file", "errors": {"readdir" if s.is_dir else "open": fault.args[0]} if fault else None,
                 "exfat:attributes": [t for b, t in expect.Exfat.ATTRS if s.attr & b]}
            try:
                o.update({k: phase2.iso(t) if t is not None else None for k, t in r.times(s).items()})
                if not s.is_dir and not fault:
                    hit = r.lookup(s.folder, x.text(s.listed))
                    if hit is None:
                        o["errors"] = {"open": "ENOENT"}
                    else:
                        o.update(size=r.size(hit), content=content(x, r, hit))
                name = x.text(s.listed)
                if phase2.other_case(name) != name and not fault:
                    hit = r.lookup(s.folder, phase2.other_case(name))
                    o["exfat:other_case_opens"] = "ENOENT" if hit is None else "itself" if hit is s else "another"
            except x.Fault as e:
                o["errors"] = {"read": e.args[0]}
            k = 0
            while (path, k) in out:
                k += 1
            out[path, k] = o
        try:
            r.children(r.v.root)
        except x.Fault as e:
            out["/", 0] = {"errors": {"readdir": e.args[0]}}
        return out
    except (mistakes.Endless, x.Refused, x.Fault, ArithmeticError, LookupError, ValueError, TypeError, OSError, RecursionError, MemoryError):
        return None


def verdict(block, view, right, wrong, case):
    """(caught, what judge says). right, wrong: what the reader shows without and with the mistake."""
    if wrong == right:
        return False, "reads the same"
    got = expect.answer(block, view)
    if wrong is None:
        got = None
    elif got is None or right is None:
        got = [{"volume": wrong["volume"]}, *({"path": p[0], **o} for p, o in wrong.items() if p != "volume")]
    else:
        first, *rest = got
        first = {**first, "volume": {**first["volume"], **{k: x for k, x in wrong["volume"].items() if x != right["volume"].get(k)}}}
        lines = {}
        for x in rest:
            k = 0
            while (x["path"], k) in lines:
                k += 1
            lines[x["path"], k] = x
        for p in {*right, *wrong} - {"volume"}:
            if p not in wrong:
                lines.pop(p, None)
            elif p not in right:
                lines[p] = {**lines.get(p, {"path": p[0]}), **wrong[p]}
            elif p in lines:
                lines[p] = {**lines[p], **{k: wrong[p].get(k) for k in {*wrong[p], *right[p]} if wrong[p].get(k) != right[p].get(k)}}
        got = [first, *lines.values()]
    said = [m for i, m in expect.judge(block, view, got) if i in (case, None)]
    return bool(said), said[0] if said else "passes"


def main():
    want = sys.argv[1:]
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    with TABLE.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
    lost, images = 0, REPO / "images" / "exfat"
    with tempfile.TemporaryDirectory(prefix="judged-") as work:
        for slug in dict.fromkeys(r["fixture"] for r in rows):
            if want and not any(fnmatch.fnmatch(slug, w) for w in want):
                continue
            block = json.loads((images / f"{slug}.manifest.json").read_text(encoding="utf-8"))["expect"]
            view = [json.loads(x) for x in (images / f"{slug}.view.jsonl").read_text(encoding="utf-8").splitlines()]
            img = fl.unpack_image(fl.image_dir("exfat") / (slug + TAIL), Path(work) / "raw")
            right = shown(module(), img)
            for r in rows:
                if r["fixture"] == slug:
                    ok, said = verdict(block, view, right, shown(module(r["mistake"]), img), r["case"])
                    r["caught"] = ("yes: " if ok else "no: ") + "".join(c if c.isprintable() else "?" for c in said)[:200]
                    lost += not ok
                    print(slug, r["case"], r["mistake"], r["caught"], sep="\t")
            img.unlink()
    if not want:
        with TABLE.open("w", encoding="utf-8", newline="\n") as f:
            f.write("\t".join(FIELDS) + "\n" + "".join("\t".join(r[k] for k in FIELDS) + "\n" for r in rows))
    print(f"{lost} mistake(s) not caught")
    return 1 if lost else 0


if __name__ == "__main__":
    sys.exit(main())
