"""UDF's part of the image tally (tally.py): read a volume's structures from the bytes of the disk and return its facts.

No UDF tool prints file entries, directories or allocation descriptors (udfinfo reports the volume level only), so this module is the
dump tool: a reader of its own over the raw disk, with nothing taken from the build log or from a mount. Field offsets: linux
v7.3 fs/udf/ecma_167.h and fs/udf/osta_udf.h (the structs are packed; LAYOUT below is those structs). Where a volume can be read in more
than one way (which anchor, which sequence, which descriptor prevails, how a name is spelled) it follows the reference reader, linux
v7.3 fs/udf/super.c, directory.c and unicode.c; the raw fields stay facts of their own, so a value the driver ignores still shows.

The scripts of the skill use this module too: LAYOUT, Disk and Volume (scripts/udfedit.py finds and edits structures with them).

Facts are a volume dict and one dict per file entry in use. Every name is `udf:<structure>.<field>`; VOCABULARY lists them and
catalog/udf/facts.md is generated from it (tally.py facts-md). Python 3.9+, standard library. Not run by itself.
"""
import calendar
import contextlib
import os
import re
import struct
import unicodedata

CATALOG = "udf"
VOLUME_PREFIXES = tuple("udf:" + x + "." for x in (
    "vol", "mbr", "vrs", "anchor", "vds", "pvd", "lvd", "pd", "iuvd", "usd", "lvid", "map", "sparing", "vat", "meta", "fsd",
    "phd", "space", "sys", "tag"))

# every fact name this module can give, with its scope, source and meaning; a name ending in `.` is a family; `:text`, `:ident`
# and `:time` add the endings of ENDINGS (tally.py facts-md writes catalog/udf/facts.md from it)
ENDINGS = {"text": ("_length", "_id", "_zero", "_invalid", "_latin1"), "ident": ("_flags", "_suffix"), "time": ("_type", "_tz", "_zero")}


def expanded(name):
    base, _, kind = name.partition(":")
    return [base] + [base + e for e in ENDINGS.get(kind, ())]


