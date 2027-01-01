# Trace: common writers (relan exfat v1.4.0, FatFs R0.16)

Sources `exfat` v1.4.0 (cache folder `exfat`) and `fatfs` R0.16. Read from code only; no tool was run. Numbers marked "computed" come from scripts that repeat the code's arithmetic (unit folder `tmp/layout.py`, `tmp/upcase.py`) and are `unobserved` until Phase 2 builds the images. Offsets are bytes unless "sec". The mkfs.exfat options `--upcase` and `-U` are fully covered in `mkfs.exfat.md` (sections `mkfs.exfat:--upcase`, `mkfs.exfat:-U`, `root entries`); the Linux driver as writer is in `linux-exfat.md`.

## mkexfatfs: path, guards and writes [EXFAT-VAL-UPCASE-001, EXFAT-VAL-DIR-011, EXFAT-VAL-CHAIN-008]

- Path: `main` -> `setup` -> `mkfs` = `check_size`, `erase`, `create`, fsync. exfat:mkfs/main.c:197 main; exfat:mkfs/mkexfat.c:127 mkfs
- Object order, each aligned and written in turn: main boot region, backup boot region, FAT, allocation bitmap, up-case table, root directory. exfat:mkfs/main.c:38 objects
- No check for an existing file system, no partition table, no discard. It formats the whole target; its size is not changed. exfat:mkfs/main.c:157 setup
- Only guard on size: the end of the last object must fit ("too small device"). exfat:mkfs/mkexfat.c:30 check_size
- `erase` zeroes only the six objects' own extents (12+12 sectors, FAT `volume/cluster*4` bytes, bitmap bytes, 5836 up-case bytes, one root cluster). Gaps and the rest of the heap keep old content. exfat:mkfs/mkexfat.c:77 erase

## mkexfatfs: defaults

- Sector size is always 512 (`setup(dev, 9, ...)`); there is no sector option. exfat:mkfs/main.c:197 main
- Cluster size by volume size: `< 256 MiB` 4 KiB; `< 32 GiB` 32 KiB; else the smallest 2^i >= 128 KiB that keeps the cluster count in range. No 512-byte default for small volumes; exactly 256 MiB gives 32 KiB (mkfs.exfat gives 4 KiB). exfat:mkfs/main.c:101 setup_spc_bits
- FAT starts at sector 128; FAT length = sectors for `volume/cluster` entries, rounded so that FatOffset+FatLength is a multiple of the cluster; heap (bitmap) starts at the next cluster boundary after `volume/cluster*4` bytes of FAT. ClusterCount = volume/cluster - ((FatOffset+FatLength) >> spc). exfat:mkfs/fat.c:29 fat_alignment; exfat:mkfs/vbr.c:40 init_sb
- Label none, serial from the clock, PartitionOffset 0.

## mkexfatfs:-n

- UTF-8 to UTF-16 into 16 units: up to **15** units are accepted (specification: 11), longer is "name is too long". No invalid-character check. exfat:mkfs/main.c:134 setup_volume_label; exfat:libexfat/utf.c:212 exfat_utf8_to_utf16
- Root entry 0: all 15 units (30 bytes, offsets 2..31, so a label of 12..15 units runs over the reserved bytes), CharacterCount, type 83h. exfat:mkfs/rootdir.c:39 init_label_entry [EXFAT-DMG-LABEL-013]
- Without `-n`, or with `-n ""`: the entry is type **03h** (not in use), all other 31 bytes zero; the slot is still there and holds no name. exfat:mkfs/rootdir.c:39 init_label_entry [EXFAT-VAL-LABEL-007, EXFAT-VAL-LABEL-008]

## mkexfatfs:-s

- Value is **sectors per cluster** (`atoi`, must be a power of two; 0 and others are refused). Refused if the volume then has more than LAST_DATA_CLUSTER clusters. No 32 MiB upper limit is checked here (libexfat mount refuses `sector_bits + spc_bits > 25`). exfat:mkfs/main.c:101 setup_spc_bits; exfat:mkfs/main.c:179 logarithm2; exfat:libexfat/mount.c:239 exfat_mount

