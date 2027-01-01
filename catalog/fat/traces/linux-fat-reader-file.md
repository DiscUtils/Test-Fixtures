# Trace: linux-fat-reader-file and fsck-fat-file

Sources: linux v7.3 `fs/fat/` (`L:` = `linux/v7.3/fs/fat/`), dosfstools v4.2 `src/` (`D:`). Pointers are `<file>:<line> <symbol>`.
Not read, so `unobserved` where a claim depends on it: VFS and mm code outside `fs/fat/` (`generic_file_read_iter`, `mpage_read_folio`, `setattr_prepare`/`inode_newsize_ok`), `fat_subdirs`, `fsck.fat` exit codes beyond rules.md section 3.

## check: reader entry (how a file inode is built and read)

- Lookup: `vfat_lookup` -> `fat_build_inode` (L:namei_vfat.c:718; L:inode.c:594) -> `fat_fill_inode` (L:inode.c:513). `msdos` lookup does the same (L:namei_msdos.c:219). A non-zero return becomes the lookup error (L:namei_vfat.c:720-722 `IS_ERR(inode)`). `readdir` builds no inode, so listing does not run the checks below (L:dir.c:707-717 `fat_iget` or `iunique`; type from `de->attr & ATTR_DIR`).
- Non-directory branch (an entry whose `attr` lacks `ATTR_DIR`, or whose name is free): `i_start = fat_get_start(de)`, `i_size = le32(de->size)`, `mmu_private = i_size` (L:inode.c:543-556). No range, size or chain check at inode build time for files. `i_blocks` is the size rounded up to the cluster size, / 512 (L:inode.c:563-564).
- Read path: `fat_read_folio`/`fat_readahead` -> `mpage_*` with `fat_get_block` (L:inode.c:203-211) -> `__fat_get_block` (L:inode.c:119) -> `fat_bmap(create=0)` (L:cache.c:353) -> `is_exceed_eof` (L:cache.c:328) -> `fat_get_mapped_cluster` (L:cache.c:305) -> `fat_bmap_cluster` (L:cache.c:286) -> `fat_get_cluster` (L:cache.c:220). Read operation is `generic_file_read_iter` (L:file.c:207).
- On a read-only mount (`mount -o ro`) `fat_fs_error` prints and does nothing else: `errors=remount-ro` (default) sets `SB_RDONLY` only if not already read-only; `errors=continue` prints; `errors=panic` panics (L:misc.c:21-41 `__fat_fs_error`; option table L:inode.c:1097-1100). The failing read returns `-EIO` either way.

## check: file of size 0

- First cluster 0, size 0: `i_start = 0`, `i_size = 0`. `is_exceed_eof` returns 1 for any sector (`sector >= last_block = 0`, L:cache.c:335-336), so `fat_bmap` returns `phys = 0` with no error; a read returns 0 bytes (EOF by `i_size`; VFS part `unobserved`).
- First cluster non-zero, size 0: nothing in `fat_fill_inode` looks at the cluster (L:inode.c:548-555). The cluster and chain are never read (`last_block = 0`); read returns 0 bytes, no error, no message, even when the cluster is free, bad, 1 or out of range. Visible only through `i_blocks` = 0 (computed from size, L:inode.c:563).

## check: non-zero size with first cluster 0

- `i_start = 0`, `i_size = size`. `fat_bmap_cluster` returns 0 when `i_start == 0` (L:cache.c:291-292), so `fat_get_mapped_cluster` leaves `*bmap = 0` and returns 0, and `__fat_get_block` with `create=0` returns 0 without mapping (L:inode.c:132-138). The block stays unmapped: the read returns `size` bytes of zeros (hole handling in `mpage_read_folio` is VFS code: `unobserved`). No error, no `fat_fs_error`.
- `fat_get_cluster` itself has `BUG_ON(i_start == 0)` (L:cache.c:229) and is never reached with 0 here (guard at L:cache.c:291).

