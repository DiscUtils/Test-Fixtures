"""Area EXTENT: the extent lines of the descriptor and the files that they name. A descriptor written by hand stands over qemu-img's, and names the flat or sparse files that qemu-img made."""
import posixpath, re
import content
from designs import *
D, T = "disk.vmdk", 64 * K
FLAT, SPLIT, SPLIT_FLAT = ("subformat=" + s for s in ("monolithicFlat", "twoGbMaxExtentSparse", "twoGbMaxExtentFlat"))
def moved(slug, at, shown, n, who="/image"):
    """a run written at `at` of the writer's disk, whose bytes are the content of the offset at which the finished disk shows them"""
    return at, content.stream(slug, who, shown, n, 2)
def by_hand(kind, cylinders, *lines):
    return "\n".join(["# Disk DescriptorFile", "version=1", "CID=12345678", "parentCID=ffffffff", f'createType="{kind}"', "", "# Extent description", *lines, "", "# The Disk Data Base", "#DDB", "", 'ddb.virtualHWVersion = "4"',
                      f'ddb.geometry.cylinders = "{cylinders}"', 'ddb.geometry.heads = "16"', 'ddb.geometry.sectors = "63"', 'ddb.adapterType = "ide"', 'ddb.toolsVersion = "2147483647"', ""])
def lines(i): return [l for l in f.text(i).split("\n") if re.match("(RW|RDONLY|NOACCESS) ", l)]
def has(files, kind, *want): i = files[next(iter(files))]; assert f.key(i, "createType") == kind and lines(i) == list(want), lines(i)
def word(i, place, line, old, new):
    """one word of an extent line for another of the same length: only its bytes change"""
    t = f.text(i).encode(); l = lines(i)[line].encode(); assert t.count(l) == 1 and l.count(old.encode()) == 1 and len(old) == len(new)
    return [f.put(i, f"extent line {line + 1} of {place}", "text", t.index(l) + l.index(old.encode()), new.encode(), old.encode())]

# ---- the wrong readers
LINE = re.compile(r'(RW|RDONLY|NOACCESS)\s+(\d+)\s+(\w+)(?:\s+"([^"]*)"(?:\s+(\d+))?)?')
def parser(name, change):
    """a reader that gets other extent lines: change(disk, [(count, type, file, offset)]) -> the same kind of list"""
    class P:
        def parse(self, text): keys, l = super().parse(text); return keys, change(self, l)
    reader_mistake(name, Disk=P)
def texts(name, keep):
    """a reader that passes over the lines for which keep(line) is false"""
    class P:
        def parse(self, text): return super().parse("\n".join(l for l in text.splitlines() if keep(l.strip())))
    reader_mistake(name, Disk=P)
def there(d, name): return d.files.get(diskread.file_at(d.files, d.folder, name))
parser("extent_size_from_header", lambda d, ls: [(f.field(there(d, n), "capacity") if k == "SPARSE" else c, k, n, o) for c, k, n, o in ls])
parser("extent_name_ends_at_blank", lambda d, ls: [(c, k, n.split(" ")[0], o) for c, k, n, o in ls])
parser("extent_one_offset_per_file", lambda d, ls: [(c, k, n, next(x[3] for x in ls if x[2] == n)) for c, k, n, o in ls])
parser("extent_missing_is_dropped", lambda d, ls: [x for x in ls if there(d, x[2])])
parser("extent_unknown_type_is_dropped", lambda d, ls: [x for x in ls if x[1] in ("SPARSE", "FLAT", "ZERO", "VMFS")])
parser("extent_vmfs_is_dropped", lambda d, ls: [x for x in ls if x[1] != "VMFS"])
texts("extent_rw_only", lambda l: not re.match("(RDONLY|NOACCESS) ", l))
texts("extent_broken_line_is_dropped", lambda l: not re.match("(RW|RDONLY|NOACCESS) ", l) or (m := LINE.fullmatch(l)) and (m[4] or m[3] == "ZERO"))
class NoOffset:
    def parse(self, text):
        for l in text.splitlines():
            if (m := LINE.fullmatch(l.strip())) and m[3] != "SPARSE" and m[5] is None: raise diskread.Refused("an extent line without an offset")
        return super().parse(text)
class NoVmfs:
    def extent(self, size, kind, *more):
        if kind == "VMFS": raise diskread.Refused("an extent type other than FLAT and SPARSE")
        return super().extent(size, kind, *more)
