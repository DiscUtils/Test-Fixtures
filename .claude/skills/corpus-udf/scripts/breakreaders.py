"""Readers with one mistake each for the broken forms (wrongreaders.py says how they are used). Three kinds: a check that is left out, so that
the reader goes where the break leads; a check too many, so that the reader refuses what the driver reads (STRICT for the volume, ENTRY for
one file); and a reader that does not come back (Never)."""
import copy
import struct
from collections import Counter

import tally_udf as tu
from wrongreaders import AnchorUsual, Never, Right, StreamsOfStreams, Unreadable, get

ALL = 0xFFFFFFFF


# ---- never back
class ListsForEver(Right):
    """the lists of descriptors are followed without a limit"""
    def extents(self, e):
        super().extents(e)
        if e["refused"] == "endless allocation descriptors":
            raise Never("a list names itself")


class PointersForEver(Right):
    """the pointers of a descriptor sequence are followed without a limit"""
    def prevailing(self, seq):
        if any(x["end"] == "too many pointers" for x in self.sequences.values()):
            raise Never("a pointer leads back")
        return super().prevailing(seq)


class IndirectForEver(Right):
    """indirect entries are followed without a limit"""
    def icb(self, block, part, hidden=False):
        e = super().icb(block, part, hidden)
        if e["refused"] == "too many indirect entries":
            raise Never("an indirect entry leads back")
        return e


class IntegrityForEver(Right):
    """the next integrity descriptor is followed without a look at where it lies"""
    def read_lvid(self):
        super().read_lvid()
        if len({x["block"] for x in self.lvids}) < len(self.lvids):
            raise Never("an integrity descriptor names itself")


class WalksForEver(Right):
    """a folder is entered whatever folders were entered before"""
    def again(self, path):
        raise Never("a folder holds itself")


class AllVats(Right):
    """the previous tables are read too, back to the first"""
    def read_vat(self, m):
        super().read_vat(m)
        v, seen = m["vat"], {m["vat"]["entry"]["block"]}
        while v["form"] == "2.00" and (at := get(v["data"], "vat20", "previous")) != ALL:
            if at in seen:
                raise Never("a table names itself as the previous one")
            seen.add(at)
            try:
                e = self.icb(at, m["base"], hidden=True)
            except (Unreadable, ValueError):
                e = {"refused": "no entry"}
            if e["refused"]:
                m["vat"] = self.vat = None
                raise Unreadable("the previous table")
            v = {"data": self.content(e), "form": v["form"]}


class DividesByPacket(Right):
    """the packet length is not looked at before the division"""
    SKIP = ("packet",)

    def physical(self, block, part):
        m = self.maps[part] if part < len(self.maps) else {"kind": None}
        if m["kind"] == "sparable":
            if not m["packet"]:
                raise Never("a division by 0")
            t = next((t for t in m["spare"] if t["valid"]), None)
            first = block - block % m["packet"]
            for orig, mapped in t["entries"] if t else []:
                if orig == first:
                    return mapped + block % m["packet"]
            return m["start"] + block
        return super().physical(block, part)


class MapsToTableEnd(Right):
    """the partition maps are read to the end of their table, whatever their count is"""
    TABLE = False

    def read_maps(self):
        r = self.records["lvd"]
        d, n = bytearray(r["data"]), get(r["data"], "lvd", "map_table_length")
        at = 440
        while at < 440 + n:
            if not d[at + 1]:
                raise Never("a map of length 0")
            at += d[at + 1]
        struct.pack_into("<I", d, tu.LAYOUT["lvd"]["maps"][0], 255)
        self.records["lvd"] = {**r, "data": bytes(d)}
        super().read_maps()
        self.records["lvd"] = r


