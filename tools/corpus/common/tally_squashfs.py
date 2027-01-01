"""SquashFS's part of the image tally (tally.py): read a volume's structures from the bytes of the disk and return its facts.

unsquashfs prints neither the table layout nor the raw fields, so this module is the dump tool: it reads the raw disk with the parser of
the skill (.claude/skills/corpus-squashfs/scripts/buildcheck/sqfs.py: field offsets of linux v7.3 fs/squashfs/squashfs_fs.h, every
decompressor its own library), with nothing taken from the build log, from a SquashFS tool or from a mount.

Facts are a volume dict and one dict per inode. Every name is `squashfs:<structure>.<field>`; VOCABULARY lists them and
catalog/squashfs/facts.md is generated from it (tally.py facts-md). An object's path is its first name in listing order; an inode that
no name reaches is `<N>`, N its inode number. Python 3.9+, standard library, Linux only (the parser). Not run by itself.
"""
import bisect
import hashlib
import os
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

CATALOG = "squashfs"
PARSER = Path(__file__).resolve().parents[3] / ".claude" / "skills" / "corpus-squashfs" / "scripts" / "buildcheck"
VOLUME_PREFIXES = tuple("squashfs:" + x + "." for x in ("sb", "layout", "comp", "meta", "data", "fragtab", "id", "export", "xattrtab", "vol"))
WRONG_CHECKSUMS = ()                 # the format has no checksum: nothing to look for (tally.py checksums)

NONE16, NONE32, NONE64 = 0xFFFF, 0xFFFFFFFF, 0xFFFFFFFFFFFFFFFF
META = 8192
DEVBLK = 1024                        # linux:squashfs_fs_sb.h devblksize: sb_min_blocksize(sb, SQUASHFS_DEVBLK_SIZE)
META_INDEXES = 2048                  # linux:squashfs_fs.h SQUASHFS_META_INDEXES
HASH_LIMIT = 64 << 20                # bytes of files decoded for the facts about content
TYPE_WORDS = {1: "dir", 2: "file", 3: "symlink", 4: "blockdev", 5: "chardev", 6: "fifo", 7: "socket"}
FLAG_NAMES = ("noi", "nod", "check", "nof", "no_frag", "always_frag", "duplicate", "export", "nox", "no_xattr", "comp_opt", "noid")
COMP_NAMES = {1: "gzip", 2: "lzma", 3: "lzo", 4: "xz", 5: "lz4", 6: "zstd"}
PREFIXES = {0: "user", 1: "trusted", 2: "security"}
TABLES = ("inode", "dir", "frag", "export", "id", "xattr", "xattrid")

