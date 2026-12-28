#!/usr/bin/env python3
"""The right reader (btrfsread.py) against what Linux showed of the same image: the stored view; of a volume with a log both show it replayed. Compared: opened or refused, the label, the names,
what fails, kinds, modes, owners, link counts, sizes, the four times, attributes with their values, targets, and the SHA-256 of the data outside the holes that Linux names.

    against-linux.py [SLUG|PATTERN* ...]      a line for each difference (all stored images without a name)

catalog/btrfs/linux-differs.tsv holds the differences that stay (image, the difference as printed here with `*` for any text, why, who is right); one that is gone is named too.
Each image is unpacked, read and deleted. In WSL, from the repository root. Exit 1 when something differs. Python 3.10+."""
import csv
import datetime
import fnmatch
import hashlib
import json
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path[:0] = [str(HERE), str(REPO / "tools" / "corpus" / "common")]
import fixturelib as fl  # noqa: E402
from btrfsread import Bad, Refused, Vol, entries  # noqa: E402

KNOWN = REPO / "catalog" / "btrfs" / "linux-differs.tsv"
KINDS = {"char": "chardev", "block": "blockdev"}
MOST = 1 << 28


def iso(t):
    """A time as the view shows it: nanoseconds beyond a second count as seconds."""
    t = (t[0] + t[1] // 1000000000, t[1] % 1000000000)
    try:
        d = datetime.datetime(1970, 1, 1) + datetime.timedelta(seconds=t[0])
    except OverflowError:
        return f"@{t[0]}.{t[1]:09d}"
    return f"{d.year:04d}-{d.month:02d}-{d.day:02d}T{d.hour:02d}:{d.minute:02d}:{d.second:02d}.{t[1]:09d}Z"


def shown(b):
    return b.decode("utf-8", "backslashreplace")


def outside(v, x, holes):
    """The SHA-256 of a file's bytes outside `holes`; the text `not zero` when there is data in one."""
    n = x["inode"].size
    if n > MOST:
        return "too large"
    b = bytearray(n)
    for off, part in v.tree(x["tree"]).read(x["ino"]):
        part = part[:max(n - off, 0)]
        b[off:off + len(part)] = part
    h, at = hashlib.sha256(), 0
    for off, k in sorted(tuple(y) for y in holes):
        if any(b[off:off + k]):
            return "not zero"
        h.update(b[at:off])
        at = off + k
    h.update(b[at:])
    return h.hexdigest()


def differs(imgs, slug):
    head, *lines = (json.loads(x) for x in (REPO / "images" / "btrfs" / f"{slug}.view.jsonl").read_text(encoding="utf-8").splitlines())
    vol, out, why = head["volume"], [], None
    try:
        v = Vol([str(p) for p in imgs])
        v.open()
        ours = entries(v)
        if ours[0].get("error") and ours[0]["type"] is None:
            why = ours[0]["error"]
    except (Refused, Bad) as e:
        why = e
    refused = vol.get("state") in ("refused", "hangs", "crashes")
    if refused or why:
        return [] if refused and why else [f"mount: Linux {'refuses' if refused else 'mounts'}, the reader: {why or 'mounts'}"]

    def same(what, a, b):
        if a != b:
            out.append(f"{what}: Linux {a!r}, the reader {b!r}"[:300])
    label = v.sb.label.partition(b"\0")[0]
    if "label_raw" in vol:
        same("label", vol["label_raw"], label.hex())
    else:
        same("label", vol.get("label"), shown(label) or None)
    theirs, tree = {}, {}
    for x in lines:
        p = x["path"]
        if x.get("name_raw"):                                  # a name that is not UTF-8: its bytes, as the reader's path has them
            p = p[:p.rindex("/") + 1] + bytes.fromhex(x["name_raw"]).decode("utf-8", "backslashreplace")
        theirs.setdefault(p, []).append(x)
    for x in ours:
        tree.setdefault(shown(x["path"]), []).append(x)
    for p in sorted({*theirs, *tree}):
        a, b = theirs.get(p, []), tree.get(p, [])
        if len(a) != len(b):
            out.append(f"{p}: Linux shows {len(a)}, the reader {len(b)}")
            continue
        for x, y in zip(a, b):
            same(f"{p} fails", any(e != "ENOTTY" or not y.get("stub") for e in (x.get("errors") or {}).values()), y.get("error") is not None)
            n = y.get("inode")
            if x.get("mode_octal") is None or n is None:
                continue
            same(f"{p} kind", x["type"], KINDS.get(n.kind, n.kind))
            same(f"{p} mode", x["mode_octal"], "0%o" % n.mode)
            same(f"{p} owner", [x["owner"]["uid"], x["owner"]["gid"]], [n.uid, n.gid])
            same(f"{p} links", x["nlink"], n.nlink)
            same(f"{p} size", x["size"], n.size)
            same(f"{p} number", x.get("object"), y["ino"])
            for k, t in (("mtime", n.mtime), ("atime", n.atime), ("ctime", n.ctime), ("btime", n.otime)):
                if k in x:                                     # the replay stamps some with its own clock: these are not in the view
                    same(f"{p} {k}", x[k], iso(t))
            if x["xattrs"] is None or all(x["xattrs"].values()):
                mine = {k: (len(b), hashlib.sha256(b).hexdigest()) for k, b in ((k.hex(), b) for k, b in (y.get("xattrs") or {}).items())}
                same(f"{p} attributes", {(q or {}).get("name_raw") or k.encode("utf-8", "surrogateescape").hex(): (q["bytes"], q["sha256"]) for k, q in (x["xattrs"] or {}).items()}, mine)
            if n.kind == "symlink" and not y.get("error"):
                same(f"{p} target", x.get("target_raw") or (x["target"] or "").encode().hex(), y["target"].hex())
            if n.kind == "file" and not y.get("error") and x.get("content") and not any(r["kind"] == "undefined" for r in x["content"].get("ranges") or []):      # the view's hash leaves such bytes out
                same(f"{p} data", x["content"]["sha256"], outside(v, y, x["content"].get("holes") or []))
    return out


def main():
    want, store = sys.argv[1:], fl.image_dir("btrfs")
    slugs = sorted({re.sub(r"-img0\.vhdx.*", "", p.name) for p in fl.kept_files(store, "*-img0.vhdx")})
    slugs = [s for s in slugs if not want or any(fnmatch.fnmatch(s, w) for w in want)]
    bad, known = 0, {}
    for r in csv.DictReader(KNOWN.open(encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE) if KNOWN.is_file() else []:
        known.setdefault(r["image"], set()).add(r["difference"])
    with tempfile.TemporaryDirectory(prefix="btrfs-against-", dir="/root") as work:
        for s in slugs:
            raws = [fl.unpack_image(p, Path(work) / f"raw{k}") for k, p in enumerate(sorted(fl.kept_files(store, f"{s}-img*.vhdx"), key=lambda p: (len(p.name), p.name)))]
            try:
                out = differs(raws, s)
            except (OSError, LookupError, ValueError) as e:
                out = [f"{type(e).__name__}: {e}"]
            for p in raws:
                p.unlink()
            said = {w: re.compile(".*".join(map(re.escape, w.split("*")))) for w in known.get(s, ())}
            gone = [w for w, k in said.items() if not any(k.fullmatch(x) for x in out)]
            out = [x for x in out if not any(k.fullmatch(x) for k in said.values())] + [f"no longer so: {x}" for x in sorted(gone)]
            bad += bool(out)
            for x in out[:20]:
                print(f"{s}: {x}")
    print(f"{len(slugs)} images compared, {bad} differ from what is known")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