class UnknownFails:
    def extent(self, size, kind, *more): return super().extent(size, kind, *more) if kind in ("SPARSE", "FLAT", "ZERO", "VMFS") else diskread.Lost("an unknown extent type")
class DiskSector:
    def read(self, at, n):
        out = []
        for start, length, e in self.extents:
            a, b = max(at, start), min(at + n, start + length)
            if a < b: out += e.read(a, b - a)
        return diskread.join(out)
class BaseName:
    def named(self, name): return super().named(posixpath.basename(name))
class Follows:
    def named(self, name): return there(self, name)
class AnyCapacity:
    def fits(self, e, size): return True
class ShortIsZero:
    def read(self, at, n): return [("zero", p[1]) if p[0] == "error" else p for p in super().read(at, n)]
class ShortIsShort:
    def read(self, at, n): return [p for p in super().read(at, n) if p[0] != "error"]
for name, kinds in {"extent_offset_needed": {"Disk": NoOffset}, "extent_vmfs_refused": {"Disk": NoVmfs}, "extent_unknown_type_fails": {"Disk": UnknownFails}, "extent_by_disk_sector": {"Disk": DiskSector}, "extent_base_name_only": {"Disk": BaseName},
                    "extent_follows_path_out": {"Disk": Follows}, "extent_any_capacity": {"Disk": AnyCapacity}, "extent_short_is_zero": {"Flat": ShortIsZero}, "extent_short_is_short": {"Flat": ShortIsShort}}.items(): reader_mistake(name, **kinds)

# ---- split disks as qemu-img makes them: the second file begins at 2 GiB
S = "vmdk-val-split-flat"
base(S, ("create", D, 2049 * M, SPLIT_FLAT, None), ("write", D, [(0, 32 * K, "/image"), (2 * G - 32 * K, 64 * K, "/image")]))
def split_flat(files):
    has(files, "twoGbMaxExtentFlat", 'RW 4194304 FLAT "disk-f001.vmdk" 0', 'RW 2048 FLAT "disk-f002.vmdk" 0'); a, b = files["disk-f001.vmdk"], files["disk-f002.vmdk"]
    assert (a.length, b.length) == (2 * G, M) and any(a.get(2 * G - 32 * K, 32 * K)) and any(b.get(0, 32 * K)) and a.get(0, 32 * K) != b.get(0, 32 * K)
fix(S, ["VMDK-VAL-EXTENT-001"], {D: "image", "disk-f001.vmdk": "extent", "disk-f002.vmdk": "extent"}, Disk(2049 * M).put(0, 32 * K).put(2 * G - 32 * K, 64 * K), split_flat, {"VMDK-VAL-EXTENT-001": "extent_by_disk_sector|first_extent_only"})

S = "vmdk-val-split-sparse"; TWO = {D: "image", "disk-s001.vmdk": "extent", "disk-s002.vmdk": "extent"}
base(S, ("create", D, 2100 * M, SPLIT, None), ("write", D, [(M, T, "/image"), (2049 * M, T, "/image")]))
def split_sparse(files):
    has(files, "twoGbMaxExtentSparse", 'RW 4194304 SPARSE "disk-s001.vmdk"', 'RW 106496 SPARSE "disk-s002.vmdk"'); i = files["disk-s002.vmdk"]
    assert f.gte(files["disk-s001.vmdk"], 16) and f.gte(i, 16) and f.field(i, "capacity") == 106496
fix(S, ["VMDK-VAL-EXTENT-002"], TWO, Disk(2100 * M).put(M, T).put(2049 * M, T), split_sparse, {"VMDK-VAL-EXTENT-002": "extent_by_disk_sector|first_extent_only"})

# ---- a capacity above the line's count: 63 sectors of other content lie in the last grain, behind the end of the line
S = "vmdk-val-extent-capacity"; COUNT = 4194304 - 63; END = COUNT * 512
base(S, ("create", D, 2100 * M, SPLIT, None), ("write", D, [(M, T, "/image"), moved(S, 2 * G - T, 2 * G - T, T - 63 * 512), moved(S, END, END, 63 * 512, "/behind"), moved(S, 2049 * M, 2049 * M - 63 * 512, T)]),
     ("text", D, by_hand("twoGbMaxExtentSparse", 4266, f'RW {COUNT} SPARSE "disk-s001.vmdk"', 'RW 106496 SPARSE "disk-s002.vmdk"')))
