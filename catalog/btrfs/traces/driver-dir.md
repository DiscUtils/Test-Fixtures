# Trace: btrfs driver as writer of names (linux v7.3)

Pointers: `linux:fs/btrfs/...` at v7.3. Nothing was run on btrfs; the hash examples were computed offline. Older eras: unobserved (no stub in scope names one).
Not owned here: subvolume entries (root refs), log replay, xattrs, inode item fields, mkfs.btrfs `--rootdir`, btrfs-convert, readers.

## structures written for one name

`btrfs_add_link` (`linux:fs/btrfs/inode.c:6914`) writes, in this order:

1. The back reference, only when the caller asks (`add_backref`): `btrfs_insert_inode_ref` (`inode.c:6937`; `linux:fs/btrfs/inode-item.c:295`). Rename calls it itself first.
2. `btrfs_insert_dir_item` (`linux:fs/btrfs/dir-item.c:108`): a DIR_ITEM key (dir, 84, hash(name)) and, outside the root tree, a DIR_INDEX key (dir, 96, index). The index item is delayed (held in memory until commit or log): `linux:fs/btrfs/delayed-inode.c:1473 btrfs_insert_delayed_dir_index`.
3. Parent `i_size += 2 * name_len`, parent mtime/ctime, parent inode updated (`inode.c:6954`). No link count of the parent changes.

Record layouts, little-endian, packed (`linux:include/uapi/linux/btrfs_tree.h:862-920`):

| Record | Fields | Bytes |
|---|---|---|
| `btrfs_dir_item` | location (disk key 17), transid 8, data_len 2 (= 0), name_len 2, type 1, name | 30 + name_len |
| `btrfs_inode_ref` (key: ino, 12, parent) | index 8, name_len 2, name | 10 + name_len |
| `btrfs_inode_extref` (key: ino, 13, extref hash) | parent_objectid 8, index 8, name_len 2, name | 18 + name_len |

- `location` = (inode, INODE_ITEM 1, 0) (`inode.c:6914` body). The type byte comes from the inode mode (`inode.c:6079 btrfs_inode_type`, `fs_umode_to_ftype`). `BTRFS_FT_ENCRYPTED` is OR-ed in only for an encrypted directory (`dir-item.c:144`); btrfs v7.3 has no on-disk encryption writer seen here (unobserved beyond that line).
- DIR_ITEM, DIR_INDEX and the reference of one name carry the same name; DIR_INDEX and the reference carry the same index.

## create, mkdir, mknod

- `btrfs_create` `inode.c:7040`, `btrfs_mkdir` `inode.c:7137`, `btrfs_mknod` `inode.c:7026` → `btrfs_create_common` `inode.c:6985` → `btrfs_create_new_inode` `inode.c:6631` → `btrfs_add_link` with a back reference (`inode.c:6883`).
- Guard: `btrfs_check_dir_item_collision` first (`inode.c:6663`; `dir-item.c:230`): -EEXIST if the name exists, -EOVERFLOW if the hash item cannot grow.
- Index taken from the parent (`btrfs_set_inode_index`, `inode.c:6511`); given back only if inserting the in-memory inode fails (`inode.c:6740`).
- A new directory gets `index_cnt = 2` (`inode.c:6707`), size 0 and no entries; no "." or ".." is written (nothing on the path adds them).
- mknod types: the entry type follows the mode (char 3, block 4, FIFO 5, socket 6). The device number goes into the inode item (inode unit).

## symlink

- `btrfs_symlink` `inode.c:9045`. Guard: target length > `BTRFS_MAX_INLINE_DATA_SIZE` or >= sectorsize → -ENAMETOOLONG (`inode.c:9073`).
- Limit = nodesize - 147 (101 header + 25 item + 21 inline header; `linux:fs/btrfs/file-item.h:26`): 3949 at nodesize 4096; at 4 KiB sectors and nodesize >= 8192 the sector rule gives 4095. A VFS path limit may also apply (unobserved in these sources).
- Writes: inode (mode S_IFLNK|0777, size = target length), the name as above (type 7), and EXTENT_DATA (ino, 108, 0): inline, compression 0, encryption 0, ram_bytes = length, the target without a NUL.

