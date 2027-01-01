"""XFS's part of the image tally (tally.py): read a volume's structures from the bytes of its disks (xfs_disk.py) and return its
facts. No dump tool is involved, so what a tool hides or prints differently (a wrong checksum, a dirty log's items, a stale superblock
counter) is seen as it lies on the disk; tests/fixture/test_tally_xfs.py compares the values with xfs_db's.

Facts are a volume dict and one dict per inode in use, each mapping a fact name to True (a tag), a number, a text, a list or an
object. VOCABULARY lists them; catalog/xfs/facts.md is generated from it (tally.py facts-md). The disk is not replayed: with a dirty log
the facts of the trees and inodes are the state before replay, and the log's own facts say what is still in it. An external log and a
realtime device are read with the image (SIBLING_FACTS). Not run by itself. Python 3.9+, standard library.
"""
import datetime
import struct

import xfs_disk as xd

CATALOG = "xfs"
TALLY_ROLES = ("image",)
SIBLING_FACTS = True
VOLUME_PREFIXES = ("xfs:sb.", "xfs:ag.", "xfs:agf.", "xfs:agi.", "xfs:agfl.", "xfs:bnobt.", "xfs:cntbt.", "xfs:inobt.", "xfs:finobt.",
                   "xfs:rmapbt.", "xfs:refcountbt.", "xfs:log.", "xfs:quota.", "xfs:rt.", "xfs:crc.")
# rules that hold where a checksum is wrong (tally.py checksums)
WRONG_CHECKSUMS = ("xfs:crc.bad", "xfs:log.torn_crc", "xfs:log.torn & !xfs:log.torn_crc", "xfs:log.tail_crc_bad", "xfs:log.rec.crc_bad & !xfs:log.tail_crc_bad")
OF_AN_INODE = ("inode", "dir", "dirleaf", "dirfree", "attr", "attrrmt", "symlink", "rtbitmap", "rtsummary", "dquot")


def checksum_path(entry, objects):
    """The path of the inode that an entry of xfs:crc.bad (`dir 131/0`) belongs to, or None."""
    kind, _, where = entry.partition(" ")
    ino = where.split("/")[0]
    return next((o["path"] for o in objects if str(o.get("xfs:inode.number")) == ino), None) if kind in OF_AN_INODE else None


BIG_LIST = 4096   # a list fact longer than this is cut, and its count is a fact of its own
ACL_TAGS = {1: "user_obj", 2: "named_user", 4: "group_obj", 8: "named_group", 0x10: "mask", 0x20: "other"}

