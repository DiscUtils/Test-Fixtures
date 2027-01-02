"""The mistakes of careless readers for wrongreaders.py. Each is a function that changes a fresh copy `x` of the module ntfsread.py; its docstring is the mistake.
OF says which mistake each case has, for all its images or for one (`<image> <case>`), taken from the designs' `shows` lines.
An entry "judged: why" stands where no reader of this kind can be named; "no-replay" is our reader itself against the server's view, as it replays no log."""
import copy
import hashlib
import struct

U = struct.unpack_from
ALL = {}


def mistake(f):
    ALL[f.__name__.replace("_", "-")] = f
    return f


def off(x, *names):
    x.OFF.update(names)


def after(x, name, change):
    """change(vol, result, *arguments) gives the result of the method."""
    old = getattr(x.Vol, name)
    setattr(x.Vol, name, lambda self, *a: change(self, old(self, *a), *a))


def before(x, name, change):
    """change(vol, *arguments) gives the arguments."""
    old = getattr(x.Vol, name)
    setattr(x.Vol, name, lambda self, *a: old(self, *change(self, *a)))


def method(x, name, f):
    setattr(x.Vol, name, f)


def boot(x, at, data):
    after(x, "find_boot", lambda v, b: b[:at] + data + b[at + len(data):])


def key_name(key):
    return key[66:66 + 2 * key[64]].decode("utf-16-le", "surrogatepass")


# ---- boot sector and volume ----

@mistake
def oem_id_unchecked(x):
    """Never compares the OEM id of the boot sector."""
    off(x, "boot-signature")



@mistake
def sectors_of_512(x):
    """Takes every sector as 512 bytes."""
    off(x, "boot-sector-size")
    boot(x, 11, b"\0\2")


@mistake
def mft_start_unbounded(x):
    """Does not bound the start cluster of the table."""
    off(x, "boot-mft", "run-bounds", "read-bounds")


@mistake
def size_of_partition(x):
    """Reports the partition's size as the volume's."""
    after(x, "volume", lambda v, o: {**o, "bytes": v.length})


@mistake
def boot_unchecked(x):
    """Takes sector 0 without checking it."""
    off(x, "boot-signature", "boot-sector-size", "boot-cluster", "boot-mft", "boot-record-size", "boot-index-size")


@mistake
def end_as_zeros(x):
    """Reads what lies behind the end of the image as zeros, and an index block of zeros as one without entries."""
    after(x, "at", lambda v, b, o, n: b if o < 0 or n <= 0 else b.ljust(n, b"\0"))
    old = x.Vol.block

    def block(v, data, size, vcn, seen):
        o = vcn * v.vcn_unit(size)
        if len(data) >= o + size and not any(data[o:o + size]):
            return iter(())
        return old(v, data, size, vcn, seen)
    method(x, "block", block)


@mistake
def cluster_byte_as_count(x):
    """Reads the byte of sectors per cluster as a plain count."""
    x.cluster_of = lambda spc, sector: sector * spc
    off(x, "boot-cluster")


@mistake
def size_bytes_as_clusters(x):
    """Reads the record and index size bytes as counts of clusters."""
    x.size_of = lambda c, cluster: (c & 0xFF) * cluster
    off(x, "boot-record-size", "boot-index-size")


@mistake
def only_31(x):
    """Accepts version 3.1 only."""
    def load(v, *a):
        if v.version != "3.1":
            raise x.Refused("version")
    after(x, "load_table", lambda v, o: load(v))


@mistake
def secure_and_extend(x):
    """Always loads the security file and the extension folder."""
    def load(v, o):
        if not v.stream(9, "$SDS") or not any(a.name == "$I30" for a in v.attributes(11) if a.type == 0x90):
            raise x.Refused("Secure or Extend missing")
    after(x, "load_table", load)


@mistake
def attrdef_limit(x):
    """Takes today's limit of the attribute table."""
    def load(v, o):
        a = v.stream(4, "")
        if a and a[0].size > 16000:
            raise x.Refused("attribute table too large")
    after(x, "load_table", load)


@mistake
def label_unchecked(x):
    """Copies the label's stated length."""
    off(x, "label-length", "attr-value")


@mistake
def label_of_11(x):
    """Holds the label in 11 characters, as many as FAT has."""
    off(x, "label-length")
    after(x, "read_label", lambda v, o, a: o[:11])


@mistake
def dirty_refused(x):
    """Treats a dirty volume as damaged."""
    def load(v, o):
        if v.flags & 1:
            raise x.Refused("dirty")
    after(x, "load_table", load)


@mistake
def flags_ignored(x):
    """Reports a dirty volume as clean."""
    after(x, "volume", lambda v, o: {**o, "dirty": False})


@mistake
def upcase_unchecked(x):
    """Indexes the upper-case table without checking its size."""
    off(x, "upcase-size")


@mistake
def runtime_casing(x):
    """Folds names with its runtime's casing and takes the first match."""
    x.fold = lambda v, s: s.upper()
    method(x, "lookup", lambda v, entries, name: next((e for e in entries if x.fold(v, key_name(e[1])) == x.fold(v, name)), None))


@mistake
def folds_case(x):
    """Folds case and takes the first match."""
    method(x, "lookup", lambda v, entries, name: next((e for e in entries if x.fold(v, key_name(e[1])) == x.fold(v, name)), None))


# ---- records ----

@mistake
def no_fixups(x):
    """Does not undo the fixups of records."""
    old = x.Vol.unfix

    def unfix(v, b, name):
        keep = bytes(b)
        old(v, b, name)
        if name == "record":
            b[:] = keep
    method(x, "unfix", unfix)


@mistake
def index_no_fixups(x):
    """Does not undo the fixups of index blocks."""
    old = x.Vol.unfix

    def unfix(v, b, name):
        keep = bytes(b)
        old(v, b, name)
        if name == "index":
            b[:] = keep
    method(x, "unfix", unfix)


@mistake
def stride_of_sector(x):
    """Takes the fixup stride from the sector size."""
    x.stride_of = lambda v: v.sector
    off(x, "record-fixup", "index-fixup")


@mistake
def fixed_31_offsets(x):
    """Takes the update array at 0x30 in every record."""
    before(x, "unfix", lambda v, b, name: (b.__setitem__(slice(4, 6), b"\x30\0") or b, name) if name == "record" else (b, name))


@mistake
def record_fixup_unchecked(x):
    """Restores the stride ends without comparing them."""
    off(x, "record-fixup")


@mistake
def record_count_unchecked(x):
    """Restores the strides without checking the count."""
    off(x, "record-count", "record-fixup")


@mistake
def used_size_trusted(x):
    """Trusts the used size."""
    off(x, "record-used", "attr-end", "record-used-attr")


@mistake
def record_unbounded(x):
    """Computes a record's place without a bound."""
    off(x, "record-bounds")


@mistake
def mirror_never(x):
    """Never consults the mirror."""
    off(x, "mft-mirror")


@mistake
def mirror_preferred(x):
    """Takes the mirror's copy of the volume's record over the table's."""
    def attributes(v, o, n):
        if n != 3:
            return o
        copy_ = v.parse(bytearray(v.at(v.mirror * v.cluster + 3 * v.record, v.record)), 3)
        return copy_.attrs
    after(x, "attributes", attributes)


