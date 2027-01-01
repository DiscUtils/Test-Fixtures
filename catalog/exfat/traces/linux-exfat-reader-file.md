# Reader trace: linux-exfat-reader (v7.3), file data and times

Sources: `linux:fs/exfat/` at v7.3, plus `linux:kernel/time/time.c`, `linux:fs/attr.c`; relan's reader (`exfat:libexfat/`, v1.4.0) at
the end. Read from code only; nothing was run. "DL" = DataLength, "VDL" = ValidDataLength, "CS" = cluster size. Outcomes already in
`linux-exfat-reader-boot.md` and `linux-exfat-reader-set.md` are pointed to, not repeated.

## check: sizes and first cluster at lookup (EXFAT-VAL-FILE-006, EXFAT-GRD-FILE-007, an unknown invariant, EXFAT-GRD-FILE-008, EXFAT-VAL-FILE-004, EXFAT-GRD-CHAIN-017)

The order of the checks is in `linux-exfat-reader-set.md`, "check: sizes and first cluster at lookup" (FirstCluster outside the heap with
DL > 0 gives an empty file; VDL > DL is clamped; DL 0 is unallocated; negative VDL and DL above the used clusters give -EIO). Added here:

- A DL with bit 63 set always ends in -EIO "data valid size is invalid": a VDL of 0 or more is above it, is clamped to it and is then
  negative (only an invalid FirstCluster, which zeroes both first, escapes). A VDL with bit 63 set and a positive DL is not clamped and
  gives the same -EIO. `linux:fs/exfat/namei.c:655-698 exfat_find`
- The used-cluster test computes the cluster count of DL **truncated to 32 bits**, so a DL of 2^32 clusters or more can pass it (e.g.
  2^62 counts as 0). `linux:fs/exfat/exfat_fs.h:432 exfat_bytes_to_cluster_round_up`, `namei.c:700`. stat then shows the huge size; the
  cluster count used when reading is truncated the same way (`linux:fs/exfat/inode.c:150 exfat_map_cluster`), so data reads are
  expected to fail; errno `unobserved`.
- A DL below the used-cluster limit but above what the file's own chain holds passes lookup: the test is against all used clusters of
  the volume, not the chain. `namei.c:700`
- A clamped or zeroed size is in memory only; the set on disk changes only if the inode is later written back. `linux:fs/exfat/inode.c:22 __exfat_write_inode`
- stat: `st_size` = DL (not VDL), `st_blocks` = DL rounded up to CS, in 512-byte units, whatever the chain holds; `blksize` = CS.
  `linux:fs/exfat/inode.c:362 exfat_fill_inode`, `linux:fs/exfat/file.c:322 exfat_getattr`

## check: reading past ValidDataLength, buffered (EXFAT-VAL-FILE-001, EXFAT-VAL-FILE-002)

- Bytes from VDL to DL read as zeros; stale cluster contents are not returned. VDL 0 reads as all zeros. `linux:fs/exfat/iomap.c:117-131 __exfat_iomap_begin`
- The block (logical sector) that holds VDL is read from disk and the part from VDL on is zeroed on completion. Later blocks are not
  read ("unwritten"). `iomap.c:130`, `:242 exfat_iomap_read_end_io`
- Readahead whose range crosses VDL does nothing; those pages are read one at a time, with the same result. `linux:fs/exfat/inode.c:255 exfat_readahead`
- The clusters past VDL are still looked up first, so a chain broken there fails the read with -EIO though the answer would be zeros. `iomap.c:74-80`
- `SEEK_HOLE` returns VDL (byte exact) when VDL < DL; `SEEK_DATA` past VDL finds nothing. `iomap.c:117-128`, `linux:fs/exfat/file.c:1039 exfat_file_llseek`

## check: reading past ValidDataLength, mmap (EXFAT-VAL-FILE-001, EXFAT-VAL-FILE-002)

