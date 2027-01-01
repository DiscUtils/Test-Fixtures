# Trace: linux-exfat (v7.3) as writer of file data, sizes, times and the volume label

Writer trace of `linux:fs/exfat/`, with `linux:fs/attr.c`, `linux:fs/inode.c` and `linux:fs/open.c` where they decide a value.
Read from code only; nothing was run. A claim the code cannot settle is `unobserved`. C = cluster size. VDL = ValidDataLength.
Sets, directory growth, unlink, VolumeDirty and the allocation pointer are in `linux-exfat.md`; how sizes, chains and times are
read back is in `linux-exfat-reader-alloc.md`.

## operation: allocation for file data (EXFAT-VAL-CHAIN-001, EXFAT-VAL-CHAIN-004, EXFAT-VAL-CHAIN-006, an unknown case, EXFAT-VAL-BITMAP-001, EXFAT-BITMAP-002)

Path: write → `linux:fs/exfat/iomap.c:41 __exfat_iomap_begin` → `linux:fs/exfat/inode.c:137 exfat_map_cluster` →
`linux:fs/exfat/fatent.c:421 exfat_alloc_cluster`. Extension without data goes through `linux:fs/exfat/file.c:25 exfat_cont_expand`.

- Clusters are taken at `write()` time, not at writeback (no delayed allocation), so the order of the write calls fixes the layout.
- A file of DataLength 0 is NoFatChain in memory (`linux:fs/exfat/namei.c:672 exfat_find`; 01h on disk), so it starts contiguous.
- Hint: last cluster + 1; for an empty file the first free cluster at or after the allocation pointer (`fatent.c:445-457`; pointer
  rules: `linux-exfat.md` "directory growth").
- No more free clusters than asked for → `ENOSPC` with nothing allocated (`fatent.c:439`). The request is for the whole remaining
  length of the write, so a write that does not fit is not shortened to what does (`unobserved` as an outcome).
- Stays NoFatChain while every cluster taken is the one after the previous: only bitmap bits change, FAT entries keep whatever
  they held.
- NoFatChain is cleared when the cluster found is not the hint (`fatent.c:473`): the new run gets FAT entries, then
  `fatent.c:187 exfat_chain_cont_cluster` writes FAT entries c→c+1 for the old clusters, and the old last entry is linked to the
  new run (`inode.c:137 exfat_map_cluster`, `file.c:75 exfat_cont_expand`). It never returns to 1 while the file has clusters.
- A hint past the last heap cluster wraps to cluster 2 and forces a FAT chain (`fatent.c:459-466`), as does a run that reaches the
  end of the heap. A next cluster with a lower number than the current one (EXFAT-VAL-CHAIN-002) therefore needs the heap's end, or a
  search that wraps: fill the volume to its last cluster, delete an earlier file, append.
- `write` allocates with `contig` set: it returns at the first gap and is called again for the rest (`fatent.c:483`). Truncate-up,
  fallocate and the gap before a write past the end take all clusters in one call (`contig` false) and chain the fragments.
- Only the bitmap decides what is free. A bad cluster whose bit is set is never taken; a clear-bit cluster is taken whatever its
  FAT entry holds, and a NoFatChain allocation leaves that entry (including FFFFFFF7h) in place. The bits past ClusterCount + 1
  are never chosen (`linux:fs/exfat/balloc.c:246 exfat_find_free_bitmap`).
- **Surplus clusters** (chain longer than DataLength, EXFAT-VAL-FILE-005): the file's cluster count after mount comes from DataLength
  (`inode.c:408`), so an append follows the chain, finds the surplus cluster and reuses it without allocating. Truncate-up or
  fallocate that needs more clusters fails with `EIO` and a file system error (remount read-only by default)
  (`fatent.c:351 exfat_find_last_cluster`, count check at `:372`). Truncate-down frees the whole rest of the chain.
- A file with DataLength 0 but a FirstCluster (EXFAT-VAL-FILE-005) is treated as unallocated (`namei.c:672`): a write allocates anew and
  replaces FirstCluster; the old clusters stay marked used.

## operation: write past the end, sparse write (EXFAT-VAL-FILE-001, EXFAT-VAL-CHAIN-003)

`linux:fs/exfat/file.c:851 exfat_file_write_iter`.

