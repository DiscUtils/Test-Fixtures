"""Area HEADER: the fields of the sparse extent header. qemu-img and vmdk-convert write the forms that they can; the others are edits of a disk of qemu-img, whose tables lie at
fixed sectors: descriptor 1 to 20, redundant directory 21 and its tables, directory and its tables, first grain at 128."""
from designs import *
from diskread import Refused
D, S1, T = "disk.vmdk", "disk-s001.vmdk", 64 * K
HEAD = f"sparse header of {D}"
def case(kind, n): return f"VMDK-{kind}-HEADER-{n}"
def two(size=64 * M): return Disk(size).put(0, T).put(M, T)
def sparse(i): assert i.get(0, 4) == b"KDMV" and f.field(i, "version") == 1 and f.field(i, "grainSize") == 128 and f.key(i, "createType") == "monolithicSparse"
def stream(i): assert i.get(0, 4) == b"KDMV" and f.field(i, "version") == 3 and f.field(i, "flags") == 0x30001 and f.key(i, "createType") == "streamOptimized"
def placed(i, *grains): assert all(f.gte(i, g) for g in grains)
WRITE = ("write", D, [(0, T, "/image"), (M, T, "/image")])
base("vmdk-header-sparse", ("create", D, 64 * M, SPARSE, None), WRITE)
base("vmdk-header-sparse-8m", ("create", D, 8 * M, SPARSE, None), WRITE)
base("vmdk-header-stream", ("convert", D, 64 * M, STREAM, [(0, T, "/image"), (M, T, "/image")]))


def fields(kind, n, mistakes, base="vmdk-header-sparse", disk=None, check=None, slug=None, **values):
    """one fixture whose edits are header fields and nothing else; its check finds the new values and everything else as the writer left it"""
    c = case(kind, n); more = {k: values.pop(k) for k in list(values) if k not in f.FIELDS}
    def edit(files): return [f.set_field(files[D], D, k, v) for k, v in values.items()]
    def both(files):
        i = files[D]; assert all(f.field(i, k) == v for k, v in values.items())
        if "magic" not in values: assert i.get(0, 4) == b"KDMV"
        if not {"gdOffset", "grainSize"} & values.keys(): placed(i, 0, 16)
        if check: check(i)
    fix(slug or c.lower(), [c], {D: "image"}, disk, both, {c: mistakes}, base=base, edit=edit, **({} if kind == "VAL" else {"before": two()}), **more)


class Tolerant:
    """for the mixins: a field's value is replaced before the right reader tests it"""
    def test(self, h): self.cure(h); super().test(h)
def strict(name, wrong):
    """a wrong reader that refuses a disk for wrong(reader, header)"""
    def test(self, h):
        if why := wrong(self, h): raise Refused(why)
        super(M_, self).test(h)
    M_ = type(name, (), {"test": test}); reader_mistake(name, Sparse=M_)


# ---- what the writers make: version 3, no redundant directory (flag bit 1 clear, rgdOffset 0), and a stream without markers before its tables and without a footer
def front(files): i = files[D]; stream(i); gd = f.field(i, "gdOffset"); assert gd == 21 and f.field(i, "rgdOffset") == 0 and f.gd(i, 0) == 22 and f.field(i, "overHead") == 128 and i.get(i.length - 1024, 4) != b"KDMV"
strict("HEADER_version_1_2", lambda s, h: s.version > 2 and "a version that the text does not name")
strict("HEADER_needs_footer", lambda s, h: s.packed_flag() and s.f.get(s.f.length - 1024, 4) != b"KDMV" and "a stream without a footer")
strict("HEADER_needs_table_marker", lambda s, h: s.packed_flag() and s.f.get((s.gd - 1) * 512, 16) != (1).to_bytes(8, "little") + bytes(4) + (2).to_bytes(4, "little") and "no marker before the directory")
for n in ("HEADER_needs_footer", "HEADER_needs_table_marker"): diskread.OWN[n]["Sparse"].packed_flag = lambda s: bool(s.flags >> 16 & 1)
strict("HEADER_needs_redundant", lambda s, h: not s.rgd and "no redundant directory")
also("vmdk-val-stream", [case("VAL", n) for n in ("002", "007", "010")], front, {case("VAL", "002"): "HEADER_version_1_2", case("VAL", "007"): "HEADER_needs_redundant|redundant_directory", case("VAL", "010"): "HEADER_needs_footer|HEADER_needs_table_marker"})