- A read fault goes through the page cache: zeros past VDL, as above. `linux:fs/exfat/file.c:997 exfat_file_vm_ops`
- A write fault on a shared mapping zeroes the gap from the old VDL up to the faulting page and raises VDL to the end of that page
  (at most DL), even if only one byte is stored. `file.c:943 exfat_page_mkwrite`

## check: reading past ValidDataLength, O_DIRECT (EXFAT-VAL-FILE-001)

- Direct reads use the same mapping: whole blocks past VDL come back as zeros. `linux:fs/exfat/file.c:920 exfat_file_read_iter`, `iomap.c:117-131`
- The block holding VDL is mapped as ordinary data up to the next block boundary, and the zeroing handler is attached to page-cache
  reads only. From the code, a direct read returns the **on-disk stale bytes** between VDL and the end of that block. `iomap.c:130`,
  `:242`, `:267-277`; `file.c:932` (no dio ops). Effect `unobserved` (the generic direct-I/O code is outside the sources).

## check: ValidDataLength above DataLength (EXFAT-VAL-FILE-006, EXFAT-GRD-FILE-007)

- Warning "valid_size(..) is greater than size(..)", VDL = DL, the file reads whole with no zero tail. `linux:fs/exfat/namei.c:666-670`
- Listing does not notice it (`linux-exfat-reader-set.md`, "check: sizes and first cluster at lookup"). Top-bit values: first section above.

## check: FirstCluster 0 or out of range with a length (an unknown invariant, EXFAT-GRD-CHAIN-017)

- 0, 1 or above ClusterCount+1 with DL > 0: warning "start_clu is invalid cluster", the file is shown with size 0, reads return end of
  file, no error and no read-only remount. `linux:fs/exfat/namei.c:658-664`, `linux:fs/exfat/exfat_fs.h:394 is_valid_cluster`
- A FirstCluster in range but free in the bitmap or in the FAT is not checked at lookup (see the chain sections).

## check: a length with no clusters, and clusters with length 0 (EXFAT-VAL-FILE-004, EXFAT-VAL-FILE-005, EXFAT-GRD-FILE-009, an unknown invariant)

- DL > 0 with FirstCluster 0: the case above. DL > 0, FirstCluster valid but its FAT entry 0 and NoFatChain clear: the first cluster
  alone reads (its entry is not needed), anything further gives -EIO. `linux:fs/exfat/cache.c:293-295 exfat_get_cluster`, `linux:fs/exfat/fatent.c:129`
- DL 0 (any FirstCluster, any flags, NoFatChain included): an empty file, FirstCluster and flags ignored, no message. `linux:fs/exfat/namei.c:672-676`
- Clusters named by an empty file stay marked used. A write-back of that inode stores FirstCluster 0 and flags 01h without freeing
  them, and a later write allocates a new first cluster. `linux:fs/exfat/inode.c:94-106`, `:173-216`. Removing the file frees nothing
  (from the code, `unobserved`). `linux:fs/exfat/file.c:209-218 __exfat_truncate`

## check: length above what the chain holds (EXFAT-DMG-CHAIN-011, EXFAT-GRD-CHAIN-010, an unknown invariant, EXFAT-GRD-CHAIN-014, EXFAT-GRD-CHAIN-015, EXFAT-DMG-CHAIN-016)

- Lookup, stat and open succeed. Data in the clusters the chain reaches reads; a read that needs a further cluster returns -EIO,
  "broken FAT chain" (fs error: the volume goes read-only under the default `errors=remount-ro`), and marks the volume dirty first.
  `linux:fs/exfat/inode.c:183-194 exfat_map_cluster`