VOCABULARY = [
    # the superblock
    ("xfs:sb.versionnum_bit.", "volume", "read", "a feature bit of sb_versionnum (attr, nlink, quota, align, dalign, logv2, sector, extflg, dirv2, borg, morebits)"),
    ("xfs:sb.features2_bit.", "volume", "read", "a bit of sb_features2 (lazysbcount, attr2, projid32, crc, ftype, ...), whether or not morebits makes it count"),
    ("xfs:sb.ro_compat.", "volume", "read", "a bit of sb_features_ro_compat (finobt, rmapbt, reflink, inobtcnt; unknown_0x<bit>)"),
    ("xfs:sb.incompat.", "volume", "read", "a bit of sb_features_incompat (ftype, spinodes, meta_uuid, bigtime, needsrepair, nrext64, exchrange, parent, metadir, zoned, zone_gaps; unknown_0x<bit>)"),
    ("xfs:sb.log_incompat.", "volume", "read", "a bit of sb_features_log_incompat (xattrs; unknown_0x<bit>)"),
    ("xfs:sb.compat.", "volume", "read", "a bit of sb_features_compat (unknown_0x<bit>)"),
    ("xfs:sb.qflag.", "volume", "read", "a bit of sb_qflags (uquota_acct, uquota_enfd, uquota_chkd, oquota_enfd, ...)"),
    ("xfs:sb.version", "volume", "read", "the low four bits of sb_versionnum: 4 or 5"),
    ("xfs:sb.label_bytes", "volume", "computed", "bytes of sb_fname before the first NUL"),
    ("xfs:sb.label_not_ascii", "volume", "computed", "sb_fname holds a byte outside 0x20-0x7e"),
    ("xfs:sb.uuid_nil", "volume", "computed", "sb_uuid is all zero"),
    ("xfs:sb.agblocks_power_of_two", "volume", "computed", "sb_agblocks is a power of two"),
    ("xfs:sb.last_ag_blocks", "volume", "computed", "blocks of the last AG"),
    ("xfs:sb.last_ag_short", "volume", "computed", "the last AG is shorter than sb_agblocks"),
    ("xfs:sb.log_ag", "volume", "computed", "the AG that holds the internal log"),
    ("xfs:sb.features2_words", "volume", "computed", "sb_bad_features2 against sb_features2: equal, zero (bad is zero, features2 is not), only-bad (features2 is zero) or different"),
    ("xfs:sb.agblocks_exact", "volume", "computed", "sb_dblocks is a multiple of sb_agblocks"),
    ("xfs:sb.fdblocks_off", "volume", "computed", "sb_fdblocks differs from the free space the AG headers count (lazy counters, no clean unmount)"),
    ("xfs:sb.rextsize_bytes", "volume", "computed", "sb_rextsize in bytes"),
    ("xfs:sb.rextsize_power_of_two", "volume", "computed", "sb_rextsize is a power of two"),
    ("xfs:sb.rt_tail_blocks", "volume", "computed", "realtime blocks after the last whole realtime extent"),
    ("xfs:sb.rgblocks_power_of_two", "volume", "computed", "sb_rgextents * sb_rextsize is a power of two"),
    ("xfs:sb.last_rtgroup_short", "volume", "computed", "sb_rextents is not a multiple of sb_rgextents"),
    ("xfs:sb.rootino_first", "volume", "computed", "sb_rootino is the first inode of the first chunk of AG 0"),
    ("xfs:sb.rootino_unaligned", "volume", "computed", "sb_unit is set, and the root inode's block is not a multiple of it"),
    ("xfs:sb.device_longer", "volume", "computed", "bytes of the image behind the last block of the file system"),
    ("xfs:sb.metadirino_after_root", "volume", "computed", "sb_metadirino is sb_rootino + 1"),
    ("xfs:sb.tail_zero", "volume", "computed", "the superblock sector is zero after the structure"),
    ("xfs:sb.", "volume", "read", "every other field of the primary superblock by its name without sb_ (xfs:sb.agcount): a number, a UUID or a text; v4: the v5 words are absent"),
    # allocation groups
    ("xfs:ag.headers", "volume", "read", "per AG the fields of AGF and AGI that count (length, freeblks, longest, flcount, flfirst, fllast, btreeblks, roots and levels, icount, freecount, unlinked buckets)"),
    ("xfs:ag.secondary_count", "volume", "read", "readable secondary superblocks"),
    ("xfs:ag.secondary_stale_counters", "volume", "computed", "a secondary superblock's icount, ifree or fdblocks differs from the primary's"),
    ("xfs:ag.secondary_inprogress", "volume", "read", "a secondary superblock has sb_inprogress set"),
    ("xfs:ag.secondary_differs", "volume", "computed", "names of the other fields in which a secondary superblock differs from the primary"),
    ("xfs:agf.", "volume", "computed", "over all AGFs: <field>_max and <field>_min (freeblks, longest, flcount, btreeblks, bno_level, cnt_level, rmap_level, refcount_level, rmap_blocks, refcount_blocks); tags: fl_wrapped (fllast < flfirst), fl_empty, fl_full, fl_ring_one_less (the list wraps and flcount fits a ring of one slot less, the older 64-bit padded header), fl_stale_slots (a slot outside the ring holds a block number), full_ag (freeblks 0), levels_differ (bno_level != cnt_level), spare_nonzero, longest_ok (longest is the last cntbt record's length in every AG), freeblks_ok (freeblks is the sum of the bnobt in every AG), free_to_ag_end (a free extent ends at the AG's end), free_after_roots"),
    ("xfs:agi.", "volume", "computed", "over all AGIs: level_max, free_level_max, iblocks_max, fblocks_max, count_max, freecount_max; unlinked_inodes (inodes on the unlinked lists), unlinked_buckets (buckets in use), unlinked_chain_max (the longest list)"),
    ("xfs:agfl.slots", "volume", "read", "block number slots of an AGFL sector"),
    ("xfs:bnobt.", "volume", "computed", "over all AGs: levels_max, blocks, records, leaf_full (a leaf with every record slot used), empty_root (no records)"),
    ("xfs:cntbt.", "volume", "computed", "as xfs:bnobt."),
    ("xfs:inobt.", "volume", "computed", "as xfs:bnobt.; and chunks, sparse_chunks, holemasks (the hole masks found, hex), holemask.<mask> (one of them), chunk_full, chunk_one_used, chunk_free (all 64 free), last_of_ag (a chunk ends at the AG's last inode); of the free inode slots: free_slots, free_slot_versions, free_slot_extsize (one keeps di_extsize or di_cowextsize), free_slot_untouched (v3 with di_changecount, di_lsn and di_pad2 zero)"),
    ("xfs:finobt.", "volume", "computed", "as xfs:bnobt."),
    ("xfs:rmapbt.owner.", "volume", "computed", "an rmap record with this owner: fs, log, ag, inobt, inodes, refc, cow or inode (an inode number)"),
    ("xfs:rmapbt.", "volume", "computed", "as xfs:bnobt.; and tags attr_fork, bmbt_block, attr_bmbt (both), unwritten, one_block, many_owners (two records with one startblock), offset_max (a range that ends at 2^54-1 or 2^54), overlap (a record inside an earlier one's range), short_last_ag, fs_at_zero, inobt_root_blocks (length of the first inobt record), key_attr_fork, key_bmbt_block, key_unwritten (flags in node keys), root_min (the lowest agf_rmap_root)"),
    ("xfs:refcountbt.", "volume", "computed", "as xfs:bnobt.; and shared (records in the shared domain), cow (records in the CoW domain), refcount_max, one_block, adjacent (two touching records with different counts), to_ag_end, root_min, one_leaf (a tree of one level)"),
    # the log
    ("xfs:log.external", "volume", "read", "the log is on its own device (sb_logstart 0)"),
    ("xfs:log.state", "volume", "computed", "clean (the last record is an unmount record), dirty, zeroed (every block's cycle is 0, or block 0's: Linux reads no further) or no-record"),
    ("xfs:log.first_block_zero", "volume", "computed", "block 0 has cycle 0 while other blocks are written: the driver takes the log for totally zeroed and replays nothing"),
    ("xfs:log.max_cycle", "volume", "computed", "a block carries cycle 0xFFFFFFFF, the last before the cycle number wraps to 0"),
    ("xfs:log.blocks", "volume", "read", "the log's size in 512-byte blocks"),
    ("xfs:log.head", "volume", "computed", "the head: the 512-byte block after the last good record"),
    ("xfs:log.tail", "volume", "read", "the tail: the block h_tail_lsn of the last good record names (clean: the head)"),
    ("xfs:log.head_cycle", "volume", "computed", "the cycle at the head"),
    ("xfs:log.tail_cycle", "volume", "read", "the cycle of the tail"),
    ("xfs:log.active_records", "volume", "computed", "records between tail and head"),
    ("xfs:log.stale_records", "volume", "computed", "record headers elsewhere in the log"),
    ("xfs:log.", "volume", "computed", "tags and numbers of the log as it lies, over the records from tail to head: wrapped (the head is in a later cycle than the tail), head_at_start (the head is block 0), same_cycle (first and last block carry one cycle), hole (blocks of another cycle between), record_wraps (a record runs over the log's end), torn (records at the head that are incomplete or fail their CRC), torn_crc, torn_commit (one of them holds a commit operation), stale_cycles (blocks past the head carry an older cycle), fresh (nothing but mkfs's record at block 0), one_record, written_blocks, tail_crc_bad"),
    ("xfs:log.rec.", "volume", "read", "record header fields: version, fmt, size_max, size_min, len_max, len_min, header_blocks_max, num_logops_max, fs_uuid_null, uuid_is_sb, prev_block_none, prev_block_used, tail_is_self, crc_ok, crc_zero, crc_other_size, crc_bad, crc_unmount (the kind of the unmount record's), reserved_nonzero, ops_mismatch (h_num_logops is not the number of operations: one it counts is missing, or a further one of the record's transactions follows), unmount_magic, unmount_len_zero (the unmount op holds its 8 bytes with oh_len 0), len_above_size (h_size 0, in a version 1 record, is 32 KiB), padded (h_len a multiple of the log stripe or sector unit above 512), sizes"),
    ("xfs:log.op.", "volume", "read", "operation header flags seen (start, commit, continue, was_cont, end, unmount) with their counts, and tags res2, commit_end, middle_piece (CONTINUE and WAS_CONT together), empty (oh_len 0), orphan (no transaction), header_split, unmount_inside"),
    ("xfs:log.tx.", "volume", "computed", "transactions: committed, uncommitted, records_max (records one spans), items_max, regions_max, empty (a header and no items), types (th_type values), interleaved, header_type_checkpoint, mixed (buffer, inode and other items in one), after (transactions after the one of the superblock)"),
    ("xfs:log.item.", "volume", "read", "items of committed transactions by type (buf, inode, dquot, icreate, efi, efd, rui, rud, cui, cud, bui, bud, attri, attrd, xmi, xmd, quotaoff, the _rt types): how many"),
    ("xfs:log.open.", "volume", "computed", "intents without their done item before the head, by type: how many"),
    ("xfs:log.done.", "volume", "computed", "intents whose done item is in the log, by type: how many"),
    ("xfs:log.buf.", "volume", "read", "buffer items: flag.<inode_buf, cancel, udquot_buf, pdquot_buf, gdquot_buf>, type.<XFS_BLFT name, lowercase>, map_size_max, chunks_max, runs_max, regions_max, len_max, whole_block, whole_4k, one_chunk, partial, split (a region over two records), relogged (one block in several transactions), cancelled_earlier (an earlier item of a block cancelled later), cancel_twice, cancels, disk_newer and disk_older (the block on disk has an LSN at or after, or before, the transaction's), other_uuid, sb_raises_<dblocks, agcount, rblocks, rextents, rgcount> (a logged superblock has more than the one on disk)"),
    ("xfs:log.inode.", "volume", "read", "inode items: field.<core, ddata, dext, dbroot, dev, adata, aext, abroot, downer, aowner, timestamp, iversion>, nregs_max, version.<2, 3>, bigtime, legacy_time, nrext64, small_counters, metadata, layout32, only_core, relogged, disk_newer, disk_older, flushiter_lower, flushiter_equal_or_higher, attr_only, dbroot_<metatype> (the logged B-tree root of a metadata file: rtrmap, rtrefcount), boffset_max, cluster_cancelled, dm_fields, uuid_is_meta"),
    ("xfs:log.efi.", "volume", "read", "EFI items: extents_max, extents_min, layout32, split"),
    ("xfs:log.rui.", "volume", "read", "RUI items: extents_max; op.<1-8>; attr_fork, bmbt_block, unwritten, non_inode"),
    ("xfs:log.cui.", "volume", "read", "CUI items: extents_max; op.<1 increase, 2 decrease, 3 alloc_cow, 4 free_cow>"),
    ("xfs:log.bui.", "volume", "read", "BUI items: extents_max; op.<1 map, 2 unmap>; attr_fork, unwritten, realtime"),
    ("xfs:log.attri.", "volume", "read", "ATTRI items: op.<1 set, 2 remove, 3 replace, 4-6 the parent pointer forms>, name_max, value_max, ns.<user, root, secure, parent>"),
    ("xfs:log.xmi.", "volume", "read", "XMI items: flag.<1, 2, 4, 8, 16>, flags (the combinations found)"),
    ("xfs:log.dquot.", "volume", "read", "dquot items: type.<user, project, group>, bigtime, nonroot, disk_newer"),
    ("xfs:log.icreate.", "volume", "read", "icreate items: count_max, count_min, isize, cancelled (a cluster of its chunk is cancelled later in the log), cancelled_reused (the last logged data fork of a regular file, later than the icreate, maps a written extent into such a chunk: initialising the chunk would overwrite file data that the replay does not write)"),
    ("xfs:log.quotaoff.flags", "volume", "read", "qf_flags of the quotaoff items"),
    # quota
    ("xfs:quota.user.", "volume", "computed", "the user quota file: inode, extents, blocks, format, levels, dquots (records in use), ids (the first 64 ids in use), records (the first 16: the id and its fields that are not zero, as stored, for no mounted view has them), id_max, limits, no_limits (counts without limits), over_soft, over_hard, btimer, itimer, bigtime (a dquot with the BIGTIME bit), legacy_nonroot (a non-root dquot without it), rt (realtime limit or count), warns, root_limits, root_timers, lsn, pad_nonzero, hole_at_zero, holes, max_counter, no_blocks"),
    ("xfs:quota.group.", "volume", "computed", "as xfs:quota.user. for the group quota file"),
    ("xfs:quota.project.", "volume", "computed", "as xfs:quota.user. for the project quota file"),
    ("xfs:quota.per_block", "volume", "computed", "dquots a block holds"),
    ("xfs:quota.metadir", "volume", "computed", "the quota files are in the metadata directory"),
    ("xfs:quota.none", "volume", "computed", "the volume has no quota file"),
    # realtime
    ("xfs:rt.device", "volume", "computed", "where the realtime section is: none, external or internal"),
    ("xfs:rt.sb.", "volume", "read", "the realtime superblock: magic_ok, crc_ok, label, label_matches, uuid, meta_uuid, uuid_matches, meta_uuid_matches, pad"),
    ("xfs:rt.groups", "volume", "computed", "per realtime group: the inode numbers of its bitmap, summary, rmap and refcount files"),
    ("xfs:rt.dir_form", "volume", "read", "the form of the rtgroups directory: short, block, ..."),
    ("xfs:rt.", "volume", "computed", "the realtime bitmap: bitmap_blocks (of the classic file or the largest group's), bitmap_free (free extents), bitmap_full (none free), bitmap_all_free, bitmap_partial_word (the last word is not used whole), bitmap_word_crossing, bitmap_block_crossing (a free run over the boundary), bitmap_header (blocks start with an rtbuf header), bitmap_btree (a bitmap file in B-tree format); the realtime summary: summary_blocks, summary_header, summary_nonzero, summary_zero"),
    ("xfs:rt.frextents_off", "volume", "computed", "sb_frextents differs from the bitmap's free extents"),
    ("xfs:rt.rmap.", "volume", "computed", "realtime rmap trees: levels_max, records, root_empty (a root without records), in_inode (records in the inode root), owner_fs (the rt superblock's record), written, unwritten, shared (two owners of one block), cow"),
    ("xfs:rt.refcount.", "volume", "computed", "realtime refcount trees: levels_max, records, root_empty, in_inode, shared, cow, refcount_max"),
    # checksums
    ("xfs:crc.checked", "volume", "computed", "v5 structures whose checksum was computed"),
    ("xfs:lsn.ahead", "volume", "computed", "the structures, named as in xfs:crc.bad, whose LSN lies ahead of the head of the log: a mount that reads the log refuses them, one with norecovery does not"),
    ("xfs:crc.bad", "volume", "computed", "the structures whose checksum is wrong: `agf 0`, `inode 131`, `bnobt 1/4`, `dir 128/0`"),
    # inodes
    ("xfs:inode.number", "object", "read", "the inode number"),
    ("xfs:inode.type", "object", "read", "file, dir, symlink, chardev, blockdev, fifo, socket or other (di_mode)"),
    ("xfs:inode.flag.", "object", "read", "a bit of di_flags (realtime, prealloc, newrtbm, immutable, append, sync, noatime, nodump, rtinherit, projinherit, nosymlinks, extsize, extszinherit, nodefrag, filestream)"),
    ("xfs:inode.flag2.", "object", "read", "a bit of di_flags2 (dax, reflink, cowextsize, bigtime, nrext64, metadata)"),
    ("xfs:inode.metapath", "object", "computed", "the path of a metadata inode under the metadata directory"),
    ("xfs:inode.role", "object", "computed", "root, metadir, rbitmap, rsummary, user_quota, group_quota or project_quota: the superblock names the inode"),
    ("xfs:inode.internal", "object", "computed", "the file system's own inode: under the metadata directory, or the bitmap, summary or a quota file the superblock names"),
    ("xfs:inode.names", "object", "computed", "directory entries that name the inode"),
    ("xfs:inode.ag", "object", "computed", "the AG of the inode"),
    ("xfs:inode.last_of_volume", "object", "computed", "the inode is in the last AG"),
    ("xfs:inode.rdev", "object", "read", "the device number: `major:minor` (the 32-bit word's upper 14 and lower 18 bits)"),
    ("xfs:inode.rdev_big", "object", "computed", "a major or minor above 255"),
    ("xfs:inode.setid", "object", "computed", "a setuid, setgid or sticky bit is set"),
    ("xfs:inode.crc_ok", "object", "computed", "the v3 inode's checksum is right"),
    ("xfs:inode.links_ok", "object", "computed", "di_nlink is what the directories give (names; a directory: 2 plus its subdirectories)"),
    ("xfs:inode.atime", "object", "read", "di_atime as ISO 8601 UTC with nanoseconds"),
    ("xfs:inode.mtime", "object", "read", "di_mtime"),
    ("xfs:inode.ctime", "object", "read", "di_ctime"),
    ("xfs:inode.crtime", "object", "read", "di_crtime (v3)"),
    ("xfs:inode.time_edge", "object", "computed", "a timestamp whose stored seconds are the lowest, -1, 0 or the highest of its form: min, minus_one, zero, max"),
    ("xfs:inode.nlink_pinned", "object", "computed", "di_nlink is 0xffffffff"),
    ("xfs:inode.", "object", "read", "the other fields of the inode core without di_: mode, version, format and aformat (dev, local, extents, btree, meta_btree), metatype (dir, usrquota, ..., rtrefcount), uid, gid, nlink, projid, size, nblocks, extsize, cowextsize, used_blocks, nextents, anextents, forkoff, generation, changecount, lsn, flushiter (v2), v3_flushiter (the same two bytes of a v3 inode without NREXT64, when not zero: Linux 3.10 counted there), next_unlinked (when set), dmevmask, dmstate, uuid; onlink (v1)"),
    # the data fork
    ("xfs:data.extents", "object", "read", "the data fork's extent records: [file block, start block, blocks, unwritten]"),
    ("xfs:data.", "object", "computed", "the data fork: count (records), written, unwritten, mixed (a written and an unwritten record touch), split_prealloc (unwritten, written, unwritten in a row), rt_extent_split (realtime: a record that ends inside a realtime extent, the next of the other kind right behind it), hole_start, hole_middle, hole_end, all_hole (size without extents), beyond_eof (blocks past the size), max_blocks (the longest record), startoff_max, startblock_max, ags (AGs it lies in), high_ag (an extent outside AG 0), room (records the fork can hold), full (count equals room), levels (B-tree levels with the root), btree_blocks, leaves, leaf_full, leaf_one_record (one of several leaves holds one record), root_records, root_full, shared (blocks with a refcount above 1), partly_shared, shared_unwritten, rt_group_max, fork_bytes, last_rt_extent, rt_block_crossing"),
    # directories
    ("xfs:dir.form", "object", "read", "short, block, leaf or node"),
    ("xfs:dir.ftype.", "object", "read", "a file type byte among the entries: file, dir, chardev, blockdev, fifo, socket, symlink, whiteout"),
    ("xfs:dir.", "object", "computed", "directories: entries, ftype_ok (every type byte matches the inode it names), no_ftype, ftype_unannounced (short form: the entries have type bytes and no feature bit says so), i8count and ino_width (short form), room (bytes left in the fork), offset_gaps, order_is_not_hash, parent, parent_self, parent_high, name_min, name_max, name_high (bytes above 0x7f), name_latin1_upper, name_ff, name_space, name_dot, case_twins (two names that differ only in the case of ASCII letters), lost_found_file (a regular file lost+found in the root), inumber_high (above 32 bits), inumber_ffffffff, hash_dups, hash_lengths (name lengths 1, 2, 3, 4 and above all present), stale, unused, unused_max (in one data block), bestfree_empty, only_dots, empty_block, data_blocks, leaf_blocks, free_blocks, node_blocks, node_levels, hole, dirblk_blocks (file system blocks of a directory block), dirblk_split, leaf_entries, remnants (bytes past an empty short form), subdirs, leaf_full, block_full, free_first_db"),
    # attributes
    ("xfs:xattr.form", "object", "read", "none, short, leaf, node or empty (extents format without extents)"),
    ("xfs:xattr.ns.", "object", "read", "an attribute's namespace: user, root, secure or parent"),
    ("xfs:xattr.names", "object", "read", "the attributes: name with the prefix the driver shows (user., trusted., security.; system.posix_acl_*; parent pointers apart), value length"),
    ("xfs:xattr.", "object", "computed", "attributes: count (without parent pointers), local, remote, local_root, local_secure, remote_root, remote_secure, zero_value, name_min, name_max, value_min, value_max, max_entry (a 255-byte name and value), two_namespaces (a name in two), name_high, name_slash, name_system (a user attribute called system.*), value_nul, incomplete, incomplete_twin (an unfinished one and a whole one of one name), holes, hash_dups, levels, leaves, nodes, one_child_node, extents, blocks, remote_blocks_max, remote_exact (a value that fills its last block), remote_over (one byte into a new block), remote_pieces_max, remote_empty, order_is_not_hash, totsize, slack (bytes of the fork after the short form), padding, prop_autofsck (the value), empty_leaf, free_regions_many, near_local_max"),
    ("xfs:acl.", "object", "computed", "SGI_ACL_FILE and SGI_ACL_DEFAULT: access, default, entries, canonical_order, and tags user_obj, named_user, group_obj, named_group, mask, other, all_perms (the entries have every ae_perm from 0 to 7), perm_high (one above 7), pad_nonzero (ae_pad)"),
    ("xfs:pptr.", "object", "computed", "parent pointers: count, name_min, name_max, name_high, name_upper, parents (distinct), same_parent (two from one directory), same_name (one name from two directories), parent_high (p_ino above 32 bits), match (every pointer is a directory entry of that parent and the counts agree), none, form"),
    ("xfs:symlink.", "object", "computed", "symbolic links: form (local or remote), target_bytes, blocks, extents, room (bytes left in the fork), absolute, dots, not_utf8, target (text), one_byte, small_remote (it would fit the inode)"),
]
# XFS_BIGTIME_TIME_MAX (xfs_format.h): the largest seconds count, from 1901, a big timestamp takes
BIGTIME_MAX = ((1 << 64) - 1) // 10 ** 9 & ~3


