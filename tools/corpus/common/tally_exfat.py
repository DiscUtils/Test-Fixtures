"""exFAT's part of the image tally (tally.py): the volume's structures from the bytes of the disk, as facts.

It reads the raw disk with the catalog's own parser (.claude/skills/corpus-exfat/scripts/exfatread.py: the specification's structures), with nothing
from the build log, an exFAT tool or a mount. The same parser holds every rule of the catalog as a check; the broken ones are the fact
exfat:check.broken, so the tally rule of a case for a broken form is `exfat:check.broken~<case>`.

Facts are a volume dict and one dict per entry set, the root as `/`. VOCABULARY lists every name; catalog/exfat/facts.md is generated from it.
A path is made of the names the sets store (a / within a name is U+2215); of two with one path in a folder the second has `~<entry>` behind it. A
set whose name cannot be told is `<folder>/?<entry>`. Python 3.10+, standard library only. Not run by itself."""
import functools
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / ".claude" / "skills" / "corpus-exfat" / "scripts"))
from exfatread import BAD, EOC, RECOMMENDED, Vol, text  # noqa: E402

CATALOG = "exfat"
STRUCTS = ("boot", "backup", "region", "layout", "fat", "bitmap", "upcase", "label", "guid", "root", "check", "vol")
VOLUME_PREFIXES = tuple(f"exfat:{x}." for x in STRUCTS)
WRONG_CHECKSUMS = ("exfat:region.main_sum_wrong", "exfat:region.backup_sum_wrong", "exfat:upcase.sum_wrong", "exfat:guid.sum_wrong", "exfat:set.sum_wrong")
MOST_OBJECTS = 30000
ATTRS = {0: "ro", 1: "hidden", 2: "sys", 3: "bit3", 4: "dir", 5: "arch"}

