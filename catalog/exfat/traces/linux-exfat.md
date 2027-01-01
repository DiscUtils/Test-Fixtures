# Trace: linux-exfat (v7.3) as writer

Writer trace of `linux:fs/exfat/`, with one section for `drivers/staging/exfat` (v5.6). Nothing was run. All v7.3 pointers are
`linux:fs/exfat/<file>`. A claim the code cannot settle is marked `unobserved`. "Set" means File + Stream Extension + File Name
entries + benign secondaries. "dpc" means dentries per cluster (cluster size / 32).

## create

Path: VFS lookup (negative dentry) then `linux:fs/exfat/namei.c:555 exfat_create` → `exfat_set_volume_dirty` →
`linux:fs/exfat/namei.c:462 exfat_add_entry` (name conversion, slot search, `exfat_init_dir_entry`, `exfat_init_ext_entry`,
`exfat_put_dentry_set`).

- Guards: forced shutdown gives EIO (`namei.c:565 exfat_create`). VolumeDirty is set **before** the name is checked
  (`namei.c:569 exfat_create`), so a refused name (EINVAL) still leaves the volume dirty until unmount. A name error or a
  full volume (ENOSPC) writes no set.
- No cluster is allocated for the new file.
- File entry (`linux:fs/exfat/dir.c:429 exfat_init_dir_entry`): zeroed, type 85h, FileAttributes = Archive (20h)
  (`dir.c:372 exfat_set_entry_type`). Create, LastModified and LastAccessed are all the current time, with UtcOffset 80h
  (valid, UTC). Create and LastModified have a 10ms increment; LastAccessed has 2-second resolution and no increment field
  (`linux:fs/exfat/misc.c:93 exfat_set_entry_time`). The mode passed to create is not used.
- Stream Extension (`dir.c:397 exfat_init_stream_entry`): zeroed, type C0h, GeneralSecondaryFlags **01h** (AllocationPossible,
  NoFatChain clear) because size is 0, FirstCluster 0, ValidDataLength 0, DataLength 0.
- NameLength, NameHash, C1h entries and SecondaryCount come from `dir.c:491 exfat_init_ext_entry`; SecondaryCount =
  1 + ceil(NameLength / 15).
- Parent: mtime and ctime are updated in memory, and its own set is rewritten at writeback, or at once on a DIRSYNC directory
  that grew (`namei.c:577 exfat_create`). The root has no set, so nothing is written for it
  (`linux:fs/exfat/inode.c:33 __exfat_write_inode`).

## mkdir (default, zero_size_dir off)

Path: `linux:fs/exfat/namei.c:828 exfat_mkdir` → `exfat_add_entry(TYPE_DIR)`: the slot is found in the parent first, then
`linux:fs/exfat/dir.c:292 exfat_alloc_new_dir` allocates one cluster and zeroes it.

- Order matters: the parent may grow (taking a cluster) before the new directory's cluster is taken (`namei.c:489 exfat_add_entry`,
  "must be called before alloc_cluster()").
- The new cluster is allocated with NoFatChain, so no FAT entry is written for it (`linux:fs/exfat/fatent.c:421 exfat_alloc_cluster`).
  `fatent.c:383 exfat_zeroed_cluster` writes zeros to every sector. There are **no "." or ".." entries** and no other content:
  the first byte is the end marker.
- File entry attributes = Directory (10h) only, no Archive (`dir.c:372 exfat_set_entry_type`).
- Stream Extension: flags 03h (NoFatChain), FirstCluster = the new cluster, DataLength = ValidDataLength = cluster size.
- If the allocation fails the set is released unwritten (`namei.c:497 exfat_add_entry`). A parent cluster added for the slot stays.

## mkdir with zero_size_dir

Mount option `zero_size_dir` (`linux:fs/exfat/super.c:259 exfat_parameters`, off by default). `namei.c:495 exfat_add_entry` skips
`exfat_alloc_new_dir`: the new directory's Stream Extension has flags **01h**, FirstCluster 0, ValidDataLength = DataLength = 0
(`dir.c:397 exfat_init_stream_entry`). No cluster or bitmap change. The first entry created inside it allocates its first
cluster (see "directory growth"). rmdir of it frees nothing (`namei.c:874 exfat_check_dir_empty` returns empty for EOF).

## placement of a new set and reuse of deleted entries

