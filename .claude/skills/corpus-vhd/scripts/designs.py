"""Every fixture of the two sets: its cases, its files, the edit of what the writer made (bases.py) and what the disk must hold. The expected content
is what was written, never what a reader gave. Files are {place: pages.Image}; the first place of `files` is the disk to open."""
import hashlib, struct, uuid
import content, forms as f
from forms import K, M, G, T
from pages import Image
ONES = b"\xff"
GUID = uuid.UUID("6b1f0c52-3d8e-4a77-9c21-5e0f7a94d3b8"); OTHER = uuid.UUID("d2c47e90-81ab-4f3e-b6d5-07139a5c2e64")
FIX = {}


class Disk:
    """What the virtual disk holds: runs of [offset, length, kind, seed, identity]; kind is content, zero, error, bytes"""
    list = None
    def __init__(self, size, sector=512): self.size, self.sector, self.runs = size, sector, [[0, size, "zero", None, None]]
    def _set(self, at, n, *what):
        out = []
        for r in self.runs:
            a, b = r[0], r[0] + r[1]
            if b <= at or a >= at + n: out.append(r); continue
            if a < at: out.append([a, at - a, *r[2:]])
            if b > at + n: out.append([at + n, b - at - n, *r[2:]])
        self.runs = sorted(out + [[at, n, *what]]); return self
    def put(self, at, n, who="/image", seed=None): return self._set(at, n, "content", seed, who)
    def zero(self, at, n): return self._set(at, n, "zero", None, None)
    def err(self, at, n): return self._set(at, n, "error", None, None)
    def raw(self, at, data): return self._set(at, len(data), "bytes", data, None)
    def every(self, at, step, n, count, who="/image"):
        for k in range(count): self.runs.append([at + k * step, n, "content", None, who, "over"])
        return self
    def done(self, slug):
        over = {r[0]: r for r in self.runs if len(r) == 6}; base = [r for r in self.runs if len(r) == 5]
        if over:                                              # many small runs over a few large ones: one pass
            out = []; over = [over[k] for k in sorted(over)]
            for r in base:
                at, stop = r[0], r[0] + r[1]
                for o in [o for o in over if r[0] <= o[0] < stop]:
                    if o[0] > at: out.append([at, o[0] - at, *r[2:]])
                    out.append(o[:5]); at = o[0] + o[1]
                if at < stop: out.append([at, stop - at, *r[2:]])
            base = out
        runs = []
        for r in base:
            r = [*r[:3], (r[3] or slug) if r[2] == "content" else r[3], r[4]]
            if runs and runs[-1][2:] == r[2:] and r[2] != "bytes" and runs[-1][0] + runs[-1][1] == r[0]: runs[-1][1] += r[1]
            else: runs.append(r)
        self.runs = runs; return self
    def ranges(self):
        """[offset, length, holds, sha256] of the whole disk: data by whole MiB, a stretch of zeros or of what fails as one"""
        if self.list is None:
            marks = {0, self.size}
            for r in self.runs:
                if r[2] == "error" or r[1] >= M: marks |= {r[0], r[0] + r[1]}
            out = []; k = 0; marks = sorted(marks)
            for a, b in zip(marks, marks[1:]):
                while a < b:
                    while self.runs[k][0] + self.runs[k][1] <= a: k += 1
                    r = self.runs[k]
                    if r[2] != "content" and r[2] != "bytes" and r[0] + r[1] >= b: n, what, h = b - a, {"zero": "zeros", "error": "error"}[r[2]], None
                    elif r[2] == "zero" and r[0] + r[1] - a >= M: n = (r[0] + r[1]) // M * M - a; what, h = "zeros", None; n = n if n > 0 else M
                    else:
                        n = min(b, (a // M + 1) * M) - a; part = b""; j = k
                        while len(part) < n:
                            q = self.runs[j]; at = a + len(part); m = min(q[0] + q[1], a + n) - at; assert q[2] != "error"
                            part += bytes(m) if q[2] == "zero" else q[3][at - q[0]:at - q[0] + m] if q[2] == "bytes" else content.stream(q[3], q[4], at, m, 2); j += 1
                        what, h = ("zeros", None) if part.count(0) == n else ("data", hashlib.sha256(part).hexdigest())
                    if out and h is None and out[-1][2] == what and out[-1][0] + out[-1][1] == a: out[-1][1] += n
                    else: out.append([a, n, what, h])
                    a += n
            self.list = out
        return self.list
    def data(self, r):
        return bytes(r[1]) if r[2] == "zero" else r[3] if r[2] == "bytes" else content.stream(r[3], r[4], r[0], r[1], 2)


def fix(slug, cases, disk, edit=None, files=("disk.vhd",), base=None, **more):
    """disk None: the open must fail. base: the folder of the base when it is not the fixture's own"""
    FIX[slug] = {"cases": cases.split(), "disk": disk, "edit": edit, "files": files, "base": slug if base is None else base, **more}
A = "disk.vhd"; X = "disk.vhdx"
P = (A, "parent.vhd"); PX = (X, "parent.vhdx")

# ---- VHD: block table
def three(): return Disk(8 * M).put(0, 2 * M).put(2 * M, M).put(6 * M, 2 * M)
def block(i, n): return f.be(i, f.table(i) + 4 * n, 4) * 512
def cut(i, n): i.cut(n)
fix("vhd-val-bat-001", "VHD-VAL-BAT-001", three())
fix("vhd-val-first-write-order", "VHD-VAL-BAT-002 VHD-VAL-BAT-004", Disk(12 * M).put(10 * M, M).put(2 * M, 2 * M).put(6 * M, 64 * K))
fix("vhd-val-child-unwritten", "VHD-VAL-BAT-003 VHD-VAL-BAT-005 VHD-VAL-PARENT-007", Disk(8 * M).put(0, M, "/parent").put(6 * M, 2 * M, "/parent"), files=P)
def far(d):
    i = d[A]; end = i.get(i.length - 512, 512); at = block(i, 3); body = i.get(at, 512 + 2 * M)
    i.fill(at, i.length - at); i.put(4 * G, body + end); f.putbe(i, f.table(i) + 12, 4, 0x800000)
fix("vhd-val-bat-006", "VHD-VAL-BAT-006", three(), far)
def add(d, slug, n, data):
    i = d[A]; end = i.get(i.length - 512, 512); at = i.length - 512; i.put(at, ONES * 512 + data + end); f.putbe(i, f.table(i) + 4 * n, 4, at // 512)
fix("vhd-val-bat-008", "VHD-VAL-BAT-008", Disk(8 * M).put(2 * M, 2 * M), lambda d: add(d, "", 1, content.stream("vhd-val-bat-008", "/image", 2 * M, 2 * M, 2)))
fix("vhd-val-bat-009", "VHD-VAL-BAT-009", Disk(8 * M - 512).put(0, 64 * K).put(6 * M, 2 * M - 512))
fix("vhd-val-bat-015", "VHD-VAL-BAT-015", Disk(4 * M).put(0, 512 * K).put(M, 256 * K).put(3584 * K, 512 * K))
fix("vhd-dmg-bat-022", "VHD-DMG-BAT-022", Disk(8 * M).put(0, 2 * M).put(4 * M, 2 * M), lambda d: cut(d[A], block(d[A], 2) + 512 + 2 * M))
fix("vhd-grd-bat-023", "VHD-GRD-BAT-023", Disk(8 * M).put(0, 2 * M).put(2 * M, M).err(6 * M, 2 * M), lambda d: f.putbe(d[A], f.table(d[A]) + 12, 4, 0xFFFFFFFE))
fix("vhd-dmg-bat-024", "VHD-DMG-BAT-024", Disk(96 * M).put(65 * M, 512 * K).err(0, 64 * M), lambda d: d[A].fill(f.table(d[A]), 512))
fix("vhd-val-bat-025", "VHD-VAL-BAT-025", Disk(4 * M).put(0, 4 * M, "/parent").put(M, 64 * K).put(3 * M, 512 * K), files=P)
fix("vhd-dmg-bat-028", "VHD-DMG-BAT-028", Disk(8 * M).put(0, 5 * M).err(5 * M, M), lambda d: cut(d[A], block(d[A], 2) + 512 + M))
fix("vhd-dmg-bat-029", "VHD-DMG-BAT-029", Disk(128 * M).err(0, M).err(64 * M, 64 * M), lambda d: cut(d[A], f.table(d[A]) + 512))
# ---- VHD: bitmaps
fix("vhd-val-child-sectors", "VHD-VAL-BITMAP-001 VHD-VAL-BITMAP-002", Disk(4 * M).put(0, 4 * M, "/parent").zero(2 * M, 64 * K).every(0, 4096, 1024, 256).every(1536, 4096, 512, 256), files=P)
def padded(d): d[A].put(block(d[A], 0) + 128, ONES * 384); add(d, "", 2, content.stream("vhd-val-bitmap-006", "/image", M, 512 * K, 2))
fix("vhd-val-bitmap-006", "VHD-VAL-BITMAP-006", Disk(4 * M).put(0, 512 * K).put(M, 512 * K), padded)
fix("vhd-dmg-bitmap-009", "VHD-DMG-BITMAP-009", Disk(8 * M).put(2 * M, 2 * M), lambda d: d[A].put(block(d[A], 1) + 512, content.stream("vhd-dmg-bitmap-009", "/image", 2 * M, 2 * M, 2)))
# ---- VHD: footer and header
def flip(i, at, bit): i.put(at, bytes([i.get(at, 1)[0] ^ bit]))      # a bit that changed, under the old checksum
def cookie(d): i = d[A]; i.put(i.length - 512, b"notavhd!"); f.fix_footer(i, i.length - 512)
fix("vhd-chk-footer-001", "VHD-CHK-FOOTER-001", None, cookie)
fix("vhd-chk-footer-006", "VHD-CHK-FOOTER-006", None, lambda d: f.footer(d[A], 60, 4, 7))
fix("vhd-chk-footer-007", "VHD-CHK-FOOTER-007", None, lambda d: flip(d[A], d[A].length - 512 + 48 + 5, 0x10))      # Current Size + 1 MiB
fix("vhd-dmg-footer-008", "VHD-DMG-FOOTER-008", three(), lambda d: d[A].fill(d[A].length - 512, 512))
fix("vhd-dmg-footer-009", "VHD-DMG-FOOTER-009", three(), lambda d: d[A].fill(0, 512))
def grow(d): i = d[A]; i.put(i.length - 512 + 56, f.geometry(8 * M // 512)); f.footer(i, 48, 8, 8 * M, "end")
fix("vhd-dmg-footer-010", "VHD-DMG-FOOTER-010", Disk(8 * M).put(0, 2 * M).put(6 * M, M), grow)
INNER = "vhd-val-footer-014"
fix("vhd-val-footer-014", "VHD-VAL-FOOTER-014", Disk(4 * M).put(0, 4 * M), inner=True)
fix("vhd-val-footer-015", "VHD-VAL-FOOTER-015", Disk(4 * M).put(0, 4 * M), magic=True)
fix("vhd-dmg-footer-018", "VHD-DMG-FOOTER-018", None, lambda d: cut(d[A], 300))
fix("vhd-val-footer-019", "VHD-VAL-FOOTER-019", Disk(4 * M).put(0, M).put(3 * M, M))
def version(d): f.putbe(d[A], 512 + 24, 4, 0x20000); f.fix_head(d[A])
fix("vhd-chk-header-001", "VHD-CHK-HEADER-001", None, version)
fix("vhd-chk-header-002", "VHD-CHK-HEADER-002", None, lambda d: flip(d[A], 512 + 16 + 6, 2))      # Table Offset 1536 -> 1024
# ---- VHD: chains
def over(): return Disk(8 * M).put(0, 2 * M, "/parent").put(4 * M, 64 * K)
fix("vhd-val-parent-001", "VHD-VAL-PARENT-001", over(), files=P)
fix("vhd-val-parent-003", "VHD-VAL-PARENT-003", over(), files=("child/disk.vhd", "base/parent.vhd"))
fix("vhd-val-parent-005", "VHD-VAL-PARENT-005", over(), files=(A, "grund-\u00e9\u00e0\u00fc-\u0416\u03a9.vhd"))
fix("vhd-val-parent-008", "VHD-VAL-PARENT-008", Disk(8 * M).put(0, 2 * M, "/parent"), files=P)
def slots(d, edit): i = d[A]; s = f.slots(i); edit(i, s); [f.slot(i, k, x) for k, x in enumerate(s)]
def unknown(i, s):
    ku, ru = s[0], s[1]; at = struct.unpack(">Q", ru[16:])[0]; name = ".\\other.vhd".encode("utf-16-le"); i.put(at + 4096, name)
    s[0] = b"XXXX" + struct.pack(">IIIQ", 4096, len(name), 0, at + 4096); s[1] = ru[:4] + struct.pack(">I", 4096) + ru[8:]; s[2] = ku
fix("vhd-chk-parent-009", "VHD-CHK-PARENT-009", over(), lambda d: slots(d, unknown), files=(*P, "other.vhd"), decoys=("other.vhd",))
def empty(i, s): i.fill(struct.unpack(">Q", s[0][16:])[0], 4096); s[0] = bytes(24)
def alone_there(d): i = d["child/disk.vhd"]; s = f.slots(i); empty(i, s); [f.slot(i, k, x) for k, x in enumerate(s)]
FULL_PATH = {"vhd-val-parent-002": "base/parent.vhd", "vhdx-val-parent-010": "base/parent.vhdx"}      # the child holds a placeholder for the full path of this file (bases.FULL), and no other way to it
fix("vhd-val-parent-002", "VHD-VAL-PARENT-002", over(), files=(A, "base/parent.vhd"))
C3 = "vhd-val-parent-003"
fix("vhd-val-parent-010", "VHD-VAL-PARENT-010", Disk(8 * M).put(0, 2 * M, "/parent", C3).put(4 * M, 64 * K, "/image", C3), alone_there, files=("child/disk.vhd", "base/parent.vhd"), base=C3)
fix("vhd-val-parent-014", "VHD-VAL-PARENT-014", Disk(4 * M).put(0, 2 * M, "/base").put(256 * K, 512 * K, "/middle").put(512 * K, 512 * K), files=(A, "middle.vhd", "base.vhd"))
fix("vhd-grd-parent-015", "VHD-GRD-PARENT-015", None, files=(A, "other.vhd"))
fix("vhd-val-parent-016", "VHD-VAL-PARENT-016", Disk(4 * M).put(0, 4 * M, "/parent").put(M, 64 * K), files=P)
def repoint(d):
    i = d[A]; at = struct.unpack(">Q", f.slots(i)[0][16:])[0]; t = i.get(at, 64); k = t.index(b"parent.vhd"); i.put(at + k, b"second")
fix("vhd-dmg-parent-019", "VHD-DMG-PARENT-019", Disk(8 * M).put(0, 2 * M, "/parent"), repoint, files=(*P, "second.vhd"), decoys=("second.vhd",))
def closing(i, s): n = struct.unpack(">I", s[1][8:12])[0]; s[1] = s[1][:8] + struct.pack(">I", n + 2) + s[1][12:]
fix("vhd-val-parent-025", "VHD-VAL-PARENT-025", over(), lambda d: slots(d, closing), files=P)
# ---- VHD: sizes, split disks
fix("vhd-val-size-001", "VHD-VAL-SIZE-001", Disk(160 * G).put(0, 64 * K).put(160 * G - M, M))
fix("vhd-val-size-004", "VHD-VAL-SIZE-004", Disk(16 * M).put(6 * M, 2 * M).put(14 * M, 2 * M))
fix("vhd-val-size-009", "VHD-VAL-SIZE-009", Disk(5 * G).put(0, 64 * K).put(G, 64 * K).put(5 * G - M, M))
# made and read by Virtual PC 2004 SP1; each 32 bytes name their sector
SPLIT = b"".join(b"SPLIT6   SECTOR %012d..\r\n" % n * 16 for n in range(12288)); PIECES = ("split6.vhd", "split6.v01", "split6.v02")
def split(): return Disk(12308 * 512).raw(0, SPLIT)
fix("vhd-val-split-001", "VHD-VAL-SPLIT-001", split(), files=PIECES, given=True)
fix("vhd-dmg-split-002", "VHD-DMG-SPLIT-002", split().err(4093 * 512, 4099 * 512), files=PIECES[::2], given=True)

# ---- VHDX: block table
def two(size=8 * M): return Disk(size).put(0, M).put(2 * M, M)
def edit(fn, name=X): return lambda d: fn(d[name])
fix("vhdx-val-block-1m", "VHDX-VAL-METADATA-013 VHDX-VAL-METADATA-023", Disk(16 * M).put(0, M).put(3 * M, M).put(7 * M, 64 * K).put(15 * M, M), files=(X,))
fix("vhdx-val-bat-002", "VHDX-VAL-BAT-002", two(), edit(lambda i: [f.set_entry(i, k, v) for k, v in ((1, 1), (3, 3), (4, 2))]), files=(X,))
fix("vhdx-val-bat-004", "VHDX-VAL-BAT-004", Disk(8 * M).put(0, M, "/parent").put(3 * M, M, "/parent"), files=PX)
fix("vhdx-val-bat-005", "VHDX-VAL-BAT-005", Disk(8 * M).put(M, M, "/parent").put(M, 64 * K), edit(lambda i: f.set_entry(i, 0, 2)), files=PX)
def clear(i): at = f.entry(i, 4096) >> 20 << 20; i.fill(at + 512, 256)
fix("vhdx-val-bat-006", "VHDX-VAL-BAT-006", Disk(8 * M).put(0, 4 * M, "/parent").put(2 * M, M).put(3 * M, 64 * K), edit(clear), files=PX)
fix("vhdx-val-bat-008", "VHDX-VAL-BAT-008", Disk(4112 * M).put(4095 * M, 3 * M), files=(X,))
fix("vhdx-val-bat-009", "VHDX-VAL-BAT-009", Disk(4112 * M, 4096).put(4095 * M, 3 * M), files=(X,))
fix("vhdx-val-bat-010", "VHDX-VAL-BAT-010", Disk(4160 * M).put(4097 * M, M, "/parent").put(4097 * M, 4096), files=PX)
fix("vhdx-val-bat-012", "VHDX-VAL-BAT-012", Disk(8 * M - 512).put(0, M).put(7 * M, M - 512), files=(X,))
fix("vhdx-val-bat-013", "VHDX-VAL-BAT-013", Disk(4 * M).put(0, 4 * M), files=(X,))
def away(i): at = f.entry(i, 2) >> 20 << 20; i.move(at, M, 4104 * M); f.set_entry(i, 2, 4104 * M | 6)
fix("vhdx-val-bat-015", "VHDX-VAL-BAT-015", two(), edit(away), files=(X,))
FULL = 4033 * 64 * 64 * M
def exact(i): f.set_regions(i, [[g, at, 2 * M if g == f.BAT else n, need] for g, at, n, need in f.regions(i)])
fix("vhdx-val-bat-026", "VHDX-VAL-BAT-026", Disk(FULL).put(FULL - 64 * K, 64 * K), edit(exact), files=(X,))
fix("vhdx-val-bat-030", "VHDX-VAL-BAT-030", Disk(8 * M).put(0, M).put(3 * M, M), files=(X,))
def spare(i): at = i.length; i.fill(at, M); f.set_entry(i, 4096, at | 6)
fix("vhdx-val-bat-031", "VHDX-VAL-BAT-031", two(), edit(spare), files=(X,))
fix("vhdx-chk-bat-020", "VHDX-CHK-BAT-020", two().err(2 * M, M), edit(lambda i: f.set_entry(i, 2, f.entry(i, 2) & ~7 | 4)), files=(X,))
fix("vhdx-dmg-bat-017", "VHDX-DMG-BAT-017", two().err(2560 * K, 512 * K), edit(lambda i: i.cut((f.entry(i, 2) >> 20 << 20) + 512 * K)), files=(X,))
fix("vhdx-dmg-bat-021", "VHDX-DMG-BAT-021", Disk(8 * M).put(0, 4 * M, "/parent").err(0, 2 * M), edit(lambda i: i.fill(f.bat(i) + 16384, 4096)), files=PX)
# ---- VHDX: bitmaps
fix("vhdx-val-child-sectors", "VHDX-VAL-BAT-007 VHDX-VAL-BITMAP-001 VHDX-VAL-BITMAP-002",
    Disk(8 * M).put(0, 5 * M, "/parent").put(5 * M, M).every(M, 4096, 1536, 256).every(3 * M + 2560, 4096, 1536, 256), files=PX)
fix("vhdx-val-bitmap-003", "VHDX-VAL-BITMAP-003", Disk(8 * M, 4096).put(0, 2 * M, "/parent").every(0, 32 * K, 12 * K, 32), files=PX)
fix("vhdx-val-bitmap-004", "VHDX-VAL-BITMAP-004", Disk(32 * M).put(0, 32 * M, "/parent").every(0, 1024, 512, 32 * K), files=PX)
# ---- VHDX: identifier and headers
def h(i, at, seq=None, guid=None):
    if seq is not None: f.putle(i, at + 8, 8, seq)
    if guid is not None: i.put(at + 48, guid.bytes_le)
    f.fix_header(i, at)
NONE = uuid.UUID(int=0); H1, H2 = f.HEADERS; ONE = "vhdx-val-log-001"
def one(): return Disk(8 * M).put(0, M, seed=ONE)
def big(i): g = uuid.UUID(bytes_le=i.get(H2 + 48, 16)); h(i, H1, 0x7FFFFFFFFFFFFFFF, NONE); h(i, H2, 0x8000000000000000, g)
def first(i): g = uuid.UUID(bytes_le=i.get(H2 + 48, 16)); s = f.le(i, H2 + 8, 8); h(i, H2, s, NONE); h(i, H1, s + 1, g)
fix("vhdx-val-header-001", "VHDX-VAL-HEADER-001", one(), edit(big), files=(X,), base=ONE, log=True)
fix("vhdx-val-header-006", "VHDX-VAL-HEADER-006", one(), edit(first), files=(X,), base=ONE, log=True)
fix("vhdx-val-header-002", "VHDX-VAL-HEADER-002", two(), edit(lambda i: i.put(H1, i.get(H2, 4096))), files=(X,))
fix("vhdx-dmg-header-003", "VHDX-DMG-HEADER-003", two(), edit(lambda i: i.fill(H1 if f.current(i) == H2 else H2, 4096)), files=(X,))
def newer(i): f.putle(i, H1 + 66, 2, 2); f.fix_header(i, H1); f.putle(i, H2 + 66, 2, 2); f.fix_header(i, H2)
fix("vhdx-chk-header-005", "VHDX-CHK-HEADER-005", None, edit(newer), files=(X,))
fix("vhdx-chk-ident-003", "VHDX-CHK-IDENT-003", None, edit(lambda i: i.put(0, b"notavhdx")), files=(X,), base="vhdx-val-ident-002")
fix("vhdx-dmg-ident-005", "VHDX-DMG-IDENT-005", None, edit(lambda i: i.cut(67584)), files=(X,))
fix("vhdx-val-ident-006", "VHDX-VAL-IDENT-006", Disk(8 * M).put(0, M), files=(X,), last=True)
# ---- VHDX: logs. The ones without an edit were left by Windows when the machine lost its power.
LB = "vhdx-log-base"; SEQ = 0x5A3C000000000010
def lb(*blocks): d = Disk(8 * M); [d.put(b * M, M, seed=LB) for b in blocks]; return d
def bats(i, *blocks, swap=False):
    """the first sector of the block table with only these blocks; swap: blocks 0 and 1 name each other's place"""
    s = bytearray(4096)
    for b in blocks: struct.pack_into("<Q", s, 8 * b, f.entry(i, {0: 1, 1: 0}.get(b, b) if swap else b))
    return bytes(s)
def pend(i, place, *es, guid=GUID, headers=f.HEADERS):
    """empties the log, puts the sector `place` where the table stands (None: leaves it), writes the entries (log offset, sequence, tail, updates, more) and names them in the headers"""
    base, n = f.log_place(i); i.fill(base, n); i.put(base, bytes(1)); t = f.bat(i); raws = []
    for at, seq, tail, up, *more in es:
        m = {"flushed": i.length, "last": i.length, "guid": guid, **(more[0] if more else {})}
        raw = bytearray(f.log_entry(SEQ + seq, tail, m["guid"], m["flushed"], m["last"], [(t + a if a < M else a, w) for a, w in up])); f.put_log(i, at, bytes(raw)); raws.append(raw)
    if place is not None: i.put(t, place)
    if guid: f.header(i, 48, guid.bytes_le, headers)
def log(name, disk, fn, **more): fix("vhdx-" + name, "VHDX-" + name.upper(), disk, edit(fn) if fn else None, files=more.pop("files", (X,)), base=more.pop("base", LB), log=True, **more)
ALL = (0, 1, 2, 7)
log("val-log-001", one(), None, base=ONE)
log("val-log-002", Disk(G).put(0, 2 * M).put(600 * M, M), None, base="vhdx-val-log-002")
d = Disk(512 * M); [d.put(b * M, 4096) for b in range(128)]; log("val-log-007", d, None, base="vhdx-val-log-007")
log("val-log-014", Disk(G).put(0, M).put(511 * M, M), None, base="vhdx-val-log-014")
d = Disk(512 * M); [d.put(b * M, 4096) for b in range(200)]; log("val-log-035", d, None, base="vhdx-val-log-035")
STALE = content.stream("stale", "/an older table sector", 0, 4096, 2)
def l3(i): b = bats(i, *ALL); pend(i, bats(i, 7), (0, 0, 0, [(f.entry(i, 0) - 6 + 4096, STALE)]), (8192, 1, 8192, [(0, b)]))
log("val-log-003", lb(*ALL), l3)
def l5(i): b = bats(i, *ALL); s = bats(i, *ALL, swap=True); pend(i, bats(i, 7), (0, 0, 0, [(0, s)]), (32768, 16, 32768, [(0, b)]))
log("val-log-005", lb(*ALL), l5)
def l9(i):
    b = [bats(i, 0, 7), bats(i, 0, 1, 7), bats(i, *ALL)]; pend(i, bats(i, 7), *[(8192 * k, k, 0, [(0, x)]) for k, x in enumerate(b)])
    at = f.log_place(i)[0] + 2 * 8192 + 4096; i.fill(at + 512, 4096 - 512)
log("val-log-009", lb(0, 1, 7), l9)
def l11(i): s = bats(i, *ALL, swap=True); pend(i, None, (0, 0, 0, [(0, s)]), guid=NONE); b = f.log_entry(SEQ, 0, GUID, i.length, i.length, [(f.bat(i), s)]); f.put_log(i, 0, b)
log("val-log-011", lb(*ALL), l11)
def l12(i): b = bats(i, *ALL); s = bats(i, *ALL, swap=True); pend(i, bats(i, 7), (0, 0, 0, [(0, b)]), (8192, 4096, 8192, [(0, s)], {"guid": OTHER}))
log("val-log-012", lb(*ALL), l12)
fix("vhdx-val-header-second-current", "VHDX-VAL-HEADER-006", lb(*ALL), edit(lambda i: pend(i, bats(i, 7), (0, 0, 0, [(0, bats(i, *ALL))]), headers=(H2,))), files=(X,), base=LB, log=True)
def l16(i):
    b = i.copy(); r = f.replay(b); t = f.bat(i); after = r.get(t, 4096); pend(i, bytes(4096), (0, 0, 0, [(4096, 4096), (0, after)])); f.set_entry(i, 600, f.entry(r, 600))
log("val-log-016", Disk(G).put(0, 2 * M, seed="vhdx-val-log-002"), l16, base="vhdx-val-log-002")
log("val-log-017", lb(*ALL), lambda i: pend(i, bats(i, 7), (0, 0, 0, [(4096 * k, 4096) for k in range(1, 127)] + [(0, bats(i, *ALL))])))
log("val-log-018", lb(*ALL), lambda i: pend(i, bats(i, 7), (0, 0, 0, [(0, bats(i, 0, 7))]), (8192, 1, 0, []), (12288, 2, 0, [(0, bats(i, *ALL))])))
def l20(i):
    at, n = f.item_at(i, f.SIZE); s = at // 4096 * 4096; new = i.get(s, 4096); pend(i, None, (0, 0, 0, [(s, new)])); f.putle(i, at, 8, 4 * M)
log("val-log-020", lb(*ALL), l20)
def l21(d):
    i = d["parent.vhdx"]; b = i.get(f.bat(i), 4096); pend(i, bytes(4096), (0, 0, 0, [(0, b)]))
fix("vhdx-val-log-021", "VHDX-VAL-LOG-021", Disk(8 * M).put(0, M, "/parent", "vhdx-val-bat-004").put(3 * M, M, "/parent", "vhdx-val-bat-004"), l21, files=PX, base="vhdx-val-bat-004", log=True)
log("val-log-022", Disk(8 * M), lambda i: i.cut(f.active(i)[-1][4]), base=ONE)
def l24(i): b = bats(i, *ALL); pend(i, bats(i, 0), (0, 0, 0, [(0, b)])); i.cut(6 * M + 512 * K)
log("dmg-log-024", None, l24)
def l26(i):
    at = f.entry(i, 7) - 6; body = i.get(at, M); assert at == 7 * M; b = bytearray(bats(i, *ALL)); struct.pack_into("<Q", b, 56, M | 6)
    f.header(i, 72, struct.pack("<Q", at)); i.put(M, body); pend(i, bats(i, 0), (0, 0, 0, [(0, bytes(b))]))
log("val-log-026", lb(*ALL), l26)
log("val-log-027", lb(*ALL), lambda i: f.header(i, 64, struct.pack("<H", 1)))
def l28(i): pend(i, bats(i, 7), (0, 0, 0, [(0, bats(i, *ALL))])); f.header(i, 64, struct.pack("<H", 1))
log("chk-log-028", None, l28)
def l38(i): pend(i, bats(i, 7), (0, 0, 0, [(0, bats(i, *ALL))])); at = f.log_place(i)[0] + 4; i.put(at, bytes(b ^ 0xFF for b in i.get(at, 4)))
log("chk-log-038", None, l38)
def l39(i): pend(i, bats(i, 7), (0, 0, 0, [(0, bats(i, *ALL))])); at = f.log_place(i)[0]; i.put(at + 64, b"copy"); i.put(at, f.summed(i.get(at, 8192)))
log("chk-log-039", None, l39)
log("val-log-045", lb(*ALL), lambda i: pend(i, bats(i, 7), (0, 0, 0, [(0, bats(i, 0, 7))], {"flushed": 16 * M, "last": 16 * M}), (8192, 1, 0, [(0, bats(i, *ALL))])))
def hc4(i):
    c = f.current(i); s = bats(i, *ALL, swap=True); pend(i, None, (0, 0, 0, [(0, s)]), headers=(c,)); i.put(c + 4, bytes(b ^ 0xFF for b in i.get(c + 4, 4)))
fix("vhdx-chk-header-004", "VHDX-CHK-HEADER-004", lb(*ALL), edit(hc4), files=(X,), base=LB)
# ---- VHDX: metadata
UNKNOWN = uuid.UUID("7e2c1a5d-0f9b-614e-a7d3-2f8c4b6e9a10")
fix("vhdx-val-metadata-003", "VHDX-VAL-METADATA-003", Disk(16 * M).put(0, M).put(15 * M, M), edit(lambda i: f.set_items(i, f.items(i)[::-1])), files=(X,))
def extra(i, flags, n=16, off=0x11000):
    if n: i.put(f.region(i, f.META) + off, b"\xa5" * n)
    f.set_items(i, [f.item(UNKNOWN, off if n else 0, n, flags), *f.items(i)])
fix("vhdx-chk-metadata-006", "VHDX-CHK-METADATA-006", None, edit(lambda i: extra(i, 4)), files=(X,))
fix("vhdx-val-metadata-007", "VHDX-VAL-METADATA-007", two(), edit(lambda i: extra(i, 0)), files=(X,))
fix("vhdx-val-metadata-012", "VHDX-VAL-METADATA-012", two(), edit(lambda i: extra(i, 0, 0)), files=(X,))
def user(i): i.put(f.region(i, f.META) + 0x11000, struct.pack("<Q", 4 * M)); f.set_items(i, [f.item(f.SIZE, 0x11000, 8, 1), *f.items(i)])
fix("vhdx-val-metadata-008", "VHDX-VAL-METADATA-008", two(), edit(user), files=(X,))
def ghost(i): m = f.region(i, f.META); i.put(m + 0x11000, struct.pack("<II", 2 * M, 0)); i.put(m + 32 + 32 * len(f.items(i)), f.item(f.PARAMS, 0x11000, 8, 4))
fix("vhdx-val-metadata-025", "VHDX-VAL-METADATA-025", two(), edit(ghost), files=(X,))
fix("vhdx-dmg-metadata-015", "VHDX-DMG-METADATA-015", None, edit(lambda i: i.fill(f.region(i, f.META) + 64 * K, 4096)), files=(X,))
fix("vhdx-dmg-metadata-024", "VHDX-DMG-METADATA-024", None, edit(lambda i: i.fill(f.region(i, f.META), 4096)), files=(X,))
fix("vhdx-val-metadata-020", "VHDX-VAL-METADATA-020", Disk(64 * T).put(0, 64 * K).put(5 * G, 64 * K).put(3 * T, 64 * K).put(64 * T - 64 * K, 64 * K), files=(X,))
fix("vhdx-val-metadata-021", "VHDX-VAL-METADATA-021", Disk(8 * M, 4096).put(0, M).put(3 * M, 4096).put(7 * M, M), files=(X,))
fix("vhdx-val-metadata-029", "VHDX-VAL-METADATA-029", two(), edit(lambda i: f.set_items(i, [e for e in f.items(i) if e[:16] != f.PHYSICAL.bytes_le])), files=(X,))
fix("vhdx-val-metadata-030", "VHDX-VAL-METADATA-030", two(), edit(lambda i: f.set_items(i, [e[:24] + struct.pack("<II", 2, 0) if e[:16] == f.PHYSICAL.bytes_le else e for e in f.items(i)])), files=(X,))
# ---- VHDX: chains
def kid(): return Disk(8 * M).put(0, M, "/parent").put(3 * M, M, "/parent").put(5 * M, 64 * K)
fix("vhdx-chk-parent-001", "VHDX-CHK-PARENT-001", None, edit(lambda i: f.put_locator(i, f.build_locator(f.locator(i), OTHER))), files=PX)
def mixed(i): p = f.locator(i); p = [p[2], p[0], p[4], p[1], p[3]]; f.put_locator(i, f.build_locator(p, order=[9, 0, 7, 2, 5, 4, 1, 8, 3, 6], gap=6))
fix("vhdx-val-parent-004", "VHDX-VAL-PARENT-004", kid(), edit(mixed), files=PX)
fix("vhdx-val-parent-005", "VHDX-VAL-PARENT-005", Disk(8 * M).put(0, M, "/parent").put(5 * M, 64 * K), files=(X, "grund-\u00e9\u00e0-\u0416\u03a9-\U0001d11e.vhdx"))
fix("vhdx-dmg-parent-006", "VHDX-DMG-PARENT-006", None, files=PX)
fix("vhdx-val-parent-008", "VHDX-VAL-PARENT-008", kid(), edit(lambda i: f.header(i, 16, OTHER.bytes_le), "parent.vhdx"), files=PX)
fix("vhdx-val-parent-009", "VHDX-VAL-PARENT-009", Disk(8 * M).put(0, M, "/parent").put(5 * M, 64 * K), files=("child/disk.vhdx", "base/parent.vhdx", "child/parent.vhdx"), decoys=("child/parent.vhdx",))
fix("vhdx-val-parent-010", "VHDX-VAL-PARENT-010", Disk(8 * M).put(0, M, "/parent").put(3 * M, M, "/parent").put(4 * M, 64 * K), files=(X, "base/parent.vhdx"))
fix("vhdx-val-parent-012", "VHDX-VAL-PARENT-012", Disk(8 * M).put(0, 3 * M, "/base").put(M, 512 * K, "/middle").put(4 * M, M, "/middle").put(M + 256 * K, 512 * K).put(6 * M, M), files=(X, "middle.vhdx", "base.vhdx"))
fix("vhdx-val-parent-014", "VHDX-VAL-PARENT-014", Disk(64 * M).put(0, 2 * M, "/parent").put(40 * M, 2 * M, "/parent").put(41 * M, 64 * K).put(60 * M, M), files=PX)
fix("vhdx-val-parent-015", "VHDX-VAL-PARENT-015", Disk(8 * M - 256 * K).put(0, M, "/parent").put(7 * M, 768 * K, "/parent").put(3 * M, M).put(7 * M + 512 * K, 4096), files=PX)
def alone(i): at, _ = f.item_at(i, f.PARAMS); f.putle(i, at + 4, 4, f.le(i, at + 4, 4) & ~2)
fix("vhdx-val-parent-017", "VHDX-VAL-PARENT-017", Disk(8 * M).put(5 * M, M), edit(alone), files=PX, decoys=("parent.vhdx",))
def twice(i): p = f.locator(i); k = [a for a, _ in p].index("relative_path"); f.put_locator(i, f.build_locator([*p[:k + 1], ("relative_path", ".\\nowhere.vhdx"), *p[k + 1:]]))
fix("vhdx-val-parent-018", "VHDX-VAL-PARENT-018", kid(), edit(twice), files=PX)
fix("vhdx-val-parent-019", "VHDX-VAL-PARENT-019", kid(), edit(lambda i: f.put_locator(i, f.build_locator([(a, b.upper() if a == "parent_linkage" else b) for a, b in f.locator(i)]))), files=PX)
fix("vhdx-val-parent-020", "VHDX-VAL-PARENT-020", Disk(10 * M).put(0, M, "/parent").put(7 * M, M, "/parent").put(5 * M, 64 * K), files=PX)
# ---- VHDX: region table
fix("vhdx-chk-region-003", "VHDX-CHK-REGION-003", None, edit(lambda i: [flip(i, t + 16 + 32 * k + 16 + 2, 0x10) for t in f.TABLES for k, r in enumerate(f.regions(i)) if r[0] == f.BAT]), files=(X,))
fix("vhdx-dmg-region-001", "VHDX-DMG-REGION-001", two(), edit(lambda i: i.fill(f.TABLES[0], 64 * K)), files=(X,))
def more(i, need): at = i.length; i.put(at, content.stream("a region", "/unknown region", 0, M, 2)); f.set_regions(i, [[UNKNOWN, at, M, need], *f.regions(i)])
fix("vhdx-val-region-007", "VHDX-VAL-REGION-007", two(), edit(lambda i: more(i, 0)), files=(X,))
fix("vhdx-chk-region-008", "VHDX-CHK-REGION-008", None, edit(lambda i: more(i, 1)), files=(X,))
fix("vhdx-val-region-009", "VHDX-VAL-REGION-009", Disk(16 * M).put(0, M).put(9 * M, M), files=(X,))
def behind(i): m, b = f.region(i, f.META), f.bat(i); at = i.length; i.move(m, M, at); i.move(b, M, at + M); f.set_regions(i, [[f.META, at, M, 1], [f.BAT, at + M, M, 1]])
fix("vhdx-val-region-010", "VHDX-VAL-REGION-010", two(), edit(behind), files=(X,))
fix("vhdx-dmg-region-012", "VHDX-DMG-REGION-012", None, edit(lambda i: i.cut(3 * M)), files=(X,))
STRICT = """vhd-dmg-bat-022 vhd-grd-bat-023 vhd-dmg-bat-024 vhd-dmg-bat-028 vhd-dmg-bat-029 vhdx-chk-bat-020 vhdx-dmg-bat-017 vhdx-dmg-bat-021 vhd-dmg-split-002""".split()   # refused by Windows; a reader may read the rest
PENDING = [s for s, x in FIX.items() if x.get("log") and x["disk"] and s not in ("vhdx-val-log-011", "vhdx-val-log-027")]    # a log that waits
OPENS = {   # refused by Windows; what a reader finds that opens the disk all the same
    "vhd-grd-parent-015": Disk(8 * M).err(0, 8 * M),
    "vhdx-chk-parent-001": Disk(8 * M).err(0, 8 * M).put(5 * M, 64 * K), "vhdx-dmg-parent-006": Disk(8 * M).err(0, 8 * M).put(5 * M, 64 * K)}
MAY_REFUSE = {s: "the log waits, and a reader that does not replay logs may refuse the disk; the state from before the replay is wrong" for s in PENDING} | {
    "vhd-val-split-001": "Windows itself does not open split disks"}    # disks that read as listed and that a reader may refuse, with the reason
UNSAID = {"vhdx-val-bat-002": [(M, M)], "vhd-dmg-split-002": [(8191 * 512, 512)]}   # bytes that no source gives a value
WHY = {"vhdx-val-bat-002": "its block is in the state UNDEFINED, for which the format allows any data", "vhd-dmg-split-002": "sector 8191, whose data is in the last piece while its bitmap is in the missing one"}   # why not
READ = {"vhd-val-split-001": ", which converted it to a fixed disk with every sector as written",     # how the reference reader took it, where "the data that was written" does not say it
        "vhdx-val-log-022": ", which replayed the log and gave zeros for the whole disk, as the listing has them"}
TOLD = ("vhd-val-split-001", "vhd-dmg-split-002", "vhd-chk-footer-007", "vhdx-val-bat-002", "vhdx-val-log-022", "vhdx-val-log-045", "vhdx-val-header-002", "vhdx-dmg-region-001")   # the readme has the record's notes too
def prepare(work):
    """the content that is a file of its own, then every list of runs in order"""
    inner = open(work + "/open/inner.vhd", "rb").read(); last = open(work + "/make/inner-1m.vhd", "rb").read()
    for s, x in FIX.items():
        if x.get("inner"): x["disk"].raw(0, inner)
        if x.get("magic"): x["disk"].raw(0, b"vhdxfile" + content.stream(s, "/image", 8, 504, 2))
        if x.get("last"): x["disk"].raw(7 * M, last)
        if x["disk"]: x["disk"].done(s)
    for s, d in OPENS.items(): d.done(s)
