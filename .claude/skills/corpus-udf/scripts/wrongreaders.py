#!/usr/bin/env python3
"""Readers with one mistake each, on top of the tally's parser (tools/corpus/common/tally_udf.py Volume). They prove a line of
catalog/udf/case-shows.tsv: the line's third column names the mistake, and with it the case must read differently than without.

What is compared: the volume's names, partitions, integrity descriptor and root, and under the case's own folder every path with its
type, size and stored bytes; for a case without a folder every path of the volume. A reader that finds nothing, or stops at an error, reads
differently. A volume with several cases of the second kind proves only that one of them makes the difference.

Usage: wrongreaders.py [--verbose] IMAGE.raw...    the slug is the file's name up to `-img0` or the suffix. Exit 1 when a named reader reads the same
"""
import datetime
import re
import struct
import sys
import unicodedata
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools" / "corpus" / "common"))
import casebook  # noqa: E402
import tally_udf as tu  # noqa: E402

SHOWS = ROOT / "catalog" / "udf" / "case-shows.tsv"
BREAKS = SHOWS.with_name("break-shows.tsv")                    # the same of the breaks: the reader is the fourth column
PLAN = SHOWS.with_name("break-plan.tsv")
CATALOG = SHOWS.parent
get, Unreadable = tu.get, tu.Unreadable
FAILS = (Unreadable, ValueError, struct.error)                               # what a broken volume causes; any other exception is a fault of this file


class Never(Exception):
    """The reader does not come back: it goes round, or it crashes. Another outcome than a failure"""