- A write that starts beyond **VDL** (`file.c:881`) first runs `file.c:754 exfat_extend_valid_size(pos)`: if pos is beyond
  DataLength, `exfat_cont_expand(pos)` allocates; then [old VDL, pos) is zeroed through the page cache
  (`file.c:662 exfat_zero_new_range`) and VDL becomes pos. Then the data is written and VDL = end of the write
  (`iomap.c:166 exfat_write_iomap_end`).
- So there are **no holes on disk**: `lseek` past the end plus `write` allocates every cluster of the gap and writes zeros into it,
  with VDL = DataLength afterwards. The same holds for a write above VDL but below DataLength (after truncate-up or fallocate):
  the bytes from the old VDL to the write are physically zeroed; only what lies after the write stays stale.
- A write at or below VDL that ends above it raises VDL to its end. The rest of the last written sector is zeroed
  (`IOMAP_F_ZERO_TAIL`, `iomap.c:100`); later sectors and clusters keep their old bytes.
- On disk: DataLength = max(file size, VDL), VDL = min(VDL, file size) (`inode.c:83-95 __exfat_write_inode`).
- A plain `write` does **not** set the Archive attribute (no code in the data path does): a file whose Archive bit was cleared
  keeps it clear until a truncate-down or rename. It sets modification time (`linux:fs/inode.c:2547 file_modified`).
- `O_DIRECT` writes use the same allocation and VDL rules (`file.c:828 exfat_dio_write_iter`); details `unobserved`.

## operation: truncate up and fallocate (EXFAT-VAL-FILE-002, EXFAT-VAL-FILE-003)

Path: `ftruncate`/`truncate` → `linux:fs/exfat/file.c:350 exfat_setattr` → `file.c:25 exfat_cont_expand`;
`fallocate` → `file.c:114 exfat_fallocate` → the same function.

- Clusters for the new size are allocated (contiguous if the run is free, else a FAT chain). **Nothing is zeroed, VDL does not
  change.** DataLength = new size. A new file gets VDL 0, DataLength > 0, with the stale bytes of earlier files.
- A growth inside the last cluster allocates nothing; only DataLength changes.
- Not enough free clusters: `ENOSPC`, size unchanged.
- Sets modification time (`file.c:83`); does not set Archive. VolumeDirty is set only at the later inode writeback
  (`inode.c:46`), so the bitmap can be written before the flag (from the code; `unobserved` order on disk).
- fallocate: only mode 0 (`file.c:122`). `KEEP_SIZE`, `PUNCH_HOLE`, `ZERO_RANGE`, `COLLAPSE_RANGE`, `INSERT_RANGE` give
  `EOPNOTSUPP`; a directory too. A range ending at or before the size (`file.c:134`) does nothing: no allocation, no time change.
  There is no way to allocate clusters beyond DataLength.
- No 4 GiB limit: sizes are 64-bit, bounded by the free clusters and the VFS maximum (`linux:fs/exfat/super.c:540`).

## operation: mmap store (EXFAT-VAL-FILE-001)

`linux:fs/exfat/file.c:943 exfat_page_mkwrite`.

- On the first store into a page whose end is above VDL: VDL = min(end of that page, file size). The gap from the already-zeroed
  length to the start of the page is zeroed (`exfat_zero_new_range`); the page itself is written back whole.
- So mmap gives VDL only at page boundaries (4096 bytes) or at the file size, never an arbitrary byte. Reading through mmap does
  not change VDL. A store does not extend the file or allocate beyond what truncate or fallocate gave.
- Sets modification time (`file_update_time`). Which bytes reach disk, and when, is `unobserved`.

## operation: truncate down, to part of a cluster and to 0 (an unknown case, EXFAT-VAL-FILE-004, EXFAT-VAL-FILE-005)

`linux:fs/exfat/file.c:350 exfat_setattr` → `file.c:297 exfat_truncate` → `file.c:200 __exfat_truncate`. The same path runs for any
size not larger than the current one, including the same size.

- Order: entry set written first (`file.c:267`), then the new last FAT entry = FFFFFFFFh (FAT chain only, `file.c:273`), then the
  bitmap bits of the rest are cleared (`file.c:291`). A power cut between them can leave a chain longer than DataLength
  (`unobserved`: the buffered write order on disk is not fixed).
