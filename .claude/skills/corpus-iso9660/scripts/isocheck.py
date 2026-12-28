#!/usr/bin/env python3
"""Every rule of catalog/iso9660/invariants.jsonl as a check over isoread.py's disc: check(disc) gives (rule without ISO9660-INV-, path or
structure, what is there) for each place that breaks one. The forms that writers make although the standard forbids them are allowed where the
rule says so. Imported; `isoread.py IMG --check` prints it. Python 3.9+, standard library only."""
import collections
import re
import struct
import zlib

import isoread as ir
from isoread import FIXED, SECTOR, RRIP

DATES17 = (("creation", 813), ("modification", 830), ("expiration", 847), ("effective", 864))
HALVES = (("volume space size", 80, 4), ("volume set size", 120, 2), ("volume sequence number", 124, 2), ("logical block size", 128, 2), ("path table size", 132, 4))


class Check:
    def __init__(self, d):
        self.d, self.out = d, []
        self.done = set()                                      # directories looked at, by where they lie: two trees may share them

    def bad(self, rule, where, what=""):
        self.out.append((rule, str(where), str(what)))

    def halves(self, o, n):
        b = self.d.at(o, 2 * n)
        return int.from_bytes(b[:n], "little"), int.from_bytes(b[n:], "big")

    def run(self):
        d = self.d
        self.sequence()
        for i, s in enumerate(sorted({*d.sessions, d.start, 32})):               # 32: the first one below a head that a later session rewrote
            p = d.primary_at(s)
            if p is not None and d.le32(p + 80) == 0:
                self.bad("SESSION-002", f"session {i + 1}", "volume space size 0")
        if d.pvd is None:
            return self.out
        self.vss = d.le32(d.pvd + 80)
        self.bs = d.le16(d.pvd + 128)
        self.image = d.n // max(self.bs, 1)
        self.limit = self.vss
        if d.start and self.vss and self.vss + d.start * SECTOR // max(self.bs, 1) <= self.image:   # a later session whose size counts its own blocks alone
            self.limit = self.image
        self.primary()
        self.extents = []
        for kind, t in d.trees.items():
            self.descriptor(kind, t)
            if t.bs not in (512, 1024, 2048) or t.bs != self.bs:
                continue
            self.tables(kind, t)
            self.tree(kind, t)
            if t.sp is not None or kind == "plain":
                self.susp(t)
            if kind == "plain" and t.rr:
                self.rock(t)
        self.space()
        self.boot()
        return self.out

    # ---- descriptors
    def sequence(self):
        d = self.d
        for o in d.gap_ids:
            self.bad("VD-003", f"sector {o // SECTOR}", d.at(o + 1, 5))
        if not d.terminated:
            self.bad("VD-001", f"sector {d.start + 16}", "no terminator")
        if d.pvd is None:
            self.bad("VD-002", f"sector {d.start + 16}", "no primary descriptor")
        if d.start and d.primary_at(d.start) is None:
            self.bad("SESSION-001", f"sector {d.start + 16}", "no descriptor sequence")
        for o, t, v in d.vds:
            where = f"sector {o // SECTOR}"
            if 4 <= t <= 254:
                self.bad("VD-005", where, t)
            if t == 255 and v != 1:
                self.bad("VD-010", where, v)
            fsv = d.at(o + 881, 1)[0]
            torito = t == 0 and d.at(o + 7, 32).rstrip(b"\0") == b"EL TORITO SPECIFICATION"
            if t == 2 and v == 2:
                pass
            elif t == 2 and (v, fsv) in ((1, 2),):
                self.bad("ENHANCED-003", where, f"{v} and {fsv}")
                self.bad("VD-004", where, f"file structure version {fsv}")
            elif t in (0, 1, 2, 3) and v != 1:
                self.bad("ELTORITO-010" if torito else "VD-004", where, f"version {v}")
            elif t in (1, 2) and fsv != 1:
                self.bad("VD-004", where, f"file structure version {fsv}")
            if torito and o // SECTOR != d.start + 17:
                self.bad("ELTORITO-009", where, "")
        for o in d.primaries[1:]:
            if d.at(o, SECTOR) != d.at(d.pvd, SECTOR):
                self.bad("VD-009", f"sector {o // SECTOR}", "differs from the first primary descriptor")

    def primary(self):
        d, o = self.d, self.d.pvd
        for name, at, w in HALVES:
            a, b = self.halves(o + at, w)
            if a != b:
                self.bad("VD-006", name, f"{a} and {b}")
        if self.bs not in (512, 1024, 2048):
            self.bad("BLOCK-001", "primary", self.bs)
        r = d.trees["plain"].root_rec
        if r.len != 34 or not r.flags & 2 or r.id != b"\0" or r.size == 0 or self.bs in (512, 1024, 2048) and r.ext + r.xar + -(-r.size // max(self.bs, 1)) > self.limit:
            self.bad("VD-007", "root record", f"length {r.len}, flags {r.flags:02x}, identifier {r.id!r}, extent {r.ext}, {r.size} bytes")
        for name, at in DATES17:
            b = d.at(o + at, 17)
            if b == bytes(17) or b == b"0" * 16 + b"\0":
                continue
            z = struct.unpack("b", b[16:])[0]
            if not b[:16].isdigit() or b[:4] == b"0000" or ir.date17(b) is None or not -48 <= z <= 56:
                self.bad("VD-011", name, b)

    def descriptor(self, kind, t):
        """A supplementary or enhanced descriptor beside the primary one."""
        d, o = self.d, t.vd
        if kind == "plain":
            return
        for name, at, w in HALVES:
            a, b = self.halves(o + at, w)
            if a != b:
                self.bad("JOLIET-002" if kind == "joliet" else "ENHANCED-002", name, f"{a} and {b}")
            if name != "path table size" and d.at(o + at, 2 * w) != d.at(d.pvd + at, 2 * w):
                self.bad("ENHANCED-001", f"{kind} {name}", f"{a}, primary {self.halves(d.pvd + at, w)[0]}")
        r = t.root_rec
        if kind == "enhanced":
            if (r.ext, r.size) != (r.ext_be, r.size_be) or r.vsn != r.vsn_be:
                self.bad("ENHANCED-002", "root record", "halves differ")
            if r.ext + r.xar + -(-r.size // self.bs) > self.limit:
                self.bad("ENHANCED-002", "root record", f"extent {r.ext} outside the volume")
        else:
            if d.at(o + 7, 1)[0] & 1:
                self.bad("JOLIET-001", "volume flags", d.at(o + 7, 1)[0])
            if any(d.at(o + 91, 29)):
                self.bad("JOLIET-003", "escape sequences", d.at(o + 88, 32).rstrip(b"\0"))
            if r.ext == d.trees["plain"].root_rec.ext:
                self.bad("TREE-001", "joliet root", r.ext)

    # ---- path tables
    def tables(self, kind, t):
        d, w = self.d, lambda k: f"{kind} table {k}"  # noqa: E731
        key = d.at(t.vd + 132, 24)
        if kind == "enhanced" and key == d.at(d.pvd + 132, 24):
            return
        size, got = d.le32(t.vd + 132), {}
        for k in ("L", "M", "L2", "M2"):
            x = d.path_table(t.vd, k)
            if x is None:
                if len(k) == 1:
                    for rule in ("PATHTABLE-005", "PATHTABLE-001", "PATHTABLE-002"):
                        self.bad(rule, w(k), "location 0")
                continue
            loc = (d.le32 if k[0] == "L" else d.be32)(t.vd + (140 if k[0] == "L" else 148) + (4 if len(k) == 2 else 0))
            if len(k) == 1:
                last = max(o for o, _, _ in d.vds) + SECTOR
                if loc * self.bs < last or loc + -(-size // self.bs) > self.limit:
                    self.bad("PATHTABLE-005", w(k), f"location {loc}, {size} bytes")
            self.extents.append((loc * self.bs + size, f"{kind} path table"))
            if loc * self.bs >= d.n:
                x = ([], None)
            got[k] = x
        for k, (recs, fault) in got.items():
            if fault:
                self.bad("PATHTABLE-004", w(k), fault)
            if "L" in got and k != "L" and [r[1:5] for r in recs] != [r[1:5] for r in got["L"][0]]:
                self.bad("PATHTABLE-001", w(k), "differs from L")
        many, moved = len(t.dirs) > 65535, {f.ext for f in t.dirs if f.rec.first("RE")}
        want = collections.Counter((self.dir_id(f), f.xar, f.ext, (f.parent or f).ext) for f in t.dirs)
        for k in ("L", "M", "L2", "M2"):
            if k not in got:
                continue
            recs = got[k][0]
            exts = [r[3] for r in recs]
            have = collections.Counter()
            for i, (n, name, xar, ext, parent, _) in enumerate(recs):
                if parent > (n - 1 if n > 1 else 1) or parent < 1 and not many:
                    self.bad("PATHTABLE-003", f"{w(k)} record {n}", parent)
                have[name, xar, ext, exts[parent - 1] if 1 <= parent <= len(exts) and not many else None] += 1
                if i > 1 and not many:
                    a, b = recs[i - 1], recs[i]
                    if a[3] not in moved and b[3] not in moved and (a[4], pad(a[1], kind)) > (b[4], pad(b[1], kind)) and (a[4], a[1]) > (b[4], b[1]):
                        self.bad("PATHTABLE-006", f"{w(k)} record {n}", f"{b[1]!r} behind {a[1]!r}")
            if many:
                want = collections.Counter({(a, b, c, None): v for (a, b, c, _), v in want.items()})
            if have != want:
                self.bad("PATHTABLE-002", w(k), f"{sum((have - want).values())} record(s) of no directory, {sum((want - have).values())} directories without one: "
                         + str(list(((have - want) or (want - have)).items())[:1]))

    @staticmethod
    def dir_id(f):
        return f.rec.id if f.parent else b"\0"

    # ---- directories
    def tree(self, kind, t):
        for f, r, _ in t.repeats:
            up, k = f, False
            while up:
                k, up = k or up.ext == r.ext, up.parent
            if k:
                self.bad("DIR-008", self.p(t, f, r), f"extent {r.ext}")
                self.bad("DIR-016", self.p(t, f, r) + "/..", "of another parent")
        for f in t.dirs:
            if (f.ext, f.size) in self.done:
                if kind == "joliet":                           # the names of a tree that Joliet has no business with
                    for r in f.recs:
                        if not r.fault and r.id not in (b"\0", b"\1"):
                            self.name(kind, t, r, lambda x, f=f: self.p(t, f, x))
                continue
            self.done.add((f.ext, f.size))
            self.directory(kind, t, f)

    def p(self, t, f, r=None):
        s = f"{'' if t.kind == 'plain' else t.kind + ':'}{f.path}"
        s = s.rstrip("/") + "/" + (t.recorded(r) if r else "")
        return s.encode("utf-8", "backslashreplace").decode() if ir.has_lone(s) else ir.text(s.encode("utf-8", "surrogateescape"))

    def directory(self, kind, t, f):
        d, bad, p = self.d, self.bad, lambda r=None: self.p(t, f, r)  # noqa: E731
        o = f.start
        top = f.rec
        if (top.ext, top.size) != (top.ext_be, top.size_be) and f.parent is None and kind == "plain":
            self.bad("VD-007", "root record", "halves differ")
        if f.size == 0:
            bad("DIR-007", p())
        if f.size % SECTOR:
            bad("DIR-006", p(), f.size)
        if f.ext * self.bs % SECTOR and not f.xar:
            bad("DIR-013", p(), f.ext)
        if f.ext + f.xar + -(-f.size // self.bs) > self.limit:
            bad("DIR-009", p(), f"extent {f.ext}, {f.size} bytes")
        self.extents.append((o + f.size, p()))
        outside = o >= d.n
        if not outside and not (f.parent and t.rr and f.rec.first("CL")) and (len(f.recs) < 1 or f.recs[0].id != b"\0" or len(f.recs) < 2 or f.recs[1].id != b"\1"):
            bad("DIR-010", p(), [r.id for r in f.recs[:2]])
        for r in f.recs:
            if 0 < r.len < 34:
                bad("DIR-002", p(r), r.len)
            if r.len and not 1 <= r.fi <= r.len - 33:
                bad("DIR-003", f"{p()} at {r.o - o}", f"identifier length {r.fi} of {r.len}")
            if r.o % SECTOR + r.len > SECTOR:
                bad("DIR-001", f"{p()} at {r.o - o}", r.len)
        used = collections.defaultdict(int)
        for r in f.recs:
            used[(r.o - o) // SECTOR] = r.end - o
        if not f.faults and not outside:
            for s in range(-(-f.size // SECTOR)):
                if o + s * SECTOR >= d.n:
                    break
                if s not in used:
                    bad("DIR-015", p(), f"sector {s}")
                elif any(d.at(o + used[s], (s + 1) * SECTOR - used[s])):
                    bad("DIR-014", p(), f"sector {s}")
        own, up = f.own(), f.up()
        if own:
            if own.ext != f.ext:
                bad("DIR-016", p() + ".", own.ext)
            if own.size != f.size:
                bad("DIR-018", p(), f"{own.size} and {f.size}")
        if up and up.ext not in ((f.parent or f).ext, f.ext):
            bad("DIR-016", p() + "..", up.ext)
        prev, chain = None, None
        for k, r in enumerate(f.recs):
            if r.fault:
                break
            self.record(kind, t, f, r, p)
            special = r.id in (b"\0", b"\1")
            if chain is not None:                              # the record before says that its file goes on
                if r.id != chain.id or r.dir:
                    bad("FILE-002", p(chain), f"followed by {r.id!r}")
                elif (r.flags ^ chain.flags) & 0x0F:
                    bad("FILE-004", p(r), f"flags {r.flags:02x} and {chain.flags:02x}")
            # xorriso puts relocated directories behind the relocation directory's own files, whatever their names
            if prev is not None and not special and prev.id not in (b"\0", b"\1") and chain is None:
                same = prev.id == r.id
                if same and not (prev.flags & 4 and not r.flags & 4) and not (r.entries and r.first("RE") and prev.first("RE")):
                    bad("DIR-012", p(r), "twice")
                elif not same and not (r.first("RE") or prev.first("RE")) and order(prev.id, kind) > order(r.id, kind) and prev.id > r.id:
                    bad("DIR-011", p(r), f"behind {prev.id!r}")
            if special and k > 1:
                bad("DIR-011", p(r), f"record {k + 1}")
            chain = r if r.flags & 0x80 and not special else None
            prev = r
        if chain is not None:
            bad("FILE-002", p(chain), "the last record of the directory")
        self.follow(f, p)

    def follow(self, f, p):
        """FILE-001: behind a record with the Multi-extent bit comes a further one of the same file."""
        for k, r in enumerate(f.recs):
            if r.flags & 0x80 and not any(x.id == r.id for x in f.recs[k + 1:]):
                self.bad("FILE-001", p(r), "no further record")

    def record(self, kind, t, f, r, p):
        d, bad = self.d, self.bad
        special = r.id in (b"\0", b"\1")
        if r.len % 2:
            bad("DIR-004", p(r), r.len)
        if (r.ext, r.size) != (r.ext_be, r.size_be):
            bad("DIR-005", p(r), f"extent {r.ext} and {r.ext_be}, length {r.size} and {r.size_be}")
        if r.flags & 0x60:
            bad("FLAGS-001", p(r), f"{r.flags:02x}")
        if r.dir and r.flags & 0x8C:
            bad("FLAGS-002", p(r), f"{r.flags:02x}")
        if r.dir and (r.fus or r.gap):
            bad("DIR-017", p(r), f"{r.fus} and {r.gap}")
        if r.gap and not r.fus:
            bad("INTERLEAVE-001", p(r), f"unit 0, gap {r.gap}")
        z = struct.unpack("b", r.date[6:7])[0] if len(r.date) == 7 else 0
        if not -48 <= z <= 56:
            bad("TIME-001", p(r), z)
        if any(r.date) and ir.date7(r.date) is None and not (r.date[0] >= 0 and ir.epoch(1904, *r.date[1:6], 0, 0)):
            bad("TIME-002", p(r), r.date.hex())
        if not special:
            self.name(kind, t, r, p)
        if r.dir:
            if not special and not r.size and not (t.rr and r.first("CL")):
                bad("DIR-007", p(r))
            return
        blocks = -(-r.size // self.bs)
        end = r.ext + r.xar + blocks
        if r.gap and r.fus:
            units = -(-blocks // r.fus) + (1 if r.xar else 0)
            left = blocks - (units - 1 - (1 if r.xar else 0)) * r.fus
            end = r.ext + (units - 1) * (r.fus + r.gap) + left
            if r.xar and r.xar != r.fus:
                bad("XAR-001", p(r), f"{r.xar} and {r.fus}")
            if units and blocks and end > self.limit:
                bad("INTERLEAVE-002", p(r), f"ends at {end}")
                return
        if blocks + r.xar:
            byte_end = (r.ext + r.xar) * self.bs + r.size
            if end > self.limit or byte_end > d.n:
                bad("FILE-003", p(r), f"ends at block {end} of {self.limit}")
            self.extents.append(((end - blocks) * self.bs + r.size, p(r)))

    def name(self, kind, t, r, p):
        bad, i = self.bad, r.id
        if kind == "joliet":
            if len(i) % 2:
                bad("JNAME-001", p(r), i.hex())
                return
            u = struct.unpack(f">{len(i) // 2}H", i)
            if 0x2F in u:
                bad("JNAME-002", p(r))
            if 0 in u:
                bad("JNAME-003", p(r))
            at = max((k for k, c in enumerate(u) if c == 0x3B), default=-1)
            version = at >= 0 and all(0x30 <= c <= 0x39 for c in u[at + 1:]) and not r.dir
            if any(1 <= c <= 0x1F or c in (0x2A, 0x3A, 0x3F, 0x5C) or c == 0x3B and not (version and k == at) for k, c in enumerate(u)):
                bad("JNAME-004", p(r))
            for k, c in enumerate(u):
                if 0xDC00 <= c < 0xE000 and not (k and 0xD800 <= u[k - 1] < 0xDC00):
                    bad("JNAME-005", p(r), f"unit {k}")
                if 0xD800 <= c < 0xDC00 and not (k + 1 < len(u) and 0xDC00 <= u[k + 1] < 0xE000):
                    cut = k + 1 == len(u) and len(u) in (64, 103) or k + 4 <= len(u) and all(0x30 <= x <= 0x39 for x in u[k + 1:k + 4]) and (k + 4 == len(u) or u[k + 4] == 0x2E)
                    if not cut:
                        bad("JNAME-005", p(r), f"unit {k}")
            s = re.sub(r"\.$", "", re.sub(r";1$", "", i.decode("utf-16-be", "surrogatepass")))
            if s in ("", ".", "..") or i.decode("utf-16-be", "surrogatepass") in (".", ".."):
                bad("JNAME-006", p(r), i.hex())
            return
        if b"/" in i:
            bad("NAME-001", p(r), i)
        if b"\0" in i:
            bad("NAME-002", p(r), i)
        if (i in (b".", b"..") if r.dir else re.fullmatch(rb"\.{0,2}(;1)?", i)):
            bad("NAME-003", p(r), i)

    def space(self):
        """VD-008: the volume space holds all that is recorded, and the image holds the volume space."""
        far = [(e, w) for e, w in self.extents if -(-e // max(self.bs, 1)) > self.limit]
        if far:
            self.bad("VD-008", far[0][1], f"ends at block {-(-far[0][0] // self.bs)} of {self.vss}")
        elif self.vss * self.bs > self.d.n:
            self.bad("VD-008", "volume space size", f"{self.vss} blocks, the image {self.image}")
        elif not self.vss:
            self.bad("VD-008", "volume space size", 0)

    # ---- system use entries
    def susp(self, t):
        d, bad = self.d, self.bad
        root = t.dirs[0] if t.dirs else None
        if t.kind != "plain" or not root or not root.recs:
            return
        dot = root.recs[0]
        if t.sp is None:                                       # no SP that a reader finds: is there one all the same, or are there entries?
            raw = [d.at(dot.su + at, 7) for at in (0, 14) if dot.su + at + 7 <= dot.end]
            near = [b for b in raw if b[:2] == b"SP" and b[2] == 7 and b[3] == 1]
            used = [r for f in t.dirs for r in f.recs if re.match(rb"(RR|PX|TF|NM|SL|CE|ER|SP|PN)[\x04-\xff]\x01", d.at(r.su, 4)) and r.su + 4 <= r.end]
            if near:
                bad("SUSP-002", "/.", near[0][4:6].hex())
            elif raw and raw[0][:2] == b"SP" and raw[0][2] < 7:
                bad("SUSP-011", "/.", "SP")
            elif used:
                bad("SUSP-001", "/.", "entries, and no SP in the root's '.'")
            return
        if not t.rr and any(e.sig in ("NM", "PX", "RR", "SL", "CL") and e.ver == 1 for f in t.dirs for r in f.recs for e in r.entries) and not t.er:
            bad("SUSP-004", "/.", "Rock Ridge entries, and no ER that names it")
        used = {e.b[4] for f in t.dirs for r in f.recs for e in r.entries if e.sig == "AL"}
        for f in t.dirs:
            for k, r in enumerate(f.recs):
                if r.fault:
                    continue
                w = self.p(t, f, r)
                if (f is not root or k) and any(e.sig == "SP" for e in r.entries) or f is root and not k and len(r.every("SP")) > 1:
                    bad("SUSP-003", w)
                self.entries(t, r, w)

    def entries(self, t, r, w):
        d, bad = self.d, self.bad
        for o, why, ln in r.susp_faults:
            if why == "short":
                if not r.stopped:
                    bad("SUSP-009", w, f"{d.at(o, 4).hex()}")
            elif why == "long":
                bad("SUSP-010", w, f"{d.at(o, 4).hex()}")
            elif why == "again":
                bad("SUSP-007", w)
            else:
                bad("SUSP-006", w, "outside the image")
        by = collections.Counter(e.area for e in r.entries if e.sig == "CE")
        if any(v > 1 for v in by.values()):
            bad("SUSP-013", w)
        for e in r.entries:
            if e.sig in FIXED and e.len < FIXED[e.sig]:
                bad("SUSP-011", w, f"{e.sig} {e.len}")
            if e.sig in FIXED or e.sig in ("ER", "ES", "ST", "PD", "RE", "RR", "TF", "SF"):
                if e.ver != 1:
                    bad("SUSP-012", w, f"{e.sig} {e.ver}")
            if e.sig == "ER" and e.len >= 8 and e.len != 8 + e.b[4] + e.b[5] + e.b[6]:
                bad("SUSP-005", w, f"{e.len}: {e.b[4]}, {e.b[5]}, {e.b[6]}")
            if e.sig == "CE" and e.len >= 28:
                v = [self.halves(e.o + 4 + 8 * k, 4) for k in range(3)]
                if any(a != b for a, b in v):
                    bad("SUSP-008", w, v)
                if v[0][0] * self.bs + v[1][0] + v[2][0] > self.limit * self.bs:
                    bad("SUSP-006", w, f"block {v[0][0]} offset {v[1][0]} length {v[2][0]}")

    # ---- Rock Ridge
    def rock(self, t):
        d, bad = self.d, self.bad
        serial, moved, holders, pls = collections.defaultdict(list), {}, {}, {}
        for f in t.dirs:
            groups = {}
            for k, r in enumerate(f.recs):
                if r.fault:
                    continue
                w = self.p(t, f, r)
                self.fields(t, f, r, w)
                cl = r.first("CL")
                if cl and len(cl.b) >= 12:
                    moved.setdefault(self.halves(cl.o + 4, 4)[0], []).append((f, r, w, cl))
                if r.first("PL"):
                    pls[f.ext] = (f, r, r.first("PL"))
                px = r.first("PX")
                if px and px.len >= 44 and r.id != b"\1" and not cl:
                    if r.id == b"\0" or not (r.dir and r.ext in t.by_ext):
                        serial[struct.unpack("<I", px.b[36:40])[0]].append((f, r, w))
                    else:
                        serial[struct.unpack("<I", px.b[36:40])[0]].append((f, r, w))
        self.relocated(t, moved, pls)
        for n, some in serial.items():
            files = {}
            for f, r, w in some:                               # the sections of one file are one record here
                files.setdefault((f.ext, r.id if r.id != b"\0" else (b"\0",)), []).append((f, r, w))
            what = [tuple(sorted((r.ext, r.size) if r.size else (0, 0) for _, r, _ in v)) for v in files.values()]
            same = [v[-1][1].first("PX").b for v in files.values()]
            when = {tuple(e.b for e in v[-1][1].every("TF")) for v in files.values()} - {()}   # makefs gives '.' and '..' no TF
            if n and len(files) > 1 and (len(set(what)) > 1 or len(set(same)) > 1 or len(when) > 1):
                bad("RRATTR-008", some[-1][2], f"serial number {n}: {'other extents' if len(set(what)) > 1 else 'other attributes'}")

    def fields(self, t, f, r, w):
        d, bad, special = self.d, self.bad, r.id in (b"\0", b"\1")
        px, pn, cl = r.every("PX"), r.every("PN"), r.first("CL")
        if len(px) > 1 or len(pn) > 1:
            bad("RRATTR-008", w, "twice")
        kind = None
        if not px:
            if not (0 < r.ext < d.start):                      # a record that a later session took over from one without Rock Ridge
                bad("RRATTR-004", w)
        elif px[0].len >= 36:
            mode = struct.unpack("<I", px[0].b[4:8])[0]
            kind = ir.TYPES.get(mode & 0o170000)
            if r.id == b"\1" and f.level == 2 and t.recorded(f.rec).upper() in ir.RELOCATION and not any(px[0].b[4:]):
                pass                                           # genisoimage leaves this '..' in the relocation directory that it makes at 0
            elif kind is None:
                bad("RRATTR-002", w, oct(mode))
            elif not cl and (kind == "dir") != r.dir:
                bad("RRATTR-003", w, f"{kind}, flags {r.flags:02x}")
            elif cl and r.dir and r.id != b"\0":
                bad("RRATTR-003", w, f"placeholder: {kind}, flags {r.flags:02x}")
            if any(px[0].b[k:k + 4] != px[0].b[k + 4:k + 8][::-1] for k in range(4, px[0].len - 7, 8)):
                bad("RRATTR-005", w)
            if kind in ("chardev", "blockdev") and not pn:
                bad("RRATTR-001", w)
        for e in pn:
            if e.len >= 20 and any(e.b[k:k + 4] != e.b[k + 4:k + 8][::-1] for k in (4, 12)):
                bad("RRATTR-009", w)
        for e in r.every("SF"):
            if e.len >= 20 and any(e.b[k:k + 4] != e.b[k + 4:k + 8][::-1] for k in (4, 12)):
                bad("RRATTR-010", w)
        for e in r.every("TF"):
            width = 17 if e.b[4] & 0x80 else 7
            if ir.short(e):
                bad("RRATTR-006", w, f"{e.len}, flags {e.b[4]:02x}")
            for name, raw in ir.stamps(e):
                if len(raw) < width:
                    break
                if width == 7 and any(raw) and ir.date7(raw) is None or width == 17 and raw != b"0" * 16 + b"\0" and any(raw) and ir.date17(raw) is None:
                    bad("RRATTR-007", w, f"{name} {raw.hex()}")
        # names
        nms = r.every("NM")
        for k, e in enumerate(nms):
            fl = e.b[4] if e.len >= 5 else 0
            if fl & 2 and r.id != b"\0" or fl & 4 and r.id != b"\1":
                bad("RRNAME-001", w, f"{fl:02x}")
            if fl & 0xD8 or bin(fl & 7).count("1") > 1 or fl & 0x26 and e.len != 5:
                bad("RRNAME-002", w, f"flags {fl:02x}, length {e.len}")
            if b"\0" in e.b[5:]:
                bad("RRNAME-003", w)
            if k + 1 < len(nms) and not fl & 1:
                bad("RRNAME-005", w)
        if nms and nms[-1].len >= 5 and nms[-1].b[4] & 1 and not any(x[1] != "again" for x in r.susp_faults) and not any(e.len < 28 for e in r.every("CE")):
            bad("RRNAME-006", w)
        n = b"".join(e.b[5:] for e in nms if e.len >= 5 and not e.b[4] & 0x26)
        if not special and any(e.len >= 5 and not e.b[4] & 0x26 for e in nms) and (n in (b"", b".", b"..") or b"/" in n):
            bad("RRNAME-004", w, n)
        # links
        sls = r.every("SL")
        if kind == "symlink" and not ir.components(r):
            bad("RRLINK-003", w)
        for k, e in enumerate(sls):
            p = 5
            while p < e.len:
                if p + 2 > e.len or p + 2 + e.b[p + 1] > e.len:
                    bad("RRLINK-001", w, f"component of {e.b[p + 1] if p + 1 < e.len else '?'} with {e.len - p - 2} left")
                    break
                fl, ln = e.b[p], e.b[p + 1]
                if fl & 0xC0 or bin(fl & 15).count("1") > 1 or fl & 0x3E and ln:
                    bad("RRLINK-002", w, f"flags {fl:02x}, length {ln}")
                elif not fl & ~1 and (b"/" in e.b[p + 2:p + 2 + ln] or b"\0" in e.b[p + 2:p + 2 + ln]):
                    bad("RRLINK-006", w)
                p += 2 + ln
            if k + 1 < len(sls) and not e.b[4] & 1:
                bad("RRLINK-005", w)
        if sls and (sls[-1].b[4] & 1 or (ir.components(r) or [(0,)])[-1][0] & 1):
            bad("RRLINK-004", w)
        # relocation
        if len(r.every("CL")) > 1 or len(r.every("PL")) > 1:
            bad("RRRELOC-006", w)
        self.packed(t, f, r, w)
        self.sparse(t, f, r, w)

    def relocated(self, t, moved, pls):
        d, bad = self.d, self.bad
        named = set()
        for loc, some in moved.items():
            for f, r, w, cl in some:
                a, b = self.halves(cl.o + 4, 4)
                if a != b:
                    bad("RRRELOC-004", w, f"{a} and {b}")
                x = t.dir_at(loc) if loc < self.limit else None
                if x is None:
                    bad("RRRELOC-002", w, loc)
                    continue
                if r.id == b"\0":
                    bad("RRRELOC-001", w, "in the '.' record")
                    continue
                todo, seen = [f], set()
                while todo:                                    # up the tree of the listing: from a relocated directory to each one that holds a CL of it
                    up = todo.pop()
                    if up is None or up.ext in seen:
                        continue
                    seen.add(up.ext)
                    if up.ext == loc:
                        bad("RRRELOC-001", w, f"names {up.path}")
                        break
                    todo += [y[0] for y in moved.get(up.ext, ()) if y[1].id != b"\0"] or [up.parent]
                named.add(loc)
                pl = pls.get(loc)
                if pl:
                    v = self.halves(pl[2].o + 4, 4)
                    if v != (f.ext, f.ext):
                        bad("RRRELOC-005", w, f"PL {v}, the parent {f.ext}")
                else:
                    bad("RRRELOC-003", w, "no PL")
                if not (x.parent and x.rec.first("RE")):
                    bad("RRRELOC-003", w, "no RE")
        for f in t.dirs:
            for r in f.recs:
                if r.fault or r.id in (b"\0", b"\1") or not r.first("RE"):
                    continue
                inner = t.by_ext.get(r.ext)
                holder = inner and any(c.rec.first("RE") for c in inner.children)
                if r.ext not in named and not holder and not (t.recorded(r).upper() in ir.RELOCATION and f.parent is None):
                    bad("RRRELOC-003", self.p(t, f, r), "RE, and no CL names it")
        for ext, (f, r, e) in pls.items():
            if ext not in named:
                bad("RRRELOC-003", self.p(t, f, r), "PL, and no CL names it")

    def packed(self, t, f, r, w):
        d, bad = self.d, self.bad
        e = r.first("ZF") or r.first("Z2")
        if not e or e.len != 16:
            return
        n = ir.Node(w, "", [r], holder=f)
        ver, alg, head, log, size = t.zf(n)
        h = t.stored(n, 0, 24)
        if ver == 1 and (log not in (15, 16, 17) or h[13] not in (15, 16, 17)):
            bad("ZISOFS-001", w, f"{log} and {h[13]}")
        if ver == 1:
            same = h[:8] == ir.MAGIC1 and struct.unpack("<I", h[8:12])[0] == size and h[12] * 4 == head and h[13] == log and e.b[8:12] == e.b[12:16][::-1]
        else:
            same = h[:8] == ir.MAGIC2 and struct.unpack("<Q", h[12:20])[0] == size and h[9] * 4 == head and h[11] == log
        if not same:
            bad("ZISOFS-002", w, h[:20].hex())
        if not 9 <= log <= 24 or h[:8] not in (ir.MAGIC1, ir.MAGIC2):
            return
        k, wide = -(-size // (1 << log)), 4 if ver == 1 else 8
        raw = t.stored(n, head, (k + 1) * wide)
        ptr = struct.unpack(f"<{k + 1}{'I' if wide == 4 else 'Q'}", raw + bytes((k + 1) * wide - len(raw)))
        if ptr[0] != head + (k + 1) * wide or any(a > b for a, b in zip(ptr, ptr[1:])) or max(ptr) > r.size:
            bad("ZISOFS-003", w, ptr[:6])
            return
        if alg.lower() != b"pz":
            return
        for i in range(k):
            if ptr[i] == ptr[i + 1]:
                continue
            z = zlib.decompressobj()
            try:
                out = z.decompress(t.stored(n, ptr[i], ptr[i + 1] - ptr[i]))
                if not z.eof or z.unused_data or len(out) != min(1 << log, size - (i << log)):
                    bad("ZISOFS-004", w, f"block {i}: {len(out)} bytes")
            except zlib.error as x:
                bad("ZISOFS-004", w, f"block {i}: {x}")

    def sparse(self, t, f, r, w):
        n = ir.Node(w, "", [r], holder=f)
        s = t.sf(n)
        if s:
            try:
                for _ in t.sparse(n, *s):
                    pass
            except ValueError as x:
                self.bad("RRATTR-011", w, x)

    # ---- El Torito
    def boot(self):
        d, bad = self.d, self.bad
        b = d.boot()
        if not b:
            return
        if b["beyond"]:
            bad("ELTORITO-003", "boot record", b["catalog"] // SECTOR)
            return
        if b["head"] != 1 or b["key"] != b"\x55\xaa":
            bad("ELTORITO-002", "validation entry", f"{b['head']:02x} {b['key'].hex()}")
        elif b["sum"]:
            bad("ELTORITO-001", "validation entry", f"{b['sum']:04x}")
        for h in b["headers"]:
            h["got"] = got = [x for x in b["entries"] if x["kind"] == "section" and x["section"] == b["headers"].index(h) + 1]
            if len(got) < h["count"] or any(x["indicator"] in (0x90, 0x91, 0x44) or not any(d.at(x["at"], 32)) for x in got):
                bad("ELTORITO-005", "section header", f"{h['count']} entries, {len(got)} in the image")
                b["faults"] = []
                b["entries"] = [x for x in b["entries"] if x not in got]
        for at, _ in b["faults"]:
            bad("ELTORITO-006", f"catalog offset {at - b['catalog']}", d.at(at, 1).hex())
        for k, x in enumerate(b["entries"]):
            w = f"entry {k}"
            if x["media"] > 4 or x["kind"] != "section" and x["media_byte"] & 0xF0 or x["kind"] == "section" and x["media_byte"] & 0x10:
                bad("ELTORITO-007", w, f"{x['media_byte']:02x}")
            if x["offset"] + x["bytes"] > d.n or not x["lba"] and x["bytes"]:
                bad("ELTORITO-004", w, f"sector {x['lba']}, {x['bytes']} bytes")
            if x["media"] == 4:
                m = d.at(x["offset"] + 446, 66)
                parts = [m[j * 16:j * 16 + 16] for j in range(4)]
                if m[64:] != b"\x55\xaa" or not parts[0][4] or any(p[4] for p in parts[1:]):
                    bad("ELTORITO-008", w, [p[4] for p in parts])


def pad(i, kind):
    return order(i, kind)


def order(i, kind):
    """ECMA-119 10.3: the file name, then the extension, each padded with spaces, then the version, the higher first."""
    w = b"\0 " if kind == "joliet" else b" "
    dot, semi = (b"\0.", b"\0;") if kind == "joliet" else (b".", b";")
    base, _, version = i.partition(semi)
    name, _, ext = base.partition(dot)
    return (name + w * ((260 - len(name)) // len(w)), ext + w * ((260 - len(ext)) // len(w)), -int(version.replace(b"\0", b"") or 0) if version.replace(b"\0", b"").isdigit() else 0)


def check(d):
    return Check(d).run()
