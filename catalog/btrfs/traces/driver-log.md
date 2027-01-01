# Writer trace: linux v7.3 writes a log tree (fsync)

Pointers are `linux:fs/btrfs/<file>:<line> <function>`; bare line numbers are `tree-log.c`. Read from source; nothing run. Replay is in `reader-kernel-log.md` (not repeated).

## operation: fsync path and what is on disk afterwards [BTRFS-LOG]

`file.c:1526 btrfs_sync_file` (also O_SYNC/O_DSYNC writes; files and directories): flush the whole file, wait; `btrfs_log_dentry_safe` -> `7596 btrfs_log_inode_parent` -> `6911 btrfs_log_inode`; then `3297 btrfs_sync_log`.

- **No log, no commit**: `file.c:1491 skip_inode_logging`: inode already in the log and unchanged, or inode not changed since the last commit (with no ordered extents). `7629` gives the same. So every fsync meant to log needs a change in the current transaction.
- `btrfs_sync_log` writes the subvolume log blocks, inserts/updates its ROOT_ITEM (TREE_LOG, subvolume id) in the log root tree, writes that, sets super `log_root`, `log_root_level`, and writes the primary super only (`disk-io.c:4154 write_all_supers` max_mirrors=1, with flush/FUA unless `nobarrier`). Log block generation = committed generation + 1.
- All logs last one transaction: a commit frees them and zeroes `log_root` (`transaction.c:2509`, `2550`). Commit sources: `sync`/syncfs (`super.c:1003 btrfs_sync_fs`), the periodic commit (default 30 s, `fs.h:350`; mount `commit=N`), snapshot creation (`ioctl.c:838`), and others (unmount, resize, label and the like).
- Several fsyncs in one transaction accumulate in the same logs; each rewrites the super. A re-logged file updates its inode item and adds changed extents; a re-logged directory drops items up to type XATTR and logs only index entries above the last logged one, keeping range items (`7035-7050`, `4184`).

Two inode modes: **full sync** (`NEEDS_FULL_SYNC`: new inode `inode.c:6750`; re-read after change in this transaction `inode.c:4161`; truncate that removed extent items `inode.c:8039`; clone, inline clone, inline compression fallback and a few others) copies the inode's items from leaves changed in this transaction (inode item, refs, extrefs, xattrs, extents), plus holes; **fast** (otherwise) writes the inode item, changed extent maps only, and on the first log of the inode in the transaction all xattrs; it writes no INODE_REF. `COPY_EVERYTHING` (set by xattr set/remove `xattr.c:213` and by link/rename `8074`) re-copies items up to type XATTR (inode item, refs, extrefs, xattrs) and takes changed extents (`7083-7100`). A created file that was never fsynced keeps full sync even after `sync`; unmount and mount again to get the fast form.

## check: fallback to a full commit, no log left [BTRFS-LOG]

fsync then commits the transaction (`file.c:1701` ff.): the result has `log_root` 0 and the data is in the committed trees.

| Condition | Pointer |
|---|---|
| mount `notreelog` | 7609 |
| subvolume with root refs 0 (deleted) | 7614 |
| inode in a subvolume created in this transaction | 7623 |
| a new block group/chunk was allocated in this transaction (affects every fsync of it) | `block-group.c:3041 btrfs_make_block_group` |
| rename or exchange where either entry is a subvolume (every later fsync of the transaction) | `inode.c:8405, 8418, 8720` |
| directory logged in full whose `last_unlink_trans` is this transaction: a new subvolume was made in it (`ioctl.c` create_subvol), a snapshot or subvolume was deleted from it, a subdirectory renamed itself, or an entry was moved out of it to another directory while neither the directory nor the moved inode was logged | 7034; `7947 btrfs_record_unlink_dir`, 8012, 8034 |
| therefore: the moved directory itself fsynced; an unlogged file moved across directories and then fsynced (its old parent gets logged) | 7034, 7704 |
| a parent of the inode (committed refs) was deleted in this transaction | `7263 btrfs_log_all_parents` |
| file with >= 2 links that has an INODE_EXTREF, when ancestors must be logged (new file, or renamed/linked/unlinked in this transaction): -EMLINK | `7500 log_all_new_ancestors` |
| more than 10 conflicting inodes (names that belonged to another inode in the committed tree) | 34 MAX_CONFLICT_INODES, `6110 add_conflicting_inode` |
| conflicting inode is a directory renamed/moved in this transaction | `6083 can_log_conflicting_inode`, 6219, 6303 |
| any error while logging or syncing (ENOSPC, I/O, > 32768 changed extents -EFBIG) | 7716, `5330 btrfs_log_changed_extents`, 3297 ff. |
| zoned-only cases | `276 start_log_trans` |