def iso_ns(ns):
    s, f = divmod(ns, 10 ** 9)
    t = datetime.datetime(1970, 1, 1, tzinfo=datetime.timezone.utc) + datetime.timedelta(seconds=s)
    return f"{t.year:04d}-{t.month:02d}-{t.day:02d}T{t.hour:02d}:{t.minute:02d}:{t.second:02d}.{f:09d}Z"


def pow2(n):
    return n > 0 and not n & (n - 1)


def put(d, prefix, **kv):
    """Set facts, leaving out None and False."""
    for k, v in kv.items():
        if v is not None and v is not False:
            d[prefix + k] = v


# ---- the superblock and the AGs -----------------------------------------------------------------------------------------------------

V5_ONLY = ("features_compat", "features_ro_compat", "features_incompat", "features_log_incompat", "crc", "spino_align", "pquotino",
           "lsn", "meta_uuid", "metadirino", "rgcount", "rgextents", "rgblklog", "rtstart", "rtreserved")


def superblock(vol, f):
    s, p = vol.sb, "xfs:sb."
    for k, v in s.items():
        if k in ("pad", "fname", "crc") or (k in V5_ONLY and not vol.v5):
            continue
        f[p + k] = v
    raw = vol.sbbuf[xd.SB["fname"][0]:][:12]
    f[p + "fname"] = s["fname"]
    f[p + "version"] = vol.version
    for family, word, names in (("versionnum_bit.", s["versionnum"] & 0xFFF0, xd.VERSION_BITS),
                                ("features2_bit.", s["features2"], xd.FEATURES2), ("qflag.", s["qflags"], xd.QFLAGS)):
        for n in xd.bit_names(word, names):
            f[p + family + n] = True
    if vol.v5:
        for family, word, names in (("ro_compat.", "features_ro_compat", xd.RO_COMPAT), ("incompat.", "features_incompat", xd.INCOMPAT),
                                    ("log_incompat.", "features_log_incompat", xd.LOG_INCOMPAT), ("compat.", "features_compat", [])):
            for n in xd.bit_names(s[word], names):
                f[p + family + n] = True
    last = s["dblocks"] - (s["agcount"] - 1) * s["agblocks"]
    f2, bad = s["features2"], s["bad_features2"]
    text = raw.split(b"\0", 1)[0]
    f[p + "label_bytes"] = len(text)
    f[p + "last_ag_blocks"] = last
    if s["versionnum"] & 0x8000 or f2 or bad:
        f[p + "features2_words"] = "equal" if f2 == bad else "zero" if not bad else "only-bad" if not f2 else "different"
    put(f, p, label_not_ascii=any(b < 0x20 or b > 0x7E for b in text), uuid_nil=s["uuid"].replace("-", "") == "0" * 32,
        agblocks_power_of_two=pow2(s["agblocks"]), last_ag_short=last < s["agblocks"], agblocks_exact=last == s["agblocks"])
    if s["logstart"]:
        f[p + "log_ag"] = s["logstart"] >> s["agblklog"]
    size = 264 if vol.v5 and not vol.metadir else 304 if vol.v5 else 208
    if vol.ss > 512:
        put(f, p, tail_zero=not any(vol.disk.read(size, vol.ss - size)))
    if s["rblocks"]:
        rx = s["rextsize"]
        f[p + "rextsize_bytes"] = rx * vol.bs
        put(f, p, rextsize_power_of_two=pow2(rx), rt_tail_blocks=(s["rblocks"] % rx if rx else 0) or None)
        if vol.metadir and s["rgextents"]:
            put(f, p, rgblocks_power_of_two=pow2(s["rgextents"] * rx), last_rtgroup_short=s["rextents"] % s["rgextents"] != 0)
    put(f, p, metadirino_after_root=vol.metadir and s["metadirino"] == s["rootino"] + 1)


def tree_facts(f, prefix, infos):
    infos = [i for i in infos if i and i["blocks"]]
    if not infos:
        return
    f[prefix + "levels_max"] = max(i["levels"] for i in infos)
    f[prefix + "blocks"] = sum(i["blocks"] for i in infos)
    f[prefix + "records"] = sum(i["records"] for i in infos)
    put(f, prefix, leaf_full=any(i["max_leaf"] == i["capacity"] for i in infos), empty_root=any(not i["records"] for i in infos))


def walk(vol, ag, root, levels, tree):
    recs, info = vol.walk_short(ag, root, levels, tree)
    info["records"] = len(recs)
    return recs, info


def ags(vol, f):
    """The AG headers and per-AG trees; returns {ag: refcount records} for the shared extents of the inodes."""
    s = vol.sb
    vol.read_ags()
    heads, trees, refs = [], {t: [] for t in ("bnobt", "cntbt", "inobt", "finobt", "rmapbt", "refcountbt")}, {}
    last_blocks = f["xfs:sb.last_ag_blocks"]
    ok_longest, ok_free, slots = True, True, 0
    rm, rc = {}, {}
    free_total = 0
    for ag in range(s["agcount"]):
        agf, agi, agfl = vol.agfs[ag], vol.agis[ag], vol.agfls[ag]
        length = last_blocks if ag == s["agcount"] - 1 else s["agblocks"]
        h = {"ag": ag}
        if agf:
            for k in ("length", "freeblks", "longest", "flcount", "flfirst", "fllast", "btreeblks", "bno_root", "cnt_root", "bno_level",
                      "cnt_level"):
                h[k] = agf[k]
            free_total += agf["freeblks"] + agf["flcount"] + agf["btreeblks"]
            bno, i1 = walk(vol, ag, agf["bno_root"], agf["bno_level"], "bnobt")
            cnt, i2 = walk(vol, ag, agf["cnt_root"], agf["cnt_level"], "cntbt")
            trees["bnobt"].append(i1)
            trees["cntbt"].append(i2)
            free = [struct.unpack(">II", r) for r in bno]
            ok_free &= sum(c for _, c in free) == agf["freeblks"]
            ok_longest &= (struct.unpack(">II", cnt[-1])[1] if cnt else 0) == agf["longest"]
            put(f, "xfs:agf.", full_ag=True if not agf["freeblks"] else None, levels_differ=agf["bno_level"] != agf["cnt_level"],
                spare_nonzero=(any(agf["spare64"]) or bool(agf["spare2"])) and vol.v5, free_to_ag_end=any(a + c == length for a, c in free))
            used = [r for r in (agf["bno_root"], agf["cnt_root"]) if r] + ([agf["rmap_root"], agf["refcount_root"]] if vol.v5 else [])
            if agfl:
                n = slots = len(agfl["slots"])
                ring = {(agf["flfirst"] + i) % n for i in range(agf["flcount"])} if agf["flfirst"] < n else set()
                put(f, "xfs:agf.", fl_wrapped=agf["flcount"] > 0 and agf["fllast"] < agf["flfirst"], fl_empty=not agf["flcount"],
                    fl_full=agf["flcount"] == n,
                    fl_ring_one_less=agf["fllast"] < agf["flfirst"] and agf["flcount"] == agf["fllast"] - agf["flfirst"] + n,
                    fl_stale_slots=any(b not in (xd.NULL32, 0) for i, b in enumerate(agfl["slots"]) if i not in ring))
                top = max([b for i, b in enumerate(agfl["slots"]) if i in ring and b < s["agblocks"]] + used)
                put(f, "xfs:agf.", free_after_roots=any(a == top + 1 for a, _ in free))
            if "rmapbt" in vol.ro:
                h.update(rmap_root=agf["rmap_root"], rmap_level=agf["rmap_level"], rmap_blocks=agf["rmap_blocks"])
                recs, info = walk(vol, ag, agf["rmap_root"], agf["rmap_level"], "rmapbt")
                trees["rmapbt"].append(info)
                rmap(vol, f, ag, agf, recs, info, length, rm)
            if "reflink" in vol.ro:
                h.update(refcount_root=agf["refcount_root"], refcount_level=agf["refcount_level"],
                         refcount_blocks=agf["refcount_blocks"])
                recs, info = walk(vol, ag, agf["refcount_root"], agf["refcount_level"], "refcountbt")
                trees["refcountbt"].append(info)
                refs[ag] = [struct.unpack(">III", r) for r in recs]
                refcount(f, "xfs:refcountbt.", refs[ag], length, rc)
                put(f, "xfs:refcountbt.", one_leaf=agf["refcount_level"] == 1)
                f["xfs:refcountbt.root_min"] = min(f.get("xfs:refcountbt.root_min", xd.NULL32), agf["refcount_root"])
        if agi:
            h.update(icount=agi["count"], ifreecount=agi["freecount"], ino_root=agi["root"], ino_level=agi["level"])
            buckets = {str(i): v for i, v in enumerate(agi["unlinked"]) if v != xd.NULL32}
            if buckets:
                h["unlinked"] = buckets
            if "finobt" in vol.ro:
                h.update(free_root=agi["free_root"], free_level=agi["free_level"])
                recs, info = walk(vol, ag, agi["free_root"], agi["free_level"], "finobt")
                trees["finobt"].append(info)
            if "inobtcnt" in vol.ro:
                h.update(iblocks=agi["iblocks"], fblocks=agi["fblocks"])
        heads.append(h)
    f["xfs:ag.headers"] = heads[:BIG_LIST]
    f["xfs:agfl.slots"] = slots
    for name in ("freeblks", "longest", "flcount", "btreeblks", "bno_level", "cnt_level", "rmap_level", "refcount_level", "rmap_blocks",
                 "refcount_blocks"):
        got = [h[name] for h in heads if name in h]
        if got:
            f[f"xfs:agf.{name}_max"], f[f"xfs:agf.{name}_min"] = max(got), min(got)
    for name, key in (("level", "ino_level"), ("free_level", "free_level"), ("iblocks", "iblocks"), ("fblocks", "fblocks"),
                      ("count", "icount"), ("freecount", "ifreecount")):
        got = [h[key] for h in heads if key in h]
        if got:
            f[f"xfs:agi.{name}_max"] = max(got)
    put(f, "xfs:agf.", longest_ok=ok_longest, freeblks_ok=ok_free)
    put(f, "xfs:sb.", fdblocks_off=free_total != s["fdblocks"])
    for t, infos in trees.items():
        if t != "inobt":
            tree_facts(f, f"xfs:{t}.", infos)
    good = [x for x in vol.secondaries if x]
    f["xfs:ag.secondary_count"] = len(good)
    counters = ("icount", "ifree", "fdblocks", "frextents")
    put(f, "xfs:ag.", secondary_stale_counters=any(x[c] != s[c] for x in good for c in counters))
    # fields the driver writes only in the primary: the counters, the log words and the checksum
    skip = counters + ("crc", "lsn", "crc_ok", "features_log_incompat", "inprogress", "pad")
    differs = sorted({k for x in good for k in s if k not in skip and x[k] != s[k]})
    put(f, "xfs:ag.", secondary_differs=differs or None, secondary_inprogress=any(x["inprogress"] for x in good))
    return refs


