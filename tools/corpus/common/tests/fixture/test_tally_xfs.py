#!/usr/bin/env python3
"""The XFS reader (xfs_disk.py), the field editor and the plan script without an image from mkfs: known checksums and name hashes,
the packed extent record, a log written by log-append and read back, a field edit on a hand-made superblock and AGF.
Run: python tools/corpus/common/tests/fixture/test_tally_xfs.py
"""
import contextlib
import io
import json
import re
import struct
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve()
REPO = HERE.parents[5]
sys.path[:0] = [str(HERE.parents[2]), str(REPO / "tools/corpus/phase2"), str(REPO / ".claude/skills/corpus-xfs/scripts")]
import tally  # noqa: E402
import tally_xfs  # noqa: E402
import xfs_disk as xd  # noqa: E402
import xfs_edit as xe  # noqa: E402
import formats  # noqa: E402
import phase2  # noqa: E402

failed = 0


def check(what, got, want):
    global failed
    if got != want:
        failed += 1
        print(f"FAIL {what}: got {got!r}, want {want!r}")


def put(buf, table, base=0, **values):
    for name, v in values.items():
        off, size, kind = table[name]
        buf[base + off:base + off + size] = v if isinstance(v, bytes) else v.to_bytes(size, "little" if kind == "l" else "big")


def volume(path):
    """A v5 volume of one AG with a superblock, an AGF and a clean log of 16 blocks at block 16: 4096-byte blocks, 64 of them."""
    img, uuid = bytearray(64 * 4096), bytes(range(16))
    put(img, xd.SB, magicnum=0x58465342, blocksize=4096, dblocks=64, uuid=uuid, logstart=16, rootino=128, agblocks=64, agcount=1,
        logblocks=16, versionnum=0xB4A5, sectsize=512, inodesize=512, inopblock=8, blocklog=12, sectlog=9, inodelog=9, inopblog=3,
        agblklog=6, logsunit=1, features2=0x18A, features_incompat=0x3)
    put(img, xd.AGF, 512, magicnum=0x58414746, versionnum=1, length=64, flfirst=0, fllast=3, flcount=4, uuid=uuid)
    for at, kind in ((0, "sb"), (512, "agf")):
        img[at + xd.CRC_AT[kind]:at + xd.CRC_AT[kind] + 4] = xd.checksum(img[at:at + 512], xd.CRC_AT[kind]).to_bytes(4, "little")
    log = 16 * 4096
    put(img, xd.LOGREC, log, magicno=0xFEEDBABE, cycle=1, version=2, len=512, lsn=1 << 32, tail_lsn=1 << 32, prev_block=0xFFFFFFFF,
        num_logops=1, fmt=1, fs_uuid=uuid, size=32768)
    data = struct.pack(">IIBBH", 0xB0C0D0D0, 8, 0xAA, 0x20, 0) + struct.pack("<HHI", 0x556E, 0, 0)
    img[log + 44:log + 48] = data[:4]
    img[log + 512:log + 512 + len(data)] = struct.pack(">I", 1) + data[4:]
    path.write_bytes(img)


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        xe.main([str(a) for a in argv])
    return out.getvalue()


check("crc32c", xd.crc32c(b"123456789") ^ 0xFFFFFFFF, 0xE3069283)
check("hash of .", xd.da_hash(b"."), 0x2E)
check("hash of ..", xd.da_hash(b".."), 0x172E)
rec = (3 << 9 | 5 | 1 << 63, 7 << 21 | 9)
check("extent record", xd.bmbt_rec(struct.pack(">QQ", *rec), 0), (3, 5 << 43 | 7, 9, True))
check("vocabulary covers the rules", tally.check_rules(tally.load_rules("xfs"), tally_xfs, "xfs"), [])

mark, start, end = "[ 1.0] " + formats.KMSG_MARK, "[ 2.1] XFS (vda): Starting recovery (logdev: /dev/vdb)", "[ 2.2] XFS (vda): Ending recovery (logdev: /dev/vdb)"
check("a replayed mount", phase2.recovery([mark, start, end], ["ro"]), [start[18:], end[18:]])
check("a mount without recovery", phase2.recovery([start, end, mark], ["ro", "norecovery"]), None)
for what, lines in (("no replay", [start, end, mark]), ("an unfinished replay", [mark, start]), ("no mark", [start, end])):
    try:
        check(what, phase2.recovery(lines, ["ro"]), "Fatal")
    except formats.Fatal:
        pass
