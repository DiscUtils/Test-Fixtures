#!/usr/bin/env python3
"""What readers with one mistake return from the image of a broken form (SI-117). The right reader (xfs_checks.py) reads the image and the sound
volume, which the undo file of break-edit.py gives back; then wrong readers read the image, each against what it reads from the sound volume.

Usage (repository root, WSL as root): prove-break.py SLUG --undo FILE | --store .corpus-work/xfs/tries/SLUG/store [--out JSON]      try-design.py runs it
Prints `proof <slug>: <reader>: <kind>: [<check>] <what it returns>`. The readers, the first that goes wrong gives the proof:
  check       without the one check that refused
  structure   without all checks of that structure (the names with the same first word)
  none        without any check: the right reader with every check off, or trusting-reader.py, which takes sizes from the superblock's shifts or sizes
  without the hash tables, by ..., from leaf to leaf
              a reader with no checks that reads another way, each of them normal: it opens what a folder lists; folder blocks up to the folder's size; extent trees by keys, by the level that each block names, or
              from leaf to leaf. (The right reader looks each listed name up in the hash table, as Linux does.)
  a link by its block     without any check, and takes as many bytes of a link's target as its block says, not its size
  by the inode tree, type from the entry, unwritten is zeros
              the same reader, which looks an inode up in the inode tree of its group, takes a file's type from the folder's entry, or takes an unwritten block of a folder for zeros
  strict about types, strict about features, feature words of any version
              the same reader, which refuses an entry's type or a feature bit that it does not know, or looks at version 5's feature words on version 4
  the record's own
              no check, and the one mistake that the record describes and none of the others has (RECORDS)
  log ...     of a log with changes: one that does not read it, stops at the damage, or leaves out the damaged part and applies the rest
Kinds:
  other data    the reader returns something else than from the sound volume, with no error there: the image is proven
  zeros         the same, and what it returns is zeros where the volume has data
  loop, crash   the reader does not come to an end in ten times what the sound volume takes, or stops at a sum that has no result (a division by zero)
  overrun       a count or place on the disk leads the reader past the end of its block or of its log item. A fork is no such end: behind it the
                reader finds the inodes that follow, and shows what it makes of them
  gate          a later check refuses, or every wrong object is an error, for every reader: the harm is not shown
  no harm       every reader returns the sound volume
  undetected    no check of the right reader refuses, as in Linux, and it returns something else than the sound volume, or does not find what it lists
  ways differ   the same, and another normal way to read returns the sound volume or something else again: Linux's answer is a choice
  unseen        the right reader refuses nothing and returns the sound volume, and so do the others
The JSON has each reader's own kind and text in `readers`, with what is other in `keys`, and in `counts` whether the inodes in use, the free blocks or the unlinked files that the
groups' trees give differ: only a checker or a writer meets those. Exit 1 when the sound volume itself does not read."""
import argparse
import hashlib
import importlib.util
import json
import os
import re
import shutil
import signal
import struct
import subprocess
import sys
import time
import types
from pathlib import Path

os.environ.setdefault("CORPUS_FS", "xfs")
ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools" / "corpus" / "common"))
import memlimit  # noqa: E402,F401
import fixturelib as fl  # noqa: E402
import tally as tl  # noqa: E402
WORK = Path("/root/xfs-wrong")
SHOWN = ("type", "content", "size", "target", "xattrs", "rdev", "mode", "uid", "gid", "nlink", "projid", "flags", "mtime", "atime", "ctime", "btime")


def readers():
    s = importlib.util.spec_from_file_location("wrong_readers", Path(__file__).with_name("wrong-readers.py"))
    w = importlib.util.module_from_spec(s)
    s.loader.exec_module(w)
    w.LOG_READERS["open"] = ("reads on behind the end of an inode, into those that follow", [   # its text lies in both files
        ("        raw = self.buf[off:off + size]\n", "        raw = OPEN(self, off, size) if OPEN else self.buf[off:off + size]\n"),
        ("            if n * 16 > size:\n", "            if n * 16 > size and not OPEN:\n"), ("            if len(raw) < 4:\n", "            if len(raw) < 4 and not OPEN:\n"),
        ("                if pos + 3 + n + v > len(raw):\n", "                if pos + 3 + n + v > len(raw) and not OPEN:\n"), ("            if pos + w > len(raw):\n", "            if pos + w > len(raw) and not OPEN:\n"),
        ("            raw = i.buf[off:off + room]\n", "            raw = OPEN(i, off, room) if OPEN else i.buf[off:off + room]\n"),
        ('                raise IndexError("index out of range")\n            return bytes(i.buf[', '                if not OPEN:\n                    raise IndexError("index out of range")\n                return OPEN(i, i.core, size)[:size], "local", 0, 0\n            return bytes(i.buf[')])
    for key, (what, patches) in RECORDS.items():
        w.LOG_READERS["own-" + key] = (what, w.LOG_READERS["open"][1] + patches)
    return w