Path: `linux:fs/exfat/namei.c:296 exfat_find_empty_entry` → `namei.c:203 exfat_search_empty_slot` →
`linux:fs/exfat/dir.c:912 exfat_get_empty_dentry_set`.

- A slot is N **consecutive** entries, each 00h or deleted (type 01h-7Fh), where N = 2 + ceil(len/15) (plus preserved benign
  secondaries on rename). It is first fit: the earliest long enough run, so deleted entries are reused before the unused tail
  (`dir.c:849 exfat_validate_empty_dentry_set`).
- A run may mix deleted and unused entries. It may cross sector and cluster boundaries, following the directory's FAT chain or
  NoFatChain run (`linux:fs/exfat/dir.c:745 __exfat_get_dentry_set`). Nothing is padded to keep a set inside a sector or cluster.
- A deleted run shorter than N is skipped. Its old entries keep their bytes.
- A live entry found after a 00h entry inside a candidate run is a file system error (EIO, and remount read-only by default).
  A deleted entry after 00h is tolerated (`dir.c:849 exfat_validate_empty_dentry_set`).
- The search starts at a hint recorded by the preceding lookup of the name: the first run of N free entries, or a free tail
  (`dir.c:935 exfat_set_empty_hint`, `dir.c:977 exfat_find_dir_entry`). If the lookup saw no usable slot, the hint is the
  directory's end and a cluster is allocated at once (`namei.c:220 exfat_search_empty_slot`). A rename needing more entries than
  the looked-up name scans forward from the hint.
- The leftover deleted entries of a longer old set that follow a new, shorter set stay as deleted entries.
- Fresh-directory order: sets are packed from entry 0 (subdirectory) or after the volume label, bitmap and up-case entries (root).
  Which of those precede is the formatter's choice.

## end marker and the last entry of a cluster

- The driver **never writes a 00h type** into an existing directory: deletion only clears InUse (see "unlink").
  The end marker is whatever zero bytes remain: the zeros of a fresh or newly added cluster
  (`linux:fs/exfat/fatent.c:383 exfat_zeroed_cluster`).
- A set may end exactly on the last entry of the directory's last cluster. Then **no end marker exists**, and no cluster is
  allocated just to hold one: growth happens only when `dentry + num_entries > total_entries`
  (`linux:fs/exfat/namei.c:240 exfat_search_empty_slot`).
- A set may also start in the last entries of one cluster and continue in the next, including a newly added one: the trailing
  free entries of the old cluster plus the new cluster form one run (`namei.c:296 exfat_find_empty_entry`,
  `hint_femp.count += dentries_per_clu`).

## directory growth past a cluster, NoFatChain and zeroing

Path: `linux:fs/exfat/namei.c:296 exfat_find_empty_entry` (one cluster per step) → `linux:fs/exfat/fatent.c:421 exfat_alloc_cluster`
→ `fatent.c:383 exfat_zeroed_cluster` → FAT links.

- Guard: a directory already holding 8388608 entries (256 MB) gives ENOSPC (`namei.c:267 exfat_check_max_dentries`). No free
  cluster gives ENOSPC.