@mistake
def bitmap_decides(x):
    """Lets the table's bitmap decide which records exist."""
    def get(v, o, n):
        if n >= 24 and v.cache.get(0) is not None and v.mft_runs:
            if not hasattr(v, "bits"):
                v.bits = b""
                v.bits = v.all(v.pieces_of([a for a in v.cache[0].attrs if a.type == 0xB0]))
            if v.bits and not v.bits[n // 8] >> n % 8 & 1:
                raise x.Fault("free by the bitmap")
        return o
    after(x, "get", get)


@mistake
def flags_one_or_three(x):
    """Takes a record only when its flags are 1 or 3."""
    def get(v, o, n):
        if o.flags not in (1, 3):
            raise x.Fault("flags")
        return o
    after(x, "get", get)


@mistake
def whole_reference(x):
    """Uses all 64 bits of a reference as the record number."""
    def obj(v, ref, key, parent):
        if ref >> 48:
            raise x.Fault("record number past the table")
        return ref, key, parent
    before(x, "object", obj)


@mistake
def table_one_piece(x):
    """Computes a record as the table's start plus number times size."""
    method(x, "raw_record", lambda v, n: bytearray(v.at(v.mft * v.cluster + n * v.record, v.record)))


@mistake
def record_one_block(x):
    """Reads a record as one block from its first cluster."""
    def raw(v, n):
        o = n * v.record
        for c, lcn in v.mft_runs:
            if o < c * v.cluster:
                return bytearray(v.at(lcn * v.cluster + o, v.record))
            o -= c * v.cluster
        return bytearray()
    method(x, "raw_record", raw)


@mistake
def table_from_record_0(x):
    """Maps the table from record 0 alone."""
    off(x, "mft-extent")
    old = x.Vol.load_table

    def load(v):
        keep = x.Vol.list_entries
        x.Vol.list_entries = lambda self, t: iter(())
        v.restore = keep
        old_cluster = x.Vol.first_record

        def first(self):
            rec = old_cluster(self)
            return rec
        x.Vol.first_record = first
        try:
            old(v)
        finally:
            x.Vol.list_entries, x.Vol.first_record = keep, old_cluster
    method(x, "load_table", load)


def extras(x, pick):
    """A reader that walks the table as well as the folders: what it shows beside them. pick(vol, number, record) -> name or None."""
    def walk(v, tree):
        for n in range(24, min(v.table_limit(), 6000)):
            v.tick()
            try:
                raw = v.raw_record(n)
                if raw[:4] != b"FILE":
                    continue
                rec = v.parse(raw.ljust(v.record, b"\0"), n)
                name = pick(v, n, rec)
            except (x.Fault, struct.error, IndexError, ValueError):
                continue
            if name is not None:
                tree[f"/?{n}/{name}"] = {"type": "dir" if rec.folder else "file"}
        return tree
    after(x, "walk", walk)


def first_name(rec):
    return next((key_name(a.data) for a in rec.attrs if a.type == 0x30), None)


@mistake
def walks_to_data_size(x):
    """Walks the table to its data size instead of its initialized size."""
    method(x, "table_length", lambda v, a: max(a.size, a.valid))
    method(x, "table_limit", lambda v: v.mft_records)
    named = set()
    after(x, "object", lambda v, o, ref, key, parent: (named.add(ref & 0xFFFFFFFFFFFF), o)[1])
    extras(x, lambda v, n, r: first_name(r) if r.in_use and not r.base and n not in named and not (first_name(r) or "$").startswith("$") else None)


@mistake
def deleted_listed(x):
    """Enumerates the table without the in-use flag."""
    method(x, "table_limit", lambda v: v.mft_records)
    extras(x, lambda v, n, r: first_name(r) if not r.in_use else None)


@mistake
def extensions_listed(x):
    """Lists extension records as files."""
    method(x, "table_limit", lambda v: v.mft_records)
    extras(x, lambda v, n, r: (first_name(r) or "extension") if r.in_use and r.base else None)


@mistake
def unsigned_record_is_damage(x):
    """Scans the table and takes a missing signature as damage."""
    def walk(v, tree):
        for n in range(16, min(v.mft_records, 6000)):
            v.tick()
            if v.raw_record(n)[:4] != b"FILE":
                raise x.Refused(f"record {n} has no signature")
        return tree
    after(x, "walk", walk)


@mistake
def extension_of_record_0_unread(x):
    """Takes only the base record's attributes."""
    def attributes(v, n):
        rec = v.get(n)
        return rec.attrs
    method(x, "attributes", attributes)
    off(x, "run-cover", "data-sizes", "mft-extent")


# ---- attributes ----

@mistake
def fixed_value_offsets(x):
    """Takes a value at 0x18 and a run list at 0x40, whatever the name."""
    old = x.Attr.__init__

    def init(a, b, o):
        old(a, b, o)
        if a.nonresident == 1:
            a.runoff = 0x40
        else:
            a.data = a.raw[0x18:0x18 + a.size]
    x.Attr.__init__ = init
    off(x, "run-end", "run-bounds", "run-cover", "data-sizes", "attr-value")


@mistake
def unknown_type_refused(x):
    """Refuses a record that holds an unknown type."""
    def parse(v, rec, b, n):
        if any(a.type not in (0x10, 0x20, 0x30, 0x40, 0x50, 0x60, 0x70, 0x80, 0x90, 0xA0, 0xB0, 0xC0, 0xD0, 0xE0, 0xF0, 0x100) for a in rec.attrs):
            raise x.Fault("unknown attribute type")
        return rec
    after(x, "parse", parse)


@mistake
def attr_length_unchecked(x):
    """Steps to the next attribute by the stored length."""
    off(x, "attr-length")


@mistake
def used_size_ignored(x):
    """Walks to the end marker without the used size."""
    off(x, "attr-end", "record-used-attr", "record-used", "attr-length")


@mistake
def name_unbounded(x):
    """Does not bound an attribute's name."""
    off(x, "attr-name", "attr-order")


@mistake
def type_number_alone(x):
    """Decides by the type number whatever the version."""
    method(x, "reparse_applies", lambda v: True)


@mistake
def utility_stream_as_stream(x):
    """Shows the logged utility stream as a stream."""
    method(x, "utility", lambda v, names: {"extra streams": names})


@mistake
def encrypted_as_plain(x):
    """Returns ciphertext as content."""
    off(x, "encrypted")


@mistake
def folder_mark_as_file(x):
    """Treats a folder's encryption mark as a file's."""
    def obj(v, o, ref, key, parent):
        if o["type"] == "dir" and o["attr"] & 0x4000:
            raise x.Fault("encrypted")
        return o
    after(x, "object", obj)


@mistake
def info_of_72(x):
    """Requires 72 bytes of standard information."""
    def std(v, d, attrs):
        if len(d) < 72:
            raise x.Fault("standard information too short")
        return d
    after(x, "standard", std)


@mistake
def info_length_unchecked(x):
    """Takes 48 bytes without checking the length."""
    off(x, "info-length")

    def std(v, attrs):
        a = [y for y in attrs if y.type == 0x10]
        return (a[0].raw + bytes(80))[U("<H", a[0].raw, 20)[0]:][:max(48, len(a[0].data))] if a else bytes(48)
    method(x, "standard", std)


@mistake
def times_from_index(x):
    """Takes times, attributes and size from the folder entry."""
    def obj(v, o, ref, key, parent):
        o.update(zip(("btime", "mtime", "ctime", "atime"), U("<4Q", key, 8)))
        o["attr"] = U("<I", key, 56)[0] & 0xFFFF
        if "" in o["streams"]:
            o["streams"][""] = [U("<Q", key, 48)[0], o["streams"][""][1]]
        return o
    after(x, "object", obj)


@mistake
def times_swapped(x):
    """Swaps two times and cuts them to seconds."""
    def obj(v, o, ref, key, parent):
        o["mtime"], o["ctime"] = o["ctime"] // 10 ** 7, o["mtime"] // 10 ** 7
        return o
    after(x, "object", obj)


@mistake
def times_through_32_bits(x):
    """Converts times through unsigned or 32-bit numbers."""
    def obj(v, o, ref, key, parent):
        for k in ("btime", "mtime", "ctime", "atime"):
            if not o[k] or o[k] >= 1 << 63:
                raise x.Fault("time out of range")
            s = o[k] // 10 ** 7 - 11644473600
            o[k] = (((s + (1 << 31)) % (1 << 32) - (1 << 31)) + 11644473600) * 10 ** 7 + o[k] % 10 ** 7
        return o
    after(x, "object", obj)


# ---- runs and data ----

def own_runs(x, field=None, base_after_hole=False, hole_needs_sparse=False, empty=True, unsigned=False, wraps=False):
    def runs(vol, a):
        b, i, lcn, out = a.raw[a.runoff:], 0, 0, []
        while i < len(b) and b[i] and len(out) < 100000:
            l, o = b[i] & 15, b[i] >> 4
            n = int.from_bytes(b[i + 1:i + 1 + min(l, field or l)], "little")
            here = None
            if o:
                lcn += int.from_bytes(b[i + 1 + l:i + 1 + l + min(o, field or o)], "little", signed=not unsigned)
                if wraps:
                    lcn = (lcn + (1 << 63)) % (1 << 64) - (1 << 63)
                here = lcn if lcn != -1 else None
            else:
                if hole_needs_sparse and not a.flags & 0x8000:
                    raise x.Fault("hole in a stream that is not sparse")
                lcn = 0 if base_after_hole else lcn
            out.append((n, here))
            i += 1 + l + o
        if not out and not empty:
            raise x.Fault("empty run list")
        return out
    x.runs = runs


@mistake
def short_run_fields(x):
    """Decodes at most two bytes of a run's length and of its offset."""
    own_runs(x, field=2)
    off(x, "run-cover", "data-sizes")


@mistake
def lcn_sum_wraps(x):
    """Adds the cluster deltas in 64 bits without looking at the sum: a run list that leaves the volume and comes back is taken as sound."""
    own_runs(x, wraps=True)
    off(x, "read-bounds")


@mistake
def unsigned_lcn_delta(x):
    """Reads a run's cluster delta as an unsigned number, so that no run lies before the one in front of it."""
    own_runs(x, unsigned=True)


@mistake
def delta_from_zero(x):
    """Bases the delta after a hole on 0."""
    own_runs(x, base_after_hole=True)
    off(x, "read-bounds")


@mistake
def empty_run_list_refused(x):
    """Refuses an empty run list."""
    own_runs(x, empty=False)


@mistake
def hole_needs_the_flag(x):
    """Requires the sparse flag for a hole."""
    own_runs(x, hole_needs_sparse=True)


@mistake
def run_bounds_unchecked(x):
    """Does not bound a run by the volume's clusters."""
    off(x, "run-bounds")


@mistake
def run_end_unchecked(x):
    """Stops at the attribute's end without the terminator."""
    off(x, "run-end", "run-cover")


@mistake
def sizes_unchecked(x):
    """Does not compare what the runs cover with the sizes."""
    off(x, "run-cover", "data-sizes")


@mistake
def file_size_trusted(x):
    """Trusts the file size."""
    off(x, "data-sizes", "valid-length", "read-bounds")


@mistake
def valid_length_ignored(x):
    """Ignores the valid data length."""
    off(x, "valid-ignored")


@mistake
def runs_only(x):
    """Reads content only through runs."""
    old = x.Vol.chunks
    method(x, "chunks", lambda v, parts: old(v, parts) if parts[0].nonresident else iter(()))


@mistake
def sizes_of_32_bits(x):
    """Keeps sizes in 32 bits."""
    off(x, "data-sizes", "valid-length")
    method(x, "data_size", lambda v, a: a.size & 0xFFFFFFFF)
    method(x, "valid_length", lambda v, a: a.valid & 0xFFFFFFFF)


@mistake
def offsets_of_32_bits(x):
    """Keeps a cluster's byte offset in 32 bits."""
    method(x, "byte_of", lambda v, lcn: lcn * v.cluster & 0xFFFFFFFF)


@mistake
def unnamed_stream_only(x):
    """Lists the unnamed stream only."""
    def obj(v, o, ref, key, parent):
        o["streams"] = {k: s for k, s in o["streams"].items() if not k}
        o.pop("by_name", None)
        o.pop("by_other_case", None)
        return o
    after(x, "object", obj)


@mistake
def stream_names_case_sensitive(x):
    """Compares stream names case by case."""
    method(x, "lookup_stream", lambda v, names, want: want if want in names else None)


# ---- compression ----

@mistake
def fixed_split(x):
    """Keeps the 4/12 split over the whole chunk."""
    method(x, "split", lambda v, pos: 12)
    off(x, "lznt-back")


@mistake
def units_at_runs(x):
    """Aligns compression units to run boundaries."""
    def decompressed(v, a, rl, valid):
        unit = v.unit_bytes(a)
        per, at = unit // v.cluster, 0
        for c, lcn in rl:
            for i in range(0, c, per):
                n = min(per, c - i)
                v.tick()
                if lcn is not None and at + i * v.cluster < valid:
                    raw = b"".join(v.at((lcn + i + j) * v.cluster, v.cluster) for j in range(n))
                    data = raw if n == per else v.lznt(raw, unit)
                    yield at + i * v.cluster, data[:valid - at - i * v.cluster]
            at += c * v.cluster
    method(x, "decompressed", decompressed)
    off(x, "lznt-chunk", "lznt-back", "lznt-limit", "lznt-token")


@mistake
def bit_0_only(x):
    """Takes bit 0 alone as the compression flag."""
    off(x, "compression-flags")
    method(x, "compressed", lambda v, a: bool(a.flags & 1))


@mistake
def no_zero_fill(x):
    """Does not zero what a unit's stream leaves."""
    old = x.Vol.lznt

    def lznt(v, raw, unit):
        used, p = 0, 0
        while p + 2 <= len(raw) and used < unit and U("<H", raw, p)[0]:
            p += (U("<H", raw, p)[0] & 0xFFF) + 3
            used += 4096
        out = old(v, raw, unit)
        prev = getattr(v, "prev", b"")
        out = out[:used] + prev[used:unit].ljust(max(0, unit - used), b"\0") if used < unit else out
        v.prev = out
        return out
    method(x, "lznt", lznt)


@mistake
def chunk_at_each_cluster(x):
    """Takes a chunk to start at each cluster."""
    method(x, "next_chunk", lambda v, p, n: -(-(p + 2 + n) // v.cluster) * v.cluster)
    off(x, "lznt-chunk")


@mistake
def every_unit_compressed(x):
    """Decompresses every unit."""
    method(x, "stored_raw", lambda v, have, per: False)
    off(x, "lznt-chunk", "lznt-back", "lznt-limit", "lznt-token")


@mistake
def raw_chunk_as_tokens(x):
    """Decodes every chunk as tokens."""
    method(x, "chunk_is_compressed", lambda v, h: True)
    off(x, "lznt-back", "lznt-limit", "lznt-token")


@mistake
def resident_decompressed(x):
    """Decompresses a resident value because of the flag."""
    old = x.Vol.chunks

    def chunks(v, parts):
        a = parts[0]
        if not a.nonresident and a.flags & 0xFF:
            return iter([(0, v.lznt(a.data, 65536)[:a.size])])
        return old(v, parts)
    method(x, "chunks", chunks)
    off(x, "lznt-chunk", "lznt-back", "lznt-limit", "lznt-token")


@mistake
def folder_flag_is_compressed_index(x):
    """Takes the flag on a folder's index root as a compressed index."""
    def index(v, o, *a):
        n = a[0]
        if any(y.type == 0x90 and y.flags & 1 for y in v.attributes(n)):
            raise x.Fault("compressed index")
        return o
    after(x, "index_keys", index)


@mistake
def flags_equal_one(x):
    """Compares the whole flags word with 1."""
    method(x, "compressed", lambda v, a: a.flags == 1)


@mistake
def compression_from_file(x):
    """Takes compression from the file's attribute."""
    old = x.Vol.object

    def obj(v, ref, key, parent):
        attrs = v.attributes(ref & 0xFFFFFFFFFFFF)
        v.file_compressed = bool(U("<I", v.standard(attrs), 32)[0] & 0x800)
        try:
            return old(v, ref, key, parent)
        finally:
            v.file_compressed = None
    method(x, "object", obj)
    method(x, "compressed", lambda v, a: bool(a.flags & 0xFF) if getattr(v, "file_compressed", None) is None else v.file_compressed)
    off(x, "compression-unit", "lznt-chunk", "lznt-back", "lznt-limit", "lznt-token", "compression-shape")


@mistake
def compression_by_unit_field(x):
    """Decides compression from the unit field."""
    method(x, "compressed", lambda v, a: a.unit == 4)
    off(x, "lznt-chunk", "lznt-back", "lznt-limit", "lznt-token", "compression-shape")


# ---- indexes and names ----

@mistake
def index_size_from_boot(x):
    """Takes the index block size from the boot sector."""
    off(x, "index-block-size")
    method(x, "index_size", lambda v, r: v.index)


@mistake
def block_of_one_cluster(x):
    """Reads an index block as one cluster."""
    off(x, "index-block-size", "index-count", "index-fixup")
    method(x, "index_size", lambda v, r: v.cluster)


@mistake
def vcn_in_clusters(x):
    """Counts index block numbers in clusters."""
    method(x, "vcn_unit", lambda v, size: v.cluster)


@mistake
def used_size_of_node_unchecked(x):
    """Walks entries up to the end flag without the used size."""
    off(x, "index-used", "index-end")


@mistake
def index_fixup_unchecked(x):
    """Skips the fixup check of index blocks."""
    off(x, "index-fixup", "index-entry", "index-entry-stops")


@mistake
def index_entry_length_unchecked(x):
    """Advances by the entry's length."""
    off(x, "index-entry")


@mistake
def index_vcn_unchecked(x):
    """Does not compare a block's own number."""
    off(x, "index-vcn", "index-order")


@mistake
def index_loops_unchecked(x):
    """Does not remember visited blocks."""
    off(x, "index-loop", "index-order")


@mistake
def walk_past_end(x):
    """Searches the room of a node behind its end entry for entries."""
    def node(v, out, b, at, folder, budget):
        first, used, alloc, flags = U("<IIII", b, at)
        o = at + used
        while o + 88 <= min(at + alloc, len(b)):
            l, k = U("<HH", b, o + 8)
            if k >= 68 and k == 66 + 2 * b[o + 16 + 64] and l == 16 + k + 7 & ~7 and o + l <= len(b):
                out.insert(len(out) - 1, (bytes(b[o:o + l]), k, 0, None))
                o += l
            else:
                o += 8
        return out
    after(x, "node", node)
    off(x, "index-order")


@mistake
def end_child_skipped(x):
    """Skips the child of the end entry."""
    def walk(v, entries, data, size, seen):
        for e, k, fl, child in entries:
            if child is not None and not fl & 2:
                yield from v.block(data, size, child, seen)
            if not fl & 2:
                yield e, k
    method(x, "walk_node", walk)


@mistake
def every_block(x):
    """Walks every block of the allocation instead of the tree."""
    old = x.Vol.index_keys

    def index(v, n, name="$I30"):
        attrs = v.attributes(n)
        root = [a for a in attrs if a.type == 0x90 and a.name == name]
        alloc = v.pieces_of([a for a in attrs if a.type == 0xA0 and a.name == name])
        if not alloc:
            yield from old(v, n, name)
            return
        size = v.index_size(root[0].data)
        data = v.all(alloc)
        for e, k, fl, child in v.node(root[0].data, 16, n, 0):
            if not fl & 2:
                yield e, k
        for o in range(0, len(data) - size + 1, size):
            if data[o:o + 4] == b"INDX":
                b = bytearray(data[o:o + size])
                v.unfix(b, "index")
                for e, k, fl, child in v.node(b, 24, 0, 0):
                    if not fl & 2:
                        yield e, k
    method(x, "index_keys", index)
    off(x, "index-order")


@mistake
def bitmap_resident_only(x):
    """Reads the folder's bitmap only as a resident value."""
    def index(v, o, *a):
        if any(y.type == 0xB0 and y.name == "$I30" and y.nonresident for y in v.attributes(a[0])):
            raise x.Fault("bitmap is not resident")
        return o
    after(x, "index_keys", index)


def shows(x, keep):
    """keep(vol, parent, ref, key, the right answer) decides what is listed."""
    old = x.listed
    x.listed = lambda v, parent, ref, key: keep(v, parent, ref, key, old(v, parent, ref, key))


@mistake
def first_name_only(x):
    """Takes the first file name as the only one."""
    def keep(v, parent, ref, key, ok):
        if not ok:
            return False
        names = [a.data for a in v.attributes(ref & 0xFFFFFFFFFFFF) if a.type == 0x30 and a.data[65] != 2]
        return not names or (U("<Q", names[0])[0] & 0xFFFFFFFFFFFF == parent and key_name(names[0]) == key_name(key))
    shows(x, keep)


@mistake
def root_entry_listed(x):
    """Lists the root's own entry."""
    shows(x, lambda v, parent, ref, key, ok: ok or (parent == 5 and key_name(key) == "."))
    off(x, "folder-loop", "index-parent")


@mistake
def dos_bit_dropped(x):
    """Drops a name whose namespace has the DOS bit."""
    shows(x, lambda v, parent, ref, key, ok: ok and not key[65] & 2)


@mistake
def every_name_listed(x):
    """Lists every name entry, the 8.3 name too."""
    shows(x, lambda v, parent, ref, key, ok: ok or (key[65] == 2 and not (ref & 0xFFFFFFFFFFFF) < 24))


@mistake
def hidden_omitted(x):
    """Omits hidden and system entries."""
    shows(x, lambda v, parent, ref, key, ok: ok and not U("<I", key, 56)[0] & 6)


@mistake
def dollar_hidden(x):
    """Hides names that start with a dollar."""
    shows(x, lambda v, parent, ref, key, ok: ok and not key_name(key).startswith("$"))


@mistake
def host_path_rules(x):
    """Passes names through host path rules."""
    def decode(b):
        s = b.decode("utf-16-le", "surrogatepass")
        return s if s in (".", "..") else s.rstrip(". ").replace("\\", "/")
    x.decode = decode
    off(x, "index-order", "name-chars")


@mistake
def surrogates_replaced(x):
    """Decodes a lone surrogate as U+FFFD."""
    x.decode = lambda b: b.decode("utf-16-le", "replace")


@mistake
def names_of_255_bytes(x):
    """Caps a name at 255 bytes."""
    x.decode = lambda b: b.decode("utf-16-le", "surrogatepass").encode("utf-8", "surrogatepass")[:255].decode("utf-8", "replace")


@mistake
def folder_by_attribute(x):
    """Tells a folder by the directory attribute of the standard information."""
    x.is_folder = lambda rec, attrs: any(a.type == 0x10 and len(a.data) >= 36 and U("<I", a.data, 32)[0] & 0x10 for a in attrs)


@mistake
def folder_with_data_as_file(x):
    """Takes a record with a data attribute for a file, a folder with a named stream too."""
    x.is_folder = lambda rec, attrs: rec.folder and not any(a.type == 0x80 for a in attrs)


@mistake
def zero_record_as_file(x):
    """Takes a record of zeros as a file without attributes: lists it as an empty file."""
    old = x.Vol.object

    def obj(v, ref, key, parent):
        if not any(v.raw_record(ref & 0xFFFFFFFFFFFF)):
            return {"type": "file", "attr": 0, "links": 0, "streams": {"": [0, hashlib.sha256().hexdigest()[:16]]}}
        return old(v, ref, key, parent)
    method(x, "object", obj)


@mistake
def name_characters_unchecked(x):
    """Takes a name unchecked."""
    off(x, "name-chars", "index-order")


@mistake
def loops_unchecked(x):
    """Walks folders without looking for an ancestor."""
    off(x, "folder-loop", "index-parent")


# ---- reparse points, extended attributes, security ----

def reparsed(x, change):
    """change(vol, out, data) after the reparse point was read."""
    old = x.Vol.reparse

    def reparse(v, attrs):
        q = v.pieces_of([a for a in attrs if a.type == 0xC0])
        return change(v, old(v, attrs), v.all(q)) if q else None
    method(x, "reparse", reparse)


@mistake
def print_name_taken(x):
    """Takes the print name as the target."""
    method(x, "target", lambda v, d, o, so, sn, po, pn: d[o + po:o + po + pn].decode("utf-16-le", "surrogatepass"))


@mistake
def junction_layout_for_links(x):
    """Reads a symbolic link's path buffer at offset 16."""
    method(x, "target", lambda v, d, o, so, sn, po, pn: d[16 + so:16 + so + sn].decode("utf-16-le", "surrogatepass"))


@mistake
def lx_target_as_utf16(x):
    """Decodes a Linux link's target as UTF-16."""
    reparsed(x, lambda v, out, d: {**out, "target": d[8:].decode("utf-16-le", "replace")} if out["tag"] == 0xA000001D else out)


@mistake
def reparse_ignored(x):
    """Ignores the tag."""
    method(x, "reparse_applies", lambda v: False)


@mistake
def every_reparse_folder_is_a_link(x):
    """Treats every reparse folder as a link."""
    method(x, "descend", lambda v, o: o["type"] == "dir" and "reparse" not in o)


@mistake
def third_party_header_for_unknown(x):
    """Applies the 24-byte header to a tag that it does not know."""
    def change(v, out, d):
        if out["tag"] not in (0xA0000003, 0xA000000C, 0xA000001D, 0x80000017) and len(d) - 24 != U("<H", d, 4)[0]:
            raise x.Fault("reparse data length")
        return out
    reparsed(x, change)


@mistake
def short_header_only(x):
    """Takes the 8-byte header alone."""
    def change(v, out, d):
        if len(d) - 8 != U("<H", d, 4)[0]:
            raise x.Fault("reparse data length")
        return out
    reparsed(x, change)


@mistake
def resident_values_only(x):
    """Assumes resident reparse and extended attribute values."""
    old = x.Vol.pieces_of
    method(x, "pieces_of", lambda v, parts: [] if parts and parts[0].type in (0xC0, 0xE0) and parts[0].nonresident else old(v, parts))
    off(x, "ea-info")


@mistake
def reparse_length_unchecked(x):
    """Does not compare the reparse length with the value."""
    off(x, "reparse-length", "reparse-names")


@mistake
def tag_from_name_key(x):
    """Takes the field at byte 60 of the name key as a tag without the flag."""
    def obj(v, o, ref, key, parent):
        t = U("<I", key, 60)[0]
        if t and "reparse" not in o:
            o["reparse"] = t
        return o
    after(x, "object", obj)


@mistake
def ea_without_padding(x):
    """Steps by the computed size without padding and takes the value after the name."""
    off(x, "ea-entry", "ea-info")
    method(x, "ea_next", lambda v, nx, nl, vl: 9 + nl + vl if nx else None)
    method(x, "ea_value", lambda v, d, g, nl, vl: hashlib.sha256(d[g + 8 + nl:g + 8 + nl + vl]).hexdigest()[:16])


@mistake
def empty_value_ends(x):
    """Takes a value length of 0 as the end of the list."""
    method(x, "ea_next", lambda v, nx, nl, vl: nx or None if vl else None)


@mistake
def ea_entry_unchecked(x):
    """Steps by the next offset unchecked."""
    off(x, "ea-entry", "ea-info")


@mistake
def attribute_only(x):
    """Looks only for a descriptor attribute."""
    def desc(v, si, attrs):
        own = [a for a in attrs if a.type == 0x50]
        return v.parts(v.value(own[0])) if own else None
    method(x, "descriptor", desc)


@mistake
def security_id_only(x):
    """Looks only up a security id."""
    old = x.Vol.descriptor
    method(x, "descriptor", lambda v, si, attrs: old(v, si, [a for a in attrs if a.type != 0x50]))


@mistake
def acl_by_count(x):
    """Walks an access list by its count alone."""
    off(x, "acl-size")


@mistake
def owner_first(x):
    """Assumes owner and group come first."""
    def parts(v, b):
        if not b:
            return None
        out = x.compare.security(b)
        first = x.compare.jobmodel.sid(b, 20)
        return [out[0], first, x.compare.jobmodel.sid(b, 20 + 8 + 4 * b[21]), out[3], out[4]]
    method(x, "parts", parts)


# ---- attribute lists ----

@mistake
def first_piece_only(x):
    """Reads only the first piece of an attribute."""
    old = x.Vol.pieces_of
    method(x, "pieces_of", lambda v, parts: old(v, parts)[:1])
    off(x, "data-sizes", "run-cover")


@mistake
def sizes_from_a_later_piece(x):
    """Takes sizes and flags from a later piece."""
    old = x.Vol.pieces_of

    def pieces(v, parts):
        out = old(v, parts)
        if len(out) > 1:
            first = copy.copy(out[0])
            first.size, first.valid, first.flags, first.unit = out[-1].size, out[-1].valid, out[-1].flags, out[-1].unit
            out = [first] + out[1:]
        return out
    method(x, "pieces_of", pieces)
    off(x, "data-sizes")


@mistake
def base_record_only(x):
    """Reads only the base record."""
    method(x, "attributes", lambda v, n: v.get(n).attrs)
    off(x, "run-cover", "data-sizes")


@mistake
def list_past_its_size(x):
    """Reads the list to the end of its clusters."""
    def value(v, a):
        if not a.nonresident:
            return a.data
        return b"".join(v.at(lcn * v.cluster, n * v.cluster) for n, lcn in x.runs(v, a) if lcn is not None)
    old = x.Vol.from_list

    def from_list(v, rec, lst):
        keep = x.Vol.value
        x.Vol.value = value
        try:
            return old(v, rec, lst)
        finally:
            x.Vol.value = keep
    method(x, "from_list", from_list)
    off(x, "list-length", "list-sequence", "list-base", "list-attribute")


@mistake
def list_match_by_type(x):
    """Matches list entries by type alone."""
    method(x, "match", lambda v, r, typ, name, vcn, inst: next((a for a in r.attrs if a.type == typ), None))


@mistake
def list_fixed_step(x):
    """Steps a fixed 32 bytes in the list."""
    def entries(v, t):
        for o in range(0, len(t) - 25, 32):
            v.tick()
            typ, l, nl, no, vcn, ref, inst = U("<IHBBQQH", t, o)
            yield typ, l, t[o + no:o + no + 2 * nl].decode("utf-16-le", "replace"), vcn, ref, inst
    method(x, "list_entries", entries)
    off(x, "list-sequence", "list-base", "list-attribute")


@mistake
def list_length_unchecked(x):
    """Advances by a list entry's stored length."""
    off(x, "list-length")


@mistake
def list_follows_itself(x):
    """Loads the attribute of each entry's type, the list included."""
    off(x, "list-self")

    def match(v, r, typ, name, vcn, inst):
        if typ == 0x20:
            raise x.Endless()
        return next((a for a in r.attrs if a.type == typ and a.name == name and a.vcn == vcn and a.instance == inst), None)
    method(x, "match", match)


# ---- labels, the log, the journal, the security stream ----

@mistake
def label_low_bytes(x):
    """Takes the low byte of each character of the label as an ANSI byte."""
    off(x, "label-length")
    method(x, "read_label", lambda v, a: a.data[0::2].decode("cp1252", "replace"))


@mistake
def label_required(x):
    """Requires a label."""
    def load(v, o):
        if not v.label:
            raise x.Refused("no label")
    after(x, "load_table", load)


@mistake
def log_version_2_refused(x):
    """Knows the log of version 1.1 only."""
    def load(v, o):
        parts = v.stream(2, "")
        head = v.read_range(parts, 0, 32)
        if head[:4] == b"RSTR" and U("<h", head, 0x1C)[0] >= 2:
            raise x.Refused("log version")
    after(x, "load_table", load)


@mistake
def size_past_volume_refused(x):
    """Refuses a stream whose size is larger than the volume."""
    def obj(v, o, ref, key, parent):
        if any(isinstance(s[0], int) and s[0] > v.clusters * v.cluster for s in o["streams"].values()):
            raise x.Fault("size larger than the volume")
        return o
    after(x, "object", obj)


@mistake
def sds_linear(x):
    """Reads the security stream entry after entry up to the first empty header."""
    def shared(v, sid):
        if not hasattr(v, "sds"):
            v.sds = v.all(v.stream(9, "$SDS"))
        o = 0
        while o + 20 <= len(v.sds):
            _, i, _, z = U("<IIQI", v.sds, o)
            if z < 20:
                break
            if i == sid:
                return v.sds[o + 20:o + z]
            o += z + 15 & ~15
        raise x.Fault("no descriptor for the id")
    method(x, "shared", shared)


@mistake
def index_root_only(x):
    """Searches only the root of the security index by id."""
    old = x.Vol.index_keys

    def keys(v, n, name="$I30"):
        if name != "$SII":
            yield from old(v, n, name)
            return
        root = next(a for a in v.attributes(n) if a.type == 0x90 and a.name == name)
        for e, k, fl, _ in v.node(root.data, 16, n, 0):
            if not fl & 2:
                yield e, k
    method(x, "index_keys", keys)


# ---- WOF ----

@mistake
def wof_ignored(x):
    """Knows no WOF."""
    method(x, "wof", lambda v, attrs, o: None)


@mistake
def no_e8_translation(x):
    """Skips the translation of call targets after LZX."""
    method(x, "wof_decode", lambda v, a, raw, want: x.wofread.lzx(raw, want, False) if a == 1 else x.wofread.xpress(raw, want))


@mistake
def wof_chunks_of_4096(x):
    """Takes every chunk as 4096 bytes."""
    method(x, "wof_chunk_size", lambda v, a: 4096)
    off(x, "wof-offsets")


@mistake
def wof_raw_decompressed(x):
    """Decompresses a chunk that is stored raw."""
    method(x, "wof_stored_raw", lambda v, stored, want: False)


@mistake
def wof_table_32_bit(x):
    """Reads the chunk table in 32-bit entries whatever the size."""
    method(x, "wof_entry_width", lambda v, size: 4)
    off(x, "wof-offsets")


@mistake
def wof_algorithm_unchecked(x):
    """Takes an unknown algorithm as XPRESS4K."""
    off(x, "wof-algorithm")


@mistake
def wof_offsets_unchecked(x):
    """Does not check the chunk offsets against the stream."""
    off(x, "wof-offsets", "wof-table")


@mistake
def compressed_by_run(x):
    """Decides by the length of a run whether its clusters are compressed, in a unit that is stored raw."""
    old = x.Vol.decompressed

    def decompressed(v, a, rl, valid):
        unit = v.unit_bytes(a)
        per = unit // v.cluster
        pieces, vcn = [], 0
        for c, lcn in rl:
            while c:
                n = min(c, per - vcn % per)
                pieces.append((vcn // per, lcn, n))
                vcn, c, lcn = vcn + n, c - n, None if lcn is None else lcn + n
        units = {}
        for u, lcn, n in pieces:
            units.setdefault(u, []).append((lcn, n))
        right = dict(old(v, a, rl, valid))
        for u, have in sorted(units.items()):
            at = u * unit
            if at not in right:
                continue
            if len(have) > 1 and all(lcn is not None for lcn, _ in have) and sum(n for _, n in have) == per:
                out = b"".join(v.lznt(v.at(lcn * v.cluster, n * v.cluster), n * v.cluster) if n < per else v.at(lcn * v.cluster, n * v.cluster)
                               for lcn, n in have)
                yield at, out[:valid - at]
            else:
                yield at, right[at]
    method(x, "decompressed", decompressed)
    off(x, "lznt-chunk", "lznt-back", "lznt-limit", "lznt-token")


@mistake
def follows_junctions(x):
    """lists the folder that a junction points to in the junction's place"""
    old, n_seen = x.Vol.entries, [0]

    def entries(v, n):
        try:
            to = v.reparse(v.attributes(n)) or {}
        except x.Fault:
            to = {}
        if to.get("tag") != 0xA0000003:
            return old(v, n)
        n_seen[0] += 1
        if n_seen[0] > 60:
            raise x.Endless()
        at = 5
        for part in to["target"].split("\\")[3:]:
            hit = v.lookup(old(v, at), part)
            if hit is None:
                return old(v, n)
            at = hit[0] & 0xFFFFFFFFFFFF
        return old(v, at)
    off(x, "folder-loop", "index-parent")
    method(x, "entries", entries)
    method(x, "descend", lambda v, o: o["type"] == "dir")


@mistake
def ea_zero_as_own_length(x):
    """takes a next offset of 0 as the entry's own length and shows what stands behind the last one"""
    off(x, "ea-entry", "ea-info")
    method(x, "ea_next", lambda v, nx, nl, vl: nx or (9 + nl + vl + 3) & ~3)


# ---- the forms of the second search ----

@mistake
def value_offset_below_length(x):
    """Wants the value offset of a resident attribute below the attribute's length."""
    def parse(v, rec, *a):
        for q in rec.attrs:
            if not q.nonresident and q.type == 0x80 and U("<H", q.raw, 20)[0] >= q.length:
                raise x.Fault("value offset")
        return rec
    after(x, "parse", parse)


@mistake
def hidden_sectors_added(x):
    """Counts positions from the disk's start, by the hidden sectors of the boot sector."""
    before(x, "at", lambda v, o, n: (o + U("<I", v.boot, 28)[0] * 512 if o and hasattr(v, "boot") else o, n))


@mistake
def negative_record_size_only(x):
    """Takes the record size byte as 2 to the power of minus n in every case."""
    old = x.size_of
    x.size_of = lambda c, cluster: old(c, cluster) if c < 0 or cluster * c > 1024 else 0


@mistake
def control_characters_cut(x):
    """Cuts a stream name at its first control character."""
    def obj(v, o, *a):
        o["streams"] = {"".join(c for c in k if ord(c) > 31): d for k, d in o["streams"].items()}
        return o
    after(x, "object", obj)


@mistake
def stream_names_fold_ascii(x):
    """Folds ASCII letters only when it looks for a stream."""
    low = lambda n: "".join(c.lower() if c < "\x80" else c for c in n)  # noqa: E731
    method(x, "lookup_stream", lambda v, names, want: next((n for n in names if low(n) == low(want)), None))


@mistake
def journal_required(x):
    """Opens the change journal with the volume."""
    def load(v, o):
        if not any(key_name(key) == "$UsnJrnl" for _, key in v.entries(11)):
            raise x.Refused("no change journal")
    after(x, "load_table", load)


@mistake
def nameless_listed(x):
    """Lists every record in use, a name or not."""
    def walk(v, tree):
        for n in range(12, 16):
            if v.raw_record(n)[:4] == b"FILE" and v.get(n).in_use and not first_name(v.get(n)):
                tree[f"/?{n}"] = {"type": "file"}
        return tree
    after(x, "walk", walk)


@mistake
def length_in_characters(x):
    """Takes the name length for a number of characters."""
    def decode(b):
        name = b.decode("utf-16-le", "surrogatepass")
        pairs = sum(ord(c) > 0xFFFF for c in name)
        return name + "\0" * pairs
    x.decode = decode
    off(x, "index-order")


@mistake
def names_normalized(x):
    """Normalizes names and keeps one of two that become equal."""
    import unicodedata
    def entries(v, out, *a):
        seen = {}
        for ref, key in out:
            seen.setdefault(unicodedata.normalize("NFC", key_name(key)), (ref, key))
        return list(seen.values())
    after(x, "entries", entries)


@mistake
def root_of_sequence_1(x):
    """Wants the root's reference to have sequence number 1."""
    def entries(v, out, n):
        if n == 5 and any(U("<Q", key)[0] >> 48 != 1 for _, key in out):
            raise x.Fault("parent reference of the root")
        return out
    after(x, "entries", entries)


@mistake
def header_link_count(x):
    """Shows the link count of the record header."""
    def obj(v, o, ref, *a):
        o["links"] = v.get(ref & 0xFFFFFFFFFFFF).links
        return o
    after(x, "object", obj)


@mistake
def minus_one_as_cluster(x):
    """Takes an offset that comes to cluster -1 as a cluster, and reads the bad-cluster file when it opens the volume."""
    def load(v, o):
        for a in v.attributes(8):
            if a.type == 0x80 and a.nonresident:
                at = U("<H", a.raw, 32)[0]
                head = a.raw[at]
                ln, off_ = head & 15, head >> 4
                if off_ and int.from_bytes(a.raw[at + 1 + ln:at + 1 + ln + off_], "little", signed=True) < 0:
                    raise x.Refused("a run before the volume")
    after(x, "load_table", load)


@mistake
def below_24_is_system(x):
    """Takes every record below 24 for a system file."""
    shows(x, lambda v, parent, ref, key, ok: ok and (ref & 0xFFFFFFFFFFFF) >= 24)


@mistake
def block_in_one_piece(x):
    """Reads an index block from the cluster where it begins, as one piece."""
    def keys(v, n, name="$I30"):
        old = v.all
        def whole(parts):
            if parts[0].type != 0xA0:
                return old(parts)
            where = []
            for p in parts:
                for c, lcn in x.runs(v, p):
                    where += [None if lcn is None else lcn + i for i in range(c)]
            step = max(1, v.index // v.cluster)
            return b"".join(v.at(where[i] * v.cluster, step * v.cluster) for i in range(0, len(where) - step + 1, step))
        v.all = whole
        try:
            yield from walk(v, n, name)
        finally:
            del v.all
    walk = x.Vol.index_keys
    method(x, "index_keys", keys)


@mistake
def allocated_as_size(x):
    """Takes the allocated length for the size."""
    after(x, "data_size", lambda v, r, a: a.alloc if a.nonresident and not a.flags & 0x80FF else r)
    def content(v, parts):
        a = parts[0]
        if a.nonresident and not a.flags & 0x80FF:
            a.size = a.valid = a.alloc
        return (parts,)
    before(x, "content_of", content)


@mistake
def records_of_1024(x):
    """Reads file records of 1024 bytes on every volume."""
    boot(x, 64, b"\xf6")


@mistake
def reference_sequence_unchecked(x):
    """Never compares the sequence number of a folder entry with the record's."""
    off(x, "reference-sequence")


def refuses(x, name, why, bad):
    """The method fails where bad(vol, result, *arguments) holds."""
    def check(v, r, *a):
        if bad(v, r, *a):
            raise x.Fault(why)
        return r
    after(x, name, check)


@mistake
def runs_counted_in_16_bits(x):
    """Counts the runs of a file in 16 bits."""
    after(x, "extent", lambda v, out, parts: out[:len(out) & 0xFFFF])


@mistake
def run_length_of_31_bits(x):
    """Keeps the length of a run in a signed number of 32 bits."""
    refuses(x, "extent", "negative run length", lambda v, out, parts: any(c >= 1 << 31 for c, _ in out))


@mistake
def run_ends_below_the_last_cluster(x):
    """Wants the end of a run below the number of clusters."""
    refuses(x, "extent", "run outside the volume", lambda v, out, parts: any(lcn is not None and lcn + c >= v.clusters for c, lcn in out))


@mistake
def highest_vcn_0_is_empty(x):
    """Takes the highest VCN 0 of a first piece for a piece without clusters."""
    def extent(v, out, parts):
        if len(parts) > 1 and parts[0].last == 0:
            return [(c, None) for c, _ in x.runs(v, parts[0])] + out[len(x.runs(v, parts[0])):]
        return out
    after(x, "extent", extent)


@mistake
def unit_ends_with_its_piece(x):
    """Decodes each piece of a compressed file alone: a unit that the next piece completes counts as full."""
    old = x.Vol.decompressed
    def decompressed(v, a, rl, valid):
        ends, at = set(), 0
        for p in v.pieces_now:
            ends.add(at)
            at += sum(c for c, _ in x.runs(v, p))
        unit = v.unit_bytes(a) // v.cluster
        cut = {e // unit * unit * v.cluster for e in ends if e % unit}
        flat = [None if lcn is None else lcn + i for c, lcn in rl for i in range(c)]
        for o, d in old(v, a, rl, valid):
            if o in cut:
                have = [n for n in flat[o // v.cluster:o // v.cluster + unit] if n is not None]
                d = b"".join(v.at(v.byte_of(n), v.cluster) for n in have)[:valid - o]
            yield o, d
    method(x, "decompressed", decompressed)
    def extent(v, parts):
        v.pieces_now = parts
        return (parts,)
    before(x, "extent", extent)


@mistake
def list_flags_refused(x):
    """Refuses an attribute list with a flag."""
    def check(v, rec, lst):
        if lst.flags:
            raise x.Fault("flags of the list")
        return rec, lst
    before(x, "from_list", check)


@mistake
def list_sequence_unchecked(x):
    """Follows a list entry without comparing the sequence number, and takes the attribute of the same type and name there."""
    off(x, "list-sequence", "list-base", "list-attribute")
    old = x.Vol.match
    method(x, "match", lambda v, r, typ, name, vcn, inst: old(v, r, typ, name, vcn, inst) or next((a for a in r.attrs if (a.type, a.name, a.vcn) == (typ, name, vcn)), None))


@mistake
def sectors_of_32_bits(x):
    """Keeps the number of sectors in 32 bits."""
    boot(x, 44, bytes(4))


@mistake
def zeros_behind_the_end(x):
    """Wants zeros behind the end of the file in the last unit."""
    old = x.Vol.decompressed
    def decompressed(v, a, rl, valid):
        for at, d in old(v, a, rl, a.alloc):
            if at < valid and any(d[valid - at:]):
                raise x.Fault("bytes behind the end")
            if at < valid:
                yield at, d[:valid - at]
    method(x, "decompressed", decompressed)


@mistake
def end_mark_required(x):
    """Wants two zero bytes behind the last chunk of a unit."""
    def lznt(v, out, raw, unit):
        p = 0
        for _ in range(unit // 4096):
            h = U("<H", raw.ljust(p + 2, b"\0"), p)[0]
            if not h:
                break
            p += 3 + (h & 0xFFF)
        if raw[p:p + 2] != b"\0\0":
            raise x.Fault("no end mark")
        return out
    after(x, "lznt", lznt)


@mistake
def ea_or_reparse(x):
    """Takes extended attributes and a reparse point for exclusive."""
    def more(v, o, *a):
        if "reparse" in o:
            o.pop("eas", None)
        return o
    after(x, "more", more)


@mistake
def paths_of_260(x):
    """Builds paths in a buffer of 260 characters."""
    after(x, "walk", lambda v, tree: {p: o for p, o in tree.items() if len(p) < 260})


@mistake
def by_parent_reference(x):
    """Goes through the table and lists what is in use, wherever its parent is, also below the extension folder."""
    def deleted(v, n, r):
        name = first_name(r)
        if not r.in_use or r.base or not name:
            return None
        up = U("<Q", next(a.data for a in r.attrs if a.type == 0x30))[0] & 0xFFFFFFFFFFFF
        return name if first_name(v.get(up)) == "$Deleted" else None
    method(x, "table_limit", lambda v: v.mft_records)
    extras(x, deleted)


@mistake
def full_record_refused(x):
    """Wants the bytes in use below the record's size."""
    refuses(x, "parse", "record full", lambda v, r, *a: r.used >= v.record)


@mistake
def record_form_by_version(x):
    """Takes the record number at byte 44 from every record of a volume of version 3.1."""
    def volume(v, o):
        if v.version == "3.1":
            for n in range(24, min(v.mft_records, 400)):
                b = v.raw_record(n)
                if b[:4] == b"FILE" and U("<H", b, 22)[0] & 1 and U("<I", b, 44)[0] != n:
                    raise x.Refused("record number")
    after(x, "load_table", volume)


@mistake
def free_records_checked(x):
    """Wants sound update sequence words of every record, free ones too."""
    def load(v, o):
        for n in range(min(v.mft_records, 6000)):
            b = v.raw_record(n)
            if b[:4] == b"FILE":
                try:
                    v.unfix(b, "record")
                except x.Fault as e:
                    raise x.Refused(str(e)) from None
    after(x, "load_table", load)


@mistake
def dots_in_target_refused(x):
    """Refuses a link target with .. in it."""
    refuses(x, "reparse", "dots in the target", lambda v, r, *a: r and ".." in (r.get("target") or "").split("\\"))


@mistake
def kind_from_entry(x):
    """Takes the reparse flag and the tag from the folder entry."""
    def obj(v, o, ref, key, parent):
        if "reparse" in o:
            t = U("<I", key, 60)[0] if U("<I", key, 56)[0] & 0x400 else None
            if t != o["reparse"]:
                o.pop("target", None)
                o.pop("reparse")
                if t is not None:
                    o["reparse"] = t
        return o
    after(x, "object", obj)


@mistake
def unc_as_relative(x):
    """Takes the prefix off and expects a drive letter."""
    after(x, "target", lambda v, t, *a: t[4:] if t.startswith("\\??\\UNC\\") else t)


@mistake
def file_error_ends_folder(x):
    """Fails the folder when one of its files fails."""
    def walk(v, tree):
        bad = {p.rsplit("/", 1)[0] for p, o in tree.items() if "fails" in o and p != "/"}
        out = {p: o for p, o in tree.items() if not any(p.startswith(b + "/") for b in bad if b)}
        for b in bad:
            if b in out:
                out[b]["fails"] = "a file in it"
        return out
    after(x, "walk", walk)


@mistake
def descriptor_of_16_kib(x):
    """Has a buffer of 16 KiB for a descriptor."""
    refuses(x, "shared", "descriptor too long", lambda v, b, *a: len(b) > 16384)


@mistake
def null_list_as_empty(x):
    """Takes no access list and one without entries for the same."""
    after(x, "parts", lambda v, r, b: r and [*r[:3], *(None if acl and len(acl) == 1 else acl for acl in r[3:])])


@mistake
def descriptor_required(x):
    """Wants a descriptor for every file."""
    refuses(x, "descriptor", "no descriptor", lambda v, r, *a: r is None)


@mistake
def security_id_of_16_bits(x):
    """Keeps the security id in 16 bits."""
    before(x, "shared", lambda v, sid: (sid & 0xFFFF,))


@mistake
def label_attribute_required(x):
    """Wants the attribute of the label."""
    def load(v, o):
        if not any(a.type == 0x60 for a in v.attributes(3)):
            raise x.Refused("no label attribute")
    after(x, "load_table", load)


# ---- OF: the mistake of each case ----

LOG = "judged: our reader does not replay or check the log, so it cannot be compared with the right answer"
REPLAY = "judged: the wrong reader of this case is a replay with one mistake, and our reader replays no log"
BOTH = "judged: the break stops a careless reader too: "
OF = {
    "NTFS-VAL-ATTR-001": "fixed-value-offsets", "NTFS-VAL-ATTR-002": "utility-stream-as-stream", "NTFS-CHK-ATTR-004": "unknown-type-refused",
    "NTFS-VAL-BOOT-001": "cluster-byte-as-count", "NTFS-VAL-BOOT-002": "sectors-of-512", "NTFS-VAL-BOOT-003": "size-bytes-as-clusters", "NTFS-VAL-BOOT-004": "size-of-partition",
    "NTFS-VAL-DATA-001": "runs-only", "NTFS-VAL-DATA-002": "short-run-fields unsigned-lcn-delta", "NTFS-VAL-DATA-003": "delta-from-zero", "NTFS-VAL-DATA-004": "valid-length-ignored", "NTFS-VAL-DATA-005": "sizes-of-32-bits",
    "NTFS-VAL-DATA-006": "empty-run-list-refused", "NTFS-VAL-DATA-007": "unnamed-stream-only", "NTFS-VAL-DATA-008": "compression-by-unit-field", "NTFS-VAL-DATA-009": "judged: the bad-cluster file is a system file, which our reader does not list",
    "NTFS-VAL-DATA-010": "stream-names-case-sensitive", "NTFS-VAL-DATA-011": "offsets-of-32-bits",
    "NTFS-VAL-EA-001": "ea-without-padding", "NTFS-VAL-EA-002": "tag-from-name-key", "NTFS-VAL-EA-003": "empty-value-ends", "NTFS-VAL-DATA-012": "encrypted-as-plain", "NTFS-VAL-DATA-013": "folder-mark-as-file",
    "NTFS-VAL-INDEX-001": "end-child-skipped", "NTFS-VAL-INDEX-002": "vcn-in-clusters", "NTFS-VAL-INDEX-003": "block-of-one-cluster", "NTFS-VAL-INDEX-004": "every-block", "NTFS-VAL-INDEX-005": "walk-past-end",
    "NTFS-VAL-INDEX-006": "index-no-fixups", "NTFS-VAL-INDEX-007": "judged: our reader reads one view index, the security one, and shows no other", "NTFS-VAL-INDEX-008": "index-size-from-boot",
    "NTFS-VAL-INDEX-009": "bitmap-resident-only",
    "NTFS-VAL-INFO-001": "info-of-72", "NTFS-VAL-INFO-002": "times-swapped", "NTFS-VAL-INFO-003": "times-through-32-bits", "NTFS-VAL-INFO-004": "times-from-index", "NTFS-VAL-INFO-005": "hidden-omitted",
    "NTFS-VAL-ATTRLIST-001": "base-record-only", "NTFS-VAL-ATTRLIST-002": "list-past-its-size", "NTFS-VAL-ATTRLIST-003": "first-piece-only", "NTFS-VAL-ATTRLIST-004": "sizes-from-a-later-piece",
    "NTFS-VAL-ATTRLIST-005": "list-match-by-type", "NTFS-VAL-ATTRLIST-006": "list-fixed-step",
    "NTFS-VAL-LOG-001": "no-replay", "NTFS-VAL-LOG-003": LOG,
    "NTFS-VAL-COMPRESS-001": "fixed-split", "NTFS-VAL-COMPRESS-002": "every-unit-compressed", "NTFS-VAL-COMPRESS-003": "units-at-runs", "NTFS-VAL-COMPRESS-004": "raw-chunk-as-tokens", "NTFS-VAL-COMPRESS-005": "no-zero-fill",
    "NTFS-VAL-COMPRESS-006": "chunk-at-each-cluster", "NTFS-VAL-COMPRESS-007": "resident-decompressed", "NTFS-VAL-COMPRESS-008": "folder-flag-is-compressed-index", "NTFS-VAL-COMPRESS-009": "flags-equal-one",
    "NTFS-VAL-COMPRESS-010": "compression-from-file",
    "NTFS-VAL-MFT-001": "table-one-piece", "NTFS-VAL-MFT-002": "table-from-record-0", "NTFS-VAL-MFT-003": "record-one-block", "NTFS-VAL-MFT-004": "walks-to-data-size", "NTFS-VAL-MFT-005": "secure-and-extend", "NTFS-DMG-MFT-006": "mirror-preferred",
    "NTFS-VAL-MFT-007": "attrdef-limit",
    "NTFS-VAL-NAME-001": "every-name-listed", "NTFS-VAL-NAME-002": "dos-bit-dropped", "NTFS-VAL-NAME-003": "judged: our reader shows no short names", "NTFS-VAL-NAME-004": "folds-case",
    "NTFS-VAL-NAME-005": "host-path-rules", "NTFS-VAL-NAME-006": "surrogates-replaced", "NTFS-VAL-NAME-007": "names-of-255-bytes", "NTFS-VAL-NAME-008": "first-name-only", "NTFS-VAL-NAME-009": "root-entry-listed",
    "NTFS-VAL-NAME-010": "folder-by-attribute", "NTFS-VAL-NAME-011": "dollar-hidden",
    "NTFS-VAL-ATTR-005": "judged: our reader shows the object id's value as stored and reads no further",
    "NTFS-VAL-RECORD-001": "no-fixups", "NTFS-VAL-RECORD-002": "stride-of-sector", "NTFS-VAL-RECORD-003": "fixed-31-offsets", "NTFS-VAL-RECORD-004": "deleted-listed", "NTFS-VAL-RECORD-005": "unsigned-record-is-damage",
    "NTFS-VAL-RECORD-006": "extensions-listed", "NTFS-VAL-RECORD-007": "whole-reference", "NTFS-VAL-RECORD-008": "folder-with-data-as-file", "NTFS-VAL-RECORD-009": "flags-one-or-three",
    "NTFS-VAL-REPARSE-001": "print-name-taken", "NTFS-VAL-REPARSE-002": "junction-layout-for-links", "NTFS-VAL-REPARSE-003": "resident-values-only", "NTFS-VAL-REPARSE-004": "lx-target-as-utf16",
    "NTFS-VAL-REPARSE-005": "reparse-ignored", "NTFS-VAL-REPARSE-006": "every-reparse-folder-is-a-link", "NTFS-VAL-REPARSE-007": "short-header-only", "NTFS-VAL-REPARSE-008": "third-party-header-for-unknown",
    "NTFS-VAL-SECURITY-001": "attribute-only", "NTFS-VAL-SECURITY-002": "security-id-only", "NTFS-VAL-SECURITY-005": "owner-first",
    "NTFS-VAL-NAME-012": "runtime-casing",
    "NTFS-VAL-VOLUME-001": "label-low-bytes", "NTFS-VAL-VOLUME-003": "label-required", "NTFS-VAL-SECURITY-003": "sds-linear", "NTFS-VAL-SECURITY-004": "index-root-only",
    "NTFS-VAL-DATA-014": "size-past-volume-refused", "NTFS-VAL-LOG-004": "log-version-2-refused", "NTFS-VAL-LOG-002": REPLAY, "NTFS-VAL-LOG-006": REPLAY,
    "NTFS-VAL-WOF-001": "wof-ignored", "NTFS-VAL-WOF-002": "no-e8-translation", "NTFS-VAL-WOF-003": "wof-chunks-of-4096", "NTFS-VAL-WOF-004": "wof-raw-decompressed",
    "NTFS-VAL-WOF-005": "wof-table-32-bit", "NTFS-CHK-WOF-006": "wof-algorithm-unchecked", "NTFS-GRD-WOF-007": "wof-offsets-unchecked",
    "ntfs-val-lnx-compressed-runs NTFS-VAL-COMPRESS-003": "compressed-by-run",
    "ntfs-val-lnx-base NTFS-VAL-DATA-002": "short-run-fields", "ntfs-val-lnx-runs NTFS-VAL-DATA-002": "short-run-fields",
    "ntfs-val-srv-base NTFS-VAL-DATA-002": "short-run-fields unsigned-lcn-delta",
    # the break stops a careless reader too: the one with the mistake fails at the same object as the right one
    "ntfs-dmg-boot-007 NTFS-DMG-BOOT-007": BOTH + "without the check of sector 0 the sizes it gives still make no volume",
    "ntfs-dmg-index-013 NTFS-DMG-INDEX-013": BOTH + "the block's entries are zeros and no reader finds entries in them",
    "ntfs-grd-wof-007 NTFS-GRD-WOF-007": "judged: a limit of our reader: it raises on the cut block past the stream, and a reader that pads the missing bytes was not tried",
    "NTFS-VAL-VOLUME-002": "label-of-11", "NTFS-VAL-VOLUME-004": "dirty-refused flags-ignored", "NTFS-VAL-VOLUME-005": "only-31",
    "NTFS-GRD-BOOT-005": "sectors-of-512", "NTFS-GRD-BOOT-006": "mft-start-unbounded",
    "NTFS-DMG-BOOT-007": "boot-unchecked",
    "NTFS-VAL-EA-004": "ea-zero-as-own-length", "NTFS-VAL-REPARSE-010": "follows-junctions",
    "NTFS-DMG-INDEX-013": "index-fixup-unchecked",
    "NTFS-CHK-COMPRESS-011": "bit-0-only",
    "NTFS-DMG-MFT-008": "mirror-never", "NTFS-DMG-MFT-010": "bitmap-decides",
    "NTFS-GRD-NAME-018": "name-characters-unchecked",
    "NTFS-DMG-RECORD-010": "record-fixup-unchecked",
    "NTFS-CHK-BOOT-009": "oem-id-unchecked",
    "NTFS-DMG-BOOT-008": "end-as-zeros", "NTFS-DMG-RECORD-014": "zero-record-as-file",
    "NTFS-VAL-ATTR-009": "value-offset-below-length", "NTFS-VAL-BOOT-010": "negative-record-size-only", "NTFS-VAL-BOOT-011": "hidden-sectors-added",
    "NTFS-VAL-DATA-020": "allocated-as-size", "NTFS-VAL-DATA-021": "judged: our reader shows no allocated length",
    "NTFS-VAL-DATA-022": "judged: the boot file is a system file, which our reader does not show", "NTFS-VAL-DATA-025": "control-characters-cut",
    "NTFS-VAL-DATA-026": "minus-one-as-cluster", "NTFS-VAL-DATA-028": "stream-names-fold-ascii", "NTFS-VAL-INDEX-016": "block-in-one-piece",
    "NTFS-VAL-MFT-011": "journal-required", "NTFS-VAL-MFT-012": "nameless-listed", "NTFS-VAL-MFT-014": "below-24-is-system",
    "NTFS-VAL-NAME-019": "length-in-characters", "NTFS-VAL-NAME-021": "judged: our reader shows no short names", "NTFS-VAL-NAME-022": "names-normalized",
    "NTFS-VAL-RECORD-015": "root-of-sequence-1", "NTFS-VAL-RECORD-017": "records-of-1024", "NTFS-VAL-RECORD-018": "header-link-count",
    "NTFS-DMG-RECORD-023": "reference-sequence-unchecked",
    "NTFS-VAL-ATTRLIST-009": "highest-vcn-0-is-empty",
    "NTFS-VAL-ATTRLIST-010": "first-piece-only",
    "NTFS-VAL-ATTRLIST-011": "unit-ends-with-its-piece",
    "NTFS-VAL-ATTRLIST-012": "list-flags-refused",
    "NTFS-VAL-BOOT-012": "sectors-of-32-bits",
    "NTFS-VAL-COMPRESS-012": "zeros-behind-the-end",
    "NTFS-VAL-COMPRESS-013": "end-mark-required",
    "NTFS-VAL-DATA-023": "runs-counted-in-16-bits",
    "NTFS-VAL-DATA-024": "run-length-of-31-bits",
    "NTFS-VAL-DATA-027": "run-ends-below-the-last-cluster",
    "NTFS-VAL-EA-005": "judged: our reader shows the extended attributes as they are stored and makes no mode or device of them",
    "NTFS-VAL-EA-006": "ea-or-reparse",
    "NTFS-VAL-NAME-020": "paths-of-260",
    "NTFS-VAL-RECORD-016": "by-parent-reference",
    "NTFS-VAL-RECORD-019": "full-record-refused",
    "NTFS-VAL-RECORD-020": "record-form-by-version",
    "NTFS-VAL-REPARSE-011": "dots-in-target-refused",
    "NTFS-VAL-REPARSE-012": "kind-from-entry",
    "NTFS-VAL-REPARSE-013": "kind-from-entry",
    "NTFS-VAL-REPARSE-014": "unc-as-relative",
    "NTFS-VAL-SECURITY-009": "descriptor-of-16-kib",
    "NTFS-VAL-SECURITY-010": "null-list-as-empty",
    "NTFS-VAL-SECURITY-011": "descriptor-required",
    "NTFS-VAL-SECURITY-012": "security-id-of-16-bits",
    "NTFS-VAL-VOLUME-007": "label-attribute-required",
    "NTFS-DMG-ATTRLIST-013": "list-sequence-unchecked",
    "NTFS-DMG-RECORD-021": "free-records-checked",
    "NTFS-DMG-REPARSE-015": "file-error-ends-folder",
    "NTFS-VAL-LOG-009": REPLAY,
}


def of(slug, case):
    """The mistakes (or one "judged: ..." entry) for a case of an image."""
    said = OF.get(f"{slug} {case}", OF.get(case))
    if said is None:
        return []
    return [said] if said.startswith("judged") else said.split()
