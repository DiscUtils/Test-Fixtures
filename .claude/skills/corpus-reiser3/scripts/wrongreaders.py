#!/usr/bin/env python3
"""Whether each image catches the mistakes that its cases are about: reiserread.py passes the image's answer, and the same reader with the mistake of the case (`w ==` in its code) fails every
right answer.

    wrongreaders.py [SLUG|PATTERN* ...] [--jobs N]    the stored images; their rows in catalog/reiser3/proof-kinds.tsv are written anew
    wrongreaders.py --what SLUG AREA-NNN              every difference that the mistake makes on the image

The answer is the listing with the manifest's `expect` block, and the test is the code of docs/using-the-sets.md, with every right and lenient answer of a case. The kinds in proof-kinds.tsv
(image, case, mistake, kind, shows), from which expect.py takes `proven`:
  other data      the reader gives something that no right answer has, at the case's own objects
  too strict      it refuses the volume, which has to open
  does not end    it goes round for ever, or crashes
  nothing differs it passes, or fails only at objects of other cases
In WSL as root, from the repository root, CORPUS_IMAGE_STORE set. Exit 1 when the right reader fails an answer, or a case has no mistake that is caught. Python 3.10+."""
import argparse
import csv
import datetime
import fnmatch
import hashlib
import json
import re
import signal
import stat
import struct
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path[:0] = [str(HERE), str(REPO / "tools" / "corpus" / "common")]
import fixturelib as fl  # noqa: E402  (it sets the memory limit)
import reiserread as rr  # noqa: E402

CATALOG, IMAGES = REPO / "catalog" / "reiser3", REPO / "images" / "reiser3"
TABLE, HEAD = CATALOG / "proof-kinds.tsv", ("image", "case", "mistake", "kind", "shows")
PROVEN = ("other data", "too strict")
SECONDS = 400                                                  # what one reading may take
TYPES = {"char": "chardev", "block": "blockdev"}
FLAGS = {0x10: "immutable", 0x20: "append", 0x40: "nodump", 0x80: "noatime", 0x8: "sync", 0x1: "secrm", 0x2: "unrm", 0x4: "compr", 0x8000: "notail"}
guide = {}
exec(compile(re.search(r"^```python\n(.*?)^```", (REPO / "docs" / "using-the-sets.md").read_text(encoding="utf-8"), re.M | re.S)[1], "using-the-sets.md", "exec"), guide)


def iso(t):
    d = datetime.datetime(1970, 1, 1) + datetime.timedelta(seconds=t)
    return d.strftime("%Y-%m-%dT%H:%M:%S.000000000Z") if d.year >= 1000 else str(t)


class Blocks:
    """The bytes of a file at any place, from its extents, in the order in which the reader lays them down."""

    def __init__(self, vol, obj):
        self.vol, self.ext = vol, vol.extents(obj)
        self.size = vol.length(obj, self.ext)
        self.at, self.sorted = {}, all(a[0] + a[1] <= b[0] for a, b in zip(self.ext, self.ext[1:]))
        self.starts = [e[0] for e in self.ext]

    def get(self, o, k):
        import bisect
        k = min(k, 1 << 20)
        out = bytearray(k)
        mine = self.ext[max(bisect.bisect_right(self.starts, o) - 1, 0):bisect.bisect_left(self.starts, o + k)] if self.sorted else self.ext
        for at, n, x in mine:
            if at < o + k and at + n > o:
                b = (x if isinstance(x, bytes) else self.vol.block(x))[:n]
                lo, hi = max(at, o), min(at + len(b), o + k)
                if lo < hi:
                    out[lo - o:hi - o] = b[lo - at:hi - at]
        return bytes(out)


