#!/usr/bin/env python3
"""Holds every design against its records: what a record's `build` and `requires` put on the disk, and the image does not have.

    record-departures.py [--all] [-j N] [SLUG or pattern ...]

Reads the stored images, each unpacked and deleted; of a design without one, or changed since (finished.py --stale), only the options of mkfs.xfs are compared, with the design's. A case agrees with
its record when every option of `requires` holds and one of the record's routes is wholly there: a writer with the mkfs.xfs options it names (read from the
superblock where that tells it) and work of the design for that case, or each edit's bytes at the place it names. The places: superblocks and group headers by
number, inodes and forks of the case's folder, dquots by number, and any block, log record, operation or log item of the named kind; all edits of one
structure have to lie in the same one; what more than three others have too is `by hand`. What departs is held against `catalog/xfs/departures.tsv` (record, image or *, why): a line there settles it. A place
or value in words is a departure too, `by hand`, with what the nearest structure holds. --all prints the settled ones as well. Planned cases that no design has are named. Exit 1 when one is not
settled. In WSL, from the repository root. Python 3.9+, standard library only."""
import argparse
import concurrent.futures
import fnmatch
import json
import os
import re
import shutil
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
os.environ["CORPUS_FS"] = "xfs"
sys.path[:0] = [str(HERE), str(ROOT / "tools/corpus/phase2"), str(ROOT / "tools/corpus/common")]
CATALOG, WORK = ROOT / "catalog/xfs", Path("/root/xfs-wrong/departures")
IGNORED = {"file", "name", "size@d", "size@r", "size@l", "noalign", "autofsck", "uuid", "bdev", "concurrency", "unsupported"}
LITTLE = re.compile(r"_log_format|xfs_log_dinode|xfs_trans_header|log_item|_log_iovec|xfs_icreate_log(?!.)")


def options(words):
    """{(option letter, key): value} of mkfs.xfs words, given as a command, as "-m crc=1" or as {"option": "mkfs.xfs:-m", "value": "crc=1"}."""
    flat, out, now = [], {}, None
    for w in words or []:
        if isinstance(w, dict):
            if "option" in w and str(w["option"]).startswith("mkfs.xfs:"):
                flat += [w["option"].split(":", 1)[1], str(w.get("value", ""))]
            elif len(w) == 1 and next(iter(w)).startswith("-"):
                flat += [next(iter(w)), str(next(iter(w.values())))]
        else:
            flat += str(w).replace("mkfs.xfs:", "").split()
    for w in flat:
        if re.fullmatch(r"-[a-zA-Z]", w):
            now = w[1]
        elif w.startswith("--") or w.startswith("mkfs.xfs"):
            now = None
        elif now in ("m", "b", "d", "i", "l", "n", "r", "s"):
            for p in w.strip(",;").split(","):
                k, _, v = p.partition("=")
                if re.fullmatch(r"[a-z0-9_]+", k):
                    out[now, k] = v if _ else "1"
            now = None
        elif now == "L":
            out["L", "label"], now = w, None
        else:
            now = None
    return out


def number(text, bs=4096):
    """The number of a value as mkfs.xfs reads it."""
    m = re.fullmatch(r"(0x[0-9a-fA-F]+|\d+)([bskmgtpe]?)", str(text).lower())
    return int(m[1], 0) * {"": 1, "b": bs, "s": 512}.get(m[2], 1 << 10 * ("kmgtpe".find(m[2]) + 1) if m[2] in "kmgtpe" and m[2] else 1) if m else None


