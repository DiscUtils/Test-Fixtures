# Trace: fsck.exfat 1.4.5, `fsck.exfat -y -s <image>`, start to the root directory checked

Pointers are `exfatprogs:<file>:<line> <symbol>` at 1.4.5. Static reading; nothing was run. Outcomes of directory sets are in the
fsck-set trace.

## check: exit codes of this run
- Values: 0 clean, 1 corrected, 4 errors left, 8 operation error, 10h usage (`exfatprogs:fsck/fsck.c:39`).
- Computed at `fsck/fsck.c:2281 main`: a return other than 0 and -EINVAL gives 8; -EINVAL, or `error_count != fixed_count`, gives 4;
  otherwise `dirty` gives 1; otherwise 0.
- **`-s` sets `dirty` unconditionally** after the directory check, with or without orphans (`fsck/fsck.c:2253 main`). So a sound
  volume run with `-y -s` exits **1**, not 0, whenever the run reaches that line. This disagrees with the verdict table in
  `rules.md` section 3 ("clean: exit 0"); Phase 2 should confirm it.
- A run that stops earlier (boot region or root check) never reaches `-s` and exits 4 or 8.

## check: start-up and opening
- `-y -s` sets REPAIR_YES and RESCUE_CLUS; the image is opened `O_RDWR|O_EXCL` (`fsck/fsck.c:2070 main`,
  `lib/libexfat.c:480 exfat_get_blk_dev_info`). Open failure or size <= 0: exit 8 (`fsck/fsck.c:2182`).
- No MBR option is given, so BootCode and partition entries are not looked at (`fsck/fsck.c:2070 main`). (EXFAT-VAL-BOOT-010)

## check: FileSystemName
- Main sector 0 unreadable: exit 8. `fs_name` != "EXFAT   ": -ENOTSUP, exit 8, and the backup is **not** tried (`-b` is not given)
  (`fsck/fsck.c:551 exfat_boot_region_check`). (EXFAT-CHK-BOOT-021)

## check: BytesPerSectorShift and SectorsPerClusterShift
- Shift outside 9..12: "invalid sector size", -EINVAL, goes to the restore question with no known sector size
  (`fsck/fsck.c:551 exfat_boot_region_check`). (EXFAT-GRD-BOOT-022)
- SectorsPerClusterShift > 25 - BytesPerSectorShift: -EINVAL before the checksum (`fsck/fsck.c:398 read_boot_region`). Cluster 32 MB is
  accepted. (EXFAT-GRD-BOOT-022, EXFAT-VAL-BOOT-001, EXFAT-VAL-BOOT-002)

## check: boot checksum
- Sectors 0..10 summed with bytes 106, 107, 112 of sector 0 skipped; every word of sector 11 must match, else -EINVAL
  (`fsck/fsck.c:330 boot_region_checksum`, `lib/libexfat.c:268 boot_calc_checksum`). A read failure is -EIO, exit 8. It is tested
  before the geometry checks below (`fsck/fsck.c:398 read_boot_region`). (EXFAT-DMG-BOOT-028, EXFAT-DMG-BOOT-029, EXFAT-VAL-BOOT-016)

## check: FileSystemRevision
- Major != 1 or minor != 0: "unsupported exfat version", -EINVAL (`fsck/fsck.c:458 read_boot_region`). 1.01 is refused.
  (EXFAT-CHK-BOOT-026, EXFAT-VAL-BOOT-013)

## check: NumberOfFats and ActiveFat
- NumberOfFats != 1: "unsupported FAT count", -EINVAL (`fsck/fsck.c:465 read_boot_region`). So 2 (TexFAT), 0 and 3 end in exit 4.
  (EXFAT-INV-BOOT-011, EXFAT-VAL-BOOT-014)
- ActiveFat is not tested anywhere; with NumberOfFats 1 it is ignored (`fsck/fsck.c:398 read_boot_region`). (EXFAT-GRD-BOOT-027,
  EXFAT-VAL-BOOT-015)

