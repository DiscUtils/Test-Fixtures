"""A reader of VMDK disks with switchable mistakes, for mistakes.py: written from the notes of vmdk-spec 5.0, apart from forms.py and the areas' designs, which make the images.
open_disk(files, place, switches) -> a disk with size, sector (ddb.logicalSectorSize, else 512) and read(at, n): segments ("zero", n), ("data", bytes) or ("error", n). It raises Refused for a disk that it
does not take; every other exception is a crash, Endless a loop. Without a switch it is the strict right reader: a file or parent that is missing, too short or another one gives
errors where it is needed and nowhere else; an unknown version, flag, type or method, a broken text or a directory outside the file refuses the disk.
It knows sparse, split and flat extents, chains, and streams (compressed grains by the tables, the footer, or with the switch `walk` by the markers).
A mistake is a switch: one of the words below, or an area's own, designs.reader_mistake(name, Sparse=..., Flat=..., Disk=...): mixins whose methods stand before the ones here."""
import posixpath, re, struct, zlib
SECTOR = 512
AT_END = 0xFFFFFFFFFFFFFFFF
TYPES = ("monolithicsparse", "monolithicflat", "twogbmaxextentsparse", "twogbmaxextentflat", "streamoptimized", "vmfs")
OWN = {}                    # the areas' switches: name -> {"Sparse": mixin, ...}
KNOWN = {"redundant_directory", "lost_table_is_absent", "lost_table_crashes", "zero_is_sector", "grains_in_order", "text_file_only", "size_from_geometry", "zero_for_parent", "any_parent_cid", "file_name_only", "no_cid_check",
         "inflate_at_0", "inflate_at_16", "inflate_next_sector", "raw_deflate", "size_capped", "sectors_from_size", "no_adler", "empty_marker_is_zero", "bad_grain_fails_table", "allocates_size", "short_read_is_fine",
         "footer_unchecked", "no_footer_is_empty", "skips_marker_at_table", "table_is_marker", "walk", "ascending", "in_file_order", "payload_is_grain", "flat_from_0", "first_extent_only", "missing_is_zero"}


class Refused(Exception): pass
class Endless(Exception): pass


def file_at(files, folder, path):
    """the place of a file named by a relative path, or None"""
    p = posixpath.normpath(posixpath.join(folder, path.replace("\\", "/"))); return p if p in files else None
def join(parts):
    """neighbours of one kind as one segment"""
    out = []
    for p in parts:
        if out and p[0] != "data" and out[-1][0] == p[0]: out[-1] = (p[0], out[-1][1] + p[1])
        else: out.append(p)
    return out