RECORDS = {   # mistakes that a record names for its break (element 0, or with the element's number)
    "LOG-151": ("begins a transaction again at a second start", []),   # as xfs_disk.py does; see control()
    "DIR-041": ("reads a folder in its inode up to its size, not to its count", [("        for _ in range(count):\n            n, off = raw[pos], be(raw, pos + 1, 2)\n", "        while pos < inode.f[\"size\"]:\n            n, off = raw[pos], be(raw, pos + 1, 2)\n")]),
    "ATTR-010-1": ("goes through the attributes in the inode up to the list's size, not by their count", [("            for _ in range(raw[2]):\n", "            while pos + 3 <= min(a['totsize'], len(raw)):\n")]),
    "INODE-032": ("keeps the link count in 32 bits with a sign", [('"nlink": i.nlink,', '"nlink": i.nlink - (i.nlink >> 31 << 32),')]),
    "SB-015": ("takes the superblock's count of blocks for the end of the volume", [
        ("        self.f.seek(off)\n        return self.f.read(n)\n", "        n = n if off == 0 else max(0, min(n, self.told() - off))\n        self.f.seek(off)\n        return self.f.read(n)\n\n    def told(self):\n        self.f.seek(4)\n        size, blocks = struct.unpack(\">IQ\", self.f.read(12))\n        return size * blocks\n")]),
    "INODE-072": ("takes as many extents as the inode counts", [
        ("        need(\"bmap.count\", len(fk.extents) == fk.count, f\"inode {i.ino}: {len(fk.extents)} extents, not {fk.count}\")\n", "        del fk.extents[fk.count:]\n")]),
    "INV-DIR-019": ("goes from leaf to leaf of a folder's hash table by the forward pointers", [
        ("        for db in sorted({(o + k) // per * per for o, _, c, _ in fk.extents for k in range(0, c) if o + k < leaf_at}):\n            got", """        if form == "node":
            blk, steps, at = leaf_at, 0, 56 if self.v5 else 12
            while True:
                kind, buf = self.folder_block(i, fk, blk, ("node", "leafn"))
                if kind != "node":
                    break
                blk = be(buf, (64 if self.v5 else 16) + 4, 4)
            while True:
                steps += 1
                if steps > 10000:
                    raise Bad(f"folder {i.ino}: a chain of leaves without an end")
                for k in range(be(buf, at, 2)):
                    where = be(buf, (64 if self.v5 else 16) + 8 * k + 4, 4) * 8
                    if where:
                        b, p = self.folder_block(i, fk, where // self.dirblk * per, ("data",))[1], where % self.dirblk
                        if bytes(b[p + 9:p + 9 + b[p + 8]]) not in (b".", b".."):
                            out["entries"].append((bytes(b[p + 9:p + 9 + b[p + 8]]), be(b, p, 8), None, where))
                blk = be(buf, 0, 4)
                if not blk:
                    return out
                kind, buf = self.folder_block(i, fk, blk, ("leafn",))
        for db in sorted({(o + k) // per * per for o, _, c, _ in fk.extents for k in range(0, c) if o + k < leaf_at}):
            got""")]),
}