# ---- the mark of an unclean end
fields("VAL", "019", "HEADER_unclean_refused", disk=two(), check=sparse, uncleanShutdown=1)
strict("HEADER_unclean_refused", lambda s, h: h[72] and "the disk was not closed")

# ---- valid fields that one or the other outside reader gets wrong
c4 = case("VAL", "004")
def no_newlines(files): i = files[D]; return [f.set_field(i, D, "flags", 2), f.fill(i, HEAD, "newline bytes", 73, 4)]
def no_newlines_check(files): i = files[D]; sparse(i); placed(i, 0, 16); assert f.field(i, "flags") == 2 and i.get(73, 4) == bytes(4)
fix("vmdk-val-header-004", [c4], {D: "image"}, two(), no_newlines_check, {c4: "HEADER_newlines_always"}, base="vmdk-header-sparse", edit=no_newlines)
strict("HEADER_newlines_always", lambda s, h: h[73:77] != b"\n \r\n" and "the newline bytes are damaged")

def method_test(self, h): super(MethodFirst, self).test(h); self.packed_grains = self.method == 1
MethodFirst = type("MethodFirst", (), {"test": method_test}); reader_mistake("HEADER_method_not_flag", Sparse=MethodFirst)
fields("VAL", "020", "HEADER_method_not_flag", disk=two(), check=lambda i: (sparse(i), f.field(i, "flags") == 3 or 1 / 0), compressAlgorithm=1)

c15 = case("VAL", "015")
def moved(files):
    i = files[D]; text = i.get(512, 20 * 512); return [f.put(i, f"new descriptor of {D}", "the 20 sectors", 40 * 512, text), f.fill(i, f"old descriptor of {D}", "the 20 sectors", 512, 20 * 512), f.set_field(i, D, "descriptorOffset", 40)]
def moved_check(files): i = files[D]; sparse(i); placed(i, 0, 16); assert f.field(i, "descriptorOffset") == 40 and i.get(512, 10240) == bytes(10240) and f.gd(i, 1) * 512 + 2048 <= 40 * 512
def fixed(name, **values):
    """a wrong reader that has a constant where the header has a field"""
    def header(self, h): super(M_, self).header(h); [setattr(self, k, v) for k, v in values.items()]
    M_ = type(name, (), {"header": header}); reader_mistake(name, Sparse=M_)
fixed("HEADER_descriptor_at_1", text_at=1)
fix("vmdk-val-header-015", [c15], {D: "image"}, two(), moved_check, {c15: "HEADER_descriptor_at_1"}, base="vmdk-header-sparse", edit=moved)

# ---- a disk that ends inside an allocated grain
c11 = case("VAL", "011"); SHORT = M + 4 * K
def inside(files): i = files[D]; sparse(i); assert f.field(i, "capacity") == 2056 and f.gte(i, 16) and i.length >= (f.gte(i, 16) + 128) * 512
def rounded(name, up):
    def __init__(self, *a): super(M_, self).__init__(*a); self.size = (self.size + (T - 1 if up else 0)) // T * T
    M_ = type(name, (), {"__init__": __init__}); reader_mistake(name, Disk=M_)
rounded("HEADER_capacity_down", False); rounded("HEADER_capacity_up", True)
base("vmdk-val-header-011", ("create", D, SHORT, SPARSE, None), ("write", D, [(0, T, "/image"), (M, 4 * K, "/image")]))
fix("vmdk-val-header-011", [c11], {D: "image"}, Disk(SHORT).put(0, T).put(M, 4 * K), inside, {c11: "HEADER_capacity_down|HEADER_capacity_up"})