class Sparse:
    """one KDMV extent; above(at, n) gives what lies under an absent grain, `at` in the extent"""
    def __init__(self, f, sw, above):
        self.f, self.sw, self.above, self.packed, self.last = f, sw, above, None, None; h = f.get(0, 512)
        if len(h) < 512 or h[:4] != b"KDMV": raise Refused("no sparse extent")
        self.header(h); self.text_place = (self.text_at * SECTOR, self.text_size * SECTOR)
        if self.gd == AT_END and "walk" not in sw: self.footer()
        self.test(h); self.gd = (self.rgd if "redundant_directory" in sw else self.gd) * SECTOR + (SECTOR if "skips_marker_at_table" in sw else -SECTOR if "table_is_marker" in sw else 0)
        self.capacity *= SECTOR; self.grain *= SECTOR; self.span = self.grain * self.entries
        if "walk" in sw: self.walk()
        elif self.gd + 4 * -(-self.capacity // self.span) > f.length: raise Refused("the directory is behind the end of the file")
    def header(self, h):
        self.version, self.flags, self.capacity, self.grain, self.text_at, self.text_size, self.entries, self.rgd, self.gd, self.over = struct.unpack_from("<IIQQQQIQQQ", h, 4); self.method = struct.unpack_from("<H", h, 77)[0]
    def test(self, h):
        if self.version not in (1, 2, 3): raise Refused("an unknown version")
        if self.flags >> 16 & ~3: raise Refused("an unknown flag")
        if self.flags & 1 and h[73:77] != b"\n \r\n": raise Refused("the newline bytes are damaged")
        if not self.grain or self.grain & self.grain - 1 or not self.entries: raise Refused("a grain size of no use")
        self.zero_entry = bool(self.flags & 4); self.packed_grains = bool(self.flags & 1 << 16)
        if self.packed_grains and self.method != 1: raise Refused("an unknown compression")
    def footer(self):
        """the header's copy before the end marker; its directory counts"""
        b = self.f.get(self.f.length - 3 * SECTOR, 3 * SECTOR); h = b[SECTOR:2 * SECTOR]; sound = len(b) == 3 * SECTOR and struct.unpack_from("<II", b, 8) == (0, 3) and h[:4] == b"KDMV" and b[2 * SECTOR:2 * SECTOR + 16] == bytes(16)
        if sound: self.header(h)
        elif "footer_unchecked" in self.sw: self.gd = struct.unpack_from("<Q", h, 56)[0]
        elif "no_footer_is_empty" in self.sw: self.table = lambda k: 0; self.gd = 0
        else: raise Refused("no footer where the directory should be")
    def table(self, k):
        """the file offset of table k, 0 when it is absent, None when it cannot be read"""
        at = struct.unpack("<I", self.f.get(self.gd + 4 * k, 4))[0] * SECTOR
        if at and "skips_marker_at_table" in self.sw: at += SECTOR
        if at and "table_is_marker" in self.sw: at -= SECTOR
        if at and at + 4 * self.entries > self.f.length:
            if "lost_table_is_absent" in self.sw: return 0
            if "lost_table_crashes" not in self.sw: return None
        return at
    def entry(self, table, k): return struct.unpack("<I", self.f.get(table + 4 * k, 4))[0]
    def in_order(self, grain):
        """the place of a grain for one who thinks that they lie in guest order"""
        if self.packed is None:
            there = [(t * self.entries + k, e) for t in range(-(-self.capacity // self.span)) if (at := self.table(t)) for k in range(self.entries) if (e := self.entry(at, k))]; places = sorted(e for _, e in there)
            self.packed = {g: e for (g, _), e in zip(there, places)} if self.packed_grains else {g: places[0] + n * self.grain // SECTOR for n, (g, _) in enumerate(there)}
        return self.packed[grain]
    def walk(self):
        """the stream by its markers: {grain: sector}; the end of the file ends it too"""
        self.found = {}; at = max(self.over, 1); last = -1; n = 0
        while len(b := self.f.get(at * SECTOR, 16)) == 16:
            val, size, kind = struct.unpack("<QII", b)
            if size:
                g = val * SECTOR // self.grain
                if "ascending" in self.sw and g <= last: raise Refused("the grains are not in order")
                self.found[n if "in_file_order" in self.sw else g] = at; last = g; n += 1; at += (12 + size + SECTOR - 1) // SECTOR
            elif kind == 0: break
            elif kind > 3 and "payload_is_grain" in self.sw: at += 1
            elif kind > 3: raise Refused("an unknown marker")
            else: at += 1 + val
    def inflate(self, e, grain):
        """the bytes of one compressed grain, None where it cannot be read"""
        sw, at = self.sw, e * SECTOR; size = int.from_bytes(self.f.get(at + 8, 4), "little"); start = at + 12
        if not size: return bytes(self.grain) if "empty_marker_is_zero" in sw else None
        if "allocates_size" in sw and size > 1 << 28: raise MemoryError(f"a buffer of {size} bytes")
        if "size_capped" in sw and size > self.grain: return None
        if "sectors_from_size" in sw: size = min(size, -(-size // SECTOR) * SECTOR - 12)
        if "inflate_at_0" in sw: start = at
        if "inflate_at_16" in sw: start = at + 16
        if "inflate_next_sector" in sw: start = at + SECTOR
        if start + size > self.f.length and not {"short_read_is_fine", "inflate_at_16", "inflate_next_sector"} & sw: return None
        data = self.f.get(start, min(size, self.f.length)); z = zlib.decompressobj(-15 if {"raw_deflate", "no_adler"} & sw else 15)
        try: out = z.decompress(data[2:] if "no_adler" in sw else data, self.grain + 1)
        except zlib.error: return None
        whole = min(self.grain, self.capacity - grain * self.grain); return out.ljust(self.grain, b"\0") if z.eof and whole <= len(out) <= self.grain else None
    def stored(self, e, grain, o, k):
        """the bytes [o, o + k) of the grain whose entry is e"""
        if "grains_in_order" in self.sw: e = self.in_order(grain)
        if not self.packed_grains: got = self.f.get(e * SECTOR + o, k); return ([("data", got)] if got else []) + ([("error", k - len(got))] if len(got) < k else [])
        if self.last is None or self.last[0] != e: self.last = e, self.inflate(e, grain)
        return [("error", k)] if self.last[1] is None else [("data", self.last[1][o:o + k])]
    def read(self, at, n):
        out = []
        while n:
            t, inside = divmod(at, self.span); g, o = divmod(inside, self.grain); grain = t * self.entries + g
            if "walk" in self.sw:
                k = min(n, self.grain - o); e = self.found.get(grain); out += self.stored(e, grain, o, k) if e else self.above(at, k); at += k; n -= k; continue
            table = self.table(t); k = min(n, self.span - inside)
            if table is None: out.append(("error", k))
            elif not table: out += self.above(at, k)
            elif "bad_grain_fails_table" in self.sw and self.packed_grains and any(self.inflate(e, t * self.entries + j) is None for j in range(self.entries) if (e := self.entry(table, j))): out.append(("error", k))
            else:
                k = min(n, self.grain - o); e = self.entry(table, g)
                if e == 0 and "zero_is_sector" not in self.sw: out += self.above(at, k)
                elif e == 1 and self.zero_entry: out.append(("zero", k))
                else: out += self.stored(e, grain, o, k)
            at += k; n -= k
        return out


class Flat:
    def __init__(self, f, start, sw): self.f, self.start = f, 0 if "flat_from_0" in sw else start
    def read(self, at, n): got = self.f.get(self.start + at, n); return ([("data", got)] if got else []) + ([("error", n - len(got))] if len(got) < n else [])


class Lost:
    """an extent or a parent that is not there, or not the right one"""
    def __init__(self, why): self.why, self.size = why, 1 << 64
    def read(self, at, n): return [("error", n)]
class Zeros:
    def read(self, at, n): return [("zero", n)]


class Disk:
    sector = SECTOR; parent = None; kinds = {}
    def __init__(self, files, place, sw, seen=()):
        self.files, self.place, self.sw, self.seen = files, place, sw, seen; self.f = f = files[place]; self.folder = posixpath.dirname(place)
        if place in seen: self.loop()
        self.own = None; text = self.text(); self.keys, lines = self.parse(text); self.test(); self.extents = []; at = 0; self.sector = int(self.keys.get("ddb.logicalsectorsize") or SECTOR)
        if not lines: raise Refused("no extent line")
        for n, kind, name, start in lines[:1] if "first_extent_only" in sw else lines:
            self.extents.append((at, n * SECTOR, self.extent(n * SECTOR, kind, name, start, lambda o, n, base=at: self.under(base + o, n)))); at += n * SECTOR
        self.size = at
        if "size_from_geometry" in sw: self.size = SECTOR * int(self.keys["ddb.geometry.cylinders"]) * int(self.keys["ddb.geometry.heads"]) * int(self.keys["ddb.geometry.sectors"])
        self.cid = self.number("cid"); want = self.number("parentcid")
        if want != 0xFFFFFFFF or "any_parent_cid" in sw: self.parent = self.find_parent(want)
    def loop(self): raise Refused("the disk is its own parent")
    def text(self):
        """the descriptor; self.own: the opened file is itself the sparse extent"""
        f = self.f
        if f.get(0, 4) == b"KDMV":
            if "text_file_only" in self.sw: raise Refused("no descriptor file")
            self.own = self.kinds["Sparse"](f, self.sw, None); at, n = self.own.text_place
            if at + n > f.length: raise Refused("the descriptor is behind the end of the file")
            b = f.get(at, n)
        else: b = f.get(0, min(f.length, 1 << 20))
        return b.split(b"\0")[0].decode("utf-8", "replace")
    def test(self):
        if self.keys.get("createtype", "").lower() not in TYPES: raise Refused("no createType that is known")
        if self.keys.get("version") not in ("1", "2", "3"): raise Refused("an unknown version of the descriptor")
    def extent(self, size, kind, name, start, above):
        if kind == "ZERO": return Zeros()
        if kind not in ("SPARSE", "FLAT", "VMFS"): raise Refused("an unknown extent type")
        g = self.f if self.own else self.named(name)
        if g is None: return Zeros() if "missing_is_zero" in self.sw else Lost("the file of an extent is missing")
        if kind != "SPARSE": return self.kinds["Flat"](g, start * SECTOR, self.sw)
        e = self.kinds["Sparse"](g, self.sw, above); return e if self.fits(e, size) else Lost("the extent is of another disk")
    def fits(self, e, size): return size <= e.capacity < size + e.grain
    def named(self, name):
        """the file of an extent line; None when it is missing"""
        p = posixpath.normpath(name.replace("\\", "/"))
        if p.startswith("../") or p.startswith("/"): raise Refused("an extent outside the disk's folder")
        return self.files.get(file_at(self.files, self.folder, name))
    def find_parent(self, want):
        hint = self.keys.get("parentfilenamehint")
        if not hint: raise Refused("a parent without a name")
        if "file_name_only" in self.sw: hint = posixpath.basename(hint)
        there = file_at(self.files, self.folder, hint)
        if there is None: return Lost("the parent is missing")
        p = type(self)(self.files, there, self.sw, (*self.seen, self.place)); return p if p.cid == want or "no_cid_check" in self.sw else Lost("the parent is another disk or has changed")
    def parse(self, text):
        keys, lines = {}, []
        for l in text.splitlines():
            l = l.strip()
            if not l or l[0] == "#": continue
            if m := re.fullmatch(r'(?:RW|RDONLY|NOACCESS)\s+(\d+)\s+(\w+)(?:\s+"([^"]*)"(?:\s+(\d+))?)?', l): lines.append((int(m[1]), m[2], m[3], int(m[4] or 0)))
            elif re.match(r"(?:RW|RDONLY|NOACCESS)\b(?!\s*=)", l): raise Refused("a broken extent line")
            elif "=" in l: k, v = l.split("=", 1); keys.setdefault(k.strip().lower(), v.strip().strip('"'))
        return keys, lines
    def number(self, key):
        try: return int(self.keys[key], 16)
        except (KeyError, ValueError): raise Refused(f"no {key}")
    def under(self, at, n):
        """what the parent holds; zeros without one and behind its end"""
        if self.parent is None or "zero_for_parent" in self.sw: return [("zero", n)]
        k = max(0, min(n, self.parent.size - at)); return (self.parent.read(at, k) if k else []) + ([("zero", n - k)] if n > k else [])
    def read(self, at, n):
        out = []
        for start, length, e in self.extents:
            a, b = max(at, start), min(at + n, start + length)
            if a < b: out += e.read(a - start, b - a)
        return join(out)


def open_disk(files, place, switches=()):
    sw = frozenset(switches); assert sw <= KNOWN | set(OWN), f"no such switch: {sorted(sw - KNOWN - set(OWN))}"; kinds = {}
    for name, plain in (("Sparse", Sparse), ("Flat", Flat), ("Disk", Disk)): kinds[name] = type(name, (*(OWN[s][name] for s in sorted(sw & set(OWN)) if name in OWN[s]), plain), {})
    kinds["Disk"].kinds = kinds; return kinds["Disk"](files, place, sw)