VOCABULARY = [("squashfs:" + n, scope, src, text) for scope, names in (
    ("volume", [
        ("sb.offset", "computed", "byte of the disk where the superblock is: 0, a multiple of 4096, or the end of a streamed image"),
        ("sb.magic_at_zero", "computed", "the disk begins with the magic: where the driver looks (without offset=)"),
        ("sb.magic", "read", "the magic, hex"),
        ("sb.major", "read", "s_major"), ("sb.minor", "read", "s_minor (unsigned)"),
        ("sb.inodes", "read", "inodes"), ("sb.mkfs_time", "read", "mkfs_time"),
        ("sb.block_size", "read", "block_size"), ("sb.block_log", "read", "block_log"),
        ("sb.fragments", "read", "fragments"), ("sb.compression", "read", "the compressor by name: gzip, lzma, lzo, xz, lz4, zstd, or unknown_<id>"),
        ("sb.flags", "read", "flags, the raw word"), ("sb.flag.", "read", "a flag bit that is set, by name: " + ", ".join(FLAG_NAMES)),
        ("sb.flags_unknown", "read", "the undefined flag bits that are set, hex"),
        ("sb.no_ids", "read", "no_ids"), ("sb.root_block", "read", "root_inode bits 16-47: the metadata block"),
        ("sb.root_offset", "read", "root_inode bits 0-15: the offset in it"), ("sb.root_high", "read", "root_inode bits 48-63, when not 0"),
        ("sb.bytes_used", "read", "bytes_used"), ("sb.start.", "read", "a table start: id, xattr, inode, dir, frag, export; left out for -1"),
        ("sb.absent", "read", "the tables whose start is -1, in superblock order"),
        ("sb.unfinished", "computed", "every table start is -1 and the counts are 0: the superblock a writer puts down first"),
        ("layout.order", "computed", "the tables in the order they lie, by their first block, comma separated"),
        ("layout.next_after.", "computed", "what begins where a table's index array (id, export, frag, xattr) ends: a table, or end (bytes_used), or gap"),
        ("layout.gap_after_fragtab", "computed", "bytes between the end of the fragment index array and what follows it, when not 0"),
        ("layout.disk_bytes", "computed", "bytes of the disk from the superblock on"),
        ("layout.padding", "computed", "bytes behind bytes_used"), ("layout.padding_nonzero", "computed", "one of them is not 0"),
        ("layout.padded_4096", "computed", "the disk ends at the first multiple of 4096 at or behind bytes_used"),
        ("layout.streamed", "computed", "the superblock lies behind the tables it describes"),
        ("layout.appended", "computed", "bytes between the last data block and the inode table that nothing refers to: an earlier image's tables, or data"),
        ("layout.errors", "computed", "what the parser cannot read, as texts (at most 20)"),
        ("comp.options", "computed", "a metadata block of compressor options is at byte 96, whatever the flag says"),
        ("comp.options_bytes", "read", "its length"), ("comp.options_raw", "read", "its header has bit 15 set"),
        ("comp.options_hex", "read", "its bytes, hex"),
        ("comp.level", "read", "gzip, lzo, zstd: compression_level"), ("comp.window", "read", "gzip: window_size"),
        ("comp.strategy", "read", "gzip: strategy"), ("comp.algorithm", "read", "lzo: algorithm"),
        ("comp.dictionary", "read", "xz: dictionary_size"), ("comp.dictionary_bits", "computed", "xz: bits set in dictionary_size"),
        ("comp.dictionary_below_block", "computed", "xz: dictionary_size is below the block size"),
        ("comp.dictionary_is_block", "computed", "xz: dictionary_size is the block size"),
        ("comp.xz_flags", "read", "xz: flags"), ("comp.lz4_version", "read", "lz4: version"), ("comp.lz4_flags", "read", "lz4: flags"),
        ("comp.xz_stream_dictionary", "read", "xz: the largest dictionary a metadata stream of the volume declares in its LZMA2 filter"),
        ("meta.", "computed", "of each table's metadata blocks (" + ", ".join(TABLES) + ", or `all`): meta.<table>.blocks, .raw (bit 15 set), "
         ".compressed, .full (8192 bytes of payload), .raw_full (header 0xA000), .one_byte (header 0x8001), .last_bytes (payload of the last "
         "block), .short_inner (a block before the last that holds less than 8192), .expanded (stored compressed in no fewer bytes than its "
         "content), .gaps (bytes between its blocks), .header_split (a header over a 1024-byte device block), .mixed (raw and compressed), "
         ".bad (cannot be decoded)"),
        ("data.blocks", "computed", "stored data blocks of files, each counted once"), ("data.raw", "computed", "stored uncompressed"),
        ("data.compressed", "computed", "stored compressed"), ("data.gaps", "computed", "bytes between stored blocks (data and fragment) that no file refers to"),
        ("data.first", "computed", "where the first one is"), ("data.high", "computed", "one begins at or above 4 GiB"),
        ("data.mixed", "computed", "raw and compressed ones"),
        ("fragtab.entries", "computed", "fragment entries read"), ("fragtab.words", "read", "index words"),
        ("fragtab.raw", "read", "fragment blocks stored uncompressed (bit 24)"), ("fragtab.compressed", "read", "stored compressed"),
        ("fragtab.unused_nonzero", "read", "entries whose unused field is not 0"),
        ("fragtab.zero_words", "read", "entries whose size has no length (0 or 0x1000000)"),
        ("fragtab.zero_raw_words", "read", "of these: 0x1000000"), ("fragtab.zero_start", "read", "of these: start_block is 0 too"),
        ("fragtab.descending", "computed", "an entry whose start_block is below the one before it"),
        ("fragtab.before_inode_table", "computed", "a fragment block ends where the inode table begins"),
        ("fragtab.last_before_inode_table", "computed", "it is the last entry's"),
        ("fragtab.among_data", "computed", "a data block lies behind a fragment block"),
        ("fragtab.full", "computed", "fragment blocks that hold block_size bytes"), ("fragtab.partial", "computed", "that hold fewer"),
        ("fragtab.last_bytes", "computed", "what the last one holds"), ("fragtab.high", "read", "one begins at or above 4 GiB"),
        ("id.count", "computed", "ids read"), ("id.values", "read", "the ids in table order (the first 64)"), ("id.words", "read", "index words"),
        ("id.max", "read", "the largest id"), ("id.repeated", "computed", "a number is there twice"),
        ("id.descending", "computed", "an id is below the one before it"), ("id.unused", "computed", "entries that no inode uses"),
        ("id.shared_role", "computed", "an entry that is the uid of one inode and the gid of another whose uid is a different one"),
        ("export.entries", "computed", "export entries read"), ("export.words", "read", "index words"),
        ("export.zero", "read", "entries that are 0, but for the inode at 0 itself"), ("export.wrong", "computed", "entries whose inode stores another number"),
        ("export.max_offset", "read", "the largest offset part of an entry"), ("export.high_block", "read", "an entry has a block part above 0"),
        ("export.root", "computed", "the entry of the root's number is the superblock's root reference"),
        ("export.outside", "computed", "inodes whose number is above the entry count"),
        ("xattrtab.ids", "read", "xattr_ids of the table's header"), ("xattrtab.words", "read", "index words"),
        ("xattrtab.unused", "read", "the header's unused field, when not 0"), ("xattrtab.kv_start", "read", "xattr_table_start"),
        ("xattrtab.unreferenced", "computed", "ids that no inode has"),
        ("xattrtab.high_refs", "computed", "ids whose list begins behind the first metadata block"),
        ("xattrtab.high_refs_second", "computed", "of these: ids in the second or a later block of the id table"),
        ("xattrtab.same_sets", "computed", "two ids whose lists hold the same attributes in another order"),
        ("vol.inodes", "computed", "inodes found in the inode table"), ("vol.types", "read", "the inode types in use, sorted"),
        ("vol.mtimes", "computed", "different modification times"), ("vol.numbers_in_order", "computed", "the inode table holds the numbers 1, 2, 3, ... in order"),
        ("vol.root_number_highest", "computed", "the root has the highest inode number"),
        ("vol.first_is_root", "computed", "the first inode of the table is the root"),
        ("vol.numbers_repeated", "computed", "inode numbers that more than one inode has"),
        ("vol.mkfs_time_is_mtime", "computed", "an inode has mkfs_time as its mtime"),
        ("vol.kv_pairs", "computed", "attributes of all lists"),
        ("vol.block_in_both", "computed", "stored blocks that are a file's data block and a fragment block"),
    ]),
    ("object", [
        ("inode.number", "read", "inode_number"), ("inode.type", "computed", "dir, file, symlink, blockdev, chardev, fifo, socket"),
        ("inode.kind", "read", "inode_type, 1 to 14"), ("inode.extended", "computed", "inode_type is 8 or more"),
        ("inode.mode", "read", "mode"), ("inode.mode_type_bits", "read", "the mode's bits above 07777, when not 0"),
        ("inode.uid_index", "read", "uid"), ("inode.gid_index", "read", "guid"), ("inode.uid", "computed", "the id table's entry uid"),
        ("inode.gid", "computed", "the id table's entry guid"), ("inode.uid_index_last", "computed", "uid is no_ids - 1"),
        ("inode.mtime", "read", "mtime"), ("inode.nlink", "read", "nlink; not in a basic file"),
        ("inode.names", "computed", "names that lead to the inode, 0 for the root"), ("inode.other_names", "computed", "the names behind the first, at most 16"),
        ("inode.orphan", "computed", "no name leads to it"), ("inode.block", "read", "its metadata block, from the inode table's start"),
        ("inode.offset", "read", "its offset in the block"), ("inode.bytes", "computed", "its length"),
        ("inode.crosses_block", "computed", "it goes on in the next metadata block"), ("inode.header_split", "computed", "its first 16 bytes do"),
        ("inode.ends_block", "computed", "it ends where its metadata block ends, and another inode follows"),
        ("inode.number_above_count", "computed", "inode_number is above the superblock's inodes"),
        ("inode.number_twin", "computed", "another inode has the same number"), ("inode.root", "computed", "it is the root"),
        ("entry.type", "read", "the type its first name's entry says"), ("entry.type_wrong", "computed", "that is not the inode's kind"),
        ("entry.delta", "read", "that entry's inode_number, signed"), ("entry.number_wrong", "computed", "header number plus delta is not the inode's number"),
        ("entry.number", "computed", "header number plus delta"), ("entry.offset", "read", "that entry's offset"),
        ("entry.name_bytes", "computed", "the length of its name"), ("entry.name_hex", "computed", "its name, hex, when not printable ASCII"),
        ("entry.name_utf8", "computed", "its name has a character above 127, in valid UTF-8"), ("entry.name_invalid", "computed", "it is no valid UTF-8"),
        ("entry.name_nul", "computed", "it holds a 0 byte"), ("entry.name_dots", "computed", "it is . or .."),
        ("entry.name_backslash", "computed", "it holds a backslash"), ("entry.name_dot_first", "computed", "it begins with a dot, and is not . or .."),
        ("entry.name_space_end", "computed", "it ends with a space, tab or line end"),
        ("file.size", "read", "file_size"), ("file.start", "read", "start_block"), ("file.over_4g", "computed", "its data begins below 2^32, and a block of it at or behind it"), ("file.words", "computed", "words of the block list"),
        ("file.first_word", "read", "the first of them, hex"), ("file.last_word", "read", "the last"),
        ("file.holes", "computed", "words 0"), ("file.hole_first", "computed", "the first word is 0"), ("file.hole_last", "computed", "the last word is 0"),
        ("file.hole_inside", "computed", "a word 0 between two stored blocks"), ("file.all_holes", "computed", "every word is 0"),
        ("file.hole_ranges", "computed", "the holes as [offset, length], neighbours together, at most 64"), ("file.hole_ranges_left", "computed", "how many more there are"),
        ("file.raw", "computed", "blocks stored uncompressed"), ("file.compressed", "computed", "blocks stored compressed"),
        ("file.raw_full", "computed", "stored uncompressed with block_size bytes"), ("file.compressed_full", "computed", "stored compressed in block_size bytes"),
        ("file.compressed_most", "computed", "the largest stored size of a compressed block"),
        ("file.expanded", "computed", "a compressed block no smaller than what it holds"),
        ("file.raw_too_long", "computed", "an uncompressed last block with more bytes than the file has left"),
        ("file.zero_stored", "computed", "stored blocks that hold only zeros"), ("file.zero_tail", "computed", "a tail in a fragment that holds only zeros"),
        ("file.tail", "computed", "where the bytes behind the last whole block are: none, fragment, block, hole"),
        ("file.tail_bytes", "computed", "how many"), ("file.fragment", "read", "fragment; left out for -1"), ("file.fragment_offset", "read", "offset, for a file with a fragment"),
        ("file.offset_unused", "read", "offset of a file without a fragment, when not 0"),
        ("file.fragment_last", "computed", "fragment is the last entry"), ("file.fragment_files", "computed", "files with a tail in that fragment"),
        ("file.fragment_folders", "computed", "folders these are in"),
        ("file.tail_ends_block", "computed", "the tail ends at block_size in the fragment block"),
        ("file.tail_shared", "computed", "other files with the same fragment and offset"), ("file.tail_overlap", "computed", "another file's tail takes in a part of it, from another offset"),
        ("file.sparse", "read", "sparse (extended)"), ("file.sparse_wrong", "computed", "sparse is not the bytes of the holes (nor file_size - 1, where they are the whole file)"),
        ("file.sparse_above_size", "computed", "sparse is above file_size"),
        ("file.list_crosses", "computed", "metadata blocks the block list lies in, above 1"), ("file.list_straddles", "computed", "it lies in two or more"),
        ("file.page_tail", "computed", "the tail is a multiple of 4096"), ("file.aligned", "computed", "start_block is a multiple of 4096"),
        ("file.shared", "computed", "other files with the same start_block and the same list, with stored blocks"),
        ("file.shared_list_size", "computed", "one of them has another file_size"),
        ("file.shared_start", "computed", "other files with the same start_block and another list"),
        ("file.shared_start_holes", "computed", "one of them has the same words but for the zeros"),
        ("file.shared_run", "computed", "stored blocks that another file has too, when the lists or starts differ"),
        ("file.shared_other_kind", "computed", "a file it shares its blocks with has the other inode kind (basic, extended)"),
        ("file.overlap", "computed", "it begins inside another file's data and goes on behind that file's end"),
        ("file.twin", "computed", "other files with the same content whose blocks lie elsewhere"),
        ("file.twin_raw", "computed", "one of them is stored uncompressed and the other compressed"),
        ("file.twin_shorter", "computed", "a file of more blocks begins with all this file's blocks' content, stored elsewhere"),
        ("file.shared_tail_differs", "computed", "a file with the same blocks has another tail"),
        ("file.data_in_fragment", "computed", "one of its stored blocks is also a fragment block"),
        ("file.bad", "computed", "why its content cannot be read, as a text"),
        ("dir.file_size", "read", "file_size"), ("dir.listing", "computed", "bytes of the listing: file_size - 3"),
        ("dir.entries", "computed", "entries read"), ("dir.headers", "computed", "headers"), ("dir.empty", "computed", "no entries"),
        ("dir.start_block", "read", "start_block"), ("dir.offset", "read", "offset"), ("dir.parent", "read", "parent_inode"),
        ("dir.parent_wrong", "computed", "parent_inode is not the number of the folder that lists it (not for the root)"),
        ("dir.parent_above_count", "computed", "parent_inode is above the superblock's inodes"),
        ("dir.depth", "computed", "folders above it"), ("dir.subdirs", "computed", "entries that are folders"),
        ("dir.nlink_wrong", "computed", "nlink is not 2 plus the subfolders, and not 2 plus the entries"),
        ("dir.nlink_entries", "computed", "nlink is 2 plus all entries, and some are no folders"),
        ("dir.entry_types", "read", "the types its entries say, sorted"), ("dir.same_type", "computed", "all entries have one type"),
        ("dir.counts", "read", "the count fields of its headers, at most 64"), ("dir.count_max", "read", "the largest"),
        ("dir.count_wraps", "read", "a header with count 0xFFFFFFFF"), ("dir.header_splits", "computed", "why a header begins, of those behind the first: "
         "count (the run was full), block (another inode block), distance (the number is out of reach), size (none of these: the 8192-byte rule), sorted"),
        ("dir.delta_min", "read", "the smallest entry inode_number"), ("dir.delta_max", "read", "the largest"),
        ("dir.header_not_first", "computed", "a header whose number is not its first entry's"),
        ("dir.inode_blocks", "computed", "different start_block values of the headers"),
        ("dir.first_offset", "computed", "an entry's offset is 0"), ("dir.offset_max", "read", "the largest entry offset"),
        ("dir.crosses", "computed", "the listing lies in more than one metadata block: how many"),
        ("dir.entry_split", "computed", "entries over the end of a metadata block"), ("dir.entry_fixed_split", "computed", "of these: in the 8 bytes before the name"),
        ("dir.name_behind_end", "computed", "an entry whose 8 bytes end at the block's end or less than 8 bytes before the end begins"),
        ("dir.entry_ends_block", "computed", "an entry ends where the metadata block ends"),
        ("dir.header_split", "computed", "headers over the end of a metadata block"),
        ("dir.unsorted", "computed", "a name is below the one before it, by bytes"), ("dir.repeated", "computed", "names that are there twice"),
        ("dir.same_inode", "computed", "two entries lead to one inode"), ("dir.cycle", "computed", "an entry leads to the folder itself or one above it"),
        ("dir.child_dir_twice", "computed", "a folder that another name leads to as well"),
        ("dir.name_min", "computed", "the shortest name"), ("dir.name_max", "computed", "the longest"), ("dir.name_bytes", "computed", "bytes of all names plus 8 an entry"),
        ("dir.prefix_pair", "computed", "a name that is the beginning of the next"), ("dir.long_prefix_pair", "computed", "two neighbours that share 8 bytes or more and differ in the last"),
        ("dir.case_pair", "computed", "two names that differ only in upper and lower case"),
        ("dir.first_byte_high", "computed", "a name begins with a byte of 0x80 or more"),
        ("dir.error", "computed", "why the listing cannot be read to its end, as a text"),
        ("dir.short", "computed", "the directory table goes on with a header where the listing ends, before the next folder's"),
        ("dir.start_outside", "computed", "start_block is no block of the directory table"), ("dir.offset_outside", "computed", "offset is 8192 or more"),
        ("dir.file_size_below_3", "read", "file_size is below 3"),
        ("diridx.count", "read", "i_count"), ("diridx.read", "computed", "index entries read"), ("diridx.first_index", "read", "the first entry's index"),
        ("diridx.last_index", "read", "the last entry's"), ("diridx.first_block_is_start", "computed", "the first entry's start_block is the inode's"),
        ("diridx.blocks", "computed", "different start_block values"), ("diridx.size_min", "read", "the smallest size field"),
        ("diridx.size_max", "read", "the largest"), ("diridx.per_header", "computed", "an entry for every header"),
        ("diridx.per_block", "computed", "an entry for every metadata block of the listing but the first"),
        ("diridx.wrong", "computed", "entries whose place is no header, or whose name is not the first there"),
        ("diridx.straddles", "computed", "the index goes on in the next metadata block"), ("diridx.missing", "computed", "none, for a listing over more than one metadata block"),
        ("diridx.bad_size", "read", "an entry with a size field above 255, hex"), ("diridx.count_wrapped", "computed", "more entries are stored than i_count says"),
        ("symlink.size", "read", "symlink_size"), ("symlink.target", "read", "the target"), ("symlink.target_hex", "read", "the target in hex, when it is no printable ASCII"),
        ("symlink.absolute", "computed", "it begins with /"), ("symlink.dotdot", "computed", "a component is .."),
        ("symlink.utf8", "computed", "it has a character above 127, in valid UTF-8"), ("symlink.invalid", "computed", "it is no valid UTF-8"), ("symlink.nul", "computed", "it holds a 0 byte"),
        ("symlink.crosses", "computed", "the target goes on in the next metadata block"), ("symlink.dangling", "computed", "it leads to no object of the volume"),
        ("symlink.behind", "computed", "a basic one: bytes between the target's end and the next inode"),
        ("symlink.xattr_split", "computed", "the xattr word behind it lies in two metadata blocks"),
        ("dev.rdev", "read", "rdev"), ("dev.major", "computed", "bits 8-19"), ("dev.minor", "computed", "bits 0-7 and 20-31"),
        ("dev.old", "computed", "rdev is below 65536"),
        ("xattr.id", "read", "xattr; left out for -1"), ("xattr.none", "read", "an extended inode with xattr -1"), ("xattr.last_id", "computed", "it is the last id"),
        ("xattr.no_table", "computed", "it has an id and the volume has no xattr table"),
        ("xattr.count", "read", "count of the id entry"), ("xattr.size", "read", "its size"), ("xattr.block", "read", "the block part of its reference"),
        ("xattr.offset", "read", "the offset part"), ("xattr.size_right", "computed", "size is the bytes of the names (with prefix and a 0 byte) and values, as squashfs-tools counts"),
        ("xattr.names", "read", "the names with their prefix, at most 64"), ("xattr.prefixes", "computed", "user, trusted, security, unknown_<type>, sorted"),
        ("xattr.prefix_count", "computed", "how many of them"), ("xattr.types", "read", "the type fields, hex, sorted"),
        ("xattr.list", "read", "[name with prefix as the view writes it, length of the value], at most 1024"), ("xattr.list_left", "computed", "how many more there are"),
        ("xattr.sizes", "read", "the values' lengths, sorted, at most 64"), ("xattr.inline_sizes", "read", "of the values stored inline"),
        ("xattr.ool_sizes", "read", "of the values out of line"), ("xattr.inline_max", "read", "the largest inline value"), ("xattr.ool_max", "read", "the largest value out of line"),
        ("xattr.ool", "computed", "values out of line"), ("xattr.inline", "computed", "values inline"),
        ("xattr.ool_prefixes", "computed", "the prefixes of the values out of line"), ("xattr.ool_block", "read", "the largest block part of their references"),
        ("xattr.ool_offset", "read", "the largest offset part"), ("xattr.ool_vsize_wrong", "read", "one whose vsize is not 8"),
        ("xattr.ool_self", "computed", "one that refers to its own record"), ("xattr.ool_same_set", "computed", "one whose value is in the same list"),
        ("xattr.ool_other_prefix", "computed", "one whose value was stored under another prefix"), ("xattr.ool_shared", "computed", "references to the place of one of its values, of all lists"),
        ("xattr.ool_straddles", "computed", "one whose value goes on in the next metadata block"),
        ("xattr.value_blocks", "computed", "metadata blocks its largest value lies in"), ("xattr.straddles", "computed", "the list lies in more than one metadata block"),
        ("xattr.name_min", "read", "the smallest size field of a name"), ("xattr.name_max", "read", "the largest"),
        ("xattr.name_binary", "computed", "a name with a byte above 127"), ("xattr.name_nul", "computed", "a name with a 0 byte"),
        ("xattr.value_binary", "computed", "a value with a 0 byte and a byte above 127"), ("xattr.empty_value", "computed", "a value without bytes"),
        ("xattr.repeated", "computed", "a name that is there twice"), ("xattr.same_suffix", "computed", "one name under two or more prefixes: how many"),
        ("xattr.prefix_pair", "computed", "a name that is the beginning of another"), ("xattr.sharers", "computed", "other inodes with the same id"),
        ("xattr.ool_half", "computed", "a value of 16 to 128 bytes out of line that no other list shares"),
        ("xattr.user_on_special", "computed", "a user attribute on an inode that is neither a file nor a folder"),
        ("xattr.names_bytes", "computed", "bytes that a list of the names takes"), ("xattr.error", "computed", "why the list cannot be read, as a text"),
    ])) for n, src, text in names]