def control(key, disks, m, work):
    """The volume that the record's reader is compared with, where it is not the one before all edits: LOG-151 adds sound changes to the log, and then breaks them."""
    if key != "LOG-151":
        return None
    path = str(work / "control.dd")
    subprocess.run(["cp", "--sparse=always", disks[0], path], check=True)
    v = m.Volume(*disks)
    log = m.Log(v)
    bno = log.active[-1]["bno"]
    at = v.fsb(v.sb["logstart"]) + 512 * (bno + 1) + 225
    with open(path, "r+b") as f:
        f.seek(at)
        if f.read(1) != b"\x01":
            raise SystemExit(f"prove-break: no second start at {at}")
        f.seek(at)
        f.write(b"\0")
        f.seek(at - 225 - 512 + 32)
        f.write(bytes(4))   # h_crc: 0 is no checksum, which a reader of both versions passes
    return (path, *disks[1:])


class Behind(bytes):
    """A fork as a reader without a check of its bounds has it: its length is the fork's, and what is read past it is what follows on the disk."""

    def __len__(self):
        return self.told


def behind(i, off, size):
    at = i.vol.ino_offset(i.ino) + off
    b = Behind(i.vol.disk.read(at, min(1 << 16, i.vol.disk.size - at)))
    b.told = max(0, size)
    return b


class Endless(BaseException):
    """Not an Exception: the reader's own handlers do not take it for a bad object."""


def ended(*_):
    raise Endless


LIMIT, NO_END = [600], "a loop: no end after ten times what the sound volume takes"   # judge() sets the first from the sound volume


def look(w, m, disks, skip=()):
    """(tree or None, the names of the checks that refused in order, the refusal of the mount)."""
    data = Path(disks[0] + ".look")
    subprocess.run(["cp", "--sparse=always", disks[0], str(data)], check=True)
    d, v = (str(data), *disks[1:]), None
    signal.signal(signal.SIGALRM, ended)
    signal.alarm(LIMIT[0])
    m.OPEN = behind if isinstance(skip, Every) and not skip.first else None
    try:
        dirty = False
        try:
            dirty = m.Log(m.Volume(*d)).state == "dirty"
        except Exception:  # noqa: BLE001: the superblock is the broken part
            pass
        try:
            v = m.recovered(*d, skip=skip) if dirty else m.Right(*d, skip=skip)
            tree = w.tree(m, v, v.sb["rootino"])
            return tree, list(dict.fromkeys(v.fired)), None
        except m.Bad as e:
            return None, [getattr(e, "name", "") or "unnamed"], str(e)
        except (OSError, *FAULTS) as e:
            return None, ["fault"], f"{type(e).__name__}: {e}"
        except (Endless, SystemExit):
            return None, ["endless"], NO_END
    finally:
        signal.alarm(0)
        m.OPEN = None
        data.unlink()


FAULTS = (struct.error, IndexError, KeyError, TypeError, ValueError, ArithmeticError, UnboundLocalError, RecursionError, MemoryError)


def name(p):
    return p.decode("utf-8", "backslashreplace") or "/"


def told(sound, seen, p):
    a, b = sound.get(p), seen.get(p)
    if b is None:
        return f"{name(p)} is missing"
    if a is None:
        return f"{name(p)} appears, which the volume does not have"
    keys = [k for k in SHOWN if a.get(k) != b.get(k)]
    if not keys:
        return f"{name(p)} differs"
    k = keys[0]
    if k == "content":
        other = next((q for q, o in sound.items() if o.get("content") == b.get("content") and q != p and o.get("size")), None)
        return f"{name(p)} has the bytes of {name(other)}" if other else f"{name(p)} has other bytes" + (f" and {b['size']} for {a['size']} bytes in size" if "size" in keys else "")
    if k == "xattrs":
        x, y = a.get(k) or {}, b.get(k) or {}
        lost, new = [n for n in x if n not in y], [n for n in y if n not in x]
        w = f"lacks the attribute {name(lost[0])}" if lost else f"has an attribute {name(new[0])[:40]} that is not its own" if new else "has another value of an attribute"
        return f"{name(p)} {w}" + (f" ({len(lost or new)} in all)" if len(lost or new) > 1 else "")
    more = [x for x in keys[1:] if x in ("content", "target", "xattrs")]
    return f"{name(p)} has the {k} {str(b.get(k))[:40]!r} for {str(a.get(k))[:40]!r}" + (f", and the {more[0]} {str(b.get(more[0]))[-24:]!r} for {str(a.get(more[0]))[-24:]!r}" if more else "")