- Hint = last cluster + 1, the chain flags inherited from the directory.
  - **NoFatChain directory, next cluster free:** stays NoFatChain; only the bitmap bit changes, no FAT write.
  - **NoFatChain directory, next cluster in use (or the last cluster is the heap's last):** the allocator takes the next free cluster
    (wrapping), and the directory **converts to a FAT chain**: `fatent.c:187 exfat_chain_cont_cluster` writes FAT entries for the
    old contiguous clusters ending in FFFFFFFFh, the new cluster's FAT entry is FFFFFFFFh, the old last entry then points to it
    (`namei.c:345-360 exfat_find_empty_entry`, `fatent.c:488 exfat_alloc_cluster`). Flags become 01h.
  - **Already a FAT chain** (including the root, `linux:fs/exfat/super.c:353 exfat_read_root`): the new cluster gets
    FFFFFFFFh and the previous last points to it, even when adjacent. It never converts back to NoFatChain.
  - **Empty (size 0) directory:** the cluster is searched from the allocation pointer, flags NoFatChain (03h); FirstCluster is set
    (`namei.c:330 exfat_find_empty_entry`).
- The new cluster is **zero-filled in full** before use.
- The directory's in-memory DataLength and ValidDataLength grow by one cluster; its own set gets DataLength, ValidDataLength,
  flags and FirstCluster at writeback (`linux:fs/exfat/inode.c:22 __exfat_write_inode`). The root has no set.
- Directories never shrink: no code frees trailing directory clusters after deletions.
- Allocation pointer: it starts at cluster 2 on each mount (`super.c:513`), is left at the search start of the last allocation
  (`fatent.c:517 exfat_alloc_cluster`), and the search is first free bit from there, wrapping
  (`linux:fs/exfat/balloc.c:246 exfat_find_free_bitmap`). Freed clusters below the pointer are reused only after a wrap or remount.
  So a non-contiguous directory arises when other files are allocated between growth steps, or when the next cluster is taken.

## rename in the same directory

Path: `linux:fs/exfat/namei.c:1266 exfat_rename` → `namei.c:1160 __exfat_rename` → `namei.c:1003 exfat_rename_file`.
`extra` = entries beyond the File Name entries implied by the old NameLength (`namei.c:990 exfat_count_extra_entries`);
total = new name entries + 2 + extra.

- Guards: flags other than RENAME_NOREPLACE give EINVAL (`namei.c:1281`); the new name is converted and checked (see "name
  conversion"); a non-empty target directory gives ENOTEMPTY (`namei.c:1190 __exfat_rename`).
- **Shorter or same number of entries** (old count >= total): rewritten **in place**. SecondaryCount, NameLength, NameHash
  and the C1h entries are rewritten, the preserved benign entries move up to follow the new name, the surplus entries at the end
  get InUse cleared (41h, 40h, or 60h and 61h for benign ones; other bytes unchanged), SetChecksum is recomputed
  (`linux:fs/exfat/dir.c:491 exfat_init_ext_entry`).
- **Longer** (more entries than before): a new slot is found by first fit while the old set is still live (so it cannot overlap
  the old one). File and Stream entries are copied, names are written, benign entries copied, then the old set is marked
  deleted without freeing clusters (`namei.c:1003 exfat_rename_file`). The directory may grow.
- A longer name that stays within the same number of C1h entries is in place.
- Files gain the Archive attribute; directories do not (`namei.c:1044`, `namei.c:1074`).
- Data clusters, FirstCluster, DataLength and NoFatChain are carried over unchanged.
- Rebuilt C1h entries have GeneralSecondaryFlags 00h and zero padding (`dir.c:411 exfat_init_name_entry`). File and Stream bytes
  (including reserved ones) are kept.
- Later writeback of the moved inode rewrites FileAttributes and all three timestamps from memory, so their UtcOffset bytes become
  80h and the times are converted to UTC (`linux:fs/exfat/inode.c:22 __exfat_write_inode`, `namei.c:1315 exfat_rename`).
- Side effect: the **new parent directory's CreateTimestamp is set to now** (`namei.c:1303 exfat_rename`, `i_crtime`), written at
  that directory's writeback (not for the root).
- A rename that changes only case: the lookup of the new name finds the same inode, so the VFS does nothing
  (`namei.c:34 exfat_d_revalidate` comment). The observed result is `unobserved`.

## rename across directories

`linux:fs/exfat/namei.c:1089 exfat_move_file`: always a new set in the destination (first fit, may grow it), File and Stream
copied, new name and hash, benign secondaries copied byte for byte, the old set marked deleted (clusters kept). Archive is added to
files. No ".." entry exists to update. In memory, a moved directory changes the parents' link counts only.

Rename over an existing target (either kind of rename): the new set is written first, then the target set is marked deleted and its
benign secondaries' clusters freed (`namei.c:1228 __exfat_rename`). A target directory's clusters are freed at once; a target
file's clusters are freed when its inode is evicted (see "unlink"). The old target's slot is not reused for the new name.

## unlink

`linux:fs/exfat/namei.c:777 exfat_unlink`: `exfat_set_volume_dirty`, then `linux:fs/exfat/dir.c:541 exfat_remove_entries`
(all entries of the set, `free_benign` true).

- Each entry's type has bit 7 cleared (85h→05h, C0h→40h, C1h→41h, E0h→60h, E1h→61h) (`dir.c:372 exfat_set_entry_type`,
  `linux:fs/exfat/exfat_raw.h:42 EXFAT_DELETE`). **Nothing else changes**, not SetChecksum, name, FirstCluster or DataLength.
- Vendor Allocation clusters are freed at once (`dir.c:460 exfat_free_benign_secondary_clusters`, when AllocationPossible set and
  FirstCluster and DataLength non-zero). NoFatChain or FAT walk follows the entry's flags.
- The file's own clusters are freed when the inode is evicted (last close): `linux:fs/exfat/inode.c:445 exfat_evict_inode` →
  `linux:fs/exfat/file.c:200 __exfat_truncate`. **Only the bitmap bits are cleared**; FAT entries are not zeroed, and the deleted
  set is not updated (`inode.c:30 __exfat_write_inode` returns for deleted inodes). `fatent.c:232 __exfat_free_cluster`.
- With `discard`, freed ranges are TRIMmed.
- Parent times are updated and written at writeback.
- Crash between delete and eviction: clusters stay marked used with no set referencing them (from the order of the code;
  `unobserved` as an outcome).

## rmdir

`linux:fs/exfat/namei.c:919 exfat_rmdir`: `exfat_check_dir_empty` reads until the first 00h entry; only File entries count
(deleted and other types do not, `namei.c:874 exfat_check_dir_empty`), else ENOTEMPTY. Then the set is marked deleted as for
unlink (benign clusters freed), and the directory's clusters are freed at eviction with its cached flags, without zeroing them.
The parent is not shrunk.

## name conversion and refused characters

`linux:fs/exfat/namei.c:398 __exfat_resolve_path`, then `linux:fs/exfat/nls.c:493 exfat_utf8_to_utf16` (utf8) or
`nls.c:595 exfat_nls_to_ucs2` (other iocharset).

- Trailing periods are stripped from the name (`namei.c:64 exfat_striptail_len`), so "a." stores "a". With `keep_last_dots`
  creation of a name ending in "." gives EINVAL. A name of only periods gives ENOENT. **Leading and trailing spaces are kept**
  (`namei.c:425` comment).
- Refused with EINVAL on create and rename: any code unit below 0020h, and `" * / : < > ? \ |` (`nls.c:399 bad_uni_chars`;
  "/" cannot reach the driver). Lookup accepts them.
- More than 255 UTF-16 units: ENAMETOOLONG (utf8). Input longer than 255*6 bytes: ENAMETOOLONG (`namei.c:420`).
- utf8: invalid sequences (including an encoded surrogate) give an error (`linux:fs/nls/nls_base.c utf8s_to_utf16s`, EINVAL).
  Supplementary characters become a surrogate pair counting 2 toward NameLength, split across C1h entries wherever the 15-unit
  boundary falls. So this writer cannot create an unpaired surrogate.
- Other iocharset: a byte the charset cannot convert becomes `_` and marks the name lossy, so create fails with EINVAL.
  Conversion stops after 255 units, so a longer name is silently cut (`nls.c:607 exfat_nls_to_ucs2`). BMP only.
- Stored form is the name as given (original case); no normalisation.
- C1h entries: `dir.c:411 exfat_init_name_entry` writes flags 0 and 15 units, **zero-filling every unit past the end**. A name of
  exactly 15, 30, ... units has no terminator. NameLength (`dir.c:491`) counts UTF-16 units. A 255-unit name needs 17 C1h
  entries, SecondaryCount 18.
- Case-insensitive duplicates cannot be created: lookup matches through the up-case table first.

## name hash and up-casing

- Each UTF-16 unit is up-cased with the **volume's** up-case table (`linux:fs/exfat/nls.c:452 exfat_toupper`; 0 entry means
  identity), and NameHash is the 16-bit rotate-right-add over the up-cased name's little-endian bytes, 2*NameLength of them
  (`nls.c:527 exfat_utf8_to_utf16`, `linux:fs/exfat/misc.c:137 exfat_calc_chksum16`). The stored name keeps its original case.