## operation: which inodes besides the fsynced one are logged [BTRFS-LOG BTRFS-DIR BTRFS-LINK]

`7596 btrfs_log_inode_parent`:
- Regular file that is old (created before this transaction) and never renamed/linked/unlinked in it: only itself (7650).
- Unlinked/renamed/linked in this transaction (`last_unlink_trans`): every parent in the **committed** refs is logged in full (`7263`), so its index entries and deletion ranges reach the log.
- New ancestors (generation = this transaction) are logged "exists only" (`7500`). A new name in an old parent is not logged as a directory; replay makes it from the INODE_REF.
- A logged directory: every new index entry's inode is logged too (`5887 log_new_dir_dentries`): files "exists only", directories in full, recursively.
- "Exists only" inode item: generation 0 unless already logged, size = committed size (0 for a new inode), never above the current size (`4584 fill_inode_item`, `5431 get_inode_size_to_log`). Its data extents are not logged.
- A new name over one that belongs to another committed inode: that inode is logged "exists only" too (conflict); if it no longer exists and was not a directory, nothing is logged for it (`6110`).

## operation: link and rename update the log [BTRFS-LOG BTRFS-LINK]

`8061 btrfs_log_new_name`: does nothing to the log unless the inode, or for a rename the old directory, was already logged in this transaction. Otherwise it removes the old index entry from a logged old directory (or records a range for it, 8182) and logs the inode "exists only", with all parents. It does not sync the log: a later fsync (of anything, with a change) must. Unlink of a logged entry deletes it from the log (`3878`, `3916`; `inode.c` `__btrfs_unlink_inode`). `btrfs_record_unlink_dir` marks an unlinked or renamed inode so the next fsync of it logs its committed parents.

Consequence: rename across directories that must leave a log needs `change f; fsync f; mv f other/; fsync f`.

## operation: logging a directory [BTRFS-LOG BTRFS-DIR]

`4480 log_directory_changes`, `4221 log_dir_items`, `4108 process_dir_items_leaf`:
- Only DIR_INDEX entries created in this transaction are copied. No DIR_ITEM is written.
- DIR_LOG_INDEX (key: dir, 72, first index; value: last index) is written for gaps between the older entries that stay (`4156`), from before the first to the next key, up to all ones at the end (4395). Indexes of older entries that stay are outside every range.
- Deletions still pending in memory are written as ranges over consecutive indexes (6643, 6689).
- Directory inode item: full; its xattrs are logged.

## operation: logging file extents and checksums [BTRFS-LOG BTRFS-FILE BTRFS-CSUM]

- Fast path: each changed extent map of this generation becomes one EXTENT_DATA (regular or prealloc, compressed as written); a hole map has `disk_bytenr` 0 (`5110 log_one_extent`). Its csums go to EXTENT_CSUM items of the log (`4992 log_extent_csums`).
- Full path: items copied from changed leaves, including unchanged neighbouring extents; with NO_HOLES, when the file has preallocation or fewer bytes than its size, explicit hole items (`disk_bytenr` 0) are added for each gap and for the tail (`5580 btrfs_log_holes`).
- Prealloc extents beyond i_size are logged apart (`5200`).
- Inline data is copied as the inline item.
- `nbytes` of the logged inode item is not set by `fill_inode_item` (4584): whatever the leaf buffer holds; replay ignores it.

## operation: freeze the log on disk [BTRFS-LOG]

Recipe (all stubs): mkfs; mount `-o commit=300`; setup; `sync` (and `umount`, mount again where marked REMOUNT); operations; FSYNC; then stop without sync or unmount.

- FSYNC P = open P (a directory with O_DIRECTORY) and fsync(2). `tools/corpus/common/fsop.py` has no fsync operation at this time; the build needs one (or `xfs_io -c fsync`, presence in the VM unobserved).
- Preferred stop: `fsop.py crash poweroff $MOUNT` as last step: sysrq `o`, no sync (`tools/corpus/phase2/vmjob.py:24-27`; disks are `cache=none`). `fsop.py:363` sends the ext4 ioctl for its other modes; do not use them here.
- Also possible: btrfs `BTRFS_IOC_SHUTDOWN` with flag NOLOGFLUSH (2); LOGFLUSH and DEFAULT freeze first, which commits and drops the log (`ioctl.c:5163`). The pinned VM kernel config has DM_FLAKEY and DM_LOG_WRITES (`setup-vm-kernel.sh:75`); `dmsetup` in the VM unobserved. Copying the image while the VM runs is not needed.
- Keep data small so no chunk is allocated (else full commit). After the run check `dump-super` `log_root != 0`; 0 means a fallback or a commit happened.

