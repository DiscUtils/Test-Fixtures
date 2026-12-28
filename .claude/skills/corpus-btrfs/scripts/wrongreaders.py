#!/usr/bin/env python3
"""Whether an image shows a careless reader's mistake: btrfsread.py's reader reads it right, and the same reader with the one mistake that the design's `shows` names must give
something else that a user sees: a name, a kind, a size, data, a target, an attribute, an owner, a time, the label, or no volume.

    wrongreaders.py [SLUG|PATTERN* ...] [--jobs N]     the stored images; without a name all, and catalog/btrfs/proof-kinds.tsv is written anew
    wrongreaders.py --raw SLUG IMAGE [IMAGE...]        the same for raw images of a design, as make-designs.py try leaves them
    wrongreaders.py --show MISTAKE                     the changed lines of the source

mistakes.py has the readers and the table of the cases that each is for. The kinds in proof-kinds.tsv (image, case, mistake, kind, shows):
  other data, too strict   proven: the wrong reader gives something else, or fails where the right one reads
  silent                   it gives nothing or zeros in place of data, with no error
  gate                     the right reader refuses, fails or leaves out, and the wrong one gives what the unbroken volume holds, or fails there too
  does not end             it goes round for ever
  no sibling               it differs on the sibling as well, so the difference says nothing of the case
  nothing differs, judged  no difference; or no reader of this kind can be named, with the reason in `shows`
The sibling is the volume before the edits (make-designs.py try keeps it), for a case without an edit the image that mistakes.py names, or btrfs-one-file.
In WSL as root, from the repository root. Exit 1 when an aimed case has no line in the table, or an image is stale. Python 3.10+."""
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
spec = importlib.util.spec_from_file_location("make_designs", HERE / "make-designs.py")
md = importlib.util.module_from_spec(spec)
spec.loader.exec_module(md)

CATALOG = REPO / "catalog" / "btrfs"
PLAIN = "btrfs-one-file"
le = lambda b, o, n=8: int.from_bytes(b[o:o + n], "little")  # noqa: E731
ORDER = ("other data", "too strict", "silent", "does not end", "gate", "judged", "no sibling", "nothing differs")
MOST = 20000
PAGE = 4096


def unfit(slug):
    """What speaks against reading a stored fixture, or None: a manifest that got its expect block is no change of the disk, nor are the texts of a design."""
    why = finished.why_not(slug)
    if not why or not why.startswith("changed since: "):
        return why
    left = [f for f in why[len("changed since: "):].split(", ") if f.endswith(".vhdx") or f.endswith(".view.jsonl")]
    return f"changed since: {', '.join(left)}" if left else None


def load(name=None, drop=()):
    """btrfsread.py anew with a mistake in it, and without the tests of the rules in `drop`. The three modules import each other when they run, so they are the ones of that name from here on."""
    out = {}
    for mod, text in mistakes.sources(name).items():
        s = importlib.util.spec_from_file_location(mod, HERE / f"{mod}.py")
        out[mod] = sys.modules[mod] = importlib.util.module_from_spec(s)
        out[mod].__dict__["Endless"] = mistakes.Endless
        exec(compile(text, f"{mod}.py ({name})", "exec"), out[mod].__dict__)
    x, check = out["btrfsread"], out["btrfscheck"]
    if drop:
        def without(holder, f):
            old = getattr(holder, f)
            setattr(holder, f, lambda *a: [y for y in old(*a) if y[0] not in drop])
        for f in ("leaf_faults", "chunk_faults", "mount_faults"):
            without(check, f)
        for f in ("super_faults", "header_faults", "order_faults"):
            without(x.Vol, f)
    return x