problem = lambda x: bool(re.search(phase2.FORMAT.KERNEL_PROBLEMS, x))  # noqa: E731
check("a replay is routine", (problem(start), problem(end)), (False, False))
check("other lines are not", [problem("XFS (vda): " + x) for x in ("Corruption detected. Unmount and run xfs_repair", "Failed to recover intents",
                                                                 "totally zeroed log")], [True] * 3)

inode = lambda **k: {"xfs:inode.nlink": 1, **{f"xfs:inode.{n}": v for n, v in k.items()}}  # noqa: E731
check("inodes the view does not list", [d["path"] for d in phase2.unlisted(
    [{"object": 1}], {1: inode(), 2: inode(internal=True), 3: inode(nlink=0), 4: inode(), 5: dict(inode(), path="/a")})], ["<4>", "/a"])
sizes = {"xfs:sb.dblocks": 100, "xfs:sb.logblocks": 10, "xfs:sb.logstart": 5, "xfs:sb.rblocks": 70, "xfs:sb.rtreserved": 3, "xfs:sb.rootino": 128}
blocks = lambda seen, **k: [d["dump"] for d in phase2.compare([], {128: inode(**k)}, dict(sizes, **{"xfs:statfs_blocks": seen}))  # noqa: E731
                            if d["fact"] == "data_blocks"]