## link

- `btrfs_link` `inode.c:7055`. Refusals: another subvolume → -EXDEV (`inode.c:7068`); `nlink >= BTRFS_LINK_MAX` (65535, `btrfs_tree.h:28`) → -EMLINK (`inode.c:7070`). Refusing to link a directory is the VFS (unobserved here).
- Takes an index, inserts the reference (INODE_REF or INODE_EXTREF) and the directory entry, then `nlink + 1`. Target and source names may be in any directories of one subvolume.
- No collision pre-check: a full hash item makes `btrfs_insert_dir_item` return -EOVERFLOW and `btrfs_add_link` removes the reference again (`inode.c:6947` onward).
- The index is not given back on failure (no decrement in `btrfs_link`): a failed link leaves a gap, within that mount (see index allocation).

## unlink and rmdir

- `btrfs_unlink` `inode.c:4562` → `btrfs_unlink_inode` `inode.c:4532` → `__btrfs_unlink_inode` `inode.c:4432`:
  - the DIR_ITEM record is cut out; the item is deleted only when it held just that record (`dir-item.c:404 btrfs_delete_one_dir_name`), so other colliding names stay, packed;
  - the back reference: single-link inode with a cached index → delayed deletion of its one ref item (`inode.c:4476`; `delayed-inode.c:1005-1078`, INODE_REF or INODE_EXTREF); otherwise `btrfs_del_inode_ref` (`inode-item.c:166`): search the INODE_REF item of that parent, cut the record out (item deleted when it was the only one), and if the name is not there, remove it from INODE_EXTREF (`inode-item.c:103`);
  - DIR_INDEX item deleted (delayed); parent `i_size -= 2 * name_len` (`inode.c:4523`);
  - nlink - 1; at 0 an orphan item is added (inode unit).
- Remaining records are never moved from INODE_EXTREF back into INODE_REF (no code on this path does).
- `btrfs_rmdir` `inode.c:4933`: -ENOTEMPTY when `i_size > 0` (`inode.c:4942`; `BTRFS_EMPTY_DIR_SIZE` 0, `linux:fs/btrfs/fs.h:83`).

## rename

- `btrfs_rename` `inode.c:8577`. Refusals: non-subvolume across subvolumes -EXDEV (`inode.c:8606`); directory onto a directory of size > 0 -ENOTEMPTY (`inode.c:8613`); new name's hash item full -EOVERFLOW (`inode.c:8627`).
- Order: take a new index in the target directory; insert the new INODE_REF/EXTREF (`inode.c:8722`); remove the old name (`__btrfs_unlink_inode`); unlink a replaced target (`btrfs_unlink_inode`); add DIR_ITEM + DIR_INDEX (`inode.c:8811`).
- Consequences:
  - every rename, also within one directory, gives the entry a new, highest index: listing order changes and the old index is a gap;
  - a rename over an existing name does not reuse the target's index;
  - within one directory the new reference is inserted while the old one still exists, so with a nearly full INODE_REF item the new name goes to INODE_EXTREF even though INODE_REF has room afterwards.
- RENAME_EXCHANGE (`inode.c:8292`): both entries get new indexes (`inode.c:8392-8397`), both refs are inserted before the old ones are removed (`inode.c:8407`, `8420`).
- RENAME_WHITEOUT: also creates a char device (`inode.c:8562 new_whiteout_inode`, WHITEOUT_DEV) at the old name, with its own new index.

## index allocation (BTRFS-VAL-DIR-005, BTRFS-VAL-DIR-012, BTRFS-INV-DIR-012)

- First index 2 (`BTRFS_DIR_START_INDEX`, `linux:fs/btrfs/btrfs_inode.h:41`). Indexes 0 and 1 are never written.
- Next index = `dir->index_cnt++` (`inode.c:6511`), u64.
- When not cached: taken from the delayed node (`delayed-inode.c:1669`), else highest existing DIR_INDEX offset + 1, else 2 (`inode.c:6181 btrfs_set_inode_index_count`). Offset (u64)-1 present → -EUCLEAN.
- So:
  - removing a middle entry leaves a permanent gap;
  - removing the highest entries leaves a gap only while the directory's in-memory state lives; after umount + mount the driver reuses them;
  - an emptied directory starts again at 2 after a remount, and not before (same code; eviction without remount: unobserved).