## case: log forms, command sequences (BTRFS-VAL-LOG-001..BTRFS-VAL-LOG-007) [BTRFS-LOG]

`m`=mount point. "After" = content seen once mounted (replayed).

| Stub | Sequence after baseline | After replay |
|---|---|---|
| BTRFS-VAL-LOG-001, BTRFS-VAL-LOG-001 | `sync`; write 64 KiB to new `m/new`; FSYNC it; crash | `new` with its data; log blocks generation = super + 1 |
| BTRFS-VAL-LOG-001 | same as BTRFS-VAL-LOG-001, image >= 64 MiB | mirror at 64 MiB has `log_root` 0, same generation |
| BTRFS-VAL-LOG-002 (log root level 1) | mkfs `-n 4096`; 12 subvolumes, `sync`; in each write a small file and FSYNC it; crash (log ROOT_ITEM ~464 bytes, 8 per 4 KiB leaf; 16 KiB nodes need > 35) | all 12 files |
| BTRFS-VAL-LOG-002 (subvolume log level >= 1) | mkfs `-n 4096`; `sync`; create and FSYNC 100 files of 8 KiB; crash | 100 files |
| BTRFS-VAL-LOG-003 | subvolumes `a`, `b`, `sync`; create first file in each (both inode 257), different data, FSYNC both; crash | each subvolume has its own file |
| BTRFS-VAL-LOG-004 | not producible: a log's subvolume leaves the committed root tree only at a commit, which also drops the log. Field edit on BTRFS-VAL-LOG-001 or BTRFS-VAL-LOG-003: change the log ROOT_ITEM key offset to an unused subvolume id | log skipped (reader trace) |
| BTRFS-VAL-LOG-001 | `mkdir m/d`; `sync`; write `m/d/new`; FSYNC `new` only; crash. Log: inode item, INODE_REF, extents; `d` not logged | `d/new` |
| BTRFS-VAL-LOG-005 | `mkdir m/d`; `sync`; write `m/d/f1`, `mkdir m/d/s`; FSYNC `m/d`; crash. Log: DIR_INDEX only | `f1` present but empty (size 0, exists-only log), directory `s` |
| BTRFS-VAL-LOG-006 | the driver writes no DIR_INDEX whose inode is in neither tree (it logs the inodes of new entries, and unlink removes the entry from the log). Field edit on BTRFS-VAL-LOG-005: change the child objectid of the DIR_INDEX | name not added |
| BTRFS-VAL-LOG-007 | write 8 KiB `m/f`, `mkdir m/d`, `sync`; `chmod 600 m/f`; `ln m/f m/d/g`; FSYNC `m/d`; crash. Log: inode of `f` with generation 0, size 8192 | `d/g` and `f` with the committed mode and data, 2 links |

## case: inode and data forms (BTRFS-VAL-LOG-008..BTRFS-VAL-LOG-014) [BTRFS-LOG BTRFS-INODE BTRFS-FILE BTRFS-XATTR]

"old" = 64 KiB file written, `sync`, REMOUNT.

| Stub | Sequence | After replay |
|---|---|---|
| BTRFS-VAL-LOG-008 | O_TMPFILE in `m`, write, fsync the descriptor; or open old file, `unlink`, write, fsync the descriptor; crash. Log inode item nlink 0 (`7120` commits the delayed inode first) | tmpfile form: nothing appears. Old-file form: the committed parent is logged and the name is gone |
| BTRFS-VAL-LOG-009, BTRFS-VAL-LOG-009 | old `f`; `dd bs=4096 seek=1 count=1 conv=notrunc` new bytes; FSYNC `f`; crash. Log: one EXTENT_DATA at 4096 and its EXTENT_CSUM (BTRFS-VAL-LOG-009 and BTRFS-VAL-LOG-009 are one image) | middle 4 KiB new, rest old; committed extent split |
| BTRFS-VAL-LOG-010 | old `f`; `truncate -s 10000`; FSYNC `f`; crash (full path: smaller size) | size 10000; old bytes of the last sector stay on disk past it |
| BTRFS-VAL-LOG-011 (punch) | old `f`; `fallocate -p -o 4096 -l 8192`; FSYNC `f`; crash. Log: item with `disk_bytenr` 0 | zeros at 4096..12288 |
| BTRFS-VAL-LOG-011 (truncate and extend) | old `f`; `truncate -s 4096`; `truncate -s 65536`; FSYNC `f`; crash | first 4 KiB old, rest zero |
| BTRFS-VAL-LOG-010 | the image of BTRFS-VAL-LOG-009 or BTRFS-VAL-LOG-010 | `stat` blocks = committed value adjusted by the replayed extents |
| BTRFS-VAL-LOG-012 | old `f`; `chmod 600`, `chown 1000:1000`, `touch -d` a fixed time; FSYNC `f`; crash (generation not 0) | new mode, owner, times; data unchanged |
| BTRFS-VAL-LOG-013 | `f` with `user.a=1`, `sync`, REMOUNT; `setfattr -n user.a -v 2`, add `user.b`; FSYNC `f`; crash. Names sharing one hash item: use the colliding names of `driver-dir.md` "name hash" (collision for attribute names unobserved) | `user.a`=2, `user.b` present |
| BTRFS-VAL-LOG-014 | `f` with `user.a`, `user.b`, `sync`, REMOUNT; `setfattr -x user.a`; FSYNC `f`; crash. Variant: remove the only attribute (log has no XATTR_ITEM) | removed attribute absent |