## check: first cluster 1, out of range, free, bad, end-of-chain

- `fat_get_cluster` first check: `fat_valid_entry(dclus)` = `2 <= entry < max_cluster` (L:fat.h:386-389); else `fat_fs_error_ratelimit("invalid start cluster")` and `-EIO` (L:cache.c:233-238). `max_cluster = min(clusters from sectors, clusters the FAT can hold) + 2` (L:inode.c:1779-1800). This check runs for every read of a file with size > 0 and `i_start != 0`, including cluster 0 of the file (the `cluster == 0` early return comes after it, L:cache.c:239).
- Start 1, start >= `max_cluster`: read of the first block returns `-EIO`; lookup, stat and `i_size` are unaffected (file inode builds). Applies to FAT12/16/32.
- Start cluster free (FAT entry 0), or an entry value that is bad or EOF: its own FAT entry is not read when the file has only one cluster of data to fetch (`*fclus < cluster` is false for cluster index 0, L:cache.c:251), so the first cluster's data is read from the data area. The entry matters only when the read goes past the first cluster: entry free -> `-EIO` "invalid cluster chain" (L:cache.c:264-269); entry EOF or bad (any value >= 0xFF7/0xFFF7/0x0FFFFFF7 is mapped to EOF by `fat12_ent_get`/`fat16_ent_get`/`fat32_ent_get`, L:fatent.c:132-153) -> the chain ends (see "chain shorter than size").
- Start is itself a bad or EOF marker value (0xFF7..0xFFF on FAT12): it is `>= max_cluster` on any realistic image, so `-EIO`, as for out of range. `unobserved` for an image with enough clusters.
- Start = 0xFFFFFFFF-style values cannot occur: FAT12/16 take `start` only (16 bit); FAT32 `start | starthi << 16` (L:fat.h:291-298), as a signed `int`; a value with bit 31 set is negative and fails `fat_valid_entry` -> `-EIO`.

## check: starthi (FstClusHI) on FAT12/16

- Ignored (masked): `fat_get_start` ORs `starthi << 16` only when `is_fat32(sbi)` (L:fat.h:294-297). FAT type is decided by the cluster count (L:inode.c:1781-1782), so a FAT12/16 volume uses `start` alone. No warning. `fat_set_start` is write side (L:inode.c:933), not relevant to reading.
- fsck: `FSTART` adds `starthi << 16` only when `fs->fat_bits == 32` (D:check.c:54-56), and `MODIFY_START` writes `starthi` only on FAT32 (D:check.c:82-84). A non-zero `starthi` on FAT12/16 is never reported or cleared.

## check: size smaller than the chain (extra clusters)

- Linux: reads stop at `i_size` (`is_exceed_eof`, L:cache.c:335-336 `last_block = ceil(i_size / blocksize)`; byte-level EOF is VFS, `unobserved`). The extra clusters are never read, not an error, not reported.
- fsck.fat: in `check_file`, at the top of each loop step after the cluster-state test, `size <= clusters * cluster_size` (non-directories only) prints "File size is N bytes, cluster chain length is > M bytes. Truncating file to N bytes." and calls `truncate_file(fs, file, clusters)` (D:check.c:528-538), which sets the entry at the `clusters`-th cluster to EOF (`set_fat(walk, -1)`) and frees all later ones (`set_fat(walk, 0)`) (D:check.c:237-253), then breaks. Size 0 gives `clusters = 0`: `deleting = !clusters`, `MODIFY_START(file, 0)`, the whole chain is freed. So a file of size 0 with a non-zero first cluster is repaired to first cluster 0 and its chain freed (D:check.c:243-244, 247-248). The check is made after the free and bad test of that cluster (D:check.c:517-527), so a size-0 file whose first cluster is free or bad takes the "Contains a free/bad cluster. Assuming EOF." path: `MODIFY_START(file, 0)` (prev = 0, `file->offset != 0`; D:check.c:520-525), no truncation message.

## check: size larger than the chain (chain ends early)

