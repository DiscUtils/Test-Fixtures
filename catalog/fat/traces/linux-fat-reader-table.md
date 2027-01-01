# Trace: linux-fat-reader-table and fsck-fat-table

Sources: `linux` v7.3 (paths `fs/fat/...`, `include/uapi/linux/msdos_fs.h` = `uapi`, `include/linux/msdos_fs.h` = `lmsdos`), `dosfstools` v4.2 (`src/...`).
Pointers: `<source>:<path>:<line> <symbol>`. `unobserved` = not settled from the code read.
Reader sections (`check:`) come first, then `fsck:` sections. `fsck.fat` means dosfstools v4.2; its `-a` is `rw=1, interactive=0, salvage_files=1` (dosfstools:src/fsck.fat.c:133-139 main), so every `get_choice(1, ...)` takes its default choice 1 unless the code says otherwise.

Constants (linux): `FAT_START_ENT 2`, `MAX_FAT12 0xFF4`, `MAX_FAT16 0xFFF4`, `MAX_FAT32 0x0FFFFFF6`, `BAD_FAT12 0xFF7`, `BAD_FAT16 0xFFF7`, `BAD_FAT32 0x0FFFFFF7`, `EOF_FAT12 0xFFF`, `EOF_FAT16 0xFFFF`, `EOF_FAT32 0x0FFFFFFF`, `FAT_ENT_FREE 0`, `FAT_ENT_BAD = BAD_FAT32`, `FAT_ENT_EOF = EOF_FAT32` (linux:include/uapi/linux/msdos_fs.h:62-81). `FAT_STATE_DIRTY 0x01` (uapi:88).

# Part 1: linux reader

## check: FAT type determination
- Entry: `fat_fill_super` (linux:fs/fat/inode.c:1568), after `fat_read_bpb` (inode.c:1644).
- FAT32 by fields: `if (!sbi->fat_length && bpb.fat32_length)` (inode.c:1705) sets `fat_bits = 32`, `fat_length = bpb.fat32_length`, `root_cluster` (inode.c:1710-1712). `sbi->fat_length` was set from the 16-bit `BPB_FATSz16` (inode.c:1692). The cluster count is not consulted for FAT32.
- Otherwise by count: `total_clusters = (total_sectors - data_start) / sec_per_clus` (inode.c:1779); `fat_bits = (total_clusters > MAX_FAT12) ? 16 : 12` (inode.c:1781-1782), with `MAX_FAT12 = 0xFF4 = 4084`. So FAT12 for up to 4084 clusters, FAT16 above. There is no FAT16 upper threshold: `total_clusters > max_fat(sb)` (`MAX_FAT16 0xFFF4`) refuses with "count of clusters too big" (inode.c:1793-1798, `fat.h:172-177 max_fat`), mount fails `-EINVAL` (`out_invalid`, inode.c:1883-1884).
- `total_sectors` = 16-bit `BPB_TotSec16` if non-zero, else `BPB_TotSec32` (inode.c:1767-1769). `total_sectors < data_start` refuses ("data area starts beyond volume", inode.c:1771-1777).
- FAT32 with fewer than 65525 clusters: no check in the reader (no warning); it stays FAT32 (inode.c:1705-1712). A FAT32 volume with 0 FAT16 field and 32-bit field zero is refused as "bogus number of FAT sectors" (inode.c:1489-1493).
- Root cluster for FAT32 is not validated in `fat_fill_super` beyond what `fat_read_root` does later: `unobserved` here (root read path not traced).
- Not read: `BPB_RootEntCnt` = 0 on FAT16 is accepted at this point: `dir_entries & (dir_per_block-1)` only (inode.c:1757-1762).

## check: FAT size against cluster count
- Computed: `fat_clusters = calc_fat_clusters(sb)` = entries that fit in `fat_length` sectors: non-FAT12 `(blocksize*8/fat_bits) * fat_length`; FAT12 `fat_length*blocksize*8/12` (inode.c:1385-1396, 1791).
- Too small FAT: `total_clusters = min(total_clusters, fat_clusters - FAT_START_ENT)` (inode.c:1792). No refusal and no message: the volume is mounted with fewer clusters than the data area has; `max_cluster = total_clusters + 2` (inode.c:1800). Clusters past the FAT are unreachable (`fat_valid_entry`: `2 <= entry < max_cluster`, fat.h:386-389).
- Note: the FAT type is decided before this clamp (inode.c:1782 then 1792), so a FAT too small for its type does not change `fat_bits`.
- FAT larger than needed: no check; extra FAT entries are never read (`fat_ent_next` stops at `fatent->entry < max_cluster`, fatent.c:431-439).
- If `fat_clusters < 2` the unsigned subtraction wraps: `unobserved` (not traced).
- `NumFATs * fat_length` only enters `dir_start` (inode.c:1755); there is no check that FAT copies fit before `data_start` beyond `total_sectors < data_start` (inode.c:1771).