## check: VolumeLength, ClusterHeapOffset, ClusterCount
- VolumeLength > file or device size in sectors: -EINVAL (`fsck/fsck.c:472 read_boot_region`). Smaller is fine. (a removed invariant (VolumeLength is at most the number ...))
- ClusterHeapOffset >= VolumeLength: -EINVAL (`fsck/fsck.c:398 read_boot_region`).
- ClusterCount > FFFFFFF5h, or > (VolumeLength - ClusterHeapOffset) >> SectorsPerClusterShift: -EINVAL (`fsck/fsck.c:497
  read_boot_region`). Fewer clusters than fit, and more than 2^24-2, are accepted. (EXFAT-GRD-BOOT-023, EXFAT-VAL-BOOT-005,
  EXFAT-VAL-CHAIN-005)
- 64-bit VolumeLength and offsets are used (`fsck/fsck.c:398`, `lib/libexfat.c:1968 exfat_c2o`). (EXFAT-VAL-BOOT-004)

## check: fields never checked
- JumpBoot, MustBeZero, BootSignature AA55h, PartitionOffset, FatOffset, FatLength, ClusterHeapOffset against the FAT end,
  VolumeSerialNumber, DriveSelect, PercentInUse, ExtendedBootSignature, OEM parameters: `read_boot_region` has no test of them
  (`fsck/fsck.c:398`). They matter only through the checksum, so with a recomputed checksum they pass. A wrong FatOffset or
  FatLength shows only later, when the FAT is followed (`lib/libexfat.c:1890 exfat_get_next_clus`). (EXFAT-INV-BOOT-012, EXFAT-VAL-BOOT-003, EXFAT-VAL-BOOT-006,
  EXFAT-GRD-BOOT-024, EXFAT-VAL-BOOT-007, EXFAT-VAL-BOOT-009, EXFAT-CHK-BOOT-021, EXFAT-CHK-BOOT-021, EXFAT-GRD-BOOT-024, EXFAT-GRD-BOOT-024, EXFAT-VAL-BOOT-031, EXFAT-STATE-004, EXFAT-VAL-BOOT-020)

## check: backup boot region and restore
- The backup (sectors 12..23) is read only if the main region failed with -EINVAL; a sound volume with a different, stale or
  zeroed backup is not examined (`fsck/fsck.c:551 exfat_boot_region_check`). (EXFAT-VAL-BOOT-017)
- Failure prompts "boot region is corrupted. try to restore the region from backup" (ER_BS_BOOT_REGION, no preen flag: `-y`
  answers yes, `-p` no) (`fsck/repair.c:40 problems`, `fsck/repair.c:75 ask_repair`).
- The backup is read with the main sector size if valid, then with 512, 4096, 1024, 2048, and must pass the same
  `read_boot_region` checks (name, shifts, checksum, version, FAT count, lengths) (`fsck/fsck.c:551`). None passes: "backup boot
  region is also corrupted", exit 4 (8 if the last attempt was a read error). A fault copied into both regions (rev 1.01,
  two FATs) therefore ends in exit 4.
- Restore copies sectors 12..23 over 0..11, setting PercentInUse of sector 0 to FFh (`fsck/fsck.c:514 restore_boot_region`);
  write or sync failure: exit 8. The run goes on and sets `dirty`: exit 1 if nothing else is wrong. (EXFAT-DMG-BOOT-028, EXFAT-DMG-BOOT-029,
  EXFAT-CHK-BOOT-021 and others with a sound backup)
- The later VolumeDirty write puts back the boot sector held in memory, which is the backup's sector 0 read **before** the
  restore (`fsck/fsck.c:375 exfat_mark_volume_dirty`, `fsck/fsck.c:398`), so the final PercentInUse is the backup's value, not FFh.
  (EXFAT-VAL-BOOT-020)

## check: VolumeFlags
- Before the root check, VolumeDirty is set and 512 bytes of the boot sector are written and synced; failure: exit 8
  (`fsck/fsck.c:2226 main`, `fsck/fsck.c:375 exfat_mark_volume_dirty`).
- After a completed run VolumeDirty is cleared, whatever it was before (`fsck/fsck.c:2275 main`); this is not counted as an error.
  A run that stops at the root check or directory check (`goto out`) leaves VolumeDirty set. (EXFAT-VAL-BOOT-019)