# ---- places that are computed wrong
class Wraps(Right):
    """the byte of a block is computed with 32 bits, and nothing says that a block is too high"""
    BOUNDS = False

    def block(self, n, count=1):
        return super().block((n * self.bs & 0xFFFFFFFF) // self.bs, count)


class DiskSizeWraps(Right):
    """the number of sectors of the disk is kept in 32 bits: a disk of 2 TiB and one sector has one"""
    def __init__(self, disk):
        cut = copy.copy(disk)
        cut.size = (disk.size // 512 & 0xFFFFFFFF) * 512
        super().__init__(cut)


class BlocksWrap(Right):
    """the start of the partition and the block are added with 32 bits"""
    BOUNDS, SKIP = False, ("partition end",)

    def physical(self, block, part):
        return super().physical(block, part) & 0xFFFFFFFF


class BitmapSizeUnchecked(Right):
    """the size of the bitmap is computed with 32 bits, and nothing says that it is too small"""
    SKIP = ("bitmap size",)


class PartitionFromZero(Right):
    """a partition without a descriptor is read from the start of the disk"""
    def read_maps(self):
        super().read_maps()
        for m in self.maps:
            if m["kind"] in ("type1", "sparable") and not m["pd"]:
                m["start"] = 0


class ListInOwnPartition(Right):
    """the next list of descriptors is looked for in the partition that holds the file's entry, whatever its address says"""
    own = None

    def extents(self, e):
        self.own = e["part"]
        try:
            super().extents(e)
        finally:
            self.own = None

    def physical(self, block, part):
        own, self.own = self.own, None                         # the places below a metadata partition are no addresses of the file
        try:
            return super().physical(block, part if own is None else own)
        finally:
            self.own = own


class OwnListFirst(Right):
    """the descriptors of an entry are read to their end, those behind the pointer to the next list too"""
    def extents(self, e):
        super().extents(e)
        step = {0: 8, 1: 16}.get(e["form"])
        if step and e["aeds"]:
            own = []
            for k in range(0, e["ad_length"] - step + 1, step):
                ln, blk = struct.unpack_from("<II", e["data"], e["ads_at"] + k)
                p = e["part"] if step == 8 else int.from_bytes(e["data"][e["ads_at"] + k + 8:][:2], "little")
                own += [(ln >> 30, ln & 0x3FFFFFFF, blk, p)] if ln and ln >> 30 != 3 else []
            first = next(k for k, x in enumerate(e["raw_ads"]) if x[0] == 3)
            e["extents"] = own + e["extents"][first:]


class MetadataOneExtent(Right):
    """a block of the metadata partition is counted from the start of its file's first extent, however far, with 32 bits for the byte"""
    BOUNDS = False

    def physical(self, block, part):
        m = self.maps[part] if part < len(self.maps) else {"kind": None}
        if m["kind"] == "metadata" and m.get("file"):
            _, _, first, p = next(iter(m["file"]["extents"]), (0, 0, 0, m["base"]))
            return ((self.maps[p]["start"] + first + block) * self.bs & 0xFFFFFFFF) // self.bs
        return super().physical(block, part)


class MetadataAligned(Right):
    """the extents of the metadata file are taken to begin at whole units"""
    def read_metadata(self, m):
        super().read_metadata(m)
        unit = get(m["raw"], "map2", "align_unit") or 1
        for w in ("file", "mirror"):
            if m[w]:
                m[w]["extents"] = [(t, ln, blk // unit * unit, p) for t, ln, blk, p in m[w]["extents"]]


class MetadataBySearch(Right):
    """the metadata file is looked for by its file type where the map does not lead to it"""
    def read_metadata(self, m):
        super().read_metadata(m)
        for b in range(self.maps[m["base"]]["blocks"]) if not m["file"] and not m["mirror"] else ():
            e = self.icb(b, m["base"], hidden=True)
            if e["name"] in ("fe", "efe") and not e["refused"] and get(e["data"], e["name"], "icb.file_type") == 250:
                m["file"] = e
                return


# ---- partition maps
class MapTypeByLength(Right):
    """a partition map is told by its length, not by its type"""
    def read_maps(self):
        r = self.records["lvd"]
        d, at = bytearray(r["data"]), 440
        for _ in range(get(d, "lvd", "maps")):
            d[at] = {6: 1, 64: 2}.get(d[at + 1], d[at])
            at += d[at + 1]
        self.records["lvd"] = {**r, "data": bytes(d)}
        super().read_maps()
        self.records["lvd"] = r


class UnknownMapPlain(Right):
    """a map of the second type with an unknown name is read as a plain partition"""
    def read_maps(self):
        super().read_maps()
        for m in self.maps:
            if m["kind"] == "unknown" and m["type"] == 2 and (r := self.pds.get(m["number"])):
                m.update(kind="type1", pd=r["data"], start=get(r["data"], "pd", "start"), blocks=get(r["data"], "pd", "length"))


class VirtualAlone(Right):
    """a virtual partition is read through the partition descriptor it names, also when no plain map is there"""
    def read_maps(self):
        super().read_maps()
        for m in [m for m in self.maps if m["kind"] == "virtual" and m["base"] is None]:
            r = self.pds.get(m["number"])
            if r:
                m["base"] = len(self.maps)
                self.maps.append({"kind": "type1", "number": m["number"], "pd": r["data"], "start": get(r["data"], "pd", "start"), "blocks": get(r["data"], "pd", "length")})
                self.read_vat(m)


class UnknownMapMetadata(Right):
    """a map of the second type with an unknown name is read as a metadata partition"""
    def read_maps(self):
        super().read_maps()
        for m in self.maps:
            if m["kind"] == "unknown" and m["type"] == 2:
                m["base"] = next((k for k, x in enumerate(self.maps) if x["kind"] == "type1"), None)
                if m["base"] is not None:
                    m["kind"] = "metadata"
                    self.read_metadata(m)


class OnlyPartitionAnyMap(Right):
    """a map takes the only partition there is, whatever number it names"""
    def read_maps(self):
        one, pds = next(iter(self.pds.values()), None), self.pds
        if len(pds) == 1:
            self.pds = type("One", (dict,), {"get": lambda self, k, d=None: one})(pds)
            r = self.records["lvd"]
            d, at = bytearray(r["data"]), 440
            for _ in range(min(get(d, "lvd", "maps"), 4)):
                k = at + (4 if d[at] == 1 else 38)
                d[k:k + 2] = one["data"][22:24]
                at += d[at + 1]
            self.records["lvd"] = {**r, "data": bytes(d)}
            try:
                super().read_maps()
            finally:
                self.records["lvd"], self.pds = r, pds
        else:
            super().read_maps()


class ReferenceIsNumber(Right):
    """the partition of an address is looked for by the number in its map, not by the map's place"""
    def physical(self, block, part):
        plain = {m["number"]: k for k, m in reversed(list(enumerate(self.maps))) if m["kind"] in ("type1", "sparable")}
        if part not in plain and all(m["kind"] in ("type1", "sparable") for m in self.maps):
            raise Unreadable(f"no partition {part}")
        return super().physical(block, plain.get(part, part))


class SparingTables(Right):
    """the count of the sparing tables is not compared with the room for their addresses"""
    SKIP = ("sparing tables",)


class SparingLastEntry(Right):
    """the last entry of a packet counts, not the first"""
    def read_sparing(self, m):
        super().read_sparing(m)
        for t in m["spare"]:
            t["entries"] = sorted(t.get("entries", [])[::-1], key=lambda x: x[0])


class SparingRoundedDown(Right):
    """an entry of the sparing table counts for the packet that its block lies in"""
    def read_sparing(self, m):
        super().read_sparing(m)
        for t in m["spare"]:
            t["entries"] = [(a if a >= 0xFFFFFFF0 else a & ~(m["packet"] - 1), b) for a, b in t.get("entries", [])]


# ---- virtual allocation table
class VatCountUnsigned(Right):
    """the count of the entries is computed without a sign, and the table is read on behind its end"""
    def read_vat(self, m):
        super().read_vat(m)
        v = m["vat"]
        if not v["entries"]:
            e = v["entry"]
            data = e["data"][e["ads_at"]:] if e["form"] == 3 else v["data"]
            v["entries"] = list(struct.unpack_from(f"<{max(0, len(data) - v['start']) // 4}I", data, v["start"]))


class VatPastItsEnd(Right):
    """a block that the table has no entry for is taken as one of the plain partition"""
    def physical(self, block, part):
        m = self.maps[part] if part < len(self.maps) else {"kind": None}
        plain = m["kind"] == "virtual" and m.get("vat") and block >= len(m["vat"]["entries"])
        return super().physical(block, m["base"] if plain else part)


class VatEntryOrSame(Right):
    """a block whose entry leads out of the partition is taken as the one of the same number below the table"""
    def physical(self, block, part):
        m = self.maps[part] if part < len(self.maps) else {"kind": None}
        if m["kind"] == "virtual" and m.get("vat") and block < len(m["vat"]["entries"]) and m["vat"]["entries"][block] >= self.maps[m["base"]]["blocks"]:
            return super().physical(block, m["base"])
        return super().physical(block, part)


class NoVatNeeded(Right):
    """a virtual partition without a table is read as the plain one"""
    SKIP = ("virtual allocation table",)

    def physical(self, block, part):
        m = self.maps[part] if part < len(self.maps) else {"kind": None}
        return super().physical(block, m["base"] if m["kind"] == "virtual" and m["base"] is not None and not (m.get("vat") or {}).get("entries") else part)


class SpareOrOld(Right):
    """an entry of the sparing table that leads out of the space for spare packets is passed over: the packet is read where it was"""
    def read_sparing(self, m):
        super().read_sparing(m)
        for s in m["spare"]:
            s["entries"] = [x for x in s.get("entries", []) if x[1] * self.bs < self.disk.size and not m["start"] <= x[1] < m["start"] + m["blocks"]]


class MapOrPlain(Right):
    """a partition map of the second type that cannot be used is passed over: its blocks are taken for those of the partition below"""
    SKIP = ("virtual allocation table",)
    reading = False                                            # while the table is looked for there is nothing to pass over

    def read_maps(self):
        super().read_maps()
        for m in self.maps:
            if m["type"] == 2 and m["kind"] != "sparable" and m.get("base") is None:
                m["base"] = next((k for k, x in enumerate(self.maps) if x["kind"] in ("type1", "sparable")), None)

    def read_vat(self, m):
        self.reading = True
        try:
            super().read_vat(m)
        finally:
            self.reading = False

    def usable(self, m, block):
        if m["kind"] == "virtual":
            v = m.get("vat")
            if not v or get(v["entry"]["data"], v["entry"]["name"], "icb.file_type") != (0 if v["form"] == "1.50" else 248):
                return False
            return (v["form"] == "1.50" or 152 <= v["start"] <= len(v["data"])) and block < len(v["entries"]) and v["entries"][block] < self.maps[m["base"]]["blocks"]
        if m["kind"] == "metadata":
            f, unit = m.get("file") or m.get("mirror"), get(m["raw"], "map2", "align_unit") or 1
            return bool(f) and not any(x[0] == 0 and x[2] % unit for x in f["extents"])
        return m["kind"] != "unknown"

    def physical(self, block, part):
        m = self.maps[part] if part < len(self.maps) else None
        if m and m.get("base") is not None and not self.reading and not self.usable(m, block):
            part = m["base"]
        return super().physical(block, part)


class VatBySearch(Right):
    """the table is looked for on the whole disk"""
    def read_vat(self, m):
        try:
            super().read_vat(m)
            if m["vat"]["entries"]:
                return
        except (Unreadable, ValueError):
            pass
        for n in range(self.disk.size // self.bs - 1, -1, -1):
            d = self.disk.read(n * self.bs, self.bs)
            name = tu.NAMES.get(get(d, "td", "tag.ident"))
            if name in ("fe", "efe") and not tu.tag_problems(d, get(d, "td", "tag.location")) and d[27] == (0 if m["suffix"] < 0x200 else 248) and d[34] & 7 == 3:
                at = (176 if name == "fe" else 216) + get(d, name, "ea_length")
                data = d[at:at + get(d, name, "ad_length")]
                v = {"entry": {"data": d, "name": name, "ea": b"", "block": get(d, "td", "tag.location")}, "data": data, "form": "1.50" if m["suffix"] < 0x200 else "2.00"}
                v["start"] = 0 if v["form"] == "1.50" else get(data, "vat20", "header_length")
                v["entries"] = list(struct.unpack_from(f"<{max(0, len(data) - (36 if v['form'] == '1.50' else v['start'])) // 4}I", data, v["start"]))
                m["vat"] = self.vat = v
                return
        raise Unreadable("no virtual allocation table")


class VatAnyType(Right):
    """any entry in the last blocks is taken for the table"""
    def icb(self, block, part, hidden=False):
        e = super().icb(block, part, hidden)
        if hidden and e["refused"] == "file type":
            e["refused"] = None
        return e


class VatDataBelow(Right):
    """the extents of the table are read in the partition that holds its entry"""
    def content(self, e, limit=1 << 26):
        if e["form"] != 3 and e["data"][27] in (0, 248) and self.vat is None and any(m["kind"] == "virtual" for m in self.maps):
            e = {**e, "extents": [(t, ln, b, e["part"]) for t, ln, b, _ in e["extents"]]}
        return super().content(e, limit)


class VatOldest(Right):
    """the first table of the last four blocks is taken, not the last"""
    def read_vat(self, m):
        super().read_vat(m)
        base = self.maps[m["base"]]
        last, best = self.disk.size // self.bs - 1, m["vat"]
        for n in range(last - 3, last):
            e = self.icb(n - base["start"], m["base"], hidden=True)
            if not e["refused"] and e["name"] in ("fe", "efe") and e["data"][27] == best["entry"]["data"][27]:
                data = self.content(e)
                start = 0 if best["form"] == "1.50" else get(data, "vat20", "header_length")
                v = {**best, "entry": e, "data": data, "start": start}
                v["entries"] = list(struct.unpack_from(f"<{max(0, len(data) - (36 if best['form'] == '1.50' else start)) // 4}I", data, start))
                m["vat"] = self.vat = v
                return


class VatStale(Right):
    """the name and the counts of the volume are taken from the table's attribute, whatever table it belongs to"""
    def belongs(self, number, e):
        return True


# ---- a volume that is put together from what lies about
class DescriptorsBySearch(Right):
    """descriptors are looked for in the first 512 blocks when the anchors lead to none"""
    def prevailing(self, seq):
        if not seq and not getattr(self, "looked", None):
            self.looked = True
            seq = []
            for n in range(512):
                d, name, bad = self.tagged(n, n)
                if not bad and name in ("pvd", "lvd", "pd", "iuvd", "usd"):
                    seq.append({"block": n, "data": d, "name": name})
        return super().prevailing(seq)


# ---- a check that is left out
class FreeTableNotNeeded(Right):
    """the volume is mounted although its table of free space cannot be read"""
    SKIP = ("free table",)


class RevisionIgnored(Right):
    """the revision that a reader needs is not looked at"""
    SKIP = ("revision",)


class RecognitionIgnored(Right):
    """the recognition sequence is not looked at"""
    SKIP = ("recognition",)


class AnyRoot(Right):
    """the root is not looked at: a file will do"""
    SKIP = ("root",)


class WritesAnyDomain(Right):
    """the volume is written whatever domain it names"""
    SKIP = ("domain",)


class WritesDirtyDomain(Right):
    """the volume is written although a system changed it that did not know its domain"""
    SKIP = ("dirty",)


class WritesAnyContents(Right):
    """the volume is written whatever standard its partition names"""
    SKIP = ("contents",)


class WritesWithoutIntegrity(Right):
    """the volume is written without an integrity descriptor"""
    SKIP = ("no integrity",)


class LvidUnchecked(Right):
    """the integrity descriptor is taken whatever its lengths are"""
    def read_lvid(self):
        super().read_lvid()
        self.lvid = self.lvids[-1] if self.lvids else None


class LvidByPlace(Right):
    """the block that is named as the integrity descriptor is taken for one, whatever its tag says"""
    def read_lvid(self):
        super().read_lvid()
        ln, at = get(self.records["lvd"]["data"], "lvd", "integrity")
        if not self.lvid and ln:
            self.lvid = {"block": at, "data": self.block(at)}


class IntegrityUseByMaps(Right):
    """the integrity descriptor's own use is looked for behind the numbers of as many partitions as there are maps"""
    def lvid_count(self):
        return len(self.maps)


class FileSetByPlace(Right):
    """the block that is named as the file set descriptor is taken for one, whatever its tag says"""
    def read_fsd(self):
        super().read_fsd()
        _, block, part, _ = get(self.records["lvd"]["data"], "lvd", "fsd")
        if not self.fsd:
            pb = self.physical(block, part)
            self.fsd = {"block": block, "part": part, "physical": pb, "data": self.block(pb)}


class EmptyTagsUnchecked(Right):
    """the checksum of a tag that covers nothing is not looked at"""
    def tagged(self, block, location=None):
        d, name, bad = super().tagged(block, location)
        return d, name, [x for x in bad if x != "crc"] if not get(d, "td", "tag.crc_length") and any(d[:16]) else bad


class TagLengthUnchecked(Right):
    """the length that a tag covers is not compared with the block"""
    def tagged(self, block, location=None):
        d, name, bad = super().tagged(block, location)
        return d, name, [x for x in bad if x != "crc_length"]


class EntryByPlace(Right):
    """the block that a name leads to is taken for a file entry, whatever its tag says"""
    asked = known_as = None

    def tagged(self, block, location=None):
        d, name, bad = super().tagged(block, location)
        return d, self.known_as if name == "te" and self.known_as and self.asked == location else name, bad

    def icb(self, block, part, hidden=False):
        if self.fsd and not self.known_as:
            root = get(self.fsd["data"], "fsd", "root")
            self.known_as = self.tagged(self.physical(*root[1:3]), root[1])[1]
        self.asked = block
        return super().icb(block, part, hidden)


class EntriesByPlace(Right):
    """an entry of a folder is read whatever its tag says"""
    def fids(self, e):
        data, at, out = self.content(e), 0, []
        while at + 38 <= min(len(data), e["size"]):
            end = at + 38 + get(data, "fid", "impl_length", at) + get(data, "fid", "name_length", at)
            if end > len(data):
                break
            out.append({"chars": get(data, "fid", "characteristics", at), "icb": get(data, "fid", "icb", at), "name": data[end - get(data, "fid", "name_length", at):end]})
            at = end + 3 & ~3
        return out


class EntriesUntilBroken(Right):
    """the entries in front of a broken one are listed, and nothing says that the list is broken"""
    def fids(self, e):
        for size in range(e["size"], 0, -4):
            try:
                return super().fids({**e, "size": size})
            except (ValueError, Unreadable):
                pass
        return []


class LinkToNothing(Right):
    """a link of size 0 is shown as one without a target, whatever its entry holds"""
    def icb(self, block, part, hidden=False):
        e = super().icb(block, part, hidden)
        if e["refused"] == "inline length" and not e["size"] and get(e["data"], e["name"], "icb.file_type") == 12:
            e.update(refused=None, inline=b"")
        return e


class InlineByArea(Right):
    """data in the entry is read by the length of its area, not by the file's size"""
    def icb(self, block, part, hidden=False):
        e = super().icb(block, part, hidden)
        if e["refused"] == "inline length":
            e.update(refused=None, size=e["ad_length"])
        return e


class FolderForEver(Right):
    """a listing that meets a bad entry starts again from the one before it, as Linux 7.3 does (dir.c udf_readdir)"""
    def fids(self, e):
        try:
            return super().fids(e)
        except (ValueError, Unreadable):
            raise Never("the listing repeats an entry")


class HoleAsEmpty(Right):
    """a link whose block is missing is shown without a target"""
    def link(self, e):
        try:
            return super().link(e)
        except Unreadable:
            return b""


class HiddenByName(Right):
    """the list of blocks that cannot be used is hidden by its name, whatever its entry says"""
    def listed(self, fids):
        return super().listed([{**x, "chars": x["chars"] | (x["name"][1:] == b"Non-Allocatable Space")} for x in fids])


class HiddenEndsList(Right):
    """the list of a folder ends at a hidden name, which should only be passed over"""
    def listed(self, fids):
        return super().listed(fids[:next((k for k, x in enumerate(fids) if x["name"] and x["chars"] & 1), len(fids))])


class ObjectSizeAsSize(Right):
    """the size of an object with all its streams is taken for the size of its data"""
    def stored(self, e):
        n = get(e["data"], "efe", "object_size") if e["name"] == "efe" else e["size"]
        return super().stored({**e, "size": n})


class StreamsForEver(StreamsOfStreams):
    """any entry named as a stream directory is walked, and what it names as its own"""
    STREAM_KINDS = range(256)


class LongTargets(Right):
    """a target of any length is shown"""
    LONGEST = 1 << 30


class DotsWithNames(Right):
    """a component of a link that is `..` or `.` is taken to have a name when its length says so"""
    NAMELESS = ()


class VersionShown(Right):
    """the version of a component is shown behind its name"""
    def component(self, kind, name, version):
        return super().component(kind, name, version) + (b";%d" % version if version else b"")


# ---- names
class AnyCompression(Right):
    """the compression code of a name is not looked at: it is read as one byte a character"""
    def code(self, name):
        return b"\x08" + name[1:] if name and name[0] not in (8, 16) else name

    def shown(self, x):
        return super().shown({**x, "name": self.code(x["name"])})

    def component(self, kind, name, version):
        return super().component(kind, self.code(name), version)

    def text(self, record, field):
        return tu.dstring(self.code(get(self.records[record]["data"], record, field)))


class HalfCharacters(Right):
    """a name with half a character at its end is read on behind its end"""
    def whole(self, name):
        return name + b"a" if name[:1] == b"\x10" and not len(name) % 2 else name

    def shown(self, x):
        return super().shown({**x, "name": self.whole(x["name"])})

    def component(self, kind, name, version):
        return super().component(kind, self.whole(name), version)


class ByteOrderMark(Right):
    """a byte order mark at the start of a name is left out"""
    def shown(self, x):
        n = x["name"]
        return super().shown({**x, "name": n[:1] + n[3:] if n[:3] in (b"\x10\xfe\xff", b"\x10\xff\xfe") else n})


class VolumeNameToZero(Right):
    """a name in a volume descriptor is read to its last character, whatever its length says"""
    def text(self, record, field):
        raw = get(self.records[record]["data"], record, field)
        return tu.dstring(raw[:-1] + bytes([len(raw[:-1].rstrip(b"\0"))]))


class VolumeNamePastField(Right):
    """a name in a volume descriptor is read by its length, over the end of its field"""
    def text(self, record, field):
        raw, at = get(self.records[record]["data"], record, field), tu.LAYOUT[record][field][0]
        return self.records[record]["data"][at:at + raw[-1]] if raw[-1] >= len(raw) else super().text(record, field)


# ---- directories
class KindByName(Right):
    """whether a name is a folder is taken from its entry in the folder above"""
    def listed(self, fids):
        self.folders = {**getattr(self, "folders", {}), **{tuple(x["icb"][1:3]): x["chars"] & 2 for x in fids if not x["chars"] & 8}}
        return super().listed(fids)

    def kind(self, e, at):
        k, bit = super().kind(e, at), getattr(self, "folders", {}).get(tuple(at))
        return k if bit is None else 4 if bit else 5 if k == 4 else k


class ParentByEntry(Right):
    """`..` leads where the folder's own entry says"""
    def parent(self, up, fids):
        return next((tuple(x["icb"][1:3]) for x in fids if x["chars"] & 8), None)


class SortedSearch(Right):
    """names are looked for by halves in a folder that says it is sorted"""
    def fids(self, e):
        out = super().fids(e)
        if not get(e["data"], e["name"], "icb.flags") & 8:
            return out
        names = [x["name"] for x in out]

        def found(name):
            a, b = 0, len(names)
            while a < b:
                m = (a + b) // 2
                if names[m] == name:
                    return True
                a, b = (m + 1, b) if names[m] < name else (a, m)
            return False
        return [x for x in out if found(x["name"])]


class OneByNumber(Right):
    """two files with one number are taken for one"""
    def icb(self, block, part, hidden=False):
        e = super().icb(block, part, hidden)
        n = get(e["data"], e["name"], "unique_id") if self.fsd and not hidden and e["name"] in ("fe", "efe") else 0
        return self.__dict__.setdefault("by_number", {}).setdefault(n, e) if n else e


# ---- the table of numbers in the volume's streams
def mapping(v):
    ln, b, p, _ = get(v.fsd["data"], "fsd", "streams")
    for x in v.fids(v.icb(b, p, hidden=True)) if ln else ():
        if b"Unique ID Mapping" in x["name"]:
            d = v.content(v.icb(*x["icb"][1:3], hidden=True))
            n = int.from_bytes(d[36:40], "little")
            return [struct.unpack_from("<IIIHH", d, 48 + 16 * k) for k in range(min(n, (len(d) - 48) // 16))]
    return []


class ByMapping(Right):
    """a file is opened at the address that the mapping stream has for its number"""
    def find(self, table, number):
        return next((x for x in table if x[0] == number), None)

    def tree(self):
        out = super().tree()
        table = mapping(self) if out else []
        for number, *_ in table:
            x = self.find(table, number)
            try:
                e = x and self.icb(x[2], x[4], hidden=True)
                got = "not found" if not x else "fails" if e["refused"] else get(e["data"], e["name"], "unique_id") & ALL
            except (Unreadable, ValueError):
                got = "fails"
            if got != number:
                out[f"number {number}"] = got
        return out


# ---- streams
class StreamFolderBit(Right):
    """a stream whose entry has the bit of a folder is taken for one"""
    def is_stream(self, x):
        return super().is_stream(x) and not x["chars"] & 2


# ---- attributes
SIZES = {1: 16, 5: 20, 6: 20, 12: 24, 2048: 48, 65536: 48}     # what an attribute of a type has in front of the bytes that it counts itself


class AttributesByType(Right):
    """the next attribute is looked for behind the size that an attribute of this type has, whatever its length says"""
    def attributes(self, e):
        ea, out, at = e["ea"], [], 24
        while at + 16 <= len(ea):
            kind, sub, _ = struct.unpack_from("<IB3xI", ea, at)
            if kind not in SIZES:
                break
            ln = SIZES[kind] + int.from_bytes(ea[at + 12:at + 16], "little")
            out.append((kind, sub, ea[at:at + ln]))
            at += ln
        return out


class AttributePastTheArea(Right):
    """an attribute is read although it is longer than what is left of the area"""
    def attributes(self, e):
        got = super().attributes(e)
        if isinstance(got, list) and got and got[-1] == "broken":
            at = 24 + sum(len(x[2]) for x in got[:-1])
            kind, sub, ln = struct.unpack_from("<IB3xI", e["ea"], at)
            if ln >= 12:
                return [*got[:-1], (kind, sub, e["data"][e["fixed"] + at:e["fixed"] + at + ln])]
        return got


class AttributesPastTheArea(Right):
    """the attributes are read on behind an area that is too short for their header"""
    def attributes(self, e):
        n = len(e["ea"])
        return super().attributes({**e, "ea": e["data"][e["fixed"]:e["fixed"] + 80]} if 0 < n < 24 else e)


class DeviceZero(Right):
    """a device node without the attribute of its numbers is shown with 0:0"""
    def device(self, e):
        try:
            return super().device(e)
        except Unreadable:
            return bytes(8)


class TimesByBits(Right):
    """as many times are read from an attribute as its bits say, whatever its length is"""
    def use(self, e, ea, at, ln, kind):
        if kind in (5, 6):
            n = bin(int.from_bytes(ea[at + 16:at + 20], "little")).count("1")
            at += e["fixed"]
            return e["data"][at:at + 20 + 12 * n]
        return super().use(e, ea, at, ln, kind)


class AttributeFileFollowed(Right):
    """the entry that a file names for its attributes is opened, and the file fails with it"""
    def icb(self, block, part, hidden=False):
        e = super().icb(block, part, hidden)
        if self.fsd and not hidden and e["name"] in ("fe", "efe") and not e["refused"]:
            ln, b, p, _ = get(e["data"], e["name"], "ea_icb")
            if ln and self.icb(b, p, hidden=True)["refused"]:
                e["refused"] = "attribute file"
        return e


class AttributesRounded(Right):
    """the length of the attributes is rounded up to four"""
    def icb(self, block, part, hidden=False):
        e = super().icb(block, part, hidden)
        if e["name"] in ("fe", "efe") and len(e.get("ea", b"")) % 4:
            e["ads_at"] = e["fixed"] + (len(e["ea"]) + 3 & ~3)
            self.extents(e)
        return e


# ---- free space
class FreeByTable(Right):
    """the free blocks are counted from the table, by the lengths of its extents alone"""
    def known(self, n, m):
        return sum(-(-(ln & 0x3FFFFFFF) // self.bs) for ln, _ in self.table(m)) if get(m["pd"], "pd", "unalloc_table")[0] else super().known(n, m)


class FreeByTableOnce(Right):
    """the free blocks are counted from the table, each block once"""
    def known(self, n, m):
        if not get(m["pd"], "pd", "unalloc_table")[0]:
            return super().known(n, m)
        return len({at + k for ln, at in self.table(m) for k in range((ln & 0x3FFFFFFF) // self.bs)})


# ---- a check too many: the driver reads these volumes
def table_outside(v):
    return any(at + -(-(ln & 0x3FFFFFFF) // v.bs) > m["blocks"] for m in v.maps if m.get("pd") and get(m["pd"], "pd", "unalloc_table")[0] for ln, at in v.table(m))


def bitmap(v):
    """[(length of the extent, its block, numOfBytes, blocks of the partition)]"""
    out = []
    for m in v.maps:
        if m["kind"] in ("type1", "sparable") and m.get("pd") and get(m["pd"], "pd", "unalloc_bitmap")[0]:
            ln, at = get(m["pd"], "pd", "unalloc_bitmap")
            d = v.disk.read((m["start"] + at) * v.bs, v.bs)
            out.append((ln, at, get(d, "sbd", "bytes") if d else 0, m["blocks"]))
    return out


def meta(v):
    return [m for m in v.maps if m["kind"] == "metadata"]


def spare(v):
    return [(m, t) for m in v.maps for t in m.get("spare", [])]


def recognition(v):
    return [v.disk.read(v.session * v.bs + 32768 + k * max(2048, v.bs), 7) for k in range(3)]


def usd(v):
    return v.records["usd"]["data"] if "usd" in v.records else bytes(512)


def covered(v):
    places = [*v.anchors, v.sequences["main"]["start"], v.sequences["reserve"]["start"]]
    return any(m.get("blocks") and m["start"] <= b < m["start"] + m["blocks"] for m in v.maps for b in places)


def revision(v):
    return int.from_bytes(get(v.records["lvd"]["data"], "lvd", "domain")[24:26], "little")


def pvd(v, field):
    return get(v.records["pvd"]["data"], "pvd", field)


STRICT = {                                                     # the reader: what it does; when
    "ReserveNeeded": ("the volume is refused when its reserve sequence is not whole", lambda v: {"pvd", "lvd", "pd"} - {x["name"] for x in v.sequences["reserve"]["seq"]}),
    "SequenceLengthStrict": ("the volume is refused when a sequence is longer than an extent may be", lambda v: any(x["length"] >> 30 for x in v.sequences.values())),
    "IntegrityTypeStrict": ("the volume is refused when its integrity type is neither open nor closed", lambda v: v.lvid and get(v.lvid["data"], "lvid", "type") > 1),
    "IntegrityUseStrict": ("the volume is refused when the integrity descriptor's own use is too short", lambda v: v.lvid and get(v.lvid["data"], "lvid", "impl_length") < 46),
    "NextIntegrityNeeded": ("the volume is refused when no integrity descriptor lies where the last one names a next",
                            lambda v: v.lvid and get(v.lvid["data"], "lvid", "next")[0] and v.block(get(v.lvid["data"], "lvid", "next")[1])[:2] != b"\x09\0"),
    "MetadataBitmapNeeded": ("the volume is refused when the bitmap file of the metadata partition cannot be read", lambda v: any(not m["bitmap"] and m["bitmap_location"] != ALL for m in meta(v))),
    "MetadataBitmapValid": ("the volume is refused when the descriptor in the bitmap file of the metadata partition is not valid", lambda v: any(
        m["bitmap"] and tu.tag_problems(v.content(m["bitmap"]), m["bitmap"]["extents"][0][2]) for m in meta(v) if m["bitmap"] and m["bitmap"]["form"] != 3)),
    "MetadataBitmapType": ("the volume is refused when the bitmap file of the metadata partition has another file type",
                           lambda v: any(m["bitmap"] and m["bitmap"]["data"][27] != 252 for m in meta(v))),
    "MapCountStrict": ("the volume is refused when its table of maps is longer than the maps it counts", lambda v: sum(m["length"] for m in v.maps) != get(v.records["lvd"]["data"], "lvd", "map_table_length")),
    "MapLengthStrict": ("the volume is refused when a partition map has another length than its type", lambda v: any(m["length"] != {1: 6, 2: 64}.get(m["type"]) for m in v.maps)),
    "MetadataTypeStrict": ("the volume is refused when the metadata file has another file type", lambda v: any(m["file"] and m["file"]["data"][27] != 250 for m in meta(v))),
    "MetadataNumberStrict": ("the volume is refused when the metadata file has a number", lambda v: any(m["file"] and get(m["file"]["data"], m["file"]["name"], "unique_id") for m in meta(v))),
    "MirrorNeeded": ("the volume is refused when the mirror file that its map announces is not there", lambda v: any(m["raw"][58] & 1 and not m["mirror"] for m in meta(v))),
    "MirrorApart": ("the volume is refused when the metadata file is its own mirror", lambda v: any(m["file_location"] == m["mirror_location"] for m in meta(v))),
    "PartitionInside": ("the volume is refused when its partition ends behind the disk", lambda v: any((m.get("start") or 0) + (m.get("blocks") or 0) > v.disk.size // v.bs for m in v.maps)),
    "SequencesInside": ("the volume is refused when a descriptor sequence that its anchor names reaches behind the end of the disk",
                        lambda v: any(x["start"] * v.bs + x["length"] > v.disk.size for x in v.sequences.values())),
    "PartitionApart": ("the volume is refused when its partition covers a descriptor sequence or an anchor", covered),
    "AccessStrict": ("the volume is refused when its access type is none that is defined", lambda v: any(m.get("pd") and get(m["pd"], "pd", "access") > 4 for m in v.maps)),
    "BitmapExtentStrict": ("the volume is refused when the bitmap is longer than its extent", lambda v: any(24 + n > ln for ln, _, n, _ in bitmap(v))),
    "BitmapInside": ("the volume is refused when the bitmap lies outside the partition", lambda v: any(at >= blocks for _, at, _, blocks in bitmap(v))),
    "FreeBitsInside": ("the volume is refused when its bitmap has free blocks behind the partition",
                       lambda v: any(b and any(b[2][n // 8] >> n % 8 & 1 for n in range(m["blocks"], min(b[0], len(b[2]) * 8))) for m in v.maps if m.get("pd") for b in [v.bits(m)])),
    "FreeTableInside": ("the volume is refused when its table of free space names blocks behind the partition", table_outside),
    "RevisionOfMap": ("the volume is refused when its revision is older than the kind of its partition map", lambda v: revision(v) < 0x250 and meta(v)),
    "SparingTablesNeeded": ("the volume is refused when one of its sparing tables cannot be used", lambda v: any(not t["valid"] for _, t in spare(v))),
    "SparingSizeStrict": ("the volume is refused when its sparing tables are longer than their map says", lambda v: any(m["table_size"] < 56 + 8 * t.get("n", 0) for m, t in spare(v))),
    "VolumeStreamsNeeded": ("the volume is refused when its stream directory cannot be read", lambda v: v.stream_list(get(v.fsd["data"], "fsd", "streams")) in ("fails", "no stream directory")),
    "TagReservedStrict": ("a descriptor whose tag has its reserved byte set is refused", lambda v: v.records["pvd"]["data"][5]),
    "TrailerStrict": ("the virtual allocation table is refused when its trailer has another name",
                      lambda v: any(m.get("vat") and m["vat"]["form"] == "1.50" and b"*UDF Virtual Alloc Tbl" not in m["vat"]["data"][-36:] for m in v.maps)),
    "FreeCountStrict": ("the volume is refused when the unallocated space descriptor counts more extents than it has room for", lambda v: 24 + 8 * get(usd(v), "usd", "ads") > v.bs),
    "FreeLengthStrict": ("the volume is refused when an extent of unallocated space has no whole blocks",
                         lambda v: any(struct.unpack_from("<I", usd(v), 24 + 8 * k)[0] % v.bs for k in range(min(4, get(usd(v), "usd", "ads"))))),
    "VolumeNameNeeded": ("the volume is refused without a name", lambda v: not v.text("lvd", "logical_volume_ident")[0]),
    "VolumeTimeStrict": ("the volume is refused when its time cannot be", lambda v: pvd(v, "recorded")[4] not in range(1, 13)),
    "RecognitionStrict": ("the volume is refused when a structure of the recognition sequence has another type or version", lambda v: any(d[0] != 0 or d[6] != 1 for d in recognition(v))),
    "RecognitionEndNeeded": ("the volume is refused when no TEA01 ends its recognition sequence", lambda v: b"TEA01" not in [d[1:6] for d in recognition(v)]),
    "CharsetStrict": ("the volume is refused when a character set is not the one of UDF (type 0)", lambda v: get(v.records["lvd"]["data"], "lvd", "charset")[0] or get(v.fsd["data"], "fsd", "charset")[0]),
    "SpaceMapNeeded": ("the volume is refused when its map of free blocks is not a sound descriptor", lambda v: any(m.get("pd") and get(m["pd"], "pd", "unalloc_bitmap")[0] and v.bits(m) is None for m in v.maps)),
    "VolumeSetHexNeeded": ("the volume is refused when its set identifier does not start with 16 hexadecimal digits",
        lambda v: any(c not in "0123456789abcdefABCDEF" for c in (tu.dstring(pvd(v, "volume_set_ident"))[0] or "")[:16])),
    "VolumeStreamParentApart": ("the volume is refused when its stream directory is its own parent",
        lambda v: get(v.fsd["data"], "fsd", "streams")[0] and any(x["chars"] & 8 and x["icb"][1:3] == get(v.fsd["data"], "fsd", "streams")[1:3] for x in v.fids(v.icb(*get(v.fsd["data"], "fsd", "streams")[1:3], hidden=True)))),
    "IntegrityUse46": ("the volume is refused when the integrity descriptor's own use is not exactly 46 bytes",
        lambda v: v.lvid and get(v.lvid["data"], "lvid", "impl_length") != 46),
    "OneVolumeOnly": ("the volume is refused when its set may have more than one volume: a reader that waits for the others",
        lambda v: pvd(v, "max_vol_seq") > 1),
    "ClosedOnly": ("the volume is refused when its integrity descriptor says that it is open",
        lambda v: v.lvid and get(v.lvid["data"], "lvid", "type") == 0),
    "PartitionNumberSmall": ("the volume is refused when a partition has the number 0xFFFF, as if it were none",
        lambda v: any(m["number"] == 0xFFFF for m in v.maps)),
    "AnchorReservedZero": ("the volume is refused when the reserved bytes of its anchor are not zero",
        lambda v: any(any(d[32:512]) for d in v.anchors.values() if d)),
    "SequenceInFrontOfAnchor": ("the volume is refused when its main sequence does not lie in front of the anchor",
        lambda v: v.sequences["main"]["start"] > v.places[v.used_anchor]),
    "SequenceBehindSession": ("the volume is refused when a descriptor sequence starts in front of the session",
        lambda v: any(x["start"] < v.session for x in v.sequences.values())),
    "BlocksOf2048Only": ("the anchor is looked for at 256 times 2048 bytes: a volume with other blocks is refused",
        lambda v: v.bs != 2048),
    "BlocksOfSectorsOnly": ("only 512, 2048 and 4096 are tried for the block: a volume with blocks of 1024 bytes is refused",
        lambda v: v.bs == 1024),
    "RecognitionBy2048": ("the recognition sequence is stepped through by 2048 bytes, also with larger blocks, and the gap ends it",
        lambda v: v.bs > 2048 and v.disk.read(v.session * v.bs + 32768 + 2048, 7)[1:4] != b"NSR"),
    "RecognitionByBlock": ("the recognition sequence is stepped through by the block, also with blocks of 4096 bytes, and no NSR is found",
        lambda v: v.bs > 2048 and not any(d[1:4] == b"NSR" for d in recognition(v))),
    "FileSetNameInField": ("the volume is refused when the length of the file set's name is more than its field has",
        lambda v: get(v.fsd["data"], "fsd", "file_set_ident")[-1] > 31),
    "NameNotEmpty": ("the volume is refused when a name has the length 1: a compression code and no character",
        lambda v: 1 in (get(v.records["lvd"]["data"], "lvd", "logical_volume_ident")[-1], pvd(v, "volume_ident")[-1], get(v.fsd["data"], "fsd", "file_set_ident")[-1])),
    "IntegrityTagSound": ("the volume is refused when the tag of an integrity descriptor is wrong",
        lambda v: bool(v.__dict__.get("lvid_bad"))),
    "IntegrityEndNeeded": ("the volume is refused when no terminating descriptor follows the integrity descriptor",
        lambda v: v.lvid_end != "td"),
    "IntegrityEndSound": ("the volume is refused when what follows the integrity descriptor is not sound",
        lambda v: v.lvid_end.startswith("invalid")),
    "IntegrityNeeded": ("the volume is refused without an integrity descriptor",
        lambda v: v.lvid is None),
    "KnownMapsOnly": ("the volume is refused when it has a partition map of an unknown kind, also one that nothing uses",
        lambda v: any(m["kind"] == "unknown" for m in v.maps)),
    "KnownContentsOnly": ("the volume is refused when the contents of its partition are unknown",
        lambda v: any(m.get("pd") and get(m["pd"], "pd", "contents")[1:24].rstrip(b"\0") not in (b"+NSR02", b"+NSR03") for m in v.maps)),
    "VirtualMapSecond": ("the volume is refused when its virtual partition is not the second map",
        lambda v: any(m["kind"] == "virtual" and i != 1 for i, m in enumerate(v.maps))),
    "WriteRevisionToo": ("the volume is refused when it needs a newer revision to be written than 2.01",
        lambda v: v.lvid and int.from_bytes(v.lvid_use()[42:44], "little") > 0x201),
    "RevisionFrom102": ("the volume is refused when its revision is older than 1.02",
        lambda v: revision(v) < 0x102),
    "SparableFrom150": ("the volume is refused when it has a sparable partition and a revision older than 1.50",
        lambda v: revision(v) < 0x150 and any(m["kind"] == "sparable" for m in v.maps)),
    "MetadataMapExpected": ("the root is looked for in the metadata partition when the revision is 2.50 or later, and there is none",
        lambda v: revision(v) >= 0x250 and not meta(v)),
    "PlainMapsOnly": ("the volume is refused when it has no partition map of type 1",
        lambda v: not any(m["type"] == 1 for m in v.maps)),
    "VatInEntry": ("the volume is refused when the data of its virtual allocation table is not in the entry",
        lambda v: any(m.get("vat") and m["vat"]["entry"]["form"] != 3 for m in v.maps)),
    "VatLinked": ("the volume is refused when the entry of its virtual allocation table has the link count 0",
        lambda v: any(m.get("vat") and not get(m["vat"]["entry"]["data"], m["vat"]["entry"]["name"], "links") for m in v.maps)),
    "SequenceInOrder": ("the volume is refused when the partition descriptor does not stand in front of the logical volume descriptor, behind the primary one",
        lambda v: (lambda n: n[:1] != ["pvd"] or n.index("pd") > n.index("lvd"))([x["name"] for x in v.sequences["main"]["seq"]])),
    "CrcInsideDescriptor": ("the volume is refused when the CRC of the logical volume descriptor covers more than the descriptor",
        lambda v: get(v.records["lvd"]["data"], "td", "tag.crc_length") + 16 > 440 + get(v.records["lvd"]["data"], "lvd", "map_table_length")),
    "RecognitionStartsWithBea": ("the volume is refused when the recognition sequence does not start with BEA01",
        lambda v: recognition(v)[0][1:6] != b"BEA01"),
    "IsoFirst": ("a disk with a CD001 descriptor at the start is taken for ISO 9660",
        lambda v: v.disk.read(32769, 5) == b"CD001"),
    "NsrOfRevision": ("the volume is refused when NSR03 stands on a volume of a revision older than 2.00, or NSR02 on a later one",
        lambda v: (b"NSR03" in [d[1:6] for d in recognition(v)]) != (revision(v) >= 0x200)),
    "BootRecordFirst": ("a disk with the signature 55 AA at byte 510 is taken for a partitioned one",
        lambda v: v.disk.read(510, 2) == b"\x55\xaa"),
    "RecognitionWithin8MiB": ("the volume is refused when its recognition sequence starts behind 8 MiB",
        lambda v: v.session * v.bs + 32768 >= 0x800000),
    "SizeOfSector512": ("the anchor is looked for at 256 times 512 bytes: a volume with other blocks is refused",
        lambda v: v.bs != 512),
    "UnexpectedStructureEnds": ("the recognition sequence ends at a structure that is not expected in front of NSR0x, such as BOOT2",
        lambda v: any(d[1:6] == b"BOOT2" for d in recognition(v))),
    "FileSetDomainNeeded": ("the volume is refused when the file set does not name the domain of UDF", lambda v: get(v.fsd["data"], "fsd", "domain")[1:20] != b"*OSTA UDF Compliant"),
    "MbrInSectorsOf512": ("the volume is refused when it is longer than the partition of the boot record, counted in units of 512 bytes",
        lambda v: v.disk.read(510, 2) == b"\x55\xaa" and int.from_bytes(v.disk.read(458, 4), "little") * 512 < (v.maps[0]["start"] + v.maps[0]["blocks"]) * v.bs),
    "RootLengthStrict": ("the root is taken for missing when its address has the length 0", lambda v: not get(v.fsd["data"], "fsd", "root")[0]),
}


def areas(v, e):
    """The application's attributes begin in front of the implementation's"""
    a = struct.unpack_from("<II", e["ea"], 16) if len(e["ea"]) >= 24 else (0, 0)
    return ALL not in a and a[0] > a[1]


def keeps_room(v, e):
    """[(its bytes, where it ends)] of the attributes that keep room for others, also of one with a wrong checksum"""
    v.HEADER_SUM = False
    got, at, out = Right.attributes(v, e), 24, []
    del v.HEADER_SUM
    for a in got if isinstance(got, list) else []:
        if a != "broken":
            at += len(a[2])
            if a[2][17:26] == b"*UDF Free":
                out.append((a[2], at))
    return out


def shared_streams(v):
    at = get(v.fsd["data"], "fsd", "streams")
    return at[0] and any(n > 1 for n in Counter(tuple(x["icb"][1:3]) for x in v.fids(v.icb(*at[1:3], hidden=True)) if x["name"]).values())


def odd_attribute(v, e):
    got = Right.attributes(v, e)
    return isinstance(got, list) and any(a != "broken" and len(a[2]) % 4 for a in got)


STRICT["VolumeStreamOnce"] = "the volume is refused when a stream of it has two names", shared_streams

ENTRY = {
    "AreasInOrder": ("a file whose attribute areas stand in the wrong order is refused", areas),
    "AttributeLengthStrict": ("a file with an attribute of a length that is no multiple of four is refused", odd_attribute),
    "RoomAtTheEnd": ("a file is refused when the attribute that keeps room does not end its area", lambda v, e: any(end not in (struct.unpack_from("<I", e["ea"], 20)[0], len(e["ea"])) for _, end in keeps_room(v, e))),
    "RoomStrict": ("a file is refused when the attribute that keeps room names another number of bytes than it has", lambda v, e: any(int.from_bytes(a[12:16], "little") != len(a) - 48 for a, _ in keeps_room(v, e))),
    "InlineBlocksStrict": ("a file with its data in the entry is refused when the entry counts blocks", lambda v, e: e["form"] == 3 and get(e["data"], e["name"], "blocks")),
    "NumberStrict": ("a file is refused when its number is not below the next one", lambda v, e: v.lvid and get(e["data"], e["name"], "unique_id") >= get(v.lvid["data"], "lvid", "unique_id")),
    "ListLengthStrict": ("a file is refused when the length of a next list is no whole block", lambda v, e: any(t == 3 and ln != v.bs for t, ln, *_ in e["raw_ads"])),
    "AedTagStrict": ("a file is refused when the block of its next list is no allocation extent descriptor with a sound tag", lambda v, e: any(x["ident"] != 258 or x["problems"] for x in e["aeds"])),
    "AedCrcCoversList": ("a file is refused when the CRC of a continuation block does not cover its list", lambda v, e: any(x["crc_length"] != 8 + x["ad_length"] for x in e["aeds"])),
    "PreviousListStrict": ("a file is refused when a list names a previous one", lambda v, e: any(x["previous"] for x in e["aeds"])),
    "AttributeChecksumStrict": ("a file with an attribute whose header checksum is wrong is refused, also when the attribute only keeps room",
                                lambda v, e: any(int.from_bytes(a[48:50], "little") != sum(a[:48]) & 0xFFFF for a, _ in keeps_room(v, e))),
    "DeviceUseNeeded": ("a device node is refused when the attribute of its numbers has no implementation use",
        lambda v, e: any(a[0] == 12 and not any(a[2][12:16]) for a in Right.attributes(v, e) if len(a) == 3)),
    "FileTypeNeeded": ("an entry with the file type 0 is refused",
        lambda v, e: e["data"][27] == 0),
    "FileTypeOfTheStandard": ("an entry with a file type of 249 or another above 13 is refused",
        lambda v, e: e["data"][27] > 13),
    "AttributeOffsetsInside": ("an entry is refused when its attribute header names an area behind the attributes, also 0xFFFFFFFF for none",
        lambda v, e: len(e["ea"]) >= 24 and any(x > len(e["ea"]) for x in struct.unpack_from("<II", e["ea"], 16))),
    "AttributeHeaderVersionThree": ("an entry is refused when the tag of its attribute header has not the version 3",
        lambda v, e: len(e["ea"]) >= 24 and get(e["ea"], "eahd", "tag.version") != 3),
    "AttributeHeaderVersionTwo": ("an entry is refused when the tag of its attribute header has not the version 2",
        lambda v, e: len(e["ea"]) >= 24 and get(e["ea"], "eahd", "tag.version") != 2),
    "AttributesNeeded": ("an entry without an attribute header is refused",
        lambda v, e: len(e["ea"]) < 24),
    "InlineBelowBlock": ("a file is refused when the data in its entry ends with the block",
        lambda v, e: e["form"] == 3 and e["ads_at"] + e["ad_length"] >= v.bs),
    "InlineNotEmpty": ("a file is refused when its entry holds its data and there is none",
        lambda v, e: e["form"] == 3 and not e["ad_length"]),
    "ListEndNeeded": ("a file is refused when no descriptor of length 0 ends its list",
        lambda v, e: e["form"] in (0, 1) and e["ads_end"] != "zero" and e["ads_at"] + e["ad_length"] + (8 << e["form"]) > v.bs),
    "AttributesBelowBlock": ("an entry is refused when its attributes end with the block",
        lambda v, e: len(e["ea"]) and e["ads_at"] >= v.bs),
    "CrcCoversEntry": ("an entry is refused when its CRC does not cover it to the end of its descriptors",
        lambda v, e: get(e["data"], "td", "tag.crc_length") + 16 < e["ads_at"] + e["ad_length"]),
    "ExtendedFrom200": ("an Extended File Entry is refused on a volume of a revision older than 2.00",
        lambda v, e: e["name"] == "efe" and revision(v) < 0x200),
    "NoTerminalEntry": ("an entry with a terminal entry behind it is refused",
        lambda v, e: e["next"] == "te"),
    "ExtentNeeded": ("an entry without an extent is refused when its data is not in it",
        lambda v, e: e["form"] != 3 and not e["extents"]),
    "ZeroDescriptorRefused": ("a file is refused when a descriptor of length 0 stands in its list",
        lambda v, e: e["ads_end"] == "zero"),
    "NextListLengthInside": ("a file is refused when a list behind its entry is longer than its block, also when it is not needed",
        lambda v, e: any(24 + x["ad_length"] > v.bs for x in e["aeds"])),
    "AreaLengthStrict": ("a file is refused when the length of its descriptors is no multiple of their size", lambda v, e: e["form"] in (0, 1) and e["ad_length"] % (8 << e["form"])),
    "DeviceAttributeStrict": ("a node is refused when the attribute with its numbers is too short for them",
                              lambda v, e: any(a[0] == 12 and int.from_bytes(a[2][8:12], "little") < 24 for a in Right.attributes(v, e) if len(a) == 3)),
    "EmptyLinkStrict": ("a link without a target is refused", lambda v, e: e["data"][27] == 12 and not e["size"]),
}


class StrictVolume(Right):
    """The checks of STRICT, on a volume that the driver mounts"""
    TEST = staticmethod(lambda: False)

    def tree(self):
        out = super().tree()
        return {} if out and self.TEST() else out


class StrictEntry(Right):
    """The checks of ENTRY, on a file that the driver opens"""
    CHECK = staticmethod(lambda e: False)

    def icb(self, block, part, hidden=False):
        e = super().icb(block, part, hidden)
        if self.fsd and not hidden and not e["refused"] and e["name"] in ("fe", "efe") and self.CHECK(e):
            e["refused"] = "strict"
        return e


class LinkCountStrict(Right):
    """a file is refused when it counts more names than it has"""
    def tree(self):
        out = super().tree()
        for (_, n), paths in self.links.items() if out else ():
            if out.get(paths[0], {}) != "fails" and out[paths[0]].get("kind") == 5 and n != len(paths):
                out.update(dict.fromkeys(paths, "fails"))
        return out


# ---- what a reader does with something that it cannot read
class EmptyOnFailure(Right):
    """a volume that cannot be opened is shown as an empty one, without an error"""
    def tree(self):
        return super().tree() or {"": {"volume": (None, None), "name": (None, None), "free": None, "vat": [], "use": None, "streams": {}, "read-only for": []},
                                "/": {"kind": 4, "entry": None, "links": 1, "attributes": [], "streams": {}}}


class FailuresLeftOut(Right):
    """an object that cannot be read is left out of the list, without an error"""
    def tree(self):
        return {p: x for p, x in super().tree().items() if x != "fails"}


class FolderNeedsEveryEntry(Right):
    """a folder is given up as a whole when one of its entries cannot be read"""
    def tree(self):
        out = super().tree()
        bad = {p.rpartition("/")[0] or "/" for p, x in out.items() if x == "fails"}
        return {p: "fails" if p in bad else x for p, x in out.items() if not any(p != b and p.startswith(b.rstrip("/") + "/") for b in bad)}


class BrokenListEnds(Right):
    """a list of descriptors that cannot be read on ends the file: what is missing is zeros, without an error"""
    def icb(self, block, part, hidden=False):
        e = super().icb(block, part, hidden)
        if str(e["refused"]).startswith("allocation extent"):
            e["refused"] = None
        return e


class NodesAsFiles(Right):
    """a device node without the attribute of its numbers is shown as an empty file"""
    def kind(self, e, at):
        kind = super().kind(e, at)
        return 5 if kind in (6, 7) and not any(a[0] == 12 for a in self.attributes(e) if isinstance(a, tuple)) else kind


class AnyComponentAsName(Right):
    """a component of a link of an unknown kind is taken for a name, also an empty one"""
    def target(self, data):
        at, out = 0, []
        while at + 4 <= len(data):
            n = data[at + 1]
            out.append(super().target(data[at:at + 4 + n]) if data[at] < 6 else data[at + 5:at + 4 + n])
            at += 4 + n
        return b"/".join(out)


class LinkUntilZero(Right):
    """the components of a link in its entry are read until one of type 0, whatever the size says"""
    def content(self, e, limit=1 << 26):
        if e["form"] != 3 or e["data"][27] != 12:
            return super().content(e, limit)
        d, at = e["data"][e["ads_at"]:], 0
        while d[at]:
            at += 4 + d[at + 1]
        return d[:at]


class AnchorsUsualOrEmpty(EmptyOnFailure, AnchorUsual):
    """the anchor is looked for at the usual three places only, and without one the volume is shown empty"""


class ForeignDomainEmpty(EmptyOnFailure):
    """a logical volume of a domain that is not UDF's is passed over: the volume is shown empty"""
    def refusals(self):
        yield from super().refusals()
        if not get(self.records["lvd"]["data"], "lvd", "domain")[1:].startswith(b"*OSTA UDF"):
            yield "domain"


class AedUnchecked(Right):
    """the block of a next list is taken for one whatever its tag says, and an empty one ends the file: what the driver does"""


class ZerosPastThePartition(Right):
    """a block that lies behind the partition reads as zeros"""
    def past(self, part, block):
        m = self.maps[part] if part < len(self.maps) else {}
        return m.get("kind") == "type1" and m.get("blocks") and block >= m["blocks"]

    def runs(self, e):
        return [(1, *x[1:]) if x[0] == 0 and self.past(x[3], x[2] + (x[1] - 1) // self.bs) else x for x in super().runs(e)]


class FilesInsideThePartition(ZerosPastThePartition):
    """the volume is refused when a file has blocks behind the partition"""
    def runs(self, e):
        self.outside = self.__dict__.get("outside") or any(x[0] == 0 and self.past(x[3], x[2] + (x[1] - 1) // self.bs) for x in Right.runs(self, e))
        return Right.runs(self, e)

    def tree(self):
        out = super().tree()
        return {} if self.__dict__.get("outside") else out


class DotDotAsItIs(Right):
    """a name `..` is handed out as it is stored"""
    def shown(self, x):
        raw = x["name"][1:]
        return raw if raw in (b".", b"..") else super().shown(x)


class TagLengthTrusted(Right):
    """the checksum of a descriptor is summed over as many bytes as its tag says, over the end of the block's buffer"""
    def tagged(self, block, location=None):
        d, name, bad = super().tagged(block, location)
        if name and get(d, "td", "tag.crc_length") + 16 > len(d) and name != "lvd":
            raise Never(f"crashes: reads {get(d, 'td', 'tag.crc_length') + 16 - len(d)} bytes behind the block")
        return d, name, bad


class ZeroAsIndirect(Right):
    """a block of zeros behind an entry of strategy 4096 is taken for an indirect entry, which leads to block 0"""
    def icb(self, block, part, hidden=False):
        e = super().icb(block, part, hidden)
        return super().icb(0, part, hidden) if self.fsd and not any(self.block(self.physical(block + 1, part))) else e


class VolumeNeedsExtents(Right):
    """the volume is refused when a file, also a hidden one, has a size and no extent"""
    def stored(self, e):
        self.empty = self.__dict__.get("empty") or e["form"] != 3 and not e["extents"]
        return super().stored(e)

    def tree(self):
        out = super().tree()
        return {} if self.__dict__.get("empty") else out


class FirstFileSet(Right):
    """the first file set is shown, and the one that it names as the next is not looked at: what the driver does"""


class KindByNameOnly(Right):
    """what a name leads to is a folder or a file, as the bit of the name says: a link or a device is shown as a file"""
    def kind(self, e, at):
        kind = super().kind(e, at)
        return kind if kind == 4 else 5


# ---- what a listing says of an object. meta, mode, owned and stamp are those of the listing (proofs.py)
class PermissionsByThree(Right):
    """the permissions are taken for those of POSIX: three bits for each, not five"""
    def mode(self, permissions, flags):
        return permissions & 0o777


class DeleteIsWrite(Right):
    """the bits for deleting and for changing attributes are shown as the right to write"""
    def mode(self, permissions, flags):
        return super().mode(permissions, flags) | sum(2 << 3 * k for k in range(3) if permissions >> 5 * k & 24)


class SpecialBitsLost(Right):
    """the set-id and sticky flags of an entry are left out"""
    def mode(self, permissions, flags):
        return super().mode(permissions, 0)


class SignedOwner(Right):
    """an owner is kept in a signed 32-bit number"""
    def owned(self, uid, gid):
        return {k: v - (1 << 32) if v >> 31 else v for k, v in super().owned(uid, gid).items()}


class OwnerOfAlternate(Right):
    """owner, group and permissions are taken from the Alternate Permissions attribute (ECMA-167 4/14.10.4)"""
    def meta(self, e):
        out = super().meta(e)
        for a in self.attributes(e):
            if a[0] == 3 and len(a) == 3:
                uid, gid, bits = struct.unpack_from("<HHH", a[2], 12)
                out.update(owner=self.owned(uid, gid), mode=out["mode"] & ~0o777 | self.mode(bits, 0))
        return out


class AttributeTimeAsModification(Right):
    """the time of the last change of attributes is shown as that of the last modification, and the reverse"""
    def meta(self, e):
        out = super().meta(e)
        return {**out, "mtime": out["ctime"], "ctime": out["mtime"]}


class ZoneIgnored(Right):
    """a time is shown as it is stored, whatever its zone"""
    def stamp(self, raw):
        return super().stamp(struct.pack("<H", struct.unpack_from("<H", raw)[0] & 0xF000) + raw[2:])


class NoZoneAsOffset(Right):
    """-2047, which says that a time has no zone, is taken for an offset in minutes"""
    def stamp(self, raw):
        bits = struct.unpack_from("<H", raw)[0]
        return super().stamp(struct.pack("<H", bits + 1) + raw[2:] if bits & 0xFFF == 0x801 else raw)


class CentisecondsOnly(Right):
    """of the parts of a second only the hundredths are taken"""
    def stamp(self, raw):
        return super().stamp(raw[:10] + bytes(2))


class OneLink(Right):
    """every object is shown with one link"""
    def link_count(self, stored):
        return 1


class DeviceNumbersLost(Right):
    """a device node is shown with the numbers 0, 0"""
    def device(self, e):
        return bytes(8)


class FirstAttribute(Right):
    """only the first attribute is looked at"""
    def attributes(self, e):
        got = super().attributes(e)
        return got[:1] if isinstance(got, list) else got


class KnownAttributesOnly(Right):
    """the attributes end at the first one of an unknown type"""
    def attributes(self, e):
        got = super().attributes(e)
        end = next((k for k, a in enumerate(got) if a[0] not in (1, 3, 5, 6, 12, 2048, 65536)), len(got)) if isinstance(got, list) else 0
        return got[:end] if isinstance(got, list) else got


class DirectoriesAsFiles(Right):
    """a directory below the root is shown as a file"""
    KINDS = (4,)

    def kind(self, e, at):
        kind = super().kind(e, at)
        return 5 if kind in self.KINDS and at != tuple(get(self.fsd["data"], "fsd", "root")[1:3]) else kind


class SpecialAsFiles(DirectoriesAsFiles):
    """devices, pipes and sockets are shown as files"""
    KINDS = (6, 7, 9, 10)


class LinksAsFiles(DirectoriesAsFiles):
    """a symbolic link is shown as a file with its components as the content"""
    KINDS = (12,)


# ---- names
class NamesCutAt250(Right):
    """a name has room for 250 bytes of UTF-8 and is cut with a checksum behind it"""
    def shown(self, x):
        return tu.file_name(x["name"], 250)[0]


class VolumeNameHalf(Right):
    """the length of a name of the volume in two-byte characters is taken for their number"""
    def text(self, record, field):
        text, n = super().text(record, field)
        return (text[:(n - 1) // 4], n) if text and get(self.records[record]["data"], record, field)[0] == 16 else (text, n)


class VolumeNameShort(Right):
    """a name of the volume is cut at 30 characters, the room that the volume identifier has"""
    def text(self, record, field):
        text, n = super().text(record, field)
        return text and text[:30], n


class SurrogateHalfFails(Right):
    """half of a surrogate pair in a name fails the folder"""
    def shown(self, x):
        if x["name"][:1] == b"\x10":
            try:
                x["name"][1:].decode("utf-16-be")
            except UnicodeDecodeError:
                raise Unreadable("half a surrogate pair") from None
        return super().shown(x)


class SurrogatesApart(Right):
    """a surrogate pair is read as two characters"""
    def shown(self, x):
        raw = x["name"]
        if raw[:1] != b"\x10" or not any(0xD8 <= b < 0xE0 for b in raw[1::2]):
            return super().shown(x)
        return b"".join(chr(raw[k] << 8 | raw[k + 1]).encode("utf-8", "surrogatepass") for k in range(1, len(raw) - 1, 2))


class NamesAsUtf8(Right):
    """the bytes of a name with one-byte characters are taken for UTF-8"""
    def shown(self, x):
        return x["name"][1:].decode("utf-8", "replace").encode() if x["name"][:1] == b"\x08" else super().shown(x)


class NamesWithoutCase(Right):
    """names are looked up without their case: two that differ in it lead to one object"""
    def listed(self, fids):
        first, out = {}, {}
        for (name, hidden), icb in super().listed(fids).items():
            out[name, hidden] = first.setdefault((name or b"").decode("utf-8", "replace").casefold(), icb)
        return out


class ParentShown(Right):
    """the entry of the parent is listed as a name"""
    LISTS = 4

    def shown(self, x):
        return b"?parent" if x["chars"] & 8 else super().shown(x)


class PaddingForgotten(Right):
    """the next entry of a folder is looked for right behind the name, without the padding: there is none"""
    def fids(self, e):
        out = super().fids(e)
        if any(x["pad"] for x in out[:-1]):
            raise Unreadable("no entry behind the name")
        return out


class DeletedNamesDecoded(Right):
    """the name of a deleted entry is decoded before the deleted bit is looked at, and fails the folder"""
    def listed(self, fids):
        if any(x["chars"] & 4 and tu.file_name(x["name"])[0] is None for x in fids):
            raise Unreadable("a deleted name")
        return super().listed(fids)


class EmbeddedNamesAtDiskBlock(Right):
    """the location in the tag of a name that is held in the entry is compared with the block of the disk, not of the partition"""
    def fids(self, e):
        out = super().fids(e)
        if e["form"] == 3 and any(x["location"] != e["physical"] for x in out):
            raise Unreadable("the location of a name")
        return out


class CrcCoversName(Right):
    """a folder is refused when the CRC of a name does not cover all of it: what the driver does"""


class LastOfEqualNumbers(Right):
    """of two descriptors with one sequence number the later one counts: what the driver does"""


# ---- symbolic links
class RootJoined(Right):
    """a root in the middle of a link is joined to what stands in front of it"""
    DROPPED, JOIN = (), True

    def target(self, data):
        at, out = 0, []
        while at + 4 <= len(data):
            n = data[at + 1]
            if data[at] not in self.DROPPED:
                out.append(b"" if data[at] in (1, 2) else self.component(data[at], data[at + 4:at + 4 + n], 0))
            at += 4 + (0 if data[at] in self.NAMELESS else n)
        return b"/".join(out) or b"/"


class RootDropped(RootJoined):
    """the root of a link is left out: the target is a relative one"""
    DROPPED = (1, 2)


class DotsDropped(RootJoined):
    """the components `.` and `..` of a link are left out"""
    DROPPED = (3, 4)


class ComponentHeaderShown(Right):
    """the bytes of a link are shown as they are, with the head of each component"""
    def target(self, data):
        return bytes(data)


class ComponentsOneByte(Right):
    """the name in a component is read as one of one-byte characters"""
    def component(self, kind, name, version):
        return super().component(kind, b"\x08" + name[1:] if name[:1] == b"\x10" else name, version)


class ComponentLengthSigned(Right):
    """the length of a component is kept in a signed byte"""
    def component(self, kind, name, version):
        if len(name) > 127:
            raise Unreadable("a length below zero")
        return super().component(kind, name, version)


class FinalSlashTrimmed(Right):
    """a slash at the end of a target is cut off, also the only one"""
    def target(self, data):
        return super().target(data).rstrip(b"/")


class LinkShortOfBlock(Right):
    """the last component of a link that ends with the block is not read"""
    def link(self, e):
        out = super().link(e)
        return out.rpartition(b"/")[0] if e["size"] >= self.bs - 8 else out


# ---- where data lies
class ShortAsLong(Right):
    """the descriptors of 8 bytes are taken for those of 16"""
    FORMS = {0: 1}

    def extents(self, e):
        e["form"] = self.FORMS.get(e["form"], e["form"])
        super().extents(e)


class LongAsShort(ShortAsLong):
    """the descriptors of 16 bytes are taken for those of 8"""
    FORMS = {1: 0}


class InlineAsShort(ShortAsLong):
    """the data in an entry is taken for descriptors of 8 bytes"""
    FORMS = {3: 0}


class LengthsIn29Bits(Right):
    """one bit too many is taken off the length of an extent"""
    def runs(self, e):
        return [(t, ln & 0x1FFFFFFF, *x) for t, ln, *x in super().runs(e)]


class ExtentsSorted(Right):
    """the extents of a file are read in the order of their blocks"""
    def runs(self, e):
        return sorted(super().runs(e), key=lambda x: x[2])


class ExtendedAsPlain(Right):
    """an Extended File Entry is read at the offsets of a File Entry"""
    def icb(self, block, part, hidden=False):
        e = super().icb(block, part, hidden)
        if e["name"] == "efe" and not e["refused"]:
            d = e["data"]
            e["ea"], e["ads_at"], e["ad_length"] = b"", 176 + get(d, "fe", "ea_length"), get(d, "fe", "ad_length")
            if e["ads_at"] + e["ad_length"] > self.bs:
                raise Unreadable("lengths behind the block")
            self.extents(e)
        return e


class RootFromNext(Right):
    """the address of the root is taken from the field of the next file set"""
    def read_fsd(self):
        super().read_fsd()
        if self.fsd:
            d = self.fsd["data"]
            self.fsd["data"] = d[:400] + d[448:464] + d[416:]


class VatFromDisk(Right):
    """the entries of the virtual allocation table are counted from the start of the disk"""
    def read_vat(self, m):
        super().read_vat(m)
        start = self.maps[m["base"]]["start"]
        m["vat"]["entries"] = [x - start if x >= start else 0xFFFFFFFF for x in m["vat"]["entries"]]


class PartitionInSectors(Right):
    """the length of the partition is taken in units of 512 bytes"""
    def read_maps(self):
        super().read_maps()
        for m in self.maps:
            if m.get("blocks") and self.bs > 512:
                m["blocks"] = m["blocks"] * 512 // self.bs


MADE = [type(n, (StrictVolume,), {"__doc__": doc, "TEST": lambda self, t=t: t(self)}) for n, (doc, t) in STRICT.items()] + \
       [type(n, (StrictEntry,), {"__doc__": doc, "CHECK": lambda self, e, t=t: t(self, e)}) for n, (doc, t) in ENTRY.items()]
