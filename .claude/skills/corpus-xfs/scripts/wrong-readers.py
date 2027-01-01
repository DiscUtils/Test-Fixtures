#!/usr/bin/env python3
"""Prove the `shows` lines of XFS designs: read the finished image with one deliberate mistake, and see whether the case's folder comes out wrong.

Usage (from the repository root, on Windows or in WSL as root):
  python .claude/skills/corpus-xfs/scripts/wrong-readers.py SLUG...        the readers that the designs' lines name
  python .claude/skills/corpus-xfs/scripts/wrong-readers.py --all SLUG...  every reader on every case, to choose from
  python .claude/skills/corpus-xfs/scripts/wrong-readers.py --list         the readers
A reader named `log-...` replays the log as xfs_checks.py does, with one mistake, and is compared with the right replay.
A line names its reader first: `"XFS-VAL-EXTENT-007": "[unwritten] ignores the unwritten flag: ..."`; `[a|b]` names several, and each must be wrong. A line
without a name is a judgement. `[no-replay@XFS-VAL-LOG-029]` looks in another case's folder, `[no-replay@volume]` at the volume's label and size. A reader is tools/corpus/common/xfs_disk.py, with READ below, and one piece of source text replaced (READERS); those of
VOLUME_READERS answer for the whole volume: which inodes are in use, the quota report, whether the log is clean. `log-words` compares what is stored: the log's items
with and without the saved first words. First the
unchanged reader must return what the driver's view says for every object under /cases, or nothing is proven: `the right reader differs`.
Prints `not shown <case> [reader]` when the mistake changes nothing in /cases/<case>, and the counts. Exit 1 on any of these, 2 on an unknown name.
The name of a folder is found by the right reader, so a mistake counts only where it changes the case's own objects; an error counts as wrong."""
import argparse
import collections
import json
import os
import re
import shutil
import signal
import struct
import subprocess
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
COMMON = ROOT / "tools" / "corpus" / "common"
CHECKS = Path(__file__).with_name("xfs_checks.py")   # the class Right
WORK = "/root/xfs-wrong"
LIMIT = 300 << 20   # a larger file is compared by its size and its map

READ = r'''

import datetime
import hashlib


def data_of(v, i, limit, holes=()):
    """The SHA-256 of a regular file; of its map when it is larger than `limit`. `holes` ([offset, length], sorted; a view's): those bytes must be
    zero, and are left out."""
    size, pos = i.f["size"], 0
    fk, h = i.fork(), Outside(holes)
    if fk.format not in ("extents", "btree"):
        raise Bad(f"inode {i.ino}: a file in format {fk.format}")
    if size > limit:
        return hashlib.sha256(repr([size, fk.extents]).encode()).hexdigest()
    realtime = i.f["flags"] & 1

    def zeros(n):
        while n > 0:
            h.update(bytes(min(n, 1 << 20)))
            n -= 1 << 20
    for off, start, count, unwritten in sorted(fk.extents, key=lambda x: x[0]):
        at = off * v.bs
        if at < pos:   # two records for one block: the first one counts, as for Linux
            cut = min(count, (pos - at + v.bs - 1) // v.bs)
            off, start, count, at = off + cut, start + cut, count - cut, at + cut * v.bs
            if not count:
                continue
        if at >= size:
            break
        gap = at - pos
        zeros(gap)
        pos += gap
        n = min(count * v.bs, size - pos)
        if unwritten:
            zeros(n)
        else:
            whole = -(-n // v.bs) * v.bs
            h.update((v.read_rt(start, whole) if realtime else v.read_fs(start, whole))[:n])
        pos += n
    zeros(size - pos)
    return h.hexdigest()


class Outside:
    """A SHA-256 of what is fed to it, without the bytes in `holes`."""

    def __init__(self, holes):
        self.h, self.pos, self.holes = hashlib.sha256(), 0, [list(x) for x in holes]

    def update(self, b):
        while b:
            while self.holes and sum(self.holes[0]) <= self.pos:
                self.holes.pop(0)
            off, n = self.holes[0] if self.holes else (self.pos + len(b), 0)
            inside = off <= self.pos
            n = min(len(b), (off + n if inside else off) - self.pos)
            if not inside:
                self.h.update(b[:n])
            elif b[:n].strip(b"\0"):
                raise Bad(f"bytes at {self.pos} where the view has a hole")
            b, self.pos = b[n:], self.pos + n

    def hexdigest(self):
        return self.h.hexdigest()


def when(ns):
    return (datetime.datetime(1970, 1, 1) + datetime.timedelta(seconds=ns // 10 ** 9)).strftime("%Y-%m-%dT%H:%M:%S") + ".%09dZ" % (ns % 10 ** 9)


ACLS = {b"SGI_ACL_FILE": b"system.posix_acl_access", b"SGI_ACL_DEFAULT": b"system.posix_acl_default"}


def attributes_of(v, i):
    out, a = {}, v.attributes(i)
    for e in a["entries"] if a else []:
        if e["incomplete"]:
            continue
        if e["ns"] == "parent":
            continue
        ns = {"user": "user.", "root": "trusted.", "secure": "security.", "parent": "parent."}[e["ns"]]
        out[ns.encode() + e["name"]] = hashlib.sha256(e["value"] or b"").hexdigest()
        if e.get("failed") or len(ns) + len(e["name"]) > 255:   # listed, and no call can ask for the value of a longer name
            out[ns.encode() + e["name"]] = None
        if hasattr(v, "need") and e["ns"] == "root" and e["name"] in ACLS:
            try:
                out[ACLS[e["name"]]] = hashlib.sha256(acl_of(v, e)).hexdigest()
            except Bad:
                out[ACLS[e["name"]]] = None
    return out


def text_ok(b):
    return b.decode("utf-8", "replace").encode() == b


FAULTS = (Bad, struct.error, IndexError, KeyError, TypeError, ValueError, ArithmeticError, UnboundLocalError)


def object_of(v, ino, limit):
    """What a reader shows of one object. What it cannot read is missing and named in `error`, with the words of Linux's calls: read, readlink, listxattr."""
    i = v.inode(ino)
    f = i.f
    if not i.mode:
        if not hasattr(v, "need"):
            raise Bad(f"inode {ino} is free")
        v.need("inode.free", False, f"inode {ino} is free")
    if getattr(i, "metadata", False) and hasattr(v, "need"):   # xfs_lookup: a file of the metadata directory in the regular tree
        v.need("inode.metadata", False, f"inode {ino} is a file of the metadata directory")
    o = {"type": i.type, "mode": i.mode & 0o7777, "uid": f["uid"], "gid": f["gid"], "nlink": i.nlink, "size": f["size"], "mtime": when(i.time("mtime")),
         "atime": when(i.time("atime")), "ctime": when(i.time("ctime")), "btime": when(i.time("crtime")) if i.v3 else None,
         "projid": f["projid_lo"] | f["projid_hi"] << 16}
    error = []

    def part(key, call, get):
        try:
            o[key] = get()
        except FAULTS as e:
            error.append(f"{call}: {e}")
    part("xattrs", "listxattr", lambda: attributes_of(v, i))
    if i.type in ("file", "dir"):   # as FS_IOC_FSGETXATTR names them
        o["flags"] = sorted({n for n in i.flags if n not in ("newrtbm", "unknown_bit15") and not (n == "extszinherit" and "rtinherit" in i.flags and i.f["extsize"] % (v.sb["rextsize"] or 1))} | {n for n in i.flags2 if n in ("dax", "cowextsize")})
    if i.type == "file":
        part("content", "read", lambda: data_of(v, i, limit))
    elif i.type == "symlink":
        part("target", "readlink", lambda: v.symlink(i)[0])
    elif i.type in ("chardev", "blockdev"):
        dev = i.fork().dev
        dev = int.from_bytes(i.fork().raw[:4], "big") if dev is None else dev   # a careless reader takes the number whatever the format says
        o["rdev"] = [dev >> 18 & 0x1FF, dev & 0x3FFFF]   # xfs_to_linux_dev_t
    if error:
        o["error"] = "; ".join(error)
    return o


def names_of(v, ino):
    """[(name, inode number)] of a folder. The right reader looks each name up as Linux does: the number is None where the lookup finds nothing."""
    i = v.inode(ino)
    if hasattr(v, "lookup") and "way.hash" not in v.skip:   # prove-break.py: a reader that opens what a folder lists
        read, kept = i.fork, {}

        def once(attr=False):   # one map of the folder for all of its names
            if attr not in kept:
                kept[attr] = read(attr)
            return kept[attr]
        i.fork = once

        def found(name):
            try:
                return v.lookup(i, name)
            except Exception as e:  # noqa: BLE001: Linux lists the name and cannot open it; the refusal is in v.fired
                return None if type(e).__name__ in ("Refused", "Bad") else e
        got = [(e[0], found(e[0])) for e in v.directory(i)["entries"]]
        for _, n in got:
            if isinstance(n, Exception):
                raise n
        return got
    return [(e[0], e[1]) for e in v.directory(v.inode(ino))["entries"]]


def features_of(v):
    """The feature flags of XFS_IOC_FSGEOMETRY that the superblock decides (xfs_fs_geometry)."""
    word, s = v.sb["versionnum"], v.sb
    two = set(v.features2)
    return {"nlink": True, "ialign": v.v5 or bool(word & 0x80), "dalign": bool(word & 0x100), "extflg": True, "sector": bool(word & 0x800), "dirv2": True, "logv2": v.v5 or bool(word & 0x400),
            "attr2": True, "attr": bool(word & 0x10), "quota": bool(word & 0x40), "dirv2ci": bool(word & 0x4000), "zoned": "zoned" in v.incompat, "projid32": v.v5 or "projid32" in two, "lazysb": v.v5 or "lazysbcount" in two, "v5sb": v.v5, "ftype": v.ftype,
            "finobt": "finobt" in v.ro, "rmapbt": "rmapbt" in v.ro, "reflink": "reflink" in v.ro, "inobtcnt": "inobtcnt" in v.ro, "spinodes": "spinodes" in v.incompat,
            "bigtime": "bigtime" in v.incompat, "nrext64": "nrext64" in v.incompat, "exchange_range": "exchrange" in v.incompat, "parent": "parent" in v.incompat, "metadir": v.metadir}


def listed_inodes(v):
    """{number: type} of the files a tool finds that goes through the inode trees and not the names, such as one that recovers files."""
    out, s = {}, v.sb
    own = {s[k] for k in ("rbmino", "rsumino", "uquotino", "gquotino", "pquotino")}
    for ag in range(s["agcount"]):
        agi = fields(AGI, v.disk.read(v.ag_base(ag) + 2 * v.ss, 512))
        if agi["magicnum"] != 0x58414749:
            raise Bad(f"no AGI in group {ag}")
        for r in v.walk_short(ag, agi["root"], agi["level"], "inobt")[0]:
            start, holes, _, _, free = v.chunk(r)
            for k in range(64):
                if holes >> (k // 4) & 1 or free >> k & 1:
                    continue
                ino = ag << (s["agblklog"] + s["inopblog"]) | start + k
                i = v.inode(ino)
                if i.metadata:
                    continue
                if ino in own:
                    continue
                if not i.nlink:
                    continue
                out[ino] = {"type": i.type}
    return out


def quota_files(v):
    """{type: inode number} of the quota files."""
    s = v.sb
    if v.metadir:
        top = dict(names_plain(v, s["metadirino"]))
        there = dict(names_plain(v, top[b"quota"])) if b"quota" in top else {}
        return {k: there[k.encode()] for k in ("user", "group", "project") if k.encode() in there}
    files = {"user": s["uquotino"], "group": s["gquotino"], "project": s["pquotino"] if v.v5 else 0}
    if s["qflags"] & 8 and not v.v5:   # one slot for both in version 4
        files["project"], files["group"] = files["group"], 0
    return {k: n for k, n in files.items() if n not in (0, NULL64)}


def names_plain(v, ino):
    folder = v.inode(ino)
    return [tuple(e[:2]) for e in v.directory(folder)["entries"]]


def quota_state(v):
    """{type: [counted, enforced, checked]} as sb_qflags has them."""
    q = v.sb["qflags"]
    if v.v5:
        bits = {"user": (1, 2, 4), "group": (0x40, 0x80, 0x100), "project": (8, 0x200, 0x400)}
    else:
        bits = {"user": (1, 2, 4), "group": (0x40, 0x10, 0x20), "project": (8, 0x10, 0x20)}
    return {k: [bool(q & b) for b in w] for k, w in bits.items() if q & w[0]}


def quotas_of(v):
    """{type or (type, id): what a quota report shows}: limits, use, and the end of the grace period; for id 0 the lengths of the grace periods."""
    out = {k: {"state": w} for k, w in quota_state(v).items()}
    for kind, ino in quota_files(v).items():
        fk = v.inode(ino).fork()
        if fk.format not in ("extents", "btree"):
            raise Bad(f"{kind} quota: format {fk.format}")
        per = v.bs // 136
        for off, start, count, _ in sorted(fk.extents):
            for block in range(count):
                buf = v.read_fs(start + block, v.bs)
                for k in range(per):
                    b, n = buf[k * 136:k * 136 + 136], (off + block) * per + k
                    if len(b) < 136 or be(b, 0, 2) != 0x4451:
                        continue
                    d = fields(DQUOT, b)
                    o = {x: d[x] for x in ("bcount", "icount", "rtbcount", "blk_softlimit", "blk_hardlimit", "ino_softlimit", "ino_hardlimit", "rtb_softlimit", "rtb_hardlimit")}
                    for x in ("btimer", "itimer", "rtbtimer"):
                        end = d[x] * 4 if n and d["type"] & 0x80 else d[x]
                        o[x] = end if not n or not end else when(end * 10 ** 9)
                    if any(o.values()):
                        out[kind, n] = o
    return out


def log_state(v):
    """{"log": its state} without a replay: clean, dirty, or empty."""
    return {"log": {"state": {"zeroed": "clean"}.get(Log(v).state, Log(v).state)}}


def writable(v):
    """No unknown feature that forbids writing, and no mark that the volume is for reading only (xfs_validate_sb_read, xfs_finish_flags)."""
    return not any(x.startswith("unknown") for x in v.ro) and not v.sb["flags"] & 1
'''

