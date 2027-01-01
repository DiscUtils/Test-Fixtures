#!/usr/bin/env python3
"""What careless readers return from a stored image, held against every answer that its manifest allows (`expect`): the strict one (the view), and the
lenient one. A reader that returns something else than both, with no error there, proves that the mistake is found.

Usage (repository root, WSL as root): against-answers.py SLUG... [--reader NAME]...
Prints for each image and reader `<slug> <reader>: fails both: ...`, `passes strict`, `passes lenient`, `refuses`, or `errors only`.
The readers: those of prove-break.py that read without checks (and the way that the right reader's own check, taken away, leaves), or the named ones: a name of
wrong-readers.py, of prove-break.py's STRATEGIES, or of OWN, REFUSE and VOLUME here. It needs no undo file, so it runs on any image of the store; whether the sound volume reads well with the same reader is prove-break.py's question."""
import argparse
import importlib.util
import json
import os
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
sys.argv[0] = str(HERE)
s = importlib.util.spec_from_file_location("prove_break", HERE.with_name("prove-break.py"))
pb = importlib.util.module_from_spec(s)
s.loader.exec_module(pb)
OWN = {   # further ways of trusting-reader.py, for one case each: they say nothing about others
    "sizes from the second superblock": {"by": "copy"}, "zeros behind the end of the image": {"beyond": "zeros", "types": "entries alone"}, "a name goes on in the next block": {"past": True},
    "type from the entry alone": {"types": "entries alone"}}
be = lambda b, o, n: int.from_bytes(b[o:o + n], "big")  # noqa: E731
v5 = lambda v: v.version == 5  # noqa: E731
root = lambda v: v.disk.read(v.ino_offset(v.sb["rootino"]), v.isize)  # noqa: E731
REFUSE = {   # what a reader wants of the superblock or the root inode, and refuses the volume without: true where the image does not have it
    "version 4 at most": v5, "version 5 only": lambda v: not v5(v), "two groups at least": lambda v: v.sb["agcount"] < 2, "sectors of 4096 bytes at most": lambda v: v.ss > 4096,
    "no log_incompat bit": lambda v: v5(v) and be(v.sbbuf, 220, 4), "only known ro_compat bits": lambda v: v5(v) and be(v.sbbuf, 212, 4) & ~15,
    "a metadata folder": lambda v: not v.metadir, "the bit for unwritten extents": lambda v: not v.sb["versionnum"] & 0x1000, "a log of 1 GiB at most": lambda v: v.sb["logblocks"] * v.bs > 1 << 30,
    "a group size that fits 31 bits with one more": lambda v: v.sb["rgextents"] + 1 >= 1 << 31, "one UUID": lambda v: v.sb["meta_uuid"] != v.sb["uuid"] and "meta_uuid" in v.incompat,
    "zeros behind the flags of a version 3 inode": lambda v: root(v)[4] >= 3 and not be(root(v), 120, 8) & 16 and any(root(v)[24:32])}
