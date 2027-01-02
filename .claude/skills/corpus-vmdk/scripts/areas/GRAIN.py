"""Area GRAIN: directories, tables, entries and grains."""
import struct, zlib
from designs import *
from diskread import Refused
D, T = "disk.vmdk", 64 * K

# ---- a directory entry that points out of the file
base("vmdk-grd-grain-010", ("create", "disk.vmdk", 64 * M, SPARSE, None), ("write", "disk.vmdk", [(0, 64 * K, "/image"), (32 * M, 64 * K, "/image")]))
def outside(files): i = files["disk.vmdk"]; return [f.put(i, "GD entry 1 of disk.vmdk", "grain table sector", f.gd_at(i, 1), f.u32(1048576))]
def outside_check(files): i = files["disk.vmdk"]; assert f.gd(i, 1) * 512 > i.length and f.gte(i, 0) == 128 and f.gte(i, 512, True) == 256
def both(): return Disk(64 * M).put(0, 64 * K).put(32 * M, 64 * K)
fix("vmdk-grd-grain-010", ["VMDK-GRD-GRAIN-010"], {"disk.vmdk": "image"}, both().err(32 * M, 32 * M), outside_check, {"VMDK-GRD-GRAIN-010": "lost_table_is_absent|lost_table_crashes"}, edit=outside, before=both(),
    lenient={32 * M: (32 * M, both())}, lenient_by={"VMDK-GRD-GRAIN-010": "redundant_directory"},
    say={"still_reads": "the first 32 MiB, with the content of grain 0", "lenient": "a reader may instead use the intact redundant table, which gives the content that was written at 32 MiB"})

# ---- wrong readers of this area
class Padded:
    """a file without an end: zeros behind its last byte"""
    length = 1 << 50
    def __init__(self, f): self.f = f
    def get(self, at, n): return self.f.get(at, n).ljust(n, b"\0")
class OneIsSector:
    def test(self, h): super().test(h); self.zero_entry = False
class OneIsAbsent:
    def entry(self, table, k): e = super().entry(table, k); return 0 if e == 1 else e
class AbsentTableIsSector:
    """follows an entry of 0 to sector 0, the header; -1 stands for that place"""
    def table(self, k): return super().table(k) or -1
    def entry(self, table, k): return super().entry(max(table, 0), k)
class Offset32:
    def stored(self, e, grain, o, k): return super().stored(e & 0x7FFFFF, grain, o, k)
class OneDirectorySector:
    def table(self, k): return super().table(k) if k < 128 else 0
class WholeGrainOnly:
    def inflate(self, e, grain):
        n = int.from_bytes(self.f.get(e * 512 + 8, 4), "little"); return super().inflate(e, grain) if len(zlib.decompress(self.f.get(e * 512 + 12, n))) == self.grain else None
