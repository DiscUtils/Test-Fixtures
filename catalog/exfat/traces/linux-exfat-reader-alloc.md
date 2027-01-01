# Trace: linux-exfat-reader (v7.3), clusters, bitmap, root system entries, file sizes and times

Reader trace of `linux:fs/exfat/`. Nothing was run; what the code cannot settle is `unobserved`. Pointers are
`linux:fs/exfat/<file>` unless another path is given. "CC" = ClusterCount; a valid cluster is 2..CC+1.
Writing side: `linux-exfat.md`. Mount-time checks: `linux-exfat-reader-boot.md` ("boot trace"). Sets, names, directories:
`linux-exfat-reader-set.md` ("set trace"). Only the reference reader is traced; other programs a stub names (FatFs, exfat-fuse,
defrag.exfat for an unknown case) are not.

## What a FAT, bitmap or range error does to the mount
- `exfat_fs_error` and `exfat_fs_error_ratelimit` both apply `errors=`: with `remount-ro` the volume turns read-only, `panic`
  panics, `continue` only logs (`misc.c:26 __exfat_fs_error`, `exfat_fs.h:676`). Plain `exfat_err` and `exfat_warn` change nothing.

## check: exfat_get_cluster and its cache (EXFAT-VAL-CHAIN-001, EXFAT-VAL-CHAIN-002, EXFAT-VAL-CHAIN-007)
- Used only for FAT chains; NoFatChain is computed (`inode.c:137 exfat_map_cluster`).
- Asking for only the file's first cluster returns FirstCluster without reading the FAT (`cache.c:261 exfat_get_cluster`). So the
  FAT entry of a one-cluster file is never looked at.
- To reach cluster index n it reads the entries of clusters 0..n-1 (or from the nearest cached extent), then extends the extent
  while the next entry is current+1, only up to the last cluster requested. The entry of the last requested cluster is **not**
  read; the end mark of a file is normally never read by data reads.
- Order and adjacency are not checked: fragmented and backwards chains are followed as written; entries in other FAT sectors are
  read as needed (`fatent.c:46 __exfat_ent_get`).
- Cache: up to 16 extents per file, LRU; dropped on truncate and eviction (`cache.c`, `file.c:200 __exfat_truncate`,
  `inode.c:445`). A cached extent is not re-validated against the FAT.
- FirstCluster 0 reaching this function gives "invalid access to exfat cache", -EIO; lookup normally prevents it.

## check: exfat_ent_get and its range checks (EXFAT-GRD-CHAIN-010, an unknown invariant, EXFAT-GRD-CHAIN-014, EXFAT-GRD-CHAIN-015, EXFAT-DMG-CHAIN-016, EXFAT-VAL-CHAIN-005, EXFAT-VAL-CHAIN-004)
- Full 32-bit little-endian entry, no masking to 28 bits (`fatent.c:46`). Cluster numbers above 0FFFFFFFh are ordinary.
- Values above FFFFFFF7h (FFFFFFF8h..FFFFFFFFh) are all turned into end-of-chain, silently (`fatent.c:46`). (EXFAT-GRD-CHAIN-010)
- -EIO with `exfat_fs_error_ratelimit` when (`fatent.c:110 exfat_ent_get`): the cluster being looked up is outside 2..CC+1;
  the entry is 0 ("free cluster"); FFFFFFF7h ("bad cluster"); or any value other than end that is outside 2..CC+1 (1, CC+2 and up)
  ("bogus content"). Only entries actually read are checked (see get_cluster above): a free, bad or bogus value in the entry of
  the **last** data cluster is not noticed by reading the file. In an earlier one, the read fails at that point. ((a dropped record),
  EXFAT-GRD-CHAIN-014, EXFAT-GRD-CHAIN-015, EXFAT-DMG-CHAIN-016)
- The error fails the whole mapping request, which can include clusters before the bad link (the contiguity loop reads ahead);
  how many leading bytes a read() returns depends on the readahead window (`unobserved`).
- CC+1, the last cluster of the heap, is valid; CC+2 is not (`exfat_fs.h:394 is_valid_cluster`). (EXFAT-VAL-CHAIN-004)

