#!/usr/bin/env python3
"""Whether a careless reader is caught by a fixture's answer: each mistake of catalog/fat/reader-mistakes.tsv is run on the stored image, what it changes for
fatread.py's reader is put into the right answer of the manifest's `expect`, and expect.judge has to find fault with that at the case.

    judged.py [SLUG|PATTERN* ...]     a line for each mistake; without a name all, and the column `caught` is written anew

reader-mistakes.tsv: fixture, case, mistake (a word of mistakes.txt; `none`: the reader as it is, which does what Linux does; several joined by + act together),
caught (`yes: what judge says`, or `no`). A row of expect.tsv with `proven` rests on it. A reader that crashes is caught: no answer allows that.
In WSL, from the repository root. Exit 1 when a mistake is not caught. Python 3.9+, standard library only."""
import csv
import fnmatch
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path[:0] = [str(HERE), str(REPO / "tools" / "corpus" / "phase2"), str(REPO / "tools" / "corpus" / "common")]
import fixturelib as fl  # noqa: E402  (it sets the memory limit)
import expect  # noqa: E402
import phase2  # noqa: E402
from fatread import Reader  # noqa: E402
from wrongreaders import design_options  # noqa: E402

TABLE = REPO / "catalog" / "fat" / "reader-mistakes.tsv"
FIELDS = ("fixture", "case", "mistake", "caught")
CRASH = "crash"


def shown(img, opts, mistakes):
    """What a reader shows, {"volume": {field: value}, path: {field: value}}; None: refused; CRASH."""
    r = Reader(img, opts, mistakes)
    try:
        a = r.all()
    except (LookupError, ValueError, ArithmeticError, RecursionError, MemoryError):
        return CRASH
    if a.get("stops"):
        return CRASH
    if "refused" in a:
        return None
    v = a["volume"]
    label = bytes.fromhex(v["label"]).decode(r.codepage, "replace") if v["label"] else None
    serial = v["serial"]
    out = {"volume": {"label": label, "uuid": None if serial is None else serial.to_bytes(4, "little").hex(), "fat:volume_id": serial, "bytes": r.bytes, "fat:statfs_bsize": v["cluster_size"],
                      "fat:statfs_blocks": v["clusters"], "fat:statfs_bfree": v["free"]}}
    for p, o in a["tree"].items():
        shut = p.endswith("/") and p != "/" or p == ""
        path = (p.rstrip("/") or "/").encode("utf-8", "surrogateescape").decode("utf-8", "replace")
        line = out.setdefault(path, {"errors": None})
        if "error" in o or "endless" in o:
            line["errors"] = {"readdir" if shut or o["type"] == "dir" else "open" if o["type"] == "none" else "read": o.get("error", "endless")}
        if o["type"] in ("dir", "file"):
            line["type"] = o["type"]
        if o["type"] == "file":
            line.update({"size": o.get("size"), "content": {"sha256": o["sha"]} if o.get("sha") else None})
        for k in ("mtime", "atime", "btime"):
            if k in o:
                line[k] = phase2.iso(o[k]) if o[k] is not None else None
        if "attr" in o:
            line["fat:attributes"] = [t for n, t in phase2.ATTRS.items() if o["attr"] & n]
        if "short" in o:
            line["fat:short_name"] = o["short"]
    return out


def verdict(block, view, right, wrong, case):
    """(caught, what judge says). right, wrong: what the reader shows without and with the mistake."""
    if wrong == CRASH:
        return True, "crashes"
    if wrong == right and wrong is not None and right_answer(block, view) is not None:
        return False, "reads the same"
    got = right_answer(block, view)
    if wrong is None:
        got = None
    elif right is None and got is not None:                      # the reader as it is: what it fails on or does not show
        got = [got[0], *({**x, **({k: wrong[x["path"]].get(k) for k in ("errors", "content")} if wrong[x["path"]]["errors"] else {})} if x["path"] in wrong else x
                         for x in got[1:] if x["path"] in wrong or x["path"] == "/")]
    elif got is None or right is None:
        got = [{"volume": wrong["volume"]}, *({"path": p, **o} for p, o in wrong.items() if p != "volume")]
    else:
        first, *rest = got
        first = {**first, "volume": {**first["volume"], **{k: x for k, x in wrong["volume"].items() if x != right["volume"].get(k)}}}
        lines = {x["path"]: x for x in rest}
        for p in {*right, *wrong} - {"volume"}:
            if p not in wrong:
                lines.pop(p, None)
            elif p not in right:
                lines[p] = {"path": p, **wrong[p]}
            elif wrong[p] != right[p] and p in lines:
                lines[p] = {**lines[p], **{k: wrong[p].get(k) for k in {*wrong[p], *right[p]} if wrong[p].get(k) != right[p].get(k)}}
        got = [first, *lines.values()]
    said = [m for i, m in expect.judge(block, view, got) if i in (case, None)]
    return bool(said), said[0] if said else "passes"


def right_answer(block, view):
    return expect.answer(block, view)


def main():
    want = sys.argv[1:]
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    with TABLE.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
    lost = 0
    with tempfile.TemporaryDirectory(prefix="judged-") as work:
        for slug in dict.fromkeys(r["fixture"] for r in rows):
            if want and not any(fnmatch.fnmatch(slug, w) for w in want):
                continue
            opts = design_options(json.loads((REPO / "catalog" / "fat" / "designs" / f"{slug}.json").read_text(encoding="utf-8")))
            block = json.loads((REPO / "images" / "fat" / f"{slug}.manifest.json").read_text(encoding="utf-8"))["expect"]
            view = [json.loads(x) for x in (REPO / "images" / "fat" / f"{slug}.view.jsonl").read_text(encoding="utf-8").splitlines()]
            img = fl.unpack_image(fl.image_dir("fat") / f"{slug}-img0.vhdx", Path(work) / "raw")
            right = shown(img, opts, [])
            for r in rows:
                if r["fixture"] == slug:
                    wrong = right if r["mistake"] == "none" else shown(img, opts, r["mistake"].split("+"))
                    ok, said = verdict(block, view, None if r["mistake"] == "none" else right, wrong, r["case"])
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