- Linux: blocks inside the chain read normally. A block whose cluster index lies beyond the EOF entry: `fat_get_cluster` returns `FAT_ENT_EOF` (L:cache.c:270-272), `fat_bmap_cluster` sees `ret == FAT_ENT_EOF` -> `fat_fs_error("request beyond EOF")` and `-EIO` (L:cache.c:297-300). Data of earlier clusters is delivered; the read reports an error from the first missing block (short read or `EIO`: VFS, `unobserved`). The size is not clamped, the mount continues.
- A free entry inside the chain: `-EIO` "invalid cluster chain" (L:cache.c:264-269). A bad entry is treated as EOF (L:fatent.c:132-153), so the same as the chain ending there ("request beyond EOF"), not a separate message.
- A next-pointer value `1`, or `>= max_cluster` but below the bad range (for FAT12: 0xFF0-0xFF6, FAT16 0xFFF0-0xFFF6, or any value over the cluster count): the loop takes it as the next cluster. If more steps are needed, `fat_ent_read` fails `fat_valid_entry` -> `-EIO` "invalid access to FAT" (L:fatent.c:361-365). If it is the target cluster itself, no check follows the loop (L:cache.c:274-283): the value is returned and mapped with `fat_clus_to_blknr` (L:fat.h:254, `(clus - 2) * sec_per_clus + data_start`), so the block read is at that computed sector (for value 1 that is the sector below the data area). `unobserved` what the device returns for a sector beyond the volume.
- fsck.fat: after the loop, `size > clusters * cluster_size` (non-directory) prints "File size is N bytes, cluster chain length is M bytes. Truncating file to M bytes." and `MODIFY(file, size, clusters * cluster_size)` (D:check.c:632-642). A size > 0 with first cluster 0 gives `clusters = 0` (loop does not run, `curr = -1`, D:check.c:512-513), so size is set to 0. A free or bad cluster inside the chain: "Contains a free/bad cluster (n). Assuming EOF." then `set_fat(prev, -1)` (or `MODIFY_START(file, 0)` when it is the first), loop ends, size trimmed as above (D:check.c:517-527). Chain value that is neither bad nor EOF but beyond `data_clusters + 1`: `get_fat` calls `die("Internal error: cluster out of range")` (D:fat.c:52-55); `test_file` stops before it (loop bound `walk < data_clusters + 2`, D:check.c:795), so the abort comes in `check_file`. `unobserved` whether Phase 2 shows exit code and message; verdict mapping rules.md section 3 puts `die` into "aborted".

## check: size an exact multiple of the cluster size

- Linux: `last_block` is exact (`ceil(i_size / blocksize)`), no slack block is mapped; `i_blocks = size / 512` (L:inode.c:563-564). Reads up to `size` only touch the chain's clusters; a chain of exactly `size / cluster_size` clusters is read in full with no error. A chain one cluster longer: the extra one is never touched.
- fsck.fat: with chain length exactly `size / cluster_size`, the loop ends at the EOF entry and neither the `<=` test (D:check.c:528) nor the final `>` test (D:check.c:632) fires: clean. With one more cluster in the chain, the `<=` test fires on that cluster (clusters * cs == size).

## check: largest size (0xFFFFFFFF), s_maxbytes, MAX_LFS_FILESIZE