## check: FAT entries 0 and 1 (EXFAT-INV-FAT-001, EXFAT-VAL-CHAIN-008)
- Never read and never written: `exfat_ent_get` refuses cluster numbers below 2 and no other code reads the FAT for data
  (`fatent.c:110`); the media byte is not consulted anywhere. Zeros, F0h or a FAT32-style mask have no effect.

## check: chain shorter than the size says (EXFAT-DMG-CHAIN-011)
- Data within the chain reads; the first request past the end mark gets no cluster, sets VolumeDirty (on a writable mount, even
  for a read), logs "broken FAT chain" and returns -EIO, which also turns the volume read-only by default
  (`inode.c:137 exfat_map_cluster`). This applies also beyond ValidDataLength, where the bytes would be zeros. See set trace,
  "reading file data against chain and ValidDataLength".
- Size-changing operations walk the chain and count it: growing the size past the allocated cluster count fails with "bogus
  directory size", -EIO (`fatent.c:351 exfat_find_last_cluster`, `file.c:25 exfat_cont_expand`).

## check: chain longer than the size says (EXFAT-VAL-FILE-005)
- Reading never reaches the surplus; no message. statfs counts it used (bitmap).
- Growing with ftruncate past the cluster count: `exfat_find_last_cluster` counts one more than expected, -EIO
  (`fatent.c:351`). Appending by write() takes the existing surplus cluster without allocating (`inode.c:137`, get_cluster finds
  it); what the directory entry then records is `unobserved`.
- Delete frees the whole chain to its end mark, surplus included (`fatent.c:232 __exfat_free_cluster`). Truncation that drops at
  least one cluster also frees to the end. A shrink that keeps the cluster count cuts the chain at the last kept cluster but
  frees nothing, leaving the surplus marked used (`file.c:200 __exfat_truncate`; zero-length chain returns early in
  `fatent.c:232`).

## check: looping chains (EXFAT-GRD-CHAIN-012, EXFAT-GRD-CHAIN-013)
- File: no loop detection on read. The walk is bounded by the offset requested, so the looped clusters' data repeats and the read
  succeeds (`cache.c:261`). Delete stops at the first bit already cleared (`balloc.c:197 exfat_clear_bitmap`). Growing fails in
  `exfat_find_last_cluster` (count does not match).
- Root: counted at mount for at most CC steps, "The cluster chain has a loop", mount fails (`fatent.c:544
  exfat_count_num_clusters`). Subdirectory: set trace, "loops and shared clusters".

## check: clusters shared by two files (EXFAT-DMG-CHAIN-019)
- Nothing detects it; both read the shared clusters (set trace, "loops and shared clusters").
- Deleting one clears the shared bits; the other still reads (file reads never consult the bitmap), and a later allocation may
  reuse the clusters. Deleting the second stops at the first already-clear bit, leaving the rest of its chain or run marked
  used, without an error to the caller (`fatent.c:232`, `balloc.c:197`).

## check: NoFatChain runs (EXFAT-VAL-CHAIN-003, an unknown case, EXFAT-VAL-BITMAP-001)
- Cluster = FirstCluster + index, count = DataLength rounded up to clusters; FAT entries (zero or stale) are never read
  (`inode.c:137`). Bytes past DataLength are not exposed.
- Append when the next cluster is taken, or the run ends at the heap's last cluster: allocation returns a FAT-chain flag, the
  old run gets FAT entries written over whatever was there (`fatent.c:187 exfat_chain_cont_cluster`), the old last cluster is
  linked to the new one, and NoFatChain is cleared at inode writeback (`inode.c:137`, `fatent.c:421 exfat_alloc_cluster`).
  Next cluster free: the file stays NoFatChain, bitmap only. `linux-exfat.md`, "directory growth past a cluster", is the same
  logic for directories.
- Reading uses the flag, not the bitmap, so FAT links left in freed clusters or zero entries under NoFatChain do not matter.