# ---- grains of 16 KiB: each grain of the writer becomes four
c13 = case("VAL", "013")
def small(files):
    i = files[D]; old = [f.gte(i, 0), f.gte(i, 16)]; out = []
    for red in (False, True):
        at = f.gd(i, 0, red) * 512; n = f"{'redundant ' * red}grain table 0 of {D}"; assert [f.gte(i, 0, red), f.gte(i, 16, red)] == old
        out += [f.put(i, n, "entries 0 to 3", at, b"".join(f.u32(old[0] + 32 * k) for k in range(4))), f.put(i, n, "entry 16", at + 64, f.u32(0)), f.put(i, n, "entries 64 to 67", at + 256, b"".join(f.u32(old[1] + 32 * k) for k in range(4)))]
    return out + [f.set_field(i, D, "grainSize", 32)]
def small_check(files):
    i = files[D]; assert f.field(i, "grainSize") == 32 and f.field(i, "capacity") == 512 * 32
    for red in (False, True): e = [f.gte(i, g, red) for g in range(512)]; assert [g for g in range(512) if e[g]] == [0, 1, 2, 3, 64, 65, 66, 67] and e[0] == 128 and e[64] == 256
fixed("HEADER_grain_128", grain=128)
fix("vmdk-val-header-013", [c13], {D: "image"}, two(8 * M), small_check, {c13: "HEADER_grain_128"}, base="vmdk-header-sparse-8m", edit=small)

# ---- a descriptor of 200 sectors, and one of a single sector that it fills to the last byte
c16 = case("VAL", "016"); LINES = ("#" + "x" * 62 + "\n") * 200; EXT = "# Extent description\n"
base("vmdk-val-header-016", ("create", D, 8 * M, SPARSE, None), ("write", D, [(4 * M, T, "/unused"), (0, T, "/image"), (M, T, "/image")]))      # the first grain makes room
def tables(i, at, grains):
    """the redundant directory, its table, the directory and its table from sector `at` on"""
    t = bytearray(2048)
    for g, s in grains: t[4 * g:4 * g + 4] = f.u32(s)
    return [f.put(i, f"{n}grain {w} of {D}", "its sectors", (at + o) * 512, raw) for n, o in (("redundant ", 0), ("", 5)) for w, o, raw in (("directory", o, f.u32(at + o + 1).ljust(512, b"\0")), ("table 0", o + 1, bytes(t)))]
def resized(size, text, rest):
    def edit(files):
        i = files[D]; old = f.text(i); assert old.count(EXT) == 1; new = text(old).encode(); assert len(new) <= size * 512; first = 1 + size; g = [(0, f.gte(i, 0)), (16, f.gte(i, 16))]
        out = [f.put(i, f"descriptor of {D}", "its sectors", 512, new.ljust(size * 512, b"\0")), *tables(i, first, g), f.fill(i, f"sectors {first + 10} to {rest - 1} of {D}", "what lay there", (first + 10) * 512, (rest - first - 10) * 512)]
        return out + [f.set_field(i, D, "descriptorSize", size), f.set_field(i, D, "rgdOffset", first), f.set_field(i, D, "gdOffset", first + 5)] + ([f.set_field(i, D, "overHead", rest)] if rest > 128 else [])
    return edit
def resized_check(size, over):
    def check(files):
        i = files[D]; sparse(i); t = i.get(512, size * 512).rstrip(b"\0"); at = t.index(b"RW 16384 SPARSE"); assert f.field(i, "descriptorSize") == size and f.field(i, "overHead") == over and f.field(i, "gdOffset") == size + 6
        assert at > 20 * 512 if size == 200 else len(t) == 512 and i.get(1024, 2) == b"\x03\0" and b"\x80" in i.get(1536, 4)
        assert all([g for g in range(512) if f.gte(i, g, r)] == [0, 16] and min(f.gte(i, 0, r), f.gte(i, 16, r)) >= over for r in (False, True))
    return check