OWN = re.compile(r"NoneType|KeyError|list index|tuple index|local variable|subscript|must be")   # Python's own: no reader in another language stops there
BEYOND = re.compile(r"unpack|requires a|index out|out of range")   # foreign memory in C, an exception that nobody expects elsewhere
FAULT = re.compile(r"unpack|requires a|index out|out of range|subscript|NoneType|too large|negative|not supported|local variable|must be|KeyError|codec|Error:|more than 64 MiB")


def harm(text):
    """What an error of one object is: a reading without an end, a fault of the reader, or an error that it gives."""
    return "loop" if re.search("a loop|without an end|of no length", text) else "gate" if OWN.search(text) or not FAULT.search(text) else "overrun" if BEYOND.search(text) else "crash"


def differ(sound, seen):
    """(the paths with something else and no error, those with an error or missing below one)."""
    bad = [p for p in seen if "error" in seen[p] and "error" not in sound.get(p, {})]
    under = lambda p: any(p == q or p.startswith(q + b"/") for q in bad)  # noqa: E731
    wrong = [p for p in sorted({*sound, *seen}) if sound.get(p) != seen.get(p)]
    return [p for p in wrong if not under(p)], [p for p in wrong if under(p)]


class Every(frozenset):
    """The names of all checks, or of those of one structure. `ways`: other ways to read, which are no checks: way.hash, without the hash
    tables; way.link, a link's bytes as its block counts them."""
    first, ways = "", ()

    def __contains__(self, name):
        return name in self.ways if name.startswith("way.") else name.split(".")[0] == self.first if self.first else True


def of(structure):
    s = Every()
    s.first = structure
    return s


NAMELESS = ("unnamed", "fault", "endless", "")
STRATEGIES = {"none, sizes by shifts": {}, "none, sizes by numbers": {"by": "sizes"}, "by the folder's size": {"folders": "size"}, "dots by their place": {"folders": "place"}, "by the tree's keys": {"maps": "keys"},
              "from leaf to leaf": {"maps": "siblings"}, "by the level in each block": {"maps": "levels"}, "by the inode tree": {"inodes": "tree"}, "type from the entry": {"types": "entries"},
              "strict about types": {"types": "strict"}, "strict about features": {"features": "strict"}, "feature words of any version": {"features": "any version"},
              "unwritten is zeros": {"unwritten": "zeros"}}


def timed(what):
    signal.signal(signal.SIGALRM, ended)
    signal.alarm(LIMIT[0])
    try:
        return what()
    except (Endless, SystemExit):
        return {b"": {"error": NO_END}}
    finally:
        signal.alarm(0)


def trusting():
    s = importlib.util.spec_from_file_location("trusting_reader", Path(__file__).with_name("trusting-reader.py"))
    t = importlib.util.module_from_spec(s)
    s.loader.exec_module(t)
    return t


def plain(t, path, by="logs", **way):
    """trusting-reader.py's tree in this script's form."""
    def read():
        r = t.Reader(path, by)
        for k, x in way.items():
            setattr(r, k, x)
        return {p: {"error": o[0][7:]} if o[0].startswith("error") else {"type": {"link": "symlink"}.get(o[0], o[0]), "size": (o[1:2] or (None,))[0], "content": (o[2:3] or (None,))[0]} for p, o in r.tree().items()}
    try:
        return timed(read)
    except FAULTS as e:   # a ValueError is the reader's own word: a place outside the disk, a feature that it does not know
        return {b"": {"error": str(e) if type(e) is ValueError else f"{type(e).__name__}: {e}"}}


def keys(base, seen):
    """What is other in the paths that differ without an error: size, content, target ...; `path` for one that is missing or new."""
    return sorted({k for p in differ(base, seen)[0] for k in (["path"] if p not in base or p not in seen else [k for k in SHOWN if base[p].get(k) != seen[p].get(k)])})


