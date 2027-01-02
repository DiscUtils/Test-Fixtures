#!/usr/bin/env python3
"""NTFS part of tally.py: the on-disk facts of the volume and of every object, from raw bytes.

The reader of the bytes is rawntfs.py of the corpus-ntfs skill (ours; no second implementation here), found next to this repository's
tools. ntfsinfo (the pinned ntfs-3g, when envlib has selected ntfs) is a second reader of the volume's sizes and version: where it
differs the volume has a `self_inconsistent` entry. Stdlib only. Run through tally.py, not by itself.
"""
import importlib.util
import os
import re
import struct
import subprocess
import sys
import unicodedata
from pathlib import Path

RAW = Path(__file__).resolve().parents[3] / ".claude" / "skills" / "corpus-ntfs" / "machines" / "host" / "rawntfs.py"
U = struct.unpack_from
MOST_OBJECTS = 30000
MOST_RUNS = 256
READ_ERRORS = (struct.error, IndexError, KeyError, ValueError, TypeError, AttributeError, StopIteration, ZeroDivisionError,
               OverflowError, MemoryError, OSError, UnicodeError, RecursionError)
TYPES = {0x10: "STANDARD_INFORMATION", 0x20: "ATTRIBUTE_LIST", 0x30: "FILE_NAME", 0x40: "OBJECT_ID", 0x50: "SECURITY_DESCRIPTOR",
         0x60: "VOLUME_NAME", 0x70: "VOLUME_INFORMATION", 0x80: "DATA", 0x90: "INDEX_ROOT", 0xA0: "INDEX_ALLOCATION", 0xB0: "BITMAP",
         0xC0: "REPARSE_POINT", 0xD0: "EA_INFORMATION", 0xE0: "EA", 0x100: "LOGGED_UTILITY_STREAM"}

VOLUME_PREFIXES = ("ntfs:boot.", "ntfs:vol.", "ntfs:log.", "ntfs:mft.")
WRONG_CHECKSUMS = ("ntfs:inode.fixup_wrong", "ntfs:index.fixup_wrong", "ntfs:log.fixup_wrong")

