#!/usr/bin/env python3
"""Tests of the UDF field editor (udfedit.py), of the checker's verdicts (phase2.py, rules.md section 3) and of the tally
(tools/corpus/common/tally_udf.py), on small volumes that mkudffs writes into a temporary folder. No virtual machine.
Every expectation about udfinfo is read from its source (udfinfo/readdisc.c, main.c of 2.3), not from a run.
Run in WSL as root with the pinned udftools on PATH: python3 .claude/skills/corpus-udf/scripts/tests/test_udf.py   (exit 1 on a failure)"""
import binascii
import os
import shutil
import struct
import subprocess
import sys
import types
import tempfile
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
TOOLS = SCRIPTS.parents[3] / "tools" / "corpus"
sys.path[:0] = [str(TOOLS / "phase2"), str(TOOLS / "common")]
sys.path.insert(0, str(SCRIPTS))
import envlib as el  # noqa: E402
import recipesteps as rs  # noqa: E402
import recordedits as re_  # noqa: E402
import tally  # noqa: E402
import tally_udf as tu  # noqa: E402

el.use("udf")
p2 = sys.modules["corpus_phase2_udf"]
tmp = Path(tempfile.mkdtemp(prefix="udf-test-"))
failures = 0


def check(cond, what, seen=""):
    global failures
    print(f"{'ok  ' if cond else 'FAIL'} {what}{'' if cond else ': ' + str(seen)[:600]}")
    failures += 0 if cond else 1


def make(name, *opts, mib=4):
    p = tmp / f"{name}.img"
    with open(p, "wb") as f:
        f.truncate(mib << 20)
    r = subprocess.run(["mkudffs", "--utf8", "--uuid=0123456789abcdef", *opts, str(p)], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"mkudffs {name}: {r.stderr}")
    return p


def clone(p, name):
    q = tmp / f"{name}.img"
    shutil.copyfile(p, q)
    return q


def edit(p, *args, code=0):
    r = subprocess.run([sys.executable, str(SCRIPTS / "udfedit.py"), str(p), *map(str, args)], capture_output=True, text=True)
    if r.returncode != code:
        check(False, f"udfedit {' '.join(map(str, args))[:80]} exits {code}", (r.returncode, r.stderr))
    return r.stdout


def differing(a, b):
    a, b = a.read_bytes(), b.read_bytes()
    return [i for i in range(min(len(a), len(b))) if a[i] != b[i]] if a != b else []


def info(p):
    r = subprocess.run(p2.info_argv(el, str(p), volume(p)), capture_output=True, text=True, env={**os.environ, "LC_ALL": "C.UTF-8"})
    out = (r.stdout + r.stderr).splitlines()
    return p2.verdict(el, r.returncode, out), " / ".join(x for x in out if x.startswith("udfinfo:"))


def volume(p):
    return tu.facts(str(p))["volume"]


def cases(p):
    f = tu.facts(str(p))
    return {c for c in tally.match(f, tally.load_rules("udf"), tu.VOLUME_PREFIXES)}


def poke(p, off, data):
    with open(p, "r+b") as f:
        f.seek(off)
        f.write(data)


B = 2048
hd = make("hd", "--blocksize=2048", "--media-type=hd", "--udfrev=0x0201")
vol = tu.Volume(tu.Disk(str(hd)))
main_pvd = next(r["block"] for r in vol.sequences["main"]["seq"] if r["name"] == "pvd")
res_pvd = next(r["block"] for r in vol.sequences["reserve"]["seq"] if r["name"] == "pvd")
lvid = vol.lvids[-1]["block"]
fsd = vol.fsd["physical"]

# -- the editor: tag parts apart, one copy or both
# the checksum covers the CRC field: a new CRC makes the old checksum wrong; with nothing recomputed the checksum stays right
for tag, want in (("none", (True, False)), ("crc", (False, True)), ("checksum", (True, False)), ("both", (True, True))):
    q = clone(hd, "tag-" + tag)
    edit(q, "set", "main:pvd", "--tag", tag, "interchange=3")
    d = q.read_bytes()[main_pvd * B:(main_pvd + 1) * B]
    ok = (tu.tag_checksum(d) == d[4], tu.crc16(d[16:16 + struct.unpack_from("<H", d, 10)[0]]) == struct.unpack_from("<H", d, 8)[0])
    check(ok == want, f"set --tag {tag}: checksum, CRC right = {want}", ok)
    check(all(main_pvd * B <= i < (main_pvd + 1) * B for i in differing(hd, q)), f"set main:pvd --tag {tag} leaves the reserve copy", "")
