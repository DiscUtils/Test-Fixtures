#!/usr/bin/env python3
"""Whether an image shows a careless reader's mistake: exfatread.py's reader reads it right, and the same reader with the one mistake that the design's `shows` names
must give something else that a user sees: a name, a size, data, a time, an attribute, the label, the free space, what a name in another case opens, or no volume.

    wrongreaders.py [SLUG|PATTERN* ...] [--jobs N]     the stored images; without a name all, and catalog/exfat/proof-kinds.tsv is written anew
    wrongreaders.py --raw IMAGE [MISTAKE...]           what each mistake changes on a raw image

mistakes.py has the readers and the table of the cases that each is for. The kinds in proof-kinds.tsv (image, case, mistake, kind, shows):
  other data, too strict   proven: the wrong reader gives something else, or fails where the right one reads
  silent                   it gives nothing or zeros in place of data, with no error
  gate                     the right reader refuses or fails, and the wrong one gives what the unbroken volume holds
  does not end             it goes round for ever
  not visible              only the volume GUID or the serial number differs, which a listing does not have
  no sibling               it differs on the sibling as well, so the difference says nothing of the case
  nothing differs, judged  no difference; or no reader of this kind can be named, or Linux refuses the valid volume too, with the reason in `shows`
The sibling is the volume before the edits (make-designs.py try keeps it), for a case without an edit a plain volume or the image that mistakes.py names.
In WSL, from the repository root. Exit 1 when an aimed case has no line in the table, or an image is stale. Python 3.10+, standard library only."""
import argparse
import csv
import fnmatch
import hashlib
import importlib.util
import json
import re
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path[:0] = [str(HERE), str(REPO / "tools" / "corpus" / "phase2"), str(REPO / "tools" / "corpus" / "common")]
import fixturelib as fl  # noqa: E402  (it sets the memory limit)
import finished  # noqa: E402
import mistakes  # noqa: E402
import phase2  # noqa: E402
spec = importlib.util.spec_from_file_location("make_designs", HERE / "make-designs.py")
md = importlib.util.module_from_spec(spec)
spec.loader.exec_module(md)

CATALOG = REPO / "catalog" / "exfat"
TAIL = "-img0.vhdx"
PLAIN = "exfat-inv-boot-001-b0"                                 # its volume before the edit is the plain one
ORDER = ("other data", "too strict", "silent", "does not end", "gate", "not visible", "no sibling", "nothing differs")


def unfit(slug):
    """What speaks against reading a stored fixture, or None. A manifest that got its expect block, and a view that view.py wrote again and the manifest names
    with its hash, are no change of the disk or of what was asked for."""
    why = finished.why_not(slug)
    if not why or not why.startswith("changed since: "):
        return why
    folder = REPO / "images" / "exfat"
    named = {v["file"]: v["sha256"] for v in json.loads((folder / f"{slug}.manifest.json").read_text(encoding="utf-8"))["views"]}
    left = [f for f in why[len("changed since: "):].split(", ") if f != f"{slug}.manifest.json" and named.get(f) != fl.sha256_file(folder / f)]
    return f"changed since: {', '.join(left)}" if left else None


def module(mistake=None):
    """exfatread.py anew, with the mistake put into it."""
    s = importlib.util.spec_from_file_location("exfatread_wrong", HERE / "exfatread.py")
    x = importlib.util.module_from_spec(s)
    s.loader.exec_module(x)
    if mistake:
        mistakes.ALL[mistake](x)
    return x


def content(x, r, s):
    """The file's bytes: a sum for each sector that is not zero, with its place."""
    at, full = 0, set()
    for off, n in r.pieces(s):
        if off is not None:
            for a, k in r.v.data(off, n):
                b = r.v.at(a, k)
                for i in range(0, k, 512) if any(b) else ():
                    if any(b[i:i + 512]):
                        full.add((at + a - off + i, hashlib.sha256(b[i:i + 512]).digest()[:8]))
        at += n
    return full