check("statfs: the data device, or the realtime one of a root with rtinherit, a reserve included",
      (blocks(90), blocks(70), blocks(70, **{"flag.rtinherit": True})), ([], [90], []))
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    img = Path(tmp) / "v.img"
    volume(img)
    v = xd.Volume(str(img))
    log = xd.Log(v)
    check("fresh log", (log.state, log.head, log.last["bno"]), ("clean", 2, 0))
    run("set", "agf:0", "--crc", "recompute", "flcount=flcount+1", "+104:4=0x11", img)
    v = xd.Volume(str(img))
    v.read_ags()
    check("edited AGF", (v.agfs[0]["flcount"], v.agfs[0]["crc_ok"], v.agfs[0]["spare64"].hex()[16:24]), (5, True, "00000011"))
    run("set", "agf:0", "--crc", "stale", "flcount=4", img)
    v = xd.Volume(str(img))
    v.read_ags()
    check("stale checksum", (v.agfs[0]["flcount"], v.agfs[0]["crc_ok"]), (4, False))
    for bad in (("set", "agf:0", "flcount=1", img), ("set", "agf:0", "--crc", "stale", "nofield=1", img)):
        try:
            run(*bad)
            check("usage error", "none", "Usage")
        except xe.Usage:
            pass
    try:
        run("set", "agf:0", "--crc", "stale", "flcount=4", img)
        check("no change", "accepted", "Bad")
    except xd.Bad:
        pass
    spec = Path(tmp) / "r.json"
    spec.write_text(json.dumps([{"tid": 1, "items": [[{"le": "HHIQQII", "v": ["0x1236", 1, 1, 7, 20, 2, 0]}]]},
                                {"tid": 2, "items": [[{"le": "HHIQ", "v": ["0x1237", 1, 0, 7]}]], "crc": "bad"}]), encoding="utf-8")
    run("log-append", spec, img)
    log = xd.Log(xd.Volume(str(img)))
    check("appended log", (log.state, log.problems, [[i["type"] for i in t["items"]] for t in log.transactions], len(log.torn), log.tail),
          ("dirty", [], [["efi"]], 1, 2))
    run("set", "logdata:1", "--crc", "recompute", "+44:4=0x10000000", img)   # the extent count, in the driver's byte order
    log = xd.Log(xd.Volume(str(img)))
    check("edited record", (log.last["crc_kind"], log.last["bno"]), ("ok", 2))
    # h_num_logops against the operations: old bytes behind them are padding, an operation of the record's transaction is not
    counted = xd.Log.__new__(xd.Log)
    counted.problems = []
    op = lambda tid, n, fl: struct.pack(">IIBBH", tid, n, 0x69, fl, 0) + bytes(n)  # noqa: E731
    three = op(7, 0, 1) + op(7, 16, 0) + op(7, 0, 2)
    for what, n, data, want in (("right", 3, three, False), ("right, old bytes behind", 3, three + op(6, 8, 0) + b"\x11" * 20, False),
                                ("one short", 2, three, True), ("none counted", 0, three, True), ("one", 1, three, True),
                                ("too many", 5, three + bytes(40), True), ("too many, no room", 5, three, True)):
        data = data + bytes(-len(data) % 512) if "no room" not in what else data
        head = bytearray(512)
        for k in range(0, len(data), 512):
            head[44 + k // 128:48 + k // 128] = data[k:k + 4]
        counted.span = lambda bno, blocks, head=head, data=data: bytes(head) if bno == 0 else data
        r = {"bno": 0, "hblks": 1, "dblks": -(-len(data) // 512), "len": len(data), "num_logops": n}
        counted.ops(r)
        check(f"operations counted: {what}", r["ops_mismatch"], want)
    run("log-zero", img)
    check("zeroed log", xd.Log(xd.Volume(str(img))).state, "zeroed")
    run("set", "lograw:1024:4", "+0:4=hex:ffffffff", img)   # a written block behind block 0 of cycle 0: Linux reads no further (xlog_find_zeroed)
    log = xd.Log(xd.Volume(str(img)))
    check("block 0 of cycle 0", (log.state, log.zeroed, log.first_zero, log.last), ("zeroed", False, True, None))
    facts = {}
    tally_xfs.log(xd.Volume(str(img)), facts)
    check("block 0 of cycle 0: facts", (facts["xfs:log.state"], facts.get("xfs:log.first_block_zero"), facts.get("xfs:log.max_cycle")), ("zeroed", True, True))

# a record over 32 KiB: of an extended header block the checksum covers the cycle and its 64 words, not the reserved bytes (xlog_cksum)
two = xd.Log.__new__(xd.Log)
two.v2 = True
head, data = bytearray(1024), b"\x5a" * 40960
head[512:516], head[1000:1004] = b"\0\0\0\1", b"rest"
two.span = lambda bno, blocks: bytes(head) if bno == 0 else data
want = xd.crc32c(data, xd.crc32c(bytes(head[512:772]), xd.crc32c(bytes(head[:328])))) ^ 0xFFFFFFFF
check("checksum of a record with an extended header", two.record_crc({"bno": 0, "hblks": 2, "dblks": 80, "len": len(data), "crc": want}), "ok")

objects = [{"path": "/a", "xfs:inode.number": 131}, {"path": "/b", "xfs:inode.number": 4}]
check("the object of a wrong checksum", [tally_xfs.checksum_path(e, objects) for e in ("inode 131", "dir 4/0", "attrrmt 131/7", "agf 131", "bnobt 4/1", "rtsb")],
      ["/a", "/b", "/a", None, None, None])

class ChunkVol:   # 4 groups of 1000 blocks of 4 KiB, agblklog 10
    bs, sb = 4096, {"agblocks": 1000, "agblklog": 10, "agcount": 4}


    class disk:
        def read(off, n):
            raise xd.Bad("no disk")
    fsb = xd.Volume.fsb


def rec(start, count):   # a packed extent record: offset 0, start fsblock, count
    return struct.pack(">QQ", (start >> 43) & ((1 << 54) - 1), ((start & ((1 << 43) - 1)) << 21) | count)


def chunk_items(extent, mode=0o100644):
    icr = bytearray(28)
    icr[4:8] = (1).to_bytes(4, "big")   # group 1
    chunk = (1000 + 400) * 8            # sector of group 1 block 400
    return [(1, {}, {"type": "icreate", "agbno": 400, "length": 8, "regions": [bytes(icr)]}),
            (2, {}, {"type": "buf", "blkno": chunk, "flags": ["cancel"]}),
            (3, {}, {"type": "inode", "fields": ["core", "dext"], "regions": [b"", b"", extent], "nregs": 3, "boffset": 0, "ino": 99, "blkno": 8,
                     "core": {"mode": mode, "version": 2, "dmevmask": 0, "dmstate": 0, "format": 2, "flushiter": 0}})]


for what, extent, want in (("a later file extent in the cancelled chunk", rec((1 << 10) | 402, 2), True),
                           ("a later file extent beside the chunk", rec((1 << 10) | 408, 4), None),
                           ("a directory's extent in the chunk (its blocks are logged)", rec((1 << 10) | 402, 2), None)):
    f = {}
    tally_xfs.inodes(ChunkVol(), f, chunk_items(extent, 0o40755 if "directory" in what else 0o100644))
    check("icreate cancelled: " + what, (f.get("xfs:log.icreate.cancelled"), f.get("xfs:log.icreate.cancelled_reused")), (True, want))


# the cycle after the head's at the end of the ring: 32 bits, the record magic skipped (NOTE-12d, xlog_state_switch_iclogs)
check("next_cycle counts on", xd.next_cycle(5), 6)
check("next_cycle wraps 0xFFFFFFFF to 0", xd.next_cycle(0xFFFFFFFF), 0)
check("next_cycle skips XLOG_HEADER_MAGIC_NUM", xd.next_cycle(0xFEEDBABD), 0xFEEDBABF)


print("test_tally_xfs: " + ("ok" if not failed else f"{failed} failed"))
sys.exit(bool(failed))