VOCABULARY = [("udf:" + n, scope, src, text) for scope, names in (
    ("volume", [
        ("vol.block_size", "read", "the block size the anchors were found at: 512 is tried first and doubled up to 4096 (8192 to 32768 last, which Linux cannot take), as a mount "
         "without bs= does"),
        ("vol.blocks", "computed", "the disk's size in blocks"),
        ("vol.partial_tail", "computed", "bytes behind the last whole block"),
        ("vol.session", "computed", "the block the volume begins at: 0, or where a recognition sequence lies 256 blocks before the "
         "anchor (session=)"),
        ("vol.earlier_session", "computed", "an anchor and a recognition sequence of an earlier volume stand at the disk's start: the volume read here is a later session's"),
        ("vol.anchor_searched", "computed", "the anchor is at none of the places a mount without options looks: it was found by a "
         "search of the disk"),
        ("vol.blocks_after_last_anchor", "computed", "blocks of the disk behind the last anchor found"),
        ("vol.blocks_after_end_anchor", "computed", "blocks of the disk behind the volume's own end: the last valid anchor behind the "
         "partition, when that is neither the disk's last block nor N - 256 (a disk longer than its volume)"),
        ("vol.fsd_partition_kind", "computed", "the kind of partition map the file set descriptor is on: type1, virtual, sparable, "
         "metadata, unknown"),
        ("vol.root_partition_kind", "computed", "the same for the root directory's file entry"),
        ("vol.files", "computed", "file entries that are not directories, reached from the root"),
        ("vol.directories", "computed", "directories reached from the root, the root too"),
        ("mbr.present", "read", "bytes 510 and 511 are 55 AA"),
        ("mbr.partitions", "read", "partition entries that are not zero"),
        ("mbr.type", "read", "first entry: partition type"),
        ("mbr.start", "read", "first entry: first sector"),
        ("mbr.sectors", "read", "first entry: number of sectors"),
        ("mbr.start_chs", "read", "first entry: the CHS start, hex"),
        ("mbr.whole_disk", "computed", "the first entry covers the whole disk from sector 0"),
        ("mbr.whole_disk_in_blocks", "computed", "it covers the disk when its length counts the volume's blocks, which are longer than 512 bytes"),
        ("vrs.sequence", "read", "the identifiers of the recognition sequence in order, comma separated, none without one"),
        ("vrs.first_slot", "read", "the 2048-byte step (from byte 32768 of the session) of the first identifier"),
        ("vrs.nsr", "read", "the NSR identifier: NSR02 or NSR03"),
        ("vrs.nsr_slot", "read", "its 2048-byte step"),
        ("vrs.nsr_offset", "read", "its byte offset on the disk"),
        ("vrs.nsr_past_limit", "computed", "at or behind byte 0x800000, where the driver stops looking (super.c VSD_MAX_SECTOR_OFFSET)"),
        ("vrs.cd001_types", "read", "the types of the CD001 descriptors before the NSR, comma separated"),
        ("vrs.step", "computed", "bytes from one identifier to the next, when all steps are equal"),
        ("vrs.gap_before_nsr", "computed", "a step without an identifier between the first one and the NSR (the odd steps of "
         "4096-byte blocks do not count)"),
        ("vrs.bea", "read", "a BEA01 is there"),
        ("vrs.tea", "read", "a TEA01 is there"),
        ("vrs.other_version", "read", "a structure version other than 1"),
        ("vrs.nonzero_structure_type", "read", "a structure type other than 0 on a descriptor that is not CD001"),
        ("anchor.at256", "read", "a valid anchor at block 256 of the session"),
        ("anchor.at_last", "read", "one at the disk's last block (N)"),
        ("anchor.at_last_256", "read", "one at N - 256"),
        ("anchor.at512", "read", "one at block 512 of the session"),
        ("anchor.count", "read", "valid anchors at the places the driver looks"),
        ("anchor.at_candidate", "read", "the last-block candidates (l-1, l-2, l-150, l-152, each also -256) with an anchor that is "
         "at none of the usual places"),
        ("anchor.used", "computed", "the place whose anchor the driver takes"),
        ("anchor.main_length", "read", "main sequence extent: bytes"),
        ("anchor.main_blocks", "computed", "the same in blocks"),
        ("anchor.main_location", "read", "main sequence extent: first block"),
        ("anchor.reserve_length", "read", "reserve sequence extent: bytes"),
        ("anchor.reserve_location", "read", "reserve sequence extent: first block"),
        ("anchor.same_extent", "computed", "both extents are the same"),
        ("anchor.unaligned_length", "computed", "the main extent is not whole blocks"),
        ("anchor.differ", "computed", "two anchors with different extents"),
        ("anchor.reserved_nonzero", "read", "bytes 32 to 511 are not all zero"),
        ("vds.main_order", "read", "the main sequence's descriptors in order (pvd, vdp, iuvd, pd, lvd, usd, td), as far as the "
         "driver would read"),
        ("vds.main_end", "computed", "how the main sequence ends: td, extent (its length), zero (a zero block), invalid:<what of "
         "the tag>, empty, unreadable"),
        ("vds.main_pointers", "read", "volume descriptor pointers followed"),
        ("vds.main_after_td", "read", "valid descriptors behind the terminating descriptor"),
        ("vds.reserve_order", "read", "the reserve sequence's descriptors in order"),
        ("vds.reserve_end", "computed", "how the reserve sequence ends"),
        ("vds.reserve_pointers", "read", "volume descriptor pointers followed"),
        ("vds.reserve_after_td", "read", "valid descriptors behind the terminating descriptor"),
        ("vds.used", "computed", "the sequence the driver takes: main or reserve"),
        ("vds.copies_equal", "computed", "both sequences hold the same descriptors, tags aside"),
        ("vds.copies_differ", "computed", "they do not"),
        ("vds.copies_differ_pvd", "computed", "the first primary volume descriptors differ"),
        ("vds.reserve_volume_ident", "read", "the volume identifier of the reserve copy, where its primary volume descriptor differs from the main one"),
        ("vds.copies_differ_lvd", "computed", "the first logical volume descriptors differ"),
        ("vds.copies_differ_pd", "computed", "the first partition descriptors differ"),
        ("vds.pvds", "read", "primary volume descriptors in the used sequence"),
        ("vds.lvds", "read", "logical volume descriptors in it"),
        ("vds.pds", "read", "partition descriptors in it"),
        ("vds.usds", "read", "unallocated space descriptors in it"),
        ("vds.iuvds", "read", "implementation use volume descriptors in it"),
        ("vds.pvd_same_sequence_number", "computed", "two of them with one volume descriptor sequence number"),
        ("vds.pvd_other_sequence_number", "computed", "two of them with different ones"),
        ("vds.lvd_same_sequence_number", "computed", "as for pvd"),
        ("vds.lvd_other_sequence_number", "computed", "as for pvd"),
        ("vds.pd_same_sequence_number", "computed", "as for pvd"),
        ("vds.pd_other_sequence_number", "computed", "as for pvd"),
        ("vds.usd_same_sequence_number", "computed", "as for pvd"),
        ("vds.usd_other_sequence_number", "computed", "as for pvd"),
        ("vds.iuvd_same_sequence_number", "computed", "as for pvd"),
        ("vds.iuvd_other_sequence_number", "computed", "as for pvd"),
        ("pvd.vdsn", "read", "the prevailing primary volume descriptor: volume descriptor sequence number"),
        ("pvd.number", "read", "its descriptor number"),
        ("pvd.vol_seq", "read", "its volume sequence number"),
        ("pvd.max_vol_seq", "read", "its maximum volume sequence number"),
        ("pvd.interchange", "read", "its interchange level"),
        ("pvd.max_interchange", "read", "its maximum interchange level"),
        ("pvd.charset_list", "read", "its character set list"),
        ("pvd.max_charset_list", "read", "its maximum character set list"),
        ("pvd.predecessor", "read", "its predecessor location"),
        ("pvd.flags", "read", "its flags"),
        ("pvd.volume_ident:text", "read", "its volume identifier"),
        ("pvd.volume_set_ident:text", "read", "its volume set identifier"),
        ("pvd.app_ident:ident", "read", "its application identifier"),
        ("pvd.impl_ident:ident", "read", "its implementation identifier"),
        ("pvd.recorded:time", "read", "its date of recording"),
        ("pvd.set_ident_hex16", "computed", "the volume set identifier begins with 16 lower-case hex digits"),
        ("pvd.set_ident_hex8", "computed", "it begins with 8, and not 16"),
        ("pvd.charsets_cs0", "read", "both character sets are CS0, \"OSTA Compressed Unicode\""),
        ("pvd.other_number", "computed", "primary volume descriptors with different numbers"),
        ("iuvd.ident:ident", "read", "the implementation use volume descriptor: identifier"),
        ("iuvd.impl_ident:ident", "read", "its implementation identifier"),
        ("iuvd.logical_volume_ident:text", "read", "its logical volume identifier"),
        ("iuvd.revision", "read", "the UDF revision of its identifier suffix"),
        ("iuvd.charset_cs0", "read", "its character set is CS0"),
        ("usd.ads", "read", "extents of the unallocated space descriptor"),
        ("pd.numbers", "read", "the partition numbers with a descriptor, comma separated"),
        ("pd.count", "read", "how many"),
        ("pd.without_map", "computed", "a partition descriptor no partition map names"),
        ("pd.flags", "read", "the partition of the file set (below a virtual or metadata one): partition flags"),
        ("pd.number", "read", "its number"),
        ("pd.access", "read", "its access type: 0 not specified, 1 read-only, 2 write-once, 3 rewritable, 4 overwritable"),
        ("pd.start", "read", "its first block"),
        ("pd.length", "read", "its length in blocks"),
        ("pd.vdsn", "read", "its descriptor's sequence number"),
        ("pd.contents", "read", "its contents identifier: +NSR02, +NSR03"),
        ("pd.impl_ident:ident", "read", "its implementation identifier"),
        ("pd.impl_use_nonzero", "read", "its implementation use is not all zero"),
        ("pd.reaches_device_end", "computed", "it ends with the disk"),
        ("pd.past_device_end", "computed", "it ends behind the disk"),
        ("pd.overlaps_sequence", "computed", "it overlaps the used volume descriptor sequence"),
        ("pd.copies_start_differ", "computed", "the first partition descriptors of the two sequences name different starts"),
        ("phd.none", "read", "the partition header names no space table and no bitmap"),
        ("phd.reserved_nonzero", "read", "its reserved bytes are not all zero"),
        ("phd.unalloc_table", "read", "bytes of the unallocated space table's extent; left out at 0"),
        ("phd.unalloc_table_extent_type", "read", "its extent type"),
        ("phd.unalloc_bitmap", "read", "the same for the unallocated space bitmap"),
        ("phd.unalloc_bitmap_extent_type", "read", "its extent type"),
        ("phd.integrity_table", "read", "the same for the partition integrity table"),
        ("phd.integrity_table_extent_type", "read", "its extent type"),
        ("phd.freed_table", "read", "the same for the freed space table"),
        ("phd.freed_table_extent_type", "read", "its extent type"),
        ("phd.freed_bitmap", "read", "the same for the freed space bitmap"),
        ("phd.freed_bitmap_extent_type", "read", "its extent type"),
        ("lvd.block_size", "read", "the logical block size field"),
        ("lvd.block_size_matches", "computed", "it is the block size the anchors were found at"),
        ("lvd.vdsn", "read", "volume descriptor sequence number"),
        ("lvd.map_table_length", "read", "bytes of partition maps"),
        ("lvd.maps", "read", "number of partition maps"),
        ("lvd.logical_volume_ident:text", "read", "the logical volume identifier; also the endings of a text"),
        ("lvd.domain:ident", "read", "the domain identifier"),
        ("lvd.domain_other", "read", "the domain is not '*OSTA UDF Compliant'"),
        ("lvd.domain_protect", "read", "the domain flags (1 hard, 2 soft write protect)"),
        ("lvd.revision", "read", "the UDF revision of the domain suffix, a number (0x0201)"),
        ("lvd.impl_ident:ident", "read", "the implementation identifier"),
        ("lvd.impl_use_nonzero", "read", "its implementation use is not all zero"),
        ("lvd.charset_cs0", "read", "its character set is CS0"),
        ("lvd.integrity_length", "read", "bytes of the integrity sequence extent"),
        ("lvd.integrity_blocks", "computed", "the same in blocks"),
        ("lvd.fsd_length", "read", "file set descriptor sequence: bytes"),
        ("lvd.fsd_block", "read", "its logical block"),
        ("lvd.fsd_partition", "read", "its partition reference number"),
        ("lvd.tag_version", "read", "descriptor version of the tag: 2 or 3"),
        ("lvd.tag_serial", "read", "the tag's serial number"),
        ("lvd.crc_length_other", "computed", "the CRC covers neither the descriptor with its maps nor 496 bytes"),
        ("map.order", "read", "the kinds of the partition maps in order, comma separated: type1, virtual, sparable, metadata, unknown"),
        ("map.type1", "read", "how many of the kind; left out at 0"),
        ("map.virtual", "read", "the same"),
        ("map.sparable", "read", "the same"),
        ("map.metadata", "read", "the same"),
        ("map.unknown", "read", "the same"),
        ("map.table_padding", "computed", "map table bytes behind the last map"),
        ("map.other_volume", "read", "a map with a volume sequence number other than 1"),
        ("map.numbers", "read", "the partition numbers of the maps, comma separated"),
        ("map.shared_number", "computed", "two maps with one partition number"),
        ("map.no_descriptor", "computed", "a map whose partition number has no partition descriptor"),
        ("map.virtual_suffix", "read", "the revision in the map identifier's suffix (0x0150, 0x0200, 0x0201)"),
        ("map.virtual_flags", "read", "the map identifier's flags"),
        ("map.sparable_suffix", "read", "as for the virtual map"),
        ("map.sparable_flags", "read", "as for the virtual map"),
        ("map.metadata_suffix", "read", "as for the virtual map"),
        ("map.metadata_flags", "read", "as for the virtual map"),
        ("sparing.packet", "read", "packet length in blocks"),
        ("sparing.tables", "read", "number of sparing tables"),
        ("sparing.table_size", "read", "the size of one in the map"),
        ("sparing.packet_power_of_2", "computed", "the packet length is one"),
        ("sparing.packet_past_partition", "computed", "the packet is longer than the partition"),
        ("sparing.partition_unaligned", "computed", "the partition is not whole packets"),
        ("sparing.spare_unaligned", "computed", "a spare packet that begins at no multiple of the packet length"),
        ("sparing.valid_tables", "computed", "tables the driver accepts (tag, identifier, length)"),
        ("sparing.tag_zero", "computed", "a table whose tag is 16 zero bytes"),
        ("sparing.shared_location", "read", "two tables at one place"),
        ("sparing.table_in_partition", "computed", "a table inside the partition"),
        ("sparing.entries", "read", "the first accepted table (else the first): its entries"),
        ("sparing.sequence", "read", "its sequence number"),
        ("sparing.ident_suffix", "read", "the revision in its identifier's suffix"),
        ("sparing.remapped", "computed", "its entries that map a packet"),
        ("sparing.unused", "computed", "its entries 0xFFFFFFFF"),
        ("sparing.defective", "computed", "its entries 0xFFFFFFF0"),
        ("sparing.entry_after_stop", "computed", "a mapping entry behind an unused or defective one, where the driver stops"),
        ("sparing.ascending", "computed", "its mapping entries (two or more) ascend"),
        ("sparing.tables_differ", "computed", "two tables with different entries"),
        ("sparing.sequences_differ", "computed", "two tables with different sequence numbers"),
        ("sparing.table_blocks", "computed", "the blocks one takes"),
        ("sparing.size_other", "computed", "the map's table size is not 56 + 8 x entries"),
        ("sparing.mapped_outside_partition", "computed", "a mapped packet outside the partition"),
        ("vat.form", "computed", "1.50 (a trailer) or 2.00 (a header), by the revision in the map's suffix"),
        ("vat.blocks_before_last", "computed", "how far its file entry is before the disk's last block"),
        ("vat.other_entry_last", "computed", "the last block holds a sound file entry that names another block, the table's stands before it"),
        ("vat.file_type", "read", "the ICB file type of its file entry: 0 or 248"),
        ("vat.tag", "read", "its file entry's form: fe or efe"),
        ("vat.links", "read", "its link count"),
        ("vat.allocation", "read", "short, long, extended or inline"),
        ("vat.size", "read", "its bytes"),
        ("vat.blocks", "computed", "its data blocks, when not inline"),
        ("vat.extents", "read", "its extents"),
        ("vat.extents_apart", "computed", "an extent of its data does not begin where the one before ends"),
        ("vat.ea_length", "read", "the length of its extended attributes"),
        ("vat.ea.", "read", "its implementation use attributes by identifier (udf:vat.ea.udf_vat_lvextension)"),
        ("vat.ext_use_length", "read", "1.50: implementation use bytes of the table's *UDF VAT LVExtension attribute"),
        ("vat.ext_volume_ident_differs", "computed", "the volume identifier in it (at mkudffs' place) is not the logical volume descriptor's"),
        ("vat.entries", "computed", "its entries"),
        ("vat.unused_entries", "read", "entries 0xFFFFFFFF"),
        ("vat.scattered", "computed", "an entry that is not the one before plus 1"),
        ("vat.entries_past_partition", "computed", "an entry behind the partition's end"),
        ("vat.header_length", "read", "2.00: header bytes"),
        ("vat.impl_length", "read", "2.00: implementation use bytes in the header"),
        ("vat.previous", "read", "the previous VAT's block"),
        ("vat.chained", "computed", "there is a previous one"),
        ("vat.files", "read", "2.00: number of files"),
        ("vat.dirs", "read", "2.00: number of directories"),
        ("vat.min_read", "read", "2.00: minimum read revision"),
        ("vat.min_write", "read", "2.00: minimum write revision"),
        ("vat.max_write", "read", "2.00: maximum write revision"),
        ("vat.logical_volume_ident:text", "read", "2.00: the logical volume identifier"),
        ("vat.counts_match_lvid", "computed", "2.00: files, directories and revisions are the integrity descriptor's"),
        ("vat.counts_differ_lvid", "computed", "they are not"),
        ("vat.trailer_ident:ident", "read", "1.50: the trailer's identifier"),
        ("vat.data_at_header", "read", "2.00: the first entry as stored, hex"),
        ("meta.alloc_unit", "read", "allocation unit size in blocks"),
        ("meta.align_unit", "read", "alignment unit size in blocks"),
        ("meta.flags", "read", "the map's flags"),
        ("meta.duplicate", "read", "flag bit 0: the mirror has its own copy"),
        ("meta.over", "computed", "the kind of the partition below: type1 or sparable"),
        ("meta.mirror_shares_extents", "computed", "file and mirror have the same extents"),
        ("meta.mirror_in_second_half", "computed", "the mirror's file entry is in the second half of the partition"),
        ("meta.file_location", "read", "the metadata file: the block of its ICB"),
        ("meta.file_absent", "read", "that is 0xFFFFFFFF"),
        ("meta.file_readable", "computed", "the driver takes it"),
        ("meta.file_tag", "read", "its file entry: fe or efe"),
        ("meta.file_type", "read", "its ICB file type"),
        ("meta.file_extents", "read", "its extents"),
        ("meta.file_unrecorded", "read", "one of them is not recorded"),
        ("meta.file_unallocated", "read", "one of them is not allocated: a hole"),
        ("meta.file_aeds", "read", "its allocation extent descriptors"),
        ("meta.file_size", "read", "its bytes"),
        ("meta.mirror_location", "read", "the mirror file: the block of its ICB"),
        ("meta.mirror_absent", "read", "that is 0xFFFFFFFF"),
        ("meta.mirror_readable", "computed", "the driver takes it"),
        ("meta.mirror_tag", "read", "its file entry: fe or efe"),
        ("meta.mirror_type", "read", "its ICB file type"),
        ("meta.mirror_extents", "read", "its extents"),
        ("meta.mirror_unrecorded", "read", "one of them is not recorded"),
        ("meta.mirror_size", "read", "its bytes"),
        ("meta.bitmap_location", "read", "the metadata bitmap file: the block of its ICB"),
        ("meta.bitmap_absent", "read", "that is 0xFFFFFFFF"),
        ("meta.bitmap_readable", "computed", "the driver takes it"),
        ("meta.bitmap_tag", "read", "its file entry: fe or efe"),
        ("meta.bitmap_type", "read", "its ICB file type"),
        ("meta.bitmap_extents", "read", "its extents"),
        ("meta.bitmap_unrecorded", "read", "one of them is not recorded"),
        ("meta.bitmap_size", "read", "its bytes"),
        ("lvid.missing", "computed", "no valid integrity descriptor"),
        ("lvid.descriptors", "read", "valid integrity descriptors in the sequence"),
        ("lvid.sequence_end", "computed", "how it ends: td, extent, zero, invalid:<what>, unreadable"),
        ("lvid.after_td", "read", "valid integrity descriptors behind the terminating one, in its extent"),
        ("lvid.link_not_followed", "computed", "a descriptor names a next extent and another one follows it in its own"),
        ("lvid.invalid", "computed", "what is wrong with the tag of the first invalid one"),
        ("lvid.type", "read", "the prevailing one: integrity type"),
        ("lvid.open", "read", "type 0"),
        ("lvid.closed", "read", "type 1"),
        ("lvid.chained", "read", "a next integrity extent"),
        ("lvid.consecutive", "computed", "two in blocks that follow each other"),
        ("lvid.unique_id", "read", "the next unique ID"),
        ("lvid.unique_id_low", "read", "its low 32 bits"),
        ("lvid.header_reserved_nonzero", "read", "the reserved bytes behind it are not zero"),
        ("lvid.partitions", "read", "number of partitions"),
        ("lvid.partitions_match_maps", "computed", "it is the number of partition maps"),
        ("lvid.impl_length", "read", "implementation use bytes"),
        ("lvid.recorded:time", "read", "the date recorded"),
        ("lvid.free", "read", "the free space table, comma separated"),
        ("lvid.sizes", "read", "the size table, comma separated"),
        ("lvid.base_free", "read", "the free blocks it gives for the file set's physical partition"),
        ("lvid.free_unknown", "read", "that is 0xFFFFFFFF"),
        ("lvid.size_matches", "computed", "the size it gives is the partition descriptor's length"),
        ("lvid.size_differs", "computed", "it is not"),
        ("lvid.impl_ident:ident", "read", "the implementation identifier"),
        ("lvid.files", "read", "number of files"),
        ("lvid.dirs", "read", "number of directories"),
        ("lvid.min_read", "read", "minimum read revision"),
        ("lvid.min_write", "read", "minimum write revision"),
        ("lvid.max_write", "read", "maximum write revision"),
        ("lvid.counts_match", "computed", "files and directories as the walk finds them (files by entry or by file entry)"),
        ("lvid.counts_differ", "computed", "not so"),
        ("lvid.counts_inodes", "computed", "files counts file entries, on a volume where files have more names than one"),
        ("space.unalloc_bitmap_bits", "read", "the unallocated space bitmap: number of bits"),
        ("space.unalloc_bitmap_bytes", "read", "number of bytes"),
        ("space.unalloc_bitmap_free", "computed", "set bits"),
        ("space.unalloc_bitmap_free_runs", "computed", "runs of set bits"),
        ("space.unalloc_bitmap_blocks", "computed", "blocks it takes"),
        ("space.unalloc_bitmap_bits_match_partition", "computed", "a bit for each block of the partition"),
        ("space.unalloc_bitmap_bits_not_byte", "computed", "the bits do not fill the last byte"),
        ("space.unalloc_bitmap_padding_set", "computed", "a bit behind the count is set"),
        ("space.unalloc_bitmap_fills_block", "computed", "header and bitmap fill one block"),
        ("space.unalloc_bitmap_one_byte_over", "computed", "they take one byte more"),
        ("space.unalloc_bitmap_extent_short", "computed", "the extent is shorter than they are"),
        ("space.unalloc_bitmap_crc_length", "read", "CRC length of its tag"),
        ("space.unalloc_bitmap_crc", "read", "CRC of its tag"),
        ("space.unalloc_bitmap_tag_problems", "computed", "what is wrong with its tag"),
        ("space.freed_bitmap_bits", "read", "the freed space bitmap: number of bits"),
        ("space.freed_bitmap_bytes", "read", "number of bytes"),
        ("space.freed_bitmap_free", "computed", "set bits"),
        ("space.freed_bitmap_free_runs", "computed", "runs of set bits"),
        ("space.freed_bitmap_blocks", "computed", "blocks it takes"),
        ("space.freed_bitmap_bits_match_partition", "computed", "a bit for each block of the partition"),
        ("space.freed_bitmap_bits_not_byte", "computed", "the bits do not fill the last byte"),
        ("space.freed_bitmap_padding_set", "computed", "a bit behind the count is set"),
        ("space.freed_bitmap_fills_block", "computed", "header and bitmap fill one block"),
        ("space.freed_bitmap_one_byte_over", "computed", "they take one byte more"),
        ("space.freed_bitmap_extent_short", "computed", "the extent is shorter than they are"),
        ("space.freed_bitmap_crc_length", "read", "CRC length of its tag"),
        ("space.freed_bitmap_crc", "read", "CRC of its tag"),
        ("space.freed_bitmap_tag_problems", "computed", "what is wrong with its tag"),
        ("space.unalloc_table_tag", "read", "the unallocated space table: its descriptor"),
        ("space.unalloc_table_tag_problems", "computed", "what is wrong with its tag"),
        ("space.unalloc_table_strategy", "read", "its ICB strategy"),
        ("space.unalloc_table_allocation", "read", "its allocation descriptors: short or long"),
        ("space.unalloc_table_extents", "read", "its extents"),
        ("space.unalloc_table_free", "computed", "their blocks"),
        ("space.unalloc_table_types", "read", "their types, comma separated"),
        ("space.unalloc_table_empty_extent", "read", "an extent of length 0 with a type"),
        ("space.unalloc_table_continued", "read", "it goes on in an allocation extent"),
        ("space.unalloc_table_aed_previous", "read", "one of those names the previous one"),
        ("space.unalloc_table_descending", "computed", "its extents descend"),
        ("space.freed_table_tag", "read", "the freed space table: its descriptor"),
        ("space.freed_table_tag_problems", "computed", "what is wrong with its tag"),
        ("space.freed_table_strategy", "read", "its ICB strategy"),
        ("space.freed_table_allocation", "read", "its allocation descriptors: short or long"),
        ("space.freed_table_extents", "read", "its extents"),
        ("space.freed_table_free", "computed", "their blocks"),
        ("space.freed_table_types", "read", "their types, comma separated"),
        ("space.freed_table_empty_extent", "read", "an extent of length 0 with a type"),
        ("space.freed_table_continued", "read", "it goes on in an allocation extent"),
        ("space.freed_table_aed_previous", "read", "one of those names the previous one"),
        ("space.freed_table_descending", "computed", "its extents descend"),
        ("space.lvid_matches", "computed", "the integrity descriptor's free blocks are those of the bitmap or table"),
        ("space.lvid_differs", "computed", "they are not"),
        ("space.lvid_zero_with_free", "computed", "it says 0 while blocks are free"),
        ("space.lvid_one_less", "computed", "it is one less"),
        ("fsd.interchange", "read", "the file set descriptor: interchange level"),
        ("fsd.max_interchange", "read", "maximum interchange level"),
        ("fsd.charset_list", "read", "character set list"),
        ("fsd.max_charset_list", "read", "maximum character set list"),
        ("fsd.number", "read", "file set number"),
        ("fsd.descriptor_number", "read", "file set descriptor number"),
        ("fsd.partition", "read", "the partition reference number it is on"),
        ("fsd.block", "read", "its logical block"),
        ("fsd.revision", "read", "the UDF revision of the domain suffix"),
        ("fsd.root_block", "read", "root directory ICB: logical block"),
        ("fsd.after_root", "computed", "it lies behind the root directory's file entry, in the same partition; a format puts it before"),
        ("fsd.root_partition", "read", "root directory ICB: partition reference number"),
        ("fsd.next_length", "read", "next extent: length"),
        ("fsd.next_number_same", "read", "the descriptor there has the same file set number"),
        ("fsd.next_number_other", "read", "it has another one"),
        ("fsd.streams_length", "read", "system stream directory ICB: length"),
        ("fsd.logical_volume_ident:text", "read", "logical volume identifier"),
        ("fsd.file_set_ident:text", "read", "file set identifier"),
        ("fsd.copyright:text", "read", "copyright file identifier"),
        ("fsd.abstract:text", "read", "abstract file identifier"),
        ("fsd.domain:ident", "read", "domain identifier"),
        ("fsd.recorded:time", "read", "date of recording"),
        ("fsd.domain_protect", "read", "the domain flags (1 hard, 2 soft write protect)"),
        ("fsd.domain_other", "read", "the domain is not \"*OSTA UDF Compliant\""),
        ("fsd.charsets_cs0", "read", "both character sets are CS0"),
        ("fsd.streams_zero", "read", "the system stream directory's address is all zero"),
        ("fsd.followed_by", "read", "what the next block of a longer descriptor sequence holds"),
        ("sys.", "read", "the system stream directory, with the names of the object facts udf:stream. "
         "(udf:sys.named.udf_unique_id_mapping_data)"),
        ("sys.root_names_another", "computed", "the root directory has a stream directory of its own that is not the system one"),
        ("vol.wrong_checksums", "computed", "a list: every descriptor on the disk whose tag checksum or CRC is wrong, also one nothing leads to: "
         "`<structure> at <block>+<offset>[ of <path>]: <checksum, crc or crc_length>`"),
        ("tag.versions", "read", "the tag versions of the volume descriptors, comma separated"),
        ("tag.location_logical", "computed", "the file set descriptor's tag location is a logical block that is not the absolute one"),
        ("tag.", "computed", "how many descriptors of a structure (main_pvd, reserve_lvd, lvid, fsd ...) have a tag with the fault: "
         "location, checksum, version, crc_length, crc; no_crc: a CRC length of 0"),
    ]),
    ("object", [
        ("inode.number", "computed", "the absolute block of its file entry, the driver's inode number"),
        ("inode.block", "read", "the logical block of its ICB"),
        ("inode.partition", "read", "its partition reference number"),
        ("inode.partition_kind", "computed", "the kind of that partition map"),
        ("inode.special", "computed", "what an object without a path is: stream, system_stream, vat, metadata_file, "
         "metadata_mirror, metadata_bitmap"),
        ("inode.root", "read", "it is the root directory"),
        ("inode.names", "computed", "the names that lead to it, from two on"),
        ("inode.tag", "read", "the descriptor: fe, efe, use, or what is there instead"),
        ("inode.tag_version", "read", "the version of its tag: 2 or 3"),
        ("inode.refused", "computed", "why the driver would not read it (inode.c udf_read_inode)"),
        ("inode.tag_problems", "computed", "what is wrong with its tag: location, checksum, version, crc_length, crc"),
        ("inode.crc_fixed_part_only", "computed", "its CRC ends with the fixed part, though attributes or descriptors follow"),
        ("inode.type", "read", "file, dir, symlink, chardev, blockdev, fifo, socket, other"),
        ("inode.uid", "read", "user ID as stored"),
        ("inode.gid", "read", "group ID as stored"),
        ("inode.permissions", "read", "the permissions field"),
        ("inode.permissions_reserved", "read", "bits 15 and up are not all 0"),
        ("inode.mode", "computed", "the mode the driver makes of them and the ICB flags"),
        ("inode.delete_without_write", "read", "a class with chattr or delete and without write"),
        ("inode.write_without_delete", "read", "write bits and no chattr or delete bit"),
        ("inode.links", "read", "file link count"),
        ("inode.record_format", "read", "record format"),
        ("inode.record_display", "read", "record display attributes"),
        ("inode.record_length", "read", "record length"),
        ("inode.size", "read", "information length"),
        ("inode.blocks", "read", "logical blocks recorded"),
        ("inode.blocks_less", "computed", "less than its recorded extents hold"),
        ("inode.blocks_more", "computed", "more than they hold"),
        ("inode.checkpoint", "read", "checkpoint"),
        ("inode.unique_id", "read", "unique ID"),
        ("inode.unique_id_past_counter", "computed", "not below the integrity descriptor's next unique ID"),
        ("inode.impl_ident:ident", "read", "implementation identifier"),
        ("inode.impl_os_class", "read", "its OS class"),
        ("inode.max_inline", "computed", "the size is all the room behind the attributes"),
        ("inode.object_size", "read", "efe: object size"),
        ("inode.object_size_less", "computed", "efe: it is less than the size"),
        ("inode.reserved_nonzero", "read", "efe: the reserved field is not 0"),
        ("icb.file_type", "read", "ICB tag: file type"),
        ("icb.strategy", "read", "ICB tag: strategy type"),
        ("icb.strategy_param", "read", "ICB tag: strategy parameter"),
        ("icb.max_entries", "read", "ICB tag: maximum number of entries"),
        ("icb.prior", "read", "ICB tag: prior recorded direct entries"),
        ("icb.parent_block", "read", "ICB tag: parent ICB block"),
        ("icb.parent_set", "read", "ICB tag: the parent ICB location is not zero"),
        ("icb.parent_is_directory", "computed", "it is the ICB of the directory with the name"),
        ("icb.flag.", "read", "ICB tag flags: sorted, nonrelocatable, archive, setuid, setgid, sticky, contiguous, system, "
         "transformed, multiversion, stream, reserved14, reserved15"),
        ("icb.next", "read", "the block after the file entry: ie, te or other"),
        ("icb.ie_length", "read", "the length of the indirect entry's ICB there"),
        ("icb.ie_file_type", "read", "the indirect entry's own file type"),
        ("icb.indirections", "computed", "indirect entries followed (strategy 4096)"),
        ("ad.form", "read", "the allocation descriptors: short, long, extended, or inline data"),
        ("ad.length", "read", "their bytes in the file entry"),
        ("ad.room_left", "computed", "bytes left in the file entry's block"),
        ("ad.fills_entry", "computed", "no room for another descriptor"),
        ("ad.extents", "read", "extents, those in allocation extents too"),
        ("ad.sequence", "read", "the extent types in order (the first 64): 0 recorded, 1 allocated and not recorded, 2 not allocated"),
        ("ad.recorded", "read", "extents of type 0"),
        ("ad.unrecorded", "read", "extents of type 1"),
        ("ad.holes", "read", "extents of type 2"),
        ("ad.ends_with_zero_length", "read", "a zero descriptor ends them"),
        ("ad.aeds", "read", "allocation extent descriptors"),
        ("ad.aed_empty", "read", "one without descriptors"),
        ("ad.aed_previous", "read", "one that names the previous one"),
        ("ad.aed_version", "read", "the highest tag version among them"),
        ("ad.aed_crc_header_only", "read", "one with descriptors whose CRC covers its first 24 bytes only"),
        ("ad.aed_partition_kind", "computed", "long: the kind of partition map the first one is on, where it is not the kind of the first extent's"),
        ("ad.aed_problems", "computed", "what is wrong with their tags; ident: a sound tag of another descriptor"),
        ("ad.bytes", "computed", "bytes of all extents"),
        ("ad.recorded_blocks", "computed", "blocks of the type 0 extents"),
        ("ad.less_than_size", "computed", "the extents end before the size"),
        ("ad.more_than_size", "computed", "they end behind it"),
        ("ad.excess_blocks", "computed", "the whole blocks behind it"),
        ("ad.missing_blocks", "computed", "the blocks of the size that no extent covers, not even in part"),
        ("ad.maximum_length", "read", "an extent of the greatest length (2^30 less one block, or less one byte)"),
        ("ad.last_partial", "read", "the last extent is not whole blocks"),
        ("ad.last_type", "read", "the last extent's type"),
        ("ad.one_block_multiple", "read", "one extent of whole blocks"),
        ("ad.hole_with_location", "read", "a type 2 extent with a block number"),
        ("ad.out_of_order", "computed", "an extent lies before the one it follows"),
        ("ad.overlapping", "computed", "two extents share blocks"),
        ("ad.past_partition", "computed", "an extent ends behind the partition"),
        ("ad.block_zero", "computed", "an extent that has a place lies at block 0 of its partition"),
        ("ad.partition", "read", "long: the lowest partition reference number"),
        ("ad.other_partition", "computed", "long: an extent in another partition than the file entry"),
        ("ad.partition_kind", "computed", "long: the kind of that lowest one"),
        ("ad.erased_flag", "read", "long: the erased flag of the implementation use is set"),
        ("ad.impl_use_nonzero", "read", "long: an implementation use that is not zero"),
        ("ad.unique_id_in_impl_use", "read", "long: its last four bytes are not zero"),
        ("ad.starts_in_remapped_packet", "computed", "an extent begins in a packet the sparing table maps elsewhere"),
        ("ad.crosses_remapped_packet", "computed", "an extent runs across packets that the sparing table does not keep together: a block of it lies elsewhere than behind the first one"),
        ("ad.runs", "computed", "a regular file's recorded data as [logical, absolute, length] in blocks"),
        ("ad.unread", "computed", "a regular file's blocks that no read returns, as [byte offset on the disk, bytes]: extents that are not recorded "
         "and have an address, whole blocks behind the size"),
        ("ea.length", "read", "bytes of the extended attribute space"),
        ("ea.icb", "read", "length of the extended attribute ICB, when it has one"),
        ("ea.unaligned", "computed", "the length is not a multiple of 4"),
        ("ea.header", "read", "it begins with an extended attribute header descriptor"),
        ("ea.no_header", "read", "it does not"),
        ("ea.header_problems", "computed", "what is wrong with its tag"),
        ("ea.header_version", "read", "its tag's version"),
        ("ea.impl_location", "read", "where the implementation use attributes begin"),
        ("ea.app_location", "read", "where the application use attributes begin"),
        ("ea.impl_absent", "read", "impl_location is 0xFFFFFFFF"),
        ("ea.app_absent", "read", "app_location is 0xFFFFFFFF"),
        ("ea.impl_at_end", "computed", "impl_location is the length of the space"),
        ("ea.app_at_end", "computed", "app_location is the length of the space"),
        ("ea.broken_length", "computed", "an attribute with length 0 or running past the space"),
        ("ea.region.", "computed", "an attribute in the region: ecma, impl, app"),
        ("ea.type.", "read", "an attribute of the type (udf:ea.type.2048)"),
        ("ea.types", "read", "the types in order, comma separated"),
        ("ea.attributes", "read", "how many"),
        ("ea.trailing_bytes", "computed", "bytes behind the last one"),
        ("ea.other_subtype", "read", "a subtype other than 1"),
        ("ea.reserved_nonzero", "read", "reserved bytes of an attribute header are not zero"),
        ("ea.header_only_attribute", "read", "an attribute of 12 bytes"),
        ("ea.unknown_ecma_type", "read", "a type below 2048 that ECMA-167 does not define"),
        ("ea.unknown_high_type", "read", "a type above 2048 other than 65536"),
        ("ea.charset_escape_length", "read", "type 1: escape sequence bytes"),
        ("ea.charset_type", "read", "type 1: character set type"),
        ("ea.file_times", "read", "type 5: existence mask"),
        ("ea.file_times_length", "read", "type 5: bytes of times"),
        ("ea.info_times", "read", "type 6: existence mask"),
        ("ea.info_times_length", "read", "type 6: bytes of times"),
        ("ea.device_major", "read", "type 12: major number"),
        ("ea.device_minor", "read", "type 12: minor number"),
        ("ea.device_impl_length", "read", "type 12: implementation use bytes"),
        ("ea.impl.", "read", "an implementation use attribute with the identifier in lower case, other characters as `_` "
         "(udf:ea.impl.udf_mac_volumeinfo)"),
        ("ea.impl_use_length", "read", "type 2048, the last one: implementation use bytes"),
        ("ea.impl_os_class", "read", "type 2048, the last one: OS class of the identifier suffix"),
        ("ea.impl_os_id", "read", "type 2048, the last one: OS identifier"),
        ("ea.impl_vendor", "read", "type 2048: an identifier that does not begin with *UDF"),
        ("ea.impl_checksum_ok", "computed", "type 2048: a *UDF attribute whose header checksum is right"),
        ("ea.impl_checksum_bad", "computed", "type 2048: one whose header checksum is wrong"),
        ("ea.app.", "read", "an application use attribute with the identifier, spelled as for ea.impl."),
        ("ea.app_use_length", "read", "type 65536, the last one: application use bytes"),
        ("ea.app_os_class", "read", "type 65536, the last one: OS class"),
        ("ea.app_os_id", "read", "type 65536, the last one: OS identifier"),
        ("ea.app_vendor", "read", "type 65536: an identifier that does not begin with *UDF"),
        ("ea.app_checksum_ok", "computed", "type 65536: a *UDF attribute whose header checksum is right"),
        ("ea.app_checksum_bad", "computed", "type 65536: one whose header checksum is wrong"),
        ("name.id", "read", "the first name that leads to it: the compression ID, 8 or 16"),
        ("name.length", "read", "its bytes with the ID"),
        ("name.characters", "computed", "its characters"),
        ("name.ascii", "computed", "only ASCII"),
        ("name.latin1", "computed", "ID 8 with a character above 127"),
        ("name.above_latin1", "computed", "a character above 255"),
        ("name.needless_id16", "computed", "ID 16 with every character below 256"),
        ("name.astral", "computed", "a surrogate pair"),
        ("name.lone_surrogate", "computed", "half of one"),
        ("name.combining", "computed", "a combining character"),
        ("name.ends_in_period_or_space", "computed", "a name other than . and .. whose last character is one of them"),
        ("name.slash", "read", "a / in the name"),
        ("name.slash_run", "read", "two in a row"),
        ("name.dot", "read", "the name is . or .."),
        ("name.shortened", "computed", "the driver shows it cut, with #CRC"),
        ("name.shortened_extension", "computed", "the same, with its extension kept"),
        ("name.shown_bytes", "computed", "the bytes of the name the driver shows"),
        ("fid.version", "read", "the first file identifier descriptor that names it: file version number"),
        ("fid.impl_use_length", "read", "its implementation use bytes"),
        ("fid.padding", "read", "its padding bytes"),
        ("fid.serial", "read", "its tag's serial number"),
        ("fid.icb_length", "read", "the length in its ICB address"),
        ("fid.icb_partition", "read", "the partition in its ICB address"),
        ("fid.icb_partition_kind", "computed", "the kind of that partition map"),
        ("fid.unique_id", "read", "the unique ID in its ICB address"),
        ("fid.char.", "read", "a characteristic of any of them: hidden, directory, deleted, parent, metadata, reserved5, reserved6, "
         "reserved7"),
        ("fid.unique_id_matches", "computed", "a unique ID equal to the file entry's low 32 bits"),
        ("fid.unique_id_differs", "computed", "one that is not"),
        ("fid.padding_nonzero", "read", "padding that is not zero"),
        ("fid.header_split", "computed", "its first 38 bytes cross a block"),
        ("fid.straddles", "computed", "it crosses a block"),
        ("fid.ends_block", "computed", "it ends with a block"),
        ("fid.other_location", "computed", "its tag location is not the block it is in"),
        ("dir.fids", "read", "file identifier descriptors, the parent too"),
        ("dir.entries", "read", "those that are neither parent nor deleted"),
        ("dir.deleted", "read", "deleted ones; left out at 0"),
        ("dir.deleted_with_icb", "read", "deleted ones that still name an ICB"),
        ("dir.deleted_links", "read", "the highest link count of the entries those still name"),
        ("dir.deleted_zero_icb", "read", "deleted ones with a zero ICB address"),
        ("dir.deleted_parent", "read", "a deleted parent"),
        ("dir.deleted_hidden", "read", "deleted and hidden ones"),
        ("dir.deleted_hidden_dir", "read", "deleted and hidden ones with the directory bit"),
        ("dir.hidden", "read", "hidden ones that are not deleted"),
        ("dir.hidden_dir", "read", "live hidden ones with the directory bit"),
        ("dir.empty_name", "read", "ones without a name that are not the parent"),
        ("dir.parent_first", "read", "the parent comes first"),
        ("dir.no_parent", "read", "there is none"),
        ("dir.parent_later", "read", "it comes later"),
        ("dir.parent_characteristics", "read", "its characteristics byte"),
        ("dir.parent_name_length", "read", "its name length"),
        ("dir.parent_points_to_parent", "computed", "it names the ICB of the directory above (the root: its own)"),
        ("dir.parent_points_elsewhere", "computed", "it does not"),
        ("dir.duplicate_names", "read", "two equal names"),
        ("dir.deleted_live_name", "read", "a deleted entry and a live one of the same name"),
        ("dir.names_differ_in_case", "computed", "two names that differ only in case"),
        ("dir.bad_name_id", "read", "a name whose compression ID is neither 8 nor 16"),
        ("dir.deleted_bad_name_id", "read", "deleted ones with such a name"),
        ("dir.bare_name_id", "read", "ones whose name is a compression ID and nothing else"),
        ("dir.odd_id16_name", "read", "an ID 16 name with half a character"),
        ("dir.two_names_one_icb", "read", "two entries that name one ICB"),
        ("dir.paddings", "read", "the paddings of the entries, comma separated"),
        ("dir.impl_use_entries", "read", "entries with implementation use"),
        ("dir.subdirectories", "read", "entries with the directory bit"),
        ("dir.links_expected", "computed", "that and 1"),
        ("dir.links_above_expected", "computed", "its link count is higher"),
        ("dir.files_and_dirs", "computed", "it has both"),
        ("dir.blocks", "computed", "its data blocks, when not inline"),
        ("dir.fills_last_block", "computed", "its data ends with a block"),
        ("dir.header_split", "computed", "a descriptor whose first 38 bytes cross a block"),
        ("dir.name_split", "computed", "one whose rest crosses a block"),
        ("dir.foreign_location", "computed", "one whose tag location is not the block it is in"),
        ("dir.broken", "computed", "the descriptors break off"),
        ("symlink.components", "read", "path components"),
        ("symlink.types", "read", "their types in order (the first 64)"),
        ("symlink.first_type", "read", "the first one's type"),
        ("symlink.id16", "read", "a component with compression ID 16"),
        ("symlink.bad_id", "read", "one whose ID is neither 8 nor 16"),
        ("symlink.translated", "computed", "one the driver shows with #CRC"),
        ("symlink.longest_component", "read", "bytes of the longest name"),
        ("symlink.root_after_name", "read", "a root component that is not the first"),
        ("symlink.root_with_length", "read", "a type 1 component with an identifier"),
        ("symlink.dot_with_length", "read", "a type 3 or 4 component with an identifier"),
        ("symlink.unknown_type", "read", "a type other than 1 to 5"),
        ("symlink.one_block", "computed", "the data is one whole block"),
        ("symlink.target", "computed", "the target the driver makes of them"),
        ("time.atime", "computed", "access time as the driver reads it, in nanoseconds"),
        ("time.mtime", "computed", "the same for the modification time"),
        ("time.ctime", "computed", "the same for the attribute time"),
        ("time.btime", "computed", "the same for the creation time (efe)"),
        ("time.zero", "read", "a time with all bytes zero"),
        ("time.types", "read", "the types of the times, comma separated"),
        ("time.tz_positive", "read", "a local time with an offset above 0"),
        ("time.tz_negative", "read", "one below 0"),
        ("time.tz_unspecified", "read", "one with offset -2047"),
        ("time.mtime_offset", "read", "the offset of the modification time in minutes, when it is a local time"),
        ("time.mtime_offset_differs", "computed", "it is not that of the attribute time, which the driver writes with the same zone"),
        ("time.tz_ignored", "read", "an offset on a type other than 1"),
        ("time.year_min", "read", "the lowest year"),
        ("time.year_max", "read", "the highest year"),
        ("time.subsecond_99", "read", "99 in all three fields below the second"),
        ("time.subsecond_invalid", "read", "100 or more in one of them"),
        ("time.negative_field", "read", "an hour, minute or second of 128 or more"),
        ("time.btime_distinct", "computed", "efe: the creation time is a minute or more from each of the other times"),
        ("stream.directory", "read", "efe: the length of the stream directory's ICB address"),
        ("stream.directory_type", "read", "the stream directory: ICB file type"),
        ("stream.directory_allocation", "read", "its allocation descriptors"),
        ("stream.directory_blocks", "computed", "its data blocks, when not inline"),
        ("stream.directory_refused", "computed", "why it cannot be read"),
        ("stream.directory_straddle", "computed", "an entry crosses a block"),
        ("stream.count", "read", "its streams"),
        ("stream.named.", "read", "a stream with the name in lower case, other characters as `_` (udf:stream.named.udf_backup)"),
        ("stream.name_id16", "read", "a stream name with ID 16"),
        ("stream.bad_name_id", "read", "a stream name that is not valid CS0"),
        ("stream.metadata_bit", "read", "a stream entry with the metadata characteristic"),
        ("stream.flag_stream", "read", "a stream whose ICB has the stream flag"),
        ("stream.flag_system", "read", "a stream whose ICB has the system flag"),
        ("stream.empty", "read", "a stream without data"),
        ("stream.with_data", "read", "a stream with data"),
        ("stream.inline", "read", "a stream with its data in the ICB"),
        ("stream.in_extents", "read", "a stream with its data in extents"),
        ("stream.hole", "read", "a stream with a type 2 extent"),
        ("stream.entry_fe", "read", "a stream with a file entry"),
        ("stream.entry_efe", "read", "a stream with an extended file entry"),
    ]),
) for name, src, text in names for n in expanded(name)]

