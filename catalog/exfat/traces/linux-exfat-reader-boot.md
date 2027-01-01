# Trace: linux-exfat-reader (v7.3), mount to readable root, statfs, label

Pointers are `linux:fs/exfat/<file>:<line> <symbol>` at v7.3. "Mount fails" means `mount` returns an error and nothing is readable.
Order of the mount path (`linux:fs/exfat/super.c:595 __exfat_fill_super`): read boot sector (:429) → verify boot region (:550) →
count root chain (:619) → up-case table (:625) → bitmap (:631) → root's own bitmap bit (:637) → count used clusters (:648) →
NLS and root inode (`super.c:718`, `super.c:353 exfat_read_root`). Read from static code; nothing was run.

## check: device and logical sector size
- `sb_min_blocksize(sb, 512)` 0 gives -EINVAL; sector 0 unreadable gives -EIO (`linux:fs/exfat/super.c:429 exfat_read_boot_sector`).
- After the field checks, block size is set to the volume's sector size; a sector size smaller than the device's logical block size
  fails with -EIO "logical sector size too small for device" (`linux:fs/exfat/super.c:395 exfat_calibrate_blocksize`). A larger one
  is applied with `sb_set_blocksize` and sector 0 is re-read (same function). All later sector numbers are in the volume's sector size.
  (EXFAT-VAL-BOOT-001)

## check: BootSignature
- `signature` (bytes 510..511) != AA55h: -EINVAL "invalid boot record signature", the first check (`linux:fs/exfat/super.c:449 exfat_read_boot_sector`).
  The offset is 510 for every sector size (the struct field). (EXFAT-CHK-BOOT-021, EXFAT-VAL-BOOT-001)

## check: FileSystemName
- `fs_name` != "EXFAT   " (8 bytes): -EINVAL (`linux:fs/exfat/super.c:454 exfat_read_boot_sector`). (EXFAT-CHK-BOOT-021)

## check: MustBeZero
- Any non-zero byte in 11..63: -EINVAL with no message of its own, only "failed to read boot sector" (`linux:fs/exfat/super.c:463 exfat_read_boot_sector`,
  `super.c:595 __exfat_fill_super`). (EXFAT-CHK-BOOT-021)

## check: JumpBoot, BootCode, PartitionOffset, DriveSelect, VolumeSerialNumber
- No code reads JumpBoot or BootCode: a mount does not depend on them (the whole check list is `linux:fs/exfat/super.c:429 exfat_read_boot_sector`);
  they count only in the boot checksum. (EXFAT-INV-BOOT-012, EXFAT-VAL-BOOT-010)
- `partition_offset`, `vol_serial` are declared (`linux:fs/exfat/exfat_raw.h:95 boot_sector`) and never used by the driver; statfs `f_fsid`
  comes from the device number, not the serial (`linux:fs/exfat/super.c:55 exfat_statfs`). (EXFAT-VAL-BOOT-003, EXFAT-VAL-BOOT-009)

## check: FileSystemRevision
- `fs_revision` is never read (declared `linux:fs/exfat/exfat_raw.h:103 boot_sector`): 1.01, 2.00 and 0.00 mount alike. The specification
  says a different major revision shall not be mounted. (EXFAT-CHK-BOOT-026, EXFAT-VAL-BOOT-013)

## check: NumberOfFats
- Not 1 and not 2: -EINVAL "bogus number of FAT structure" (`linux:fs/exfat/super.c:466 exfat_read_boot_sector`). (EXFAT-INV-BOOT-011)
- 2 is mounted: the second FAT is taken at FatOffset + FatLength (`linux:fs/exfat/super.c:497 exfat_read_boot_sector`); FAT reads use FAT 1
  only (`linux:fs/exfat/fatent.c:46 __exfat_ent_get`); FAT writes are mirrored to FAT 2 (`linux:fs/exfat/fatent.c:14 exfat_mirror_bh`).
  ActiveFat is never tested; the bitmap loaded is the first 0x81 entry with BitmapFlags 0 (`linux:fs/exfat/balloc.c:131 exfat_load_bitmap`).
  So a volume with ActiveFat 1 is read from the stale first FAT and bitmap. With NumberOfFats 1 and ActiveFat set the bit is
  likewise ignored. (EXFAT-VAL-BOOT-014, EXFAT-VAL-BOOT-015, EXFAT-GRD-BOOT-027)

## check: BytesPerSectorShift and SectorsPerClusterShift
- BytesPerSectorShift outside 9..12: -EINVAL "bogus sector size bits" (`linux:fs/exfat/super.c:474 exfat_read_boot_sector`,
  `exfat_raw.h:86`). (EXFAT-GRD-BOOT-022)
- SectorsPerClusterShift > 25 - BytesPerSectorShift: -EINVAL "bogus sectors bits per cluster" (`super.c:484`, `exfat_raw.h:88`).
  The maximum (32 MB cluster) is accepted. (EXFAT-GRD-BOOT-022, EXFAT-VAL-BOOT-002)
