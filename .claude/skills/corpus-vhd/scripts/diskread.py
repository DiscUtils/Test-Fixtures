"""A reader of VHD and VHDX disks with switchable mistakes, for mistakes.py: written from vhd-spec 1.0 and MS-VHDX, apart from forms.py and designs.py, which make the images.
open_disk(files, place, switches) -> a disk with size, sector and read(at, n): segments ("zero", n), ("data", bytes) or ("error", n). It raises Refused for a disk
that it does not take; every other exception is a crash, Endless a loop."""
import functools, ntpath, struct, urllib.parse, uuid
K, M = 1 << 10, 1 << 20


class Refused(Exception): pass
class Endless(Exception): pass


def crc_table():
    out = []
    for n in range(256):
        for _ in range(8): n = n >> 1 ^ 0x82F63B78 if n & 1 else n >> 1
        out.append(n)
    return out
CRC = crc_table()
@functools.lru_cache(4096)
def crc32c(b):
    c = 0xFFFFFFFF
    for v in b: c = CRC[(c ^ v) & 255] ^ c >> 8
    return c ^ 0xFFFFFFFF
def without(b, at, n=4): return b[:at] + bytes(n) + b[at + n:]
def crc_right(b): return struct.unpack_from("<I", b, 4)[0] == crc32c(without(b, 4))
def sum_right(b, at): return struct.unpack_from(">I", b, at)[0] == ~sum(without(b, at)) & 0xFFFFFFFF


def file_at(files, folder, path):
    """the place of a file named by a relative Windows path, or None"""
    p = ntpath.normpath(ntpath.join(folder.replace("/", "\\"), path)).replace("\\", "/")
    return p if p in files else None