def everything(x, img):
    """{"refused": why}, or {"volume": {...}, "tree": {path: {...}}} of what the reader shows."""
    try:
        v = x.Vol(str(img))
        if not v.folders:
            return {"refused": v.refusal or "no place can be computed from the boot sector"}
        r = x.Reader(v)
        if r.why:
            return {"refused": r.why}
        label = r.label
        out = {"label": f"fails {label.args[0]}" if isinstance(label, x.Fault) else label, "free": r.free, "clusters": r.v.boot.count, "cluster": r.v.cluster,
               "guid": r.guid, "serial": r.v.boot.serial}
        tree = {}
        for n, (path, s, fault) in enumerate(r.walk()):
            if n > 60000:
                return {"endless": True}
            name = x.text(s.listed)
            o = {"type": "dir" if s.is_dir else "file", "size": r.size(s), "attr": s.attr, "fails": fault and fault.args[0]}
            try:
                o.update(r.times(s))
                if not s.is_dir and not fault:
                    o["data"] = content(x, r, s)
                    hit = r.lookup(s.folder, name)
                    if hit is not s:
                        o["opens"] = None if hit is None else (r.size(hit), content(x, r, hit))
                other = phase2.other_case(name)
                if other != name and not fault:
                    hit = r.lookup(s.folder, other)
                    o["other"] = "ENOENT" if hit is None else "itself" if hit is s else "another"
            except x.Fault as e:
                o["fails"] = e.args[0]
            p, k = path, 2
            while p in tree:
                p, k = f"{path}#{k}", k + 1
            tree[p] = o
        try:
            r.children(r.v.root)
        except x.Fault as e:
            tree["/"] = {"fails": e.args[0]}
        return {"volume": out, "tree": tree}
    except mistakes.Endless:
        return {"endless": True}
    except (x.Refused, x.Fault, ArithmeticError, LookupError, ValueError, TypeError, OSError, RecursionError, MemoryError) as e:
        return {"refused": f"{type(e).__name__}: {e}"[:120]}


def differences(a, b):
    """{place: (right, wrong)}"""
    if "volume" not in a or "volume" not in b:
        return {} if ("refused" in a and "refused" in b) else {"volume": (a, b)}
    out = {f"volume {k}": (v, b["volume"][k]) for k, v in a["volume"].items() if v != b["volume"][k]}
    out.update({p: (a["tree"].get(p), b["tree"].get(p)) for p in sorted({*a["tree"], *b["tree"]}) if a["tree"].get(p) != b["tree"].get(p)})
    return out


def timeless(o):
    """What a volume holds: its label and tree without the times, in which two builds of one volume differ, and without the length of a folder."""
    drop = {"mtime", "atime", "btime"}
    return {"volume": o["volume"]["label"], "tree": {p: {k: v for k, v in t.items() if k not in drop and (k, t.get("type")) != ("size", "dir")} for p, t in o["tree"].items()}}


def kind_of(d, right, wrong, base):
    if not d:
        return "nothing differs"
    if "endless" in wrong:
        return "does not end"
    if "refused" in right:                                    # with the unbroken volume's names and data there, a wrong number of clusters is no other data
        return "gate" if base and "volume" in base and timeless(base) == timeless(wrong) else "other data" if wrong["tree"] else "silent"
    if "refused" in wrong:
        return "too strict"
    seen = [p for p in d if p not in ("volume guid", "volume serial")]
    if not seen:
        return "not visible"
    if right["tree"] and not wrong["tree"]:
        return "silent"
    kinds = set()
    for p in seen:
        a, b = d[p]
        held = not p.startswith("volume") and b and base and timeless(base)["tree"].get(p) == timeless(wrong)["tree"][p]
        keys = {k for k in {**(a or {}), **(b or {})} if (a or {}).get(k) != (b or {}).get(k)} if not p.startswith("volume") else ()
        above = [right["tree"].get(p[:i]) or {} for i in range(1, len(p)) if p[i] == "/"]
        if held and (a.get("fails") if a else any(o.get("fails") for o in above)):
            kinds.add("gate")
        elif p.startswith("volume") or a is None or b is None:
            kinds.add("other data")
        elif b.get("fails") and not a.get("fails"):
            kinds.add("too strict")
        elif "data" in b and not b["data"] and (a.get("fails") or a.get("data")) or keys == {"data"} and b["data"] < a["data"] \
                or b.get("type") == "dir" and keys <= {"size", "fails"} and not any(q.startswith(p + "/") for q in wrong["tree"]):
            kinds.add("silent")
        else:
            kinds.add("other data")
    return min(kinds, key=ORDER.index)


def short(v):
    if not isinstance(v, dict):
        return repr(v)
    return ", ".join(f"{k} {x}" for k, x in v.items() if x is not None)


def said(d, wrong):
    if "endless" in wrong:
        return "goes round for ever"
    if "refused" in wrong:
        return f"no volume: {wrong['refused']}"
    p = next((p for p in d if not p.startswith("volume")), next(iter(d)))
    a, b = d[p]
    if p == "volume":
        return f"a volume with {len(wrong['tree'])} name(s): " + ", ".join(list(wrong["tree"])[:4])
    if b is None or a is None:
        return f"{'no' if b is None else 'shows'} {p}"
    if not isinstance(a, dict):
        return f"{p}: {b!r} for {a!r}"
    k = next(k for k in {**a, **b} if a.get(k) != b.get(k))
    if k in ("mtime", "atime", "btime"):
        return f"{p}: {k} off by {(b[k] - a[k]) / 10 ** 9:g} s"
    return f"{p}: " + ("other data" if k == "data" else f"{k} {b.get(k)} for {a.get(k)}")