def capacity(files): has(files, "twoGbMaxExtentSparse", 'RW 4194241 SPARSE "disk-s001.vmdk"', 'RW 106496 SPARSE "disk-s002.vmdk"'); i = files["disk-s001.vmdk"]; assert f.field(i, "capacity") == 4194304 and f.field(i, "grainSize") == 128 and f.gte(i, 32767)
fix(S, ["VMDK-VAL-EXTENT-004"], TWO, Disk(4300737 * 512).put(M, T).put(2 * G - T, T - 63 * 512).put(2049 * M - 63 * 512, T), capacity, {"VMDK-VAL-EXTENT-004": "extent_size_from_header"})

# ---- flat files with lines of other forms
S = "vmdk-val-flat-offset"
base(S, ("create", D, 64 * M, FLAT, None), ("write", D, [(0, M, "/before"), moved(S, M, 0, M), (2 * M, M, "/between"), moved(S, 4 * M, M, M)]),
     ("text", D, by_hand("twoGbMaxExtentFlat", 4, 'RW 2048 FLAT "disk-flat.vmdk" 2048', 'RW 2048 FLAT "disk-flat.vmdk" 8192')))
def offsets(files): has(files, "twoGbMaxExtentFlat", 'RW 2048 FLAT "disk-flat.vmdk" 2048', 'RW 2048 FLAT "disk-flat.vmdk" 8192'); i = files["disk-flat.vmdk"]; assert len({i.get(k * M, M) for k in (0, 1, 2, 4)}) == 4
fix(S, ["VMDK-VAL-EXTENT-003"], {D: "image", "disk-flat.vmdk": "extent"}, Disk(2 * M).put(0, 2 * M), offsets, {"VMDK-VAL-EXTENT-003": "flat_from_0|extent_one_offset_per_file"})

S = "vmdk-val-extent-rdonly"
base(S, ("create", D, 32 * M, FLAT, None), ("write", D, [moved(S, M, 65 * M, T)]), ("move", "second-flat.vmdk", "disk-flat.vmdk"), ("create", D, 64 * M, FLAT, None), ("write", D, [(M, T, "/image")]),
     ("text", D, by_hand("twoGbMaxExtentFlat", 195, 'RDONLY 131072 FLAT "disk-flat.vmdk" 0', 'RW 65536 FLAT "second-flat.vmdk" 0')))
def rdonly(files): has(files, "twoGbMaxExtentFlat", 'RDONLY 131072 FLAT "disk-flat.vmdk" 0', 'RW 65536 FLAT "second-flat.vmdk" 0'); assert files["disk-flat.vmdk"].length == 64 * M and files["second-flat.vmdk"].length == 32 * M
fix(S, ["VMDK-VAL-EXTENT-005"], {D: "image", "disk-flat.vmdk": "extent", "second-flat.vmdk": "extent"}, Disk(96 * M).put(M, T).put(65 * M, T), rdonly, {"VMDK-VAL-EXTENT-005": "extent_rw_only"})

S = "vmdk-val-extent-blanks"; ONE = Disk(64 * M).put(M, T)
base(S, ("create", "my disk.vmdk", 64 * M, FLAT, None), ("write", "my disk.vmdk", [(M, T, "/image")]))
def blanks(files): has(files, "monolithicFlat", 'RW 131072 FLAT "my disk-flat.vmdk" 0'); assert any(files["my disk-flat.vmdk"].get(M, T))
fix(S, ["VMDK-VAL-EXTENT-006"], {"my disk.vmdk": "image", "my disk-flat.vmdk": "extent"}, ONE, blanks, {"VMDK-VAL-EXTENT-006": "extent_name_ends_at_blank"})

S = "vmdk-val-extent-folder"
base(S, ("create", D, 64 * M, FLAT, None), ("write", D, [(M, T, "/image")]), ("move", "data/disk-flat.vmdk", "disk-flat.vmdk"), ("create", D, 64 * M, FLAT, None), ("write", D, [(M, T, "/decoy")]),
     ("text", D, by_hand("monolithicFlat", 130, 'RW 131072 FLAT "data/disk-flat.vmdk" 0')))