- **FAT entries of freed clusters are not cleared** (`fatent.c:232 __exfat_free_cluster`); NoFatChain freeing touches no FAT.
- A file kept at one or more clusters keeps its flags: a FAT chain stays a FAT chain even at one cluster or when contiguous.
- DataLength = new size; VDL = min(VDL, new size). A VDL below the new size is unchanged.
- The bytes past the new end in the last cluster are not rewritten by this path (only the page cache is zeroed); whether a dirty
  page writes zeros there first depends on timing (`unobserved`).
- To 0: flags 01h, FirstCluster 0, DataLength 0, VDL 0, all clusters freed (`file.c:246`, `inode.c:83-110`). The next write starts
  contiguous again.
- Sets Archive (`file.c:254`) and modification time (`file.c:404`), also when the size does not change. Truncate-up sets no Archive.
- A clear bit met while freeing stops that file's freeing (`linux:fs/exfat/balloc.c:197 exfat_clear_bitmap` returns `EIO`).

## operation: freeing and discard

- Unlink and eviction: `linux-exfat.md` "unlink". Truncate: the section above. Bits are cleared, FAT entries and data stay.
- Mount option `discard` (off by default): each freed contiguous run is sent as a discard (`fatent.c:217 exfat_discard_cluster`,
  `:286`, `:313`). A device without discard: warning, option dropped (`linux:fs/exfat/super.c:674`). It changes no structure;
  what the freed sectors then read as depends on the device (`unobserved`).
- `FITRIM` (`file.c:517 exfat_ioctl_fitrim`, `balloc.c:321 exfat_trim_fs`): discards free runs; writes nothing.

## operation: timestamps written (EXFAT-VAL-TIME-001, EXFAT-VAL-TIME-004, EXFAT-VAL-TIME-005, EXFAT-VAL-TIME-006, EXFAT-VAL-TIME-007, EXFAT-VAL-TIME-008, EXFAT-VAL-TIME-009, EXFAT-INV-TIME-003)

`linux:fs/exfat/misc.c:93 exfat_set_entry_time`, called for all three times at every inode writeback (`inode.c:22`).

- Always UTC with offset byte **80h** on create, modification and access (`misc.c:115`). `time_offset` and `sys_tz` affect reading
  only; no mount option makes the driver write another offset.
- Date/time: year - 1980, month, day, hour, minute, seconds / 2 (truncated). Create and modification 10msIncrement =
  (second odd ? 100 : 0) + milliseconds / 10, truncated: 0-199. Access time has no increment.
- One writeback converts **all three** times of the entry to UTC with 80h, so another writer's offsets (valid or 00h) are lost
  on the first change, or first atime update, of that file (not for the root, which has no entry). Invalid field values are
  replaced by the normalized result of reading them (the exact values `unobserved`).
- A time whose UTC value leaves 1980..2107 after reading a stored offset is not clamped on the way back (`misc.c:68
  exfat_get_entry_time`, `misc.c:93`): the 7-bit year wraps, e.g. local 1980-01-01 00:00 at +01:00 would be rewritten with year
  field 127 (from the code; `unobserved`).