FACTS = {v[0] for v in VOCABULARY}


def text_raw(raw):
    """A name as the view writes it (vmjob.py text_raw)."""
    return raw.decode("utf-8", "replace")


def put(f, name, value):
    """Note a fact; None, False and an empty list are left out. A name the vocabulary lacks is a mistake of this module."""
    n = "squashfs:" + name
    if n not in FACTS and not any(n.startswith(x) for x in ("squashfs:sb.flag.", "squashfs:sb.start.", "squashfs:layout.next_after.", "squashfs:meta.")):
        raise KeyError(f"fact {n} is not in VOCABULARY")
    if value is None or value is False or value == []:
        return
    f[n] = value


def parser():
    """The skill's parser module, sqfs."""
    if str(PARSER) not in sys.path:
        sys.path.append(str(PARSER))
    import sqfs
    return sqfs


def find_superblock(path):
    """Where the volume's superblock is: 0, else the first multiple of 4096 with the magic whose tables lie behind it (offset=), else a
    superblock behind the tables it describes (mksquashfs -stream): its bytes_used is where it is, or the 4096-byte end before it."""
    size = os.path.getsize(path)
    with open(path, "rb") as fh:
        def head(at):
            fh.seek(at)
            b = fh.read(96)
            return b if len(b) == 96 and b[:4] == b"hsqs" else None
        if head(0):
            return 0, False
        for at in range(4096, size - 95, 4096):
            b = head(at)
            if b:
                used = struct.unpack_from("<Q", b, 40)[0]
                fh.seek(at + 96)                                # a streamed image has nothing behind its superblock
                return at, used <= at < used + 8192 and not fh.read(4000).strip(b"\0")
        fh.seek(0)
        blob = fh.read(min(size, 64 << 20))
        at = blob.rfind(b"hsqs")
        while at >= 0:
            if at + 96 <= len(blob) and struct.unpack_from("<Q", blob, at + 40)[0] == at:
                return at, True
            at = blob.rfind(b"hsqs", 0, at)
    return None, False


def open_volume(path):
    """(the parser's Image, superblock byte, streamed) of a raw disk; Image None without a superblock."""
    sqfs = parser()
    at, streamed = find_superblock(path)
    if at is None:
        return None, None, False
    if not streamed:
        return sqfs.Image(path, at), at, False

    class Streamed(sqfs.Image):
        """The superblock behind the tables; positions still count from the start of the disk."""
        def _superblock(self):
            head, raw = self.raw(at, 96), self.raw
            self.raw = lambda pos, n: head[pos:pos + n] if pos + n <= 96 else raw(pos, n)
            try:
                return super()._superblock()
            finally:
                self.raw = raw
    return Streamed(path, 0), at, True