def folder(files): has(files, "monolithicFlat", 'RW 131072 FLAT "data/disk-flat.vmdk" 0'); a, b = files["data/disk-flat.vmdk"], files["disk-flat.vmdk"]; assert a.length == b.length and a.get(M, T) != b.get(M, T)
fix(S, ["VMDK-VAL-EXTENT-007"], {D: "image", "data/disk-flat.vmdk": "extent", "disk-flat.vmdk": "decoy"}, Disk(64 * M).put(M, T), folder, {"VMDK-VAL-EXTENT-007": "extent_base_name_only"})

S = "vmdk-val-extent-vmfs"
base(S, ("create", D, 64 * M, FLAT, None), ("write", D, [(M, T, "/image")]), ("text", D, by_hand("vmfs", 130, 'RW 131072 VMFS "disk-flat.vmdk"')))
def vmfs(files): has(files, "vmfs", 'RW 131072 VMFS "disk-flat.vmdk"'); assert any(files["disk-flat.vmdk"].get(M, T))
fix(S, ["VMDK-VAL-EXTENT-009"], {D: "image", "disk-flat.vmdk": "extent"}, Disk(64 * M).put(M, T), vmfs, {"VMDK-VAL-EXTENT-009": "extent_vmfs_refused|extent_offset_needed|extent_vmfs_is_dropped"})

# ---- broken split disks of qemu-img
def split(size, *at):
    d = Disk(size)
    for a in at: d.put(a, T)
    return d
S = "vmdk-chk-extent-010"
base(S, ("create", D, 4 * G, SPLIT, None), ("write", D, [(0, T, "/image"), (2 * G, T, "/image")]))
def unknown(files): has(files, "twoGbMaxExtentSparse", 'RW 4194304 SPARSX "disk-s001.vmdk"', 'RW 4194304 SPARSE "disk-s002.vmdk"'); assert all(f.gte(files[f"disk-s00{k}.vmdk"], 0) for k in (1, 2))
fix(S, ["VMDK-CHK-EXTENT-010"], TWO, split(4 * G, 2 * G).err(0, 2 * G), unknown, {"VMDK-CHK-EXTENT-010": "extent_unknown_type_is_dropped"}, edit=lambda files: word(files[D], D, 0, "SPARSE", "SPARSX"), before=split(4 * G, 0, 2 * G),
    refuses=True, lenient_by={"VMDK-CHK-EXTENT-010": "extent_unknown_type_fails"})

S = "vmdk-dmg-extent-011"; THREE = (0, 2 * G, 4 * G); LINES = ['RW 4194304 SPARSE "disk-s001.vmdk"', 'RW 4194304 SPARSE "disk-s002.vmdk"', 'RW 2097152 SPARSE "disk-s003.vmdk"']
def three(name): base(name, ("create", D, 5 * G, SPLIT, None), ("write", D, [(a, T, "/image") for a in THREE]))
three(S)
def absent(files): has(files, "twoGbMaxExtentSparse", *LINES); assert set(files) == {D, "disk-s001.vmdk", "disk-s003.vmdk"} and f.gte(files["disk-s001.vmdk"], 0) and f.gte(files["disk-s003.vmdk"], 0)
fix(S, ["VMDK-DMG-EXTENT-011"], {D: "image", "disk-s001.vmdk": "extent", "disk-s003.vmdk": "extent"}, split(5 * G, 0, 4 * G).err(2 * G, 2 * G), absent, {"VMDK-DMG-EXTENT-011": "missing_is_zero|extent_missing_is_dropped"},
    gone={"disk-s002.vmdk": "extent"}, before=split(5 * G, *THREE), refuses=True)

S = "vmdk-dmg-extent-012"
base(S, ("create", D, 64 * M, FLAT, None), ("write", D, [(0, T, "/image"), (48 * M, T, "/image")]))
def short(files): has(files, "monolithicFlat", 'RW 131072 FLAT "disk-flat.vmdk" 0'); assert files["disk-flat.vmdk"].length == 32 * M
fix(S, ["VMDK-DMG-EXTENT-012"], {D: "image", "disk-flat.vmdk": "extent"}, split(64 * M, 0).err(32 * M, 32 * M), short, {"VMDK-DMG-EXTENT-012": "extent_short_is_zero|extent_short_is_short"},
    edit=lambda files: [f.cut(files["disk-flat.vmdk"], "disk-flat.vmdk", 32 * M)], before=split(64 * M, 0, 48 * M), refuses=True)