VOCABULARY = [("exfat:" + n, scope, src, meaning) for scope, names in (
    ("volume", [
        ("boot.region", "computed", "main or backup: the region whose geometry a right reader takes"),
        ("boot.", "read", "a field of that boot sector: partition_offset, volume_length, fat_offset, fat_length, heap_offset, clusters, root, serial, revision, flags, "
         "sector_shift, cluster_shift, fats, drive, percent, signature"),
        ("boot.active_fat", "read", "bit 0 of the flags"), ("boot.dirty", "read", "bit 1"), ("boot.media_failure", "read", "bit 2"), ("boot.clear_to_zero", "read", "bit 3"),
        ("boot.flags_other", "read", "bits 4 to 15, when one is set"), ("boot.mbr", "computed", "the boot code has a partition entry of type 07 at byte 446"),
        ("boot.percent_right", "computed", "the percentage in use is that of the bitmap"), ("boot.reserved", "read", "bytes 113 to 119, hex, when not 0"),
        ("backup.flags", "read", "VolumeFlags of the backup boot sector"), ("backup.percent", "read", "PercentInUse of the backup boot sector"),
        ("backup.state_differs", "computed", "one of these two is not that of the main boot sector"),
        ("region.main_sum_wrong", "computed", "the main boot region does not match its checksum sector"), ("region.backup_sum_wrong", "computed", "the backup boot region does not match its own"),
        ("region.main_forbidden", "computed", "the fields of the main boot sector with a forbidden value"), ("region.backup_forbidden", "computed", "the same of the backup"),
        ("region.oem", "computed", "the OEM parameters that are not zero, by number"), ("region.oem_flash", "computed", "the first is the Flash Parameters structure"),
        ("layout.sector_bytes", "computed", "bytes of a sector"), ("layout.cluster_bytes", "computed", "bytes of a cluster"), ("layout.bytes", "computed", "bytes of the volume"),
        ("layout.disk_tail", "computed", "sectors of the disk behind the volume, negative: missing ones"), ("layout.fat_gap", "computed", "sectors between the backup boot region and the FAT"),
        ("layout.heap_gap", "computed", "sectors between the FATs and the cluster heap"), ("layout.heap_unaligned", "computed", "the heap does not begin at a multiple of the cluster size"),
        ("layout.excess", "computed", "sectors behind the last cluster"), ("layout.fat_spare", "computed", "FAT entries behind those of the clusters"),
        ("layout.fat_spare_sectors", "computed", "whole FAT sectors behind the last entry"),
        ("fat.entry0", "read", "FatEntry[0]"), ("fat.entry1", "read", "FatEntry[1]"), ("fat.media", "read", "the low byte of FatEntry[0]"), ("fat.bad", "computed", "entries that hold FFFFFFF7h"),
        ("fat.bad_marked", "computed", "of these, bits set in the bitmap"), ("fat.bad_held", "computed", "of these, in an allocation"), ("fat.stale", "computed", "free clusters whose entry is not 0"), ("fat.copies_differ", "computed", "the first entries that differ in the second FAT"),
        ("fat.used_zero", "computed", "used clusters whose entry is 0"),
        ("bitmap.", "read", "a field of the entry of the active bitmap: slot, flags, first, size"), ("bitmap.count", "computed", "bitmap entries in use"),
        ("bitmap.need", "computed", "bytes that the cluster count needs"), ("bitmap.over", "computed", "bytes of the length behind these"), ("bitmap.over_set", "computed", "one of these bytes is not 0"),
        ("bitmap.tail_set", "computed", "bits of the last needed byte behind the last cluster that are set"), ("bitmap.reserved", "read", "the reserved bytes are not all 0"),
        ("bitmap.clusters", "computed", "clusters of its chain"), ("bitmap.runs", "computed", "runs of clusters in a row"), ("bitmap.chain", "computed", "how its chain ends"),
        ("bitmap.used", "computed", "clusters marked"), ("bitmap.free", "computed", "clusters not marked"), ("bitmap.full", "computed", "no cluster is free"),
        ("bitmap.last_used", "computed", "the last cluster is marked"), ("bitmap.stale_copy", "computed", "the bitmap that is not active differs"),
        ("upcase.", "read", "a field of the first entry: slot, first, size, sum"), ("upcase.count", "computed", "up-case entries in use"), ("upcase.sum_wrong", "computed", "the stored checksum is not that of the table's bytes"),
        ("upcase.recommended", "computed", "the recommended table, byte for byte"), ("upcase.compressed", "computed", "it holds a run"), ("upcase.runs", "computed", "runs of clusters in a row"),
        ("upcase.clusters", "computed", "clusters of its chain"), ("upcase.empty_run", "computed", "a run of no characters"), ("upcase.first_run", "computed", "it begins with a run"),
        ("upcase.split_run", "computed", "a run's marker is the last word of a sector"), ("upcase.long", "computed", "bytes behind the word that completes the table"),
        ("upcase.last_literal", "computed", "the last word is FFFFh and maps FFFFh"), ("upcase.reserved", "read", "a reserved byte of the entry is not 0"),
        ("upcase.default_used", "computed", "why a reader takes the recommended table instead"), ("upcase.differs", "computed", "characters that it maps otherwise than the recommended table, at most 8, hex"),
        ("label.count", "computed", "label entries in use"), ("label.slot", "computed", "the first one's place in the root"), ("label.chars", "read", "its CharacterCount"), ("label.text", "read", "its first CharacterCount characters"),
        ("label.units", "read", "the same as hex words"), ("label.behind", "computed", "a character behind them is not 0"), ("label.reserved", "read", "its reserved bytes are not all 0"),
        ("label.deleted", "computed", "label entries not in use (03h)"), ("label.deleted_named", "computed", "one of these keeps a name"), ("label.deleted_before", "computed", "one lies ahead of the live one"), ("label.nonascii", "computed", "a character above 127"), ("label.pair", "computed", "a surrogate pair"),
        ("label.lone", "computed", "half a surrogate pair"), ("label.first_space", "computed", "a space in front"), ("label.last_space", "computed", "a space at the end"),
        ("guid.count", "computed", "GUID entries in use"), ("guid.slot", "computed", "the first one's place"), ("guid.text", "read", "its GUID"), ("guid.flags", "read", "its GeneralPrimaryFlags"), ("guid.reserved", "read", "its reserved bytes are not all 0"),
        ("guid.sum_wrong", "computed", "its SetChecksum is wrong"), ("guid.deleted_named", "computed", "a GUID entry not in use (20h) that keeps its GUID"),
        ("root.first", "read", "its first cluster"), ("root.clusters", "computed", "its clusters"), ("root.runs", "computed", "runs of clusters in a row"), ("root.order", "computed", "the kinds of its system entries in use, in order"),
        ("root.system_behind_file", "computed", "the kinds of system entries that lie behind an entry set"), ("root.system_late", "computed", "the kinds that lie in a later cluster"),
        ("root.unknown_benign", "computed", "unknown benign primary entries (A1h to BFh)"), ("root.unknown_before", "computed", "one lies ahead of the bitmap entry"),
        ("check.broken", "computed", "the cases whose forbidden form the volume holds"), ("check.where", "computed", "each with its path and what is there, at most 60"),
        ("vol.objects", "computed", "entry sets found"), ("vol.dirs", "computed", "directories below the root"), ("vol.depth", "computed", "how deep they go"), ("vol.refused", "computed", "why a right reader does not open the volume"),
        ("vol.not_shown", "computed", "objects left out of this tally, being too many"),
    ]),
    ("object", [
        ("entry.type", "computed", "file or dir"), ("entry.slot", "computed", "its place in the folder"), ("entry.attr", "read", "FileAttributes"), ("entry.attr.", "read", "an attribute bit that is set: " + ", ".join(ATTRS.values())),
        ("entry.attr_reserved", "read", "bit 3 or a bit above 5 is set"), ("entry.reserved", "read", "a reserved byte of the File entry is not 0"),
        ("set.secondaries", "read", "SecondaryCount"), ("set.sum_wrong", "computed", "the SetChecksum is wrong"), ("set.fault", "computed", "why the set is no file: a word, or critical for an unknown critical secondary"),
        ("set.extra", "computed", "the types of the entries behind the name, hex, each once"), ("set.vendor_extension", "computed", "Vendor Extension entries"), ("set.vendor_allocation", "computed", "Vendor Allocation entries"),
        ("set.unknown_benign", "computed", "unknown benign secondary entries"), ("set.unknown_critical", "computed", "unknown critical secondary entries"),
        ("set.sectors", "computed", "sectors it lies in"), ("set.clusters", "computed", "clusters it lies in"), ("set.over_gap", "computed", "two clusters of it are not adjacent"), ("set.deleted_before", "computed", "deleted entries right before it"),
        ("stream.flags", "read", "GeneralSecondaryFlags"), ("stream.nofat", "read", "NoFatChain"), ("stream.flags_reserved", "read", "a bit above 1 is set"), ("stream.reserved", "read", "a reserved byte is not 0"),
        ("stream.name_length", "read", "NameLength"), ("stream.hash", "read", "NameHash"), ("stream.first", "read", "FirstCluster"), ("stream.size", "read", "DataLength"), ("stream.valid", "read", "ValidDataLength"),
        ("stream.valid_short", "computed", "ValidDataLength is below DataLength and not 0"), ("stream.valid_none", "computed", "ValidDataLength is 0 and DataLength is not"), ("stream.valid_in_sector", "computed", "it ends within a sector"), ("stream.over_4g", "computed", "DataLength is above 4 GiB"),
        ("stream.stale", "computed", "a byte between ValidDataLength and the end of the allocation is not 0, in the first 64 KiB"),
        ("name.entries", "computed", "File Name entries"), ("name.flags", "read", "the flags byte of one is not 0"), ("name.units", "read", "the name as hex words, when a text would say less"), ("name.nonascii", "computed", "a character above 127"), ("name.wide", "computed", "a character above 07FFh"), ("name.pair", "computed", "a surrogate pair"),
        ("name.pair_split", "computed", "a pair over two entries"), ("name.lone", "computed", "half a surrogate pair"), ("name.del", "computed", "the character 007Fh"), ("name.first_space", "computed", "a space in front"),
        ("name.last_space", "computed", "a space at the end"), ("name.last_dots", "computed", "dots at the end"), ("name.full", "computed", "it fills its last entry"), ("name.behind", "computed", "a unit behind the name is not 0"),
        ("name.hash_twin", "computed", "another set of the folder has the same hash and length, and another name"), ("name.prefix_twin", "computed", "another name of the folder begins with this one"), ("name.dot_twin", "computed", "another name is this one without its dots"),
        ("name.case_twin", "computed", "another name differs in case only, by the host's rules"), ("name.form_twin", "computed", "another name is the same after Unicode normalisation"), ("name.lower", "computed", "the volume's table changes it"), ("name.cased_wide", "computed", "a character above 127 that the table changes, or makes of another one"),
        ("time.", "read", "a stored field: created, modified, accessed (the timestamps), created_cs, modified_cs (the 10 ms increments), created_zone, modified_zone, accessed_zone (the offset bytes)"),
        ("time.zones_differ", "computed", "the three offsets are valid and all different"), ("time.no_zone", "computed", "no offset is valid"), ("time.utc", "computed", "all three offsets are 80h"), ("time.after_2038", "computed", "the modification time is one that a signed 32-bit count of seconds cannot hold"), ("time.year", "read", "the modification year"),
        ("time.far_zone", "computed", "an offset beyond 14 hours, or -00:15"), ("time.edge", "computed", "low or high: the first or last time of the range"), ("time.odd", "computed", "the modification increment is 100 or more"),
        ("alloc.how", "computed", "how the allocation ends: none, run, end, mark, bad, value, loop, past, first"), ("alloc.clusters", "computed", "its clusters"), ("alloc.runs", "computed", "runs of clusters in a row"), ("alloc.backward", "computed", "a link to a lower cluster"),
        ("alloc.extra", "computed", "clusters behind those of the size"), ("alloc.fat", "computed", "a NoFatChain run's FAT entries: zero, stale or mixed"), ("alloc.last_cluster", "computed", "it holds the last cluster of the heap"),
        ("alloc.high", "computed", "a cluster number above 0FFFFFFFh"), ("alloc.above_2g", "computed", "a cluster number above 7FFFFFFFh"), ("alloc.over_4g", "computed", "it lies past byte 2^32 of the disk"), ("alloc.over_sectors", "computed", "it lies past sector 2^32"), ("alloc.fat_sectors", "computed", "FAT sectors that its links lie in"), ("alloc.partial", "computed", "the size is no whole number of clusters"),
        ("dir.entries", "computed", "entries before the end marker"), ("dir.sets", "computed", "entry sets"), ("dir.full", "computed", "no end marker"), ("dir.clusters", "computed", "clusters"), ("dir.runs", "computed", "runs of clusters in a row"), ("dir.empty", "computed", "no entry in use"), ("dir.none", "computed", "nothing is allocated"),
        ("dir.level", "computed", "folders above it"), ("dir.unknown_benign", "computed", "unknown benign primary entries"), ("dir.path_chars", "computed", "characters of its path"),
    ])) for n, src, meaning in names]


