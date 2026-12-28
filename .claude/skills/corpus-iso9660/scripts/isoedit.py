#!/usr/bin/env python3
"""Edit fields of an ISO 9660 image by words (a design's `$ISOEDIT $IMG ...` step).

    isoedit.py IMG WORD ARGS [+ WORD ARGS ...]

Every place and copied value of one command line is found on the image as it was before the command; only what follows a `then` is found on the
image that the words before it left. The words:

  put STRUCTURE OFFSET SIZE VALUE     as the catalog's records spell an edit (`directory record of path /A.TXT in the plain tree` 10 8 `both32 5`), or `sector N`
                                      `path table record of path /D of the path table (little-endian)`: the one that names the folder's extent
  sum                                 the checksum word of the boot catalog's validation entry made right
  record PATH KEY=VALUE...            fields of a directory record in the three trees' spelling (plain:/A.TXT;1, joliet:/a.txt, enhanced:/A;
                                      without a word: plain). #2 behind the path is the second record of that name. Keys: ext size xar flags
                                      unit gap volume date (14 hex digits); ext=@PATH takes that record's location, a leading + adds
  sections PATH COUNT                 the record and the COUNT-1 behind it become the sections of one file: same identifier, Multi-Extent on all but the last
  drop PATH...                        the records go; the rest of the directory closes up
  add DIR AT ID KEY=VALUE...          a record at place AT (0 is '.') of the directory; ID is an identifier, or hex:4142
  order DIR N,N,...                   the directory's records behind '.' and '..' in this order (numbers from 0)
  rename PATH ID                      another identifier (hex:... for bytes); the system use field stays
  use PATH ENTRY... [-- BLOCK+OFFSET ENTRY...]...
                                      the system use field of a record, and its continuation areas: a CE entry goes to the end of the part before each `--`
                                      unless the word CE stands where it belongs. ENTRY: a signature (that entry of the record as it is; NM#2 the second),
                                      SIG:HEX (version 1), SIG.V:HEX (version V), raw:HEX, nm:TEXT (an NM entry with this name), pad:N
  tables N,N,...                      the records of the primary descriptor's path tables in this order (numbers from 1), each as it is
  blocks SIZE                         the volume with this logical block size: every location and length in blocks multiplied
  fill SECTOR HEX COUNT               a byte pattern COUNT times from the start of a sector
  copy FROM_SECTOR COUNT TO_SECTOR    whole sectors, those of the unedited image
  append FILE SECTOR                  another file's bytes from this sector on: a later session that the writer gave as a file of its own
  place FILE SECTOR                   the same for a file with holes: its data alone is written, and the image reaches to its end
  grow SECTORS                        zero sectors at the end of the image

A directory whose records no longer fit its length is an error. Exit 0; 2 for a place or a word that is not there. Python 3.10+, standard library only."""
import os
import re
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import isoread  # noqa: E402

SECTOR = 2048
FIELDS = {"ext": (2, "both32"), "size": (10, "both32"), "xar": (1, "byte"), "flags": (25, "byte"), "unit": (26, "byte"), "gap": (27, "byte"), "volume": (28, "both16"),
          "date": (18, "hex")}


class Bad(Exception):
    pass


def need(x, why):
    if not x:
        raise Bad(why)
    return x


def both32(n):
    return struct.pack("<I", n) + struct.pack(">I", n)


def number(text):
    return int(text, 16 if text.lower().startswith("0x") else 10)


def packed(kind, n):
    if kind == "byte":
        return bytes([n])
    c = "H" if kind.endswith("16") else "I"
    return (struct.pack("<" + c, n) if kind[:2] in ("bo", "le") else b"") + (struct.pack(">" + c, n) if kind[:2] in ("bo", "be") else b"")


