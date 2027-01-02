"""A reader of NTFS that makes every check the broken images are about, for wrongreaders.py: what a user of a reader sees (tree, names, data, streams, times,
attributes, links, extended attributes, descriptors, label, state), and nothing else. Read-only. Low-level pieces (fixups, run lists) come from rawntfs.py, the codecs of WOF from wofread.py.
A file over 64 MiB that WOF compressed is read in samples (the first and last two chunks and two in the middle).

A check is a named `need(...)`; a careless reader is this module with names in OFF, or with a function replaced (mistakes.py). It does not replay the log.
It raises Refused for the volume and Fault for one object; `walk` turns a Fault into the object's "fails". Python 3.10+, standard library only."""
import hashlib
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "machines" / "host"), str(HERE.parent / "machines" / "server")]
import compare  # noqa: E402  (only its security(): a descriptor as parts)
import rawntfs  # noqa: E402
import wofread  # noqa: E402

U = struct.unpack_from
OFF = set()          # checks that a careless reader does not make
END = 0xFFFFFFFF


sys.setrecursionlimit(20000)       # a chain of folders may be far deeper than Python's own limit


class Refused(Exception):
    """The volume is not opened."""


class Fault(Exception):
    """One object is in error."""


class Endless(Exception):
    """The reader never ends."""


def need(name, cond, why, exc=Fault):
    if not cond and name not in OFF:
        raise exc(why)


# ---- small decisions that a careless reader takes otherwise ----

def fold(vol, s):
    """Upper case by the volume's table."""
    out = []
    for c in s:
        n = ord(c)
        out.append(chr(vol.upcase[n]) if n < len(vol.upcase) else c)
    return "".join(out)


def decode(b):
    return b.decode("utf-16-le", "surrogatepass")


FIRST_USER = 16         # NT 4.0's convert puts a user's files into the records from 17 on


def listed(vol, parent, ref, key):
    """Whether an index entry of a folder is shown: not the DOS name, the root itself or the system files."""
    n, ns, name = ref & 0xFFFFFFFFFFFF, key[65], key[66:66 + 2 * key[64]]
    if ns == 2 or (parent == 5 and name == b".\0"):
        return False
    return not (n < FIRST_USER and parent == 5) and not (parent == 5 and n == 11)


def is_folder(rec, attrs):
    return rec.folder


def stride_of(vol):
    return 512


def cluster_of(spc, sector):
    return sector * (spc if spc <= 128 else 1 << 256 - spc)


def size_of(c, cluster):
    """The record and index block size bytes of the boot sector."""
    return c * cluster if c > 0 else 1 << -c


class Attr:
    def __init__(self, b, o):
        self.type, self.length, self.nonresident, nl, no, self.flags, self.instance = U("<IIBBHHH", b, o)
        need("attr-length", self.length >= 24 and not self.length % 8, "attribute length")
        need("attr-form", self.nonresident in (0, 1), "attribute form code")
        self.raw = a = bytes(b[o:o + self.length])
        need("attr-name", not nl or (no >= 16 and no + 2 * nl <= len(a)), "attribute name past the attribute")
        self.name = decode(bytes(b[o + no:o + no + 2 * nl]))
        self.runs, self.data, self.vcn, self.last, self.unit, self.alloc, self.valid = [], b"", 0, 0, 0, 0, 0
        if self.nonresident == 1:
            self.vcn, self.last, ro, self.unit = U("<QQHH", a, 16)
            self.alloc, self.size, self.valid = U("<QQQ", a, 40) if not self.vcn else (0, 0, 0)
            self.runoff = ro
        else:
            z, vo = U("<IH", a, 16)
            need("attr-value", vo + z <= self.length, "value past the attribute")
            self.data, self.size = bytes(b[o + vo:o + vo + z]), z


def runs(vol, a):
    """(count, lcn or None) of one attribute record, with the terminator and the volume's bounds."""
    b, i, lcn, out = a.raw[a.runoff:], 0, 0, []
    while True:
        need("run-end", i < len(b), "run list without its end")
        if i >= len(b) or not b[i]:
            break
        l, o = b[i] & 15, b[i] >> 4
        need("run-end", l and i + 1 + l + o <= len(b), "run past the attribute")
        n = int.from_bytes(b[i + 1:i + 1 + l], "little")
        here = None
        if o:
            lcn += int.from_bytes(b[i + 1 + l:i + 1 + l + o], "little", signed=True)
            if lcn != -1:
                need("run-bounds", 0 <= lcn and lcn + n <= vol.clusters, "run outside the volume")
                here = lcn
        out.append((n, here))
        i += 1 + l + o
        if len(out) > 100000:
            raise Endless()
    return out