## check: a run that leaves the heap (EXFAT-GRD-CHAIN-018)
- No check that FirstCluster + length stays within CC+1 (set trace, "sizes and first cluster at lookup"). A file read maps
  sectors past the heap: what comes back depends on the device and volume size (`unobserved`: sectors after the heap, or an I/O
  error past the device end). A directory read fails the bitmap test on the first cluster beyond CC+1, -EIO
  (`dir.c:596 exfat_find_location`, `balloc.c:220`). Delete clears bits up to the heap end and stops (`balloc.c:197`).

## check: FirstCluster and DataLength of files (EXFAT-GRD-CHAIN-017, an unknown invariant, an unknown invariant, EXFAT-GRD-FILE-008, EXFAT-GRD-FILE-009, EXFAT-VAL-FILE-004, EXFAT-VAL-FILE-005)
- Set trace, "sizes and first cluster at lookup", is the rule: invalid FirstCluster with DataLength > 0 becomes an empty file with
  a warning (0, 1, CC+2 and up); DataLength 0 is unallocated whatever FirstCluster and flags say, so NoFatChain with length 0 is
  silently accepted ((a dropped record), EXFAT-GRD-FILE-009); nothing lists an error.
- EXFAT-VAL-FILE-004: empty file, reads zero bytes. EXFAT-VAL-FILE-005: same outcome; the named clusters stay marked used, unlink frees nothing
  (in-memory start is end-of-chain, `namei.c:672`), and any rewrite of the entry stores FirstCluster 0, flags 01h
  (`inode.c:22 __exfat_write_inode`), leaking the clusters.
- DataLength needing more clusters than are marked used gives -EIO "data size is invalid" at lookup (`namei.c:700`). 2^63 is
  negative as `loff_t`: ValidDataLength is clamped to it and lookup gives -EIO "data valid size is invalid". The cluster count
  is truncated to 32 bits (`exfat_fs.h:432 exfat_bytes_to_cluster_round_up`), so a huge positive length whose count wraps (for
  example a multiple of 2^32 clusters) escapes the check; behaviour after that is `unobserved`.

## check: file sizes and ValidDataLength (EXFAT-VAL-FILE-001, EXFAT-VAL-FILE-002, EXFAT-VAL-FILE-003, EXFAT-VAL-CHAIN-003, EXFAT-VAL-CHAIN-001, EXFAT-VAL-FILE-006, EXFAT-GRD-FILE-007)
- Buffered reads return zeros from ValidDataLength on. Blocks wholly past it are not read; the block straddling it is read and
  its tail zeroed on completion (`iomap.c:41 __exfat_iomap_begin`, `iomap.c:242 exfat_iomap_read_end_io`). The direct-I/O path
  uses no such completion hook (`file.c:930`): whether O_DIRECT exposes stale bytes of the straddling block is `unobserved`.
- ValidDataLength 0: all zeros, but the chain is still walked (short chain errors apply).
- DataLength above 4 GiB: 64-bit sizes throughout; nothing special. Length not a multiple of the cluster: reads stop at
  DataLength; slack never returned. Exact multiple: the end mark after the last cluster is not read.
- ValidDataLength above DataLength: clamped with a warning; top bit set: -EIO "data valid size is invalid" (`namei.c:666`,
  `:695`).

## check: allocation bitmap, which entry is taken (EXFAT-VAL-BITMAP-005, EXFAT-VAL-BITMAP-006, EXFAT-VAL-DIR-012, an unknown invariant, an unknown invariant, EXFAT-INV-BITMAP-003, an unknown invariant, an unknown invariant)
- The root chain is scanned from its start for the first in-use 81h entry whose BitmapFlags byte is exactly 00h
  (`balloc.c:131 exfat_load_bitmap`); the chain is followed cluster by cluster, so an entry in a later cluster is found.
- Reserved bits set (e.g. 02h) make the entry **not match** (the specification defines only bit 0). With no other entry the
  mount fails "failed to load alloc-bitmap" (EXFAT-VAL-BITMAP-006). The entry's Reserved bytes are ignored. A lone entry with identifier 1
  ((a dropped record)) and no entry (EXFAT-INV-BITMAP-003, EXFAT-VAL-DIR-013) fail the same way.