def compare(base, seen):
    """(kind, text, paths) of what a wrong reader returns."""
    if base.get(b"", {}).get("error"):
        return "no base", "", 0
    wrong, bad = differ(base, seen)
    if wrong:
        # what another file's data or a wrong name is comes before times and counters
        whole = {o.get("content") for o in base.values() if o.get("size") and o.get("content")}
        wrong.sort(key=lambda p: -1 if p in seen and seen[p].get("content") in whole and seen[p]["content"] != base.get(p, {}).get("content") else next((i for i, k in enumerate(SHOWN) if base.get(p, {}).get(k) != seen.get(p, {}).get(k)), 99))
        same = lambda p: seen[p]["content"] in (hashlib.sha256(bytes(seen[p]["size"])).hexdigest(), hashlib.sha256(bytes(seen[p]["size"])).hexdigest()[:16])  # noqa: E731
        zeros = [p for p in wrong if seen.get(p, {}).get("size") and seen[p]["size"] < 1 << 26 and seen[p].get("content") and seen[p]["content"] != base.get(p, {}).get("content") and same(p)]
        only = zeros or wrong
        return "zeros" if zeros else "other data", "; ".join(told(base, seen, p) for p in only[:2]), len(wrong), keys(base, seen)
    if bad:
        text = lambda p: seen.get(p, {}).get("error", "missing")  # noqa: E731
        bad.sort(key=lambda p: ("loop", "crash", "overrun", "gate").index(harm(text(p))))
        return harm(text(bad[0])), f"{name(bad[0])}: {text(bad[0])}", len(bad)
    return "no harm", "", 0


def replayed(w, m, t, disks, way):
    """The tree of a reader of a dirty log: `none` does not read it, `stops` ends at the first damaged part, `skips` leaves out the damaged items."""
    data = Path(disks[0] + ".way")
    subprocess.run(["cp", "--sparse=always", disks[0], str(data)], check=True)
    d, every, strict, plain_log = (str(data), *disks[1:]), Every(), frozenset(), m.Log
    odd = []

    class Halt(Exception):
        pass

    def strictly(v, f, *a):
        v.skip = strict
        try:
            f(*a)
            return True
        except (m.Bad, *FAULTS):
            odd.append(1)
            if way == "stops":
                raise Halt from None
            return False
        finally:
            v.skip = every

    class Cut(m.Log):
        def __init__(self, v):
            super().__init__(v)
            bad = {r["bno"] for r in self.active if r["crc_kind"] not in ("ok", "other") and not (r["crc_kind"] == "zero" and not v.v5) or r["version"] != (2 if self.v2 else 1)
                   or not 0 < r["len"] <= (r["size"] if self.v2 else 32768) or r["fmt"] != 1 or r["fs_uuid"] != v.sb["uuid"] or any(o["flags"] & ~0x3F or o["clientid"] not in (0x69, 0xAA) for o in self.ops(r)[0])}
            keep = []
            for x in self.transactions:
                whole = not bad & set(x["records"]) and (not x["regions"] or x.get("magic") == 0x5452414E)
                items = []
                for it in x["items"] if whole else ():
                    good = not it.get("short") and it["count"] == len(it["regions"]) and it["type"] != "iunlink" and t.sound(it["regions"], it["count"], v.disk.size)
                    if good:
                        v.skip = strict
                        try:
                            m.Replay.intent(types.SimpleNamespace(v=v), it)
                        except (m.Bad, *FAULTS):
                            good = False
                        v.skip = every
                    items += [it] if good else []
                hurt = not whole or len(items) != len(x["items"]) or sum(len(i["regions"]) for i in x["items"]) + 1 != len(x["regions"]) and bool(x["regions"])
                if hurt:
                    odd.append(1)
                    if way == "stops":
                        break
                if items or not hurt:
                    keep.append({**x, "items": items, "regions": x["regions"] if not hurt else []})
            self.transactions = keep

    class Lenient(m.Replay):
        def buffer(self, it):
            strictly(self.v, super().buffer, it)

        def inode(self, it):
            strictly(self.v, super().inode, it)

        def create(self, it, cancel):
            strictly(self.v, super().create, it, cancel)

        def finish(self, v):
            for it in self.pending:
                self.pending = [it]
                try:
                    if not strictly(v, super().finish, v):
                        v.maps, v.sets = {k: x for k, x in v.maps.items()}, dict(v.sets)
                except Halt:
                    return

    def read():
        v = m.Right(*d, recovery=True, skip=every, mount=False)
        r = None
        if way != "none":
            v.disk.f.close()
            v.disk.f = open(d[0], "r+b")
            m.Log = Cut
            try:
                r = Lenient.__new__(Lenient)
                r.pending = []
                r.__init__(v)
            except Halt:
                r.pending = []
            finally:
                m.Log = plain_log
            v.disk.f.close()
        out = m.Recovered(*d, skip=every)
        if r:
            r.finish(out)
            out.inodes = {}
        return w.tree(m, out, out.sb["rootino"])
    try:
        return timed(read), bool(odd)
    except (m.Bad, OSError, *FAULTS) as e:
        return {b"": {"error": f"{type(e).__name__}: {e}"}}, bool(odd)
    finally:
        m.Log = plain_log
        data.unlink()