## case: names, directories and links (BTRFS-VAL-LOG-015..BTRFS-VAL-LOG-019) [BTRFS-LOG BTRFS-DIR BTRFS-LINK]

| Stub | Sequence | After replay |
|---|---|---|
| BTRFS-VAL-LOG-015 same directory | `d/a` old, `sync`; `mv d/a d/b`; FSYNC `d/b`; crash. Log: ref `b`, parent `d` logged with range over `a` | only `d/b` |
| BTRFS-VAL-LOG-015 other directory | `d/a`, `e/`, `sync`; `chmod 600 d/a`; FSYNC `d/a`; `mv d/a e/b`; FSYNC `e/b`; crash | only `e/b`. Without the first fsync: full commit, no log. FSYNC of only the new directory `e`: effect unobserved |
| BTRFS-VAL-LOG-016 rename over | `x`, `y` with different data, `sync`; write new `z`; `mv z x` (replace); FSYNC `x`; crash | `x` is the new inode; old `x` gone |
| BTRFS-VAL-LOG-016 delete and create | `sync` with `x`; `rm x`; write new `x`; FSYNC; crash | new `x` |
| BTRFS-VAL-LOG-017 | `d` with `a b c`, `sync`; `rm d/b`; FSYNC `d`; crash. Log: DIR_LOG_INDEX over `b`'s index | `b` gone, `a c` stay |
| BTRFS-VAL-LOG-017 | `d` with `f01..f09`, `sync`; `rm d/f03 d/f07`; create `d/g`; FSYNC `d`; crash. Several ranges; `f01 f02 f04..` lie outside them | the two gone, others kept though not logged, `g` present |
| BTRFS-VAL-LOG-017 | `d/s/{x,y}`, `sync`; `rm -r d/s`; FSYNC `d`; crash. The log covers `s`'s name in `d` | `d/s` and its files gone |
| BTRFS-VAL-LOG-018 | the image of BTRFS-VAL-LOG-017 and BTRFS-VAL-LOG-017 with a new name of another length | size of `d` = 2 x sum of name lengths |
| BTRFS-VAL-LOG-019 add | old `f`, `e/`, `sync`; `ln f e/g`; FSYNC `f`; crash (second form `ln f g` in the same directory) | both names, 2 links (counted) |
| BTRFS-VAL-LOG-019 remove | `f`, `g` linked, `sync`; `rm g`; FSYNC `f`; crash | `f`, 1 link |
| BTRFS-VAL-LOG-019 last name | `sync` with `d/f`; `rm d/f`; FSYNC `d`; crash | inode gone |
| BTRFS-VAL-LOG-019 INODE_EXTREF | many long-named links until extrefs exist (`driver-dir.md` "INODE_REF to INODE_EXTREF"), `sync`, REMOUNT; `setfattr` on the file; FSYNC it; crash (no ancestors needed, so no -EMLINK; that the extref leaf is copied is a hypothesis). A new link/rename on such a file gives a full commit | names and link count unchanged |

## check: forms this driver does not write (BTRFS-VAL-LOG-020, BTRFS-INV-LOG) [BTRFS-LOG BTRFS-INV-LOG]

- BTRFS-VAL-LOG-020 (DIR_ITEM copies, DIR_LOG_ITEM type 60): v7.3 logs neither. Which released kernel last wrote them: unobserved. Without that era, build by field edit (insert items into a log leaf) on BTRFS-VAL-LOG-017.
- an unknown invariant, an unknown invariant: super edits on the BTRFS-VAL-LOG-001 image. BTRFS-INV-LOG-001: corrupt the log root block of BTRFS-VAL-LOG-001. an unknown invariant: edit the extent type of an EXTENT_DATA in the log tree of BTRFS-VAL-LOG-009. BTRFS-GRD-LOG-024: edit `end` of the DIR_LOG_INDEX of BTRFS-VAL-LOG-017 below its key offset. All need the image frozen with a log; `btrfs check` handling in the reader trace and `preflight/facts/answers.md`.