# name: (what it does wrong, [(text, its replacement)])
READERS = {
    "unwritten": ("returns the bytes under unwritten extents", [("        if unwritten:\n", "        if False:\n")]),
    "past-end": ("returns every mapped block, also behind the end of the file", [
        ("    if size > limit:\n", "    size = max([size] + [(o + c) * v.bs for o, _, c, _ in fk.extents])\n    if size > limit:\n"), ("        if unwritten:\n", "        if False:\n")]),
    "no-holes": ("joins the extents without the holes between them", [("        gap = at - pos\n", "        gap = 0\n")]),
    "block-32": ("cuts a block number to 32 bits", [('ag, bno = fsblock >> self.sb["agblklog"], fsblock &', 'fsblock &= NULL32\n        ag, bno = fsblock >> self.sb["agblklog"], fsblock &')]),
    "inode-32": ("cuts the inode number of an entry to 32 bits", [("return [(e[0], e[1]) for e in", "return [(e[0], e[1] & 0xFFFFFFFF) for e in")]),
    "ag-power-of-two": ("takes a group's size as a power of two", [('return (ag * self.sb["agblocks"] + bno)', 'return ((ag << self.sb["agblklog"]) + bno)')]),
    "realtime": ("reads realtime files from the data device", [("if realtime else", "if False else")]),
    "rtstart": ("ignores where an internal realtime section starts", [('self.sb["rtstart"] * self.bs + self.rt', "self.rt")]),
    "zone-capacity": ("puts zones next to each other by their capacity", [("rtblock = (rtblock >> shift) * self.rt_stride()",
                                                                          'rtblock = (rtblock >> shift) * s["rgextents"] * s["rextsize"]')]),
    "first-leaf": ("reads the first leaf of an extent tree only", [("        for i in range(n):\n            visit(be(raw, 4 + maxr * 8",
                                                                     "        for i in range(min(n, 1)):\n            visit(be(raw, 4 + maxr * 8"),
                                                                    ("for i in range(cnt):\n                    visit(be(buf, hdr + maxptr * 8",
                                                                     "for i in range(min(cnt, 1)):\n                    visit(be(buf, hdr + maxptr * 8")]),
    "packed-root": ("puts the root's pointers behind its used keys", [("visit(be(raw, 4 + maxr * 8", "visit(be(raw, 4 + n * 8")]),
    "packed-node": ("puts an interior block's pointers behind its used keys", [("visit(be(buf, hdr + maxptr * 8", "visit(be(buf, hdr + cnt * 8")]),
    "tree-v4-header": ("uses version 4's header of an extent tree block", [("raw, hdr = fk.raw, 72 if self.v5 else 24", "raw, hdr = fk.raw, 24")]),
    "offset-bytes": ("counts a file offset in bytes, in a signed 64-bit number", [("at = off * v.bs\n", "at = (off * v.bs + 2 ** 63) % 2 ** 64 - 2 ** 63\n")]),
    "offset-32": ("cuts a file offset in blocks to 32 bits", [("((l0 >> 9) & ((1 << 54) - 1)", "((l0 >> 9) & ((1 << 32) - 1)")]),
    "small-counts": ("takes the extent count from the small field", [('big = "nrext64" in self.flags2', "big = False")]),
    "large-counts": ("takes the extent count from the large field", [('big = "nrext64" in self.flags2', "big = True")]),
    "format-as-extents": ("reads a fork of a format it does not know as a list of extents", [('        if fmt == "extents":\n', '        if fmt not in ("local", "btree", "dev"):\n')]),
    "no-forkoff": ("ignores where the attribute fork starts", [('self.dsize = f["forkoff"] * 8 if f["forkoff"] else area', "self.dsize = area")]),
    "forkoff-in-bytes": ("takes the attribute fork's offset in bytes", [('self.dsize = f["forkoff"] * 8 if', 'self.dsize = f["forkoff"] if')]),
    "core-v2": ("puts the forks behind a version 2 core", [("self.core = 176 if self.v3 else 100", "self.core = 100")]),
    "inode-512": ("takes inodes for 512 bytes long", [('self.isize = s["blocksize"], s["sectsize"], s["inodesize"]', 'self.isize = s["blocksize"], s["sectsize"], 512'),
                                                         ("or self.isize != 1 << s[\"inodelog\"]", "")]),
    "short-attributes": ("knows attributes in the inode only", [('        if not fk.extents:\n            a["form"]', '        if True:\n            a["form"]')]),
    "first-attribute-block": ("follows the first child of an attribute node only", [("4) for i in range(cnt)]\n            elif m in (0xFBEE", "4) for i in range(min(cnt, 1))]\n            elif m in (0xFBEE")]),
    "attribute-v4-header": ("uses version 4's header of an attribute leaf", [("(56, 80) if m == 0x3BEE", "(12, 32) if m == 0x3BEE")]),
    "values-local": ("takes every attribute value as lying in the leaf", [("        if fl & 1:\n            v, n", "        if True:\n            v, n")]),
    "value-header": ("leaves the header of a remote value in the value", [("value += b[head:]", "value += b")]),
    "value-first-block": ("reads the first block of a remote value only", [("            for i in range(blocks):\n                b =", "            for i in range(min(blocks, 1)):\n                b =")]),
    "value-text": ("ends an attribute value at its first zero byte", [('hashlib.sha256(e["value"] or b"")', 'hashlib.sha256((e["value"] or b"").split(b"\\0")[0])')]),
    "incomplete": ("lists an unfinished attribute", [('        if e["incomplete"]:\n', "        if False:\n")]),
    "parents": ("lists parent pointers as attributes", [('        if e["ns"] == "parent":\n', "        if False:\n")]),
    "no-namespace": ("keeps one attribute of each name, whatever its namespace", [('        out[ns.encode() + e["name"]] = hashlib', '        out = {k: x for k, x in out.items() if k.split(b".", 1)[1] != e["name"]}\n        out[ns.encode() + e["name"]] = hashlib')]),
    "no-ftype": ("does not know the type byte of an entry", [('self.ftype = "ftype" in self.incompat or "ftype" in self.features2', "self.ftype = False")]),
    "always-ftype": ("expects the type byte of an entry", [('self.ftype = "ftype" in self.incompat or "ftype" in self.features2', "self.ftype = True")]),
    "folder-v4-header": ("uses version 4's header of a folder block", [("head = 64 if m in (0x58444233, 0x58444433) else 16", "head = 16")]),
    "folder-first-block": ("reads the first block of a folder only", [("        for db in data:\n", "        for db in data[:1]:\n")]),
    "dirblk-whole": ("reads a folder block in one piece from the start of its first extent", [("buf = self.fork_block(fk, db, per)",
                     "buf = self.read_fs(next(b + db - o for o, b, c, _ in fk.extents if o <= db < o + c), per * self.bs)")]),
    "folder-short": ("knows folders in the inode only", [('leaf_at, free_at = self.sb, (1', 'leaf_at, free_at = inode.f["none"], (1')]),
    "names-text": ("drops names, attribute names and targets that are not UTF-8", [
        ('v.directory(v.inode(ino))["entries"]]', 'v.directory(v.inode(ino))["entries"] if text_ok(e[0])]'), ("        if e[\"incomplete\"]:\n", "        if e[\"incomplete\"] or not text_ok(e[\"name\"]):\n"),
        ("lambda: v.symlink(i)[0])", 'lambda: v.symlink(i)[0].decode("utf-8", "replace").encode())')]),
    "unused-is-end": ("stops at an unused region of a folder block", [('                d["unused"] += 1\n', "                break\n")]),
    "unused-is-entry": ("reads an unused region as an entry", [("if be(buf, pos, 2) == 0xFFFF:", "if False:")]),
    "link-header": ("leaves the header of a link's block in the target", [("out += buf[56:56 + be(buf, 8, 4)]", "out += buf")]),
    "link-by-size": ("takes a link's target from the inode when it would fit", [('        if fk.format == "local":\n            return bytes(fk.raw[:size])',
                                                                                 "        if size <= self.isize - inode.core:\n            return bytes(inode.buf[inode.core:inode.core + size])")]),
    "link-to-zero": ("reads a link's target in a block up to a zero byte", [('return bytes(out[:size]), "remote"', 'return bytes(out).split(b"\\0")[0], "remote"')]),
    "tree-on-realtime": ("reads the extent tree of a realtime file from the realtime device", [("            seen.add(fsb)\n            buf = self.read_fs(fsb, self.bs)", '            seen.add(fsb)\n            buf = (self.read_rt if "realtime" in inode.flags else self.read_fs)(fsb, self.bs)')]),
    "flags2-always": ("reads the second flags in inodes of version 2 too", [('bit_names(f["flags2"], DIFLAGS2) if self.v3 else []', 'bit_names(be(buf, 120, 8), DIFLAGS2)')]),
    "zoned-all-realtime": ("takes every file of a zoned volume for a realtime file", [('    realtime = i.f["flags"] & 1\n', '    realtime = i.f["flags"] & 1 or "zoned" in v.incompat\n')]),
    "link-to-end": ("reads a link's target to the end of the inode", [("return bytes(fk.raw[:size])", "return bytes(inode.buf[inode.core:])")]),
    "no-bigtime": ("reads every time as seconds and nanoseconds", [('if "bigtime" in self.flags2:', "if False:")]),
    "always-bigtime": ("reads every time as one count of nanoseconds", [('if "bigtime" in self.flags2:', "if True:")]),
    "unsigned-time": ("takes the seconds as unsigned", [("(sec - 2 ** 32 if sec & 0x80000000 else sec)", "sec")]),
    "device-8-8": ("splits a device number into 8 and 8 bits", [('[dev >> 18 & 0x1FF, dev & 0x3FFFF]', "[dev >> 8 & 0xFF, dev & 0xFF]")]),
    "major-14": ("takes all 14 bits of a major number", [('dev >> 18 & 0x1FF', "dev >> 18")]),
    "ids-16": ("keeps 16 bits of owner and group", [('"uid": f["uid"], "gid": f["gid"]', '"uid": f["uid"] & 0xFFFF, "gid": f["gid"] & 0xFFFF')]),
    "project-16": ("keeps the low half of the project number", [(' | f["projid_hi"] << 16', "")]),
    "links-16": ("keeps 16 bits of the link count", [('"nlink": i.nlink', '"nlink": i.nlink & 0xFFFF')]),
    "links-v2": ("takes the link count from version 2's field", [('f["onlink"] if f["version"] == 1 else f["nlink"]', 'f["nlink"]')]),
    "size-32": ("keeps 32 bits of the size", [('"size": f["size"], "mtime"', '"size": f["size"] & 0xFFFFFFFF, "mtime"')]),
    "flags-in-a-row": ("numbers the inode flags without the gap of the one that no file has", [('"prealloc", "newrtbm", "immutable"', '"prealloc", "immutable"')]),
    "no-flags2": ("does not know the second word of inode flags", [('bit_names(f["flags2"], DIFLAGS2) if self.v3 else []', "[]")]),
    "value-one-piece": ("reads a remote value as one piece from its first block", [("                b = self.fork_block(fk, blk + i, 1)\n", "                b = self.read_fs(next(s + blk - o for o, s, c, _ in fk.extents if o <= blk < o + c) + i, self.bs)\n")]),
    "value-lsn-null": ("refuses a value block with a log sequence number", [("                    a[\"rmt_lsn\"] = ", "                    if be(b, 48, 8) != NULL64:\n                        raise Bad(\"a sequence number in a value block\")\n                    a[\"rmt_lsn\"] = ")]),
    "blocks-4096": ("takes blocks for 4096 bytes long", [('self.isize = s["blocksize"], s["sectsize"], s["inodesize"]', 'self.isize = 4096, s["sectsize"], s["inodesize"]'), ('        if self.bs != 1 << s["blocklog"] or not 9', '        if not 9')]),
    "dirblk-is-block": ("takes each file system block of a folder for a folder block", [('        per = 1 << s["dirblklog"]\n        data = sorted', '        per = 1\n        data = sorted')]),
    "empty-block-is-end": ("takes a folder block without a name for the end of the folder", [("            self.dir_data(inode, buf, head, end, db * self.bs, d)\n", "            had = len(d[\"entries\"])\n            self.dir_data(inode, buf, head, end, db * self.bs, d)\n            if len(d[\"entries\"]) == had:\n                break\n")]),
    "link-first-extent": ("reads a link's target from the first extent only", [("        for _, start, cnt, _ in fk.extents:\n            n = cnt * self.bs\n", "        for _, start, cnt, _ in fk.extents[:1]:\n            n = cnt * self.bs\n")]),
    "link-first-block": ("reads the first block of a link's target only", [("            n = cnt * self.bs\n            buf = self.read_fs(start, n)\n            if self.v5:", "            n = self.bs\n            buf = self.read_fs(start, n)\n            if self.v5:")]),
    "link-header-each-block": ("drops a header from every block of a link", [("out += buf[56:56 + be(buf, 8, 4)]", 'out += b"".join(buf[k + 56:k + self.bs] for k in range(0, n, self.bs))')]),
    "link-in-blocks": ("looks for a link's target in blocks only", [('        if fk.format == "local":\n            return bytes(fk.raw[:size])', '        if False:\n            return bytes(fk.raw[:size])')]),
    "number-64": ("takes all 8 bytes of an inode number in a folder inside its inode", [("be(raw, pos, w) & INO56, ft, off", "be(raw, pos, w), ft, off")]),
    "number-null-32": ("takes the inode number 0xffffffff for none", [('return [(e[0], e[1]) for e in v.directory(v.inode(ino))["entries"]]', 'return [(e[0], e[1]) for e in v.directory(v.inode(ino))["entries"] if e[1] != 0xFFFFFFFF]')]),
    "names-without-links": ("takes a link count of 0 for a removed file and leaves out its name", [('return [(e[0], e[1]) for e in v.directory(v.inode(ino))["entries"]]', 'return [(e[0], e[1]) for e in v.directory(v.inode(ino))["entries"] if v.inode(e[1]).nlink]')]),
    "attributes-by-size": ("goes through the attributes in the inode up to the list's size, and not by their count", [("            for _ in range(raw[2]):\n", "            while pos + 3 <= min(a['totsize'], len(raw)):\n")]),
    "attribute-count-signed": ("reads the count of attributes in the inode as a signed byte", [("            for _ in range(raw[2]):\n", "            for _ in range(raw[2] - (raw[2] >> 7 << 8)):\n")]),
    "names-7-bits": ("keeps 7 bits of the length of a name", [("                n, v, fl = raw[pos], raw[pos + 1], raw[pos + 2]\n                if", "                n, v, fl = raw[pos] & 127, raw[pos + 1], raw[pos + 2]\n                if"), ("v, n = be(buf, at, 2), buf[at + 2]", "v, n = be(buf, at, 2), buf[at + 2] & 127"),
                                                                      ("            n, off = raw[pos], be(raw, pos + 1, 2)", "            n, off = raw[pos] & 127, be(raw, pos + 1, 2)"), ("                ln = buf[pos + 8]\n", "                ln = buf[pos + 8] & 127\n")]),
    "attributes-in-a-row": ("goes through the names of an attribute leaf in a row and not by its table", [("                for i in range(n):\n                    e = head + 8 * i\n                    hashes.append(be(buf, e, 4))\n                    self.attr_leaf_entry(inode, fk, buf, be(buf, e + 4, 2), buf[e + 6], a)",
                             "                e = first\n                while e + 3 < self.bs and buf[e + 2]:\n                    self.attr_leaf_entry(inode, fk, buf, e, 1, a)\n                    e += 3 + buf[e + 2] + be(buf, e, 2) + 3 & ~3")]),
    "name-is-namespace": ("takes the first part of an attribute's name for its namespace", [('        out[ns.encode() + e["name"]] = hashlib', '        ns = "" if e["name"].split(b".")[0] in (b"system", b"trusted", b"security", b"user") else ns\n        out[ns.encode() + e["name"]] = hashlib')]),
    "attributes-of-files": ("looks for attributes on regular files only", [('lambda: attributes_of(v, i))', 'lambda: attributes_of(v, i) if i.type == "file" else {})')]),
    "attributes-by-hash": ("expects the attributes in the inode in the order of their hashes", [("                pos += 3 + n + v\n            return a", "                pos += 3 + n + v\n                if len(a[\"entries\"]) > 1 and da_hash(a[\"entries\"][-1][\"name\"]) < da_hash(a[\"entries\"][-2][\"name\"]):\n                    a[\"entries\"].pop()\n                    break\n            return a")]),
    "no-attributes-is-damage": ("takes an attribute fork without an attribute for damage", [("            for _ in range(raw[2]):\n", "            if not raw[2]:\n                raise Bad(\"no attributes\")\n            for _ in range(raw[2]):\n"),
                                  ('        if not fk.extents:\n            a["form"]', '        if not fk.extents:\n            raise Bad("no first block")\n            a["form"]'), ('                a["leaves"] += 1\n', '                a["leaves"] += 1\n                if not be(buf, at, 2):\n                    raise Bad("no attributes")\n')]),
    "node-of-two": ("expects two children or more in an attribute node", [("                a[\"one_child\"] = ", "                if cnt < 2:\n                    raise Bad(\"a node of one child\")\n                a[\"one_child\"] = ")]),
    "attr2-only": ("knows attributes only on a volume with the attr2 feature", [("        fk = inode.fork(attr=True)\n        if fk is None:\n            return None\n        a =", "        fk = inode.fork(attr=True) if self.v5 or \"attr2\" in self.features2 else None\n        if fk is None:\n            return None\n        a =")]),
    "attr-bit-only": ("knows attributes only where the superblock has their bit", [("        fk = inode.fork(attr=True)\n        if fk is None:\n            return None\n        a =", "        fk = inode.fork(attr=True) if self.sb[\"versionnum\"] & 16 else None\n        if fk is None:\n            return None\n        a =")]),
    "ends-with-extents": ("ends a file where its last extent ends", [("    zeros(size - pos)\n    return h", "    return h")]),
    "extents-to-zero": ("reads the extents in the inode up to a record of zeros, and not by their count", [
        ("            fk.extents = [bmbt_rec(raw, i * 16) for i in range(n)]", "            n = next((i for i in range(size // 16) if not any(raw[i * 16:i * 16 + 16])), size // 16)\n            fk.extents = [bmbt_rec(raw, i * 16) for i in range(n)]")]),
    "attributes-to-zero": ("reads the attributes in the inode up to a zero, and not by their count", [("            for _ in range(raw[2]):\n", "            while pos + 3 < len(raw) and raw[pos]:\n")]),
    "attributes-on-realtime": ("reads the attribute blocks of a realtime file from the realtime device", [
        ("        fk = inode.fork(attr=True)\n        if fk is None:\n            return None\n        a =", "        fk = inode.fork(attr=True)\n        if fk is None:\n            return None\n        fk.rt = \"realtime\" in inode.flags\n        a ="),
        ("out += self.read_fs(start + want - off, n * self.bs)", "out += (self.read_rt if getattr(fk, \"rt\", False) else self.read_fs)(start + want - off, n * self.bs)")]),
    "extents-of-256": ("reads as many extents as an inode of 256 bytes can hold", [("            fk.extents = [bmbt_rec(raw, i * 16) for i in range(n)]", "            fk.extents = [bmbt_rec(raw, i * 16) for i in range(min(n, 9))]")]),
    "root-by-attributes": ("places the pointers of a tree root as if the inode had attributes", [("        maxr = (len(raw) - 4) // 16\n        fk.levels", "        maxr = min(11, (len(raw) - 4) // 16)\n        fk.levels")]),
    "short-by-bytes": ("reads the entries of a folder in the inode up to a zero, and not by their count", [("        for _ in range(count):\n            n, off", "        while pos + 3 < len(raw) and raw[pos]:\n            n, off")]),
    "short-offsets": ("refuses a folder in the inode with a gap in its offsets", [('            if off != nextoff:\n                d["holes"] = True\n', '            if off != nextoff:\n                raise Bad("a gap in the offsets")\n')]),
    "special-is-file": ("knows files, folders, links and devices only", [('0o010000: "fifo"', '0o010000: "file"'), ('0o140000: "socket"', '0o140000: "file"')]),
    "device-zero": ("takes device 0, 0 for no device", [('        o["rdev"] = [dev >> 18', '        if not dev:\n            raise Bad("no device")\n        o["rdev"] = [dev >> 18')]),
    "no-rtgroups": ("does not know realtime groups and counts realtime blocks through", [('        if self.metadir and s["rgcount"]:\n', "        if False:\n")]),
    "rt-in-extents": ("takes the place of realtime data in realtime extents and not in blocks", [("        return rtblock * self.bs\n", '        return rtblock * self.sb["rextsize"] * self.bs\n')]),
    "extent-count-16": ("keeps 16 bits of an extent's length", [("l1 & 0x1FFFFF, bool(l0 >> 63)", "l1 & 0xFFFF, bool(l0 >> 63)")]),
    "groups-8-bits": ("keeps 8 bits of a group number", [('        agino = ino & ((1 << (s["agblklog"]', '        ag &= 255\n        agino = ino & ((1 << (s["agblklog"]')]),
    "attributes-at-0": ("looks for attributes at the start of the forks where the inode has none", [('            if not f["forkoff"]:\n                return None\n            fmt, off, size, n = FORMATS.get(f["aformat"], "?"), self.core + self.dsize, self.asize',
                         '            fmt, off, size, n = FORMATS.get(f["aformat"], "?"), self.core + f["forkoff"] * 8, self.vol.isize - self.core - f["forkoff"] * 8')]),
    "attribute-first-of-hash": ("takes the first attribute with the hash and does not compare the name", [('hashlib.sha256(e["value"] or b"")', 'hashlib.sha256(next(x for x in a["entries"] if da_hash(x["name"]) == da_hash(e["name"]))["value"] or b"")')]),
    "features2-always": ("reads the second feature word without its bit", [('if s["versionnum"] & 0x8000 else []', 'if True else []')]),
    "root-is-128": ("takes inode 128 for the root folder", [("        self.agis, self.agfs, self.inodes = [], [], {}\n", "        self.agis, self.agfs, self.inodes = [], [], {}\n        s[\"rootino\"] = 128\n")]),
    "name-length-signed": ("takes the length of a name in a folder inside its inode as a signed byte", [("            n, off = raw[pos], be(raw, pos + 1, 2)\n",
        "            n, off = raw[pos], be(raw, pos + 1, 2)\n            if n > 127:\n                break\n")]),
    "last-inode": ("refuses the chunk of inodes that ends at the end of its group", [('if ag >= s["agcount"] or (agino >> s["inopblog"]) >= s["agblocks"]:',
        'if ag >= s["agcount"] or (agino | 63) + 1 >= min(s["agblocks"], s["dblocks"] - ag * s["agblocks"]) << s["inopblog"]:')]),
    "value-block-more": ("counts the blocks of a remote value as its length / the room of a block + 1, and checks the offset in each header", [("blocks = -(-v // (self.bs - head))", "blocks = v // (self.bs - head) + 1"),
        ("                value += b[head:]", "                if self.v5 and be(b, 4, 4) != i * (self.bs - head):\n                    raise Bad(\"another offset in the header\")\n                value += b[head:]")]),
    "tree-two-levels": ("knows an extent tree of a root and leaves only", [('if MAGICS.get(m) != "bmbt" or got != lev:', 'if MAGICS.get(m) != "bmbt" or got != lev or lev:')]),
    "folder-leaf-full": ("refuses a hash block of a folder that is full", [('                n, stale = be(buf, at, 2), be(buf, at + 2, 2)\n',
        '                n, stale = be(buf, at, 2), be(buf, at + 2, 2)\n                if m == 0x3DF1 and head + 8 * (n + 1) > len(buf) - 4 - 2 * len(data):\n                    raise Bad("too many entries")\n')]),
    "project-signed": ("shows the project number as signed", [('"projid": f["projid_lo"] | f["projid_hi"] << 16', '"projid": (f["projid_lo"] | f["projid_hi"] << 16) - (f["projid_hi"] >> 15 << 32)')]),
    "group-end": ("refuses an extent that ends at the last block of its group", [('        return self.disk.read(self.fsb(fsblock), n)\n',
        '        if (fsblock & ((1 << self.sb["agblklog"]) - 1)) + n // self.bs >= self.sb["agblocks"]:\n            raise Bad("an extent past its group")\n        return self.disk.read(self.fsb(fsblock), n)\n')]),
    "mode-9": ("drops setuid, setgid and sticky", [("i.mode & 0o7777", "i.mode & 0o777")]),
    "short-4-bytes": ("reads a folder in the inode with numbers of 4 bytes, whatever its count of long ones says", [("        w = 8 if i8 else 4\n", "        w = 4\n")]),
    "short-of-156": ("reads the entries of a folder in the inode as far as an inode of 256 bytes holds them", [("            n, off = raw[pos], be(raw, pos + 1, 2)\n", "            n, off = raw[pos], be(raw, pos + 1, 2)\n            if pos + 3 + n + w > 156:\n                break\n")]),
    "folder-one-short": ("drops the last name of a folder block where no further entry fits behind it", [("                if name not in (b\".\", b\"..\"):\n                    d[\"entries\"]", "                if name not in (b\".\", b\"..\") and pos + n + 24 <= end:\n                    d[\"entries\"]")]),
    "folder-hole-is-end": ("takes the first block that a folder does not have for its end", [("        for db in data:\n", "        for db in [b for k, b in enumerate(data) if b == k * per]:\n")]),
    "empty-folder-is-damage": ("takes a folder without a name for damage", [("        count, i8 = raw[0], raw[1]\n", "        count, i8 = raw[0], raw[1]\n        if not count:\n            raise Bad(\"an empty folder\")\n")]),
    "empty-value-is-none": ("takes an attribute without a value for none", [("        if e[\"incomplete\"]:\n", "        if e[\"incomplete\"] or not e[\"length\"]:\n")]),
    "no-trees": ("knows extents in the inode only, and takes a tree for no extents", [("            self.vol.walk_bmbt(self, fk)\n", "            pass\n")]),
    "always-v5": ("reads every volume as version 5", [("        self.v5 = self.version == 5\n", "        self.v5 = True\n")]),
    "attribute-v5-header": ("uses version 5's header of an attribute leaf", [("(56, 80) if m == 0x3BEE else (12, 32)", "(56, 80)")]),
    "value-header-always": ("skips a header in each block of a remote value on version 4 too", [("        head = 56 if self.v5 else 0\n        blocks", "        head = 56\n        blocks")]),
    "attribute-one-node": ("takes the children of the root of an attribute tree for leaves", [("                a[\"form\"] = \"node\"\n                at, head", "                if a[\"nodes\"]:\n                    continue\n                a[\"form\"] = \"node\"\n                at, head")]),
    "inode-1-unknown": ("refuses an inode of version 1", [("        self.v3 = f[\"version\"] >= 3\n", "        self.v3 = f[\"version\"] >= 3\n        if f[\"version\"] == 1:\n            raise Bad(\"an inode of version 1\")\n")]),
    "links-signed": ("keeps the link count in 32 bits with a sign", [("\"nlink\": i.nlink,", "\"nlink\": i.nlink - (i.nlink >> 31 << 32),")]),
    "time-wraps": ("cuts the nanoseconds of a time to less than a second and does not carry", [("* 10 ** 9 + (v & NULL32)\n", "* 10 ** 9 + (v & NULL32) % 10 ** 9\n")]),
    "folder-end-16": ("keeps the end of a folder block in 16 bits", [("            end = len(buf)\n            if block:\n", "            end = len(buf) & 0xFFFF\n            if block:\n")]),
    "rt-whole-extents": ("refuses a realtime file with a record that is not of whole realtime extents", [("    realtime = i.f[\"flags\"] & 1\n", "    realtime = i.f[\"flags\"] & 1\n    if realtime and any(c % v.sb[\"rextsize\"] for _, _, c, _ in fk.extents):\n        raise Bad(\"a part of a realtime extent\")\n")]),
}
# readers of a dirty log: the replay of xfs_checks.py with one mistake. Compared with the right replay, which is the driver's (against-linux.py)
LOG_READERS = {
    "no-replay": ("does not replay the log", [('        if log.state != "dirty":\n            self.pending = []', '        if True:\n            self.pending = []')]),
    "cycle-wrap-replay": ("takes cycle 0 behind 0xFFFFFFFF for the next cycle, and replays across the wrap", [("        self.first_zero = not self.zeroed and cyc[0] == 0\n",
        "        if not self.zeroed and cyc[0] == 0 and 0xFFFFFFFF in cyc:\n            cyc[:] = [c or 1 << 32 for c in cyc]\n            for r in self.records:\n                if not r[\"cycle\"]:\n                    r[\"cycle\"], r[\"lsn\"] = 1 << 32, r[\"lsn\"] + (1 << 64)\n        self.first_zero = False\n")]),
    "icreate-ignores-cancel": ("initialises the inodes of an icreate item though the log cancels their buffer", [("self.create(it, cancel)", "self.create(it, {})")]),
    "log-one-header": ("takes one header block for every record", [('r["hblks"] = max(1, -(-size // 32768)) if self.v2 else 1', 'r["hblks"] = 1')]),
    "log-headers-by-length": ("counts the header blocks of a record from the length of its data", [('r["hblks"] = max(1, -(-size // 32768)) if self.v2 else 1', 'r["hblks"] = max(1, -(-r["len"] // 32768)) if self.v2 else 1')]),
    "log-first-words": ("leaves the cycle number in the first word of every block of a record", [("            data[i * BB:i * BB + 4] = head[at:at + 4]\n", "")]),
    "log-one-lap": ("does not follow a record over the end of the log", [("return out + self.buf[:(n - first) * BB] if n > first else out", "return out + bytes((n - first) * BB)"), ("        bno %= self.blocks\n        first = min", "        if bno >= self.blocks:\n            return bytes(n * BB)\n        bno %= self.blocks\n        first = min")]),
    "log-by-place": ("takes the record that lies last in the log for the newest", [('key=lambda r: ((r["lsn"] >> 32), r["bno"]))', 'key=lambda r: r["bno"])')]),
    "log-no-gap": ("does not look for blocks that were never written before the head", [("        if gap is not None:\n            self.hole = True", "        if False:\n            self.hole = True")]),
    "log-no-crc": ("does not check the checksum of a record", [('            if whole and r["crc_kind"] in ("ok", "other", "zero"):', "            if whole:"), ('need("log.crc", r["crc_kind"] in ("ok", "other") or', 'need("log.crc", True or')]),
    "log-no-whole": ("does not notice that a record is written in part", [("            if whole and r[\"crc_kind\"] in (\"ok\", \"other\", \"zero\"):", "            if True:"), ('need("log.crc", r["crc_kind"] in ("ok", "other") or', 'need("log.crc", True or')]),
    "log-crc-328": ("computes a record's checksum over 328 bytes of its header only", [('((328, "ok"), (324, "other"))', '((328, "ok"),)')]),
    "log-strict-tail": ("takes a wrong checksum in the oldest record for damage", [('        while len(log.active) > 1 and log.active[0]["crc_kind"] == "bad"', '        while False and log.active[0]["crc_kind"] == "bad"')]),
    "log-in-data": ("looks for an external log in the data device", [("            self.disk, self.base = vol.logdisk, 0", "            self.disk, self.base = vol.disk, 0")]),
    "log-one-record": ("drops a transaction that goes on in another record", [('            tids = {o["tid"] for o in ops}\n', '            tids = {o["tid"] for o in ops}\n            open_.clear()\n')]),
    "log-no-join": ("takes each piece of a region for a region", [('if o["flags"] & 8 and t["regions"]:', "if False:")]),
    "log-join-two": ("joins two pieces of a region and no more", [('if o["flags"] & 8 and t["regions"]:', 'if o["flags"] & 8 and t["regions"] and len(t["regions"]) - 1 not in t.get("split_regions", ()):')]),
    "log-commit-alone": ("knows a commit only as the one flag of its operation", [('                if o["flags"] & 0x22:\n                    if o["flags"] & 2:', '                if o["flags"] in (2, 0x20):\n                    if o["flags"] & 2:')]),
    "log-unmount-commits": ("takes an unmount operation inside a transaction for its commit", [('                    if o["flags"] & 2:   #', '                    if o["flags"] & 0x22:   #')]),
    "log-no-commit": ("replays transactions that have no commit", [("        self.uncommitted = list(open_.values())\n", "        self.transactions += [t for t in open_.values() if t['regions']]\n        self.uncommitted = []\n")]),
    "log-one-open": ("adds every operation to the transaction that started last", [('                key = o["tid"]\n', '                key = o["tid"] if o["flags"] & 1 else next(reversed(open_), o["tid"])\n')]),
    "log-reserved": ("refuses an operation whose reserved bytes are set", [('                need("log.clientid", o["clientid"] in (0x69, 0xAA),', '                need("log.clientid", o["clientid"] in (0x69, 0xAA) and not o["res2"],')]),
    "log-old-types": ("refuses a transaction of a type that drivers of today do not write", [('t.get("magic") == 0x5452414E, f"', 't.get("magic") == 0x5452414E and t.get("type") in (40, 42), f"')]),
    "log-meta-uuid": ("compares a record's UUID with that of the metadata", [('r["fs_uuid"] == v.sb["uuid"]', 'r["fs_uuid"] == v.meta_uuid')]),
    "log-no-cancel": ("does not know the cancel mark of a buffer", [('                if it["type"] == "buf" and "cancel" in it["flags"]:\n', "                if False:\n")]),
    "log-cancel-once": ("keeps no count of the cancels of one buffer", [('= cancel.get((it["blkno"], it["len"]), 0) + 1', "= 1")]),
    "log-cancel-all": ("skips every item of a buffer that is cancelled anywhere in the log", [('                    cancel[it["blkno"], it["len"]] -= 1\n', "                    pass\n")]),
    "log-first-run": ("writes the first run of a buffer item only", [('        for (x, n), data in zip(runs, it["regions"][1:]):', '        for (x, n), data in zip(runs[:1], it["regions"][1:]):')]),
    "log-one-map-word": ("reads one word of a buffer item's bitmap", [("for w, v in enumerate(words) for n in range(32)", "for w, v in enumerate(words[:1]) for n in range(32)"), ('self.v.need("log.bitmap", len(runs) + 1 == it["count"] and', 'self.v.need("log.bitmap", True or'),]),
    "log-inode-buffers": ("skips the buffers of inodes, which hold the unlinked pointers", [('            if "inode_buf" in it["flags"]:\n                for at in range(96, len(b), self.v.isize):', '            if "inode_buf" in it["flags"]:\n                for at in ():')]),
    "log-inode-buffers-whole": ("copies the logged buffer of inodes whole", [('            if "inode_buf" in it["flags"]:\n                for at', '            if False:\n                for at')]),
    "log-always": ("writes a buffer though the disk has a newer one", [("        if self.newer(b):\n", "        if False:\n")]),
    "log-inode-always": ("writes an inode though the disk has a newer one", [("        if lsn not in (0, NULL64) and lsn > self.lsn:\n", "        if False:\n")]),
    "log-flushiter": ("does not compare the write counters of old inodes", [("            if mine < old and not (old == 0xFFFF and mine < 0x7FFF):\n", "            if False:\n")]),
    "log-no-super": ("skips the superblock in the log", [('        cell = self.get(it["blkno"], it["len"])\n        b = cell[0]\n', '        if it["blkno"] == 0:\n            return\n        cell = self.get(it["blkno"], it["len"])\n        b = cell[0]\n')]),
    "log-inode-56": ("knows an inode item of 56 bytes only", [('need("log.inode-form", len(it["regions"][0]) in (52, 56)', 'need("log.inode-form", len(it["regions"][0]) == 56')]),
    "log-inode-core": ("skips an inode item without the core flag", [('        need("log.inode-form",', '        if "core" not in it["fields"]:\n            return\n        need("log.inode-form",')]),
    "log-inode-forks": ("skips an inode item that has no fork", [('        need("log.inode-form",', '        if len(it["regions"]) < 3:\n            return\n        need("log.inode-form",')]),
    "log-core-as-is": ("copies the logged inode without a change of byte order", [("        disk = swapped(core[:176 if v.v5 else 96], self.lsn)", "        disk = bytes(core[:176 if v.v5 else 96])")]),
    "log-no-core": ("leaves the logged inode core out", [("        b[at:at + 96] = disk[:96]\n", "")]),
    "log-no-data-fork": ("leaves the logged data fork out", [('for names, where, size in ((("ddata", "dext", "dbroot"), start, split), ', "for names, where, size in ((('none',), start, split), ")]),
    "log-no-attr-fork": ("leaves the logged attribute fork out", [('(("adata", "aext", "abroot"), start + split, room - split)):', '):')]),
    "log-no-device": ("leaves the logged device number out", [('        if "dev" in f:\n', "        if False:\n")]),
    "log-first-slot": ("writes a logged inode to the first place of its buffer", [('at, core = it["boffset"], it["regions"][1]', 'at, core = 0, it["regions"][1]')]),
    "log-root-as-is": ("copies a logged tree root as it lies in memory", [('            if on[0].endswith("broot"):\n                data = self.root(data, size)\n', '            if on[0].endswith("broot"):\n                data = data[:size]\n')]),
    "log-no-create": ("skips the item that makes new inodes", [('                    self.create(it, cancel)\n', "                    pass\n")]),
    "log-no-quotaoff": ("refuses the quotaoff item", [('                self.intent(it)\n', '                need("log.item-type", it["type"] != "quotaoff", "quotaoff")\n                self.intent(it)\n')]),
    "log-no-intents": ("does not finish the open intents", [("    r.finish(out)\n", "")]),
    "log-all-intents": ("runs the intents that are done as well", [('and (INTENTS[it["type"]], it["id"]) not in done]', "]")]),
    "log-bui-written": ("finishes a map intent of an unwritten extent as one with data", [("(off, start, count, bool(fl & 1 << 30))", "(off, start, count, False)")]),
    "log-first-intent": ("finishes the first extent of an intent only", [('                for k in range(it["n"]):\n                    owner, start,', '                for k in range(min(1, it["n"])):\n                    owner, start,')]),
    "log-skip-dir_block": ("skips a logged block of folders of one block", [('        cell = self.get(it["blkno"], it["len"])\n        b = cell[0]\n', '        if it["blft"] == "dir_block":\n            return\n        cell = self.get(it["blkno"], it["len"])\n        b = cell[0]\n')]),
    "log-skip-dir_data": ("skips a logged block of the names of large folders", [('        cell = self.get(it["blkno"], it["len"])\n        b = cell[0]\n', '        if it["blft"] == "dir_data":\n            return\n        cell = self.get(it["blkno"], it["len"])\n        b = cell[0]\n')]),
    "log-skip-dir_free": ("skips a logged block of the free space of large folders", [('        cell = self.get(it["blkno"], it["len"])\n        b = cell[0]\n', '        if it["blft"] == "dir_free":\n            return\n        cell = self.get(it["blkno"], it["len"])\n        b = cell[0]\n')]),
    "log-skip-dir_leaf1": ("skips a logged block of the hash table of a folder", [('        cell = self.get(it["blkno"], it["len"])\n        b = cell[0]\n', '        if it["blft"] == "dir_leaf1":\n            return\n        cell = self.get(it["blkno"], it["len"])\n        b = cell[0]\n')]),
    "log-skip-dir_leafn": ("skips a logged block of the hash leaves of a large folder", [('        cell = self.get(it["blkno"], it["len"])\n        b = cell[0]\n', '        if it["blft"] == "dir_leafn":\n            return\n        cell = self.get(it["blkno"], it["len"])\n        b = cell[0]\n')]),
    "log-skip-da_node": ("skips a logged block of the nodes of hash trees", [('        cell = self.get(it["blkno"], it["len"])\n        b = cell[0]\n', '        if it["blft"] == "da_node":\n            return\n        cell = self.get(it["blkno"], it["len"])\n        b = cell[0]\n')]),
    "log-skip-attr_leaf": ("skips a logged block of attributes", [('        cell = self.get(it["blkno"], it["len"])\n        b = cell[0]\n', '        if it["blft"] == "attr_leaf":\n            return\n        cell = self.get(it["blkno"], it["len"])\n        b = cell[0]\n')]),
    "log-skip-attr_rmt": ("skips a logged block of long attribute values", [('        cell = self.get(it["blkno"], it["len"])\n        b = cell[0]\n', '        if it["blft"] == "attr_rmt":\n            return\n        cell = self.get(it["blkno"], it["len"])\n        b = cell[0]\n')]),
    "log-skip-btree": ("skips a logged block of trees", [('        cell = self.get(it["blkno"], it["len"])\n        b = cell[0]\n', '        if it["blft"] == "btree":\n            return\n        cell = self.get(it["blkno"], it["len"])\n        b = cell[0]\n')]),
    "log-skip-unknown": ("skips a logged block of no known kind", [('        cell = self.get(it["blkno"], it["len"])\n        b = cell[0]\n', '        if it["blft"] == "unknown":\n            return\n        cell = self.get(it["blkno"], it["len"])\n        b = cell[0]\n')]),
    "log-skip-rtbitmap": ("skips a logged block of the realtime bitmap", [('        cell = self.get(it["blkno"], it["len"])\n        b = cell[0]\n', '        if it["blft"] == "rtbitmap":\n            return\n        cell = self.get(it["blkno"], it["len"])\n        b = cell[0]\n')]),
    "log-skip-rtsummary": ("skips a logged block of the realtime summary", [('        cell = self.get(it["blkno"], it["len"])\n        b = cell[0]\n', '        if it["blft"] == "rtsummary":\n            return\n        cell = self.get(it["blkno"], it["len"])\n        b = cell[0]\n')]),
    "log-skip-dino": ("skips a logged block of new inodes", [('        cell = self.get(it["blkno"], it["len"])\n        b = cell[0]\n', '        if it["blft"] == "dino":\n            return\n        cell = self.get(it["blkno"], it["len"])\n        b = cell[0]\n')]),
    "log-four-headers": ("has room for four header blocks of a record", [('r["hblks"] = max(1, -(-size // 32768)) if self.v2 else 1', 'r["hblks"] = max(1, min(4, -(-size // 32768))) if self.v2 else 1')]),
    "log-stop-efi32": ("stops the replay at an intent with extents of 12 bytes", [("        cancel = {}\n        for t in log.transactions:\n",
        "        cancel = {}\n        cut = next((k for k, t in enumerate(log.transactions) if any(it['type'][:3] in ('efi', 'efd') and it.get('n') and len(it['regions'][0]) == 16 + 12 * it['n'] for it in t['items'])), None)\n"
        "        log.transactions = log.transactions[:cut]\n        for t in log.transactions:\n")]),
    "log-stop-parents": ("stops the replay at an intent for a parent pointer", [("        cancel = {}\n        for t in log.transactions:\n",
        "        cancel = {}\n        cut = next((k for k, t in enumerate(log.transactions) if any(it['type'] == 'attri' and it['regions'][0][24] in (4, 5, 6) for it in t['items'])), None)\n"
        "        log.transactions = log.transactions[:cut]\n        for t in log.transactions:\n")]),
    "log-stop-realtime": ("stops the replay at an item for realtime space that is not known", [("        cancel = {}\n        for t in log.transactions:\n",
        "        cancel = {}\n        cut = next((k for k, t in enumerate(log.transactions) if any(it['type'][-3:] == '_rt' for it in t['items'])), None)\n"
        "        log.transactions = log.transactions[:cut]\n        for t in log.transactions:\n")]),
    "log-stop-rtbitmap": ("stops the replay at a logged block of the realtime bitmap or summary", [("        cancel = {}\n        for t in log.transactions:\n",
        "        cancel = {}\n        cut = next((k for k, t in enumerate(log.transactions) if any(it['type'] == 'buf' and it.get('blft') in ('rtbitmap', 'rtsummary') for it in t['items'])), None)\n"
        "        log.transactions = log.transactions[:cut]\n        for t in log.transactions:\n")]),
    "log-32k": ("refuses a record of more than 32 KiB", [('0 < r["len"] <= (r["size"] if log.v2 else 32768)', '0 < r["len"] <= 32768')]),
    "log-two-cycles": ("takes a log whose blocks are all of one cycle for empty", [("        self.zeroed = not any(cyc)\n", "        self.zeroed = not any(cyc) or cyc[0] == cyc[-1]\n")]),
    "log-times-in-parts": ("turns the byte order of a logged time by halves", [("        parts = 2 if name in (\"atime\", \"mtime\", \"ctime\", \"crtime\") and not flags2 & 8 else 1\n", "        parts = 2 if name in (\"atime\", \"mtime\", \"ctime\", \"crtime\") else 1\n")]),
    "log-ids-as-is": ("copies the logged owner and group in the byte order of the log", [('or name in ("big_nextents", "nextents", "anextents"):', 'or name in ("big_nextents", "nextents", "anextents", "uid", "gid"):')]),
    "log-project-as-is": ("copies the logged project number in the byte order of the log", [('or name in ("big_nextents", "nextents", "anextents"):', 'or name in ("big_nextents", "nextents", "anextents", "projid_lo", "projid_hi"):')]),
    "log-small-counts": ("takes the logged extent counts from the small fields", [("((24, 8), (76, 4), (80, 2)) if flags2 & 16 else ((76, 4), (80, 2))", "((76, 4), (80, 2))"),
                         ("        if not flags2 & 16:\n            out[24:32] = bytes(8)\n",
                          "        out[24:32] = bytes(8)\n        if flags2 & 16:\n            out[24:32], out[76:82] = bytes(4) + out[76:80], bytes(2) + out[80:82] + bytes(2)\n"),
                         ('need("inode.blocks-none", ', 'need("inode.blocks-none", True or ')]),   # it has no check that compares the count with the blocks
    "log-ops-by-length": ("reads the operations of a record to its end, whatever their count", [('        for _ in range(r["num_logops"]):\n', "        for _ in range(1 << 20):\n")]),
    "log-lsn-alone": ("compares the sequence number of a block that belongs to another volume", [("lsn not in (0, NULL64) and uuid == v.meta_uuid and lsn", "lsn not in (0, NULL64) and lsn")]),
    "log-empty-free": ("refuses an intent to free no extent", [('            need("log.efi", len(b) in', '            need("log.efi", n and len(b) in')]),
    "log-done-alone": ("refuses a done item without its intent", [('        self.flush()\n        done = {', '        self.flush()\n        begun = {(INTENTS[it["type"]], it["id"]) for t in log.transactions for it in t["items"] if it["type"] in INTENTS}\n        need("log.done", all((it["type"], it["id"]) in begun for t in log.transactions for it in t["items"] if it["type"] in INTENTS.values()), "a done item alone")\n        done = {')]),
    "log-intent-data-fork": ("takes every intent for one of the data fork", [('v.maps.setdefault(owner, []).append((bool(fl >> 31),', "v.maps.setdefault(owner, []).append((False,")]),
    "log-unmount-ends": ("ends the replay at an unmount operation inside a transaction", [("                        self.op_facts.add(\"unmount_inside\")\n", "                        self.uncommitted = []\n                        for t in self.transactions:\n                            self.parse_items(t)\n                        return\n")]),
}
# readers that go by the hash tables or show access lists: the Right of xfs_checks.py without its checks, and one mistake
RIGHT_READERS = {
    "first-of-hash": ("takes the first entry with the hash and does not compare the name", [("                if b[p + 9:p + 9 + b[p + 8]] == name:\n", "                if True:\n")]),
    "stale-is-end": ("ends a search at a removed entry", [("                if not where:\n                    continue\n", "                if not where:\n                    break\n")]),
    "hash-signed": ("takes the bytes of a name as signed when it computes the hash", [("            return da_hash(name)\n", "            return da_hash([c - (c >> 7 << 8) for c in name])\n")]),
    "hash-as-written": ("hashes a name as it is written on a volume without case", [('        if not self.sb["versionnum"] & 0x4000:\n', "        if True:\n")]),
    "folder-one-node": ("goes down one level of nodes of a hash tree only", [("        for _ in range(6):\n", "        for _ in range(2):\n")]),
    "hash-ascii": ("folds only the letters A to Z on a volume without case", [("if 0x41 <= c <= 0x5A or 0xC0 <= c <= 0xD6 or 0xD8 <= c <= 0xDE:", "if 0x41 <= c <= 0x5A:")]),
    "any-case": ("compares the names of a folder without case", [('["entries"] if x == name), None)', '["entries"] if x.lower() == name.lower()), None)')]),
    "acl-as-in-memory": ("reads the entries of an access list as 8 bytes, as they are in memory", [("tag, who, perm = be(b, 4 + 12 * k, 4), be(b, 8 + 12 * k, 4), be(b, 12 + 12 * k, 2)", "tag, who, perm = be(b, 4 + 8 * k, 2), be(b, 8 + 8 * k, 4), be(b, 6 + 8 * k, 2)")]),
    "acl-no-names": ("drops the named users and groups of an access list", [('        v.need("acl.tag",', '        if tag in (2, 8):\n            continue\n        v.need("acl.tag",')]),
    "acl-no-default": ("shows the default list of a folder as its access list", [('b"SGI_ACL_DEFAULT": b"system.posix_acl_default"', 'b"SGI_ACL_DEFAULT": b"system.posix_acl_access"')]),
    "acl-perm-32": ("takes the padding of an access list entry for a part of its permissions", [("be(b, 12 + 12 * k, 2)", "(be(b, 12 + 12 * k, 2) | be(b, 14 + 12 * k, 2))")]),
    "acl-sorted": ("puts the entries of an access list in the order of their kinds", [("    for k in range(n):\n        tag, who", "    for k in sorted(range(n), key=lambda x: be(b, 4 + 12 * x, 4)):\n        tag, who")]),
    "acl-not-empty": ("refuses an access list without an entry", [("n >= 0 and len(b) == 4 + 12 * n and", "n > 0 and len(b) == 4 + 12 * n and"), ("    out = struct.pack(\"<I\", 2)\n", "    if n < 1:\n        raise Bad(\"an empty list\")\n    out = struct.pack(\"<I\", 2)\n")]),
    "hash-rotation": ("computes the hash of a name with another rotation", [("            return da_hash(name)\n", "            h = 0\n            for c in name:\n                h = c ^ (h << 5 | h >> 27) & 0xFFFFFFFF\n            return h\n")]),
    "folder-root-is-node": ("looks for a node at the root of a large folder's hash table and finds no name where it is a leaf", [("            kinds = (\"leaf1\",) if form == \"leaf\" else (\"node\", \"leafn\")\n", "            kinds = (\"leaf1\",) if form == \"leaf\" else (\"node\", \"leafn\")\n            if form == \"node\" and self.folder_block(i, fk, leaf_at, kinds)[0] == \"leafn\":\n                return None\n")]),
}