def stored(slug, store, work):
    """wrong-readers.py's disks_of for the image that a try left in a folder."""
    build, disks = json.loads((store / f"{slug}.build.json").read_text(encoding="utf-8")), {}
    for n in range(8):
        if fl.is_kept(store / f"{slug}-img{n}.vhdx"):
            disks["data" if n == 0 else tl.sibling_role("xfs", build, n)] = str(work / f"{n}.dd")
            fl.unpack_image(store / f"{slug}-img{n}.vhdx", work / f"{n}.dd")
    return disks["data"], disks.get("log"), disks.get("realtime")


def judge(slug, undo, store=None):
    w, t, work = readers(), trusting(), WORK / f"p-{slug}"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    try:
        disks = stored(slug, store, work) if store else w.disks_of(slug, work, fl, tl)
        sound = (str(work / "sound.dd"), *disks[1:])
        subprocess.run(["cp", "--sparse=always", disks[0], sound[0]], check=True)
        with open(sound[0], "r+b") as f:
            for at, old, *other in json.loads(Path(undo).read_text(encoding="utf-8")):
                if other:   # on the realtime device
                    if sound[2] == disks[2]:
                        sound = (*sound[:2], shutil.copy(disks[2], work / "sound-rt.dd").__str__())
                    with open(sound[2], "r+b") as g:
                        g.seek(at)
                        g.write(bytes.fromhex(old))
                    continue
                f.seek(at)
                f.write(bytes.fromhex(old))
        m = w.module("open")
        m.OPEN = None
        since = time.time()
        base, fired, why = look(w, m, sound)
        LIMIT[0] = int(max(10, 10 * (time.time() - since)))
        if base is None or any("error" in o for o in base.values()):
            return {"kind": "base fails", "check": fired, "text": why or next(o["error"] for o in base.values() if "error" in o)}
        first, fired, why = look(w, m, disks)
        out, got = {"check": fired[:1], "refusal": why}, {}

        def right(skip):
            seen, more, why = look(w, m, disks, skip=skip)
            if seen is None:
                return "loop" if more[0] == "endless" else harm(why) if more[0] == "fault" else "gate", f"[{more[0]}] {why}" if more[0] not in NAMELESS else why, len(base)
            return against(base, first, seen)

        def against(sound, linux, seen):
            """Where Linux notices nothing, a reader that returns what Linux does is not wrong."""
            if "Linux's way" not in got:
                return compare(sound, seen)
            r = compare(sound, seen)
            if compare(linux, seen)[0] == "no harm" or r[0] == "no harm" and compare(sound, linux)[0] == "no harm":   # the second: this reader does not show what Linux has wrong
                return "as Linux", "", 0
            return ("sound", "returns the sound volume, which Linux does not", 0) if r[0] == "no harm" else r
        if fired:
            known = fired[0] not in NAMELESS
            if known:
                got["check"] = right(frozenset(fired[:1]))
                if got["check"][0] == "gate":
                    got["structure"] = right(of(fired[0].split(".")[0]))
        elif first != base:
            wrong, bad = differ(base, first)
            text = "; ".join([told(base, first, p) for p in wrong[:2]] + [f"{name(p)}: {first.get(p, {}).get('error', 'missing')}" for p in bad[:1]])
            got["Linux's way"] = ("undetected", text, len(wrong) + len(bad), keys(base, first))
        got["none"] = right(Every())
        unhashed = Every()
        unhashed.ways = ("way.hash",)
        got["without the hash tables"] = right(unhashed)
        by_block = Every()
        by_block.ways = ("way.link",)
        got["a link by its block"] = right(by_block)
        for label, way in STRATEGIES.items():
            a, b = plain(t, sound[0], **way), plain(t, disks[0], **way)
            got[label] = against(a, {p: {"error": o["error"]} if {"lstat", "read", "readdir"} & {x.split(": ")[0] for x in o.get("error", "").split("; ")} else
                                     {"type": o.get("type"), "size": o.get("size") if o.get("type") != "dir" else None, "content": (o.get("content") or "")[:16] or None} for p, o in (first or {}).items()}, b)
        key = slug.split("-inv-", 1)[1].upper()   # RECORDS names a record (its element 0) or one of its other elements
        key = key[:-2] if key.endswith("-0") else key
        if key in RECORDS:
            own = w.module("own-" + key)
            own.OPEN = None
            a, _, why = look(w, own, control(key, disks, m, work) or sound, skip=unhashed)
            if a is None or any("error" in o for o in a.values()):
                raise SystemExit(f"prove-break: the record's reader fails on the sound volume: {why or next(o['error'] for o in a.values() if 'error' in o)}")
            b, more, why = look(w, own, disks, skip=unhashed)
            got["the record's own"] = compare(a, b) if b is not None else ("loop" if more[0] == "endless" else harm(why) if more[0] == "fault" else "gate", why, len(a))
        try:
            dirty = m.Log(m.Volume(*disks)).state == "dirty"
        except (m.Bad, *FAULTS):
            dirty = False
        if dirty:
            trees = {}
            for way in ("none", "stops", "skips"):
                trees[way], odd = replayed(w, m, t, disks, way)
                twin = next((x for x in trees if x != way and trees[x] == trees[way]), None)
                k, text, n, *more = compare(base, trees[way])
                got[f"log {way}"] = (k, f"as {twin}" if twin and k != "no harm" else text, n, *more)
        counts = []
        for path in (sound[0], disks[0]):
            try:
                counts.append(timed(lambda p=path: t.Reader(p, "logs").groups()))
            except FAULTS as e:
                counts.append(f"fails: {type(e).__name__}")
        out["counts"] = "-" if isinstance(counts[0], (str, dict)) else "same" if counts[0] == counts[1] else "endless" if isinstance(counts[1], dict) or counts[1] == "endless" else counts[1] if isinstance(counts[1], str) else \
            ", ".join(n for n, a, b in zip(("inodes in use", "free blocks", "unlinked files"), *counts) if a != b)
        out["readers"] = {k: dict(zip(("kind", "text", "paths", "keys"), x)) for k, x in got.items()}
        proof = min(((k, x) for k, x in got.items() if x[0] in WRONG), key=lambda y: y[1][0] == "overrun", default=None)   # what a user sees comes before what the language does
        if not proof:
            kind = "undetected" if "Linux's way" in got and all(x[0] != "sound" for x in got.values()) else "ways differ" if "Linux's way" in got else "gate" if any(x[0] == "gate" for x in got.values()) else "no harm" if fired else "unseen"
            proof = next(((k, x) for k, x in got.items() if x[0] == {"ways differ": "sound"}.get(kind, kind)), (next(iter(got)), ("", "", 0)))
        else:
            kind = "ways differ" if "Linux's way" in got else proof[1][0]
        return {**out, "kind": kind, "reader": proof[0], "text": proof[1][1], "paths": proof[1][2]}
    finally:
        shutil.rmtree(work, ignore_errors=True)


WRONG = ("other data", "zeros", "loop", "crash", "overrun")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slug")
    ap.add_argument("--undo")
    ap.add_argument("--store", type=Path, help="the folder where a try left the image and undo.json")
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    r = judge(a.slug, a.undo or a.store / "undo.json", a.store)
    d = json.loads((ROOT / "catalog" / "xfs" / "designs" / f"{a.slug}.json").read_text(encoding="utf-8"))
    r["key"] = hashlib.sha256(json.dumps([d["configuration"], d["steps"]], sort_keys=True).encode()).hexdigest()[:8]   # break-table.py: the edit and the base that were tried
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps(r, indent=1), encoding="utf-8")
    print(f"proof {a.slug}: {r.get('reader', '-')}: {r['kind']}: [{', '.join(r['check'])}] {r['text'] or ''}")
    return 1 if r["kind"] == "base fails" else 0


if __name__ == "__main__":
    sys.exit(main())