class Vol:
    def __init__(self, path, offset=0, size=None):
        self.f, self.offset = open(path, "rb"), offset
        try:
            self.start(size)
        except BaseException:
            self.close()
            raise

    def close(self):
        self.f.close()

    def start(self, size):
        offset = self.offset
        self.f.seek(0, 2)
        self.length = size or self.f.tell() - offset
        self.boot = self.find_boot()
        b = self.boot
        need("boot-signature", b[3:11] == b"NTFS    ", "no NTFS boot sector", Refused)
        self.sector, spc = U("<HB", b, 11)
        need("boot-sector-size", self.sector in (512, 1024, 2048, 4096), "bytes per sector", Refused)
        self.cluster = cluster_of(spc, self.sector)
        need("boot-cluster", self.cluster and not self.cluster & self.cluster - 1 and self.cluster <= 2 << 20, "cluster size", Refused)
        self.sectors, self.mft, self.mirror = U("<QQQ", b, 40)
        self.clusters = self.sectors * self.sector // self.cluster
        # an image that ends before the volume does is read as far as it goes: what lies behind its end fails by itself (read-bounds)
        need("boot-mft", self.mft < self.clusters and self.mirror < self.clusters, "MFT outside the volume", Refused)
        self.record = size_of(U("<b", b, 64)[0], self.cluster)
        self.index = size_of(U("<b", b, 68)[0], self.cluster)
        need("boot-record-size", self.record in (1024, 4096), "record size", Refused)
        need("boot-index-size", 512 <= self.index <= 65536 and not self.index & self.index - 1, "index block size", Refused)
        self.cache, self.mft_runs, self.upcase, self.steps = {}, [], [], 0
        self.load_table()

    def find_boot(self):
        return self.at(0, 512)

    def at(self, o, n):
        if o < 0 or o >= self.length or n <= 0:
            return b""
        self.f.seek(self.offset + o)
        return self.f.read(min(n, self.length - o))

    def tick(self, n=1):
        self.steps += n
        if self.steps > 40000000:
            raise Endless()

    def unfix(self, b, name):
        o, n = U("<HH", b, 4)
        stride = stride_of(self)
        need(name + "-count", n == len(b) // 512 + 1 and o + 2 * n <= len(b), "update sequence count")
        ok = True
        for i in range(1, min(n, len(b) // stride + 1)):
            e = i * stride - 2
            ok &= b[e:e + 2] == b[o:o + 2]
            b[e:e + 2] = b[o + 2 * i:o + 2 * i + 2]
        need(name + "-fixup", ok, "torn record")

    def parse(self, b, n):
        rec = type("Rec", (), {})()
        rec.n, rec.attrs = n, []
        need("record-signature", b[:4] == b"FILE", "no FILE signature")
        self.unfix(b, "record")
        rec.seq, rec.links, first, rec.flags, rec.used, alloc = U("<HHHHII", b, 16)
        rec.base = U("<Q", b, 32)[0]
        rec.in_use, rec.folder = bool(rec.flags & 1), bool(rec.flags & 2)
        need("record-used", rec.used <= len(b), "used size past the record")
        need("record-number", self.ntfs31 is False or U("<H", b, 4)[0] < 48 or U("<I", b, 44)[0] == n & 0xFFFFFFFF, "record number")
        o, last = first, None
        limit = min(rec.used, len(b)) if "record-used-attr" not in OFF else len(b)
        while True:
            need("attr-end", o + 4 <= limit, "attributes without their end")
            if o + 8 > len(b):
                break
            t, l = U("<II", b, o)
            if t == END:
                break
            need("attr-length", l >= 24 and not l % 8, "attribute length")
            need("attr-end", o + l <= limit, "attribute past the used size")
            if o + l > len(b):
                break
            if l < 24:
                if l < 8:
                    raise Endless()
                o += l
                continue
            a = Attr(b, o)
            key = (a.type, fold(self, a.name) if self.upcase else a.name.upper())
            need("attr-order", last is None or key >= last, "attributes out of order")
            last = key
            rec.attrs.append(a)
            o += l
        rec.b = bytes(b)
        return rec

    ntfs31 = False

    def raw_record(self, n):
        o, left = n * self.record, b""
        for c, lcn in self.mft_runs:
            if o < c * self.cluster:
                left += self.at(lcn * self.cluster + o, min(self.record - len(left), c * self.cluster - o))
                o = 0
                if len(left) >= self.record:
                    break
            else:
                o -= c * self.cluster
        return bytearray(left)

    def get(self, n):
        self.tick()
        if n not in self.cache:
            need("record-bounds", n < self.mft_records, "record number past the table")
            b = self.raw_record(n)
            need("record-bounds", len(b) == self.record, "record past the runs of the table")
            self.cache[n] = self.parse(b.ljust(self.record, b"\0"), n)
        return self.cache[n]

    def load_table(self):
        self.mft_records = 1 << 40
        try:
            zero = self.first_record()
            data = [a for a in zero.attrs if a.type == 0x80 and not a.name]
            need("mft-data", data, "the MFT has no data", Refused)
            self.mft_runs = runs(self, data[0])
            self.mft_records = self.table_length(data[0]) // self.record
            self.cache[0] = zero
            lst = [a for a in zero.attrs if a.type == 0x20]
            if lst:
                t = self.value(lst[0])
                for typ, _, name, vcn, ref, _ in self.list_entries(t):
                    if typ == 0x80 and vcn:
                        ext = next((a for a in self.get(ref & 0xFFFFFFFFFFFF).attrs if a.type == 0x80 and a.vcn == vcn), None)
                        need("mft-extent", ext, "the MFT's list cannot be followed", Refused)
                        self.mft_runs = self.mft_runs + runs(self, ext)
            vol = self.attributes(3)
            info = next((a for a in vol if a.type == 0x70), None)
            need("volume-information", info, "no volume information", Refused)
            d = info.data if info else b""
            self.version = "%d.%d" % tuple(d[8:10]) if len(d) >= 10 else "0.0"
            self.flags = U("<H", d, 10)[0] if len(d) >= 12 else 0
            need("version", self.version in ("1.2", "3.0", "3.1"), "version", Refused)
            label = next((a for a in vol if a.type == 0x60), None)
            self.label = self.read_label(label) if label else ""
            self.load_upcase()
            self.ntfs31 = self.version == "3.1"
        except Fault as e:
            raise Refused(str(e)) from None

    def first_record(self):
        try:
            return self.parse(bytearray(self.at(self.mft * self.cluster, self.record)), 0)
        except Fault as e:
            if "mft-mirror" in OFF:
                raise
            return self.parse(bytearray(self.at(self.mirror * self.cluster, self.record)), 0)

    def table_length(self, data):
        return data.valid

    def read_label(self, a):
        z = a.size
        need("label-length", z <= 256 and not z % 2 and not a.nonresident, "label length", Refused)
        return a.data.decode("utf-16-le", "replace")

    def load_upcase(self):
        a = self.stream(10, "")
        need("upcase-size", a and a[0].size == 131072, "UpCase size", Refused)
        d = self.all(a)
        self.upcase = list(U("<%dH" % (len(d) // 2), d))

    # ---- attributes ----

    def list_entries(self, t):
        o = 0
        while o + 26 <= len(t):
            self.tick()
            typ, l, nl, no, vcn, ref, inst = U("<IHBBQQH", t, o)
            need("list-length", l >= 26 and not l % 8 and o + l <= len(t), "list entry length")
            if l < 26:
                raise Endless()
            yield typ, l, decode(t[o + no:o + no + 2 * nl]), vcn, ref, inst
            o += l

    def value(self, a):
        return a.data if not a.nonresident else self.all([a])

    def attributes(self, n):
        rec = self.get(n)
        need("record-in-use", rec.in_use, "record not in use")
        lst = [a for a in rec.attrs if a.type == 0x20]
        if not lst:
            return rec.attrs
        return self.from_list(rec, lst[0])

    def from_list(self, rec, lst):
        t = self.value(lst)
        out, seen = [], set()
        for typ, _, name, vcn, ref, inst in self.list_entries(t):
            n, seq = ref & 0xFFFFFFFFFFFF, ref >> 48
            need("list-self", typ != 0x20, "the list lists itself")
            r = self.get(n)
            need("list-sequence", r.seq == seq and r.in_use, "list entry's sequence number")
            need("list-base", n == rec.n or r.base & 0xFFFFFFFFFFFF == rec.n, "extension of another record")
            a = self.match(r, typ, name, vcn, inst)
            need("list-attribute", a, "list entry without its attribute")
            if a is not None and (n, a.instance, a.type) not in seen:
                seen.add((n, a.instance, a.type))
                out.append(a)
        return out + [a for a in rec.attrs if a.type == 0x20]

    def match(self, r, typ, name, vcn, inst):
        return next((a for a in r.attrs if a.type == typ and a.name == name and a.vcn == vcn and a.instance == inst), None)

    def stream(self, n, name, typ=0x80, attrs=None):
        """The pieces of one attribute in order of their first virtual cluster."""
        parts = [a for a in (self.attributes(n) if attrs is None else attrs) if a.type == typ and a.name == name]
        return self.pieces_of(parts)

    def pieces_of(self, parts):
        parts = sorted(parts, key=lambda a: a.vcn)
        if not parts:
            return []
        need("data-duplicate", not (len(parts) > 1 and any(not a.nonresident or a.vcn == parts[0].vcn for a in parts[1:])), "two attributes of one name")
        return parts

    def extent(self, parts):
        """[(count, lcn or None)] of a nonresident attribute, checked against its sizes."""
        a, out, at = parts[0], [], 0
        for p in parts:
            need("run-contiguous", p.vcn == at, "pieces do not follow each other")
            r = runs(self, p)
            out += r
            n = sum(c for c, _ in r)
            need("run-cover", p.vcn + n == (p.last + 1 & 0xFFFFFFFFFFFFFFFF), "runs do not reach the last virtual cluster")
            at += n
        compressed = a.flags & 0x80FF
        need("data-sizes", a.size <= a.alloc and a.valid <= a.alloc and (compressed or at * self.cluster >= a.alloc), "sizes against the runs")
        return out

    def chunks(self, parts):
        """(offset, bytes) of what a nonresident attribute holds: holes and bytes past the valid length are left out."""
        a = parts[0]
        if not a.nonresident:
            yield 0, a.data[:a.size]
            return
        rl = self.extent(parts)
        size = self.data_size(a)
        valid = self.valid_length(a)
        flags = a.flags & 0xFF
        need("compression-flags", flags in (0, 1), "compression method")
        if self.compressed(a):
            yield from self.decompressed(a, rl, valid)
            return
        at = 0
        for c, lcn in rl:
            z = c * self.cluster
            if lcn is not None and at < valid:
                left = min(z, valid - at)
                for i in range(0, left, 1 << 20):
                    n = min(left - i, 1 << 20)
                    d = self.at(self.byte_of(lcn) + i, n)
                    need("read-bounds", len(d) == n, "data past the image")
                    self.tick()
                    yield at + i, d
            at += z
        _ = size

    def data_size(self, a):
        return a.size

    def byte_of(self, lcn):
        return lcn * self.cluster

    def next_chunk(self, p, n):
        return p + 2 + n

    def chunk_is_compressed(self, h):
        return bool(h & 0x8000)

    def stored_raw(self, have, per):
        """A unit with every cluster allocated holds its bytes as they are."""
        return have == per

    def reparse_applies(self):
        return self.version != "1.2"

    def valid_length(self, a):
        need("valid-length", a.valid <= a.size, "valid length past the size")
        return min(a.valid, a.size) if "valid-ignored" not in OFF else a.size

    def compressed(self, a):
        return bool(a.flags & 0xFF)

    def unit_bytes(self, a):
        need("compression-unit", a.unit == 4, "compression unit")
        return (1 << a.unit) * self.cluster

    def decompressed(self, a, rl, valid):
        unit = self.unit_bytes(a)
        per = unit // self.cluster
        flat, vcn = [], 0
        for c, lcn in rl:
            if c > 1 << 24:
                raise Endless()
            flat += [None if lcn is None else lcn + i for i in range(c)]
        for u in range(0, len(flat), per):
            self.tick()
            at = u * self.cluster
            if at >= valid:
                break
            have = []
            for x in flat[u:u + per]:
                if x is None:
                    break
                have.append(x)
            need("compression-shape", all(x is None for x in flat[u + len(have):u + per]), "allocated cluster behind a hole in a unit")
            have = [x for x in flat[u:u + per] if x is not None]
            if not have:
                continue
            raw = b"".join(self.at(self.byte_of(x), self.cluster) for x in have)
            data = raw if self.stored_raw(len(have), per) else self.lznt(raw, unit)
            yield at, data[:valid - at]

    def lznt(self, raw, unit):
        out, p = bytearray(), 0
        while p + 2 <= len(raw) and len(out) < unit:
            h = U("<H", raw, p)[0]
            if not h:
                break
            n = (h & 0xFFF) + 1
            need("lznt-chunk", p + 2 + n <= len(raw), "chunk past the stored bytes")
            body = raw[p + 2:p + 2 + n]
            start = len(out)
            if self.chunk_is_compressed(h):
                self.chunk(out, body, start)
            else:
                out += body
            need("lznt-limit", len(out) - start <= 4096, "chunk larger than 4096 bytes")
            if len(out) - start < 4096 and len(out) < unit:
                out += bytes(start + 4096 - len(out))
            p = self.next_chunk(p, n)
        return bytes(out[:unit]).ljust(unit, b"\0")

    def chunk(self, out, body, start):
        i = 0
        while i < len(body):
            flags = body[i]
            i += 1
            for bit in range(8):
                if i >= len(body):
                    break
                if not flags >> bit & 1:
                    out.append(body[i])
                    i += 1
                    continue
                need("lznt-token", i + 2 <= len(body) and len(out) > start, "back reference cut")
                t = U("<H", body, i)[0]
                i += 2
                bits = self.split(len(out) - start)
                length, back = (t & (1 << bits) - 1) + 3, (t >> bits) + 1
                need("lznt-back", back <= len(out) - start, "back reference before the chunk")
                for _ in range(length):
                    out.append(out[-back] if back <= len(out) else 0)
                if len(out) > 1 << 22:
                    raise Endless()

    def split(self, pos):
        bits, i = 12, pos - 1
        while i >= 0x10:
            bits -= 1
            i >>= 1
        return bits

    def all(self, parts):
        a = parts[0]
        if not a.nonresident:
            return a.data
        need("value-size", a.size <= 1 << 26, "too large for one piece")
        out = bytearray(a.size)
        for at, d in self.chunks(parts):
            out[at:at + len(d)] = d
        return bytes(out[:a.size])

    # ---- indexes ----

    def node(self, b, at, folder, budget):
        """The entries of one node header at `at`: (entry bytes, child vcn or None)."""
        first, used, alloc, flags = U("<IIII", b, at)
        need("index-used", used <= alloc and at + alloc <= len(b) and first >= 16, "index node sizes")
        o, end = at + first, at + used if "index-used" not in OFF else len(b)
        out = []
        while True:
            need("index-end", o + 16 <= end, "index node without its end entry")
            if o + 16 > len(b):
                break
            l, k, fl = U("<HHH", b, o + 8)
            need("index-entry", l >= 16 and not l % 8 and o + l <= end and 16 + k <= l, "index entry length")
            if l < 16:
                if "index-entry-stops" in OFF:
                    break
                raise Endless()
            child = U("<Q", b, o + l - 8)[0] if fl & 1 else None
            out.append((bytes(b[o:o + l]), k, fl, child))
            if fl & 2:
                break
            o += l
        return out

    def vcn_unit(self, size):
        return self.cluster if size >= self.cluster else 512

    def index_size(self, root):
        return U("<I", root, 8)[0]

    def index_keys(self, n, name="$I30"):
        """(entry, key length) of every key of a folder's index in order, by a walk of the tree."""
        attrs = self.attributes(n)
        root = [a for a in attrs if a.type == 0x90 and a.name == name]
        need("index-root", root, "no index root")
        r = root[0].data
        size = self.index_size(r)
        # a volume of 1.2 may give a folder another block size than the boot sector's (NTFS-VAL-INDEX-008; Windows reads it)
        need("index-block-size", size and not size & size - 1 and (self.version == "1.2" or size == self.index), "index block size")
        alloc = self.pieces_of([a for a in attrs if a.type == 0xA0 and a.name == name])
        data = self.all(alloc) if alloc else b""
        yield from self.walk_node(self.node(r, 16, n, 0), data, size, set())

    def walk_node(self, entries, data, size, seen):
        for e, k, fl, child in entries:
            if child is not None:
                yield from self.block(data, size, child, seen)
            if not fl & 2:
                yield e, k

    def block(self, data, size, vcn, seen):
        self.tick()
        need("index-loop", vcn not in seen, "index block visited twice")
        if len(seen) > 100000:
            raise Endless()
        seen.add(vcn)
        o = vcn * self.vcn_unit(size)
        b = bytearray(data[o:o + size])
        need("index-outside", len(b) == size, "index block outside the allocation")
        need("index-signature", b[:4] == b"INDX", "index block signature")
        self.unfix(b, "index")
        need("index-vcn", U("<Q", b, 16)[0] == vcn, "index block's own number")
        yield from self.walk_node(self.node(b, 24, 0, 0), data, size, seen)

    def entries(self, n):
        """[(reference, key)] of a folder, sorted as the index gives them."""
        out, last = [], None
        for e, k in self.index_keys(n):
            ref, key = U("<Q", e)[0], e[16:16 + k]
            need("index-key", k >= 66 and 66 + 2 * key[64] <= k and key[64], "name key")
            if k < 66:
                continue
            name = decode(key[66:66 + 2 * key[64]])
            here = fold(self, name)
            need("index-order", last is None or here >= last, "index out of order")
            last = here
            out.append((ref, key))
        return out

    def lookup(self, entries, name):
        if self.named is None or self.named[0] is not entries:
            exact, folded = {}, {}
            for e in entries:
                n = decode(e[1][66:66 + 2 * e[1][64]])
                exact.setdefault(n, e)
                folded.setdefault(fold(self, n), e)
            self.named = (entries, exact, folded)
        return self.named[1].get(name) or self.named[2].get(fold(self, name))

    named = None

    # ---- what a user sees ----

    def descriptor(self, si, attrs):
        own = [a for a in attrs if a.type == 0x50]
        if own:
            return self.parts(self.value(own[0]))
        sid = U("<I", si, 52)[0] if len(si) >= 72 else 0
        if not sid:
            return None
        return self.parts(self.shared(sid))

    def parts(self, b):
        if not b:
            return None
        try:
            self.acl_sizes(b)
            return compare.security(b)
        except (struct.error, IndexError, ValueError):
            raise Fault("security descriptor") from None

    def acl_sizes(self, b):
        for x in U("<2I", b, 12):
            if not x:
                continue
            size, count = U("<HH", b, x + 2)
            at = x + 8
            for _ in range(count):
                n = U("<H", b, at + 2)[0] if at + 4 <= len(b) else 0
                need("acl-size", n >= 8 and at + n <= x + size, "access list's count against its size")
                if n < 8:
                    raise Endless()
                at += n

    def shared(self, sid):
        entry = None
        for e, k in self.index_keys(9, "$SII"):
            off = U("<H", e)[0]
            if U("<I", e, 16)[0] == sid:
                entry = U("<IIQI", e, off)
                break
        entry = self.nearest(entry, sid)
        need("sec-missing", entry, "no descriptor for the id")
        if not entry:
            return b""
        _, i, o, z = entry
        sds = self.stream(9, "$SDS")
        need("sec-bounds", sds and o + z <= sds[0].size and z > 20, "descriptor outside the stream")
        data = self.all(sds)
        hdr = U("<IIQI", data, o)
        need("sec-header", hdr == entry, "the stored entry header differs from the index")
        return data[o + 20:o + z]

    def nearest(self, entry, sid):
        return entry

    def reparse(self, attrs):
        q = self.pieces_of([a for a in attrs if a.type == 0xC0])
        if not q:
            return None
        d = self.all(q)
        need("reparse-size", len(d) >= 8, "reparse point too short")
        tag, n = U("<IH", d)
        head = 8 if d[3] & 0x80 else 24
        need("reparse-length", n + head == len(d), "reparse data length")
        out = {"tag": tag}
        if tag in (0xA0000003, 0xA000000C):
            o = 16 if tag == 0xA0000003 else 20
            so, sn, po, pn = U("<4H", d, 8)
            need("reparse-names", o + so + sn <= len(d) and o + po + pn <= len(d), "names outside the reparse data")
            out["target"] = self.target(d, o, so, sn, po, pn)
        elif tag == 0xA000001D:
            out["target"] = d[12:].decode("utf-8", "replace")
        return out

    def target(self, d, o, so, sn, po, pn):
        return d[o + so:o + so + sn].decode("utf-16-le", "surrogatepass")

    def eas(self, attrs):
        info = [a for a in attrs if a.type == 0xD0]
        q = self.pieces_of([a for a in attrs if a.type == 0xE0])
        d = self.all(q) if q else b""
        need("ea-info", not info or len(info[0].data) == 8 and U("<I", info[0].data, 4)[0] == len(d), "extended attribute information")
        out, g = {}, 0
        while g + 8 <= len(d):
            self.tick()
            nx, fl, nl, vl = U("<IBBH", d, g)
            end = g + 9 + nl + vl
            need("ea-entry", end <= len(d) and (not nx or nx >= 9 + nl + vl and not nx % 4 and g + nx <= len(d)), "extended attribute entry")
            out[d[g + 8:g + 8 + nl].decode("latin-1").upper()] = self.ea_value(d, g, nl, vl)
            step = self.ea_next(nx, nl, vl)
            if step is None:
                break
            g += step
        return out

    def ea_value(self, d, g, nl, vl):
        return hashlib.sha256(d[g + 9 + nl:g + 9 + nl + vl]).hexdigest()[:16]

    def ea_next(self, nx, nl, vl):
        return nx or None

    def standard(self, attrs):
        a = [x for x in attrs if x.type == 0x10]
        need("info-missing", a, "no standard information")
        d = a[0].data if a else b""
        need("info-length", len(d) >= 48, "standard information too short")
        return d

    def content_of(self, parts):
        """[size, sum over the 512-byte blocks that are not zero]."""
        h = hashlib.sha256()
        for at, d in self.chunks(parts):
            for i in range(0, len(d), 512):
                piece = d[i:i + 512]
                if piece.count(0) != len(piece):
                    h.update(struct.pack("<Q", at + i) + piece.ljust(512, b"\0"))
        return [self.data_size(parts[0]), h.hexdigest()[:16]]

    def object(self, ref, key, parent):
        n, seq = ref & 0xFFFFFFFFFFFF, ref >> 48
        rec = self.get(n)
        need("reference-sequence", rec.seq == seq or not seq, "sequence number of the reference")
        attrs = self.attributes(n)
        si = self.standard(attrs)
        o = {"type": "dir" if is_folder(rec, attrs) else "file", "attr": U("<I", si, 32)[0] & 0xFFFF}
        o.update(zip(("btime", "mtime", "ctime", "atime"), U("<4Q", si)))
        names = [a.data for a in attrs if a.type == 0x30]
        o["links"] = sum(1 for d in names if d[65] != 2)
        need("link-count", rec.links == len(names), "link count against the names")
        for d in names:
            need("name-length", 66 + 2 * d[64] <= len(d), "file name length")
        o["streams"] = {}
        for name in sorted({a.name for a in attrs if a.type == 0x80}):
            if not name and o["type"] == "dir":
                continue
            parts = self.pieces_of([a for a in attrs if a.type == 0x80 and a.name == name])
            encrypted = parts[0].flags & 0x4000
            o["streams"][name] = ["encrypted", self.data_size(parts[0])] if encrypted and "encrypted" not in OFF else self.content_of(parts)
        named = [x for x in o["streams"] if x]
        if named:
            o["by_name"] = [self.lookup_stream(named, x) for x in named]
            o["by_other_case"] = [self.lookup_stream(named, x.swapcase()) for x in named]
        o.update(self.more(n, attrs, si))
        tag = o.get("reparse")
        if tag == 0x80000013:       # a deduplicated file: its unnamed stream is sparse, the content is in the chunk store
            self.deduplicated(o)
        if tag == 0x80000017:
            self.wof(attrs, o)
        return o

    # ---- files that a filter keeps elsewhere ----

    def deduplicated(self, o):
        if "" in o["streams"]:
            o["streams"][""] = ["deduplicated", o["streams"][""][0]]

    def wof(self, attrs, o):
        """The unnamed stream of a file that WOF compressed is its decompressed content."""
        data = self.wof_data(attrs)
        if data is None:
            return
        size, pieces = data
        h = hashlib.sha256()
        for at, d in pieces:
            for i in range(0, len(d), 512):
                piece = d[i:i + 512]
                if piece.count(0) != len(piece):
                    h.update(struct.pack("<Q", at + i) + piece.ljust(512, b"\0"))
        o["streams"].pop("WofCompressedData", None)
        o["streams"][""] = [size, h.hexdigest()[:16]]
        o.pop("by_name", None)
        o.pop("by_other_case", None)

    def wof_algorithm(self, d):
        """The algorithm of the file provider, or None where the reparse value is not one of it."""
        need("wof-version", len(d) >= 24 and U("<III", d, 8) == (1, 2, 1), "WOF version or provider")
        a = U("<I", d, 20)[0]
        need("wof-algorithm", a <= 3, "WOF algorithm")
        return a if a <= 3 else 0

    def wof_chunk_size(self, algorithm):
        return (4096, 32768, 8192, 16384)[algorithm]

    def wof_entry_width(self, size):
        return 8 if size > 0xFFFFFFFF else 4

    def wof_stored_raw(self, stored, want):
        return stored == want

    def wof_decode(self, algorithm, raw, want):
        if algorithm == 1:
            return wofread.lzx(raw, want)
        return wofread.xpress(raw, want, "wof-table" not in OFF)

    def read_range(self, parts, o, n):
        a = parts[0]
        if not a.nonresident:
            return a.data[o:o + n]
        out, at = bytearray(), 0
        for c, lcn in self.extent(parts):
            z = c * self.cluster
            if o + len(out) < at + z and len(out) < n:
                skip = o + len(out) - at
                m = min(z - skip, n - len(out))
                out += bytes(m) if lcn is None else self.at(lcn * self.cluster + skip, m)
            at += z
        return bytes(out)

    def wof_data(self, attrs):
        """(size, [(offset, bytes)]) of a WOF file, or None."""
        value = self.all(self.pieces_of([a for a in attrs if a.type == 0xC0]))
        algorithm = self.wof_algorithm(value)
        plain = self.pieces_of([a for a in attrs if a.type == 0x80 and not a.name])
        parts = self.pieces_of([a for a in attrs if a.type == 0x80 and a.name == "WofCompressedData"])
        need("wof-stream", plain and parts, "no compressed stream")
        size, stored_size = plain[0].size, parts[0].size
        chunk = self.wof_chunk_size(algorithm)
        count, width = (size + chunk - 1) // chunk, self.wof_entry_width(size)
        first = (size + self.wof_chunk_size(algorithm) - 1) // chunk
        table = max(0, first - 1) * (8 if size > 0xFFFFFFFF else 4)

        def offset(i):
            return 0 if not i else int.from_bytes(self.read_range(parts, (i - 1) * width, width), "little")

        def piece(i):
            self.tick()
            lo = offset(i)
            hi = offset(i + 1) if i + 1 < count else stored_size - table
            want = min(chunk, size - i * chunk)
            need("wof-offsets", lo < hi and table + hi <= stored_size and hi - lo <= want, "WOF chunk offsets")
            raw = self.read_range(parts, table + lo, max(0, min(hi - lo, 2 * chunk)) if hi > lo else 2 * chunk)
            return i * chunk, raw[:want] if self.wof_stored_raw(len(raw), want) else self.wof_decode(algorithm, raw, want)

        which = range(count) if size <= 1 << 26 else (0, 1, count // 2, count // 2 + 1, count - 2, count - 1)
        return size, (piece(i) for i in which)

    def more(self, n, attrs, si):
        out = {}
        out["sd"] = self.descriptor(si, attrs)
        r = self.reparse(attrs) if self.reparse_applies() else None
        oid = [a for a in attrs if a.type == 0x40]
        if oid:
            out["object_id"] = self.value(oid[0]).hex()
        if r:
            out["reparse"] = r["tag"]
            out["target"] = r.get("target")
        e = self.eas(attrs)
        if e:
            out["eas"] = e
        extra = sorted(a.name for a in attrs if a.type == 0x100)
        if extra:
            out.update(self.utility(extra))
        return out

    def utility(self, names):
        return {}

    def lookup_stream(self, names, want):
        return next((x for x in names if x == want), None) or next((x for x in names if fold(self, x) == fold(self, want)), None)

    def descend(self, o):
        return o["type"] == "dir" and o.get("reparse") not in (0xA0000003, 0xA000000C)

    def walk(self):
        """{path: object}; an object that fails has "fails"."""
        tree = {}

        def folder(n, path, above):
            self.tick()
            need("folder-loop", n not in above, "folder is its own ancestor")
            if n in above:
                raise Endless()
            entries = self.entries(n)
            for ref, key in entries:
                if not listed(self, n, ref, key):
                    continue
                name = decode(key[66:66 + 2 * key[64]])
                p, k = path + "/" + name, 2
                while p in tree:
                    p, k = f"{path}/{name}#{k}", k + 1
                child = ref & 0xFFFFFFFFFFFF
                try:
                    # the entry is in error, not the folder that holds it
                    need("name-chars", "/" not in name and "\0" not in name, "character that no name holds")
                    need("index-parent", U("<Q", key)[0] & 0xFFFFFFFFFFFF == n, "entry of another folder")
                    o = self.object(ref, key, n)
                    other = name.swapcase()
                    if other != name:
                        hit = self.lookup(entries, other)
                        o["other"] = "ENOENT" if hit is None else "itself" if hit[0] == ref else "another"
                    hit = self.lookup(entries, name)
                    if hit is None or hit[0] != ref:
                        o["opens"] = None if hit is None else hit[0] & 0xFFFFFFFFFFFF
                except Fault as e:
                    o = {"fails": str(e)}
                except (struct.error, IndexError, ValueError, UnicodeError, OverflowError, ZeroDivisionError) as e:
                    o = {"fails": type(e).__name__}
                tree[p] = o
                if o.get("type") and self.descend(o) and len(tree) < 100000:
                    try:
                        folder(child, p, above | {n})
                    except Fault as e:
                        o["fails"] = str(e)
                    except (struct.error, IndexError, ValueError, UnicodeError) as e:
                        o["fails"] = type(e).__name__
        try:
            folder(5, "", set())
        except Fault as e:
            tree["/"] = {"fails": str(e)}
        self.journal(tree)
        return tree

    def journal(self, tree):
        """The change journal, the one file of the extension folder that is shown."""
        try:
            found = [(ref, key) for ref, key in self.entries(11) if decode(key[66:66 + 2 * key[64]]) == "$UsnJrnl"]
        except (Fault, struct.error, IndexError, ValueError, UnicodeError):
            return
        for ref, key in found:
            try:
                tree["/$Extend/$UsnJrnl"] = self.object(ref, key, 11)
            except Fault as e:
                tree["/$Extend/$UsnJrnl"] = {"fails": str(e)}
            except (struct.error, IndexError, ValueError, UnicodeError) as e:
                tree["/$Extend/$UsnJrnl"] = {"fails": type(e).__name__}

    def volume(self):
        return {"label": self.label, "version": self.version, "dirty": bool(self.flags & 1), "cluster": self.cluster, "bytes": self.sectors * self.sector}


def everything(path, cls=None):
    """{"refused": why}, {"endless": True} or {"volume": ..., "tree": ...}."""
    v = None
    try:
        v = (cls or Vol)(str(path))
        return {"volume": v.volume(), "tree": v.walk()}
    except Endless:
        return {"endless": True}
    except RecursionError:
        return {"endless": True}
    except (Refused, Fault, ArithmeticError, LookupError, ValueError, TypeError, OSError, MemoryError, struct.error) as e:
        return {"refused": f"{type(e).__name__}: {e}"[:120]}
    finally:
        if v is not None:
            v.close()
