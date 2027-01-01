#!/usr/bin/env python3
"""Whether an image shows a careless reader's mistake: fatread.py's reader reads it right, and the same reader with one mistake (mistakes.txt) must give
something else that a user sees: a name, a size, data, a time, an attribute, the label, the serial number, the space, or no volume at all.

    wrongreaders.py IMAGE [OPTIONS] [MISTAKE...]   what each mistake (all without one) changes on a raw image
    wrongreaders.py --plain IMAGE...               the mistakes that already differ on these images: no case may rest on them where the image is its sibling

catalog/fat/case-shows.tsv says which mistakes a case shows: `case`, `mistakes` (words of mistakes.txt with spaces between, or `-`), `shows`: the text of the
design's "shows", or for `-` why no reader of this catalog's kind can be named. blind() is what phase2.py's dump hook asks of a design's image.
Python 3.9+, standard library only."""
import csv
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from fatread import MISTAKES, Reader  # noqa: E402

CATALOG = HERE.parents[3] / "catalog" / "fat"


def rows(name):
    p = CATALOG / name
    if not p.is_file():
        return []
    with p.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))


def differences(img, opts, mistakes, right=None):
    """The places where the reader with the mistakes gives something else: `volume.<key>`, a path, or `refused`; {} when nothing differs."""
    a = right or Reader(img, opts).all()
    b = Reader(img, opts, mistakes).all()
    if a.get("refused") or b.get("refused"):
        same = bool(a.get("refused")) == bool(b.get("refused")) and a.get("stops") == b.get("stops")
        return {} if same else {"refused": (a.get("refused"), b)}
    out = {f"volume.{k}": (a["volume"][k], b["volume"][k]) for k in a["volume"] if a["volume"][k] != b["volume"][k] and k != "bits"}
    for p in sorted({*a["tree"], *b["tree"]}):                    # sorted: the design names the first, and must name the same in each run
        x, y = ({k: v for k, v in (t["tree"].get(p) or {"type": None}).items() if k not in ("error", "bytes")} for t in (a, b))
        if x != y or ("error" in a["tree"].get(p, {})) != ("error" in b["tree"].get(p, {})):
            out[p] = (a["tree"].get(p), b["tree"].get(p))
    return out


def when(key, value):
    """A value of an object as text; a time that the build's clock gave has no number, or each run would write another design."""
    return "of the build" if key in ("mtime", "atime", "btime") and value and value > 1796083200 * 10 ** 9 and value < 1900000000 * 10 ** 9 else value      # from 2026-12-01


def said(place, pair):
    """A difference as a short text: what the reader with the mistake gives."""
    a, b = pair
    if place == "refused":
        return b["refused"] if b.get("stops") else "no volume" if b.get("refused") else f"a volume that is none, with {len(b['tree'])} names in it"
    if place.startswith("volume."):
        return f"{place[7:]} {b} for {a}"
    name = place.rsplit("/", 1)[-1] or "/"
    if b is None:
        return f"no {name}"
    if a is None:
        return f"shows {name}"
    keys = [k for k in {**a, **b} if k not in ("bytes",) and a.get(k) != b.get(k)]
    k = next((k for k in ("error", "type", "size", "sha", "short", "attr", "mtime", "btime", "atime") if k in keys), keys[0])
    return f"{name}: " + ("other data" if k == "sha" and b.get("sha") else "no data" if k == "sha" else f"{k} {when(k, b.get(k))} for {when(k, a.get(k))}")


def design_options(design):
    import importlib
    sys.path[:0] = [str(HERE.parents[3] / "tools" / "corpus" / "phase2"), str(HERE.parents[3] / "tools" / "corpus" / "common")]
    p2 = importlib.import_module("phase2")
    c = design.get("configuration") or {}
    m = c.get("mount_type") or "vfat"
    return p2.options(m, c.get("mount") or []) + (["msdos"] if m == "msdos" else [])


def folder(case, design):
    import importlib
    m = (design.get("configuration") or {}).get("mount_type")
    old = importlib.import_module("designlib").FOLDERS                     # the disks have the folder names of the day they were built
    return importlib.import_module("phase2").FORMAT.case_folder(old.get((case, design.get("slug"))) or old.get(case) or case, m)


def blind(img, design):
    """The cases of a design whose mistakes change nothing where the case is, as texts: under its folder when the volume has one, else anywhere."""
    want = {r["case"]: r for r in rows("case-shows.tsv") + rows("break-shows.tsv")}
    cases = sorted({c for x in (design.get("source") or []) + (design.get("steps") or []) for c in x.get("case") or []})
    opts, out = design_options(design), []
    right = Reader(img, opts).all()
    for c in cases:
        r = want.get(c)
        r = want.get(f"{c}/{design['slug']}", r)          # a case of several images has a line for each
        if r is None:
            out.append(f"{c}: no line in case-shows.tsv")
            continue
        for m in [] if r["mistakes"] == "-" else r["mistakes"].split():
            d = differences(img, opts, [m], right)
            at = f"/cases/{folder(c, design)}"
            own = [p for p in d if p in (at, "refused") or p.startswith(at + "/")] if at in right.get("tree", {}) else list(d)
            if not own:
                out.append(f"{c}: a reader with {m} reads the same" + (" there" if d else ""))
    return out


def main():
    a = sys.argv[1:]
    if not a:
        print(__doc__, file=sys.stderr)
        return 2
    if a[0] == "--plain":
        for img in a[1:]:
            right = Reader(img, "utf8,tz=UTC").all()
            print(img, " ".join(m for m in MISTAKES if differences(img, "utf8,tz=UTC", [m], right)))
        return 0
    opts = a[1] if len(a) > 1 else "utf8,tz=UTC"
    right = Reader(a[0], opts).all()
    for m in a[2:] or MISTAKES:
        d = differences(a[0], opts, [m], right)
        if d or a[2:]:
            print(m, len(d), re.sub(r"\s+", " ", str(dict(list(d.items())[:2])))[:300])
    return 0


if __name__ == "__main__":
    sys.exit(main())