## check: entry 0 (media byte and the rest)
- Reader checks the boot sector media byte only: `fat_valid_media(media)` = `0xf8 <= media || media == 0xf0` (lmsdos:8-10), refusal "invalid media value" at `fat_read_bpb` (inode.c:1466-1471) and `-EINVAL`.
- FAT entry 0 is not read at mount: the old check (low byte of entry 0 equals the media byte) was removed; comment at inode.c:1814-1824. So any entry 0 value mounts (reader action: none). Entry 0 is never read by `fat_ent_read` because `fat_valid_entry` demands `entry >= 2` (fat.h:386-389).

## check: entry 1 (end-of-chain value, clean and error bits)
- Reader never reads entry 1 (same `fat_valid_entry` guard, fat.h:386-389; no other reader of FAT entry 1 in `fs/fat/*.c`: not found by search of `fatent.c`, `cache.c`, `inode.c`, `misc.c`).
- The dirty state is the boot sector byte: `sbi->dirty = state & FAT_STATE_DIRTY` from `fat32.state` or `fat16.state` (inode.c:1785-1788). A dirty volume mounts; the state is set at read-write mount and cleared at unmount via `fat_set_state` (inode.c:705-745, 774, 858-860, 1880); the warning text at mount: `unobserved` (not read).
- FAT12 has no state byte read from entry 1 either.