## mkexfatfs:-i

- `strtol` base 16, no error check. Value 0 (or no `-i`) means `(tv_sec << 20) | tv_usec` cut to 32 bits. exfat:mkfs/main.c:197 main; exfat:mkfs/main.c:142 setup_volume_serial

## mkexfatfs:-p

- Decimal first sector, written to PartitionOffset only (offset 64, both boot sectors); layout is unchanged and no partition table is written. exfat:mkfs/main.c:197 main; exfat:mkfs/vbr.c:54 init_sb

## mkexfatfs: boot regions

- Boot sector: EB 76 90, `EXFAT   `, revision 1.00, VolumeFlags 0, NumberOfFats 1, DriveSelect 80h, **PercentInUse 0** (not FFh, although 4 clusters are used on the base below), BootCode all zero, 55AA. exfat:mkfs/vbr.c:40 init_sb
- Sectors 1-8: zero with AA550000h in the last four bytes; 9-10 (OEM, reserved) zero; sector 11 the checksum repeated (bytes 106, 107, 112 skipped). Backup region identical. exfat:mkfs/vbr.c:82 vbr_write; exfat:libexfat/utils.c:97 exfat_vbr_start_checksum

## mkexfatfs: FAT, bitmap, up-case table and root entries [EXFAT-VAL-UPCASE-001, EXFAT-VAL-CHAIN-008, EXFAT-BITMAP-002]

