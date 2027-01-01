#!/usr/bin/env python3
"""Edits one form into LVM2 disks by the name of the structure and field, for cases no writer makes: `$LVMEDIT` in a design's host step.

    lvmedit.py IMG... -- EDIT... [--checksum recompute|stale]

The images are the fixture's raw disks in their order ($IMG $IMG1 ...), no volume active. The edits run in order, each on the disks as
the one before left them. EDIT is one argument:

    label:pv0:crc=le32:1                 a field of a structure on a PV: label, pvh, ext, mda1, mda2
    pvh:pv0:+40=le64:0x100000            `+N`: byte N of the structure instead of a name
    text:VG:max_pv = 0 => max_pv = 1     in the current text of VG, in the section or key named by the path after VG/ (none: the VG
    text:VG/logical_volumes/lv0/segment1: OLD => NEW      section; `text:VG/`: the whole text), replace OLD, found exactly once there,
                                         by NEW; \\n, \\t, \\r, \\\\ and \\xNN are escapes; an empty OLD puts NEW at the section's start,
                                         and `*` stands for the whole section or `key = value`; OLD `re:PATTERN` is a regular expression (bytes) that matches once
    text@pv1.mda1:VG...: OLD => NEW      the same in one metadata area only (without @: every area that holds this text as slot 0)
    rsb:VG/lv_rmeta_0:events=le64:9      a target's structure on the LV that holds it: rsb, bitmap, thin, cache, wc, integrity, snap,
                                         mlog, geo, vsb (all at their fixed place in that LV)
    block:VG/LV:7+28=le32:1:btree        byte 28 of the 4096-byte block 7 of LV, then the block's checksum of the kind: btree, array,
                                         index, bitmap, thin_super, cache_super, or none.
                                         The block may be `mapping` (the root of the first thin volume's mapping tree), `index` (the
                                         root of the pool's metadata space map), `bitmap` (its first bitmap) or `data_bitmap` (the
                                         first bitmap of the data space map; both trees one leaf deep)
    lv:VG/LV:+4096=hex:00ff              bytes of an LV
    jsec:VG/LV_imeta:0-2=1               a dm-integrity journal: sections 0 to 2 (`0-end`: to the last) carry commit sequence 1 (0..3) in every sector (no error when they do already)
    jent:VG/LV_imeta:3=16*SEED*ID        entry 3 of section 0 (`3@2`: of section 2) in use: sector 16 of the image gets those 512 bytes of the generated stream 2 of ID
                                         (its bytes from 16*512 on) at the replay; tag crc32c. With
                                         larger blocks: the block that starts at that sector, its own size
    disk:0:+510=hex:55aa                 bytes of a disk
    py:CODE                              Python that finds its place itself: lv(NAME), edit(EDIT), stack(), disks, struct, ld (lvmdisk),
                                         newer(DISK, MDA, CHANGE) (a changed text with a higher seqno beside the current one), newest(CHANGE)
                                         (the same in the first area, LVs a and b swapped), moved(KIND, LV) (two blocks of a volume in each other's place)
    ring:pv0:mda1=end+1                  move slot 0's text in the area so that it ends N bytes past the area's end (the rest wraps to its
                                         start), or to byte N of the area (`=1044479`); its old place is zeroed
    pad:pv0:mda1=1043968                 make slot 0's text N bytes long with `#` lines after its last one
    slot:pv0:mda1.slot0=seqno:1          point a slot at the text of that seqno that is still in the area (`=cut:1`: make slot 0's text that many
                                         bytes shorter in the slot, such as its NUL)

VALUE: le8|le16|le32|le64|be32|be64:NUMBER, hex:BYTES, str:TEXT, zero:COUNT, copy:VG/LV+OFFSET*COUNT (bytes of an LV), old:COUNT*SEED*/old/x (that stream from
byte 0: older data for a reader that takes the wrong copy), xor8:NUMBER (the
byte there xored), from:OFFSET*COUNT (bytes of the same disk; structures of a PV and disk: only), crc:OFFSET*COUNT (the same, their
LVM2 checksum as le32). With --checksum recompute (the default) every checksum over the edited bytes is made right again: the label's crc,
the mda header's, the text's in its raw_locn (with its size) and the metadata block's; `stale` leaves them, except that the size and
the crc of an edited text always follow it unless `stale`. An edit that changes nothing, names nothing or does not fit fails (exit 2).
A PV whose label is damaged is no longer found by its structures: damage a label last.
Prints one line per write. Python 3.9+, standard library only."""
import os
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "tools" / "corpus").is_dir()) / "tools" / "corpus" / "common"))
import content  # noqa: E402
import lvmdisk as ld  # noqa: E402
import memlimit  # noqa: E402,F401  (a limit for this process)


SECTOR_SIZE = 512


class Fail(Exception):
    pass