class Reading:
    """What the facts need more than once, of one parsed volume."""

    def __init__(self, img):
        self.img, self.sq = img, parser()
        self.bs = img.sb.block_size
        self.by_soff = {i.soff: i for i in img.inodes}
        self.path, self.names, self.entry_of, self.parent_of, self.listing, self.depth = {}, defaultdict(list), {}, {}, {}, {}
        self.cycles, self.root = set(), None
        self._walk()
        self.kv_uses = Counter()
        self.lists = {}
        self._lists()

    # ---- the tree
    def inode_of(self, e):
        try:
            return self.img.entry_inode(e)
        except self.sq.SqfsError:
            return None

    def _walk(self):
        img = self.img
        try:
            self.root = root = img.root
        except self.sq.SqfsError as e:
            img.error("root inode", str(e))
            return
        self.path[root.soff], self.depth[root.soff] = b"/", 0
        todo = [(root, b"", {root.soff})]
        while todo:
            node, at, above = todo.pop(0)
            if node.inode_type not in (1, 8) or node.soff in self.listing:
                continue
            try:
                d = img.dir(node)
            except self.sq.SqfsError as e:
                d = self.sq.Dir(node, None)
                d.error = str(e)
            self.listing[node.soff] = d
            for e in d.entries:
                child = self.inode_of(e)
                if child is None:
                    continue
                p = at + b"/" + e.name
                self.names[child.soff].append(p)
                if child.soff in above:
                    self.cycles.add(node.soff)
                    continue
                if child.soff not in self.path:
                    self.path[child.soff], self.entry_of[child.soff], self.parent_of[child.soff] = p, e, node
                    self.depth[child.soff] = self.depth[node.soff] + 1
                    todo.append((child, p, above | {child.soff}))
        if len(img.inodes) < img.sb.inodes:                    # a broken inode ends the walk of the table; the names lead to those behind it
            for soff in set(self.path) - set(self.by_soff):
                self.by_soff[soff] = img._inode(soff)
            img.inodes[:] = [self.by_soff[k] for k in sorted(self.by_soff)]

    def object_paths(self):
        """{soff: path text}, each its own: a name twice in one folder, and an inode without a name, is `<N>`."""
        out, taken = {}, set()
        for i in self.img.inodes:
            p = self.path.get(i.soff)
            t = text_raw(p) if p is not None else None
            if t is None or t in taken:
                t = f"<{i.inode_number}>"
                while t in taken:
                    t = t[:-1] + "'>"
            taken.add(t)
            out[i.soff] = t
        return out

    # ---- attributes
    def _lists(self):
        x = self.img.xattrs
        for n in range(len(x.entries) if x else 0):
            try:
                self.lists[n] = self.img.xattr_list(n)
            except self.sq.SqfsError as e:
                self.lists[n] = str(e)
                continue
            for e in self.lists[n]:
                if e.ool:
                    self.kv_uses[e.val.ref] += 1


def crossing(stream, off, n):
    """How many metadata blocks bytes off..off+n of a stream lie in."""
    if n <= 0:
        return 0
    a, b = stream._block(off), stream._block(off + n - 1)
    if a is b:
        return 1
    return bisect.bisect_right(stream.blocks, off + n - 1, key=lambda x: x.soff) - bisect.bisect_right(stream.blocks, off, key=lambda x: x.soff) + 1


def table_facts(vol, name, stream, header_pos=lambda b: b.pos):
    b = stream.blocks if stream else []
    if not b:
        return {}
    f = {"blocks": len(b), "raw": sum(not x.compressed for x in b), "compressed": sum(x.compressed for x in b),
         "full": sum(len(x.data) == META for x in b), "raw_full": sum(x.hdr == 0xA000 for x in b), "one_byte": sum(x.hdr == 0x8001 for x in b),
         "last_bytes": len(b[-1].data), "short_inner": sum(len(x.data) < META for x in b[:-1]),
         "expanded": sum(x.compressed and not x.error and x.stored >= len(x.data) for x in b),
         "gaps": sum(max(0, y.pos - x.end) for x, y in zip(b, b[1:])), "header_split": sum(x.pos % DEVBLK == DEVBLK - 1 for x in b),
         "bad": sum(bool(x.error) for x in b)}
    for k, v in f.items():
        if v or k in ("raw", "compressed"):
            put(vol, f"meta.{name}.{k}", v)
    put(vol, f"meta.{name}.mixed", bool(f["raw"] and f["compressed"]))
    return f