def on_disk(v):
    """What the superblock says of the options."""
    s, two = v.sb, set(v.features2)
    b = lambda x: int(bool(x))  # noqa: E731
    try:
        inherit = b("rtinherit" in v.inode(s["rootino"]).flags)
    except Exception:  # noqa: BLE001
        inherit = None
    qf = s["qflags"]
    return {("m", "crc"): b(v.v5), ("m", "finobt"): b("finobt" in v.ro), ("m", "rmapbt"): b("rmapbt" in v.ro), ("m", "reflink"): b("reflink" in v.ro), ("m", "inobtcount"): b("inobtcnt" in v.ro),
            ("m", "bigtime"): b("bigtime" in v.incompat), ("m", "metadir"): b(v.metadir), ("b", "size"): v.bs, ("s", "size"): s["sectsize"], ("i", "size"): v.isize, ("i", "maxpct"): s["imax_pct"],
            ("i", "sparse"): b("spinodes" in v.incompat), ("i", "projid32bit"): b(v.v5 or "projid32" in two), ("i", "nrext64"): b("nrext64" in v.incompat), ("i", "exchange"): b("exchrange" in v.incompat),
            ("n", "size"): v.dirblk, ("n", "ftype"): b(v.ftype), ("n", "parent"): b("parent" in v.incompat), ("n", "version"): "ci" if s["versionnum"] & 0x4000 else 2, ("l", "version"): 2 if s["versionnum"] & 0x400 else 1,
            ("l", "lazy-count"): b(v.v5 or "lazysbcount" in two), ("l", "internal"): b(s["logstart"]), ("l", "logdev"): b(not s["logstart"]), ("l", "file"): None, ("d", "agcount"): s["agcount"], ("d", "rtinherit"): inherit, ("r", "rgsize"): s["rgextents"] * s["rextsize"] * v.bs if s["rgcount"] else None,
            ("d", "agsize"): s["agblocks"] * v.bs, ("d", "sunit"): s["unit"] * v.bs // 512, ("d", "swidth"): s["width"] * v.bs // 512, ("r", "rtdev"): b(s["rblocks"]), ("r", "extsize"): s["rextsize"] * v.bs,
            ("r", "zoned"): b("zoned" in v.incompat), ("r", "rgcount"): s["rgcount"], ("r", "start"): s["rtstart"] * v.bs, ("m", "uquota"): b(qf & 1), ("m", "gquota"): b(qf & 0x40 or not v.v5 and qf & 0x30 and not qf & 8),
            ("m", "pquota"): b(qf & 8), ("L", "label"): s["fname"], ("l", "size"): s["logblocks"] * v.bs, ("l", "sunit"): max(s["logsunit"], 1) // 512 if s["logsunit"] > 1 else 0, ("l", "su"): s["logsunit"], ("d", "su"): s["unit"] * v.bs, ("d", "sw"): s["width"] // (s["unit"] or 1), ("l", "sectsize"): s["logsectsize"] or 512}


def missing(want, design, disk):
    """The options that neither the superblock nor the design has."""
    out, bs = [], (disk or {}).get(("b", "size"), number(design.get(("b", "size"), "4096")) or 4096)
    for (o, k), val in want.items():
        if k in IGNORED or f"{k}@{o}" in IGNORED or "<" in val and o != "r" or val in ("$", "N"):
            continue
        have = (disk or {}).get((o, k))
        if k in ("uquota", "gquota", "pquota") and not have:   # on by a mount of the build, and off again at its end
            have = None
        said = design.get((o, k))
        if have is None:
            have = said
        if have is None and o == "r" and any(a == "r" for a, _ in design) or k in ("logdev", "rtdev") and have:
            continue
        if "|" in val and str(have) in val.split("|"):
            continue
        a, b = number(val, bs), number(have, bs)
        if have is None:
            out.append(f"-{o} {k}={val} is not given")
        elif not (str(val) == str(have) or a is not None and a == b):
            out.append(f"-{o} {k}={val}, the image has {have}")
    return out


def value(e, little):
    """The bytes of an edit's value, or None when it is said in words."""
    v, n = e.get("value"), e.get("size")
    if not isinstance(n, int):
        return None
    order = "little" if little else "big"
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, int):
        return (v & (1 << 8 * n) - 1).to_bytes(n, order)
    v = str(v).strip()
    m = re.fullmatch(r"fill:? ?:?(0x[0-9a-fA-F]{1,2})[ :x]*(\d+)", v)
    if m:
        return bytes([int(m[1], 16)]) * n
    m = re.match(r"(-?(?:0x[0-9a-fA-F]+|\d+))(?![0-9a-zA-Z^])(?! *[-+*/|&^<])\s*(?:$|\(|,|;|:)", v)
    if m and not (re.fullmatch(r"[0-9a-f]+", v) and len(v) == 2 * n and n > 1) and not re.match(r"-?0\d", m[1]):
        x = int(m[1], 0)
        return (x & (1 << 8 * n) - 1).to_bytes(n, order) if x < 1 << 8 * n else None
    h = re.sub(r"\s+", "", re.sub(r"\(.*\)$|;.*$", "", v))
    if re.fullmatch(r"[0-9a-fA-F]+", h) and len(h) == 2 * n:
        return bytes.fromhex(h)
    m = re.fullmatch(r'"([^"]*)".*', v)
    return m[1].encode().ljust(n, b"\0") if m and len(m[1]) <= n else None