- Surrogate units are up-cased individually (identity in the usual tables), so two supplementary letters differing only in case
  are different names.
- Table source: the on-disk table if its checksum and length are good; otherwise the driver's built-in table is used
  (`nls.c:738 exfat_create_upcase_table`, `nls.c:702 exfat_load_default_upcase_table`), and hashes written then follow the built-in
  table. The driver never writes the up-case table.
- A hash collision is harmless: lookup also compares length and the names.

## set checksum

`linux:fs/exfat/dir.c:560 exfat_update_dir_chksum`: 16-bit rotate-right-add over all 32 bytes of every entry of the set in order,
including benign secondaries, skipping bytes 2 and 3 of the File entry (`misc.c:137`). Recomputed on create, rename
(`dir.c:491`) and every writeback (`inode.c:22`). Not recomputed on deletion, so a deleted set holds its old value, which no
longer matches its type bytes.

## FAT_IOCTL_SET_ATTRIBUTES and chmod

`linux:fs/exfat/file.c:444 exfat_ioctl_set_attributes`:

- The request is masked to ReadOnly, Hidden, System, Archive; Directory is forced on a directory. Reserved bits and bit 3 cannot
  be set. Omitting Archive clears it.
- Guards: root only accepts exactly Directory (EINVAL); changing or keeping System needs CAP_LINUX_IMMUTABLE (EPERM);
  security hooks; then `exfat_setattr` with a derived mode.
