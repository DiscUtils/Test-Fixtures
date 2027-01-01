# Reader trace: linux v7.3 reads a log tree

Pointers are `linux:fs/btrfs/<file>:<line> <function>`. Read from source; nothing run. Log detail already in `preflight/facts/answers.md` (a) (checker and `btrfs check --repair`) is not repeated.
"Abort" below means: the transaction is aborted, replay returns the error, the mount fails ("failed to recover log trees"), and nothing of the replay is committed (`tree-log.c:161 do_abort_log_replay`, `disk-io.c:2063 btrfs_replay_log`).

## check: super block log fields [BTRFS-LOG BTRFS-INV-LOG]

- Refused at super validation, -EINVAL, also with `nologreplay` and also when `log_root` is 0 (level test): `log_root_level >= 8` (`disk-io.c:2433 btrfs_validate_super`); `log_root` not sector aligned (`disk-io.c:2478`).
- Only the primary super of the latest device is read for the mount (`disk-io.c` `open_ctree`, `btrfs_read_disk_super(..., 0, ...)`, about line 3405). An fsync writes only the primary copy (`max_mirrors = 1`) of each writable device (`disk-io.c:4154 write_all_supers`), after setting `log_root` and level (`tree-log.c:3550 btrfs_sync_log`). Mirrors therefore keep the last commit's values, with `log_root` 0.
- A transaction commit zeroes `log_root` and level (`transaction.c:2550`).
- `rescue=usebackuproot`: once the newest tree root fails to load, `log_root` is zeroed before a backup root is tried, so the log is dropped (`disk-io.c:2715-2723 init_tree_roots`).

## mount:rescue=nologreplay, ro, read-only devices [BTRFS-LOG]

| Condition | Outcome | Pointer |
|---|---|---|
| `log_root != 0`, no `nologreplay` | replay, also on `ro` mounts; on `ro` a commit follows | `disk-io.c:3748 open_ctree`, `2070 btrfs_replay_log` |
| `rescue=nologreplay`, `norecovery` (info line), `rescue=all` | log not read; the last committed trees are shown, fsynced changes invisible | `super.c:474, 593, 612` |
| `nologreplay` without `ro` | mount refused | `super.c:686 btrfs_check_options` |
| no writable device (`rw_devices == 0`) | "log replay required on RO media", -EIO, mount fails | `disk-io.c:2039` |
| unknown compat_ro bits, log present, no `nologreplay` | -EINVAL, "try rescue=nologreplay" | `disk-io.c:3258` |
| remount ro to rw with `log_root` still set (after `nologreplay`) | -EINVAL | `super.c:1310` |

After a replayed `ro` mount the commit has cleared `log_root`, so ro to rw remount is not refused for the log.

## check: log root tree and log tree blocks [BTRFS-LOG BTRFS-INV-LOG]