# These answer for the whole volume and not for a folder: (what it does wrong, patches, the answer it changes)
INODES, QUOTAS, STATE = "listed_inodes", "quotas_of", "log_state"
VOLUME_READERS = {
    "list-free": ("lists the inodes of a chunk without a look at its free mask", [("if holes >> (k // 4) & 1 or free >> k & 1:", "if holes >> (k // 4) & 1:"), ("                if not i.nlink:\n", "                if i.mode and not i.nlink:\n")], INODES),
    "list-no-holes": ("does not know that a chunk can have holes", [("sparse = \"spinodes\" in self.incompat", "sparse = False")], INODES),
    "list-always-holes": ("takes the free count of a chunk for a hole mask and its count", [("sparse = \"spinodes\" in self.incompat", "sparse = True")], INODES),
    "list-first-block": ("reads the first leaf of the inode tree only", [("                for i in range(n):\n                    visit(be(buf, hdr + maxptr * key", "                for i in range(min(n, 1)):\n                    visit(be(buf, hdr + maxptr * key")], INODES),
    "list-v4-header": ("uses version 4's header of a tree block", [("        hdr = 56 if self.v5 else 16\n        info =", "        hdr = 16\n        info =")], INODES),
    "list-metadata": ("lists the metadata files as the user's", [("                if i.metadata:\n                    continue\n", "")], INODES),
    "list-internal": ("lists the bitmap, the summary and the quota files as the user's", [("                if ino in own:\n                    continue\n", "")], INODES),
    "list-removed": ("lists removed files that wait in the unlinked lists", [("                if not i.nlink:\n                    continue\n", "")], INODES),
    "list-sector-512": ("looks for the group headers in sectors of 512 bytes", [("v.ag_base(ag) + 2 * v.ss, 512)", "v.ag_base(ag) + 1024, 512)")], INODES),
    "list-whole-groups": ("counts whole groups only", [("    for ag in range(s[\"agcount\"]):\n        agi =", "    for ag in range(s[\"dblocks\"] // s[\"agblocks\"]):\n        agi =")], INODES),
    "quota-from-block-0": ("reads the blocks of the quota file as if none were missing", [("        for off, start, count, _ in sorted(fk.extents):\n            for block", "        at = 0\n        for off, start, count, _ in sorted(fk.extents):\n            off, at = at, at + count\n            for block")], QUOTAS),
    "quota-31-in-a-block": ("counts 31 records in a block of 4096 bytes", [("        per = v.bs // 136\n        for off", "        per = v.bs // 132\n        for off")], QUOTAS),
    "quota-extents-only": ("knows a quota file with its map in the inode only", [("fk.format not in (\"extents\", \"btree\"):\n            raise Bad(f\"{kind} quota", "fk.format != \"extents\":\n            raise Bad(f\"{kind} quota")], QUOTAS),
    "quota-first-record": ("reads the first record of each block only", [("                for k in range(per):\n                    b, n", "                for k in range(1):\n                    b, n")], QUOTAS),
    "quota-first-block": ("reads the first block of the quota file only", [("        for off, start, count, _ in sorted(fk.extents):\n            for block in range(count):", "        for off, start, count, _ in sorted(fk.extents)[:1]:\n            for block in range(1):")], QUOTAS),
    "quota-user-file": ("reads the users' file for every type", [("    for kind, ino in quota_files(v).items():\n", "    for kind, ino in ((k, quota_files(v).get(\"user\", n)) for k, n in quota_files(v).items()):\n")], QUOTAS),
    "quota-by-superblock": ("looks for the quota files in the superblock only", [("    if v.metadir:\n        top", "    if False:\n        top")], QUOTAS),
    "quota-by-folder": ("looks for the quota files in the metadata folder only", [("    files = {\"user\": s[\"uquotino\"]", "    if v.v5:\n        return {}\n    files = {\"user\": s[\"uquotino\"]")], QUOTAS),
    "quota-shared-slot": ("takes the projects' file from the slot of the groups, as in version 4", [("    if s[\"qflags\"] & 8 and not v.v5:", "    if s[\"qflags\"] & 8:")], QUOTAS),
    "quota-group-slot": ("takes the shared slot of version 4 for the groups' file always", [("    if s[\"qflags\"] & 8 and not v.v5:", "    if False:")], QUOTAS),
    "quota-v5-flags": ("reads the flags of version 4 by version 5's names", [("    q = v.sb[\"qflags\"]\n    if v.v5:", "    q = v.sb[\"qflags\"]\n    if True:")], QUOTAS),
    "quota-v4-flags": ("reads the flags of version 5 by version 4's names", [("    q = v.sb[\"qflags\"]\n    if v.v5:", "    q = v.sb[\"qflags\"]\n    if False:")], QUOTAS),
    "quota-file-is-on": ("takes quota for on where a quota file is", [("    for kind, ino in quota_files(v).items():\n", "    for kind, ino in quota_files(v).items():\n        out.setdefault(kind, {\"state\": [True, True, True]})\n")], QUOTAS),
    "quota-counted-is-enforced": ("takes quota that is counted for enforced", [("{k: [bool(q & b) for b in w] for k", "{k: [bool(q & w[0]), bool(q & w[0]), bool(q & w[2])] for k")], QUOTAS),
    "quota-file-0": ("takes 0 for the number of a quota file", [("if n not in (0, NULL64)}", "if n != NULL64}")], QUOTAS),
    "quota-seconds": ("reads every timer as seconds", [("d[x] * 4 if n and d[\"type\"] & 0x80 else d[x]", "d[x]")], QUOTAS),
    "quota-volume-bigtime": ("reads every timer in units of 4 seconds when the volume has the feature", [("d[x] * 4 if n and d[\"type\"] & 0x80 else d[x]", "d[x] * 4 if n and \"bigtime\" in v.incompat else d[x]")], QUOTAS),
    "quota-root-bigtime": ("reads the grace periods in units of 4 seconds too", [("d[x] * 4 if n and d[\"type\"] & 0x80 else d[x]", "d[x] * 4 if \"bigtime\" in v.incompat and (not n or d[\"type\"] & 0x80) else d[x]")], QUOTAS),
    "quota-root-expiry": ("takes the grace periods of id 0 for the end of one", [("end if not n or not end else when", "end if not end else when")], QUOTAS),
    "quota-timer-32": ("keeps the end of a grace period in 32 bits", [("d[x] * 4 if n and d[\"type\"] & 0x80 else d[x]", "d[x] * 4 & NULL32 if n and d[\"type\"] & 0x80 else d[x]")], QUOTAS),
    "quota-signed": ("reads counts and limits as signed", [("                    o = {x: d[x] for x in (\"bcount\"", "                    o = {x: d[x] - (d[x] >> 63 << 64) for x in (\"bcount\"")], QUOTAS),
    "quota-id-31": ("takes a user number above 2147483647 for none", [("                    if any(o.values()):", "                    if n < 1 << 31 and any(o.values()):")], QUOTAS),
    "quota-with-limits": ("leaves out who has no limit", [("                    if any(o.values()):", "                    if any(w for x, w in o.items() if \"limit\" in x):")], QUOTAS),
    "quota-no-realtime": ("leaves out the use and the limits of realtime space", [("                    if any(o.values()):", "                    o = {x: 0 if x[:3] == \"rtb\" else w for x, w in o.items()}\n                    if any(o.values()):")], QUOTAS),
    "quota-over-is-damage": ("refuses a record whose use is above its hard limit", [("                    if any(o.values()):", "                    if 0 < d[\"blk_hardlimit\"] < d[\"bcount\"] or 0 < d[\"ino_hardlimit\"] < d[\"icount\"]:\n                        raise Bad(f\"{kind} {n} is above its limit\")\n                    if any(o.values()):")], QUOTAS),
    "quota-type-is-one-bit": ("refuses a record with the bigtime bit in its type", [("                    d = fields(DQUOT, b)\n                    o =", "                    d = fields(DQUOT, b)\n                    if d[\"type\"] & 0x80:\n                        raise Bad(f\"{kind} {n}: type {d['type']:#x}\")\n                    o =")], QUOTAS),
    "quota-needs-folder": ("refuses a volume whose flags are set and that has no quota folder", [("        there = dict(names_plain(v, top[b\"quota\"])) if b\"quota\" in top else {}\n", "        there = dict(names_plain(v, top[b\"quota\"])) if s[\"qflags\"] or b\"quota\" in top else {}\n")], QUOTAS),
    "state-no-unmount": ("does not know the unmount record", [("r[\"num_logops\"] == 1 and bool(ops[0][\"flags\"] & 0x20)", "False")], STATE),
    "state-no-wrap": ("does not take the end of the log for its start: the head lies outside, and the log is dirty", [("        self.clean = len(ops) >= 1 and ", "        self.clean = r[\"bno\"] + r[\"hblks\"] + r[\"dblks\"] < n and len(ops) >= 1 and ")], STATE),
    "state-tail-cycle": ("takes a log whose tail is of an earlier cycle than its head for dirty", [("        self.clean = len(ops) >= 1 and ", "        self.clean = tail_lsn >> 32 == r[\"cycle\"] and len(ops) >= 1 and ")], STATE),
    "state-one-header": ("takes one header block for every record", [LOG_READERS["log-one-header"][1][0]], STATE),
    "state-by-place": ("takes the record that lies last in the log for the newest", LOG_READERS["log-by-place"][1], STATE),
    "state-in-data": ("looks for an external log in the data device", LOG_READERS["log-in-data"][1], STATE),
    "state-signed": ("reads a cycle number as signed", [("for r in self.records if r[\"cycle\"])", "for r in self.records if 0 < r[\"cycle\"] < 1 << 31)")], STATE),
    "state-crc-first": ("checks the unmount record's checksum before it sees that the log is clean", [("            if whole and not self.torn and r[\"num_logops\"] == 1:", "            if False:")], STATE),
    "state-size": ("refuses a record longer than its size field says", [("            whole = all(", "            whole = r[\"len\"] <= (r[\"size\"] or 32768) and all(")], STATE),
    "state-empty-is-damage": ("takes a log of zeros for damage", [("        if self.zeroed or self.first_zero:\n", "        if self.zeroed:\n            raise Bad(\"no log\")\n        if self.first_zero:\n")], STATE),
    "state-format": ("refuses a record that is not of its own machine's format", [("            whole = all(", "            whole = r[\"fmt\"] == 1 and all(")], STATE),
    "state-version": ("expects the record version that the superblock says", [("            whole = all(", "            whole = r[\"version\"] == (2 if self.v2 else 1) and all(")], STATE),
    "state-h-len": ("refuses a record whose length is not of whole blocks", [("            whole = all(", "            if r[\"len\"] % BB:\n                raise Bad(\"a record of a part of a block\")\n            whole = all(")], STATE),
}
# Refuses what Linux reads: its error is "too strict". Another reader's error comes from bytes it read wrongly: it loses data ("other data").
REFUSES = {"empty-folder-is-damage", "inode-1-unknown", "rt-whole-extents", "state-h-len", "value-lsn-null", "no-attributes-is-damage", "node-of-two", "short-offsets", "device-zero", "acl-not-empty", "log-strict-tail", "log-reserved", "log-old-types",
           "log-meta-uuid", "log-no-quotaoff", "log-32k", "log-empty-free", "log-done-alone", "log-inode-56", "quota-over-is-damage", "quota-type-is-one-bit",
           "quota-needs-folder", "state-crc-first", "state-size", "state-empty-is-damage", "state-format", "state-version"}