class Answer:
    def __init__(self, slug):
        self.manifest = json.loads((IMAGES / f"{slug}.manifest.json").read_text(encoding="utf-8"))
        self.expect = self.manifest["expect"]
        v = IMAGES / f"{slug}.view.jsonl"
        self.listing = [json.loads(x) for x in v.read_text(encoding="utf-8").splitlines()] if v.is_file() else []
        self.content, self.raw = {}, {}
        for x in self.listing[1:]:
            self.content.setdefault((x["path"], x.get("name_raw")), x.get("content"))
            if x.get("target_raw"):
                self.raw[x["path"]] = 1
        for c in self.expect.get("right", []) + [y for e in self.expect["cases"] for y in [*e.get("lenient", []), *(z for w in e.get("also", []) for z in w)]]:
            value = c.get("line", {}).get("content") if "line" in c else c.get("value") if c.get("field") == "content" else None
            if value:
                self.content[c["path"], None] = value

    def told_acl(self, v):
        """An ACL as Linux hands it to programs."""
        return struct.pack("<I", 2) + b"".join(struct.pack("<HHI", t, p, rr.M32 if i is None else i) for t, p, i in v)

    def lines(self, v):
        s = v.s
        label = s["label"] if isinstance(s["label"], bytes) else (s["label"] or "").encode()
        u = s["uuid"] and "-".join((s["uuid"][:8], s["uuid"][8:12], s["uuid"][12:16], s["uuid"][16:20], s["uuid"][20:]))
        head = {"volume": {"format": "reiser3", "label": label.decode("utf-8", "replace") or None, "uuid": u, "reiser3:format": "3.6" if s["new"] else "3.5"}}
        if self.listing and "label_raw" in self.listing[0].get("volume", {}):
            head["volume"]["label_raw"] = label.hex()
        out, seen = [head], {}
        keep = {}
        real = v.signature
        v.signature = lambda obj, sha=False: (keep.__setitem__("b", Blocks(v, obj)) or keep["b"].size, None)
        flags = {x["path"] for x in self.listing[1:] if "reiser3:flags" in x}
        for x in v.walk():
            if str(x.get("error") or "").startswith("listing: "):
                path = x["path"].decode("utf-8", "replace")
                line = next((y for y in reversed(out[1:]) if y["path"] == path), None)
                if line is not None:
                    line["errors"] = {"readdir": "EIO"}
                    continue
            raw = x["path"]
            path = raw.decode("utf-8", "replace")
            line = {"path": path, "type": TYPES.get(x["type"], x["type"])}
            last = raw.rsplit(b"/", 1)[1]
            try:
                last.decode("utf-8")
            except UnicodeDecodeError:
                line["name_raw"] = last.hex()
            if "mode" not in x:
                line["errors"] = {"lstat": "EIO"}
                line["type"] = line["type"] or "other"
                out.append(line)
                continue
            fmt = {"file": stat.S_IFREG, "dir": stat.S_IFDIR, "symlink": stat.S_IFLNK, "char": stat.S_IFCHR, "block": stat.S_IFBLK, "fifo": stat.S_IFIFO, "socket": stat.S_IFSOCK}.get(x["type"])
            whole = (fmt or 0) | x["mode"]
            line.update(size=x["size"], mode_octal="0%o" % whole, owner={"uid": x["uid"], "gid": x["gid"]}, nlink=x["nlink"], object=x["key"][1], atime=iso(x["times"][0]), mtime=iso(x["times"][1]), ctime=iso(x["times"][2]), target=None, content=None)
            if fmt is None:
                line.pop("mode_octal")
            if path in flags and x["type"] in ("file", "dir"):
                line["reiser3:flags"] = sorted(n for b, n in FLAGS.items() if (x["attributes"] or 0) & b)
            if "rdev" in x:
                line["reiser3:rdev"] = list(x["rdev"])
            error = x.get("error")
            if x["type"] == "symlink":
                if x.get("target") is not None:
                    t = x["target"]
                    line["target"] = t.decode("utf-8", "replace")
                    if path in self.raw:
                        line["target_raw"] = t.hex()
            if x["type"] == "file" and not error:
                b = keep["b"]
                want = self.content.get((path, line.get("name_raw")), self.content.get((path, None))) or {}
                holes = [*(want.get("holes") or []), *([r["offset"], r["length"]] for r in want.get("ranges") or [] if r["kind"] == "undefined")]
                try:
                    if b.size > 1 << 36 and b.size > 2 * sum(r["length"] for r in want.get("ranges") or []):
                        line["content"] = {"sha256": "another length"}
                    elif any(any(b.get(o + d, min(1 << 20, n - d))) for o, n in want.get("holes") or [] if n < 1 << 26 for d in range(0, n, 1 << 20)):
                        line["content"] = {"sha256": "data in a hole"}
                    else:
                        line["content"] = {"sha256": guide["content_sha256"](b.get, b.size, {"holes": [[o, n] for o, n in holes if o < b.size]})}
                except rr.Bad as e:
                    error = str(e)
            xa, bad = {}, {}
            for n, val in (x.get("xattrs") or {}).items():
                n = n.decode("utf-8", "replace") if isinstance(n, bytes) else n
                if isinstance(val, Exception):
                    bad["listxattr" if n == "*" else f"getxattr:{n}"] = "EIO"
                    if n != "*":
                        xa[n] = None
                    continue
                val = self.told_acl(val) if isinstance(val, list) else val
                xa[n] = {"bytes": len(val), "sha256": hashlib.sha256(val).hexdigest()}
            line["xattrs"] = xa or None
            if error:
                bad["read"] = "EIO"
                line.pop("content")
            if bad:
                line["errors"] = bad
            out.append(line)
            seen[path] = 1
        v.signature = real
        return out

    def told(self):
        out = self.listing[:1]
        for x in self.listing[1:]:
            y = dict(x, xattrs=x.get("xattrs") or None)
            if x["type"] not in ("file", "dir"):
                y.pop("reiser3:flags", None)
            elif y.get("reiser3:flags") is not None:
                y["reiser3:flags"] = sorted(set(y["reiser3:flags"]) & set(FLAGS.values()))
            out.append(y)
        return out

    def wrong(self, mine):
        listing = self.told()
        out = guide["check"](self.expect, listing, mine)
        if mine and not out:                                   # values where the listing has none
            volume = {**listing[0]["volume"], **{x["field"]: x["value"] for x in self.expect.get("right", []) if x["path"] == "volume"}}
            for k in ("uuid", "label"):
                if volume.get(k, 0) is None and mine[0]["volume"][k]:
                    out.append(([], "volume", f"{k} {mine[0]['volume'][k]!r} for None"))
            sound = {x["path"]: x for x in listing[1:] if not guide["fails"](x)}
            for x in mine[1:]:
                r = sound.get(x["path"])
                if r and r["xattrs"] is None and x.get("xattrs"):
                    out.append((guide["owners"](self.expect["cases"], x["path"]), x["path"], f"xattrs {sorted(x['xattrs'])} for None"))
                if r and r.get("reiser3:flags") is None and x.get("reiser3:flags"):
                    out.append((guide["owners"](self.expect["cases"], x["path"]), x["path"], f"flags {x['reiser3:flags']}, and there are none"))
                if r and r.get("reiser3:rdev") is None and x.get("reiser3:rdev"):
                    out.append((guide["owners"](self.expect["cases"], x["path"]), x["path"], f"device number {x['reiser3:rdev']}, and there is none"))
        return out