class Right(tu.Volume):
    """The reader without a mistake; a mistake overrides one method."""
    FALLBACK = True
    LISTS = 12                                                 # characteristics that keep a name out of the list: deleted, parent; hidden is read as told

    def size(self, e):
        return e["size"]

    def runs(self, e):
        return e["extents"]

    def is_data(self, kind):
        return kind == 0

    def offset(self, at):
        return at

    def stored(self, e):
        """(size, [(offset, CRC-32)] of each block that is not all zero): a file of gigabytes without data costs nothing. By blocks, as the
        driver maps them: a block belongs to the extent that holds its first byte, and is given whole, whatever length the extent has"""
        size, out, at = self.size(e), [], 0
        if e["form"] == 3:
            return size, zlib.crc32(e["inline"][:size])
        for t, ln, blk, p in self.runs(e):
            if self.is_data(t):
                for k in range(-(-at // self.bs) * self.bs, min(at + ln, size, at + (64 << 20)), self.bs):
                    d = self.block(self.physical(blk + (k - at) // self.bs, p))[:size - k]
                    if any(d):
                        out.append((self.offset(k), zlib.crc32(d.rstrip(b"\0"))))
            at += ln
        return size, tuple(sorted(out))

    def prevailing(self, seq):
        """Nothing counts of sequences that lead round (super.c: too many pointers)"""
        return ({}, {}) if any(x["end"] == "too many pointers" for x in self.sequences.values()) else super().prevailing(seq)

    def read_lvid(self):
        """Integrity descriptors that lead round count for none (super.c: too many LVID indirections)"""
        super().read_lvid()
        if len({x["block"] for x in self.lvids}) < len(self.lvids):
            self.lvid = None

    def fids(self, e):
        """The length of an entry's own use is a multiple of 4 and its tag covers the whole entry (directory.c udf_verify_fi; ECMA-167 4/14.4.6)"""
        out = super().fids(e)
        if any(len(x["raw"]) > self.bs for x in out):
            raise Unreadable("an entry longer than a block")
        if any(len(x["use"]) % 4 or get(x["raw"], "td", "tag.crc_length") != len(x["raw"]) - 16 for x in out):
            raise Unreadable("an entry whose lengths do not fit")
        return out

    def link_count(self, stored):
        return stored

    def icb(self, block, part, hidden=False):
        """Only the place of an entry is compared with the partition's length (inode.c udf_read_inode); data, lists, the file set descriptor
        and the metadata file's extents are read wherever they lie, as long as the disk goes on. A next list that is too long stops a reader
        that needs it, not one that has the whole file before it"""
        m = self.maps[part] if part < len(self.maps) else {}
        if m.get("blocks") is not None and block >= m["blocks"] and self.BOUNDS:
            raise Unreadable(f"block {block} of a partition of {m['blocks']}")
        e = super().icb(block, part, hidden)
        if str(e["refused"]).startswith("tag ") and m.get("kind") == "metadata" and m.get("mirror") and self.FALLBACK:
            main, m["file"] = m.get("file"), m["mirror"]              # UDF 2.60 2.2.13: an unreadable block is read from the other file
            try:
                e = super().icb(block, part, hidden)
            finally:
                m["file"] = main
        if e["refused"] == "allocation extent length" and sum(x[1] for x in e["extents"]) >= e["size"]:
            e["refused"] = None
        if e["refused"] == "endless allocation descriptors" and sum(x[1] for x in e["extents"]) >= e["size"]:
            done, n = [], 0                                    # a loop that brings extents: the driver stops where the file ends
            for x in e["extents"]:
                if n >= e["size"]:
                    break
                done, n = [*done, x], n + x[1]
            e.update(refused=None, extents=done, looped=True)
        return e

    BOUNDS = TABLE = True

    # -- sparable partitions: what the standard asks, which is more than the driver does
    def read_sparing(self, m):
        """A table of UDF 1.50 may have a tag of zeros (OSTA 1.50 2.2.11); a table may be longer than a block (2.60 2.2.12); of two sound
        tables the one with the higher sequence number is the current one. Without any sound table the old places cannot be trusted"""
        super().read_sparing(m)
        old = int.from_bytes(m["raw"][28:30], "little") <= 0x150
        for t in m["spare"]:
            if "problems" not in t:
                continue
            d = self.disk.read(t["location"] * self.bs, 56 + 8 * t["n"])
            t["entries"] = [struct.unpack_from("<II", d, 56 + 8 * k) for k in range((len(d) - 56) // 8)]
            tag = not t["problems"] and get(d, "sparing", "tag.ident") == 0 or old and not any(d[:16])
            t["valid"] = bool(tag) and t["ident"][1].startswith("*UDF Sparing Table") and 56 + 8 * t["n"] <= max(self.bs, m["table_size"])
        m["spare"].sort(key=lambda t: (not t["valid"], -t.get("sequence", 0)))

    def table_of(self, part):
        """The sparing table in use of a sparable partition, None for another kind"""
        m = self.maps[part] if part < len(self.maps) else {"kind": None}
        return next((t for t in m["spare"] if t["valid"]), None) if m["kind"] == "sparable" else None

    def physical(self, block, part):
        """Every entry counts, wherever a marker or a higher number stands before it (wrudf appends behind both)"""
        t = self.table_of(part)
        if t is None:
            return super().physical(block, part)
        m = self.maps[part]
        if m["blocks"] is not None and block >= m["blocks"] + m["packet"]:
            return super().physical(block, part)
        packet = block & ~(m["packet"] - 1)
        for orig, mapped in t["entries"]:
            if orig == packet and orig < 0xFFFFFFF0:
                return mapped + (block & (m["packet"] - 1))
        return m["start"] + block

    def tagged(self, block, location=None):
        d, name, bad = super().tagged(block, location)
        return d, name, bad if get(d, "td", "tag.version") in (2, 3) or not any(d[:16]) else [*bad, "version"]

    def read_maps(self):
        """A table that does not fit the block, or has no room for its count of maps, is refused"""
        d = self.records["lvd"]["data"]
        n, maps = get(d, "lvd", "map_table_length"), get(d, "lvd", "maps")
        if self.TABLE and (n > len(d) - 440 or maps > n // 6):
            self.errors.append("the table of the partition maps")
            return
        super().read_maps()

    def target(self, data):
        """The target of a symbolic link, by its components (symlink.c udf_pc_to_char); one that ends behind the data stops the reader"""
        at, out = 0, []
        while at < len(data):
            n = data[at + 1] if at + 4 <= len(data) else 256
            if at + 4 + n > len(data):
                raise Unreadable("a component ends behind the link's data")
            if data[at] in (1, 2) and not (data[at] == 1 and n):       # the root: what stands in front of it no longer counts
                out = [b""]
            elif 2 < data[at] < 6:                             # the driver steps over a component of any other kind
                out.append(self.component(data[at], data[at + 4:at + 4 + n], int.from_bytes(data[at + 2:at + 4], "little")))
            at += 4 + (0 if data[at] in self.NAMELESS else n)
        out = b"/" if out == [b""] else b"/".join(out)
        if len(out) >= self.LONGEST:
            raise Unreadable("a target longer than a path")
        return out

    def link(self, e):
        """A link whose first block is not recorded has no target (symlink.c:120-124: EFSCORRUPTED; with a hole there, Linux 7.3 crashes)"""
        if e["form"] != 3 and (not e["extents"] or e["extents"][0][0] != 0):
            raise Unreadable("a link without its data")
        return self.target(self.content(e))

    LONGEST, NAMELESS = 4096, (3, 4)                           # `.` and `..` have no name, whatever their length says

    def component(self, kind, name, version):
        if kind in (3, 4):
            return {3: b"..", 4: b"."}[kind]
        name = tu.file_name(name, 1 << 16)[0]
        if not name:
            raise Unreadable("a component without a name that can be shown")
        return name

    # -- what the driver looks at before it mounts, and before it writes
    SKIP = ()                                                  # names of the checks below that a reader leaves out

    def refusals(self):
        """Why super.c refuses the volume, by name"""
        step, at, known = max(2048, self.bs), self.session * self.bs + 32768, (b"BEA01", b"BOOT2", b"CD001", b"CDW02", b"NSR02", b"NSR03", b"TEA01")
        found = None if at < 0x800000 else b"NSR03"            # a session that begins behind the last place it looks at: the driver mounts without one
        while at < min(0x800000, self.disk.size) and found not in (b"NSR02", b"NSR03"):
            found = self.disk.read(at, 7)[1:6]
            if self.bs == 4096 and found not in (b"NSR02", b"NSR03"):      # two structures in one block of 4096 bytes
                found = self.disk.read(at + 2048, 7)[1:6] if self.disk.read(at + 2048, 7)[1:6] in known else found
            if found not in known:
                break
            at += step
        if found not in (b"NSR02", b"NSR03"):
            yield "recognition"
        if self.lvid and len(u := self.lvid_use()) >= 46 and int.from_bytes(u[40:42], "little") > 0x260:       # UDF_MAX_READ_VERSION
            yield "revision"
        for m in self.maps:
            if m["kind"] == "sparable" and m["tables"] > 4:
                yield "sparing tables"
            if m["kind"] == "sparable" and (m["packet"] & m["packet"] - 1 or not m["packet"]):
                yield "packet"
            if m["kind"] == "sparable" and m["spare"] and not any(t["valid"] for t in m["spare"]):
                yield "no sparing table"
            if m["kind"] in ("type1", "sparable") and m.get("pd") and get(m["pd"], "pd", "unalloc_table")[0]:
                try:
                    self.table(m, follow=False)               # where it goes on is read only for a count
                except FAILS:
                    yield "free table"
        if any(m["kind"] == "virtual" and not m.get("vat") for m in self.maps):
            yield "virtual allocation table"
        for m in self.maps:
            if m["kind"] in ("type1", "sparable") and m.get("pd"):
                if m["start"] + m["blocks"] >= 1 << 32:
                    yield "partition end"
                if m["blocks"] + 192 >= 1 << 32 and get(m["pd"], "pd", "unalloc_bitmap")[0]:
                    yield "bitmap size"

    def table(self, m, follow=True):
        """The descriptors [(raw length, block)] of the table of free space, with the checks of inode.c udf_read_inode"""
        d, name, bad = self.tagged(self.physical(get(m["pd"], "pd", "unalloc_table")[1], self.maps.index(m)), get(m["pd"], "pd", "unalloc_table")[1])
        if name in ("fe", "efe") and not bad:                  # a file entry will do for the driver (inode.c udf_read_inode); it names no free block
            return []
        n = get(d, "use", "ad_length")
        if bad or name != "use" or 40 + n > self.bs:
            raise Unreadable("the table of free space")
        step = 16 if get(d, "use", "icb.flags") & 7 == 1 else 8
        out = [struct.unpack_from("<II", d, 40 + k) for k in range(0, n - step + 1, step)]
        out = out[:next((k for k, x in enumerate(out) if not x[0]), len(out))]
        seen = set()
        while follow and self.FOLLOW and out and out[-1][0] >> 30 == 3:   # the last extent says where the table goes on (inode.c udf_next_aext)
            at = out.pop()[1]
            d, name, bad = self.tagged(self.physical(at, self.maps.index(m)), at)
            n = get(d, "aed", "ad_length")
            if at in seen or bad or name != "aed" or 24 + n > self.bs:
                raise Unreadable("the table of free space")
            seen.add(at)
            more = [struct.unpack_from("<II", d, 24 + k) for k in range(0, n - step + 1, step)]
            out += more[:next((k for k, x in enumerate(more) if not x[0]), len(more))]
        return out

    FOLLOW, COUNT_POINTER = True, False

    def lvid_use(self):
        """The integrity descriptor's own use, behind the two numbers of each partition"""
        d = self.lvid["data"]
        at = 80 + 8 * self.lvid_count()
        return d[at:at + get(d, "lvid", "impl_length")]

    def lvid_count(self):
        return get(self.lvid["data"], "lvid", "partitions")

    def closed(self):
        """Why super.c mounts the volume for reading only, by name"""
        out = []
        dom = [get(self.records["lvd"]["data"], "lvd", "domain")] + ([get(self.fsd["data"], "fsd", "domain")] if self.fsd else [])
        out += ["domain"] * any(x[1:20] != b"*OSTA UDF Compliant" for x in dom) + ["protected"] * any(x[26] & 3 for x in dom)
        out += ["dirty"] * any(x[0] & 1 for x in dom) + ["no integrity"] * (self.lvid is None)
        out += ["write revision"] * (self.lvid is not None and int.from_bytes(self.lvid_use()[42:44], "little") > 0x201)      # udf_fill_super
        for m in self.maps:
            if m.get("pd"):
                table, bitmap, freed_table, freed_bitmap = (get(m["pd"], "pd", f)[0] for f in ("unalloc_table", "unalloc_bitmap", "freed_table", "freed_bitmap"))
                out += ["no free space"] * (not (table or bitmap or freed_table or freed_bitmap)) + ["freed space"] * bool(freed_table or freed_bitmap)
                out += ["table and bitmap"] * bool(table and bitmap)
                out += ["contents"] * (get(m["pd"], "pd", "contents")[1:24].rstrip(b"\0") not in (b"+NSR02", b"+NSR03")) + ["access"] * (get(m["pd"], "pd", "access") in (0, 1, 2))
            out += ["map"] * (m["kind"] in ("virtual", "metadata"))
        return sorted(set(out) - set(self.SKIP))

    def vat_header(self, vat, volume):
        """The header of a table of UDF 2.00 names the logical volume and holds its counts and revisions; they stand in place of those of
        the volume descriptor and the integrity descriptor (OSTA 2.00 2.2.10, 2.60 2.2.11)"""
        if not vat or vat["form"] != "2.00" or vat["start"] < 152:
            return
        d = vat["data"]
        name = tu.dstring(d[4:132])
        if name[0] and name[0] != volume["name"][0]:
            volume["name"], volume["vat"] = name, [bytes(18) + d[4:132]]       # 18 bytes stand before the name in the attribute
        volume["use"] = d[136:150]

    def text(self, record, field):
        """A name in a volume descriptor: its last byte says how long it is"""
        text, n = tu.dstring(get(self.records[record]["data"], record, field))
        return (text and text.rstrip("\0")), n     # newfs_udf counts one byte more than an accented 8-bit name has (udf_core.c:997)

    def vat_use(self, e):
        """The volume's name and counts in the attribute that a table of the older form has, when it belongs to this table and holds all of
        them inside its length: udftools and NetBSD drop it otherwise (readdisc.c:1619-1641, udf_subr.c:2628-2650)"""
        for a in self.attributes(e):
            if a[0] == 2048 and a[2][17:36] == b"*UDF VAT LVExtensio":
                if self.WHOLE and not 146 <= int.from_bytes(a[2][12:16], "little") <= int.from_bytes(a[2][8:12], "little") - 48:
                    return "damaged"
                return a[2][48:] if self.belongs(a[2][50:58], e) else "of another table"
        return None

    WHOLE = True

    def belongs(self, number, e):
        return number == e["data"][tu.LAYOUT[e["name"]]["unique_id"][0]:][:8]

    def device(self, e):
        """The numbers of a device node; without the attribute that holds them there is no node"""
        for a in self.attributes(e):
            if a[0] == 12 and len(a[2]) >= 24:
                return a[2][16:24]
        raise Unreadable("a device without numbers")

    def parent(self, up, fids):
        """Where `..` leads: the driver keeps the folder it came from"""
        return up

    def kind(self, e, at):
        return get(e["data"], e["name"], "icb.file_type")

    def again(self, path):
        """A folder that was read before: the driver refuses it below itself"""

    # -- what the driver does not show: attributes, streams, free space
    HEADER, SUBTYPES, FROM, STREAM_KINDS = "place", (1,), None, (13,)
    HEADER_SUM = True
    NO_PLACE = True             # location 0 in the header, as NetBSD writes it for a file

    def placed(self, e, ea):
        """The header's location is its entry's block; 0 is taken for what is no device node (NetBSD writes it: udf_subr.c:2516)"""
        return self.NO_PLACE and get(ea, "eahd", "tag.location") == 0 and get(e["data"], e["name"], "icb.file_type") not in (6, 7)

    def separate(self, e):
        """The attributes of the entry that the extended attribute ICB names, or None"""
        if e["name"] not in ("fe", "efe"):
            return None
        length, block, part = get(e["data"], e["name"], "ea_icb")[:3]
        if not length:
            return None
        try:
            d = self.icb(block, part, hidden=True)
            if d["refused"] not in (None, "file type") or get(d["data"], d["name"], "icb.file_type") != 8:
                return None
            got = self.attributes({**d, "ea": d["inline"][:self.size(d)]})
        except FAILS:
            return None
        return got or None

    def created(self, attributes):
        """The creation time of a File Times attribute that records one (ECMA-167 4/14.10.5: bit 0, the first time)"""
        for kind, _, b in (a for a in attributes if isinstance(a, tuple)):
            if kind == 5 and len(b) >= 32 and b[16] & 1:
                return b[20:32]
        return None

    def attributes(self, e):
        """[(type, subtype, its bytes and its use)] of the attribute space; an area or attribute that cannot be stops the reader"""
        ea, out = e["ea"], []
        if not ea:
            return out
        bad = tu.tag_problems(ea, e["block"]) if len(ea) >= 24 else ["short"]
        if "location" in bad and self.placed(e, ea):
            bad = [b for b in bad if b != "location"]
        if self.HEADER and (len(ea) < 24 or get(ea, "eahd", "tag.ident") != 262 or "location" in bad or self.HEADER == "all" and bad):
            return "no attribute header"
        at = 24 if not self.FROM else self.FROM(ea)
        while at + 12 <= len(ea):
            kind, sub, ln = struct.unpack_from("<IB3xI", ea, at)
            if not kind and (behind := self.next_area(ea, at)) and not any(ea[at:behind]):
                at = behind
                continue
            if ln < 12 or at + ln > len(ea):
                return [*out, "broken"]
            wrong = kind in (2048, 65536) and ea[at + 17:at + 21] == b"*UDF" and int.from_bytes(ea[at + 48:at + 50], "little") != sum(ea[at:at + 48]) & 0xFFFF
            if sub in self.SUBTYPES and not (wrong and self.HEADER_SUM):      # NetBSD gives EINVAL for it (udf_subr.c:2339)
                out.append((kind, sub, self.use(e, ea, at, ln, kind)))
            at += self.step(ln)
        return out

    def next_area(self, ea, at):
        """Where the header says that the next area begins, when zeros lie before it (ECMA-167 4/14.10.1)"""
        return min((x for x in (get(ea, "eahd", "impl_location"), get(ea, "eahd", "app_location")) if at < x <= len(ea) - 12), default=None)

    def step(self, ln):
        return ln

    def use(self, e, ea, at, ln, kind):
        """The attribute's own bytes, no further than it goes; the driver takes a node's numbers from behind a shorter one too (inode.c:1655)"""
        return ea[at:at + (max(ln, 24) if kind == 12 else ln)]

    def streams_of(self, e):
        """{name: (kind, content)} of an entry's stream directory; the streams of a stream are not looked for"""
        if e["name"] != "efe":
            return {}
        return self.stream_list(get(e["data"], "efe", "streams"))

    def stream_list(self, at):
        if not at[0]:
            return {}
        try:
            d = self.icb(at[1], at[2], hidden=True)
            if d["refused"] not in (None, "file type") or get(d["data"], d["name"], "icb.file_type") not in self.STREAM_KINDS:
                return "no stream directory"
            return {x["name"]: self.stream(x) for x in self.fids(d) if self.is_stream(x)}
        except FAILS:
            return "fails"

    def is_stream(self, x):
        """A named entry is a stream, whatever its parent bit says"""
        return bool(x["name"]) and not x["chars"] & 4

    def stream(self, x):
        e = self.icb(x["icb"][1], x["icb"][2], hidden=True)
        return "refused" if e["refused"] else (x["chars"], self.stored(e))

    BITMAP = 264

    def bits(self, m):
        """(numOfBits, numOfBytes, the bytes) of the space bitmap, or None"""
        ln, at = get(m["pd"], "pd", "unalloc_bitmap")
        if not ln & 0x3FFFFFFF:
            return None
        first = self.physical(at, self.maps.index(m))
        d = self.block(first)
        if get(d, "td", "tag.ident") != self.BITMAP and self.BITMAP:
            return None
        bits, count = get(d, "sbd", "bits"), get(d, "sbd", "bytes")
        return bits, count, self.disk.read(first * self.bs + 24, min(max(count, m["blocks"] // 8 + 1), 1 << 24))

    def counted(self, m):
        got = self.bits(m)
        if not got:
            return None
        bits, count, d = got
        return bin(int.from_bytes(d[:min(count, (bits + 7) // 8)], "little") & (1 << bits) - 1).count("1")

    def free(self):
        """The free blocks as Linux gives them: of the partition with the file set, none with a virtual one. The integrity descriptor's number;
        where it has none, or it is 0 or unknown, the bitmap or table is counted, which the driver loads only for a volume it could write"""
        i = self.fsd["part"]
        if i >= len(self.maps):
            return "fails"
        if self.maps[i]["kind"] == "virtual":
            return 0
        i = self.maps[i].get("base", i) if self.maps[i]["kind"] == "metadata" else i
        n = tu.NONE32
        if self.lvid and i < get(self.lvid["data"], "lvid", "partitions"):
            n = int.from_bytes(self.lvid["data"][80 + 4 * i:84 + 4 * i], "little")
        try:
            return self.known(n, self.maps[i])
        except FAILS:
            return "fails"

    def known(self, n, m):
        if n == tu.NONE32 and get(m["pd"], "pd", "freed_bitmap")[0]:    # freed blocks are free too; the driver only reads such a volume and gives 0
            return (self.counted(m) or 0) + self.freed(m)
        return n if n not in (0, tu.NONE32) else 0 if self.closed() else self.counted(m) or self.in_table(m)

    def freed(self, m):
        """The set bits of the freed space bitmap"""
        at = get(m["pd"], "pd", "freed_bitmap")[1]
        first = self.physical(at, self.maps.index(m))
        d = self.block(first)
        bits, count = get(d, "sbd", "bits"), get(d, "sbd", "bytes")
        d = self.disk.read(first * self.bs + 24, count)
        return bin(int.from_bytes(d[:(bits + 7) // 8], "little") & (1 << bits) - 1).count("1")

    def in_table(self, m):
        return sum((ln & 0x3FFFFFFF) // self.bs for ln, _ in self.table(m) if ln >> 30 != 3 or self.COUNT_POINTER) if get(m["pd"], "pd", "unalloc_table")[0] else 0

    def listed(self, fids):
        """[(name, address)] of a directory's entries; the first of two equal names counts"""
        out = {}
        for x in fids:
            if not x["chars"] & self.LISTS and self.shown(x):
                out.setdefault((self.shown(x), bool(x["chars"] & 1)), x["icb"][1:3])
        return out

    def shown(self, x):
        return tu.file_name(x["name"])[0]

    def tree(self):
        """{path: what is there}, `` for the volume; {} when it does not mount"""
        if not self.fsd or set(self.refusals()) - set(self.SKIP):
            return {}
        r = self.records
        out = {"": {"volume": self.text("pvd", "volume_ident"), "name": self.text("lvd", "logical_volume_ident"),
                    "partitions": [(m["number"], m.get("start"), m.get("blocks")) for m in self.maps], "integrity": self.lvid and zlib.crc32(self.lvid["data"][40:]),
                    "use": self.lvid and self.lvid_use()[32:46], "free": self.free(), "read-only for": self.closed(), "streams": self.stream_list(get(self.fsd["data"], "fsd", "streams")),
                    "vat": [self.vat_use(m["vat"]["entry"]) for m in self.maps if m.get("vat")]}}
        for m in self.maps:
            self.vat_header(m.get("vat"), out[""])
        _, rb, rp, _ = get(self.fsd["data"], "fsd", "root")
        out[""]["root"] = (self.fsd["block"], rb, rp)
        todo, seen, self.links = [("", (rb, rp), (rb, rp))], set(), {}
        while todo:
            path, at, up = todo.pop(0)
            try:
                e = self.icb(*at)
                if e["refused"] or e["name"] not in ("fe", "efe"):
                    raise Unreadable(e["refused"])
                kind = self.kind(e, at)
                x = {"kind": kind, "entry": e["icb"], "links": self.link_count(get(e["data"], e["name"], "links")), "attributes": self.attributes(e), "streams": self.streams_of(e)}
                self.links.setdefault((e["physical"], get(e["data"], e["name"], "links")), []).append(path or "/")
                if there := self.separate(e):
                    x["separate"] = there
                seen_in = [*(x["attributes"] if isinstance(x["attributes"], list) else []), *(there or [])]
                if when := self.created(seen_in):
                    x["created"] = when
                if kind != 4:
                    if not path and "root" not in self.SKIP:
                        return {}
                    x["size"], x["data"] = self.stored(e)
                    if kind == 12:
                        x["target"] = self.link(e)
                    if kind in (6, 7):
                        x["device"] = self.device(e)
                    out[path or "/"] = x
                    continue
                if at in seen:
                    self.again(path)
                    out[path] = "fails"
                    continue
                seen.add(at)
                fids = self.fids(e)
                out[path or "/"] = {**x, "parent": self.parent(up, fids)}
                for (name, hidden), icb in self.listed(fids).items():
                    todo.append((f"{path}/{(name or b'?').decode('utf-8', 'surrogateescape')}" + (" (hidden)" if hidden else ""), tuple(icb), at))
            except FAILS:
                if not path:
                    return {}
                out[path] = "fails"
        return out


# ---- extents and content
class ShortAdPhysical(Right):
    """a short_ad of an entry in the metadata partition is taken for a block of the partition below"""
    def extents(self, e):
        super().extents(e)
        m = self.maps[e["part"]] if e["part"] < len(self.maps) else {}
        if e["form"] == 0 and m.get("kind") == "metadata":
            e["extents"] = [(t, ln, blk, m["base"]) for t, ln, blk, p in e["extents"]]


class MetadataRunFromStart(Right):
    """an extent in the metadata partition is mapped once, at its first block, and read on from there"""
    def content(self, e, limit=1 << 26):
        if e["form"] == 3 or not any(p < len(self.maps) and self.maps[p]["kind"] == "metadata" for _, _, _, p in e["extents"]):
            return super().content(e, limit)
        out = b""
        for t, ln, blk, p in self.spans(e):
            first = self.physical(blk, p) if t == 0 else 0
            out += b"".join(self.block(first + k) for k in range(-(-ln // self.bs)))[:ln] if t == 0 else bytes(ln)
        return out[:min(e["size"], limit)]


class MinReadUpTo250(Right):
    """a volume is refused whose minimum read revision is above 0x0250, the largest that UDF 2.60 sets"""
    def refusals(self):
        yield from super().refusals()
        if self.lvid and len(u := self.lvid_use()) >= 46 and int.from_bytes(u[40:42], "little") > 0x250:
            yield "revision"


class UnrecordedAsData(Right):
    """the type bits are left out: an unrecorded extent is read from its place"""
    def is_data(self, kind):
        return True

    def content(self, e, limit=1 << 26):
        return super().content({**e, "extents": [(0 if t == 1 else t, *x) for t, *x in e["extents"]]} if e["form"] != 3 else e, limit)


class SizeFromExtents(Right):
    """the size is the sum of the extents"""
    def size(self, e):
        return e["size"] if e["form"] == 3 else sum(ln for _, ln, _, _ in e["extents"])


class ExtentsByByte(Right):
    """each extent starts right behind the last byte of the one before, also inside a block"""
    def stored(self, e):
        """(size, [(offset, CRC-32)] of each block that is not all zero): a file of gigabytes without data costs nothing"""
        size, out, at = self.size(e), [], 0
        if e["form"] == 3:
            return size, zlib.crc32(e["inline"][:size])
        for t, ln, blk, p in self.runs(e):
            if self.is_data(t):
                for k in range(0, min(ln, size - at, 64 << 20), self.bs):
                    d = self.block(self.physical(blk + k // self.bs, p))[:min(self.bs, ln - k, size - at - k)]
                    if any(d):
                        out.append((self.offset(at + k), zlib.crc32(d.rstrip(b"\0"))))
            at += ln
        return size, tuple(sorted(out))


class ExtentBlocksAsSize(Right):
    """each extent is read to the end of its last block"""
    def size(self, e):
        return e["size"] if e["form"] == 3 else sum(-(-ln // self.bs) * self.bs for _, ln, _, _ in e["extents"])


class NoHoles(Right):
    """an extent without data is dropped, so what follows moves up"""
    def runs(self, e):
        return [x for x in e["extents"] if x[0] == 0]


class FirstExtent(Right):
    """only the first extent is followed, also of a directory"""
    def extents(self, e):
        super().extents(e)
        e["extents"] = e["extents"][:1]


class Offset32(Right):
    """an offset is kept in 32 bits"""
    def offset(self, at):
        return at & 0xFFFFFFFF


class Continuations(Right):
    """the lists of descriptors after the first HOPS are not followed"""
    HOPS = 0

    def extents(self, e):
        super().extents(e)
        if len(e["aeds"]) > self.HOPS:
            hops, out = 0, []
            for t, ln, blk, p, _ in e["raw_ads"]:
                if t == 3:
                    if hops == self.HOPS:
                        break
                    hops += 1
                else:
                    out.append((t, ln, blk, p))
            e["extents"] = out


class OneContinuation(Continuations):
    """one list of descriptors behind the entry is followed, no second"""
    HOPS = 1


class ContinuationAsData(Right):
    """the pointer to the next list is taken for data"""
    def extents(self, e):
        super().extents(e)
        for k, (t, ln, blk, p, _) in enumerate(e["raw_ads"]):
            if t == 3:
                e["extents"] = [r[:4] for r in e["raw_ads"][:k]] + [(0, ln, blk, p)]
                break


class NoAttributes(Right):
    """the descriptors or the content are read at the fixed offset, as if no attributes were in front"""
    def icb(self, *a, **k):
        e = super().icb(*a, **k)
        if not e["refused"] and e["name"] in ("fe", "efe") and e["ea"]:
            e["ads_at"] = e["fixed"]
            self.extents(e)
        return e


# ---- entries of a strategy other than 4
class DirectEntry(Right):
    """the first entry of an address is the file's, whatever its strategy"""
    def icb(self, block, part, hidden=False):
        d = self.block(self.physical(block, part))
        name = tu.NAMES.get(get(d, "td", "tag.ident"))
        if name in ("fe", "efe") and get(d, "fe", "icb.strategy") == 4096:
            fixed = 176 if name == "fe" else 216
            lea = get(d, name, "ea_length")
            e = {"icb": (block, part), "physical": self.physical(block, part), "refused": None, "data": d, "name": name, "block": block, "part": part,
                 "form": get(d, name, "icb.flags") & 7, "fixed": fixed, "ads_at": fixed + lea, "ad_length": get(d, name, "ad_length"),
                 "size": get(d, name, "size"), "ea": d[fixed:fixed + lea]}
            self.extents(e)
            return e
        return super().icb(block, part, hidden)


class ThousandSteps(Right):
    """a chain of a thousand indirect entries is given up"""
    def icb(self, block, part, hidden=False):
        e = super().icb(block, part, hidden)
        if e["steps"] >= 1000:
            e["refused"] = "too many indirect entries"
        return e


class IndirectAlways(Right):
    """an indirect entry behind the entry is followed under every strategy and length"""
    def icb(self, block, part, hidden=False):
        d = self.block(self.physical(block, part))
        nd = self.block(self.physical(block + 1, part))
        if get(d, "td", "tag.ident") in (261, 266) and get(nd, "td", "tag.ident") == 259 and not tu.tag_problems(nd, block + 1):
            _, b, p, _ = get(nd, "ie", "indirect")
            if (b, p) != (block, part):
                return super().icb(b, p, hidden)
        return super().icb(block, part, hidden)


# ---- directories and names
class ListsDeleted(Right):
    """the deleted bit is left out"""
    LISTS = 8


class HiddenBitLost(Right):
    """the hidden bit is left out: the name is listed as any other"""
    def fids(self, e):
        return [{**x, "chars": x["chars"] & ~1} for x in super().fids(e)]


class DirectoryByte(Right):
    """a directory is an entry whose byte is 0x02: one with a further bit is a file"""
    odd = ()

    def fids(self, e):
        out = super().fids(e)
        self.odd = {*self.odd, *(tuple(x["icb"][1:3]) for x in out if x["chars"] & 2 and x["chars"] != 2 and not x["chars"] & 8)}
        return out

    def kind(self, e, at):
        return 5 if tuple(at) in self.odd else super().kind(e, at)


class FirstIsParent(Right):
    """the first entry is taken for the parent, whatever its bit says"""
    def listed(self, fids):
        return super().listed(fids[1:])


class ParentByName(Right):
    """an entry is the parent when it has no name, not by its bit"""
    LISTS = 4


class LastName(Right):
    """the later of two equal names counts"""
    def listed(self, fids):
        return super().listed(fids[::-1])


class StopsAtEmptyName(Right):
    """an entry without a name that is not the parent ends the directory"""
    def listed(self, fids):
        n = next((k for k, x in enumerate(fids) if not x["name"] and not x["chars"] & 8), len(fids))
        return super().listed(fids[:n])


class PastExtent(Right):
    """a directory is read on behind its last extent when its size says so"""
    def fids(self, e):
        room = sum(-(-ln // self.bs) * self.bs for _, ln, _, _ in e["extents"])
        if e["form"] != 3 and e["extents"] and e["size"] > room:
            *more, (t, ln, blk, p) = e["extents"]
            e = {**e, "extents": [*more, (t, ln + e["size"] - room + self.bs, blk, p)]}
        return super().fids(e)


class FirstBlock(Right):
    """only the first block of a directory is read"""
    def fids(self, e):
        if e["form"] == 3:
            return super().fids(e)
        data, at, out = self.content(e)[:self.bs], 0, []
        while at + 38 <= min(len(data), e["size"]):
            end = at + 38 + get(data, "fid", "impl_length", at) + get(data, "fid", "name_length", at)
            if end > len(data):
                break
            out.append({"chars": get(data, "fid", "characteristics", at), "icb": get(data, "fid", "icb", at),
                        "name": data[end - get(data, "fid", "name_length", at):end]})
            at = (end + 3) & ~3
        return out


class NoUseArea(Right):
    """a name is read at the fixed offset, as if no implementation use were in front"""
    def fids(self, e):
        out = super().fids(e)
        for x in out:
            x["name"] = x["raw"][38:38 + len(x["name"])]
        return out


class NameBehindBlock(Right):
    """two blocks of a directory are joined only for a header or a name that is split: a name that lies wholly in the next block is read from
    behind the end of the first, where there is nothing"""
    def fids(self, e):
        out, at = super().fids(e), 0
        for x in out:
            n, start = len(x["name"]), at + 38 + len(x["use"])
            if n and e["form"] != 3 and at // self.bs == (at + 37) // self.bs < start // self.bs:
                x["name"] = bytes(n)
            at += len(x["raw"])
        return out


class WideNames(Right):
    """a name of one-byte characters is read as one of two-byte characters"""
    def shown(self, x):
        n = x["name"]
        return tu.file_name(b"\x10" + n[1:len(n) - (len(n) - 1) % 2])[0]


class ShortNames(Right):
    """the length of a name is kept in seven bits"""
    def shown(self, x):
        return tu.file_name(x["name"][:len(x["name"]) & 0x7F])[0]


class NameCutAtZero(Right):
    """a name ends at its first zero character"""
    def shown(self, x):
        n = x["name"]
        w = 2 if n[:1] == b"\x10" else 1
        end = next((i for i in range(1, len(n), w) if not any(n[i:i + w])), len(n))
        return tu.file_name(n[:end])[0]


# ---- partitions
class LvdCutAtBlock(Right):
    """the logical volume descriptor is taken to end with its first block; what the table says behind it reads as zeros"""
    def read_maps(self):
        r = self.records["lvd"]
        whole = r["data"]
        r["data"] = whole[:self.bs] + bytes(len(whole) - self.bs)
        try:
            super().read_maps()
        finally:
            r["data"] = whole


class MetadataCountsOn(Right):
    """a metadata block that no extent records is counted on from the first extent"""
    def physical(self, block, part):
        try:
            return super().physical(block, part)
        except Unreadable:
            m = self.maps[part] if part < len(self.maps) else {}
            if m.get("kind") != "metadata" or not m.get("file"):
                raise
            first = m["file"]["extents"][0]
            return super().physical(first[2] + block, first[3])


class MapByNumberAlone(Right):
    """the volume sequence number of a partition map is not looked at"""
    def read_maps(self):
        super().read_maps()
        for m in self.maps:
            if m["kind"] == "type1" and m.get("start") is None and m["number"] in self.pds:
                pd = self.pds[m["number"]]["data"]
                m.update(pd=pd, start=get(pd, "pd", "start"), blocks=get(pd, "pd", "length"))


class MetadataOnFirstPartition(Right):
    """the metadata partition is taken to lie over the first map"""
    def read_metadata(self, m):
        m["base"] = 0
        super().read_metadata(m)


class MetadataEntryAsExtended(Right):
    """the entry of the metadata file is read as an Extended File Entry, whatever its tag says"""
    def read_metadata(self, m):
        super().read_metadata(m)
        for e in (m.get("file"), m.get("mirror")):
            if e and e["name"] == "fe":
                lea, lad = get(e["data"], "efe", "ea_length"), get(e["data"], "efe", "ad_length")
                e.update(ads_at=216 + lea, ad_length=lad)
                self.extents(e)


class MetadataFileChosenOnce(Right):
    """the main metadata file or the mirror is chosen when the volume is opened; a bad block is not read from the other"""
    FALLBACK = False


class PartitionByOrder(Right):
    """the n-th partition map takes the n-th partition descriptor of the sequence, whatever their numbers"""
    def read_maps(self):
        pds = self.pds
        self.pds = dict(enumerate(pds.values()))
        try:
            super().read_maps()
        finally:
            self.pds = pds


class VatHeaderIgnored(Right):
    """name and counts are taken from the volume descriptor and the integrity descriptor, whatever the table's header says"""
    def vat_header(self, vat, volume):
        pass


class VatAnyEntry(Right):
    """a file entry in the last recorded block is taken for the table, whatever its tag's location says"""
    def read_vat(self, m):
        super().read_vat(m)
        last = self.disk.size // self.bs - 1
        d = self.disk.read(last * self.bs, self.bs)
        if get(d, "fe", "tag.ident") == 261 and get(d, "fe", "tag.location") != last - self.maps[m["base"]]["start"]:
            n = get(d, "fe", "ad_length")
            data = d[176 + get(d, "fe", "ea_length"):][:n]
            text = data[:max(0, len(data) - 36)]
            m["vat"]["entries"] = list(struct.unpack_from(f"<{len(text) // 4}I", text))


class NoVat(Right):
    """the virtual partition is read as the plain one"""
    def physical(self, block, part):
        m = self.maps[part] if part < len(self.maps) else {"kind": None}
        return super().physical(block, m["base"] if m["kind"] == "virtual" and m.get("base") is not None else part)


class PreviousVat(Right):
    """the table that the last one names as its previous is used"""
    def read_vat(self, m):
        super().read_vat(m)
        v = m["vat"]
        at = get(v["data"], "vat20", "previous") if v["form"] == "2.00" else get(v["data"][-36:], "vat15", "previous")
        if at != tu.NONE32:
            at -= self.maps[m["base"]]["start"] if v["form"] == "1.50" else 0     # wrudf-cdr.c writeVATtable: the block of the disk
            e = self.icb(at, m["base"], hidden=True)
            if e["refused"]:
                raise Unreadable(f"the previous table: {e['refused']}")
            data = self.content(e)
            start = 0 if v["form"] == "1.50" else get(data, "vat20", "header_length")
            n = (len(data) - (36 if v["form"] == "1.50" else start)) // 4
            v["entries"] = list(struct.unpack_from(f"<{n}I", data, start))


class VatAt(Right):
    """the entries of the table are read from a fixed offset"""
    AT = 0

    def read_vat(self, m):
        super().read_vat(m)
        v = m["vat"]
        n = max(0, len(v["data"]) - self.AT) // 4
        v["entries"] = list(struct.unpack_from(f"<{n}I", v["data"], self.AT))


class VatAt152(VatAt):
    """the header of the table is taken for one of 152 bytes"""
    AT = 152


class VatFirstBlock(Right):
    """only the first block of the table is read"""
    def read_vat(self, m):
        super().read_vat(m)
        v = m["vat"]
        v["entries"] = v["entries"][:(self.bs - v["start"]) // 4]


class NoSparing(Right):
    """the sparing table is left out"""
    def read_sparing(self, m):
        super().read_sparing(m)
        for t in m["spare"]:
            t["entries"] = []


class SparingAllEntries(Right):
    """the table is searched past its count and past the entries that are not in use"""
    def physical(self, block, part):
        m = self.maps[part] if part < len(self.maps) else {"kind": None}
        t = next((t for t in m["spare"] if t["valid"]), None) if m["kind"] == "sparable" else None
        if t:
            d, packet = self.disk.read(t["location"] * self.bs, self.bs), block & ~(m["packet"] - 1)
            for k in range((len(d) - 56) // 8):
                orig, mapped = struct.unpack_from("<II", d, 56 + 8 * k)
                if orig == packet and mapped:
                    return mapped + (block & (m["packet"] - 1))
        return super().physical(block, part)


class SparingFirstEntry(Right):
    """only the first entry of the table is looked at"""
    def read_sparing(self, m):
        super().read_sparing(m)
        for t in m["spare"]:
            t["entries"] = t.get("entries", [])[:1]


class SparingBinarySearch(Right):
    """the table is searched by halves, as if it were always in order"""
    def physical(self, block, part):
        m = self.maps[part] if part < len(self.maps) else {"kind": None}
        t = next((t for t in m["spare"] if t["valid"]), None) if m["kind"] == "sparable" else None
        if not t:
            return super().physical(block, part)
        es, packet = [e for e in t["entries"] if e[0] < 0xFFFFFFF0], block & ~(m["packet"] - 1)
        low, high = 0, len(es)
        while low < high:
            k = (low + high) // 2
            if es[k][0] == packet:
                return es[k][1] + (block & (m["packet"] - 1))
            low, high = (k + 1, high) if es[k][0] < packet else (low, k)
        return m["start"] + block


class SparingSizeRefused(Right):
    """the size of the sparing tables in the map must not be larger than a block, as the driver asks"""
    def refusals(self):
        yield from super().refusals()
        if any(m["kind"] == "sparable" and m["table_size"] > self.bs for m in self.maps):
            yield "sparing table size"


class SparingOneBlock(Right):
    """only the first block of a sparing table is read"""
    def read_sparing(self, m):
        super().read_sparing(m)
        for t in m["spare"]:
            t["entries"] = t.get("entries", [])[:(self.bs - 56) // 8]


class SparingStops(Right):
    """the search ends at the first marker or larger number, as in the driver"""
    def physical(self, block, part):
        t = self.table_of(part)
        if t is None:
            return super().physical(block, part)
        m = self.maps[part]
        packet = block & ~(m["packet"] - 1)
        for orig, mapped in t["entries"]:
            if orig >= 0xFFFFFFF0 or orig > packet:
                break
            if orig == packet:
                return mapped + (block - packet)
        return m["start"] + block


class SparingTwoTables(Right):
    """there is room for two addresses of a table"""
    def read_sparing(self, m):
        super().read_sparing(m)
        first = [m["raw"][tu.LAYOUT["map2"][f"table{k}"][0]:][:4] for k in range(2)]
        m["spare"] = [t for t in m["spare"] if t["location"].to_bytes(4, "little") in first]


class SparingTagNeeded(Right):
    """a table without a sound tag is no table, whatever the revision"""
    SKIP = ("no sparing table",)
    def read_sparing(self, m):
        super().read_sparing(m)
        for t in m["spare"]:
            at = self.disk.read(t["location"] * self.bs + 12, 4)
            t["valid"] = t["valid"] and not t["problems"] and int.from_bytes(at, "little") == t["location"]


class SparingWithoutTable(Right):
    """without a sound table every packet is read at its own place"""
    SKIP = ("no sparing table",)


class SparingRoundsSector(Right):
    """the block of the disk, not the block of the partition, is rounded down to a packet"""
    def physical(self, block, part):
        t = self.table_of(part)
        if t is None:
            return super().physical(block, part)
        m = self.maps[part]
        within = (m["start"] + block) % m["packet"]
        for orig, mapped in t["entries"]:
            if orig == block - within and orig < 0xFFFFFFF0:
                return mapped + within
        return m["start"] + block


class SparingFirstTable(Right):
    """only the first address of a table is looked at"""
    def read_sparing(self, m):
        super().read_sparing(m)
        m["spare"] = [t for t in m["spare"] if t["location"] == m["locations"][0]][:1]


class SparingFourTables(Right):
    """all four addresses of the map are looked at, whatever their count, the last valid one is used"""
    def read_sparing(self, m):
        raw = bytearray(m["raw"])
        raw[tu.LAYOUT["map2"]["tables"][0]] = 4
        super().read_sparing(m)
        spare = {**m, "raw": bytes(raw)}
        super().read_sparing(spare)
        m["spare"] = sorted(spare["spare"], key=lambda t: m["locations"].index(t["location"]) if t["location"] in m["locations"] else 4, reverse=True)


class SparingHighest(Right):
    """the table with the highest sequence number is used: what Right does, another answer than the driver's where the tables differ"""


class SparingFirstValid(Right):
    """the first valid table is used, whatever the sequence numbers say"""
    def read_sparing(self, m):
        super().read_sparing(m)
        m["spare"].sort(key=lambda t: (not t["valid"], m["locations"].index(t["location"])))


class SparingExtent(Right):
    """knows the extent it reads, for the two mistakes below"""
    extent = None

    def runs(self, e):
        for x in e["extents"]:
            self.extent = x[2:]
            yield x
        self.extent = None

    def stored(self, e):
        try:
            return super().stored(e)
        finally:
            self.extent = None

    def sparable(self, part):
        return self.extent and part == self.extent[1] and part < len(self.maps) and self.maps[part]["kind"] == "sparable"


class SparingRunsOn(SparingExtent):
    """the first block of an extent is looked up in the sparing table, the rest is read straight on"""
    def physical(self, block, part):
        if not self.sparable(part):
            return super().physical(block, part)
        return super().physical(self.extent[0], part) + block - self.extent[0]


class SparingFirstPacket(SparingExtent):
    """only the packet of an extent's first block is looked up, what follows it is read from its own place"""
    def physical(self, block, part):
        if not self.sparable(part):
            return super().physical(block, part)
        m = self.maps[part]
        if block // m["packet"] == self.extent[0] // m["packet"]:
            return super().physical(block, part)
        return m["start"] + block


class SparingPacketOf32(Right):
    """a packet is taken for 32 blocks, whatever the map says"""
    def read_sparing(self, m):
        super().read_sparing(m)
        m["packet"] = 32


class VatRunsOn(Right):
    """the whole table is read on from the first block of its first extent"""
    def table_bytes(self, m, e):
        return self.disk.read(self.physical(e["extents"][0][2], m["base"]) * self.bs, e["size"])

    def read_vat(self, m):
        super().read_vat(m)
        v = m["vat"]
        if v["entry"]["form"] != 3 and v["entry"]["extents"]:
            data = self.table_bytes(m, v["entry"])
            v["entries"] = list(struct.unpack_from(f"<{(len(data) - v['start']) // 4}I", data, v["start"])) if len(data) > v["start"] else []


class VatFirstExtent(VatRunsOn):
    """only the first extent of the table is read"""
    def table_bytes(self, m, e):
        return self.disk.read(self.physical(e["extents"][0][2], m["base"]) * self.bs, min(e["extents"][0][1], e["size"]))


class NoMetadataMap(Right):
    """the metadata partition is read as the plain one"""
    def physical(self, block, part):
        m = self.maps[part] if part < len(self.maps) else {"kind": None}
        return super().physical(block, m["base"] if m["kind"] == "metadata" and m.get("base") is not None else part)


class NoMirror(Right):
    """the metadata mirror file is never used"""
    def read_metadata(self, m):
        super().read_metadata(m)
        m["mirror"] = None


class MetadataFirstExtent(Right):
    """the metadata file is taken for one extent"""
    def read_metadata(self, m):
        super().read_metadata(m)
        for w in ("file", "mirror"):
            if m[w]:
                m[w]["extents"] = m[w]["extents"][:1]


class MetadataOwnAddresses(Right):
    """only the addresses in the metadata file's own entry are used, not those of an allocation extent"""
    def read_metadata(self, m):
        super().read_metadata(m)
        for w in ("file", "mirror"):
            if m[w] and m[w]["aeds"]:
                m[w]["extents"] = []


class LastPartition(Right):
    """every map is bound to the last partition descriptor"""
    def read_maps(self):
        last = list(self.pds.values())[-1:]
        self.pds = {n: last[0] for n in range(65536)} if last else {}
        super().read_maps()


class PartitionZero(Right):
    """the partition number of an address is left out"""
    def physical(self, block, part):
        return super().physical(block, 0)


# ---- volume descriptors
class AccessZeroRefused(Right):
    """access type 0 is taken for a field that was not filled in"""
    def refusals(self):
        yield from super().refusals()
        if any(m.get("pd") and get(m["pd"], "pd", "access") == 0 for m in self.maps):
            yield "access type"


class LastDescriptor(Right):
    """the last descriptor of a kind counts, whatever the sequence numbers"""
    def prevailing(self, seq):
        one, parts = {}, {}
        for r in seq:
            if r["name"] == "pd":
                parts[get(r["data"], "pd", "number")] = r
            elif r["name"] in ("pvd", "iuvd", "lvd", "usd"):
                one[r["name"]] = r
        return one, parts


class FirstDescriptor(Right):
    """the first descriptor of a kind counts, whatever the sequence numbers"""
    def prevailing(self, seq):
        one, parts = {}, {}
        for r in seq:
            if r["name"] == "pd":
                parts.setdefault(get(r["data"], "pd", "number"), r)
            elif r["name"] in ("pvd", "iuvd", "lvd", "usd"):
                one.setdefault(r["name"], r)
        return one, parts


class MainOnly(Right):
    """the reserve sequence is never read"""
    def sequence(self, start, length):
        self.asked = getattr(self, "asked", 0) + 1
        return super().sequence(start, length) if self.asked % 2 else ([], "empty", 0, 0)


class ReserveFirst(Right):
    """the reserve sequence is used before the main one"""
    def anchor_at(self, bs, block):
        d = super().anchor_at(bs, block)
        return d and d[:16] + d[24:32] + d[16:24] + d[32:]


class BothSequences(Right):
    """the descriptors of both sequences are put together, the highest number prevails"""
    def prevailing(self, seq):
        return super().prevailing([r for s in self.sequences.values() for r in s["seq"]])


class PvdNotNeeded(Right):
    """a sequence with a logical volume descriptor is used although it has no primary volume descriptor"""
    def prevailing(self, seq):
        one, parts = super().prevailing(seq)
        if "lvd" in one:
            one.setdefault("pvd", {"block": 0, "name": "pvd", "data": bytes(self.bs)})
        return one, parts


class NoTerminator(Right):
    """a terminating descriptor does not end the sequence"""
    def sequence(self, start, length):
        out, end, n, after = super().sequence(start, length)
        if end == "td":
            for k in range(out[-1]["block"] + 1, start + length // self.bs):
                d, name, bad = self.tagged(k)
                if not bad and name:
                    out.append({"block": k, "name": name, "data": d})
        return out, end, n, after


class Sixteen(Right):
    """sixteen blocks of a sequence are read"""
    def sequence(self, start, length):
        return super().sequence(start, min(length, 16 * self.bs))


class NoPointers(Right):
    """a volume descriptor pointer is not followed"""
    MOST = 0

    def sequence(self, start, length):
        out, end, n, after = super().sequence(start, length)
        seen = 0
        for k, r in enumerate(out):
            if r["name"] == "vdp":
                seen += 1
                if seen > self.MOST:
                    return out[:k], end, n, after
        return out, end, n, after


class FewPointers(NoPointers):
    """no more than 63 volume descriptor pointers are followed"""
    MOST = 63


class Anchor256(Right):
    """the anchor is looked for at block 256 only"""
    KEEP = ("256",)

    def anchor_places(self, bs, session=0):
        return {k: b for k, b in super().anchor_places(bs, session).items() if k in self.KEEP}

    def search_anchor(self, session_only=False):
        return False


class AnchorLast(Anchor256):
    """the anchor is looked for in the last block only"""
    KEEP = ("last",)


class Anchor512(Anchor256):
    """the anchor in block 512 counts, where there is one"""
    def anchor_places(self, bs, session=0):
        return {"256": session + 512}


class EarlierSession(Right):
    """the volume at the start of the disk is read, not that of the last session"""
    def later_session(self):
        pass


class AnchorUsual(Anchor256):
    """the anchor is looked for at the usual three places only"""
    KEEP = ("256", "last", "last-256")


class FirstLvid(Right):
    """the first integrity descriptor counts, not the last"""
    def read_lvid(self):
        super().read_lvid()
        self.lvid = self.lvids[0] if self.lvids else None


class LastLvidInExtent(Right):
    """the last integrity descriptor of the extent counts, one behind the terminating descriptor too"""
    def read_lvid(self):
        super().read_lvid()
        ln, loc = get(self.records["lvd"]["data"], "lvd", "integrity")
        for k in range(ln // self.bs):
            d, name, bad = self.tagged(loc + k)
            if name == "lvid" and not bad:
                self.lvid = {"block": loc + k, "data": d}


class LvidLinkFirst(Right):
    """the link of an integrity descriptor is followed before the block behind it is read"""
    def read_lvid(self):
        super().read_lvid()
        at = self.lvids[0]["block"] if self.lvids else None
        for _ in range(100):
            if at is None:
                break
            d, name, bad = self.tagged(at)
            if name != "lvid" or bad:
                break
            self.lvid = {"block": at, "data": d}
            ln, loc = get(d, "lvid", "next")
            at = loc if ln else at + 1


class NextFileSet(Right):
    """the file set that the first one names as the next is used"""
    def read_fsd(self):
        super().read_fsd()
        ln, block, part, _ = get(self.fsd["data"], "fsd", "next") if self.fsd else (0, 0, 0, 0)
        if ln:
            if (block, part) == (self.fsd["block"], self.fsd["part"]):
                raise Unreadable("the file set names itself as the next one: the walk never ends")
            pb = self.physical(block, part)
            self.fsd = {"block": block, "part": part, "physical": pb, "data": self.block(pb)}


class SectorTags(Right):
    """the location in a tag is compared with the sector of the disk"""
    def tagged(self, block, location=None):
        return super().tagged(block)


class NoTagCheck(Right):
    """a descriptor's tag is not checked, only its identifier is looked at"""
    def tagged(self, block, location=None):
        d, name, bad = super().tagged(block, location)
        return d, name, [] if any(d[:16]) else bad

    def anchor_at(self, bs, block):
        d = self.disk.read(block * bs, bs)
        return d if len(d) == bs == 2048 and get(d, "td", "tag.ident") == 2 else super().anchor_at(bs, block)


class AnchorCrcUnchecked(Right):
    """an anchor is taken whose identifier, checksum and location are right, whatever its CRC says"""
    def anchor_at(self, bs, block):
        d = self.disk.read(block * bs, bs)
        ok = len(d) == bs == 2048 and get(d, "td", "tag.ident") == 2 and set(tu.tag_problems(d, block)) <= {"crc"}
        return d if ok else super().anchor_at(bs, block)


class CountsUnchecked(Right):
    """the counts of files and folders are taken from behind the two numbers of each partition, whatever the length of that area says"""
    def lvid_use(self):
        at = 80 + 8 * self.lvid_count()
        return self.lvid["data"][at:at + 46]


class TrailingSlashKept(Right):
    """a parent or current component writes its name with a slash behind, and that of the last one stays"""
    def target(self, data):
        at, last = 0, 0
        while at + 4 <= len(data):
            last = data[at]
            at += 4 + (0 if last in self.NAMELESS else data[at + 1])
        out = super().target(data)
        return out + b"/" if last in self.NAMELESS else out


class DatesByLibrary(Right):
    """the fields of a time are given to a date library, which refuses a month 13, an hour 24 or a 31 February: the entry cannot be read"""
    def icb(self, block, part, hidden=False):
        e = super().icb(block, part, hidden)
        if not e["refused"] and e["name"] in ("fe", "efe"):
            s = tu.stamp(e["data"][{"fe": 84, "efe": 92}[e["name"]]:][:12])
            if 1 <= s["year"] <= 9999:
                try:
                    datetime.datetime(s["year"], s["month"], s["day"], s["hour"], s["minute"], s["second"])
                except ValueError:
                    raise Unreadable("a time that no date holds") from None
        return e


class FreeTableFirstBlock(Right):
    """the table of free space is read from its first block only: the extent that says where it goes on is passed over"""
    FOLLOW = False


class FreeTableCountsPointer(Right):
    """the extent that says where the table goes on is counted as free space, and not followed"""
    FOLLOW, COUNT_POINTER = False, True


class FreedOneBitmap(Right):
    """only the unallocated space bitmap is counted: the freed blocks are not free for this reader"""
    def known(self, n, m):
        return self.counted(m) if n == tu.NONE32 and get(m["pd"], "pd", "freed_bitmap")[0] else super().known(n, m)


class FreedReplaces(Right):
    """the freed space bitmap is taken in place of the unallocated one"""
    def known(self, n, m):
        return self.freed(m) if n == tu.NONE32 and get(m["pd"], "pd", "freed_bitmap")[0] else super().known(n, m)


class BitmapFirstBlock(Right):
    """the bitmap is counted in its first block only"""
    def bits(self, m):
        got = super().bits(m)
        return got and (got[0], got[1], got[2][:self.bs - 24])


class BitmapHeaderEveryBlock(Right):
    """the 24 bytes of the descriptor's header are passed over in every block of the bitmap, not only in the first"""
    def bits(self, m):
        got = super().bits(m)
        if not got:
            return got
        first = self.physical(get(m["pd"], "pd", "unalloc_bitmap")[1], self.maps.index(m))
        raw = self.disk.read(first * self.bs, (24 + got[1] + self.bs - 1) // self.bs * self.bs)
        return got[0], got[1], b"".join(raw[k + 24:k + self.bs] for k in range(0, len(raw), self.bs))


class AnchorByTag(Right):
    """a descriptor at 256 whose tag is sound is taken for an anchor, whatever its identifier says, and then no other place is tried"""
    def anchor_at(self, bs, block):
        d = self.disk.read(block * bs, bs)
        return d if len(d) == bs and block == 256 and not tu.tag_problems(d, block) else super().anchor_at(bs, block)

    def anchor_places(self, bs, session=0):
        places = super().anchor_places(bs, session)
        return {"256": places["256"]} if "256" in places and self.anchor_at(bs, places["256"]) else places


class AnchorByPlace(Right):
    """the block at 256 is taken for an anchor, whatever its identifier says"""
    def anchor_at(self, bs, block):
        d = self.disk.read(block * bs, bs)
        return d if len(d) == bs == 2048 and block == 256 else super().anchor_at(bs, block)


class MetadataEntriesUnspared(Right):
    """the metadata files' own entries are read where they would lie without the sparing table"""
    def read_metadata(self, m):
        base = self.maps[m["base"]]
        had = base.get("spare")
        base["spare"] = []
        try:
            super().read_metadata(m)
        finally:
            base["spare"] = had


class MetadataUnchecked(Right):
    """the metadata file is taken whatever its file type and the form of its descriptors are"""
    def read_metadata(self, m):
        super().read_metadata(m)
        e = m.get("file_refused")
        if e and "ads_at" in e:
            e.update(form=0, refused=None)
            self.extents(e)
            m["file"] = e


class SparingUnchecked(Right):
    """the first sparing table is used, valid or not"""
    def read_sparing(self, m):
        super().read_sparing(m)
        m["spare"].sort(key=lambda t: m["locations"].index(t["location"]))
        m["spare"][0]["valid"] = True


class Accepts(Right):
    """an entry is read although the driver refuses it for WHY"""
    WHY = "?"

    def icb(self, block, part, hidden=False):
        e = super().icb(block, part, hidden)
        if (e["refused"] or "").startswith(self.WHY):
            e["refused"] = None
        return e


class AnyStrategy(Accepts):
    """the strategy of an entry is not looked at"""
    WHY = "strategy"


class AnyLinkCount(Accepts):
    """an entry that no name counts is read"""
    WHY = "link count 0"


class AnyFileType(Accepts):
    """an unknown file type is read as a file"""
    WHY = "file type"


class InlineBySize(Accepts):
    """data in the entry is read by the file's size, not by the length of its area"""
    WHY = "inline length"

    def extents(self, e):
        super().extents(e)
        if e["form"] == 3:
            e["inline"] = e["data"][e["ads_at"]:e["ads_at"] + e["size"]]


class DirectoryToBlockEnd(Right):
    """the entries are read as long as there are any, not to the directory's size"""
    def fids(self, e):
        if e["form"] == 3:
            return super().fids(e)
        n = len(self.content({**e, "size": sum(x[1] + -x[1] % self.bs for x in e["extents"])}))
        for size in range(n, 0, -4):
            try:
                return super().fids({**e, "size": size})
            except ValueError:
                pass
        return []

    def content(self, e, limit=1 << 26):
        return super().content({**e, "size": max(e["size"], sum(x[1] + -x[1] % self.bs for x in e["extents"]))} if e["form"] != 3 else e, limit)


class NoBounds(Right):
    """a block is read although the partition ends before it"""
    BOUNDS = False


class ZerosPastTheEnd(NoBounds):
    """a block that the disk does not have reads as zeros"""
    def block(self, n, count=1):
        return self.disk.read(n * self.bs, self.bs * count).ljust(self.bs * count, b"\0")

    def stored(self, e):
        size, data = super().stored(e)
        return size, data or "zeros"


class LinkPastItsData(Right):
    """a component of a link is read by its own length, over the end of the link's data"""
    behind = b""

    def content(self, e, limit=1 << 26):
        d = super().content(e, limit)
        self.behind = e["data"][e["ads_at"] + e["ad_length"]:] if e["form"] == 3 else super().content({**e, "size": -(-e["size"] // self.bs) * self.bs}, limit)[len(d):]
        return d

    def target(self, data):
        at, more = 0, data + self.behind
        while at < len(data):
            at += 4 + more[at + 1]
        return super().target(more[:at])


class OnlyPartition(Right):
    """the only partition descriptor is taken, whatever number the map names"""
    def read_maps(self):
        if len(self.pds) == 1:
            one = next(iter(self.pds.values()))
            self.pds = type("Any", (dict,), {"get": lambda *_: one})(self.pds)
        super().read_maps()


class TableLengthIgnored(Right):
    """the partition maps are read by their count, whatever the length of their table is"""
    TABLE = False

    def read_maps(self):
        r = self.records["lvd"]
        d = bytearray(r["data"])
        struct.pack_into("<I", d, tu.LAYOUT["lvd"]["map_table_length"][0], self.bs - 440)
        self.records["lvd"] = {**r, "data": bytes(d)}
        super().read_maps()
        self.records["lvd"] = r


class NamelessShown(Right):
    """an entry without a name is listed"""
    def listed(self, fids):
        return super().listed([{**x, "name": x["name"] if self.shown(x) else b"\x08?"} for x in fids])


class VatTypeStrict(Right):
    """a virtual allocation table is one only when its file type says so"""
    def read_vat(self, m):
        super().read_vat(m)
        kind = get(m["vat"]["entry"]["data"], m["vat"]["entry"]["name"], "icb.file_type")
        if kind != (248 if m["suffix"] >= 0x200 else 0):
            m["vat"] = self.vat = None
            raise Unreadable("no virtual allocation table")


class VatFormByType(Right):
    """the form of the virtual allocation table is told by its file type, not by the revision in the partition map"""
    def read_vat(self, m):
        super().read_vat(m)
        e = m["vat"]["entry"]
        m["suffix"] = 0x150 if get(e["data"], e["name"], "icb.file_type") == 0 else 0x200
        super().read_vat(m)


class VatByImplLength(Right):
    """the entries of the table begin at 152 and the length of its implementation use"""
    def read_vat(self, m):
        super().read_vat(m)
        v = m["vat"]
        if v["form"] == "2.00":
            v["start"] = 152 + get(v["data"], "vat20", "impl_length")
            v["entries"] = list(struct.unpack_from(f"<{max(0, len(v['data']) - v['start']) // 4}I", v["data"], v["start"]))


class BlockSizeOfLvd(Right):
    """the block size is taken from the logical volume descriptor"""
    def read_maps(self):
        self.bs = get(self.records["lvd"]["data"], "lvd", "block_size")
        super().read_maps()


class MapsByTable(Right):
    """the partition maps are counted by the length of their table"""
    TABLE = False

    def read_maps(self):
        r = self.records["lvd"]
        d = bytearray(r["data"])
        struct.pack_into("<I", d, tu.LAYOUT["lvd"]["maps"][0], 255)
        self.records["lvd"] = {**r, "data": bytes(d)}
        super().read_maps()
        self.records["lvd"] = r


class EmptyAsFull(Right):
    """a sequence of length 0 is read as one of sixteen blocks"""
    def sequence(self, start, length):
        return super().sequence(start, length or 16 * self.bs)


class AnchorBeforeLast(Anchor256):
    """the anchor is looked for 256 blocks before the last one only"""
    KEEP = ("last-256",)


class MirrorFirst(Right):
    """the metadata mirror file is used before the metadata file"""
    def read_metadata(self, m):
        super().read_metadata(m)
        m["file"], m["mirror"] = m["mirror"], m["file"]


class AnyForm(Accepts):
    """the form of the allocation descriptors is not looked at"""
    WHY = "allocation form"


class PastTheBlock(Accepts):
    """lengths that lead out of the entry's block are followed"""
    WHY = "descriptors past the block"


class AnyListLength(Accepts):
    """the length of an allocation extent is not looked at"""
    WHY = "allocation extent length"


class FreeByBitmap(Right):
    """the free blocks are always counted from the bitmap"""
    def known(self, n, m):
        return self.counted(m)


class TableEndsAtEmpty(Right):
    """the free blocks are counted from the table, which ends at an extent of length 0 with a type too"""
    def known(self, n, m):
        total = 0
        for ln, _ in self.table(m):
            if not ln & 0x3FFFFFFF:
                break
            total += (ln & 0x3FFFFFFF) // self.bs
        return total


class BitmapIdentUnchecked(Right):
    """the bits are counted in whatever descriptor stands where the bitmap should"""
    BITMAP = None


class FreeUnchecked(Right):
    """the integrity descriptor's number of free blocks is shown as it is"""
    def known(self, n, m):
        return n


class BitsByPartition(FreeByBitmap):
    """the bitmap is read for the length of the partition, whatever number of bits it names"""
    def bits(self, m):
        got = super().bits(m)
        return got and (m["blocks"], m["blocks"] // 8 + 1, got[2])


class BitsUnchecked(FreeByBitmap):
    """all bytes of the bitmap are counted, those behind its number of bits too"""
    def bits(self, m):
        got = super().bits(m)
        return got and (got[1] * 8, got[1], got[2])


class AttributePastItsEnd(Right):
    """the use of an attribute is read by its own length, over the attribute's end"""
    def use(self, e, ea, at, ln, kind):
        d, at = e["data"], e["fixed"] + at
        n = int.from_bytes(d[at + 12:at + 16], "little")
        return d[at:at + max(ln, {1: 17, 12: 24, 5: 20, 6: 20}.get(kind, 48) + min(n, self.bs))]


class AttributeLengthsRounded(Right):
    """the length of an attribute is rounded up to four"""
    def step(self, ln):
        return ln + 3 & ~3


class AttributeAnySubtype(Right):
    """the subtype of an attribute is not looked at"""
    SUBTYPES = range(256)


class AttributeHeaderUnchecked(Right):
    """the header of the attributes is not looked at"""
    HEADER = None


class AttributeHeaderStrict(Right):
    """the attributes are read only when the header's checksums hold"""
    HEADER = "all"


class AttributesFromImpl(Right):
    """the attributes are read from where the header says that the implementation's begin"""
    FROM = staticmethod(lambda ea: get(ea, "eahd", "impl_location"))


class AttributesFromApp(Right):
    """the attributes are read from where the header says that the application's begin"""
    FROM = staticmethod(lambda ea: get(ea, "eahd", "app_location"))


class AttributeChecksumIgnored(Right):
    """an attribute is shown although the checksum of its header is wrong"""
    HEADER_SUM = False


class AttributesFromLowest(Right):
    """the attributes are read from the lowest place that the header names, even inside the header"""
    FROM = staticmethod(lambda ea: min(24, get(ea, "eahd", "impl_location"), get(ea, "eahd", "app_location")))


class StreamAnyDirectory(Right):
    """the entry named as a stream directory is taken for one, whatever its file type"""
    STREAM_KINDS = range(256)


class StreamLengthIgnored(Right):
    """a stream directory's address is followed although its length is 0"""
    def stream_list(self, at):
        return super().stream_list((at[0] or self.bs, *at[1:])) if at[1] or at[2] else {}


class StreamTypeStrict(Right):
    """a stream is taken for one only when its file type is 5"""
    def stream(self, x):
        e = self.icb(x["icb"][1], x["icb"][2], hidden=True)
        return "refused" if e["refused"] or get(e["data"], e["name"], "icb.file_type") != 5 else super().stream(x)


class StreamParentLost(Right):
    """an entry of a stream directory with the parent bit is left out, also one with a name"""
    def is_stream(self, x):
        return not x["chars"] & 12


class StreamsOfStreams(Right):
    """a stream, or a stream directory, is asked for streams of its own, and one whose streams cannot be read is not opened"""
    def nested(self, block, part):
        e = self.icb(block, part, hidden=True)
        at = get(e["data"], "efe", "streams") if e["name"] == "efe" else (0,)
        if not at[0]:
            return {}
        if at[1:3] in self.inside:
            raise Never("a stream leads to the directory it is in")
        self.inside.append(at[1:3])
        try:
            return super().stream_list(at)
        finally:
            self.inside.pop()

    inside = []

    def stream_list(self, at):
        out = super().stream_list(at)
        if isinstance(out, dict) and at[0]:
            self.inside.append(at[1:3])
            try:
                own = self.nested(*at[1:3])
            finally:
                self.inside.pop()
            out = own if isinstance(own, str) else {**out, **{b"/" + n: x for n, x in own.items()}}
        return out

    def stream(self, x):
        own = self.nested(*x["icb"][1:3])
        return "refused" if isinstance(own, str) else (*super().stream(x), *([sorted(own)] if own else []))


class NoVatUse(Right):
    """the table's attribute is not looked at: the volume's name and counts are those of its descriptors"""
    def vat_use(self, e):
        return None


class VatUseDamaged(Right):
    """the name and the counts of the volume are taken from the table's attribute, whatever its lengths say"""
    WHOLE = False


class VatUseTaken(VatUseDamaged):
    """the same, and whether the attribute belongs to this table is not looked at"""
    def belongs(self, number, e):
        return True


# ---- forms that one disk each shows a second time
class BareEntryRefused(Right):
    """a file entry whose CRC covers nothing is taken for a damaged one"""
    def tagged(self, block, location=None):
        d, name, bad = super().tagged(block, location)
        return d, name, [*bad, "crc"] if name in ("fe", "efe") and not get(d, "td", "tag.crc_length") else bad


class PastZeroLength(Right):
    """a descriptor of length 0 is stepped over: the list ends only where its length says"""
    def extents(self, e):
        super().extents(e)
        if e["form"] == 0 and e["ads_end"] == "zero":
            area = e["data"][e["ads_at"]:e["ads_at"] + e["ad_length"]]
            all_ = [struct.unpack_from("<II", area, k) for k in range(0, len(area) - 7, 8)]
            e["extents"] = [(ln >> 30, ln & 0x3FFFFFFF, blk, e["part"]) for ln, blk in all_ if ln and ln >> 30 != 3]


class UnrecordedOnlyAtTheEnd(Right):
    """only the type of the last extent is looked at"""
    def extents(self, e):
        super().extents(e)
        e["extents"] = [(0 if t == 1 else t, *x) for t, *x in e["extents"][:-1]] + e["extents"][-1:]


class BlockSumUnwrapped(Right):
    """the start of the partition and the block are added without the 32 bits of the driver"""
    def physical(self, block, part):
        m = self.maps[part] if part < len(self.maps) else {}
        return m["start"] + block if m.get("kind") == "type1" else super().physical(block, part)


class IdentifierCrcChecked(Right):
    """a folder with an identifier whose CRC is wrong is given up as a whole"""
    def fids(self, e):
        out = super().fids(e)
        if any("crc" in tu.checksum_faults(x["raw"]) for x in out):
            raise Unreadable("an identifier with a wrong CRC")
        return out


class BoundOffByOne(Right):
    """a block equal to the partition's length is taken for one inside it"""
    def icb(self, block, part, hidden=False):
        m = self.maps[part] if part < len(self.maps) else {}
        if m.get("blocks") != block:
            return super().icb(block, part, hidden)
        self.BOUNDS = False
        try:
            return super().icb(block, part, hidden)
        finally:
            del self.BOUNDS


class SumIn32Bits(Right):
    """the lengths of the fixed part, the attributes and the descriptors are added in 32 bits and only the sum is compared"""
    def icb(self, block, part, hidden=False):
        e = super().icb(block, part, hidden)
        if (e["refused"] or "") == "descriptors past the block":
            at = e["ads_at"] & 0xFFFFFFFF
            if at + e["ad_length"] <= self.bs:
                e.update(refused=None, ads_at=at)
                self.extents(e)
        return e


class BlockZeroIsNoPlace(Right):
    """an extent at block 0 of the partition is taken for one without a place: a hole"""
    def extents(self, e):
        super().extents(e)
        e["extents"] = [(2 if not blk and t == 0 else t, ln, blk, p) for t, ln, blk, p in e["extents"]]


class FiftyContinuations(Continuations):
    """no more than 50 lists of descriptors behind the entry are followed, as NetBSD's UDF_MAX_ALLOC_EXTENTS"""
    HOPS = 50


class WholeListFirst(Right):
    """all descriptors are read before the file, and only lists without an extent are counted: a loop that has extents never ends"""
    def icb(self, block, part, hidden=False):
        e = super().icb(block, part, hidden)
        if e.get("looped"):
            raise Never("the list of descriptors never ends")
        return e


def entry_at(reader, block, part):
    """the entry in the block as it stands, whatever lies behind it: None when it is no file entry"""
    d = reader.block(reader.physical(block, part))
    name = tu.NAMES.get(get(d, "td", "tag.ident"))
    if name not in ("fe", "efe"):
        return None
    fixed = 176 if name == "fe" else 216
    lea = get(d, name, "ea_length")
    e = {"icb": (block, part), "physical": reader.physical(block, part), "refused": None, "data": d, "name": name, "block": block, "part": part,
         "form": get(d, name, "icb.flags") & 7, "fixed": fixed, "ads_at": fixed + lea, "ad_length": get(d, name, "ad_length"),
         "size": get(d, name, "size"), "ea": d[fixed:fixed + lea], "steps": 0, "next": None}
    reader.extents(e)
    return e


class OneIndirectEntry(Right):
    """one indirect entry is followed, the entry it names is the file's"""
    def icb(self, block, part, hidden=False):
        first, nd = entry_at(self, block, part), self.block(self.physical(block + 1, part))
        if first and get(first["data"], "fe", "icb.strategy") == 4096 and get(nd, "td", "tag.ident") == 259:
            ln, b, p, _ = get(nd, "ie", "indirect")
            if ln:
                return entry_at(self, b, p) or super().icb(block, part, hidden)
        return super().icb(block, part, hidden)


class FileEntryBeforeExtended(Right):
    """the descriptors of a file entry earlier in the chain are kept when the entry that counts is an extended one, as NetBSD's udf_get_node
    and udf_get_adslot"""
    def icb(self, block, part, hidden=False):
        e, first = super().icb(block, part, hidden), entry_at(self, block, part)
        if e["name"] == "efe" and first and first["name"] == "fe":
            e.update(form=first["form"], extents=first["extents"])
        return e


class DirectoryEntryListOnly(Right):
    """a folder is read through the descriptors of its file entry alone; a file's further lists are followed"""
    def fids(self, e):
        if e["form"] == 3 or not e["aeds"]:
            return super().fids(e)
        first = []
        for t, ln, blk, p, _ in e["raw_ads"]:
            if t == 3:
                break
            first.append((t, ln, blk, p))
        data, at, out = self.content({**e, "extents": first, "size": sum(x[1] for x in first)}), 0, []
        while at + 38 <= len(data):
            end = at + 38 + get(data, "fid", "impl_length", at) + get(data, "fid", "name_length", at)
            if end > len(data):
                break
            out.append({"chars": get(data, "fid", "characteristics", at), "icb": get(data, "fid", "icb", at),
                        "name": data[end - get(data, "fid", "name_length", at):end]})
            at = (end + 3) & ~3
        return out


class ZeroStampRefused(Right):
    """the recording time of the integrity or the file set descriptor is made a date at once: month 0 of a time that is not stated fails"""
    def refusals(self):
        yield from super().refusals()
        if any(d and not any(d["data"][16:28]) for d in (self.lvid, self.fsd)):
            yield "recording time"


class AlignUnitDivides(Right):
    """the place in the metadata partition is divided by the alignment unit of its map"""
    def refusals(self):
        yield from super().refusals()
        if any(m["kind"] == "metadata" and not get(m["raw"], "map2", "align_unit") for m in self.maps):
            yield "alignment unit"


class MetadataBitmapExpected(Right):
    """a metadata partition without its bitmap file is refused, also where the map says that there is none"""
    def refusals(self):
        yield from super().refusals()
        if any(m["kind"] == "metadata" and not m.get("bitmap") for m in self.maps):
            yield "metadata bitmap"


class SparingExactlyTwo(Right):
    """a sparable map has two tables, as most writers make them; another number is refused"""
    def refusals(self):
        yield from super().refusals()
        if any(m["kind"] == "sparable" and m["tables"] != 2 for m in self.maps):
            yield "number of sparing tables"


class ExtendedAsShort(Right):
    """allocation descriptors of the extended form are taken for short ones"""
    def icb(self, block, part, hidden=False):
        e = super().icb(block, part, hidden)
        if e.get("form") == 2 and e["refused"] == "allocation form":
            e.update(form=0, refused=None)
            self.extents(e)
        return e


class ReservedFormAsShort(Right):
    """a reserved form of allocation descriptors (4 to 7) is taken for the short one"""
    def icb(self, block, part, hidden=False):
        e = super().icb(block, part, hidden)
        if e.get("form", 0) > 3 and e["refused"] == "allocation form":
            e.update(form=0, refused=None)
            self.extents(e)
        return e


class RoundsUp(Right):
    """the last block is the size of the disk rounded up; the anchor is looked for at 256, last and last-256"""
    def anchor_places(self, bs, session=0):
        last = -(-self.disk.size // bs) - 1
        return {k: b for k, b in {"256": session + 256, "last": last, "last-256": last - 256}.items() if b >= 0}

    def search_anchor(self, session_only=False):
        return False


class TerminatorNeeded(Right):
    """a volume descriptor sequence without a terminating descriptor is no sequence"""
    def sequence(self, start, length):
        out, end, n, after = super().sequence(start, length)
        if end != "td" and any(r["name"] == "pvd" for r in out):
            return [], end, n, after
        return out, end, n, after


class FsdAtStart(Right):
    """the file set descriptor is taken from the first blocks of the partition, where mkudffs puts it"""
    def read_fsd(self):
        for b in (0, 1, 2):
            try:
                pb = self.physical(b, 0)
                d, name, bad = self.tagged(pb, b)
            except Unreadable:
                continue
            if name == "fsd" and not bad:
                self.fsd = {"block": b, "part": 0, "physical": pb, "data": d}
                return
        self.errors.append("file set descriptor: none in the first blocks")


class RevisionOrder(Right):
    """a 2.01 reader takes the maximum write revision for the minimum read one (the fields in the wrong order)"""
    def refusals(self):
        yield from super().refusals()
        if self.lvid and len(u := self.lvid_use()) >= 46 and int.from_bytes(u[44:46], "little") > 0x201:
            yield "revision"


class Contiguous(Right):
    """the first extent is read as if it ended where the second begins"""
    def extents(self, e):
        super().extents(e)
        x = e["extents"]
        if len(x) >= 2 and x[0][0] == 0 and x[1][0] == 0:
            t, ln, _, p = x[0]
            x[0] = (t, ln, x[1][2] - -(-ln // self.bs), p)


class SignedLinkCount(Right):
    """the link count is kept in a signed 16-bit number"""
    def link_count(self, stored):
        return stored - 0x10000 if stored & 0x8000 else stored


def slugged(name):
    return re.sub(r"(?<!^)([A-Z]|(?<=[a-z])\d+)", r"-\1", name).lower()


def readers():
    import breakreaders                                        # the readers of the breaks: a file of their own  # noqa: F401
    out, todo = {}, [Right]
    while todo:
        c = todo.pop()
        todo += c.__subclasses__()
        if c is not Right:
            if out.setdefault(slugged(c.__name__), c) is not c:
                raise SystemExit(f"wrongreaders: two readers are called {c.__name__}")
    return out


def look(img, cls):
    """The tree one reader finds; {} when it stops at an error"""
    d = tu.Disk(img)
    try:
        return cls(d).tree()
    except FAILS:
        return {}
    except Never as x:
        return {"": f"never comes back: {x}"}
    finally:
        d.close()


def breaks():
    """{slug: case} of the designs of broken cases, from the break plan"""
    rows = (x.split("\t") for x in PLAN.read_text(encoding="utf-8").splitlines()[1:])
    return {x[1]: x[0] for x in rows if len(x) > 1 and x[1] != "-"}


def named(slug=""):
    """{case: [reader, ...]} of the lines that name one; for the design of a break that case's"""
    broken = breaks().get(slug)
    file, column = (BREAKS, 3) if broken else (SHOWS, 2)
    out = {}
    for x in file.read_text(encoding="utf-8").splitlines()[1:]:
        c = x.split("\t")
        if len(c) > column and c[column] and broken in (None, c[0]):
            out[c[0] if c[0].startswith("UDF-") else "UDF-" + c[0]] = c[column].split(",")
    return out


def folder_of(tree, case):
    """The case's folder in a tree: a disk keeps the name of the day it was built (names.tsv)"""
    return next((h for h in (f"/cases/{n}" for n in casebook.folders(CATALOG, case)) if h in tree), f"/cases/{case}")


def of_case(tree, case):
    home = folder_of(tree, case)
    return {p: x for p, x in tree.items() if p in ("", home) or p.startswith(home + "/")}

class EmbeddedAttributesOnly(Right):
    """the attributes that the extended attribute ICB names are not read"""
    def separate(self, e):
        return None


class AttributesRunOn(Right):
    """the next attribute is looked for behind the last one only, not where the header says that an area begins"""
    def next_area(self, ea, at):
        return None


class FirstTimeAsCreation(Right):
    """the first time of a File Times attribute is its creation time, whatever its bits say"""
    def created(self, attributes):
        return next((a[2][20:32] for a in attributes if isinstance(a, tuple) and a[0] == 5 and len(a[2]) >= 32), None)


class AttributeHeaderNeedsPlace(Right):
    """the header of the attributes must hold the number of its entry's block, also in a file's entry"""
    NO_PLACE = False


class FirstImplementationUseAsVat(Right):
    """the first implementation use attribute of a table that can hold them is its volume's name and counts, whatever its identifier"""
    def vat_use(self, e):
        return next((a[2][48:] for a in self.attributes(e) if isinstance(a, tuple) and a[0] == 2048 and len(a[2]) >= 194), None)


class LabelByLengthByte(Right):
    """a name of a volume descriptor is all that its length byte counts, a zero character at its end too"""
    def text(self, record, field):
        return tu.dstring(get(self.records[record]["data"], record, field))


class NamesNormalised(Right):
    """names are brought to one Unicode form (NFC) and then told apart"""
    def shown(self, x):
        n = super().shown(x)
        return n and unicodedata.normalize("NFC", n.decode("utf-8", "surrogateescape")).encode("utf-8", "surrogateescape")


class NamesTrimmed(Right):
    """periods and spaces at the end of a name are cut off"""
    def shown(self, x):
        n = super().shown(x)
        return n and (n.rstrip(b". ") or n)


class SurrogatePairTakenOnTrust(Right):
    """the unit behind a high half of a pair is read without asking whether the name has one"""
    def shown(self, x):
        n = x["name"]
        if n[:1] == b"\x10":
            units, i = [n[k] << 8 | n[k + 1] for k in range(1, len(n) - 1, 2)], 0
            while i < len(units):
                if 0xD800 <= units[i] < 0xDC00:
                    if i + 1 == len(units):
                        raise ValueError("the name ends in half a pair")
                    i += 1
                i += 1
        return super().shown(x)


class StreamParentByBothBits(Right):
    """the parent entry of a stream directory is known by its parent and directory bit together"""
    def is_stream(self, x):
        return x["chars"] & 10 != 10 and not x["chars"] & 4


class StreamsOfFilesOnly(Right):
    """streams are looked for on plain files only"""
    def streams_of(self, e):
        return {} if e["name"] in ("fe", "efe") and get(e["data"], e["name"], "icb.file_type") == 4 else super().streams_of(e)


def seen(tree):
    """What a user of the reader sees of its tree: no numbers of blocks, no descriptor as such. A stream directory that cannot be read shows
    no streams, as an empty one does; why a volume is closed for writing is not told, only that it is"""
    out = {}
    for p, x in tree.items():
        if not isinstance(x, dict):
            out[p] = x
            continue
        y = {k: v for k, v in x.items() if k not in ("entry", "partitions", "integrity", "use", "vat", "root", "read-only for")}
        y["streams"] = {n: v if isinstance(v, str) else v[1:] for n, v in x["streams"].items()} if isinstance(x["streams"], dict) else {}
        if not p:
            table = [v[10:] for v in x["vat"] if isinstance(v, bytes)]
            y.update({"writable": not x["read-only for"], "counts": table[0][:8] if table else x["use"] and x["use"][:8]})
            if table:                                          # numFiles, numDirs and logicalVolIdent of the volume with a table are those of the table
                y["name"] = tu.dstring(table[0][8:136])
        out[p] = y
    return out


def in_listing_only(cls):
    """Whether a mistake shows only in what the listing says of an object (times, owner, mode), or is what the driver does: proofs.py judges it"""
    mine = {n for c in cls.__mro__[:cls.__mro__.index(Right)] for n in vars(c) if not n.startswith("__")}
    return mine <= {"meta", "mode", "owned", "stamp"}


def same(img, cases, slug="", unbroken=None):
    """[(case, reader)]: the named readers that prove nothing, and the pairs that were tried. One proves nothing when a user sees no difference
    from the right reader, or when he sees one on the volume before the break (`unbroken`) too"""
    want, all_of, right, wrong, bad, tried = named(slug), readers(), seen(look(img, Right)), {}, [], []
    broken = slug in breaks()
    before = unbroken and seen(look(unbroken, Right))
    for case in sorted(set(cases) & set(want)):
        first = len(bad)
        for r in want[case]:
            if in_listing_only(all_of[r]):
                continue
            if r not in wrong:
                wrong[r] = seen(look(img, all_of[r]))
            a, b = (right, wrong[r]) if broken else (of_case(right, case), of_case(wrong[r], case))
            home = folder_of(right, case)
            if set(a) <= {"", home}:                                # no folder, or an empty one: the case is the volume's
                a, b = right, wrong[r]
            tried.append((case, r))
            if a == b:
                bad.append((case, r))
            elif unbroken and before != seen(look(unbroken, all_of[r])):
                tried[-1] = (case, f"{r}, wrong on the unbroken volume too")
                bad.append(tried[-1])
        if not broken and len(bad) - first < sum(c == case for c, _ in tried):      # one of its readers differs here: another disk has the rest
            del bad[first:]
    return bad, tried


def main():
    import json
    verbose, imgs = "--verbose" in sys.argv, [x for x in sys.argv[1:] if not x.startswith("--")]
    folder = next((x[11:] for x in sys.argv if x.startswith("--unbroken=")), None)
    failed = tried = 0
    for img in imgs:
        slug = re.sub(r"(-img\d+)?\.\w+$", "", Path(img).name)
        d = json.loads((ROOT / "catalog" / "udf" / "designs" / f"{slug}.json").read_text(encoding="utf-8"))
        cases = {c for x in (d.get("source") or []) + d["steps"] for c in x.get("case") or []}
        before = Path(folder) / f"{slug}.raw" if folder else None
        if before and slug in breaks() and not before.is_file():
            sys.exit(f"wrongreaders: no unbroken volume of {slug} in {folder}")
        bad, done = same(img, cases, slug, before if slug in breaks() else None)
        tried, failed = tried + len(done), failed + len(bad)
        for c, r in done if verbose else bad:
            print(f"{slug}\t{c}\t{r}\t{'THE SAME' if (c, r) in bad else 'differs'}")
    print(f"wrongreaders: {tried} tried, {failed} read the same")
    return 1 if failed else 0


if __name__ == "__main__":
    import wrongreaders                                        # one copy of the classes, for breakreaders.py too
    sys.exit(wrongreaders.main())