- Linux: `sb->s_maxbytes = 0xffffffff` (L:inode.c:1697); nothing else in `fs/fat/` sets it, and `MAX_LFS_FILESIZE` is not used in `fs/fat/` (search of `fs/fat/*.c`). `fat_fill_inode` stores `le32(de->size)` unclamped in `i_size` (L:inode.c:551): 4294967295 (4 GiB - 1) is valid and is the largest on-disk value. No refusal at lookup.
- `s_maxbytes` also bounds the chain walk: `limit = s_maxbytes >> cluster_bits` and `fclus > limit` -> `-EIO` "detected the cluster chain loop" (L:cache.c:224, 253-259). A size 0xFFFFFFFF file on a short chain reads the chain, then `-EIO` at the first block beyond it.
- Growing: `fat_setattr` with `ATTR_SIZE` above `i_size` goes to `fat_cont_expand` (L:file.c:546-554); the cap against `s_maxbytes` is in `setattr_prepare` -> `inode_newsize_ok`, VFS code: `unobserved`. Not a read-side check.
- fsck.fat: size is `le32` of the entry and compared as `uint32_t`; there is no 4 GiB limit message. A chain that reaches 4 GiB (`clusters * cluster_size >= UINT32_MAX`) calls `die("Internal error: File size is larger than 2^32-1")` (D:check.c:627-628; same at 549-550, 610-611). A size above the chain length is cut to the chain (see above); the `(unsigned)` cast in the message and the `htole32(clusters * cluster_size)` (D:check.c:638-641) are 32-bit. Cluster size times chain length below UINT32_MAX is the only case reached in a normal run.

## check: directory entry with the directory attribute and a non-zero size

- Linux: the size field is ignored. For `ATTR_DIR` and a name that is not free, `fat_calc_dir_size` sets `i_size = (clusters in chain) << cluster_bits` by walking the whole chain (`fat_get_cluster(FAT_ENT_EOF)`; L:inode.c:477-492, 525-536). `de->size` is never read for directories. `i_start == 0` gives size 0 but then `fat_validate_dir` fails (below).
- Start cluster 0, or equal to the FAT32 root cluster: `fat_validate_dir` -> `fat_fs_error("corrupted directory (invalid i_start)")` and `-EIO` from lookup (L:inode.c:503-508, called at L:inode.c:540). Also `i_nlink < 2` -> `-EIO` "invalid entries" (L:inode.c:498-501; `fat_subdirs` not read: `unobserved`).
- Chain errors for directories: `fat_calc_dir_size` returns the `fat_get_cluster` error (invalid start cluster, free entry, loop) -> lookup `-EIO` (L:inode.c:533-535). A chain that ends in a bad entry is ended there (bad = EOF).
- fsck.fat: `check_file`, directory branch: non-zero size prints "Directory has non-zero size. Fixing it." and `MODIFY(file, size, 0)` (D:check.c:459-464). Start 0: "Start does point to root directory. Deleting dir." the entry is marked deleted (D:check.c:465-470). Start equal to the parent's or grandparent's start: "Deleting entry" (D:check.c:471-491). The directory size is not compared with the chain (the `ATTR_DIR` test excludes it at D:check.c:528 and 632).

## check: reading past the size inside the last cluster (slack)

- Linux does not return the slack: `last_block = ceil(i_size / blocksize)` (L:cache.c:335); the last block is mapped whole, but the byte count is limited by `i_size` (VFS `generic_file_read_iter`, `unobserved`). Bytes after `i_size` in the last block or cluster are not returned. `mmu_private` (set to `i_size` at L:inode.c:555) is used only on the write path (`create`, L:cache.c:340-347, L:inode.c:140-163); a read-only mount never uses it.
- fsck.fat does not look at the slack content.

## check: chain not contiguous

- Linux: `fat_get_cluster` follows each entry one by one (L:cache.c:251-278); contiguity only feeds the cache. `cache_contiguous` counts a run (L:cache.c:206-210); `fat_get_mapped_cluster` maps one cluster at a time and clamps `mapped_blocks` to the rest of that cluster (`sec_per_clus - offset`) and to `last_block - sector` (L:cache.c:318-322), so a fragmented file reads correctly; a chain going backwards or interleaved works the same.
- fsck.fat: order in the data area does not matter; only the ownership (`set_owner`) and the lengths (D:fat.c:383-392, D:check.c:626).

## check: cluster cache and chain length limit

