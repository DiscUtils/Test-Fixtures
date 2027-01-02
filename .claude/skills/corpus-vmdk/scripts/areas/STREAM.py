"""Area STREAM: compressed grains, markers, footer. qemu-img writes the directory and tables in front without markers (128 sectors before the first grain), and no footer."""
import zlib
from designs import *
D, T = "disk.vmdk", 64 * K
def grain(k): return (k * T, T, "/image")
def compressed(i): assert i.get(0, 4) == b"KDMV" and f.key(i, "createType") == "streamOptimized" and f.field(i, "flags") >> 16 == 3 and f.field(i, "compressAlgorithm") == 1

# ---- three grains of qemu-img: one that compresses, one that does not, one whose 12 header bytes need one more sector
SPILL = 336                                     # bytes that do not compress, the rest of the grain zeros
base("vmdk-val-stream", ("convert", D, 4 * M, STREAM, [grain(0), (T, T, "/image", 1), (4 * T, SPILL, "/image", 1), grain(40)]))
def stream(files):
    i = files[D]; compressed(i); z = [f.packed(i, g) for g in (0, 1, 4, 40)]
    assert all(f.marker(i, f.gte(i, g))[0] == g * 128 and zlib.decompress(b) for g, b in zip((0, 1, 4, 40), z)) and f.gte(i, 2) == 0                    # STREAM-001
    assert all(b[:1] == b"\x78" and zlib.adler32(zlib.decompress(b)) == int.from_bytes(b[-4:], "big") for b in z)                                    # STREAM-002
    assert len(z[1]) > T and f.gte(i, 4) - f.gte(i, 1) == 129                                                                                         # STREAM-003
    assert -(-len(z[2]) // 512) < -(-(len(z[2]) + 12) // 512) == f.gte(i, 40) - f.gte(i, 4), len(z[2])                                               # STREAM-011
fix("vmdk-val-stream", [f"VMDK-VAL-STREAM-{n}" for n in ("001", "002", "003", "011")], {D: "image"}, Disk(4 * M).put(0, T).hard(T, T).hard(4 * T, SPILL).put(40 * T, T), stream,
    {"VMDK-VAL-STREAM-001": "inflate_at_0|inflate_at_16|inflate_next_sector", "VMDK-VAL-STREAM-002": "raw_deflate", "VMDK-VAL-STREAM-003": "size_capped", "VMDK-VAL-STREAM-011": "sectors_from_size"})

# ---- grains in the order in which the threads of vmdk-convert were done
SLOW = range(0, 64, 2)                          # text, which takes the longest to compress; between them grains of one byte
MIXED = [r for g in range(64) for r in ([grain(g)] if g in SLOW else [(g * T, bytes([g]) * T)])]
def places(i): return [f.gte(i, g) for g in range(64)]
def unordered(i): p = places(i); return p != sorted(p)
base("vmdk-val-stream-005", ("vmdk-convert", D, 4 * M, ["--noreorder", "-n", "8"], MIXED, unordered))
def threads(files): i = files[D]; compressed(i); assert unordered(i) and all(f.marker(i, s)[0] == g * 128 for g, s in enumerate(places(i)))
def mixed():
    d = Disk(4 * M)
    for g in range(64): d.put(g * T, T) if g in SLOW else d.raw(g * T, bytes([g]) * T)
    return d
fix("vmdk-val-stream-005", ["VMDK-VAL-STREAM-005"], {D: "image"}, mixed(), threads, {"VMDK-VAL-STREAM-005": "walk,ascending|walk,in_file_order|grains_in_order"})

# ---- the directory and both tables behind their markers, as the specification orders them
base("vmdk-val-stream-006", ("convert", D, 64 * M, STREAM, [grain(0), grain(512)]))
def markers(files):
    i = files[D]; gd = f.field(i, "gdOffset"); t = [f.gd(i, 0), f.gd(i, 1)]; g = [f.gte(i, 0), f.gte(i, 512)]; out = []; table = lambda s: f.u32(s).ljust(2048, b"\0")
    assert gd < 30 and max(t) + 4 <= 30 and min(g) >= f.field(i, "overHead") == 128
    out.append(f.fill(i, f"old grain directory of {D}", "entries", gd * 512, 512)); out += [f.fill(i, f"old grain table {k} of {D}", "entries", s * 512, 2048) for k, s in enumerate(t)]
    for s, name, raw in ((30, "directory marker", f.as_marker(1, 2)), (31, "grain directory", (f.u32(33) + f.u32(38)).ljust(512, b"\0")), (32, "marker of table 0", f.as_marker(4, 1)), (33, "grain table 0", table(g[0])),
                         (37, "marker of table 1", f.as_marker(4, 1)), (38, "grain table 1", table(g[1]))): out.append(f.put(i, f"{name} of {D}", "the sector" if len(raw) == 512 else "the table", s * 512, raw))
    return out + [f.set_field(i, D, "gdOffset", 31)]
def marked(files): i = files[D]; compressed(i); assert f.field(i, "gdOffset") == 31 and f.marker(i, 30) == (1, 0, 2) and all(f.marker(i, f.gd(i, k) - 1) == (4, 0, 1) for k in (0, 1)) and f.marker(i, f.gte(i, 512))[0] == 65536
fix("vmdk-val-stream-006", ["VMDK-VAL-STREAM-006"], {D: "image"}, Disk(64 * M).put(0, T).put(32 * M, T), marked, {"VMDK-VAL-STREAM-006": "skips_marker_at_table|table_is_marker"}, edit=markers)

# ---- three grains, and something wrong with the one in the middle
def three(hard=0): return Disk(3 * T).put(0, T).put(T, T).put(2 * T, T) if not hard else Disk(3 * T).put(0, T).hard(T, hard).put(2 * T, T)
def bad(): return three().err(T, T)
def middle(name, edit, check, mistakes, **more):
    """a broken case over the base of three grains that compress; edit(image, file offset of grain 1's marker)"""
    c = "VMDK-" + name.upper(); slug = c.lower(); base(slug, ("convert", D, 3 * T, STREAM, [grain(0), grain(1), grain(2)]))
    def both(files): i = files[D]; compressed(i); assert all(f.marker(i, f.gte(i, g))[0] == g * 128 for g in (0, 2)); check(i, f.gte(i, 1) * 512)
    fix(slug, [c], {D: "image"}, bad(), both, {c: mistakes}, edit=lambda files: edit(files[D], f.gte(files[D], 1) * 512), before=three(), **more)
middle("dmg-stream-009", lambda i, at: [f.fill(i, f"first sector of grain 1 of {D}", "marker and data", at, 512)], lambda i, at: None if at and i.get(at, 512) == bytes(512) else 1 / 0, "empty_marker_is_zero|bad_grain_fails_table")
middle("grd-stream-004", lambda i, at: [f.put(i, f"marker of grain 1 of {D}", "size", at + 8, f.u32(4294967280))], lambda i, at: None if f.marker(i, at // 512)[:2] == (128, 4294967280) else 1 / 0, "short_read_is_fine|allocates_size")
def adler(i, at): n = f.marker(i, at // 512)[1]; last = i.get(at + 12 + n - 1, 1); return [f.put(i, f"compressed data of grain 1 of {D}", "last byte of the Adler-32", at + 12 + n - 1, bytes([last[0] ^ 1]))]
def sound_but(i, at): b = f.packed(i, 1); z = zlib.decompressobj(-15); d = z.decompress(b[2:]); assert z.eof and len(d) == T and zlib.adler32(d) ^ int.from_bytes(b[-4:], "big") == 1
middle("chk-stream-010", adler, sound_but, "no_adler", lenient={T: (T, three())}, lenient_by={"VMDK-CHK-STREAM-010": "no_adler"})

# ---- an unknown metadata marker with one sector behind it, in the place of a grain
base("vmdk-chk-stream-007", ("convert", D, 3 * T, STREAM, [grain(0), (T, 700, "/image", 1), grain(2)]))
def unknown(files): i = files[D]; at = f.gte(i, 1); assert f.gte(i, 2) == at + 2; return [f.put(i, f"marker of grain 1 of {D}", "the sector", at * 512, f.as_marker(1, 5)), f.put(i, f"entry 1 of grain table 0 of {D}", "sector", f.gte_at(i, 1), f.u32(0))]
def unknown_check(files): i = files[D]; at = f.gte(i, 2) - 2; compressed(i); assert f.gte(i, 1) == 0 and f.marker(i, at) == (1, 0, 5) and f.marker(i, at + 1)[1]
fix("vmdk-chk-stream-007", ["VMDK-CHK-STREAM-007"], {D: "image"}, three().zero(T, T), unknown_check, {"VMDK-CHK-STREAM-007": "walk,payload_is_grain"}, edit=unknown, before=three(700),
    may_refuse="a reader that walks the markers and does not know type 5 may stop with an error at the marker")

# ---- a stream that ended before its last table: a directory at the end is promised, and none is there
base("vmdk-dmg-stream-008", ("convert", D, 64 * M, STREAM, [grain(0), (T, 1872, "/image", 1), (512 * T, b"\x33" * T)]))      # the last one fits in a sector: 1024 bytes before the end is the table's last sector
def unfinished(files):
    i = files[D]; gd = f.field(i, "gdOffset"); t = [f.gd(i, 0), f.gd(i, 1)]; g, old, last = (f.gte(i, k) for k in (0, 1, 512)); assert last == old + 5
    out = [f.put(i, f"marker of grain 1 of {D}", "the sector: the marker of table 0", old * 512, f.as_marker(4, 1)), f.put(i, f"data of grain 1 of {D}", "grain table 0", (old + 1) * 512, f.u32(g).ljust(2048, b"\0"))]
    out += [f.fill(i, f"grain directory of {D}", "entries", gd * 512, 512), *(f.fill(i, f"front table {k} of {D}", "entries", s * 512, 2048) for k, s in enumerate(t)), f.set_field(i, D, "gdOffset", f.AT_END)]
    return out + [f.cut(i, D, last * 512 + -(-(12 + f.marker(i, last)[1]) // 512) * 512)]
def unfinished_check(files):
    i = files[D]; g = f.field(i, "overHead"); n = f.marker(i, g)[1]; t = g + -(-(12 + n) // 512); assert f.field(i, "gdOffset") == f.AT_END and f.marker(i, t) == (4, 0, 1) and f.le(i, (t + 1) * 512, 4) == g
    last = t + 5; assert f.marker(i, last)[0] == 65536 and i.length == last * 512 + -(-(12 + f.marker(i, last)[1]) // 512) * 512 and i.get(i.length - 1024, 4) != b"KDMV"
fix("vmdk-dmg-stream-008", ["VMDK-DMG-STREAM-008"], {D: "image"}, Disk(64 * M).put(0, T).raw(32 * M, b"\x33" * T).skip(32 * M + T, 32 * M - T), unfinished_check, {"VMDK-DMG-STREAM-008": "footer_unchecked|no_footer_is_empty"}, edit=unfinished,
    before=Disk(64 * M).put(0, T).hard(T, 1872).raw(32 * M, b"\x33" * T), refuses=True, lenient_by={"VMDK-DMG-STREAM-008": "walk"})