- A second 81h entry after the first matching one is never looked at ((a dropped record), EXFAT-VAL-DIR-012).
- FirstCluster may be any valid cluster (EXFAT-VAL-BITMAP-005).

## check: allocation bitmap size and position (EXFAT-VAL-BITMAP-002, EXFAT-INV-BITMAP-001, EXFAT-GRD-BITMAP-007)
- Need = ceil(CC / 8) bytes. Smaller DataLength: -EIO. Larger: error message, mount continues and only the needed sectors are
  loaded (`balloc.c:73 exfat_allocate_bitmap`). Extra bytes are never read as allocation data.
- The self-test below counts clusters from the **declared** DataLength: an oversize length that reaches another cluster requires
  that cluster to be valid and its bit set, else the mount fails (`balloc.c:73`, `balloc.c:30`). So EXFAT-VAL-BITMAP-002 mounts only if
  that holds (within one cluster it always does).
- FirstCluster 0 or 1: the sector number wraps far past the device, read fails, -EIO. CC+2 and up, or a run past CC+1: the read
  fails at the device end or the self-test fails; either way the mount is refused (`balloc.c:73`; errno from a device-dependent
  read is -EIO).

## check: the bitmap's own clusters and contiguous reading (EXFAT-VAL-BITMAP-003, EXFAT-VAL-BITMAP-004, an unknown invariant, an unknown invariant)
- The bitmap is read as consecutive sectors from FirstCluster; its FAT chain is never read (`balloc.c:73`). A contiguous chain,
  zero FAT entries or a wrong chain all give the same result.
- Every cluster of that contiguous run must have its own bit set, else -EIO and the mount is refused (`balloc.c:30
  exfat_test_bitmap_range`). ((a dropped record))
- Fragmented (EXFAT-VAL-BITMAP-004): the sectors after FirstCluster are read in place of the later chain clusters. If those clusters are
  marked used in the bits read, the mount succeeds with wrong allocation data (wrong free count, wrong allocations); else it is
  refused.

## check: bitmap bits against chains (EXFAT-DMG-BITMAP-008, EXFAT-INV-BITMAP-005, EXFAT-VAL-BITMAP-001)
- Files and the up-case table: no bit is tested on read; a clear bit under them changes only the free count, and the allocator
  may hand the cluster to another file (`inode.c:137`, `nls.c:647 exfat_load_upcase_table`). On delete the clear bit stops the
  freeing of the remaining clusters (`balloc.c:197`).
- Directories: each cluster accessed must have its bit set, else -EIO (set trace, "directory size and chain walking"); the
  root's first cluster is only warned about and set in memory (boot trace).
- Bits set for clusters nothing references are simply used space.

## check: statfs and the unused bits (EXFAT-BITMAP-002)
- Boot trace, "statfs". Bits past CC are masked out of the count and never allocated (`balloc.c:291 exfat_count_used_clusters`,
  `balloc.c:246 exfat_find_free_bitmap`). The free count is cached at mount and adjusted by allocation and freeing, not recounted
  (`super.c:55 exfat_statfs`).

## check: bad cluster marked used and unused (EXFAT-VAL-CHAIN-006)
- The allocator consults only the bitmap. A bad cluster with its bit set is never allocated and, being in no file, never read.
  With its bit clear it would be allocated, and in a FAT chain its FFFFFFF7h entry overwritten (`fatent.c:421`).

## operation: read, mount and first write (an unknown case)
- mount reads the boot region, the root chain, the up-case table, the bitmap and counts set bits (boot trace); it does not
  check any file chain.
- read: FAT only for FAT-chained files and directories; bitmap only for directory clusters.
- First write: VolumeDirty set (`linux-exfat.md`, "VolumeDirty set and clear"). Allocation searches the bitmap from cluster 2 on
  a fresh mount (`super.c:513`), returns -ENOSPC on the cached free count, and writes bit, then FAT for chains (`fatent.c:421`).
- Delete and truncate clear bitmap bits and leave the freed FAT entries; truncation writes the new end mark on the last kept
  cluster (`linux-exfat.md`, "unlink"; `file.c:200`). ((a dropped record))