class Edit:
    def __init__(self, path):
        self.path = path
        self.load()

    def load(self):
        self.d = isoread.Disc(self.path)
        self.out, self.lists, self.end = [], {}, self.d.n

    # ---- places
    def vd(self, words):
        d = self.d
        m = re.fullmatch(r"volume descriptor (\d+)", words)
        if m:
            return (d.start + 16 + int(m[1])) * SECTOR
        m = re.fullmatch(r"(?:sector|block) (\d+)", words)
        if m:
            return int(m[1]) * SECTOR
        m = re.fullmatch(r"primary descriptor of the session starting at block (\d+)", words)
        if m:
            return (int(m[1]) + 16) * SECTOR
        want = {"primary": (1, None), "enhanced": (2, 2), "first supplementary": (2, None), "joliet": (2, 1), "boot record": (0, None),
                "volume descriptor set terminator": (255, None)}
        t, v = need(want.get(words.replace(" descriptor", "") if words != "volume descriptor set terminator" else words), f"no descriptor by the words {words!r}")
        return need(next((o for o, a, b in d.vds if a == t and v in (None, b)), None), f"no {words}")

    def find(self, path, tree="plain"):
        """The records of a path in a tree: the sections of a file, one for anything else. Names: the identifier, with or without `;1`, or the NM name."""
        n = 1
        m = re.fullmatch(r"(.*)#(\d+)", path)
        if m:
            path, n = m[1], int(m[2])
        t = need(self.d.trees.get(tree), f"no {tree} tree")
        if path == "/":
            return t, t.root, [t.root_rec]
        f = t.root
        parts = path.strip("/").split("/")
        for k, p in enumerate(parts):
            p = re.sub(r"\[the letter (.), (\d+) times\]", lambda m: m[1] * int(m[2]), p)
            if p in (".", ".."):
                got = [need(f.own() if p == "." else f.up(), f"no {p} in {f.path}")]
            else:
                got = [r for r in f.recs if not r.fault and r.id not in (b"\0", b"\1") and t.recorded(r) == p] or \
                      [r for r in f.recs if not r.fault and r.id not in (b"\0", b"\1") and p in (re.sub(r"\.?;1$", "", t.recorded(r)), re.sub(r";1$", "", t.recorded(r)), t.shown(r))] or \
                      [r for r in f.recs if not r.fault and p.lower() == re.sub(r"\.?;1$", "", t.recorded(r)).lower()]
            need(got, f"no {p!r} in {f.path} of the {tree} tree")
            if k + 1 < len(parts):
                cl = got[0].first("CL")
                f = need(t.by_ext.get(struct.unpack("<I", cl.b[4:8])[0] if cl else got[0].ext), f"{p!r} is no directory that was read")
        need(len(got) >= n, f"{path} has {len(got)} record(s)")
        return t, f, got[n - 1:]

    def place(self, s):
        d = self.d
        if s == "system area":
            return 0
        m = re.fullmatch(r"sector (\d+)", s)
        if m:
            return int(m[1]) * SECTOR
        m = re.fullmatch(r"root directory record of the (.*)", s)
        if m:
            return self.vd(m[1]) + 156
        m = re.fullmatch(r"path table record of path (/\S+) of the path table \((little|big)-endian\)", s)
        if m:
            ext = self.find(m[1])[2][0].ext
            t = need(d.path_table(self.vd("primary"), "L" if m[2] == "little" else "M"), f"no {s}")
            return need([x[5] for x in t[0] if x[3] == ext], f"no record of {m[1]}")[0]
        m = re.fullmatch(r"(path table record identifier of )?(?:path table record (\d+) of the )?path table \((optional )?(little|big)-endian\)(?: of (?:the |descriptor )?(.*))?", s)
        if m:
            vd = self.vd((m[5] or "primary").replace(" descriptor", ""))
            kind = ("L" if m[4] == "little" else "M") + ("2" if m[3] else "")
            t = need(d.path_table(vd, kind), f"no {s}")
            if not m[2]:
                return t[0][0][5]
            need(len(t[0]) >= int(m[2]), f"the table has {len(t[0])} records")
            return t[0][int(m[2]) - 1][5] + (8 if m[1] else 0)
        if s.startswith("boot "):
            cat = d.le32(self.vd("boot record") + 71) * SECTOR
            m = re.fullmatch(r"boot catalog entry (\d+)", s)
            if m:
                return cat + 32 * int(m[1])
            if s == "boot catalog entry extension":
                return need(next((cat + o for o in range(64, SECTOR, 32) if d.at(cat + o, 1) == b"\x44"), None), "no extension")
            if s == "boot image of catalog entry 1":
                return d.le32(cat + 40) * SECTOR
            at = {"boot catalog validation entry": 0, "boot catalog default entry": 32, "boot catalog section header of section 1": 64, "boot catalog section entry 1 of section 1": 96}
            return cat + need(at.get(s, -1) + 1, f"no place {s!r}") - 1 if s in at else self.vd(s.replace(" descriptor", ""))
        m = re.fullmatch(r"(.*?) of path (/.*?)(?: in (?:the |tree )(plain|rock-ridge|joliet|enhanced)(?: tree)?)?", s)
        if not m:
            return self.vd(s)
        what, path, tree = m[1].replace(" of the directory record", ""), m[2], (m[3] or "plain").replace("rock-ridge", "plain")
        if what == "extent" and path == "/":
            t = need(d.trees.get(tree), f"no {tree} tree")
            return t.root.start
        t, f, recs = self.find(path, tree)
        r = recs[0]
        k = re.fullmatch(r"section (\d+)", what)
        if k:
            return need(recs[int(k[1]) - 1:int(k[1])], f"no {s}")[0].o
        k = re.fullmatch(r"(?:system use entry (\w\w)|(TF) stamps)(?: \(occurrence (\d+)\))?", what)
        if k:
            e = need([e for e in r.entries if e.sig == (k[1] or k[2])][int(k[3] or 1) - 1:], f"no {s}")[0]
            return e.o + (5 if k[2] else 0)
        k = re.fullmatch(r"SL component (\d+) of SL occurrence (\d+)", what)
        if k:
            e = [e for e in r.entries if e.sig == "SL"][int(k[2]) - 1]
            p = 5
            for _ in range(int(k[1]) - 1):
                p += 2 + e.b[p + 1]
            return e.o + p
        k = re.fullmatch(r"continuation area (\d+)", what)
        if k:
            need(len(r.areas) > int(k[1]), f"no {s}")
            return r.areas[int(k[1])][0]
        data = (r.ext + r.xar) * t.bs
        at = {"directory record": r.o, "directory record identifier": r.o + 33, "recording date and time": r.o + 18, "system use area": r.su, "extent": data,
              "extended attribute record": r.ext * t.bs, "zisofs file header": data, "zisofs block pointers": data + d.at(data + 12, 1)[0] * 4}
        return need(at.get(what), f"no place by the words {s!r}")

    def value(self, v, size, at):
        d = self.d
        v = re.sub(r" of the (?:unedited )?base$", "", v.strip())
        m = re.fullmatch(r"copy: the (\d+) bytes (?:at offset (\d+) )?of (?:the )?(.*?)(?: \((?!occurrence|little|big|optional)[^()]*\))?", v)
        if m:
            words = m[3]
            o = self.area if words == "this area" else self.place(words)
            return d.at(o + int(m[2] or 0), int(m[1]))
        m = re.fullmatch(r"the 16 bytes at offset (\d+)", v)
        if m:
            return d.at(self.start_of + int(m[1]), 16)
        if v.startswith("the le32 at offset 71 of the base's boot record"):
            return d.at(self.vd("boot record") + 71, 4)
        if v == "le16 (stored checksum word + 1)":
            return struct.pack("<H", (d.le16(at) + 1) & 0xFFFF)
        if v == "le32 (image size in 2048-byte sectors - 1)":
            return struct.pack("<I", d.n // SECTOR - 1)
        m = re.fullmatch(r"le32 \((start|end) of stored block 0 of (/\S+), from the start of the extent of path (/\S+)\)", v)
        if m:
            o = self.place(f"zisofs block pointers of path {m[2]}")
            if d.at(self.place(f"extent of path {m[2]}"), 4) != bytes.fromhex("37e45396"):
                raise ValueError(f"{m[2]} is not stored as a zisofs file")   # a writer leaves a file as it is that saves no block
            return struct.pack("<I", self.place(f"extent of path {m[2]}") + d.le32(o + 4 * (m[1] == "end")) - self.place(f"extent of path {m[3]}"))
        if v in ("00 fill", "fill 00"):
            return bytes(size)
        m = re.fullmatch(r"([0-9a-fA-F]+), then 00 fill", v)
        if m:
            return bytes.fromhex(m[1]).ljust(size, b"\0")
        v = re.sub(r" \([0-9a-f]+ hex\)$", "", v)
        m = re.fullmatch(r"(both|le|be)(16|32)[: ]\s*(\w+)", v)
        if m:
            return packed(m[1] + m[2], number(m[3]))
        m = re.fullmatch(r"ASCII text: (\d+) '(.)' followed by (\S+)", v)
        if m:
            return (m[2] * int(m[1]) + m[3]).encode()
        h = re.sub(r"^hex |\s", "", v)
        if re.fullmatch(r"[0-9a-fA-F]+", h) and len(h) == 2 * size:
            return bytes.fromhex(h)
        need(len(v) == size, f"value {v[:60]!r} for {size} bytes")
        return v.encode("latin1")

    # ---- words over whole directories
    def list_of(self, f):
        """The directory's records as bytes, to change; written at the end."""
        k = f.start
        if k not in self.lists:
            self.lists[k] = (f, [[r.o, bytearray(self.d.at(r.o, r.len))] for r in f.recs])
        return self.lists[k][1]

    def raw_of(self, r, f):
        return next(x for x in self.list_of(f) if x[0] == r.o)

    @staticmethod
    def built(rec, ident=None, use=None):
        """A record's bytes with another identifier or system use field; its length made even."""
        fi = rec[32]
        old_use = bytes(rec[33 + fi + 1 - fi % 2:])
        ident = bytes(rec[33:33 + fi]) if ident is None else ident
        use = old_use if use is None else use
        out = bytearray(rec[:33]) + ident + (b"" if len(ident) % 2 else b"\0") + use
        out += b"\0" * (len(out) % 2)
        need(len(out) <= 255 and ident, f"a record of {len(out)} bytes, an identifier of {len(ident)}")
        out[0], out[32] = len(out), len(ident)
        return out

    def fields(self, rec, pairs):
        for p in pairs:
            k, _, v = p.partition("=")
            at, kind = need(FIELDS.get(k), f"no key {k!r}")
            if kind == "hex":
                rec[at:at + 7] = bytes.fromhex(v)
                continue
            now = struct.unpack("<I" if kind == "both32" else "<H" if kind == "both16" else "<B", rec[at:at + {"both32": 4, "both16": 2, "byte": 1}[kind]])[0]
            if v.startswith("@"):
                m = re.fullmatch(r"@(.*?)(?:\+(\d+))?", v)
                n = self.where(m[1])[2][0].ext + int(m[2] or 0)
            else:
                n = now + number(v[1:]) if v.startswith("+") else number(v)
            b = packed(kind, n)
            rec[at:at + len(b)] = b

    def where(self, path):
        m = re.fullmatch(r"(plain|joliet|enhanced):(.*)", path)
        return self.find(m[2], m[1]) if m else self.find(path)

    @staticmethod
    def ident(text, t):
        return bytes.fromhex(text[4:]) if text.startswith("hex:") else text.encode("utf-16-be") if t.kind == "joliet" else text.encode()

    def entries(self, r, words):
        """The bytes of a list of entries, with the place where the word CE stands."""
        out, ce = b"", None
        for w in words:
            m = re.fullmatch(r"([A-Z0-9]{2})(?:\.(\d+))?:([0-9a-fA-F]*)", w)
            if w == "CE":
                ce, out = len(out), out + bytes(28)
            elif w.startswith("raw:"):
                out += bytes.fromhex(w[4:])
            elif w.startswith("pad:"):
                out += bytes(int(w[4:]))
            elif w.startswith("nm:"):
                n = w[3:].encode()
                out += b"NM" + bytes([5 + len(n), 1, 0]) + n
            elif m:
                body = bytes.fromhex(m[3])
                out += m[1].encode() + bytes([4 + len(body), int(m[2] or 1)]) + body
            else:
                m = need(re.fullmatch(r"([A-Z0-9]{2})(?:#(\d+))?", w), f"no entry by the word {w!r}")
                out += need([e for e in r.entries if e.sig == m[1]][int(m[2] or 1) - 1:], f"the record has no {w}")[0].b
        return bytearray(out), ce

    def word(self, w, a):
        d, put = self.d, lambda o, b: self.out.append((o, bytes(b)))
        if w == "put":
            need(len(a) == 4, "put STRUCTURE OFFSET SIZE VALUE")
            self.area = self.place(a[0]) if a[0].startswith("continuation area") else None
            self.start_of = self.place(a[0])
            at = self.start_of + int(a[1])
            v = self.value(a[3], int(a[2]), at)
            need(len(v) == int(a[2]), f"{len(v)} bytes for a size of {a[2]}")
            put(at, v)
        elif w == "sum":
            self.out.append(("sum",))
        elif w == "record":
            t, f, recs = self.where(a[0])
            if recs[0] is t.root_rec:
                b = bytearray(d.at(recs[0].o, 34))
                self.fields(b, a[1:])
                put(recs[0].o, b)
            else:
                self.fields(self.raw_of(recs[0], f)[1], a[1:])
        elif w == "sections":
            t, f, recs = self.where(a[0])
            x = self.list_of(f)
            k = x.index(self.raw_of(recs[0], f))
            need(len(x) >= k + int(a[1]), f"{f.path} has not {a[1]} records from there")
            name = bytes(x[k][1][33:33 + x[k][1][32]])
            for n in range(int(a[1])):
                x[k + n][1] = self.built(x[k + n][1], ident=name)
                x[k + n][1][25] = x[k + n][1][25] & 0x7F | (0x80 if n + 1 < int(a[1]) else 0)
        elif w == "drop":
            for p in a:
                t, f, recs = self.where(p)
                self.list_of(f).remove(self.raw_of(recs[0], f))
        elif w == "add":
            t, f, recs = self.where(a[0])
            f = f if recs[0] is t.root_rec else t.by_ext[recs[0].ext]
            r = bytearray(34)
            r[18:25] = f.recs[0].date
            r[28:32] = packed("both16", 1)
            r = self.built(r, ident=self.ident(a[2], t), use=b"")
            self.fields(r, a[3:])
            self.list_of(f).insert(int(a[1]), [None, r])
        elif w == "order":
            t, f, recs = self.where(a[0])
            f = f if recs[0] is t.root_rec else t.by_ext[recs[0].ext]
            x = self.list_of(f)
            n = [int(k) for k in a[1].split(",")]
            need(sorted(n) == list(range(len(x) - 2)), f"{f.path} has {len(x) - 2} records")
            x[2:] = [x[2 + k] for k in n]
        elif w == "rename":
            t, f, recs = self.where(a[0])
            x = self.raw_of(recs[0], f)
            x[1] = self.built(x[1], ident=self.ident(a[1], t))
        elif w == "use":
            t, f, recs = self.where(a[0])
            parts, places = [[]], [None]
            for e in a[1:]:
                if e == "--":
                    parts.append([])
                    places.append(None)
                elif len(parts) > 1 and places[-1] is None:
                    m = need(re.fullmatch(r"(\d+)\+(\d+)", e), f"BLOCK+OFFSET, not {e!r}")
                    places[-1] = (int(m[1]), int(m[2]))
                else:
                    parts[-1].append(e)
            built = [self.entries(recs[0], p) for p in parts]
            for k, (b, ce) in reversed(list(enumerate(built))):   # from the end, as an area's length counts the CE that it gets
                if k + 1 < len(built):
                    if ce is None:
                        ce = len(b)
                        b += bytes(28)
                    b[ce:ce + 28] = b"CE\x1c\1" + both32(places[k + 1][0]) + both32(places[k + 1][1]) + both32(len(built[k + 1][0]))
            for k in range(1, len(built)):
                put(places[k][0] * t.bs + places[k][1], built[k][0])
            x = self.raw_of(recs[0], f)
            x[1] = self.built(x[1], use=bytes(built[0][0]))
        elif w == "tables":
            vd = self.vd("primary")
            for which in "LM":
                x = d.path_table(vd, which)[0]
                n = [int(k) for k in a[0].split(",")]
                need(sorted(n) == [r[0] for r in x], f"the table has {len(x)} records")
                put(x[0][5], b"".join(d.at(x[k - 1][5], 8 + len(x[k - 1][1]) + len(x[k - 1][1]) % 2) for k in n))
        elif w == "blocks":
            self.blocks(int(a[0]), put)
        elif w == "fill":
            put(int(a[0]) * SECTOR, bytes.fromhex(a[1]) * int(a[2]))
        elif w == "copy":
            put(int(a[2]) * SECTOR, d.at(int(a[0]) * SECTOR, int(a[1]) * SECTOR))
        elif w == "append":
            with open(a[0], "rb") as h:
                put(int(a[1]) * SECTOR, h.read())
        elif w == "place":
            o = int(a[1]) * SECTOR
            with open(a[0], "rb") as h:
                size, at = os.fstat(h.fileno()).st_size, 0
                while at < size:
                    try:
                        at = os.lseek(h.fileno(), at, os.SEEK_DATA)
                    except OSError:                            # ENXIO: a hole up to the end
                        break
                    end = os.lseek(h.fileno(), at, os.SEEK_HOLE)
                    put(o + at, os.pread(h.fileno(), end - at, at))
                    at = end
            self.end = max(self.end, o + -(-size // SECTOR) * SECTOR)
        elif w == "grow":
            self.end += int(a[0]) * SECTOR
        else:
            raise Bad(f"no word {w!r}")

    def blocks(self, size, put):
        d = self.d
        need(size in (512, 1024) and all(t.bs == SECTOR for t in d.trees.values()), "blocks 512 or 1024, on a volume of 2048")
        k = SECTOR // size
        done = set()

        def times(o, both=True):
            if o not in done:
                done.add(o)
                put(o, both32(d.le32(o) * k) if both else struct.pack("<I", d.le32(o) * k))
        for t in d.trees.values():
            vd = t.vd
            times(vd + 80)
            put(vd + 128, packed("both16", size))
            for which, at in (("L", 140), ("L2", 144), ("M", 148), ("M2", 152)):
                order = "<" if which[0] == "L" else ">"
                n = struct.unpack(order + "I", d.at(vd + at, 4))[0]
                if n:
                    put(vd + at, struct.pack(order + "I", n * k))
                    for _, _, xar, ext, _, o in d.path_table(vd, which)[0]:
                        put(o + 1, bytes([xar * k]) + struct.pack(order + "I", ext * k))
            for r in [t.root_rec] + [r for f in t.dirs for r in f.recs]:
                times(r.o + 2)
                put(r.o + 1, bytes([r.xar * k]))
                for e in r.entries:
                    if e.sig in ("CE", "CL", "PL"):
                        times(e.o + 4)

    # ---- the end
    def flush(self):
        for f, recs in self.lists.values():
            t, data = f.tree, b""
            for _, r in recs:
                if len(data) % SECTOR + len(r) > SECTOR:
                    data = data.ljust(-(-len(data) // SECTOR) * SECTOR, b"\0")
                data += r
            need(len(data) <= f.size, f"{f.path}: {len(data)} bytes of records in a directory of {f.size}")
            self.out.append((f.start, data.ljust(f.size, b"\0")))
        with open(self.path, "r+b") as h:
            for x in self.out:
                if x[0] == "sum":
                    continue
                h.seek(x[0])
                h.write(x[1])
            if self.end > self.d.n:
                h.truncate(self.end)
            if ("sum",) in self.out:
                h.flush()
                at = self.d.le32(self.vd("boot record") + 71) * SECTOR
                h.seek(at)
                v = bytearray(h.read(32))
                v[28:30] = b"\0\0"
                v[28:30] = struct.pack("<H", -sum(struct.unpack("<16H", v)) & 0xFFFF)
                h.seek(at)
                h.write(v)


def main():
    a = sys.argv[1:]
    if len(a) < 2:
        print(__doc__)
        return 2
    try:
        e, group = Edit(a[0]), []
        for x in a[1:] + ["+"]:
            if x in ("+", "then"):
                if group:
                    e.word(group[0], group[1:])
                group = []
                if x == "then":
                    e.flush()
                    e.load()
            else:
                group.append(x)
        e.flush()
    except (Bad, isoread.struct.error, IndexError, ValueError) as x:
        print(f"isoedit: {type(x).__name__}: {x}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