class Late(Exception):
    """A reading that took too long."""


def late(*_):
    raise Late


def reading(answer, imgs, name=None):
    """(state, lines or text): `read`, `refused`, `crash` or `loop`."""
    signal.signal(signal.SIGALRM, late)
    signal.alarm(SECONDS)
    try:
        v = rr.Vol([str(p) for p in imgs], True, name).open()
        return "read", answer.lines(v)
    except (rr.Hang, Late) as e:
        return "loop", f"goes round for ever: {e}"
    except (rr.Refused, rr.Bad) as e:
        return "refused", str(e)
    except Exception as e:  # noqa: BLE001
        if name is None:
            raise
        return "crash", f"{type(e).__name__}: {e}"[:160]
    finally:
        signal.alarm(0)


def printed(text):
    text = "".join(c if c.isprintable() else f"\\x{ord(c):02x}" for c in text)
    return re.sub(r"((?:\\x00){3})(?:\\x00)+", r"\1..", text)[:200]


def judge(slug, imgs, only=None):
    """(rows, problems) of a fixture's images."""
    a, rows, bad = Answer(slug), [], []
    state, right = reading(a, imgs)
    if state in ("crash", "loop"):
        return [], [f"{slug}: the right reader: {right}"]
    for ids, path, what in a.wrong(right if state == "read" else None)[:8]:
        bad.append(f"{slug}: the right reader: {path}: {what}"[:400] + (f" ({right})" if state == "refused" else ""))
    for e in a.expect["cases"]:
        c = e["id"]
        m = only or c.split("-", 2)[2]
        if only and not c.endswith(only):
            continue
        state, got = reading(a, imgs, m)
        if state in ("crash", "loop"):
            rows.append((slug, c, m, "does not end", printed(("crash: " if state == "crash" else "") + got)))
            continue
        wrong = a.wrong(got if state == "read" else None)
        own = [(p, w) for ids, p, w in wrong if c in ids or "volume" in e or p == "volume" or any(x == p or x.startswith(p.rstrip("/") + "/") or p.startswith(x + "/") for x in e.get("paths", []))]
        if only:
            print(*(f"{p}: {w}" for p, w in own), sep="\n")
        if not own:
            rows.append((slug, c, m, "nothing differs", printed(f"elsewhere {wrong[0][1]}: {wrong[0][2]}" if wrong else "refused, and that is right" if state == "refused" else "")))
            bad.append(f"{slug}: {c}: its wrong reader passes" + (f" (it fails at {wrong[0][1]}: {wrong[0][2]})" if wrong else " (it refuses)" if state == "refused" else ""))
            continue
        rows.append((slug, c, m, "too strict" if state == "refused" else "other data", printed(got if state == "refused" else f"{own[0][0]}: {own[0][1]}")))
    return rows, bad


