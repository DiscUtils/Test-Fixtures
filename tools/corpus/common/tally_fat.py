"""FAT's part of the image tally (tally.py): the volume's structures from the bytes of the disk, as facts.

No FAT tool prints the raw fields, so this module is the dump tool: it reads the raw disk with the parser of the skill
(.claude/skills/corpus-fat/scripts/fatvol.py: offsets of linux v7.3 include/uapi/linux/msdos_fs.h, layout of fs/fat/inode.c fat_fill_super),
with nothing from the build log, a FAT tool or a mount.

Facts are a volume dict and one dict per live directory entry, the root as `/`. Every name is `fat:<structure>.<field>`; VOCABULARY lists them
and catalog/fat/facts.md is generated from it. An object's path is made of the names the driver shows by default (long name, else the short
name with its case bits; code page 437; a / within a name is U+2215); of two with one path in a folder the second has `~<slot>` behind it. Python 3.9+, standard library
only. Not run by itself."""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / ".claude" / "skills" / "corpus-fat" / "scripts"))
from fatvol import Vol, checksum, num, short_text, slot_units, units_text  # noqa: E402

CATALOG = "fat"
STRUCTS = ("boot", "bpb", "layout", "info", "backup", "table", "label", "vol")
VOLUME_PREFIXES = tuple(f"fat:{x}." for x in STRUCTS)
WRONG_CHECKSUMS = ()                 # a wrong slot checksum is a form of its own (lfn.why): the driver then shows the short name
MOST_OBJECTS = 20000
ATTRS = {1: "ro", 2: "hidden", 4: "sys", 8: "volume", 16: "dir", 32: "arch", 64: "bit6", 128: "bit7"}