def kind_of(name, got):
    return got and ("other data" if name not in REFUSES else got)


def answer(m, v, name):
    """What a reader says of the whole volume, for the question of VOLUME_READERS[name]."""
    try:
        return getattr(m, VOLUME_READERS[name][2])(v)
    except (m.Bad, struct.error, IndexError, KeyError, TypeError, ValueError, ArithmeticError, UnboundLocalError) as e:
        return {"error": f"{type(e).__name__}: {e}"}


def answers_differ(a, b):
    return "" if a == b else "too strict" if "error" in b else "other data"


class Loose(frozenset):
    """The names of all checks: a reader that makes none. The names of other ways to read (`way....`) are not among them."""

    def __contains__(self, name):
        return not name.startswith("way.")


STORED = {"log-words": "does not put the saved first words of the log's blocks back"}


def module(name=None):
    text = (COMMON / "xfs_disk.py").read_text(encoding="utf-8") + READ
    for old, new in READERS[name][1] if name in READERS else ():
        if text.count(old) != 1:
            raise SystemExit(f"wrong-readers: {name}: its text stands {text.count(old)} times in the reader: {old!r}")
        text = text.replace(old, new)
    text += CHECKS.read_text(encoding="utf-8").split('"""', 2)[2]
    late = {**LOG_READERS, **RIGHT_READERS, **VOLUME_READERS}
    for old, new in late[name][1] if name in late else ():
        if text.count(old) != 1:
            raise SystemExit(f"wrong-readers: {name}: its text stands {text.count(old)} times in the reader: {old!r}")
        text = text.replace(old, new)
    m = types.ModuleType(f"xfs_disk_{name or 'right'}")
    m.__file__ = str(COMMON / "xfs_disk.py")
    exec(compile(text, name or "right", "exec"), m.__dict__)
    return m