LABEL = (("id", "8s", 0), ("sector_xl", "Q", 8), ("crc", "I", 16), ("offset_xl", "I", 20), ("type", "8s", 24))
PVH = (("pv_uuid", "32s", 0), ("device_size", "Q", 32))
EXT = (("version", "I", 0), ("flags", "I", 4))
MDA = (("checksum", "I", 0), ("magic", "16s", 4), ("version", "I", 20), ("start", "Q", 24), ("size", "Q", 32),
       *((f"slot{i}_{n}", f, 40 + 24 * i + o) for i in range(19) for n, f, o in (("offset", "Q", 0), ("size", "Q", 8), ("checksum", "I", 16),
                                                                                    ("flags", "I", 20))))
WC = (("magic", "I", 0), ("version", "I", 4), ("block_size", "I", 8), ("pad", "I", 12), ("n_blocks", "Q", 16), ("seq_count", "Q", 24))
SNAP = (("magic", "I", 0), ("valid", "I", 4), ("version", "I", 8), ("chunk_size", "I", 12))
MLOG = (("magic", "I", 0), ("version", "I", 4), ("nr_regions", "Q", 8))
GEO = (("magic", "8s", 0), ("id", "I", 8), ("major", "I", 12), ("minor", "I", 16), ("header_size", "Q", 20), ("unused", "I", 28), ("nonce", "Q", 32),
       ("uuid", "16s", 40), ("bio_offset", "Q", 56))
VSB = (("unused", "I", 20), ("state", "I", 40), ("complete_recoveries", "Q", 44), ("read_only_recoveries", "Q", 52), ("logical_blocks", "Q", 60),
       ("physical_blocks", "Q", 68), ("slab_size", "Q", 76), ("recovery_journal_size", "Q", 84), ("slab_journal_blocks", "Q", 92),
       ("nonce", "Q", 100), ("journal_start", "Q", 265), ("zone_count", "B", 381))
# structure on an LV: (offset in the LV, fields, checksum kind)
BLOCKS = {"mapping": (320, (2048,)), "index": (208, ()), "bitmap": (208, (16,)), "data_bitmap": (80, (1376,))}      # byte of the thin superblock with a block number, and of each block on the way
TARGET = {"rsb": (0, ld.RAID_SB, None), "bitmap": (4096, ld.BITMAP_SB, None), "thin": (0, ld.THIN_SB, "thin_super"),
          "cache": (0, ld.CACHE_SB, "cache_super"), "wc": (0, WC, None), "integrity": (0, ld.INTEGRITY_SB, None), "snap": (0, SNAP, None),
          "mlog": (0, MLOG, None), "geo": (0, GEO, "geo"), "vsb": (None, VSB, "vsb")}
NUM = {"le8": "<B", "le16": "<H", "le32": "<I", "le64": "<Q", "be32": ">I", "be64": ">Q"}