- Per-inode `fat_cache` of runs, at most `FAT_MAX_CACHE = 8` entries (L:cache.c:16, 143-166); replaced from the LRU tail when full (L:cache.c:163-166). Lookup picks the cached run nearest at or before the requested cluster (L:cache.c:75-110). It stores `fcluster`, `dcluster`, `nr_contig` (run length); entries are added when a walk ends at the target or at an EOF (L:cache.c:270-272, 279-280). Cache invalidation happens only on truncate/chain changes (L:cache.c:181-204, L:misc.c:169), not in a read-only mount.
- Chain-length limit: `fclus > s_maxbytes >> cluster_bits` -> `-EIO` "detected the cluster chain loop" (L:cache.c:224, 253-259); with `s_maxbytes = 0xffffffff` this is about 4 GiB / cluster size clusters, so a loop is found after that many steps. `unobserved`: that nothing slower stops a loop shorter than the limit.
- fsck.fat: a loop within one file is found by `test_file` (owner already `file`): "Circular cluster chain. Truncating to N clusters." and `set_fat(prev, -1)` (D:check.c:803-815); a cluster owned by another file is a cross-link, handled in `check_file` (D:check.c:539-625: shared clusters, default non-interactive action "Truncating second to N bytes", `get_choice` default 2, D:check.c:580-583).

## fsck: file with start cluster 1, beyond limit, free, bad (fsck.fat -a)

- Start 1: "Bad start cluster 1. Truncating file." `MODIFY_START(file, 0)`; for the FAT32 root (`offset == 0`) `die` (D:check.c:493-499). Start `>= data_clusters + 2`: "Start cluster beyond limit (%lu > %lu). Truncating file." `MODIFY_START(file, 0)`, root dir `die` (D:check.c:500-510). Then size is cut to 0 by the final test (D:check.c:632-642) for a non-directory with size > 0. A directory with start set to 0 after this is not deleted in the same pass (the `FSTART == 0` directory test comes earlier, D:check.c:465): unobserved what a second pass does.
- Start free or bad: `Contains a free/bad cluster (n). Assuming EOF.` `MODIFY_START(file, 0)`; FAT32 root: `die` (D:check.c:517-526). `test_file` runs first on the whole chain: it stops at a bad cluster (D:check.c:817-818) and with `-a` (no read test unless `-t`) does not rewrite anything (D:check.c:832-835).
- Start = EOF value (0xFF8..0xFFF / 0xFFF8..): FAT12 `FSTART >= data_clusters + 2` in all practical cases -> "beyond limit" path. `unobserved` if the volume has 4085+ clusters (not FAT12).
- Zero-length file with a non-zero first cluster: see "size smaller than the chain" (chain freed, start 0). Non-zero size with first cluster 0: size set to 0 (D:check.c:632-642).
- `starthi` on FAT12/16: see its section.
- FAT limits used by `check_file`: bad range `FAT_MIN_BAD..FAT_MAX_BAD` (0xFF7|extd, with `atari_format` 0xFF0-0xFF7), EOF `>= 0xFF8|extd` (D:fsck.fat.h:184-195); the reader maps everything `>= 0xFF7` to EOF (L:fatent.c:133). So a FAT12 next value 0xFF0-0xFF6 is a reserved value: fsck treats it as a cluster number (and dies in `get_fat` when above `data_clusters + 1`); the reader returns it as a cluster number and fails on the next step with `-EIO` (or reads the computed sector when it is the target).
- Ownership: `set_owner`/`get_owner` keep one `DOS_FILE *` per cluster (D:fat.c:383-400); `test_file` takes ownership then reverts it (D:check.c:836-846); `check_file` sets it for good (D:check.c:626).

## fsck: size against chain (summary of the three exits)

- size < chain: truncate chain (D:check.c:528-538). size > chain: set size to the chain's bytes (D:check.c:632-642). size == chain (also size 0 with start 0): no output. Directory size field: forced to 0 (D:check.c:459-464). Everything is queued writes; exit codes per rules.md section 3 (`-a`, a repair gives the "fixed" verdict; a `die` gives "aborted").