def tree(m, v, ino, path=b"", inodes=None):
    """{path: what it shows, or its error} under a folder; an unreadable folder has no names. `inodes`: keep the numbers there."""
    seen = {}   # the files read so far: another name of one shows the same
    out, todo, errors = {}, [(path, ino, ())], (m.Bad, struct.error, IndexError, KeyError, TypeError, ValueError, ArithmeticError, UnboundLocalError)
    while todo:
        p, n, above = todo.pop()
        if inodes is not None:
            inodes[p] = n
        if n in above:   # only a wrong reader comes back to a folder it is in
            out[p] = {"error": "a loop"}
            continue
        if n in seen:
            out[p] = seen[n]
            continue
        try:
            if n is None:
                raise m.Bad("the name is listed and not found")
            out[p] = m.object_of(v, n, LIMIT)
            if out[p]["type"] != "dir":
                seen[n] = out[p]
                continue
        except errors as e:
            out[p] = seen[n] = {"error": f"lstat: {e}"}
            continue
        try:
            names = m.names_of(v, n) if out[p]["type"] == "dir" and len(above) < 12 else []
            todo += [(p + b"/" + name, i, (*above, n)) for name, i in names]
        except errors as e:
            out[p]["error"] = "; ".join([*filter(None, [out[p].get("error")]), f"readdir: {e}"])
        if len(out) > 100000:
            raise SystemExit("wrong-readers: a tree without an end")
    return out