def unpacked(slug, work):
    return [fl.unpack_image(fl.image_dir("reiser3") / i["file"], Path(work) / f"{k}.img") for k, i in enumerate(Answer(slug).manifest["images"]) if not i.get("missing")]


def one(slug):
    with tempfile.TemporaryDirectory(prefix="wrong-", dir="/opt/corpus/work-reiser3") as work:
        try:
            return slug, *judge(slug, unpacked(slug, work))
        except (Exception, SystemExit) as e:  # noqa: BLE001  one image's trouble is no other's
            import traceback
            return slug, [], [f"{slug}: {type(e).__name__}: {e} {traceback.format_exc().splitlines()[-3:]}"[:500]]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slugs", nargs="*")
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--what", action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    if a.what:
        with tempfile.TemporaryDirectory(prefix="wrong-", dir="/opt/corpus/work-reiser3") as work:
            judge(a.slugs[0], unpacked(a.slugs[0], work), a.slugs[1])
        return 0
    there = sorted(p.name[:-14] for p in IMAGES.glob("*.manifest.json"))
    slugs = [s for s in there if not a.slugs or any(fnmatch.fnmatch(s, w) for w in a.slugs)]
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
    kinds = {}
    for x in new.values():
        for r in x:
            kinds[r[3]] = kinds.get(r[3], 0) + 1
    print(f"{len(slugs)} image(s): " + ", ".join(f"{n} {k}" for k, n in sorted(kinds.items())) + f"; {len(bad)} problem(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