# ---- layouts ----------------------------------------------------------------------------------------------------------------------
# {structure: {field: (offset, type)}}; types: u8 u16 u32 u64 little endian, bN: N bytes, dN: a d-string field of N bytes, ts: a
# timestamp, regid: an entity identifier, cs: a charspec, ext: extent_ad, short: short_ad, long: long_ad, lb: lb_addr
TAG = {"tag.ident": (0, "u16"), "tag.version": (2, "u16"), "tag.checksum": (4, "u8"), "tag.reserved": (5, "u8"),
       "tag.serial": (6, "u16"), "tag.crc": (8, "u16"), "tag.crc_length": (10, "u16"), "tag.location": (12, "u32")}
ICB = {"icb.prior": (16, "u32"), "icb.strategy": (20, "u16"), "icb.strategy_param": (22, "u16"), "icb.max_entries": (24, "u16"),
       "icb.reserved": (26, "u8"), "icb.file_type": (27, "u8"), "icb.parent": (28, "lb"), "icb.flags": (34, "u16")}
LAYOUT = {
    "avdp": {"main": (16, "ext"), "reserve": (24, "ext"), "reserved": (32, "b480")},
    "pvd": {"vdsn": (16, "u32"), "number": (20, "u32"), "volume_ident": (24, "d32"), "vol_seq": (56, "u16"), "max_vol_seq": (58, "u16"),
            "interchange": (60, "u16"), "max_interchange": (62, "u16"), "charset_list": (64, "u32"), "max_charset_list": (68, "u32"),
            "volume_set_ident": (72, "d128"), "charset": (200, "cs"), "explanatory_charset": (264, "cs"), "abstract": (328, "ext"),
            "copyright": (336, "ext"), "app_ident": (344, "regid"), "recorded": (376, "ts"), "impl_ident": (388, "regid"),
            "impl_use": (420, "b64"), "predecessor": (484, "u32"), "flags": (488, "u16"), "reserved": (490, "b22")},
    "vdp": {"vdsn": (16, "u32"), "next": (20, "ext")},
    "iuvd": {"vdsn": (16, "u32"), "ident": (20, "regid"), "charset": (52, "cs"), "logical_volume_ident": (116, "d128"),
             "info1": (244, "d36"), "info2": (280, "d36"), "info3": (316, "d36"), "impl_ident": (352, "regid"), "impl_use": (384, "b128")},
    "pd": {"vdsn": (16, "u32"), "flags": (20, "u16"), "number": (22, "u16"), "contents": (24, "regid"), "unalloc_table": (56, "short"),
           "unalloc_bitmap": (64, "short"), "integrity_table": (72, "short"), "freed_table": (80, "short"), "freed_bitmap": (88, "short"),
           "header_reserved": (96, "b88"), "access": (184, "u32"), "start": (188, "u32"), "length": (192, "u32"),
           "impl_ident": (196, "regid"), "impl_use": (228, "b128"), "reserved": (356, "b156")},
    "lvd": {"vdsn": (16, "u32"), "charset": (20, "cs"), "logical_volume_ident": (84, "d128"), "block_size": (212, "u32"),
            "domain": (216, "regid"), "fsd": (248, "long"), "map_table_length": (264, "u32"), "maps": (268, "u32"),
            "impl_ident": (272, "regid"), "impl_use": (304, "b128"), "integrity": (432, "ext")},
    "usd": {"vdsn": (16, "u32"), "ads": (20, "u32")},
    "td": {"reserved": (16, "b496")},
    "lvid": {"recorded": (16, "ts"), "type": (28, "u32"), "next": (32, "ext"), "unique_id": (40, "u64"), "header_reserved": (48, "b24"),
             "partitions": (72, "u32"), "impl_length": (76, "u32")},
    "lvidiu": {"ident": (0, "regid"), "files": (32, "u32"), "dirs": (36, "u32"), "min_read": (40, "u16"), "min_write": (42, "u16"),
               "max_write": (44, "u16")},   # at 80 + 8 * partitions of the LVID
    "fsd": {"recorded": (16, "ts"), "interchange": (28, "u16"), "max_interchange": (30, "u16"), "charset_list": (32, "u32"),
            "max_charset_list": (36, "u32"), "number": (40, "u32"), "descriptor_number": (44, "u32"), "volume_charset": (48, "cs"),
            "logical_volume_ident": (112, "d128"), "charset": (240, "cs"), "file_set_ident": (304, "d32"), "copyright": (336, "d32"),
            "abstract": (368, "d32"), "root": (400, "long"), "domain": (416, "regid"), "next": (448, "long"), "streams": (464, "long"),
            "reserved": (480, "b32")},
    "fe": {**ICB, "uid": (36, "u32"), "gid": (40, "u32"), "permissions": (44, "u32"), "links": (48, "u16"), "record_format": (50, "u8"),
           "record_display": (51, "u8"), "record_length": (52, "u32"), "size": (56, "u64"), "blocks": (64, "u64"), "atime": (72, "ts"),
           "mtime": (84, "ts"), "ctime": (96, "ts"), "checkpoint": (108, "u32"), "ea_icb": (112, "long"), "impl_ident": (128, "regid"),
           "unique_id": (160, "u64"), "ea_length": (168, "u32"), "ad_length": (172, "u32")},
    "efe": {**ICB, "uid": (36, "u32"), "gid": (40, "u32"), "permissions": (44, "u32"), "links": (48, "u16"), "record_format": (50, "u8"),
            "record_display": (51, "u8"), "record_length": (52, "u32"), "size": (56, "u64"), "object_size": (64, "u64"),
            "blocks": (72, "u64"), "atime": (80, "ts"), "mtime": (92, "ts"), "btime": (104, "ts"), "ctime": (116, "ts"),
            "checkpoint": (128, "u32"), "reserved": (132, "u32"), "ea_icb": (136, "long"), "streams": (152, "long"),
            "impl_ident": (168, "regid"), "unique_id": (200, "u64"), "ea_length": (208, "u32"), "ad_length": (212, "u32")},
    "use": {**ICB, "ad_length": (36, "u32")},
    "ie": {**ICB, "indirect": (36, "long")},
    "te": {**ICB},
    "aed": {"previous": (16, "u32"), "ad_length": (20, "u32")},
    "fid": {"version": (16, "u16"), "characteristics": (18, "u8"), "name_length": (19, "u8"), "icb": (20, "long"), "impl_length": (36, "u16")},
    "sbd": {"bits": (16, "u32"), "bytes": (20, "u32")},
    "eahd": {"impl_location": (16, "u32"), "app_location": (20, "u32")},
    "sparing": {"ident": (16, "regid"), "entries": (48, "u16"), "reserved": (50, "u16"), "sequence": (52, "u32")},
    "vat20": {"header_length": (0, "u16"), "impl_length": (2, "u16"), "logical_volume_ident": (4, "d128"), "previous": (132, "u32"),
              "files": (136, "u32"), "dirs": (140, "u32"), "min_read": (144, "u16"), "min_write": (146, "u16"), "max_write": (148, "u16")},
    "vat15": {"ident": (0, "regid"), "previous": (32, "u32")},   # the last 36 bytes of the file
    "map1": {"type": (0, "u8"), "length": (1, "u8"), "vol_seq": (2, "u16"), "partition": (4, "u16")},
    "map2": {"type": (0, "u8"), "length": (1, "u8"), "ident": (4, "regid"), "vol_seq": (36, "u16"), "partition": (38, "u16"),
             "packet": (40, "u16"), "tables": (42, "u8"), "table_size": (44, "u32"), "table0": (48, "u32"), "table1": (52, "u32"),
             "table2": (56, "u32"), "table3": (60, "u32"),
             "file": (40, "u32"), "mirror": (44, "u32"), "bitmap": (48, "u32"), "alloc_unit": (52, "u32"), "align_unit": (56, "u16"),
             "flags": (58, "u8")},
}
TAGGED = {"avdp": 2, "pvd": 1, "vdp": 3, "iuvd": 4, "pd": 5, "lvd": 6, "usd": 7, "td": 8, "lvid": 9, "fsd": 0x100, "fid": 0x101,
          "aed": 0x102, "ie": 0x103, "te": 0x104, "fe": 0x105, "eahd": 0x106, "use": 0x107, "sbd": 0x108, "pie": 0x109, "efe": 0x10A,
          "sparing": 0}
for _name in TAGGED:
    LAYOUT[_name] = {**TAG, **LAYOUT.get(_name, {})}
NAMES = {v: k for k, v in TAGGED.items() if k != "sparing"}
SIZES = {"u8": 1, "u16": 2, "u32": 4, "u64": 8, "ts": 12, "regid": 32, "cs": 64, "ext": 8, "short": 8, "long": 16, "lb": 6}

FILE_TYPES = {0: "file", 4: "dir", 5: "file", 6: "blockdev", 7: "chardev", 9: "fifo", 10: "socket", 12: "symlink", 248: "file",
              249: "file"}                                     # inode.c udf_read_inode
ICB_FLAGS = {3: "sorted", 4: "nonrelocatable", 5: "archive", 6: "setuid", 7: "setgid", 8: "sticky", 9: "contiguous", 10: "system",
             11: "transformed", 12: "multiversion", 13: "stream", 14: "reserved14", 15: "reserved15"}
FID_CHARS = {0: "hidden", 1: "directory", 2: "deleted", 3: "parent", 4: "metadata", 5: "reserved5", 6: "reserved6", 7: "reserved7"}
AD_FORMS = {0: "short", 1: "long", 2: "extended", 3: "inline"}
NONE32 = 0xFFFFFFFF


def size_of(kind):
    return SIZES[kind] if kind in SIZES else int(kind[1:])


def get(data, struct_name, field, base=0):
    """The value of a field: a number, or for long/short/ext/lb a tuple, for the rest its bytes."""
    off, kind = LAYOUT[struct_name][field]
    raw = data[base + off:base + off + size_of(kind)]
    if len(raw) < size_of(kind):
        raise ValueError(f"{struct_name}.{field}: past the end")
    if kind in ("u8", "u16", "u32", "u64"):
        return int.from_bytes(raw, "little")
    if kind in ("short", "ext"):
        return struct.unpack("<II", raw)                       # length, location
    if kind == "long":
        return struct.unpack("<IIH", raw[:10]) + (raw[10:],)   # length, block, partition, implementation use
    if kind == "lb":
        return struct.unpack("<IH", raw)
    return raw


# ---- checks and text --------------------------------------------------------------------------------------------------------------

def _crc_table():
    out = []
    for n in range(256):
        c = n << 8
        for _ in range(8):
            c = ((c << 1) ^ 0x1021 if c & 0x8000 else c << 1) & 0xFFFF
        out.append(c)
    return out


CRC = _crc_table()


def crc16(data, c=0):
    """CRC-ITU-T, polynomial 0x1021, start 0 (linux lib/crc/crc-itu-t.c)."""
    for b in data:
        c = ((c << 8) & 0xFFFF) ^ CRC[(c >> 8) ^ b]
    return c


def tag_checksum(tag):
    return (sum(tag[:16]) - tag[4]) & 0xFF


def tag_problems(data, block):
    """What misc.c udf_read_tagged refuses of the descriptor at `data`: of location, checksum, version, crc_length, crc."""
    out = []
    if get(data, "td", "tag.location") != block:
        out.append("location")
    if tag_checksum(data) != data[4]:
        out.append("checksum")
    if get(data, "td", "tag.version") not in (2, 3):
        out.append("version")
    n = get(data, "td", "tag.crc_length")
    if n + 16 > len(data):
        out.append("crc_length")
    elif crc16(data[16:16 + n]) != get(data, "td", "tag.crc"):
        out.append("crc")
    return out


def regid(raw):
    """(flags, identifier text, 8 suffix bytes)"""
    return raw[0], raw[1:24].rstrip(b"\0").decode("latin-1"), raw[24:32]


def cs0(raw):
    """The text of compressed unicode bytes (an ID byte, then the characters), or None when they are not valid CS0."""
    if not raw:
        return ""
    if raw[0] == 8:
        return raw[1:].decode("latin-1")
    if raw[0] == 16 and len(raw) % 2 == 1:
        return raw[1:].decode("utf-16-be", "surrogatepass")
    return None


def dstring(raw):
    """(text or None, length byte)"""
    n = raw[-1]
    return (cs0(raw[:n]) if n < len(raw) else None), n


def utf8(c):
    return chr(c).encode("utf-8")