class Disk:
    parent = None
    def __init__(self, files, place, sw, depth=0):
        if depth > 50: raise Endless("opens parents without end")
        self.files, self.place, self.sw, self.depth, self.f = files, place, sw, depth, files[place]; self.folder = place.rpartition("/")[0]
    def has(self, *names): return any(n in self.sw for n in names)
    def path(self, p): return ntpath.basename(p) if self.has("file_name_only") else ntpath.splitdrive(p)[1].lstrip("\\") if self.has("joins_full_path") else p
    def file(self, at, n):
        """bytes of the file; behind its end nothing, which is an error"""
        if at < 0: raise IndexError("a negative file offset")
        limit = self.f.length - (512 if self.has("minus_footer") else 0); got = self.f.get(at, max(0, min(n, limit - at))); out = [("data", got)] if got else []
        if len(got) < n: out.append(("zero" if self.has("short_is_zeros") else "error", n - len(got)))
        return out
    def up(self, at, n, whole=False):
        """what the parent holds; zeros behind its end"""
        if self.has("one_level") and self.depth: return [("zero", n)]
        p = self.parent
        if self.has("child_block_in_parent") and at // self.block != at // p.block: at = at // self.block * p.block + at % self.block
        k = max(0, min(n, p.size - at)); return (p.read(at, k) if k else []) + ([("error" if whole else "zero", n - k)] if n > k else [])
    def read(self, at, n):
        out = []
        while n:
            k = min(n, self.block - at % self.block) if self.block else n; k, part = self.piece(at // self.block if self.block else 0, at % self.block if self.block else at, k, n); out += part; at += k; n -= k
        return out
    def bits(self, raw, first, count, low):
        """[set, how many sectors] runs of a bitmap"""
        runs = []
        for s in range(first, first + count):
            b = s // 8 < len(raw) and raw[s // 8] >> (s % 8 if low else 7 - s % 8) & 1
            if runs and runs[-1][0] == b: runs[-1][1] += 1
            else: runs.append([b, 1])
        return runs


class Vhd(Disk):
    sector = 512
    def __init__(self, files, place, sw, depth=0, seen=(), want=None):
        super().__init__(files, place, sw, depth); f = self.f
        if place in seen and not self.has("no_loop_check"): raise Refused("the disk is its own parent")
        if self.has("vhdx_first") and f.get(0, 8) == b"vhdxfile": self.other = Vhdx(files, place, sw)
        if self.has("needs_dynamic") and depth and f.get(0, 8) != b"conectix": raise Refused("no dynamic parent")
        if f.length < 512 and not self.has("no_length_check"): raise Refused("too short for a footer")
        self.pieces(); f = self.f
        if f.length < 512: raise IndexError("a negative file offset")
        end, copy = f.get(f.length - 512, 512), f.get(0, 512)
        self.block = 0
        good = lambda b: len(b) == 512 and (b[:8] == b"conectix" or self.has("no_cookie")) and (sum_right(b, 64) or self.has("no_checksum"))
        if self.has("raw_without_cookie") and copy[:8] != b"conectix": self.kind, self.size = 2, f.length; return
        order = [copy, end] if self.has("copy_first") else [end] if self.has("end_only") else [copy] if self.has("copy_only") else [end, copy]
        x = next((b for b in order if good(b) and (b is end or struct.unpack_from(">I", b, 60)[0] in (3, 4) or self.has("copy_first"))), None)
        if x is None: raise Refused("no footer")
        self.kind = struct.unpack_from(">I", x, 60)[0]; self.id = x[68:84]; original, self.size = struct.unpack_from(">QQ", x, 40); at = struct.unpack_from(">Q", x, 16)[0]
        if want is not None and self.id != want and not self.has("no_id_check"): raise Refused("another disk than the parent")
        if self.has("original_size"): self.size = original
        if self.has("size_32"): self.size &= 0xFFFFFFFF
        if self.has("size_from_chs"): c, h, s = struct.unpack_from(">HBB", x, 56); self.size = min(self.size, c * h * s * 512)
        if self.kind not in (2, 3, 4):
            if not self.has("any_type"): raise Refused("an unknown disk type")
            self.kind = 3
        if self.size % 512: raise Refused("the size is no number of sectors")
        if self.kind == 2: return
        h = f.get(at, 1024)
        if h[:8] != b"cxsparse" or not (sum_right(h, 36) or self.has("no_checksum")): raise Refused("no dynamic header")
        if struct.unpack_from(">I", h, 24)[0] != 0x10000 and not self.has("no_version"): raise Refused("an unknown header version")
        self.table = struct.unpack_from(">Q", h, 16)[0]; count, self.block = struct.unpack_from(">II", h, 28)
        if self.has("table_at_1536"): self.table = 1536
        if self.has("block_2m"): self.block = 2 * M
        if not self.block or self.block % 4096: raise Refused("a block size of no use")
        self.bitmap = (self.block // 4096 + 511) // 512 * 512; self.meta = self.table + count * 4
        if self.has("bitmap_128"): self.bitmap = self.block // 4096
        need = self.size // self.block if self.has("blocks_down") else -(-self.size // self.block); self.need = need
        if count < need or self.has("exact_count") and count != need: raise Refused("the table has another number of entries")
        batmap = (self.meta + 511) // 512 * 512; b = f.get(batmap, 512)
        if self.has("batmap_checksum") and b[:8] == b"tdbatmap":
            where, n = struct.unpack_from(">QI", b, 8)
            if struct.unpack_from(">I", b, 24)[0] != ~sum(f.get(where, n * 512)) & 0xFFFFFFFF: raise Refused("the batmap's checksum is wrong")
        if self.kind == 4: self.parent = self.find(h, at, (*seen, place))
    def pieces(self):
        """joins the later pieces of a split disk"""
        stem = self.place[:-4]; names = [f"{stem}.v{k:02d}" for k in range(1, 100)]; there = [n for n in names if n in self.files]
        if not there or self.has("first_piece"): return
        full = [n in self.files for n in names[:int(there[-1][-2:])]]
        if not all(full) and not self.has("skip_missing", "zero_missing"): raise Refused("a piece is missing")
        f = self.f.copy()
        for n in names[:len(full)]:
            if n in self.files: f.put(f.length, self.files[n].get(0, self.files[n].length))
            elif self.has("zero_missing"): f.length += self.f.length
        self.f = f
    def find(self, h, head, seen):
        """the parent, by the locators and then by the name in the header"""
        if self.has("zero_for_parent"): return None
        want = h[40:56]; found = []
        for k in range(8):
            code, space, n, _, at = struct.unpack_from(">4sIIIQ", h, 576 + 24 * k)
            if code == bytes(4):
                if self.has("stop_at_empty"): break
                continue
            if self.has("space_in_sectors") and at + space * 512 > self.f.length: raise Refused("a locator behind the end of the file")
            text = self.f.get(at, n)
            if self.has("locator_big_endian") and code[:2] == b"W2": text = text.decode("utf-16-be", "replace")
            elif code in (b"W2ru", b"W2ku") or self.has("first_locator") or code != b"MacX" and self.has("unknown_is_path"): text = text.decode("utf-16-le", "replace")
            elif code == b"MacX":
                text = urllib.parse.unquote(text.decode("utf-8", "replace").removeprefix("file://")).replace("/", "\\")
                if not self.has("in_order"): found.append((3, text)); continue
            else:
                if self.has("unknown_refused"): raise Refused("an unknown platform code")
                continue
            if not self.has("keep_zero"): text = text.rstrip("\0")
            if self.has("first_locator"): found = [(0, text)]; break
            found.append((0 if self.has("in_order", "unknown_is_path") else 1 if code == b"W2ru" else 2, text))
        if self.has("absolute_only"): found = [x for x in found if x[0] == 2]
        if self.has("relative_only"): found = [x for x in found if x[0] == 1]
        name = h[64:576].decode("utf-16-le" if self.has("name_little_endian") else "utf-16-be", "replace").split("\0")[0]
        if not self.has("no_name", "absolute_only", "first_locator", "unknown_is_path"): found.append((4, ntpath.basename(name)))
        for _, path in sorted(found, key=lambda x: x[0]):
            p = file_at(self.files, self.folder, self.path(path))
            if p is None: continue
            try: return Vhd(self.files, p, self.sw, self.depth + 1, seen, want)
            except Refused as e:
                if "own parent" in str(e) or self.has("needs_dynamic"): raise
        raise Refused("no parent")
    def piece(self, k, at, n, all_):
        if self.kind == 2: return n, self.fixed(at, n)
        where = self.table + 4 * k
        if self.has("blocks_down") and k >= self.need: return n, [("error", n)]
        if where + 4 > self.f.length: return n, [("zero" if self.has("lost_is_unused") else "error", n)]
        raw = self.f.get(where, 4); e = int.from_bytes(raw, "little" if self.has("little_endian") else "big")
        if e == 0xFFFFFFFF and not self.has("unused_is_number"): return n, [("zero", n)] if self.parent is None else self.up(k * self.block + at, n)
        if self.has("packed"): e = (self.meta + 511) // 512 + k * (self.bitmap + self.block) // 512
        start = e * (1 if self.has("entry_is_byte") else 512)
        if self.has("entry_32"): start &= 0xFFFFFFFF
        end = e + (self.bitmap + self.block) // 512
        if self.has("bound_32"): end &= 0xFFFFFFFF
        if start < self.meta and not self.has("no_lower_bound") or not (self.has("bound_32") and end * 512 <= self.f.length) and start >= self.f.length:
            return n, [("error", n)]
        data = start + (0 if self.has("entry_is_data") else self.bitmap); bits = self.f.get(start, self.bitmap)
        if self.has("padded_count"):        # the run of set bits, not held by the block's end
            run = next((s for s in range(at // 512, len(bits) * 8) if not bits[s // 8] >> (7 - s % 8) & 1), len(bits) * 8) - at // 512; n = max(n, min(all_, run * 512))
        if self.parent is None or self.has("child_whole"): return n, self.file(data + at, n)
        out = []
        for own, count in self.bits(bits, at // 512, n // 512, self.has("low_bit_first")): out += self.file(data + at, count * 512) if own else self.up(k * self.block + at, count * 512); at += count * 512
        return n, out
    def fixed(self, at, n):
        k = max(0, min(n, self.f.length - 512 - at)) if not self.has("raw_without_cookie") else n
        return (self.file(at, k) if k else []) + ([("error", n - k)] if n > k else [])
    def read(self, at, n):
        if self.has("offset_32"): at &= 0xFFFFFFFF
        return super().read(at, n)


BAT, META = uuid.UUID("2DC27766-F623-4200-9D64-115E9BFD4A08"), uuid.UUID("8B7CA206-4790-4B9A-B8FE-575F050F886E")
PARAMS, SIZE, PAGE83, LOGICAL, PHYSICAL, LOCATOR = (uuid.UUID(x) for x in ("CAA16737-FA36-4D43-B3B6-33F0AA44E76B", "2FA54224-CD1B-4876-B211-5DBED83BF4B8", "BECA12AB-B2E6-4523-93EF-C309E000C746",
    "8141BF1D-A96F-4709-BA47-F233A8FAAB5F", "CDA348C7-445D-4471-9CC9-E9885251C556", "A8D35F2D-B30B-454D-ABF7-D3D84834AB0C"))
FLAGS = {PARAMS: 4, SIZE: 6, PAGE83: 6, LOGICAL: 6, PHYSICAL: 6, LOCATOR: 4}
TYPE = uuid.UUID("B04AEFB7-D19E-4A81-B789-25B8E9445913")
guid = lambda b, at=0: uuid.UUID(bytes_le=b[at:at + 16])
le = lambda b, at, n: int.from_bytes(b[at:at + n], "little")


class Vhdx(Disk):
    def __init__(self, files, place, sw, depth=0, seen=(), want=None):
        super().__init__(files, place, sw, depth); f = self.f
        if place in seen: raise Refused("the disk is its own parent")
        if self.has("vhd_footer_first") and f.get(f.length - 512, 8) == b"conectix": self.vhd = Vhd(files, place, sw); self.size, self.sector, self.block, self.piece = self.vhd.size, 512, 0, self.vhd.piece; return
        if f.get(0, 8) != b"vhdxfile" and not self.has("no_signature"): raise Refused("no VHDX")
        h = self.header(); self.write_guid, self.data_guid = guid(h, 16), guid(h, 32)
        if want and not self.has("no_linkage_check") and not self.linked(want): raise Refused("the parent has changed")
        if self.has("metadata_before_log"): early = self.regions(), self.metadata(self.regions()[META]) and self.items
        self.log(h); regions = self.regions(); self.metadata(regions[META])
        if self.has("metadata_before_log"): self.items = early[1]; self.values(self.items)
        self.table, room = regions[BAT]; self.chunk = (1 << 23) * (512 if self.has("ratio_512") else self.sector) // self.block if self.block else 1
        count = self.size // self.block if self.has("blocks_down") else -(-self.size // self.block) if self.block else 0; self.count = count
        self.parent = self.find((*seen, place)) if self.child else None
        entries = -(-count // self.chunk) * (self.chunk + 1) if self.child else count + (count // self.chunk if self.has("bitmap_for_every_chunk") else max(0, count - 1) // self.chunk)
        if entries * 8 > room: raise Refused("the table is larger than its region")
        if self.table + entries * 8 > f.length and self.table >= f.length and not self.has("lost_is_unused"): raise Refused("the table is behind the end of the file")
        if self.has("check_every_entry", "bitmap_in_dynamic", "known_states"):
            for k in range(min(room, M) // 8 if self.has("check_every_entry") else min(entries + self.chunk + 1, room // 8)):
                e = self.entry(k); state = e & 7; bitmap = k % (self.chunk + 1) == self.chunk
                if self.has("check_every_entry") and state in (6, 7) and (e >> 20 << 20) + self.block > self.f.length: raise Refused("an entry behind the end of the file")
                if self.has("bitmap_in_dynamic") and bitmap and state and not self.child: raise Refused("a bitmap in a disk without a parent")
                if self.has("known_states") and state not in (0, 6): raise Refused("an unknown block state")
        if self.has("size_from_parent") and self.parent: self.size = self.parent.size
    def header(self):
        good = []
        for k, at in enumerate((64 * K, 128 * K)):
            h = self.f.get(at, 4096)
            if len(h) < 4096 and self.has("short_read_crashes"): raise IndexError("fields behind the end of what was read")
            right = h[:4] == b"head" and (crc_right(h) or self.has("no_header_crc"))
            if right and le(h, 66, 2) != 1 and not self.has("no_version"): raise Refused("an unknown version")
            if right: good.append((le(h, 8, 8), k, h))
            elif self.has("both_headers"): raise Refused("a header is damaged")
        if not good: raise Refused("no header")
        key = lambda x: x[0] - (1 << 64) * (x[0] >> 63) if self.has("signed_sequence") else x[0] & 0xFFFFFFFF if self.has("sequence_32") else x[1] if self.has("last_header") else -x[1] if self.has("first_header") else -x[0] if self.has("older_header") else x[0]
        if self.has("needs_larger") and len(good) == 2 and good[0][0] == good[1][0]: raise Refused("no current header")
        return max(good, key=key)[2]
    def regions(self):
        for at in (192 * K, 256 * K):
            t = self.f.get(at, 64 * K)
            if t[:4] == b"regi" and (crc_right(t) or self.has("no_region_crc")): break
            if self.has("first_table"): raise Refused("the region table is damaged")
        else: raise Refused("no region table")
        out = {}
        for k in range(le(t, 8, 4)):
            e = t[16 + 32 * k:48 + 32 * k]; g = guid(e); need = le(e, 28, 4) & 1
            if self.has("regions_by_place"): g = [BAT, META][k]
            if g in (BAT, META):
                if self.has("needs_required") and not need: raise Refused("a known region without the flag")
                out[g] = le(e, 16, 8), le(e, 24, 4)
            elif self.has("unknown_region_refused") or need and not self.has("unknown_region_taken"): raise Refused("an unknown region")
        if self.has("fixed_regions"): out = {META: (2 * M, M), BAT: (3 * M, M)}
        if len(out) < 2 or out[META][0] + 64 * K > self.f.length: raise Refused("a region is missing")
        return out
    def metadata(self, region):
        m = region[0]; t = self.f.get(m, 64 * K); self.meta = m; items = {}; order = [PARAMS, SIZE, PAGE83, LOGICAL, PHYSICAL, LOCATOR]
        if t[:8] != b"metadata" and not self.has("no_metadata_signature"): raise Refused("no metadata table")
        for k in range(2047 if self.has("scan_to_empty") else le(t, 10, 2)):
            e = t[32 + 32 * k:64 + 32 * k]; g = guid(e); off, n, flags = struct.unpack_from("<III", e, 16)
            if self.has("scan_to_empty") and g.int == 0: break
            if self.has("items_by_place"): g = order[k]
            if self.has("offset_minimum") and off < 64 * K: raise Refused("an item in the table")
            if flags & 1 and not self.has("guid_alone") or g not in FLAGS:
                if self.has("unknown_item_refused") or flags & 4 and not self.has("unknown_item_taken"): raise Refused("an unknown item")
                continue
            if self.has("exact_flags") and flags != FLAGS[g]: raise Refused("other flags than the text gives")
            if g not in items or self.has("scan_to_empty"): items[g] = self.f.get(m + off, n)
        if self.has("every_item") and len(items) < 5 or not self.has("no_metadata_signature") and any(g not in items for g in (PARAMS, SIZE, LOGICAL)): raise Refused("an item is missing")
        self.items = items; self.values(items); return True
    def values(self, items):
        p = items.get(PARAMS, bytes(8)); self.block, flags = le(p, 0, 4), le(p, 4, 4); self.size = le(items.get(SIZE, b""), 0, 8); self.sector = le(items.get(PHYSICAL if self.has("physical_is_logical") else LOGICAL, b""), 0, 4)
        self.child = bool(flags & 2) or self.has("locator_means_parent") and LOCATOR in items
        if self.has("size_32"): self.size &= 0xFFFFFFFF
        if self.has("sector_512"): self.sector = 512
        if self.has("block_32m"): self.block = 32 * M
        if not self.has("no_value_check", "no_metadata_signature"):
            if self.block & self.block - 1 or not M <= self.block <= 256 * M or self.sector not in (512, 4096) or not self.size or self.size % self.sector: raise Refused("a value of no use")
    # ---- the log
    def log(self, h):
        g = guid(h, 48); version, _, room, base = struct.unpack_from("<HHIQ", h, 64)
        if self.has("log_at_1m"): base = M
        if self.has("ignore_log") or self.depth and self.has("child_log_only"): return
        if version and (g.int and not self.has("no_log_version") or self.has("log_version_always")): raise Refused("an unknown log version")
        if g.int == 0 and not self.has("replay_anything"): return
        es = {}
        for at in range(0, room, 4096):
            e = self.log_entry(base, room, at)
            if e and (e["guid"] == g or self.has("no_guid_compare", "replay_anything")): es[at] = e
        if self.has("drop_torn_sequence") and any(h[:4] == b"loge" and guid(h, 32) == g and at not in es for at in range(0, room, 4096) for h in [self.f.get(base + at, 64)]): return
        runs = []
        for at, e in es.items():
            run = [es.get(e["tail"])]
            while run[-1] and run[-1]["at"] != at and len(run) < 4096:
                n = es.get((run[-1]["at"] + run[-1]["length"]) % room); run.append(n if n and n["sequence"] == run[-1]["sequence"] + 1 else None)
            if run[-1]: runs.append(run)
        if not runs:
            if self.has("no_sequence_is_empty"): return
            raise Refused("the log has no valid sequence")
        run = runs[0] if self.has("first_sequence") else max(runs, key=lambda r: r[-1]["sequence"]); head = run[-1]
        if self.has("ignore_tail"): run = sorted((e for e in es.values()), key=lambda e: e["sequence"])
        if self.has("newest_entry"): run = [head]
        if self.has("newest_first"): run = run[::-1]
        if self.has("any_sequence"):
            n = es.get((head["at"] + head["length"]) % room); run = run + [n] if n else run
        if head["flushed"] > self.f.length and not self.has("no_flushed_check"): raise Refused("the file is shorter than its log says")
        f = self.f = self.f.copy(); end = f.length
        for e in run:
            for at, what in e["updates"]: f.fill(at, what) if isinstance(what, int) else f.put(at, what)
        if not self.has("no_growth"): f.length = max(f.length, head["last"])
        else: f.length = end
    def log_entry(self, base, room, at):
        ring = lambda at, n: b"".join(self.f.get(base + ((at + o) % room if not self.has("linear_entry") else at + o), 4096) for o in range(0, n, 4096))
        h = self.f.get(base + at, 64)
        if h[:4] != b"loge": return None
        n, tail, seq, count, _, g, flushed, last = struct.unpack_from("<IIQII16sQQ", h, 8)
        if not n or n % 4096 or n > room or self.has("empty_entry_ends") and not count: return None
        raw = ring(at, n)
        if len(raw) != n or not crc_right(raw) and not self.has("no_log_crc"): return None
        if self.has("flushed_of_each") and flushed > self.f.length: return None
        out = []; d = (64 + 32 * count + 4095) // 4096 * 4096
        if self.has("one_descriptor_sector"): d = 4096
        for k in range(count):
            x = raw[64 + 32 * k:96 + 32 * k]; where = le(x, 16, 8)
            if x[:4] == b"zero":
                out.append((where, le(x, 8, 8)))
                if self.has("data_per_descriptor"): d += 4096
            elif x[:4] == b"desc" or self.has("any_descriptor"):
                s = raw[d:d + 4096].ljust(4096, b"\0"); d += 4096
                if s[:4] != b"data" and not self.has("any_data", "one_descriptor_sector", "data_per_descriptor", "no_log_crc"): return None
                out.append((where, s if self.has("sector_as_stored") else x[8:16] + s[8:4092] + x[4:8]))
            else: return None
        return {"at": at, "length": n, "tail": tail, "sequence": seq, "guid": uuid.UUID(bytes_le=g), "flushed": flushed, "last": last, "updates": out}
    # ---- the chain
    def linked(self, want):
        mine = self.write_guid if self.has("file_write_guid") else self.data_guid
        if self.has("linkage_as_text"): return want[0] == "{" + str(mine) + "}"
        def same(w):
            try: return uuid.UUID(w) == mine
            except ValueError: return False
        return any(same(w) for w in want)
    def find(self, seen):
        v = self.items.get(LOCATOR, b"")
        if len(v) < 20 or guid(v) != TYPE and not self.has("any_locator_type"): raise Refused("a locator of an unknown type")
        text = lambda b: "".join(chr(b[k]) for k in range(0, len(b), 2)) if self.has("narrow_names") else b.decode("utf-16-le", "replace"); pairs = {}; at = 20 + 12 * le(v, 18, 2)
        for k in range(le(v, 18, 2)):
            a, b, kn, vn = struct.unpack_from("<IIHH", v, 20 + 12 * k)
            if self.has("strings_in_turn"): a, b = at, at + kn; at = b + vn
            if self.has("length_in_characters"): vn *= 2
            key = text(v[a:a + kn])
            if key not in pairs or self.has("last_key"): pairs[key] = text(v[b:b + vn])
        want = [pairs[k] for k in ("parent_linkage", "parent_linkage2") if k in pairs]
        for key in ("relative_path", "volume_path", "absolute_win32_path"):
            path = pairs.get(key)
            if path is None: continue
            if self.has("relative_only") and key != "relative_path": continue
            p = file_at(self.files, self.folder, self.path(path))
            if p: return Vhdx(self.files, p, self.sw, self.depth + 1, seen, want)
        raise Refused("no parent")
    # ---- blocks
    def entry(self, k):
        b = self.f.get(self.table + 8 * k, 8); return le(b, 0, 8)
    def piece(self, k, at, n, _):
        if self.has("blocks_down") and k >= self.count: return n, [("error", n)]
        e = self.entry(k if self.has("entry_n") else k + k // self.chunk); state = e & 7; start = e >> 20 << 20; here = k * self.block + at
        if self.has("offset_32"): start &= 0xFFFFFFFF
        if self.has("packed") and state == 6: start = 4 * M + k * self.block
        if state in (4, 5): return n, [("zero" if self.has("reserved_is_zero") else "error", n)]
        if state == 1 and self.has("undefined_to_parent") and self.parent: return n, self.up(here, n, True)
        if state == 2 and self.has("zero_to_parent") and self.parent: return n, self.up(here, n)
        if state == 0 and self.parent and not self.has("absent_is_zero"): return n, self.up(here, n)
        if state in (0, 1, 2, 3): return n, [("zero", n)]
        if state == 6 and not (self.has("bitmap_for_whole") and self.parent) or state == 7 and self.has("partial_is_whole"): return n, self.file(start + at, n)
        if self.parent is None: return n, [("error", n)]
        chunk = self.count + self.count // self.chunk if self.has("bitmap_behind_last") else (k // self.chunk + 1) * (self.chunk + 1) - 1; b = self.entry(chunk)
        if b & 7 != 6 and not self.has("bitmap_unchecked", "bitmap_behind_last"): return n, [("error", n)]
        s = 512 if self.has("bit_per_512") else self.sector; per = self.block // s // 8
        raw = self.f.get((b >> 20 << 20) + (0 if self.has("first_block_bits") else k % self.chunk * per), per); runs = self.bits(raw, at // s, n // s, not self.has("high_bit_first"))
        if self.has("few_runs") and len(self.bits(raw, 0, per * 8, True)) > 16384: return n, [("error", n)]
        out = []
        for own, count in runs: out += self.file(start + at, count * s) if own else self.up(k * self.block + at, count * s); at += count * s
        return n, out


def open_disk(files, place, switches=()):
    d = (Vhdx if place.endswith(".vhdx") else Vhd)(files, place, frozenset(switches)); return d