- The log root tree block is read at `log_root` with level = `log_root_level`, generation = super generation + 1, owner TREE_LOG (`disk-io.c:2047-2052`). Read, checksum, level or generation failure on every copy: "failed to read log tree with error", mount fails. `rescue=nologreplay` then mounts.
- Each log is a ROOT_ITEM (objectid TREE_LOG -6, offset = subvolume id) in the log root tree; its root block is read with the item's bytenr, level and generation (`disk-io.c:989 read_tree_root_path`). Failure: abort.
- Header owner of log blocks is not verified (`tree-checker.c:2685 btrfs_check_eb_owner` returns 0 for TREE_LOG; children are looked up with the parent's owner, `tree-log.c:2967 walk_down_log_tree`).
- Nodes are checked against the parent pointer (generation, level, first key); level-1 children (leaves) with generation and level only (`tree-log.c:2741 replay_one_buffer`). Multi-level logs need nothing else: the walk visits all leaves in key order (`tree-log.c:3099 walk_log_tree`).
- Log leaves pass the ordinary tree-checker on read. An inode generation above super generation + 1 is refused (`tree-checker.c:1234`); an EXTENT_DATA type >= 3 is refused (`tree-checker.c:247 check_extent_data_item`). DIR_LOG_INDEX items have no tree-checker case.

## operation: replay order [BTRFS-LOG]

`tree-log.c:7755 btrfs_recover_log_trees`, one transaction. For each stage, every log is processed, highest subvolume id first (search from offset all-ones downward):

1. PIN_ONLY: pin every block of the log root tree and of each log tree so replay does not overwrite them (`tree-log.c:396 process_one_buffer`); with mixed groups also read leaves and exclude their data extents from free space (`extent-tree.c:2768 btrfs_exclude_logged_extents`).
2. REPLAY_INODES: per INODE_ITEM: delete attributes, delete directory entries, write the inode item, truncate, put on the fixup list.
3. REPLAY_DIR_INDEX: DIR_INDEX items.
4. REPLAY_ALL: XATTR_ITEM, INODE_REF, INODE_EXTREF, EXTENT_DATA; then link-count fixup for that subvolume.
5. Commit (the log is gone).

Only these item types are replayed (`tree-log.c:2741 replay_one_buffer`). EXTENT_CSUM is looked up by extent replay; DIR_LOG_INDEX is read by directory deletion; DIR_ITEM, DIR_LOG_ITEM (type 60) and any other type are ignored (`tree-log.c:2905-2920`).

## check: log of a missing or deleted subvolume [BTRFS-LOG]

- `btrfs_get_fs_root(offset, check_ref)`: no ROOT_ITEM, or `refs == 0`, gives -ENOENT (`disk-io.c:1315-1332 btrfs_get_root_ref`). The log is skipped silently, only its root block pinned; other logs replay and the mount succeeds (`tree-log.c:7822-7848`).
- Any other error from the lookup: abort.
- Equal inode numbers in different subvolumes are independent: each log is applied to its own root (`tree-log.c:7816-7856`).

## check: inode with link count 0 in the log [BTRFS-LOG BTRFS-INODE]

An INODE_ITEM with `nlink == 0` sets `ignore_cur_inode`: every following item of the log is skipped until the next INODE_ITEM with links (`tree-log.c:2806-2812, 2886`). The committed inode is not touched by these items; its names go only through directory ranges or renames.

## operation: replay of an inode item [BTRFS-LOG BTRFS-INODE]

Stage 2, `tree-log.c:456 overwrite_item`:

- Inode absent from the subvolume: inserted from the log, `nbytes` set to 0, directory size set to 0 (`tree-log.c:556-575`); generation 0 is replaced by the replay transid.
- Inode present: all fields come from the log item (mode, uid, gid, times, size, flags, nlink), except `nbytes` (committed value kept, `tree-log.c:543`) and, for a directory, size (committed value kept, `tree-log.c:552, 635-645`).
- Log generation 0 ("inode exists" only): nothing is copied; a regular file takes the log size only if it is not 0 (`tree-log.c:616-630`). Attribute and directory deletion for the inode still run.
- A logged `nbytes` value is never used; extent replay adjusts it (`tree-log.c:1003 btrfs_update_inode_bytes`).
- Regular file: after the item, all extents from `ALIGN(size, sectorsize)` to the end are dropped, preallocation beyond EOF included; logged extents there are re-added in stage 4 (`tree-log.c:2826-2875`). The last kept sector is not rewritten: bytes past the size stay on disk and are beyond EOF.
- Every such inode goes on the fixup list (`tree-log.c:2883 link_to_fixup_dir`).

## operation: replay of extents and data checksums [BTRFS-LOG BTRFS-FILE BTRFS-CSUM BTRFS-COMP]

Stage 4, `tree-log.c:689 replay_one_extent`, key offset = file offset:

| Log extent | Effect |
|---|---|
| regular or prealloc identical to the committed item at that offset | nothing (`750-775`) |
| any other | committed extents overlapping [start, end) are dropped or split; the rest stays (`773 btrfs_drop_extents`) |
| inline | range `ALIGN(start + ram_bytes, sectorsize)` dropped, item copied (`782`) |
| `disk_bytenr` 0, NO_HOLES | range dropped, no item inserted (`796`) |
| `disk_bytenr` 0, no NO_HOLES | range dropped, hole item inserted (`820`) |
| `disk_bytenr` != 0 | item copied; data extent referenced if already in the extent tree, else allocated (`828-870`) |
| type not inline, regular, prealloc | -EUCLEAN, abort (`723`); the tree-checker refuses such a leaf first |

- Checksums are EXTENT_CSUM items of the log tree. Range looked up: whole disk extent if compressed, else `disk_bytenr + offset` for `num_bytes` (`890-900`). Each found range replaces the csum tree's items for it (`953-1000`). No item found in the log: the csum tree is left as it is.
- Before the commit (nologreplay view) a file read uses only the committed csum tree.
- `nbytes` = old + logged non-hole bytes - dropped bytes.

## operation: replay of extended attributes [BTRFS-LOG BTRFS-XATTR]

- Stage 2, for every logged inode with links (generation 0 too): each committed attribute name not found in the log tree is deleted; a log with no XATTR_ITEM deletes all (`tree-log.c:2485 replay_xattr_deletes`). The match is by name inside the hash item, one name of a shared item at a time.
- Stage 4: each log XATTR_ITEM replaces the committed item with the same key (name hash), resized to the log item, so all names of that hash come from the log (`tree-log.c:2905`, `overwrite_item`).

## operation: directory range deletion [BTRFS-LOG BTRFS-DIR]

Stage 2, only for a logged inode item whose mode is a directory, before the item is written (`tree-log.c:2620 replay_dir_deletes`, `2319 find_dir_range`):

- Ranges: DIR_LOG_INDEX items (dir, type 72, first index); item = `end` u64, both inclusive; `end` may be all ones.
- Every committed DIR_INDEX entry of the directory inside a range whose (index, name) is absent from the log is unlinked, and its inode put on the fixup list (`tree-log.c:2395 check_item_in_log`). Only the name at that index is compared, not the target inode.
- Entries outside every range stay, logged or not. No range item: nothing is deleted.
- DIR_LOG_ITEM and DIR_ITEM are never consulted (`tree-log.c:2425`).
- A directory absent from the subvolume: skipped. An entry whose inode cannot be loaded: abort.

## check: DIR_LOG_INDEX end below its key offset [BTRFS-INV-LOG]

No check exists. `find_dir_range` returns that item with `start > end`; the entry loop stops at once and `range_start = end + 1` (`tree-log.c:2680-2720`). With `end + 1 < offset` the next search finds the same item again, which from the code reading loops for ever (mount hangs); with `end + 1 == offset` the loop advances past it and nothing is deleted. Both unobserved.

## operation: replay of DIR_INDEX entries [BTRFS-LOG BTRFS-DIR]

Stage 3, `tree-log.c:2086 replay_one_name` (key: directory, index; the item holds child key, type, name):

1. Look up the committed DIR_ITEM of the name and the DIR_INDEX at that index with that name. One pointing at the same child with the same flags/type counts as a match. A different one is unlinked and its inode put on the fixup list, but only if the logged child exists in the subvolume (`tree-log.c:2043 delete_conflicting_dir_entry`).
2. Both match: nothing to do.
3. The log holds an INODE_REF or INODE_EXTREF for this child, directory and name: left to stage 4.
4. Else insert DIR_ITEM, DIR_INDEX (same index) and inode ref with `btrfs_add_link`. -ENOENT (child neither committed nor logged) and -EEXIST are ignored: the name is not added (`tree-log.c:2014 insert_one_name`, `2215-2225`).
5. A name added for a non-directory puts the child on the fixup list (`tree-log.c:2258 replay_one_dir_item`).

- With a missing child, a committed entry of the same name stays.
- DIR_ITEM (hash) entries are derived at replay; the log need not hold them.

## operation: replay of INODE_REF and INODE_EXTREF [BTRFS-LOG BTRFS-LINK]

Stage 4, `tree-log.c:1545 add_inode_ref`, each name of the log item:

- Parent directory not found: the whole INODE_REF item is skipped (no error, no write); for EXTREF, that record is skipped and the next tried.
- Name already present in both DIR_INDEX (at the ref's index) and DIR_ITEM for this inode: nothing (`1106 inode_in_dir`).
- Else (`1310 __add_inode_ref`), in order: unlink committed names of this inode under this parent (INODE_REF, then EXTREF) that the log ref lacks (`1181 unlink_refs_not_in_log`, `1243 unlink_extrefs_not_in_log`); drop a conflicting DIR_INDEX (same index, same name) and then a DIR_ITEM of the same name belonging to any inode, which goes on the fixup list (`1054 drop_one_dir_item`); add the link with the ref's index. This creates a name that has no DIR_INDEX in the log. A ref whose parent is the inode itself (root directory) is left alone.
- Then committed names of this (inode, key) item absent from the log item are unlinked, and the log item replaces the committed one (`1448 unlink_old_inode_refs`, `overwrite_item`).
- Rename across directories: the old parent's ref item has another key and is not touched here; the old name goes by the old directory's DIR_LOG_INDEX range. If the log covers no range for the old directory, the old name stays.
- Name reused (rename over, delete and create): the old entry is removed here or in stage 3; the old inode loses a link through the fixup.

## operation: link count fixup, removed inodes and directories [BTRFS-LOG BTRFS-LINK BTRFS-INODE]

- The fixup list is ORPHAN_ITEMs with objectid TREE_LOG_FIXUP (-7), offset = inode, in the subvolume tree; each is deleted when processed (`tree-log.c:1961 link_to_fixup_dir`, `1899 fixup_inode_link_counts`).
- For each listed inode, `nlink` = number of names in its INODE_REF items plus records in its EXTREF items of the subvolume tree; the logged `nlink` is overwritten (`1851 fixup_inode_link_count`, `1785`, `1742`). Inodes never listed keep their stored count.
- Count 0: a directory first has all its entries removed (`replay_dir_deletes(..., del_all)`), which lists the children, processed in the same loop, so a removed tree goes recursively; then an orphan item (ORPHAN -5) is inserted.
- Eviction is skipped while recovering (`inode.c:5684 btrfs_evict_inode`): the nameless inode's items stay until orphan cleanup.
- Then the subvolume's next free inode number is recomputed (`tree-log.c:7880 btrfs_init_root_free_objectid`).

## operation: orphan handling after replay [BTRFS-LOG BTRFS-INODE]

- Orphan cleanup runs only for read-write mounts: cached subvolume roots, then fs tree and root tree (`disk-io.c:3063 btrfs_start_pre_rw_mount`, `3048`, `3135`); other subvolumes at first lookup, only if not read-only (`inode.c:6134 btrfs_lookup_dentry`).
- On `ro`, orphan items and their nameless inodes remain on disk; they are not reachable by path.
- ORPHAN items in a log tree are not replayed.

## check: directory size after replay [BTRFS-LOG BTRFS-DIR]

The logged directory size is ignored (above). Each name added raises it by twice the name length (`inode.c:6914 btrfs_add_link`), each name removed lowers it (`tree-log.c:1014 unlink_inode_for_log_replay`). A DIR_INDEX skipped in stage 3 (missing child, existing match, deferred to a ref) adds nothing there (`tree-log.c:2230-2245`).

## check: replay errors and their outcome at mount [BTRFS-LOG BTRFS-INV-LOG]

| Error | Outcome |
|---|---|
| log root block unreadable | mount fails before replay (`disk-io.c:2054`) |
| a log ROOT_ITEM or its root block bad | abort (`tree-log.c:7806`) |
| log leaf unreadable or refused by tree-checker | "failed to read log tree leaf", abort (`tree-log.c:2741`) |
| logged inode needed by truncate, extent, ref or directory step cannot be loaded | abort (`tree-log.c:2845, 729, 1595, 2104`) |
| parent directory of a ref missing | skipped |
| child of a DIR_INDEX missing | skipped |
| subvolume missing | log skipped |

In every failing case `rescue=nologreplay` (ro) mounts the committed state. There is no partial replay and no "warn and continue" for a damaged log.

## Stubs

an unknown invariant..(a dropped record): super fields. BTRFS-INV-LOG-001: log root block. (a dropped record): tree-checker, extent table. BTRFS-GRD-LOG-024: end below offset. BTRFS-VAL-LOG-001..BTRFS-VAL-LOG-004: order, blocks, subvolumes. BTRFS-VAL-LOG-001..BTRFS-VAL-LOG-006: DIR_INDEX and refs. BTRFS-VAL-LOG-007, BTRFS-VAL-LOG-008, BTRFS-VAL-LOG-010, BTRFS-VAL-LOG-012: inode item. BTRFS-VAL-LOG-009..BTRFS-VAL-LOG-011: extents. BTRFS-VAL-LOG-013, BTRFS-VAL-LOG-014: attributes. BTRFS-VAL-LOG-015, BTRFS-VAL-LOG-016: refs and names. BTRFS-VAL-LOG-017, BTRFS-VAL-LOG-017: ranges. BTRFS-VAL-LOG-017, BTRFS-VAL-LOG-019: fixup. BTRFS-VAL-LOG-018: directory size. BTRFS-VAL-LOG-020: ignored item types.

For BTRFS-VAL-LOG-001: the log tree blocks' generation is what is checked; their header owner is not.