- FAT[0] FFFFFFF8h, FAT[1] FFFFFFFFh; contiguous chains for bitmap, up-case table, root. exfat:mkfs/fat.c:65 fat_write
- Bitmap: bits for the bitmap, up-case and root clusters; DataLength `ceil(clusters in heap / 8)`; unused bits zero. exfat:mkfs/cbm.c:35 cbm_size; exfat:mkfs/cbm.c:42 cbm_write
- Up-case table: built-in compressed table of 5836 bytes, TableChecksum E619D30Dh (computed; same value as mkfs.exfat's). exfat:mkfs/uct.c:36 uct_write; exfat:mkfs/uctc.c upcase_table
- Root, one cluster: label (83h or 03h), bitmap (81h, flags 0, cluster 2), up-case (82h), then zeros. No GUID entry and no reserved slot for one (mkfs.exfat puts 20h/A0h second). exfat:mkfs/rootdir.c:78 rootdir_write

## base: mkexfatfs on 16 MiB

File 16,777,216 bytes. Computed, `unobserved` until built. exfat:mkfs/vbr.c:40 init_sb

- BytesPerSectorShift 9, SectorsPerClusterShift 3, PartitionOffset 0, VolumeLength 32768 sec.
- Main boot region 0..6143, backup 6144..12287; 12288..65535 not written.
- FAT: FatOffset 128 sec (byte 65536), FatLength 32 sec (16384 bytes). [0] FFFFFFF8, [1] FFFFFFFF, [2] FFFFFFFF, [3] 4, [4] FFFFFFFF, [5] FFFFFFFF; rest 0.
- ClusterHeapOffset 160 sec (byte 81920), ClusterCount 4076, heap ends at 16777216. Cluster N is at 81920 + (N-2)*4096. FirstClusterOfRootDirectory 5.
- Bitmap: cluster 2 (byte 81920), 510 bytes, first byte 0Fh.
- Up-case: clusters 3-4 (byte 86016), 5836 bytes, E619D30Dh.
- Root: cluster 5 (byte 94208), 4096 bytes: label +0, bitmap +32 (DataLength 510), up-case +64 (cluster 3, length 5836).
- With `-i 0x12345678` and no `-n`, boot checksum A92A58CCh.

## exfatlabel-relan [EXFAT-VAL-LABEL-004, EXFAT-VAL-LABEL-006, EXFAT-VAL-LABEL-008, EXFAT-VAL-LABEL-009, EXFAT-DMG-LABEL-013, EXFAT-VAL-DIR-011, EXFAT-VAL-LABEL-001]

- `exfatlabel dev` mounts read-only and prints; `exfatlabel dev label` mounts read-write, sets, unmounts. exfat:label/main.c:27 main
- Mount refuses a bad main boot checksum, and any in-use root entry other than 81h, 82h, 83h, 85h (so a volume with a GUID entry A0h is refused without repair). exfat:libexfat/mount.c:109 verify_vbr_checksum; exfat:libexfat/node.c:519 readdir
- Label: up to 15 UTF-16 units (surrogate pairs allowed, spaces kept, no invalid-character check). exfat:libexfat/node.c:1212 exfat_set_label
- The first **in-use** 83h entry is rewritten whole (name field 30 bytes, zero-padded). With none (e.g. mkexfatfs without `-n`), the first root slot not held by a file set and with InUse clear is used, so usually the 03h slot; the root is extended if full. exfat:libexfat/node.c:1196 find_label; exfat:libexfat/node.c:829 find_slot; exfat:libexfat/node.c:807 check_slot
- Empty label: the entry is written as **03h**, CharacterCount 0, name zeros (Linux and FatFs keep 83h with count 0). The cleared entry holds no old name. exfat:libexfat/node.c:1212 exfat_set_label
- On unmount: VolumeDirty is cleared (even if it was set before; this tool never sets it), PercentInUse recomputed (rounded to nearest) unless it was FFh, and only the main boot sector is written. exfat:libexfat/mount.c:343 finalize_super_block

## fuse: mount, unmount and volume state

- At FUSE init the main boot sector is rewritten with VolumeDirty set; at unmount it is cleared (also a flag that was already set) and PercentInUse updated unless FFh. The backup boot region is never written. exfat:fuse/main.c:418 fuse_exfat_init; exfat:libexfat/mount.c:157 exfat_soil_super_block; exfat:libexfat/mount.c:343 finalize_super_block
- A dirty volume mounts with a warning only. exfat:libexfat/mount.c:293 exfat_mount
- There is no label operation in the FUSE driver; labels are set by `exfatlabel-relan` (above). exfat:fuse/main.c:435 fuse_exfat_ops

## fuse: create, mkdir, delete, rename [EXFAT-VAL-FILE-004, EXFAT-VAL-DIR-012]

- New file: 85h (attributes 20h; directory 10h), C0h with flags 01h (NoFatChain clear), FirstCluster 0, lengths 0, C1h entries; SetChecksum and NameHash. SecondaryCount = 1 + name entries. exfat:libexfat/node.c:894 commit_entry
- New directory: then truncated to one cluster, zeroed: NoFatChain set, DataLength = ValidDataLength = cluster size. exfat:libexfat/node.c:995 exfat_mkdir
- Slot choice: first run of slots not held by live sets (deleted entries are reused; in the root, in-use system entries are skipped); else the directory grows. exfat:libexfat/node.c:829 find_slot
- The root is chained through the FAT; a subdirectory stays NoFatChain while the next cluster is free. exfat:libexfat/mount.c:296 exfat_mount; exfat:libexfat/cluster.c:239 grow_file
- Delete: InUse bits cleared, other bytes kept; clusters freed; the directory is **shrunk** to the clusters its last live file set needs (the root too; the count ignores benign secondaries after the name). exfat:libexfat/node.c:680 erase_entries; exfat:libexfat/node.c:712 shrink_directory
- Rename: a new set at a new slot (old one marked deleted), only 85h, C0h, C1h written: Vendor Extension/Allocation secondaries are dropped. Times unchanged. exfat:libexfat/node.c:1025 rename_entry
- Ordinary updates read the set, change fields and recompute SetChecksum over all SecondaryCount+1 entries, so benign secondaries survive; flags become 01h or 03h. exfat:libexfat/node.c:628 exfat_flush_node

## fuse: allocation, NoFatChain, fragmentation [EXFAT-VAL-BITMAP-001, an unknown case, EXFAT-VAL-CHAIN-001, EXFAT-VAL-CHAIN-002, EXFAT-VAL-CHAIN-003, EXFAT-VAL-FILE-005, an unknown case]

- First cluster: first free from the heap start, file NoFatChain. Next: first free at or after previous+1, wrapping to the start (so later data can lie at a lower cluster number). exfat:libexfat/cluster.c:194 allocate_cluster; exfat:libexfat/cluster.c:239 grow_file
- While contiguous no FAT entry is written. On the first non-adjacent cluster the old run gets FAT links, NoFatChain is cleared and stays cleared. exfat:libexfat/cluster.c:225 make_noncontiguous; exfat:libexfat/cluster.c:283 grow_file
- Shrink/free: chained files get EOC on the new last cluster and **zero** FAT entries for freed clusters (unlike Linux and FatFs); NoFatChain files only clear bitmap bits, so their FAT entries keep whatever they held. exfat:libexfat/cluster.c:304 shrink_file
- FAT writes go out at once; the bitmap is written when a node is flushed, and the directory set at flush/close. An interrupted write can leave FAT/bitmap ahead of the entry (outcome `unobserved`). exfat:libexfat/cluster.c:157 exfat_flush; exfat:libexfat/node.c:628 exfat_flush_node
- The bitmap is read and written rounded up to 8-byte words on little-endian hosts; bits past ClusterCount are never set by allocation and are written back as read. exfat:libexfat/exfat.h:57 BMAP_SIZE; exfat:libexfat/cluster.c:157 exfat_flush

## fuse: file data and ValidDataLength [EXFAT-VAL-FILE-001, EXFAT-VAL-FILE-002, EXFAT-VAL-FILE-003, EXFAT-VAL-FILE-005]

- Write past the end of file: the gap is allocated and **zeroed**, then the write extends DataLength and ValidDataLength. Truncate (grow) zeroes ValidDataLength..new size and sets ValidDataLength = DataLength. So relan does not itself leave ValidDataLength < DataLength (barring a failed write). exfat:libexfat/io.c:454 exfat_generic_pwrite; exfat:libexfat/cluster.c:406 exfat_truncate
- On a file that already has ValidDataLength < DataLength (e.g. made by Linux), a write inside DataLength but beyond ValidDataLength does **not** zero the gap; ValidDataLength jumps to the write end and the stale bytes become file content. exfat:libexfat/io.c:465 exfat_generic_pwrite
- Truncate to 0 sets FirstCluster 0 and clears NoFatChain; no empty file keeps clusters. exfat:libexfat/cluster.c:332 shrink_file; exfat:libexfat/node.c:664 exfat_flush_node
- Lengths are 64-bit; files over 4 GiB are not limited by the code. exfat:libexfat/node.c:144 init_node_meta2
- Reads beyond ValidDataLength return zeros. exfat:libexfat/io.c:405 exfat_generic_pread

## fuse: times and UTC offsets [EXFAT-VAL-TIME-001, EXFAT-VAL-TIME-002, EXFAT-VAL-TIME-003, EXFAT-VAL-TIME-004, EXFAT-VAL-TIME-005, EXFAT-VAL-TIME-006, EXFAT-VAL-TIME-007]

- Create: all three times = now; 10msIncrement 0 or 100 (odd second) for create and modify; all three offset bytes = the host zone with OffsetValid **set**. exfat:libexfat/node.c:912 commit_entry
- Stored values are local time; the offset is computed once at mount from the current DST state and used for every date. UTC host gives 80h; TZ gives positive or negative quarter hours. exfat:libexfat/time.c:114 exfat_unix2exfat; exfat:libexfat/time.c:160 exfat_tzset
- Never writes 10ms 1..99 or 101..199, never clears OffsetValid. exfat:libexfat/time.c:153 exfat_unix2exfat
- `utimens` sets modify and access times only (nanoseconds dropped; access has no 10ms field, so its odd second is lost). Creation time cannot be set and is never rewritten, so three distinct offsets cannot be made. exfat:libexfat/node.c:1172 exfat_utimes; exfat:libexfat/node.c:652 exfat_flush_node
- Every write and size change sets modify time; every file read sets access time (not with `ro` or `noatime`). exfat:libexfat/io.c:449 exfat_generic_pread; exfat:libexfat/cluster.c:439 exfat_truncate
- Range: local times before 1980-01-01 clamp to it; no upper clamp (year field is 7 bits). Leap years are `year % 4 == 0`, so relan treats 2100 as leap: dates after 28 Feb 2100 are one day off from the calendar (and it reads 29 Feb 2100 as written). exfat:libexfat/time.c:48 IS_LEAP_YEAR; exfat:libexfat/time.c:124 exfat_unix2exfat
- On read, an offset with OffsetValid clear is taken as host local time. exfat:libexfat/time.c:104 exfat_exfat2unix

## fatfs: build configuration

- Stock `ffconf.h` has exFAT, LFN, `f_mkfs`, label, `f_expand`, chmod/utime and create-time all off (`FF_FS_EXFAT` 0, `FF_USE_LFN` 0, `FF_USE_MKFS` 0, `FF_USE_LABEL` 0, `FF_USE_EXPAND` 0, `FF_USE_CHMOD` 0, `FF_FS_CRTIME` 0); a build must turn them on. fatfs:source/ffconf.h:33; fatfs:source/ffconf.h:246; fatfs:source/ffconf.h:266
- Time comes from the platform's `get_fattime()`; with `FF_FS_NORTC` 1 it is the fixed `FF_NORTC_*` date at 00:00. fatfs:source/ff.c:270 GET_FATTIME

## fatfs: f_mkfs layout and options [EXFAT-VAL-DIR-011, EXFAT-VAL-CHAIN-008, EXFAT-BITMAP-002]

- exFAT is chosen if `fmt` has FM_EXFAT and it is the only FM_ type, or the volume is >= 4000000h sectors, or the cluster is > 128 sectors. fatfs:source/ff.c:6165 f_mkfs
- Without FM_SFD a single MBR partition is made: start sector 63 (PartitionOffset 63), type 07h, size = rest of drive; the MBR is written last. With FM_SFD the volume starts at 0. fatfs:source/ff.c:6154 f_mkfs; fatfs:source/ff.c:6527 f_mkfs; fatfs:source/ff.c:5999 create_partition
- Refused: < 128 sectors, or for exFAT < 4096 sectors; fewer than 16 or more than 7FFFFFFDh clusters; metadata >= half the volume. fatfs:source/ff.c:6160 f_mkfs; fatfs:source/ff.c:6191 f_mkfs
- Cluster: `au_size` bytes (power of two, at most 16 MiB, else auto); auto 8 sectors, 64 from 80000h sectors, 256 from 4000000h sectors. fatfs:source/ff.c:6095 f_mkfs; fatfs:source/ff.c:6197 f_mkfs
- FatOffset 32 sec; FatLength = `ceil((vol/au + 2)*4 / ss)`; the heap start is aligned (absolute sector) to `align` or the device's block size (1 if invalid). One FAT always. fatfs:source/ff.c:6202 f_mkfs; fatfs:source/ff.c:6081 f_mkfs
- Serial = volume sectors + `get_fattime()`; there is no option. fatfs:source/ff.c:6183 f_mkfs
- Writes, in order: up-case table, bitmap (whole sectors), FAT (whole length, chains for bitmap, up-case, root), root cluster, both boot regions. fatfs:source/ff.c:6213 f_mkfs
- Boot sector: EB 76 90, BootCode `EB FE` then zeros, VolumeFlags 0, **PercentInUse 0**, 55AA at offset 510 for any sector size; extended sectors end in 55AA; OEM and reserved zero. fatfs:source/ff.c:6306 f_mkfs; fatfs:source/ff.c:6327 f_mkfs
- Root: entry 0 = **83h** label entry with count 0, then 81h (cluster 2, length `ceil(n_clst/8)`), then 82h; no GUID slot. No label can be given to `f_mkfs`. fatfs:source/ff.c:6285 f_mkfs [EXFAT-VAL-LABEL-006]

## fatfs: up-case table [EXFAT-VAL-NAME-005]

- The table is generated from `ff_wtoupper`: an identity run of 128 or more characters is written as FFFFh, count; shorter identity runs are literal; mapped characters literal (not the recommended table's packing). The table ends with FFFFh, 00A5h (identity from FF5Bh to FFFFh). TableChecksum over exactly the written bytes. fatfs:source/ff.c:6213 f_mkfs; fatfs:source/ffunicode.c:15464 ff_wtoupper
- Computed: DataLength 4104 bytes, TableChecksum 38F509B0h, 8 compressed runs, covers 0000h-FFFFh. Mappings follow FatFs's own tables, so they can differ from the recommended table. `unobserved` until built.

## fatfs: f_write and cluster status [EXFAT-VAL-CHAIN-001, EXFAT-VAL-CHAIN-002, EXFAT-VAL-CHAIN-003, an unknown case, EXFAT-VAL-BITMAP-001]

- Status `obj.stat`: 2 contiguous (NoFatChain), 0 chain valid on the FAT, 3 fragmented in this session with the first fragment not yet on the FAT. fatfs:source/ff.c:1563 create_chain
- New chain: bit set in the bitmap, status 2, no FAT write; search starts at the last allocated cluster and wraps (so later data can get a lower number). fatfs:source/ff.c:1549 create_chain
- Fragmentation: at the first non-adjacent cluster the first run's length is remembered (status 3); later fragments are written to the FAT when the next one starts; the first fragment's links and the last fragment plus EOC are written at `f_sync`/`f_close` (`fill_first_frag`, `fill_last_frag`). Before that the FAT lacks them. fatfs:source/ff.c:1395 fill_first_frag; fatfs:source/ff.c:1418 fill_last_frag; fatfs:source/ff.c:4238 f_sync
- `f_lseek` also writes the pending last fragment. fatfs:source/ff.c:4571 f_lseek
- Reading a chain: a FAT value has its top bit masked, so FFFFFFFFh reads as 7FFFFFFFh. fatfs:source/ff.c:1230 get_fat
- NoFatChain files keep stale or zero FAT entries. A file that becomes contiguous again after a truncate goes back to status 2. fatfs:source/ff.c:1503 remove_chain

## fatfs: ValidDataLength, f_lseek and f_expand [EXFAT-VAL-FILE-001, EXFAT-VAL-FILE-002, EXFAT-VAL-FILE-003]

- FatFs ignores ValidDataLength on open (only DataLength is loaded) and at every sync of a modified file writes ValidDataLength = DataLength, without zeroing: a Linux-made tail becomes stale file content. It never produces ValidDataLength < DataLength. fatfs:source/ff.c:2212 init_alloc_info; fatfs:source/ff.c:4253 f_sync
- `f_lseek` past the end in write mode allocates clusters and sets DataLength without writing data: old heap bytes are in the file, with ValidDataLength = DataLength. fatfs:source/ff.c:4666 f_lseek
- `f_expand(size, 1)`: only on an empty writable file; one contiguous bitmap run, status 2, DataLength = size, no FAT writes, no data writes; after close NoFatChain with ValidDataLength = DataLength. `opt` 0 only moves the next-allocation hint. Fails (FR_DENIED) with no contiguous run. fatfs:source/ff.c:5739 f_expand; fatfs:source/ff.c:5749 f_expand
- Sizes are 64-bit on exFAT; files over 4 GiB are allowed. fatfs:source/ff.c:4118 f_write

## fatfs: entries, create, truncate and delete [EXFAT-VAL-FILE-004, an unknown case, EXFAT-VAL-FILE-005]

- New file: attributes 20h, flags 01h, FirstCluster 0, lengths 0; an existing file opened with FA_CREATE_ALWAYS is reset the same way (create time replaced, secondaries count kept) and its chain removed. fatfs:source/ff.c:3852 f_open; fatfs:source/ff.c:2288 create_xdir
- `f_sync` sets ARC, flags `stat|1`, FirstCluster, both lengths. fatfs:source/ff.c:4249 f_sync
- `f_mkdir`: one zeroed cluster, flags 03h (NoFatChain), both lengths = cluster size. A directory that grows gets a new cluster, lengths += cluster size. fatfs:source/ff.c:5223 f_mkdir; fatfs:source/ff.c:2515 dir_register
- Delete/truncate on exFAT clears bitmap bits and **leaves the freed FAT entries**; a chained file's new last cluster gets EOC, a contiguous one gets no FAT write. Deleting clears only the InUse bits. fatfs:source/ff.c:1463 remove_chain; fatfs:source/ff.c:2621 dir_remove
- Bitmap and FAT reach disk before the file's entry (at sync): an interrupted write leaves allocated clusters the entry does not cover (`unobserved` as to exact order on a device). fatfs:source/ff.c:1566 create_chain; fatfs:source/ff.c:4236 f_sync
- PercentInUse: when allocation changed, rewritten in the main boot sector only, rounded down, even if it was FFh. VolumeDirty is never set or cleared. fatfs:source/ff.c:1132 sync_fs

## fatfs: times, f_utime and create times [EXFAT-VAL-TIME-001, EXFAT-VAL-TIME-004, EXFAT-VAL-TIME-007, EXFAT-VAL-TIME-009]

- Times are DOS format from `get_fattime()` (2-second steps), with 10msIncrement 0 and all offset bytes 00h (OffsetValid clear). Create sets create and modify time; sync sets modify time. fatfs:source/ff.c:3862 f_open; fatfs:source/ff.c:4254 f_sync; fatfs:source/ff.c:5224 f_mkdir
- Last-accessed time is written as **0** (month 0, day 0) on create, mkdir and every sync. fatfs:source/ff.c:4257 f_sync; fatfs:source/ff.c:3859 f_open
- `f_utime` (needs `FF_USE_CHMOD`) sets modify time if `fdate` != 0 and create time only with `FF_FS_CRTIME` and `crdate` != 0; 10ms and offset cleared; access time not touched. No range or calendar check, so values are whatever the caller passes. fatfs:source/ff.c:5455 f_utime

## fatfs: f_setlabel [EXFAT-VAL-LABEL-003, EXFAT-VAL-LABEL-004, EXFAT-VAL-LABEL-006, EXFAT-VAL-LABEL-009]

- Needs `FF_USE_LABEL`. Up to 11 UTF-16 units (surrogate pair counts 2); the string stops at the first character below space; `/ * : < > | \ " ?` and DEL are refused; spaces are kept; no upcasing. fatfs:source/ff.c:5626 f_setlabel
- The first in-use 83h entry gets CharacterCount and 22 name bytes (zero-padded), bytes 24..31 kept; an empty label stays 83h with count 0. With no entry and a non-empty label, the first free root slot is used (root extends if full). No checksum. fatfs:source/ff.c:5677 f_setlabel; fatfs:source/ff.c:5693 f_setlabel

## writer answers by stub

- Order of system entries: mkexfatfs and FatFs `label, bitmap, up-case`; mkfs.exfat `label, GUID slot, bitmap, up-case` (`mkfs.exfat.md`, root entries). Relabeling never moves entries; `exfatlabel-relan` and `f_setlabel` put a new label in the first free slot. [EXFAT-VAL-DIR-011]
- A deleted label entry from these writers (mkexfatfs without `-n`, relan clearing) has zero name bytes. A deleted label still holding a name needs a field edit. [EXFAT-VAL-LABEL-008]
- Neither writer makes a GUID entry, a vendor entry, a bad-cluster mark, or a fragmented or relocated bitmap or up-case table from mkfs. [EXFAT-VAL-LABEL-001, EXFAT-VAL-BITMAP-003, EXFAT-VAL-BITMAP-004, EXFAT-VAL-BITMAP-005, EXFAT-VAL-CHAIN-006, EXFAT-VAL-UPCASE-004]
- Field-edit stubs (invariant breaks, reserved bits, oversized lengths, offsets out of range) need no writer behaviour beyond the base layouts above.