## check: root system entries, order and other primaries (EXFAT-VAL-DIR-011, EXFAT-VAL-DIR-012, EXFAT-VAL-DIR-013, EXFAT-CHK-DIR-019)
- Up-case, bitmap and label are each found by an own linear scan of the root chain, first match, any order, deleted entries
  skipped, stopping at a 00h entry (`nls.c:738 exfat_create_upcase_table`, `balloc.c:131`, `dir.c:1223
  exfat_get_volume_label_dentry`). Entries in later root clusters are reached; after the bitmap is loaded those clusters need
  their bits set (set trace, "root directory size and chain").
- Unrecognized benign or critical primaries and their secondaries are skipped one entry at a time; SecondaryCount is not used by
  these scans. An unknown critical primary (84h) causes no refusal (set trace, "entry type classes").

## check: volume GUID entry (EXFAT-VAL-LABEL-001, EXFAT-INV-GUID-001, EXFAT-CHK-ENTRY-008, EXFAT-INV-GUID-003, EXFAT-INV-GUID-004)
- A0h is recognized only as a type (`dir.c:323 exfat_get_entry_type`); no code reads its GUID, SetChecksum or SecondaryCount.
  Present, null, wrong checksum, non-zero SecondaryCount or two of them: no effect; not listed, not exposed.

## check: volume label (EXFAT-VAL-LABEL-003, EXFAT-VAL-LABEL-004, EXFAT-VAL-LABEL-005, EXFAT-VAL-LABEL-006, EXFAT-VAL-LABEL-007, EXFAT-VAL-LABEL-008, EXFAT-VAL-LABEL-009, EXFAT-DMG-LABEL-013, EXFAT-VAL-LABEL-011, EXFAT-VAL-LABEL-012, EXFAT-DMG-LABEL-013)
- Only FS_IOC_GETFSLABEL reads it; mount never does. Boot trace, "volume label".
- First 83h wins (EXFAT-VAL-LABEL-012); 03h and 20h are skipped (EXFAT-VAL-LABEL-008); none, or CharacterCount 0: empty label (EXFAT-VAL-LABEL-006, EXFAT-VAL-LABEL-007).
- CharacterCount 12..15, or 16 and up: -EIO from the ioctl only (EXFAT-DMG-LABEL-013, EXFAT-DMG-LABEL-013) (`dir.c:1290
  exfat_read_volume_label`).
- Exactly CharacterCount units are copied, so stale bytes and the reserved field are ignored; spaces are kept (EXFAT-VAL-LABEL-009).
- No character validation: invalid characters are returned as they are; a NUL truncates the result (EXFAT-VAL-LABEL-011)
  (`nls.c:629 exfat_utf16_to_nls`). With utf8 a surrogate pair gives one 4-byte sequence and an unpaired surrogate is dropped
  (`linux:fs/nls/nls_base.c:189 utf16s_to_utf8s`); with a table charset a pair becomes `_` (`nls.c:540`).
- Setting a label zeroes the entry and writes CharacterCount and units; an empty label over an existing one leaves 83h with count
  0; with no entry and an empty label nothing is written (`dir.c:1329 exfat_write_volume_label`).

## check: up-case table load (EXFAT-VAL-UPCASE-001, EXFAT-VAL-UPCASE-002, EXFAT-VAL-NAME-005, EXFAT-VAL-UPCASE-003, EXFAT-VAL-UPCASE-004, EXFAT-CHK-UPCASE-008, EXFAT-VAL-UPCASE-009, EXFAT-GRD-UPCASE-010, EXFAT-VAL-UPCASE-011)
- Which entry and the fallbacks: boot trace, "up-case table entry at mount". Consecutive sectors from FirstCluster, ceil(DataLength
  / sector) of them; no FAT (`nls.c:647 exfat_load_upcase_table`).
- Words are consumed until index passes FFFFh: a word equal to its index is identity; FFFFh otherwise skips the next word's
  count; anything else is a mapping. The checksum covers **the consumed bytes** of each sector, not DataLength. Success needs
  index >= FFFFh and a checksum match; otherwise an error message and the built-in default table, mount continues and stays
  writable (`nls.c:647`, `nls.c:738`).