def xz_dictionary(data):
    """The dictionary size an .xz stream's first block declares in its LZMA2 filter, or None."""
    if data[:6] != b"\xfd7zXZ\0" or len(data) < 16:
        return None
    header = data[12:12 + (data[12] + 1) * 4]
    i = header.find(b"\x21\x01", 1)          # filter ID 0x21 (LZMA2), one byte of properties
    if i < 0 or i + 2 >= len(header) or header[i + 2] > 40:
        return None
    p = header[i + 2]
    return NONE32 if p == 40 else (2 | p & 1) << (p // 2 + 11)


def volume_facts(r, at, streamed):
    img, vol = r.img, {}
    sb = img.sb
    put(vol, "sb.offset", at)
    put(vol, "sb.magic_at_zero", at == 0)
    put(vol, "sb.magic", f"0x{sb.magic:08x}")
    for n, k in (("major", "s_major"), ("minor", "s_minor"), ("inodes", "inodes"), ("mkfs_time", "mkfs_time"), ("block_size", "block_size"),
                 ("block_log", "block_log"), ("fragments", "fragments"), ("flags", "flags"), ("no_ids", "no_ids"), ("bytes_used", "bytes_used")):
        put(vol, "sb." + n, getattr(sb, k))
    put(vol, "sb.compression", COMP_NAMES.get(sb.compression, f"unknown_{sb.compression}"))
    for i, n in enumerate(FLAG_NAMES):
        put(vol, "sb.flag." + n, bool(sb.flags >> i & 1))
    put(vol, "sb.flags_unknown", f"0x{sb.flags & 0xF000:04x}" if sb.flags & 0xF000 else None)
    put(vol, "sb.root_block", sb.root_inode >> 16 & NONE32)
    put(vol, "sb.root_offset", sb.root_inode & 0xFFFF)
    put(vol, "sb.root_high", sb.root_inode >> 48 or None)
    starts = {"id": sb.id_table_start, "xattr": sb.xattr_id_table_start, "inode": sb.inode_table_start, "dir": sb.directory_table_start,
              "frag": sb.fragment_table_start, "export": sb.lookup_table_start}
    for n, v in starts.items():
        put(vol, "sb.start." + n, None if v == NONE64 else v)
    put(vol, "sb.absent", [n for n, v in starts.items() if v == NONE64])
    put(vol, "sb.unfinished", all(v == NONE64 for v in starts.values()) and not sb.inodes and not sb.no_ids)
    put(vol, "layout.streamed", streamed)
    end = img.size if not streamed else at
    put(vol, "layout.disk_bytes", img.size)
    put(vol, "layout.padding", max(0, end - sb.bytes_used))
    if 0 < end - sb.bytes_used < 1 << 30:
        put(vol, "layout.padding_nonzero", bool(img.raw(sb.bytes_used, end - sb.bytes_used).strip(b"\0")))
    put(vol, "layout.padded_4096", (at + img.size if not streamed else at) == (at + sb.bytes_used + 4095) // 4096 * 4096)
    if vol.get("squashfs:sb.unfinished"):
        return vol
    # ---- where the tables lie
    first = {"inode": sb.inode_table_start, "dir": sb.directory_table_start}
    ends = {}
    for n, t, size in (("frag", img.fragments, 8), ("export", img.export, 8), ("id", img.ids, 8), ("xattr", img.xattrs, 8)):
        if t:
            first[n] = img.xattrs.header.xattr_table_start if n == "xattr" else t.words[0] if t.words else t.start
            ends[n] = t.word_pos + size * len(t.words)
    order = sorted(first, key=lambda n: (first[n], list(first).index(n)))
    put(vol, "layout.order", ",".join(order))
    for n, e in ends.items():
        nxt = [m for m in order if first[m] == e and m != n]
        put(vol, "layout.next_after." + n, nxt[0] if nxt else "end" if e == sb.bytes_used else "gap")
    if "frag" in ends:
        put(vol, "layout.gap_after_fragtab", min([p for n, p in first.items() if n != "frag" and p >= ends["frag"]] + [sb.bytes_used]) - ends["frag"] or None)
    # ---- compressor options
    o = img.comp_opts
    if o is None and img.size > 98:
        hdr = struct.unpack("<H", img.raw(96, 2))[0]
        known = {1: 8, 3: 8, 4: 8, 5: 8, 6: 4}.get(sb.compression)
        blocks = [i.start_block for i in img.inodes if getattr(i, "block_list", None) and any(i.block_list)] + [
            e.start_block for e in (img.fragments.entries if img.fragments else [])] + [sb.inode_table_start]
        if hdr == 0x8000 | (known or 0) and known and min(blocks) >= 98 + known:   # a block the flag does not tell of
            put(vol, "comp.options", True)
            put(vol, "comp.options_bytes", known)
            put(vol, "comp.options_raw", True)
            put(vol, "comp.options_hex", img.raw(98, known).hex())
    if o is not None:
        data = o.block.data
        put(vol, "comp.options", True)
        put(vol, "comp.options_bytes", len(data))
        put(vol, "comp.options_raw", not o.block.compressed)
        put(vol, "comp.options_hex", data[:64].hex())
        g = lambda k: getattr(o, k, None)  # noqa: E731
        c = sb.compression
        if c in (1, 3, 6):
            lvl = g("compression_level")
            put(vol, "comp.level", lvl - (1 << 32) if c == 6 and lvl is not None and lvl >= 1 << 31 else lvl)
        if c == 1:
            put(vol, "comp.window", g("window_size"))
            put(vol, "comp.strategy", g("strategy"))
        if c == 3:
            put(vol, "comp.algorithm", g("algorithm"))
        if c == 4 and g("dictionary_size") is not None:
            d = g("dictionary_size")
            put(vol, "comp.dictionary", d)
            put(vol, "comp.dictionary_bits", bin(d).count("1"))
            put(vol, "comp.dictionary_below_block", d < sb.block_size)
            put(vol, "comp.dictionary_is_block", d == sb.block_size)
            put(vol, "comp.xz_flags", g("flags"))
        if c == 5:
            put(vol, "comp.lz4_version", g("version"))
            put(vol, "comp.lz4_flags", g("flags"))
    # ---- metadata
    streams = {"inode": img.inode_table, "dir": img.dir_table, "frag": img.fragments and img.fragments.stream, "export": img.export and img.export.stream,
               "id": img.ids and img.ids.stream, "xattr": img.xattr_table, "xattrid": img.xattrs and img.xattrs.stream}
    every = [f for n, s in streams.items() if (f := table_facts(vol, n, s))]
    for k in ("blocks", "raw", "compressed", "full", "raw_full", "one_byte", "short_inner", "expanded", "gaps", "header_split", "bad"):
        n = sum(f[k] for f in every)
        if n or k in ("raw", "compressed"):
            put(vol, "meta.all." + k, n)
    put(vol, "meta.all.mixed", bool(vol.get("squashfs:meta.all.raw") and vol.get("squashfs:meta.all.compressed")))
    if sb.compression == 4:
        sizes = [xz_dictionary(img.raw(b.pos + 2, b.stored)) for s in streams.values() if s for b in s.blocks if b.compressed and not b.error]
        put(vol, "comp.xz_stream_dictionary", max([x for x in sizes if x] or [0]) or None)
    # ---- fragments
    if img.fragments:
        fr = img.fragments.entries
        put(vol, "fragtab.entries", len(fr))
        put(vol, "fragtab.words", len(img.fragments.words))
        put(vol, "fragtab.raw", sum(bool(e.size >> 24 & 1) for e in fr))
        put(vol, "fragtab.compressed", sum(not e.size >> 24 & 1 for e in fr))
        put(vol, "fragtab.unused_nonzero", sum(bool(e.unused) for e in fr) or None)
        zero = [e for e in fr if not e.size & 0xFFFFFF]
        put(vol, "fragtab.zero_words", len(zero) or None)
        put(vol, "fragtab.zero_raw_words", sum(bool(e.size) for e in zero) or None)
        put(vol, "fragtab.zero_start", sum(not e.start_block for e in zero) or None)
        put(vol, "fragtab.descending", any(b.start_block < a.start_block for a, b in zip(fr, fr[1:])))
        last_end = lambda e: e.start_block + (e.size & 0xFFFFFF)  # noqa: E731
        put(vol, "fragtab.before_inode_table", any(last_end(e) == sb.inode_table_start for e in fr if e.size & 0xFFFFFF))
        put(vol, "fragtab.last_before_inode_table", bool(fr) and last_end(fr[-1]) == sb.inode_table_start)
        put(vol, "fragtab.high", any(e.start_block >= 1 << 32 for e in fr))
        held = []
        for n, e in enumerate(fr[:4096]):
            try:
                held.append(e.size & 0xFFFFFF if e.size >> 24 & 1 else len(img.fragment_data(n)))
            except r.sq.SqfsError:
                held.append(0)
        put(vol, "fragtab.full", sum(h == sb.block_size for h in held))
        put(vol, "fragtab.partial", sum(h < sb.block_size for h in held))
        put(vol, "fragtab.last_bytes", held[-1] if held and len(held) == len(fr) else None)
    # ---- ids
    ids = [e.id for e in img.ids.entries]
    put(vol, "id.count", len(ids))
    put(vol, "id.values", ids[:64])
    put(vol, "id.words", len(img.ids.words))
    put(vol, "id.max", max(ids) if ids else None)
    put(vol, "id.repeated", len(set(ids)) < len(ids))
    put(vol, "id.descending", any(b < a for a, b in zip(ids, ids[1:])))
    uids, gids = {i.uid for i in img.inodes}, {i.guid for i in img.inodes}
    put(vol, "id.unused", len(set(range(len(ids))) - uids - gids) or None)
    pairs = {(i.uid, i.guid) for i in img.inodes}
    put(vol, "id.shared_role", any(u != g and u2 != g2 and u == g2 for u, g in pairs for u2, g2 in pairs) if len(pairs) < 2000 else None)
    # ---- export
    if img.export:
        ex = img.export.entries
        put(vol, "export.entries", len(ex))
        put(vol, "export.words", len(img.export.words))
        at_ref = {(i.ref[0] << 16) | i.ref[1]: i.inode_number for i in img.inodes}
        put(vol, "export.zero", sum(not e.ref and at_ref.get(0) != n for n, e in enumerate(ex, 1)) or None)
        wrong = [n for n, e in enumerate(ex, 1) if at_ref.get(e.ref) != n and not (e.ref == 0 and at_ref.get(0) != n)]
        put(vol, "export.wrong", len(wrong) or None)
        # an entry 0 is the reference of the table's first inode: unused only when that inode has another number
        put(vol, "export.max_offset", max((e.ref & 0xFFFF for e in ex), default=None))
        put(vol, "export.high_block", any(e.ref >> 16 for e in ex))
        if r.root is not None and 0 < r.root.inode_number <= len(ex):
            put(vol, "export.root", ex[r.root.inode_number - 1].ref == sb.root_inode & (1 << 48) - 1)
        put(vol, "export.outside", sum(i.inode_number > len(ex) for i in img.inodes) or None)
    # ---- attributes
    if img.xattrs:
        x, used = img.xattrs, {getattr(i, "xattr", NONE32) for i in img.inodes}
        put(vol, "xattrtab.ids", x.header.xattr_ids)
        put(vol, "xattrtab.words", len(x.words))
        put(vol, "xattrtab.unused", x.header.unused or None)
        put(vol, "xattrtab.kv_start", x.header.xattr_table_start)
        put(vol, "xattrtab.unreferenced", len(set(range(len(x.entries))) - used) or None)
        put(vol, "xattrtab.high_refs", sum(e.xattr >> 16 > 0 for e in x.entries) or None)
        put(vol, "xattrtab.high_refs_second", sum(e.xattr >> 16 > 0 for e in x.entries[META // 16:]) or None)
        sets = defaultdict(set)
        for ls in r.lists.values():
            if isinstance(ls, list) and len(ls) > 1:
                t = tuple((e.full, e.value) for e in ls)
                sets[tuple(sorted(t))].add(t)
        put(vol, "xattrtab.same_sets", any(len(s) > 1 for s in sets.values()))
        put(vol, "vol.kv_pairs", sum(len(ls) for ls in r.lists.values() if isinstance(ls, list)))
    # ---- the volume as a whole
    numbers = [i.inode_number for i in img.inodes]
    put(vol, "vol.inodes", len(numbers))
    put(vol, "vol.types", sorted({i.inode_type for i in img.inodes}))
    put(vol, "vol.mtimes", len({i.mtime for i in img.inodes}))
    put(vol, "vol.numbers_in_order", numbers == list(range(1, len(numbers) + 1)))
    put(vol, "vol.numbers_repeated", len(numbers) - len(set(numbers)) or None)
    if r.root is not None:
        put(vol, "vol.root_number_highest", r.root.inode_number == max(numbers, default=None))
        put(vol, "vol.first_is_root", r.root.soff == 0)
    put(vol, "vol.mkfs_time_is_mtime", any(i.mtime == sb.mkfs_time for i in img.inodes))
    return vol


# ---- file data -----------------------------------------------------------------------------------------------------------------------

class Files:
    """The regular files' blocks and what they have in common."""

    def __init__(self, r, vol):
        self.r, img = r, r.img
        self.files = [i for i in img.inodes if i.inode_type in (2, 9)]
        self.blocks, self.stored, self.owners = {}, {}, defaultdict(set)
        by_start, by_frag, by_place = defaultdict(list), defaultdict(list), defaultdict(list)
        frag = {e.start_block: n for n, e in enumerate(img.fragments.entries) if e.size & 0xFFFFFF} if img.fragments else {}
        self.frag_at = frag
        words = 0
        for i in self.files:
            bl = i.block_list or []
            runs, pos = [], i.start_block
            for w in bl:
                n = w & 0xFFFFFF
                if n:
                    runs.append((pos, n, w))
                    pos += n
                    words += 1
            self.stored[i.soff] = runs
            for p, n, w in runs:
                self.owners[p, w].add(i.soff)
            if runs:
                by_start[i.start_block].append(i)
            if i.fragment != NONE32:
                by_frag[i.fragment].append(i)
                by_place[i.fragment, i.offset].append(i)
        self.by_start, self.by_frag, self.by_place = by_start, by_frag, by_place
        places = sorted(self.owners)
        put(vol, "data.blocks", len(places))
        put(vol, "data.raw", sum(bool(w >> 24 & 1) for _, w in places))
        put(vol, "data.compressed", sum(not w >> 24 & 1 for _, w in places))
        put(vol, "data.mixed", len({w >> 24 & 1 for _, w in places}) == 2)
        put(vol, "data.first", places[0][0] if places else None)
        put(vol, "data.high", any(p >= 1 << 32 for p, _ in places))
        put(vol, "vol.block_in_both", sum(p in frag and w == img.fragments.entries[frag[p]].size for p, w in places) or None)
        spans = sorted({(p, p + (w & 0xFFFFFF)) for p, w in places} | {(e.start_block, e.start_block + (e.size & 0xFFFFFF)) for e in (
            img.fragments.entries if img.fragments else []) if e.size & 0xFFFFFF})
        gap, reach = 0, img.data_start
        for a, b in spans:
            if a >= img.sb.bytes_used:
                break
            gap, reach = gap + max(0, a - reach), max(reach, b)
        put(vol, "data.gaps", gap or None)
        if img.sb.inode_table_start != NONE64 and img.sb.inode_table_start > reach:
            put(vol, "layout.appended", img.sb.inode_table_start - reach)
        if frag and places:
            put(vol, "fragtab.among_data", any(p > min(frag) and p not in frag for p, _ in places))
        self.hashes, self.folders = {}, {}
        self._decode()

    def _decode(self):
        """Per file: the hash of each block's content and of the tail; within HASH_LIMIT."""
        left, cache = HASH_LIMIT, {}
        img = self.r.img
        for i in self.files:
            need = sum(1 for _ in self.stored[i.soff]) * self.r.bs
            if need > left or len(i.block_list or []) > 1 << 16:
                continue
            left -= need
            out, bad = [], None
            try:
                for b in img.blocks(i):
                    if b.hole:
                        out.append(("hole", b.length, 0))
                        continue
                    k = (b.pos, b.word)
                    if k not in cache:
                        d = img.block_data(b)
                        cache[k] = (hashlib.sha1(d).digest(), len(d), not d.strip(b"\0"))
                    out.append(cache[k])
            except self.r.sq.SqfsError as e:
                bad = str(e)
            tail = None
            if bad is None and i.fragment != NONE32 and i.file_size % self.r.bs:
                try:
                    k = ("f", i.fragment)
                    if k not in cache:
                        cache[k] = img.fragment_data(i.fragment)
                    tail = cache[k][i.offset:i.offset + i.file_size % self.r.bs]
                    if len(tail) != i.file_size % self.r.bs:
                        bad = f"the tail is {i.file_size % self.r.bs} bytes, the fragment block holds {len(tail)} of them"
                except self.r.sq.SqfsError as e:
                    bad = str(e)
            self.hashes[i.soff] = (out, tail, bad)
        self.same = defaultdict(list)
        self.first_block = defaultdict(list)
        for soff, (out, tail, bad) in self.hashes.items():
            i = self.r.by_soff[soff]
            if bad is None and i.file_size:
                key = tuple(x[0] if x[0] != "hole" else b"hole" for x in out), tail, i.file_size
                self.same[key].append(i)
                if out and out[0][0] != "hole":
                    self.first_block[out[0][0]].append(i)

    def facts(self, i, f):
        r, img, bs = self.r, self.r.img, self.r.bs
        bl = i.block_list or []
        put(f, "file.size", i.file_size)
        put(f, "file.start", i.start_block)
        put(f, "file.over_4g", i.start_block < 1 << 32 <= i.start_block + sum(w & 0xFFFFFF for w in bl[:-1]))
        put(f, "file.words", len(bl))
        if bl:
            put(f, "file.first_word", f"0x{bl[0]:08x}")
            put(f, "file.last_word", f"0x{bl[-1]:08x}")
        holes = [n for n, w in enumerate(bl) if w == 0]
        put(f, "file.holes", len(holes))
        ranges = []
        for n in holes:
            a, b = n * bs, min((n + 1) * bs, i.file_size)
            if ranges and ranges[-1][0] + ranges[-1][1] == a:
                ranges[-1][1] = b - ranges[-1][0]
            else:
                ranges.append([a, b - a])
        put(f, "file.hole_ranges", ranges[:64])
        put(f, "file.hole_ranges_left", max(0, len(ranges) - 64) or None)
        put(f, "file.hole_first", bool(bl) and bl[0] == 0)
        put(f, "file.hole_last", bool(bl) and bl[-1] == 0)
        solid = [n for n, w in enumerate(bl) if w]
        put(f, "file.hole_inside", bool(solid) and any(solid[0] < n < solid[-1] for n in holes))
        put(f, "file.all_holes", bool(bl) and not solid)
        put(f, "file.raw", sum(bool(w >> 24 & 1) for w in bl))
        put(f, "file.compressed", sum(bool(w) and not w >> 24 & 1 for w in bl))
        put(f, "file.raw_full", sum(w == 0x1000000 | bs for w in bl) or None)
        put(f, "file.compressed_full", sum(w == bs for w in bl) or None)
        put(f, "file.compressed_most", max((w for w in bl if w and not w >> 24 & 1), default=None))
        tail = i.file_size % bs if bs else 0
        if bl and tail and i.fragment == NONE32 and bl[-1] >> 24 & 1:
            put(f, "file.raw_too_long", (bl[-1] & 0xFFFFFF) > tail)
        put(f, "file.tail", "none" if not tail else "fragment" if i.fragment != NONE32 else "hole" if bl and bl[-1] == 0 else "block")
        put(f, "file.tail_bytes", tail)
        put(f, "file.page_tail", bool(tail) and tail % 4096 == 0)
        if i.fragment != NONE32:
            put(f, "file.fragment", i.fragment)
            put(f, "file.fragment_offset", i.offset)
            put(f, "file.fragment_last", bool(img.fragments) and i.fragment == len(img.fragments.entries) - 1)
            here = self.by_frag[i.fragment]
            put(f, "file.fragment_files", len(here))
            if i.fragment not in self.folders:
                self.folders[i.fragment] = len({p.soff for x in here if (p := r.parent_of.get(x.soff)) is not None})
            put(f, "file.fragment_folders", self.folders[i.fragment])
            put(f, "file.tail_ends_block", i.offset + tail == bs)
            put(f, "file.tail_shared", len(self.by_place[i.fragment, i.offset]) - 1 or None)
            put(f, "file.tail_overlap", any(x.offset != i.offset and x.offset < i.offset + tail and i.offset < x.offset + x.file_size % bs for x in here)
                if len(here) < 3000 else None)
        else:
            put(f, "file.offset_unused", i.offset or None)
        if i.inode_type == 9:
            put(f, "file.sparse", i.sparse)
            gone = sum(min(bs, i.file_size - n * bs) for n in holes)
            put(f, "file.sparse_wrong", i.sparse != gone and not (gone >= i.file_size and i.sparse == i.file_size - 1))
            put(f, "file.sparse_above_size", i.sparse > i.file_size)
        if bl:
            n = crossing(img.inode_table, i.soff + i.list_off, 4 * len(bl))
            put(f, "file.list_crosses", n - 1 or None)
            put(f, "file.list_straddles", n > 1)
        runs = self.stored[i.soff]
        if runs:
            put(f, "file.aligned", i.start_block % 4096 == 0)
            put(f, "file.data_in_fragment", any(p in self.frag_at and w == img.fragments.entries[self.frag_at[p]].size for p, _, w in runs))
            others = [x for x in self.by_start[i.start_block] if x is not i]
            same = [x for x in others if x.block_list == i.block_list]
            put(f, "file.shared", len(same) or None)
            put(f, "file.shared_other_kind", any(x.inode_type != i.inode_type for x in same))
            put(f, "file.shared_list_size", any(x.file_size != i.file_size for x in same))
            put(f, "file.shared_tail_differs", any((x.fragment, x.offset, x.file_size) != (i.fragment, i.offset, i.file_size) for x in same))
            differ = [x for x in others if x.block_list != i.block_list]
            put(f, "file.shared_start", len(differ) or None)
            put(f, "file.shared_start_holes", any([w for w in x.block_list if w] == [w for w in bl if w] for x in differ))
            if len(runs) <= 65536:
                put(f, "file.shared_run", sum(any(o != i.soff and r.by_soff[o] not in same for o in self.owners[p, w]) for p, _, w in runs) or None)
            a, b = runs[0][0], runs[-1][0] + runs[-1][1]
            if len(self.files) < 3000:
                put(f, "file.overlap", any((y := self.stored[x.soff]) and y[0][0] < a < y[-1][0] + y[-1][1] < b for x in self.files))
        if i.soff in self.hashes:
            out, t, bad = self.hashes[i.soff]
            put(f, "file.bad", bad)
            put(f, "file.zero_stored", sum(x[0] != "hole" and x[2] for x in out) or None)
            put(f, "file.zero_tail", t is not None and not t.strip(b"\0"))
            put(f, "file.expanded", any(w and not w >> 24 & 1 and w >= x[1] for w, x in zip(bl, out)))
            if bad is None and i.file_size:
                key = tuple(x[0] if x[0] != "hole" else b"hole" for x in out), t, i.file_size
                twins = [x for x in self.same[key] if x is not i and (x.start_block, x.block_list) != (i.start_block, i.block_list)] if runs else []
                put(f, "file.twin", len(twins) or None)
                put(f, "file.twin_raw", any({w >> 24 & 1 for w in x.block_list if w} != {w >> 24 & 1 for w in bl if w} for x in twins))
                if out and out[0][0] != "hole":
                    mine = [x[0] for x in out]
                    put(f, "file.twin_shorter", any(len(o := self.hashes[x.soff][0]) > len(mine) and [y[0] for y in o[:len(mine)]] == mine and
                                                    x.start_block != i.start_block for x in self.first_block[mine[0]]))


# ---- the other objects ---------------------------------------------------------------------------------------------------------------

def dir_facts(r, i, f):
    img, d = r.img, r.listing.get(i.soff)
    put(f, "dir.file_size", i.file_size)
    put(f, "dir.file_size_below_3", i.file_size < 3)
    put(f, "dir.start_block", i.start_block)
    put(f, "dir.offset", i.offset)
    put(f, "dir.offset_outside", i.offset >= META)
    put(f, "dir.start_outside", i.file_size > 3 and i.start_block not in r.dir_blocks)
    put(f, "dir.parent", i.parent_inode)
    put(f, "dir.parent_above_count", i.parent_inode > img.sb.inodes)
    up = r.parent_of.get(i.soff)
    put(f, "dir.parent_wrong", up is not None and up.inode_number != i.parent_inode)
    put(f, "dir.depth", r.depth.get(i.soff))
    if d is None:
        try:
            d = img.dir(i)
        except r.sq.SqfsError as e:
            put(f, "dir.error", str(e))
            return
    put(f, "dir.error", d.error)
    put(f, "dir.listing", max(0, d.length))
    es, hs = d.entries, d.headers
    put(f, "dir.entries", len(es))
    put(f, "dir.headers", len(hs))
    put(f, "dir.empty", not es)
    kids = [r.inode_of(e) for e in es]
    folders = [k for k in kids if k is not None and k.inode_type in (1, 8)]
    put(f, "dir.subdirs", len(folders))
    put(f, "dir.nlink_wrong", i.nlink not in (2 + len(folders), 2 + len(es)))
    put(f, "dir.nlink_entries", i.nlink == 2 + len(es) and len(folders) < len(es))
    put(f, "dir.cycle", i.soff in r.cycles)
    put(f, "dir.child_dir_twice", any(len(r.names[k.soff]) > 1 for k in folders))
    live = [k.soff for k in kids if k is not None]
    put(f, "dir.same_inode", len(set(live)) < len(live))
    idx = i.index if i.inode_type == 8 else []
    if i.inode_type == 8:
        put(f, "diridx.count", i.i_count)
    if not hs:
        return
    types = sorted({e.type for e in es})
    put(f, "dir.entry_types", types)
    put(f, "dir.same_type", len(types) == 1 and len(es) > 1)
    put(f, "dir.counts", [h.count for h in hs[:64]])
    put(f, "dir.count_max", max(h.count for h in hs))
    put(f, "dir.count_wraps", any(h.count == NONE32 for h in hs))
    why = set()
    for a, b in zip(hs, hs[1:]):
        if not a.entries or not b.entries:
            continue
        gap = b.entries[0].number - a.inode_number
        why.add("count" if len(a.entries) == 256 else "block" if a.start_block != b.start_block else "distance" if not -32768 <= gap <= 32767 else "size")
    put(f, "dir.header_splits", sorted(why))
    if es:
        put(f, "dir.delta_min", min(e.inode_number for e in es))
        put(f, "dir.delta_max", max(e.inode_number for e in es))
        put(f, "dir.first_offset", any(e.offset == 0 for e in es))
        put(f, "dir.offset_max", max(e.offset for e in es))
    put(f, "dir.header_not_first", any(h.entries and h.entries[0].inode_number for h in hs))
    put(f, "dir.inode_blocks", len({h.start_block for h in hs}))
    s = img.dir_table
    try:
        n = crossing(s, d.soff, max(1, min(d.length, s.length - d.soff)))
        put(f, "dir.crosses", n if n > 1 else None)
        split = fixed = behind = ends = 0
        cuts = [b.soff - d.soff for b in s.blocks[1:] if 0 < b.soff - d.soff <= d.length]
        at = 0
        for c in cuts:
            while at < len(es) and es[at].lpos + es[at].nbytes <= c:
                at += 1
            ends += at > 0 and es[at - 1].lpos + es[at - 1].nbytes == c
            if at < len(es) and es[at].lpos < c:
                split += 1
                fixed += es[at].lpos + 8 > c
                behind += c - 8 < es[at].lpos or es[at].lpos + 8 == c
        put(f, "dir.entry_split", split or None)
        put(f, "dir.entry_fixed_split", fixed or None)
        put(f, "dir.name_behind_end", behind or None)
        put(f, "dir.entry_ends_block", bool(ends))
        put(f, "dir.header_split", sum(any(h.lpos < c < h.lpos + 12 for c in cuts) for h in hs) or None)
    except r.sq.SqfsError:
        pass
    names = d.names
    put(f, "dir.unsorted", any(b < a for a, b in zip(names, names[1:])))
    put(f, "dir.repeated", len(names) - len(set(names)) or None)
    if names:
        put(f, "dir.name_min", min(map(len, names)))
        put(f, "dir.name_max", max(map(len, names)))
        put(f, "dir.name_bytes", sum(map(len, names)) + 8 * len(names))
        put(f, "dir.prefix_pair", any(b.startswith(a) and a != b for a, b in zip(names, names[1:])))
        put(f, "dir.long_prefix_pair", any(len(a) == len(b) > 8 and a[:-1] == b[:-1] and a != b for a, b in zip(names, names[1:])))
        put(f, "dir.case_pair", len({n.lower() for n in set(names)}) < len(set(names)))
        put(f, "dir.first_byte_high", any(n[0] > 127 for n in names if n))
    try:                                                       # bytes behind the listing's end that look like one more run of it
        behind = d.soff + d.length
        k = bisect.bisect_left(r.listing_starts, behind)
        nexts = r.listing_starts[k] if k < len(r.listing_starts) else s.length
        put(f, "dir.short", nexts - behind >= 21)
    except (r.sq.SqfsError, TypeError):
        pass
    if i.inode_type != 8:
        return
    put(f, "diridx.read", len(idx) if idx or i.i_count else None)
    put(f, "diridx.missing", not i.i_count and f.get("squashfs:dir.crosses", 0) > 1)
    bad = [x for x in [getattr(i, "index_error", None)] if x]
    wraps = any(x.size == NONE32 for x in idx)                  # size + 1 is 0 to the driver: an empty name
    if bad or wraps:
        put(f, "diridx.bad_size", "0xffffffff" if wraps else f"0x{int(bad[0].rsplit(' ', 1)[1]):x}")
    if not idx:
        return
    put(f, "diridx.first_index", idx[0].index)
    put(f, "diridx.last_index", idx[-1].index)
    put(f, "diridx.first_block_is_start", idx[0].start_block == i.start_block)
    put(f, "diridx.blocks", len({x.start_block for x in idx}))
    put(f, "diridx.size_min", min(x.size for x in idx))
    put(f, "diridx.size_max", max(x.size for x in idx))
    put(f, "diridx.per_header", len(idx) == len(hs) and [x.index for x in idx] == [h.lpos for h in hs])
    at_pos = {h.lpos: h for h in hs}
    wrong = 0
    for x in idx:
        h = at_pos.get(x.index)
        try:
            block = s.ref(d.soff + x.index)[0]
        except r.sq.SqfsError:
            block = None
        wrong += h is None or not h.entries or h.entries[0].name != x.name or block != x.start_block
    put(f, "diridx.wrong", wrong or None)
    put(f, "diridx.per_block", len(idx) == f.get("squashfs:dir.crosses", 1) - 1)
    put(f, "diridx.straddles", crossing(img.inode_table, i.soff + 40, i.nbytes - 40) > 1)
    behind = i.soff + i.nbytes
    put(f, "diridx.count_wrapped", len(hs) > 65535 and len(idx) < len(hs) and behind not in r.by_soff and behind < img.inode_table.length)


def symlink_facts(r, i, f):
    raw, img = i.symlink, r.img
    put(f, "symlink.size", i.symlink_size)
    plain = all(32 <= c < 127 for c in raw)
    if len(raw) <= 300:
        put(f, "symlink.target", text_raw(raw) if plain else None)
        put(f, "symlink.target_hex", None if plain else raw.hex())
    put(f, "symlink.absolute", raw[:1] == b"/")
    put(f, "symlink.dotdot", b".." in raw.split(b"/"))
    put(f, "symlink.nul", b"\0" in raw)
    try:
        put(f, "symlink.utf8", any(ord(c) > 127 for c in raw.decode("utf-8")))
    except UnicodeDecodeError:
        put(f, "symlink.invalid", True)
    put(f, "symlink.crosses", crossing(img.inode_table, i.soff + 24, len(raw)) > 1)
    if i.inode_type == 10:
        put(f, "symlink.xattr_split", crossing(img.inode_table, i.soff + 24 + len(raw), 4) > 1)
    up = r.path.get(i.soff, b"/").rsplit(b"/", 1)[0]
    to = os.path.normpath(raw if raw[:1] == b"/" else (up or b"/") + b"/" + raw) if raw else b""
    to = b"/" + to.lstrip(b"/")
    put(f, "symlink.dangling", to not in r.every_name)
    if i.inode_type == 3:                                       # bytes of the target that symlink_size leaves out, where the next inode is known
        starts = r.inode_starts
        k = bisect.bisect_right(starts, i.soff)
        end = i.soff + 24 + len(raw)
        put(f, "symlink.behind", starts[k] - end if k < len(starts) and starts[k] > end else None)


def xattr_facts(r, i, f):
    img = r.img
    n = getattr(i, "xattr", None)
    if n is None:
        return
    if n == NONE32:
        put(f, "xattr.none", True)
        return
    put(f, "xattr.id", n)
    if not img.xattrs:
        put(f, "xattr.no_table", True)
        return
    ids = img.xattrs.entries
    put(f, "xattr.last_id", n == len(ids) - 1)
    put(f, "xattr.sharers", r.id_uses[n] - 1 or None)
    if n >= len(ids):
        put(f, "xattr.error", "no such id")
        return
    x = ids[n]
    put(f, "xattr.count", x.count)
    put(f, "xattr.size", x.size)
    put(f, "xattr.block", x.xattr >> 16)
    put(f, "xattr.offset", x.xattr & 0xFFFF)
    ls = r.lists[n]
    if isinstance(ls, str):
        put(f, "xattr.error", ls)
        return
    known = lambda e: PREFIXES.get(e.type & 0xFF, f"unknown_{e.type & 0xFF}")  # noqa: E731
    show = lambda e: known(e) + "." + (e.name.decode("ascii") if all(32 <= c < 127 for c in e.name) else "hex:" + e.name.hex())  # noqa: E731
    prefix_bytes = {0: 5, 1: 8, 2: 9}
    put(f, "xattr.size_right", x.size == sum(len(e.name) + prefix_bytes.get(e.type & 0xFF, 0) + 1 + len(e.value) for e in ls))
    put(f, "xattr.names", [show(e)[:300] for e in ls[:64]])
    put(f, "xattr.list", [[text_raw(f"{known(e)}.".encode() + e.name), len(e.value)] for e in ls[:1024]])
    put(f, "xattr.list_left", max(0, len(ls) - 1024) or None)
    put(f, "xattr.prefixes", sorted({known(e) for e in ls}))
    put(f, "xattr.prefix_count", len({known(e) for e in ls}))
    put(f, "xattr.types", sorted({f"0x{e.type:x}" for e in ls}))
    inl, ool = [e for e in ls if not e.ool], [e for e in ls if e.ool]
    put(f, "xattr.sizes", sorted(len(e.value) for e in ls)[-64:])
    put(f, "xattr.inline_sizes", sorted({len(e.value) for e in inl})[-64:])
    put(f, "xattr.ool_sizes", sorted({len(e.value) for e in ool})[-64:])
    put(f, "xattr.inline_max", max((len(e.value) for e in inl), default=None))
    put(f, "xattr.ool_max", max((len(e.value) for e in ool), default=None))
    put(f, "xattr.ool", len(ool))
    put(f, "xattr.inline", len(inl))
    kv = img.xattr_table
    if ool:
        put(f, "xattr.ool_prefixes", sorted({known(e) for e in ool}))
        put(f, "xattr.ool_block", max(e.val.ref >> 16 for e in ool))
        put(f, "xattr.ool_offset", max(e.val.ref & 0xFFFF for e in ool))
        put(f, "xattr.ool_vsize_wrong", any(e.val.vsize != 8 for e in ool))
        put(f, "xattr.ool_self", any(e.ool_val.soff == e.val.soff for e in ool))
        mine = {e.val.soff for e in ls}
        put(f, "xattr.ool_same_set", any(e.ool_val.soff in mine and e.ool_val.soff != e.val.soff for e in ool))
        put(f, "xattr.ool_other_prefix", any((o := r.value_at.get(e.ool_val.soff)) is not None and o.type & 0xFF != e.type & 0xFF for e in ool))
        put(f, "xattr.ool_shared", max(r.kv_uses[e.val.ref] for e in ool))
        put(f, "xattr.ool_straddles", any(crossing(kv, e.ool_val.soff, 4 + len(e.value)) > 1 for e in ool))
        put(f, "xattr.ool_half", any(16 <= len(e.value) <= 128 and r.kv_uses[e.val.ref] == 1 and e.ool_val.soff not in r.value_at for e in ool))
    if ls:
        big = max(ls, key=lambda e: len(e.value))
        at = big.ool_val if big.ool else big.val
        put(f, "xattr.value_blocks", crossing(kv, at.soff, 4 + len(big.value)))
        put(f, "xattr.straddles", crossing(kv, ls[0].soff, ls[-1].val.soff + ls[-1].val.nbytes - ls[0].soff) > 1)
        put(f, "xattr.name_min", min(e.size for e in ls))
        put(f, "xattr.name_max", max(e.size for e in ls))
        put(f, "xattr.names_bytes", sum(len(e.name) + prefix_bytes.get(e.type & 0xFF, 0) + 1 for e in ls))
    put(f, "xattr.name_binary", any(c > 127 for e in ls for c in e.name))
    put(f, "xattr.name_nul", any(b"\0" in e.name for e in ls))
    put(f, "xattr.value_binary", any(b"\0" in e.value and max(e.value) > 127 for e in ls if len(e.value) < 4096))
    put(f, "xattr.empty_value", any(not e.value for e in ls))
    full = Counter((e.type & 0xFF, e.name) for e in ls)
    put(f, "xattr.repeated", any(v > 1 for v in full.values()))
    suffix = Counter(n for _, n in full)
    put(f, "xattr.same_suffix", max((v for v in suffix.values() if v > 1), default=None))
    names = sorted(suffix)
    put(f, "xattr.prefix_pair", any(b.startswith(a) and a for a, b in zip(names, names[1:])))
    put(f, "xattr.user_on_special", i.inode_type % 7 not in (1, 2) and any(e.type & 0xFF == 0 for e in ls))


def object_facts(r, files, i, path):
    img = r.img
    f = {"path": path}
    kind = (i.inode_type - 1) % 7 + 1
    put(f, "inode.number", i.inode_number)
    put(f, "inode.type", TYPE_WORDS[kind])
    put(f, "inode.kind", i.inode_type)
    put(f, "inode.extended", i.inode_type > 7)
    put(f, "inode.mode", i.mode)
    put(f, "inode.mode_type_bits", i.mode & ~0o7777 or None)
    ids = img.ids.entries
    for who, k in (("uid", i.uid), ("gid", i.guid)):
        put(f, f"inode.{who}_index", k)
        put(f, f"inode.{who}", ids[k].id if k < len(ids) else None)
    put(f, "inode.uid_index_last", i.uid == len(ids) - 1)
    put(f, "inode.mtime", i.mtime)
    put(f, "inode.nlink", getattr(i, "nlink", None))
    names = r.names[i.soff]
    put(f, "inode.names", len(names))
    put(f, "inode.other_names", [text_raw(x) for x in names if text_raw(x) != path][:16] if len(names) > 1 else None)
    put(f, "inode.orphan", i.soff not in r.path)
    put(f, "inode.root", r.root is not None and i.soff == r.root.soff)
    put(f, "inode.block", i.ref[0])
    put(f, "inode.offset", i.ref[1])
    put(f, "inode.bytes", i.nbytes)
    t = img.inode_table
    end = i.soff + i.nbytes
    put(f, "inode.crosses_block", crossing(t, i.soff, i.nbytes) > 1)
    put(f, "inode.header_split", crossing(t, i.soff, 16) > 1)
    b = t._block(end - 1)
    put(f, "inode.ends_block", end == b.soff + len(b.data) and end < t.length)
    put(f, "inode.number_above_count", i.inode_number > img.sb.inodes)
    put(f, "inode.number_twin", r.numbers[i.inode_number] > 1)
    e = r.entry_of.get(i.soff)
    if e is not None:
        put(f, "entry.type", e.type)
        put(f, "entry.type_wrong", e.type != kind)
        put(f, "entry.delta", e.inode_number)
        put(f, "entry.number", e.number)
        put(f, "entry.number_wrong", e.number != i.inode_number)
        put(f, "entry.offset", e.offset)
        put(f, "entry.name_bytes", len(e.name))
        put(f, "entry.name_nul", b"\0" in e.name)
        put(f, "entry.name_dots", e.name in (b".", b".."))
        put(f, "entry.name_backslash", b"\\" in e.name)
        put(f, "entry.name_dot_first", e.name[:1] == b"." and e.name not in (b".", b".."))
        put(f, "entry.name_space_end", e.name[-1:].isspace())
        if not all(32 <= c < 127 for c in e.name):
            put(f, "entry.name_hex", e.name[:300].hex())
            try:
                put(f, "entry.name_utf8", any(ord(c) > 127 for c in e.name.decode("utf-8")))
            except UnicodeDecodeError:
                put(f, "entry.name_invalid", True)
    if kind == 1:
        dir_facts(r, i, f)
    elif kind == 2:
        files.facts(i, f)
    elif kind == 3:
        symlink_facts(r, i, f)
    elif kind in (4, 5):
        put(f, "dev.rdev", i.rdev)
        put(f, "dev.major", i.rdev >> 8 & 0xFFF)
        put(f, "dev.minor", i.rdev & 0xFF | i.rdev >> 12 & 0xFFF00)
        put(f, "dev.old", i.rdev < 65536)
    xattr_facts(r, i, f)
    return f


def facts(disk):
    """The facts of one raw disk: {"volume", "objects": [{..., "path"}], "errors"}."""
    img, at, streamed = open_volume(str(disk))
    if img is None:
        return {"volume": {"squashfs:layout.disk_bytes": os.path.getsize(disk)}, "objects": [], "errors": ["no superblock"]}
    if img.sb.inode_table_start == NONE64:
        vol = volume_facts(type("Bare", (), {"img": img, "sq": parser(), "root": None})(), at, streamed)
        return {"volume": vol, "objects": [], "errors": img.errors}
    r = Reading(img)
    r.numbers = Counter(i.inode_number for i in img.inodes)
    r.id_uses = Counter(getattr(i, "xattr", NONE32) for i in img.inodes)
    r.every_name = {b"/"} | {p for ps in r.names.values() for p in ps}
    r.value_at = {e.val.soff: e for ls in r.lists.values() if isinstance(ls, list) for e in ls if not e.ool}
    r.dir_blocks = {b.start for b in img.dir_table.blocks}
    r.inode_starts = sorted(r.path)                            # of the inodes a name leads to
    r.listing_starts = sorted(d.soff for d in r.listing.values() if d.soff is not None)
    vol = volume_facts(r, at, streamed)
    files = Files(r, vol)
    paths = r.object_paths()
    objects = [object_facts(r, files, i, paths[i.soff]) for i in img.inodes]
    objects.sort(key=lambda o: (o["path"].startswith("<"), o["path"].encode("utf-8", "replace")))
    put(vol, "layout.errors", [e[:200] for e in img.errors[:20]])
    return {"volume": vol, "objects": objects, "errors": img.errors}


def readme_facts(vol):
    """The SquashFS part of a readme's generated facts paragraph, from the volume facts."""
    g = lambda k: vol.get("squashfs:" + k)  # noqa: E731
    if g("sb.magic") is None:
        return "No SquashFS superblock"
    out = f"SquashFS {g('sb.major')}.{g('sb.minor')}, {g('sb.compression')}, {g('sb.block_size')}-byte blocks, {g('sb.inodes')} inodes"
    if g("sb.offset"):
        out += f", superblock at byte {g('sb.offset')}"
    if g("fragtab.entries"):
        out += f", {g('fragtab.entries')} fragment block{'s' if g('fragtab.entries') != 1 else ''}"
    if g("export.entries"):
        out += ", an export table"
    if g("xattrtab.ids") is not None:
        out += f", {g('xattrtab.ids')} attribute list{'s' if g('xattrtab.ids') != 1 else ''}"
    return out


def facts_md():
    """catalog/squashfs/facts.md, generated from VOCABULARY (tally.py facts-md)."""
    rows = ["# SquashFS facts", "",
            "Generated by `tools/corpus/common/tally.py facts-md --fs squashfs` from `VOCABULARY` in "
            "`tools/corpus/common/tally_squashfs.py`; do not edit by hand.", "",
            "Every fact of a SquashFS tally (fixture.md section 8) is `squashfs:<structure>.<field>`. The case rules (`tally-rules.tsv`) are "
            "expressions over these facts. A name ending in `.` is a family: any name with that prefix. Scope `volume`: a fact of the "
            "volume; `object`: a fact of one inode, whose path is its first name in listing order (`<N>`, its number, for one no name leads "
            "to). Source `read`: a field of the disk; `computed`: the tally derives it from fields. A fact that does not hold is left out; "
            "a number is there also when it is 0, unless the text says otherwise.", "",
            "| Fact | Scope | Source | Meaning |", "|---|---|---|---|"]
    rows += [f"| `{n}` | {scope} | {src} | {meaning.replace('|', '/')} |" for n, scope, src, meaning in VOCABULARY]
    return "\n".join(rows) + "\n"