def padded(old): n = 512 - len(old.encode()); assert n >= 2; return old.replace(EXT, "#" + "x" * (n - 2) + "\n" + EXT)
fixed("HEADER_descriptor_20", text_size=20)
def whole(self):
    """every byte of the descriptor's sectors is text, but for the zeros at the end"""
    t = super(WholeText, self).text()
    if self.own: at, n = self.own.text_place; self.f.get(at, n).rstrip(b"\0").decode("utf-8")
    return t
WholeText = type("WholeText", (), {"text": whole}); reader_mistake("HEADER_text_to_the_end", Disk=WholeText)
fix("vmdk-val-header-016", [c16], {D: "image"}, two(8 * M), resized_check(200, 256), {c16: "HEADER_descriptor_20"}, edit=resized(200, lambda t: t.replace(EXT, LINES + EXT), 256))
fix("vmdk-val-descriptor-one-sector", [c16], {D: "image"}, two(8 * M), resized_check(1, 128), {c16: "HEADER_descriptor_20,HEADER_text_to_the_end"}, base="vmdk-header-sparse-8m", edit=resized(1, padded, 31))

# ---- an extent file whose header names a descriptor that is empty
c17 = case("VAL", "017")
def split(files): i = files[S1]; assert f.key(files[D], "createType") == "twoGbMaxExtentSparse" and (f.field(i, "descriptorOffset"), f.field(i, "descriptorSize")) == (1, 20) and i.get(512, 10240) == bytes(10240); placed(i, 0, 16)
def parses(self, *a):
    super(ParsesAll, self).__init__(*a); at, n = self.text_place
    if at and b"createType" not in self.f.get(at, n): raise Refused("no descriptor in an extent")
ParsesAll = type("ParsesAll", (), {"__init__": parses}); reader_mistake("HEADER_parses_every_descriptor", Sparse=ParsesAll)
base("vmdk-val-header-017", ("create", D, 64 * M, "subformat=twoGbMaxExtentSparse", None), WRITE)
fix("vmdk-val-header-017", [c17], {D: "image", S1: "extent"}, two(), split, {c17: "HEADER_parses_every_descriptor"})

# ---- a stream as the text lays it out: all ones in front, the tables behind the grains with their markers, the directory's place in the footer
c9 = case("VAL", "009")
base("vmdk-val-header-009", ("vmdk-convert", D, 64 * M, [], [(0, T, "/image"), (M, T, "/image")]))
def with_footer(files):
    i = files[D]; e = i.length // 512 - 1; assert i.length % 512 == 0 and i.get(e * 512, 512) == bytes(512); old, t = f.field(i, "gdOffset"), [f.gd(i, 0), f.gd(i, 1)]; table = i.get(t[0] * 512, 2048); head = bytearray(i.get(0, 512)); head[56:64] = f.u64(e + 6); assert i.get(t[1] * 512, 2048) == bytes(2048)
    out = [f.put(i, f"{n} of {D}", "its sectors", (e + o) * 512, raw) for n, o, raw in (("marker of table 0", 0, f.as_marker(4, 1)), ("grain table 0", 1, table), ("directory marker", 5, f.as_marker(1, 2)), ("grain directory", 6, f.u32(e + 1).ljust(512, b"\0")),
           ("footer marker", 7, f.as_marker(1, 3)), ("footer", 8, bytes(head)), ("end marker", 9, bytes(512)))]
    return out + [f.fill(i, f"old grain directory of {D}", "entries", old * 512, 512), f.fill(i, f"old grain table 0 of {D}", "entries", t[0] * 512, 2048), f.set_field(i, D, "gdOffset", f.AT_END)]
def with_footer_check(files):
    i = files[D]; stream(i); n = i.length // 512; h = (n - 2) * 512; gd = f.field(i, "gdOffset", h); t = f.le(i, gd * 512, 4); assert f.field(i, "gdOffset") == f.AT_END and f.marker(i, n - 3) == (1, 0, 3) and i.get(h, 4) == b"KDMV" and i.get((n - 1) * 512, 512) == bytes(512)
    assert f.marker(i, gd - 1) == (1, 0, 2) and f.marker(i, t - 1) == (4, 0, 1) and all(f.marker(i, f.le(i, t * 512 + 4 * g, 4))[0] == g * 128 for g in (0, 16))