def file_name(ocu, limit=254):
    """The name linux shows for a stored identifier (unicode.c udf_name_from_CS0 with translate, utf8): (bytes or None, tags).
    tags: `illegal` a character was replaced, `cut` the output did not fit, `crc` the name carries #XXXX."""
    if not ocu:
        return b"", set()
    if ocu[0] not in (8, 16):
        return None, {"bad_id"}
    u, body, tags = ocu[0] >> 3, ocu[1:], set()
    if len(body) % u:
        return None, {"odd"}

    def char(i):
        """(code or None when it cannot be converted, bytes used)"""
        if u == 1:
            return body[i], 1
        c = body[i] << 8 | body[i + 1]
        if c & 0xF800 != 0xD800:
            return c, 2
        if c & 0x400 or i + 2 >= len(body):
            return None, 2
        n = body[i + 2] << 8 | body[i + 3]
        if n & 0xF800 != 0xD800 or not n & 0x400:
            return None, 4
        return 0x10000 + ((c & 0x3FF) << 10) + (n & 0x3FF), 4

    def conv(out, room, i):
        """udf_name_conv_char: one output character from position i on: (got one, next position)"""
        bad, c = False, None
        got = False
        while not got and i < len(body):
            if len(out) >= room:
                tags.add("cut")
                return False, i
            c, n = char(i)
            if c is None or c == 0 or c == 0x2F:
                bad = True
            elif bad:
                break
            else:
                got = True
            i += n
        if bad:
            tags.add("illegal")
            c, got = 0x5F, True
        if got:
            enc = utf8(c)
            if len(out) + len(enc) > room:
                tags.add("cut")
                return False, i
            out += enc
        return got, i

    ext_at, n, idx = -1, 0, len(body) - u
    while idx >= 0 and n < 5:                                  # EXT_SIZE 5
        c = body[idx] if u == 1 else body[idx] << 8 | body[idx + 1]
        if c == 0x2E:
            if n:
                ext_at = idx
            break
        idx, n = idx - u, n + 1
    ext, ext_crc = bytearray(), 0
    if ext_at >= 0:
        ext += b"."
        i = ext_at + u
        room = min(5 * 6 + 1, limit)
        while True:
            got, i = conv(ext, room, i)
            if not got:
                break
            if len(ext) + 5 < limit:
                ext_crc = len(ext)
    out, i, keep = bytearray(), 0, 0
    while True:
        if i == ext_at:
            if len(out) > limit - len(ext):
                tags.add("cut")
            break
        got, i = conv(out, limit, i)
        if not got:
            break
        if len(out) <= limit - len(ext) - 5:
            keep = len(out)
    if bytes(out) in (b".", b".."):
        tags.add("dot")
    n_ext = len(ext)
    if tags:
        tags.add("crc")
        out = out[:keep] + b"#%04X" % crc16(body)
        n_ext = ext_crc
    return bytes(out + ext[:n_ext])[:limit], tags


def stamp(raw):
    """A timestamp's fields: {type, tz (signed minutes), year, month, day, hour, minute, second, centi, hundreds, micro}"""
    tt, year = struct.unpack("<HH", raw[:4])
    tz = tt & 0xFFF
    return {"type": tt >> 12, "tz": tz - 0x1000 if tz & 0x800 else tz, "year": year,
            **dict(zip(("month", "day", "hour", "minute", "second", "centi", "hundreds", "micro"), raw[4:12]))}


