#!/usr/bin/env python3
"""Edits of VDO structures whose place is known only from the volume itself. Used from lvmedit.py's `py:` edits:

    py:import vdoedit as v; v.Volume(lv, edit, "^_pool_vdata").leaf_unused()

Every method checks that it finds what it edits and fails otherwise. Layouts: linux:drivers/md/dm-vdo/encodings.h (journals, block map,
reference counts), linux:drivers/md/dm-vdo/indexer/index-layout.c, open-chapter.c and delta-index.c (the deduplication index)."""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "tools" / "corpus").is_dir()) / "tools" / "corpus" / "common"))
import lvmdisk as ld  # noqa: E402
import memlimit  # noqa: E402,F401  (a limit for this process)

BLOCK = 4096


class Volume:
    def __init__(self, lv, edit, name):
        self.dev, self.edit, self.name = lv(name), edit, name
        self.vdo = ld.Vdo(self.dev)
        if not self.vdo.formatted or not self.vdo.sb["crc_ok"]:
            raise ValueError(f"{name} holds no VDO volume")

    def block(self, n):
        return self.dev.read(n * BLOCK, BLOCK)

    def write(self, at, data):
        self.edit(f"lv:{self.name}:+{at}=hex:{bytes(data).hex()}")

    def shift(self, blocks):
        """Every stored block number counts from `blocks` before the device's start, as lvm_import_vdo leaves a volume: no block moves. For a volume that
        was never written: no block map page or journal entry with a number of its own is looked for."""
        g, sb = self.vdo.geometry, self.vdo.sb
        if g["major"] != 5 or g["bio_offset"] or self.vdo.pages()[1]:
            raise ValueError(f"{self.name} has a bio_offset already, no place for one, or mapped blocks")
        q = lambda n: struct.pack("<Q", n)  # noqa: E731
        raw = bytearray(self.vdo.raw_sb)
        places = [68, 128, 136, *(145 + 25 * i + 1 for i in range(sb["partition_count"])), 365, 373, 418]
        for at in places:
            raw[at:at + 8] = q(struct.unpack_from("<Q", raw, at)[0] + blocks)
        for at in places:
            self.edit(f"vsb:{self.name}:+{at}=hex:{bytes(raw[at:at + 8]).hex()}")
        head = bytearray(self.vdo.raw)
        for at, n in ((56, blocks), (68, g["index_start"] + blocks), (80, g["data_start"] + blocks)):
            head[at:at + 8] = q(n)
        self.edit(f"geo:{self.name}:+56=hex:{bytes(head[56:88]).hex()}")

    # -- block map

    def leaf_unused(self):
        """The header bytes of the first leaf that no reader looks at."""
        page = self.vdo.pages()[0]["leaf"][0]
        self.write(page * BLOCK + 24, b"\xff" * 8)
        self.write(page * BLOCK + 33, b"\x01\xff\xff")

    def leaf_of(self, lbn):
        """(leaf page, slot) of a logical block, by the pages on disk."""
        leaf, slot = divmod(lbn, 812)
        index, root = divmod(leaf, self.vdo.sb["root_count"])
        slots = []
        for _ in range(4):
            index, s = divmod(index, 812)
            slots.append(s)
        page = self.vdo.sb["root_origin"] + root
        for s in reversed(slots):
            page = self.vdo.entry(self.vdo.page(page), s)[0]
        return page, slot

    def stale_leaves(self):
        """Of the leaves of the LV's bytes 0, 4, 8 and 12 MiB (the LV starts 128 blocks into the volume) the first gets the nonce of another volume, the second says it was never
        initialised, the third has another minor version; their entries stay. The fourth is left."""
        pages = []
        for lbn in (128, 1152, 2176, 3200):
            page, slot = self.leaf_of(lbn)
            raw = self.vdo.page(page) if page else None
            if raw is None or self.vdo.entry(raw, slot)[1] == 0:
                raise ValueError(f"block {lbn} is not mapped")
            pages.append(page)
        if len(set(pages)) != 4:
            raise ValueError(f"leaves {pages}")
        self.write(pages[0] * BLOCK + 8, struct.pack("<Q", self.vdo.sb["nonce"] + 1))
        self.write(pages[1] * BLOCK + 32, b"\0")
        self.write(pages[2] * BLOCK + 4, struct.pack("<I", 2))

    def one_fragment(self, byte):
        """Each compressed block gets one fragment of 4059 bytes that decodes to 4096 times `byte`; all blocks in it move to slot 0,
        so every block of the volume reads as `byte`. Equal blocks written together share one, which the kernel then stores uncompressed."""
        for lit in range(1, 4059):
            out, n = bytearray(), BLOCK - 12 - lit
            for literals, match in ((lit, n), (12, 0)):
                out.append(min(literals, 15) << 4 | min(max(match - 4, 0), 15))
                for x in ([literals - 15] if literals >= 15 else []):
                    out += b"\xff" * (x // 255) + bytes([x % 255])
                out += bytes([byte]) * literals
                if match:
                    out += b"\x01\0"
                    if match - 4 >= 15:
                        out += b"\xff" * ((match - 19) // 255) + bytes([(match - 19) % 255])
            if len(out) == 4059:
                break
        else:
            raise ValueError("no LZ4 block of 4059 bytes")
        if ld.lz4_block(bytes(out), BLOCK) != bytes([byte]) * BLOCK:
            raise ValueError("the LZ4 block does not decode")
        done = set()
        leaves = self.vdo.pages()[0]["leaf"]
        for page in leaves:
            raw = self.vdo.page(page)
            for slot in range(812):
                pbn, state = self.vdo.entry(raw, slot)
                if state == 1:
                    raise ValueError(f"block {pbn} went uncompressed to disk")
                if state < 2:
                    continue
                done.add(pbn)
                if state != 2:
                    self.write(page * BLOCK + 36 + 5 * slot, [raw[36 + 5 * slot] & 0xF0 | 2])
        if not done:
            raise ValueError("no compressed block")
        for pbn in done:
            self.write(pbn * BLOCK + 8, struct.pack("<14H", 4059, *[0] * 13))
            self.write(pbn * BLOCK + 36, out)

    # -- recovery journal

    def journal(self):
        """{sequence number: (block, its bytes)} of the valid blocks."""
        start, count = self.vdo.partitions[2]
        out = {}
        for i in range(count):
            b = self.block(start + i)
            seq, nonce, kind = struct.unpack_from("<QQB", b, 16)
            if nonce == self.vdo.sb["nonce"] and kind == 3 and seq & (count - 1) == i and b[51] == (seq // count) & 0x7F | 0x80:
                out[seq] = (start + i, b)
        return out

    def live(self, least=1):
        j = {s: x for s, x in self.journal().items() if s >= self.vdo.sb["journal_start"]}
        if len(j) < least or max(j) - min(j) + 1 != len(j):
            raise ValueError(f"live journal blocks: {sorted(j)}, at least {least} in a row wanted")
        return j

    def old_type(self):
        """Every live block with entries states the format of type 1."""
        for at, b in self.live().values():
            self.write(at * BLOCK + 32, [1])

    @staticmethod
    def entries(b):
        """The 16-byte entries of a journal block: 31 in a sector."""
        return [b[(i // 31 + 1) * 512 + 3 + 16 * (i % 31):][:16] for i in range(struct.unpack_from("<H", b, 33)[0])]

    def old_entries(self):
        """The one live block in the format of type 1, entries of 11 bytes, 46 in a sector: each entry as an increment with its new mapping,
        and where it had an old mapping, a decrement of the same slot with that one directly after it."""
        (at, b), = self.live().values()
        entries = []
        for e in self.entries(b):
            if e[0] & 3 > 1:
                raise ValueError("an entry of another kind")
            entries.append(bytes([e[0] & 0xFC | (e[0] & 3) * 2 + 1]) + e[1:11])
            if e[11] & 15:
                entries.append(bytes([e[0] & 0xFC]) + e[1:6] + e[11:16])
        if len(entries) <= 46 or not any(not e[0] & 3 for e in entries):
            raise ValueError(f"{len(entries)} entries: no second sector, or no decrement")
        self.write(at * BLOCK + 32, struct.pack("<BH", 1, len(entries)))
        for s in range(7):
            part = entries[46 * s:46 * s + 46]
            data = bytes(b[51:53]) + bytes([len(part)]) + b"".join(part)
            if data.ljust(512, b"\0") != b[(s + 1) * 512:(s + 2) * 512]:
                self.write(at * BLOCK + (s + 1) * 512, data.ljust(512, b"\0"))

    def bad_entry(self):
        """In the block two before the newest, the first entry of sector 1 maps its block to 0xffffffff, outside the volume."""
        j = self.live(4)
        at, b = j[max(j) - 2]
        if b[512 + 3] & 3 or not b[512 + 2] or b[512 + 9] & 0xF0:
            raise ValueError("sector 1 does not begin with a data entry")
        self.write(at * BLOCK + 512 + 10, b"\xff" * 4)

    def unwritten_leaf(self):
        """The leaf that the live journal maps into, and that was never written, holds a page of another volume: nonce one higher, the rest
        right, every entry naming the block of the journal's entry for the lowest slot."""
        data = [e for _, (_, b) in sorted(self.live().items()) for e in self.entries(b) if not e[0] & 3]
        where = lambda e: ((e[1] >> 4) << 32 | struct.unpack_from("<I", e, 2)[0], e[0] >> 2 | (e[1] & 15) << 6)  # noqa: E731
        page = where(data[0])[0]
        first = min((e for e in data if where(e)[0] == page), key=where)[6:11]
        if self.vdo.page(page) is not None or first[0] & 15 != 1:
            raise ValueError(f"page {page} is valid on disk, or the first block is not mapped")
        head = struct.pack("<IIQQ8xB3x", 4, 1, self.vdo.sb["nonce"] + 1, page, 1)
        self.write(page * BLOCK, head + bytes(first) * 812)

    def hole(self):
        """The block before the newest one was never written."""
        j = self.live(4)
        top = max(j)
        for at, b in j.values():
            if max(struct.unpack_from("<QQ", b, 0)) > top - 2:
                raise ValueError("a head is past the hole")
        self.write(j[top - 1][0] * BLOCK, bytes(BLOCK))

    def torn(self, sector, back=0):
        """`sector` of the newest block (or of the block `back` before it) keeps the check byte of an older turn."""
        j = self.live()
        at, b = j[max(j) - back]
        if not b[sector * 512 + 2]:
            raise ValueError(f"sector {sector} holds no entries")
        self.write(at * BLOCK + sector * 512, [b[51] ^ 0xFF])

    def empty(self):
        """The newest block counts no entries; for a volume that was stopped cleanly."""
        j = self.journal()
        at, b = j[max(j)]
        self.write(at * BLOCK + 33, b"\0\0")
        for s in range(1, 8):
            if b[s * 512 + 2]:
                self.write(at * BLOCK + s * 512 + 2, b"\0")

    # -- slab depot

    def commit_behind(self):
        """The counts miss the last entry of slab 0's journal, and their commit point says so; the summary marks the slab for the replay."""
        sb, slab = self.vdo.sb, self.vdo.slabs()[0]
        counts = slab + sb["data_blocks"]
        best = None
        for i in range(sb["slab_journal"]):
            b = self.block(counts + sb["ref_count_blocks"] + i)
            _, seq, _, nonce, kind, inc, n = struct.unpack_from("<QQQQBBH", b, 0)
            if nonce == sb["nonce"] and kind == 2 and n and (best is None or seq > best[0]):
                best = seq, n, b
        if best is None or best[1] < 2:
            raise ValueError("slab 0's journal holds no entries")
        seq, n, b = best
        low, high = struct.unpack_from("<HB", b, 36 + 3 * (n - 1))
        sbn, plus = low | (high & 0x7F) << 16, high >> 7
        at = (counts + sbn // (504 * 8)) * BLOCK + sbn % (504 * 8) // 504 * 512
        point, = struct.unpack("<Q", self.dev.read(at, 8))
        count, = self.dev.read(at + 8 + sbn % 504, 1)
        if point != seq << 16 | n - 1 or not plus or not 1 <= count < 254:
            raise ValueError(f"commit point {point:#x}, last entry {seq}.{n - 1} (increment: {plus}), count {count}")
        self.write(at, struct.pack("<Q", point - 1))
        self.write(at + 8 + sbn % 504, [count - 1])
        entry = self.vdo.partitions[3][0] * BLOCK
        tail, flags = self.dev.read(entry, 2)
        if not flags & 0x80:
            self.write(entry + 1, [flags | 0x80])

    # -- deduplication index

    def index(self):
        """{(kind, instance): (block, count)} of the regions, blocks counted from the volume's start."""
        start = self.vdo.geometry["index_start"] - self.vdo.geometry["bio_offset"]
        return self.regions(start, start, None)

    def regions(self, block, start, first):
        b = self.block(block)
        magic, _, kind, version, count, _ = struct.unpack_from("<QQHHHH", b, 0)
        if magic != 0x416C6252676E3031:
            raise ValueError(f"no region table in block {block}")
        rows = [struct.unpack_from("<QQIHH", b, 24 + 24 * i) for i in range(count)]
        first = rows[0][0] if first is None else first
        return {"type": kind, "table": b, "first": first, "rows": {(k, i): (start + at - first, n) for at, n, _, k, i in rows}}

    def newest_save(self):
        """The regions of the newest valid save."""
        start = self.vdo.geometry["index_start"] - self.vdo.geometry["bio_offset"]
        top, found = self.index(), []
        for (kind, _), (at, _) in top["rows"].items():
            if kind == 202:
                r = self.regions(at, start, top["first"])
                stamp, = struct.unpack_from("<Q", r["table"], 24 + 24 * len(r["rows"]))
                if r["type"] == 2 and stamp:
                    found.append((stamp, at, r["rows"]))
        if not found:
            raise ValueError("no valid index save")
        return max(found)[2]

    def open_chapter(self):
        at = next(v[0] for k, v in self.newest_save().items() if k[0] == 303) * BLOCK
        head = self.dev.read(at, 14)
        if head[:10] != b"ALBOC02.00" or not struct.unpack_from("<I", head, 10)[0]:
            raise ValueError("the open chapter holds no record")
        return at

    def discard_open_chapter(self):
        self.write(self.open_chapter(), bytes(BLOCK))

    def advice(self, state=None, pbn=None):
        """The first record of the saved open chapter points nowhere: another mapping state, or another block."""
        at = self.open_chapter() + 14
        if state is not None:
            self.write(at + 17, [state])
        if pbn is not None:
            self.write(at + 18, struct.pack("<Q", pbn))

    def big_endian_page(self, chapter):
        """The header of the first index page of a closed chapter (dense index of 256 MB: 70 pages of 32 KiB) in big-endian order."""
        at = self.index()["rows"][(201, 65535)][0] * BLOCK + 32768 * (1 + 70 * chapter)
        h = self.dev.read(at, 20)
        _, virtual, first, count = struct.unpack("<QQHH", h)
        if virtual != chapter or first or not count:
            raise ValueError(f"not the first index page of chapter {chapter}: {h.hex()}")
        self.write(at, struct.pack(">QQHH", *struct.unpack("<QQHH", h)))