VOCABULARY = [("ntfs:" + n, scope, src, meaning) for n, scope, src, meaning in (
    ("boot.", "volume", "read", "a field of the boot sector: oem, sector_size, cluster_size, sectors, mft_cluster, mirror_cluster, record_size, index_size, serial, media"),
    ("boot.backup_differs", "volume", "computed", "true: the copy in the volume's last sector differs"),
    ("vol.version", "volume", "read", "$VOLUME_INFORMATION's version, such as 3.1"),
    ("vol.flags", "volume", "read", "$VOLUME_INFORMATION's flags"),
    ("vol.dirty", "volume", "computed", "flag 0x1 of $VOLUME_INFORMATION is set"),
    ("vol.label", "volume", "read", "$VOLUME_NAME's text"),
    ("vol.not_shown", "volume", "computed", "objects left out: more than the tally walks"),
    ("mft.records", "volume", "computed", "records in $MFT::$DATA"),
    ("mft.in_use", "volume", "computed", "base records in use"),
    ("mft.fragments", "volume", "computed", "runs of $MFT::$DATA"),
    ("mft.bad_records", "volume", "computed", "record N of every record whose magic is BAAD or whose fixup fails"),
    ("log.version", "volume", "read", "log version of the current restart page"),
    ("log.clean", "volume", "computed", "the log says the volume was closed in order"),
    ("log.pages", "volume", "read", "the two restart pages: version, lsn, clients, in_use, flags, fixups; a page without RSTR is its magic in hex"),
    ("log.fixup_wrong", "volume", "computed", "a restart page whose update sequence does not match"),
    ("inode.number", "object", "read", "record number"),
    ("inode.sequence", "object", "read", "sequence number of the record"),
    ("inode.links", "object", "read", "link count of the record header"),
    ("inode.used", "object", "read", "bytes used in the record"),
    ("inode.type", "object", "read", "dir or file, by the record's flags"),
    ("inode.extensions", "object", "computed", "number of extension records"),
    ("inode.fixup_wrong", "object", "computed", "a record of the object whose update sequence does not match"),
    ("inode.attrs", "object", "read", "attribute names in record order, NAME or NAME:stream"),
    ("inode.names", "object", "read", "every $FILE_NAME as SPACE:name (0 POSIX, 1 Win32, 2 DOS, 3 both)"),
    ("name.spaces", "object", "computed", "the name spaces the object's names have"),
    ("name.longest", "object", "computed", "UTF-16 units of the longest name"),
    ("attr.list", "object", "read", "every attribute: type, name, resident, flags, size, alloc, valid, unit, runs [[count, lcn or null]]"),
    ("si.size", "object", "read", "bytes of $STANDARD_INFORMATION (48 before 3.0, else 72)"),
    ("si.attributes", "object", "read", "file attributes of $STANDARD_INFORMATION"),
    ("si.security_id", "object", "read", "security id of a 72-byte $STANDARD_INFORMATION"),
    ("sd.own", "object", "computed", "the object has its own $SECURITY_DESCRIPTOR"),
    ("data.resident", "object", "read", "the unnamed $DATA is resident"),
    ("data.size", "object", "read", "size of the unnamed $DATA"),
    ("data.alloc", "object", "read", "allocated size of a non-resident unnamed $DATA"),
    ("data.valid_length", "object", "read", "valid data length of a non-resident unnamed $DATA"),
    ("data.runs", "object", "computed", "runs of the unnamed $DATA"),
    ("data.sparse", "object", "computed", "a run of the unnamed $DATA has no cluster"),
    ("data.flags", "object", "read", "flags of the unnamed $DATA (0x1 compressed, 0x4000 encrypted, 0x8000 sparse)"),
    ("data.compression_unit", "object", "read", "compression unit of the unnamed $DATA"),
    ("data.streams", "object", "read", "names of the named $DATA attributes"),
    ("index.names", "object", "read", "names of the index roots ($I30, $SII, ...)"),
    ("index.blocks", "object", "computed", "index blocks allocated for $I30"),
    ("index.depth", "object", "computed", "levels of the $I30 tree (1: all in the root)"),
    ("index.fixup_wrong", "object", "computed", "an index block whose update sequence does not match"),
    ("reparse.tag", "object", "read", "reparse tag as 0x hex"),
    ("ea.names", "object", "read", "names of the extended attributes"),
    ("objectid.length", "object", "read", "bytes of $OBJECT_ID"),
    ("boot.spc_byte", "volume", "read", "the sectors-per-cluster byte as stored"),
    ("boot.record_byte", "volume", "read", "the file record size byte as stored"),
    ("boot.index_byte", "volume", "read", "the index block size byte as stored"),
    ("boot.disk_tail", "volume", "computed", "sectors of the image behind the total sectors"),
    ("boot.sectors_odd", "volume", "computed", "total sectors is no multiple of the sectors per cluster"),
    ("boot.index_small", "volume", "computed", "an index block is smaller than a cluster"),
    ("boot.index_over_cluster", "volume", "computed", "an index block is larger than a cluster"),
    ("index.lost_records", "volume", "computed", "records named by a folder entry that are zero in every byte (and no system record)"),
    ("vol.broken", "volume", "computed", "this part's name (NTFS-DMG-RECORD-010) of every check that the volume's structures fail"),
    ("vol.label_units", "volume", "computed", "UTF-16 units of the label"),
    ("vol.label_nonascii", "volume", "computed", "the label has a character above U+007F"),
    ("mft.split_records", "volume", "computed", "a file record lies in two runs of $MFT"),
    ("mft.list", "volume", "computed", "$MFT has an attribute list"),
    ("mft.stale_past_valid", "volume", "computed", "a FILE record lies past $MFT's initialized size"),
    ("mft.freed_with_data", "volume", "computed", "freed records (not in use) that still hold $FILE_NAME and $DATA"),
    ("mft.zero_16_23", "volume", "computed", "records 16 to 23 that are all zero"),
    ("mft.user_16_23", "volume", "computed", "records 16 to 23 that hold a file outside $Extend"),
    ("mft.extend", "volume", "computed", "record 11 is a folder ($Extend)"),
    ("mft.attrdef_size", "volume", "read", "size of $AttrDef"),
    ("mft.mirror_differs", "volume", "computed", "records 0 to 3 whose copy in $MFTMirr differs"),
    ("log.empty", "volume", "computed", "$LogFile begins with 8 KiB of 0xFF"),
    ("log.chkd", "volume", "computed", "a restart page is signed CHKD"),
    ("log.current_page", "volume", "computed", "the restart page (0 or 1) with the higher current LSN"),
    ("log.records", "volume", "computed", "log records found by their own LSN (read only when the log is not clean)"),
    ("log.ops", "volume", "computed", "redo operation codes of these records, as two hex digits"),
    ("log.multi_page", "volume", "computed", "a record continues over a page boundary"),
    ("log.open_transaction", "volume", "computed", "a transaction with updates and neither CommitTransaction nor ForgetTransaction"),
    ("log.page_torn", "volume", "computed", "a record page whose update sequence does not match"),
    ("log.tail_newer", "volume", "computed", "a tail copy page (log 1.1) whose last end LSN is newer than its home page's, or whose home page is not written"),
    ("check.broken", "object", "computed", "this part's name (NTFS-DMG-RECORD-010) of every check that this object fails"),
    ("inode.system", "object", "computed", "record below 24 or below /$Extend"),
    ("attr.types", "object", "computed", "type codes of the attributes, as hex"),
    ("attr.unknown_type", "object", "computed", "a type code that no NTFS version defines"),
    ("attr.named_resident", "object", "computed", "a named resident attribute other than an index root"),
    ("attr.named_nonresident", "object", "computed", "a named non-resident $DATA"),
    ("run.widths", "object", "computed", "byte widths of the run length and offset fields"),
    ("run.backwards", "object", "computed", "a run lies before the earlier one"),
    ("run.hole_between", "object", "computed", "a hole stands between two allocated runs"),
    ("run.minus_one", "object", "computed", "a run whose offset comes to cluster -1"),
    ("run.max_byte", "object", "computed", "highest byte of the volume a run of the object ends at"),
    ("data.unnamed", "object", "computed", "the object has an unnamed $DATA"),
    ("data.nonresident_empty", "object", "computed", "non-resident unnamed $DATA of size 0"),
    ("data.valid_short", "object", "computed", "the valid data length is below the size"),
    ("data.compressed", "object", "computed", "unnamed $DATA has a compression flag"),
    ("data.sparse_flag", "object", "computed", "unnamed $DATA has the sparse flag"),
    ("data.encrypted", "object", "computed", "unnamed $DATA has the encrypted flag"),
    ("data.streams_case_pair", "object", "computed", "two stream names differ only in case"),
    ("data.streams_mixed_case", "object", "computed", "a stream name has both cases"),
    ("data.streams_differ", "object", "computed", "non-resident streams that differ in the compressed or sparse flag"),
    ("lznt.compressed_units", "object", "computed", "compression units stored compressed"),
    ("lznt.raw_units", "object", "computed", "compression units with all clusters allocated"),
    ("lznt.hole_units", "object", "computed", "compression units with no cluster"),
    ("lznt.unit_split", "object", "computed", "a unit's clusters lie in more than one run"),
    ("lznt.run_over_units", "object", "computed", "one data run goes over a unit boundary"),
    ("lznt.raw_chunk", "object", "computed", "a chunk stored uncompressed"),
    ("lznt.short_chunk", "object", "computed", "a chunk that yields under 4096 bytes"),
    ("lznt.long_backrefs", "object", "computed", "a back-reference with an offset above 16"),
    ("list.resident", "object", "computed", "a resident $ATTRIBUTE_LIST"),
    ("list.nonresident", "object", "computed", "a non-resident $ATTRIBUTE_LIST"),
    ("list.split", "object", "computed", "pieces of one split non-resident attribute"),
    ("list.same_type_many", "object", "computed", "$FILE_NAME or $DATA attributes in several records"),
    ("list.entry_lengths", "object", "computed", "number of different entry lengths in the list"),
    ("rec.value_across_stride", "object", "computed", "a resident value lies across the last two bytes of a 512-byte stride"),
    ("rec.usa_count", "object", "read", "entries of the record's update sequence array"),
    ("rec.old_header", "object", "computed", "update sequence array at 0x2A (no record number)"),
    ("rec.flag_bits", "object", "computed", "record header flags beyond in-use and folder, as hex"),
    ("si.flags", "object", "computed", "names of the file attribute bits of $STANDARD_INFORMATION"),
    ("si.encrypted", "object", "computed", "file attribute 0x4000"),
    ("si.directory_bit", "object", "computed", "file attribute 0x10 is stored"),
    ("si.times_distinct", "object", "computed", "the four times are all different"),
    ("si.created_after_modified", "object", "computed", "creation is later than modification"),
    ("si.subsecond", "object", "computed", "a time has sub-second digits"),
    ("si.time_odd", "object", "computed", "a time is before 1970 or after 2038"),
    ("entry.ea_size", "object", "computed", "the EA size field of the folder entry naming the object"),
    ("entry.stale", "object", "computed", "a folder entry's times, flags or size differ from the record's"),
    ("name.alias_unrelated", "object", "computed", "a DOS name that does not begin like its long name"),
    ("name.forbidden", "object", "computed", "a name Win32 forbids"),
    ("name.surrogate_unpaired", "object", "computed", "a name holds an unpaired surrogate"),
    ("name.slash", "object", "computed", "a name of the file holds the unit 0x002F"),
    ("name.hardlinks", "object", "computed", "names that are not DOS names"),
    ("name.dollar", "object", "computed", "a name begins with $"),
    ("name.nonascii", "object", "computed", "a name has a character above U+007F"),
    ("index.block_size", "object", "read", "block size of the $I30 root"),
    ("index.size_differs", "object", "computed", "the root's block size differs from the boot sector's"),
    ("index.entries", "object", "computed", "entries of the $I30 tree"),
    ("index.case_pair", "object", "computed", "two names in one folder differ only in case"),
    ("index.dot_entry", "object", "computed", "an entry \".\" that refers to the folder"),
    ("index.free_blocks", "object", "computed", "allocated blocks the bitmap marks free"),
    ("index.stale_free", "object", "computed", "a free block that still holds INDX content"),
    ("index.stale_tail", "object", "computed", "non-zero bytes after a node's used size in a block"),
    ("index.name_across_stride", "object", "computed", "an entry lies across the last two bytes of a stride"),
    ("index.view_entries", "object", "computed", "entries of view indexes"),
    ("index.bitmap_nonresident", "object", "computed", "the $I30 bitmap is non-resident"),
    ("index.root_compressed", "object", "computed", "the $I30 root has a compression flag"),
    ("ea.need", "object", "computed", "an entry with NEED_EA"),
    ("ea.empty_between", "object", "computed", "an entry with an empty value between entries with values"),
    ("ea.nonresident", "object", "computed", "the $EA value is non-resident"),
    ("reparse.nonresident", "object", "computed", "the $REPARSE_POINT is non-resident"),
    ("reparse.cloud", "object", "computed", "a cloud files tag 0x9000N01A"),
    ("reparse.surrogate", "object", "computed", "the tag has the name surrogate bit"),
    ("reparse.third_party", "object", "computed", "a tag without the Microsoft bit"),
    ("wof.algorithm", "object", "read", "algorithm of a WOF reparse value: 0 XPRESS4K, 1 LZX, 2 XPRESS8K, 3 XPRESS16K"),
    ("wof.chunks", "object", "computed", "chunks of the WOF stream"),
    ("wof.raw_chunk", "object", "computed", "a chunk stored raw"),
    ("sec.sds_size", "object", "read", "bytes of $Secure:$SDS"),
    ("sec.sii_blocks", "object", "computed", "index blocks of $Secure:$SII"),
    ("sd.acl_slack", "object", "computed", "an ACL is larger than its header and ACEs"),
    ("sd.max_subauth", "object", "computed", "most sub-authorities of a SID"),
    ("sd.dacl", "object", "computed", "forms of DACL: absent, null, empty"),
    ("sd.ace_types", "object", "computed", "ACE types, as two hex digits"),
    ("usn.j_starts_hole", "object", "computed", "the $J stream begins with a hole"),
    # set only where true
    ("boot.record_clusters", "volume", "computed", "the file record size byte is a count of two clusters or more"),
    ("boot.hidden_sectors", "volume", "read", "the hidden sectors field, where it is not zero"),
    ("boot.past_32_bits", "volume", "computed", "total sectors is above 2^32"),
    ("boot.large_records", "volume", "computed", "file records are larger than 1024 bytes on 512-byte sectors"),
    ("vol.name_missing", "volume", "computed", "$Volume has no $VOLUME_NAME attribute"),
    ("mft.no_journal", "volume", "computed", "a 3.x volume whose $Extend names no $UsnJrnl"),
    ("mft.nameless_12_15", "volume", "computed", "records 12 to 15 are in use and have no $FILE_NAME"),
    ("mft.list_nonresident", "volume", "computed", "the attribute list of $MFT is non-resident"),
    ("mft.user_from_16", "volume", "computed", "records 16 to 23 that hold a file of a user's folder"),
    ("mft.root_sequence_5", "volume", "computed", "the root's record has sequence number 5 and entries name it so"),
    ("mft.old_records_in_31", "volume", "computed", "a 3.1 volume with records of both header forms, the one with the update sequence array at 0x2A and the later one"),
    ("mft.free_torn", "volume", "computed", "records not in use whose update sequence does not match"),
    ("log.tail_only", "volume", "computed", "log 1.1: a tail copy page holds records whose home page does not have them"),
    ("data.spare_clusters", "object", "computed", "unnamed $DATA, not sparse or compressed, has a whole cluster with non-zero bytes behind its end"),
    ("data.resident_odd", "object", "computed", "a resident unnamed $DATA whose size is no multiple of 8"),
    ("data.at_cluster_0", "object", "computed", "a run of the unnamed $DATA begins at cluster 0"),
    ("data.runs_past_16_bits", "object", "computed", "the unnamed $DATA has more than 65536 runs"),
    ("data.vcn_near_32_bits", "object", "computed", "the unnamed $DATA has clusters at a VCN within 65536 of 2^32"),
    ("data.property_streams", "object", "computed", "a stream name begins with U+0005"),
    ("data.stream_letter", "object", "computed", "a stream name has a letter above U+007F with two cases"),
    ("data.minus_one_whole", "object", "computed", "a stream whose only run comes to cluster -1"),
    ("data.ends_volume", "object", "computed", "the last run of the unnamed $DATA ends at the volume's last cluster"),
    ("data.empty_resident", "object", "computed", "a resident unnamed $DATA of size 0 whose value offset is the attribute's length"),
    ("ea.wsl_partial", "object", "computed", "the EAs hold $LXMOD and neither $LXUID nor $LXGID"),
    ("ea.with_reparse", "object", "computed", "$EA and $REPARSE_POINT in one file"),
    ("reparse.dots", "object", "computed", "a symbolic link whose target has the parts . and .."),
    ("reparse.unc", "object", "computed", "a symbolic link whose substitute name begins \\??\\UNC\\"),
    ("reparse.flag_alone", "object", "computed", "file attribute 0x400 and no $REPARSE_POINT"),
    ("reparse.entry_no_tag", "object", "computed", "a folder entry with the reparse attribute and 0 at byte 60 for a file with a $REPARSE_POINT"),
    ("reparse.entry_plain", "object", "computed", "a folder entry without the reparse attribute for a file with a $REPARSE_POINT"),
    ("reparse.cloud_whole", "object", "computed", "a cloud files tag and an unnamed $DATA without a hole"),
    ("reparse.value_zero", "object", "computed", "a non-resident $REPARSE_POINT whose clusters are all zero"),
    ("sec.id_past_16_bits", "object", "computed", "the security id is 65536 or more"),
    ("sec.none", "object", "computed", "a file with neither a security id nor a $SECURITY_DESCRIPTOR"),
    ("sec.dacl_near_64k", "object", "computed", "$SDS holds a descriptor of more than 60000 bytes"),
    ("sec.dacl_null_and_empty", "object", "computed", "$SDS holds descriptors with a null and with an empty DACL"),
    ("name.pairs_255", "object", "computed", "a name of 255 units with surrogate pairs"),
    ("name.path_deep", "object", "computed", "the path has more than 1000 parts"),
    ("name.dos_of_one_link", "object", "computed", "two long names or more and one DOS name"),
    ("name.normal_pair", "object", "computed", "two names in one folder that are equal after normalization"),
    ("index.block_split", "object", "computed", "a run of $INDEX_ALLOCATION begins inside an index block"),
    ("index.stale_reference", "object", "computed", "an entry of the folder whose sequence number is not the record's, which is in use"),
    ("list.first_of_one", "object", "computed", "the first piece of a split attribute is one cluster"),
    ("list.index_split", "object", "computed", "$INDEX_ALLOCATION is split over several attributes"),
    ("list.flagged", "object", "computed", "a resident $ATTRIBUTE_LIST with the encrypted or sparse flag"),
    ("list.stale_entry", "object", "computed", "a list entry whose record is in use and belongs to another file"),
    ("lznt.hole_opens_piece", "object", "computed", "a piece of a split compressed $DATA begins with the hole of a unit"),
    ("lznt.tail_not_zero", "object", "computed", "the last unit decodes to non-zero bytes behind the end of the data"),
    ("lznt.raw_short_chunk", "object", "computed", "a chunk stored uncompressed with fewer than 4096 bytes"),
    ("lznt.fills_clusters", "object", "computed", "the chunks of a compressed unit end exactly at its last stored cluster"),
    ("rec.full", "object", "computed", "the bytes in use of a record are its size"),
    ("rec.links_0", "object", "computed", "link count 0 in a named record in use"),
    ("rec.links_with_dos", "object", "computed", "the link count counts the DOS name beside two long names or more"),
    ("rec.deleted_held", "object", "computed", "a record in use below $Extend\\$Deleted"),
)]


def facts_md():
    rows = ["# NTFS facts", "",
            "Generated by `tools/corpus/common/tally.py facts-md --fs ntfs` from `VOCABULARY` in `tools/corpus/common/tally_ntfs.py`; do not edit by hand.", "",
            "| Fact | Scope | Source | Meaning |", "|---|---|---|---|"]
    rows += [f"| `{n}` | {scope} | {src} | {meaning.replace('|', ',')} |" for n, scope, src, meaning in VOCABULARY]
    return "\n".join(rows) + "\n"


def rawntfs():
    if "rawntfs" not in sys.modules:
        spec = importlib.util.spec_from_file_location("rawntfs", RAW)
        sys.modules["rawntfs"] = mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    return sys.modules["rawntfs"]


def text(b):
    return b.decode("utf-16-le", "replace")