- End marks FFFFFFF8h..FFFFFFFEh count as end of chain, like FFFFFFFFh (`linux-exfat-reader-boot.md`, "check:
  FirstClusterOfRootDirectory and the root chain"), so a chain ending early with one behaves as above.
- A free (0), bad (FFFFFFF7h) or out-of-range (1, ClusterCount+2 and up) value in an entry that must be followed: fs error, -EIO.
  `linux:fs/exfat/fatent.c:110-149 exfat_ent_get`
- **The FAT entry of the last cluster a read needs is not read.** A wrong value there (no end mark, free, bad) does not disturb reading;
  a one-cluster file never reads the FAT. `linux:fs/exfat/cache.c:293-295`, `:330-337`
- A partial read can return the bytes before the failing cluster as a short count. Where the split falls depends on the caller's request
  size (`unobserved`).

## check: fragmented, backward and long chains, NoFatChain runs (EXFAT-VAL-CHAIN-001, EXFAT-VAL-CHAIN-002, EXFAT-VAL-CHAIN-003, EXFAT-VAL-CHAIN-004, EXFAT-VAL-CHAIN-005, EXFAT-VAL-CHAIN-006, EXFAT-VAL-CHAIN-007, EXFAT-VAL-FILE-005, EXFAT-VAL-BITMAP-001)

- FAT chains are followed link by link in any order, across FAT sectors; cluster numbers are 32-bit. `linux:fs/exfat/cache.c:261-356 exfat_get_cluster`
- Surplus clusters past DL, and the slack of the last cluster past DL, are not read. `linux:fs/exfat/iomap.c:52-72`, `linux:fs/exfat/inode.c:150-158`
- NoFatChain (flags exactly 03h; other values, `linux-exfat-reader-set.md`, "check: reserved fields and GeneralSecondaryFlags"):
  cluster = FirstCluster + n over ceil(DL / CS); FAT entries, stale or not, are not read. `linux:fs/exfat/inode.c:164-173`
- The last cluster of the heap (ClusterCount+1) is valid. A bad-marked cluster in no file is never read. `linux:fs/exfat/exfat_fs.h:394`
- Reading a file never consults the bitmap; only the lookup size test uses the used-cluster count. `namei.c:700`

## check: run past the heap, loops, shared clusters (EXFAT-GRD-CHAIN-012, EXFAT-GRD-CHAIN-018, EXFAT-DMG-CHAIN-019, EXFAT-DMG-BITMAP-008)

- A NoFatChain run is not checked against the heap end: clusters past it are mapped by arithmetic, so the read returns whatever follows
  the heap, or -EIO past the device. `linux:fs/exfat/inode.c:164-173`; result `unobserved`.
- A looping file chain reads without error: clusters repeat until DL is reached (no loop test for files). `linux:fs/exfat/cache.c:310-324`
- Cross-linked files both read; nothing detects it. A file cluster with a clear bitmap bit reads normally.
- Directory loops and directory clusters with clear bits: `linux-exfat-reader-set.md`, "check: loops and shared clusters" and
  "check: directory size and chain walking".

## check: FatEntry[0] and FatEntry[1] (EXFAT-VAL-CHAIN-008, EXFAT-INV-FAT-001)

- Never read: no FAT access accepts a cluster below 2, and the mount reads neither. Any value behaves as a correct one.
  `linux:fs/exfat/fatent.c:115`, `linux:fs/exfat/super.c:663 exfat_fill_super`

## check: files above 4 GiB (EXFAT-VAL-FILE-003)

- Sizes and positions are 64-bit (`loff_t`); the limit is min(MAX_LFS_FILESIZE, FFFFFFF5h * CS). `linux:fs/exfat/super.c:540-541`
- DL and VDL are read whole, with no FAT32-style 4 GiB cap. A FAT-chained file is walked cluster by cluster, with a per-inode extent
  cache. `linux:fs/exfat/namei.c:655-656`, `linux:fs/exfat/cache.c:301`
- On a 32-bit kernel, opening without `O_LARGEFILE` fails (`generic_file_open`, `linux:fs/exfat/file.c:1030`; from the generic VFS,
  `unobserved`).

## check: entry times, date and time fields (EXFAT-VAL-TIME-009, EXFAT-VAL-TIME-001, EXFAT-VAL-TIME-002)

- year = 1980 + (date >> 9), month = bits 5-8, day = bits 0-4, hour = time >> 11, minute = bits 5-10, seconds = 2 * bits 0-4, passed to
  `mktime64`. **No range check, no message.** `linux:fs/exfat/misc.c:68-80 exfat_get_entry_time`, `linux:kernel/time/time.c:461 mktime64`
- Out-of-range values roll over arithmetically: month 0 = December of the year before; day 0 = the day before the 1st; an all-zero date
  is 1979-11-30 00:00:00 (before the offset); 30 February 1981 = 2 March; month 13 = January of the next year; hour 24..31, minute
  60..63 and seconds 60..62 carry into the next unit.
- 2100 is handled as a common year; all years to 2107 (and the rollover beyond) are representable. `time.c:473`

## check: 10msIncrement (EXFAT-VAL-TIME-008, EXFAT-VAL-TIME-004)

- Adds value / 100 seconds and (value % 100) * 10 ms. 100..199 give the odd second. 200..255 are accepted and add 2 s plus the rest
  (255 = +2.55 s). `linux:fs/exfat/misc.c:78-83`
- Creation and last-modified have it; last-accessed has none. `linux:fs/exfat/namei.c:678-692`

## check: OffsetFromUtc (EXFAT-VAL-TIME-005, EXFAT-VAL-TIME-001, EXFAT-VAL-TIME-006, EXFAT-INV-TIME-003)

- Bit 7 set (OffsetValid): bits 0-6 are a signed count of 15-minute steps, 00h..3Fh = 0..+15:45, 40h..7Fh = -16:00..-00:15.
  UTC = stored local time - offset. No limit to -12..+14 h; mount options do not apply. `linux:fs/exfat/misc.c:46-58 exfat_adjust_tz`, `:85-87`
- Each of the three times uses its own offset byte. `linux:fs/exfat/namei.c:678-692`

## check: OffsetValid clear, `time_offset=`, `sys_tz` (EXFAT-VAL-TIME-007, EXFAT-INV-TIME-003)

- Bit 7 clear: bits 0-6 are ignored, whatever they hold; UTC = stored time - mount offset. `linux:fs/exfat/misc.c:85-90`
- Mount offset (minutes east of UTC): `time_offset=` (default 0, so stored time is taken as UTC), refused with -EINVAL outside
  -1440..1440. `linux:fs/exfat/super.c:319-327`
- `sys_tz` replaces it with `-sys_tz.tz_minuteswest`, the kernel's zone as last set by `settimeofday` (0 until user space sets it; no
  daylight rules per date); it wins over `time_offset=` and only `sys_tz` is shown in the mount options. `linux:fs/exfat/misc.c:60-65`,
  `linux:kernel/time/time.c:192-195`, `linux:fs/exfat/super.c:146-149`
