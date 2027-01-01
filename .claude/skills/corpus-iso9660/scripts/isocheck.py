#!/usr/bin/env python3
"""The rules that broken cases break, as checks over isoread.py's disc: check(disc) gives (case, path or structure, what is there) for each place that
breaks the rule of one. A few names are those of cases that were removed: no disc breaks the rule any more, and every disc is still held against it. The forms that writers make although the standard forbids them are allowed where the case says so. Imported; `isoread.py IMG --check`
prints it. Python 3.9+, standard library only."""
import collections
import re
import struct
import zlib

import isoread as ir
from isoread import FIXED, SECTOR


class Check:
    def __init__(self, d):
        self.d, self.out = d, []
        self.done = set()                                      # directories looked at, by where they lie: two trees may share them

    def bad(self, case, where, what=""):
        self.out.append(("ISO9660-" + case, str(where), str(what)))

    def halves(self, o, n):
        b = self.d.at(o, 2 * n)
        return int.from_bytes(b[:n], "little"), int.from_bytes(b[n:], "big")

    def run(self):
        d = self.d
        self.sequence()
        for i, s in enumerate(sorted({*d.sessions, d.start, 32})):               # 32: the first one below a head that a later session rewrote
            p = d.primary_at(s)
            if p is not None and d.le32(p + 80) == 0:
                self.bad("GRD-SESSION-009", f"session {i + 1}", "volume space size 0")
        if d.pvd is None:
            return self.out
        self.vss = d.le32(d.pvd + 80)
        self.bs = d.le16(d.pvd + 128)
        self.image = d.n // max(self.bs, 1)
        self.limit = self.vss
        if d.start and self.vss and self.vss + d.start * SECTOR // max(self.bs, 1) <= self.image:   # a later session whose size counts its own blocks alone
            self.limit = self.image
        self.primary()
        for kind, t in d.trees.items():
            if t.bs not in (512, 1024, 2048) or t.bs != self.bs:
                continue
            self.tables(kind, t)
            self.tree(kind, t)
            if t.sp is not None or kind == "plain":
                self.susp(t)
            if kind == "plain" and t.rr:
                self.rock(t)
        self.boot()
        return self.out

    # ---- descriptors
    def sequence(self):
        d = self.d
        for o in d.gap_ids:
            self.bad("CHK-VD-028", f"sector {o // SECTOR}", d.at(o + 1, 5))
        if not d.terminated:
            self.bad("DMG-VD-027", f"sector {d.start + 16}", "no terminator")
        if d.start and d.primary_at(d.start) is None:
            self.bad("DMG-SESSION-008", f"sector {d.start + 16}", "no descriptor sequence")
        for o, t, v in d.vds:
            where = f"sector {o // SECTOR}"
            if 4 <= t <= 254:
                self.bad("CHK-VD-033", where, t)
            if t == 255 and v != 1:
                self.bad("CHK-VD-029", where, v)
            fsv = d.at(o + 881, 1)[0]
            if t == 2 and v == 2:
                pass
            elif t == 2 and (v, fsv) in ((1, 2),):
                self.bad("CHK-VD-029", where, f"file structure version {fsv}")
            elif t in (0, 1, 2, 3) and v != 1:
                self.bad("CHK-VD-029", where, f"version {v}")
            elif t in (1, 2) and fsv != 1:
                self.bad("CHK-VD-029", where, f"file structure version {fsv}")
        for o in d.primaries[1:]:
            if d.at(o, SECTOR) != d.at(d.pvd, SECTOR):
                self.bad("DMG-VD-031", f"sector {o // SECTOR}", "differs from the first primary descriptor")

    def primary(self):
        d = self.d
        if self.bs not in (512, 1024, 2048):
            self.bad("GRD-VD-026", "primary", self.bs)
        r = d.trees["plain"].root_rec
        if r.len != 34 or not r.flags & 2 or r.id != b"\0" or r.size == 0 or self.bs in (512, 1024, 2048) and r.ext + r.xar + -(-r.size // max(self.bs, 1)) > self.limit:
            self.bad("GRD-VD-030", "root record", f"length {r.len}, flags {r.flags:02x}, identifier {r.id!r}, extent {r.ext}, {r.size} bytes")

    # ---- path tables
    def tables(self, kind, t):
        d, w = self.d, lambda k: f"{kind} table {k}"  # noqa: E731
        if kind == "enhanced" and d.at(t.vd + 132, 24) == d.at(d.pvd + 132, 24):
            return
        size = d.le32(t.vd + 132)
        many = len(t.dirs) > 65535
        for k in ("L", "M", "L2", "M2"):
            x = d.path_table(t.vd, k)
            if x is None:
                if len(k) == 1:
                    self.bad("GRD-PATHTABLE-010", w(k), "location 0")
                continue
            loc = (d.le32 if k[0] == "L" else d.be32)(t.vd + (140 if k[0] == "L" else 148) + (4 if len(k) == 2 else 0))
            if len(k) == 1:
                last = max(o for o, _, _ in d.vds) + SECTOR
                if loc * self.bs < last or loc + -(-size // self.bs) > self.limit:
                    self.bad("GRD-PATHTABLE-010", w(k), f"location {loc}, {size} bytes")
            recs, fault = x if loc * self.bs < d.n else ([], None)
            if fault:
                self.bad("GRD-PATHTABLE-009", w(k), fault)
            for n, _, _, _, parent, _ in recs:
                if parent < 1 and not many or parent > len(recs) and parent > 1:
                    self.bad("GRD-PATHTABLE-007", f"{w(k)} record {n}", parent)
                elif parent > (n - 1 if n > 1 else 1):
                    self.bad("GRD-PATHTABLE-008", f"{w(k)} record {n}", parent)

    # ---- directories
    def tree(self, kind, t):
        for f, r, _ in t.repeats:
            up, k = f, False
            while up:
                k, up = k or up.ext == r.ext, up.parent
            if k:
                self.bad("GRD-DIR-019", self.p(t, f, r), f"extent {r.ext}")
                self.bad("GRD-DIR-019", self.p(t, f, r) + "/..", "of another parent")
        for f in t.dirs:
            if (f.ext, f.size) not in self.done:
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
            self.bad("GRD-VD-030", "root record", "halves differ")
        if f.ext + f.xar + -(-f.size // self.bs) > self.limit:
            bad("GRD-DIR-020", p(), f"extent {f.ext}, {f.size} bytes")
        for r in f.recs:
            if 0 < r.len < 34:
                bad("GRD-DIR-016", p(r), r.len)
            if r.len and not 1 <= r.fi <= r.len - 33:
                bad("GRD-DIR-017", f"{p()} at {r.o - o}", f"identifier length {r.fi} of {r.len}")
            if r.o % SECTOR + r.len > SECTOR:
                bad("GRD-DIR-015", f"{p()} at {r.o - o}", r.len)
        if not f.faults and o < d.n:
            used = {(r.o - o) // SECTOR for r in f.recs}
            for s in range(-(-f.size // SECTOR)):
                if o + s * SECTOR >= d.n:
                    break
                if s not in used:
                    bad("DMG-DIR-021", p(), f"sector {s}")
        own, up = f.own(), f.up()
        if own:
            if own.ext != f.ext:
                bad("GRD-DIR-019", p() + ".", own.ext)
            if own.size != f.size:
                bad("DMG-DIR-022", p(), f"{own.size} and {f.size}")
        if up and up.ext not in ((f.parent or f).ext, f.ext):
            bad("GRD-DIR-019", p() + "..", up.ext)
        for r in f.recs:
            if r.fault:
                break
            self.record(t, r, p)
        self.follow(f, p)

    def follow(self, f, p):
        """Behind a record with the Multi-extent bit comes a further one of the same file."""
        for k, r in enumerate(f.recs):
            if r.flags & 0x80 and not any(x.id == r.id for x in f.recs[k + 1:]):
                self.bad("GRD-FILE-019", p(r), "no further record")

    def record(self, t, r, p):
        d, bad = self.d, self.bad
        if r.gap and not r.fus:
            bad("GRD-INTERLEAVE-005", p(r), f"unit 0, gap {r.gap}")
        if r.dir:
            return
        blocks = -(-r.size // self.bs)
        end = r.ext + r.xar + blocks
        if r.gap and r.fus:
            units = -(-blocks // r.fus) + (1 if r.xar else 0)
            left = blocks - (units - 1 - (1 if r.xar else 0)) * r.fus
            end = r.ext + (units - 1) * (r.fus + r.gap) + left
            if units and blocks and end > self.limit:
                bad("GRD-INTERLEAVE-006", p(r), f"ends at {end}")
                return
        if blocks + r.xar:
            byte_end = (r.ext + r.xar) * self.bs + r.size
            if end > self.limit:
                bad("GRD-FILE-020", p(r), f"ends at block {end} of {self.limit}")
            elif byte_end > d.n:                               # inside the claimed volume, behind the end of the image
                bad("GRD-FILE-021", p(r), f"ends at block {end} of {self.limit}")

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
            if near:
                bad("CHK-SUSP-021", "/.", near[0][4:6].hex())
            elif raw and raw[0][:2] == b"SP" and raw[0][2] < 7:
                bad("GRD-SUSP-028", "/.", "SP")
            return
        for f in t.dirs:
            for r in f.recs:
                if not r.fault:
                    self.entries(t, r, self.p(t, f, r))

    def entries(self, t, r, w):
        d, bad = self.d, self.bad
        for o, why, ln in r.susp_faults:
            if why == "short":
                if not r.stopped:
                    bad("GRD-SUSP-026", w, f"{d.at(o, 4).hex()}")
            elif why == "long":
                bad("GRD-SUSP-027", w, f"{d.at(o, 4).hex()}")
            elif why == "again":
                bad("GRD-SUSP-025", w)
            else:
                bad("GRD-SUSP-030" if o < d.n else "GRD-SUSP-024", w, "outside the image")
        for e in r.entries:
            if e.sig in FIXED and e.len < FIXED[e.sig]:
                bad("GRD-SUSP-028", w, f"{e.sig} {e.len}")
            if e.sig in FIXED or e.sig in ("ER", "ES", "ST", "PD", "RE", "RR", "TF", "SF"):
                if e.ver != 1:
                    bad("CHK-SUSP-029", w, f"{e.sig} {e.ver}")
            if e.sig == "ER" and e.len >= 8 and e.len != 8 + e.b[4] + e.b[5] + e.b[6]:
                bad("GRD-SUSP-023", w, f"{e.len}: {e.b[4]}, {e.b[5]}, {e.b[6]}")
            if e.sig == "CE" and e.len >= 28:
                v = [self.halves(e.o + 4 + 8 * k, 4) for k in range(3)]
                if v[0][0] * self.bs + v[1][0] + v[2][0] > self.limit * self.bs:
                    # a block inside the image leaves the length at fault
                    bad("GRD-SUSP-030" if v[0][0] * self.bs < d.n else "GRD-SUSP-024", w, f"block {v[0][0]} offset {v[1][0]} length {v[2][0]}")

    # ---- Rock Ridge
    def rock(self, t):
        moved = {}
        for f in t.dirs:
            for r in f.recs:
                if r.fault:
                    continue
                w = self.p(t, f, r)
                self.fields(t, f, r, w)
                cl = r.first("CL")
                if cl and len(cl.b) >= 12:
                    moved.setdefault(self.halves(cl.o + 4, 4)[0], []).append((f, r, w, cl))
        self.relocated(t, moved)

    def fields(self, t, f, r, w):
        bad, special = self.bad, r.id in (b"\0", b"\1")
        px, cl = r.every("PX"), r.first("CL")
        if px and px[0].len >= 36:
            mode = struct.unpack("<I", px[0].b[4:8])[0]
            if r.id == b"\1" and f.level == 2 and t.recorded(f.rec).upper() in ir.RELOCATION and not any(px[0].b[4:]):
                pass                                           # genisoimage leaves this '..' in the relocation directory that it makes at 0
            elif ir.TYPES.get(mode & 0o170000) is None:
                bad("CHK-RRATTR-022", w, oct(mode))
        for e in r.every("TF"):
            if ir.short(e):
                bad("GRD-RRATTR-023", w, f"{e.len}, flags {e.b[4]:02x}")
        nms = r.every("NM")
        n = b"".join(e.b[5:] for e in nms if e.len >= 5 and not e.b[4] & 0x26)
        if not special and any(e.len >= 5 and not e.b[4] & 0x26 for e in nms) and (n in (b"", b".", b"..") or b"/" in n):
            bad("GRD-RRNAME-011", w, n)
        for e in r.every("SL"):
            p = 5
            while p < e.len:
                if p + 2 > e.len or p + 2 + e.b[p + 1] > e.len:
                    bad("GRD-SYMLINK-010", w, f"component of {e.b[p + 1] if p + 1 < e.len else '?'} with {e.len - p - 2} left")
                    break
                p += 2 + e.b[p + 1]
        self.packed(t, f, r, w)
        self.sparse(t, f, r, w)

    def relocated(self, t, moved):
        bad = self.bad
        for loc, some in moved.items():
            for f, r, w, cl in some:
                if (t.dir_at(loc) if loc < self.limit else None) is None:
                    bad("GRD-RELOC-009", w, loc)
                    continue
                if r.id == b"\0":
                    bad("GRD-RELOC-008", w, "in the '.' record")
                    continue
                todo, seen = [f], set()
                while todo:                                    # up the tree of the listing: from a relocated directory to each one that holds a CL of it
                    up = todo.pop()
                    if up is None or up.ext in seen:
                        continue
                    seen.add(up.ext)
                    if up.ext == loc:
                        bad("GRD-RELOC-008", w, f"names {up.path}")
                        break
                    todo += [y[0] for y in moved.get(up.ext, ()) if y[1].id != b"\0"] or [up.parent]

    def packed(self, t, f, r, w):
        bad = self.bad
        e = r.first("ZF") or r.first("Z2")
        if not e or e.len != 16:
            return
        n = ir.Node(w, "", [r], holder=f)
        ver, alg, head, log, size = t.zf(n)
        h = t.stored(n, 0, 24)
        if ver == 1 and (log not in (15, 16, 17) or h[13] not in (15, 16, 17)):
            bad("GRD-ZISOFS-012", w, f"{log} and {h[13]}")
        if not 9 <= log <= 24 or h[:8] not in (ir.MAGIC1, ir.MAGIC2):
            return
        k, wide = -(-size // (1 << log)), 4 if ver == 1 else 8
        raw = t.stored(n, head, (k + 1) * wide)
        ptr = struct.unpack(f"<{k + 1}{'I' if wide == 4 else 'Q'}", raw + bytes((k + 1) * wide - len(raw)))
        if any(a > b for a, b in zip(ptr, ptr[1:])):
            bad("GRD-ZISOFS-013", w, ptr[:6])
            return
        if ptr[0] != head + (k + 1) * wide or max(ptr) > r.size:
            bad("GRD-ZISOFS-014", w, ptr[:6])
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
                    bad("GRD-ZISOFS-015", w, f"block {i}: {len(out)} bytes")
            except zlib.error as x:
                bad("CHK-ZISOFS-016", w, f"block {i}: {x}")

    def sparse(self, t, f, r, w):
        n = ir.Node(w, "", [r], holder=f)
        s = t.sf(n)
        if s:
            try:
                for _ in t.sparse(n, *s):
                    pass
            except ValueError as x:
                self.bad("GRD-RRATTR-025" if "depth" in str(x) else "GRD-RRATTR-024", w, x)

    # ---- El Torito
    def boot(self):
        d, bad = self.d, self.bad
        b = d.boot()
        if not b:
            return
        if b["beyond"]:
            bad("GRD-ELTORITO-029", "boot record", b["catalog"] // SECTOR)
            return
        if b["head"] != 1 or b["key"] != b"\x55\xaa":
            bad("CHK-VD-028", "validation entry", f"{b['head']:02x} {b['key'].hex()}")
        elif b["sum"]:
            bad("CHK-ELTORITO-028", "validation entry", f"{b['sum']:04x}")
        for h in b["headers"]:
            h["got"] = got = [x for x in b["entries"] if x["kind"] == "section" and x["section"] == b["headers"].index(h) + 1]
            if len(got) < h["count"] or any(x["indicator"] in (0x90, 0x91, 0x44) or not any(d.at(x["at"], 32)) for x in got):
                bad("GRD-ELTORITO-031", "section header", f"{h['count']} entries, {len(got)} in the image")
                b["entries"] = [x for x in b["entries"] if x not in got]
        for k, x in enumerate(b["entries"]):
            w = f"entry {k}"
            if x["media"] > 4 or x["kind"] != "section" and x["media_byte"] & 0xF0 or x["kind"] == "section" and x["media_byte"] & 0x10:
                bad("CHK-ELTORITO-032", w, f"{x['media_byte']:02x}")
            if x["offset"] + x["bytes"] > d.n or not x["lba"] and x["bytes"]:
                bad("GRD-ELTORITO-030", w, f"sector {x['lba']}, {x['bytes']} bytes")


def check(d):
    return Check(d).run()