VOCABULARY = [("fat:" + n, scope, src, text) for scope, names in (
    ("volume", [
        ("boot.jump", "read", "bytes 0 to 2, hex"), ("boot.jump_form", "computed", "eb (EB xx 90), e9, eb-other or other"),
        ("boot.oem", "read", "bytes 3 to 10 as text, without the spaces at the end"), ("boot.oem_hex", "read", "the same, hex"),
        ("boot.sig55", "read", "55 AA at byte 510"), ("boot.sig55_end", "read", "55 AA in the last two bytes of a logical sector above 512"),
        ("boot.code", "computed", "bytes of the boot code area that are not 0"), ("boot.no_bpb", "computed", "bytes 11 to 27 are 0"),
        ("boot.drive", "read", "BS_DrvNum"), ("boot.state", "read", "BS_Reserved1, the state byte"), ("boot.dirty", "read", "its bit 0"),
        ("boot.error", "read", "its bit 1"), ("boot.state_other", "read", "its other bits, when not 0"),
        ("boot.bootsig", "read", "BS_BootSig"), ("boot.serial", "read", "BS_VolID"), ("boot.label", "read", "BS_VolLab as Latin-1, without the spaces at the end"),
        ("boot.label_hex", "read", "the same, hex"), ("boot.fstype", "read", "BS_FilSysType, without the spaces at the end"),
        ("boot.fstype_fits", "computed", "it names the type the layout gives"), ("boot.reserved52", "read", "FAT32: one of the bytes 52 to 63 is not 0"),
        ("boot.filler", "computed", "FAT32, or a logical sector above 512: bytes behind 512 of sector 0 that are not 0"),
        ("bpb.", "read", "a field of the BPB: sector_size, sec_per_clus, reserved, fats, root_entries, sectors16, sectors32, media, fat_length16, "
         "fat_length32, secs_track, heads, hidden, flags, version, root_cluster, info_sector, backup_sector"),
        ("bpb.mirror_off", "read", "bit 7 of the flags"), ("bpb.active", "read", "bits 0 to 3 of the flags"),
        ("layout.fat_bits", "computed", "12, 16 or 32, as the driver decides"), ("layout.clusters", "computed", "data clusters"),
        ("layout.cluster_bytes", "computed", "bytes of a cluster"), ("layout.data_sector", "computed", "the first data sector"),
        ("layout.root_sector", "computed", "the first sector behind the FATs"), ("layout.root_sectors", "computed", "sectors of the FAT12/16 root"),
        ("layout.fat_spare", "computed", "entries a FAT has room for behind those of the clusters"),
        ("layout.fat_spare_sectors", "computed", "whole sectors of a FAT behind the last entry"),
        ("layout.disk_sectors", "computed", "512-byte sectors of the disk"), ("layout.disk_tail", "computed", "sectors of the disk behind the volume, negative: missing ones"),
        ("layout.lost_sectors", "computed", "sectors behind the last whole cluster"), ("layout.data_aligned", "computed", "the data begins at a multiple of the cluster size"),
        ("layout.unusable", "computed", "the boot sector gives no layout"), ("layout.fat_too_short", "computed", "the FAT has fewer entries than the clusters need"),
        ("info.sector", "computed", "where FSInfo is looked for"), ("info.lead", "read", "FSI_LeadSig is right"), ("info.struct", "read", "FSI_StrucSig is right"),
        ("info.trail", "read", "FSI_TrailSig is right"), ("info.valid", "computed", "lead and struct are right"), ("info.empty", "computed", "the sector is all zeros"),
        ("info.missing", "computed", "the sector is not on the disk"), ("info.free", "read", "FSI_Free_Count"), ("info.next", "read", "FSI_Nxt_Free"),
        ("info.free_right", "computed", "the count is that of the free entries"), ("info.free_unknown", "read", "the count is 0xFFFFFFFF"),
        ("info.free_above", "computed", "the count is above the number of clusters, not unknown"), ("info.next_unknown", "read", "the hint is 0xFFFFFFFF"),
        ("info.next_free", "computed", "the hint names a free cluster"), ("info.next_outside", "computed", "the hint is no cluster of the volume, not unknown"),
        ("info.reserved", "read", "a reserved byte is not 0"),
        ("info.is_boot", "computed", "the sector is a copy of the boot sector"), ("info.copies", "computed", "other reserved sectors that hold both signatures"),
        ("backup.sector", "read", "BPB_BkBootSec, when it names one"), ("backup.same", "computed", "that sector is the boot sector, byte for byte"),
        ("backup.differs", "computed", "the bytes that differ, as offsets, at most 32"), ("backup.is_boot", "computed", "it has a BPB of its own"),
        ("backup.info_same", "computed", "the sector behind it is the same as FSInfo"), ("backup.info", "computed", "the sector behind it has the FSInfo signatures"),
        ("backup.hidden", "computed", "a copy of the boot sector at sector 6 although the field names none"),
        ("table.media", "read", "the low byte of FAT[0]"), ("table.entry0", "read", "FAT[0]"), ("table.entry1", "read", "FAT[1]"),
        ("table.entry0_ones", "computed", "every bit of FAT[0] above bit 7 is 1 (FAT32: of 28)"), ("table.media_fits", "computed", "its low byte is the BPB's media byte"),
        ("table.clean", "read", "FAT16/32: the clean bit of FAT[1]"), ("table.no_error", "read", "FAT16/32: the no-error bit of FAT[1]"),
        ("table.copies_same", "computed", "every copy equals the first"), ("table.copy_differs", "computed", "the entries of the second copy that differ, at most 32"),
        ("table.free", "computed", "free clusters"), ("table.used", "computed", "clusters in use"), ("table.full", "computed", "no cluster is free"),
        ("table.bad", "computed", "entries that hold the bad mark"), ("table.ends", "computed", "the different end marks in use, hex, sorted"),
        ("table.high", "computed", "FAT32: entries whose high four bits are not 0, of clusters"), ("table.high_free", "computed", "of these: free ones"),
        ("table.reserved", "computed", "entries that hold a value above the last cluster and below the bad mark"), ("table.ones", "computed", "entries that hold 1"),
        ("table.spare_used", "computed", "entries behind the last cluster that are not 0"), ("table.lost", "computed", "clusters in use that no chain reaches"),
        ("table.lost_chains", "computed", "of these: first ones"), ("table.shared", "computed", "clusters that two chains reach"),
        ("table.last_used", "computed", "the last cluster is in use"), ("table.first_used", "computed", "cluster 2 is in use"),
        ("table.sector_pair", "computed", "FAT12: an entry in use lies over two sectors"),
        ("label.count", "computed", "live label entries of the root"), ("label.hex", "read", "the first one's 11 bytes, hex"),
        ("label.text", "read", "the same as Latin-1, without the spaces at the end"), ("label.slot", "computed", "its slot"), ("label.attr", "read", "its attribute byte"),
        ("label.start", "read", "its first cluster"), ("label.size", "read", "its size"), ("label.date", "read", "its write date"), ("label.time", "read", "its write time"),
        ("label.cdate", "read", "its creation date"), ("label.ctime", "read", "its creation time"), ("label.adate", "read", "its access date"), ("label.ntres", "read", "its byte 12"),
        ("label.ctime_cs", "read", "its creation time's fine part"), ("label.lfn_before", "computed", "long-name slots right before it"),
        ("label.is_boot", "computed", "the boot sector has the same 11 bytes"), ("label.behind_first_cluster", "computed", "FAT32: it lies in a later cluster of the root"),
        ("label.second", "read", "the second one's 11 bytes, hex"), ("label.deleted", "computed", "root entries with 0xE5 and the label bit, no slots"),
        ("label.deleted_attr0", "computed", "slot 0 of the root is deleted and its attribute is 0"), ("label.behind_end", "computed", "label entries behind the end marker"),
        ("label.like_entry", "computed", "a live entry of the root has the same 11 bytes"), ("label.last_slot", "computed", "it is in the last slot of the root"),
        ("label.set_before", "computed", "a whole long-name set and its entry lie right before it"), ("label.nul", "computed", "the boot sector's label holds a 0 byte"),
        ("vol.objects", "computed", "live entries found"), ("vol.errors", "computed", "what could not be read, at most 20 texts"),
        ("vol.dirs", "computed", "folders below the root"), ("vol.depth", "computed", "how deep the folders go"),
    ]),
    ("object", [
        ("entry.type", "computed", "file or dir"), ("entry.name_hex", "read", "the 11 name bytes, hex"), ("entry.short", "computed", "the short name, code page 437"),
        ("entry.attr", "read", "the attribute byte"), ("entry.attr.", "read", "an attribute bit that is set: " + ", ".join(ATTRS.values())),
        ("entry.ntres", "read", "DIR_NTRes"), ("entry.lower_base", "read", "its bit 3"), ("entry.lower_ext", "read", "its bit 4"), ("entry.ntres_other", "read", "its other bits, when not 0"),
        ("entry.ctime_cs", "read", "DIR_CrtTimeTenth"), ("entry.ctime", "read", "DIR_CrtTime"), ("entry.cdate", "read", "DIR_CrtDate"), ("entry.adate", "read", "DIR_LstAccDate"),
        ("entry.time", "read", "DIR_WrtTime"), ("entry.date", "read", "DIR_WrtDate"), ("entry.year", "read", "the write date's year field"), ("entry.month", "read", "its month"),
        ("entry.day", "read", "its day"), ("entry.hour", "read", "the write time's hours"), ("entry.minute", "read", "its minutes"), ("entry.second", "read", "its seconds field"),
        ("entry.start", "computed", "the first cluster (FAT32: both halves)"), ("entry.starthi", "read", "DIR_FstClusHI"), ("entry.startlo", "read", "DIR_FstClusLO"), ("entry.size", "read", "DIR_FileSize"),
        ("entry.slot", "computed", "its slot in the folder"), ("entry.first_byte", "read", "the first name byte"), ("entry.base_len", "computed", "the base's length without spaces at the end"),
        ("entry.ext_len", "computed", "the extension's"), ("entry.name_space", "computed", "a space before the last character of a part"), ("entry.name_high", "computed", "a name byte of 0x80 or more"),
        ("entry.name_lower", "computed", "a name byte a to z"), ("entry.name_special", "computed", "a name byte that is no letter, digit or space"), ("entry.name_nul", "computed", "a 0 byte in the name"),
        ("entry.name_control", "computed", "a name byte below 0x20 but 05 in front"), ("entry.name_illegal", "computed", "one of the characters a short name may not have"),
        ("entry.name_e5_inside", "computed", "0xE5 behind the first byte"), ("entry.tail", "computed", "the number behind ~ at the end of the base"), ("entry.tail_hex", "computed", "four hex digits before that ~"),
        ("entry.twin", "computed", "another live entry of the folder has the same 11 bytes"), ("entry.twin_long", "computed", "another entry's long name is this short name, case ignored"),
        ("entry.case_twin", "computed", "another entry's long name differs from this one's in case only"),
        ("entry.start_parent", "computed", "the first cluster is that of the folder it is in, or of the one above"), ("entry.start_outside", "computed", "it is no cluster of the volume, and not 0"),
        ("entry.start_free", "computed", "the first cluster's entry is 0"), ("entry.in_root", "computed", "it lies in the root"), ("entry.times_same", "computed", "creation, access and write are of one day"),
        ("entry.sector_last", "computed", "it is the last entry of a sector"), ("entry.cluster_first", "computed", "it is the first of a later cluster of the folder"),
        ("lfn.slots", "computed", "slots with attribute 0x0F right before the entry"), ("lfn.valid", "computed", "they are its long name"), ("lfn.name", "computed", "that name"), ("lfn.name_hex", "computed", "its UTF-16 units, hex, where half a surrogate pair makes the text say less"),
        ("lfn.units", "computed", "its length in 16-bit units"), ("lfn.last_units", "computed", "units of it in the last slot"), ("lfn.padding", "computed", "what follows it in the last slot: none, ffff (0000 then ffff), 0000, "
         "unterminated (ffff only) or other"), ("lfn.sum", "read", "the checksum byte"), ("lfn.sum_right", "computed", "it is that of the short name"), ("lfn.sums_differ", "computed", "the slots have more than one"),
        ("lfn.ids", "read", "the first bytes, hex, as stored"), ("lfn.why", "computed", "why slots are no name: sum, order, first (no 0x40), count"), ("lfn.starts", "computed", "slots with the bit 0x40"),
        ("lfn.nonascii", "computed", "a character above 127"), ("lfn.above_latin1", "computed", "one above 255"), ("lfn.pair", "computed", "a surrogate pair"), ("lfn.pair_split", "computed", "a pair over two slots"),
        ("lfn.lone", "computed", "half a surrogate pair"), ("lfn.only_lone", "computed", "nothing but such halves"), ("lfn.case_only", "computed", "the name is the short name but for the case"), ("lfn.is_short", "computed", "the name is the short name"),
        ("lfn.over_sectors", "computed", "the set and its entry lie in more than one sector"), ("lfn.over_clusters", "computed", "how many clusters they lie in, above 1"), ("lfn.type", "read", "a slot's byte 12 is not 0"),
        ("lfn.start", "read", "a slot's bytes 26 and 27 are not 0"), ("lfn.long_only", "computed", "a character that a short name may not have"), ("lfn.illegal", "computed", "a character that no name may have"),
        ("lfn.last_dot", "computed", "a dot at the end"), ("lfn.last_space", "computed", "a space at the end"), ("lfn.first_dot", "computed", "a dot in front"), ("lfn.first_space", "computed", "a space in front"),
        ("lfn.dots", "computed", "dots in the name"), ("lfn.deleted_before", "computed", "deleted slots (0xE5, attribute 0x0F) right before the entry or its slots"), ("lfn.stale_before", "computed", "live slots before the set that belong to none"),
        ("lfn.utf8_bytes", "computed", "the name's length in UTF-8"), ("lfn.behind_zero", "computed", "characters behind a 0x0000"), ("lfn.ffff", "computed", "0xFFFF within the name"), ("lfn.first_zero", "computed", "the first character is 0x0000"),
        ("lfn.attr_like", "computed", "entries before it whose attribute has the low four bits and is not 0x0F"), ("lfn.greek", "computed", "a character of the ranges 0x370 to 0x4FF"),
        ("chain.clusters", "computed", "clusters of the chain"), ("chain.end", "computed", "how it ends: end, free, bad, range, loop, one"), ("chain.mark", "read", "the last entry's value, hex"),
        ("chain.runs", "computed", "runs of clusters in a row"), ("chain.backward", "computed", "a link to a lower cluster"), ("chain.extra", "computed", "clusters behind the size"), ("chain.short", "computed", "clusters that the size needs and the chain has not"),
        ("chain.high", "computed", "FAT32: an entry of it has high bits"), ("chain.last_cluster", "computed", "it holds the last cluster of the volume"), ("chain.first_cluster", "computed", "it holds cluster 2"),
        ("chain.shared", "computed", "a cluster of it is in another chain"), ("chain.full", "computed", "the size fills the last cluster"), ("chain.over_64k", "computed", "FAT32: a cluster number above 65535"),
        ("chain.fat_sectors", "computed", "sectors of the FAT its entries lie in"), ("chain.sector_pair", "computed", "FAT12: an entry of it lies over two sectors"), ("chain.odd", "computed", "FAT12: an odd entry of it is a link"),
        ("dir.entries", "computed", "live entries, without . and .."), ("dir.slots", "computed", "slots of the folder"), ("dir.used", "computed", "slots before the end marker"), ("dir.end", "computed", "there is an end marker"),
        ("dir.deleted", "computed", "deleted entries before it, without slots"), ("dir.deleted_slots", "computed", "deleted long-name slots before it"), ("dir.deleted_first", "computed", "slot 2 (in the root 0) is deleted"),
        ("dir.deleted_live", "computed", "a live entry lies behind a deleted one"), ("dir.behind_end", "computed", "slots behind the end marker that are not 0"), ("dir.live_behind_end", "computed", "of these: with a first byte that is neither 0 nor E5"),
        ("dir.end_dirty", "computed", "the end marker's other bytes are not 0"), ("dir.dot", "computed", "slot 0 is . with its own first cluster"), ("dir.dotdot", "computed", "slot 1 is .."), ("dir.dotdot_start", "read", "its first cluster"),
        ("dir.dotdot_right", "computed", "that is the folder above, 0 for the root"), ("dir.dot_attr", "read", "the attribute of ."), ("dir.dotdot_attr", "read", "the attribute of .."), ("dir.dot_ntres", "read", "byte 12 of ."), ("dir.dotdot_ntres", "read", "byte 12 of .."), ("dir.dot_date", "read", "the write date of ."),
        ("dir.dot_time", "read", "the write time of ."), ("dir.dotdot_date", "read", "the write date of .."), ("dir.dots_like_entry", "computed", "both have the folder's own write time"), ("dir.orphans", "computed", "long-name slots that belong to no entry"),
        ("dir.orphans_last", "computed", "the last slots of the folder, or before its end marker, are such"), ("dir.long", "computed", "entries with a long name"), ("dir.plain", "computed", "entries without slots"), ("dir.files", "computed", "live files"), ("dir.dirs", "computed", "live folders"),
        ("dir.dots_in_root", "computed", "the root has an entry . or .."), ("dir.labels", "computed", "label entries in a folder below the root"), ("dir.gap", "computed", "a cluster of the folder holds deleted entries only"), ("dir.size_field", "read", "the size field, when not 0"),
        ("dir.empty_clusters", "computed", "clusters behind the one with the end marker"), ("dir.deleted_05", "computed", "names that begin with 05"), ("dir.level", "computed", "folders above it"),
    ])) for n, src, text in names]