GdAsIs = type("GdAsIs", (), {"footer": lambda self: None}); reader_mistake("HEADER_gd_as_it_stands", Sparse=GdAsIs)
fix("vmdk-val-header-009", [c9], {D: "image"}, two(), with_footer_check, {c9: "HEADER_gd_as_it_stands"}, edit=with_footer)

# ---- a header that is not one, or that names what nobody knows
def any_magic(self, files, place, *a): files = dict(files); files[place] = files[place].copy(); files[place].put(0, b"KDMV"); super(AnyMagic, self).__init__(files, place, *a)
AnyMagic = type("AnyMagic", (), {"__init__": any_magic}); reader_mistake("HEADER_any_magic", Disk=AnyMagic)
fields("CHK", "001", "HEADER_any_magic", magic=int.from_bytes(b"XXXX", "little"))
def cured(name, cure): M_ = type(name, (Tolerant,), {"cure": cure}); reader_mistake(name, Sparse=M_)
def any_version(self, h): self.version = min(self.version, 3)
cured("HEADER_any_version", any_version); fields("CHK", "003", "HEADER_any_version", version=4)
def any_flag(self, h): self.flags &= 0x3FFFF
cured("HEADER_any_flag", any_flag)
fields("CHK", "006", "HEADER_any_flag", disk=two(), flags=0x40003, refuses=True, lenient_by={case("CHK", "006"): "HEADER_any_flag"})
def as_deflate(self, h): self.method = 1
def method_plain(self, h): super(AsPlain, self).test(h); self.packed_grains = self.packed_grains and self.method_was == 1
def method_kept(self, h): self.method_was = self.method; self.method = 1
cured("HEADER_method_is_deflate", as_deflate)
AsPlain = type("AsPlain", (), {"test": lambda self, h: (method_kept(self, h), method_plain(self, h))[0]}); reader_mistake("HEADER_method_is_none", Sparse=AsPlain)
Late = type("Late", (), {"test": lambda self, h: (method_kept(self, h), super(Late, self).test(h))[0], "inflate": lambda self, e, g: super(Late, self).inflate(e, g) if self.method_was == 1 else None}); reader_mistake("HEADER_method_fails_late", Sparse=Late)
fields("CHK", "021", "HEADER_method_is_deflate|HEADER_method_is_none", base="vmdk-header-stream", disk=Disk(64 * M).err(0, T).err(M, T), check=stream, compressAlgorithm=2, refuses=True, lenient_by={case("CHK", "021"): "HEADER_method_fails_late"})

# ---- a directory, a size or a length out of bounds
def far(self, h):
    super(GdUnchecked, self).test(h); self.far = None
    if self.gd * 512 > self.f.length: self.far = self.gd * 512; self.gd = 0
def far_table(self, k): return super(GdUnchecked, self).table(k) if self.far is None else __import__("struct").unpack("<I", self.f.get(self.far + 4 * k, 4))[0]
GdUnchecked = type("GdUnchecked", (), {"test": far, "table": far_table}); reader_mistake("HEADER_gd_unchecked", Sparse=GdUnchecked)
def gd_empty(self, h):
    super(GdEmpty, self).test(h)
    if self.gd * 512 > self.f.length: self.gd = 0; self.table = lambda k: 0
GdEmpty = type("GdEmpty", (), {"test": gd_empty}); reader_mistake("HEADER_lost_directory_is_empty", Sparse=GdEmpty)
fields("GRD", "008", "HEADER_gd_unchecked|HEADER_lost_directory_is_empty", base="vmdk-header-stream", check=stream, gdOffset=1048576)