def stamp_ns(raw):
    """The time linux makes of a timestamp (udftime.c udf_disk_stamp_to_time, kernel/time/time.c mktime64), in nanoseconds."""
    s = stamp(raw)
    mon, year = s["month"] - 2, s["year"]
    if mon <= 0:
        mon, year = mon + 12, year - 1
    # mktime64 has unsigned int for the year: the one before year 0 wraps, and so do the days counted from it
    year &= NONE32
    days = (year // 4 - year // 100 + year // 400 + 367 * mon // 12 + s["day"]) & NONE32
    sec = (((days + (year * 365 & NONE32) - 719499) * 24 + s["hour"]) * 60 + s["minute"]) * 60 + s["second"]
    if s["type"] == 1 and s["tz"] != -2047:
        sec -= s["tz"] * 60
    ok = max(s["centi"], s["hundreds"], s["micro"]) < 100
    return sec * 10 ** 9 + (1000 * (s["centi"] * 10000 + s["hundreds"] * 100 + s["micro"]) if ok else 0)


def slug(text):
    """A name as the tail of a fact: lower case, everything but letters and digits one underscore."""
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_") or "empty"


# ---- the disk and the volume ------------------------------------------------------------------------------------------------------

class Disk:
    def __init__(self, path):
        self.fd = os.open(path, os.O_RDONLY | getattr(os, "O_BINARY", 0))
        self.size = os.lseek(self.fd, 0, os.SEEK_END)

    def read(self, off, n):
        if off < 0 or off >= self.size or n <= 0:
            return b""
        if hasattr(os, "pread"):
            return os.pread(self.fd, n, off)
        os.lseek(self.fd, off, os.SEEK_SET)
        return os.read(self.fd, n)

    def data_ranges(self):
        """The ranges that are not holes."""
        if not hasattr(os, "SEEK_DATA"):
            return [(0, self.size)]
        out, at = [], 0
        while at < self.size:
            try:
                a = os.lseek(self.fd, at, os.SEEK_DATA)
            except OSError:
                break
            at = os.lseek(self.fd, a, os.SEEK_HOLE)
            out.append((a, at))
        return out

    def close(self):
        os.close(self.fd)


class Unreadable(Exception):
    pass


class Volume:
    """The structures of the volume on a Disk. Parsing stops where the reference reader would, with the reason in `errors`; what was
    found until then is kept."""

    def __init__(self, disk):
        self.disk, self.errors = disk, []
        self.bs = self.session = None
        self.earlier = False         # a volume stands before the session that is read
        self.anchors = {}            # {block: bytes} of every valid anchor at a place a reader looks
        self.maps, self.pds, self.records, self.sequences = [], {}, {}, {}
        self.lvid = self.fsd = self.vat = None
        self.split_fids = {}         # {(absolute block of the directory's entry, byte in its data): faults}, filled by fids()
        self.owner = {}              # {absolute block: path of the object it belongs to}, filled by walk()
        self.found = self.find_anchors()
        if not self.found:
            self.errors.append("no anchor volume descriptor pointer")
            return
        self.read_sequences()

    # -- blocks
    def block(self, n, count=1):
        if n is None or n == NONE32:
            raise Unreadable("block 0xFFFFFFFF")
        d = self.disk.read(n * self.bs, self.bs * count)
        if len(d) < self.bs * count:
            raise Unreadable(f"block {n} is past the end")
        return d

    def tagged(self, block, location=None):
        """(bytes, structure name, problems) of the descriptor at an absolute block"""
        d = self.block(block)
        return d, NAMES.get(get(d, "td", "tag.ident")), tag_problems(d, block if location is None else location)

    # -- anchors and block size
    def anchor_places(self, bs, session=0):
        last = self.disk.size // bs - 1
        places = {"256": session + 256}
        for k, back in (("last", 0), ("l-1", 1), ("l-2", 2), ("l-150", 150), ("l-152", 152)):
            places[k] = last - back
            places[f"{k}-256"] = last - back - 256
        places["512"] = session + 512
        return {k: b for k, b in places.items() if 0 <= b <= last}

    def anchor_at(self, bs, block):
        d = self.disk.read(block * bs, bs)
        return d if len(d) == bs and get(d, "td", "tag.ident") == 2 and not tag_problems(d, block) else None

    def find_anchors(self):
        """The block size and session whose anchors are where super.c udf_scan_anchors looks, 512 first and doubling (udf_fill_super);
        else a search of the whole disk for an anchor that names its own block (a session= or anchor= volume)."""
        for bs in (512, 1024, 2048, 4096):
            hits = {k: b for k, b in self.anchor_places(bs).items() if self.anchor_at(bs, b)}
            if hits:
                self.bs, self.session = bs, 0
                self.places = hits
                self.searched = False
                if "256" in hits or self.vrs_at(0):
                    self.later_session()
                    return True
                # only an anchor near the end and no recognition sequence at the start: a volume that begins at a later session
                saved = (bs, hits)
                if self.search_anchor(session_only=True):
                    return True
                self.bs, self.places = saved
                self.session, self.searched = 0, False
                return True
        if self.search_anchor():
            return True
        for bs in (8192, 16384, 32768):                        # no driver of Linux reads these; a mount refuses the volume
            hits = {k: b for k, b in self.anchor_places(bs).items() if self.anchor_at(bs, b)}
            if hits:
                self.bs, self.session, self.places, self.searched = bs, 0, hits, False
                return True
        return False

    def later_session(self):
        """The last session of a disk whose first volume is there too: a recognition sequence with an anchor 256 blocks behind its start.
        A session starts at a multiple of 32 blocks; only recorded ranges are looked at."""
        last = 0
        for a, b in self.disk.data_ranges():
            first = max(32, (a - 32768) // self.bs // 32 * 32)
            for s in range(first, b // self.bs + 1, 32):
                if self.vrs_at(s) and self.anchor_at(self.bs, s + 256):
                    last = max(last, s)
        if last:
            self.session, self.earlier = last, True
            self.places = {k: n for k, n in self.anchor_places(self.bs, last).items() if n > last and self.anchor_at(self.bs, n)}

    def search_anchor(self, session_only=False):
        """An anchor anywhere on the disk that names its own block; session_only: one with a recognition sequence 256 blocks before."""
        for a, b in self.disk.data_ranges():
            at = a
            while at < b:
                chunk = self.disk.read(at, min(b - at, 1 << 22) + 512)
                for m in re.finditer(rb"\x02\x00[\x02\x03]\x00", chunk):
                    pos = at + m.start()
                    if pos % 512:
                        continue
                    for bs in (512, 1024, 2048, 4096):
                        if pos % bs == 0 and self.anchor_at(bs, pos // bs):
                            self.bs, self.searched = bs, True
                            block = pos // bs
                            self.session = block - 256 if block > 256 and self.vrs_at(block - 256) else 0
                            if session_only and not self.session:
                                continue
                            self.places = {k: n for k, n in self.anchor_places(bs, self.session).items() if self.anchor_at(bs, n)}
                            self.places.setdefault("other", block) if block not in self.places.values() else None
                            return True
                at += 1 << 22
        return False

    def vrs_at(self, session):
        d = self.disk.read(session * self.bs + 32768, 6)
        return d[1:6] in (b"BEA01", b"CD001", b"NSR02", b"NSR03")

    # -- volume descriptor sequences
    def sequence(self, start, length):
        """super.c udf_process_sequence: [{block, name, data}] of a sequence, following pointers, and how it ended."""
        out, end, n, last, pointers, after = [], "extent", start, start + length // self.bs - 1, 0, 0
        if length < self.bs:
            return out, "empty", 0, 0
        while n <= last:
            try:
                d, name, bad = self.tagged(n)
            except Unreadable:
                end = "unreadable"
                break
            more = 0
            if name == "lvd" and bad == ["crc_length"]:          # ECMA-167 3/10.6: the table of maps can run past the block
                blocks = (get(d, "td", "tag.crc_length") + 16 + self.bs - 1) // self.bs
                whole = self.disk.read(n * self.bs, blocks * self.bs)
                if not tag_problems(whole, n):
                    d, bad, more = whole, [], blocks - 1
            if bad:
                end = "zero" if not any(d) else "invalid:" + "+".join(bad)
                break
            out.append({"block": n, "name": name or f"tag{get(d, 'td', 'tag.ident')}", "data": d})
            n += more
            if name == "vdp":
                pointers += 1
                if pointers > 64:
                    end = "too many pointers"
                    break
                ln, loc = get(d, "vdp", "next")
                n, last = loc, loc + ln // self.bs - 1
                continue
            if name == "td":
                end = "td"
                for k in range(n + 1, last + 1):
                    raw = self.disk.read(k * self.bs, self.bs)
                    after += len(raw) == self.bs and any(raw[:16]) and not tag_problems(raw, k)
                break
            n += 1
        return out, end, pointers, after

    def prevailing(self, seq):
        """{name: record}, {partition number: record}: the later of equal or higher sequence numbers (super.c)."""
        one, parts = {}, {}
        for r in seq:
            if r["name"] not in ("pvd", "iuvd", "lvd", "usd", "pd"):
                continue
            box, key = (parts, get(r["data"], "pd", "number")) if r["name"] == "pd" else (one, r["name"])
            if key not in box or get(r["data"], r["name"], "vdsn") >= get(box[key]["data"], r["name"], "vdsn"):
                box[key] = r
        return one, parts

    def read_sequences(self):
        order = ["256", "last", "last-256", "l-1", "l-1-256", "l-2", "l-2-256", "l-150", "l-150-256", "l-152", "l-152-256", "512", "other"]
        used = None
        for place in order:
            if place not in self.places:
                continue
            d = self.anchor_at(self.bs, self.places[place])
            self.anchors.setdefault(self.places[place], d)
            if used:
                continue
            for which in ("main", "reserve"):
                ln, loc = get(d, "avdp", which)
                seq, end, pointers, after = self.sequence(loc, ln)
                self.sequences[which] = {"start": loc, "length": ln, "seq": seq, "end": end, "pointers": pointers, "after": after}
            for which in ("main", "reserve"):
                one, parts = self.prevailing(self.sequences[which]["seq"])
                if "pvd" in one:
                    self.records, self.pds, used = one, parts, which
                    self.used_anchor = place
                    break
        self.used = used
        if not used:
            self.errors.append("no volume descriptor sequence with a primary volume descriptor")
            return
        if "lvd" not in self.records:
            self.errors.append("no logical volume descriptor")
            return
        self.read_maps()
        self.read_lvid()
        self.read_fsd()

    # -- partitions
    def read_maps(self):
        lvd = self.records["lvd"]["data"]
        n, room, off = get(lvd, "lvd", "maps"), min(get(lvd, "lvd", "map_table_length"), len(lvd) - 440), 0
        while len(self.maps) < n and off + 2 <= room:
            at = 440 + off
            kind, ln = lvd[at], lvd[at + 1]
            m = {"at": at, "kind": "unknown", "type": kind, "length": ln, "raw": lvd[at:at + max(ln, 64)], "number": None, "pd": None}
            if kind == 1:
                m.update(kind="type1", number=get(m["raw"], "map1", "partition"), vol_seq=get(m["raw"], "map1", "vol_seq"))
            elif kind == 2:
                flags, ident, suffix = regid(get(m["raw"], "map2", "ident"))
                m.update(number=get(m["raw"], "map2", "partition"), vol_seq=get(m["raw"], "map2", "vol_seq"), ident=ident, flags=flags,
                         suffix=int.from_bytes(suffix[:2], "little"),
                         kind={"*UDF Virtual Partition": "virtual", "*UDF Sparable Partition": "sparable",
                               "*UDF Metadata Partition": "metadata"}.get(ident, "unknown"))
            self.maps.append(m)
            off += ln
            if ln == 0:
                break
        self.map_bytes = off
        pvd = self.records.get("pvd")
        here, last = (get(pvd["data"], "pvd", "vol_seq"), get(pvd["data"], "pvd", "max_vol_seq")) if pvd else (None, 0)
        for m in self.maps:
            other = here is not None and here != m.get("vol_seq") and 0 < (m.get("vol_seq") or 0) <= last      # on another volume of the set
            r = self.pds.get(m["number"]) if m["kind"] != "unknown" and not other else None
            if r:
                m["pd"] = r["data"]
                m["start"], m["blocks"] = get(r["data"], "pd", "start"), get(r["data"], "pd", "length")
            if m["kind"] == "sparable":
                self.read_sparing(m)
        for i, m in enumerate(self.maps):
            if m["kind"] in ("virtual", "metadata"):
                m["base"] = next((k for k, b in enumerate(self.maps) if b["kind"] in ("type1", "sparable") and b["number"] == m["number"]), None)
        for i, m in enumerate(self.maps):
            try:
                if m["kind"] == "virtual" and m["base"] is not None:
                    self.read_vat(m)
                elif m["kind"] == "metadata" and m["base"] is not None:
                    self.read_metadata(m)
            except (Unreadable, ValueError) as e:
                self.errors.append(f"partition map {i} ({m['kind']}): {e}")

    def read_sparing(self, m):
        raw = m["raw"]
        m["packet"], m["tables"], m["table_size"] = (get(raw, "map2", k) for k in ("packet", "tables", "table_size"))
        m["locations"] = [get(raw, "map2", f"table{k}") for k in range(min(m["tables"], 4))]
        m["spare"] = []
        for loc in m["locations"]:
            t = {"location": loc, "valid": False}
            m["spare"].append(t)
            d = self.disk.read(loc * self.bs, max(self.bs, min(m["table_size"], 1 << 20)))
            if len(d) < 56:
                continue
            t["problems"] = tag_problems(d, loc)
            t["tag_zero"] = not any(d[:16])
            t["ident"], t["n"], t["sequence"] = regid(get(d, "sparing", "ident")), get(d, "sparing", "entries"), get(d, "sparing", "sequence")
            t["entries"] = [struct.unpack_from("<II", d, 56 + 8 * k) for k in range(min(t["n"], (len(d) - 56) // 8))]
            t["valid"] = not t["problems"] and get(d, "sparing", "tag.ident") == 0 and t["ident"][1].startswith("*UDF Sparing Table") \
                and 56 + 8 * t["n"] <= self.bs

    def physical(self, block, part):
        """partition.c udf_get_pblock: the absolute block of a logical block; Unreadable when it has none."""
        if part >= len(self.maps):
            raise Unreadable(f"partition reference {part} of {len(self.maps)}")
        m = self.maps[part]
        if m["kind"] == "virtual":
            v = m.get("vat")
            if not v or block >= len(v["entries"]):
                raise Unreadable(f"virtual block {block} is past the VAT")
            return self.physical(v["entries"][block], m["base"])
        if m["kind"] == "metadata":
            for which in ("file", "mirror"):
                f = m.get(which)
                if not f:
                    continue
                at = 0
                for t, ln, blk, p in f["extents"]:
                    n = (ln + self.bs - 1) // self.bs
                    if at <= block < at + n:
                        if t == 0:
                            return self.physical(blk + block - at, p)
                        break
                    at += n
            raise Unreadable(f"metadata block {block} is not mapped")
        if m.get("start") is None:
            raise Unreadable(f"partition map {part} has no partition descriptor")
        if m["kind"] == "sparable":
            t = next((t for t in m["spare"] if t["valid"]), None)
            packet = block & ~(m["packet"] - 1)
            for orig, mapped in t["entries"] if t else []:
                if orig >= 0xFFFFFFF0 or orig > packet:
                    break
                if orig == packet:
                    return mapped + (block & (m["packet"] - 1))
        return (m["start"] + block) & 0xFFFFFFFF                # the driver's sum has 32 bits: a huge block leads in front of the partition

    # -- file entries
    def icb(self, block, part, hidden=False):
        """The file entry at a logical address as inode.c udf_read_inode takes it: {data, name, block, part, physical, ...}. `refused`
        says why the driver would not read it."""
        out = {"icb": (block, part), "physical": self.physical(block, part), "refused": None, "steps": 0, "next": None}
        while True:
            pb = self.physical(block, part)
            d, name, bad = self.tagged(pb, block)
            out.update(data=d, name=name, block=block, part=part, problems=bad)
            if bad:
                out["refused"] = "tag " + "+".join(bad)
                return out
            if name not in ("fe", "efe", "use"):
                out["refused"] = f"tag {name}"
                return out
            strategy = get(d, "fe", "icb.strategy")
            try:
                nd, nname, nbad = self.tagged(self.physical(block + 1, part), block + 1)
            except Unreadable:
                nd, nname, nbad = b"", None, ["unreadable"]
            if out["steps"] == 0:
                out["next"] = nname if not nbad and nname in ("ie", "te") else "other"
                out["ie_length"] = get(nd, "ie", "indirect")[0] if out["next"] == "ie" else None
                out["ie_file_type"] = get(nd, "ie", "icb.file_type") if out["next"] == "ie" else None
            if strategy == 4096:
                if not nbad and nname == "ie":
                    ln, b, p, _ = get(nd, "ie", "indirect")
                    if ln:
                        out["steps"] += 1
                        if out["steps"] > 1024:
                            out["refused"] = "too many indirect entries"
                            return out
                        block, part = b, p
                        continue
            elif strategy != 4:
                out["refused"] = f"strategy {strategy}"
            break
        if name == "use":
            out.update(form=get(d, "use", "icb.flags") & 7, ads_at=40, ad_length=get(d, "use", "ad_length"), ea=b"", size=0)
            self.extents(out)
            return out
        fixed = 176 if name == "fe" else 216
        g = lambda k: get(d, name, k)  # noqa: E731
        lea, lad = g("ea_length"), g("ad_length")
        out.update(form=g("icb.flags") & 7, ads_at=fixed + lea, ad_length=lad, size=g("size"), ea=d[fixed:fixed + lea], fixed=fixed)
        why = None
        if out["form"] not in (0, 1, 3):
            why = "allocation form"
        elif not g("links") and not hidden:
            why = "link count 0"
        elif fixed + lea + lad > self.bs:
            why = "descriptors past the block"
        elif out["form"] == 3 and lad != g("size"):
            why = "inline length"
        elif g("icb.file_type") not in FILE_TYPES and g("icb.file_type") not in (250, 251, 252):
            why = "file type"
        out["refused"] = out["refused"] or why
        self.extents(out)
        return out

    def extents(self, e):
        """e["extents"]: [(type, bytes, block, partition)] in order, a type 3 followed and left out; e["aeds"]: the allocation extent
        descriptors; e["raw_ads"]: the descriptors as stored with their implementation use."""
        e["extents"], e["aeds"], e["raw_ads"], e["ads_end"] = [], [], [], "length"
        if e["form"] == 3:
            e["inline"] = e["data"][e["ads_at"]:e["ads_at"] + e["ad_length"]]
            return
        step = {0: 8, 1: 16, 2: 20}.get(e["form"])
        if not step:
            return
        area, hops = e["data"][e["ads_at"]:e["ads_at"] + e["ad_length"]], 0
        while True:
            follow = None
            for k in range(0, len(area) - step + 1, step):
                if step == 8:
                    ln, blk = struct.unpack_from("<II", area, k)
                    p, use = e["part"], b""
                elif step == 16:
                    ln, blk, p = struct.unpack_from("<IIH", area, k)
                    use = area[k + 10:k + 16]
                else:
                    ln, _, _, blk, p = struct.unpack_from("<IIIIH", area, k)
                    use = b""
                if ln == 0:
                    e["ads_end"] = "zero"
                    break
                t, ln = ln >> 30, ln & 0x3FFFFFFF
                e["raw_ads"].append((t, ln, blk, p, use))
                if t == 3:
                    follow = (blk, p)
                    break
                e["extents"].append((t, ln, blk, p))
            if not follow:
                return
            hops += 1
            if hops > 100000:
                e["refused"] = e["refused"] or "endless allocation descriptors"
                return
            try:
                pb = self.physical(*follow)
                d = self.block(pb)
            except Unreadable as x:
                e["refused"] = e["refused"] or f"allocation extent: {x}"
                return
            n = get(d, "aed", "ad_length")
            e["aeds"].append({"block": follow[0], "part": follow[1], "physical": pb, "previous": get(d, "aed", "previous"), "ad_length": n,
                              "version": get(d, "aed", "tag.version"), "crc_length": get(d, "aed", "tag.crc_length"),
                              "problems": tag_problems(d, follow[0]), "ident": get(d, "aed", "tag.ident")})
            if 24 + n > self.bs:
                e["refused"] = e["refused"] or "allocation extent length"
                return
            area = d[24:24 + n]

    def content(self, e, limit=1 << 26):
        """The bytes of a file (holes as zeros), at most `limit`. A directory's extents count to the end of their last block, as the
        driver reads them (directory.c udf_fiiter_advance_blk): one of Linux 2.6.12 has entries behind the recorded length."""
        if e["form"] == 3:
            return e["inline"]
        out, left = bytearray(), min(e["size"], limit)
        for t, ln, blk, p in self.spans(e):
            n = min(ln, left)
            if n <= 0:
                break
            if t == 0:
                k = 0
                while k * self.bs < n:
                    out += self.block(self.physical(blk + k, p))[:n - k * self.bs]
                    k += 1
            else:
                out += bytes(n)
            left -= n
        return bytes(out) + bytes(max(left, 0))

    def spans(self, e):
        """The extents as the driver reads through them: a directory's in whole blocks."""
        whole = self.bs if e["name"] in ("fe", "efe") and get(e["data"], e["name"], "icb.file_type") in (4, 13) else 1
        return [(t, -(-ln // whole) * whole, blk, p) for t, ln, blk, p in e["extents"]]

    # -- virtual and metadata partitions
    def read_vat(self, m):
        base = self.maps[m["base"]]
        last = self.disk.size // self.bs - 1
        # super.c udf_load_vat: the last recorded block (an anchor found at a last-block candidate moves it), then the device's last
        starts = [self.places[self.used_anchor]] if self.used_anchor.startswith("l") and not self.used_anchor.endswith("256") else []
        if self.used_anchor.endswith("-256"):
            starts = [self.places[self.used_anchor] + 256]
        for start in dict.fromkeys(starts + [last]):
            for b in range(start, max(start - 4, base["start"] - 1), -1):
                try:
                    e = self.icb(b - base["start"], m["base"], hidden=True)
                except (Unreadable, ValueError):
                    continue
                if e["refused"] or e["name"] == "use":
                    continue
                data = self.content(e)
                v = {"entry": e, "back": last - b, "data": data, "form": "1.50" if m["suffix"] < 0x200 else "2.00"}
                v["start"] = 0 if v["form"] == "1.50" else get(data, "vat20", "header_length")
                n = (len(data) - (36 if v["form"] == "1.50" else v["start"])) // 4
                v["entries"] = list(struct.unpack_from(f"<{n}I", data, v["start"])) if n > 0 else []
                d = self.disk.read(last * self.bs, self.bs)
                v["other_last"] = last - b > 0 and int.from_bytes(d[:2], "little") in (261, 266) \
                    and tag_problems(d, int.from_bytes(d[12:16], "little")) == [] and int.from_bytes(d[12:16], "little") != last - base["start"]
                m["vat"] = self.vat = v
                return
        raise Unreadable("no virtual allocation table")

    def read_metadata(self, m):
        for which in ("file", "mirror", "bitmap"):
            m[which + "_location"] = get(m["raw"], "map2", which)
        for which in ("file", "mirror", "bitmap"):
            m[which] = None
            if m[which + "_location"] == NONE32:
                continue
            try:
                e = self.icb(m[which + "_location"], m["base"], hidden=True)
            except (Unreadable, ValueError) as x:
                self.errors.append(f"metadata {which} file: {x}")
                continue
            if e["refused"] or (which != "bitmap" and e["form"] != 0):
                self.errors.append(f"metadata {which} file: {e['refused'] or 'not short descriptors'}")
                m[which + "_refused"] = e
                continue
            m[which] = e

    # -- integrity and file set
    def read_lvid(self):
        """super.c udf_load_logicalvolint: every LVID in order; the last valid one prevails."""
        ln, loc = get(self.records["lvd"]["data"], "lvd", "integrity")
        self.lvids, self.lvid_end, hops = [], "extent", 0
        self.lvid_behind, self.lvid_unlinked = 0, False
        while ln > 0 and hops < 1000:
            hops += 1
            group = []
            while ln > 0:
                try:
                    d, name, bad = self.tagged(loc)
                except Unreadable:
                    self.lvid_end = "unreadable"
                    break
                if bad or name != "lvid":
                    self.lvid_end = "td" if name == "td" and not bad else "zero" if not any(d) else "invalid:" + "+".join(bad or [str(name)])
                    if name == "lvid" and bad:
                        self.lvid_bad = {"block": loc, "data": d, "problems": bad}
                    for k in range(1, (ln - 1) // self.bs + 1 if self.lvid_end == "td" else 0):
                        with contextlib.suppress(Unreadable):
                            _, name, bad = self.tagged(loc + k)
                            self.lvid_behind += name == "lvid" and not bad
                    break
                group.append({"block": loc, "data": d})
                ln, loc = ln - self.bs, loc + 1
            if not group:
                break
            self.lvids += group
            self.lvid_unlinked |= any(get(x["data"], "lvid", "next")[0] for x in group[:-1])
            d = group[-1]["data"]
            if 80 + 8 * get(d, "lvid", "partitions") + get(d, "lvid", "impl_length") <= self.bs:
                self.lvid = group[-1]
            ln, loc = get(d, "lvid", "next")

    def read_fsd(self):
        ln, block, part, _ = get(self.records["lvd"]["data"], "lvd", "fsd")
        if block == NONE32 and part == 0xFFFF:
            self.errors.append("no file set descriptor recorded")
            return
        try:
            pb = self.physical(block, part)
            d, name, bad = self.tagged(pb, block)
        except Unreadable as e:
            self.errors.append(f"file set descriptor: {e}")
            return
        if bad or name != "fsd":
            self.errors.append(f"file set descriptor: {'+'.join(bad) or 'tag ' + str(name)}")
            return
        self.fsd = {"block": block, "part": part, "physical": pb, "data": d}

    def fids(self, e):
        """The file identifier descriptors of a directory: [{at, version, characteristics, icb, use, name, ...}]; raises ValueError where
        the stream breaks off."""
        data, at, out = self.content(e), 0, []
        while at < e["size"]:
            if at + 38 > len(data) or get(data, "fid", "tag.ident", at) != 0x101:
                raise ValueError(f"no file identifier descriptor at {at}")
            liu, lfi = get(data, "fid", "impl_length", at), get(data, "fid", "name_length", at)
            end = at + 38 + liu + lfi
            whole = (end + 3) & ~3
            if whole > len(data):
                raise ValueError(f"file identifier descriptor at {at} runs past the directory")
            out.append({"at": at, "end": whole, "version": get(data, "fid", "version", at), "chars": get(data, "fid", "characteristics", at),
                        "icb": get(data, "fid", "icb", at), "use": data[at + 38:at + 38 + liu], "name": data[at + 38 + liu:end],
                        "pad": data[end:whole], "location": get(data, "fid", "tag.location", at), "serial": get(data, "fid", "tag.serial", at),
                        "raw": data[at:whole]})
            if at // self.bs != (whole - 1) // self.bs and "crc" in (bad := checksum_faults(data[at:whole])):
                self.split_fids[e["physical"], at] = bad
            at = whole
        return out

    def where(self, e, offset):
        """The logical block that holds byte `offset` of a file (its own block for in-ICB data)."""
        if e["form"] == 3:
            return e["block"]
        for t, ln, blk, p in self.spans(e):
            if offset < ln:
                return blk + offset // self.bs
            offset -= ln
        return None


# ---- the facts --------------------------------------------------------------------------------------------------------------------

def put(d, name, value):
    """A fact is left out when it does not hold; numbers (0 too) and texts stay."""
    if value is not None and value is not False:
        d["udf:" + name] = value


def ident_facts(d, prefix, raw):
    flags, ident, suffix = regid(raw)
    put(d, prefix, ident)
    put(d, prefix + "_flags", flags)
    put(d, prefix + "_suffix", suffix.hex())
    return ident, suffix


def dstring_facts(d, prefix, raw):
    text, n = dstring(raw)
    put(d, prefix, text)
    put(d, prefix + "_length", n)
    put(d, prefix + "_id", raw[0] if any(raw) else None)
    put(d, prefix + "_zero", not any(raw))
    put(d, prefix + "_invalid", text is None)
    put(d, prefix + "_latin1", bool(text) and raw[0] == 8 and any(ord(c) > 127 for c in text))


def charset_facts(d, name, raws):
    put(d, name, all(r[0] == 0 and r[1:].rstrip(b"\0") == b"OSTA Compressed Unicode" for r in raws))


def popcount(data):
    return bin(int.from_bytes(data, "little")).count("1")


def volume_facts(v):
    f, disk = {}, v.disk
    mbr = disk.read(0, 512)
    if len(mbr) == 512 and mbr[510:512] == b"\x55\xaa":
        put(f, "mbr.present", True)
        put(f, "mbr.partitions", sum(any(mbr[446 + 16 * k:462 + 16 * k]) for k in range(4)))
        put(f, "mbr.type", mbr[450])
        put(f, "mbr.start", int.from_bytes(mbr[454:458], "little"))
        put(f, "mbr.sectors", int.from_bytes(mbr[458:462], "little"))
        put(f, "mbr.whole_disk", int.from_bytes(mbr[454:458], "little") == 0 and int.from_bytes(mbr[458:462], "little") == disk.size // 512)
        put(f, "mbr.whole_disk_in_blocks", bool(v.found) and v.bs > 512 and int.from_bytes(mbr[454:458], "little") == 0 and
            int.from_bytes(mbr[458:462], "little") == disk.size // v.bs)
        put(f, "mbr.start_chs", mbr[447:450].hex())
    if not v.found:
        return f
    bs = v.bs
    last = disk.size // bs - 1
    for k, x in (("block_size", bs), ("blocks", last + 1), ("partial_tail", disk.size % bs or None), ("session", v.session),
                 ("anchor_searched", v.searched)):
        put(f, "vol." + k, x)
    put(f, "vol.earlier_session", v.earlier)
    vrs_facts(f, v)
    anchor_facts(f, v, last)
    vds_facts(f, v)
    if "lvd" not in v.records:
        return f
    map_facts(f, v)
    end_anchor_facts(f, v, last)                               # after the partition's own facts
    lvid_facts(f, v)
    space_facts(f, v)
    if v.fsd:
        fsd_facts(f, v)
    if v.fsd and v.maps:
        kinds = [m["kind"] for m in v.maps]
        put(f, "vol.fsd_partition_kind", kinds[v.fsd["part"]])
    return f


def vrs_facts(f, v):
    """The volume recognition sequence from byte 32768 of the session, in steps of 2048 (or a 4096-byte block)."""
    base, disk = v.session * v.bs + 32768, v.disk
    known = (b"BEA01", b"NSR02", b"NSR03", b"TEA01", b"CD001", b"BOOT2", b"CDW02")
    slots = []
    for k in range(0, 4096):
        d = disk.read(base + 2048 * k, 7)
        if len(d) < 7:
            break
        slots.append((k, d[1:6] if d[1:6] in known else None, d[0], d[6]))
        if d[1:6] == b"TEA01" or (len(slots) > 3 and not any(s[1] for s in slots[-4:])):
            break
    found = [s for s in slots if s[1]]
    names = [s[1].decode() for s in found]
    put(f, "vrs.sequence", ",".join(names if len(names) < 40 else names[:20] + ["..."] + names[-10:]) or "none")
    if not found:
        return
    nsr = next((s for s in found if s[1].startswith(b"NSR")), None)
    put(f, "vrs.first_slot", found[0][0])
    if nsr:
        put(f, "vrs.nsr", nsr[1].decode())
        put(f, "vrs.nsr_slot", nsr[0])
        put(f, "vrs.nsr_offset", base + 2048 * nsr[0])
        put(f, "vrs.nsr_past_limit", base + 2048 * nsr[0] >= 0x800000)
        put(f, "vrs.cd001_types", ",".join(str(s[2]) for s in found if s[1] == b"CD001" and s[0] < nsr[0]) or None)
        step = {b - a for a, b in zip([s[0] for s in found], [s[0] for s in found][1:])}
        put(f, "vrs.step", 2048 * step.pop() if len(step) == 1 else None)
        between = [s for s in slots if found[0][0] < s[0] < nsr[0] and not s[1]]
        put(f, "vrs.gap_before_nsr", bool(between) and not (v.bs == 4096 and all(s[0] % 2 for s in between)))
    put(f, "vrs.bea", "BEA01" in names)
    put(f, "vrs.tea", "TEA01" in names)
    put(f, "vrs.other_version", any(s[3] != 1 for s in found))
    put(f, "vrs.nonzero_structure_type", any(s[2] for s in found if s[1] != b"CD001"))


def end_anchor_facts(f, v, last):
    start, length = f.get("udf:pd.start"), f.get("udf:pd.length")
    if start is None or length is None or last - (start + length) > 1 << 16:
        return
    ends = [b for b in range(max(start + length, 257), last + 1) if v.anchor_at(v.bs, b)]
    if ends and ends[-1] not in (last, last - 256):
        put(f, "vol.blocks_after_end_anchor", last - ends[-1])


def anchor_facts(f, v, last):
    pl = v.places
    for k, name in (("256", "at256"), ("last", "at_last"), ("last-256", "at_last_256"), ("512", "at512")):
        put(f, "anchor." + name, k in pl)
    blocks = sorted(set(pl.values()))
    put(f, "anchor.count", len(blocks))
    known = {pl[k] for k in ("256", "last", "last-256", "512") if k in pl}
    put(f, "anchor.at_candidate", ",".join(k for k, b in pl.items() if k.startswith("l") and k not in ("last", "last-256") and b not in known) or None)
    put(f, "anchor.used", v.used_anchor if getattr(v, "used_anchor", None) else None)
    ds = [v.anchors[b] for b in v.anchors]
    if not ds:
        return
    d = ds[0]
    (ml, mb), (rl, rb) = get(d, "avdp", "main"), get(d, "avdp", "reserve")
    put(f, "anchor.main_length", ml)
    put(f, "anchor.main_blocks", ml // v.bs)
    put(f, "anchor.main_location", mb)
    put(f, "anchor.reserve_length", rl)
    put(f, "anchor.reserve_location", rb)
    put(f, "anchor.same_extent", (ml, mb) == (rl, rb))
    put(f, "anchor.unaligned_length", ml % v.bs != 0)
    put(f, "anchor.differ", len({x[16:32] for x in ds}) > 1)
    put(f, "anchor.reserved_nonzero", any(any(x[32:512]) for x in ds))
    # blocks after the volume's last anchor on the device (a longer device than the volume)
    put(f, "vol.blocks_after_last_anchor", last - max(blocks))


def seq_text(s):
    names = [r["name"] for r in s["seq"]]
    return ",".join(names if len(names) < 40 else names[:20] + ["..."] + names[-10:]) or "none"


def vds_facts(f, v):
    for which, s in v.sequences.items():
        put(f, f"vds.{which}_order", seq_text(s))
        put(f, f"vds.{which}_end", s["end"])
        put(f, f"vds.{which}_pointers", s["pointers"])
        put(f, f"vds.{which}_after_td", s["after"] or None)
    put(f, "vds.used", v.used)
    if not v.used:
        return
    seq = v.sequences[v.used]["seq"]
    both = [v.sequences[w]["seq"] for w in ("main", "reserve")]
    body = lambda r: r["data"][16:512]  # noqa: E731
    put(f, "vds.copies_equal", len(both[0]) == len(both[1]) and all(a["name"] == b["name"] and body(a) == body(b) for a, b in zip(*both)))
    put(f, "vds.copies_differ", bool(both[0] and both[1]) and "udf:vds.copies_equal" not in f)
    for w, n in (("reserve", 1), ("main", 0)):
        for name in ("pvd", "lvd", "pd"):
            a = next((r for r in both[n] if r["name"] == name), None)
            b = next((r for r in both[1 - n] if r["name"] == name), None)
            if n == 1 and a and b and body(a) != body(b):
                put(f, "vds.copies_differ_" + name, True)
                if name == "pvd":
                    put(f, "vds.reserve_volume_ident", dstring(get(a["data"], "pvd", "volume_ident"))[0])
    for name in ("pvd", "lvd", "pd", "usd", "iuvd"):
        rs = [r for r in seq if r["name"] == name]
        put(f, f"vds.{name}s", len(rs))
        nums = [get(r["data"], name, "vdsn") for r in rs]
        if len(rs) > 1:
            put(f, f"vds.{name}_same_sequence_number", len(set(nums)) < len(nums))
            put(f, f"vds.{name}_other_sequence_number", len(set(nums)) > 1)
    p = v.records["pvd"]["data"]
    g = lambda k: get(p, "pvd", k)  # noqa: E731
    for k in ("vdsn", "number", "vol_seq", "max_vol_seq", "interchange", "max_interchange", "charset_list", "max_charset_list", "predecessor", "flags"):
        put(f, "pvd." + k, g(k))
    dstring_facts(f, "pvd.volume_ident", g("volume_ident"))
    dstring_facts(f, "pvd.volume_set_ident", g("volume_set_ident"))
    text = dstring(g("volume_set_ident"))[0] or ""
    put(f, "pvd.set_ident_hex16", re.match(r"[0-9a-f]{16}", text) is not None)
    put(f, "pvd.set_ident_hex8", re.match(r"[0-9a-f]{8}(?![0-9a-f]{8})", text) is not None)
    charset_facts(f, "pvd.charsets_cs0", [g("charset"), g("explanatory_charset")])
    ident_facts(f, "pvd.app_ident", g("app_ident"))
    ident_facts(f, "pvd.impl_ident", g("impl_ident"))
    stamp_facts(f, "pvd.recorded", g("recorded"))
    pnums = [get(r["data"], "pvd", "number") for r in seq if r["name"] == "pvd"]
    put(f, "pvd.other_number", len(set(pnums)) > 1)
    if "iuvd" in v.records:
        d = v.records["iuvd"]["data"]
        ident_facts(f, "iuvd.ident", get(d, "iuvd", "ident"))
        ident_facts(f, "iuvd.impl_ident", get(d, "iuvd", "impl_ident"))
        put(f, "iuvd.revision", int.from_bytes(get(d, "iuvd", "ident")[24:26], "little"))
        dstring_facts(f, "iuvd.logical_volume_ident", get(d, "iuvd", "logical_volume_ident"))
        charset_facts(f, "iuvd.charset_cs0", [get(d, "iuvd", "charset")])
    if "usd" in v.records:
        put(f, "usd.ads", get(v.records["usd"]["data"], "usd", "ads"))
    if v.pds:
        nums = sorted(v.pds)
        put(f, "pd.numbers", ",".join(map(str, nums)))
        put(f, "pd.count", len(nums))
    if "lvd" not in v.records:
        return
    d = v.records["lvd"]["data"]
    g = lambda k: get(d, "lvd", k)  # noqa: E731
    for k in ("block_size", "vdsn", "map_table_length", "maps"):
        put(f, "lvd." + k, g(k))
    put(f, "lvd.block_size_matches", g("block_size") == v.bs)
    dstring_facts(f, "lvd.logical_volume_ident", g("logical_volume_ident"))
    ident, suffix = ident_facts(f, "lvd.domain", g("domain"))
    put(f, "lvd.revision", int.from_bytes(suffix[:2], "little"))
    put(f, "lvd.domain_protect", suffix[2])
    put(f, "lvd.domain_other", ident != "*OSTA UDF Compliant")
    ident_facts(f, "lvd.impl_ident", g("impl_ident"))
    put(f, "lvd.impl_use_nonzero", any(g("impl_use")))
    charset_facts(f, "lvd.charset_cs0", [g("charset")])
    put(f, "lvd.integrity_length", g("integrity")[0])
    put(f, "lvd.integrity_blocks", g("integrity")[0] // v.bs)
    put(f, "lvd.fsd_length", g("fsd")[0])
    put(f, "lvd.fsd_block", g("fsd")[1])
    put(f, "lvd.fsd_partition", g("fsd")[2])
    put(f, "lvd.tag_version", get(d, "lvd", "tag.version"))
    put(f, "lvd.tag_serial", get(d, "lvd", "tag.serial"))
    natural = 440 + g("map_table_length") - 16
    n = get(d, "lvd", "tag.crc_length")
    put(f, "lvd.crc_length_other", n not in (natural, 496))


def stamp_facts(f, prefix, raw):
    s = stamp(raw)
    put(f, prefix + "_zero", not any(raw))
    if any(raw):
        put(f, prefix, "%04d-%02d-%02d" % (s["year"], s["month"], s["day"]))
        put(f, prefix + "_type", s["type"])
        put(f, prefix + "_tz", s["tz"])


def base_map(v):
    """The physical partition the file set lies on, below a virtual or metadata one."""
    if not v.maps:
        return None
    ref = get(v.records["lvd"]["data"], "lvd", "fsd")[2]
    m = v.maps[ref] if ref < len(v.maps) else v.maps[0]
    return v.maps[m["base"]] if m["kind"] in ("virtual", "metadata") and m.get("base") is not None else m


def map_facts(f, v):
    f_order = [m["kind"] for m in v.maps]
    put(f, "map.order", ",".join(f_order) or "none")
    for k in ("type1", "virtual", "sparable", "metadata", "unknown"):
        put(f, "map." + k, f_order.count(k) or None)
    put(f, "map.table_padding", get(v.records["lvd"]["data"], "lvd", "map_table_length") - v.map_bytes or None)
    put(f, "map.other_volume", any(m.get("vol_seq", 1) != 1 for m in v.maps))
    nums = [m["number"] for m in v.maps if m["number"] is not None]
    put(f, "map.shared_number", len(set(nums)) < len(nums))
    put(f, "map.numbers", ",".join(map(str, nums)))
    put(f, "map.no_descriptor", any(m["kind"] != "unknown" and m["pd"] is None for m in v.maps))
    put(f, "pd.without_map", bool(set(v.pds) - set(nums)))
    for m in v.maps:
        if m["kind"] in ("virtual", "sparable", "metadata"):
            put(f, f"map.{m['kind']}_suffix", m["suffix"])
            put(f, f"map.{m['kind']}_flags", m["flags"])
    base = base_map(v)
    if base and base["pd"]:
        pd_facts(f, v, base)
    for m in v.maps:
        if m["kind"] == "sparable":
            sparing_facts(f, v, m)
        elif m["kind"] == "virtual" and m.get("vat"):
            vat_facts(f, v, m)
        elif m["kind"] == "metadata":
            meta_facts(f, v, m)


def pd_facts(f, v, m):
    d = m["pd"]
    g = lambda k: get(d, "pd", k)  # noqa: E731
    for k in ("flags", "number", "access", "start", "length", "vdsn"):
        put(f, "pd." + k, g(k))
    put(f, "pd.contents", regid(g("contents"))[1])
    ident_facts(f, "pd.impl_ident", g("impl_ident"))
    put(f, "pd.impl_use_nonzero", any(g("impl_use")))
    put(f, "pd.reaches_device_end", g("start") + g("length") == v.disk.size // v.bs)
    put(f, "pd.past_device_end", g("start") + g("length") > v.disk.size // v.bs)
    s = v.sequences[v.used]
    put(f, "pd.overlaps_sequence", g("start") < s["start"] + s["length"] // v.bs and s["start"] < g("start") + g("length"))
    copies = [next((get(r["data"], "pd", "start") for r in v.sequences[w]["seq"] if r["name"] == "pd"), None) for w in ("main", "reserve")]
    put(f, "pd.copies_start_differ", None not in copies and copies[0] != copies[1])
    for k in ("unalloc_table", "unalloc_bitmap", "integrity_table", "freed_table", "freed_bitmap"):
        put(f, "phd." + k, g(k)[0] & 0x3FFFFFFF or None)
        put(f, f"phd.{k}_extent_type", g(k)[0] >> 30 if g(k)[0] else None)
    put(f, "phd.reserved_nonzero", any(g("header_reserved")))
    put(f, "phd.none", not any(any(d[LAYOUT["pd"][k][0]:LAYOUT["pd"][k][0] + 8]) for k in ("unalloc_table", "unalloc_bitmap", "freed_table", "freed_bitmap")))


def sparing_facts(f, v, m):
    for k in ("packet", "tables", "table_size"):
        put(f, "sparing." + k, m[k])
    put(f, "sparing.packet_power_of_2", m["packet"] > 0 and m["packet"] & (m["packet"] - 1) == 0)
    if m.get("blocks") is not None:
        put(f, "sparing.packet_past_partition", m["packet"] > m["blocks"])
        put(f, "sparing.partition_unaligned", bool(m["packet"]) and m["blocks"] % m["packet"] != 0)
    good = [t for t in m["spare"] if t["valid"]]
    put(f, "sparing.valid_tables", len(good))
    put(f, "sparing.tag_zero", any(t.get("tag_zero") for t in m["spare"]))
    seen = [t for t in m["spare"] if t.get("ident") and t["ident"][1].startswith("*UDF Sparing Table")]
    if m["locations"]:
        put(f, "sparing.shared_location", len(set(m["locations"])) < len(m["locations"]))
        if m.get("start") is not None:
            put(f, "sparing.table_in_partition", any(m["start"] <= x < m["start"] + m["blocks"] for x in m["locations"]))
    if not seen:
        return
    t = (good or seen)[0]
    es = t["entries"]
    put(f, "sparing.entries", t["n"])
    put(f, "sparing.sequence", t["sequence"])
    put(f, "sparing.ident_suffix", int.from_bytes(t["ident"][2][:2], "little"))
    live = [e for e in es if e[0] < 0xFFFFFFF0]
    put(f, "sparing.remapped", len(live))
    put(f, "sparing.unused", sum(e[0] == NONE32 for e in es))
    put(f, "sparing.defective", sum(e[0] == 0xFFFFFFF0 for e in es) or None)
    first_stop = next((k for k, e in enumerate(es) if e[0] >= 0xFFFFFFF0), len(es))
    put(f, "sparing.entry_after_stop", any(e[0] < 0xFFFFFFF0 for e in es[first_stop:]))
    put(f, "sparing.ascending", len(live) > 1 and live == sorted(live))
    put(f, "sparing.spare_unaligned", bool(m["packet"]) and any(e[1] % m["packet"] for e in es))
    put(f, "sparing.tables_differ", len({tuple(x["entries"]) for x in seen}) > 1)
    put(f, "sparing.sequences_differ", len({x["sequence"] for x in seen}) > 1)
    put(f, "sparing.table_blocks", (56 + 8 * t["n"] + v.bs - 1) // v.bs)
    put(f, "sparing.size_other", m["table_size"] != 56 + 8 * t["n"])
    if m.get("start") is not None:
        put(f, "sparing.mapped_outside_partition", any(not m["start"] <= e[1] < m["start"] + m["blocks"] for e in live))


def vat_facts(f, v, m):
    vat = m["vat"]
    e, data = vat["entry"], vat["data"]
    put(f, "vat.form", vat["form"])
    put(f, "vat.blocks_before_last", vat["back"])
    put(f, "vat.other_entry_last", vat["other_last"])
    put(f, "vat.file_type", get(e["data"], e["name"], "icb.file_type"))
    put(f, "vat.tag", e["name"])
    put(f, "vat.links", get(e["data"], e["name"], "links"))
    put(f, "vat.allocation", AD_FORMS[e["form"]])
    put(f, "vat.size", len(data))
    put(f, "vat.blocks", None if e["form"] == 3 else (len(data) + v.bs - 1) // v.bs)
    put(f, "vat.extents", len(e["extents"]) or None)
    put(f, "vat.extents_apart", any(b2 != b1 + (n1 + v.bs - 1) // v.bs for (_, n1, b1, _), (_, _, b2, _) in zip(e["extents"], e["extents"][1:])))
    put(f, "vat.ea_length", len(e["ea"]))
    ea = ea_facts(e)
    for k in ea:
        if k.startswith("udf:ea.impl."):
            f["udf:vat.ea." + k[len("udf:ea.impl."):]] = True
    at = e["ea"].find(b"*UDF VAT LVExtension") - 17           # its attribute: the header, then the use from byte 48 on
    if vat["form"] == "1.50" and at >= 0 and len(e["ea"]) >= at + 194:
        put(f, "vat.ext_use_length", int.from_bytes(e["ea"][at + 12:at + 16], "little"))
        put(f, "vat.ext_volume_ident_differs", e["ea"][at + 66:at + 194] != get(v.records["lvd"]["data"], "lvd", "logical_volume_ident"))
    ents = vat["entries"]
    put(f, "vat.entries", len(ents))
    put(f, "vat.unused_entries", sum(x == NONE32 for x in ents) or None)
    put(f, "vat.scattered", any(b != a + 1 for a, b in zip(ents, ents[1:])))
    limit = m.get("blocks") or 0
    put(f, "vat.entries_past_partition", any(x != NONE32 and x >= limit for x in ents))
    if vat["form"] == "2.00":
        for k in ("header_length", "impl_length", "previous", "files", "dirs", "min_read", "min_write", "max_write"):
            off, kind = LAYOUT["vat20"][k]
            put(f, "vat." + k, get(data, "vat20", k) if off + size_of(kind) <= len(data) else None)     # a table shorter than its header
        if len(data) >= 132:
            dstring_facts(f, "vat.logical_volume_ident", get(data, "vat20", "logical_volume_ident"))
        if v.lvid and len(data) >= 152:
            iu = lvid_use(v)
            if iu:
                put(f, "vat.counts_match_lvid", all(get(data, "vat20", k) == get(iu, "lvidiu", k) for k in ("files", "dirs", "min_read", "min_write", "max_write")))
                put(f, "vat.counts_differ_lvid", "udf:vat.counts_match_lvid" not in f)
    elif len(data) >= 36:
        t = data[-36:]
        ident_facts(f, "vat.trailer_ident", get(t, "vat15", "ident"))
        put(f, "vat.previous", get(t, "vat15", "previous"))
    put(f, "vat.chained", f.get("udf:vat.previous", NONE32) != NONE32)
    if vat["form"] == "2.00":
        put(f, "vat.data_at_header", data[vat["start"]:vat["start"] + 4].hex() or None)


def meta_facts(f, v, m):
    raw = m["raw"]
    for k in ("alloc_unit", "align_unit"):
        put(f, "meta." + k, get(raw, "map2", k))
    fl = get(raw, "map2", "flags")
    put(f, "meta.flags", fl)
    put(f, "meta.duplicate", bool(fl & 1))
    if m.get("base") is None:
        return
    put(f, "meta.over", v.maps[m["base"]]["kind"])
    for w in ("file", "mirror", "bitmap"):
        put(f, f"meta.{w}_location", m.get(w + "_location"))
        put(f, f"meta.{w}_absent", m.get(w + "_location") == NONE32)
        e = m.get(w)
        put(f, f"meta.{w}_readable", e is not None)
        if e:
            put(f, f"meta.{w}_tag", e["name"])
            put(f, f"meta.{w}_type", get(e["data"], e["name"], "icb.file_type"))
            put(f, f"meta.{w}_extents", len(e["extents"]))
            put(f, f"meta.{w}_unrecorded", any(x[0] for x in e["extents"]))
            put(f, f"meta.{w}_size", e["size"])
            if w == "file":
                put(f, "meta.file_unallocated", any(x[0] == 2 for x in e["extents"]))
                put(f, "meta.file_aeds", len(e["aeds"]) or None)
    if m.get("file") and m.get("mirror"):
        put(f, "meta.mirror_shares_extents", m["file"]["extents"] == m["mirror"]["extents"])
        half = (m.get("blocks") or v.maps[m["base"]].get("blocks") or 0) // 2
        put(f, "meta.mirror_in_second_half", m["mirror_location"] > half)


def lvid_use(v):
    """The implementation use of the prevailing LVID when it holds the 46 bytes of UDF's, else None."""
    d = v.lvid["data"]
    at, n = 80 + 8 * get(d, "lvid", "partitions"), get(d, "lvid", "impl_length")
    return d[at:at + n] if n >= 46 else None


def lvid_facts(f, v):
    put(f, "lvid.descriptors", len(v.lvids) if hasattr(v, "lvids") else None)
    put(f, "lvid.sequence_end", getattr(v, "lvid_end", None))
    put(f, "lvid.invalid", "+".join(v.lvid_bad["problems"]) if getattr(v, "lvid_bad", None) else None)
    if not v.lvid:
        put(f, "lvid.missing", True)
        return
    d = v.lvid["data"]
    g = lambda k: get(d, "lvid", k)  # noqa: E731
    put(f, "lvid.type", g("type"))
    put(f, "lvid.open", g("type") == 0)
    put(f, "lvid.closed", g("type") == 1)
    put(f, "lvid.chained", any(get(r["data"], "lvid", "next")[0] for r in v.lvids))
    put(f, "lvid.consecutive", any(b["block"] == a["block"] + 1 for a, b in zip(v.lvids, v.lvids[1:])))
    put(f, "lvid.after_td", v.lvid_behind or None)
    put(f, "lvid.link_not_followed", v.lvid_unlinked)
    put(f, "lvid.unique_id", g("unique_id"))
    put(f, "lvid.unique_id_low", g("unique_id") & NONE32)
    put(f, "lvid.header_reserved_nonzero", any(g("header_reserved")))
    put(f, "lvid.partitions", g("partitions"))
    put(f, "lvid.impl_length", g("impl_length"))
    stamp_facts(f, "lvid.recorded", g("recorded"))
    n = g("partitions")
    table = struct.unpack_from(f"<{2 * n}I", d, 80) if 80 + 8 * n <= len(d) else ()
    put(f, "lvid.free", ",".join(map(str, table[:n])) or None)
    put(f, "lvid.sizes", ",".join(map(str, table[n:])) or None)
    put(f, "lvid.partitions_match_maps", n == len(v.maps))
    base = base_map(v)
    if table and base in v.maps:
        i = v.maps.index(base)
        if i < n:
            put(f, "lvid.base_free", table[i])
            put(f, "lvid.free_unknown", table[i] == NONE32)
            put(f, "lvid.size_matches", table[n + i] == base.get("blocks"))
            put(f, "lvid.size_differs", table[n + i] != base.get("blocks"))
    iu = lvid_use(v)
    if iu:
        ident_facts(f, "lvid.impl_ident", get(iu, "lvidiu", "ident"))
        for k in ("files", "dirs", "min_read", "min_write", "max_write"):
            put(f, "lvid." + k, get(iu, "lvidiu", k))


def space_facts(f, v):
    """The free blocks of the physical partition from its bitmap or table."""
    base = base_map(v)
    if not base or not base["pd"]:
        return
    d, ref = base["pd"], v.maps.index(base)
    for kind in ("unalloc", "freed"):
        ln, blk = get(d, "pd", kind + "_bitmap")
        if ln & 0x3FFFFFFF:
            try:
                bitmap_facts(f, v, kind, ln & 0x3FFFFFFF, blk, ref, base)
            except (Unreadable, ValueError) as e:
                v.errors.append(f"{kind} bitmap: {e}")
        ln, blk = get(d, "pd", kind + "_table")
        if ln & 0x3FFFFFFF:
            try:
                table_facts(f, v, kind, blk, ref)
            except (Unreadable, ValueError) as e:
                v.errors.append(f"{kind} table: {e}")
    free = f.get("udf:space.unalloc_bitmap_free", f.get("udf:space.unalloc_table_free"))
    lv = f.get("udf:lvid.base_free")
    if free is not None and lv is not None:
        put(f, "space.lvid_matches", free == lv)
        put(f, "space.lvid_differs", free != lv)
        put(f, "space.lvid_zero_with_free", lv == 0 and free > 0)
        put(f, "space.lvid_one_less", lv == free - 1)


def bitmap_facts(f, v, kind, length, blk, ref, base):
    p = "space." + kind + "_bitmap_"
    pb = v.physical(blk, ref)
    d = v.block(pb)
    bits, nbytes = get(d, "sbd", "bits"), get(d, "sbd", "bytes")
    if get(d, "sbd", "tag.ident") != 0x108:
        raise ValueError(f"tag {get(d, 'sbd', 'tag.ident')}")
    data = v.disk.read(pb * v.bs + 24, nbytes)
    whole, rest = bits // 8, bits % 8
    free = popcount(data[:whole]) + (bin(data[whole] & ((1 << rest) - 1)).count("1") if rest and whole < len(data) else 0)
    put(f, p + "bits", bits)
    put(f, p + "bytes", nbytes)
    put(f, p + "free", free)
    put(f, p + "bits_match_partition", bits == base["blocks"])
    put(f, p + "blocks", (24 + nbytes + v.bs - 1) // v.bs)
    put(f, p + "fills_block", 24 + nbytes == v.bs)
    put(f, p + "one_byte_over", 24 + nbytes == v.bs + 1)
    put(f, p + "bits_not_byte", rest != 0)
    put(f, p + "padding_set", rest != 0 and whole < len(data) and data[whole] >> rest != 0)
    put(f, p + "extent_short", length < 24 + nbytes)
    runs, prev, seen = 0, 0, 0
    for b in data[:min(len(data), 1 << 16)]:
        for k in range(8):
            if seen >= bits:
                break
            bit = b >> k & 1
            runs += bit and not prev
            prev = bit
            seen += 1
    put(f, p + "free_runs", runs)
    n = get(d, "sbd", "tag.crc_length")
    put(f, p + "crc_length", n)
    put(f, p + "crc", get(d, "sbd", "tag.crc"))
    put(f, p + "tag_problems", "+".join(tag_problems(d, blk)) or None)


def table_facts(f, v, kind, blk, ref):
    p = "space." + kind + "_table_"
    d, name, bad = v.tagged(v.physical(blk, ref), blk)
    put(f, p + "tag", name or "none")
    put(f, p + "tag_problems", "+".join(bad) or None)
    if name not in ("use", "fe", "efe"):
        return
    at, n = {"use": (40, 36), "fe": (176, 172), "efe": (216, 212)}[name]
    e = {"data": d, "part": ref, "form": get(d, "use", "icb.flags") & 7, "ads_at": at, "ad_length": int.from_bytes(d[n:n + 4], "little"), "refused": None}
    v.extents(e)
    put(f, p + "strategy", get(d, "use", "icb.strategy"))
    put(f, p + "allocation", AD_FORMS.get(e["form"], str(e["form"])))
    put(f, p + "extents", len(e["extents"]))
    put(f, p + "free", sum((x[1] + v.bs - 1) // v.bs for x in e["extents"]))
    put(f, p + "types", ",".join(map(str, sorted({x[0] for x in e["raw_ads"]}))) or None)
    put(f, p + "empty_extent", any(not x[1] for x in e["raw_ads"]))
    put(f, p + "continued", bool(e["aeds"]))
    put(f, p + "aed_previous", any(a["previous"] for a in e["aeds"]))
    put(f, p + "descending", len(e["extents"]) > 1 and all(a[2] > b[2] for a, b in zip(e["extents"], e["extents"][1:])))


def fsd_facts(f, v):
    d = v.fsd["data"]
    g = lambda k: get(d, "fsd", k)  # noqa: E731
    for k in ("interchange", "max_interchange", "charset_list", "max_charset_list", "number", "descriptor_number"):
        put(f, "fsd." + k, g(k))
    put(f, "fsd.partition", v.fsd["part"])
    put(f, "fsd.block", v.fsd["block"])
    for k in ("logical_volume_ident", "file_set_ident", "copyright", "abstract"):
        dstring_facts(f, "fsd." + k, g(k))
    charset_facts(f, "fsd.charsets_cs0", [g("volume_charset"), g("charset")])
    ident, suffix = ident_facts(f, "fsd.domain", g("domain"))
    put(f, "fsd.revision", int.from_bytes(suffix[:2], "little"))
    put(f, "fsd.domain_protect", suffix[2])
    put(f, "fsd.domain_other", ident != "*OSTA UDF Compliant")
    put(f, "fsd.root_block", g("root")[1])
    put(f, "fsd.root_partition", g("root")[2])
    put(f, "fsd.after_root", v.fsd["part"] == g("root")[2] and v.fsd["block"] > g("root")[1])
    put(f, "fsd.next_length", g("next")[0])
    if g("next")[0]:
        with contextlib.suppress(Unreadable):
            nd, name, bad = v.tagged(v.physical(*g("next")[1:3]), g("next")[1])
            if name == "fsd" and not bad:
                put(f, "fsd.next_number_same", get(nd, "fsd", "number") == g("number"))
                put(f, "fsd.next_number_other", get(nd, "fsd", "number") != g("number"))
    put(f, "fsd.streams_length", g("streams")[0])
    put(f, "fsd.streams_zero", not any(d[464:480]))
    stamp_facts(f, "fsd.recorded", g("recorded"))
    ln = get(v.records["lvd"]["data"], "lvd", "fsd")[0]
    if ln > v.bs:
        try:
            nd, name, bad = v.tagged(v.physical(v.fsd["block"] + 1, v.fsd["part"]), v.fsd["block"] + 1)
            put(f, "fsd.followed_by", name if not bad else "invalid")
        except Unreadable:
            pass


# ---- objects ----------------------------------------------------------------------------------------------------------------------

def ea_facts(e):
    """The extended attribute space of a file entry (misc.c udf_get_extendedattr walks it by region)."""
    o, ea = {}, e["ea"]
    put(o, "ea.length", len(ea))
    icb = get(e["data"], e["name"], "ea_icb")
    put(o, "ea.icb", icb[0] or None)
    if not ea:
        return o
    put(o, "ea.unaligned", len(ea) % 4 != 0)
    if len(ea) < 24 or get(ea, "eahd", "tag.ident") != 0x106:
        put(o, "ea.no_header", True)
        return o
    imp, app = get(ea, "eahd", "impl_location"), get(ea, "eahd", "app_location")
    put(o, "ea.header", True)
    put(o, "ea.header_problems", "+".join(tag_problems(ea, e["block"])) or None)
    put(o, "ea.header_version", get(ea, "eahd", "tag.version"))
    put(o, "ea.impl_location", imp)
    put(o, "ea.app_location", app)
    put(o, "ea.impl_absent", imp == NONE32)
    put(o, "ea.app_absent", app == NONE32)
    put(o, "ea.impl_at_end", imp == len(ea))
    put(o, "ea.app_at_end", app == len(ea))
    at, types = 24, []
    while at + 12 <= len(ea):
        kind, sub, ln = struct.unpack_from("<IB3xI", ea, at)
        behind = min((x for x in (imp, app) if at < x <= len(ea) - 12), default=None)
        if not kind and behind and not any(ea[at:behind]):      # zeros before the next area (ECMA-167 4/14.10.1)
            at = behind
            continue
        if ln == 0 or at + ln > len(ea):
            put(o, "ea.broken_length", True)
            break
        a = ea[at:at + ln]
        types.append(kind)
        region = "app" if app <= at else "impl" if imp <= at else "ecma"
        put(o, "ea.region." + region, True)
        put(o, f"ea.type.{kind}", True)
        put(o, "ea.other_subtype", sub != 1 or o.get("udf:ea.other_subtype", False))
        put(o, "ea.reserved_nonzero", any(a[5:8]) or o.get("udf:ea.reserved_nonzero", False))
        put(o, "ea.header_only_attribute", ln == 12 or o.get("udf:ea.header_only_attribute", False))
        put(o, "ea.unknown_ecma_type", (kind < 2048 and kind not in (1, 3, 5, 6, 12)) or o.get("udf:ea.unknown_ecma_type", False))
        put(o, "ea.unknown_high_type", kind in range(2049, 65536) or kind > 65536 or o.get("udf:ea.unknown_high_type", False))
        if kind == 1 and ln >= 17:
            put(o, "ea.charset_escape_length", int.from_bytes(a[12:16], "little"))
            put(o, "ea.charset_type", a[16])
        elif kind in (5, 6) and ln >= 20:
            n, bits = struct.unpack_from("<II", a, 12)
            put(o, "ea.file_times" if kind == 5 else "ea.info_times", bits)
            put(o, ("ea.file_times" if kind == 5 else "ea.info_times") + "_length", n)
        elif kind == 12 and ln >= 24:
            iul, major, minor = struct.unpack_from("<III", a, 12)
            put(o, "ea.device_major", major)
            put(o, "ea.device_minor", minor)
            put(o, "ea.device_impl_length", iul)
        elif kind in (2048, 65536) and ln >= 48:
            iul = int.from_bytes(a[12:16], "little")
            _, ident, suffix = regid(a[16:48])
            w = "impl" if kind == 2048 else "app"
            put(o, f"ea.{w}.{slug(ident)}", True)
            put(o, f"ea.{w}_use_length", iul)
            put(o, f"ea.{w}_os_class", suffix[2])
            put(o, f"ea.{w}_os_id", suffix[3])
            put(o, f"ea.{w}_vendor", bool(ident) and not ident.startswith("*UDF"))
            if ident.startswith("*UDF") and ln >= 50:
                ok = int.from_bytes(a[48:50], "little") == sum(a[:48]) & 0xFFFF
                put(o, f"ea.{w}_checksum_ok", ok)
                put(o, f"ea.{w}_checksum_bad", not ok)
        at += ln
    put(o, "ea.attributes", len(types))
    put(o, "ea.types", ",".join(map(str, types)) or None)
    put(o, "ea.trailing_bytes", len(ea) - at or None)
    return o


def ad_facts(v, e):
    o, bs = {}, v.bs
    put(o, "ad.form", AD_FORMS.get(e["form"], str(e["form"])))
    put(o, "ad.length", e["ad_length"])
    room = bs - e["ads_at"] - e["ad_length"]
    put(o, "ad.room_left", room)
    put(o, "ad.fills_entry", room < {0: 8, 1: 16, 2: 20}.get(e["form"], 1))
    if e["form"] == 3:
        return o
    x = e["extents"]
    put(o, "ad.extents", len(x))
    types = [t for t, *_ in x]
    put(o, "ad.sequence", ",".join(map(str, types[:64])) or None)
    for t, k in ((0, "recorded"), (1, "unrecorded"), (2, "holes")):
        put(o, "ad." + k, types.count(t) or None)
    put(o, "ad.ends_with_zero_length", e["ads_end"] == "zero")
    put(o, "ad.aeds", len(e["aeds"]) or None)
    put(o, "ad.aed_empty", any(a["ad_length"] == 0 for a in e["aeds"]))
    put(o, "ad.aed_previous", any(a["previous"] for a in e["aeds"]))
    put(o, "ad.aed_version", max((a["version"] for a in e["aeds"]), default=None))
    put(o, "ad.aed_crc_header_only", any(a["ad_length"] and a["crc_length"] == 8 and not a["problems"] for a in e["aeds"]))
    if e["form"] == 1 and e["aeds"] and x:
        kinds = [v.maps[p]["kind"] if p < len(v.maps) else "none" for p in (e["aeds"][0]["part"], x[0][3])]
        put(o, "ad.aed_partition_kind", kinds[0] if kinds[0] != kinds[1] else None)
    put(o, "ad.aed_problems", ";".join("+".join(a["problems"] or ["ident"]) for a in e["aeds"] if a["problems"] or a["ident"] != 258) or None)
    total = sum(n for _, n, *_ in x)
    put(o, "ad.bytes", total)
    size = e["size"]
    put(o, "ad.less_than_size", total < size)
    put(o, "ad.more_than_size", total > size)
    put(o, "ad.excess_blocks", (total - size) // bs if total > size else None)
    put(o, "ad.missing_blocks", max(0, (size + bs - 1) // bs - (total + bs - 1) // bs) or None)
    put(o, "ad.maximum_length", any(n in ((1 << 30) - bs, 0x3FFFFFFF) for _, n, *_ in x))
    put(o, "ad.last_partial", bool(x) and size % bs != 0 and x[-1][1] % bs != 0)
    put(o, "ad.last_type", x[-1][0] if x else None)
    put(o, "ad.one_block_multiple", len(x) == 1 and x[0][1] % bs == 0)
    put(o, "ad.block_zero", any(t != 2 and not b for t, _, b, _ in x))
    put(o, "ad.hole_with_location", any(t == 2 and b for t, _, b, _ in x))
    rec = [(b, (n + bs - 1) // bs, p) for t, n, b, p in x if t != 2]
    put(o, "ad.out_of_order", any(b2 < b1 for (b1, _, p1), (b2, _, p2) in zip(rec, rec[1:]) if p1 == p2))
    srt = sorted((p, b, n) for b, n, p in rec)
    put(o, "ad.overlapping", any(p1 == p2 and b2 < b1 + n1 for (p1, b1, n1), (p2, b2, _) in zip(srt, srt[1:])))
    parts = {p for *_, p in x}
    if e["form"] == 1 and x:
        put(o, "ad.partition", min(parts))
        put(o, "ad.other_partition", any(p != e["part"] for p in parts))
        put(o, "ad.partition_kind", v.maps[min(parts)]["kind"] if min(parts) < len(v.maps) else "none")
        put(o, "ad.erased_flag", any(len(u) == 6 and u[0] & 1 for *_, u in e["raw_ads"]))
        put(o, "ad.impl_use_nonzero", any(any(u) for *_, u in e["raw_ads"]))
        put(o, "ad.unique_id_in_impl_use", any(any(u[2:6]) for *_, u in e["raw_ads"]))
    need = sum(k for (_, k, _), (t, *_2) in zip(rec, [y for y in x if y[0] != 2]) if t == 0)
    put(o, "ad.recorded_blocks", need)
    remapped = False
    for t, n, b, p in x:
        if t == 0 and p < len(v.maps) and v.maps[p]["kind"] == "sparable":
            try:
                remapped |= v.physical(b, p) != v.maps[p]["start"] + b
            except Unreadable:
                pass
    put(o, "ad.starts_in_remapped_packet", remapped)
    apart = False
    for t, n, b, p in x:
        if t == 0 and p < len(v.maps) and v.maps[p]["kind"] == "sparable":
            try:
                first = v.physical(b, p)
                apart |= any(v.physical(b + k, p) != first + k for k in range(1, (n + bs - 1) // bs))
            except Unreadable:
                pass
    put(o, "ad.crosses_remapped_packet", apart)
    base = base_map(v)
    if base and base.get("blocks") and e["part"] < len(v.maps) and v.maps[e["part"]]["kind"] in ("type1", "sparable"):
        put(o, "ad.past_partition", any(t != 2 and b + (n + bs - 1) // bs > base["blocks"] for t, n, b, p in x))
    return o


def map_runs(v, e):
    """[(logical block, physical block, blocks)] of the recorded data inside the file size, what FIBMAP reports."""
    runs, at, end = [], 0, (e["size"] + v.bs - 1) // v.bs
    if e["form"] == 3:
        return None
    for t, n, b, p in e["extents"]:
        k = (n + v.bs - 1) // v.bs
        if t == 0:
            plain = v.maps[p]["kind"] == "type1" if p < len(v.maps) else False
            for i in ([0] if plain else range(k)):
                if at + i >= end:
                    break
                m = min(k, end - at) if plain else 1
                pb = v.physical(b + i, p)
                if runs and runs[-1][0] + runs[-1][2] == at + i and runs[-1][1] + runs[-1][2] == pb:
                    runs[-1][2] += m
                else:
                    runs.append([at + i, pb, m])
        at += k
    return runs


def unread(v, e):
    """[[byte offset on the disk, bytes]] of the blocks of a file's extents that no read returns."""
    out, at, end = [], 0, -(-e["size"] // v.bs) * v.bs
    for t, n, b, p in e["extents"]:
        whole = -(-n // v.bs) * v.bs
        for k in range(0 if t else max(0, end - at), whole, v.bs) if t == 0 or b else ():
            o = v.physical(b + k // v.bs, p) * v.bs
            if out and sum(out[-1]) == o:
                out[-1][1] += v.bs
            else:
                out.append([o, v.bs])
        at += n
    return out


TIME_FIELDS = ("atime", "mtime", "ctime", "btime")


def entry_facts(v, e, special=None):
    """The facts of one file entry from its own bytes."""
    o, d, name = {}, e["data"], e["name"]
    put(o, "inode.number", e["physical"])
    put(o, "inode.special", special)
    put(o, "inode.block", e["icb"][0])
    put(o, "inode.partition", e["icb"][1])
    put(o, "inode.partition_kind", v.maps[e["icb"][1]]["kind"] if e["icb"][1] < len(v.maps) else None)
    put(o, "inode.tag", name or f"tag{get(d, 'td', 'tag.ident')}")
    put(o, "inode.tag_version", get(d, "td", "tag.version"))
    put(o, "inode.refused", e["refused"])
    put(o, "inode.tag_problems", "+".join(e["problems"]) or None)
    if name not in ("fe", "efe", "use", "ie", "te"):
        return o
    if "ads_at" not in e:                                      # refused at its tag: no reader gets to the fields behind it
        return o
    if name in ("fe", "efe"):
        behind = get(d, name, "ea_length") + get(d, name, "ad_length")
        put(o, "inode.crc_fixed_part_only", behind > 0 and get(d, "td", "tag.crc_length") == e["fixed"] - 16)
    put(o, "icb.file_type", get(d, "fe", "icb.file_type"))
    for k in ("strategy", "strategy_param", "max_entries", "prior"):
        put(o, "icb." + k, get(d, "fe", "icb." + k))
    put(o, "icb.parent_block", get(d, "fe", "icb.parent")[0])
    put(o, "icb.parent_set", any(get(d, "fe", "icb.parent")))
    fl = get(d, "fe", "icb.flags")
    for bit, n in ICB_FLAGS.items():
        put(o, "icb.flag." + n, bool(fl >> bit & 1))
    put(o, "icb.next", e["next"])
    put(o, "icb.indirections", e["steps"])
    put(o, "icb.ie_length", e.get("ie_length"))
    put(o, "icb.ie_file_type", e.get("ie_file_type"))
    if name in ("ie", "te"):
        return o
    if name == "use":
        o.update(ad_facts(v, e))
        return o
    g = lambda k: get(d, name, k)  # noqa: E731
    put(o, "inode.type", FILE_TYPES.get(g("icb.file_type"), "other"))
    for k in ("uid", "gid", "permissions", "links", "record_format", "record_display", "record_length", "size", "blocks", "checkpoint", "unique_id"):
        put(o, "inode." + k, g(k))
    perm = g("permissions")
    mode = perm & 7 | perm >> 2 & 0o70 | perm >> 4 & 0o700 | (0o4000 if fl & 0x40 else 0) | (0o2000 if fl & 0x80 else 0) | (0o1000 if fl & 0x100 else 0)
    put(o, "inode.mode", 0o777 if g("icb.file_type") == 12 else mode)
    put(o, "inode.permissions_reserved", bool(perm >> 15))
    put(o, "inode.delete_without_write", any(perm >> s & 0x18 and not perm >> s & 2 for s in (0, 5, 10)))
    put(o, "inode.write_without_delete", bool(perm & 0x842) and not perm & 0x6318)
    ident_facts(o, "inode.impl_ident", g("impl_ident"))
    put(o, "inode.impl_os_class", g("impl_ident")[24])
    put(o, "inode.max_inline", g("size") == v.bs - e["fixed"] - g("ea_length"))
    if name == "efe":
        put(o, "inode.object_size", g("object_size"))
        put(o, "inode.object_size_less", g("object_size") < g("size"))
        put(o, "inode.reserved_nonzero", g("reserved") != 0)
        put(o, "stream.directory", g("streams")[0] or None)
    o.update(ad_facts(v, e))
    if e["form"] != 3:
        need = o.get("udf:ad.recorded_blocks", 0)
        put(o, "inode.blocks_less", g("blocks") < need)
        put(o, "inode.blocks_more", g("blocks") > need)
    if v.lvid:
        put(o, "inode.unique_id_past_counter", g("unique_id") >= get(v.lvid["data"], "lvid", "unique_id") > 0)
    o.update(ea_facts(e))
    stamps = {}
    for t in TIME_FIELDS:
        if t in LAYOUT[name]:
            raw = g(t)
            stamps[t] = stamp(raw)
            put(o, "time." + t, stamp_ns(raw))
            put(o, "time.zero", not any(raw) or o.get("udf:time.zero", False))
    st = list(stamps.values())
    put(o, "time.types", ",".join(str(x) for x in sorted({s["type"] for s in st})))
    put(o, "time.tz_positive", any(s["type"] == 1 and s["tz"] > 0 for s in st))
    put(o, "time.tz_negative", any(s["type"] == 1 and -2047 < s["tz"] < 0 for s in st))
    put(o, "time.tz_unspecified", any(s["type"] == 1 and s["tz"] == -2047 for s in st))
    if stamps["mtime"]["type"] == 1:
        put(o, "time.mtime_offset", stamps["mtime"]["tz"])
        put(o, "time.mtime_offset_differs", stamps["mtime"]["tz"] != stamps["ctime"]["tz"])
    put(o, "time.tz_ignored", any(s["type"] != 1 and s["tz"] for s in st))
    put(o, "time.year_min", min(s["year"] for s in st))
    put(o, "time.year_max", max(s["year"] for s in st))
    put(o, "time.subsecond_99", any(s["centi"] == s["hundreds"] == s["micro"] == 99 for s in st))
    put(o, "time.subsecond_invalid", any(max(s["centi"], s["hundreds"], s["micro"]) >= 100 for s in st))
    put(o, "time.negative_field", any(max(s["hour"], s["minute"], s["second"]) >= 128 for s in st))
    put(o, "time.btime_distinct", "btime" in stamps and all(abs(o["udf:time.btime"] - o["udf:time." + t]) >= 60 * 10 ** 9 for t in ("atime", "mtime", "ctime")))
    return o


def symlink_facts(v, e):
    o = {}
    data = v.content(e, v.bs * 2)
    at, comps, text = 0, [], ""
    while at + 4 <= len(data):
        kind, n = data[at], data[at + 1]
        body = data[at + 4:at + 4 + n]
        comps.append((kind, n))
        at += 4 + (n if kind in (1, 5) else 0)                 # symlink.c udf_pc_to_char: no other type has a name to step over
        if kind == 5:
            put(o, "symlink.id16", body[:1] == b"\x10" or o.get("udf:symlink.id16", False))
            put(o, "symlink.bad_id", (n > 0 and body[0] not in (8, 16)) or o.get("udf:symlink.bad_id", False))
            shown, tags = file_name(body)
            put(o, "symlink.translated", "crc" in tags or o.get("udf:symlink.translated", False))
            put(o, "symlink.longest_component", max(n, o.get("udf:symlink.longest_component", 0)))
            text += (shown or b"?").decode("utf-8", "surrogateescape") + "/"
        elif kind == 3:
            text += "../"
        elif kind == 4:
            text += "./"
        elif kind in (1, 2) and not (kind == 1 and n):
            text = "/"
    put(o, "symlink.components", len(comps))
    put(o, "symlink.types", ",".join(str(k) for k, _ in comps[:64]) or None)
    put(o, "symlink.first_type", comps[0][0] if comps else None)
    put(o, "symlink.root_after_name", any(k in (1, 2) for k, _ in comps[1:]))
    put(o, "symlink.root_with_length", any(k == 1 and n for k, n in comps))
    put(o, "symlink.dot_with_length", any(k in (3, 4) and n for k, n in comps))
    put(o, "symlink.unknown_type", any(k not in (1, 2, 3, 4, 5) for k, _ in comps))
    put(o, "symlink.one_block", e["size"] == v.bs)
    put(o, "symlink.target", text[:-1] if len(text) > 1 and text.endswith("/") else text or None)
    return o


def name_facts(o, raw, shown, tags):
    """How a stored name is spelled."""
    put(o, "name.id", raw[0] if raw else None)
    put(o, "name.length", len(raw))
    text = cs0(raw)
    if text is None:
        return
    put(o, "name.characters", len(text))
    put(o, "name.ascii", text.isascii())
    put(o, "name.latin1", raw[:1] == b"\x08" and any(ord(c) > 127 for c in text))
    put(o, "name.above_latin1", any(ord(c) > 255 for c in text))
    put(o, "name.needless_id16", raw[:1] == b"\x10" and all(ord(c) < 256 for c in text))
    put(o, "name.astral", any(ord(c) > 0xFFFF for c in text))
    put(o, "name.lone_surrogate", any(0xD800 <= ord(c) < 0xE000 for c in text))
    put(o, "name.combining", any(unicodedata.combining(c) for c in text))
    put(o, "name.ends_in_period_or_space", text not in (".", "..") and text.endswith((".", " ")))
    put(o, "name.slash", "/" in text)
    put(o, "name.slash_run", "//" in text)
    put(o, "name.dot", text in (".", ".."))
    put(o, "name.shortened", "cut" in tags)
    put(o, "name.shortened_extension", "cut" in tags and re.search(rb"#[0-9A-F]{4}\.[^.]+$", shown or b"") is not None)
    put(o, "name.shown_bytes", len(shown) if shown is not None else None)


def fid_facts(v, e, x, o):
    """How the entry that names an object is stored; o: the object's facts, of the first name with the tags of every name."""
    first = "udf:fid.version" not in o
    if first:
        put(o, "fid.version", x["version"])
        put(o, "fid.impl_use_length", len(x["use"]))
        put(o, "fid.padding", len(x["pad"]))
        put(o, "fid.serial", x["serial"])
        put(o, "fid.icb_length", x["icb"][0])
        put(o, "fid.icb_partition", x["icb"][2])
        put(o, "fid.icb_partition_kind", v.maps[x["icb"][2]]["kind"] if x["icb"][2] < len(v.maps) else None)
        put(o, "fid.unique_id", int.from_bytes(x["icb"][3][2:6], "little"))
    for bit, n in FID_CHARS.items():
        put(o, "fid.char." + n, bool(x["chars"] >> bit & 1) or o.get("udf:fid.char." + n, False))
    if "udf:inode.unique_id" in o:
        same = o["udf:inode.unique_id"] & NONE32 == int.from_bytes(x["icb"][3][2:6], "little")
        put(o, "fid.unique_id_matches", same or o.get("udf:fid.unique_id_matches", False))
        put(o, "fid.unique_id_differs", not same or o.get("udf:fid.unique_id_differs", False))
    put(o, "fid.padding_nonzero", any(x["pad"]) or o.get("udf:fid.padding_nonzero", False))
    if e["form"] != 3:
        put(o, "fid.header_split", x["at"] // v.bs != (x["at"] + 37) // v.bs or o.get("udf:fid.header_split", False))
        put(o, "fid.straddles", x["at"] // v.bs != (x["end"] - 1) // v.bs or o.get("udf:fid.straddles", False))
        put(o, "fid.ends_block", x["end"] % v.bs == 0 or o.get("udf:fid.ends_block", False))
    if x["location"] != v.where(e, x["at"]):
        put(o, "fid.other_location", True)


def dir_facts(v, e, fids, parent_icb):
    o = {}
    count = lambda t: sum(1 for x in fids if t(x)) or None  # noqa: E731
    named = [x for x in fids if not x["chars"] & 8]
    live = [x for x in named if not x["chars"] & 4]
    put(o, "dir.fids", len(fids))
    put(o, "dir.entries", len(live))
    put(o, "dir.deleted", count(lambda x: x["chars"] & 4 and not x["chars"] & 8))
    put(o, "dir.deleted_with_icb", count(lambda x: x["chars"] & 12 == 4 and x["icb"][0]))
    links = []
    for x in fids:
        if x["chars"] & 12 == 4 and x["icb"][0]:
            with contextlib.suppress(Unreadable):
                d, name, bad = v.tagged(v.physical(*x["icb"][1:3]), x["icb"][1])
                if not bad and name in ("fe", "efe"):
                    links.append(get(d, name, "links"))
    put(o, "dir.deleted_links", max(links) if links else None)
    put(o, "dir.deleted_zero_icb", count(lambda x: x["chars"] & 12 == 4 and not x["icb"][0] and not x["icb"][1]))
    put(o, "dir.deleted_parent", count(lambda x: x["chars"] & 12 == 12))
    put(o, "dir.deleted_hidden", count(lambda x: x["chars"] & 13 == 5))
    put(o, "dir.deleted_hidden_dir", count(lambda x: x["chars"] & 15 == 7))
    put(o, "dir.hidden", count(lambda x: x["chars"] & 13 == 1))
    put(o, "dir.hidden_dir", count(lambda x: x["chars"] & 15 == 3))
    put(o, "dir.empty_name", count(lambda x: not x["name"] and not x["chars"] & 8))
    par = [k for k, x in enumerate(fids) if x["chars"] & 8]
    put(o, "dir.parent_first", par[:1] == [0])
    put(o, "dir.no_parent", not par)
    put(o, "dir.parent_later", bool(par) and par[0] > 0)
    if par:
        x = fids[par[0]]
        put(o, "dir.parent_characteristics", x["chars"])
        put(o, "dir.parent_name_length", len(x["name"]))
        put(o, "dir.parent_points_to_parent", x["icb"][1:3] == parent_icb)
        put(o, "dir.parent_points_elsewhere", x["icb"][1:3] != parent_icb)
    names = [x["name"] for x in live if x["name"]]
    put(o, "dir.duplicate_names", len(set(names)) < len(names))
    put(o, "dir.deleted_live_name", any(x["chars"] & 12 == 4 and x["name"] in names for x in fids))
    text = [cs0(n) for n in names]
    lows = [t.lower() for t in text if t is not None]
    put(o, "dir.names_differ_in_case", len(set(lows)) < len(set(text) - {None}))
    put(o, "dir.bad_name_id", any(n[0] not in (8, 16) for n in names))
    put(o, "dir.deleted_bad_name_id", count(lambda x: x["chars"] & 12 == 4 and x["name"] and x["name"][0] not in (8, 16)))
    put(o, "dir.bare_name_id", count(lambda x: len(x["name"]) == 1 and not x["chars"] & 8))
    put(o, "dir.odd_id16_name", any(n[0] == 16 and len(n) % 2 == 0 for n in names))
    targets = [x["icb"][1:3] for x in live]
    put(o, "dir.two_names_one_icb", len(set(targets)) < len(targets))
    put(o, "dir.paddings", ",".join(str(k) for k in sorted({len(x["pad"]) for x in live})) or None)
    put(o, "dir.impl_use_entries", count(lambda x: x["use"]))
    subdirs = sum(bool(x["chars"] & 2) for x in live)
    put(o, "dir.subdirectories", subdirs)
    put(o, "dir.links_expected", 1 + subdirs)
    put(o, "dir.links_above_expected", get(e["data"], e["name"], "links") > 1 + subdirs)
    put(o, "dir.files_and_dirs", 0 < subdirs < len(live))
    if e["form"] != 3:
        put(o, "dir.blocks", (e["size"] + v.bs - 1) // v.bs)
        put(o, "dir.fills_last_block", e["size"] > 0 and e["size"] % v.bs == 0)
        put(o, "dir.header_split", any(x["at"] // v.bs != (x["at"] + 37) // v.bs for x in fids))
        put(o, "dir.name_split", any((x["at"] + 38) // v.bs != (x["end"] - 1) // v.bs for x in fids))
    put(o, "dir.foreign_location", any(x["location"] != v.where(e, x["at"]) for x in fids))
    return o


def stream_facts(v, owner_icb, prefix):
    """The stream directory at a long_ad: its facts under `prefix`, and the entries [(name, file entry)]."""
    o, streams = {}, []
    e = v.icb(owner_icb[1], owner_icb[2], hidden=True)          # its link count is 0: no entry names it
    if e["name"] not in ("fe", "efe") or e["refused"] not in (None, "file type"):   # type 13 is not one the driver reads as a file
        put(o, prefix + "directory_refused", e["refused"] or f"tag {e['name']}")
        return o, streams, e
    put(o, prefix + "directory_type", get(e["data"], e["name"], "icb.file_type"))
    put(o, prefix + "directory_allocation", AD_FORMS.get(e["form"]))
    fids = v.fids(e)
    put(o, prefix + "directory_blocks", (e["size"] + v.bs - 1) // v.bs if e["form"] != 3 else None)
    put(o, prefix + "directory_straddle", e["form"] != 3 and any(x["at"] // v.bs != (x["end"] - 1) // v.bs for x in fids))
    n = 0
    for x in fids:
        if x["chars"] & 12:
            continue
        n += 1
        text = cs0(x["name"])
        put(o, prefix + "name_id16", x["name"][:1] == b"\x10" or o.get(f"udf:{prefix}name_id16", False))
        put(o, prefix + "bad_name_id", text is None or o.get(f"udf:{prefix}bad_name_id", False))
        put(o, prefix + "metadata_bit", bool(x["chars"] & 16) or o.get(f"udf:{prefix}metadata_bit", False))
        if text is not None:
            put(o, f"{prefix}named.{slug(text)}", True)
        s = v.icb(x["icb"][1], x["icb"][2])
        streams.append((text, s))
        if s["name"] not in ("fe", "efe"):
            continue
        fl = get(s["data"], s["name"], "icb.flags")
        for k, val in (("flag_stream", fl & 0x2000), ("flag_system", fl & 0x400), ("empty", s["size"] == 0), ("with_data", s["size"] > 0),
                       ("inline", s["form"] == 3), ("in_extents", s["form"] != 3 and s["size"] > 0),
                       ("hole", any(t == 2 for t, *_ in s["extents"])), ("entry_" + s["name"], True)):
            put(o, prefix + k, bool(val) or o.get(f"udf:{prefix}{k}", False))
    put(o, prefix + "count", n)
    return o, streams, e


def walk(v, vol):
    """Every file entry reachable from the root, in walk order, one dict each, keyed by the first path; streams, the VAT and the metadata files are
    objects without a path (`<N>`)."""
    objects, by_icb, errors, paths = [], {}, v.errors, set()
    _, rb, rp, _ = get(v.fsd["data"], "fsd", "root")

    def add(e, path, special=None):
        o = entry_facts(v, e, special)
        if path in paths:                                      # a second entry with the same name: the driver's lookup finds the first
            path = None
        o["path"] = path if path is not None else f"<{e['physical']}>"
        v.owner.setdefault(e["physical"], o["path"])
        with contextlib.suppress(KeyError, TypeError, Unreadable, ValueError):   # a refused entry has no extents
            for a in e["aeds"]:
                v.owner.setdefault(a["physical"], o["path"])
            if e["name"] in ("fe", "efe") and get(e["data"], e["name"], "icb.file_type") in (4, 13):
                for _, ln, blk, p in v.spans(e):
                    for k in range(min(-(-ln // v.bs), 4096)):
                        v.owner.setdefault(v.physical(blk + k, p), o["path"])
        paths.add(o["path"])
        objects.append(o)
        by_icb[e["icb"]] = (o, e)
        return o

    def streams_of(o, e):
        if e["name"] != "efe" or not get(e["data"], "efe", "streams")[0]:
            return
        try:
            s, entries, sd = stream_facts(v, get(e["data"], "efe", "streams"), "stream.")
            o.update(s)
            for x in [sd] + [s for _, s in entries]:
                if x["icb"] not in by_icb:
                    add(x, None, "stream")
        except (Unreadable, ValueError) as x:
            errors.append(f"{o['path']}: streams: {x}")

    try:
        root = v.icb(rb, rp)
    except (Unreadable, ValueError) as e:
        errors.append(f"root directory: {e}")
        return objects
    o = add(root, "/")
    put(o, "inode.root", True)
    put(vol, "vol.root_partition_kind", v.maps[rp]["kind"] if rp < len(v.maps) else None)
    todo = [(root, "/", (rb, rp))]
    counts = {"file": 0, "dir": 1}
    names = 0
    while todo:
        e, path, parent = todo.pop(0)
        o = by_icb[e["icb"]][0]
        if e["refused"] or e["name"] not in ("fe", "efe") or get(e["data"], e["name"], "icb.file_type") != 4:
            if path == "/":
                errors.append(f"root directory: {e['refused'] or 'not a directory'}")
            continue
        streams_of(o, e)
        try:
            fids = v.fids(e)
        except (Unreadable, ValueError) as x:
            errors.append(f"{path}: {x}")
            put(o, "dir.broken", True)
            continue
        o.update(dir_facts(v, e, fids, parent))
        for x in fids:
            if x["chars"] & 12:
                continue
            names += 1
            shown, tags = file_name(x["name"])
            key = tuple(x["icb"][1:3])
            # a hidden name is not shown without `unhide`: the object goes by its number
            full = None if not shown or x["chars"] & 1 else path.rstrip("/") + "/" + shown.decode("utf-8", "surrogateescape")
            if key in by_icb:
                c = by_icb[key][0]
                put(c, "inode.names", c.get("udf:inode.names", 1) + 1)
                fid_facts(v, e, x, c)
                continue
            try:
                ce = v.icb(*key)
            except (Unreadable, ValueError) as y:
                errors.append(f"{full or path.rstrip('/') + '/?'}: {y}")
                continue
            c = add(ce, full)
            fid_facts(v, e, x, c)
            name_facts(c, x["name"], shown, tags)
            put(c, "icb.parent_is_directory", get(ce["data"], "fe", "icb.parent") == e["icb"])
            if (ce["refused"] or "").startswith("allocation extent") and ce["form"] != 3:    # met behind the first list only: the driver opens the file
                with contextlib.suppress(Unreadable):
                    c["udf:ad.runs"] = map_runs(v, ce)
            if ce["refused"] or ce["name"] not in ("fe", "efe"):
                continue
            kind = FILE_TYPES.get(get(ce["data"], ce["name"], "icb.file_type"))
            counts["dir" if kind == "dir" else "file"] += 1
            if kind == "dir":
                todo.append((ce, full or f"<{ce['physical']}>", e["icb"]))
                continue
            streams_of(c, ce)
            if kind == "symlink":
                c.update(symlink_facts(v, ce))
            elif kind == "file" and ce["form"] != 3:
                try:
                    c["udf:ad.runs"] = map_runs(v, ce)
                    put(c, "ad.unread", unread(v, ce) or None)
                except Unreadable as y:
                    errors.append(f"{full}: {y}")
    if v.lvid and lvid_use(v):
        iu = lvid_use(v)
        put(vol, "lvid.counts_match", get(iu, "lvidiu", "dirs") == counts["dir"] and get(iu, "lvidiu", "files") in (names - counts["dir"] + 1, counts["file"]))
        put(vol, "lvid.counts_differ", "udf:lvid.counts_match" not in vol)
        put(vol, "lvid.counts_inodes", get(iu, "lvidiu", "files") == counts["file"] < names - counts["dir"] + 1)
    put(vol, "vol.directories", counts["dir"])
    put(vol, "vol.files", counts["file"])
    icb = get(v.fsd["data"], "fsd", "streams")
    if icb[0]:
        try:
            s, entries, sd = stream_facts(v, icb, "sys.")
            vol.update(s)
            for x in [sd] + [s for _, s in entries]:
                if x["icb"] not in by_icb:
                    add(x, None, "system_stream")
            root_streams = get(root["data"], "efe", "streams") if root["name"] == "efe" else (0,)
            put(vol, "sys.root_names_another", bool(root_streams[0]) and root_streams[1:3] != icb[1:3])
        except (Unreadable, ValueError) as x:
            errors.append(f"system streams: {x}")
    for m in v.maps:
        for e, kind in [((m.get("vat") or {}).get("entry"), "vat")] + [(m.get(w), "metadata_" + w) for w in ("file", "mirror", "bitmap")]:
            if e and e["icb"] not in by_icb:
                add(e, None, kind)
    return objects


FID_TAG = re.compile(rb"\x01\x01[\x02\x03]\x00.\x00", re.S)


def checksum_faults(d):
    """[checksum | crc | crc_length] of the descriptor at the start of `d`; no CRC is no fault here"""
    out = [] if tag_checksum(d) == d[4] else ["checksum"]
    n = get(d, "td", "tag.crc_length")
    if 16 + n > len(d):
        return out + ["crc_length"]
    return out + ([] if not n or crc16(d[16:16 + n]) == get(d, "td", "tag.crc") else ["crc"])


def wrong_checksums(disk, bs, first=0):
    """[(block, offset in it, structure, faults)] of every descriptor with a wrong checksum or CRC, found on the bytes, not by following the
    volume. A block is one when its tag has a known identifier, version 2 or 3 and a zero reserved byte, and its checksum, its CRC or its
    location (absolute, or from `first`, the partition's start) is right. File identifier descriptors are looked for at every fourth byte,
    extended attribute headers in the file entries; a sparing table (identifier 0) is known by its name."""
    out = []
    for a, end in disk.data_ranges():
        for lo in range(a // bs * bs, end, 1 << 24):
            size = min(1 << 24, end - lo)
            data = disk.read(lo, size + bs)                    # one more block: a descriptor that crosses the border
            for at in range(0, size, bs):
                d = data[at:at + bs]
                if len(d) < bs or d[2] not in (2, 3) or d[3] or d[5]:
                    continue
                kind = get(d, "td", "tag.ident")
                name = NAMES.get(kind) if kind else "sparing" if d[17:35] == b"*UDF Sparing Table" else None
                if not name or name == "fid":
                    continue
                b, bad = (lo + at) // bs, checksum_faults(d)
                if name == "lvd" and get(d, "td", "tag.crc_length") + 16 > bs:      # the descriptor runs past its block
                    bad = checksum_faults(disk.read(lo + at, (get(d, "td", "tag.crc_length") + 16 + bs - 1) // bs * bs))
                if len(bad) > 1 and get(d, "td", "tag.location") not in (b, b - first):
                    continue                                   # nothing of a tag is right: other data
                if bad:
                    out.append((b, 0, name, bad))
                if name in ("fe", "efe"):
                    p = 176 if name == "fe" else 216
                    n = get(d, name, "ea_length")
                    if n >= 24 and p + n <= bs and get(d, "td", "tag.ident", p) == 0x106 and (bad := checksum_faults(d[p:p + n])):
                        out.append((b, p, "eahd", bad))
            for m in FID_TAG.finditer(data):
                at = m.start()
                d = data[at:at + bs]
                if at >= size or at % 4 or len(d) < 38 or get(d, "fid", "version") != 1 and tag_checksum(d) != d[4]:
                    continue
                bad = checksum_faults(d)
                if at % bs + 16 + get(d, "td", "tag.crc_length") > bs:   # its end may lie elsewhere: Volume.fids looks at the whole of it
                    bad = [x for x in bad if x == "checksum"]
                if bad:
                    out.append(((lo + at) // bs, at % bs, "fid", bad))
    return sorted(out)


WRONG_CHECKSUMS = ("udf:vol.wrong_checksums",)
CHECKSUM_CASES = ("UDF-DMG-EXTENT-021", "UDF-CHK-TAG-005", "UDF-VAL-LVID-004")


def checksum_path(entry, objects):
    """The object an entry of udf:vol.wrong_checksums belongs to, or None"""
    return entry.partition(" of ")[2].rpartition(": ")[0] or None


def tag_facts(f, v, objects):
    """Descriptors whose tag is not valid or carries no CRC, by structure: udf:tag.<structure>.<what>."""
    def note(name, d, block):
        for p in tag_problems(d, block):
            put(f, f"tag.{name}.{p}", f.get(f"udf:tag.{name}.{p}", 0) + 1)
        if get(d, "td", "tag.crc_length") == 0:
            put(f, f"tag.{name}.no_crc", f.get(f"udf:tag.{name}.no_crc", 0) + 1)
    seen = set()
    versions = set()
    for which, s in v.sequences.items():
        n = s["start"]
        for r in s["seq"]:
            if r["block"] not in seen:
                note(f"{which}_{r['name']}", r["data"], r["block"])
                versions.add(get(r["data"], "td", "tag.version"))
            seen.add(r["block"])
            n = r["block"] + 1
        if s["end"].startswith("invalid"):
            d = v.disk.read(n * v.bs, v.bs)
            note(f"{which}_{NAMES.get(get(d, 'td', 'tag.ident'), 'unknown')}", d, n)
    if getattr(v, "lvid_bad", None):
        note("lvid", v.lvid_bad["data"], v.lvid_bad["block"])
    if v.fsd:
        note("fsd", v.fsd["data"], v.fsd["block"])
    put(f, "tag.versions", ",".join(map(str, sorted(versions))) or None)
    k = v.fsd["part"] if v.fsd else None
    if k is not None:
        put(f, "tag.location_logical", v.fsd["block"] != v.fsd["physical"])


def facts(disk):
    """The facts of one raw disk: {"volume", "objects": [{..., "path"}], "errors"}."""
    d = Disk(disk)
    try:
        v = Volume(d)
        vol = volume_facts(v)
        objects = walk(v, vol) if v.fsd else []
        if v.found:
            tag_facts(vol, v, objects)
            put(vol, "vol.wrong_checksums", [f"{name} at {b}+{at}" + (f" of {v.owner[b]}" if b in v.owner else "") + ": " + "+".join(bad)
                                             for b, at, name, bad in wrong_checksums(d, v.bs, vol.get("udf:pd.start", 0))
                                             + [(b, at, "fid over two blocks in the directory", bad) for (b, at), bad in sorted(v.split_fids.items())]] or None)
        return {"volume": vol, "objects": objects, "errors": v.errors}
    finally:
        d.close()


def readme_facts(vol):
    """The UDF part of a readme's generated facts paragraph, from the volume facts."""
    def revision(n):
        return f"{n >> 8:x}.{n & 0xFF:02x}" if isinstance(n, int) else "?"
    g = lambda k: vol.get("udf:" + k)  # noqa: E731
    out = "UDF"
    if g("lvd.revision") is not None:
        out += f" {revision(g('lvd.revision'))}"
    if g("lvid.min_read") is not None:
        out += f" (minimum read {revision(g('lvid.min_read'))}, minimum write {revision(g('lvid.min_write'))}, maximum write {revision(g('lvid.max_write'))})"
    if g("vol.block_size"):
        out += f" with {g('vol.block_size')}-byte blocks"
    if g("vol.session"):
        out += f", beginning at block {g('vol.session')}"
    if g("map.order"):
        out += "; partition maps " + g("map.order").replace(",", ", ")
    if g("vol.fsd_partition_kind"):
        out += f" (the file set on the {g('vol.fsd_partition_kind')} one)" if "," in g("map.order") else ""
    kinds = [text for key, text in (("phd.unalloc_bitmap", "a free space bitmap"), ("phd.unalloc_table", "a free space table"),
                                    ("phd.freed_bitmap", "a freed space bitmap"), ("phd.freed_table", "a freed space table")) if g(key)]
    return out + "; " + (" and ".join(kinds) if kinds else "no free space map in the partition header")


def facts_md():
    """catalog/udf/facts.md, generated from VOCABULARY (tally.py facts-md)."""
    rows = ["# UDF facts", "",
            "Generated by `tools/corpus/common/tally.py facts-md --fs udf` from `VOCABULARY` in "
            "`tools/corpus/common/tally_udf.py`; do not edit by hand.", "",
            "Every fact of a UDF tally (fixture.md section 8) is `udf:<structure>.<field>`. The case rules (`tally-rules.tsv`) are "
            "expressions over these facts. A name ending in `.` is a family: any name with that prefix. Scope `volume`: a fact "
            "of the volume; `object`: a fact of one file entry, also of a stream, the VAT and the metadata files, which have no path "
            "(`<N>`, N the absolute block). Source `read`: a field of the disk; `computed`: the tally derives it from fields. A fact "
            "that does not hold is left out; a number is there also when it is 0, unless the text says otherwise.", "",
            "A text (a d-string) gives also `_length` (its length byte), `_id` (the compression ID), `_zero` (all bytes zero), "
            "`_invalid` (not valid CS0) and `_latin1` (ID 8 with a character above 127). An entity identifier gives also `_flags` and "
            "`_suffix` (hex). A time gives its date, and `_type`, `_tz` (minutes) and `_zero`.", "",
            "| Fact | Scope | Source | Meaning |", "|---|---|---|---|"]
    rows += [f"| `{n}` | {scope} | {src} | {meaning.replace('|', '/')} |" for n, scope, src, meaning in VOCABULARY]
    return "\n".join(rows) + "\n"