VOLUME = {   # another way to say what the volume is: (the key of the view's volume line, what the reader gives)
    "label up to a zero byte": ("label", lambda v: v.sbbuf[108:].split(b"\0")[0].decode(errors="replace")), "label of 11 bytes": ("label", lambda v: v.sbbuf[108:119].split(b"\0")[0].decode(errors="replace")),
    "label in ASCII": ("label", lambda v: v.sbbuf[108:120].split(b"\0")[0].decode("ascii", "replace")), "size of the image": ("datablocks", lambda v: v.disk.size // v.bs)}
IMAGES = pb.ROOT / "images" / "xfs"


def line_of(o):
    """A line of a view in the readers' form: what both have."""
    if any(k.split(":")[0] in ("lstat", "readdir", "read", "readlink", "listxattr") for k in o.get("errors") or {}):
        return {"error": True}
    out = {"type": o.get("type")}
    if o.get("type") in ("file", "symlink"):
        out["size"] = o.get("size")
    if o.get("type") == "file" and (o.get("content") or {}).get("sha256"):
        out["content"], out["holes"] = o["content"]["sha256"], bool(o["content"].get("holes"))
    if o.get("type") == "symlink" and o.get("target") is not None:
        out["target"] = o["target"]
    if "mode_octal" in o and o["mode_octal"]:
        out["mode"] = int(o["mode_octal"], 8) & 0o7777
    out.update({k: o[k] for k in ("mtime", "atime", "ctime", "btime") if o.get(k)})
    if o.get("nlink") is not None:
        out["nlink"] = o["nlink"]
    if "xattrs" in o or "mode_octal" in o:
        out["xattrs"] = {k: (x or {}).get("sha256") for k, x in (o.get("xattrs") or {}).items() if plain_name(k)}
    return out


def plain_name(k):
    """An attribute that both name alike: no access list, and none that the driver keeps for itself."""
    return k.split(".")[0] in ("user", "trusted", "security") and not k.startswith(("trusted.xfs:", "trusted.SGI_"))


def seen_line(o):
    if o.get("error"):
        return {"error": True}
    return {k: (v.decode(errors="surrogateescape") if isinstance(v, bytes) else v) for k, v in o.items()}


def same(want, got):
    """The keys that differ; a reader that does not give a key says nothing about it."""
    if "error" in want or "error" in got:
        return [] if ("error" in want) == ("error" in got) else ["error"]
    bad = []
    for k, v in want.items():
        if k not in got or got[k] is None:
            continue
        g = got[k]
        if k == "holes" or k == "content" and want["holes"] and len(g) == 16:   # trusting-reader.py hashes the holes too, a view does not
            continue
        if k == "content":
            if not v.startswith(g):
                bad.append(k)
        elif k == "xattrs":
            names = {n.decode(errors="replace"): x for n, x in g.items() if plain_name(n.decode(errors="replace"))}
            bad += [f"{n}: {'new' if n not in v else 'missing' if n not in names else 'another value'}" for n in sorted({*names, *v}) if names.get(n, "-") != v.get(n, "-")]
        elif g != v:
            bad.append(k)
    return bad


def answers(slug, lines=True):
    """(the view's lines or None for a refusal, the lenient answer's or None)."""
    e = json.loads((IMAGES / f"{slug}.manifest.json").read_text(encoding="utf-8"))["expect"]
    view = {}
    for x in (IMAGES / f"{slug}.view.jsonl").read_text(encoding="utf-8").splitlines():
        o = json.loads(x)
        if "path" in o:
            view[o["path"]] = o
    for r in e.get("right") or []:
        apply(view, r)
    form = line_of if lines else dict
    strict = None if e["open"] == "refuses" and lines else {p: form(o) for p, o in view.items()}
    lenient = None
    if any(c.get("lenient") for c in e["cases"]):
        kept = json.loads(json.dumps(view))
        for c in e["cases"]:
            for r in c.get("lenient") or []:
                apply(kept, r)
        lenient = {p: form(o) for p, o in kept.items()}
    return strict, lenient


def apply(view, r):
    if not r["path"].startswith("/"):
        return
    if "line" in r:
        if r["line"] is None:
            view.pop(r["path"], None)
        else:
            view[r["path"]] = dict(r["line"])
    else:
        view.setdefault(r["path"], {})[r["field"]] = r["value"]


def versus(want, got):
    """What a reader's tree has other than an answer, silent differences first."""
    out, loud = [], []
    broken = [p for p, o in got.items() if "error" in o]
    under = lambda p: any(p == b or p.startswith(b.rstrip("/") + "/") for b in broken)  # noqa: E731
    for p in sorted({*want, *got}):
        if p not in got:
            (loud if under(p) else out).append(f"{p} missing")
        elif p not in want:
            if not any("error" in o and p.startswith(b.rstrip("/") + "/") for b, o in want.items()):
                out.append(f"{p} new")
            else:
                out.append(f"{p} shown, where an error is right")
        else:
            d = same(want[p], got[p])
            if d == ["error"] and "error" in got[p]:
                loud.append(f"{p} fails")
            elif d:
                out.append(f"{p} {'shown, where an error is right' if d == ['error'] else ', '.join(d)}")
    return out, loud


def verdict(slug, tree):
    strict, lenient = answers(slug)
    got = {p.decode(errors="surrogateescape") or "/": seen_line(o) for p, o in tree.items()}
    texts = []
    for name, want in (("strict", strict), ("lenient", lenient)):
        if want is None:
            if name == "strict":
                texts.append((name, ["opens"], []))
            continue
        out, loud = versus(want, got)
        if not out and not loud:
            return f"passes {name}"
        texts.append((name, out, loud))
    if any(not out for _, out, _ in texts):
        n, _, loud = next(x for x in texts if not x[1])
        return f"errors only ({n}): {len(loud)}, {loud[0]}"
    return "fails both: " + "; ".join(f"{n}: {len(o)}, {'; '.join(o[:3])}" for n, o, _ in texts)


def with_holes(m, slug):
    """The reader hashes a file as the view does: without the bytes that the view calls holes."""
    holes, plain = {}, m.data_of
    for a in answers(slug, lines=False):
        for o in (a or {}).values():
            if (o.get("content") or {}).get("holes"):
                holes[o.get("object")] = o["content"]["holes"]

    def data_of(v, i, limit, given=()):
        try:
            return plain(v, i, limit, given or holes.get(i.ino, ()))
        except m.Bad as e:
            if "the view has a hole" in str(e):
                return "other bytes in a hole"
            raise
    m.data_of = data_of
    return m


def trees(slug, names, work):
    w, t = pb.readers(), pb.trusting()
    made = w.module
    w.module = lambda n: with_holes(made(n), slug)
    disks = w.disks_of(slug, work, pb.fl, pb.tl)
    if names:
        for n in names:
            if n in OWN or n in pb.STRATEGIES:
                yield n, pb.plain(t, disks[0], **(OWN.get(n) or pb.STRATEGIES[n]))
                continue
            m = w.module(None if n in REFUSE or n in VOLUME else n)
            m.OPEN = None
            if n in REFUSE:
                yield n, "refuses" if REFUSE[n](m.Volume(*disks)) else "nothing to refuse"
                continue
            if n in VOLUME:
                key, get = VOLUME[n]
                line = json.loads((IMAGES / f"{slug}.view.jsonl").read_text(encoding="utf-8").splitlines()[0])["volume"]
                want, got = line[key] if key in line else line["xfs:geometry"][key], get(m.Volume(*disks))
                yield n, f"{key} {got!r} for {want!r}" if want != got else "passes strict"
                continue
            if n in w.LOG_READERS:
                yield n, w.replayed_tree(m, disks, work)[0]
                continue
            if n in w.VOLUME_READERS:
                yield n, "answers for the whole volume: siblings.py survey"
                continue
            v = m.Right(*disks) if n in w.RIGHT_READERS else m.Volume(*disks)
            yield n, w.tree(m, v, v.sb["rootino"])
        return
    m = w.module("open")
    m.OPEN = None
    _, fired, _ = pb.look(w, m, disks)
    ways = []
    if fired and fired[0] not in pb.NAMELESS:
        ways += [("without " + fired[0], frozenset(fired[:1])), ("without " + fired[0].split(".")[0], pb.of(fired[0].split(".")[0]))]
    loose = pb.Every()
    loose.ways = ("way.hash",)
    for label, skip in [*ways, ("none", pb.Every()), ("without the hash tables", loose)]:
        seen, more, why = pb.look(w, m, disks, skip=skip)
        yield label, seen if seen is not None else f"refuses: [{more[0]}] {why}"
    for label, way in pb.STRATEGIES.items():
        yield label, pb.plain(t, disks[0], **way)
    try:
        dirty = m.Log(m.Volume(*disks)).state == "dirty"
    except (m.Bad, *pb.FAULTS):
        dirty = False
    if dirty:
        for way in ("none", "stops", "skips"):
            yield "log " + way, pb.replayed(w, m, t, disks, way)[0]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slugs", nargs="+")
    ap.add_argument("--reader", action="append")
    a = ap.parse_args()
    pb.LIMIT[0] = 60
    for slug in a.slugs:
        work = pb.WORK / f"a-{slug}-{os.getpid()}"
        work.mkdir(parents=True)
        try:
            for label, tree in trees(slug, a.reader, work):
                if isinstance(tree, dict) and set(tree) == {b""} and tree[b""].get("error"):
                    tree = "refuses: " + tree[b""]["error"]
                print(f"{slug} {label}: {tree if isinstance(tree, str) else verdict(slug, tree)}"[:420], flush=True)
        except (SystemExit, Exception) as e:  # noqa: BLE001: the next image still has its turn
            print(f"{slug}: does not run: {type(e).__name__}: {e}"[:300], flush=True)
        finally:
            shutil.rmtree(work, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