- Creation time is set at create and is changed by no later call (a rename sets the new parent's, `linux-exfat.md` "rename").
  Differing offsets, 00h or a non-zero offset are not producible by this writer.

## operation: utimensat (EXFAT-VAL-TIME-002, EXFAT-VAL-TIME-004, EXFAT-VAL-TIME-003)

`linux:fs/attr.c:427 notify_change` → `linux:fs/inode.c:2846 timestamp_truncate` → `exfat_setattr`.

- Clamp to [1980-01-01 00:00:00, 2107-12-31 23:59:59] UTC (`linux:fs/exfat/exfat_raw.h:193-195`, `super.c:683-685`); at either
  limit the fraction is dropped. Granularity 10 ms (truncated). No error for an out-of-range value.
- Before 1980 → 1980-01-01, time 0, increment 0. After 2107 → 2107-12-31, time field 23:59:58, modification increment 100;
  access 23:59:58.
- Example: 12:34:57.256 → modification seconds field 28 (56 s), increment 125; access 12:34:56.
- Access time is rounded down to an even second in memory too (`file.c:407`, `misc.c:123 exfat_truncate_atime`).
- Only modification and access can be set; Archive is not set. Permission: owner, or the group/others bits of `allow_utime`
  (default from `dmask`, `super.c:672`).
- 2038-2107 and dates after 28 February 2100 are written normally (64-bit seconds).

## operation: access time on read

- A read updates atime under the VFS rules (`linux:fs/inode.c:2266 atime_needs_update`, `:2111 relatime_need_update`): under
  `relatime`, when modification or change time is not older than atime, or atime is a day old. After a mount, change time equals
  modification time and atime has 2 s granularity, so the first read of a file normally **rewrites its set** (new access date and
  time, all offsets to 80h, VolumeDirty set) (from the code; `unobserved`). `noatime` or a read-only mount prevents it.
- Directory access times are never updated (`SB_NODIRATIME`, `super.c:679`).
- Stored granularity is 2 s; the displayed value is rounded down to even seconds (`file.c:322 exfat_getattr`).

## operation: FS_IOC_SETFSLABEL, set and remove (EXFAT-VAL-LABEL-003, EXFAT-VAL-LABEL-004, EXFAT-VAL-LABEL-006, EXFAT-VAL-LABEL-007, EXFAT-VAL-LABEL-008, EXFAT-VAL-LABEL-009, EXFAT-DMG-LABEL-013, EXFAT-VAL-DIR-011, EXFAT-VAL-DIR-012, EXFAT-VAL-LABEL-011, EXFAT-VAL-LABEL-012, EXFAT-DMG-LABEL-013, EXFAT-VAL-LABEL-005)

`linux:fs/exfat/file.c:577 exfat_ioctl_set_volume_label` → `linux:fs/exfat/dir.c:1329 exfat_write_volume_label`.

- Guards: `CAP_SYS_ADMIN` (`EPERM`); input cut at 255 bytes; conversion by `iocharset` (`linux:fs/exfat/nls.c:493`, `:595`); a code
  unit below 0020h or `" * / : < > ? \ |` → `EINVAL`; more than 11 UTF-16 units → `EINVAL`. Spaces are kept, leading and trailing.
  A surrogate pair counts 2.
- Which entry: the first **in-use 83h** of the root before the end marker (`dir.c:1223 exfat_get_volume_label_dentry`). A deleted
  03h is not revived as such, and further label entries are left alone.
- None, and a non-empty label: one entry at the first deleted (including a 20h GUID placeholder or 03h) or unused slot of the
  root, so it can follow file sets; a full root grows by a cluster (`linux:fs/exfat/namei.c:296 exfat_find_empty_entry`).
- The 32 bytes are zeroed, then type 83h, CharacterCount, the units (`dir.c:1360-1376`): no stale characters or reserved bytes.
- Empty label (remove): the entry **stays 83h** with CharacterCount 0 and zeros. It is never marked 03h. Already count 0: nothing
  written. No label entry: nothing written.
- **VolumeDirty is not set**: neither function calls `exfat_set_volume_dirty` (its callers are `file.c:213`, `inode.c:46`, `:181`
  and `namei.c` operations). `linux-exfat.md` "VolumeDirty set and clear" lists the label among them; the code does not.
- The label entry has no checksum; no boot sector field changes. Without `DIRSYNC` it reaches disk with block writeback.

## recipes: contiguous, fragmented, VDL below DataLength (EXFAT-VAL-CHAIN-001, EXFAT-VAL-CHAIN-003, an unknown case, EXFAT-VAL-FILE-001, EXFAT-VAL-FILE-002)

Fresh `mkfs.exfat` volume, default mount, one process, nothing else allocating (no new directory, no root growth in between).

- **Contiguous, n clusters:** write n*C bytes to one new file, e.g. `dd if=src of=a bs=C count=n`. Result: flags 03h, one run,
  FAT entries untouched (zero on a fresh volume), VDL = DataLength = n*C. A length that is not a multiple of C gives EXFAT-VAL-CHAIN-003.
- **Not contiguous, n clusters:** repeat n times: append C bytes to `a`, then C bytes to `b` (`>>`). Result: `a` holds clusters
  c, c+2, ... on a FAT chain (flags 01h), `b` the ones between; VDL = DataLength = n*C. With n = 1 each file stays NoFatChain,
  so n >= 2.
- **VDL below DataLength, mid-cluster:** write 100 bytes to new `f`, then `truncate -s $((3*C)) f`. Result: DataLength 3*C,
  VDL 100, flags 03h; sector 0 is zero after byte 100.
- With stale bytes behind VDL: first write a pattern file over the area, delete it, unmount and mount (pointer back to 2), then
  run the recipe. Sectors after the first written one, and clusters 2 and 3 of `f`, hold the pattern.
- **Stale bytes inside the VDL sector:** write 1000 bytes, `sync`, `truncate -s 600`, `truncate -s $((3*C))`. VDL 600, and bytes
  600-999 should remain on disk (`unobserved`: depends on the page not being rewritten).
- **VDL 0:** `truncate -s $((3*C))` or `fallocate -l` on a new file.

## stubs: answers

Stubs of areas alloc, system and file not named in a heading above.

- EXFAT-VAL-BITMAP-001: NoFatChain files leave FAT entries zero or stale; freed clusters keep links ("allocation", "truncate down").
  EXFAT-BITMAP-002: the unused bits are preserved, never allocated.
- EXFAT-VAL-BITMAP-002 to EXFAT-VAL-BITMAP-006, EXFAT-VAL-DIR-012, EXFAT-INV-BITMAP-001 to EXFAT-INV-BITMAP-003, (a dropped record): the driver never writes the bitmap entry, its size, position
  or chain; only bits of its clusters. EXFAT-DMG-BITMAP-008, EXFAT-INV-BITMAP-005: every allocation sets the bit; a clear bit met on a used cluster can
  be allocated again (cross-link).
- EXFAT-VAL-CHAIN-004: the last cluster is used when the volume fills. EXFAT-VAL-CHAIN-005, EXFAT-VAL-CHAIN-006, EXFAT-VAL-CHAIN-007: no special writer path; a chain crosses
  FAT sectors when its cluster numbers do; FFFFFFF7h is never written. (a dropped record): defrag.exfat, not this program.
- EXFAT-GRD-CHAIN-010 to EXFAT-GRD-CHAIN-018, EXFAT-DMG-CHAIN-019, (a dropped record), EXFAT-VAL-FILE-006, EXFAT-GRD-FILE-007 to EXFAT-GRD-FILE-009, EXFAT-INV-FAT-001, EXFAT-VAL-CHAIN-008: the writer produces only
  sound values (FFFFFFFFh ends, VDL <= DataLength, empty file = flags 01h, FirstCluster 0); FAT entries 0 and 1 are never written.
  The breaks are field edits.
- EXFAT-VAL-LABEL-001, EXFAT-INV-GUID-001 to EXFAT-INV-GUID-004, EXFAT-VAL-UPCASE-001 to EXFAT-VAL-UPCASE-004, EXFAT-CHK-UPCASE-008 to EXFAT-GRD-UPCASE-015, EXFAT-CHK-DIR-019 to (a dropped record),
  EXFAT-VAL-DIR-013: the driver writes no GUID, up-case or unknown primary entry and no up-case table; it cannot produce these. A label
  set may take a deleted 20h slot.
- EXFAT-VAL-LABEL-005: Linux leaves no stale characters. EXFAT-VAL-LABEL-008: it makes no 03h entry. EXFAT-DMG-LABEL-013: refused (`EINVAL`).
  EXFAT-VAL-LABEL-011 to EXFAT-DMG-LABEL-013: not producible; an existing second label stays.
- EXFAT-VAL-DIR-011, EXFAT-VAL-DIR-012: label added after file sets or in a later root cluster.
- EXFAT-VAL-TIME-003: not producible by utimensat (values are clamped as UTC, offset 80h). EXFAT-VAL-TIME-001 to EXFAT-VAL-TIME-007: read, then rewritten
  as 80h; never written.
- EXFAT-VAL-TIME-008, EXFAT-VAL-TIME-009, EXFAT-INV-TIME-003: written values are always in range with 80h.
- EXFAT-VAL-FILE-003: a write or truncate above 4 GiB. EXFAT-VAL-CHAIN-003: any unaligned length. EXFAT-VAL-FILE-004: a new file, or truncate to 0.
  EXFAT-VAL-FILE-005: not made by this writer.