def facts(disk):
    boot, broken = boot_facts(disk)
    try:
        v = rawntfs().Volume(str(disk))
    except (AssertionError, *READ_ERRORS) as e:
        return {"volume": dict(boot, **({"ntfs:vol.broken": sorted(broken)} if broken else {})), "objects": [], "errors": [f"rawntfs: {type(e).__name__}: {e}"]}
    errors, selfinc = [], []
    vol = dict(boot)
    vol.update(volume(v, errors))
    second(disk, vol, selfinc)
    objects, seen = [], set()
    ext = {}
    for n, r in v.recs.items():
        if r.magic == b"FILE" and r.in_use and r.base:
            ext.setdefault(r.base, []).append(r)
    ctx = guard(errors, "volume context", context, v) or {"entry": {}}
    guard(errors, "volume checks", volume_checks, v, vol, broken)
    if ctx.get("lost"):
        broken.add("NTFS-DMG-RECORD-014")
        vol["ntfs:index.lost_records"] = len(ctx["lost"])
    late = guard(errors, "later forms", later_volume, v, boot, vol) or {}
    numbers = sorted(v.files)
    if len(numbers) > MOST_OBJECTS:
        vol["ntfs:vol.not_shown"] = len(numbers) - MOST_OBJECTS
    for n in numbers[:MOST_OBJECTS]:
        try:
            o = entry(v, n, ext.get(n, []), errors)
        except READ_ERRORS as e:
            errors.append(f"record {n}: {type(e).__name__}: {e}")
            o = {"path": f"<{n}>", "ntfs:inode.number": n}
        if n == 5:
            o["path"] = "/"
        o["ntfs:inode.system"] = n < 24 or o["path"].startswith("/$Extend/")
        bad = set()
        guard(errors, f"record {n} forms", forms, v, n, o, ctx)
        for name in guard(errors, f"record {n} later forms", later_forms, v, n, o, ext.get(n, [])) or ():
            o["ntfs:" + name] = True
        for name in late.get(n, ()):
            o["ntfs:" + name] = True
        guard(errors, f"record {n} checks", record_checks, v, n, ext.get(n, []), o, ctx, bad)
        if o.get("ntfs:attr.unknown_type"):
            bad.add("NTFS-CHK-ATTR-004")
        if bad:
            o["ntfs:check.broken"] = sorted(bad)
        if o["path"] in seen:
            o["path"] = f"{o['path']}<{n}>"
        seen.add(o["path"])
        objects.append(o)
    if broken:
        vol["ntfs:vol.broken"] = sorted(broken)
    out = {"volume": vol, "objects": objects, "errors": errors}
    if selfinc:
        out["self_inconsistent"] = selfinc
    return out


def guard(errors, what, f, *args):
    """f(*args), and None with a line in `errors` where the bytes are too broken to be read that way."""
    try:
        return f(*args)
    except READ_ERRORS as e:
        errors.append(f"{what}: {type(e).__name__}: {e}")
        return None


def power(x):
    return x > 0 and not x & (x - 1)


def boot_facts(disk):
    """The boot sector's raw fields and the checks on them, without building the volume."""
    with open(disk, "rb") as f:
        b = f.read(512).ljust(512, b"\0")
        f.seek(0, 2)
        length = f.tell()
    out, broken = {}, set()
    sector, spc = U("<HB", b, 11)
    sectors, mft, mirror = U("<QQQ", b, 40)
    per = spc if spc <= 128 else 1 << (256 - spc)
    if b[3:11] == b"-FVE-FS-":     # a BitLocker volume: not this format (NTFS-CHK-BOOT-009), not a damaged NTFS boot sector
        broken.add("NTFS-CHK-BOOT-009")
    elif b[3:11] != b"NTFS    " or any(b[14:16]) or b[16] or any(b[17:21]) or any(b[22:24]) or any(b[32:36]):
        broken.add("NTFS-DMG-BOOT-007")
    if sector and length < sectors * sector:     # the image ends before the volume does (cause c)
        broken.add("NTFS-DMG-BOOT-008")
    if not (power(sector) and 256 <= sector <= 4096 and power(per) and sector * per <= 1 << 21):
        broken.add("NTFS-GRD-BOOT-005")
    cluster = sector * per
    sizes = []
    for c in (b[64], b[68]):
        c = c - 256 if c > 127 else c
        sizes.append(c * cluster if c > 0 else 1 << -c)
    if not all(power(x) and 512 <= x <= 4096 for x in sizes):
        broken.add("NTFS-GRD-BOOT-005")
    count = sectors // per if per else 0
    if not (0 < mft < count and 0 < mirror < count and mft != mirror):
        broken.add("NTFS-GRD-BOOT-006")
    out.update({"ntfs:boot.spc_byte": spc, "ntfs:boot.record_byte": b[64], "ntfs:boot.index_byte": b[68]})
    if sector:
        out["ntfs:boot.disk_tail"] = length // sector - sectors
    if per and cluster:
        out["ntfs:boot.sectors_odd"] = bool(sectors % per)
        out["ntfs:boot.index_small"] = sizes[1] < cluster
        out["ntfs:boot.index_over_cluster"] = sizes[1] > cluster
    return out, broken