- EXFAT-VAL-UPCASE-001, EXFAT-VAL-UPCASE-002, EXFAT-VAL-NAME-005: accepted (the literal FFFFh at index FFFFh counts as identity).
- EXFAT-VAL-UPCASE-003 (DataLength beyond the completing word, checksum over all of it): mismatch, **default table**, unlike the
  specification.
- EXFAT-VAL-UPCASE-004 (fragmented): the following sectors are read instead; mismatch, default table. A contiguous multi-cluster table is
  fine.
- EXFAT-CHK-UPCASE-008 wrong checksum: default. EXFAT-VAL-UPCASE-009 cut short: slack words in the last sector are consumed too, so the
  checksum fails or the index stays short: default.
- EXFAT-GRD-UPCASE-010: a run past FFFFh ends the loop with index >= FFFFh and is accepted if the checksum matches, with no overrun
  (writes are bounded). A final FFFFh without count before index FFFFh ends short or wrong checksum: default.
- EXFAT-VAL-UPCASE-011: the first 128 mappings are not checked; a table with a matching checksum is used as it is for names.

## check: up-case entry fields (EXFAT-GRD-UPCASE-012, EXFAT-GRD-UPCASE-013, EXFAT-INV-UPCASE-007, EXFAT-VAL-UPCASE-014, EXFAT-GRD-UPCASE-015)
- DataLength 0 (EXFAT-GRD-UPCASE-012): fs error (volume read-only by default) and the default table. No entry (EXFAT-INV-UPCASE-007): the same. Two entries (EXFAT-VAL-UPCASE-014):
  the first is used.
- FirstCluster (EXFAT-GRD-UPCASE-013): 0 or 1 give a sector far past the device, read error, mount fails; a value past CC+1 reads whatever lies
  there (checksum fails, default table) or fails at the device end (`unobserved` which).
- DataLength far too big (EXFAT-GRD-UPCASE-015): every sector of the claimed length is read even after the table is complete; past the device end
  the read fails with -EIO and the **mount fails** (no default table). Odd length: the last byte is outside the consumed words, so
  a TableChecksum computed over DataLength mismatches: default table.

## check: times and UTC offsets (EXFAT-VAL-TIME-001, EXFAT-VAL-TIME-002, EXFAT-VAL-TIME-003, EXFAT-VAL-TIME-004, EXFAT-VAL-TIME-005, EXFAT-VAL-TIME-006, EXFAT-VAL-TIME-007, EXFAT-VAL-TIME-008, EXFAT-VAL-TIME-009, EXFAT-INV-TIME-003)
- Decoded at lookup for creation (crtime), last-modified (mtime, also used as ctime) and last-access (atime, no 10 ms field)
  (`namei.c:678`, `misc.c:68 exfat_get_entry_time`, `inode.c:362 exfat_fill_inode`).
- Year = 1980 + field, up to 2107; no clamp on read; 2100 is handled as not a leap year (`linux:kernel/time/time.c:461
  mktime64`). 10msIncrement: whole seconds = value / 100, remainder * 10 ms.
- Offset with valid bit: 7-bit two's complement quarter hours, subtracted to give UTC, any value from -16:00 to +15:45
  (`misc.c:52 exfat_adjust_tz`); UTC results outside 1980..2107 are kept. Valid bit clear: the byte is ignored and the mount's
  `time_offset` (default 0, so read as UTC) or `sys_tz` applies (`misc.c:60`). EXFAT-INV-TIME-003 therefore has no effect.
- No validation, no error (EXFAT-VAL-TIME-008, EXFAT-VAL-TIME-009): increments 200..255 add 2 s; hour, minute and second overflow carries into the
  next units; month and day roll over arithmetically. From the mktime64 formula: month 0 day 0 of 1980 gives 1979-11-30,
  30 February 2001 gives 2001-03-02, month 13 of 1980 gives January 1981.
- The times are kept in memory; any later rewrite of the entry re-encodes them in UTC with offset 80h
  (`inode.c:22 __exfat_write_inode`, `misc.c` exfat_set_entry_time). A read-only mount writes nothing.