def raw_of(x, key):
    r = x.get(key + "_raw")
    return bytes.fromhex(r) if r else x[key].encode("utf-8", "surrogateescape") if isinstance(x.get(key), str) else None


def view_of(path):
    """{path: the view's line in object_of's form}; a field the view does not have is left out."""
    out = {}
    for x in map(json.loads, path.read_text(encoding="utf-8").splitlines()):
        if not x.get("path"):
            continue
        o = {"type": x["type"], "size": x.get("size"), "nlink": x.get("nlink"), "mtime": x.get("mtime"), "projid": x.get("xfs:projid"), "target": raw_of(x, "target"),
             "mode": int(x["mode_octal"], 8) & 0o7777 if x.get("mode_octal") else None, "rdev": x.get("xfs:rdev"), "ino": x.get("object"),
             "uid": (x.get("owner") or {}).get("uid"), "gid": (x.get("owner") or {}).get("gid"), "content": (x.get("content") or {}).get("sha256"), "holes": (x.get("content") or {}).get("holes")}
        if x["type"] not in ("chardev", "blockdev"):
            o["rdev"] = None
        if x.get("xfs:xflags") is not None:   # hasattr is no flag of the inode; the driver sets casefold on every one of a case-insensitive volume
            o["flags"] = sorted(set(x["xfs:xflags"]) - {"hasattr", "unknown_0x40000"})
        if x["type"] == "dir" or (x.get("errors") or {}) or (x.get("size") or 0) > LIMIT:
            o["content"] = o["holes"] = None
        at = raw_of(dict(x, path_raw=None), "path")
        if x.get("name_raw"):
            at = at.rsplit(b"/", 1)[0] + b"/" + bytes.fromhex(x["name_raw"])
        o.update({k: x.get(k) for k in ("atime", "ctime", "btime")})
        # a file whose map cannot be read fails at the search for its holes, before a read
        o["fails"] = sorted({"read" if e == "seek" else e for e in x.get("errors") or {}} & {"read", "readdir", "readlink", "lstat", "listxattr"})
        o = {k: w for k, w in o.items() if w is not None}
        if not {"xattrs", "listxattr"} & set(x.get("errors") or {}):
            o["xattrs"] = {bytes.fromhex(a["name_raw"]) if a and a.get("name_raw") else k.encode("utf-8", "surrogateescape"): a and a["sha256"]
                           for k, a in (x.get("xattrs") or {}).items()}   # None: the driver could not read the value
        out[at] = o
    return out