- `file.c:350 exfat_setattr`/`file.c:163 exfat_sanitize_mode`: a mode that cannot be represented is dropped silently.
  The attributes are then saved (`exfat_save_attr`, `linux:fs/exfat/exfat_fs.h:365`) and the inode marked dirty; the File entry
  is written at writeback, which also sets VolumeDirty (`inode.c:46`).

chmod (`file.c:350 exfat_setattr`): only the write bits have an on-disk effect. Removing all write bits on a file sets ReadOnly
when `fmask` leaves write bits (`exfat_fs.h:328 exfat_mode_can_hold_ro`); adding them clears it. Changes of r/x bits, or partial
write bits, return success but are dropped. A directory's ReadOnly bit is not tied to its mode: it is kept in memory and can
be set only through the ioctl. Other mode bits and foreign uid/gid give EPERM.

Writeback (`inode.c:61 __exfat_write_inode`) writes FileAttributes = cached attr (`ATTR_RWMASK` = Hidden, System, Volume bit 3,
Directory, Archive) plus Directory and ReadOnly (`exfat_fs.h:354 exfat_make_attr`, `exfat_raw.h:75`). **Reserved bits 6-15 are
cleared** by the first writeback of that entry; bit 3 is kept.

Other fields at writeback: the Stream Extension's flags byte is written from the value read from disk (`namei.c:600 exfat_find`),
so reserved flag bits survive unless the chain type changes; with DataLength 0 it becomes 01h and FirstCluster 0. Reserved bytes
of the File and Stream entries are not touched.
Truncation and writes add Archive (`file.c:254`); data write paths are outside this trace.

## benign secondaries

The driver never creates a Vendor Extension or Vendor Allocation entry.

- Rename (both kinds) keeps every entry beyond the name, byte for byte, after the new name, counts them in SecondaryCount and
  SetChecksum, and keeps their clusters (`namei.c:1003 exfat_rename_file`, `namei.c:1089 exfat_move_file`).
- Unlink, rmdir and rename-over clear their InUse bit and free allocations of Vendor Allocation (and any benign secondary with
  AllocationPossible, a FirstCluster and a length) (`dir.c:460`).
- Attribute or time writeback rewrites only the File and Stream entries; benign ones stay and are included in the checksum
  (`inode.c:22`; the set is read with all entries through `exfat_get_dentry_set_by_ei`).
- The benign entries of a set are counted as preserved if they follow the NameLength-implied C1h entries, so surplus C1h entries
  are carried as "extra" too (`namei.c:990`).
- Benign primary entries (GUID, TexFAT padding) are never written, moved or deleted; their slots are not free
  (`dir.c:849 exfat_validate_empty_dentry_set`).

## VolumeDirty set and clear

`linux:fs/exfat/super.c:72 exfat_set_vol_flags`:

- Set (bit 1, value 0002h) before: create, mkdir, unlink, rmdir, rename, truncate, inode writeback, cluster allocation for data,
  volume label set (`namei.c:569`, `801`, `842`, `957`, `1212`; `file.c:213`; `inode.c:46`, `181`).
- Cleared **only at unmount** (`super.c:44 exfat_put_super`) and on remount (`super.c:767 exfat_reconfigure`). sync and fsync do
  not clear it. A crash or pulled device leaves it set.
- The boot sector is written synchronously with FUA and preflush when the value changes, and only then. Read-only mounts write
  nothing.
- A volume mounted already dirty keeps VolumeDirty after unmount; MediaFailure is retained too
  (`super.c:511-512`). ActiveFat, ClearToZero and reserved bits are read and written back unchanged.
- Only bytes 106-107 of sector 0 change. The backup boot sector is not updated, PercentInUse (byte 112) is never written.

## boot checksum