# The other disk is made first, under the same name, so that no file of it is left over. There is no `before`: the wrong readers are right on vmdk-val-split-sparse, a disk of the same kind.
S = "vmdk-dmg-extent-013"
base(S, ("create", D, G, SPLIT, None), ("write", D, [(0, T, "/other")]), ("move", "foreign.vmdk", "disk-s001.vmdk"), ("create", D, 4 * G, SPLIT, None), ("write", D, [(0, T, "/image"), (2 * G, T, "/image")]), ("move", "disk-s001.vmdk", "foreign.vmdk"))
def foreign(files): has(files, "twoGbMaxExtentSparse", *LINES[:2]); i = files["disk-s001.vmdk"]; assert f.field(i, "capacity") == 2097152 and f.gte(i, 0) and f.field(files["disk-s002.vmdk"], "capacity") == 4194304
fix(S, ["VMDK-DMG-EXTENT-013"], TWO, split(4 * G, 2 * G).err(0, 2 * G), foreign, {"VMDK-DMG-EXTENT-013": "extent_any_capacity|extent_size_from_header"}, refuses=True)

S = "vmdk-dmg-extent-014"; three(S)
def cut_text(files): i = files[D]; return [f.cut(i, D, f.text(i).index(LINES[1]) + 14)]
def piece(files): has(files, "twoGbMaxExtentSparse", LINES[0], "RW 4194304 SPA"); assert f.text(files[D]).endswith("\nRW 4194304 SPA") and len(files) == 4
fix(S, ["VMDK-DMG-EXTENT-014"], {**TWO, "disk-s003.vmdk": "extent"}, None, piece, {"VMDK-DMG-EXTENT-014": "extent_broken_line_is_dropped"}, edit=cut_text, before=split(5 * G, *THREE))

# ---- a name that leads out of the disk's folder, to a file that is stored with the image, one folder above the disk
S = "vmdk-grd-extent-008"; HOME = "disk/" + D
base(S, ("create", HOME, 64 * M, FLAT, None), ("write", HOME, [(0, M, "/secret")]), ("move", "secret1.bin", "disk/disk-flat.vmdk"), ("create", HOME, 64 * M, FLAT, None), ("write", HOME, [(0, M, "/image")]))
def climbs(files): has(files, "monolithicFlat", 'RW 131072 FLAT "../secret1.bin" 0'); assert files["secret1.bin"].length == 64 * M and any(files["secret1.bin"].get(0, M)) and "disk/secret1.bin" not in files
fix(S, ["VMDK-GRD-EXTENT-008"], {HOME: "image", "disk/disk-flat.vmdk": "extent", "secret1.bin": "decoy"}, Disk(64 * M).err(0, 64 * M), climbs, {"VMDK-GRD-EXTENT-008": "extent_follows_path_out"},
    edit=lambda files: word(files[HOME], HOME, 0, "disk-flat.vmdk", "../secret1.bin"), before=Disk(64 * M).put(0, M), refuses=True)

# ---- one flat extent of more than 2^21 sectors, and no multiple of 128: what qemu-img takes as the most for a grain
class FlatIsGrain:
    def extent(self, size, kind, *more):
        if kind == "FLAT" and size > 1 << 30: raise diskread.Refused(f"a grain of {size // 512} sectors")
        return super().extent(size, kind, *more)
reader_mistake("extent_flat_is_one_grain", Disk=FlatIsGrain)
S = "vmdk-val-flat-large"; LONG = (1 << 21) + 65; RUNS = [(0, T, "/image"), (G - 2 * K, 4 * K, "/image"), (LONG * 512 - 512, 512, "/image")]
base(S, ("convert", D, LONG * 512, FLAT, RUNS))
def flat_large(files): has(files, "monolithicFlat", f'RW {LONG} FLAT "disk-flat.vmdk" 0'); i = files["disk-flat.vmdk"]; assert LONG > 1 << 21 and LONG % 128 == 65 and i.length == LONG * 512 and all(any(i.get(a, n)) for a, n, _ in RUNS)
fix(S, ["VMDK-VAL-EXTENT-015"], {D: "image", "disk-flat.vmdk": "extent"}, Disk(LONG * 512).put(0, T).put(G - 2 * K, 4 * K).put(LONG * 512 - 512, 512), flat_large, {"VMDK-VAL-EXTENT-015": "extent_flat_is_one_grain"})