- Neither can change on remount (-EINVAL). `super.c:789-798`

## check: time range of the superblock (EXFAT-VAL-TIME-002, EXFAT-VAL-TIME-003)

- `s_time_min` = 315532800 (1980-01-01 00:00:00 UTC), `s_time_max` = 4354819199 (2107-12-31 23:59:59 UTC), granularity 10 ms.
  `linux:fs/exfat/super.c:682-685`, `linux:fs/exfat/exfat_raw.h:193-195`
- The range is **not applied to times read from disk**: an offset at the edges, or out-of-range fields, give stat values before 1980 or
  after 2107. It applies to times being set (`linux:fs/attr.c:468-476`).
- From the code (`unobserved`): a write-back stores the UTC value with offset 80h and no range check, so a UTC time in 1979 is encoded
  with year field 127 (2107) and one in 2108 with year field 0 (1980). `linux:fs/exfat/misc.c:93-115 exfat_set_entry_time`, `linux:fs/exfat/inode.c:49-72`

## check: which times statx shows (EXFAT-VAL-TIME-001)

- mtime = last-modified; **ctime = a copy of mtime**; btime = creation (`STATX_BTIME` set); atime = last-accessed, seconds rounded down
  to even and 0 ns in `getattr`. `linux:fs/exfat/inode.c:409-412`, `linux:fs/exfat/file.c:328-334`, `linux:fs/exfat/misc.c:123`