- MediaFailure, ActiveFat, ClearToZero and reserved bits are neither tested nor changed (`fsck/fsck.c:375`). (EXFAT-VAL-BOOT-019, EXFAT-STATE-003)

## check: FirstClusterOfRootDirectory and the root chain
- Followed through the FAT (`fsck/fsck.c:276 root_check_clus_chain`, `fsck/fsck.c:1688 exfat_root_dir_check`). Root size = clusters *
  cluster size. Any position and fragmentation are accepted. (EXFAT-VAL-BOOT-008, EXFAT-VAL-DIR-008)
- Start cluster outside 2..ClusterCount+1: "the start cluster of root is wrong", exit 4 (`fsck/fsck.c:323`). (EXFAT-GRD-BOOT-025)
- Cyclic chain: "cluster chain of root is cyclic", `-y` truncates: FAT entry of the last good cluster set to end of chain
  (`fsck/fsck.c:276`). Next entry invalid (0, out of range, bad FFFFFFF7h): "cluster chain of root is broken", truncated the same
  way; with a bad-cluster next the current cluster is dropped too. If the first cluster's next is bad, nothing is left: exit 4.
  A truncation sets `dirty` without an error count: exit 1.
- FAT read failure also goes to truncation (`fsck/fsck.c:276`). Entries FFFFFFF8h..FFFFFFFEh are not the EOF value FFFFFFFFh and so count
  as invalid (`lib/libexfat.c:1890 exfat_get_next_clus` returns the raw value): truncated, exit 1. Linux treats them as end of chain.

## check: volume label at root check
- `exfat_read_volume_label`: first 0x83 entry; CharacterCount 0 silent; > 11 or undecodable: an error message, **ignored** by
  the caller, no count, no repair, no exit effect (`lib/libexfat.c:1215 exfat_read_volume_label`, `fsck/fsck.c:1706`). Otherwise prints
  "label: ..." at info level.

## check: allocation bitmap
- First 0x81 entry in the root, BitmapFlags not tested (`fsck/fsck.c:1056 read_bitmap`). None: "failed to read bitmap", exit 4.
- DataLength != ceil(ClusterCount / 8): `-y` writes the needed size into the entry (ER_DE_BITMAP), dirty, exit 1.
- FirstCluster outside the heap: exit 4. The bitmap's clusters are taken as contiguous; read failure: exit 4 via
  `exfat_root_dir_check` (`fsck/fsck.c:1710`).

## check: up-case table
- `read_upcase_table` (`fsck/fsck.c:1257`): no 0x82 entry, FirstCluster outside the heap, size 0, odd or above the maximum, or checksum
  mismatch: under `-y` the default table is written (or an existing default copy reused) and a new entry made
  (`fsck/fsck.c:1180 exfat_repair_upcase_table`); counted as one error, one fixed, exit 1. Repair failure (no space, write error):
  exit 4 (`fsck/fsck.c:1716`).

## check: after the root check (directory check, orphans, write-back)
- `exfat_filesystem_check` reads the root and every directory (`fsck/fsck.c:1641`); errors there are the fsck-set trace's.
- `-s`: clusters set in the on-disk bitmap but owned by nothing are given to files `LOST+FOUND/FILE%07d.CHK`
  (`fsck/fsck.c:1761 rescue_orphan_clusters`); this sets `dirty` always (see exit codes).
- The bitmap is then written with owned clusters added, never cleared (`fsck/fsck.c:1596 write_bitmap`), so a used cluster whose bit
  was clear is set. An I/O error at any later point: exit 8 (`fsck/fsck.c:2046 fsck_ioerror_callback`).
- The closing message says "clean" even when the exit code is 1 (`fsck/fsck.c:1883 exfat_show_info`). PercentInUse is never
  recomputed. (EXFAT-STATE-004)

## check: statfs and label paths
- fsck.exfat has no statfs equivalent; the only free-space count is for the progress bar (`-P`, not given) (`fsck/fsck.c:2070 main`).
  The label path is the one above.

## check: stubs not decided on the boot path
- Set, name, attribute and directory stubs other than EXFAT-VAL-DIR-008 are decided in `read_children` (`fsck/fsck.c:1493`); see the fsck-set trace.
