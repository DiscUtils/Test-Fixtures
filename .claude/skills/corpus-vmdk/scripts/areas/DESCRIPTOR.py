"""Area DESCRIPTOR: the descriptor's text, embedded or a file of its own. Its designs, mistakes and own wrong readers; see designs.py and "Bulk, one area unit" in SKILL.md."""
import posixpath, re
from designs import *
from diskread import Refused, SECTOR
D, T = "disk.vmdk", 64 * K
PLAIN = [(0, T, "/image"), (M, T, "/image")]
def plain(): return Disk(64 * M).put(0, T).put(M, T)
def one(slug, options=SPARSE): base(slug, ("create", D, 64 * M, options, None), ("write", D, PLAIN))
COMMENT = "# The Disk Data Base"

# ---- wrong readers, and the two that read on
class AnyVersion:
    def test(self): self.keys["version"] = "1"; super().test()
class AnyType:
    def test(self): known = self.keys.get("createtype", "").lower() in diskread.TYPES; self.keys["createtype"] = self.keys["createtype"] if known else "monolithicFlat"; super().test()
class OpenedIsFlat:
    """a file that it cannot place is a raw disk: the opened file itself, rounded down to sectors"""
    def raw(self, text): return ({"version": "1", "createtype": "monolithicFlat", "cid": "0", "parentcid": "ffffffff"}, [(self.f.length // SECTOR, "FLAT", posixpath.basename(self.place), 0)])
class UnknownTypeIsFlat(OpenedIsFlat):
    def parse(self, text): keys, lines = super().parse(text); return (keys, lines) if keys.get("createtype", "").lower() in diskread.TYPES else self.raw(text)
class NoMagicIsFlat(OpenedIsFlat):
    def parse(self, text): return super().parse(text) if self.own else self.raw(text)
class MagicOnly:
    def parse(self, text):
        if not self.own: raise Refused("no KDMV")
        return super().parse(text)
class ByHeader:
    """without a text it goes by the sparse header: one extent, no parent"""
    lost = False
    def parse(self, text):
        if text.strip() or not self.own: return super().parse(text)
        self.lost = True; return {"version": "1", "createtype": "monolithicSparse", "cid": "0", "parentcid": "ffffffff"}, [(self.own.capacity // SECTOR, "SPARSE", "", 0)]
class ByHeaderErrors(ByHeader):
    def under(self, at, n): return [("error", n)] if self.lost else super().under(at, n)
class NeedsGeometry:
    def test(self):
        super().test()
        if "ddb.geometry.cylinders" not in self.keys: raise Refused("no geometry")
class GeometryCrash:
    def test(self): super().test(); self.chs = [int(self.keys["ddb.geometry." + k]) for k in ("cylinders", "heads", "sectors")]
def searched(*names):
    """takes the named keys from the first place in the text where they stand, comments included"""
    class Searched:
        def parse(self, text):
            keys, lines = super().parse(text)
            for n in names:
                if m := re.search(rf'(?<![A-Za-z]){n}\s*=\s*"?([^"\s]*)', text, re.I): keys[n.lower()] = m[1]
            return keys, lines
    return Searched
class ExactComment:
    def parse(self, text):
        if COMMENT not in text.splitlines(): raise Refused("no disk database")
        return super().parse(text)
class ShortBuffer:
    def text(self): return super().text()[:10240]
class ShortBufferLines:
    def text(self): t = super().text(); return t if len(t) <= 10240 else t[:10240].rpartition("\n")[0]
class KnownKeys:
    """refuses a key that the specification does not list"""
    LISTED = {"version", "cid", "parentcid", "createtype", "parentfilenamehint", "ddb.adaptertype", "ddb.geometry.cylinders", "ddb.geometry.heads", "ddb.geometry.sectors", "ddb.virtualhwversion", "ddb.toolsversion"}
    def test(self):
        super().test()
        if more := self.keys.keys() - self.LISTED: raise Refused(f"unknown keys: {', '.join(sorted(more))}")
class NamedFile:
    def extent(self, size, kind, name, start, above): self.own = None; return super().extent(size, kind, name, start, above)
for name, mixin in {"any_version": AnyVersion, "any_type": AnyType, "unknown_type_is_raw": UnknownTypeIsFlat, "text_is_raw": NoMagicIsFlat, "magic_only": MagicOnly, "by_header": ByHeader, "by_header_errors": ByHeaderErrors,
                    "needs_geometry": NeedsGeometry, "geometry_crash": GeometryCrash, "searches_type": searched("createType"), "searches_cid": searched("CID"), "exact_comment": ExactComment, "short_buffer": ShortBuffer,
                    "short_buffer_lines": ShortBufferLines, "known_keys": KnownKeys, "named_file": NamedFile}.items(): reader_mistake("descriptor_" + name, Disk=mixin)

# ---- what vmdk-convert writes: keys that the text does not list, and an extent line that names the file `disk`
def convert(files):
    i = files[D]; assert f.key(i, "encoding") == "UTF-8" and f.key(i, "ddb.longContentID") and f.key(i, "ddb.toolsInstallType")      # DESCRIPTOR-002
    assert re.search(r'^RW \d+ SPARSE "disk"$', f.text(i), re.M) and "disk" not in files                                          # DESCRIPTOR-011
also("vmdk-val-stream-005", ["VMDK-VAL-DESCRIPTOR-002", "VMDK-VAL-DESCRIPTOR-011"], convert, {"VMDK-VAL-DESCRIPTOR-002": "descriptor_known_keys", "VMDK-VAL-DESCRIPTOR-011": "descriptor_named_file"})

# ---- a descriptor file and one flat extent; the role of the file to open is `image`, as the linter wants it, and not the record's `descriptor`
one("vmdk-val-descriptor-004", "subformat=monolithicFlat")
def flat(files):
    i, e = files[D], files["disk-flat.vmdk"]
    assert f.key(i, "createType") == "monolithicFlat" and 'RW 131072 FLAT "disk-flat.vmdk" 0' in f.text(i) and i.get(0, 21) == b"# Disk DescriptorFile" and e.length == 64 * M and e.get(0, 4) != b"KDMV"
fix("vmdk-val-descriptor-004", ["VMDK-VAL-DESCRIPTOR-004"], {D: "image", "disk-flat.vmdk": "extent"}, plain(), flat, {"VMDK-VAL-DESCRIPTOR-004": "descriptor_magic_only|descriptor_text_is_raw"})

# ---- valid texts that qemu-img does not write
GEOMETRY_LINES = "".join(f'ddb.geometry.{k} = "{v}"\n' for k, v in (("cylinders", 130), ("heads", 16), ("sectors", 63)))
def no_geometry(files): t = f.text(files[D]); assert "ddb.geometry" not in t and f.key(files[D], "ddb.adapterType") == "ide" and COMMENT in t
one("vmdk-val-descriptor-007")
fix("vmdk-val-descriptor-007", ["VMDK-VAL-DESCRIPTOR-007"], {D: "image"}, plain(), no_geometry, {"VMDK-VAL-DESCRIPTOR-007": "descriptor_needs_geometry|descriptor_geometry_crash"},
    edit=lambda files: f.retext(files[D], D, GEOMETRY_LINES, ""), before=plain())

def other_comment(files): l = f.text(files[D]).split("\n"); assert "# The disk Data Base " in l and COMMENT not in l
one("vmdk-val-descriptor-009")
fix("vmdk-val-descriptor-009", ["VMDK-VAL-DESCRIPTOR-009"], {D: "image"}, plain(), other_comment, {"VMDK-VAL-DESCRIPTOR-009": "descriptor_exact_comment"},
    edit=lambda files: f.retext(files[D], D, COMMENT, "# The disk Data Base "), before=plain())

# the comment is in the parent, which is sparse and not flat as in the record: libvmdk opens no monolithicFlat disk, and qemu-img has the mistake itself
NOTE = '# createType="custom" CID=deadbeef\n'
base("vmdk-val-descriptor-008", ("create", "p.vmdk", 64 * M, SPARSE, None), ("write", "p.vmdk", [(0, 128 * K, "/parent"), (32 * M, T, "/parent")]), ("create", D, 64 * M, SPARSE, "p.vmdk"), ("write", D, [(T, T, "/image")]))
def chained(): return Disk(64 * M).put(0, T, "/parent").put(T, T).put(32 * M, T, "/parent")
def commented(files):
    x, p = files[D], files["p.vmdk"]; t = f.text(p); assert t.split("\n")[1] + "\n" == NOTE and t.index("CID=deadbeef") < t.index("\nCID=") and t.index('createType="custom"') < t.index('\ncreateType="monolithicSparse"')
    assert int(f.key(x, "parentCID"), 16) == int(f.key(p, "CID"), 16) != 0xDEADBEEF and f.gte(x, 0) == 0 != f.gte(p, 0)
fix("vmdk-val-descriptor-008", ["VMDK-VAL-DESCRIPTOR-008"], {D: "image", "p.vmdk": "parent"}, chained(), commented, {"VMDK-VAL-DESCRIPTOR-008": "descriptor_searches_type|descriptor_searches_cid"},
    edit=lambda files: f.retext(files["p.vmdk"], "p.vmdk", "# Disk DescriptorFile\n", "# Disk DescriptorFile\n" + NOTE), before=chained())

# ---- a descriptor file of about 12.9 KB: 96 extents with long names; data in the first extent, in one behind byte 10240, in the last
LONG = "long" + "x" * 96
FAR = [(0, T, "/image"), (85 * 2 * G, T, "/image"), (192 * G - T, T, "/image")]
base("vmdk-val-descriptor-010", ("create", LONG + ".vmdk", 192 * G, "subformat=twoGbMaxExtentSparse", None), ("write", LONG + ".vmdk", FAR))
def long_text(files):
    i = files[LONG + ".vmdk"]; t = f.text(i); lines = re.findall(r'^RW 4194304 SPARSE "[^"]+"$', t, re.M); assert i.length > 10240 and len(lines) == 96 and t.index(lines[77]) < 10240 < t.index(lines[78])
def far():
    d = Disk(192 * G)
    for r in FAR: d.put(*r)
    return d
fix("vmdk-val-descriptor-010", ["VMDK-VAL-DESCRIPTOR-010"], {LONG + ".vmdk": "image", **{f"{LONG}-s{k:03}.vmdk": "extent" for k in range(1, 97)}}, far(), long_text,
    {"VMDK-VAL-DESCRIPTOR-010": "descriptor_short_buffer|descriptor_short_buffer_lines"})

# ---- checks: a version and a type that nobody defines
one("vmdk-chk-descriptor-001")
def version(files): assert f.key(files[D], "version") == "9" and f.key(files[D], "createType") == "monolithicSparse"
fix("vmdk-chk-descriptor-001", ["VMDK-CHK-DESCRIPTOR-001"], {D: "image"}, plain(), version, {"VMDK-CHK-DESCRIPTOR-001": "descriptor_any_version"},
    edit=lambda files: f.retext(files[D], D, "\nversion=1\n", "\nversion=9\n"), before=plain(), refuses=True, lenient_by={"VMDK-CHK-DESCRIPTOR-001": "descriptor_any_version"}, choice=["VMDK-CHK-DESCRIPTOR-001"])

one("vmdk-chk-descriptor-005", "subformat=monolithicFlat")
def warp(files): i = files[D]; assert f.key(i, "createType") == "monolithicWarp" and 'RW 131072 FLAT "disk-flat.vmdk" 0' in f.text(i)
fix("vmdk-chk-descriptor-005", ["VMDK-CHK-DESCRIPTOR-005"], {D: "image", "disk-flat.vmdk": "extent"}, plain(), warp, {"VMDK-CHK-DESCRIPTOR-005": "descriptor_unknown_type_is_raw"},
    edit=lambda files: [f.put(files[D], f"descriptor of {D}", "createType", f.text(files[D]).index('"monolithicFlat"'), b'"monolithicWarp"', b'"monolithicFlat"')], before=plain(), refuses=True, lenient_by={"VMDK-CHK-DESCRIPTOR-005": "descriptor_any_type"})

# ---- a child whose descriptor is lost
base("vmdk-dmg-descriptor-012", ("create", "p.vmdk", 64 * M, SPARSE, None), ("write", "p.vmdk", [(0, 128 * K, "/parent"), (32 * M, T, "/parent")]), ("create", D, 64 * M, SPARSE, "p.vmdk"), ("write", D, [(T, T, "/image")]))
def lost(files):
    x = files[D]; at, n = f.text_place(x); assert (at, n) == (512, 10240) and x.get(at, n) == bytes(n) and f.gte(x, 0) == 0 != f.gte(x, 1) and f.gte(files["p.vmdk"], 0)
fix("vmdk-dmg-descriptor-012", ["VMDK-DMG-DESCRIPTOR-012"], {D: "image", "p.vmdk": "parent"}, Disk(64 * M).err(0, 64 * M).put(T, T), lost, {"VMDK-DMG-DESCRIPTOR-012": "descriptor_by_header"},
    edit=lambda files: [f.fill(files[D], f"descriptor of {D}", "the whole text", *f.text_place(files[D]))], before=chained(), refuses=True, lenient_by={"VMDK-DMG-DESCRIPTOR-012": "descriptor_by_header_errors"})

# ---- a disk with sectors of 4096 bytes: the keys say so, and every count of the header and of the extent line stays in units of 512 bytes
class Sectors512:
    def __init__(self, *a): super().__init__(*a); self.sector = SECTOR
class CountsInLogical:
    """multiplies the counts by the logical sector size"""
    def parse(self, text): keys, lines = super().parse(text); k = int(keys.get("ddb.logicalsectorsize") or SECTOR) // SECTOR; self.own.capacity *= k; return keys, [(n * k, *more) for n, *more in lines]
for name, mixin in {"sector_always_512": Sectors512, "counts_in_logical_sectors": CountsInLogical}.items(): reader_mistake("descriptor_" + name, Disk=mixin)
S = "vmdk-val-sector-4096"; GPT = b"EFI PART"
base(S, ("vmdk-convert", D, 64 * M, ["-s", "4096"], [(0, 4 * K, "/image"), (4 * K, GPT), (M, T, "/image")]))
def sector_4096(files):
    i = files[D]; assert f.key(i, "ddb.logicalSectorSize") == f.key(i, "ddb.physicalSectorSize") == "4096"                         # DESCRIPTOR-013
    assert f.field(i, "capacity") == 131072 and re.search(r'^RW 131072 SPARSE ', f.text(i), re.M) and f.gte(i, 0) and f.gte(i, 16)      # DESCRIPTOR-014
fix(S, ["VMDK-VAL-DESCRIPTOR-013", "VMDK-VAL-DESCRIPTOR-014"], {D: "image"}, Disk(64 * M, 4096).put(0, 4 * K).raw(4 * K, GPT).put(M, T), sector_4096,
    {"VMDK-VAL-DESCRIPTOR-013": "descriptor_sector_always_512", "VMDK-VAL-DESCRIPTOR-014": "descriptor_counts_in_logical_sectors"}, unread={"VMDK-VAL-DESCRIPTOR-013": "the sector size"}, sector_open=True)