def content(x, tree, ino):
    """({place: sum} of the 512-byte pieces that are not zero, the error or None) of a file."""
    pages = {}
    try:
        for off, b in tree.read(ino):
            for p in range(off // PAGE, (off + len(b) + PAGE - 1) // PAGE):
                lo, hi = max(off, p * PAGE), min(off + len(b), (p + 1) * PAGE)
                part = b[lo - off:hi - off]
                if p in pages or any(part):
                    pages.setdefault(p, bytearray(PAGE))[lo - p * PAGE:hi - p * PAGE] = part
    except x.Bad as e:
        return None, e
    return {p * PAGE + i: hashlib.sha256(b[i:i + 512]).digest()[:8] for p, b in pages.items() for i in range(0, PAGE, 512) if any(b[i:i + 512])}, None


def everything(imgs, name=None, drop=()):
    """{"refused": why}, {"endless": True}, or {"label": ..., "tree": {path: {...}}} of what the reader shows."""
    x = load(name, drop)
    try:
        v = x.Vol([str(p) for p in imgs])
        v.open()
        x.content = lambda t, ino, limit=0: content(x, t, ino)
        ours = x.entries(v, most=MOST)
        if ours[0].get("error") and ours[0]["type"] is None:
            return {"refused": str(ours[0]["error"])}
        tree = {}
        for o in ours:
            n = o.get("inode")
            y = {"type": o["type"], "fails": str(o["error"]) if o.get("error") else None}
            if n is not None:
                y.update(size=n.size, mode=n.mode, owner=(n.uid, n.gid), links=n.nlink, mtime=n.mtime, atime=n.atime, ctime=n.ctime, btime=n.otime, xattrs=o.get("xattrs"), target=o.get("target"),
                         data=o.get("sha256"), rdev=n.rdev, flags=n.flags, blocks=n.nbytes // 512)
            path = o["path"].decode("utf-8", "backslashreplace")
            p, k = path, 2
            while p in tree:
                p, k = f"{path}#{k}", k + 1
            tree[p] = y
        info = {"size": v.sb.total_bytes, "devices": [(le(it.data, 0), le(it.data, 8), v.device(le(it.data, 0), it.data[66:82]) is not None) for it in v.dev_items], "subvolumes": x.subvolumes(v)}
        return {"label": v.sb.label.partition(b"\0")[0], "tree": tree, "info": info}
    except mistakes.Endless:
        return {"endless": True}
    except x.Bad as e:
        return {"endless": True} if str(e) == "too many entries" else {"refused": str(e)}
    except (x.Refused, ArithmeticError, LookupError, ValueError, TypeError, AttributeError, OSError, RecursionError, MemoryError) as e:
        return {"refused": f"{type(e).__name__}: {e}"[:160]}


def alike(a, b):
    """Whether two objects are one to a user; what an error says is no difference."""
    return a is b or a is not None and b is not None and {**a, "fails": bool(a["fails"])} == {**b, "fails": bool(b["fails"])}


def differences(a, b):
    """{place: (right, wrong)}"""
    if "tree" not in a or "tree" not in b:
        return {} if "refused" in a and "refused" in b else {"volume": (a, b)}
    out = {"label": (a["label"], b["label"])} if a["label"] != b["label"] else {}
    out.update({f"info {k}": (a["info"][k], b["info"][k]) for k in a["info"] if a["info"][k] != b["info"][k]})
    out.update({p: (a["tree"].get(p), b["tree"].get(p)) for p in sorted({*a["tree"], *b["tree"]}) if not alike(a["tree"].get(p), b["tree"].get(p))})
    return out


def held(base, p, b):
    """Whether the unbroken volume shows the object so. Two builds of one volume differ in the times that nobody set, and a folder's size and an inode's flags may be the break itself."""
    drop = {"mtime", "atime", "btime", "ctime", "fails", "flags", "blocks", *(("size",) if b["type"] == "dir" else ())}
    a = base["tree"].get(p) if base and "tree" in base else None
    return a is not None and {k: v for k, v in a.items() if k not in drop} == {k: v for k, v in b.items() if k not in drop}


def poorer(a, b):
    """Whether object b has only zeros or nothing where a has something, and else what a has."""
    keys = {k for k in {**a, **b} if a.get(k) != b.get(k)}
    return keys == {"data"} and a["data"] is not None and b["data"] is not None and b["data"].items() < a["data"].items()


def kind_of(d, right, wrong, base, valid=False):
    """valid: no damage, so what the right reader has is right, whatever the volume held before the edits."""
    if not d:
        return "gate" if "refused" in right else "nothing differs"
    if "endless" in wrong:
        return "does not end"
    if "refused" in wrong:
        return "too strict"
    if "refused" in right:                                     # against the unbroken volume: what is there, and only there or not so, is wrong
        if not base or "tree" not in base:
            return "no sibling"
        d = {p: (base["tree"].get(p), wrong["tree"].get(p)) for p in {*base["tree"], *wrong["tree"]}}
        d = {p: (a, b) for p, (a, b) in d.items() if b is None and not lost(wrong, p) or b is not None and not b["fails"] and not held(base, p, b)}
        if wrong["label"] != base["label"]:
            return "other data"
        if not d:
            return "gate"
    kinds = set()
    for p, (a, b) in d.items():
        was = base["tree"].get(p) if base and "tree" in base else None
        if p == "info subvolumes" and b.items() < a.items():   # a subvolume that is not listed
            kinds.add("silent")
        elif p == "label" or p.startswith("info "):
            kinds.add("other data")
        elif a and b and a["type"] == b["type"] == "dir" and not b["fails"] and (b.get("size") is None or fewer(a, b, p, d)):   # names are not there, or a subvolume's content
            kinds.add("silent")
        elif b is None and not lost(wrong, p):                 # a name that is not there is no more than bytes that are not there
            kinds.add("silent")
        elif b is None or b["fails"] and a and not a["fails"]:   # where the right reader has not the sound object either, to fail is no mistake
            kinds.add("too strict" if a is None or valid or not base or held(base, p, a) else "judged")
        elif (a is None or a["fails"] or "size" not in a) and held(base, p, b):
            kinds.add("gate")
        elif a and (poorer(a, b) or a["fails"] and was and b.get("data") and poorer(was, {**was, "data": b["data"]}) or a["fails"] and (b["type"] == "file" and not b["data"] or b["type"] == "dir" and not any(q.startswith(p + "/") for q in wrong["tree"]))):
            kinds.add("silent")
        else:
            kinds.add("other data")
    return min(kinds, key=ORDER.index)


def fewer(a, b, p, d):
    """Whether a folder differs in its size and times alone, and a name in it is not there."""
    return {k for k in a if a[k] != b[k]} <= {"size", "mtime", "ctime"} and any(q.rpartition("/")[0] == p and y is None for q, (_, y) in d.items())


def lost(o, p):
    """Whether a folder above the path fails."""
    return any((o["tree"].get(p[:i] or "/") or {}).get("fails") for i in range(len(p)) if p[i] == "/")


def said(d, wrong, base):
    if "endless" in wrong:
        return "goes round for ever"
    if "refused" in wrong:
        return f"no volume: {wrong['refused']}"
    if "volume" in d and base and "tree" in base and wrong["label"] != base["label"]:
        return f"a volume with the label {wrong['label']!r}"
    if "volume" in d:
        new = [p for p, b in wrong["tree"].items() if not b["fails"] and not held(base, p, b)]
        p = new[0] if new else None
        if p is None:
            bad = [p for p, b in wrong["tree"].items() if b["fails"]]
            return "a volume with " + ", ".join(list(wrong["tree"])[1:5]) + (f"; {bad[0]} fails: {wrong['tree'][bad[0]]['fails']}" if bad else "")
        a, b = (base or {}).get("tree", {}).get(p), wrong["tree"][p]
        if a is None:
            return f"a volume with {p}"
    else:
        p = next((p for p, (a, b) in d.items() if p[:1] == "/" and b and not b["fails"] and not held(base, p, b)), next(iter(d)))
        a, b = d[p]
    if b is None or a is None:
        return f"{'no' if b is None else 'shows'} {p}"
    if p[:1] != "/":
        return f"{p}: {b!r} for {a!r}"
    if bool(a["fails"]) != bool(b["fails"]):
        return f"{p}: fails: {b['fails']}" if b["fails"] else f"{p}: read, where the right reader has: {a['fails']}"
    keys = [k for k in {**a, **b} if a.get(k) != b.get(k) and k not in ("fails", "mtime", "atime", "ctime", "btime")] or [k for k in ("mtime", "atime", "ctime", "btime") if a.get(k) != b.get(k)]
    k = "type" if "type" in keys else "data" if "data" in keys else keys[0]
    return f"{p}: " + ("other data" if k == "data" else f"{k} {b.get(k)} for {a.get(k)}")


def printed(text):
    """The text on one line, its control characters written out and the long runs of them cut."""
    text = "".join(c if c.isprintable() else f"\\x{ord(c):02x}" for c in text)
    return re.sub(r"((?:\\x00){3})(?:\\x00)+", r"\1..", text)


def dropped(slug, case):
    """The rules that a broken image breaks: the careless reader tests none of them."""
    r = md.load("invariants.jsonl").get(case)
    if r is None:
        return ()
    b = r["break"][int(slug.rsplit("-b", 1)[1])] if isinstance(r["break"], list) else r["break"]
    return {x.replace("BTRFS-INV-", "") for x in [case, *(b.get("also_breaks") or [])]}


DRIVER_ONLY = {"CHUNK-014", "DEV-005", "SPACE-001", "SPACE-004"}   # a careless reader has none of the tests that only a driver needs


def unpacked(slug, work):
    return [fl.unpack_image(p, Path(work) / f"{slug}-{k}") for k, p in enumerate(sorted(fl.kept_files(fl.image_dir("btrfs"), f"{slug}-img*.vhdx"), key=lambda p: (len(p.name), p.name)))]


def judge(slug, imgs, work):
    """(rows, problems) of a design's images."""
    design = json.loads((CATALOG / "designs" / f"{slug}.json").read_text(encoding="utf-8"))
    rows, bad = [], []
    base = md.base_of(design) if any(s.get("where") == "host" for s in design["steps"]) else None
    if base:
        gone = sum(bool(x.get("missing")) for x in design["configuration"].get("devices") or [])
        base = base[:len(base) - gone]
    siblings = {}

    def sibling(name):
        if name not in siblings:
            siblings[name] = unpacked(name, work)
        return siblings[name]
    right, rbase = everything(imgs), everything(base) if base else None
    for c in sorted(design.get("shows") or {}):
        own = f"/cases/{c}"
        named = mistakes.of_image(slug, c)
        if not named:
            bad.append(f"{slug}: {c}: no line in mistakes.py")
        for m in named:
            if m not in mistakes.ALL:
                kind, _, why = m.partition(": ")
                rows.append((slug, c, "-", kind, why))
                continue
            drop = {*(() if m in mistakes.TESTS else dropped(slug, c)), *DRIVER_ONLY, *mistakes.LACKS[m]}
            wrong = everything(imgs, m, drop)
            d = elsewhere = differences(right, wrong)
            own_folder = "tree" in right and "tree" in wrong and own in right["tree"]
            if own_folder:
                d = {p: v for p, v in d.items() if p == own or p.startswith(own + "/") or p == "label" or p.startswith("info ")}
            kind = kind_of(d, right, wrong, rbase, "-inv-" not in slug)
            best = [p for p in d if kind == "other data" and "tree" in right and "tree" in wrong and kind_of({**{q: v for q, v in d.items() if v[1] is None}, p: d[p]}, right, wrong, rbase, "-inv-" not in slug) == kind]
            shows = said({p: d[p] for p in best} or d, wrong, rbase) if d else f"no volume either: {wrong['refused']}" if "refused" in wrong else ""
            if kind != "nothing differs":
                agree = rbase is not None and not differences(rbase, everything(base, m, drop))
                if not agree and (rbase is None or m in mistakes.SIBLING):
                    other = sibling(mistakes.SIBLING.get(m, PLAIN))
                    agree = not differences(everything(other), everything(other, m, drop))
                if own_folder:                                 # the other cases' folders have the ordinary structures that a plain volume lacks
                    others = {q.split("/")[2] for q in right["tree"] if q.startswith("/cases/")} - {c}
                    hit = {q.split("/")[2] for q in elsewhere if q.startswith("/cases/")} - {c}
                    agree = agree and (m in mistakes.SIBLING or not hit or 2 * len(hit) < len(others))
                if not agree:
                    kind = "no sibling"
            rows.append((slug, c, m, kind, printed(shows)[:200]))
    return rows, bad


def one(slug):
    if why := unfit(slug):
        return [], [f"{slug}: stale: {why}"]
    with tempfile.TemporaryDirectory(prefix="btrfs-wrong-", dir="/root") as work:
        try:
            return judge(slug, unpacked(slug, work), work)
        except (Exception, SystemExit) as e:  # noqa: BLE001  one image's trouble is no other's
            return [], [f"{slug}: {type(e).__name__}: {e}"[:400]]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slugs", nargs="*")
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--raw", action="store_true")
    ap.add_argument("--show", action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    if a.show:
        for n in a.slugs:
            print(f"{n}: {mistakes.ALL[n][0]}")
            for mod, changes in mistakes.ALL[n][1].items():
                for old, new in changes:
                    print(f"--- {mod}.py\n{old}\n+++\n{new}")
        return 0
    if a.raw:
        with tempfile.TemporaryDirectory(prefix="btrfs-wrong-", dir="/root") as work:
            rows, bad = judge(a.slugs[0], a.slugs[1:], work)
        print(*("\t".join(r) for r in rows), *bad, sep="\n")
        return 1 if bad else 0
    slugs = sorted({re.sub(r"-img0\.vhdx.*", "", p.name) for p in fl.kept_files(fl.image_dir("btrfs"), "*-img0.vhdx")})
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
    for s, c, _, k, _ in rows:
        best[s, c] = min(best.get((s, c), k), k, key=lambda z: ORDER.index(z) if z in ORDER else len(ORDER))
    count = {k: sum(v == k for v in best.values()) for k in sorted(set(best.values()))}
    print(*bad, sep="\n", end="\n" if bad else "")
    print(f"{len(slugs)} image(s), {len(best)} case(s) aimed: " + ", ".join(f"{n} {k}" for k, n in count.items()))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