- The root has no entry: its times are the mount time. `linux:fs/exfat/super.c:393-394 exfat_read_root`

## check: allocation and system stubs decided at mount, listing or label (EXFAT-BITMAP-002, EXFAT-VAL-BITMAP-002, EXFAT-VAL-BITMAP-003, EXFAT-VAL-BITMAP-004, EXFAT-VAL-BITMAP-005, EXFAT-VAL-BITMAP-006, EXFAT-VAL-DIR-012, EXFAT-INV-BITMAP-001, an unknown invariant, EXFAT-GRD-BITMAP-007, an unknown invariant, an unknown invariant, EXFAT-INV-BITMAP-003, EXFAT-INV-BITMAP-005, an unknown invariant, EXFAT-GRD-CHAIN-013, EXFAT-CHK-DIR-019, an unknown invariant, an unknown invariant, EXFAT-VAL-DIR-011, EXFAT-VAL-DIR-013)

- Bitmap (first 0x81 with BitmapFlags exactly 0, so 01h or 02h alone fails the mount; DL bounds; read contiguously from FirstCluster
  whatever the FAT says; own bits; statfs): `linux-exfat-reader-boot.md`, "check: allocation bitmap entry at mount" and "check: statfs".
  The search follows the root chain, so an entry in a later root cluster is found. `linux:fs/exfat/balloc.c:131-167 exfat_load_bitmap`
- A FirstCluster outside the heap for the bitmap (EXFAT-GRD-BITMAP-007): no range test was traced in the boot section; outcome
  `unobserved` beyond the own-cluster bit test.