def is_lone(u):
    return any(0xD800 <= x < 0xDC00 and not (k + 1 < len(u) and 0xDC00 <= u[k + 1] < 0xE000) or 0xDC00 <= x < 0xE000 and not (k and 0xD800 <= u[k - 1] < 0xDC00) for k, x in enumerate(u))


def pairs(u):
    return [k for k in range(len(u) - 1) if 0xD800 <= u[k] < 0xDC00 and 0xDC00 <= u[k + 1] < 0xE000]


def hexes(u):
    return " ".join(f"{x:04x}" for x in u)


def shown(u):
    return text(u).encode("utf-8", "replace").decode("utf-8")


class Walk:
    def __init__(self, disk):
        self.v, self.vol, self.objects = Vol(str(disk)), {}, []

    def put(self, to, name, x):
        """A fact, left out when it does not hold; a number stays, a 0 too."""
        if x is None or x is False or isinstance(x, (str, list, dict)) and not x:
            return
        to["exfat:" + name] = x

    def all(self):
        v = self.v
        P = lambda n, x: self.put(self.vol, n, x)  # noqa: E731
        self.boot(P)
        broken = v.check()
        # a FatOffset + FatLength * NumberOfFats that passes 32 bits is the case of the wrap (EXFAT-GRD-BOOT-033), not that of a short FAT
        m = v.main
        if m.fat_offset + m.fat_length * m.fats >= 1 << 32:
            broken = [("EXFAT-GRD-BOOT-033", p, w) if r == "EXFAT-GRD-BOOT-024" and "heap" in w else (r, p, w) for r, p, w in broken]
        # an image shorter than VolumeLength: a cut-off image (EXFAT-DMG-BOOT-034); the parser pads a short read with zeros
        if v.boot.length and v.bytes < v.boot.length * v.ss:
            broken.append(("EXFAT-DMG-BOOT-034", "/", f"the image ends at byte {v.bytes}, VolumeLength {v.boot.length} sectors of {v.ss}"))
        P("check.broken", sorted({r for r, _, _ in broken}))
        P("check.where", [" ".join(str(y) for y in x if y != "") for x in broken[:60]])
        P("vol.refused", v.refusal)
        root = {"path": "/", "exfat:entry.type": "dir"}
        self.objects.append(root)
        if v.folders:
            self.system(P)
            self.folder(root, v.root)
            depth = dirs = 0
            for f in v.folders.values():
                self.twins(f)
                for s in f.sets:
                    if len(self.objects) >= MOST_OBJECTS:
                        self.vol["exfat:vol.not_shown"] = self.vol.get("exfat:vol.not_shown", 0) + 1
                        continue
                    self.entry(f, s)
                if f.path != "/":
                    dirs, depth = dirs + 1, max(depth, f.path.count("/"))
            P("vol.dirs", dirs)
            P("vol.depth", depth)
            P("vol.objects", sum(len(f.sets) for f in v.folders.values()))
        return {"volume": self.vol, "objects": self.objects, "errors": []}

    def boot(self, P):
        v, b, m, k = self.v, self.v.boot, self.v.main, self.v.backup
        P("boot.region", "main" if b is m else "backup")
        for n, x in (("partition_offset", b.partition), ("volume_length", b.length), ("fat_offset", b.fat_offset), ("fat_length", b.fat_length), ("heap_offset", b.heap),
                     ("clusters", b.count), ("root", b.root), ("serial", b.serial), ("revision", b.revision), ("flags", b.flags), ("sector_shift", b.bss), ("cluster_shift", b.spcs),
                     ("fats", b.fats), ("drive", b.drive), ("percent", b.percent), ("signature", b.signature)):
            P("boot." + n, x)
        for i, n in enumerate(("active_fat", "dirty", "media_failure", "clear_to_zero")):
            P("boot." + n, bool(b.flags >> i & 1))
        P("boot.flags_other", b.flags & 0xFFF0 or None)
        P("boot.mbr", b.code[330] == 0x07)
        P("boot.reserved", b.reserved.hex() if any(b.reserved) else None)
        P("backup.flags", k.flags)
        P("backup.percent", k.percent)
        P("backup.state_differs", (k.flags, k.percent) != (m.flags, m.percent))
        P("region.main_sum_wrong", not m.sum_ok)
        P("region.backup_sum_wrong", not k.sum_ok)
        P("region.main_forbidden", sorted({r for r, _ in m.forbidden}))
        P("region.backup_forbidden", sorted({r for r, _ in k.forbidden}))
        P("region.oem", b.oem)
        P("region.oem_flash", b.raw[9 * b.ss:9 * b.ss + 16].hex() == "467e0c0a9933214090c8fa6d389c4ba2")
        if not v.usable:
            return
        end = b.fat_offset + b.fat_length * b.fats
        P("layout.sector_bytes", v.ss)
        P("layout.cluster_bytes", v.cluster)
        P("layout.bytes", b.length * v.ss)
        P("layout.disk_tail", v.bytes // v.ss - b.length)
        P("layout.fat_gap", b.fat_offset - 24)
        P("layout.heap_gap", b.heap - end)
        P("layout.heap_unaligned", bool(b.heap % (1 << b.spcs)))
        P("layout.excess", b.length - b.heap - (b.count << b.spcs))
        need = -(-(b.count + 2) * 4 // v.ss)
        P("layout.fat_spare", b.fat_length * v.ss // 4 - b.count - 2)
        P("layout.fat_spare_sectors", b.fat_length - need)

    def scan_fat(self, P):
        """Entries of the clusters that say something: where the FAT holds data, and of a FAT of up to 64 MiB of data only."""
        v, n = self.v, self.v.boot.count
        base, parts = v.fat_place(0), []
        parts = list(v.data(base, (n + 2) * 4))
        if sum(k for _, k in parts) > 64 << 20:
            return
        bad, marked, stale, linked = 0, 0, 0, 0
        where = []
        for off, k in parts:
            off, k = off - off % 4, k + off % 4
            if not any(v.at(off, 64)) and not any(v.at(off, k)):
                continue
            a = (off - base) // 4
            w = struct.unpack(f"<{k // 4}I", v.at(off, k // 4 * 4))
            lo = max(a, 2)
            bits = v.bit_bytes((lo - 2) // 8, (a + len(w) - 2) // 8 - (lo - 2) // 8 + 1) if a + len(w) > 2 else b""
            for i, x in enumerate(w):
                c = a + i
                if not x or c < 2 or c > n + 1:
                    continue
                used = bits[(c - 2) // 8 - (lo - 2) // 8] >> (c - 2) % 8 & 1
                linked += used
                if x == BAD:
                    bad += 1
                    where.append(c)
                    marked += used
                elif not used:
                    stale += 1
        P("fat.bad", bad)
        P("fat.bad_marked", marked)
        P("fat.bad_held", sum(1 for c in where if any(a <= c < a + n for a, n, _ in v.owners())) or None)
        P("fat.stale", stale)
        P("fat.used_zero", self.used - linked)

    def system(self, P):
        v, b, root = self.v, self.v.boot, self.v.root
        P("fat.entry0", v.fat(0))
        P("fat.entry1", v.fat(1))
        P("fat.media", v.fat(0) & 0xFF)
        per = v.cluster // 32
        if v.bitmap:
            k, e = v.bitmap
            for n, x in (("slot", k), ("flags", e[1]), ("first", v.bit_first), ("size", v.bit_size), ("count", len(v.bitmaps)), ("need", v.bit_need), ("over", max(0, v.bit_size - v.bit_need)),
                         ("reserved", any(e[2:20])), ("clusters", sum(n for _, n in v.bit_runs)), ("runs", len(v.bit_runs)), ("chain", v.bit_how)):
                P("bitmap." + n, x)
            if v.bit_runs:
                self.used = v.used()
                P("bitmap.used", self.used)
                P("bitmap.free", b.count - self.used)
                P("bitmap.full", self.used == b.count)
                P("bitmap.last_used", v.marked(b.count + 1, 1) is None)
                last = v.bit_bytes(v.bit_need - 1, 1)[0]
                P("bitmap.tail_set", (last >> b.count % 8).bit_count() if b.count % 8 else None)
                P("bitmap.over_set", any(v.bit_bytes(v.bit_need, min(1 << 16, max(0, v.bit_size - v.bit_need)))))
                P("boot.percent_right", b.percent == self.used * 100 // b.count)
                self.scan_fat(P)
            other = [e for _, e in v.bitmaps if e is not v.bitmap[1]]
            if other:
                first = struct.unpack_from("<I", other[0], 20)[0]
                P("bitmap.stale_copy", v.inside(first) and v.at(v.place(first), min(v.cluster, v.bit_need)) != v.bit_bytes(0, min(v.cluster, v.bit_need)))
        if b.fats == 2:
            n = min(b.count + 2, 4096)
            x, y = (struct.unpack(f"<{n}I", v.at(v.fat_place(0, f), 4 * n)) for f in (0, 1))
            P("fat.copies_differ", [i for i in range(n) if x[i] != y[i]][:16])
        self.upcase(P)
        self.names(P)
        order, behind, late, unknown, before, seen = [], [], [], 0, False, False
        for k in root.live():
            t = root.entries[k][0]
            kind = {0x81: "bitmap", 0x82: "upcase", 0x83: "label", 0xA0: "guid"}.get(t)
            if t == 0x85 or t == 0x05:
                seen = True
            if kind:
                order.append(kind)
                if seen:
                    behind.append(kind)
                if k >= per:
                    late.append(kind)
            elif t & 0xE0 == 0xA0:
                unknown += 1
                before = before or "bitmap" not in order
        P("root.first", b.root)
        P("root.clusters", sum(n for _, n in root.runs))
        P("root.runs", len(root.runs))
        P("root.order", order)
        P("root.system_behind_file", behind)
        P("root.system_late", late)
        P("root.unknown_benign", unknown)
        P("root.unknown_before", before)

    def upcase(self, P):
        v = self.v
        P("upcase.count", len(v.upcases))
        P("upcase.default_used", v.why_default)
        if not v.upcase:
            return
        k, e = v.upcase
        for n, x in (("slot", k), ("first", v.table_first), ("size", v.table_size), ("sum", v.table_sum), ("reserved", any(e[1:4] + e[8:20])),
                     ("clusters", sum(n for _, n in v.table_runs)), ("runs", len(v.table_runs))):
            P("upcase." + n, x)
        P("upcase.sum_wrong", not getattr(v, "table_right", False))
        t = v.table
        if not t:
            return
        P("upcase.recommended", getattr(v, "table_right", False) and v.table_sum == RECOMMENDED and v.table_size == 5836)
        w, i, k, runs = struct.unpack(f"<{len(t) // 2}H", t[:len(t) // 2 * 2]), 0, 0, []
        while k < len(w) and i < 65536:
            if w[k] == 0xFFFF and i < 0xFFFF and k + 1 < len(w):
                runs.append((k, w[k + 1]))
                i, k = i + w[k + 1], k + 2
            else:
                i, k = i + 1, k + 1
        P("upcase.compressed", bool(runs))
        P("upcase.empty_run", any(not n for _, n in runs))
        P("upcase.first_run", bool(runs) and runs[0][0] == 0)
        P("upcase.split_run", any(k * 2 % v.ss == v.ss - 2 for k, _ in runs))
        P("upcase.long", len(t) - 2 * k or None)
        P("upcase.last_literal", len(t) == 131072 and w[-1] == 0xFFFF)
        P("upcase.differs", [f"{c:04x}" for c in range(65536) if v.up[c] != v.default[c]][:8])

    def names(self, P):
        v, root = self.v, self.v.root
        P("label.count", len(v.labels))
        dead = [k for k in root.live() if root.entries[k][0] == 0x03]
        P("label.deleted", len(dead))
        P("label.deleted_named", any(any(root.entries[k][2:24]) for k in dead))
        P("label.deleted_before", bool(dead and v.labels and dead[0] < v.labels[0][0]))
        if v.labels:
            k, e = v.labels[0]
            field = list(struct.unpack("<15H", e[2:32]))
            u = field[:e[1]]
            P("label.slot", k)
            P("label.chars", e[1])
            P("label.text", shown(u))
            P("label.units", hexes(u))
            P("label.behind", any(field[e[1]:11]))
            P("label.reserved", any(e[24:32]))
            P("label.nonascii", any(x > 127 for x in u))
            P("label.pair", bool(pairs(u)))
            P("label.lone", is_lone(u))
            P("label.first_space", u[:1] == [32])
            P("label.last_space", u[-1:] == [32])
        P("guid.count", len(v.guids))
        P("guid.deleted_named", any(root.entries[k][0] == 0x20 and any(root.entries[k][6:22]) for k in root.live()))
        if v.guids:
            from exfatread import sum16
            k, e = v.guids[0]
            a, b, c = struct.unpack("<IHH", e[6:14])
            P("guid.slot", k)
            P("guid.text", f"{a:08x}-{b:04x}-{c:04x}-{e[14:16].hex()}-{e[16:22].hex()}")
            P("guid.flags", struct.unpack_from("<H", e, 4)[0])
            P("guid.reserved", any(e[22:32]))
            P("guid.sum_wrong", sum16(b"".join(root.entries[k:k + 1 + e[1]])) != struct.unpack_from("<H", e, 2)[0])

    def folder(self, o, f):
        P = lambda n, x: self.put(o, n, x)  # noqa: E731
        P("dir.entries", len(f.live()))
        P("dir.sets", len(f.sets))
        P("dir.full", f.end is None)
        P("dir.clusters", sum(n for _, n in f.runs))
        P("dir.runs", len(f.runs))
        P("dir.empty", not any(f.entries[k][0] & 0x80 for k in f.live()))
        P("dir.level", 0 if f.path == "/" else f.path.count("/"))
        P("dir.path_chars", len(f.path))
        P("dir.unknown_benign", sum(1 for k in f.live() if f.entries[k][0] & 0xE0 == 0xA0 and f.entries[k][0] != 0xA0))

    def twins(self, f):
        """The sets of a folder by what makes two names easy to take for one another."""
        import unicodedata
        self.by = {"hash": {}, "case": {}, "form": {}, "names": set()}
        for s in f.sets:
            if s.stream is None or s.fault:
                continue
            u = tuple(s.units)
            self.by["names"].add(u)
            self.by["hash"].setdefault((s.hash, len(u)), set()).add(u)
            t = text(u)
            self.by["case"].setdefault(t.upper(), set()).add(u)
            self.by["form"].setdefault(unicodedata.normalize("NFC", t), set()).add(u)
        self.sorted = sorted(self.by["names"])

    @functools.cached_property
    def capitals(self):
        return {y for x, y in enumerate(self.v.up) if x != y}

    def entry(self, f, s):
        import unicodedata
        from bisect import bisect_right
        v = self.v
        o = {"path": s.path or f"{f.path.rstrip('/')}/?{s.at}", "exfat:entry.type": "dir" if s.is_dir else "file"}
        self.objects.append(o)
        P = lambda n, x: self.put(o, n, x)  # noqa: E731
        P("entry.slot", s.at)
        P("entry.attr", s.attr)
        for b, n in ATTRS.items():
            P("entry.attr." + n, bool(s.attr >> b & 1))
        P("entry.attr_reserved", bool(s.attr & 0xFFC8))
        P("entry.reserved", bool(s.res1 or any(s.res2)))
        P("set.secondaries", s.count)
        P("set.sum_wrong", s.sum != s.sum_right)
        P("set.fault", s.fault)
        P("set.extra", sorted({f"{t:02x}" for t in s.extra}))
        for n, k in (("vendor_extension", s.extra.count(0xE0)), ("vendor_allocation", s.extra.count(0xE1)),
                     ("unknown_benign", sum(1 for t in s.extra if t & 0xE0 == 0xE0 and t not in (0xE0, 0xE1))), ("unknown_critical", sum(1 for t in s.extra if t & 0xE0 == 0xC0 and t not in (0xC0, 0xC1)))):
            P("set." + n, k or None)
        cl = list(dict.fromkeys((x - v.place(2)) // v.cluster for x in s.offs))
        P("set.sectors", len({x // v.ss for x in s.offs}))
        P("set.clusters", len(cl))
        P("set.over_gap", any(b != a + 1 for a, b in zip(cl, cl[1:])))
        n = 0
        while s.at - n > 0 and not f.entries[s.at - n - 1][0] & 0x80 and f.entries[s.at - n - 1][0] & 0x7F:
            n += 1
        P("set.deleted_before", n or None)
        self.time(P, s)
        if s.stream is None:
            return
        P("stream.flags", s.flags)
        P("stream.nofat", bool(s.flags & 2))
        P("stream.flags_reserved", bool(s.flags & 0xFC))
        P("stream.reserved", any(s.stream_reserved))
        for n, x in (("name_length", s.length_of_name), ("hash", s.hash), ("first", s.first), ("size", s.size), ("valid", s.valid)):
            P("stream." + n, x)
        P("stream.valid_short", 0 < s.valid < s.size)
        P("stream.valid_none", s.valid == 0 < s.size)
        P("stream.valid_in_sector", 0 < s.valid < s.size and bool(s.valid % v.ss))
        P("stream.over_4g", s.size > 1 << 32)
        if s.valid < s.size and s.runs and s.have > s.valid // v.cluster:
            pos, stale, left = 0, False, 1 << 16
            for a, n in s.runs:
                lo, hi = max(s.valid, pos), pos + n * v.cluster
                if lo < hi and left > 0:
                    stale = stale or any(v.at(v.place(a) + lo - pos, min(left, hi - lo)))
                    left -= hi - lo
                pos = hi
            P("stream.stale", stale)
        u = s.units
        P("name.entries", s.names)
        P("name.flags", any(e[1] for e in s.found[2:2 + s.names]))
        P("name.units", hexes(u) if is_lone(u) or 0 in u else None)
        P("name.nonascii", any(x > 127 for x in u))
        P("name.wide", any(x > 0x7FF and not 0xD800 <= x < 0xE000 for x in u))
        P("name.pair", bool(pairs(u)))
        P("name.pair_split", any(k % 15 == 14 for k in pairs(u)))
        P("name.lone", is_lone(u))
        P("name.del", 0x7F in u)
        P("name.first_space", u[:1] == [32])
        P("name.last_space", u[-1:] == [32])
        P("name.last_dots", len(u) - len(text(u).rstrip(".")) or None)
        P("name.full", bool(u) and len(u) % 15 == 0 and len(u) == len(s.stored))
        P("name.behind", any(s.stored[len(u):]))
        if not s.fault and u:
            k, t = tuple(u), text(u)
            P("name.hash_twin", len(self.by["hash"][s.hash, len(u)]) > 1)
            i = bisect_right(self.sorted, k)
            P("name.prefix_twin", i < len(self.sorted) and self.sorted[i][:len(k)] == k)
            P("name.dot_twin", t.endswith(".") and tuple(u[:len(t.rstrip("."))]) in self.by["names"])
            P("name.case_twin", len(self.by["case"][t.upper()]) > 1)
            P("name.form_twin", len(self.by["form"][unicodedata.normalize("NFC", t)]) > 1)
            P("name.lower", any(v.up[x] != x for x in u))
            P("name.cased_wide", any(x > 127 and (v.up[x] != x or x in self.capitals) for x in u))
        self.space(P, s)
        if s.is_dir and s.path in v.folders and v.folders[s.path].sets is not None and getattr(v.folders[s.path], "set", None) is s:
            self.folder(o, v.folders[s.path])
        elif s.is_dir:
            P("dir.none", not s.size and not s.first)
            P("dir.empty", not s.size)
            P("dir.level", o["path"].count("/"))

    def time(self, P, s):
        for n, x in (("created", s.created), ("modified", s.modified), ("accessed", s.accessed), ("created_cs", s.cs[0]), ("modified_cs", s.cs[1]),
                     ("created_zone", s.zones[0]), ("modified_zone", s.zones[1]), ("accessed_zone", s.zones[2])):
            P("time." + n, x)
        zones = [(z & 0x7F) - (128 if z & 0x40 else 0) for z in s.zones if z & 0x80]
        P("time.zones_differ", len(set(zones)) == 3)
        P("time.no_zone", not zones)
        P("time.utc", s.zones == (0x80,) * 3)
        P("time.year", (s.modified >> 25) + 1980)
        P("time.after_2038", s.modified >= 0x743319C4)
        P("time.far_zone", any(abs(z) > 56 or z == -1 for z in zones))
        P("time.edge", {0x00210000: "low", 0xFF9FBF7D: "high"}.get(s.modified))
        P("time.odd", s.cs[1] >= 100)

    def space(self, P, s):
        v = self.v
        P("alloc.how", s.how)
        P("alloc.clusters", s.have)
        P("alloc.runs", len(s.runs))
        P("alloc.backward", any(b[0] < a[0] for a, b in zip(s.runs, s.runs[1:])))
        P("alloc.extra", max(0, s.have - s.need) or None)
        P("alloc.partial", bool(s.size % v.cluster))
        if not s.runs:
            return
        top = max(a + n - 1 for a, n in s.runs)
        P("alloc.last_cluster", top == v.boot.count + 1)
        P("alloc.high", min(a for a, _ in s.runs) > 0x0FFFFFFF)
        P("alloc.above_2g", min(a for a, _ in s.runs) > 0x7FFFFFFF)
        P("alloc.over_4g", v.place(s.first) >= 1 << 32)
        P("alloc.over_sectors", v.place(s.first) // v.ss >= 1 << 32)
        if s.flags & 2:
            a, n = s.runs[0]
            w = struct.unpack(f"<{min(n, 65536)}I", v.at(v.fat_place(a), 4 * min(n, 65536)))
            P("alloc.fat", "zero" if not any(w) else "stale" if all(x == EOC or x != a + i + 1 for i, x in enumerate(w)) and w[0] else "mixed")
        else:
            P("alloc.fat_sectors", len({4 * c // v.ss for a, n in s.runs for c in (range(a, a + n) if n < 65536 else (a, a + n - 1))}))


def facts(disk):
    return Walk(disk).all()


def own_paths(cid, objects):
    """What the build made for the case: its folder and all below it."""
    top = f"/cases/{cid}"
    return {o["path"] for o in objects if o["path"] == top or o["path"].startswith(top + "/")}


def facts_md():
    """catalog/exfat/facts.md, generated from VOCABULARY (tally.py facts-md)."""
    rows = ["# exFAT facts", "",
            "Generated by `tools/corpus/common/tally.py facts-md --fs exfat` from `VOCABULARY` in `tools/corpus/common/tally_exfat.py`; do not edit by hand.", "",
            "Every fact of an exFAT tally (fixture.md section 8) is `exfat:<structure>.<field>`. The case rules (`tally-rules.tsv`) are expressions over these "
            "facts. A name ending in `.` is a family: any name with that prefix. Scope `volume`: a fact of the volume; `object`: a fact of one "
            "entry set, the root as `/`. Source `read`: a field of the disk; `computed`: the tally derives it from fields. A fact that does not "
            "hold is left out.", "",
            "| Fact | Scope | Source | Meaning |", "|---|---|---|---|"]
    rows += [f"| `{n}` | {scope} | {src} | {meaning.replace('|', '/')} |" for n, scope, src, meaning in VOCABULARY]
    return "\n".join(rows) + "\n"