The driver verifies the Main Boot Checksum at mount (`linux:fs/exfat/super.c:550 exfat_verify_boot_region`) and never writes it.
It stays valid across mounts because VolumeFlags (106, 107) and PercentInUse (112) are excluded
(`linux:fs/exfat/misc.c:150 exfat_calc_chksum32`). Nothing in either boot region is otherwise written.

## symlinks, links, special files

`linux:fs/exfat/namei.c:1341 exfat_dir_inode_operations` has no link, symlink or mknod: the VFS refuses them. No file type beyond
file and directory is written.

## staging driver (v5.4 to v5.6): the bytes after a name end

All pointers `linux:drivers/staging/exfat/<file>:<line>@v5.6`; v5.4 has the same `init_name_entry`, `init_file_entry` and
`nls_cstring_to_uniname` bodies.

- `exfat_core.c:1000 init_name_entry` sets type C1h and flags 0, then writes units two bytes at a time and **breaks after writing
  the 0000h terminator**. The remaining bytes of the 30-byte name field are **not written**: they keep what the slot held before.
  When the name's length is a multiple of 15 no terminator is written and nothing is left over.
- Leftovers appear when the slot held other data: a reused deleted set, or an in-place rename to a shorter name in the same entry
  count (`exfat_core.c:2376` in `rename_file`, then `exfat_delete_dir_entry` on the surplus, `exfat_core.c:1091`). In a zeroed
  cluster (`exfat_core.c:128 clear_cluster`) they are zeros.
- They are covered by SetChecksum (the sum runs over whole entries), so the set is valid. NameLength and NameHash exclude them.
- Similarly `init_file_entry` (`exfat_core.c:976`) and `init_strm_entry` (`exfat_core.c:991`) set only named fields and do not zero
  the entry first, so reserved bytes of a reused slot may hold old values. `init_file_entry` zeroes the three 10ms fields.
- Name rules differ from fs/exfat (`exfat_nls.c:142 nls_cstring_to_uniname`): **trailing spaces** and then trailing periods are
  stripped; with a loaded NLS table the bad characters are refused and at most 255 units are taken; the branch without a table
  (only if `load_nls` failed) checks no characters. Up-casing for the hash uses `nls_upper`.
- Create and rename in this driver beyond the name bytes: outside this section's scope.

## stubs: answers

- EXFAT-VAL-DIR-001: see "end marker and the last entry of a cluster": produced when the sets fill the last cluster exactly.
- EXFAT-VAL-DIR-002: mkdir writes no "." or "..". EXFAT-VAL-DIR-003: "mkdir with zero_size_dir".
- EXFAT-VAL-DIR-004, EXFAT-VAL-DIR-005: placement and growth sections (straddling sets; FAT-chain conversion; NoFatChain kept when the
  next cluster is free, with no FAT writes).
- EXFAT-VAL-DIR-007, EXFAT-VAL-DIR-008: growth limit 8388608 entries; the root always grows as a FAT chain.
- EXFAT-VAL-ENTRY-003: unlink leaves 05h/40h/41h entries with all other bytes. EXFAT-VAL-ENTRY-006 to EXFAT-VAL-ENTRY-005: never created by this driver, preserved on
  rename. EXFAT-SET-005, EXFAT-SET-006: reserved fields and flags as under "FAT_IOCTL_SET_ATTRIBUTES and chmod".
- EXFAT-VAL-NAME-001, EXFAT-VAL-NAME-002, EXFAT-VAL-NAME-003, EXFAT-VAL-NAME-005: "name conversion" and "name hash". EXFAT-NAME-003 (unpaired surrogate) is not producible
  through utf8. EXFAT-VAL-NAME-008: the staging section.
- EXFAT-VAL-ENTRY-001, EXFAT-VAL-ENTRY-001: ioctl (all four bits, Directory forced); EXFAT-ATTR-002: reserved bits cannot be set and are cleared on writeback.
- EXFAT-VAL-BOOT-019: dirty after any change with no unmount. EXFAT-VAL-BOOT-019, EXFAT-STATE-003: flags preserved. EXFAT-STATE-004, EXFAT-VAL-BOOT-020: PercentInUse untouched.
- EXFAT-VAL-BOOT-016: the checksum stays valid. EXFAT-VAL-BOOT-017: the backup region is never updated, so it differs after a mount that
  leaves VolumeFlags changed (a clean unmount restores the original VolumeFlags value).