- Root and directory loops, directory bits: boot trace (root chain) and set trace ("check: loops and shared clusters", "check: directory
  size and chain walking").
- Unknown or extra root primaries, benign or critical, are skipped by listing and lookup: set trace, "check: entry type classes".

## check: up-case table stubs (EXFAT-VAL-UPCASE-001, EXFAT-VAL-UPCASE-002, EXFAT-VAL-NAME-005, EXFAT-VAL-UPCASE-003, EXFAT-VAL-UPCASE-004, EXFAT-CHK-UPCASE-008, EXFAT-VAL-UPCASE-009, EXFAT-GRD-UPCASE-010, EXFAT-VAL-UPCASE-011, EXFAT-GRD-UPCASE-012, EXFAT-GRD-UPCASE-013, EXFAT-INV-UPCASE-007, EXFAT-VAL-UPCASE-014, EXFAT-GRD-UPCASE-015)

Missing entry, size 0, checksum and short table: `linux-exfat-reader-boot.md`, "check: up-case table entry at mount". Added:

- Whole sectors are read from FirstCluster onward, contiguously; the checksum covers the bytes consumed up to the word that completes
  index FFFFh, not exactly DL. So a TableChecksum over extra trailing bytes (EXFAT-VAL-UPCASE-003) mismatches and the default table is used; a
  fragmented table (EXFAT-VAL-UPCASE-004) reads wrong bytes, with the same result. `linux:fs/exfat/nls.c:647-700 exfat_load_upcase_table`
- Compressed (any run lengths) and uncompressed forms are read; a final literal FFFFh at index FFFFh counts as identity. A run past
  FFFFh is accepted if the checksum matches the consumed bytes. The first 128 mappings are taken as stored. `nls.c:678-700`
- A table ending at index FFFFh exactly (mapping of FFFFh absent) passes (`index >= 0xFFFF`). `nls.c:694`
- FirstCluster has no range test: a wrong sector gives a checksum mismatch (default table) or a read error (mount fails). A DL far past
  the volume reads sectors until one fails, then -EIO, mount fails; a moderately large DL is read and ignored after FFFFh. An odd DL is
  rounded up to a sector. `nls.c:767-790 exfat_create_upcase_table`
- Two entries: the first is used. An entry after a 00h in a **later** root cluster is still found (the 00h only ends the current
  cluster's scan). `nls.c:750-775`

## check: label and GUID stubs (EXFAT-VAL-LABEL-003, EXFAT-VAL-LABEL-004, EXFAT-VAL-LABEL-005, EXFAT-VAL-LABEL-006, EXFAT-VAL-LABEL-007, EXFAT-VAL-LABEL-008, EXFAT-VAL-LABEL-009, EXFAT-DMG-LABEL-013, EXFAT-VAL-LABEL-011, EXFAT-VAL-LABEL-012, EXFAT-DMG-LABEL-013, EXFAT-VAL-LABEL-001, EXFAT-INV-GUID-001, EXFAT-CHK-ENTRY-008, EXFAT-INV-GUID-003, EXFAT-INV-GUID-004)

- Label read, absent, deleted, CharacterCount 0 and above 11 (so EXFAT-DMG-LABEL-013 and EXFAT-DMG-LABEL-013 give -EIO on GETFSLABEL only):
  `linux-exfat-reader-boot.md`, "check: volume label". The characters up to CharacterCount are taken as stored, with no character
  filter; reserved bytes are not read; the first 0x83 wins. `linux:fs/exfat/dir.c:1290-1324 exfat_read_volume_label`
- The Volume GUID entry is never read: it is a benign primary that listing and lookup skip, so its value, checksum, SecondaryCount and
  number change nothing (`linux-exfat-reader-set.md`, "check: entry type classes").

## check: stubs that only writers reach (an unknown case, an unknown case, an unknown case)

- Appending, defragmenting and deleting are not reader behaviour. Their results read by the sections above; unlink is in
  `linux-exfat.md`, "unlink".

## relan: time conversion (EXFAT-VAL-TIME-008, EXFAT-VAL-TIME-009, EXFAT-INV-TIME-003, EXFAT-VAL-TIME-002, EXFAT-VAL-TIME-007)

- Day 0, month 0 or above 12, hour above 23, minute above 59, double seconds above 29, or 10 ms above 199: error message and the time
  is 0 (1970-01-01); the file still loads. Day past the month's end rolls over. `exfat:libexfat/time.c:56-86 exfat_exfat2unix`
- Every fourth year counts as leap, 2100 too: from 2100-03-01 on, times come out one day late. `time.c:89-95`, `LEAP_YEARS`
- Offset valid: signed 7-bit quarter hours. Clear: the host's zone at mount. `time.c:103-109`, `:160 exfat_tzset`, `exfat:libexfat/mount.c:188`
- 10 ms contributes whole seconds only (no fraction). mtime, atime; ctime = mtime; no creation time. `exfat:libexfat/node.c:132 init_node_meta1`, `exfat:libexfat/utils.c:28 exfat_stat`

## relan: sizes and file data (EXFAT-VAL-FILE-001, EXFAT-VAL-FILE-002, EXFAT-VAL-FILE-005, EXFAT-VAL-FILE-006, EXFAT-GRD-FILE-007, an unknown invariant, EXFAT-GRD-FILE-008, EXFAT-GRD-FILE-009, EXFAT-DMG-CHAIN-011, EXFAT-GRD-CHAIN-018)

- At load: VDL > DL, DL 0 with a FirstCluster (EXFAT-VAL-FILE-005), DL > 0 with an invalid FirstCluster, DL above the heap, DL 0 with NoFatChain,
  or a directory size not a multiple of CS is an error: nothing is clamped, and the **whole directory** fails to load (-EIO).
  `exfat:libexfat/node.c:209-293 check_node`, `:296 parse_file_entries`, `:532 exfat_cache_directory`
- Bytes past VDL are zero filled. `exfat:libexfat/io.c:390 exfat_generic_pread`
- NoFatChain (bit 1 set) is cluster+1; otherwise the FAT. A cluster outside the heap, including an early end of chain or a NoFatChain
  run past the heap, gives -EIO for that read. `exfat:libexfat/cluster.c:73 exfat_next_cluster`, `io.c:420-445`, `exfat:libexfat/exfat.h:49`