def volume(v, errors):
    b = v.boot
    out = {"ntfs:boot.oem": b[3:11].decode("latin-1"), "ntfs:boot.sector_size": v.sector, "ntfs:boot.cluster_size": v.cluster,
           "ntfs:boot.sectors": v.sectors, "ntfs:boot.mft_cluster": v.mft, "ntfs:boot.mirror_cluster": v.mirror,
           "ntfs:boot.record_size": v.record, "ntfs:boot.index_size": v.index, "ntfs:boot.serial": "%016x" % U("<Q", b, 72)[0],
           "ntfs:boot.media": b[21], "ntfs:vol.version": v.version, "ntfs:vol.label": v.label,
           "ntfs:mft.records": v.mft_size // v.record, "ntfs:mft.in_use": len(v.files), "ntfs:mft.fragments": len(v.mft_runs)}
    if v.flags is not None:
        out["ntfs:vol.flags"], out["ntfs:vol.dirty"] = v.flags, bool(v.flags & 1)
    last = v.at(v.sectors * v.sector, 512)
    out["ntfs:boot.backup_differs"] = last != b
    bad = [f"record {n}" for n, r in sorted(v.recs.items()) if r.magic == b"BAAD" or (r.magic == b"FILE" and not r.fixed)]
    if bad:
        out["ntfs:mft.bad_records"] = bad[:1000]
    try:
        pages = v.log()
        out["ntfs:log.pages"] = pages
        good = [p for p in pages if isinstance(p, dict)]
        if good:
            out["ntfs:log.version"] = max(good, key=lambda p: p["lsn"])["version"]
            out["ntfs:log.clean"] = bool(v.clean())
            if not all(p["fixups"] for p in good):
                out["ntfs:log.fixup_wrong"] = True
    except (struct.error, IndexError, KeyError, ValueError) as e:
        errors.append(f"$LogFile: {type(e).__name__}: {e}")
    return out


def second(disk, vol, selfinc):
    """ntfsinfo -m beside our reading, when the pinned tool is at hand."""
    el = sys.modules.get("envlib")
    if not el or getattr(el, "FS", None) != "ntfs":
        return
    try:
        r = subprocess.run([el.tool("ntfsinfo"), "-m", "-f", str(disk)], capture_output=True, text=True, errors="replace",
                           env=el.tool_env(), timeout=600)
    except (el.Fatal, OSError, subprocess.TimeoutExpired):
        return
    for fact, pattern in (("ntfs:boot.cluster_size", r"Cluster Size:\s*(\d+)"), ("ntfs:boot.record_size", r"MFT Record Size:\s*(\d+)"),
                          ("ntfs:vol.version", r"Volume Version:\s*([\d.]+)")):
        m = re.search(pattern, r.stdout)
        if m and str(vol.get(fact)) != m[1]:
            selfinc.append({"path": "/", "what": f"{fact}: rawntfs {vol.get(fact)}, ntfsinfo {m[1]}"})


def entry(v, n, ext, errors):
    r, attrs = v.recs[n], v.files[n]
    paths = v.paths.get(n) or []
    path = "/" + paths[0] if paths else f"<{n}>"
    name = lambda a: TYPES.get(a.type, "0x%x" % a.type) + (":" + a.name if a.name else "")  # noqa: E731
    o = {"path": path, "ntfs:inode.number": n, "ntfs:inode.sequence": r.seq, "ntfs:inode.links": r.links, "ntfs:inode.used": r.used,
         "ntfs:inode.type": "dir" if r.folder else "file", "ntfs:inode.attrs": [name(a) for a in attrs]}
    if ext:
        o["ntfs:inode.extensions"] = len(ext)
    if any(x.magic == b"FILE" and not x.fixed for x in [r, *ext]):
        o["ntfs:inode.fixup_wrong"] = True
    links = v.links.get(n) or []
    if links:
        o["ntfs:inode.names"] = [f"{ns}:{x}" for _, ns, x in links]
        o["ntfs:name.spaces"] = sorted({ns for _, ns, _ in links})
        o["ntfs:name.longest"] = max(len(x.encode("utf-16-le", "surrogatepass")) // 2 for _, _, x in links)
    listed = []
    for a in attrs:
        x = {"type": "0x%x" % a.type, "name": a.name, "resident": not a.nonresident, "flags": a.flags}
        if a.nonresident:
            x.update(vcn=a.vcn, unit=a.unit, runs=[list(q) for q in a.runs[:MOST_RUNS]])
            if not a.vcn:
                x.update(size=a.size, alloc=a.alloc, valid=a.valid)
        else:
            x["size"] = a.size
        listed.append(x)
    o["ntfs:attr.list"] = listed
    for a in v.attrs(n, 0x10):
        if not a.nonresident and len(a.data) >= 36:
            o["ntfs:si.size"], o["ntfs:si.attributes"] = a.size, U("<I", a.data, 32)[0]
            if a.size >= 72:
                o["ntfs:si.security_id"] = U("<I", a.data, 52)[0]
    if v.attrs(n, 0x50):
        o["ntfs:sd.own"] = True
    data = v.attrs(n, 0x80, "")
    if data:
        a = data[0]
        runs = [q for p in data for q in p.runs]
        o.update({"ntfs:data.resident": not a.nonresident, "ntfs:data.size": a.size, "ntfs:data.flags": a.flags})
        if a.nonresident:
            o.update({"ntfs:data.alloc": a.alloc, "ntfs:data.valid_length": a.valid, "ntfs:data.runs": len(runs),
                      "ntfs:data.sparse": any(lcn is None for _, lcn in runs), "ntfs:data.compression_unit": a.unit})
    streams = sorted({a.name for a in v.attrs(n, 0x80) if a.name})
    if streams:
        o["ntfs:data.streams"] = streams
    index(v, n, o, errors)
    for a in v.attrs(n, 0xC0)[:1]:
        d = v.content([a]) if not a.nonresident else v.read(a.runs, min(a.size, 16384))
        if len(d) >= 4:
            o["ntfs:reparse.tag"] = "0x%08x" % U("<I", d)[0]
    eas = v.attrs(n, 0xE0)
    if eas:
        d, at, names = v.content(eas), 0, []
        while at + 8 <= len(d):
            nxt, _, ln, _ = U("<IBBH", d, at)
            names.append(d[at + 8:at + 8 + ln].decode("latin-1"))
            if not nxt:
                break
            at += nxt
        o["ntfs:ea.names"] = names
    for a in v.attrs(n, 0x40)[:1]:
        o["ntfs:objectid.length"] = a.size
    return o


def index(v, n, o, errors):
    roots = v.attrs(n, 0x90)
    if not roots:
        return
    o["ntfs:index.names"] = sorted(a.name for a in roots)
    root = next((a for a in roots if a.name == "$I30"), None)
    alloc = v.attrs(n, 0xA0, "$I30")
    if not root or root.nonresident:
        return
    size = U("<I", root.data, 8)[0]
    blocks = b""
    if alloc and alloc[0].nonresident and size:
        blocks = v.read([q for p in alloc for q in p.runs], min(alloc[0].size, 1 << 26))
        o["ntfs:index.blocks"] = alloc[0].size // size
    cooked = {}
    for at in range(0, len(blocks) - size + 1, size) if size else []:
        b = bytearray(blocks[at:at + size])
        if b[:4] != b"INDX":
            continue
        if not v.unfix(b):
            o["ntfs:index.fixup_wrong"] = True
        cooked[at] = b
    unit = v.cluster if size >= v.cluster else 512
    node, depth = root.data[16:], 1
    while len(node) >= 16 and node[12] & 1 and depth < 32:
        first = U("<I", node, 0)[0]
        length, _, flags = U("<HHH", node, first + 8)
        if not flags & 1 or length < 24:
            break
        child = cooked.get(U("<Q", node, first + length - 8)[0] * unit)
        if child is None:
            errors.append(f"record {n}: an index child that is no INDX block")
            break
        node, depth = bytes(child[24:]), depth + 1
    o["ntfs:index.depth"] = depth


# ---------------------------------------------------------------- what the forms and the checks are read from

def raw_attrs(rec):
    """(offset, type, length) of every attribute header of a record as the bytes lay them out, and how the walk ended:
    "end" (the marker), "used" (no marker before the used size) or "bad" (a header that does not fit)."""
    b, o, out = rec.b, rec.first, []
    stop = min(rec.used, len(b))
    while True:
        if o + 4 > stop:
            return out, "used"
        t = U("<I", b, o)[0]
        if t == 0xFFFFFFFF:
            return out, "end"
        if o + 8 > stop:
            return out, "bad"
        n = U("<I", b, o + 4)[0]
        if n < 16 or o + n > len(b):
            return out + [(o, t, n)], "bad"
        out.append((o, t, n))
        o += n


def node_entries(data, base):
    """(entries, header) of the index node whose header is at `base`: entries are dicts, up to the last one or the first broken one."""
    off, used, alloc, flags = U("<IIIB", data, base)
    out, at = [], base + off
    end = min(base + used, len(data))
    while at + 16 <= end:
        ref, size, klen, fl = U("<QHHH", data, at)
        e = {"at": at, "size": size, "klen": klen, "flags": fl, "ref": ref, "key": data[at + 16:at + 16 + klen], "whole": data[at:at + size],
             "broken": size < 16 or at + size > end}
        out.append(e)
        if e["broken"] or fl & 2:
            if not e["broken"] and fl & 1:
                e["vcn"] = U("<Q", data, at + size - 8)[0]
            break
        if fl & 1:
            e["vcn"] = U("<Q", data, at + size - 8)[0]
        at += size
    return out, (off, used, alloc, flags)


class Index:
    def __init__(self, v, n, name):
        self.v, self.n, self.name = v, n, name
        roots = v.attrs(n, 0x90, name)
        self.root = roots[0].data if roots and not roots[0].nonresident else None
        self.alloc = v.attrs(n, 0xA0, name)
        self.bitmap = v.attrs(n, 0xB0, name)
        self.size = U("<I", self.root, 8)[0] if self.root and len(self.root) >= 32 else 0
        self.size = self.size if 256 <= self.size <= 1 << 16 else 0
        self.unit = v.cluster if self.size >= v.cluster else 512
        data = b""
        if self.alloc and self.alloc[0].nonresident and self.size:
            data = v.read([q for p in self.alloc for q in p.runs], min(self.alloc[0].size, 1 << 26))
        self.raw = {at: bytes(data[at:at + self.size]) for at in range(0, len(data) - self.size + 1, self.size)} if self.size else {}
        self.cooked, self.fixed = {}, {}
        for at, b in self.raw.items():
            if b[:4] == b"INDX":
                c = bytearray(b)
                self.fixed[at] = v.unfix(c)
                self.cooked[at] = bytes(c)
        bits = v.content(self.bitmap) if self.bitmap else b""
        self.used = {i * self.size for i in range(len(bits) * 8) if bits[i // 8] >> (i % 8) & 1 and i * self.size < len(data)}

    def walk(self):
        """(entries in key order, problems): problems is a set of "node", "vcn", "child" and "entry"."""
        out, bad, seen = [], set(), set()

        def node(data, base, depth):
            entries, (off, used, alloc, flags) = node_entries(data, base)
            if off < 16 or off > used or used > alloc or off % 8 or base + alloc > len(data):
                bad.add("node")
            if base == 16 and (used % 8 or alloc % 8):
                bad.add("node")
            if base == 24 and alloc != self.size - 24:
                bad.add("node")
            if not entries or not entries[-1]["flags"] & 2:
                bad.add("entry")
            for e in entries:
                last = e["flags"] & 2
                if e["broken"] or e["size"] % 8 or (not last and 16 + e["klen"] > e["size"]) or (last and e["klen"]):
                    bad.add("entry")
                if bool(e["flags"] & 1) != bool(flags & 1) or (e["flags"] & 1 and e["size"] < 24):
                    bad.add("entry")
                if e["broken"]:
                    continue
                if "vcn" in e and depth < 32:
                    at = e["vcn"] * self.unit
                    if at not in self.cooked or at not in self.used or at in seen:
                        bad.add("child")
                    else:
                        seen.add(at)
                        if U("<Q", self.cooked[at], 16)[0] != e["vcn"]:
                            bad.add("vcn")
                        node(self.cooked[at], 24, depth + 1)
                if not last:
                    out.append(e)

        if self.root and len(self.root) >= 32:
            node(self.root, 16, 0)
        return out, bad


def context(v):
    """What needs the whole volume: the folder entries' copies by record."""
    ctx = {"entry": {}, "lost": set()}
    for n in sorted(v.files)[:MOST_OBJECTS]:
        try:
            if v.attrs(n, 0x90, "$I30"):
                for e in Index(v, n, "$I30").walk()[0]:
                    entry_facts(v, e, ctx)
                    ref = e["ref"] & 0xFFFFFFFFFFFF       # a user record that is zero in every byte, named by a folder (NTFS-DMG-RECORD-014)
                    if ref >= 24 and ref not in v.files and ref in v.recs and v.recs[ref].magic != b"FILE" and not any(v.recs[ref].b):
                        ctx["lost"].add(ref)
        except READ_ERRORS:
            pass
    return ctx


def entry_facts(v, e, ctx):
    """entry.ea_size and entry.stale: the folder entry's copy beside the record's $STANDARD_INFORMATION and $DATA."""
    k, ref = e["key"], e["ref"] & 0xFFFFFFFFFFFF
    if len(k) < 66 or ref not in v.files:
        return
    facts_ = ctx["entry"].setdefault(ref, {})
    flags, extra = U("<II", k, 56)
    if not flags & 0x400 and extra & 0xFFFF:
        facts_["ntfs:entry.ea_size"] = extra & 0xFFFF
    si = v.attrs(ref, 0x10)
    if not si or si[0].nonresident or len(si[0].data) < 36:
        return
    stale = k[8:40] != si[0].data[:32] or (flags & 0x27) != (U("<I", si[0].data, 32)[0] & 0x27)
    data = v.attrs(ref, 0x80, "")
    if data and k[65] != 2:
        stale |= U("<Q", k, 48)[0] != data[0].size
    if stale:
        facts_["ntfs:entry.stale"] = True


def volume_checks(v, vol, broken):
    """The checks of volume-wide structures (vol.broken) and the volume facts that need them."""
    recs = v.recs
    count = v.mft_size // v.record
    d0 = next((a for a in v.files.get(0, []) if a.type == 0x80 and not a.name and not a.vcn), None)
    if d0:
        valid = d0.valid // v.record
        vol["ntfs:mft.stale_past_valid"] = any(recs[n].magic == b"FILE" for n in range(valid, count) if n in recs)
        maps = v.attrs(0, 0xB0, "")
        bits = v.content(maps) if maps else b""
        if any(r.magic == b"FILE" and r.in_use and n < valid and not (n // 8 < len(bits) and bits[n // 8] >> (n % 8) & 1) for n, r in recs.items()):
            broken.add("NTFS-DMG-MFT-010")
    if any(recs.get(n) is None or recs[n].magic != b"FILE" or not recs[n].fixed for n in range(4)):
        broken.add("NTFS-DMG-MFT-008")
    listed = v.attrs(0, 0x20) if 0 in v.files else []
    vol["ntfs:mft.list"] = bool(listed)
    if listed:
        known = sum(c for c, _ in next(a for a in recs[0].attrs if a.type == 0x80 and not a.name).runs)
        for typ, name, vcn, ref, _ in v.list_entries(v.content(listed)):
            if typ == 0x80 and not name and vcn:
                if (ref + 1) * v.record > known * v.cluster:
                    broken.add("NTFS-GRD-MFT-009")
                known += sum(c for a in v.load(ref).attrs if a.type == 0x80 and a.vcn == vcn for c, _ in a.runs)
    at, split = 0, False
    for c, _ in v.mft_runs:
        at += c * v.cluster
        split |= bool(at % v.record and at < v.mft_size)
    vol["ntfs:mft.split_records"] = split
    vol["ntfs:mft.freed_with_data"] = sum(1 for r in recs.values() if r.magic == b"FILE" and not r.in_use and {0x30, 0x80} <= {a.type for a in r.attrs})
    vol["ntfs:mft.zero_16_23"] = sum(1 for n in range(16, 24) if n in recs and not any(recs[n].b))
    vol["ntfs:mft.user_16_23"] = sum(1 for n in range(16, 24) if n in v.links and v.links[n][0][0] != 11)
    vol["ntfs:mft.extend"] = 11 in v.files and recs[11].folder
    table = v.attrs(4, 0x80, "") if 4 in v.files else []
    if table:
        a = table[0]
        vol["ntfs:mft.attrdef_size"] = a.size
        d = v.content(table) if a.size <= 1 << 20 else b""
        if not (a.size >= 160 and a.size % 160 == 0 and len(d) >= 132 and U("<I", d, 128)[0] == 0x10):
            broken.add("NTFS-GRD-NAME-015")
    else:
        broken.add("NTFS-GRD-NAME-015")
    up = v.attrs(10, 0x80, "") if 10 in v.files else []
    if not up or up[0].size != 131072:
        broken.add("NTFS-GRD-NAME-015")
    mirror = v.attrs(1, 0x80, "") if 1 in v.files else []
    if mirror and mirror[0].nonresident:
        runs = mirror[0].runs
        if not runs or runs[0][1] != v.mirror:
            broken.add("NTFS-GRD-BOOT-006")
        copy, first = v.read(runs, 4 * v.record), v.read(v.mft_runs, 4 * v.record)
        differs = [str(n) for n in range(len(copy) // v.record) if copy[n * v.record:(n + 1) * v.record] != first[n * v.record:(n + 1) * v.record]]
        if differs:
            vol["ntfs:mft.mirror_differs"] = differs
            if "3" in differs:
                broken.add("NTFS-DMG-MFT-006")
    for a in v.attrs(3, 0x60) if 3 in v.files else []:
        if a.nonresident or a.size % 2 or a.size > 256 or len(a.data) != a.size:
            broken.add("NTFS-GRD-VOLUME-006")
    vol["ntfs:vol.label_units"] = len(v.label.encode("utf-16-le", "surrogatepass")) // 2
    vol["ntfs:vol.label_nonascii"] = any(ord(c) > 127 for c in v.label)
    logfile(v, vol, broken)


def logfile(v, vol, broken):
    a = v.attrs(2, 0x80, "") if 2 in v.files else []
    if not a:
        return
    size = a[0].size
    data = v.read([q for p in a for q in p.runs], min(size, 1 << 27))
    if not data:
        return
    vol["ntfs:log.empty"] = data[:8192] == b"\xff" * len(data[:8192])
    if data == b"\xff" * len(data):
        return
    page = U("<I", data, 16)[0]
    page = page if power(page) and 512 <= page <= 65536 else 4096
    good = []
    for i, at in enumerate((0, page)):
        b = bytearray(data[at:at + page])
        magic = bytes(b[:4])
        if magic not in (b"RSTR", b"CHKD") or len(b) < 64:
            continue
        if magic == b"CHKD":
            vol["ntfs:log.chkd"] = True
        usa, n = U("<HH", b, 4)
        chkdsk, sys_page, log_page, ra, minor, major = U("<QIIHhh", b, 8)
        fixed = v.unfix(b) if n else magic == b"CHKD"
        if not (power(sys_page) and sys_page >= 512 and sys_page == log_page and (major, minor) in ((1, 1), (2, 0)) and ra % 8 == 0
                and ra >= usa + 2 * n and ra + 48 <= len(b) and not (magic == b"RSTR" and chkdsk) and fixed):
            continue
        lsn, clients, free, used, flags, bits, _, client_off, l_size = U("<QHHHHIHHQ", b, ra)
        rec_len, data_off = U("<HH", b, ra + 36)
        good.append((i, lsn, bits, data_off, page, (major, minor)))
        array = ra + client_off
        ok = (client_off % 8 == 0 and array % 512 <= 510 and array + 0xA0 * clients <= len(b) and rec_len % 8 == 0 and data_off % 8 == 0
              and bits == 67 - l_size.bit_length() and l_size <= size)
        for head in (free, used):
            seen = set()
            if ok and head != 0xFFFF and (head >= clients or U("<H", b, array + 0xA0 * head + 16)[0] != 0xFFFF):
                ok = False
            while head != 0xFFFF and ok:
                if head >= clients or head in seen:
                    ok = False
                    break
                seen.add(head)
                head = U("<H", b, array + 0xA0 * head + 18)[0]
        if not ok:
            broken.add("NTFS-GRD-LOG-007")
    if not good:
        return
    best = max(good, key=lambda g: g[1])
    vol["ntfs:log.current_page"] = best[0]
    if not v.clean():
        log_records(v, vol, data, best, broken)


def log_records(v, vol, data, best, broken):
    """The records of the record pages: one is found where an 8-aligned LSN names its own place."""
    _, _, bits, data_off, page, version = best
    if not 3 < bits < 64:
        return
    ops, records, multi, torn, open_tx, found = set(), 0, False, False, set(), []
    for at in range(4 * page, len(data) - page + 1, page):
        if data[at:at + 4] != b"RCRD":
            continue
        b = bytearray(data[at:at + page])
        if not v.unfix(b):
            torn = True
        for o in range(data_off or 64, page - 48 + 1, 8):
            lsn = U("<Q", b, o)[0]
            if not lsn or ((lsn << bits) & 0xFFFFFFFFFFFFFFFF) >> (bits - 3) != at + o:
                continue
            clen, rtype, tx, fl = U("<I", b, o + 24)[0], U("<I", b, o + 32)[0], U("<I", b, o + 36)[0], U("<H", b, o + 40)[0]
            records += 1
            multi |= bool(fl & 1)
            if rtype == 1 and clen >= 32 and o + 80 <= page:
                redo, undo, redo_off, redo_len, undo_off, undo_len = U("<HHHHHH", b, o + 48)
                ops.add("%02x" % redo)
                found.append((lsn, tx, redo))
                # Windows writes records whose redo data is left out (flags 6, redo_off at the end), and a compensation record
                # (undo 1) has no undo data: neither length is bounded by the client data then
                redo_ok = redo_off + redo_len <= clen or (fl & 6 == 6 and redo_off == clen)
                undo_ok = undo == 0x01 or undo_off + undo_len <= clen
                if not (tx >= 24 and (tx - 24) % 40 == 0 and redo_off % 8 == 0 and undo_off % 8 == 0 and redo_ok and undo_ok
                        and redo <= 0x25 and undo <= 0x25) or (not fl & 1 and o + 48 + clen > page):
                    broken.add("NTFS-GRD-LOG-008")
    for _, tx, redo in sorted(found):
        if redo in (0x1A, 0x1B):
            open_tx.discard(tx)
        elif redo not in (0x00, 0x1C, 0x1D, 0x1E, 0x1F, 0x20):
            open_tx.add(tx)
    vol.update({"ntfs:log.records": records, "ntfs:log.ops": sorted(ops), "ntfs:log.multi_page": multi, "ntfs:log.page_torn": torn,
                "ntfs:log.open_transaction": bool(open_tx), "ntfs:log.tail_newer": version == (1, 1) and tail_newer(v, data, page)})


def tail_newer(v, data, page):
    """Log 1.1: pages 2 and 3 are tail copies; offset 8 names the home page, offset 32 is the last end LSN of the page."""
    def rcrd(at):
        b = bytearray(data[at:at + page])
        return b if len(b) == page and b[:4] == b"RCRD" and v.unfix(b) else None

    for at in (2 * page, 3 * page):
        tail = rcrd(at)
        if tail is None:
            continue
        home = U("<Q", tail, 8)[0]
        if home % page or not 4 * page <= home <= len(data) - page:
            continue
        # a home page that is torn still has its header in the first sector; one that was never written holds no LSN
        head = data[home:home + page]
        if U("<Q", tail, 32)[0] > (U("<Q", head, 32)[0] if head[:4] == b"RCRD" else 0):
            return True
    return False


# ---------------------------------------------------------------- the forms of one object

SI_FLAGS = {0x1: "readonly", 0x2: "hidden", 0x4: "system", 0x100: "temporary", 0x200: "sparse", 0x400: "reparse", 0x800: "compressed",
            0x1000: "offline", 0x2000: "not_indexed", 0x4000: "encrypted", 0x80000: "pinned", 0x100000: "unpinned"}
EPOCH_1970, END_2038 = 116444736000000000, 137919572470000000


def forms(v, n, o, ctx):
    """The facts of one object that show a case's form."""
    rec, attrs = v.recs[n], v.files[n]
    o["ntfs:attr.types"] = sorted({"0x%x" % a.type for a in attrs})
    if any(a.type not in TYPES for a in attrs):
        o["ntfs:attr.unknown_type"] = True
    if any(a.name and not a.nonresident and a.type != 0x90 for a in attrs):
        o["ntfs:attr.named_resident"] = True
    if any(a.name and a.nonresident and a.type == 0x80 for a in attrs):
        o["ntfs:attr.named_nonresident"] = True
    run_facts(v, attrs, o)
    data_facts(v, n, o)
    record_facts(rec, o)
    si_facts(v, n, o)
    name_facts(v, n, o)
    list_facts(v, n, o)
    index_facts(v, n, o)
    ea_facts(v, n, o)
    reparse_facts(v, n, o)
    security_facts(v, n, o)
    o.update(ctx["entry"].get(n, {}))


def minus_one(raw):
    """Whether an offset of the non-resident attribute `raw` comes to cluster -1. From the run list itself: a reader's decoded
    runs give that run as a hole."""
    at, lcn = U("<H", raw, 32)[0], 0
    while at < len(raw) and raw[at]:
        ln, off = raw[at] & 15, raw[at] >> 4
        if off:
            lcn += int.from_bytes(raw[at + 1 + ln:at + 1 + ln + off], "little", signed=True)
            if lcn == -1:
                return True
        at += 1 + ln + off
    return False


def run_facts(v, attrs, o):
    widths, back, hole, top = set(), False, False, 0
    for a in attrs:
        if not a.nonresident:
            continue
        at = U("<H", a.raw, 32)[0]
        while at < len(a.raw) and a.raw[at]:
            ln, off = a.raw[at] & 15, a.raw[at] >> 4
            widths.update(str(w) for w in (ln, off) if w)
            at += 1 + ln + off
        last, gap = None, False
        for c, lcn in a.runs:
            if lcn is None:
                gap = last is not None
                continue
            back |= last is not None and lcn < last
            hole |= gap
            last, gap = lcn, False
            top = max(top, (lcn + c) * v.cluster)
    if widths:
        o.update({"ntfs:run.widths": sorted(widths), "ntfs:run.backwards": back, "ntfs:run.hole_between": hole, "ntfs:run.max_byte": top,
                  "ntfs:run.minus_one": any(minus_one(a.raw) for a in attrs if a.nonresident)})


def data_facts(v, n, o):
    data = v.attrs(n, 0x80, "")
    every = v.attrs(n, 0x80)
    if data:
        a = data[0]
        o.update({"ntfs:data.unnamed": True, "ntfs:data.compressed": bool(a.flags & 0xFF), "ntfs:data.sparse_flag": bool(a.flags & 0x8000),
                  "ntfs:data.encrypted": bool(a.flags & 0x4000)})
        if a.nonresident:
            o["ntfs:data.nonresident_empty"] = a.size == 0
            o["ntfs:data.valid_short"] = a.valid < a.size
    names = {a.name for a in every if a.name}
    if len({x.upper() for x in names}) < len(names):
        o["ntfs:data.streams_case_pair"] = True
    if any(x != x.upper() and x != x.lower() for x in names):
        o["ntfs:data.streams_mixed_case"] = True
    heads = [a for a in every if not a.vcn and a.nonresident]
    if len({(bool(a.flags & 0xFF), bool(a.flags & 0x8000)) for a in heads}) > 1:
        o["ntfs:data.streams_differ"] = True
    for name in ["", *sorted(names)]:
        parts = v.attrs(n, 0x80, name)
        if parts and parts[0].nonresident and parts[0].flags & 0xFF:
            compression_facts(v, parts, o)
    j = v.attrs(n, 0x80, "$J")
    if j and j[0].nonresident and j[0].runs and j[0].runs[0][1] is None:
        o["ntfs:usn.j_starts_hole"] = True


def units_of(parts):
    """(units, run over a unit boundary): per compression unit of 16 clusters the list of (count, lcn or None)."""
    units, over, at = {}, False, 0
    for c, lcn in (q for p in parts for q in p.runs):
        if at + c > 1 << 20:
            break
        if lcn is not None and at // 16 != (at + c - 1) // 16:
            over = True
        while c:
            take = min(c, 16 - at % 16)
            units.setdefault(at // 16, []).append((take, lcn))
            lcn = None if lcn is None else lcn + take
            at, c = at + take, c - take
    return units, over


def chunk(b, at, stats):
    """(stored bytes, decoded bytes) of one LZNT1 chunk, or None at the end of the unit's data."""
    if at + 2 > len(b):
        return None
    h = U("<H", b, at)[0]
    if not h:
        return None
    size = (h & 0xFFF) + 3
    if (h >> 12) & 7 != 3 or at + size > len(b):
        return None
    if not h & 0x8000:
        stats["raw"] = True
        return size, size - 2
    p, i, stop = 0, at + 2, at + size
    while i < stop:
        flags, i = b[i], i + 1
        for bit in range(8):
            if i >= stop:
                break
            if not flags >> bit & 1:
                p, i = p + 1, i + 1
                continue
            if i + 2 > stop:
                return size, p
            tok, i = U("<H", b, i)[0], i + 2
            shift, x = 0, p - 1
            while x >= 0x10:
                x, shift = x >> 1, shift + 1
            length, offset = (tok & (0xFFF >> shift)) + 3, (tok >> (12 - shift)) + 1
            stats["long"] |= offset > 16
            p += length
    return size, p


def compression_facts(v, parts, o):
    units, over = units_of(parts)
    count = {"compressed": 0, "raw": 0, "hole": 0}
    stats = {"raw": False, "long": False}
    split = short = False
    for _, runs in sorted(units.items())[:4096]:
        held = sum(c for c, lcn in runs if lcn is not None)
        split |= sum(1 for _, lcn in runs if lcn is not None) > 1
        if not held:
            count["hole"] += 1
            continue
        if held >= 16:
            count["raw"] += 1
            continue
        count["compressed"] += 1
        if v.cluster > 4096:
            continue
        b = v.read([q for q in runs if q[1] is not None], held * v.cluster)
        at = 0
        while True:
            r = chunk(b, at, stats)
            if r is None:
                break
            at, short = at + r[0], short or r[1] < 4096
    for k, x in (("compressed_units", count["compressed"]), ("raw_units", count["raw"]), ("hole_units", count["hole"]), ("unit_split", split),
                 ("run_over_units", over), ("raw_chunk", stats["raw"]), ("short_chunk", short), ("long_backrefs", stats["long"])):
        o["ntfs:lznt." + k] = max(x, o.get("ntfs:lznt." + k, x))


def record_facts(rec, o):
    o["ntfs:rec.usa_count"] = rec.fix_n
    if rec.fix_at == 0x2A:
        o["ntfs:rec.old_header"] = True
    bits = ["0x%x" % (1 << i) for i in range(2, 16) if rec.flags >> i & 1]
    if bits:
        o["ntfs:rec.flag_bits"] = bits
    for at, _, _ in raw_attrs(rec)[0]:
        if at + 24 > len(rec.b) or rec.b[at + 8]:
            continue
        z, vo = U("<IH", rec.b, at + 16)
        first, last = at + vo, at + vo + z
        if z and any(first < s + 2 and last > s for s in range(510, len(rec.b), 512)):
            o["ntfs:rec.value_across_stride"] = True


def si_facts(v, n, o):
    a = v.attrs(n, 0x10)
    if not a or a[0].nonresident or len(a[0].data) < 36:
        return
    d = a[0].data
    times, flags = U("<QQQQ", d), U("<I", d, 32)[0]
    o["ntfs:si.flags"] = [x for bit, x in SI_FLAGS.items() if flags & bit]
    o.update({"ntfs:si.encrypted": bool(flags & 0x4000), "ntfs:si.directory_bit": bool(flags & 0x10), "ntfs:si.times_distinct": len(set(times)) == 4,
              "ntfs:si.created_after_modified": times[0] > times[1], "ntfs:si.subsecond": any(t % 10000000 for t in times),
              "ntfs:si.time_odd": any(t < EPOCH_1970 or t > END_2038 for t in times)})


def name_facts(v, n, o):
    links = v.links.get(n) or []
    if not links:
        return
    names = [x for _, _, x in links]
    longs = [x for _, ns, x in links if ns != 2]
    dos = [x for _, ns, x in links if ns == 2]
    o["ntfs:name.hardlinks"] = len(longs)
    if dos and longs and not any(d.split(".")[0][:2] == x.replace(" ", "").replace(".", "").upper()[:2] for d in dos for x in longs):
        o["ntfs:name.alias_unrelated"] = True
    reserved = re.compile(r"(?i)^(CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])(\..*)?$")
    if n != 5 and any(x.endswith((".", " ")) or reserved.match(x) or any(c in '"*:<>?|\\' or ord(c) < 32 for c in x) for x in longs):
        o["ntfs:name.forbidden"] = True
    if any(0xD800 <= ord(c) <= 0xDFFF for x in names for c in x):
        o["ntfs:name.surrogate_unpaired"] = True
    if any("/" in x for x in names):
        o["ntfs:name.slash"] = True
    if any(x.startswith("$") for x in names):
        o["ntfs:name.dollar"] = True
    if any(ord(c) > 127 for x in names for c in x):
        o["ntfs:name.nonascii"] = True


def list_of(v, n):
    a = v.attrs(n, 0x20)
    if not a:
        return None, b""
    if a[0].size > 1 << 20:
        return a[0], b""
    return a[0], v.content(a)


def list_facts(v, n, o):
    a, data = list_of(v, n)
    if not a:
        return
    o["ntfs:list.nonresident" if a.nonresident else "ntfs:list.resident"] = True
    entries = list(v.list_entries(data))
    lengths, at = set(), 0
    while at + 26 <= len(data):
        ln = U("<H", data, at + 4)[0]
        if ln < 26:
            break
        lengths.add(ln)
        at += ln
    o["ntfs:list.entry_lengths"] = len(lengths)
    pieces = {}
    for typ, name, vcn, ref, _ in entries:
        pieces.setdefault((typ, name), []).append((vcn, ref))
    split = max((len(x) for x in pieces.values() if any(vcn for vcn, _ in x)), default=0)
    if split:
        o["ntfs:list.split"] = split
    if any(len({ref for t, _, vcn, ref, _ in entries if t == typ and not vcn}) > 1 for typ in (0x30, 0x80)):
        o["ntfs:list.same_type_many"] = True


def index_facts(v, n, o):
    for a in v.attrs(n, 0x90):
        x = Index(v, n, a.name)
        if x.root is None or len(x.root) < 32:
            continue
        entries, _ = x.walk()
        free = [b for at, b in x.raw.items() if at not in x.used]
        for at, data in x.cooked.items():
            if at not in x.used:
                continue
            used, alloc = U("<II", data, 28)
            if any(data[24 + used:24 + alloc]):
                o["ntfs:index.stale_tail"] = True
            for e in node_entries(data, 24)[0]:
                if not e["flags"] & 2 and any(e["at"] < s + 2 and e["at"] + e["size"] > s for s in range(510, x.size, 512)):
                    o["ntfs:index.name_across_stride"] = True
        if a.name != "$I30":
            o["ntfs:index.view_entries"] = o.get("ntfs:index.view_entries", 0) + len(entries)
            if a.name == "$SII":
                o["ntfs:sec.sii_blocks"] = len(x.used)
            continue
        o.update({"ntfs:index.block_size": x.size, "ntfs:index.size_differs": x.size != v.index, "ntfs:index.entries": len(entries),
                  "ntfs:index.free_blocks": len(free)})
        if any(b[:4] == b"INDX" and any(b[64:]) for b in free):
            o["ntfs:index.stale_free"] = True
        if x.bitmap and x.bitmap[0].nonresident:
            o["ntfs:index.bitmap_nonresident"] = True
        if a.flags & 0xFF:
            o["ntfs:index.root_compressed"] = True
        names = []
        for e in entries:
            k = e["key"]
            if len(k) >= 66:
                name = k[66:66 + 2 * k[64]].decode("utf-16-le", "surrogatepass")
                if name == "." and e["ref"] & 0xFFFFFFFFFFFF == n:
                    o["ntfs:index.dot_entry"] = True
                if k[65] != 2:
                    names.append(name)
        if len({x.upper() for x in names}) < len(set(names)):
            o["ntfs:index.case_pair"] = True


def ea_facts(v, n, o):
    a = v.attrs(n, 0xE0)
    if not a:
        return
    o["ntfs:ea.nonresident"] = bool(a[0].nonresident)
    d, at, empty = v.content(a), 0, []
    while at + 8 <= len(d):
        nxt, flags, _, vlen = U("<IBBH", d, at)
        empty.append(not vlen)
        if flags & 0x80:
            o["ntfs:ea.need"] = True
        if not nxt:
            break
        at += nxt
    if any(empty[i] and False in empty[:i] and False in empty[i + 1:] for i in range(len(empty))):
        o["ntfs:ea.empty_between"] = True


def reparse_value(v, n):
    a = v.attrs(n, 0xC0)
    if not a:
        return None, b""
    a = a[0]
    return a, v.content([a]) if not a.nonresident else v.read(a.runs, min(a.size, 16384 + 64))


def reparse_facts(v, n, o):
    a, d = reparse_value(v, n)
    if not a or len(d) < 8:
        return
    tag = U("<I", d)[0]
    o.update({"ntfs:reparse.nonresident": bool(a.nonresident), "ntfs:reparse.cloud": tag & 0xFFFF0FFF == 0x9000001A,
              "ntfs:reparse.surrogate": bool(tag & 0x20000000), "ntfs:reparse.third_party": not tag & 0x80000000})
    if tag == 0x80000017 and len(d) >= 24:
        o["ntfs:wof.algorithm"] = U("<I", d, 20)[0]
        wof_facts(v, n, o, set())


def wof_facts(v, n, o, broken):
    _, d = reparse_value(v, n)
    version, provider, pver, algorithm = U("<IIII", d, 8)
    if version != 1 or provider not in (1, 2):
        broken.add("NTFS-CHK-WOF-006")
    if provider != 2:
        return
    if pver != 1 or algorithm > 3:
        broken.add("NTFS-CHK-WOF-006")
        return
    data, stream = v.attrs(n, 0x80, ""), v.attrs(n, 0x80, "WofCompressedData")
    if not data or not stream or data[0].size > 1 << 34:
        return
    size = data[0].size
    csize = (4096, 32768, 8192, 16384)[algorithm]
    chunks = (size + csize - 1) // csize
    o["ntfs:wof.chunks"] = chunks
    width = 8 if size >= 1 << 32 else 4
    table = max(chunks - 1, 0) * width
    total = stream[0].size

    def piece(start, length):
        if not stream[0].nonresident:
            return stream[0].data[start:start + length]
        return v.read([q for p in stream for q in p.runs], start + length)[start:]

    head = piece(0, min(table, 1 << 22))
    ends = [int.from_bytes(head[i:i + width], "little") for i in range(0, table, width)] + [total - table]
    at, raw = 0, False
    for i, end in enumerate(ends):
        plain = min(csize, size - i * csize)
        if not at < end <= total - table or end - at > plain:
            broken.add("NTFS-GRD-WOF-007")
            return
        raw |= end - at == plain
        if algorithm != 1 and end - at < plain and i < 64:
            lengths = piece(table + at, 256)
            used = [x for b in lengths for x in (b & 15, b >> 4) if x]
            if len(lengths) < 256 or sum(1 << (15 - x) for x in used) != 1 << 15:
                broken.add("NTFS-GRD-WOF-007")
        at = end
    o["ntfs:wof.raw_chunk"] = raw


def descriptor(d, o, broken):
    """The forms of one self-relative security descriptor, and NTFS-GRD-SECURITY-008."""
    if len(d) < 20 or d[0] != 1 or not U("<H", d, 2)[0] & 0x8000:
        broken.add("NTFS-GRD-SECURITY-008")
        return
    control, owner, group, sacl, dacl = U("<HIIII", d, 2)
    dacls, types, top, slack = set(), set(), 0, False

    def sid(at, end):
        nonlocal top
        if at + 8 > end or d[at + 1] > 15 or at + 8 + 4 * d[at + 1] > end:
            broken.add("NTFS-GRD-SECURITY-008")
        else:
            top = max(top, d[at + 1])

    for at in (owner, group):
        if at:
            sid(at, len(d))
    if not control & 4:
        dacls.add("absent")
    elif not dacl:
        dacls.add("null")
    for at, present in ((sacl, control & 0x10), (dacl, control & 4)):
        if not at or not present:
            continue
        if at + 8 > len(d):
            broken.add("NTFS-GRD-SECURITY-008")
            continue
        rev, _, size, count = U("<BBHH", d, at)
        if rev not in (2, 4) or size < 8 or at + size > len(d):
            broken.add("NTFS-GRD-SECURITY-008")
            continue
        if at == dacl and not count:
            dacls.add("empty")
        x = at + 8
        for _ in range(count):
            if x + 4 > at + size:
                broken.add("NTFS-GRD-SECURITY-008")
                break
            kind, _, n = U("<BBH", d, x)
            if n < 4 or x + n > at + size:
                broken.add("NTFS-GRD-SECURITY-008")
                break
            types.add("%02x" % kind)
            if kind in (0, 1, 2, 9, 10, 0x11, 0x12, 0x13):
                sid(x + 8, x + n)
            x += n
        slack |= x < at + size
    if dacls:
        o["ntfs:sd.dacl"] = sorted(dacls | set(o.get("ntfs:sd.dacl", [])))
    if types:
        o["ntfs:sd.ace_types"] = sorted(types | set(o.get("ntfs:sd.ace_types", [])))
    o["ntfs:sd.max_subauth"] = max(top, o.get("ntfs:sd.max_subauth", 0))
    o["ntfs:sd.acl_slack"] = slack or o.get("ntfs:sd.acl_slack", False)


def security_facts(v, n, o):
    a = v.attrs(n, 0x50)
    if a and 0 < a[0].size <= 1 << 17:
        descriptor(v.content(a), o, set())
    sds = v.attrs(n, 0x80, "$SDS") if n == 9 else []
    if sds and sds[0].size <= 1 << 26:
        o["ntfs:sec.sds_size"] = sds[0].size
        d = v.content(sds)
        at = 0
        while at + 20 <= len(d):
            size = U("<I", d, at + 16)[0]
            if size < 20 or at + size > len(d):
                at = (at // 0x80000 + 1) * 0x80000
                continue
            descriptor(d[at + 20:at + size], o, set())
            at += size + 15 & ~15
            if at % 0x80000 >= 0x40000:
                at = (at // 0x80000 + 1) * 0x80000


# ---------------------------------------------------------------- forms found by the later searches: facts that stand only where they are true

def later_volume(v, boot, vol):
    """Sets the volume's facts; returns {record: facts} of what one walk over all folders shows."""
    b = v.boot
    record = b[64]
    if 2 <= record <= 127:
        vol["ntfs:boot.record_clusters"] = True
    if U("<I", b, 28)[0]:
        vol["ntfs:boot.hidden_sectors"] = U("<I", b, 28)[0]
    if v.sectors > 1 << 32:
        vol["ntfs:boot.past_32_bits"] = True
    if v.record > 1024 and v.sector == 512:
        vol["ntfs:boot.large_records"] = True
    if 3 in v.files and not v.attrs(3, 0x60):
        vol["ntfs:vol.name_missing"] = True
    if str(v.version).startswith("3") and not any(p == "$Extend/$UsnJrnl" for n in v.files for p in v.paths.get(n) or ()):
        vol["ntfs:mft.no_journal"] = True
    use = {n: r for n, r in v.recs.items() if r.magic == b"FILE" and r.in_use}
    if all(n in use and not v.attrs(n, 0x30) for n in range(12, 16)):
        vol["ntfs:mft.nameless_12_15"] = True
    if any(a.nonresident for a in v.attrs(0, 0x20)):
        vol["ntfs:mft.list_nonresident"] = True
    users = [n for n in range(16, 24) if n in v.files and any(not p.startswith("$Extend") for p in v.paths.get(n) or ())]
    if users:
        vol["ntfs:mft.user_from_16"] = users
    if 5 in use and use[5].seq == 5 and any(a.data[:8] == struct.pack("<Q", 5 << 48 | 5) for n in v.files for a in v.attrs(n, 0x30) if not a.nonresident):
        vol["ntfs:mft.root_sequence_5"] = True
    if str(v.version) == "3.1" and len({r.fix_at == 0x2A for r in use.values()}) == 2:
        vol["ntfs:mft.old_records_in_31"] = True
    torn = [n for n, r in sorted(v.recs.items()) if r.magic == b"FILE" and not r.in_use and not r.fixed]
    if torn:
        vol["ntfs:mft.free_torn"] = torn[:100]
    if vol.get("ntfs:log.tail_newer"):
        vol["ntfs:log.tail_only"] = True
    out = {}
    for n in v.files:
        if not any(a.name == "$I30" for a in v.attrs(n, 0x90)):
            continue
        x = Index(v, n, "$I30")
        if x.root is None:
            continue
        names = []
        for e in x.walk()[0]:
            k, number = e["key"], e["ref"] & 0xFFFFFFFFFFFF
            if len(k) < 66 or number not in v.recs:
                continue
            if k[65] != 2:
                names.append(unicodedata.normalize("NFC", k[66:66 + 2 * k[64]].decode("utf-16-le", "replace")))
            if number in use and use[number].seq != e["ref"] >> 48:
                out.setdefault(n, set()).add("index.stale_reference")
            elif number in v.files and v.attrs(number, 0xC0):
                flags, tag = U("<II", k, 56)
                if not flags & 0x400:
                    out.setdefault(number, set()).add("reparse.entry_plain")
                elif not tag:
                    out.setdefault(number, set()).add("reparse.entry_no_tag")
        if len(set(names)) < len(names):
            out.setdefault(n, set()).add("name.normal_pair")
    return out


def later_forms(v, n, o, ext):
    """The names of the facts that are true of one object."""
    out, rec, attrs = set(), v.recs[n], v.files[n]
    user = not o.get("ntfs:inode.system")
    yes = lambda name, x: x and out.add(name)  # noqa: E731
    data = v.attrs(n, 0x80, "")
    if data:
        a = data[0]
        runs = [q for p in data for q in p.runs]
        if not a.nonresident:
            yes("data.resident_odd", user and a.size % 8)
            yes("data.empty_resident", user and not a.size and U("<H", a.raw, 20)[0] == a.length)
        else:
            first = -(-a.size // v.cluster)
            if user and not a.flags & 0xC0FF and a.alloc // v.cluster > first:
                yes("data.spare_clusters", any(v.read(runs, a.alloc)[first * v.cluster:]))
            yes("data.at_cluster_0", any(lcn == 0 for _, lcn in runs) and a.size)
            yes("data.runs_past_16_bits", len(runs) > 65536)
            at = 0
            for c, lcn in runs:
                at += c
                yes("data.vcn_near_32_bits", lcn is not None and at > (1 << 32) - 65536)
            last = [q for q in runs if q[1] is not None][-1:]
            yes("data.ends_volume", user and last and sum(last[0]) == v.sectors * v.sector // v.cluster)
    for a in v.attrs(n, 0x80):
        yes("data.property_streams", a.name.startswith("\5"))
        yes("data.stream_letter", any(ord(c) > 127 and c.upper() != c.lower() for c in a.name))
        yes("data.minus_one_whole", a.name and a.nonresident and len(a.runs) == 1 and minus_one(a.raw))
    eas = set(o.get("ntfs:ea.names") or ())
    yes("ea.wsl_partial", "$LXMOD" in eas and not eas & {"$LXUID", "$LXGID"})
    yes("ea.with_reparse", eas and v.attrs(n, 0xC0))
    a, d = reparse_value(v, n)
    if a:
        tag = U("<I", d)[0] if len(d) >= 4 else 0
        if tag == 0xA000000C and len(d) >= 20:
            off, ln = U("<HH", d, 8)
            target = d[20 + off:20 + off + ln].decode("utf-16-le", "replace")
            yes("reparse.dots", {".", ".."} <= set(target.split("\\")))
            yes("reparse.unc", target.upper().startswith("\\??\\UNC\\"))
        yes("reparse.cloud_whole", tag & 0xFFFF0FFF == 0x9000001A and data and not any(lcn is None for p in data for _, lcn in p.runs) and data[0].size)
        yes("reparse.value_zero", a.nonresident and not any(d))
    else:
        yes("reparse.flag_alone", o.get("ntfs:si.attributes", 0) & 0x400)
    si = v.attrs(n, 0x10)
    yes("sec.id_past_16_bits", o.get("ntfs:si.security_id", 0) >= 65536)
    yes("sec.none", user and si and not o.get("ntfs:si.security_id") and not v.attrs(n, 0x50))
    for a in v.attrs(n, 0x80, "$SDS")[:1] if n == 9 else []:
        d, at, seen = v.content(v.attrs(n, 0x80, "$SDS")), 0, {}
        while at + 20 <= len(d):
            size = U("<I", d, at + 16)[0]
            if size < 20 or at + size > len(d):
                at = (at // 0x80000 + 1) * 0x80000
                continue
            yes("sec.dacl_near_64k", size > 60000)
            descriptor(d[at + 20:at + size], seen, set())
            at += size + 15 & ~15
            if at % 0x80000 >= 0x40000:
                at = (at // 0x80000 + 1) * 0x80000
        yes("sec.dacl_null_and_empty", {"null", "empty"} <= set(seen.get("ntfs:sd.dacl", ())))
    links = v.links.get(n) or []
    longs = [x for _, ns, x in links if ns != 2]
    dos = len(links) - len(longs)
    yes("name.pairs_255", any(len(x.encode("utf-16-le", "surrogatepass")) == 510 and any(ord(c) > 0xFFFF for c in x) for x in longs))
    yes("name.path_deep", o["path"].count("/") > 1000)
    yes("name.dos_of_one_link", dos == 1 and len(longs) > 1)
    yes("rec.links_with_dos", dos and len(longs) > 1 and rec.links == len(links))
    yes("rec.links_0", longs and not rec.links)
    yes("rec.full", any(r.used == len(r.b) for r in [rec, *ext]))
    yes("rec.deleted_held", o["path"].startswith("/$Extend/$Deleted/"))
    pieces = v.attrs(n, 0xA0, "$I30")
    size = o.get("ntfs:index.block_size")
    if pieces and size and size > v.cluster:
        at = 0
        for c, _ in (q for p in pieces for q in p.runs):
            yes("index.block_split", at % (size // v.cluster))
            at += c
    yes("list.index_split", len(pieces) > 1)
    parts = {}
    for a in attrs:
        if a.nonresident:
            parts.setdefault((a.type, a.name), []).append(a)
    for x in parts.values():
        x.sort(key=lambda a: a.vcn)
        yes("list.first_of_one", user and len(x) > 1 and sum(c for c, _ in x[0].runs) == 1)
        yes("lznt.hole_opens_piece", x[0].flags & 0xFF and any(a.vcn % 16 and a.runs and a.runs[0][1] is None for a in x[1:]))
    a, d = list_of(v, n)
    if a:
        yes("list.flagged", not a.nonresident and a.flags & 0xC000)
        for _, _, _, ref, _ in v.list_entries(d):
            r = v.recs.get(ref & 0xFFFFFFFFFFFF)
            yes("list.stale_entry", r and r is not rec and r.magic == b"FILE" and r.in_use and r.base != n)
    if data and data[0].nonresident and data[0].flags & 0xFF and v.cluster <= 4096:
        lznt_ends(v, data, yes)
    return out


def unpacked(b):
    """The bytes of the LZNT1 chunks of one unit."""
    out, at, stats = bytearray(), 0, {"raw": False, "long": False}
    while True:
        r = chunk(b, at, stats)
        if r is None:
            return bytes(out)
        if not U("<H", b, at)[0] & 0x8000:
            out += b[at + 2:at + r[0]]
        else:
            start, i, stop = len(out), at + 2, at + r[0]
            while i < stop:
                flags, i = b[i], i + 1
                for bit in range(8):
                    if i >= stop:
                        break
                    if not flags >> bit & 1:
                        out.append(b[i])
                        i += 1
                        continue
                    tok, i = U("<H", b, i)[0], i + 2
                    shift, x = 0, len(out) - start - 1
                    while x >= 0x10:
                        x, shift = x >> 1, shift + 1
                    for _ in range((tok & (0xFFF >> shift)) + 3):
                        out.append(out[-(tok >> (12 - shift)) - 1])
        at += r[0]


def lznt_ends(v, data, yes):
    units, size = units_of(data)[0], data[0].size
    for number, runs in sorted(units.items())[:4096]:
        held = sum(c for c, lcn in runs if lcn is not None)
        if not 0 < held < 16:
            continue
        b, at, out, stats = v.read([q for q in runs if q[1] is not None], held * v.cluster), 0, 0, {"raw": False, "long": False}
        while True:
            r = chunk(b, at, stats)
            if r is None:
                break
            if not U("<H", b, at)[0] & 0x8000:
                yes("lznt.raw_short_chunk", r[1] < 4096)
            at, out = at + r[0], out + r[1]
        yes("lznt.fills_clusters", at == len(b))
        end = size - number * 16 * v.cluster
        if 0 < end < 16 * v.cluster and out > end:
            yes("lznt.tail_not_zero", any(unpacked(b)[end:out]))


# ---------------------------------------------------------------- the checks of one object

def record_checks(v, n, ext, o, ctx, bad):
    """Adds to `bad` the name of every check that this object's structures fail."""
    base = v.recs[n]
    for r in [base, *ext]:
        record_header(v, r, bad)
        attribute_checks(v, r, bad)
    attrs = v.files[n]
    if any(not a.nonresident and a.size < 48 for a in v.attrs(n, 0x10)):
        bad.add("NTFS-GRD-INFO-006")
    run_checks(v, n, attrs, bad)
    list_checks(v, n, bad)
    name_checks(v, n, bad)
    ea_checks(v, n, bad)
    reparse_checks(v, n, base, bad)
    a = v.attrs(n, 0x50)
    if a and 0 < a[0].size <= 1 << 17:
        descriptor(v.content(a), {}, bad)
    for name in {a.name for a in attrs if a.type in (0x80, 0x90)}:
        parts = v.attrs(n, 0x80, name)
        flags = [parts[0].flags] if parts else []
        if name == "$I30":
            flags += [x.flags for x in v.attrs(n, 0x90, name)]
        if any(f & 0xFF and f & 0x4000 or f & 0xFF > 1 for f in flags):
            bad.add("NTFS-CHK-COMPRESS-011")
        if parts and parts[0].flags & 0xFF and parts[0].nonresident:
            compression_facts(v, parts, {})
    index_checks(v, n, o, ctx, bad)


def record_header(v, r, bad):
    if not r.fixed:
        bad.add("NTFS-DMG-RECORD-010")
    if r.fix_at % 2 or r.fix_at < 0x2A or r.fix_at + 2 * r.fix_n > 510 or r.fix_n != v.record // 512 + 1:
        bad.add("NTFS-GRD-RECORD-011")
    total = U("<I", r.b, 28)[0]
    if total != v.record or r.used > total or r.first % 8 or r.first < r.fix_at + 2 * r.fix_n or r.first >= r.used:
        bad.add("NTFS-GRD-RECORD-012")


def attribute_checks(v, r, bad):
    found, end = raw_attrs(r)
    if end != "end":
        bad.add("NTFS-GRD-ATTR-007")
    for at, t, ln in found:
        b = r.b[at:at + ln]
        if len(b) < 24:
            bad.add("NTFS-GRD-ATTR-006")
            continue
        form, name_len, name_off, flags = b[8], b[9], U("<H", b, 10)[0], U("<H", b, 12)[0]
        if not t or t % 16 or form > 1 or ln % 8 or ln < (64 if form == 1 else 24) or at + ln > r.used:
            bad.add("NTFS-GRD-ATTR-006")
            continue
        end_of_name = name_off + 2 * name_len
        name = b[name_off:end_of_name].decode("utf-16-le", "replace")
        if form == 0:
            z, vo = U("<IH", b, 16)
            if (z and (vo < 24 or vo + z > ln)) or (name_len and (name_off < 24 or end_of_name > ln or z and end_of_name > vo)):
                bad.add("NTFS-GRD-ATTR-008")
        else:
            vcn, ro = U("<Q", b, 16)[0], U("<H", b, 32)[0]
            least = 72 if flags & 0x80FF and not vcn else 64
            if ro < least or ro >= ln or (name_len and (name_off < least or end_of_name > ro)):
                bad.add("NTFS-GRD-ATTR-008")


def run_checks(v, n, attrs, bad):
    clusters = v.sectors * v.sector // v.cluster
    listed = bool(v.attrs(n, 0x20))
    groups = {}
    for a in attrs:
        if a.nonresident:
            groups.setdefault((a.type, a.name), []).append(a)
    for parts in groups.values():
        parts.sort(key=lambda a: a.vcn)
        covered = 0
        for a in parts:
            at, ended, total, lcn = U("<H", a.raw, 32)[0], False, 0, 0
            while at < len(a.raw):
                h = a.raw[at]
                if not h:
                    ended = True
                    break
                ln, off = h & 15, h >> 4
                if ln > 8 or off > 8 or at + 1 + ln + off > len(a.raw):
                    break
                length = int.from_bytes(a.raw[at + 1:at + 1 + ln], "little", signed=True)
                if length <= 0:
                    bad.add("NTFS-GRD-DATA-016")
                    break
                if off:
                    lcn += int.from_bytes(a.raw[at + 1 + ln:at + 1 + ln + off], "little", signed=True)
                    if not -(1 << 63) <= lcn < (1 << 63):      # the running LCN wraps past 2^63
                        bad.add("NTFS-GRD-DATA-019")
                        lcn = ((lcn + (1 << 63)) % (1 << 64)) - (1 << 63)
                    hole = lcn == -1 and v.version.startswith("1.")     # how 1.2 volumes may write a hole
                    if not hole and (lcn < 0 or lcn + length > clusters):
                        bad.add("NTFS-GRD-DATA-015")
                total += length
                at += 1 + ln + off
            if not ended:
                bad.add("NTFS-GRD-DATA-016")
            last = a.last - (1 << 64) if a.last >> 63 else a.last
            # $BadClus:$Bad and an empty attribute are covered by the same sum; 0 means "not given" in a single extent
            if a.vcn + total - 1 != last and not (last == 0 and not listed):
                bad.add("NTFS-GRD-DATA-017")
            covered += total
        first = parts[0]
        if first.vcn:
            continue
        if covered * v.cluster < first.alloc:
            bad.add("NTFS-GRD-DATA-017")
        if first.valid > first.size or first.size > first.alloc or first.alloc % v.cluster:
            bad.add("NTFS-GRD-DATA-018")
        if first.flags & 0x80FF and len(first.raw) >= 72:
            total = U("<Q", first.raw, 64)[0]
            if total % v.cluster or total > first.alloc:
                bad.add("NTFS-GRD-DATA-018")


def list_checks(v, n, bad):
    a, data = list_of(v, n)
    if not a:
        return
    if not data:
        bad.add("NTFS-GRD-ATTRLIST-007")
    at = 0
    while at < len(data):
        if at + 26 > len(data):
            bad.add("NTFS-GRD-ATTRLIST-007")
            break
        typ, ln, name_len, name_off, _, full, _ = U("<IHBBQQH", data, at)
        if ln < 26 or ln % 8 or at + ln > len(data) or name_off + 2 * name_len > ln:
            bad.add("NTFS-GRD-ATTRLIST-007")
            break
        ref = full & 0xFFFFFFFFFFFF
        at += ln
        if typ == 0x20:
            bad.add("NTFS-GRD-ATTRLIST-008")
        if (ref + 1) * v.record > v.mft_size:
            bad.add("NTFS-GRD-RECORD-013")
            continue
        rec = v.load(ref)
        if rec.magic == b"FILE" and ref != n and any(x.type == 0x20 for x in rec.attrs):
            bad.add("NTFS-GRD-ATTRLIST-008")


def name_checks(v, n, bad):
    seen = []
    for a in v.files[n]:
        if a.type != 0x30 or a.nonresident:
            continue
        d = a.data
        if len(d) < 66 or len(d) < 66 + 2 * d[64] or not d[64]:
            bad.add("NTFS-GRD-NAME-014")
            continue
        name = d[66:66 + 2 * d[64]].decode("utf-16-le", "surrogatepass")
        if "\0" in name or "/" in name or name in (".", "..") and n != 5:
            bad.add("NTFS-GRD-NAME-014")
        seen.append((U("<Q", d)[0], d[65]))
    if any(ns == 2 and (p, 1) not in seen for p, ns in seen):
        bad.add("NTFS-GRD-NAME-014")


def ea_checks(v, n, bad):
    info, ea = v.attrs(n, 0xD0), v.attrs(n, 0xE0)
    if not ea and not info:
        return
    d = v.content(ea) if ea else b""
    if not info or info[0].nonresident or info[0].size < 8 or U("<I", info[0].data, 4)[0] != len(d):
        bad.add("NTFS-VAL-EA-004")
    at = 0
    while at < len(d):
        if at + 8 > len(d):
            bad.add("NTFS-VAL-EA-004")
            return
        nxt, _, name_len, value_len = U("<IBBH", d, at)
        if not nxt or nxt % 4 or at + nxt > len(d) or 8 + name_len + 1 + value_len > nxt:
            bad.add("NTFS-VAL-EA-004")
            return
        at += nxt


def reparse_checks(v, n, base, bad):
    a, d = reparse_value(v, n)
    if not a:
        return
    if len(d) < 8:
        bad.add("NTFS-GRD-REPARSE-009")
        return
    tag, length = U("<IH", d)
    if a.size != length + (8 if tag & 0x80000000 else 24) or a.size > 16384:
        bad.add("NTFS-GRD-REPARSE-009")
    if tag in (0xA0000003, 0xA000000C) and len(d) >= 16:
        so, sl, po, pl = U("<HHHH", d, 8)
        start = 20 if tag == 0xA000000C else 16
        if sl % 2 or pl % 2 or start + so + sl > 8 + length or start + po + pl > 8 + length:
            bad.add("NTFS-GRD-REPARSE-009")
    if tag == 0xA0000003 and not base.folder:
        bad.add("NTFS-GRD-REPARSE-009")
    if tag == 0xA000001D and (length <= 4 or len(d) < 12 or U("<I", d, 8)[0] != 2):
        bad.add("NTFS-GRD-REPARSE-009")
    if tag == 0x80000017:
        if len(d) < 24:
            bad.add("NTFS-CHK-WOF-006")
        else:
            wof_facts(v, n, {}, bad)


def index_checks(v, n, o, ctx, bad):
    rec = v.recs[n]
    roots = {a.name: a for a in v.attrs(n, 0x90)}
    if rec.folder and "$I30" not in roots and not o["path"].startswith("/$Extend/") and not rec.flags & 8:
        bad.add("NTFS-GRD-INDEX-010")
    for name, root in roots.items():
        if root.nonresident or len(root.data) < 32:
            bad.add("NTFS-GRD-INDEX-010")
            continue
        kind, collation, size = U("<III", root.data)
        if name == "$I30":
            if kind != 0x30 or collation != 1 or not power(size) or size != root.data[12] * (v.cluster if size >= v.cluster else 512):
                bad.add("NTFS-GRD-INDEX-010")
        if n == 9 and name in ("$SDH", "$SII") and (kind != 0 or collation != {"$SDH": 0x12, "$SII": 0x10}[name]):
            bad.add("NTFS-GRD-INDEX-010")
        x = Index(v, n, name)
        for at in x.used:
            b = x.raw.get(at, b"")
            if b[:4] != b"INDX" or not x.fixed.get(at):
                bad.add("NTFS-DMG-INDEX-013")
                continue
            usa, count = U("<HH", b, 4)
            if usa % 2 or usa < 0x28 or usa + 2 * count > 510 or count != x.size // 512 + 1:
                bad.add("NTFS-DMG-INDEX-013")
        entries, problems = x.walk()
        bad.update(rule for key, rule in (("node", "NTFS-GRD-INDEX-011"), ("entry", "NTFS-GRD-INDEX-012"), ("child", "NTFS-GRD-INDEX-015"), ("vcn", "NTFS-DMG-INDEX-014")) if key in problems)
        if name != "$I30":
            for e in entries:
                off, length = e["ref"] & 0xFFFF, e["ref"] >> 16 & 0xFFFF
                if length and off + length > e["size"]:
                    bad.add("NTFS-GRD-INDEX-012")
            continue
        folder_entries(v, n, entries, bad)


def ancestors(v, n):
    seen = {n}
    while n != 5 and n in v.links:
        n = v.links[n][0][0]
        if n in seen:
            break
        seen.add(n)
    return seen


def folder_entries(v, n, entries, bad):
    above = ancestors(v, n)
    for e in entries:
        k = e["key"]
        if len(k) < 66 or len(k) < 66 + 2 * k[64]:
            bad.add("NTFS-GRD-INDEX-012")
            continue
        name = k[66:66 + 2 * k[64]]
        said = name.decode("utf-16-le", "surrogatepass")
        ref = e["ref"] & 0xFFFFFFFFFFFF
        dot = n == 5 and ref == 5 and said == "."
        if not dot and ref in above:
            bad.add("NTFS-GRD-NAME-013")
        if not k[64] or "\0" in said or "/" in said or (said in (".", "..") and not dot):
            bad.add("NTFS-GRD-NAME-014")
        if (ref + 1) * v.record > v.mft_size:
            bad.add("NTFS-GRD-RECORD-013")