def known(name):
    """The settled differences between Linux and the right reader on an image (against-linux.py)."""
    p = ROOT / "catalog/xfs/linux-differs.tsv"
    return {x.split("\t")[1] for x in p.read_text(encoding="utf-8").splitlines()[1:] if x.split("\t")[0] == name} if p.is_file() else set()


def replays(slug):
    """Whether the image's view is that of a mount that replayed the log: the manifest's mount has no norecovery."""
    p = ROOT / "images/xfs" / f"{slug}.manifest.json"
    return p.is_file() and "norecovery" not in json.loads(p.read_text(encoding="utf-8"))["views"][0]["mount"]


def label(path):
    with open(path, encoding="utf-8") as f:
        v = json.loads(f.readline())["volume"]
        return v.get("label"), v.get("xfs:statfs_blocks")


def differences(view, seen, inodes, m, v, under=b"/cases"):
    """How the right reader's objects under a folder differ from the view."""
    out = []
    for p in sorted(set(view) | set(seen)):
        if not p.startswith(under):
            continue
        a, b = view.get(p), seen.get(p)
        if a is None or b is None:
            out.append(f"{p.decode(errors='replace')}: only in the {'reader' if a is None else 'view'}")
            continue
        fails = sorted(x.split(": ")[0] for x in b.get("error", "").split("; ") if x.split(": ")[0] in ("read", "readdir", "readlink", "lstat", "listxattr"))
        if b.get("error") == "a loop":   # a folder inside itself: Linux does not open it by its second name
            fails = ["lstat", "readdir"]
        if "lstat" in fails and "lstat" in a.get("fails", []):   # the driver could not open it at all: what else fails there is no other fact
            continue
        if fails != a.get("fails", []):
            out.append(f"{p.decode(errors='replace') or '/'}: Linux fails {a.get('fails', [])}, the reader {fails} {b.get('error', '')}")
        elif "lstat" not in fails:
            if "content" in a and "content" in b and a.get("holes"):
                try:
                    b = dict(b, content=m.data_of(v, v.inode(inodes[p]), LIMIT, a.get("holes") or ()))
                except m.Bad as e:
                    b = dict(b, content=str(e))
            b = {k: 65534 if k in ("uid", "gid") and w == 0xFFFFFFFF else w for k, w in b.items()}   # the driver shows the invalid id so
            bad = [k for k in a if k not in ("ino", "holes", "fails", *(k for k, c in (("content", "read"), ("target", "readlink"), ("xattrs", "listxattr")) if c in fails)) and a[k] != b.get(k)] + (["ino"] if a.get("ino") not in (None, inodes.get(p)) else [])
            if bad:
                out.append(f"{p.decode(errors='replace') or '/'}: {', '.join(f'{k} {str(a[k])[:60]} / {str(b.get(k, b))[:80]}' for k in bad[:2])}")
    return out