- All offsets, the checksum span and entries per cluster scale from these two shifts (`super.c:490` onward). (EXFAT-VAL-BOOT-001)

## check: FatOffset, FatLength, ClusterHeapOffset, ClusterCount, VolumeLength
- FatLength * sector size < (ClusterCount + 2) * 4: -EINVAL "bogus fat length" (`linux:fs/exfat/super.c:516 exfat_read_boot_sector`). A longer
  FAT is accepted. (EXFAT-GRD-BOOT-024, EXFAT-VAL-BOOT-005)
- ClusterHeapOffset < FatOffset + FatLength * NumberOfFats: -EINVAL "bogus data start sector" (`super.c:521`). A gap is accepted.
  (EXFAT-GRD-BOOT-024, EXFAT-VAL-BOOT-007)
- FatOffset has no check of its own: a gap after the backup region (> 24) is accepted, and a value below 24 is accepted by the field
  checks (the FAT then overlaps the boot regions; what is read is whatever lies there). (EXFAT-VAL-BOOT-006, EXFAT-GRD-BOOT-024)
- ClusterCount has no upper check against VolumeLength, device size, 2^24-2 or 2^32-11 (the comparisons are only the two above).
  num_clusters is a 32-bit `ClusterCount + 2` (`super.c:504`, `exfat_fs.h:221 exfat_sb_info`), so ClusterCount >= FFFFFFFEh wraps;
  the outcome of the wrapped case is `unobserved`. (EXFAT-GRD-BOOT-023)
- VolumeLength is stored (`super.c:502`) and not compared with the device or heap; its use is a range check on a discard/zeroing path
  (`linux:fs/exfat/fatent.c:393`). A truncated image mounts if the structures needed at mount lie inside it; a later read beyond
  the end fails at `sb_bread`/block I/O. The exact errno per path is `unobserved`. (a removed invariant (VolumeLength is at most the number ...), EXFAT-VAL-BOOT-004, EXFAT-VAL-BOOT-005)
- Sector numbers and byte positions of the heap are 64-bit (`exfat_fs.h:217 exfat_sb_info`, `exfat_fs.h:380 exfat_cluster_to_sector`),
  so data past 4 GiB or 2^32 sectors is addressed. (EXFAT-VAL-BOOT-004)

## check: VolumeFlags
- Read at `linux:fs/exfat/super.c:511 exfat_read_boot_sector`; VolumeDirty gives a warning "Volume was not properly unmounted", MediaFailure a
  warning "Medium has reported failures"; neither refuses or forces read-only (`super.c:529`). (EXFAT-VAL-BOOT-019, EXFAT-VAL-BOOT-019)
- ActiveFat, ClearToZero and reserved bits 4..15 are not tested; they are carried in `vol_flags` (`super.c:511`). (EXFAT-STATE-003)
- Writes (read-write mount only; ro returns before writing) happen through `exfat_set_vol_flags` (`super.c:72`). VolumeDirty and
  MediaFailure found at mount are "persistent": Linux never clears them (`super.c:512`, `super.c:72`). Nothing is written at mount itself.

## check: PercentInUse
- The field is never read or written by the driver (no reference outside the struct, `linux:fs/exfat/exfat_raw.h:109 boot_sector`);
  statfs counts the bitmap. Any value (stale, 101..254, FFh) has no effect. (EXFAT-STATE-004, EXFAT-VAL-BOOT-020)

## check: extended boot sectors
- Sectors 1..8: last 4 bytes of each sector != AA550000h gives the warning "Invalid exboot-signature" only, and the mount goes on
  (`linux:fs/exfat/super.c:566 exfat_verify_boot_region`). (EXFAT-VAL-BOOT-031)
- OEM parameters (sector 9) and the reserved sector (10) are only summed into the checksum (same function).

## check: boot checksum
- Sectors 0..10 summed with bytes 106, 107, 112 of sector 0 skipped (`CS_BOOT_SECTOR`) (`linux:fs/exfat/super.c:550 exfat_verify_boot_region`),
  so changed VolumeFlags or PercentInUse with the old checksum still mount. (EXFAT-VAL-BOOT-016)
- Every 32-bit word of sector 11 must equal the sum; the first mismatch gives -EINVAL "Invalid boot checksum" then "invalid boot
  region" (`super.c:578`, `super.c:607`). No fallback to the backup. (EXFAT-DMG-BOOT-028, EXFAT-DMG-BOOT-029)

## check: backup boot region
- Never read: the mount path reads sectors 0..11 only (`linux:fs/exfat/super.c:550 exfat_verify_boot_region`). A differing, stale or
  zeroed backup has no effect; a damaged main region with a sound backup fails to mount. (EXFAT-VAL-BOOT-017)

## check: FirstClusterOfRootDirectory and the root chain
- Walked through the FAT from that cluster, never as a contiguous run; no DataLength (`linux:fs/exfat/super.c:619 __exfat_fill_super`,
  `linux:fs/exfat/fatent.c:544 exfat_count_num_clusters`). Any position in the heap works, fragmented too. (EXFAT-VAL-BOOT-008, EXFAT-VAL-DIR-008)
