#!/usr/bin/env python3
"""Whether each image catches the mistakes that its cases are about: btrfsread.py's reader passes the image's answer, and the same reader with the one mistake fails every right answer of it.

    wrongreaders.py [SLUG|PATTERN* ...] [--jobs N] [--part K/N]   the stored images; their rows in catalog/btrfs/proof-kinds.tsv are written anew (one run at a time)
    wrongreaders.py --raw SLUG IMAGE [IMAGE...]                   the same for raw images of a fixture, without the table
    wrongreaders.py --show MISTAKE                                the changed lines of the source
    wrongreaders.py --what SLUG MISTAKE                           every difference that the mistake makes on the image

The answer is the listing with the manifest's `expect` block, and the test is the code of docs/using-the-sets.md, with the strict and the lenient answer of a case. mistakes.py has the readers and
the table of the cases that each is for. The kinds in proof-kinds.tsv (image, case, mistake, kind, shows), from which expect.py takes `proven`:
  other data      the reader gives something that no right answer has, at the case's own objects
  too strict      it refuses the volume, which has to open
  does not end    it goes round for ever, or crashes
  nothing differs it passes, or fails only at objects of other cases
In WSL as root, from the repository root. Exit 1 when the right reader fails an answer, or a case has no mistake that is caught. Python 3.10+."""
import argparse
import bisect
import csv
import datetime
import fnmatch
import hashlib
import importlib.util
import json
import re
import signal
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path[:0] = [str(HERE), str(REPO / "tools" / "corpus" / "common")]
import fixturelib as fl  # noqa: E402  (it sets the memory limit)
import mistakes  # noqa: E402
from btrfscheck import DRIVER_ONLY  # noqa: E402  (a careless reader has none of the tests that only a driver needs)
spec = importlib.util.spec_from_file_location("make_designs", HERE / "make-designs.py")
md = importlib.util.module_from_spec(spec)
spec.loader.exec_module(md)

_, BREAKS, ALSO = md.breaks_of()
CATALOG, IMAGES = REPO / "catalog" / "btrfs", REPO / "images" / "btrfs"
TABLE, HEAD = CATALOG / "proof-kinds.tsv", ("image", "case", "mistake", "kind", "shows")
PROVEN = ("other data", "too strict")
MOST = 100000                                                  # entries of a listing
SECONDS = 240                                                  # what one reading may take
KINDS = {"char": "chardev", "block": "blockdev"}
FLAGS = {2: "nocow", 8: "nocomp", 32: "sync", 64: "immutable", 128: "append", 256: "nodump", 512: "noatime", 1024: "dirsync", 2048: "compr"}
le = lambda b, o, n=8: int.from_bytes(b[o:o + n], "little")  # noqa: E731
guide = {}
exec(compile(re.search(r"^```python\n(.*?)^```", (REPO / "docs" / "using-the-sets.md").read_text(encoding="utf-8"), re.M | re.S)[1], "using-the-sets.md", "exec"), guide)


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