def bits_set(v, names):
    return [n for b, n in names.items() if v & b]


def shown(x):
    """An entry's default name: the long one, else the short one with its case bits."""
    if x["long"] is not None:
        return units_text(x["long"])
    e = x["raw"]
    raw = b"\xe5" + e[1:11] if e[0] == 5 else e[:11]
    base, ext = raw[:8].split(b"\0")[0].decode("cp437").rstrip(" "), raw[8:].split(b"\0")[0].decode("cp437").rstrip(" ")
    base, ext = base.lower() if e[12] & 8 else base, ext.lower() if e[12] & 16 else ext
    return base + ("." + ext if ext else "")


ILLEGAL_SHORT, ILLEGAL_LONG = set(b'"*+,./:;<=>?[\\]|'), set('"*/:<>?\\|')


class Walk:
    def __init__(self, path):
        self.v = Vol(path)
        self.vol, self.objects, self.errors, self.owner, self.shared = {}, [], [], {}, set()
        self.table = {}

    def put(self, d, name, value):
        """A fact, left out when it is None, False, or an empty text or list; a 0 stays."""
        if value is not None and value is not False and value != "" and value != []:
            d["fat:" + name] = value

    def boot(self):
        v, b, vol = self.v, self.v.boot, self.vol
        put = lambda n, x: self.put(vol, n, x)  # noqa: E731
        put("boot.jump", b[:3].hex())
        put("boot.jump_form", "eb" if b[0] == 0xEB and b[2] == 0x90 else "e9" if b[0] == 0xE9 else "eb-other" if b[0] == 0xEB else "other")
        put("boot.oem", b[3:11].decode("latin-1").rstrip(" "))
        put("boot.oem_hex", b[3:11].hex())
        put("boot.sig55", b[510:512] == b"\x55\xaa")
        put("boot.no_bpb", not any(b[11:28]))
        code = 90 if v.fat32 else 62
        put("boot.code", 510 - code - b[code:510].count(0))
        for k in ("drive", "state", "bootsig", "serial"):
            put("boot." + k, v.b[k])
        put("boot.dirty", bool(v.b["state"] & 1))
        put("boot.error", bool(v.b["state"] & 2))
        put("boot.state_other", v.b["state"] & 0xFC or None)
        lab, typ = b[v.label_at:v.label_at + 11], b[v.type_at:v.type_at + 8]
        put("boot.label", lab.decode("latin-1").rstrip(" "))
        put("boot.label_hex", lab.hex())
        put("label.nul", 0 in lab)
        put("boot.fstype", typ.decode("latin-1").rstrip(" "))
        put("boot.fstype_fits", typ == f"FAT{v.bits}".encode().ljust(8))
        if v.fat32:
            put("boot.reserved52", any(b[52:64]))
        for k, x in v.b.items():
            if k not in ("drive", "state", "bootsig", "serial"):
                put("bpb." + k, x)
        if v.fat32:
            put("bpb.mirror_off", bool(v.b["flags"] & 0x80))
            put("bpb.active", v.b["flags"] & 0xF)
        put("layout.disk_sectors", v.bytes // 512)
        if not v.ok:
            put("layout.unusable", True)
            return
        if v.ss > 512:
            put("boot.sig55_end", v.rd(v.ss - 2, 2) == b"\x55\xaa")
            put("boot.filler", v.ss - 512 - v.rd(512, v.ss - 512).count(0))
        put("layout.fat_bits", v.bits)
        put("layout.clusters", v.clusters)
        put("layout.cluster_bytes", v.cs)
        put("layout.data_sector", v.data_at // v.ss)
        put("layout.root_sector", v.root_at // v.ss)
        put("layout.root_sectors", v.root_sectors)
        put("layout.fat_spare", v.room - v.clusters - 2)
        put("layout.fat_too_short", v.room < v.clusters + 2)
        put("layout.fat_spare_sectors", v.fatlen - -(-(v.clusters + 2) * v.bits // (8 * v.ss)))
        put("layout.disk_tail", (v.bytes - v.total * v.ss) // 512)
        put("layout.lost_sectors", max(0, (v.total * v.ss - v.data_at) // v.ss - v.clusters * v.spc))
        put("layout.data_aligned", v.data_at % v.cs == 0)

    def info(self):
        v = self.v
        put = lambda n, x: self.put(self.vol, n, x)  # noqa: E731
        if not v.fat32:
            return
        at = v.b["info_sector"] or 1
        s = v.rd(at * v.ss, 512)
        put("info.sector", at)
        if len(s) < 512:
            put("info.missing", True)
        else:
            lead, struc = s[:4] == b"RRaA", s[484:488] == b"rrAa"
            free, nxt = num(s[488:492]), num(s[492:496])
            put("info.lead", lead)
            put("info.struct", struc)
            put("info.trail", s[508:512] == b"\0\0\x55\xaa")
            put("info.valid", lead and struc)
            put("info.empty", not any(s))
            put("info.is_boot", s == v.boot)
            put("info.free", free)
            put("info.next", nxt)
            put("info.free_unknown", free == 0xFFFFFFFF)
            put("info.free_above", free != 0xFFFFFFFF and free > v.clusters)
            put("info.free_right", free == self.vol.get("fat:table.free"))
            put("info.next_unknown", nxt == 0xFFFFFFFF)
            put("info.next_outside", nxt != 0xFFFFFFFF and not 2 <= nxt < v.max)
            put("info.next_free", 2 <= nxt < v.max and not self.table.get(nxt, 0) & 0x0FFFFFFF)
            put("info.reserved", any(s[4:484]) or any(s[496:508]))
        put("info.copies", sum(1 for n in range(1, min(v.b["reserved"], 64)) if n != at and v.rd(n * v.ss, 4) == b"RRaA" and v.rd(n * v.ss + 484, 4) == b"rrAa"))
        bk = v.b["backup_sector"]
        copy = v.rd(bk * v.ss, 512) if bk not in (0, 0xFFFF) else b""
        if copy:
            put("backup.sector", bk)
            put("backup.same", copy == v.boot)
            put("backup.differs", [i for i in range(min(512, len(copy))) if copy[i] != v.boot[i]][:32])
            put("backup.is_boot", len(copy) == 512 and copy[11:28] != bytes(17) and copy[510:512] == b"\x55\xaa")
            behind = v.rd((bk + 1) * v.ss, 512)
            put("backup.info", behind[:4] == b"RRaA" and behind[484:488] == b"rrAa")
            put("backup.info_same", behind == s)
        elif v.b["reserved"] > 6:
            put("backup.hidden", v.rd(6 * v.ss, 90)[11:90] == v.boot[11:90] or None)

    def fat(self):
        v, t = self.v, self.table
        put = lambda n, x: self.put(self.vol, n, x)  # noqa: E731
        try:
            e0, e1 = v.raw(0), v.raw(1)
        except LookupError:
            self.errors.append("no FAT")
            return
        low = 0xFFF if v.bits == 12 else 0xFFFF if v.bits == 16 else 0x0FFFFFFF
        put("table.entry0", e0)
        put("table.entry1", e1)
        put("table.media", e0 & 0xFF)
        put("table.media_fits", e0 & 0xFF == v.b["media"])
        put("table.entry0_ones", (e0 & low) >> 8 == low >> 8)
        if v.bits > 12:
            put("table.clean", bool(e1 & (0x8000 if v.bits == 16 else 0x08000000)))
            put("table.no_error", bool(e1 & (0x4000 if v.bits == 16 else 0x04000000)))
        own = {n: x for n, x in t.items() if 2 <= n < v.max}
        vals = {n: x & 0x0FFFFFFF for n, x in own.items()}
        used = [n for n, x in vals.items() if x]
        put("table.free", v.max - 2 - len(used))
        put("table.used", len(used))
        put("table.full", len(used) == v.max - 2)
        put("table.bad", sum(x == v.bad for x in vals.values()))
        put("table.ends", sorted({f"{x:x}" for x in vals.values() if x >= v.eoc}))
        put("table.high", sum(1 for x in own.values() if v.bits == 32 and x >> 28))
        put("table.high_free", sum(1 for x in own.values() if v.bits == 32 and x >> 28 and not x & 0x0FFFFFFF))
        put("table.reserved", sum(1 for x in vals.values() if v.clusters + 2 <= x < v.bad))
        put("table.ones", sum(1 for x in vals.values() if x == 1))
        put("table.last_used", vals.get(v.max - 1, 0) != 0)
        put("table.first_used", vals.get(2, 0) != 0)
        if v.bits == 12:
            put("table.sector_pair", any((v.fat_off(n) % v.ss) == v.ss - 1 for n in used))
        at, fat_end = v.fat_off(v.max) + (v.bits == 12 and v.max & 1), v.fat_off(0) + v.fatlen * v.ss
        spare = v.rd(at, min(fat_end - at, 1 << 20)) if v.clusters + 2 < v.room and at < fat_end else b""
        put("table.spare_used", len(spare) - spare.count(0))
        if v.b["fats"] > 1:
            differs = []
            for c in range(1, min(v.b["fats"], 4)):
                other = v.table(c)
                diff = sorted(n for n in {*other, *t} if other.get(n, 0) != t.get(n, 0))
                differs = differs or diff
            put("table.copies_same", not differs)
            put("table.copy_differs", differs[:32])

    # ---- folders
    def folders(self):
        v = self.v
        root = v.root_ref()
        todo = [("", root, None, None, 0)]
        visited, depth = set(), 0
        while todo and len(self.objects) < MOST_OBJECTS:
            at, clus, x, above, level = todo.pop(0)
            depth = max(depth, level)
            if clus is not None:
                if clus in visited:
                    continue
                visited.add(clus)
            o = next((y for y in self.objects if y["path"] == at), None) if at else {"path": "/"}
            if not at:
                self.objects.append(o)
                self.put(o, "entry.type", "dir")
                if clus is not None:
                    self.chain(o, clus, None)
            todo += self.folder(o, at, clus, x, above, level)
        self.put(self.vol, "vol.objects", len(self.objects) - 1)
        self.put(self.vol, "vol.dirs", sum(o.get("fat:entry.type") == "dir" for o in self.objects) - 1)
        self.put(self.vol, "vol.depth", depth)

    def folder(self, o, at, clus, x, above, level):
        v, put = self.v, self.put
        slots = v.slots(clus)
        per_sector, per_cluster = v.ss // 32, v.cs // 32
        end = next((i for i, (_, e) in enumerate(slots) if e[0] == 0), len(slots))
        put(o, "dir.slots", len(slots))
        put(o, "dir.used", end)
        put(o, "dir.end", end < len(slots))
        put(o, "dir.level", level)
        put(o, "dir.end_dirty", end < len(slots) and any(slots[end][1]))
        behind = [e for _, e in slots[end + 1:]]
        put(o, "dir.behind_end", sum(1 for e in behind if any(e)) or None)
        put(o, "dir.live_behind_end", sum(1 for e in behind if e[0] not in (0, 0xE5)) or None)
        dead = [e[0] == 0xE5 for _, e in slots[:end]]
        put(o, "dir.deleted", sum(1 for (_, e), d in zip(slots, dead) if d and e[11] != 15))
        put(o, "dir.deleted_slots", sum(1 for (_, e), d in zip(slots, dead) if d and e[11] == 15))
        put(o, "dir.deleted_first", len(dead) > (2 if at else 0) and dead[2 if at else 0])
        put(o, "dir.deleted_live", any(dead[i] and not all(dead[i:]) for i in range(len(dead))))
        put(o, "dir.gap", any(all(dead[i:i + per_cluster]) for i in range(0, end - per_cluster + 1, per_cluster)))
        put(o, "dir.empty_clusters", max(0, (len(slots) - 1) // per_cluster - end // per_cluster) if clus is not None and slots else None)
        put(o, "dir.deleted_05", sum(1 for _, e in slots[:end] if e[0] == 5))
        live = v.live(clus)
        real = [y for y in live if y["raw"][:11] not in (b".          ", b"..         ") or not at]
        owned = {off for y in live for off, _ in y["slots"]}
        orphan = [off for off, e in slots[:end] if e[0] != 0xE5 and e[11] == 15 and off not in owned]
        put(o, "dir.orphans", len(orphan))
        put(o, "dir.orphans_last", bool(orphan) and orphan[-1] == slots[end - 1][0])
        put(o, "dir.entries", len(real))
        put(o, "dir.long", sum(y["long"] is not None for y in real))
        put(o, "dir.plain", sum(not y["slots"] for y in real))
        put(o, "dir.dirs", sum(bool(y["raw"][11] & 16) for y in real))
        put(o, "dir.files", sum(not y["raw"][11] & 16 for y in real))
        labels = [(i, off, e) for i, (off, e) in enumerate(slots[:end]) if e[11] & 8 and e[11] != 15]
        if at:
            put(o, "dir.labels", len(labels))
            if len(slots) > 1:
                a, b = slots[0][1], slots[1][1]
                put(o, "dir.dot", a[:11] == b".          " and v.start(a) == clus)
                put(o, "dir.dotdot", b[:11] == b"..         ")
                put(o, "dir.dotdot_start", v.start(b))
                put(o, "dir.dotdot_right", v.start(b) == (above or 0))
                put(o, "dir.dot_attr", a[11])
                put(o, "dir.dot_ntres", a[12])
                put(o, "dir.dotdot_ntres", b[12])
                put(o, "dir.dotdot_attr", b[11])
                put(o, "dir.dot_date", num(a[24:26]))
                put(o, "dir.dot_time", num(a[22:24]))
                put(o, "dir.dotdot_date", num(b[24:26]))
                put(o, "dir.dots_like_entry", x is not None and a[22:26] == x["raw"][22:26] == b[22:26])
        else:
            put(o, "dir.dots_in_root", any(y["raw"][:11] in (b".          ", b"..         ") for y in live))
            self.labels(slots, end, labels, live, per_cluster)
        out, taken = [], set()
        shorts, longs = [y["raw"][:11] for y in real], [units_text(y["long"]).lower() if y["long"] is not None else None for y in real]
        for k, y in enumerate(real):
            name = shown(y).replace("/", "\u2215")
            p = f"{at}/{name}"
            if p in taken or not name:
                p = f"{at}/{name}~{y['n']}"
            taken.add(p)
            q = {"path": p}
            self.objects.append(q)
            self.entry(q, y, slots, at, clus, above, per_sector, per_cluster)
            put(q, "entry.twin", shorts.count(y["raw"][:11]) > 1)
            put(q, "entry.twin_long", any(n == short_text(y["raw"][:11]).lower() for j, n in enumerate(longs) if j != k))
            put(q, "entry.case_twin", longs[k] is not None and longs.count(longs[k]) > 1)
            if y["raw"][11] & 16:
                start = v.start(y["raw"])
                if 2 <= start < v.max and y["raw"][:2] != b". " and y["raw"][:3] != b".. " and level < 60:
                    out.append((p, start, y, clus if at else 0, level + 1))
        return out

    def labels(self, slots, end, labels, live, per_cluster):
        v = self.v
        put = lambda n, x: self.put(self.vol, n, x)  # noqa: E731
        alive = [x for x in labels if x[2][0] not in (0, 0xE5)]
        put("label.count", len(alive))
        put("label.deleted", sum(1 for x in labels if x[2][0] == 0xE5))
        put("label.deleted_attr0", bool(slots) and slots[0][1][0] == 0xE5 and slots[0][1][11] == 0)
        put("label.behind_end", sum(1 for _, e in slots[end:] if e[11] & 8 and e[11] != 15 and e[0] not in (0, 0xE5)))
        if not alive:
            return
        i, _, e = alive[0]
        put("label.hex", e[:11].hex())
        put("label.text", e[:11].decode("latin-1").rstrip(" "))
        put("label.slot", i)
        put("label.last_slot", i == len(slots) - 1)
        put("label.attr", e[11])
        put("label.start", v.start(e))
        put("label.size", num(e[28:32]))
        for k, o in (("ctime", 14), ("cdate", 16), ("adate", 18), ("time", 22), ("date", 24)):
            put("label." + k, num(e[o:o + 2]))
        put("label.ctime_cs", e[13])
        put("label.ntres", e[12])
        n = 0
        while n < i and slots[i - n - 1][1][11] == 15 and slots[i - n - 1][1][0] != 0xE5:
            n += 1
        put("label.lfn_before", n)
        put("label.is_boot", e[:11] == v.boot[v.label_at:v.label_at + 11])
        put("label.behind_first_cluster", v.fat32 and i >= per_cluster)
        put("label.second", alive[1][2][:11].hex() if len(alive) > 1 else None)
        put("label.like_entry", any(y["raw"][:11] == e[:11] for y in live))
        put("label.set_before", any(y["n"] == i - 1 and y["long"] is not None for y in live))

    def entry(self, o, y, slots, at, clus, above, per_sector, per_cluster):
        v, e = self.v, y["raw"]
        put = lambda n, x: self.put(o, n, x)  # noqa: E731
        raw = e[:11]
        put("entry.type", "dir" if e[11] & 16 else "file")
        put("entry.name_hex", raw.hex())
        put("entry.short", short_text(raw))
        put("entry.attr", e[11])
        for n in bits_set(e[11], ATTRS):
            put("entry.attr." + n, True)
        put("entry.ntres", e[12])
        put("entry.lower_base", bool(e[12] & 8))
        put("entry.lower_ext", bool(e[12] & 16))
        put("entry.ntres_other", e[12] & 0xE7 or None)
        put("entry.ctime_cs", e[13])
        for k, i in (("ctime", 14), ("cdate", 16), ("adate", 18), ("starthi", 20), ("time", 22), ("date", 24), ("startlo", 26)):
            put("entry." + k, num(e[i:i + 2]))
        t, d = num(e[22:24]), num(e[24:26])
        for k, x in (("year", d >> 9), ("month", d >> 5 & 15), ("day", d & 31), ("hour", t >> 11), ("minute", t >> 5 & 63), ("second", t & 31)):
            put("entry." + k, x)
        put("entry.times_same", num(e[16:18]) == num(e[18:20]) == d)
        start, size = v.start(e), num(e[28:32])
        put("entry.start", start)
        put("entry.size", size)
        put("entry.slot", y["n"])
        put("entry.sector_last", (y["off"] % v.ss) // 32 == per_sector - 1)
        put("entry.cluster_first", clus is not None and y["n"] >= per_cluster and y["n"] % per_cluster == 0)
        put("entry.in_root", not at)
        put("entry.first_byte", raw[0])
        base, ext = raw[:8].rstrip(b" "), raw[8:].rstrip(b" ")
        body = raw[1:] if raw[0] == 5 else raw
        put("entry.base_len", len(base))
        put("entry.ext_len", len(ext))
        put("entry.name_space", b" " in base or b" " in ext)
        put("entry.name_high", any(c >= 0x80 for c in body))
        put("entry.name_lower", any(97 <= c <= 122 for c in body))
        put("entry.name_special", any(c < 128 and not (48 <= c <= 57 or 65 <= c <= 90 or 97 <= c <= 122 or c == 32) for c in body))
        put("entry.name_nul", 0 in body)
        put("entry.name_control", any(c < 32 for c in body))
        put("entry.name_illegal", any(c in ILLEGAL_SHORT for c in body))
        put("entry.name_e5_inside", 0xE5 in raw[1:])
        if b"~" in base:
            head, _, tail = base.rpartition(b"~")
            if tail.isdigit():
                put("entry.tail", int(tail))
                put("entry.tail_hex", len(head) >= 4 and all(c in b"0123456789ABCDEF" for c in head[-4:]))
        put("entry.start_parent", bool(e[11] & 16) and start != 0 and start in (clus, above, v.b.get("root_cluster")))
        put("entry.start_outside", start != 0 and not 2 <= start < v.max)
        put("entry.start_free", 2 <= start < v.max and not self.table.get(start, 0) & 0x0FFFFFFF)
        self.long(o, y, slots, clus, per_cluster)
        if 2 <= start < v.max and at + "/" + short_text(raw):
            self.chain(o, start, None if e[11] & 16 else size)
        if e[11] & 16:
            put("dir.size_field", size or None)

    def long(self, o, y, slots, clus, per_cluster):
        v, s, n = self.v, y["slots"], y["n"]
        put = lambda k, x: self.put(o, k, x)  # noqa: E731
        put("lfn.slots", len(s))
        i = n - len(s) - 1
        dead = like = 0
        while i >= 0 and slots[i][1][0] == 0xE5 and slots[i][1][11] == 15:
            dead, i = dead + 1, i - 1
        i = n - len(s) - 1
        while i >= 0 and slots[i][1][11] & 15 == 15 and slots[i][1][11] != 15:
            like, i = like + 1, i - 1
        put("lfn.deleted_before", dead or None)
        put("lfn.attr_like", like or None)
        if not s:
            return
        raws = [e for _, e in s]
        put("lfn.ids", "".join(f"{e[0]:02x}" for e in raws))
        put("lfn.starts", sum(bool(e[0] & 0x40) for e in raws))
        put("lfn.sum", raws[0][13])
        put("lfn.sum_right", all(e[13] == checksum(y["raw"][:11]) for e in raws))
        put("lfn.sums_differ", len({e[13] for e in raws}) > 1)
        put("lfn.type", any(e[12] for e in raws))
        put("lfn.start", any(e[26:28] != b"\0\0" for e in raws))
        first = s[0][0] // v.ss
        put("lfn.over_sectors", first != y["off"] // v.ss)
        if clus is not None:
            k = n // per_cluster - (n - len(s)) // per_cluster + 1
            put("lfn.over_clusters", k if k > 1 else None)
        data = struct.unpack(f"<{13 * len(raws)}H", b"".join(slot_units(e) for e in reversed(raws)))
        put("lfn.first_zero", data[0] == 0)
        u = y["long"]
        if u is None:
            ids = [e[0] & 0xBF for e in raws]
            put("lfn.why", "first" if not raws[0][0] & 0x40 else "count" if not 1 <= ids[0] <= 20 else "order" if ids != list(range(len(raws), 0, -1)) else "sum")
            return
        put("lfn.valid", True)
        text = units_text(u)
        put("lfn.name", text)
        put("lfn.units", len(u))
        used = [e for e in raws if e[0] & 0x40][-1:]
        k = raws.index(used[0])
        put("lfn.stale_before", k or None)
        whole = data[:13 * (len(raws) - k)]
        rest = whole[len(u):]
        put("lfn.last_units", len(u) - (len(raws) - k - 1) * 13)
        put("lfn.padding", "none" if not rest else "ffff" if rest[0] == 0 and all(x == 0xFFFF for x in rest[1:]) else "0000" if not any(rest) else "other")
        put("lfn.behind_zero", sum(1 for x in rest if x not in (0, 0xFFFF)) or None)
        put("lfn.ffff", 0xFFFF in u)
        put("lfn.nonascii", any(x > 127 for x in u))
        put("lfn.above_latin1", any(x > 255 for x in u))
        put("lfn.greek", any(0x370 <= x < 0x500 for x in u))
        hi = [i for i, x in enumerate(u) if 0xD800 <= x < 0xDC00 and i + 1 < len(u) and 0xDC00 <= u[i + 1] < 0xE000]
        sur = [i for i, x in enumerate(u) if 0xD800 <= x < 0xE000]
        put("lfn.pair", bool(hi))
        put("lfn.pair_split", any(i % 13 == 12 for i in hi))
        put("lfn.lone", len(sur) > 2 * len(hi))
        put("lfn.name_hex", struct.pack(f"<{len(u)}H", *u).hex() if len(sur) > 2 * len(hi) else None)
        put("lfn.only_lone", bool(u) and len(sur) == len(u) and not hi)
        short = short_text(y["raw"][:11])
        put("lfn.case_only", text != short and text.upper() == short.upper())
        put("lfn.is_short", text == short)
        put("lfn.long_only", any(c in " +,;=[]" for c in text))
        put("lfn.illegal", any(c in ILLEGAL_LONG or ord(c) < 32 for c in text))
        put("lfn.last_dot", text.endswith("."))
        put("lfn.last_space", text.endswith(" "))
        put("lfn.first_dot", text.startswith("."))
        put("lfn.first_space", text.startswith(" "))
        put("lfn.dots", text.count(".") or None)
        put("lfn.utf8_bytes", len(text.encode("utf-8", "replace")))

    def chain(self, o, start, size):
        v = self.v
        put = lambda k, x: self.put(o, k, x)  # noqa: E731
        try:
            c, end = v.chain(start)
        except LookupError as e:
            self.errors.append(f"{o['path']}: {e}")
            return
        put("chain.clusters", len(c))
        put("chain.end", end)
        if not c:
            return
        put("chain.mark", f"{v.raw(c[-1]):x}")
        put("chain.runs", 1 + sum(b != a + 1 for a, b in zip(c, c[1:])))
        put("chain.backward", any(b < a for a, b in zip(c, c[1:])))
        put("chain.last_cluster", v.max - 1 in c)
        put("chain.first_cluster", 2 in c)
        put("chain.over_64k", max(c) > 0xFFFF)
        put("chain.fat_sectors", len({v.fat_off(n) // v.ss for n in c}))
        if v.bits == 12:
            put("chain.sector_pair", any(v.fat_off(n) % v.ss == v.ss - 1 for n in c))
            put("chain.odd", any(n & 1 for n in c[:-1]))
        if v.bits == 32:
            put("chain.high", any(self.table.get(n, 0) >> 28 for n in c))
        if size is not None:
            need = -(-size // v.cs)
            put("chain.extra", max(0, len(c) - need) or None)
            put("chain.short", max(0, need - len(c)) or None)
            put("chain.full", size > 0 and size % v.cs == 0)
        for n in c:
            if n in self.owner and self.owner[n] is not o:
                self.shared.add(n)
                put("chain.shared", True)
                self.put(self.owner[n], "chain.shared", True)
            self.owner.setdefault(n, o)

    def lost(self):
        put = lambda n, x: self.put(self.vol, n, x)  # noqa: E731
        lost = {n for n, x in self.table.items() if 2 <= n < self.v.max and x & 0x0FFFFFFF not in (0, self.v.bad) and n not in self.owner}
        put("table.lost", len(lost))
        put("table.lost_chains", len(lost - {self.table[n] & 0x0FFFFFFF for n in lost}))
        put("table.shared", len(self.shared))

    def all(self):
        self.boot()
        if self.v.ok and self.v.fatlen and self.v.b["fats"]:
            for step in (lambda: self.table.update(self.v.table()), self.fat, self.info, self.folders, self.lost):
                try:
                    step()
                except (LookupError, struct.error, ValueError, OverflowError) as e:
                    self.errors.append(f"{type(e).__name__}: {e}")
        self.put(self.vol, "vol.errors", self.errors[:20])
        self.v.close()
        return {"volume": self.vol, "objects": self.objects or [{"path": "/"}]}


def facts(disk):
    w = Walk(disk)
    out = w.all()
    out.setdefault("errors", w.errors)
    return out


def own_paths(cid, objects):
    """The folder a build made for the case: /cases/<name>, on a volume written as msdos the short form (phase2.py case_folder)."""
    m = cid.split("-")
    short = ((m[1][0] + m[2][:4] if len(m) > 3 else m[1][:5]) + m[-1]).lower() if len(m) > 2 else ""
    names = {f"/cases/{cid}".lower(), f"/cases/{short}"}
    return {o["path"] for o in objects if o["path"].lower() in names}


def facts_md():
    """catalog/fat/facts.md, generated from VOCABULARY (tally.py facts-md)."""
    rows = ["# FAT facts", "",
            "Generated by `tools/corpus/common/tally.py facts-md --fs fat` from `VOCABULARY` in `tools/corpus/common/tally_fat.py`; do not edit by hand.", "",
            "Every fact of a FAT tally (fixture.md section 8) is `fat:<structure>.<field>`. The case rules (`tally-rules.tsv`) are expressions over these "
            "facts. A name ending in `.` is a family: any name with that prefix. Scope `volume`: a fact of the volume; `object`: a fact of one live "
            "directory entry, the root as `/`. Source `read`: a field of the disk; `computed`: the tally derives it from fields. A fact that does not "
            "hold is left out.", "",
            "| Fact | Scope | Source | Meaning |", "|---|---|---|---|"]
    rows += [f"| `{n}` | {scope} | {src} | {meaning.replace('|', '/')} |" for n, scope, src, meaning in VOCABULARY]
    return "\n".join(rows) + "\n"