def bits(e, got):
    """Whether bytes satisfy a value said as bits set in or taken from the base's (`field | 0x10`, `field & ~0x20`); None when it is said otherwise."""
    v, x = str(e.get("value")), int.from_bytes(got, "big")
    m = re.fullmatch(r"[\w\[\]. ]+?\s*(\||OR|&|AND)\s*(~|NOT )?\s*(0x[0-9a-fA-F]+)\s*(?:[(,;].*)?", v)
    if not m or (m[1] in ("&", "AND")) != bool(m[2]):
        return None
    y = int(m[3], 16)
    return not x & y if m[2] else x & y == y


class Places:
    """The structures of an image by kind: {kind: [bytes]}."""

    def __init__(self, m, v, path, disks):
        self.m, self.v = m, v
        self.blocks, self.inodes = {}, {}
        s = v.sb
        self.ags = min(s["agcount"], 4096)
        for ag in range(self.ags):   # every block of data that starts with a magic, and the inodes
            pass
        self.scan(path)
        try:
            self.log = m.Log(v)
        except Exception:  # noqa: BLE001: no log that can be read
            self.log = None

    def scan(self, path):
        bs, m = self.v.bs, self.m
        with open(path, "rb") as f:
            size, pos = os.fstat(f.fileno()).st_size, 0
            while pos < size:
                try:
                    pos = os.lseek(f.fileno(), pos, os.SEEK_DATA)
                    end = os.lseek(f.fileno(), pos, os.SEEK_HOLE)
                except OSError:
                    break
                pos -= pos % bs
                f.seek(pos)
                while pos < end:
                    b = f.read(bs)
                    if not b:
                        break
                    four, two = b[:4], b[8:10]
                    if four[:2] == b"IN":
                        for at in range(0, bs, self.v.isize):
                            if b[at:at + 2] == b"IN":
                                self.blocks.setdefault("inode", []).append(b[at:at + self.v.isize])
                    elif four[:2] == b"DQ":
                        step = 136
                        self.blocks.setdefault("dquot", []).extend(b[at:at + step] for at in range(0, bs - step + 1, step) if b[at:at + 2] == b"DQ")
                    elif four in (b"XD2D", b"XD2B", b"XDD3", b"XDB3"):
                        self.blocks.setdefault("dir", []).append(b)
                    elif two in (b"\xd2\xf1", b"\xd2\xff", b"\x3d\xf1", b"\x3d\xff"):
                        self.blocks.setdefault("leaf", []).append(b)
                    elif two in (b"\xfe\xbe", b"\x3e\xbe"):
                        self.blocks.setdefault("node", []).append(b)
                    elif two in (b"\xfb\xee", b"\x3b\xee"):
                        self.blocks.setdefault("attr", []).append(b)
                    elif four[:1] in (b"A", b"I", b"F", b"R", b"B", b"X", b"3") and four in m.MAGIC_TEXT:
                        self.blocks.setdefault(m.MAGIC_TEXT[four], []).append(b)
                    pos += len(b)

    def of(self, folder):
        """The inodes under the case's folder, else none."""
        if folder not in self.inodes:
            v, got, todo = self.v, [], []
            try:
                at = v.sb["rootino"]
                for name in folder.strip("/").split("/"):
                    at = dict((e[0], e[1]) for e in v.directory(v.inode(at))["entries"])[name.encode()]
                todo = [at]
            except Exception:  # noqa: BLE001: no folder, or one that is spoiled
                pass
            seen = set()
            while todo and len(got) < 3000:
                n = todo.pop()
                if n in seen:
                    continue
                seen.add(n)
                try:
                    i = v.inode(n)
                    got.append(i)
                    if i.type == "dir":
                        todo += [e[1] for e in v.directory(i)["entries"]]
                except Exception:  # noqa: BLE001
                    continue
            self.inodes[folder] = got
        return self.inodes[folder]

    def ag(self, k, sector):
        s = self.v.sb
        return self.v.disk.read(k * s["agblocks"] * self.v.bs + sector * s["sectsize"], s["sectsize"])

    def find(self, text, folder):
        """(buffers, whether the structure lies anywhere in them)."""
        low, v, log = text.lower(), self.v, self.log
        near = re.search(r"ag (\d+)", low)
        groups = [int(near[1])] if near and int(near[1]) < self.ags else range(self.ags)
        if re.search(r"rtsb", low):
            return [v.read_rt(0, v.bs)] if v.sb["rblocks"] else [], False
        if re.search(r"log_format|log_dinode|icreate_log|trans_header|log item", low):
            regs = [r for t in (log.transactions + getattr(log, "uncommitted", []) if log else []) for r in t["regions"]]
            return regs, False
        if re.search(r"op_header|op header", low):
            ops = [struct.pack(">II BB H", o["tid"], o["len"], o["clientid"], o["flags"], o["res2"]) + o["data"][:64] for r in (log.records if log else []) for o in log.ops(r)[0]]
            return ops + self.sectors(), False
        if re.search(r"rec_header|record header|extended header", low):
            return [bytes(log.span(r["bno"], r["hblks"])) for r in log.records] + ([bytes(log.span(r["bno"] + 1, 1)) for r in log.records] if "extended" in low else []) if log else [], False
        if re.search(r"^log |internal log", low):
            near = re.search(r"log block (\d+)", low)
            if near and log:
                k = int(near[1])
                first = min((r["bno"] for r in log.records), default=0)
                return [bytes(log.span(k + d, 8)) for d in {0, first}] + self.sectors(), False
            whole = [bytes(log.ops(r)[1]) for r in log.records] if log else []
            return whole + self.sectors(), False
        if "xfs_dsb" in low or "superblock" in low:
            if "every" in low or "ag k" in low:
                groups = range(self.ags)
            return [self.ag(k, 0) for k in groups], False
        for word, sector in (("agfl", 3), ("agf", 1), ("agi", 2)):
            if re.search(rf"xfs_{word}\b", low):
                return [self.ag(k, sector) for k in groups], False
        if re.search(r"dqblk|disk_dquot|dquot", low):
            near = re.search(r"\bid (\d+)", low)
            every = self.blocks.get("dquot", [])
            return sorted(every, key=lambda b: not near or int.from_bytes(b[4:8], "big") != int(near[1])), False   # the design may take another number
        mine = [bytes(i.buf) for i in self.of(folder)]
        if re.match(r"xfs_dinode|inode core", low):
            return mine + self.blocks.get("inode", []), False
        if re.search(r"attr_sf|acl|_sf_|shortform|data fork|attribute entry|bmbt_rec|bmdr", low):
            return mine + self.blocks.get("attr", []) + self.blocks.get("bmbt", []) + self.blocks.get("dir", []) + self.blocks.get("inode", []), True
        if re.search(r"attr.*(leaf|node|block)|da3?_node|da root", low):
            return self.blocks.get("attr", []) + self.blocks.get("node", []) + self.blocks.get("leaf", []), False
        if re.search(r"directory|dir2|dir3", low):
            return self.blocks.get("dir", []) + self.blocks.get("leaf", []) + self.blocks.get("node", []), False
        for word in ("bnobt", "cntbt", "finobt", "inobt", "rtrmapbt", "rtrefcbt", "rtrefcount", "rmapbt", "rmap", "refcount", "bmbt"):
            if word in low:
                key = {"rtrefcount": "rtrefcbt", "rmap": "rmapbt", "refcount": "refcountbt"}.get(word, word)
                return self.blocks.get(key, []), "rec" in low or "key" in low or "root" in low
        return None, False

    def sectors(self):
        log = self.log
        return [log.buf[k:k + 512] for k in range(0, len(log.buf), 512) if any(log.buf[k + 4:k + 512])][:20000] if log else []