def iso(t):
    """A time as the listing has it: nanoseconds beyond a second count as seconds."""
    t = (t[0] + t[1] // 1000000000, t[1] % 1000000000)
    try:
        d = datetime.datetime(1970, 1, 1) + datetime.timedelta(seconds=t[0])
    except OverflowError:
        return f"@{t[0]}.{t[1]:09d}"
    return f"{d.year:04d}-{d.month:02d}-{d.day:02d}T{d.hour:02d}:{d.minute:02d}:{d.second:02d}.{t[1]:09d}Z"


def named(b):
    """A name as the listing has it, with `name_raw` beside it where it is no UTF-8."""
    try:
        return {}, b.decode("utf-8")
    except UnicodeDecodeError:
        return {"name_raw": b.hex()}, b.decode("utf-8", "replace")


class Answer:
    """What the manifest and the listing of an image say."""

    def __init__(self, slug):
        self.expect = json.loads((IMAGES / f"{slug}.manifest.json").read_text(encoding="utf-8"))
        self.files, self.expect = [i["file"] for i in self.expect["images"]], self.expect["expect"]
        self.listing = [json.loads(x) for x in (IMAGES / f"{slug}.view.jsonl").read_text(encoding="utf-8").splitlines()]
        self.holes, self.empty, self.raw, self.names = {}, {}, {}, {}
        for x in self.listing[1:]:
            self.holes[x["path"]] = self.left_out(x.get("content"))
            undefined = [r for r in (x.get("content") or {}).get("ranges") or [] if r["kind"] == "undefined"]
            self.empty[x["path"]] = [] if undefined else (x.get("content") or {}).get("holes") or []
            for name, value in (x.get("xattrs") or {}).items():
                if value and value.get("name_raw"):
                    self.names[x["path"], bytes.fromhex(value["name_raw"])] = name
            if x.get("target_raw"):
                self.raw[x["path"]] = x["target_raw"]
        for c in self.expect.get("right", []) + [y for e in self.expect["cases"] for y in [*e.get("lenient", []), *(z for w in e.get("also", []) for z in w)]]:
            value = c.get("line", {}).get("content") if "line" in c else c.get("value") if c.get("field") == "content" else None
            if value:
                self.holes[c["path"]], self.empty[c["path"]] = self.left_out(value), value.get("holes") or []
        self.bytes_only = self.listing[0]["volume"].get("label_raw")

    @staticmethod
    def left_out(c):
        return [*((c or {}).get("holes") or []), *([r["offset"], r["length"]] for r in (c or {}).get("ranges") or [] if r["kind"] == "undefined")]

    def content(self, tree, x, path):
        """The bytes of a file outside the holes of the listing; a hole that is not zero is other data."""
        n, parts = x["inode"].size, []
        for off, part in tree.read(x["ino"]):
            part = part[:max(n - off, 0)]
            while parts and parts[-1][0] >= off:               # what comes later counts
                parts.pop()
            if parts and parts[-1][0] + len(parts[-1][1]) > off:
                parts[-1] = parts[-1][0], parts[-1][1][:off - parts[-1][0]]
            parts.append((off, part))
        starts = [p[0] for p in parts]

        def get(o, k):
            """k bytes at o, with zeros where the reader gave none; of a long run of them a part."""
            i = bisect.bisect_right(starts, o) - 1
            if i >= 0 and o < starts[i] + len(parts[i][1]):
                return parts[i][1][o - starts[i]:o - starts[i] + k]
            return bytes(min(k, 1 << 20, starts[i + 1] - o if i + 1 < len(starts) else k))

        def zero(o, k):
            """Whether nothing but zeros stands in a range."""
            i = max(bisect.bisect_right(starts, o) - 1, 0)
            return not any(any(p[max(o - at, 0):max(o + k - at, 0)]) for at, p in parts[i:bisect.bisect_left(starts, o + k)])
        holes = self.holes.get(path) or []
        if not all(zero(o, k) for o, k in self.empty.get(path) or ()):
            return {"sha256": "data in a hole"}
        return {"sha256": guide["content_sha256"](get, n, {"holes": holes})}

    def lines(self, x, v, ours):
        """The reader's result in the form of the listing; None when it does not open the volume."""
        if ours[0].get("error") and ours[0]["type"] is None:
            return None
        sb = v.sb
        info = {**(self.listing[0]["volume"].get("btrfs:fs_info") or {}), "nodesize": sb.nodesize, "sectorsize": sb.sectorsize, "csum_type": x.CSUMS.get(sb.csum_type, ("?",))[0], "metadata_uuid": sb.meta_fsid.hex()}
        label = sb.label.split(b"\0")[0]
        head = {"volume": {"format": "btrfs", "label": label.decode("utf-8", "replace") or None, "bytes": sb.total_bytes, "btrfs:fs_info": info}}
        if self.bytes_only:
            head["volume"]["label_raw"] = label.hex()
        out = [head]
        for o in ours:
            _, path = named(o["path"])
            line = {"path": path, "type": KINDS.get(o["type"], o["type"]), "btrfs:tree": o["tree"]}
            n, e = o.get("inode"), o.get("error")
            if n is not None:
                line.update(type=KINDS.get(n.kind, n.kind), size=n.size, mode_octal="0%o" % n.mode, owner={"uid": n.uid, "gid": n.gid}, nlink=n.nlink, object=o["ino"], mtime=iso(n.mtime), atime=iso(n.atime),
                            ctime=iso(n.ctime), btime=iso(n.otime), target=None, content=None)
                line["btrfs:generation"] = n.generation
                if n.kind == "file" and v.log is None:     # this reader does not count the blocks that a replay adds
                    line["btrfs:blocks"] = -(-n.nbytes // sb.sectorsize) * sb.sectorsize // 512
                if n.kind in KINDS:
                    line["btrfs:rdev"] = [n.rdev >> 20, n.rdev & 0xFFFFF]
                if n.kind in ("file", "dir"):
                    line["btrfs:known_flags"] = sorted(w for b, w in FLAGS.items() if n.flags & b)
                if not o.get("stub"):
                    got = {}
                    for k, b in (o.get("xattrs") or {}).items():
                        raw, name = named(k)
                        got[self.names.get((path, k), name)] = {**raw, "bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}
                    line["xattrs"] = got or None
                if n.kind == "symlink" and o.get("target") is not None:
                    line["target"] = named(o["target"])[1]
                    if path in self.raw:
                        line["target_raw"] = o["target"].hex()
                if n.kind == "file" and e is None:
                    try:
                        line["content"] = self.content(v.tree(o["tree"]), o, path)
                    except x.Bad as bad:
                        e = bad
            if e is not None:
                acl = getattr(e, "rule", "") in ("BTRFS-CHK-XATTR-010", "BTRFS-CHK-XATTR-013")
                line["errors"] = {"getxattr:system.posix_acl_access" if acl else "read": getattr(e, "errno", None) or "EIO"}
            out.append(line)
        return out

    def told(self):
        """The listing in the reader's terms: the flags that this reader knows by name; no attributes as null and as an empty set are one."""
        out = [self.listing[0]]
        for x in self.listing[1:]:
            y = dict(x)
            if y.get("btrfs:flags") is not None:
                y["btrfs:known_flags"] = sorted(set(y["btrfs:flags"]) & set(FLAGS.values()))
            y["xattrs"] = y.get("xattrs") or None
            out.append(y)
        return out

    def wrong(self, mine):
        """The wrong answers of a result, as the guide's code finds them, and those that it passes over: attributes where the listing has none."""
        listing = self.told()
        out = guide["check"](self.expect, listing, mine)
        if mine and not out:
            sound = {x["path"]: x for x in listing[1:] if "error" not in x and not guide["fails"](x)}
            for x in mine[1:]:
                r = sound.get(x["path"])
                if r and r["xattrs"] is None and x.get("xattrs") and r["type"] != "other":
                    out.append((guide["owners"](self.expect["cases"], x["path"]), x["path"], f"attributes {sorted(x['xattrs'])}, and there are none"))
        return out


class Late(Exception):
    """A reading that took too long."""


def late(*_):
    raise Late


def reading(answer, imgs, name=None, drop=()):
    """(state, lines or text): `read`, `refused`, `crash` or `loop`."""
    signal.signal(signal.SIGALRM, late)
    signal.alarm(SECONDS)
    try:
        x = load(name, drop)
        v = x.Vol([str(p) for p in imgs])
        v.open()
        x.content = lambda t, ino, limit=0: (None, None)       # the content is read once, by Answer.content
        ours = x.entries(v, most=MOST)
        lines = answer.lines(x, v, ours)
        return ("refused", str(ours[0]["error"])) if lines is None else ("read", lines)
    except (mistakes.Endless, Late):
        return "loop", "goes round for ever"
    except Exception as e:  # noqa: BLE001
        if type(e).__name__ in ("Refused", "Bad"):
            return ("loop", "no end of entries") if str(e) == "too many entries" else ("refused", str(e))
        return "crash", f"{type(e).__name__}: {e}"[:160]
    finally:
        signal.alarm(0)


def printed(text):
    """The text on one line, its control characters written out and the long runs of them cut."""
    text = "".join(c if c.isprintable() else f"\\x{ord(c):02x}" for c in text)
    return re.sub(r"((?:\\x00){3})(?:\\x00)+", r"\1..", text)[:200]


def dropped(case):
    """The rules that the image of a broken form breaks (breaks.py): the careless reader tests none of them."""
    return {case, *ALSO.get(case, ())} if case in BREAKS else {case}


def judge(slug, imgs, only=None):
    """(rows, problems) of a fixture's images."""
    a, rows, bad = Answer(slug), [], []
    state, right = reading(a, imgs)
    if state in ("crash", "loop"):
        return [], [f"{slug}: the right reader: {right}"]
    for ids, path, what in a.wrong(right if state == "read" else None)[:8]:
        bad.append(f"{slug}: the right reader: {path}: {what}" + (f" ({right})" if state == "refused" else ""))
    for e in a.expect["cases"]:
        c, caught = e["id"], False
        names = [only] if only else mistakes.of_image(slug, c)
        if not names:
            bad.append(f"{slug}: {c}: no line in mistakes.py")
        for m in names:
            if m not in mistakes.ALL:
                word, _, why = m.partition(": ")
                rows.append((slug, c, "-", word, printed(why)))
                continue
            drop = {*(() if m in mistakes.TESTS else dropped(c)), *DRIVER_ONLY, *mistakes.LACKS[m]}
            state, got = reading(a, imgs, m, drop)
            if state in ("crash", "loop"):
                rows.append((slug, c, m, "does not end", printed(("crash: " if state == "crash" else "") + got)))
                caught = True
                continue
            wrong = a.wrong(got if state == "read" else None)
            own = [(p, w) for ids, p, w in wrong if c in ids or "volume" in e or p == "volume"]
            if only:
                for p, w in own:
                    print(f"{p}: {w}")
            if not own:
                rows.append((slug, c, m, "nothing differs", printed(f"elsewhere {wrong[0][1]}: {wrong[0][2]}" if wrong else "refused, and that is right" if state == "refused" else "")))
                bad.append(f"{slug}: {c}: a reader with {m} passes" + (f" (it fails at {wrong[0][1]}: {wrong[0][2]})" if wrong else " (it refuses)" if state == "refused" else ""))
                continue
            caught = True
            rows.append((slug, c, m, "too strict" if state == "refused" else "other data", printed(got if state == "refused" else f"{own[0][0]}: {own[0][1]}")))
        if names and not caught:
            bad.append(f"{slug}: {c}: not proven")
    return rows, bad


def one(slug):
    with tempfile.TemporaryDirectory(prefix="btrfs-wrong-", dir="/root") as work:
        try:
            store = fl.image_dir("btrfs")
            imgs = [fl.unpack_image(store / f, Path(work) / f"{slug}-{k}") for k, f in enumerate(Answer(slug).files)]
            return slug, *judge(slug, imgs)
        except (Exception, SystemExit) as e:  # noqa: BLE001  one image's trouble is no other's
            return slug, [], [f"{slug}: {type(e).__name__}: {e}"[:400]]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slugs", nargs="*")
    ap.add_argument("--jobs", type=int, default=10)
    ap.add_argument("--part", help="K/N: the K-th of N parts of the images, from 1")
    ap.add_argument("--raw", action="store_true")
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--what", action="store_true")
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
        rows, bad = judge(a.slugs[0], a.slugs[1:])
        print(*("\t".join(r) for r in rows), *bad, sep="\n")
        return 1 if bad else 0
    there = sorted(p.name[:-14] for p in IMAGES.glob("*.manifest.json"))
    if a.what:
        slug, name = a.slugs
        with tempfile.TemporaryDirectory(prefix="btrfs-wrong-", dir="/root") as work:
            store = fl.image_dir("btrfs")
            judge(slug, [fl.unpack_image(store / f, Path(work) / f"{k}") for k, f in enumerate(Answer(slug).files)], name)
        return 0
    slugs = [s for s in there if not a.slugs or any(fnmatch.fnmatch(s, w) for w in a.slugs)]
    if a.part:
        k, n = map(int, a.part.split("/"))
        slugs = slugs[k - 1::n]
    new, bad = {}, []
    with ProcessPoolExecutor(a.jobs) as pool:
        for s, r, b in pool.map(one, slugs):
            new[s] = r
            bad += b
    old = [tuple(r[k] for k in HEAD) for r in csv.DictReader(TABLE.open(encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE)] if TABLE.is_file() else []
    rows = sorted([r for r in old if r[0] in there and r[0] not in new] + [r for x in new.values() for r in x])
    with TABLE.open("w", encoding="utf-8", newline="\n") as f:
        w = csv.writer(f, delimiter="\t", quoting=csv.QUOTE_NONE, escapechar=None, quotechar=None, lineterminator="\n")
        w.writerows([HEAD, *rows])
    print(*bad, sep="\n", end="\n" if bad else "")
    cases = {(r[0], r[1]) for x in new.values() for r in x}
    proven = {(r[0], r[1]) for x in new.values() for r in x if r[3] in PROVEN}
    print(f"{len(slugs)} image(s), {len(cases)} case(s): {len(proven)} proven, {len(bad)} problem(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