- Build for a gap that stays: create a, b, c; remove b. Or create a, b; rename a → a2 (leaves index 2 empty, a2 gets 4).
- Large values: the driver only steps by 1, so an index above 2^32 needs over 4e9 additions. Practical route: field edit of the directory's highest DIR_INDEX key offset and of the `index` of that name's reference (recompute the leaf checksum); it stays in key order, and the driver continues from it for new names (by `btrfs_set_inode_index_count`; not run).

## check: name hash and colliding names (BTRFS-VAL-DIR-002, BTRFS-VAL-DIR-003, BTRFS-CHK-DIR-013, a removed invariant (An INODE_EXTREF key offset equals crc32c ...))

- DIR_ITEM offset = `crc32c((u32)~1, name, len)` (`linux:fs/btrfs/dir-item.h:52`; same in `btrfs-progs:kernel-shared/ctree.h:893`): Castagnoli, reflected polynomial 0x82F63B78, initial register 0xFFFFFFFE, no final XOR, zero-extended to u64. Independent of the volume's checksum type.
- INODE_EXTREF offset = `crc32c(parent_objectid, name, len)` (`linux:fs/btrfs/inode-item.h:83`): same function, initial register = the parent inode number (truncated to 32 bits).
- The function is affine, so:
  - two names of equal length that collide do so under every seed (DIR_ITEM of any directory and INODE_EXTREF of any one parent);
  - for names of 4 bytes or more, `h(name, p) = h(name XOR le32(p XOR q) on its first 4 bytes, q)`: a cross-parent extref collision needs no search.
- Method: `.corpus-work/btrfs/trace/driver-dir/tmp/collide.py` (modes `pair`, `bucket <len> <n>`, `cross <p1> <p2>`; re-checks every result bit by bit). Birthday search finds a pair after about 1e5 names; `bucket` solves the linear system for any number of equal-length names.
- Worked examples:
  - pair: `n1371838` and `n2000402`, DIR_ITEM offset 0xdc2e9c4b;
  - three 8-byte names with hash 0xb1a6c9d9: `@@@@@@@@`, `XM[HUXA@`, `CCGALCJ@` (quote them in a shell);
  - parents 257 and 258: `a000000` under 257 and `b000000` under 258 both give extref offset 0xa6a465f3.

## shared DIR_ITEM on collision (BTRFS-VAL-DIR-003)

- `dir-item.c:22 insert_with_overflow`: key exists → -EEXIST if the name is already in it (`dir-item.c:369`), else the item is extended and the record appended. Order in the item = creation order; DIR_INDEX items stay one per name.
- Capacity: the item holds at most nodesize - 126 bytes (leaf data = nodesize - 101, minus one 25-byte item header; `linux:fs/btrfs/ctree.h:484`, `ctree.c:3690`), records of 30 + name_len.

| nodesize | max item | colliding names of 255 bytes |
|---|---|---|
| 4096 | 3970 | 13 |
| 8192 | 8066 | 28 |
| 16384 | 16258 | 57 |
| 32768 | 32642 | 114 |
| 65536 | 65410 | 229 |

- One more name is refused with -EOVERFLOW.

## INODE_REF to INODE_EXTREF (BTRFS-VAL-LINK-002, BTRFS-VAL-LINK-003, BTRFS-VAL-LINK-004, BTRFS-VAL-LINK-005, BTRFS-VAL-LINK-006)

- One INODE_REF item per (inode, parent); more names under one parent are appended (`inode-item.c:295`). Names in another directory start another item.
- The item cannot exceed nodesize - 126 bytes: on extension `ctree.c:3690 split_leaf` returns -EOVERFLOW (the item header is deducted from `ins_len`, `ctree.c:1943`). Then, if the name is not already there, -EMLINK (`inode-item.c:341`), and with incompat EXTENDED_IREF the name is written as an INODE_EXTREF (`inode-item.c:355`, `242`); without the feature `ln`/rename fails with -EMLINK.
- EXTENDED_IREF is a mkfs default (`btrfs-progs:common/fsfeatures.c:128`); `mkfs.btrfs -O ^extref` gives the refusal.
- A record of L-byte names is 10 + L. Names of one length that fit in INODE_REF = floor((nodesize - 126) / (10 + L)); the next one goes to INODE_EXTREF.