def rmap(vol, f, ag, agf, recs, info, length, seen):
    p, prev, high = "xfs:rmapbt.", None, 0
    f[p + "root_min"] = min(f.get(p + "root_min", xd.NULL32), agf["rmap_root"])
    for r in recs:
        start, blocks, owner, off = struct.unpack(">IIQQ", r)
        so = owner - (1 << 64) if owner >> 63 else owner
        name = xd.RMAP_OWNERS.get(so, "inode" if so >= 0 else "other")
        f[p + "owner." + name] = True
        attr, bmbt, unw = off >> 63, off >> 62 & 1, off >> 61 & 1
        o = off & ((1 << 54) - 1)
        put(f, p, attr_fork=bool(attr), bmbt_block=bool(bmbt), attr_bmbt=bool(attr and bmbt), unwritten=bool(unw), one_block=blocks == 1,
            many_owners=prev is not None and prev == start, offset_max=name == "inode" and o + blocks >= (1 << 54) - 1, overlap=start < high,
            short_last_ag=ag == vol.sb["agcount"] - 1 and length < vol.sb["agblocks"], fs_at_zero=name == "fs" and start == 0)
        if name == "inobt" and p + "inobt_root_blocks" not in f:
            f[p + "inobt_root_blocks"] = blocks
        prev, high = start, max(high, start + blocks)
    if info["levels"] > 1 and info["blocks"]:
        for bno in info["addrs"]:
            buf = vol.disk.read(vol.ag_base(ag) + bno * vol.bs, vol.bs)
            if xd.be(buf, 4, 2):
                for i in range(xd.be(buf, 6, 2)):
                    k = 56 + i * 40
                    for at in (k + 12, k + 32):   # the low key's and the high key's rm_offset
                        v = xd.be(buf, at, 8)
                        put(f, p, key_attr_fork=bool(v >> 63), key_bmbt_block=bool(v >> 62 & 1), key_unwritten=bool(v >> 61 & 1))


def refcount(f, p, recs, length, state):
    prev = None
    for start, blocks, n in recs:
        cow = bool(start >> 31)
        key = "cow" if cow else "shared"
        f[p + key] = f.get(p + key, 0) + 1
        f[p + "refcount_max"] = max(f.get(p + "refcount_max", 0), n)
        put(f, p, one_block=blocks == 1, adjacent=prev is not None and prev[0] == start and prev[1] != n,
            to_ag_end=not cow and length is not None and start + blocks == length)
        prev = (start + blocks, n)


# ---- inodes -------------------------------------------------------------------------------------------------------------------------