class CopiesAgree:
    def __init__(self, f, sw, above):
        super().__init__(f, sw, above)
        for k in range(-(-self.capacity // self.span)):
            a, b = self.table(k), struct.unpack("<I", f.get(self.rgd * 512 + 4 * k, 4))[0] * 512
            if f.get(a, 4 * self.entries) != f.get(b, 4 * self.entries): raise Refused(f"the two copies of table {k} differ")
class ShortIsZero:
    def stored(self, *a): return [("zero", n) if kind == "error" else (kind, n) for kind, n in super().stored(*a)]
class WholeGrainRead:
    def stored(self, e, grain, o, k): return [("error", k)] if e * 512 + self.grain > self.f.length else super().stored(e, grain, o, k)
class LostDirectoryIsEmpty:
    def __init__(self, f, sw, above): super().__init__(Padded(f), sw, above)
class LostDirectoryIsError:
    def __init__(self, f, sw, above): self.end = f.length; super().__init__(Padded(f), sw, above)
    def table(self, k): return None if self.gd + 4 * k + 4 > self.end else super().table(k)
for name, mixin in (("grain_one_is_sector", OneIsSector), ("grain_one_is_absent", OneIsAbsent), ("grain_absent_table_is_sector_0", AbsentTableIsSector), ("grain_offset_32_bits", Offset32), ("grain_one_directory_sector", OneDirectorySector),
                    ("grain_whole_inflate_only", WholeGrainOnly), ("grain_copies_must_agree", CopiesAgree), ("grain_short_read_is_zero", ShortIsZero), ("grain_reads_whole_grains", WholeGrainRead), ("grain_lost_directory_is_empty", LostDirectoryIsEmpty),
                    ("grain_lost_directory_is_error", LostDirectoryIsError)): reader_mistake(name, Sparse=mixin)

# ---- version 2: entries of 1, one never written and one with its old data still in the file
ZEROED = SPARSE + ",zeroed_grain=on"
def version_2(i): assert f.field(i, "version") == 2 and f.field(i, "flags") & 4 and f.field(i, "descriptorOffset") == 1
base("vmdk-val-zeroed-grain", ("create", D, 64 * M, ZEROED, None), ("write", D, [(T, T, "/image"), (2 * T, T, "/old")]), ("zero", D, [(0, T), (2 * T, T)]))
def zeroed(files): i = files[D]; version_2(i); assert all([f.gte(i, g, r) for g in range(4)] == [1, 128, 1, 0] for r in (False, True)) and i.get(256 * 512, 512).strip(b"\0")
fix("vmdk-val-zeroed-grain", ["VMDK-VAL-GRAIN-003"], {D: "image"}, Disk(64 * M).put(T, T), zeroed, {"VMDK-VAL-GRAIN-003": "grain_one_is_sector"})

# ---- the same in a child, over data of the parent
base("vmdk-val-zeroed-grain-child", ("create", "base.vmdk", 64 * M, SPARSE, None), ("write", "base.vmdk", [(0, 2 * T, "/parent")]), ("create", "child.vmdk", 64 * M, ZEROED, "base.vmdk"), ("zero", "child.vmdk", [(T, T)]), ("write", "child.vmdk", [(2 * T, T, "/image")]))
def zeroed_child(files): i, p = files["child.vmdk"], files["base.vmdk"]; version_2(i); assert all([f.gte(i, g, r) for g in range(4)] == [0, 1, 128, 0] for r in (False, True)) and f.gte(p, 0) and f.gte(p, 1) and f.key(i, "parentCID") == f.key(p, "CID")
fix("vmdk-val-zeroed-grain-child", ["VMDK-VAL-GRAIN-004"], {"child.vmdk": "image", "base.vmdk": "parent"}, Disk(64 * M).put(0, T, "/parent").put(2 * T, T), zeroed_child, {"VMDK-VAL-GRAIN-004": "grain_one_is_absent"})

# ---- a stream without its second table
base("vmdk-val-absent-table", ("vmdk-convert", D, 64 * M, [], [(0, T, "/image")]))
def no_table(files): i = files[D]; assert not any(i.get(f.gd(i, 1) * 512, 2048)); return [f.put(i, f"GD entry 1 of {D}", "grain table sector", f.gd_at(i, 1), f.u32(0))]
def no_table_check(files): i = files[D]; assert f.key(i, "createType") == "streamOptimized" and f.gd(i, 1) == 0 and f.gte(i, 0) and f.marker(i, f.gte(i, 0))[0] == 0
def first(): return Disk(64 * M).put(0, T)
fix("vmdk-val-absent-table", ["VMDK-VAL-GRAIN-005"], {D: "image"}, first(), no_table_check, {"VMDK-VAL-GRAIN-005": "grain_absent_table_is_sector_0"}, edit=no_table, before=first())

# ---- grains at 4 GiB of the file; cut to 32 bits the offsets lead to the header and to grain 0
base("vmdk-val-high-grain", ("create", D, 64 * M, SPARSE, None), ("write", D, [(0, T, "/image")]), ("extend", D, 4 * G), ("write", D, [(T, 2 * T, "/image")]))
def high(files): i = files[D]; assert [f.gte(i, g) for g in range(4)] == [128, 8388608, 8388736, 0] and i.length == 4 * G + 2 * T
fix("vmdk-val-high-grain", ["VMDK-VAL-GRAIN-007"], {D: "image"}, Disk(64 * M).put(0, 3 * T), high, {"VMDK-VAL-GRAIN-007": "grain_offset_32_bits"})

# ---- a directory of two sectors
base("vmdk-val-large-directory", ("create", D, 8 * G, SPARSE, None), ("write", D, [(0, T, "/image"), (4 * G, T, "/image")]))
def large(files): i = files[D]; assert f.field(i, "capacity") == 8 * G // 512 and f.gd(i, 127) and f.gd(i, 128) and f.gd(i, 255) and f.gte(i, 0) == 2176 and f.gte(i, 65536) == 2304
fix("vmdk-val-large-directory", ["VMDK-VAL-GRAIN-013"], {D: "image"}, Disk(8 * G).put(0, T).put(4 * G, T), large, {"VMDK-VAL-GRAIN-013": "grain_one_directory_sector"})

# ---- a stream whose capacity ends 4 KiB into its last grain
base("vmdk-val-short-last-grain", ("vmdk-convert", D, M + 4 * K, [], [(0, T, "/image"), (M, 4 * K, "/image")]))
def short_last(files): i = files[D]; assert f.field(i, "capacity") == 2056 and len(zlib.decompress(f.packed(i, 0))) == T and len(zlib.decompress(f.packed(i, 16))) == 4 * K and f.marker(i, f.gte(i, 16))[0] == 2048
fix("vmdk-val-short-last-grain", ["VMDK-VAL-GRAIN-012"], {D: "image"}, Disk(M + 4 * K).put(0, T).put(M, 4 * K), short_last, {"VMDK-VAL-GRAIN-012": "grain_whole_inflate_only"})

# ---- a stop between the table and its copy
base("vmdk-dmg-grain-008", ("create", D, 64 * M, SPARSE, None), ("write", D, [(0, T, "/image"), (T, T, "/image")]))
def behind(files): i = files[D]; return [f.put(i, f"redundant grain table 0 of {D}", "entry 1", f.gte_at(i, 1, True), f.u32(0), was=f.u32(256))]
def behind_check(files): i = files[D]; assert [f.gte(i, g) for g in (0, 1)] == [128, 256] and [f.gte(i, g, True) for g in (0, 1)] == [128, 0] and i.length == 196608
def two(): return Disk(64 * M).put(0, 2 * T)
fix("vmdk-dmg-grain-008", ["VMDK-DMG-GRAIN-008"], {D: "image"}, two(), behind_check, {"VMDK-DMG-GRAIN-008": "redundant_directory|grain_copies_must_agree"}, edit=behind, before=two())

# ---- a copy that ended in the second of four grains
base("vmdk-dmg-grain-009", ("create", D, 64 * M, SPARSE, None), ("write", D, [(g * T, T, "/image") for g in range(4)]))
def cut_grains(files): return [f.cut(files[D], D, 163840)]
def cut_grains_check(files): i = files[D]; assert [f.gte(i, g) for g in range(5)] == [128, 256, 384, 512, 0] and i.length == 320 * 512
def four(): return Disk(64 * M).put(0, 4 * T)
fix("vmdk-dmg-grain-009", ["VMDK-DMG-GRAIN-009"], {D: "image"}, four().err(96 * K, 160 * K), cut_grains_check, {"VMDK-DMG-GRAIN-009": "grain_short_read_is_zero"}, edit=cut_grains, before=four(),
    lenient={T: (32 * K, four().err(T, 32 * K))}, lenient_by={"VMDK-DMG-GRAIN-009": "grain_reads_whole_grains"},
    say={"still_reads": "grain 0 with its content, and zeros for every grain that is not allocated", "lenient": "a reader that reads in whole grains may also fail the range from 64 KiB to 96 KiB; if it returns those bytes they are the content that was written"})

# ---- a copy that ended in the redundant tables, before the directory
base("vmdk-dmg-grain-011", ("create", D, 64 * M, SPARSE, None), ("write", D, [(0, T, "/image")]))
def cut_tables(files): return [f.cut(files[D], D, 12288)]
def cut_tables_check(files): i = files[D]; assert f.gd(i, 0, True) * 512 < i.length == 12288 < f.field(i, "gdOffset") * 512 and f.field(i, "overHead") == 128
fix("vmdk-dmg-grain-011", ["VMDK-DMG-GRAIN-011"], {D: "image"}, Disk(64 * M).err(0, 64 * M), cut_tables_check, {"VMDK-DMG-GRAIN-011": "grain_lost_directory_is_empty"}, edit=cut_tables, before=first(),
    refuses=True, lenient_by={"VMDK-DMG-GRAIN-011": "grain_lost_directory_is_error"})