q = clone(hd, "both")
edit(q, "set", "both:pvd", "--tag", "both", "volume_ident=8:changed")
check({i // B for i in differing(hd, q)} == {main_pvd, res_pvd}, "set both:pvd changes the two copies and nothing else")
check(volume(q)["udf:pvd.volume_ident"] == "changed", "the tally reads the new identifier")
check("udf:vds.reserve_volume_ident" not in volume(q), "equal copies: no identifier of the reserve one")
edit(q, "set", "main:pvd", "--tag", "both", "volume_ident=8:other")
check(volume(q).get("udf:vds.reserve_volume_ident") == "changed" and "UDF-DMG-VDS-008" not in cases(q), "another main identifier is not the reserve copy's case")
edit(q, "set", "reserve:pvd", "--tag", "both", "volume_ident=8:RESERVED")
check("UDF-DMG-VDS-008" in cases(q), "the reserve copy's own identifier is")
q = clone(hd, "checksum-wrong")
edit(q, "set", "reserve:pvd", "--tag", "none", "tag.checksum=0")
check({i for i in differing(hd, q)} == {res_pvd * B + 4}, "set tag.checksum changes one byte of the reserve copy")
before = hd.read_bytes()
q = clone(hd, "refused")
edit(q, "set", "main:pvd", "interchange=3", code=2)
edit(q, "set", "main:nosuch", "--tag", "both", "interchange=3", code=1)
edit(q, "set", "main:pvd", "--tag", "both", "interchange=3", "interchange=99999999", code=2)
check(q.read_bytes() == before, "a refused command writes nothing")
q = clone(hd, "copy")
edit(q, "copy", "main:pvd", "reserve:pvd")
check(tu.tag_problems(q.read_bytes()[res_pvd * B:(res_pvd + 1) * B], res_pvd) != [], "copy without --tag keeps the old location")
edit(q, "copy", "main:pvd", f"sector:{res_pvd}", "--tag", "both")
check(tu.tag_problems(q.read_bytes()[res_pvd * B:(res_pvd + 1) * B], res_pvd) == [], "copy --tag both makes a valid descriptor")

# -- the editor: a file and a directory made by hand, seen by the tally as it reads the disk
q = clone(hd, "files")
edit(q, "take", "0:200:12")
edit(q, "make", "lb:0:200", "fe", "--tag", "both", "icb.strategy=4", "icb.max_entries=1", "icb.file_type=5", "icb.flags=0", "links=1",
     "permissions=0x1484", "uid=7", "gid=8", "unique_id=40")
edit(q, "fid-add", "/", "-1", "8:hand", "200:0")
edit(q, "ads", "/hand", "--tag", "both", "--form", "short", "--size", "5000", "0:4096:201", "0:904:205")
edit(q, "data", "/hand", "4090", "aabbccddeeff00112233")
f = tu.facts(str(q))
o = next((o for o in (f["objects"].values() if isinstance(f["objects"], dict) else f["objects"]) if o.get("path") == "/hand"), {})
check(tu.stamp_ns(bytes(12)) == 461011159238400 * 10 ** 9, "the year before 0 wraps as in mktime64 (seen on Linux 7.3)", tu.stamp_ns(bytes(12)))
v = types.SimpleNamespace(bs=2048)
for kind, n in ((4, 2048), (5, 100)):
    d = bytearray(2048)
    d[16 + 11] = kind
    got = tu.Volume.spans(v, {"name": "fe", "data": bytes(d), "extents": [(0, 100, 7, 0)]})
    check(got == [(0, n, 7, 0)], "a directory's extent counts whole blocks, a file's its bytes", (kind, got))
edit(q, "set", "path:/hand", "--tag", "both", "mtime=hex:3c10ea070c15000000000000", "ctime=hex:0010ea070c15000000000000")
t = {x["path"]: x for x in re_.listed(tu.facts(str(q)))}["/hand"]
check(t.get("udf:time.mtime_offset") == 60 and t.get("udf:time.mtime_offset_differs"), "an offset in the modification time alone", t)
edit(q, "set", "path:/hand", "--tag", "both", "ctime=hex:3c10ea070c15000000000000")
t = {x["path"]: x for x in re_.listed(tu.facts(str(q)))}["/hand"]
check("udf:time.mtime_offset_differs" not in t, "a volume written in that zone has no such time", t)
check(o.get("udf:inode.size") == 5000 and o.get("udf:inode.uid") == 7 and o.get("udf:inode.type") == "file", "a file made by hand", o)
check(f["errors"] == [], "the tally reads the whole volume", f["errors"])
raw = q.read_bytes()
start = vol.physical(0, 0) * B
check(raw[start + 201 * B + 4090:start + 203 * B].hex() == "aabbccddeeff" and raw[start + 205 * B:start + 205 * B + 4].hex() == "00112233",
      "data written across two extents")
free = lambda p: volume(p)["udf:lvid.base_free"]                # noqa: E731
check(free(hd) - free(q) == 12, "take lowers the integrity descriptor's count", (free(hd), free(q)))
edit(q, "take", "0:200:1", code=1)
edit(q, "ea", "/hand", "--tag", "both", "5:" + "00" * 36, "implck:*UDF FreeEASpace:0102:00000000")
o2 = tu.Volume(tu.Disk(str(q)))
ed_out = edit(q, "show", "path:/hand")
check("tag valid" in ed_out, "a file entry with attributes keeps a valid tag", ed_out[:200])
check(info(q)[0] == "clean", "udfinfo finds nothing in the hand-made volume", info(q))
edit(q, "fid-set", "/", "-1", "name=8:x", code=1)
n = len(o2.fids(o2.icb(*tu.get(o2.fsd["data"], "fsd", "root")[1:3])))
edit(q, "fid-set", "/", n - 1, "name=16:caf\u00e9", "characteristics=1")
v3 = tu.Volume(tu.Disk(str(q)))
last = v3.fids(v3.icb(*tu.get(v3.fsd["data"], "fsd", "root")[1:3]))[-1]
check(tu.cs0(last["name"]) == "caf\u00e9" and last["chars"] == 1, "fid-set renames and hides", last)
edit(q, "fid-remove", "/", n - 1)
v4 = tu.Volume(tu.Disk(str(q)))
check(len(v4.fids(v4.icb(*tu.get(v4.fsd["data"], "fsd", "root")[1:3]))) == n - 1, "fid-remove takes one out")
edit(q, "give", "0:200:12")
check(free(q) == free(hd), "give undoes take")
bad = clone(hd, "bad-entry")
edit(bad, "take", "0:200:1")
edit(bad, "make", "lb:0:200", "efe", "--tag", "both", "icb.strategy=4", "icb.max_entries=1", "icb.file_type=5", "icb.flags=3", "links=1")
edit(bad, "fid-add", "/", "-1", "8:hand", "200:0")
edit(bad, "set", "path:/hand", "--tag", "none", "tag.crc=0")
o = next((o for o in tu.facts(str(bad))["objects"] if o.get("path") == "/hand"), {})
check(o.get("udf:inode.tag_problems") and o.get("udf:inode.refused"), "an entry with a wrong tag has facts and is refused", o)
check(p2.iso_ns(0) == "1970-01-01T00:00:00.000000000Z" and p2.iso_ns(-62135596801 * 10 ** 9 + 5) == "@-62135596801.000000005"
      and p2.iso_ns(253402300800 * 10 ** 9) == "@253402300800.000000000", "times outside the years 1 to 9999")
for args in (("anchor:256", "main:lvd"), ("lvid", "fsd"), ("path:/", "vrs:0")):
    for w in args:
        check("byte" in edit(hd, "show", w), f"show {w}")
check(hd.read_bytes() == before, "show writes nothing")

# -- the editor's places that a plain volume has none of: allocation extents, the block behind an entry, stream directories
def fid(name, block, chars, part=0, version=3):
    """A file identifier descriptor for a stream directory at `block`'s own place, its tag made here"""
    b = bytearray(38) + (b"\x08" + name.encode() if name else b"")
    b += bytes(-len(b) % 4)
    struct.pack_into("<HHBBHHHI", b, 0, 0x101, version, 0, 0, 1, 0, 0, STREAM_DIR)
    struct.pack_into("<HBBIIH", b, 16, 1, chars, len(name) + 1 if name else 0, B, block, part)
    struct.pack_into("<HH", b, 8, binascii.crc_hqx(bytes(b[16:]), 0), len(b) - 16)
    b[4] = (sum(b[:16]) - b[4]) & 255
    return bytes(b)


STREAM_DIR = 220
q = clone(hd, "places")
edit(q, "set", "both:pvd", "--tag", "both", "tag.serial=5")
edit(q, "take", "0:200:30")
edit(q, "make", "lb:0:200", "efe", "--tag", "both", "icb.strategy=4", "icb.max_entries=1", "icb.file_type=5", "icb.flags=0", "links=1",
     "permissions=0x1484", "unique_id=40", f"streams=2048:{STREAM_DIR}:0")
check(struct.unpack_from("<H", q.read_bytes(), start + 200 * B + 6)[0] == 5, "make takes the volume's tag serial number")
edit(q, "fid-add", "/", "-1", "8:hand", "200:0")
edit(q, "make", "lb:0:210", "aed", "--tag", "both", "ad_length=8", "tag.crc_length=16", "@24=" + struct.pack("<II", 2048, 203).hex())
edit(q, "ads", "/hand", "--tag", "both", "--form", "short", "--size", "4096", "0:2048:202", "3:2048:210")
v = tu.Volume(tu.Disk(str(q)))
at = lambda n: start + n * B                                    # noqa: E731
where = lambda w: int(edit(q, "show", w).split("byte ", 1)[1].split()[0].rstrip(",:;)"), 0)     # noqa: E731
stream = [fid("", 200, 10), fid("one", 221, 0)]
data = b"".join(stream)
edit(q, "make", f"lb:0:{STREAM_DIR}", "efe", "--tag", "both", "icb.strategy=4", "icb.max_entries=1", "icb.file_type=13", "icb.flags=3", "links=1",
     f"size={len(data)}", f"object_size={len(data)}", f"ad_length={len(data)}", f"tag.crc_length={200 + len(data)}", "@216=" + data.hex())
edit(q, "make", "lb:0:221", "efe", "--tag", "both", "icb.strategy=4", "icb.max_entries=1", "icb.file_type=5", "icb.flags=0x2003", "links=1",
     "size=3", "object_size=3", "ad_length=3", "tag.crc_length=203", "@216=616263")
edit(q, "set", "fsd", "--tag", "both", f"streams=2048:{STREAM_DIR}:0")
for w, n in (("aed:0:/hand", 210), ("next:/hand", 201), ("streams:/hand", STREAM_DIR), ("stream:one:/hand", 221), ("sysstreams", STREAM_DIR),
             ("sysstream:one", 221)):
    check(where(w) == at(n), f"place {w} is block {n}", (where(w), at(n)))
f = tu.facts(str(q))
check(f["errors"] == [], "the tally reads the volume with an allocation extent and streams", f["errors"])
o = next((o for o in f["objects"] if o.get("path") == "/hand"), {})
check(o.get("udf:ad.aeds") == 1 and o.get("udf:ad.bytes") == 4096, "the allocation extent is followed", o)
old = q.read_bytes()
for w, n, e in (("aed:0:/hand", 210, "previous=7"), ("stream:one:/hand", 221, "uid=9"), ("streams:/hand", STREAM_DIR, "gid=9")):
    edit(q, "set", w, "--tag", "both", e)
    new = q.read_bytes()
    diff = [i for i in range(len(new)) if old[i] != new[i]]
    check(diff and {i // B for i in diff} == {at(n) // B} and not tu.tag_problems(new[at(n):at(n) + B], n), f"set {w} {e} edits that block, its tag valid", diff[:5])
    old = new
edit(q, "show", "aed:1:/hand", code=1)
edit(q, "show", "streams:/", code=1)

# -- space: the count and the bitmap are the named partition's
edit(q, "take", "1:300:1", code=1)
va = make("vat", "--media-type=cdr", "--udfrev=0x0150", "--blocksize=2048", "--minblocks=2048")
edit(va, "take", "1:3:1", code=1)
edit(va, "take", "0:3:1", code=1)
check(volume(va)["udf:map.order"] == "type1,virtual", "a virtual map and a partition without a bitmap: take is refused", volume(va)["udf:map.order"])

# -- forms that only their own volume has
longer = tmp / "longer.img"
subprocess.run(["mkudffs", "--new-file", str(longer), "400"], check=True, capture_output=True)
after = "udf:vol.blocks_after_end_anchor"
check(not volume(longer).get(after), "a disk as long as its volume has no blocks after its end anchor", volume(longer))
with open(longer, "ab") as fh:
    fh.write(bytes(3 * 512))
check((volume(longer).get(after) or 0) > 0 and not volume(va).get(after), "a longer disk has them, a VAT volume does not", volume(longer))
vat260 = make("vat260", "--media-type=bdr", "--udfrev=0x0260", "--blocksize=2048", "--minblocks=2048")
check("UDF-VAL-REVISION-001" in cases(vat260) and "UDF-VAL-REVISION-001" not in cases(hd), "mkudffs' 2.60 volume holds UDF-VAL-REVISION-001")

# -- the sparing tables
sp = make("sparable", "--blocksize=2048", "--media-type=cdrw", "--udfrev=0x0201", mib=12)
check(volume(sp).get("udf:map.sparable") or "sparable" in str(volume(sp).get("udf:map.order")), "mkudffs writes a sparable map", volume(sp).get("udf:map.order"))
q = clone(sp, "sparing")
edit(q, "set", "sparing:0", "--tag", "both", "entry0.original=64")
v = tu.Volume(tu.Disk(str(q)))
m = next(m for m in v.maps if m["kind"] == "sparable")
was = volume(sp)
edit(q, "take", "0:1000:4")
now = volume(q)
check(was["udf:lvid.base_free"] - now["udf:lvid.base_free"] == 4 and was["udf:space.unalloc_bitmap_free"] - now["udf:space.unalloc_bitmap_free"] == 4,
      "take on a sparable partition: bitmap and count", (was["udf:lvid.base_free"], now["udf:lvid.base_free"]))
a, b = (q.read_bytes()[n * B:(n + 1) * B] for n in m["locations"][:2])
check(struct.unpack_from("<I", a, 56)[0] == 64 and struct.unpack_from("<I", b, 56)[0] != 64, "one sparing table is edited, the other not")

# -- the other block sizes: the checker is told the size, the editor finds its places
for bs in (512, 4096):
    x = make(f"bs{bs}", f"--blocksize={bs}", "--media-type=hd", "--udfrev=0x0201", mib=8)
    check(volume(x)["udf:vol.block_size"] == bs and f"--blocksize={bs}" in p2.info_argv(el, str(x), volume(x)), f"block size {bs} is found and given to udfinfo")
    check(info(x) == ("clean", ""), f"sound volume of {bs}-byte blocks: clean", info(x))
    edit(x, "set", "both:pvd", "--tag", "both", "volume_ident=8:changed")
    edit(x, "take", "0:900:3")
    check(volume(x)["udf:pvd.volume_ident"] == "changed" and info(x)[0] == "clean", f"an edited volume of {bs}-byte blocks: clean", info(x))

# -- the verdicts: predicted from readdisc.c
check(info(hd) == ("clean", ""), "sound volume: clean", info(hd))
anchors = [n for n in (256, (4 << 20) // B - 257, (4 << 20) // B - 1, 512) if struct.unpack_from("<H", before, n * B)[0] == 2]
q = clone(hd, "no-anchor")
for n in anchors:
    edit(q, "zero", f"sector:{n}")
check(info(q)[0] == "abort" and not volume(q).get("udf:pvd.volume_ident"), "no anchor at all: abort (detect_udf fails, exit 1)", info(q))
second = (4 << 20) // B - 257 in anchors                      # read_anchor_second: the second is at the last block - 256, the third at the last
want = "First Anchor Volume Descriptor Pointer not found, using second" if second else "First and second Anchor Volume Descriptor Pointer not found, using third"
q = clone(hd, "no-first-anchor")
edit(q, "zero", "anchor:256")
got = info(q)
check(got[0] == "report-only" and want in got[1], f"first anchor gone (anchors at {anchors}): report-only", got)
q = clone(hd, "no-lvid")
edit(q, "zero", "lvid")
got = info(q)
check(got[0] == "report-only" and "Integrity Descriptor not found" in got[1] and "inconsistent state" in got[1], "no integrity descriptor: report-only", got)
q = clone(hd, "open")
edit(q, "set", "lvid", "--tag", "both", "type=0")
check(info(q)[0] == "report-only" and "inconsistent state" in info(q)[1], "integrity descriptor open: report-only", info(q))
q = clone(hd, "no-fsd")
edit(q, "zero", "fsd")
check(info(q)[0] == "report-only" and "File Set Descriptor not found" in info(q)[1], "no file set descriptor: report-only", info(q))
q = clone(hd, "bad-crc")
edit(q, "set", "both:pvd", "--tag", "none", "tag.crc=0", "tag.checksum=0")
check(info(q)[0] == "clean", "wrong CRC and checksum in both volume descriptors: clean (udfinfo checks neither)", info(q))

# -- the tally: bytes changed without the editor
def sealed(p, block, off, data):
    """The bytes changed, and the tag made right again with binascii's CRC-CCITT"""
    d = bytearray(p.read_bytes()[block * B:(block + 1) * B])
    d[off:off + len(data)] = data
    struct.pack_into("<H", d, 8, binascii.crc_hqx(bytes(d[16:16 + struct.unpack_from("<H", d, 10)[0]]), 0))
    d[4] = (sum(d[:16]) - d[4]) & 255
    poke(p, block * B, d)


def changed(q, what, want):
    diff = cases(q) ^ base_c
    keys = sorted(k for k in {**base_v, **volume(q)} if base_v.get(k) != volume(q).get(k))
    check(set(want) <= set(keys), f"{what}: {len(keys)} facts, cases {' '.join(sorted(diff)) or 'none'}", keys)
    check(diff, f"{what}: the held cases change")


base_v, base_c = volume(hd), cases(hd)
q = clone(hd, "t-type")
sealed(q, lvid, 28, b"\0\0\0\0")
changed(q, "integrity type made open", ["udf:lvid.type"])
q = clone(hd, "t-access")
for w in ("main", "reserve"):
    sealed(q, next(r["block"] for r in vol.sequences[w]["seq"] if r["name"] == "pd"), 184, b"\1\0\0\0")
changed(q, "access type made read-only", ["udf:pd.access"])
q = clone(hd, "t-crc")
poke(q, main_pvd * B + 8, bytes(x ^ 255 for x in before[main_pvd * B + 8:main_pvd * B + 10]))
changed(q, "CRC flipped in the main volume descriptor", [])
only = {c for c in cases(sp) if c.split("-")[2] == "SPARING"}
check(only and not {c for c in base_c if c.split("-")[2] in ("SPARING", "VAT", "METAPART")}, "sparing cases only on the sparable volume", (only, base_c))

# -- the wrong checksums of an image, found on its bytes
def sums(p):
    """[(structure, faults)] of udf:vol.wrong_checksums"""
    return [(x.split(" ")[0], x.rpartition(": ")[2]) for x in volume(p).get("udf:vol.wrong_checksums") or []]


q = clone(hd, "sums")
check(sums(q) == [], "a new volume has no wrong checksum", sums(q))
edit(q, "set", "reserve:lvd", "--tag", "none", "@84=41")
edit(q, "set", "path:/", "--tag", "checksum", "uid=5")
check(sorted(sums(q)) == [("efe", "crc"), ("lvd", "crc")], "a stale CRC in a descriptor nobody reads first and in a file entry", sums(q))
check({p for p, _, _ in tally.wrong_checksums(tu, tu.facts(str(q)))} == {None, "/"}, "the file entry's goes with its path")
q = clone(hd, "sums-fid")
edit(q, "fid-set", "/", 0, "tag.crc=1")
check(sums(q) == [("fid", "checksum+crc")], "a wrong CRC of a file identifier descriptor", sums(q))

# -- the editor's later commands
q = clone(hd, "count")
was = volume(q)
edit(q, "count", 2, 1)
now = volume(q)
check((now["udf:lvid.files"] - was["udf:lvid.files"], now["udf:lvid.dirs"] - was["udf:lvid.dirs"]) == (2, 1), "count adds to the integrity descriptor", now)
q = clone(hd, "chain")
block = next(o for o in tu.facts(str(q))["objects"] if o["path"] == "/")["udf:inode.block"]
edit(q, "chain", "/", 2, block + 100)
o = next(o for o in tu.facts(str(q))["objects"] if o["path"] == "/")
check(o["udf:icb.indirections"] == 2 and not sums(q), "chain leads through two indirect entries", o.get("udf:icb.indirections"))

# -- a recipe's byte changes as editor commands: the same image again
a, b = clone(hd, "derive-a"), clone(hd, "derive-b")
edit(b, "set", "both:pvd", "--tag", "both", "volume_ident=8:OTHER")
edit(b, "set", "path:/", "--tag", "none", "uid=77")
c = clone(a, "derive-c")
steps = rs.derive(str(a), str(b), str(tmp / "derive-d.img"))[0]
for argv in steps:
    edit(c, *argv)
check(c.read_bytes() == b.read_bytes(), "derive: the commands give the recipe's image", differing(c, b)[:20])

# -- relative values, and a wrong checksum written by its distance from the right one
q = clone(hd, "relative")
edit(q, "set", "anchor:256", "--tag", "none", "tag.checksum=^1")
check(sums(q) == [("avdp", "checksum")], "^ turns bits of a value", sums(q))
edit(q, "set", "anchor:256", "--tag", "none", "tag.checksum=^1")
check(q.read_bytes() == hd.read_bytes(), "^ twice is the first value again")
edit(q, "set", "anchor:256", "--tag", "checksum", "tag.crc=+65535")
check(sums(q) == [("avdp", "crc")], "+ wraps at the field's size", sums(q))
steps = rs.derive(str(hd), str(q), str(tmp / "derive-e.img"))[0]
check(steps == [["set", "anchor:256", "--tag", "checksum", "tag.crc=+65535"]], "derive writes a wrong CRC as a distance", steps)

# -- a later session's file on write-once media, both forms of the table, and an extended file entry made of a plain one
for rev, kind in (("0x0150", "fe"), ("0x0201", "efe")):
    q = make(f"cdr{rev}", "--blocksize=2048", "--media-type=cdr", f"--udfrev={rev}", "--minblocks=2048")
    edit(q, "vat-file", "one", "40", b"first".hex())
    edit(q, "vat-file", "two", "42", b"second".hex())
    v = tu.Volume(tu.Disk(str(q)))
    f = tu.facts(str(q))
    e = v.icb(3, 1)
    check(v.vat["entries"] == [0, 1, 40, 42] and e["name"] == kind and e["inline"] == b"second" and not e["refused"], f"{rev}: vat-file", (v.vat["entries"], e))
    check({"/one", "/two"} <= {o["path"] for o in f["objects"]} and sums(q) == [] and f["volume"]["udf:lvid.files"] == 2, f"{rev}: both files are there and counted", sums(q))
    check(rev == "0x0150" or f["volume"].get("udf:vat.counts_match_lvid"), f"{rev}: the table's counts follow")
    check(info(q)[0] == "clean", f"{rev}: udfinfo takes it", info(q))
    edit(q, "vat-set", "2", "0xFFFFFFFF")
    check(tu.Volume(tu.Disk(str(q))).vat["entries"] == [0, 1, 0xFFFFFFFF, 42], f"{rev}: vat-set")
q = make("efe", "--blocksize=2048", "--media-type=hd", "--udfrev=0x0150")
root = tu.get(tu.Volume(tu.Disk(str(q))).fsd["data"], "fsd", "root")
old = tu.Volume(tu.Disk(str(q))).icb(root[1], root[2])
edit(q, "to-efe", "/")
new = tu.Volume(tu.Disk(str(q))).icb(root[1], root[2])
check(new["name"] == "efe" and new["inline"] == old["inline"] and new["size"] == old["size"] and not new["refused"] and sums(q) == []
      and tu.get(new["data"], "efe", "unique_id") == tu.get(old["data"], "fe", "unique_id") and new["data"][2] == 2, "to-efe keeps what the entry says")

# -- the loops of a recipe's script, for one of its images
loop = "for p in img:loop ext:loop,noadinicb; do\n  f=${p%%:*}.img; $MKUDFFS $f\n  mount -t udf -o ${p#*:} $f /mnt; touch /mnt/a; umount /mnt\ndone\n"
check([rs.vm_phases(rs.of_image(loop, i)) for i in ("img", "ext")] == [[("", [["touch", "/a"]])], [("noadinicb", [["touch", "/a"]])]], "of_image writes a loop out",
      [rs.of_image(loop, i) for i in ("img", "ext")])

shutil.rmtree(tmp)
print(f"{failures} failed")
sys.exit(1 if failures else 0)