def inode_numbers(vol, f):
    """Every allocated inode number, and the facts of the inode trees and the free slots."""
    s, out, infos, p = vol.sb, [], [], "xfs:inobt."
    shift, masks, versions, chunks = s["agblklog"] + s["inopblog"], set(), set(), 0
    free_slots, first = 0, None
    for ag in range(s["agcount"]):
        recs, info = vol.inode_chunks(ag)
        if info is None:
            continue
        info["records"] = len(recs)
        infos.append(info)
        length = f["xfs:sb.last_ag_blocks"] if ag == s["agcount"] - 1 else s["agblocks"]
        for start, hole, count, nfree, free in recs:
            if first is None and ag == 0:
                first = start
            chunks += 1
            if hole:
                f[p + "sparse_chunks"] = f.get(p + "sparse_chunks", 0) + 1
            masks.add(f"{hole:#06x}")
            f[p + f"holemask.{hole:#06x}"] = True
            put(f, p, chunk_full=free == 0, chunk_one_used=nfree == count - 1, chunk_free=nfree == count,
                last_of_ag=start + 64 == length << s["inopblog"])
            for i in range(64):
                if hole >> (i // 4) & 1:
                    continue
                ino = (ag << shift) | (start + i)
                if not free >> i & 1:
                    out.append(ino)
                    continue
                free_slots += 1
                if free_slots > 20000:
                    continue
                try:
                    x = vol.disk.read(vol.ino_offset(ino), min(vol.isize, 176))
                except xd.Bad as e:
                    vol.err(e)
                    continue
                if xd.be(x, 0, 2) == 0x494E:
                    versions.add(x[4])
                    if x[4] == 3:
                        put(f, p, free_slot_untouched=not any(x[104:120]) and not any(x[132:144]))
                    put(f, p, free_slot_extsize=bool(xd.be(x, 72, 4) or (x[4] == 3 and xd.be(x, 128, 4))))
    tree_facts(f, p, infos)
    f[p + "chunks"], f[p + "free_slots"] = chunks, free_slots
    f[p + "holemasks"] = " ".join(sorted(masks)[:64])
    if versions:
        f[p + "free_slot_versions"] = " ".join(str(v) for v in sorted(versions))
    put(f, "xfs:sb.", rootino_first=first is not None and first == s["rootino"],
        rootino_unaligned=bool(s["unit"]) and ((s["rootino"] & (1 << s["agblklog"] + s["inopblog"]) - 1) >> s["inopblog"]) % s["unit"] != 0,
        device_longer=max(0, vol.disk.size - s["dblocks"] * vol.bs) or None)
    return out


def unlinked(vol, f):
    """The lists of the AGI buckets."""
    s, n, buckets, longest = vol.sb, 0, 0, 0
    shift = s["agblklog"] + s["inopblog"]
    for ag, agi in enumerate(vol.agis):
        for b in (agi["unlinked"] if agi else []):
            if b == xd.NULL32:
                continue
            buckets, length, seen = buckets + 1, 0, set()
            while b != xd.NULL32 and b not in seen:
                seen.add(b)
                length += 1
                try:
                    b = vol.inode((ag << shift) | b).f["next_unlinked"]
                except xd.Bad as e:
                    vol.err(e)
                    break
            n, longest = n + length, max(longest, length)
    if buckets:
        f["xfs:agi.unlinked_inodes"], f["xfs:agi.unlinked_buckets"], f["xfs:agi.unlinked_chain_max"] = n, buckets, longest


def typed_short(b):
    """A short form directory whose entries fill the fork only when each has a type byte behind its name."""
    if len(b) < 6 or not b[0]:
        return False
    ends = []
    for extra in (0, 1):
        width = 8 if b[1] else 4
        pos = 2 + width
        for _ in range(b[0]):
            if pos >= len(b):
                break
            pos += 3 + b[pos] + extra + width
        ends.append(pos)
    return ends[1] == len(b) != ends[0]


def core(vol, i, o):
    f, p = i.f, "xfs:inode."
    o.update({p + "number": i.ino, p + "type": i.type, p + "mode": i.mode, p + "version": f["version"],
              p + "format": xd.FORMATS.get(f["format"], str(f["format"])), p + "nlink": i.nlink, p + "uid": f["uid"], p + "gid": f["gid"],
              p + "size": f["size"], p + "nblocks": f["nblocks"], p + "nextents": i.nextents, p + "anextents": i.anextents,
              p + "forkoff": f["forkoff"], p + "generation": f["gen"], p + "extsize": f["extsize"],
              p + "ag": i.ino >> (vol.sb["agblklog"] + vol.sb["inopblog"])})
    if f["version"] == 1:
        o[p + "onlink"] = f["onlink"]
    else:
        wide = vol.v5 or "projid32" in vol.features2
        o[p + "projid"] = f["projid_lo"] | (f["projid_hi"] << 16 if wide else 0)
    o[p + "aformat"] = xd.FORMATS.get(f["aformat"], str(f["aformat"]))
    if i.metadata:
        o[p + "metatype"] = xd.METATYPES.get(f["metatype"], str(f["metatype"]))
    for n in i.flags:
        o[p + "flag." + n] = True
    for n in i.flags2:
        o[p + "flag2." + n] = True
    zoned_rmap = i.metadata and f["metatype"] == 7 and "zoned" in vol.incompat
    if i.v3:
        o.update({p + "changecount": f["changecount"], p + "lsn": f["lsn"], p + "crtime": iso_ns(i.time("crtime")), p + "uuid": f["uuid"],
                  p + ("used_blocks" if zoned_rmap else "cowextsize"): f["cowextsize"]})
        put(o, p, crc_ok=i.crc_ok, v3_flushiter=0 if "nrext64" in i.flags2 else f["flushiter"])
        if i.type == "dir" and f["format"] == 1 and not vol.ftype:
            put(o, "xfs:dir.", ftype_unannounced=typed_short(i.buf[i.core:i.core + f["size"]]))
    else:
        o[p + "flushiter"] = f["flushiter"]
    for t in ("atime", "mtime", "ctime"):
        o[p + t] = iso_ns(i.time(t))
        big, v = "bigtime" in i.flags2, f[t]
        sec = v // 10 ** 9 if big else v >> 32
        edge = ({0: "min", 2 ** 31 - 1: "minus_one", 2 ** 31: "zero", BIGTIME_MAX: "max"} if big else
                {0x80000000: "min", 0xFFFFFFFF: "minus_one", 0: "zero", 0x7FFFFFFF: "max"}).get(sec)
        if edge:
            o[p + "time_edge"] = " ".join(sorted(set(o.get(p + "time_edge", "").split()) | {edge}))
    if f["next_unlinked"] != xd.NULL32:
        o[p + "next_unlinked"] = f["next_unlinked"]
    put(o, p, setid=bool(i.mode & 0o7000), nlink_pinned=i.nlink == 0xFFFFFFFF, dmevmask=f["dmevmask"] or None, dmstate=f["dmstate"] or None,
        last_of_volume=o[p + "ag"] == vol.sb["agcount"] - 1)


def shared_ranges(refs):
    return {ag: [(a, a + n, c) for a, n, c in recs if not a >> 31 and c > 1] for ag, recs in refs.items()}


def data_fork(vol, i, o, shared):
    p, fk = "xfs:data.", i.fork()
    o[p + "fork_bytes"] = fk.size
    if fk.format == "dev":
        d = fk.dev
        o["xfs:inode.rdev"] = f"{d >> 18}:{d & 0x3FFFF}"
        put(o, "xfs:inode.", rdev_big=d >> 18 > 255 or d & 0x3FFFF > 255)
        return fk
    if fk.format not in ("extents", "btree"):
        return fk
    ex, bs, size = fk.extents, vol.bs, i.f["size"]
    rt = "realtime" in i.flags
    o[p + "count"] = len(ex)
    if ex:
        o[p + "extents"] = [list(e) for e in ex[:BIG_LIST]]
    if fk.format == "extents":
        o[p + "room"] = fk.size // 16
        put(o, p, full=len(ex) == fk.size // 16)
    else:
        o.update({p + "levels": fk.levels, p + "btree_blocks": len(fk.btree_blocks), p + "leaves": len(fk.leaf_recs),
                  p + "root_records": fk.root_recs})
        put(o, p, root_full=fk.root_recs == (fk.size - 4) // 16,
            leaf_full=any(n == (bs - (72 if vol.v5 else 24)) // 16 for n in fk.leaf_recs),
            leaf_one_record=len(fk.leaf_recs) > 1 and 1 in fk.leaf_recs)
    if i.type == "dir":
        return fk
    eof = -(-size // bs)
    gaps = [b[0] > a[0] + a[2] for a, b in zip(ex, ex[1:])]
    touch = [b[0] == a[0] + a[2] and b[3] != a[3] for a, b in zip(ex, ex[1:])]
    put(o, p, written=any(not e[3] for e in ex), unwritten=any(e[3] for e in ex), mixed=any(touch),
        split_prealloc=any(touch[k] and touch[k + 1] and ex[k][3] for k in range(len(touch) - 1)),
        hole_start=bool(ex) and ex[0][0] > 0, hole_middle=any(gaps), hole_end=bool(ex) and ex[-1][0] + ex[-1][2] < eof,
        all_hole=not ex and size > 0, beyond_eof=bool(ex) and ex[-1][0] + ex[-1][2] > eof)
    if not ex:
        return fk
    o[p + "max_blocks"], o[p + "startoff_max"] = max(e[2] for e in ex), max(e[0] for e in ex)
    o[p + "startblock_max"] = max(e[1] for e in ex)
    if rt:
        if vol.metadir:
            o[p + "rt_group_max"] = max(e[1] >> vol.sb["rgblklog"] for e in ex)
        rx, total = vol.sb["rextsize"], vol.sb["rextents"]
        if rx:
            put(o, p, rt_extent_split=any(t and b[0] % rx and b[1] == a[1] + a[2] for a, b, t in zip(ex, ex[1:], touch)))
            shift = vol.sb["rgblklog"]
            lin = [((e[1] >> shift) * vol.sb["rgextents"] + (e[1] & (1 << shift) - 1) // rx if vol.metadir else e[1] // rx, e[2] // rx,
                    (e[1] & (1 << shift) - 1) // rx if vol.metadir else e[1] // rx) for e in ex]
            per = (bs - 48) * 8 if vol.metadir else bs * 8
            put(o, p, last_rt_extent=any(a + n == total for a, n, _ in lin),
                rt_block_crossing=any(g // per != (g + max(n, 1) - 1) // per for _, n, g in lin))
        return fk
    shift = vol.sb["agblklog"]
    ag_set = sorted({e[1] >> shift for e in ex})
    o[p + "ags"] = len(ag_set)
    put(o, p, high_ag=ag_set[-1] > 0)
    if "reflink" in i.flags2:
        hit = unw = miss = 0
        for _, start, n, u in ex:
            a = start & (1 << shift) - 1
            k = sum(max(0, min(a + n, y) - max(a, x)) for x, y, _ in shared.get(start >> shift, ()) if x < a + n and y > a)
            hit, unw, miss = hit + k, unw + (k if u else 0), miss + n - k
        put(o, p, shared=hit or None, shared_unwritten=unw or None, partly_shared=bool(hit and miss))
    return fk


def text(b):
    return b.decode("utf-8", "surrogateescape").encode("utf-8", "surrogateescape").decode("utf-8", "backslashreplace")


def directory(vol, i, o, d):
    p, ents = "xfs:dir.", d["entries"]
    names = [e[0] for e in ents]
    o[p + "form"], o[p + "entries"] = d["form"], len(ents)
    o[p + "dirblk_blocks"] = 1 << vol.sb["dirblklog"]
    if d["parent"] is not None:
        o[p + "parent"] = d["parent"]
    for k in ("i8count", "ino_width", "data_blocks", "leaf_blocks", "free_blocks", "node_blocks", "node_levels", "stale", "unused",
              "hash_dups", "leaf_entries"):
        if d.get(k) is not None:
            o[p + k] = d[k]
    if not vol.ftype:
        o[p + "no_ftype"] = True
    for e in ents:
        if e[2] is not None:
            o[p + "ftype." + xd.FTYPES.get(e[2], f"type_{e[2]}")] = True
    lens = {len(n) for n in names}
    if names:
        o[p + "name_min"], o[p + "name_max"] = min(lens), max(lens)
    hashes = [xd.da_hash(n) for n in names]
    put(o, p, parent_self=d["parent"] == i.ino, parent_high=(d["parent"] or 0) > xd.NULL32, name_high=any(b > 127 for n in names for b in n),
        name_latin1_upper=any(0xC0 <= b <= 0xDE and b != 0xD7 for n in names for b in n), name_ff=any(255 in n for n in names),
        name_space=any(32 in n for n in names), name_dot=any(n[:1] == b"." for n in names),
        case_twins=len({n.lower() for n in names}) < len(names),
        lost_found_file=i.ino == vol.sb["rootino"] and any(n == b"lost+found" and vol.inode(e[1]).type == "file" for n, e in zip(names, ents)),
        inumber_high=any(e[1] > xd.NULL32 for e in ents), inumber_ffffffff=any(e[1] == xd.NULL32 for e in ents),
        inumber_top_byte=d.get("ino_top_byte") or any(e[1] >> 56 for e in ents), hash_lengths={1, 2, 3, 4} <= lens and max(lens) > 4)
    if d["form"] == "short":
        head = i.dsize - d["bytes"]
        o[p + "room"] = head
        put(o, p, offset_gaps=d["holes"], order_is_not_hash=hashes != sorted(hashes),
            remnants=not ents and any(i.buf[i.core + d["bytes"]:i.core + i.dsize]))
        return
    blocks = d["bestfree"]
    put(o, p, hole=d["hole"], dirblk_split=d["dirblk_split"], only_dots=not ents, bestfree_empty=any(not any(b) for b in blocks))
    o[p + "unused_max"] = d.get("unused_max", 0)
    whole = vol.dirblk - (64 if vol.v5 else 16)
    put(o, p, empty_block=d["form"] != "block" and any(b[0] == whole for b in blocks))
    if d["form"] == "block":   # one more entry of the shortest name and its leaf slot would not fit
        put(o, p, block_full=blocks[0][0] < vol.entsize(1) + 8 and not d["stale"])
    if d["form"] == "leaf":   # the leaf block: header, entries, one best per data block up to the last, the tail
        used = (64 if vol.v5 else 16) + d["leaf_entries"] * 8 + d.get("bests", 0) * 2 + 4
        put(o, p, leaf_full=vol.dirblk - used < 8)
    for k in ("free_first_db", "free_full", "node_root_full", "node_root_one", "dup_run_split", "free_hole"):
        put(o, p, **{k: d.get(k) or None})


PREFIX = {"user": "user.", "root": "trusted.", "secure": "security."}
ACLS = {b"SGI_ACL_FILE": "system.posix_acl_access", b"SGI_ACL_DEFAULT": "system.posix_acl_default"}


def attributes(vol, i, o, a, dirs):
    p = "xfs:xattr."
    if a is None:
        o[p + "form"] = "none"
        put(o, "xfs:pptr.", none="parent" in vol.incompat)
        return
    o[p + "form"] = a["form"]
    pp, ents = [e for e in a["entries"] if e["ns"] == "parent"], [e for e in a["entries"] if e["ns"] != "parent"]
    fk = a["fork"]
    if fk.format in ("extents", "btree"):
        o[p + "extents"], o[p + "blocks"] = len(fk.extents), sum(e[2] for e in fk.extents)
        if fk.format == "btree":
            o[p + "btree_levels"] = fk.levels
    o[p + "count"] = len(ents)
    names, seen, bynames = {}, {}, {}
    for e in a["entries"]:
        o[p + "ns." + e["ns"]] = True
        bynames.setdefault(e["name"], set()).add(e["ns"])
    for e in ents:
        if e["incomplete"]:
            continue
        shown = ACLS.get(e["name"]) if e["ns"] == "root" else None
        names[shown or PREFIX[e["ns"]] + text(e["name"])] = e["length"]
        if shown:
            acl(o, "access" if shown.endswith("access") else "default", e["value"])
        if e["ns"] == "root" and e["name"] == b"xfs:autofsck":
            o[p + "prop_autofsck"] = text(e["value"] or b"")
    if names:
        o[p + "names"] = names
    pay = vol.bs - (56 if vol.v5 else 0)
    rem = [e for e in a["entries"] if not e["local"]]
    if a["entries"]:
        ns, vs = [len(e["name"]) for e in a["entries"]], [e["length"] for e in a["entries"]]
        o.update({p + "name_min": min(ns), p + "name_max": max(ns), p + "value_min": min(vs), p + "value_max": max(vs)})
        o[p + "local"], o[p + "remote"] = len(a["entries"]) - len(rem), len(rem)
        put(o, p, zero_value=0 in vs, max_entry=any(len(e["name"]) == 255 and e["length"] == 255 for e in a["entries"]),
            two_namespaces=any(len(v) > 1 for v in bynames.values()), name_high=any(b > 127 for e in a["entries"] for b in e["name"]),
            name_slash=any(47 in e["name"] for e in ents), name_ff=any(255 in e["name"] for e in ents),
            name_system=any(e["ns"] == "user" and e["name"].startswith(b"system.") for e in ents),
            value_nul=any(0 in (e["value"] or b"") for e in ents), incomplete=any(e["incomplete"] for e in a["entries"]),
            incomplete_twin=bool({(e["ns"], e["name"]) for e in ents if e["incomplete"]} & {(e["ns"], e["name"]) for e in ents if not e["incomplete"]}),
            local_root=any(e["local"] and e["ns"] == "root" for e in ents), local_secure=any(e["local"] and e["ns"] == "secure" for e in ents),
            remote_root=any(e["ns"] == "root" for e in rem), remote_secure=any(e["ns"] == "secure" for e in rem),
            remote_name_255=any(len(e["name"]) == 255 for e in rem), local_name_255=any(len(e["name"]) == 255 and e["local"] for e in ents))
        limit = vol.bs // 2 + vol.bs // 4   # xfs_attr_leaf_entsize_local_max: a local entry is smaller
        size = lambda e: (3 + len(e["name"]) + e["length"] + 3) & ~3  # noqa: E731
        if a["form"] != "short":
            put(o, p, local_max=any(e["local"] and limit - 4 <= size(e) < limit for e in ents),
                remote_min=any(limit <= size(e) < limit + 4 for e in rem))
    if rem:
        o[p + "remote_blocks_max"], o[p + "remote_pieces_max"] = max(e["blocks"] for e in rem), max(e["pieces"] for e in rem)
        put(o, p, remote_exact=any(e["length"] and e["length"] % pay == 0 for e in rem), remote_over=any(e["length"] % pay == 1 for e in rem),
            remote_empty=any(not e["length"] for e in rem))
    if a["form"] == "short":
        o[p + "totsize"], o[p + "slack"] = a["totsize"], fk.size - a["totsize"]
        hashes = [xd.da_hash(e["name"]) for e in a["entries"]]
        put(o, p, order_is_not_hash=hashes != sorted(hashes), padding=fk.raw[3] or None)
    elif a["form"] in ("leaf", "node"):
        for k in ("levels", "leaves", "nodes", "hash_dups"):
            o[p + k] = a[k]
        put(o, p, holes=a["holes"], empty_leaf=not a["entries"], one_child_node=a.get("one_child"), node_full=a.get("node_full"),
            dup_run_split=a.get("dup_run_split"), leaf_full=a.get("leaf_full"), free_regions_many=a.get("many_regions"),
            rmt_lsn_set=a.get("rmt_lsn"))
    if "parent" in vol.incompat:
        pointers(vol, i, o, a, pp, dirs)


def acl(o, kind, value):
    o["xfs:acl." + kind] = True
    if not value or len(value) < 4:
        return
    n = xd.be(value, 0, 4)
    tags = [xd.be(value, 4 + 12 * k, 4) for k in range(min(n, (len(value) - 4) // 12))]
    o["xfs:acl.entries"] = max(o.get("xfs:acl.entries", 0), n)
    low = [(xd.be(value, 12 + 12 * k, 2), xd.be(value, 14 + 12 * k, 2)) for k in range(len(tags))]
    put(o, "xfs:acl.", all_perms={x[0] for x in low} >= set(range(8)), perm_high=any(x[0] > 7 for x in low), pad_nonzero=any(x[1] for x in low))
    for t in tags:
        o["xfs:acl." + ACL_TAGS.get(t, f"tag_{t:#x}")] = True
    put(o, "xfs:acl.", canonical_order=tags == sorted(tags), other_order=tags != sorted(tags))


def pointers(vol, i, o, a, pp, dirs):
    p = "xfs:pptr."
    o[p + "count"] = len(pp)
    if not pp:
        put(o, p, none="parent" in vol.incompat)
        return
    recs = [(e["name"], xd.be(e["value"], 0, 8), xd.be(e["value"], 8, 4)) for e in pp if e["value"] and len(e["value"]) == 12]
    o[p + "form"] = a["form"]
    lens = [len(e["name"]) for e in pp]
    o[p + "name_min"], o[p + "name_max"] = min(lens), max(lens)
    parents = [r[1] for r in recs]
    nm = [r[0] for r in recs]
    o[p + "parents"] = len(set(parents))
    ok = len(recs) == len(pp)
    for name, ino, gen in recs:
        d = dirs.get(ino)
        try:
            ok = ok and d is not None and any(x[0] == name and x[1] == i.ino for x in d["entries"]) and vol.inode(ino).f["gen"] == gen
        except xd.Bad:
            ok = False
    put(o, p, name_high=any(b > 127 for n in nm for b in n), name_upper=any(65 <= b <= 90 for n in nm for b in n),
        same_parent=len(set(parents)) < len(parents), same_name=len(set(nm)) < len(nm), parent_high=any(x > xd.NULL32 for x in parents),
        match=ok and (len(pp) == i.nlink or i.type == "dir"))


def symlink(vol, i, o):
    p = "xfs:symlink."
    target, form, blocks, pieces = vol.symlink(i)
    o[p + "form"], o[p + "target_bytes"], o[p + "target"] = form, len(target), text(target)
    if form == "remote":
        o[p + "blocks"], o[p + "extents"] = blocks, pieces
        put(o, p, small_remote=len(target) <= vol.isize - i.core)
    else:
        o[p + "room"] = i.dsize - len(target)
    try:
        target.decode("utf-8")
        bad = False
    except UnicodeDecodeError:
        bad = True
    put(o, p, absolute=target[:1] == b"/", relative=target[:1] != b"/", dots=any(x in (b".", b"..") for x in target.split(b"/")), not_utf8=bad)


def walk_names(vol, start, dirs, errors):
    """{inode: [paths]} below the directory inode `start`; every directory read goes into `dirs`."""
    paths, todo = {start: ["/"]}, [start]
    while todo:
        n = todo.pop()
        try:
            i = vol.inode(n)
            d = dirs.get(n) or vol.directory(i)
        except (xd.Bad, struct.error, IndexError, TypeError) as e:
            errors.append(f"directory {n}: {e}")
            continue
        dirs[n] = d
        base = paths[n][0].rstrip("/")
        for name, ino, _, _ in sorted(d["entries"]):
            shown = name.decode("utf-8", "backslashreplace")
            new = ino not in paths
            paths.setdefault(ino, []).append(base + "/" + shown)
            try:
                if new and vol.inode(ino).type == "dir":
                    todo.append(ino)
            except xd.Bad as e:
                errors.append(f"{base}/{shown}: {e}")
    return paths


# ---- quota --------------------------------------------------------------------------------------------------------------------------

def quota_files(vol, meta):
    """{user, group or project: inode number} of the quota files the volume has."""
    s, null = vol.sb, (0, xd.NULL64)
    if vol.metadir:
        files = {k: meta.get(f"/quota/{k}") for k in ("user", "group", "project")}
    else:
        files = {"user": s["uquotino"], "group": s["gquotino"], "project": s["pquotino"] if vol.v5 else 0}
        if s["qflags"] & 8 and files["project"] in null:   # the shared slot of v4 (and of an old v5)
            files["project"], files["group"] = files["group"], 0
    return {k: v for k, v in files.items() if v not in null + (None,)}


def quota(vol, f, meta):
    f["xfs:quota.per_block"] = vol.bs // 136
    files = quota_files(vol, meta)
    put(f, "xfs:quota.", none=not files, metadir=bool(files) and vol.metadir)
    for kind, ino in files.items():
        p = f"xfs:quota.{kind}."
        f[p + "inode"] = ino
        try:
            i = vol.inode(ino)
            fk = i.fork()
            dq, blocks = vol.dquots(ino)
        except (xd.Bad, struct.error) as e:
            vol.err(f"{kind} quota: {e}")
            continue
        ids = sorted(d for d, _ in dq)
        for n, d in sorted(dq, key=lambda x: x[0])[:16]:
            said = {k: d[k] for k in ("type", "blk_softlimit", "blk_hardlimit", "bcount", "btimer", "ino_softlimit", "ino_hardlimit", "icount", "itimer",
                                      "rtb_softlimit", "rtb_hardlimit", "rtbcount", "rtbtimer") if d[k]}
            f.setdefault(p + "records", []).append(f"{n}: " + ", ".join(f"{k} {v}" for k, v in said.items()))
        f.update({p + "format": fk.format, p + "extents": len(fk.extents), p + "blocks": blocks, p + "dquots": len(dq),
                  p + "ids": ids[:64]})
        if fk.format == "btree":
            f[p + "levels"] = fk.levels
        if ids:
            f[p + "id_max"] = ids[-1]
        ex = fk.extents
        put(f, p, no_blocks=not ex, hole_at_zero=bool(ex) and ex[0][0] > 0, holes=any(b[0] > a[0] + a[2] for a, b in zip(ex, ex[1:])))
        for n, d in dq:
            lim = [d[x] for x in ("blk_hardlimit", "blk_softlimit", "ino_hardlimit", "ino_softlimit", "rtb_hardlimit", "rtb_softlimit")]
            timers = d["btimer"] or d["itimer"] or d["rtbtimer"]
            put(f, p, limits=any(lim), no_limits=not any(lim) and bool(d["bcount"] or d["icount"]),
                over_soft=bool(d["blk_softlimit"]) and d["bcount"] > d["blk_softlimit"],
                over_hard=bool(d["ino_hardlimit"]) and d["icount"] > d["ino_hardlimit"],
                over_soft_inodes=bool(d["ino_softlimit"]) and d["icount"] > d["ino_softlimit"],
                bigtime=bool(d["type"] & 0x80), legacy_nonroot=n != 0 and not d["type"] & 0x80 and "bigtime" in vol.incompat,
                rt=bool(d["rtbcount"] or d["rtb_hardlimit"] or d["rtb_softlimit"]), warns=bool(d["iwarns"] or d["bwarns"] or d["rtbwarns"]),
                root_limits=n == 0 and any(lim), root_timers=n == 0 and bool(timers), running_timer=n != 0 and bool(timers), root_bigtime=n == 0 and bool(d["type"] & 0x80),
                lsn=bool(vol.v5 and d["lsn"]), pad_nonzero=bool(d["pad0"] or d["pad"] or any(d["fill"])),
                max_counter=xd.NULL64 in (d["blk_hardlimit"], d["bcount"], d["icount"]))
            for t in ("btimer", "itimer", "rtbtimer"):
                if n and d[t]:
                    f[p + "timer_min"] = min(f.get(p + "timer_min", d[t]), d[t])
                    f[p + "timer_max"] = max(f.get(p + "timer_max", 0), d[t])


# ---- realtime -----------------------------------------------------------------------------------------------------------------------

def realtime(vol, f, meta, dirs):
    s = vol.sb
    if not s["rblocks"]:
        f["xfs:rt.device"] = "none"
        return
    f["xfs:rt.device"] = "internal" if vol.v5 and s["rtstart"] else "external"
    if vol.metadir:
        try:
            if not s["features_incompat"] & 0x200:   # xfs_has_rtsb: a zoned volume has none, its first block is a file's
                buf = vol.read_rt(0, vol.bs)
                r, p = xd.fields(xd.RTSB, buf), "xfs:rt.sb."
                put(f, p, magic_ok=r["magicnum"] == 0x46726F67, crc_ok=vol.crc(buf, "rtsb", "rtsb"), label=r["fname"] or None,
                    label_matches=r["fname"] == s["fname"], uuid=r["uuid"], meta_uuid=r["meta_uuid"], uuid_matches=r["uuid"] == s["uuid"],
                    meta_uuid_matches=r["meta_uuid"] == vol.meta_uuid, pad=r["pad"] or None)
        except xd.Bad as e:
            vol.err(f"rt superblock: {e}")
        groups = []
        for g in range(min(s["rgcount"], BIG_LIST)):
            groups.append({k: meta[f"/rtgroups/{g}.{k}"] for k in ("bitmap", "summary", "rmap", "refcount") if f"/rtgroups/{g}.{k}" in meta})
        f["xfs:rt.groups"] = groups
        if "/rtgroups" in meta and meta["/rtgroups"] in dirs:
            f["xfs:rt.dir_form"] = dirs[meta["/rtgroups"]]["form"]
        bitmaps, summaries = [g.get("bitmap") for g in groups], [g.get("summary") for g in groups]
        for g, inos in enumerate(groups):
            for kind, tree in (("rmap", "rtrmapbt"), ("refcount", "rtrefcountbt")):
                if kind in inos:
                    try:
                        rt_tree(vol, f, kind, *vol.walk_rtroot(vol.inode(inos[kind]), tree))
                    except (xd.Bad, struct.error) as e:
                        vol.err(f"rtgroup {g} {kind}: {e}")
    else:
        bitmaps, summaries = [s["rbmino"]], [s["rsumino"]]
    head, free, total = 48 if vol.metadir else 0, 0, 0
    ok = True
    for g, ino in enumerate(bitmaps):
        if not ino:
            continue
        n = s["rextents"] if not vol.metadir else min(s["rgextents"], s["rextents"] - g * s["rgextents"])
        try:
            i = vol.inode(ino)
            fk = i.fork()
            blocks = fork_blocks(vol, fk)
        except xd.Bad as e:
            vol.err(f"rt bitmap {g}: {e}")
            ok = False
            continue
        put(f, "xfs:rt.", bitmap_btree=fk.format == "btree", bitmap_header=bool(blocks and head) and xd.be(blocks[0], 0, 4) == 0x424D505A)
        for k, b in enumerate(blocks if head else []):
            vol.crc(b, "rtbuf", f"rtbitmap {ino}/{k}")
        f["xfs:rt.bitmap_blocks"] = max(f.get("xfs:rt.bitmap_blocks", 0), len(blocks))
        fmt = ">" if vol.metadir else "<"   # host order in the classic files: the build machine's
        words = [w for b in blocks for w in struct.unpack(f"{fmt}{(vol.bs - head) // 4}I", b[head:])]
        per = (vol.bs - head) // 4
        full, rest = divmod(n, 32)
        used = words[:full] + ([words[full] & (1 << rest) - 1] if rest and full < len(words) else [])
        cnt = sum(bin(w).count("1") for w in used)
        free, total = free + cnt, total + n
        put(f, "xfs:rt.", bitmap_partial_word=rest != 0,
            bitmap_word_crossing=any(a >> 31 and b & 1 for a, b in zip(used, used[1:])),
            bitmap_block_crossing=any(used[k - 1] >> 31 and used[k] & 1 for k in range(per, len(used), per)))
    if any(bitmaps) and ok:
        f["xfs:rt.bitmap_free"] = free
        put(f, "xfs:rt.", bitmap_full=not free, bitmap_all_free=free == total or None, frextents_off=free != s["frextents"])
    for g, ino in enumerate(summaries):
        if not ino:
            continue
        try:
            blocks = fork_blocks(vol, vol.inode(ino).fork())
        except xd.Bad as e:
            vol.err(f"rt summary {g}: {e}")
            continue
        for k, b in enumerate(blocks if head else []):
            vol.crc(b, "rtbuf", f"rtsummary {ino}/{k}")
        f["xfs:rt.summary_blocks"] = max(f.get("xfs:rt.summary_blocks", 0), len(blocks))
        put(f, "xfs:rt.", summary_header=bool(blocks and head) and xd.be(blocks[0], 0, 4) == 0x53554D59,
            summary_nonzero=any(any(b[head:]) for b in blocks), summary_zero=not any(any(b[head:]) for b in blocks))


def fork_blocks(vol, fk):
    return [vol.read_fs(start + k, vol.bs) for _, start, n, _ in fk.extents for k in range(n)]


def rt_tree(vol, f, kind, recs, info):
    p = f"xfs:rt.{kind}."
    f[p + "levels_max"] = max(f.get(p + "levels_max", 0), info["levels"])
    f[p + "records"] = f.get(p + "records", 0) + len(recs)
    put(f, p, root_empty=not recs, in_inode=info["levels"] == 1 and bool(recs))
    if kind == "refcount":
        refcount(f, p, [struct.unpack(">III", r) for r in recs], None, None)
        return
    prev = None
    for r in recs:
        start, blocks, owner, off = struct.unpack(">IIQQ", r)
        put(f, p, owner_fs=owner == (1 << 64) - 3, cow=owner == (1 << 64) - 9, unwritten=bool(off >> 61 & 1),
            written=owner < 1 << 63 and not off >> 61 & 1, shared=prev is not None and prev == start)
        prev = start


# ---- the log ------------------------------------------------------------------------------------------------------------------------

# where the LSN and the UUID are in a v5 metadata block, by its magic (xlog_recover_get_buf_lsn, fs/xfs/xfs_buf_item_recover.c)
SHORT_LSN = {0x41423342, 0x41423343, 0x49414233, 0x46494233, 0x524D4233, 0x52334643}
LONG_LSN = {0x424D4133, 0x4D415052, 0x52434E54}


def block_lsn(b):
    """(lsn, uuid) of a v5 metadata block, or None."""
    m, m16 = xd.be(b, 0, 4), xd.be(b, 8, 2)
    at = {0x58414746: (208, 64), 0x5841464C: (24, 8), 0x58414749: (320, 296), 0x58534C4D: (48, 16), 0x58444233: (16, 24),
          0x58444433: (16, 24), 0x58444633: (16, 24), 0x58465342: (240, 32)}.get(m)
    if m in SHORT_LSN:
        at = (24, 32)
    elif m in LONG_LSN:
        at = (32, 40)
    elif at is None and m16 in (0x3EBE, 0x3BEE, 0x3DF1, 0x3DFF):
        at = (24, 32)
    if at is None or len(b) < max(at) + 16:
        return None
    return xd.be(b, at[0], 8), xd.uuid_text(b[at[1]:at[1] + 16])


def log(vol, f):
    lg, p, s = xd.Log(vol), "xfs:log.", vol.sb
    put(f, p, external=lg.external)
    f[p + "state"], f[p + "blocks"] = lg.state, lg.blocks
    f[p + "written_blocks"] = sum(1 for c in lg.cycles if c)
    put(f, p, first_block_zero=lg.first_zero, max_cycle=0xFFFFFFFF in lg.cycles)
    put(f, p, torn=len(lg.torn) or None, torn_crc=any(t["whole"] and t["crc"] == "bad" for t in lg.torn),
        torn_commit=any(t["commit"] for t in lg.torn))
    if not lg.last:
        return
    r = lg.last
    f.update({p + "head": lg.head, p + "tail": lg.tail, p + "head_cycle": lg.head_cycle, p + "tail_cycle": lg.tail_cycle})
    act = lg.active if lg.state == "dirty" else [r]
    if not act:   # a tail that is no record
        return
    inside = {x["bno"] for x in act}
    f[p + "active_records"], f[p + "stale_records"] = len(act), sum(1 for x in lg.records if x["bno"] not in inside)
    blocks = lambda x: x["bno"] + x["hblks"] + x["dblks"]  # noqa: E731
    put(f, p, wrapped=lg.state == "dirty" and lg.head_cycle > lg.tail_cycle, head_at_start=lg.head == 0, same_cycle=lg.same_cycle, hole=lg.hole,
        record_wraps=any(blocks(x) > lg.blocks for x in act), one_record=len(act) == 1,
        stale_cycles=any(0 < c < lg.head_cycle for c in lg.cycles[lg.head:]), long_stale_cycles=any(0 < c < lg.head_cycle - 1 for c in lg.cycles[lg.head:]),
        fresh=lg.state == "clean" and r["bno"] == 0 and r["cycle"] == 1 and len(lg.records) == 1,
        ends_at_log_end=blocks(r) == lg.blocks)
    q = p + "rec."
    f.update({q + "version": r["version"], q + "fmt": r["fmt"], q + "size_max": max(x["size"] for x in act),
              q + "size_min": min(x["size"] for x in act), q + "len_max": max(x["len"] for x in act), q + "len_min": min(x["len"] for x in act),
              q + "header_blocks_max": max(x["hblks"] for x in act), q + "num_logops_max": max(x["num_logops"] for x in act),
              q + "sizes": " ".join(str(x) for x in sorted({x["size"] for x in lg.records}))})
    kinds = {x["crc_kind"] for x in act}
    unit = max(s["logsunit"], s["logsectsize"], 512)
    put(f, q, fs_uuid_null=r["fs_uuid"].replace("-", "") == "0" * 32, uuid_is_sb=all(x["fs_uuid"] == s["uuid"] for x in act),
        prev_block_none=any(x["prev_block"] == xd.NULL32 for x in lg.records), prev_block_used=any(x["prev_block"] != xd.NULL32 for x in lg.records),
        tail_is_self=r["tail_lsn"] == r["lsn"], crc_ok="ok" in kinds, crc_zero="zero" in kinds, crc_other_size="other" in kinds, crc_bad="bad" in kinds,
        reserved_nonzero=any(x["reserved_nonzero"] or x["pad0"] for x in act), ops_mismatch=any(x.get("ops_mismatch") for x in act),
        len_above_size=any(x["len"] > (x["size"] or 32768) for x in act),
        padded=unit > 512 and all((x["len"] + (x["hblks"] * 512 if x["hblks"] * 512 >= unit or s["logsunit"] > 1 else unit)) % unit == 0
                                  or x["len"] % unit == 0 for x in act))
    if lg.state != "dirty":
        ops, _ = lg.ops(r)
        f[p + "op.unmount"] = 1
        put(f, p, **{"rec.unmount_magic": bool(ops) and ops[0]["data"][:2] == b"\x6e\x55",
                     "rec.unmount_len_zero": bool(ops) and not ops[0]["len"]})
        return
    put(f, p, tail_crc_bad=act[0]["crc_kind"] == "bad", tids_max=max(x.get("tids", 0) for x in act))
    for n, c in lg.op_flags.items():
        f[p + "op." + n] = c
    for n in sorted(lg.op_facts):
        f[p + "op." + n] = True
    transactions(vol, f, lg)
    for x in lg.problems[:20]:
        vol.err("log: " + x)


def transactions(vol, f, lg):
    p, txs = "xfs:log.", lg.transactions
    f[p + "tx.committed"], f[p + "tx.uncommitted"] = len(txs), len(lg.uncommitted)
    if not txs:
        return
    f[p + "tx.records_max"], f[p + "tx.items_max"] = max(len(t["records"]) for t in txs), max(len(t["items"]) for t in txs)
    f[p + "tx.regions_max"] = max(len(t["regions"]) for t in txs)
    f[p + "tx.types"] = " ".join(str(x) for x in sorted({t.get("type", 0) for t in txs}))
    kinds = [{it["type"] for it in t["items"]} for t in txs]
    put(f, p + "tx.", empty=any(not t["items"] for t in txs), interleaved=any(x.get("tids", 0) > 1 for x in lg.active),
        mixed=any({"buf", "inode"} <= k and k - {"buf", "inode"} for k in kinds), checkpoint=any(t.get("type") == 40 for t in txs),
        older_type=any(t.get("type") not in (40, None) for t in txs))
    items = [(n, t, it) for n, t in enumerate(txs) for it in t["items"]]
    for _, _, it in items:
        f[p + "item." + it["type"]] = f.get(p + "item." + it["type"], 0) + 1
    for intent, done in xd.INTENTS.items():
        ids = {it["id"] for _, _, it in items if it["type"] == done and "id" in it}
        mine = [it["id"] for _, _, it in items if it["type"] == intent and "id" in it]
        opened, closed = [x for x in mine if x not in ids], [x for x in mine if x in ids]
        put(f, p, **{f"open.{intent}": len(opened) or None, f"done.{intent}": len(closed) or None,
                     f"orphan_done.{done}": len(ids - set(mine)) or None})
    buffers(vol, f, items)
    inodes(vol, f, items)
    for _, _, it in items:
        k = it["type"].replace("_rt", "")
        q = f"{p}{k}."
        if k in ("efi", "rui", "cui", "bui") and "n" in it:
            f[q + "extents_max"] = max(f.get(q + "extents_max", 0), it["n"])
            f[q + "extents_min"] = min(f.get(q + "extents_min", it["n"]), it["n"])
        if k == "efi":
            put(f, q, layout32=it.get("layout32"), split=it["split"])
        for fl in it.get("flags", ()) if k in ("rui", "cui", "bui") else ():
            f[q + f"op.{fl & 0xFF}"] = True
            if k == "rui":
                put(f, q, attr_fork=bool(fl >> 31), bmbt_block=bool(fl >> 30 & 1), unwritten=bool(fl >> 29 & 1))
            elif k == "bui":
                put(f, q, attr_fork=bool(fl >> 31), unwritten=bool(fl >> 30 & 1), realtime=bool(fl >> 29 & 1))
        if k == "rui":
            put(f, q, non_inode=any(x >> 63 for x in it.get("owners", ())))
        if k == "attri" and "op" in it:
            f[q + f"op.{it['op']}"] = True
            n = it["name_len"] if it["op"] != 6 else max(it["name_len"] & 0xFFFF, it["name_len"] >> 16)
            f[q + "name_max"], f[q + "value_max"] = max(f.get(q + "name_max", 0), n), max(f.get(q + "value_max", 0), it["value_len"])
            flt = it["filter"]
            f[q + "ns." + ("root" if flt & 2 else "secure" if flt & 4 else "parent" if flt & 8 else "user")] = True
        if k == "xmi" and "flags" in it:
            for b in range(8):
                if it["flags"] >> b & 1:
                    f[q + f"flag.{1 << b}"] = True
            f[q + "flags"] = " ".join(sorted(set(f.get(q + "flags", "").split()) | {str(it["flags"])}, key=int))
        if k == "dquot":
            t = it.get("dq", 0)
            put(f, q, **{"type.user": bool(t & 1), "type.project": bool(t & 2), "type.group": bool(t & 4)}, bigtime=bool(t & 0x80),
                nonroot=bool(it.get("id")))
            if vol.v5 and "blkno" in it:
                try:
                    disk = vol.disk.read(it["blkno"] * 512 + it["boffset"], 136)
                    lsn = next(t2["lsn"] for _, t2, i2 in items if i2 is it)
                    put(f, q, disk_newer=xd.be(disk, 112, 8) not in (0, xd.NULL64) and xd.be(disk, 112, 8) >= lsn)
                except xd.Bad:
                    pass
        if k == "icreate" and "icount" in it:
            f[q + "count_max"], f[q + "count_min"] = max(f.get(q + "count_max", 0), it["icount"]), min(f.get(q + "count_min", 64), it["icount"])
            f[q + "isize"] = it["isize"]
        if k == "quotaoff" and "flags" in it:
            f[q + "flags"] = it["flags"]


def buffers(vol, f, items):
    q, by_block = "xfs:log.buf.", {}
    for n, t, it in items:
        if it["type"] != "buf" or "flags" not in it:
            continue
        for x in it["flags"]:
            f[q + "flag." + x] = f.get(q + "flag." + x, 0) + 1
        cancel = "cancel" in it["flags"]
        by_block.setdefault(it["blkno"], []).append((n, cancel))
        if cancel:
            continue
        f[q + "type." + it["blft"]] = f.get(q + "type." + it["blft"], 0) + 1
        for k, v in (("map_size_max", it["map_size"]), ("chunks_max", it["chunks"]), ("runs_max", it["runs"]),
                     ("regions_max", it["count"]), ("len_max", it["len"])):
            f[q + k] = max(f.get(q + k, 0), v)
        whole = it["chunks"] * 128 >= it["len"] * 512
        put(f, q, whole_block=whole, whole_4k=whole and it["len"] == 8, one_chunk=it["chunks"] == 1, partial=it["runs"] > 1, split=it["split"],
            whole_64k=whole and it["len"] == 128)
        if it["blft"] == "sb" and it["blkno"] == 0:
            logged, data = {}, b"".join(it["regions"][1:])
            for n, x in enumerate(it["bits"]):
                logged[x] = data[n * 128:n * 128 + 128]
            for name in ("dblocks", "agcount", "rblocks", "rextents", "rgcount"):
                at, size, _ = xd.SB[name]
                part = logged.get(at // 128, b"")[at % 128:at % 128 + size]
                put(f, q, **{"sb_raises_" + name: len(part) == size and xd.be(part, 0, size) > vol.sb[name]})
        if vol.v5 and it["blft"] not in ("dino", "udquot", "gdquot", "pdquot", "attr_rmt"):
            try:
                got = block_lsn(vol.disk.read(it["blkno"] * 512, it["len"] * 512))
            except xd.Bad:
                got = None
            if got:
                lsn, uuid = got
                other = uuid != vol.meta_uuid and xd.be(vol.disk.read(it["blkno"] * 512, 4), 0, 4) != 0x58465342
                put(f, q, disk_newer=lsn not in (0, xd.NULL64) and lsn >= t["lsn"] and not other, disk_older=lsn < t["lsn"], other_uuid=other)
    for blk, uses in by_block.items():
        cancels = [n for n, c in uses if c]
        put(f, q, relogged=len({n for n, c in uses if not c}) > 1, cancel_twice=len(cancels) > 1,
            cancelled_earlier=any(not c and cancels and n < cancels[-1] for n, c in uses))
    many = sum(1 for u in by_block.values() if any(c for _, c in u))
    if many:
        f[q + "cancelled_blocks"] = many


def inodes(vol, f, items):
    q, seen = "xfs:log.inode.", {}
    cancelled = {it["blkno"] for _, _, it in items if it["type"] == "buf" and "cancel" in it.get("flags", ())}
    chunks, files = [], {}   # (transaction, first and end sector) of the chunks of icreate items with a cancelled cluster
    for n, t, it in items:
        if it["type"] == "icreate" and cancelled and "agbno" in it:
            ag = xd.be(it["regions"][0], 4, 4)
            d = (ag * vol.sb["agblocks"] + it["agbno"]) * vol.bs // 512
            hit = any(d <= b < d + it["length"] * vol.bs // 512 for b in cancelled)
            put(f, "xfs:log.icreate.", cancelled=hit)
            if hit:
                chunks.append((n, d, d + it["length"] * vol.bs // 512))
        if it["type"] != "inode" or "fields" not in it:
            continue
        for x in it["fields"]:
            f[q + "field." + x] = f.get(q + "field." + x, 0) + 1
        f[q + "nregs_max"] = max(f.get(q + "nregs_max", 0), it["nregs"])
        if chunks and "dext" in it["fields"] and len(it["regions"]) > 2 and it.get("core") and it["core"]["mode"] & 0o170000 == 0o100000:
            files[it["ino"]] = (n, it["regions"][2])   # the last logged extent list of a regular file: data the replay does not write
        f[q + "boffset_max"] = max(f.get(q + "boffset_max", 0), it["boffset"])
        seen.setdefault(it["ino"], set()).add(n)
        attr = set(it["fields"]) & {"adata", "aext", "abroot"}
        data = set(it["fields"]) & {"ddata", "dext", "dbroot"}
        put(f, q, layout32=it.get("layout32"), only_core=it["fields"] == ["core"] and it["nregs"] == 2, only_lazy=bool(it["fields"]) and
            set(it["fields"]) <= {"timestamp", "iversion"}, attr_only=bool(attr) and not data, both_forks=bool(attr and data),
            cluster_cancelled=it["blkno"] in cancelled, relogged=len(seen[it["ino"]]) > 1)
        c = it.get("core")
        if not c:
            continue
        f[q + f"version.{c['version']}"] = f.get(q + f"version.{c['version']}", 0) + 1
        put(f, q, dm_fields=bool(c["dmevmask"] or c["dmstate"]))
        if "dbroot" in it["fields"] and xd.FORMATS.get(c["format"]) == "meta_btree":
            f[q + "dbroot_" + xd.METATYPES.get(c["metatype"], str(c["metatype"]))] = True
        try:
            disk = vol.disk.read(it["blkno"] * 512 + it["boffset"], 176)
        except xd.Bad:
            continue
        if c["version"] >= 3 and "flags2" in c:
            big, nrx = bool(c["flags2"] & 8), bool(c["flags2"] & 16)
            on = xd.be(disk, 112, 8)
            put(f, q, bigtime=big, legacy_time=not big, nrext64=nrx, small_counters=not nrx, metadata=bool(c["flags2"] & 32),
                disk_newer=xd.be(disk, 0, 2) == 0x494E and on not in (0, xd.NULL64) and on >= t["lsn"], disk_older=on < t["lsn"],
                uuid_is_meta=c["uuid"] == vol.meta_uuid)
        elif c["version"] < 3:
            on = xd.be(disk, 30, 2)
            put(f, q, flushiter_lower=c["flushiter"] < on, flushiter_equal_or_higher=c["flushiter"] >= on)
    for n, ext in files.values():
        for off in range(0, len(ext) - 15, 16):
            _, start, count, unwritten = xd.bmbt_rec(ext, off)
            if unwritten:   # reads as zeros whatever lies there
                continue
            try:
                s0 = vol.fsb(start) // 512
            except xd.Bad:
                continue
            if any(c < n and s0 < e and d < s0 + count * vol.bs // 512 for c, d, e in chunks):
                put(f, "xfs:log.icreate.", cancelled_reused=True)


# ---- the whole ----------------------------------------------------------------------------------------------------------------------

def facts(img, others=()):
    """{"volume", "objects", "errors", "self_inconsistent"} of the image and its other disks [(raw disk, role)]."""
    by_role = {role: p for p, role in others}
    out = {"volume": {}, "objects": [], "errors": [], "self_inconsistent": []}
    f = out["volume"]
    try:
        vol = xd.Volume(img, by_role.get("log"), by_role.get("realtime"))
    except (xd.Bad, OSError) as e:
        out["errors"].append(str(e))
        return out
    superblock(vol, f)
    refs = ags(vol, f)
    numbers = inode_numbers(vol, f)
    unlinked(vol, f)
    dirs, errors, meta = {}, vol.errors, {}
    s = vol.sb
    paths = walk_names(vol, s["rootino"], dirs, errors)
    if vol.metadir:
        for n, ps in walk_names(vol, s["metadirino"], dirs, errors).items():
            for x in ps:
                meta[x] = n
    metapaths = {n: x for x, n in meta.items()}
    roles = {s["rootino"]: "root"}
    if vol.metadir:
        roles[s["metadirino"]] = "metadir"
    else:
        roles.update({s["rbmino"]: "rbitmap", s["rsumino"]: "rsummary"})
    roles.update({n: f"{k}_quota" for k, n in quota_files(vol, meta).items()})
    shared = shared_ranges(refs)
    children = {}
    for d in dirs.values():
        for _, ino, _, _ in d["entries"]:
            children[ino] = children.get(ino, 0) + 1
    named = set()
    for ino in sorted(set(numbers) | set(paths)):
        o = {"path": paths[ino][0] if ino in paths and paths[ino][0] not in named else f"<{ino}>"}   # a damaged folder can have a name twice
        named.add(o["path"])
        try:
            i = vol.inode(ino)
            core(vol, i, o)
            put(o, "xfs:inode.", internal=i.metadata or roles.get(ino) not in (None, "root"), role=roles.get(ino), metapath=metapaths.get(ino), names=children.get(ino, 0) or None)
            data_fork(vol, i, o, shared)
            if i.type == "dir":
                d = dirs.get(ino) or vol.directory(i)
                directory(vol, i, o, d)
                types = [(e, vol.inode(e[1])) for e in d["entries"] if e[1] < 1 << 56]
                put(o, "xfs:dir.", ftype_ok=vol.ftype and bool(types) and all(xd.FTYPES.get(e[2]) == x.type for e, x in types))
                subs = sum(1 for _, x in types if x.type == "dir")
                o["xfs:dir.subdirs"] = subs
                put(o, "xfs:inode.", links_ok=i.nlink == 2 + subs)
            else:
                put(o, "xfs:inode.", links_ok=i.nlink == children.get(ino, 0))
            if i.type == "symlink":
                symlink(vol, i, o)
            attributes(vol, i, o, vol.attributes(i), dirs)
        except (xd.Bad, struct.error, IndexError, TypeError) as e:
            errors.append(f"inode {ino}: {e}")
            o.setdefault("xfs:inode.number", ino)
        out["objects"].append(o)
    quota(vol, f, meta)
    realtime(vol, f, meta, dirs)
    try:
        log(vol, f)
    except (xd.Bad, struct.error, StopIteration) as e:
        errors.append(f"log: {e}")
    if vol.v5:
        f["xfs:crc.checked"] = vol.crc_checked
        if vol.bad_crc:
            f["xfs:crc.bad"] = sorted(set(vol.bad_crc))[:BIG_LIST]
        if "xfs:log.head" in f:   # xlog_valid_lsn; only a mount that reads the log knows its head
            head = f["xfs:log.head_cycle"] << 32 | f["xfs:log.head"]
            ahead = sorted(what for what, lsn in vol.lsns.items() if head < lsn != xd.NULL64)
            if ahead:
                f["xfs:lsn.ahead"] = ahead[:BIG_LIST]
    out["errors"] = list(dict.fromkeys(errors))
    return out


def readme_facts(vol):
    """The XFS part of a readme's generated facts paragraph."""
    g = lambda k: vol.get("xfs:sb." + k)  # noqa: E731
    if g("blocksize") is None:
        return "no readable XFS superblock"
    out = f"XFS version {g('version')} with {g('blocksize')}-byte blocks, {g('sectsize')}-byte sectors, {g('inodesize')}-byte inodes, " \
          f"{g('agcount')} allocation groups"
    feats = sorted(k.rsplit(".", 1)[1] for k in vol if k.startswith(("xfs:sb.ro_compat.", "xfs:sb.incompat.", "xfs:sb.features2_bit.")))
    out += "; features " + (", ".join(feats) or "none")
    where = "an external" if vol.get("xfs:log.external") else "an internal"
    out += f"; {where} log of {g('logblocks')} blocks"
    if vol.get("xfs:log.state"):   # a volume that breaks a rule can leave the log unread
        out += f", {vol['xfs:log.state']}"
    rt = vol.get("xfs:rt.device")
    return out + (f"; an {rt} realtime section of {g('rblocks')} blocks" if rt not in (None, "none") else "")


def facts_md():
    """catalog/xfs/facts.md, generated from VOCABULARY (tally.py facts-md)."""
    rows = ["# XFS facts", "",
            "Generated by `tools/corpus/common/tally.py facts-md --fs xfs` from `VOCABULARY` in `tools/corpus/common/tally_xfs.py`; do not "
            "edit by hand.", "",
            "Every fact of an XFS tally (fixture.md section 8) is `xfs:<structure>.<field>`, read from the disks' bytes by "
            "`tools/corpus/common/xfs_disk.py`; a dirty log is not replayed. The case rules (`tally-rules.tsv`) are expressions over these "
            "facts. A name ending in `.` is a family: any name with that prefix. Scope `volume`: a fact of the volume; `object`: a fact of "
            "one inode in use. Source `read`: a stored field; `computed`: derived from stored fields.", "",
            "| Fact | Scope | Source | Meaning |", "|---|---|---|---|"]
    rows += [f"| `{n}` | {scope} | {src} | {meaning.replace('|', '/')} |" for n, scope, src, meaning in VOCABULARY]
    return "\n".join(rows) + "\n"