| nodesize | max bytes | L = 255 (fit, slack) | L = 10 |
|---|---|---|---|
| 4096 | 3970 | 14, 260 | 198 |
| 8192 | 8066 | 30, 116 | 403 |
| 16384 (default) | 16258 | 61, 93 | 812 |
| 32768 | 32642 | 123, 47 | 1632 |
| 65536 | 65410 | 246, 220 | 3270 |

- The count includes the first name (the create). The slack can still take a later, shorter name (10 + L <= slack) into INODE_REF, so which names are where depends on order and length. At 4096 the slack of 260 does not take a 255-byte name (265).
- INODE_EXTREF items: keyed by hash(parent, name), so different names are separate items; records with one hash (same or different parents) are appended to one item (`inode-item.c:242`). An extref item that would exceed nodesize - 126 gives -EOVERFLOW.
- Build BTRFS-VAL-LINK-004 (default mkfs): in one directory, one file with 62 names of 255 bytes: 61 in INODE_REF, 1 in INODE_EXTREF (nodesize 4096: 15 names, 14 + 1).
- Build BTRFS-VAL-LINK-006: then `unlink` the 61 (14) INODE_REF names; the INODE_REF item is deleted, the extref name remains, nlink 1.
- Build BTRFS-VAL-LINK-005, two records in one extref item: after the INODE_REF item is full, link both names of a colliding pair of equal length (extref offset equal). Across parents 257 and 258: first fill the file's INODE_REF item in each parent with other names, then link a cross pair too long for either slack (the 7-byte example above would still fit INODE_REF). At 255 bytes: A = `a` x 255 under 257 and B = `b` + `a` x 254 under 258 (le32(257 XOR 258) = 03 00 00 00, and `a` XOR 03 = `b`).

## directory size (BTRFS-VAL-DIR-004, BTRFS-VAL-DIR-001, BTRFS-INV-DIR-013)

- `i_size` = sum over entries of 2 * name_len: +2L at `inode.c:6954`, -2L at `inode.c:4523` (subvolume entry removal `inode.c:4694`). Empty directory: 0, no DIR_ITEM/DIR_INDEX.
- Entries, not inodes, count: two hard links in one directory add both names.
- A directory's nlink stays 1: `btrfs_add_link` does not touch the parent's link count (`inode.c:6914-6968`).

## name length limits and what refuses (BTRFS-VAL-DIR-008, BTRFS-VAL-DIR-009, BTRFS-VAL-DIR-010)

- Names up to 255 bytes (`BTRFS_NAME_LEN`, `btrfs_tree.h:22`; statfs `f_namelen`, `linux:fs/btrfs/super.c:1815`). Lookup of a longer name → -ENAMETOOLONG (`inode.c:6094`), so create/link/rename never reach the writer with 256.
- Names are copied as bytes (`write_extent_buffer`) and compared with length + memcmp (`dir-item.c:369`): no case folding, normalisation or encoding check. The ban on "/", NUL, "." and ".." comes from the VFS (unobserved in these sources).

| Refusal | Result | Where |
|---|---|---|
| name exists | -EEXIST | `dir-item.c:230` |
| hash item full | -EOVERFLOW | `dir-item.c:230`, `inode.c:6663`, `8627`, `6947` |
| hard link to another subvolume; rename across subvolumes | -EXDEV | `inode.c:7068`, `8606` |
| nlink 65535 | -EMLINK | `inode.c:7070` |
| INODE_REF full without extref | -EMLINK | `inode-item.c:341-364` |
| symlink target too long | -ENAMETOOLONG | `inode.c:9073` |
| rmdir of non-empty directory | -ENOTEMPTY | `inode.c:4942` |