- Each step: a cluster outside 2..ClusterCount+1, a FAT entry of 0 (free), FFFFFFF7h (bad) or an out-of-range value gives -EIO and the
  mount fails "failed to count the number of clusters in root"; entries FFFFFFF8h..FFFFFFFFh all mean end of chain
  (`fatent.c:46 __exfat_ent_get`, `fatent.c:110 exfat_ent_get`).
- A loop (no end after ClusterCount steps) gives -EIO "The cluster chain has a loop" (`fatent.c:544`).
- Root cluster 0 or FFFFFFFFh: the count returns 0 without reading the FAT (`fatent.c:552`). With FFFFFFFFh the default up-case table is
  loaded and the bitmap search finds nothing: -EINVAL (`nls.c:738 exfat_create_upcase_table`, `balloc.c:131 exfat_load_bitmap`). With 0
  the directory read computes a sector far outside the volume (`exfat_fs.h:380 exfat_cluster_to_sector`): mount fails; errno
  `unobserved`. Root cluster 1 or > ClusterCount+1 fails in `exfat_ent_get`. (EXFAT-GRD-BOOT-025)

## check: up-case table entry at mount
- First 0x82 entry of the root before the first 00h entry (`linux:fs/exfat/nls.c:738 exfat_create_upcase_table`). The table is read as contiguous
  sectors from its FirstCluster (`nls.c:647 exfat_load_upcase_table`).
- No entry: `exfat_fs_error` "no upcase table entry" and the built-in default table; size 0: `exfat_fs_error` "bad upcase table size"
  and the default (`nls.c:738`). With the default `errors=remount-ro` (`super.c:848`) a fs_error makes the mount read-only.
- Checksum mismatch or table ending before index FFFFh: error message, default table, mount goes on (`nls.c:694`, `nls.c:697`). A sector read
  failure gives -EIO and the mount fails.

## check: allocation bitmap entry at mount
- First 0x81 entry with BitmapFlags 0; none before the 00h entry, or none at all: -EINVAL "failed to load alloc-bitmap"
  (`linux:fs/exfat/balloc.c:131 exfat_load_bitmap`).
- DataLength smaller than ceil(ClusterCount / 8): -EIO; larger: error message, mount goes on (`balloc.c:86 exfat_allocate_bitmap`).
- The bitmap is read as contiguous clusters from FirstCluster; every one of its own clusters must be marked allocated, else -EIO
  (`balloc.c:114`).
- If the root's first cluster is clear in the bitmap: warning, and the bit is set in the buffer (`super.c:637`); whether that buffer is
  flushed to disk on a read-only mount is `unobserved`.

## check: root inode (root readable)
- NLS table for `iocharset=` not found: -EINVAL (`linux:fs/exfat/super.c:663 exfat_fill_super`).
- `exfat_count_dir_entries` scans the root up to the first 00h entry to set nlink; every visited cluster must have its bitmap bit set
  (`dir.c:619 exfat_find_location`), and more clusters than the used-cluster count gives -EIO "FAT or bitmap is corrupted"
  (`dir.c:1181 exfat_count_dir_entries`). A read error fails the mount "failed to initialize root inode" (`super.c:353 exfat_read_root`).
- A root with no 00h entry is read to the end of its chain (same function). Root size = clusters of the chain * cluster size
  (`super.c:353`). (EXFAT-VAL-DIR-008)

## check: statfs
- `f_bsize` cluster size; `f_blocks` = ClusterCount; `f_bfree` = `f_bavail` = ClusterCount - set bits among the first ClusterCount bits
  of the bitmap (`linux:fs/exfat/super.c:55 exfat_statfs`, `balloc.c:291 exfat_count_used_clusters`); `f_namelen` = 255 * NLS_MAX_CHARSET_SIZE;
  `f_type` 2011BAB0h (`super.c:55`, magic.h). PercentInUse, VolumeLength and bits past ClusterCount are ignored. (EXFAT-STATE-004,
  EXFAT-VAL-BOOT-005)

## check: volume label (FS_IOC_GETFSLABEL)
- First 0x83 entry of the root before the first 00h entry (`linux:fs/exfat/dir.c:1223 exfat_get_volume_label_dentry`); a deleted 0x03
  entry is skipped. None: success with an empty label (`dir.c:1290 exfat_read_volume_label`).
- CharacterCount > 11: -EIO; 0: empty (`dir.c:1290`). The label is converted by the mount's `iocharset`/`utf8`
  (`linux:fs/exfat/file.c:557 exfat_ioctl_get_volume_label`, `nls.c:629 exfat_utf16_to_nls`). The mount itself never reads the label.

## check: stubs that are not decided on the boot path
- The set, name and directory stubs (EXFAT-SET-*, NAME-*, ATTR-*, the DIR-* other than EXFAT-VAL-DIR-008) are outside this trace: they are
  decided by readdir and lookup, not by mounting (`linux:fs/exfat/super.c:595 __exfat_fill_super` reads only 0x81, 0x82 and counts
  directory entries). See the reader-set trace.