class Editor:
    def __init__(self, paths, stale):
        self.paths, self.stale, self.count = paths, stale, 0

    def load(self):
        self.stack = ld.Stack([ld.Disk(p) for p in self.paths])

    def close(self):
        for d in self.stack.disks:
            d.f.close()

    # ---- writing ----

    def write(self, disk, off, data, what):
        if off < 0 or off + len(data) > disk.size:
            raise Fail(f"{what}: byte {off}+{len(data)} is past the end of the disk")
        old = disk.read(off, len(data))
        with open(disk.path, "r+b") as f:
            f.seek(off)
            f.write(data)
        n = self.stack.disks.index(disk)
        show = lambda b: b.hex() if len(b) <= 32 else f"{b[:16].hex()}... ({len(b)} bytes)"
        self.count += 1
        print(f"lvmedit: {what}: disk {n} byte {off}: {show(old)} -> {show(data)}")
        return old != data

    def places(self, dev, off, n):
        """[(disk, offset, length)] of a range of an LV; a mirror or raid1 has more than one place for a byte and is refused."""
        if n <= 0:
            return []
        if isinstance(dev, ld.Disk):
            return [(dev, off, n)]
        if off + n > dev.size:
            raise Fail(f"byte {off}+{n} is past the end of the LV ({dev.size})")
        if isinstance(dev, ld.Slice):
            return self.places(dev.dev, dev.start + off, n)
        if isinstance(dev, ld.Concat):
            out = []
            for start, p in dev.parts:
                a, b = max(off, start), min(off + n, start + p.size)
                if a < b:
                    out += self.places(p, a - start, b - a)
            return out
        raise Fail("the LV is not made of plain areas: name the sub-LV that holds the bytes")

    def lv(self, name):
        vg, _, lv = name.partition("/")
        if vg not in self.stack.vgs or lv not in self.stack.vgs[vg].lvs:
            raise Fail(f"no LV {name}")
        return self.stack.plain(self.stack.vgs[vg], lv)

    def write_lv(self, dev, off, data, what):
        changed, at = False, 0
        for disk, o, n in self.places(dev, off, len(data)):
            changed |= self.write(disk, o, data[at:at + n], what)
            at += n
        return changed

    def seal(self, dev, block, kind, what):
        """The checksum of a 4096-byte block of an LV."""
        if self.stale or not kind or kind == "none":
            return
        b = dev.read(block * 4096, 4096)
        if kind == "geo":
            end = {4: 89, 5: 97}.get(struct.unpack_from("<I", b, 12)[0])
            if end is None:
                raise Fail("the geometry's version has no known checksum place: use --checksum stale")
            self.write_lv(dev, block * 4096 + end, struct.pack("<I", ld.vdo_crc(b[:end])), what + " checksum")
        elif kind == "vsb":
            self.write_lv(dev, block * 4096 + 434, struct.pack("<I", ld.vdo_crc(b[:434])), what + " checksum")
        elif kind in ld.XOR:
            self.write_lv(dev, block * 4096, struct.pack("<I", ld.block_csum(b, kind)), what + " checksum")
        else:
            raise Fail(f"no checksum kind {kind}")

    # ---- values ----

    def value(self, text, old=None, disk=None):
        kind, _, v = text.partition(":")
        try:
            if kind in ("from", "crc") and disk is not None:
                at, n = (int(x, 0) for x in v.split("*"))
                data = disk.read(at, n)
                if len(data) != n:
                    raise Fail(f"value {text}: past the end of the disk")
                return data if kind == "from" else struct.pack("<I", ld.lvm_crc(data))
            if kind in NUM:
                size = struct.calcsize(NUM[kind])
                return struct.pack(NUM[kind], int(v, 0) & ((1 << 8 * size) - 1))
            if kind == "hex":
                return bytes.fromhex(v)
            if kind == "str":
                return v.encode()
            if kind == "zero":
                return bytes(int(v, 0))
            if kind == "xor8":
                return bytes([old(1)[0] ^ int(v, 0)])
            if kind == "old":
                n, seed, identity = v.split("*")
                return content.stream(seed, identity, 0, int(n, 0), 2)
            if kind == "copy":
                m = re.fullmatch(r"(.+)\+(\w+)\*(\w+)", v)
                return self.lv(m[1]).read(int(m[2], 0), int(m[3], 0))
        except (ValueError, struct.error, TypeError) as e:
            raise Fail(f"value {text}: {e}")
        raise Fail(f"value {text}: no such kind")

    @staticmethod
    def offset(field, table, what):
        if field.startswith("+"):
            return int(field[1:], 0), None
        for name, fmt, off in table:
            if name == field:
                return off, struct.calcsize("<" + fmt)
        raise Fail(f"{what} has no field {field}: {', '.join(n for n, *_ in table)}")

    def sized(self, data, size, field):
        if size is not None and len(data) != size:
            raise Fail(f"{field} has {size} bytes, the value {len(data)}")
        return data

    # ---- the edits ----

    def edit(self, text):
        if text.startswith("py:"):
            return self.python(text[3:])
        self.load()
        try:
            head, _, rest = text.partition(":")
            if head.split("@")[0] == "text":
                changed = self.text(head, rest)
            else:
                target, _, rest = rest.partition(":")
                field, eq, val = rest.partition("=")
                if not eq:
                    raise Fail("an edit is STRUCTURE:TARGET:FIELD=VALUE")
                changed = getattr(self, "on_" + ({"label": "pv", "pvh": "pv", "ext": "pv", "mda1": "pv", "mda2": "pv"}.get(head)
                                                 or ("target" if head in TARGET else head if head in ("block", "lv", "disk", "ring", "pad", "slot", "jsec", "jent") else "nothing")))(
                    head, target, field, val, text)
            if not changed:
                raise Fail("the disk already holds these bytes")
        except (ld.Unsupported, ld.Bad) as e:
            raise Fail(str(e))
        finally:
            self.close()

    def python(self, code):
        """Code for a place found by following pointers, as a break's `py` edit in the catalog's runcheck: the same names are there."""
        def stack():
            self.load()
            return self.stack
        count, before = self.count, [os.stat(p).st_mtime_ns for p in self.paths]
        exec(code, {"newer": self.newer, "newest": self.newest, "moved": self.moved, "unreplayed": self.unreplayed, "restripe": self.restripe, "crashed": self.crashed, "tree": self.tree, "lv": lambda name: stack() and self.lv(name), "edit": self.edit, "stack": stack, "disks": self.paths, "struct": struct, "ld": ld, "re": re})
        if count == self.count and before == [os.stat(p).st_mtime_ns for p in self.paths]:
            raise Fail("the code wrote nothing")

    def newer(self, disk, mda, change, seqno=1, area=None):
        """Another text beside the current one: change(the text that metadata area `mda` of disk number `disk` names) with a seqno that is `seqno` higher,
        in a free place of the area, and slot 0 on it, every checksum right. area=(offset, size): in an area of its own there instead, whose header this
        writes, too. Returns the place of the area's header."""
        self.load()
        try:
            m = self.stack.pvs[disk].mdas[mda]
            old = m.text(0)
            text = re.sub(rb"(\n\s*seqno = )(\d+)", lambda x: x[1] + str(int(x[2]) + seqno).encode(), change(old.decode()).encode(), count=1)
            if text == old:
                raise Fail("newer(): the text stays as it is")
            f, at, size = m.disk, m.offset, m.size
            if area:
                at, size = area
                head = bytearray(m.raw[:40] + bytes(SECTOR_SIZE - 40))
                struct.pack_into("<QQ", head, 24, at, size)
                place = SECTOR_SIZE
            else:
                head, end = bytearray(m.raw), m.slots[0]["offset"] + len(old)
                place = -(-end // SECTOR_SIZE) * SECTOR_SIZE
                if place + len(text) > size or any(f.read(at + place, len(text))):
                    raise Fail("newer(): no free place behind the current text")
            struct.pack_into("<QQII", head, 40, place, len(text), ld.lvm_crc(text), 0)
            struct.pack_into("<I", head, 0, ld.lvm_crc(bytes(head[4:])))
            self.write(f, at + place, text, f"{f.path.name}: a text with a higher seqno")
            self.write(f, at, bytes(head), f"{f.path.name}: the metadata header at {at}")
            return at
        finally:
            self.close()

    def newest(self, change=None):
        """The first area gets a newer text in which the LVs a and b have changed places, and that `change` alters, too; every other area keeps the current one."""
        def both(t):
            t = re.sub(r"(?m)^(\s*)([ab]) \{", lambda m: f"{m[1]}{'ba'['ab'.index(m[2])]} {{", t)
            return change(t) if change else t
        return self.newer(0, 0, both)

    def moved(self, kind, name=None, stale=False):
        """The metadata of the first volume of this kind leads two of its blocks to each other's place, as sound metadata could: a change for a damaged
        block that a reader takes all the same. thin: the first two mappings of thin volume `name`; cache: the cache blocks of origin blocks 0 and 1.
        raid, integrity: the first two 4096-byte blocks of image 0, or of integrity volume `name` with their tags. writecache: the entries of origin blocks 0 and 1. stale: with the checksum of before."""
        self.load()
        edits, writes = [], []
        try:
            vg = self.stack.vgs["vg"]
            for lv in vg.lvs.values():
                for s in lv.segments:
                    if ld.seg_type(s)[0] != kind and not (kind == "raid" and s.val("raids", s.val("raid0_lvs"))) or name not in (None, lv.name):
                        continue
                    if kind in ("raid", "integrity"):
                        where = s.val("origin") if kind == "integrity" else ld.areas(s)[0][0][0]
                        d = self.stack.plain(vg, where)
                        x, y = d.read(0, 4096), d.read(4096, 4096)
                        writes = [(where, 0, y + x)]
                        if kind == "integrity":
                            i = ld.Integrity(self.stack.plain(vg, s.val("meta_dev")))
                            bs = SECTOR_SIZE << i.sb["log2_sectors_per_block"]
                            writes.append((s.val("meta_dev"), i.tags_at, b"".join(struct.pack("<I", ld.crc32c(struct.pack("<Q", k * bs // SECTOR_SIZE) + (y + x)[k * bs:(k + 1) * bs]) ^ 0xFFFFFFFF)
                                                                                  for k in range(8192 // bs))))
                        break
                    if kind == "writecache":
                        where = s.val("writecache")
                        m = ld.Writecache(self.stack.writecache_store(vg, s))
                        have, n = m.committed(), m.sb["block_size"] // SECTOR_SIZE
                        at = [(0, 64 + 16 * have[o]) for o in (0, n)]
                    elif kind == "thin":
                        where = vg.lvs[s.val("thin_pool")].segments[0].val("metadata")
                        m = ld.ThinMeta(self.stack.plain(vg, where))
                        n = m.tops()[s.val("device_id")]
                        while m.node(n, "mapping")[0] & 1:
                            n = struct.unpack("<Q", m.node(n, "mapping")[2][0])[0]
                        at = [(n, 32 + 8 * m.seen[n]["max"] + 8 * i) for i in (0, 1)]
                    else:
                        where = s.val("cache_pool") if s.val("metadata_start") is not None else vg.lvs[s.val("cache_pool")].segments[0].val("metadata")
                        m = ld.CacheMeta(self.stack.cache_parts(vg, s)[0])
                        rows, _ = m.walk(m.sb["mapping_root"], "array")
                        per = m.shape["max"]
                        at = []
                        for o in (0, 1):
                            i = next(i for i, x in enumerate(m.mapping) if x[1] & 1 and x[0] == o)
                            at.append((struct.unpack("<Q", dict(rows)[i // per])[0], 24 + 8 * (i % per)))
                    x, y = (struct.unpack_from("<Q", m.dev.read(b * 4096, 4096), o)[0] for b, o in at)
                    edits = [(b, o, v) for (b, o), v in zip(at, (y, x))]
                    break
                else:
                    continue
                break
            else:
                raise Fail(f"moved(): no {kind} volume")
        finally:
            self.close()
        for lv, o, v in writes:
            self.edit(f"lv:vg/{lv}:+{o}=hex:{v.hex()}")
        for b, o, v in edits:
            self.edit(f"lv:vg/{where}:+{b * 4096 + o}=le64:{v}" if stale or kind == "writecache" else f"block:vg/{where}:{b}+{o}=le64:{v}:{'btree' if kind == 'thin' else 'array'}")

    def crashed(self, pool="vpool"):
        """A cleanly stopped VDO volume as it is after a crash: the overwrites of its last session are in the recovery journal, and the block map still
        names the older blocks, which are there yet."""
        self.load()
        try:
            vg = self.stack.vgs["vg"]
            data = vg.lvs[pool].segments[0].val("data")
            dev = self.stack.dev(vg, data)
            v = ld.Vdo(dev)
            start, size = v.partitions[2]
            blocks = {}
            for i in range(size):
                b = dev.read((start + i) * 4096, 4096)
                h = struct.unpack_from("<QQQQBHQQBB", b, 0)
                if h[3] == v.sb["nonce"] and h[4] == 3 and h[2] % size == i and h[5]:
                    blocks[h[2]] = (b, h)
            tail = max(blocks)
            head = min(blocks[tail][1][:2])
            entries = [b[j * 512 + 3 + 16 * k:j * 512 + 19 + 16 * k] for n in range(head, tail + 1) for b, h in [blocks[n]] for j in range(1, 8) for k in range(b[j * 512 + 2])]
            old = {}
            for e in entries:
                if not e[0] & 3 and e[11] & 15:      # a data block that had an older one
                    old.setdefault(((e[1] >> 4) << 32 | struct.unpack_from("<I", e, 2)[0], e[0] >> 2 | (e[1] & 15) << 6), e[11:16])
            if not old:
                raise Fail(f"crashed(): no overwrite in journal blocks {head} to {tail}")
            print(f"lvmedit: crashed(): journal blocks {head} to {tail}, {len(old)} older blocks")
            for (page, slot), x in old.items():
                self.write_lv(dev, page * 4096 + 36 + 5 * slot, x, "a crash before the block map was written")
        finally:
            self.close()
        self.edit(f"vsb:vg/{data}:+265=le64:{head}")
        self.edit(f"vsb:vg/{data}:+40=le32:0")
        return head, tail

    @staticmethod
    def tree(v, lbn, height=0):
        """The block of the block map page over logical block `lbn` that is `height` levels above the leaves, and the entry in it on the way there."""
        leaf, slot = divmod(lbn, 812)
        index, root = divmod(leaf, v.sb["root_count"])
        slots = [slot]
        for _ in range(4):
            index, s = divmod(index, 812)
            slots.append(s)
        pbn = v.sb["root_origin"] + root
        for s in reversed(slots[height + 1:]):
            pbn = v.entry(v.page(pbn), s)[0]
        return pbn, slots[height]

    def restripe(self, name, chunk, size, n=None, layout=None):
        """The first `size` bytes of the raid5 or raid10 volume `name` in another order: stripes of `chunk` bytes over the first `n` images, as a reshape leaves them."""
        self.load()
        try:
            vg = self.stack.vgs["vg"]
            level, own = ld.RAID_TYPES[ld.seg_type(vg.lvs[name].segments[0])[0]]
            layout = own if layout is None else layout
            images = [i for i, _ in ld.areas(vg.lvs[name].segments[0])[0]]
            n = n or len(images)
            b, writes = self.stack.dev(vg, name).read(0, size), []
            if level == 10:      # two near copies
                for c in range(size // chunk):
                    row, d = divmod(c * 2, n)
                    writes += [(images[d + k], row * chunk, b[c * chunk:(c + 1) * chunk]) for k in (0, 1)]
            elif level == 5:
                for row in range(size // chunk // (n - 1)):
                    parity, used = 0, set()
                    for d in range(n - 1):
                        c, disk = row * (n - 1) + d, ld.raid_disk(5, layout, n, row, d)
                        x = b[c * chunk:(c + 1) * chunk]
                        parity ^= int.from_bytes(x, "little")
                        used.add(disk)
                        writes.append((images[disk], row * chunk, x))
                    writes.append((images[min(set(range(n)) - used)], row * chunk, parity.to_bytes(chunk, "little")))
            else:
                raise Fail(f"restripe(): not for raid level {level}")
            for lv, at, x in writes:
                self.write_lv(self.stack.plain(vg, lv), at, x, "a reshape")
        finally:
            self.close()

    def unreplayed(self, size=32768):
        """As after a crash: the first `size` bytes of each integrity volume are in its journal and not in the data yet. There lie older bytes (/old/journal), with their tags."""
        self.load()
        writes = []
        tag = lambda sector, b: struct.pack("<I", ld.crc32c(struct.pack("<Q", sector) + b) ^ 0xFFFFFFFF)  # noqa: E731
        try:
            vg = self.stack.vgs["vg"]
            for s in (s for lv in vg.lvs.values() for s in lv.segments if ld.seg_type(s)[0] == "integrity"):
                i, data = ld.Integrity(self.stack.plain(vg, s.val("meta_dev"))), self.stack.plain(vg, s.val("origin"))
                spb = 1 << i.sb["log2_sectors_per_block"]
                bs = SECTOR_SIZE * spb
                if any(x["used"] for x in i.journal()) or size // bs > i.per_sector * 8:
                    raise Fail("unreplayed(): the journal is in use, or its first section is too small")
                for n in range(size // bs):
                    b, old = data.read(n * bs, bs), content.stream("journal", "/old/journal", n * bs, bs, 2)
                    parts = [b[k * SECTOR_SIZE:(k + 1) * SECTOR_SIZE] for k in range(spb)]
                    writes.append((s.val("meta_dev"), 4096 + n % 8 * SECTOR_SIZE + n // 8 * i.entry_size, struct.pack("<Q", n * spb) + b"".join(x[504:] for x in parts) + tag(n * spb, b)))
                    writes += [(s.val("meta_dev"), 4096 + (8 + n * spb + k) * SECTOR_SIZE, x[:504]) for k, x in enumerate(parts)]
                    writes += [(s.val("origin"), n * bs, old), (s.val("meta_dev"), i.tags_at + n * 4, tag(n * spb, old))]
            for lv, at, b in writes:
                self.write_lv(self.stack.plain(vg, lv), at, b, "a crash before the journal was replayed")
        finally:
            self.close()

    def on_nothing(self, head, *a):
        raise Fail(f"no structure {head}")

    def pv(self, name):
        m = re.fullmatch(r"pv(\d+)", name)
        if not m or int(m[1]) >= len(self.stack.pvs):
            raise Fail(f"no disk {name}: pv0 is the first image")
        return self.stack.pvs[int(m[1])]

    def on_pv(self, head, target, field, val, what):
        p = self.pv(target)
        if head in ("mda1", "mda2"):
            i = int(head[3]) - 1
            if i >= len(p.mdas):
                raise Fail(f"{target} has no {head}")
            base, table = p.mdas[i].offset, MDA
        else:
            if not p.label:
                raise Fail(f"{target} has no valid label")
            at = p.label["at"] * 512
            base, table = {"label": (at, LABEL), "pvh": (p.pvh_at, PVH), "ext": (p.ext_at, EXT)}[head]
        off, size = self.offset(field, table, head)
        data = self.sized(self.value(val, lambda n: p.disk.read(base + off, n), p.disk), size, field)
        changed = self.write(p.disk, base + off, data, what)
        if not self.stale and not (head == "label" and field == "crc") and not (head.startswith("mda") and field == "checksum"):
            if head in ("mda1", "mda2"):
                self.seal_mda(p.disk, base)
            else:
                b = p.disk.read(at, 512)
                self.write(p.disk, at + 16, struct.pack("<I", ld.lvm_crc(b[20:])), "label crc")
        return changed

    def seal_mda(self, disk, base):
        b = disk.read(base, 512)
        self.write(disk, base, struct.pack("<I", ld.lvm_crc(b[4:])), "mda header checksum")

    def on_target(self, head, target, field, val, what):
        dev = self.lv(target)
        base, table, kind = TARGET[head]
        if head == "vsb":
            v = ld.Vdo(dev)
            if not v.formatted:
                raise Fail(f"{target} holds no VDO volume")
            base = v.sb_at
        off, size = self.offset(field, table, head)
        data = self.sized(self.value(val, lambda n: dev.read(base + off, n)), size, field)
        changed = self.write_lv(dev, base + off, data, what)
        if field not in ("csum", "checksum"):
            self.seal(dev, base // 4096, kind, what)
        return changed

    def on_block(self, head, target, field, val, what):
        m = re.fullmatch(r"(\w+)\+(\w+)", field)
        if m and m[1] in BLOCKS:      # where the block lies depends on how many transactions the kernel made
            at, deeper = BLOCKS[m[1]]
            dev = self.lv(target)
            n = struct.unpack("<Q", dev.read(at, 8))[0]
            for skip in deeper:
                n = struct.unpack("<Q", dev.read(n * 4096 + skip, 8))[0]
            field = f"{n}+{m[2]}"
            m = re.fullmatch(r"(\w+)\+(\w+)", field)
        val, _, kind = val.rpartition(":")
        if not m or not val:
            raise Fail("block:VG/LV:BLOCK+OFFSET=VALUE:KIND")
        dev, n, off = self.lv(target), int(m[1], 0), int(m[2], 0)
        if off >= 4096:
            raise Fail(f"offset {off} is past the block")
        changed = self.write_lv(dev, n * 4096 + off, self.value(val, lambda k: dev.read(n * 4096 + off, k)), what)
        self.seal(dev, n, kind, what)
        return changed

    def on_lv(self, head, target, field, val, what):
        dev = self.lv(target)
        off, _ = self.offset(field, (), "lv")
        return self.write_lv(dev, off, self.value(val, lambda n: dev.read(off, n)), what)

    def journal(self, target):
        dev = self.lv(target)
        j = ld.Integrity(dev)
        if not j.formatted:
            raise Fail(f"{target} holds no integrity superblock")
        return dev, j

    def on_jsec(self, head, target, field, val, what):
        dev, j = self.journal(target)
        a, _, b = field.partition("-")
        b = str(j.sb["journal_sections"] - 1) if b == "end" else b
        if int(b or a) >= j.sb["journal_sections"]:
            raise Fail(f"the journal has {j.sb['journal_sections']} sections")
        # how many sections the driver has used by then depends on the time: a section that has this sequence already is no error
        return bool([self.write_lv(dev, 4096 + (s * j.section_sectors + n) * 512 + 504, struct.pack("<Q", ld.COMMIT_IDS[int(val)] ^ ((s << 32) ^ n)), what)
                    for s in range(int(a), int(b or a) + 1) for n in range(j.section_sectors)])

    def on_jent(self, head, target, field, val, what):
        dev, j = self.journal(target)
        n, _, section = field.partition("@")
        n, base, (sector, seed, identity) = int(n), 4096 + int(section or 0) * j.section_sectors * 512, val.split("*")
        spb = 1 << j.sb["log2_sectors_per_block"]
        if j.sb["integrity_tag_size"] != 4 or n >= j.per_sector * 8 or int(sector) % spb:
            raise Fail("only a 4-byte tag, in one section, at the first sector of a block")
        sector = int(sector)
        data = content.stream(seed, identity, sector * 512, 512 * spb, 2)
        tag = struct.pack("<I", ld.crc32c(struct.pack("<Q", sector) + data) ^ 0xFFFFFFFF)
        # each 512-byte part of the block keeps its commit id, and the entry holds the 8 bytes that stood there
        last = b"".join(data[k * 512 + 504:k * 512 + 512] for k in range(spb))
        self.write_lv(dev, base + n % 8 * 512 + n // 8 * j.entry_size, struct.pack("<Q", sector) + last + tag, what)
        return any([self.write_lv(dev, base + (8 + n * spb + k) * 512, data[k * 512:k * 512 + 504], what + " data") for k in range(spb)])

    def on_disk(self, head, target, field, val, what):
        d = self.pv(f"pv{target}").disk
        off, _ = self.offset(field, (), "disk")
        return self.write(d, off, self.value(val, lambda n: d.read(off, n), d), what)

    # ---- a text's place in its area ----

    def slot_of(self, target, name):
        """(the area, the slot, the slot's text as stored) of `mda1` or `mda1.slot1`."""
        p, m = self.pv(target), re.fullmatch(r"mda([12])(?:\.slot([01]))?", name)
        if not m or int(m[1]) > len(p.mdas):
            raise Fail(f"{target} has no {name}")
        area, n = p.mdas[int(m[1]) - 1], int(m[2] or 0)
        raw = next((e["raw"] for e in self.stack.texts if e["pv"] is p and e["mda"] == int(m[1]) - 1 and e["slot"] == n), None)
        return p.disk, area, area.slots[n], raw

    def put_ring(self, disk, area, start, raw, what):
        first = min(len(raw), area.size - start)
        changed = self.write(disk, area.offset + start, raw[:first], what)
        if first < len(raw):
            changed |= self.write(disk, area.offset + 512, raw[first:], what + " (wrapped)")
        return changed

    def set_slot(self, disk, area, slot, offset, raw):
        changed = self.write(disk, slot["at"], struct.pack("<QQI", offset, len(raw), ld.lvm_crc(raw)), "raw_locn offset, size and checksum")
        self.seal_mda(disk, area.offset)
        return changed

    def movable(self, target, field):
        disk, area, slot, raw = self.slot_of(target, field)
        if raw is None or "." in field:
            raise Fail(f"{target} {field}: slot 0 holds no text")
        if area.slots[1]["offset"]:
            raise Fail(f"{target} {field}: slot 1 is in use")
        return disk, area, slot, raw

    def on_ring(self, head, target, field, val, what):
        disk, area, slot, raw = self.movable(target, field)
        start = area.size - len(raw) + int(val[4:], 0) if val.startswith("end+") else int(val, 0)
        if not 512 <= start < area.size or len(raw) > area.size - 512:
            raise Fail(f"no place for the text at {start}")
        self.put_ring(disk, area, slot["offset"], bytes(len(raw)), "the text's old place")
        self.put_ring(disk, area, start, raw, "the text")
        return self.set_slot(disk, area, slot, start, raw)

    def on_pad(self, head, target, field, val, what):
        disk, area, slot, raw = self.movable(target, field)
        end = raw[-1:] if raw[-1:] == b"\0" else b""
        body, n = raw[:len(raw) - len(end)], int(val, 0) - len(raw)
        if n < 2 or len(raw) + n > area.size - 512:
            raise Fail(f"cannot pad {len(raw)} bytes to {val}")
        lines = (b"#" + b"-" * 62 + b"\n") * (n // 64)
        rest = n - len(lines)
        if rest == 1:
            lines, rest = lines[:-64], 65
        raw = body + lines + (b"#" + b"-" * (rest - 2) + b"\n" if rest else b"") + end
        self.put_ring(disk, area, slot["offset"], raw, "the padded text")
        return self.set_slot(disk, area, slot, slot["offset"], raw)

    def on_slot(self, head, target, field, val, what):
        disk, area, slot, raw = self.slot_of(target, field)
        if val.startswith("cut:") and raw:
            return self.set_slot(disk, area, slot, slot["offset"], raw[:-int(val[4:])])
        m, ring = re.fullmatch(r"seqno:(\d+)", val), disk.read(area.offset, area.size)
        if not m:
            raise Fail("slot:pvN:mdaM.slotS=seqno:N")
        hits = []
        for x in re.finditer(rb"^seqno = " + m[1].encode() + rb"$", ring, re.M):
            start = ring.rfind(b"\0", 0, x.start()) + 1
            start += -start % 512           # a text starts on a sector; the one before it ends with a NUL
            end = ring.find(b"\0", x.start()) + 1
            if start < x.start() < end:
                hits.append((start, ring[start:end]))
        if len(hits) != 1:
            raise Fail(f"{len(hits)} texts with seqno {m[1]} in the area")
        return self.set_slot(disk, area, slot, *hits[0])

    # ---- the text ----

    def text(self, head, rest):
        m = re.fullmatch(r"(?s)([^:]+):\s?(.*?) ?=> ?(.*)", rest)
        if not m:
            raise Fail("text:VG[/PATH]: OLD => NEW")
        path, old, new = m[1], unescape(m[2]), unescape(m[3])
        only = head.partition("@")[2]
        name, slash, inside = path.partition("/")
        vg = self.stack.vgs.get(name)
        if vg is None:
            raise Fail(f"no readable VG {name}")
        where = re.fullmatch(r"pv(\d+)\.mda([12])(?:\.slot([01]))?", only) if only else None
        if only and not where:
            raise Fail("text@pvN.mdaM or text@pvN.mdaM.slotS")
        changed = False
        for e in self.stack.texts:
            if where:
                if (e["pv"].number, e["mda"] + 1, e["slot"]) != (int(where[1]), int(where[2]), int(where[3] or 0)):
                    continue
            elif e["slot"] or e["raw"] != vg.source["raw"]:
                continue
            t = e["text"]
            node = e["vg"]
            if node is None:
                raise Fail("this area's text does not parse")
            if slash and not inside:
                lo, hi = 0, len(e["raw"]) - (e["raw"][-1:] == b"\0")
            else:
                for part in inside.split("/") if inside else []:
                    node = node.get(part)
                    if node is None:
                        raise Fail(f"the text has no {path}")
                lo, hi = node.kstart, node.end
            raw = e["raw"]
            if old == b"*":
                if not inside:
                    raise Fail("`*` needs a section or a key")
                at, old = lo, raw[lo:hi]
            elif old.startswith(b"re:"):
                hits = list(re.finditer(old[3:], raw[lo:hi]))      # a regular expression that matches once: the line of a key whose value varies
                if len(hits) != 1:
                    raise Fail(f"{old!r} matches {len(hits)} times in {path}")
                at, old = lo + hits[0].start(), hits[0][0]
            elif old:
                n = raw.count(old, lo, hi)
                if n != 1:
                    raise Fail(f"{old!r} is there {n} times in {path}")
                at = raw.index(old, lo, hi)
            else:
                at = raw.index(b"\n", lo) + 1 if node.children is not None and (inside or not slash) else lo
            changed |= self.put_text(e, raw[:at] + new + raw[at + len(old):], f"text of {name}")
        return changed

    def put_text(self, e, raw, what):
        """The new text at the old one's place: refused when it would run into another text the area's slots name."""
        m = e["pv"].mdas[e["mda"]]
        s, disk = m.slots[e["slot"]], e["pv"].disk
        ring = m.size - 512
        if len(raw) > ring:
            raise Fail(f"a text of {len(raw)} bytes does not fit the area")
        other = m.slots[1 - e["slot"]]
        if other["offset"] and other["offset"] != s["offset"]:
            gap = (other["offset"] - s["offset"]) % ring
            if gap < len(raw):
                raise Fail("the new text would overwrite the other slot's")
        old_len, start = s["size"], s["offset"]
        data = raw + bytes(max(0, old_len - len(raw)))   # what a shorter text leaves is zeroed
        first = min(len(data), m.size - start)
        changed = self.write(disk, m.offset + start, data[:first], what)
        if first < len(data):
            changed |= self.write(disk, m.offset + 512, data[first:], what + " (wrapped)")
        if not self.stale:
            self.write(disk, s["at"] + 8, struct.pack("<QI", len(raw), ld.lvm_crc(raw)), "raw_locn size and checksum")
            self.seal_mda(disk, m.offset)
        return changed


def unescape(t):
    table = {"n": b"\n", "t": b"\t", "r": b"\r", "\\": b"\\"}
    out = b""
    for part in re.split(r"(\\x[0-9a-fA-F]{2}|\\[ntr\\])", t):
        out += bytes([int(part[2:], 16)]) if part.startswith("\\x") else table[part[1]] if re.fullmatch(r"\\[ntr\\]", part) else part.encode()
    return out


def main(argv):
    stale = False
    if "--checksum" in argv:
        i = argv.index("--checksum")
        if argv[i + 1:i + 2] not in (["recompute"], ["stale"]):
            print("lvmedit: --checksum recompute|stale", file=sys.stderr)
            return 2
        stale = argv[i + 1] == "stale"
        argv = argv[:i] + argv[i + 2:]
    if "--" not in argv or not argv.index("--") or argv[-1] == "--":
        print("usage: lvmedit.py IMG... -- EDIT... [--checksum recompute|stale]", file=sys.stderr)
        return 2
    i = argv.index("--")
    ed = Editor(argv[:i], stale)
    for e in argv[i + 1:]:
        try:
            ed.edit(e)
        except Fail as x:
            print(f"lvmedit: {e[:60]}: {x}")      # on stdout, after the edits before it: a failing step shows its last lines
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