BIG = (1 << 48) + 131072
def needs(self): return -(-self.capacity // (self.grain * self.entries)) * 4
def allocates(self, h):
    super(Allocates, self).test(h)
    if needs(self) > 1 << 28: raise MemoryError(f"a directory of {needs(self)} bytes")
Allocates = type("Allocates", (), {"test": allocates}); reader_mistake("HEADER_allocates_directory", Sparse=Allocates)
def bounded(self, h): self.capacity = self.capacity if self.gd * 512 + needs(self) <= self.f.length else (-(-self.capacity // (self.grain * self.entries)) & 0xFFFFFFFF) * self.grain * self.entries
Bounded = type("Bounded", (Tolerant,), {"cure": bounded}); Fits = type("Fits", (), {"fits": lambda self, e, size: size <= e.capacity}); reader_mistake("HEADER_count_of_32_bits", Sparse=Bounded, Disk=Fits)
def from_header(self, *a): super(FromHeader, self).__init__(*a); self.size = f.field(self.f, "capacity") * 512
FromHeader = type("FromHeader", (), {"__init__": from_header}); reader_mistake("HEADER_size_from_header", Disk=FromHeader)
fields("GRD", "012", "HEADER_allocates_directory|HEADER_count_of_32_bits,HEADER_size_from_header", disk=two(), capacity=BIG, refuses=True, lenient_by={case("GRD", "012"): "HEADER_count_of_32_bits"},
       check=lambda i: "RW 131072 SPARSE" in f.text(i) or 1 / 0)

def divides(self, h):
    if self.grain: super(Divides, self).test(h)
    else: self.zero_entry = self.packed_grains = False
Divides = type("Divides", (), {"test": divides}); reader_mistake("HEADER_divides_by_zero", Sparse=Divides)
fields("GRD", "014", "HEADER_divides_by_zero", grainSize=0)

def text_sized(name, act):
    def header(self, h):
        super(M_, self).header(h)
        if (self.text_at + self.text_size) * 512 > self.f.length: act(self)
    M_ = type(name, (), {"header": header}); reader_mistake(name, Sparse=M_)
def too_much(self): raise MemoryError(f"a buffer of {self.text_size * 512} bytes")
text_sized("HEADER_allocates_descriptor", too_much); text_sized("HEADER_descriptor_to_the_end", lambda s: setattr(s, "text_size", s.f.length // 512 - s.text_at))
fields("GRD", "018", "HEADER_allocates_descriptor", disk=two(), descriptorSize=1 << 40, refuses=True, lenient_by={case("GRD", "018"): "HEADER_descriptor_to_the_end"})

# ---- a stream of more than 2^32 sectors: qemu-img lays all 65537 grain tables, 128 MiB, in front of the grains
c22 = case("VAL", "022"); HUGE = (1 << 32) + 65536; BEHIND = ((1 << 32) + 2048) * 512; S = "vmdk-val-stream-large"
def capacity_32(self, h): super(Capacity32, self).header(h); self.capacity &= 0xFFFFFFFF
Capacity32 = type("Capacity32", (), {"header": capacity_32})
def by_capacity(self, text): keys, lines = super(ByCapacity, self).parse(text); return keys, [(self.own.capacity // 512, *more) for _, *more in lines] if self.own else lines
ByCapacity = type("ByCapacity", (), {"parse": by_capacity}); reader_mistake("HEADER_capacity_of_32_bits", Sparse=Capacity32, Disk=ByCapacity)
base(S, ("convert", D, HUGE * 512, STREAM, [(0, T, "/image"), (M, T, "/image"), (BEHIND, T, "/image")]))
def large(files): i = files[D]; stream(i); placed(i, 0, 16, BEHIND // T); assert f.field(i, "capacity") == HUGE > 1 << 32 and HUGE & 0xFFFFFFFF == 65536 and f.marker(i, f.gte(i, BEHIND // T))[0] == BEHIND // 512 > 1 << 32
fix(S, [c22], {D: "image"}, Disk(HUGE * 512).put(0, T).put(M, T).put(BEHIND, T), large, {c22: "HEADER_capacity_of_32_bits"})