def edits_of(p, folder, edits):
    """What one route's edits name and the image lacks."""
    out, groups = [], {}
    for e in edits:
        groups.setdefault(e["structure"], []).append(e)
    for s, es in groups.items():
        bufs, slide = p.find(s, folder)
        little = bool(LITTLE.search(s)) and "icreate" not in s
        want = [(e["offset"] if isinstance(e.get("offset"), int) else None, value(e, little), e) for e in es]
        seal = [e for o, w, e in want if w is None and re.search(r"crc|cksum|checksum", e["field"], re.I) and re.search(r"recomput|crc32c|stored", str(e.get("value")), re.I)]
        words = [e for o, w, e in want if (w is None or o is None) and e not in seal]   # that every checksum holds is the reader's test
        want = [(o, w, e) for o, w, e in want if w is not None and o is not None]
        if bufs is None:
            out.append(f"by hand: {s[:60]}: " + "; ".join(f"{e['field'][:30]} = {str(e.get('value'))[:50]}" for e in es))
            continue
        best = (0, None, 0)
        for b in bufs:
            for base in range(0, len(b), 1) if slide and want else (0,):
                n = sum(b[base + o:base + o + len(w)] == w for o, w, _ in want)
                if n > best[0] or best[1] is None:
                    best = (n, b, base)
                if n == len(want):
                    break
            if best[0] == len(want) and best[1] is not None:
                break
        n, b, base = best
        if want and n == len(want) and len(b"".join(w for _, w, _ in want).strip(b"\0")) < 2 and sum(all(x[o:o + len(w)] == w for o, w, _ in want) for x in bufs) > 3 and not re.search(r"xfs_dsb|xfs_ag[fi]", s):
            out.append(f"by hand: {s[:44]}: many have " + "; ".join(f"{e['field'][:28]} @{o} = {w.hex()[:24]}" for o, w, e in want))
        if want and n < len(want):
            out.append(f"{s[:44]}: " + "; ".join(f"{e['field'][:28]} @{o} = {w.hex()[:24]}, nearest {b[base + o:base + o + len(w)].hex()[:24] if b else 'none'}" for o, w, e in want if not b or b[base + o:base + o + len(w)] != w))
        good = lambda b, e: isinstance(e.get("offset"), int) and isinstance(e.get("size"), int) and bits(e, b[e["offset"]:e["offset"] + e["size"]])  # noqa: E731
        if words and not slide and any(all(good(b, e) for e in words) and all(b[o:o + len(w)] == w for o, w, _ in want) for b in bufs):
            words = []
        if words:
            show = lambda e: b[base + e["offset"]:base + e["offset"] + min(e["size"], 12)].hex() if b and isinstance(e.get("offset"), int) and isinstance(e.get("size"), int) and want else "?"  # noqa: E731
            out.append(f"by hand: {s[:44]}: " + "; ".join(f"{e['field'][:28]} = {str(e.get('value'))[:60]}, the image {show(e)}" for e in words))
    return out