def one(slug):
    """(rows, problems) of an image."""
    if why := unfit(slug):
        return [], [f"{slug}: stale: {why}"]
    design = json.loads((CATALOG / "designs" / f"{slug}.json").read_text(encoding="utf-8"))
    cases = sorted(design.get("shows") or {})
    x = module()
    rows, bad = [], []
    with (CATALOG / "linux-differs.tsv").open(encoding="utf-8", newline="") as f:
        linux_refuses = any(r["image"] == slug and r["difference"].startswith("mount: Linux refuses") for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
    base = md.base_path(design)
    edited = any(s.get("where") == "host" for s in design["steps"]) and base.is_file()
    plain = md.base_path(json.loads((CATALOG / "designs" / f"{PLAIN}.json").read_text(encoding="utf-8")))
    with tempfile.TemporaryDirectory(prefix="wrong-") as work:
        img = fl.unpack_image(fl.image_dir("exfat") / (slug + TAIL), Path(work) / "raw")
        right, rbase, rplain = everything(x, img), everything(x, base) if edited else None, everything(x, plain)
        for c in cases:
            own = f"/cases/{c}"
            named = mistakes.of(slug, c)
            if not named:
                bad.append(f"{slug}: {c}: no line in mistakes.py")
            for m in named:
                if m not in mistakes.ALL:
                    kind, _, why = m.partition(": ")
                    rows.append((slug, c, "-", kind, why))
                    continue
                y = module(m)
                wrong = everything(y, img)
                d = differences(right, wrong)
                elsewhere, own_folder = d, "tree" in right and "tree" in wrong and any(p == own or p.startswith(own + "/") for p in right["tree"])
                if own_folder:
                    d = {p: v for p, v in d.items() if p == own or p.startswith(own + "/") or p.startswith("volume")}
                kind = kind_of(d, right, wrong, rbase)
                if linux_refuses and kind in ("other data", "too strict", "gate"):
                    rows.append((slug, c, m, "judged", "Linux refuses this volume too, so a reader that does is no worse than it"))
                    continue
                shows = said(d, wrong) if d else ""
                if kind not in ("nothing differs", "not visible"):
                    agree = not differences(rplain, everything(module(m), plain)) or rbase is not None and not differences(rbase, everything(module(m), base))
                    if not agree and m in mistakes.SIBLING:
                        with tempfile.TemporaryDirectory(prefix="wrong-") as other:
                            sibling = fl.unpack_image(fl.image_dir("exfat") / (mistakes.SIBLING[m] + TAIL), Path(other) / "raw")
                            agree = not differences(everything(x, sibling), everything(module(m), sibling))
                    if own_folder:                             # the other cases' folders have the ordinary structures that the plain volume lacks
                        others = {q.split("/")[2] for q in right["tree"] if q.startswith("/cases/")} - {c}
                        hit = {q.split("/")[2] for q in elsewhere if q.startswith("/cases/")} - {c}
                        agree = agree and (not hit or 2 * len(hit) < len(others))
                    if not agree:
                        kind = "no sibling"
                rows.append((slug, c, m, kind, re.sub(r"\s+", " ", shows.encode("utf-8", "backslashreplace").decode())[:200]))
    return rows, bad


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slugs", nargs="*")
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--raw", action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    if a.raw:
        img, *names = a.slugs
        right = everything(module(), img)
        for m in names or mistakes.ALL:
            wrong = everything(module(m), img)
            if d := differences(right, wrong):
                print(f"{m}: {said(d, wrong)}")
        return 0
    slugs = [p.name[:-len(TAIL)] for p in fl.kept_files(fl.image_dir("exfat"), "*" + TAIL)]
    slugs = [s for s in slugs if not a.slugs or any(fnmatch.fnmatch(s, w) for w in a.slugs)]
    rows, bad = [], []
    with ProcessPoolExecutor(a.jobs) as pool:
        for r, b in pool.map(one, slugs):
            rows += r
            bad += b
    if a.slugs:
        for r in rows:
            print(*r, sep="\t")
    else:
        with (CATALOG / "proof-kinds.tsv").open("w", encoding="utf-8", newline="\n") as f:
            w = csv.writer(f, delimiter="\t", quoting=csv.QUOTE_NONE, escapechar=None, quotechar=None, lineterminator="\n")
            w.writerow(("image", "case", "mistake", "kind", "shows"))
            w.writerows(rows)
    best = {}
    for s, c, m, k, _ in rows:
        best[s, c] = min(best.get((s, c), k), k, key=lambda z: ORDER.index(z) if z in ORDER else len(ORDER))
    count = {k: sum(v == k for v in best.values()) for k in sorted(set(best.values()))}
    print(*bad, sep="\n", end="\n" if bad else "")
    print(f"{len(slugs)} image(s), {len(best)} case(s) aimed: " + ", ".join(f"{n} {k}" for k, n in count.items()))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