## check: entry widths and FAT12 packing across a sector boundary
- Width by type: `fat_ent_access_init` (fatent.c:293-311): FAT32 shift 2 / `fat32_ops`, FAT16 shift 1, FAT12 shift -1; `else` -> `fat_fs_error "invalid FAT variant"` (fatent.c:308-310).
- FAT12 byte offset `bytes = entry + (entry >> 1)`, `offset = bytes & (blocksize-1)`, block `fat_start + (bytes >> blocksize_bits)` (fatent.c:23-31). Reads value: odd entry `(b0 >> 4) | (b1 << 4)`, even `(b1 << 8) | b0`, masked `& 0x0fff` (fatent.c:120-136).
- Straddling: when `offset + 1 >= blocksize` (the entry's low byte is the last byte of the sector) the reader reads the next block as `bhs[1]` and takes the high byte from its first byte (`fat12_ent_bread`, fatent.c:69-92; `fat12_ent_set_ptr` else branch, fatent.c:50-54). Failure to read either block: `-EIO` "FAT read failed" (fatent.c:94-99).
- FAT12 on a 512-byte sector: entry 341 spans sector 0 byte 511 and sector 1 byte 0 (`341 + 170 = 511`; computed from fatent.c:27, not stated in the code).
- FAT16: `fat16_ent_get` `le16_to_cpu` (fatent.c:138-145); FAT32: `le32_to_cpu & 0x0fffffff` (fatent.c:147-154).

## check: FAT32 28-bit mask and reserved top bits
- Read: `le32_to_cpu(*ent32_p) & 0x0fffffff` (fatent.c:149), so the top 4 bits are ignored on read; an entry `0xF0000000` reads as free (0); `0xFFFFFFFF` reads as 0x0FFFFFFF, then `>= BAD_FAT32` -> EOF (fatent.c:151-152).
- Write: `fat32_ent_put` keeps the existing top 4 bits (`new |= old & ~0x0fffffff`, fatent.c:190-197); `WARN_ON(new & 0xf0000000)`.

## check: cluster value classes as the reader returns them (`ent_get`)
All three `ent_get` functions return `next` after a normalisation; the caller sees these classes:
- Free: value `0` -> `FAT_ENT_FREE`. In `fat_get_cluster` a free next entry mid-chain: `fat_fs_error_ratelimit "invalid cluster chain"`, return `-EIO` (cache.c:264-269). `fat_fs_error` honours `errors=` (default `errors=remount-ro`; the mount option parse is not traced here: `unobserved`).
- Bad: FAT12 `>= 0xFF7`, FAT16 `>= 0xFFF7`, FAT32 `>= 0x0FFFFFF7` after masking -> returned as `FAT_ENT_EOF` (fatent.c:133-134, 142-143, 151-152). So 0xFF7, 0xFFF7 and 0x0FFFFFF7 are read as end of chain, not as "bad cluster"; the reader has no bad-cluster state in `ent_get`. This also makes every EOF value `0xFF8-0xFFF` (FAT12), `0xFFF8-0xFFFF` (FAT16), `0x0FFFFFF8-0x0FFFFFFF` (FAT32) equal to `FAT_ENT_EOF` (`fat_get_cluster` `nr == FAT_ENT_EOF` branch, cache.c:270-273).
- Reserved range `0xFF0-0xFF6` (FAT12), `0xFFF0-0xFFF6` (FAT16), `0x0FFFFFF0-0x0FFFFFF6` (FAT32): not special-cased by `ent_get`; returned raw. They are `>= max_cluster` unless the volume is that large, so the next `fat_ent_read` on them fails `fat_valid_entry` (see out of range). The cluster `*dclus = nr` is stored without validation in `fat_get_cluster` (cache.c:274-275); where the target is the last cluster looked up, the sector is computed by `fat_clus_to_blknr` (fat.h:254) with no range check: what `bmap` then does with it: `unobserved`.
- In range: `2 <= v < max_cluster` -> followed.
- Out of range (`v >= max_cluster`, `v < bad`, or `v == 1`): the next `fat_ent_read` of it refuses: `fat_valid_entry` false -> `fat_fs_error_ratelimit "invalid access to FAT (entry 0x%08x)"` and `-EIO` (fatent.c:361-365). The value `1` (or `0`) as a directory start: `fat_get_cluster` start check `!fat_valid_entry(i_start)` -> "invalid start cluster", `-EIO` (cache.c:233-238).

## check: chain that loops
- `fat_get_cluster` loop guard: `limit = sb->s_maxbytes >> cluster_bits` (cache.c:224; `s_maxbytes = 0xffffffff`, inode.c:1697); in the walk `if (*fclus > limit)` -> `fat_fs_error_ratelimit "detected the cluster chain loop"`, `-EIO` (cache.c:253-259). The loop is detected only after `limit` steps (4 GiB / cluster size steps), not by revisiting; a short loop reached while reading a file at a cluster index `<= limit` is followed until the requested index (the read then returns the revisited cluster's data). Value of `limit` for a given cluster size: `0xffffffff >> cluster_bits` (arithmetic).
- Directory size: `fat_calc_dir_size` walks to EOF with `fat_get_cluster(FAT_ENT_EOF)` (inode.c:477-492), so a looped directory reaches the `limit` error at lookup of the directory inode (`-EIO` returned from `fat_fill_inode`, inode.c:533): behaviour at the caller (entry skipped or error) is `unobserved`.

## check: two chains that share a cluster (cross-link)
- No check. `fat_get_cluster` follows each chain independently, with no owner table; both files read the shared clusters (cache.c:220-284). Writes through either file corrupt the other; not traced.

## check: chain that reaches a free cluster
- Read: `-EIO` with `fat_fs_error_ratelimit "invalid cluster chain"` (cache.c:264-269); the file read fails at that offset.
- On truncate or delete: `fat_free_clusters` hits free entry -> `fat_fs_error "deleting FAT entry beyond EOF"`, `-EIO` (fatent.c:577-582).
- A start cluster of 0 is "no data" (`fat_bmap_cluster`: `i_start == 0` returns 0, cache.c:291-292).

## check: chain longer or shorter than the size needs
- Read is governed by size: `is_exceed_eof` uses `i_size` (cache.c:328-351, called from `fat_bmap` cache.c:369-371); clusters past `i_size` are never looked up. A chain longer than the size needs: no check, extra clusters ignored on read (`i_blocks` computed from size, inode.c:563-564).
- Shorter chain: when a block beyond the chain is requested, `fat_get_cluster` returns EOF and `fat_bmap_cluster` raises `fat_fs_error "request beyond EOF"`, `-EIO` (cache.c:297-301). Blocks before the chain's end read normally.
- Directories take their size from the chain (`fat_calc_dir_size`, inode.c:482-490); no size field to disagree.
- Zero-size file with a non-zero start: size zero, start cluster ignored on read (`is_exceed_eof` returns 1 first): by the code above; the mount-time handling of the start field is `unobserved`.

## check: lost chains (allocated, no owner)
- No check; the reader has no owner table. Lost clusters stay allocated and are counted as used by `fat_count_free_clusters` (fatent.c:721-758, counts only entries reading `FAT_ENT_FREE`).

## check: FAT copies differing (which copy is read; BPB_ExtFlags)
- Reader reads FAT copy 0 only: `fat_start = BPB_RsvdSecCnt` (inode.c:1691), block `fat_start + ...` (fatent.c:30, 40). Copies 1+ are written, never read: `fat_mirror_bhs` copies the modified block to `fat_length * copy` for `copy = 1 .. fats-1` (fatent.c:380-413, called from `fat_ent_write` fatent.c:415-429 and `fat_free_clusters` fatent.c:614, 629).
- `BPB_ExtFlags` (`fat32.flags`, bit 7 mirroring, low 4 bits active FAT; uapi:141-142) is never read by `fs/fat`: the search of `fs/fat/*.c` for `fat32.flags` and `ext_flags` finds nothing. So a different active FAT in `BPB_ExtFlags` is ignored.
- Differing copies are not compared and not reported at mount.

## check: NumFATs 1 or more than 2
- `NumFATs == 0` -> refused "bogus number of FAT structure", `-EINVAL` (inode.c:1455-1459).
- Any non-zero value is accepted as `sbi->fats` (inode.c:1689): no limit at 2. `dir_start = fat_start + fats * fat_length` (inode.c:1755). Mirroring loops over `fats` copies (fatent.c:388), so 1 copy writes no mirror, 3 or more get a mirror each.
- `fat_bpb_is_zero` (inode.c:1398-1421) is for the static-BPB fallback (inode.c:1501+); not traced (the `fats` default of 2 at inode.c:1554 applies there only).

## check: FSInfo free count and next-free hint (`usefree`)
- Only FAT32: `fat_fill_super` reads the sector `fsinfo_sector = bpb.fat32_info_sector`, or 1 if that field is 0 (inode.c:1714-1719).
- Signatures: `IS_FSINFO` tests `signature1 == 0x41615252` and `signature2 == 0x61417272` (uapi:83-86); the trailing signature (0xAA550000) is not tested. Mismatch: `fat_msg KERN_WARNING "Invalid FSINFO signature"`, mount continues, `free_clusters` stays -1 (inode.c:1727-1732).
- Valid: `free_clusters = le32(fsinfo->free_clusters)`; `prev_free = le32(fsinfo->next_cluster)`; and `free_clus_valid = 1` only with `usefree` (inode.c:1733-1738).
- Clamp after the cluster count: `free_clusters > total_clusters` -> `-1` (inode.c:1801-1803). `prev_free %= max_cluster`; `< 2` -> 2 (inode.c:1804-1807). `0xFFFFFFFF` ("unknown") is not a special case: it is stored as the unsigned/int `-1`, which equals the "don't know" value (inode.c:1694, 1736); effect: counted anew.
- Use: `fat_count_free_clusters` skips the scan only when `free_clusters != -1 && free_clus_valid` (fatent.c:730-731), i.e. the FSInfo count is trusted only with `usefree`; otherwise `statfs` counts the FAT (inode.c:873-883; `f_bfree` from the count). `fat_alloc_clusters` takes `prev_free` as the allocation hint and fails early if `free_clusters < nr_cluster` (fatent.c:484): the rest of the allocator is `unobserved` (write path).
- Writing back: `fat_clusters_flush` (misc.c:68-99), at sync/unmount (inode.c:960), writes `free_clusters` and `next_cluster` only with a valid signature (misc.c:85-96).
- Mount option `usefree` is set at inode.c:1219-1220, parsed at inode.c:1135.

# Part 2: fsck.fat (dosfstools v4.2)

Pass order in `main`: `read_boot` (src/fsck.fat.c:234) -> `read_fat(&fs, 2)` and `scan_root` (240) -> `check_label` (242) -> `fix_bad` with `-t` (243-244) -> `reclaim_file` with `-a` (245-246, else `reclaim_free` 248) -> `check_dirty_bits` (249-250) -> `update_free` (251). `-a` sets `salvage_files = 1`, so lost chains become files, not freed (133-139). Repeat as a verify pass with `-V` (254-264).

## fsck: FAT type determination
- `read_boot` (src/boot.c:415): FAT32 when `!b.fat_length && b.fat32_length` (boot.c:483-484), same test as linux. Else `fat_bits = (data_clusters >= 4085) ? 16 : 12` (boot.c:515, `FAT12_THRESHOLD 4085` boot.c:49): same as linux's `> 4084`.
- `data_clusters >= 65525` on non-FAT32: `die("Too many clusters ... for FAT16 filesystem")` (boot.c:516-518, `FAT16_THRESHOLD 65525` boot.c:50). Linux has no such refusal (it allows up to 0xFFF4).
- FAT32 with `data_clusters < 65525`: only a warning on stderr, "Filesystem is FAT32 according to fat_length and fat32_length fields, but has only %lu clusters" (boot.c:500-506); continues.
- Atari variant (`-A`): different rules (boot.c:519-529); not traced further.
- `data_clusters = data_size / cluster_size` with `data_size = total_sectors*lss - data_start` (boot.c:472-479). `data_size < cluster_size` -> `die "Filesystem has no space for any data clusters"` (boot.c:476-477). Last-sector read check: `die "Failed to read sector"` (boot.c:448-452), so an image shorter than `total_sectors` aborts.
- `FAT size is zero` die (boot.c:454-457). Root: `!root_entries && !root_cluster` -> die "Root directory has zero size" (boot.c:559-560); FAT32 `root_cluster == 0` and `root_entries == 0` -> die "No root directory!" (boot.c:494-495).

## fsck: FAT size against the cluster count
- `total_fat_entries = fat_size * 8 / fat_bits` (boot.c:552-555); `data_clusters > total_fat_entries - 2` -> `die("Filesystem has %u clusters but only space for %u FAT entries.")` (boot.c:556-558): abort (verdict "aborted"), no repair. Linux instead clamps and mounts (inode.c:1792).
- FAT larger than needed: no check (only `eff_size = (data_clusters+2)*bits/8` bytes are read, fat.c:131-132, 142).
- `FAT has space for too many entries` die above UINT_MAX (boot.c:553-554).

## fsck: entry 0 (media byte and the rest)
- `read_fat` (src/fat.c:114): `first_ok = (entry0.value & FAT_EXTD) == FAT_EXTD` (fat.c:143-144), `FAT_EXTD = ((1 << eff_fat_bits) - 1) & ~0xf` = 0xFF0 / 0xFFF0 / 0x0FFFFFF0 (fsck.fat.h:195). So the low nibble including the media byte's low 4 bits is NOT checked; the check is that all of the bits above bit 3 are set. The media byte against the boot sector's `media` is compared only when repairing: `fix_first_cluster` writes `FAT_EXTD | b.media` (fat.c:90-103).
- Same for the second copy (`second_ok`, fat.c:145-150).
- Actions (mode 2 = `-a`/`-r`; `mode != 0 && fat_table == 0`):
  - Both copies not ok, `nfats > 1`: `die "Both FATs appear to be corrupt. Giving up. Run fsck.fat with non-zero -F option."` (fat.c:152-153).
  - First not ok and `nfats == 1`: `die "First FAT appears to be corrupt and second FAT does not exist. Giving up. Run fsck.fat with -F 1 option."` (fat.c:154-155).
  - Single FAT with ok entry 0 and no difference: no action.
- Read-only mode (0): first corrupt and second ok -> the second is used (fat.c:157-162).

## fsck: entry 1 (end-of-chain value, clean and error bits)
- Entry 1's end-of-chain value is not checked. Only the clean-shutdown bit: `check_dirty_bits` (src/check.c:1065-1117).
- FAT32: `get_fat(entry 1)`; dirty if boot byte `boot_flags & FAT_STATE_DIRTY` or `!(value & FAT32_FLAG_CLEAN_SHUTDOWN 0x8000000)` (check.c:1071-1074; `fsck.fat.h:48`). Prints "Dirty bit is set. Fs was not properly unmounted and some data may be corrupt." (check.c:1056-1057); default choice 1 "Remove dirty bit" (1059-1062): clears the boot state bit (1076-1079) and sets the clean bit in entry 1 of copy 0 and copy 1 (1080-1086; the writes use the in-memory entry; `reserved << 28` kept).
- FAT16: bit `FAT16_FLAG_CLEAN_SHUTDOWN 0x8000` (`fsck.fat.h:45`); `fat16_is_dirty` read only if `fat_bits == 16` (check.c:1096-1099); same boot-state test (1101); repair writes entry 1 low 16 bits in both copies (1107-1113).
- FAT12: no entry-1 bit; only the boot state bit (check.c:1096-1101, 1103-1106).
- Hard-error bit (`0x4000` / `0x4000000`): never read in these functions.
- Not run for `-A` (Atari): `if (!atari_format)` (fsck.fat.c:249).

## fsck: entry widths and FAT12 packing across a sector boundary
- `get_fat` (fat.c:48-78): the FAT is held entirely in memory, so a sector boundary is irrelevant: FAT12 `ptr = fat + cluster*3/2`, `cluster & 1 ? (ptr[0] >> 4) | (ptr[1] << 4) : ptr[0] | ptr[1] << 8`, `& 0xfff` (fat.c:59-62). The buffer is padded to an even number of entries (`alloc_size = (total*12 + 23)/24*3`, fat.c:137-139) so the last entry reads two bytes.
- `set_fat` FAT12 writes 2 bytes at `fat_start + cluster*3/2` (fat.c:289-306), with the neighbour's nibble kept (293-305); queued writes go to copy 0 and, if `nfats > 1`, to copy 1 at `+ fat_size` (fat.c:331-334).
- `die "Bad FAT entry size"` on other widths (fat.c:75-76, 328-329).
- `get_fat` of `cluster > data_clusters + 1`: `die "Internal error: cluster out of range in get_fat()"` (fat.c:52-55).

## fsck: FAT32 28-bit mask and reserved top bits
- `get_fat` FAT32: `value = e & 0xfffffff`, `reserved = e >> 28` (fat.c:66-73). `set_fat` writes `(new & 0xfffffff) | (reserved << 28)`: top bits kept as read (fat.c:321-325). The top bits are not checked and not repaired (no use of `reserved` beyond `check_dirty_bits` 1082).

## fsck: cluster values (free, in range, out of range, reserved, bad, end of chain)
- Macros (src/fsck.fat.h:185-192, `FAT_EXTD` as above): `FAT_IS_EOF(v) = v >= (0xff8 | FAT_EXTD)` => `>= 0xFF8` (FAT12 -> 0xFF8; FAT16 -> 0xFFF8; FAT32 -> 0x0FFFFFF8); `FAT_BAD = 0xFF7 | FAT_EXTD`; `FAT_MIN_BAD = FAT_MAX_BAD = 0xff7 | FAT_EXTD` (non-Atari; Atari `FAT_MIN_BAD` is 0xff0 | EXTD); `FAT_IS_BAD(v)` is `v == 0xFF7 / 0xFFF7 / 0x0FFFFFF7` on non-Atari.
- `FAT_EOF` as written by `set_fat(-1)` is `0xff8 | FAT_EXTD` = `0xFF8 / 0xFFF8 / 0x0FFFFFF8` (fsck.fat.h:185, fat.c:279-280). Other EOF values are read as EOF but left.
- Reserved values `0xFF0-0xFF6` / `0xFFF0-0xFFF6` / `0x0FFFFFF0-0x0FFFFFF6` (non-Atari): they are neither bad nor EOF. In `read_fat` any value `>= data_clusters + 2` and `< FAT_MIN_BAD` is out of range: truncated to EOF with "Cluster %ld out of range (%ld > %ld). Setting to EOF." (fat.c:241-251); so reserved values are repaired like any out of range value when they exceed `data_clusters + 1` (they do for volumes smaller than the value).
- Out of range, repair: in mode 2, `set_fat(i, -1)` (fat.c:239, 250); in mode 1 `die("Cluster %ld out of range ... please run fsck.fat")`. Value 1: "Cluster %ld out of range (1). Setting to EOF." (fat.c:233-240). The loop covers every cluster `2 .. data_clusters+1`, owned or not, so an orphan cluster is also repaired.
- Value 0 is free; `FAT_IS_BAD` clusters stay as they are in `read_fat`.
- A directory entry's start: `FSTART == 1` -> "Bad start cluster 1. Truncating file." (check.c:493-499, die for the FAT32 root, `!file->offset`); `FSTART >= data_clusters + 2` -> "Start cluster beyond limit" and `MODIFY_START(file, 0)` (check.c:500-510).
- Chain walk in `check_file`: a `0` or bad value reached (`!curEntry.value || bad_cluster`): "Contains a free|bad cluster (%lu). Assuming EOF.", `set_fat(prev, -1)` or start cleared, `break` (check.c:517-527); die for a FAT32 root whose first cluster is so.
- `next_cluster` returns -1 for `FAT_IS_EOF`; for `FAT_IS_BAD` it dies "Internal error: next_cluster on bad cluster" (fat.c:355-366); the walks above test `bad_cluster` first.

## fsck: chain that loops
- `test_file` (src/check.c:789-847), called for each directory entry before `check_file` (check.c:951): walks with `get_owner`; `owner == file` -> "Circular cluster chain. Truncating to %lu cluster(s)." and `set_fat(prev, -1)`, or `MODIFY_START(0)` when `prev == 0`, or die "Bad FAT32 root directory! (bad start cluster)" for the root (check.c:803-815). The walk bounds are `walk > 1 && walk < data_clusters + 2` (795-796). Ownership is reverted after (838-846).
- Orphan cycles: `reclaim_file` "Broke cycle at cluster %lu in free chain." (fat.c:551-569); with `-a` this runs; cycle chains without a head are broken, then salvaged to files (below).

## fsck: two chains that share a cluster (cross-link)
- In `check_file`: `get_owner(curr)` set by another file -> prints both paths, "share clusters." (check.c:539-542). Action: root-involved cases are fixed (554-563); otherwise `get_choice(2, "  Truncating second to %u bytes.", ...)`: non-interactive default is choice 2 = truncate the second (the file being checked): `set_fat(prev, -1)` or `MODIFY_START(file, 0)`, `break` (check.c:565-583, 618-624). Choice 1 (interactive only): truncate the first (owner) at the shared cluster and set its size (590-617).
- Size: the second file's size is then cut to the clusters it has: `size > clusters*cluster_size` -> "File size is %u bytes, cluster chain length is %u bytes. Truncating file to %u bytes." (check.c:632-642).
- A directory sharing: `restart = file->attr & ATTR_DIR` returns 1 for a restart only in choice 1 (553, 601-602).

## fsck: chain that reaches a free cluster
- `check_file`: "Contains a free cluster (%lu). Assuming EOF." (check.c:517-527) action as above: previous entry set to EOF; the file size is then cut by the length check (632-642) for files. `test_file` stops at a bad cluster only (817-818); a free entry is stopped by the walk because `next_cluster` of a free entry returns value 0: `walk > 1` ends the loop (795).

## fsck: chain longer or shorter than the size needs
- Longer (non-directory): `size <= clusters * cluster_size` while still on a cluster -> "File size is %u bytes, cluster chain length is > %u bytes. Truncating file to %u bytes." and `truncate_file(file, clusters)` (check.c:528-538; `truncate_file` check.c:237-253: keeps `clusters` clusters, sets the last to EOF with `set_fat(walk, -1)`, the remainder to 0 with `set_fat(walk, 0)`). Note: the file size field is unchanged; the chain is cut to it.
- Shorter: after the walk, `size > clusters*cluster_size` -> size is set to the chain length (check.c:632-642) message above. Zero-size file with a start cluster: the first loop pass has `size (0) <= 0*cluster_size` -> truncated with `clusters = 0`, i.e. `deleting`, start cleared (`MODIFY_START(0)`, check.c:243-244, 528-538).
- Directories: the size is not compared (`!(attr & ATTR_DIR)`, check.c:528, 632).

## fsck: lost chains (allocated, no owner)
- `-a` has `salvage_files = 1` (fsck.fat.c:138), so `reclaim_file` (fat.c:502-599) runs, not `reclaim_free`: orphan chains are first ended at links into owned, free or bad clusters (fat.c:522-541), cycles broken (546-571), then each chain head becomes a root entry `FSCK%04dREC` (alloc `alloc_rootdir_entry(fs, &de, "FSCK%04dREC", 1)`, fat.c:577-581) with `start` set; message printed at the end (fat.c:592-596). The verdict mapping in rules section 3 reads this as "fixed".
- Without `-a` options (e.g. `-r` interactive without `-S`): `reclaim_free` (fat.c:420-442) frees every unowned allocated non-bad cluster: `set_fat(i, 0)`, "Reclaimed %d unused cluster(s) (%llu bytes)." (438-441).
- `-n`: read-only; `rw = 0`; queued writes are not performed: `unobserved` for the exact messages (not traced).
- `update_free` counts a cluster as free if `!get_owner && !FAT_IS_BAD` (fat.c:611), i.e. it treats unowned non-bad entries as free after the reclaim step.

## fsck: FAT copies differing (which copy each reads; BPB_ExtFlags and mirroring)
- `fat_table` is the `-F` option (`fsck.fat.c:161-168`, `long fat_table = 0` at 51), `0` = auto. `read_fat` reads copy 0 (`fat_start`) and, if `nfats > 1`, copy 1 (`fat_start + fat_size`) (fat.c:142-150). `fat_table > nfats` -> die "Requested FAT table %ld does not exist." (123-124); `> 2` die (125-126).
- `fat_table == 0` and `memcmp(first, second, eff_size) != 0`: with mode != 2 -> `die "FATs differ, please run fsck.fat"` (fat.c:163-165). Mode 2:
  - first ok, second not: "FATs differ - using first FAT." and copy 0 overwrites copy 1 (fat.c:166-168);
  - first not ok, second ok: "FATs differ - using second FAT." and copy 1 overwrites copy 0 (169-172);
  - both ok or both not ok: "FATs differ but appear to be intact." / "...both appear to be corrupt.", then `get_choice(1, "  Using first FAT.", ...)`: default 1 copies the first over the second, first after `fix_first_cluster` if it is not ok (174-186; entry 0 is fixed only for the first `(fat_bits+7)/8` bytes, 184).
- Only `eff_size` bytes (`(data_clusters+2)*fat_bits/8`) are compared: differences beyond the used entries or in the unused tail of the FAT are not seen (fat.c:132, 163).
- `-F 1` / `-F 2`: forces the copy, `fix_first_cluster` if its entry 0 is not ok, then the other is overwritten if it differs (fat.c:197-217).
- `BPB_ExtFlags` and mirroring: `unobserved` as ignored: the fields are not read in `src/boot.c` (the search for `flags` in boot.c and fat.c found only the FAT-state use in check.c:1074); `set_fat` always writes both copies (fat.c:331-334).

## fsck: NumFATs 1 or more than 2
- `b.fats != 2 && b.fats != 1` -> `die("Currently, only 1 or 2 FATs are supported, not %d.")` (boot.c:440-441): NumFATs 0 or 3+ aborts. With 1 FAT: no second copy; `second == NULL`, corrupt first FAT dies (fat.c:154-155).

## fsck: FSInfo free count and next-free hint
- Only FAT32 (`read_fsinfo` from boot.c:511). Sector `info_sector * lss` (boot.c:383). No FSINFO sector (`info_sector` 0?): "No FSINFO sector" branch at boot.c:347-380: asks whether to create one (default 1 "Create one"); see that code: `unobserved` for the detail here.
- Bad signatures (`magic 0x41615252`, `signature 0x61417272`, `boot_sign 0xaa550000`): prints offsets, default 1 "Correct": `init_fsinfo_except_reserved` (`free_clusters = -1`, `next_cluster = 2`, boot.c:338-344) and written (boot.c:386-409). The third signature is checked, unlike linux.
- Free count: `free_clusters = le32(i.free_clusters)` if the sector is kept (boot.c:411-412). `update_free` (fat.c:601-649): `free` counted as above; if `fs->free_clusters != 0xFFFFFFFF` and differs -> "Free cluster summary wrong (%ld vs. really %ld)", default 1 "Correct" (620-629); equals 0xFFFFFFFF -> "Free cluster summary uninitialized (should be %ld)" and "Set it" if `rw` (630-639); writes only `free_clusters` (641-646). The `next_cluster` hint is never checked or written by `update_free`.
- Called once with the check run and (with `-V`) not again (fsck.fat.c:251).