def check(slug, cases, records, old):
    """[(case, [what departs, per route])] of one design."""
    design = json.loads((CATALOG / "designs" / f"{slug}.json").read_text(encoding="utf-8"))
    import importlib.util
    spec = importlib.util.spec_from_file_location("wrong_readers", HERE / "wrong-readers.py")
    w = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(w)
    import fixturelib as fl
    import tally as tl
    conf, work = options(design["configuration"].get("format") or []), WORK / slug
    conf.setdefault(("l", "sectsize"), conf.get(("s", "size"), "512"))
    for s in design.get("source") or []:
        conf.update(options(s["argv"]) if "mkfs" in str(s["argv"][:1]) else {})
    mounts = {x.split("=")[0] for s in [design["configuration"].get("mount") or []] for x in ",".join(map(str, s)).split(",")}
    mounts |= {y.split("=")[0] for s in design["steps"] for x in s.get("argv", ()) for y in str(x).split(",") if "quota" in str(x) or "rtdev" in str(x) or "logdev" in str(x)}
    for q, names in (("uquota", {"uquota", "usrquota", "quota", "uqnoenforce"}), ("gquota", {"gquota", "grpquota", "gqnoenforce"}), ("pquota", {"pquota", "prjquota", "pqnoenforce"})):
        if names & mounts:
            conf.setdefault(("m", q), "1")
    disk = p = None
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    try:
        if (ROOT / "images/xfs" / f"{slug}.build.json").is_file() and not old:
            m = w.module()
            m.MAGIC_TEXT = {k.to_bytes(4, "big"): n for k, n in m.MAGICS.items()}
            disks = w.disks_of(slug, work, fl, tl)
            try:
                v = m.Volume(*disks)
                disk = on_disk(v)
                p = Places(m, v, disks[0], disks)
            except Exception as e:  # noqa: BLE001: a volume that no reader opens
                print(f"{slug}: {type(e).__name__} {e}", file=sys.stderr)
        aimed = {c: [s for s in design["steps"] if c in (s.get("case") or [])] for c in cases}
        tally = ROOT / "images/xfs" / f"{slug}.tally.json"
        held = json.loads(tally.read_text(encoding="utf-8")).get("cases") or {} if tally.is_file() else {}   # a state of the whole volume has no steps
        import fixturelib as fl
        bp = ROOT / "images/xfs" / f"{slug}.build.json"
        build = json.loads(bp.read_text(encoding="utf-8")) if bp.is_file() else {"catalog": "xfs"}
        rows = sorted(fl.case_names(build), key=lambda r: (r["new_image"] != slug, r["reason"].startswith("merged")))   # the case's own folder on this disk first
        out = []
        for c in cases:
            r = records[c]
            routes = r.get("build", [])
            must = [x for x in r.get("requires") or [] if isinstance(x, dict)]
            lack = [f"requires {t}" for t in missing(options([x for x in must if "option" in x]), conf, disk)]
            for x in must:
                if "mount" in x and isinstance(x["mount"], str):
                    o = x["mount"].split("=")[0].strip()
                    same = {"uquota": {"uquota", "usrquota", "uqnoenforce", "quota"}, "usrquota": {"uquota", "usrquota", "quota"}, "gquota": {"gquota", "grpquota"}, "grpquota": {"gquota", "grpquota"}, "pquota": {"pquota", "prjquota"}, "prjquota": {"pquota", "prjquota"}}.get(o, {o})
                    if not same & mounts and not (disk and o in ("rtdev", "logdev")) and not (disk and disk.get(("m", {"usr": "uquota", "grp": "gquota", "prj": "pquota"}.get(o[:3], o)))):
                        lack.append(f"requires the mount option {x['mount']}")
            got = []
            for x in routes:
                if x.get("by") == "field-edit":
                    base = missing(options([]), conf, disk)
                    folder = next((f for f in fl.case_paths(build, c, rows) if p is not None and p.of(f)), "/cases/" + c)
                    got.append(base + (["no finished image"] if p is None else edits_of(p, folder, x.get("edits") or [])))
                else:
                    miss = missing(options(x.get("options")), conf, disk)
                    if x.get("writer") in ("xfs_admin", "xfs_repair") and not any(x["writer"] in " ".join(map(str, s.get("argv", ()))) for s in design["steps"] + (design.get("source") or [])):
                        miss.append(f"{x['writer']} is not run")
                    got.append(miss)
            if not aimed[c] and c not in held:
                out.append((c, None))
                continue
            out.append((c, [lack + g for g in got] or [lack]))
        return slug, out
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("want", nargs="*")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("-j", type=int, default=4)
    a = ap.parse_args()
    path = CATALOG / "departures.tsv"
    settled = {tuple(x.split("\t")[:2]): x.split("\t")[2] for x in (path.read_text(encoding="utf-8").splitlines()[1:] if path.exists() else [])}
    records = {r["id"]: r for r in map(json.loads, (CATALOG / "cases.jsonl").read_text(encoding="utf-8").splitlines())}
    rows, none = {}, []
    plan = [x.split("\t")[:2] for x in (CATALOG / "fixture-plan.tsv").read_text(encoding="utf-8").splitlines()[1:]]
    for c, slug in plan + [[c, c.lower()] for c, r in records.items() if r["class"] != "VAL"]:   # a broken case has its own image
        if c in records and (not a.want or any(fnmatch.fnmatch(slug, w) or fnmatch.fnmatch(c, w) for w in a.want)):
            if (CATALOG / "designs" / f"{slug}.json").is_file():
                rows.setdefault(slug, []).append(c)
            else:
                none.append(c)
    import stale
    old = stale.stale("xfs", ROOT)[1]
    n = bad = whole = 0
    used = set()
    with concurrent.futures.ProcessPoolExecutor(a.j) as pool:
        for job in [pool.submit(check, s, cs, {c: records[c] for c in cs}, old.get(s)) for s, cs in sorted(rows.items())]:
            slug, got = job.result()
            for c, routes in got:
                if routes is None:
                    none.append(c)
                    continue
                n += 1
                if any(not g for g in routes):
                    whole += 1
                    continue
                key = next((k for k in ((c, slug), (c, "*")) if k in settled), None)
                used.add(key)
                if key and not a.all:
                    continue
                bad += not key
                print(f"{c} {slug}" + (f" [{settled[key]}]" if key else "") + ": " + " || ".join(" | ".join(g)[:700] for g in routes))
    if not a.want:
        for c, image in sorted(set(settled) - used):
            print(f"not needed: {c} {image}")
    print(f"{n} pairs of a record and an image, {whole} as the record says, {bad} depart and are not settled" + ("" if a.want else f", {len(set(settled) - used)} line(s) of departures.tsv not needed"))
    if none:
        print(f"{len(none)} planned cases that no design has: {' '.join(sorted(none))}")
    return bad > 0


if __name__ == "__main__":
    sys.exit(main())