def forgotten_words(m, v):
    """Inode numbers whose last logged version differs when the first words of the log's blocks stay as they lie; all of them (None) when an
    operation header does."""
    class Forgetful(m.Log):
        def ops(self, r):
            out, data = super().ops(r)
            raw, pos = self.span(r["bno"] + r["hblks"], r["dblks"])[:r["len"]], 0
            for o in out:
                start, d = pos + 12, bytearray(o["data"])
                for b in range(-(-start // 512) * 512, start + len(d), 512):
                    n = min(4, start + len(d) - b)
                    d[b - start:b - start + n] = raw[b:b + n]
                o["data"], pos = bytes(d), start + o["len"]
            return out, data
    good, bad, last = m.Log(v), Forgetful(v), {}
    for t, u in zip(good.transactions, bad.transactions):
        i = 1
        for it in t["items"]:
            if it["type"] == "inode":
                last[it["ino"]] = it["regions"][1:] != u["regions"][i + 1:i + it["count"]]
            i += it["count"]
    return {n for n, changed in last.items() if changed}


def disks_of(slug, work, fl, tl):
    """A stored fixture unpacked under `work`: its data disk, external log and realtime device (None where it has none), as Volume takes them."""
    build = json.loads((ROOT / "images/xfs" / f"{slug}.build.json").read_text(encoding="utf-8"))
    disks = {}
    for n in range(8):
        stored = fl.image_dir("xfs") / f"{slug}-img{n}.vhdx"
        if fl.is_kept(stored):
            disks["data" if n == 0 else tl.sibling_role("xfs", build, n)] = str(work / f"{n}.dd")
            fl.unpack_image(stored, work / f"{n}.dd")
    return disks["data"], disks.get("log"), disks.get("realtime")


def replayed_tree(m, disks, work):
    """(tree, (label, blocks, groups, realtime groups)) after the replay of the module's reader; an error of the whole volume at the path b""."""
    shutil.copyfile(disks[0], work / "replayed.dd")
    signal.signal(signal.SIGALRM, too_long)
    signal.alarm(900)
    try:
        v = m.recovered(str(work / "replayed.dd"), *disks[1:])
        return tree(m, v, v.sb["rootino"]), (str(v.sb["fname"]), v.sb["dblocks"], v.sb["agcount"], v.sb["rgcount"])
    except (Exception, SystemExit) as e:  # noqa: BLE001: whatever stops it, the volume is not read
        return {b"": {"error": f"{type(e).__name__}: {e}"}}, None
    finally:
        signal.alarm(0)


def too_long(*_):
    raise RuntimeError("no end")


def outcome(sound, seen, under):
    """What a wrong reader shows under a folder (or of the volume): "" (the same), "other data" (something differs and is no error), "too strict"
    (every difference is an error, and below one). kind_of() then says which readers may be called strict."""
    if under == "volume":
        return "" if sound[1] == seen[1] else "other data" if seen[1] else "too strict"
    if b"" in seen[0] and "error" in seen[0][b""] and len(seen[0]) == 1:
        return "too strict"
    return tree_outcome(*({p: o for p, o in t[0].items() if p == under or p.startswith(under + b"/")} for t in (sound, seen)))


def tree_outcome(a, b):
    wrong = [p for p in {**a, **b} if a.get(p) != b.get(p)]
    bad = {p for p in b if "error" in b[p] and "error" not in a.get(p, {})}
    below = lambda p: p in bad or any(p[:n] in bad for n, x in enumerate(p) if x == 0x2F)  # noqa: E731  (in one of bad, or that itself)
    return "" if not wrong else "other data" if any(not below(p) for p in wrong) else "too strict"


def folders_of(slug, fl):
    """folder(case, paths): the path of the case's folder among `paths` of the image, which keeps the name of the day it was built (names.tsv)."""
    p = ROOT / "images" / "xfs" / f"{slug}.build.json"
    build = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {"catalog": "xfs"}
    rows = sorted(fl.case_names(build), key=lambda r: (r["new_image"] != slug, r["reason"].startswith("merged")))   # the case's own folder on this disk first

    def folder(case, paths):
        names = [b"/cases/" + n.encode() for n in fl.case_folder(build, case, rows)]
        return next((f for f in names if f in paths), b"/cases/" + case.encode())
    return folder


def prove(slug, everything, fl, tl):
    design = json.loads((ROOT / "catalog" / "xfs" / "designs" / f"{slug}.json").read_text(encoding="utf-8"))
    images, shows = ROOT / "images" / "xfs", design.get("shows") or {}
    aimed = {c for s in design["steps"] for c in s.get("case") or []}
    named = {c: re.match(r"\[([A-Za-z0-9_|@-]+)\] ", t) for c, t in shows.items() if c in aimed}
    named = {c: m.group(1).split("|") for c, m in named.items() if m}
    for c, names in named.items():
        for n in names:
            if n.split("@")[0] not in {**READERS, **RIGHT_READERS, **LOG_READERS, **VOLUME_READERS, **STORED} or "@volume" in n and n.split("@")[0] not in LOG_READERS:
                raise SystemExit(f"wrong-readers: {slug} {c}: no reader {n!r}")
    counts = {"proven": 0, "judged": len(aimed) - len(named), "bad": 0}
    if not named and not everything:
        return counts, []
    work = Path(WORK) / slug
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    out = []
    try:
        disks = disks_of(slug, work, fl, tl)
        open_ = lambda m: m.Volume(*disks)  # noqa: E731  (a wrong reader has none of the checks: its error is its own)
        right, view = module(), view_of(images / f"{slug}.view.jsonl")
        inodes, refuses = {}, json.loads((ROOT / "catalog/xfs/designs" / f"{slug}.json").read_text(encoding="utf-8")).get("refuses")
        try:
            v = right.Right(*disks)
        except right.Refused:
            if not refuses:
                raise
            v = right.Right(*disks, skip=Loose(), mount=False)   # Linux refuses it too before the replay: only what follows the log is compared
        seen = tree(right, v, v.sb["rootino"], inodes=inodes)
        after = replays(slug)
        shown, theirs, at = seen, inodes, v   # what the view has to be: of a dirty log, the tree after the replay
        if after and view and not refuses:
            shutil.copyfile(disks[0], work / "replayed.dd")
            at, theirs = right.recovered(str(work / "replayed.dd"), *disks[1:]), {}
            shown = tree(right, at, at.sb["rootino"], inodes=theirs)
        if view and not refuses:
            bad = [x for x in differences(view, shown, theirs, right, at) if " ".join(x.split()) not in known(slug)]
            if bad:
                counts["bad"] += len(bad)
                return counts, [f"{slug}: the right reader differs from the view in {len(bad)} objects: " + " / ".join(bad[:4])]
        elif not refuses and not after:   # after a replay that Linux refuses there is nothing to compare
            out.append(f"{slug}: no view to compare the right reader with")
        seen = tree(right, open_(right), v.sb["rootino"])   # without the checks, as the wrong readers
        folder = folders_of(slug, fl)
        folders = {c: folder(c, inodes) for c in aimed}
        below = lambda t, f: {p: o for p, o in t.items() if p == f or p.startswith(f + b"/")}  # noqa: E731
        after = after and view   # nothing after a replay that Linux refuses
        words = forgotten_words(right, v) if after and (everything or any(n.startswith("log-words") for x in named.values() for n in x)) else set()
        found, names = collections.defaultdict(list), sorted({n for x in named.values() for n in x}) if not everything else [*READERS, *RIGHT_READERS, *VOLUME_READERS, *STORED, *(LOG_READERS if after else ())]
        sound = replayed_tree(right, disks, work) if any(n.split("@")[0] in LOG_READERS for n in names) else None   # a clean log too: a wrong reader may replay a torn record
        for name in names:
            name, at = name.split("@") if "@" in name else (name, None)
            asked = f"{name}@{at}" if at else name
            if name in LOG_READERS:
                w = replayed_tree(module(name), disks, work)
                for c, f in folders.items():
                    if (everything or asked in named.get(c, ())) and outcome(sound, w, "volume" if at == "volume" else folder(at, sound[0]) if at else f):
                        found[c].append(asked)
                continue
            if name in VOLUME_READERS:
                w = module(name)
                if answers_differ(answer(right, right.Volume(*disks), name), answer(w, w.Volume(*disks), name)):
                    for c in aimed:
                        if everything or asked in named.get(c, ()):
                            found[c].append(asked)
                continue
            if name in RIGHT_READERS:
                base, w = right.Right(*disks, skip=Loose(), mount=False), module(name).Right(*disks, skip=Loose(), mount=False)
                for c, f in folders.items():
                    f = folder(at, inodes) if at else f
                    if f in inodes and (everything or asked in named.get(c, ())) and tree(right, base, inodes[f], f) != tree(module(name), w, inodes[f], f):
                        found[c].append(asked)
                continue
            m = module(name) if name in READERS else None
            try:
                w = open_(m) if m else None
            except Exception:   # the mistake already breaks the superblock: wrong for every object
                w = None
            for c, f in folders.items():
                if not everything and asked not in named.get(c, ()):
                    continue
                f = folder(at, inodes) if at else f
                if f not in inodes and name in READERS:
                    continue
                if name == "log-words":
                    wrong = bool(after) and any(o.get("ino") in words for o in below(after, f).values())
                else:
                    wrong = w is None or (below(tree(m, w, w.sb["rootino"]), f) if name.startswith("root-is") else tree(m, w, inodes[f], f)) != below(seen, f)
                if wrong:
                    found[c].append(asked)
        if everything:
            return counts, out + [f"{slug} {c}: {' '.join(found[c]) or '-'}" for c in sorted(aimed)]
        for c, want in sorted(named.items()):
            miss = [n for n in want if n not in found[c]]
            counts["bad" if miss else "proven"] += 1
            out += [f"{slug}: not shown {c} [{n}]: {({**READERS, **RIGHT_READERS, **LOG_READERS, **VOLUME_READERS}.get(n.split("@")[0]) or [STORED.get(n.split("@")[0])])[0]}, and the folder reads the same" for n in miss]
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return counts, out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slugs", nargs="*")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    if a.list:
        print("\n".join(f"{n}: {(t if isinstance(t, str) else t[0])}" for n, t in {**READERS, **RIGHT_READERS, **LOG_READERS, **VOLUME_READERS, **STORED}.items()))
        return 0
    if os.name == "nt":
        rel = Path(__file__).resolve().relative_to(ROOT).as_posix()
        return subprocess.run(["wsl.exe", "-d", "Ubuntu", "-u", "root", "--cd", str(ROOT), "-e", "nice", "-n", "19", "python3", rel, *sys.argv[1:]],
                              stdout=sys.stdout, stderr=sys.stderr, creationflags=subprocess.CREATE_NO_WINDOW).returncode
    sys.path.insert(0, str(COMMON))
    import fixturelib as fl
    import tally as tl
    total, bad = collections.Counter(), 0
    for slug in a.slugs:
        counts, lines = prove(slug, a.all, fl, tl)
        total.update(counts)
        print("\n".join(lines), end="\n" if lines else "", flush=True)
    if not a.all:
        print(f"wrong-readers: {total['proven']} lines proven, {total['judged']} judged, {total['bad']} wrong")
    return 1 if total["bad"] else 0


if __name__ == "__main__":
    sys.exit(main())
