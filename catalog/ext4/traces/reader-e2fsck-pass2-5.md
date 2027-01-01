# Reader trace: e2fsck passes 2-5 (directories, names, links, bitmaps) — e2fsprogs v1.47.4

Reader: e2fsck (checker). Source tree `e2fsprogs/v1.47.4`. Pointer prefix: every path is `e2fsprogs:` unless it says otherwise; line numbers are v1.47.4.
Abbreviations: `p1..p5` = `e2fsck/pass1.c..pass5.c`, `rh` = `e2fsck/rehash.c`, `pr` = `e2fsck/problem.c`, `unix` = `e2fsck/unix.c`, `sup` = `e2fsck/super.c`;
`csum` = `lib/ext2fs/csum.c`, `rwb` = `lib/ext2fs/rw_bitmaps.c`, `dh` = `lib/ext2fs/dirhash.c`, `nls` = `lib/ext2fs/nls_utf8.c`, `dirblk` = `lib/ext2fs/dirblock.c`.
Marks: `T` traced (followed in the code), `D` documented, `U` unobserved (code does not settle it; reason given).
Everything below is `T` unless marked. Run order is fixed: pass1, pass1e, pass2, pass3 (with 3A), pass4, pass5 (`e2fsck/e2fsck.c:240`); a restart (`E2F_FLAG_RESTART`) reruns from pass 1.

## 0. Mechanics common to every problem code

`fix_problem(ctx, code, pctx)` (`pr:2514-2680`) returns the answer. Outcome vocabulary used below (conventions section 3, checker actions):

| Run mode | What `fix_problem` does | Maps to |
|---|---|---|
| `-y` | answers 1 for every prompt (`unix` ask: `util.c:291`) | the repair runs: `fix-no-loss` or `fix-discards-data` per code |
| `-n` (sets `E2F_OPT_NO` and, `unix:1024-1025`, `E2F_OPT_READONLY`) | `def_yn=0` (`pr:2560-2563`); answer 0; if the code lacks `PR_NO_OK`, `ext2fs_unmark_valid` (`pr:2648-2649`) so the exit status carries FSCK_UNCORRECTED and `s_state` loses VALID (`unix:2081-2088`) | `report-only` (nothing written) |
| `-p` | answers `def_yn` (1) only for codes with `PR_PREEN_OK`; for a code without it `preenhalt` runs (`pr:2620-2621`): message, `s_state |= ERROR_FS`, close, `exit(FSCK_UNCORRECTED)` (`util.c:352-368`) | PREEN_OK: repair as `-y`; otherwise `abort` (nothing further fixed) |
| none of these | asks, default yes | as `-y` if yes |

- `PROMPT_NONE` codes return `def_yn` (1; 0 under `-n`) without the `NO_OK`/unmark_valid step and without the preenhalt test (`pr:2620`, `2626-2630`). They are notes, not questions.
- Latched codes (`PR_LATCH_BBITMAP`, `PR_LATCH_IBITMAP`, ... `pr:2374-2385`): the first member prints the header (`PROMPT_NONE`, so latch answer = 1, or 0 under `-n`); the members then answer from the latch (`pr:2639-2644`); `end_problem_latch` (`pr:2414-2429`) asks the real question once (`PR_5_BLOCK_BITMAP_END` / `PR_5_INODE_BITMAP_END`, `PROMPT_FIX`, PREEN_OK).
- "Data lost" is stated per code from what the fix writes. Every fix runs only after the whole pass has gone through; a restart discards in-memory state.
- Flag column used below: P = `PR_PREEN_OK`; N = `PR_NO_OK`; NM = `PR_PREEN_NOMSG` (silent under `-p`). Prompt classes from `pr:1470-2278`.

| Code | Prompt | Flags | Code | Prompt | Flags |
|---|---|---|---|---|---|
| PR_2_BAD_INODE_DOT | FIX | - | PR_2_HTREE_CLEAR | CLEAR_HTREE | - |
| PR_2_BAD_INO | CLEAR | - | PR_2_HTREE_BADBLK | CLEAR_HTREE | - |
| PR_2_UNUSED_INODE | CLEAR | P | PR_2_HTREE_BAD_ROOT / BAD_LIMIT / BAD_COUNT / HASH_ORDER | CLEAR_HTREE | P |
| PR_2_LINK_DOT / LINK_DIR / LINK_ROOT / BB_INODE | CLEAR | - | PR_2_HTREE_ROOT_CSUM_INVALID / NODE_CSUM_INVALID | CLEAR_HTREE | P |
| PR_2_BAD_NAME | FIX | - | PR_2_HTREE_NOTREF / DUPREF / MIN_HASH / MAX_HASH / BAD_DEPTH | NONE | - |
| PR_2_MISSING_DOT / MISSING_DOT_DOT / 1ST_NOT_DOT / 2ND_NOT_DOT_DOT | FIX | - | PR_2_UNEXPECTED_HTREE_BLOCK | CLEAR_HTREE | - |
| PR_2_DOT_NULL_TERM / DOT_DOT_NULL_TERM | FIX | - | PR_2_FEATURE_LARGE_DIRS | FIX | P |
| PR_2_DUP_DOT / DUP_DOT_DOT | FIX | - | PR_2_LEAF_NODE_MISSING_CSUM | FIX | P |
| PR_2_DIR_CORRUPTED | SALVAGE | - | PR_2_LEAF_NODE_ONLY_CSUM_INVALID | FIX | P |
| PR_2_DIRECTORY_HOLE | ALLOCATE | - | PR_2_FINAL_RECLEN | FIX | - |
| PR_2_SPLIT_DOT | SPLIT | N | PR_2_NULL_NAME | CLEAR | - |
| PR_2_SET_FILETYPE | NONE | P N (NO_NOMSG) | PR_2_BAD_FILETYPE | FIX | - |
| PR_2_CLEAR_FILETYPE | CLEAR | P | PR_2_BAD_ENCRYPTED_NAME / UNENCRYPTED_FILE / INCONSISTENT_ENCRYPTION_POLICY | CLEAR | - |
| PR_2_BAD_ENCODED_NAME | FIX | - | PR_2_INVALID_SYMLINK | CLEAR | - |
| PR_2_REPORT_DUP_DIRENT | NONE | - | PR_2_DUPLICATE_DIRENT / NON_UNIQUE_FILE_NO_RENAME | CLEAR | - |
| PR_2_NON_UNIQUE_FILE | NULL (prompt text empty) | - | PR_2_INOREF_BG_INO_UNINIT / INOREF_IN_UNUSED | FIX | P |
| PR_2_READ_DIRBLOCK / WRITE_DIRBLOCK | CONTINUE | - | PR_2_BAD_INLINE_DIR_SIZE | FIX | - |
| PR_3_NO_LF_DIR | CREATE | P | PR_3_BAD_DOT_DOT | FIX | - |
| PR_3_UNCONNECTED_DIR / LOOPED_DIR | CONNECT | - | PR_3_LPF_NOTDIR | UNLINK | - |
| PR_3_NO_LPF | NONE | - | PR_3_NO_ROOT_INODE | ALLOCATE | - |
| PR_4_ZERO_LEN_INODE | CLEAR | P N | PR_4_UNATTACHED_INODE | CONNECT | - |
| PR_4_BAD_REF_COUNT | FIX | P | PR_4_DIR_OVERFLOW_REF_COUNT | FIX | P |
| PR_4_DIR_NLINK_FEATURE | FIX | - | PR_5_*_BMAP_PADDING | FIX | P |
| PR_5_BLOCK_UNUSED / USED (+ RANGE_ forms), INODE_UNUSED / USED | NONE, latched | P NM | PR_5_BLOCK_BITMAP_END / INODE_BITMAP_END | FIX | P NM |
| PR_5_FREE_BLOCK_COUNT_GROUP / FREE_INODE_COUNT_GROUP / FREE_DIR_COUNT_GROUP | FIX | P NM | PR_5_FREE_BLOCK_COUNT / FREE_INODE_COUNT | FIX | P N NM |
| PR_5_BLOCK_UNINIT / INODE_UNINIT | FIX | P | PR_5_BLOCK_BITMAP_CSUM_INVALID / INODE_BITMAP_CSUM_INVALID | FIX, latched | P |

Compile-time / profile switches that touch this trace: `CONFIG_TDB` (dirinfo/icount scratch files, `dirinfo.c:45-87`; in a default build U which side is on, results identical); `WORDS_BIGENDIAN` swab paths (pass2.c:1162-1180, 1356-1403, 1776-1796; only big-endian hosts); `RESOURCE_TRACK`, `DX_DEBUG` (print only). `/etc/e2fsck.conf` `[problems]` can rewrite PREEN_OK/NO_OK per code (`pr:2530-2557`); default profile assumed. `E2F_OPT_COMPRESS_DIRS` (`-D`) makes `e2fsck_dir_will_be_rehashed` true for every directory (`rh:68-69`).

## 1. Bitmap loading (libext2fs, runs at the first `e2fsck_read_bitmaps`; pass 5 start `p5:52`, earlier if pass 2/3 needs it)

Where/when: `e2fsck_read_bitmaps` (`util.c:302-333`) sets `EXT2_FLAG_IGNORE_CSUM_ERRORS` for the read (so a bitmap checksum never fails the read), aborts (`fatal_error`) if `ctx->invalid_bitmaps` (a descriptor with a zero or out-of-group bitmap/itable location, pass 0) and on any read error. Reader: `read_bitmaps_range_start` (`rwb:284-447`), then `read_bitmaps_range_end` (`rwb:449-466`).

| Item | Condition (traced) | Outcome |
|---|---|---|
| Block bitmap not read | `csum_flag && BLOCK_UNINIT && ext2fs_group_desc_csum_verify(fs,i)` or `blk >= blocks_count` (`rwb:366-370`); `csum_flag = ext2fs_has_group_desc_csum` (gdt_csum or metadata_csum) | bitmap range zero-filled (`rwb:391`), then `mark_uninit_bg_group_blocks` (`rwb:183-218`) sets: `ext2fs_reserve_super_and_bgd` of the group, the group's inode-table range, the group's block bitmap and inode bitmap blocks |
| Inode bitmap not read | same with INODE_UNINIT (`rwb:403-407`) | inode range zero-filled (`rwb:429`), no marks |
| Descriptor checksum bad | `ext2fs_group_desc_csum_verify` false makes the gate false: the on-disk bitmap IS read although the flag says UNINIT (`rwb:366-368`). Pass 0 (`sup:1157-1167`, PR_0_GDT_CSUM) clears BLOCK_UNINIT/INODE_UNINIT and zeroes `bg_itable_unused` first when the fix is accepted; under `-n` the flags stay and the read goes to disk | |
| No gdt checksum feature | `csum_flag` 0: every group read from disk; BLOCK_UNINIT/INODE_UNINIT/`bg_itable_unused` ignored by the reader. Pass 0 PR_0_GDT_UNINIT (`sup:1169-1180`, FIX, not P) clears them if set (and `unmark_valid`) | ALLOC-1012 |
| Block bitmap checksum | `ext2fs_block_bitmap_csum_verify` (`rwb:379-386`) only without IGNORE flag: e2fsck always sets the flag, so never at load; verified in pass 5 (section 5) | |
| Tail check | bytes `block_nbytes .. blocksize-1` (block: `clusters_per_group/8`; inode: `inodes_per_group/8`) must all be 0xFF (`bitmap_tail_verify` `rwb:220-228`, calls `rwb:387-389`, `425-427`); a miss sets `EXT2_FLAG_BBITMAP_TAIL_PROBLEM` / `IBITMAP_TAIL_PROBLEM` for the whole fs (not per group). Not applied to a group whose bitmap was not read | consumed by `check_block_end` / `check_inode_end` (section 4) |
| `ext2fs_reserve_super_and_bgd` content | `alloc_sb.c:44-80`: marks `super_blk` (if the group has one, always group 0), old descriptor range of `old_desc_blocks` = `s_first_meta_bg` if meta_bg else `desc_blocks + s_reserved_gdt_blocks` (clamped to `blocks_count`), and the meta_bg descriptor block (`new_desc_blk`) for the first, second and last group of a meta group ≥ `s_first_meta_bg` (`closefs.c:88-118`); for a meta_bg group in the meta region no reserved GDT blocks are added | ALLOC-1019 |
| Bigalloc | the in-memory block bitmap is indexed by cluster (`ext2fs_allocate_block_bitmap` `bitmaps.c:102-105`: `start=B2C(first_data_block)`, `end=B2C(blocks_count-1)`, `real_end=cpg*groups-1+start`); marking a block marks its cluster, so a bitmap sharing a cluster with the inode table or the base metadata is one bit | ALLOC-1022 |

Switches: `csum_flag` (feature gdt_csum/uninit_bg or metadata_csum) turns UNINIT handling on; `EXT2_FLAG_IGNORE_CSUM_ERRORS`; `HAVE_PTHREAD` threaded reader (`rwb:521-`, same per-group logic, not read in detail: U which path a build takes, result identical by construction).
Not checked by the loader: `bg_itable_unused`, INODE_ZEROED (no reader anywhere: `grep INODE_ZEROED lib/ext2fs/*.c e2fsck/*.c` finds only `p5:738-740`, which sets it when discard zeroes data).

## 2. Pass 5: block bitmap against the found map (`check_block_bitmaps`, `p5:309-559`)

When: after pass 4. Compares `ctx->block_found_map` (built in pass 1/1b/2/3, cluster granularity) with `fs->block_map` (section 1).

| Step | Condition | Outcome |
|---|---|---|
| endpoints | `B2C(first_data_block) < start(found_map)` or `B2C(blocks_count-1) > end(found_map)`, same for `fs->block_map` (`p5:336-364`) | PR_5_BMAP_ENDPOINTS (fatal), `E2F_FLAG_ABORT`: `abort` |
| loop | `for i = B2C(first_data_block); i < blocks_count; i += cluster_ratio` (`p5:370-372`); `actual = found_map[i]`; `bitmap = fs->block_map[i]` (after a fix `bitmap = actual`, `p5:414-417`) | |
| fast path | at group start, not last group, not discard: both ranges copied and `memcmp` over `clusters_per_group/8` bytes; equal means count and skip (`p5:390-411`) | no problem for that group |
| used, not marked | `actual && !bitmap`: PR_5_BLOCK_USED; if the group is BLOCK_UNINIT also PR_5_BLOCK_UNINIT (FIX, P): fix clears the flag (`ext2fs_bg_flags_clear`, `p5:433-442`) | |
| marked, not used | `!actual && bitmap`: PR_5_BLOCK_UNUSED | |
| runs | consecutive same-kind clusters are collapsed to PR_5_BLOCK_RANGE_USED/UNUSED (`p5:269-301`, `444-456`) | |
| end of scan | `end_problem_latch(PR_LATCH_BBITMAP)` asks PR_5_BLOCK_BITMAP_END; yes: `fs->block_map` is replaced by a copy of `block_found_map`, `ext2fs_set_bitmap_padding`, `mark_bb_dirty`, counts redone (`p5:509-526`); no: `unmark_valid` (`p5:527-528`) | `fix-no-loss` (a free-looking block in use becomes used, a used-looking unused block becomes free; no file data touched) |

Notes: the replaced bitmap is the found map, so a block that pass 1 found in use but that was only "marked" becomes marked: the checker's idea of use wins. Write-back (`rwb:53-181`, at close) skips BLOCK_UNINIT groups when `csum_flag` (`rwb:94-96`), sets the block bitmap checksum (`rwb:114`), forces last-group padding from `nbits` (`rwb:103-112`) and 0xFF in the rest of the block (`rwb:79`).
BLOCK_UNINIT group with data in use: always PR_5_BLOCK_USED + PR_5_BLOCK_UNINIT at the first such cluster (any block of the group beyond the synthesized base metadata; a group that hosts another group's bitmap or inode-table block, with the other group not UNINIT, is the flex_bg case `INV-ALLOC-8020`). Group 0 always holds at least the root directory block or journal in practice, but nothing in pass 5 tests "group 0" specially: `EXT4-DMG-GROUP-029` is caught only when some block beyond the synthesized metadata is in use in group 0 (T for the mechanism; U for any particular image).
The last group: `PR_0_BB_UNINIT_LAST` (`sup:1182-1189`, pass 0, outside this unit) clears BLOCK_UNINIT of the last group.
ALLOC-1093 (descriptor count off while bitmap fine) is in section 5.
ALLOC-4000 (group full): all-ones bitmap equals found map; free count 0 equals counted 0: no problem, no special case.

## 3. Pass 5: inode bitmap against the used map (`check_inode_bitmaps`, `p5:561-834`)

| Step | Condition | Outcome |
|---|---|---|
| endpoints | `1 < start` or `s_inodes_count > end` of `inode_used_map` / `fs->inode_map` (`p5:589-614`) | PR_5_BMAP_ENDPOINTS fatal: `abort` |
| skip group | `csum_flag && INODE_UNINIT` for the group (`p5:621-623`, `757-761`): the on-disk bitmap was not read (section 1); if `inode_used_map` has no bit set in the group's range (`ext2fs_test_inode_bitmap_range`, `p5:634-649`) the whole group counts as free (`first_free=1`, `group_free = ipg - 1 ...`, jumps to `do_counts`) | no problem for the group |
| used, not marked | `actual && !bitmap` PR_5_INODE_USED; in a skipped (INODE_UNINIT) group also PR_5_INODE_UNINIT (FIX, P): clears the flag, stops skipping (`p5:665-684`) | |
| marked, not used | PR_5_INODE_UNUSED | |
| end | latch `PR_LATCH_IBITMAP` -> PR_5_INODE_BITMAP_END; yes: `fs->inode_map` := copy of `inode_used_map` + padding, `mark_ib_dirty`, redo (`p5:773-792`) | `fix-no-loss` |

`inode_used_map` content decides everything: pass 1 marks `ino < s_first_ino` used unconditionally (`p1:1879-1882`), regular inodes only if `i_links_count != 0` (`p1:1907-1929`), the root/journal/quota/orphan-file special cases earlier. Hence ALLOC-1032 (reserved inodes set in group 0, including zero records): found map has them used, bits set: no problem; a clear bit: PR_5_INODE_USED, fixed to set. A group 0 INODE_UNINIT is caught here only if some inode in group 0 is in use (always, the reserved ones): PR_5_INODE_USED + PR_5_INODE_UNINIT (`INV-ALLOC-021`), fix clears the flag.
Dir counts: `dirs_count` counts `inode_dir_map` bits among marked bits of the group (`p5:708-710`), compared in section 5.

## 4. Pass 5: padding (`check_block_end` `p5:897-958`, `check_inode_end` `p5:836-895`)

- Block: `end = start + groups*clusters_per_group - 1`; `ext2fs_fudge_block_bitmap_end2` raises the bitmap end to `end` (allowed up to `real_end`, `gen_bitmap64.c:368-398`); if the old end differs (last group is short), the loop tests every cluster from `save_blocks_count+1` to `end`: the first clear bit asks PR_5_BLOCK_BMAP_PADDING once; yes: all of them marked, `mark_bb_dirty` (`p5:919-933`). If the old end equals `end` (last group full, or one group): jump to the tail test.
- In-block tail: `if (!asked && fs->flags & BBITMAP_TAIL_PROBLEM)` PR_5_BLOCK_BMAP_PADDING (`p5:951-957`), fix = `mark_bb_dirty` (the writer rewrites 0xFF tails, `rwb:79`).
- Inode: `end = ipg * group_desc_count`; `s_inodes_count == end` is required at open (`openfs.c:411-415`, unless IGNORE_SB_ERRORS) so the first loop is normally skipped; the in-block tail flag (bytes `ipg/8 .. blocksize-1` not 0xFF) gives PR_5_INODE_BMAP_PADDING (`p5:888-894`), fix `mark_ib_dirty` (writer pads 0xFF from byte `(ipg+7)/8`, `rwb:82-87`).
- Both: PROMPT_FIX, P; `-n`: `unmark_valid`; `fix-no-loss`.
- No tail exists when `clusters_per_group/8 == blocksize` (block) or `ipg/8 == blocksize` (inode): `bitmap_tail_verify` loops zero times; `ALLOC-005`.
- Bits inside the group's own range are not "padding": a clear bit there is the ordinary used/unused comparison (section 2).
- Bigalloc: `end = B2C(blocks_count-1)` rounds up, so a partial last cluster is one real bit and padding starts after it (`bitmaps.c:103`).
- Group sizes 8 (`s_blocks_per_group`) .. 255: accepted at open (`openfs.c:395`: `blocks_per_group < 8` is `EXT2_ET_CORRUPT_SUPERBLOCK`; upper bound `EXT2_MAX_BLOCKS_PER_GROUP`); the checks above are size-independent: bytes `cpg/8..blocksize-1` must be 0xFF. Other sanity bounds on `s_blocks_per_group`/`s_inodes_per_group` (the lower bound for inodes, `MIN_CHECK`) live in `sup` `check_super_value`, not read: U.

## 5. Pass 5: counts, checksums, exit-time rewrite

| Check | Condition | Outcome |
|---|---|---|
| Group free blocks | `free_array[g] != ext2fs_bg_free_blocks_count(fs,g)` (`p5:530-543`); `free_array` = clear bits of the in-memory `fs->block_map` per group, in clusters (after a bitmap fix, of the corrected bitmap); the descriptor value joins `bg_free_blocks_count_hi<<16` only with the 64bit feature (`blknum.c:361-369`) | PR_5_FREE_BLOCK_COUNT_GROUP (FIX, P, NM): sets descriptor := counted, `mark_super_dirty`; `-n` unmark_valid. `fix-no-loss`. For a BLOCK_UNINIT group the counted value is the synthesized bitmap's, so the descriptor must equal clusters - base metadata (ALLOC-007, 1019, 1022) |
| Group free inodes / dirs | `free_array[i] != bg_free_inodes_count`, `dir_array[i] != bg_used_dirs_count` (`p5:796-820`) | PR_5_FREE_INODE_COUNT_GROUP, PR_5_FREE_DIR_COUNT_GROUP: same shape. For an INODE_UNINIT group the free count is `ipg` (skip path) |
| Super free blocks | `EXT2FS_C2B(free_clusters) != ext2fs_free_blocks_count(sb)` (`p5:544-554`; sb value joins `s_free_blocks_hi<<32` with 64bit, `blknum.c:167-172`) | PR_5_FREE_BLOCK_COUNT (FIX, P, N, NM): sets `sb` count; silent under `-p`, no `unmark_valid` under `-n` (NO_OK) |
| Super free inodes | `free_inodes != s_free_inodes_count` (`p5:821-830`) | PR_5_FREE_INODE_COUNT: same |
| Inode bitmap checksum | metadata_csum only; skipped if the inode bitmap is already dirty (it will be rewritten with fresh checksums); per group not INODE_UNINIT: `ext2fs_inode_bitmap_csum_verify` over `ipg/8` bytes of the in-memory bitmap (`p5:82-134`, `csum:545-563`): provided = `bg_inode_bitmap_csum_lo`, `| hi<<16` only if `EXT2_DESC_SIZE >= EXT4_BG_INODE_BITMAP_CSUM_HI_END`, else calculated is masked to 16 bits | PR_5_INODE_BITMAP_CSUM_INVALID (FIX, P, latched with IBITMAP): first bad group: `mark_ib_dirty`, `break` (all rewritten): `fix-no-loss` |
| Block bitmap checksum | same for BLOCK_UNINIT skip, `clusters_per_group/8` bytes, hi at `EXT4_BG_BLOCK_BITMAP_CSUM_HI_LOCATION` (`p5:136-190`, `csum:583-601`) | PR_5_BLOCK_BITMAP_CSUM_INVALID: same |
| Order | block bitmaps, inode bitmaps, inode padding, block padding, inode checksum, block checksum (`p5:54-68`). A checksum mismatch is not reported if pass 5 already fixed (dirtied) that bitmap | |
| Exit | in a writable run `ext2fs_set_gdt_csum` (`unix:2093`, `csum:823-869`) recomputes at close: sets BLOCK_UNINIT where `bg_free_blocks_count == blocks_per_group` and not the last group (never clears it), sets/clears INODE_UNINIT and `bg_itable_unused` from the inode bitmap, recomputes each descriptor checksum; then `e2fsck_write_bitmaps` (`unix:2108`) writes dirty bitmaps | a count/flag-only fix therefore leaves group descriptors changed beyond the problem printed |

Latch interaction (T): the checksum codes are in the same latch as the bitmap differences; when raised alone the header "bitmap differences:" prints first (`pr:2569-2578`) and then the code answers from the latch (`pr:2639-2644`).
Not checked in pass 5: `bg_itable_unused`, INODE_ZEROED, `s_overhead_clusters` (no reference in `e2fsck/*.c` or `lib/ext2fs/*.c` except `swapfs.c:123`), `bg_flags` beyond UNINIT, descriptor counts' relation to `s_blocks_per_group` (only `sup:1151-1154`, `unmark_valid` without a message).

## 6. Pass 2: setup, directory block list, block read

- `e2fsck_pass2` (`p2:125-322`): `fs->flags |= EXT2_FLAG_IGNORE_SWAP_DIRENT`; icount `inode_count` created; root's `parent` set to root (`p2:173`); `dblist` sorted with `special_dir_block_cmp` (block 0 of each directory first) only if `dir_index` (`p2:186-187`); `ext2fs_dblist_iterate2(check_dir_block)`.
- `dblist` is filled in pass 1: block-mapped and extent-mapped directories get one entry per logical block up to the last mapped one; gaps get `blk=0` entries (`p1:3970-3979`, `3238-3251`); block 0 is added even if unmapped (`p1:3806-3814`); inline directories get entry 0 (and entry 1 if `inline_data_size > 60`) (`p1:3420-3461`). Pass 2 does not depend on the mapping form (T): it reads physical blocks from the list. EXT4-VAL-DIR-013 (block-mapped directory) therefore has no pass 2 code of its own.
- Order inside `check_dir_block` (`p2:1039-`): skip if inode not in `inode_used_map` (`p2:1107`); inline size via `ext2fs_inline_data_size`; if `db->blk == 0` and `largedir` and not `inline_data`: return 0 silently (`p2:1130-1132`); `db->blk == 0` otherwise: `allocate_dir_block` (PR_2_DIRECTORY_HOLE, ALLOCATE, no P): yes: new block from `ext2fs_new_block2`, new dir block (`ext2fs_new_dir_block`, block 0 gets `.`/`..`), `i_blocks`+1, size raised to cover it, mapping set with `ext2fs_bmap2` (`p2:2129-2219`): `fix-no-loss` (the hole held no data); no: the block is skipped (`p2:1134-1138`).
- Read: `ext2fs_read_dir_block4(fs, blk, buf, 0, ino)` (`dirblk:23-45`): `io` error is returned as is; if `!IGNORE_CSUM_ERRORS` and `ext2fs_dir_block_csum_verify` false then `EXT2_ET_DIR_CSUM_INVALID`. e2fsck does not set the ignore flag in pass 2 reading (only around its own rewrites, `p2:1770-1773`, `1807-1811`). `EXT2_ET_DIR_CORRUPTED` and `DIR_CSUM_INVALID` are swallowed (`failed_csum=1` for the latter, `p2:1200-1205`); any other error: PR_2_READ_DIRBLOCK (CONTINUE): declined: `E2F_FLAG_ABORT` (`abort`); accepted: the block is replaced by an empty new directory block (`p2:1206-1216`) = `fix-discards-data`.
- Inline directories: size multiple of 4 and not in (60, 60+12) or PR_2_BAD_INLINE_DIR_SIZE (FIX, no P), `fix_inline_dir_size` (`p2:886-949`, truncates to 60 when the tail is shorter than a minimal entry, otherwise pads to the next 4) (`p2:1187-1198`). For block 0 the first 4 bytes are the parent number; `.` and `..` are fabricated on the stack (`p2:1407-1429`) and entries start at offset 4 (`p2:1718-1720`); `max_block_size` is 60 for block 0 and `inline_data_size - 60` for block 1 (`p2:1292-1301`); block 1 of zero length returns at once.
- `ext2fs_inline_data_size` / `ext2fs_inline_data_get` are libext2fs (`inline_data.c`) and were not read: how it reports a corrupt `system.data` is U.

## 7. Pass 2: entry geometry and salvage (`check_dir_block` loop, `p2:1319-1733`; `salvage_directory` `p2:773-853`)

Sizes: `max_block_size = blocksize - de_csum_size` for leaf blocks, `de_csum_size = 12` with metadata_csum (`p2:1095-1098`) and 0 for interior htree nodes (`p2:1287-1289`), after a missing-tail leaf (`p2:1275`), and for inline dirs (`p2:1292-1303`). `rec_len` decode `ext2fs_get_rec_len` (`dir_iterate.c:27-40`): on blocksize < 65536 the raw 16-bit value; on 65536 a value of 0 or 65535 means 65536, else `(len & 65532) | ((len & 3) << 16)`.

Per entry the single test (`p2:1340-1345`), in this order of operands, with `extended = (dot_state > 1 && hash_in_dirent)`:
`offset + rec_len > max_block_size` OR `rec_len < dir_rec_len(1, extended)` (12, or 20 extended) OR `rec_len % 4 != 0` OR `dir_rec_len(name_len, extended) > rec_len` (`name_len` is `name_len & 0xFF`, `ext2fs_dirent_name_len`; `dir_rec_len = (name_len + 8 + 3) & ~3`, `+8` if extended, `ext2_fs.h:1114-1123`). If fewer than 8 bytes remain, `rec_len` is forced to the extended/plain minimum so the test fires (`p2:1334-1337`). Equal `offset+rec_len == max_block_size` is valid (strict `>`).
- First, an escape: `offset == 0 && rec_len == blocksize && inode == 0 && dir will be rehashed` clears the problem and widens `max_block_size` to the full block (`p2:1347-1354`).
- Any failure: PR_2_DIR_CORRUPTED (SALVAGE, no P: `-p` aborts; `-n`: `goto abort_free_dict`, `E2F_FLAG_ABORT`, that run stops there). Yes: `salvage_directory` picks the first matching rule:
  1. remaining < 8 bytes: treat as `rec_len = remaining`, `name_len = 0` (`p2:790-796`);
  2. `rec_len == 8` and `left >= dir_rec_len(1, hash_in_dirent)`: the rest of the block is moved up 8 bytes (entry removed, rest kept) (`p2:803-808`);
  3. `left < 0` (entry overruns) and `rec_len + left > 8` and `dir_rec_len(name_len,...) <= rec_len + left` and `inode <= s_inodes_count` and the name has no NUL within `name_len`: `rec_len := rec_len + left` (entry kept, shortened) (`p2:814-821`) = `fix-no-loss`;
  4. `prev` exists and `rec_len != 0` and `rec_len % 4 == 0` and `offset + rec_len <= block_len`: previous entry absorbs this one, `offset += rec_len` (entry dropped, later entries kept) (`p2:827-834`);
  5. default: with `prev`, `prev.rec_len += block_len - offset`, `offset = fs->blocksize` (all remaining entries of the block dropped); without `prev` (first entry): this entry becomes an empty entry (`inode=0, name_len=0`) of `block_len - offset` (`p2:841-852`).
  `dir_modified++`, loop continues. Rules 2 and 4 and 5 discard the entry (and for 5 the rest of the block): `fix-discards-data`; rule 3 and the "dead tail absorbed by the previous entry" case (1 to 11 stray bytes or garbage that rule 4/5 swallow) lose no name: `fix-no-loss`. Which rule fires for a given edit is decided by the bytes: this is the point a check unit must settle per record (EXT4-GRD-DIR-016, 002, 003, 022, DIR-6015, INV-DIR-2003).
- After the loop: `offset != max_block_size` (only reachable after rule 5, which sets `offset = blocksize`, when `max_block_size < blocksize`: metadata_csum leaf blocks and inline dirs) gives PR_2_FINAL_RECLEN (FIX, no P) with `num = rec_len + offset - max_block_size` written into the last examined entry (`p2:1749-1755`). Without metadata_csum, `offset == max_block_size == blocksize` and it never fires after rule 5.
- Entries with `inode == 0` skip every later check (`p2:1448-1449`): deleted entries, an all-unused block, the slack forms, DIR-013..016 (old bytes ignored, names not read), EXT4-GRD-DIR-020, DIR-2100. Their `rec_len` is still validated (and used to step).
- The checksum tail is outside `max_block_size`, so it is never presented as an entry (DIR-011). The tail position/form is tested separately (section 13).
- Slack, name padding: `rec_len` larger than needed is accepted (DIR-017, EXT4-VAL-NAME-002); free-space sufficiency is not checked (EXT4-GRD-DIR-016, section 18).
- `name_len` is the low byte: a 300-byte name stored with `name_len 44` is a 44-byte name for e2fsck and the extra bytes are slack (DIR-701; `ext2fs_dirent_name_len` `ext2fs.h:2328`). File type is `name_len >> 8` (`ext2fs_dirent_file_type`). 1-byte and 255-byte names are within bounds (NAME-001, 002).
- 64 KiB blocks: a single entry `rec_len 65535` or `0` equals 65536 only when `blocksize == 65536`; on smaller blocks `0` fails `rec_len < 12` and 65535 fails `% 4` and the overrun test: PR_2_DIR_CORRUPTED (rule 5 or, with a 4-multiple `rec_len`, rule 4) (INV-DIR-022, DIR-019, DIR-020).
- Encrypted+casefolded (`hash_in_dirent = casefolded_dirs has ino && find_encryption_policy(ino) != NO_ENCRYPTION_POLICY`, `p2:1305-1316`): from the third entry on the minimum is 20 and the needed length includes 8 for the hash; a name of 16 bytes needs `rec_len >= 32` (DIR-6015, INV-DIR-2003, CASEFOLD-3600: `rec_len 24` fails, 32 passes); a 255-byte name needs `264 + 8 = 272` (CASEFOLD-2000). The hash itself is never read in a linear directory (see section 12). `hash_in_dirent` is decided from pass 1 data, not from `i_flags` at pass 2: `ctx->casefolded_dirs` is filled for any inode with `EXT4_CASEFOLD_FL` (`p1:1994-1995`) and the encryption policy map only for inodes with `EXT4_ENCRYPT_FL` whose `c` xattr reads (`encrypted_files.c:364-394`; missing xattr: PR_1_MISSING_ENCRYPTION_XATTR clears the flag; corrupt: PR_1_CORRUPT_ENCRYPTION_XATTR clears the inode).
- Inline directory (DIR-2000): block 0 entries start at offset 4 and must tile exactly to 60 (56 bytes), block 1 tiles `inline_data_size - 60` (68); each end is "offset == max_block_size", so exact tiling passes (no problem); one byte short or long fires PR_2_DIR_CORRUPTED then FINAL_RECLEN (section above). `readdir`-type results beyond this are kernel business.
- Empty directory (DIR-010): `.` (rec_len 12) and `..` (rec_len `blocksize - 12`, or `- 24` with tail) pass.

## 8. Pass 2: `.` and `..` (`check_dot` `p2:403-475`, `check_dotdot` `p2:482-526`; run when `dot_state` 0 and 1, i.e. first two entries of logical block 0 only; `dot_state = 2` for every other block, `p2:1140-1143`)

`check_dot`: `!inode` PR_2_MISSING_DOT; else `name_len != 1 || name[0] != '.'` PR_2_1ST_NOT_DOT; else `name[1] != 0` PR_2_DOT_NULL_TERM. Fix (all FIX, no P): `rec_len` raised to 12 if smaller, `inode = ino`, `name = "."`, type DIR (UNKNOWN without filetype), `status = 1`. The old entry is overwritten, so 1ST_NOT_DOT and MISSING_DOT lose that entry: `fix-discards-data` for 1ST_NOT_DOT, `fix-no-loss` for MISSING_DOT/NULL_TERM. Then `dirent->inode != ino`: PR_2_BAD_INODE_DOT (FIX): sets `inode = ino` (`fix-no-loss`). Then `rec_len > 12` and `rec_len - 12 > 12` (that is `rec_len > 24`, `p2:444-446`): PR_2_SPLIT_DOT (SPLIT, N): yes: `.` shrinks to 12 and the rest becomes an empty entry unless the following bytes already read `..` (`p2:455-462`), `fix-no-loss`. So `rec_len` 16, 20, 24 for `.` are accepted silently; INV-DIR-005 states "rec_len is 12" but e2fsck's threshold is `> 24`.
`check_dotdot`: `!inode` PR_2_MISSING_DOT_DOT; `name_len != 2 || name != ".."` PR_2_2ND_NOT_DOT_DOT; `name[2] != 0` PR_2_DOT_DOT_NULL_TERM; fix writes `inode = EXT2_ROOT_INO`, `..` name (pass 3 corrects the number): MISSING and NULL_TERM are `fix-no-loss`, 2ND_NOT_DOT_DOT discards the old entry (`fix-discards-data`). `e2fsck_dir_info_set_dotdot(ino, dirent->inode)` records `..` (`p2:521-524`); no range check of that number here.
Not '.'/'..' positions: `dirent->inode == ino` in any later entry: PR_2_LINK_DOT (CLEAR, no P), entry cleared (`p2:1440-1447`); `.` named entry after the second: PR_2_DUP_DOT (FIX); `..` named: PR_2_DUP_DOT_DOT (FIX) — both reach `problem` via the legality chain (section 9) and clear the entry (`dirent->inode = 0`): `fix-discards-data` (INV-DIR-010).
After the entry checks, `..` obeys the inode legality tests of section 9: an out-of-range number gives PR_2_BAD_INO and the entry's inode is zeroed; pass 3 then compares `dotdot` with `parent` (section 15).
Names that merely resemble: `...`, `. `, `.a` are ordinary names (equality tests on exact `name_len` and bytes only) (NAME-009). NAME-010/011 form: validated as above; EXT4-VAL-DIR-013: root `..` equals root checked in pass 3 (section 15).

## 9. Pass 2: inode reference of an entry (`p2:1451-1617`)

Evaluation order, one variable `problem`, first match wins (`p2:1455-1502`): (a) `inode != 2 && inode < s_first_ino` (`EXT2_FIRST_INODE`), or `inode > s_inodes_count`, or equal to `s_usr_quota_inum`, `s_grp_quota_inum`, `s_prj_quota_inum`, `s_orphan_file_inum`: PR_2_BAD_INO; (b) in bad-block map: PR_2_BB_INODE; (c) `dot_state>1`, name `.`: PR_2_DUP_DOT; (d) name `..`: PR_2_DUP_DOT_DOT; (e) `dot_state>1 && inode == 2`: PR_2_LINK_ROOT; (f) `dot_state>1 && name_len == 0`: PR_2_NULL_NAME; (g) if no problem and `ctx->ea_inode_refs` counts xattr references to it: PR_2_EA_INODE_DIR_LINK. All are CLEAR, no P. Yes: `dirent->inode = 0` (entry lost: `fix-discards-data`); no: `unmark_valid`, and for PR_2_BAD_INO the entry is skipped (`goto next`), for the others processing continues.
Then: if the inode is in `inode_bad_map` (marked in pass 1, e.g. bad symlink/device/mode, extra fields), `e2fsck_process_bad_inode` runs now (section 14); returns 1 if the inode was deallocated: entry cleared.
Then group state (`p2:1551-1591`): inode number `n` in group `g`; `first_unused_inode = g*ipg + 1 + ipg - bg_itable_unused(g)`:
- `INODE_UNINIT` set in the group (any feature set, flag tested directly): PR_2_INOREF_BG_INO_UNINIT (FIX, P): yes: flag cleared, descriptor checksum set, `E2F_FLAG_RESTART_LATER` (restart from pass 1 after pass 2) (`p2:1565-1573`); no: `unmark_valid`.
- else `inode >= first_unused_inode` (non-strict `>=`): PR_2_INOREF_IN_UNUSED (FIX, P): yes: `bg_itable_unused := 0`, checksum, restart-later (`p2:1579-1586`); no: `unmark_valid`. This is the only e2fsck check that relates a directory entry to `bg_itable_unused`; it does not compare the field with the table content. PR_0_GDT_ITABLE_UNUSED (`sup:1191-1200`, pass 0) fires when `bg_itable_unused > bg_free_inodes_count` or `> ipg` (`INV-ALLOC-024` second entry), not for entry references.
Then, unless a restart is pending: inode not in `inode_used_map`: PR_2_UNUSED_INODE (CLEAR, P): entry cleared (`fix-discards-data` for the name; the inode is then freed by pass 5); under `-p` silently (`p2:1601-1617`). A zero link count in pass 1 leaves the inode out of the used map (`p1:1907-1910`, the `continue` before the mark at `p1:1929`): LINK-6017 count 0 (65536 names): pass 1 does not mark the inode used; every one of the 65536 entries gets PR_2_UNUSED_INODE and is cleared; pass 5 then frees the inode: `fix-discards-data` (T). EXT4-GRD-LINK-006 same code.
`inode_used_map` rules relevant to `ALLOC-014/015`: pass 1's inode scan stops the group's table at `ipg - bg_itable_unused` with `EXT2_SF_DO_LAZY` (INODE_UNINIT skip `inode.c:639-642`) so the inodes in the unused tail are not read (used-map bit not set unless pass 1 marks the group's special inodes); a nonzero `bg_itable_unused` of 0 has nothing to skip (ALLOC-015).

## 10. Pass 2: names, file types, encryption policy, encoding

After the reference tests (`p2:1619-1640`), per live entry:

| Step | Condition | Outcome |
|---|---|---|
| file type | `check_filetype` (`p2:592-633`): without the filetype feature, a nonzero type byte: PR_2_CLEAR_FILETYPE (CLEAR, P) sets 0; with it, `should_be` = DIR if in `inode_dir_map`, REG if in `inode_reg_map`, 0 if in `inode_bad_map`, else `ext2_file_type(i_mode)` read from the inode. `filetype == should_be`: nothing. Else `filetype ? PR_2_BAD_FILETYPE (FIX, no P) : PR_2_SET_FILETYPE (NONE, P, N, NO_NOMSG)` and the byte is set to `should_be` | `fix-no-loss` (name and number kept). Zero type on a filetype volume (DIR-943): PR_2_SET_FILETYPE: silent under `-n` and `-p`, no `unmark_valid`; fix under `-y`/`-p`. A nonzero wrong type (INV-DIR-014): PR_2_BAD_FILETYPE: `-p` aborts. Out-of-range type values simply differ from `should_be` |
| plain name | `check_name` (`p2:532-551`): any byte `'/'` or NUL within `name_len`: PR_2_BAD_NAME (FIX, no P) asked once per entry; yes: every offender is replaced by `.` (`dirent->name[i] = '.'`), `dir_modified` | the name bytes change: `fix-discards-data` (EXT4-GRD-DIR-020). Other bytes (control characters, DEL, backslash, space, leading dash, invalid UTF-8, high bytes) are not examined (EXT4-VAL-NAME-003..008, EXT4-VAL-NAME-004). Two entries differing only by case are two names (EXT4-VAL-NAME-005) |
| encrypted | `dir_encpolicy_id != NO_ENCRYPTION_POLICY` and `dot_state > 1`: `encrypted_check_name` (`name_len < 16` (`EXT4_CRYPTO_BLOCK_SIZE`, `ext2_fs.h:623`): PR_2_BAD_ENCRYPTED_NAME, CLEAR) then `check_encryption_policy` (`p2:979-997`): entry's inode policy id != directory's: if the inode has no policy and its type needs one (regular, directory, symlink; by the type byte if nonzero, else maps or the inode): PR_2_UNENCRYPTED_FILE; else PR_2_INCONSISTENT_ENCRYPTION_POLICY (both CLEAR). Yes: the entry is zeroed | `fix-discards-data`. A `/` or NUL anywhere in a ciphertext name of 16 bytes or more is not tested (the `else if` chain skips `check_name` for encrypted dirs): NAME-2000, 2001, 2002 `no-change`. There is no upper-length test other than the 8-bit `name_len`; the no-key name forms (149-byte, SHA-256 tail) are a kernel presentation, not a stored value |
| casefold encoding | `cf_dir = inode in inode_casefold_map && ((s_encoding_flags & EXT4_ENC_STRICT_MODE_FL) || E2F_OPT_CHECK_ENCODING)` (`p2:1082-1087`); `inode_casefold_map` exists only when the casefold feature is set (`p1:1324`, `1987-1988`). `encoded_check_name` (`p2:565-587`): `ext2fs_check_encoded_name` = `utf8_validate` (`nls:923-942`, walks `nlookup`; unassigned code points are valid: leaves exist for every well-formed sequence, `nls:456-465`, and `nls:392-402` comment; surrogates and values above U+10FFFF are not; stops at a NUL byte); failure: PR_2_BAD_ENCODED_NAME (FIX): yes: bytes from the first invalid position to the end of the name (or first NUL) are overwritten with `.` | `fix-discards-data`; default (non-strict, no `-E check_encoding`): nothing is tested and nothing printed (`not-detected`) (EXT4-VAL-CASEFOLD-003). When the table is missing (`fs->encoding` NULL) `validate` would dereference NULL: not reachable, `unix:1853-1857` stops earlier (section 17). Then `check_name` still runs (`return ret \|\| check_name`) |
| plain/uncasefolded | not casefolded or not `cf_dir`: `check_name` | |

`s_encoding_flags`: only bit 0 (STRICT) is read (`p2:1085`); bit 1 (no-compat-fallback) and any other bit are never read by e2fsck (grep of `s_encoding_flags` in `e2fsck/*.c` and `lib/ext2fs/openfs.c`: one hit, `p2:1085`) (CASEFOLD-002, 003, 7100: `no-change`/U for the kernel-side wording).
Inline/hash-in-dirent entries `.`/`..` (dot_state <= 1) skip the encrypted branch (`p2:1624`).

## 11. Pass 2: parent links, duplicates, counting

- Directory parents (`p2:1670-1692`): for an entry (`dot_state > 1`) naming an inode in `inode_dir_map`: `e2fsck_dir_info_get_parent` (error: PR_2_NO_DIRINFO fatal); a nonzero parent already recorded: PR_2_LINK_DIR (CLEAR, no P): yes: the entry is zeroed (`fix-discards-data`; first link wins); else `e2fsck_dir_info_set_parent(entry inode, this dir)` (`dirinfo.c:428-439`). `dir_info.parent` starts 0 from pass 1 (`p1:1992`, `dirinfo.c:196-197`), root's parent is set to root (`p2:173`).
- Duplicates (`p2:1694-1704`): per BLOCK only: `de_dict` is initialized for every block (`p2:1307-1312`); `dict_lookup` of the current entry: found: PR_2_REPORT_DUP_DIRENT (NONE), `e2fsck_rehash_dir_later(ino)` (creates `dirs_to_hash` if absent, `rh:57-63`), `dups_found++` (stops further lookups in this block). The compare is byte equality plus length (`dict_de_cmp`, `p2:337-352`) unless `cf_dir` (strict mode or `-E check_encoding`), then `ext2fs_casefold_cmp` (`dict_de_cf_cmp`, `p2:354-368`). Directories already in `dirs_to_hash` skip the lookup (`p2:1145-1147`). So duplicates in different blocks of one directory are NOT found in pass 2; they are found only if pass 3A rebuilds the directory for another reason (queued by pass 1 for an unindexed multi-block directory, a corrupt htree, `-D`, missing csum tail) (T). Case-only duplicates in a casefolded directory are not found in pass 2 unless `cf_dir`.
- Pass 3A (`rh:985-1124`, section 15) runs the real duplicate fix: PR_2_DUPLICATE_DIRENT (CLEAR; same name and same inode: entry dropped, `e2fsck_adjust_inode_count(ino, -1)`, `fix-discards-data` in the sense the entry is gone), then in an encrypted directory PR_2_NON_UNIQUE_FILE_NO_RENAME (CLEAR; drop, `rh:495-501`); otherwise PR_2_NON_UNIQUE_FILE (`PROMPT_NULL`: no question text, prompt string empty): rename with `mutate_name` (`~0`, `~1`, ... within the entry's padding, capped at 255) (`rh:503-532`): `fix-no-loss`. `-n`: duplicates found, nothing written (`rh:1072-1075`). Sort order is hash, minor hash, name (casefold compare when the directory is casefolded and `fs->encoding` set), so duplicates are adjacent (`rh:311-335`).
- Counting (`p2:1706-1710`): every live entry (including `.`, `..`) increments `inode_count[entry inode]` (`ext2fs_icount_increment`); `links > 1` bumps `fs_links_count`. Entries cleared by a fix are not counted. The counters saturate at 65500 on fetch/increment (`icount.c:74`, `549`, `564`, `609`): a count above 65500 reads 65500.
- Regular entries to the same inode, link counts, directory link counts: section 16.

## 12. Pass 2: htree (`dx_dir_info`, `check_dir_block` block classification, `parse_int_node`, final cross-checks `p2:206-279`)

Preconditions from pass 1 (`p1:3580-3587`, `p1:2772-2858 handle_htree`): a directory is an htree only if it has `EXT2_INDEX_FL` and `handle_htree` returns 0; otherwise the flag is cleared in the inode (and, via `p1:3717-3721`, a directory of `i_size / blocksize >= 3` blocks without INDEX_FL is queued for pass 3A: `!(ctx->lost_and_found == ino)`, only if `dirs_to_hash` exists, which needs `dir_index` and not `-n`, `p1:1248-1251`). `handle_htree` order: not a directory PR_1_HTREE_NODIR; no `dir_index` feature PR_1_HTREE_SET (any checksum setting, EXT4-VAL-HTREE-023, 002); root block unmapped/out of range/unreadable or `reserved_zero != 0 || info_length < 8` PR_1_HTREE_BADROOT; `hash_version` not 0, 1, 2 or 6 PR_1_HTREE_HASHV (so stored 3, 4, 5 and anything above 6 are refused, EXT4-CHK-HTREE-024); encrypted+casefolded dir (`ext4_hash_in_dirent(inode)`, flags) with hash_version != 6 PR_1_HTREE_NEEDS_SIPHASH; hash_version 6 on any other dir PR_1_HTREE_CANNOT_SIPHASH (EXT4-CHK-HTREE-024); `unused_flags & 1` PR_1_HTREE_INCOMPAT (EXT4-CHK-HTREE-024; bits 1-7 are never tested: HTREE-969); `indirect_levels > 3` PR_1_HTREE_DEPTH; `> ext2_dir_htree_level(fs)` (2 without `largedir`, 3 with) with `i_size`/`i_blocks` below a 2-level maximum: PR_1_HTREE_DEPTH. All PR_1 codes: FIX path clears INDEX_FL; pass 3A rebuilds if the directory has >= 3 blocks. `ctx->large_dirs++` when `indirect_levels > 2` or size needs the large-file feature (`p1:2853-2855`) and `p1:2159-2164` raises PR_2_FEATURE_LARGE_DIRS (FIX, P) setting `largedir` (EXT4-GRD-INODE-033; HTREE-008).

Pass 2 per block of an indexed directory (`dx_dir && dx_dir->numblocks`, `p2:1217-1269`):
- `db->blockcnt >= numblocks`: PR_2_UNEXPECTED_HTREE_BLOCK (CLEAR_HTREE): yes `clear_htree`, `numblocks = 0`; no `fatal_error` (`p2:1218-1229`).
- Block 0 (`DX_DIRBLOCK_ROOT`): `reserved_zero != 0 || info_length < 8 || indirect_levels >= ext2_dir_htree_level(fs)` (`>=`, so 2 without `largedir`, 3 with) PR_2_HTREE_BAD_ROOT (CLEAR_HTREE, P): yes: `clear_htree` (INDEX_FL cleared, inode added to `dirs_to_hash` only if that list exists), `numblocks = 0`. `hashversion := root->hash_version` (+3 when `hash_version <= TEA` and `s_flags & UNSIGNED_HASH`); `depth = indirect_levels + 1` (`p2:1239-1259`). Consequence for HTREE-006 / EXT4-GRD-HTREE-025: a three-level tree (`indirect_levels 2`) on a volume without `largedir` and under 2 GiB is flagged PR_2_HTREE_BAD_ROOT by this test (pass 1 does not raise `large_dirs` for `indirect_levels == 2`); the record's text that e2fsck accepts it is not what `p2:1246-1250` does. With `largedir` set, `2 >= 3` is false and it passes. `rh:804-875` writes `indirect_levels 2` whenever one and two levels do not suffice, without testing `largedir`.
- Other blocks: classified as interior only when `inode == 0 && rec_len == blocksize && name_len == 0 && limit == (blocksize - (8 + dx_csum_size)) / 8` (`p2:1260-1267`, `limit` read at `buf+8`); otherwise it stays a leaf (`DX_DIRBLOCK_LEAF`). `ext2fs_get_rec_len`'s 64 KiB mapping is applied here (`rec_len == fs->blocksize` after decode).
- Leaf entries: hash of each live entry: SIPHASH root: stored `EXT2_DIRENT_HASH(dirent)` for `dot_state > 1` (not recomputed, not verified); other versions `ext2fs_dirhash2(hashversion, name, name_len, fs->encoding, hash_flags, s_hash_seed, &hash, 0)` with `hash_flags = CASEFOLD_FL` if the inode had that flag when pass 1 added the dx info (`dx_dirinfo.c:76`) (`p2:1642-1661`). `dx_db->min_hash/max_hash` track extremes. The return value of `ext2fs_dirhash2` is not checked: on an error `hash` keeps its previous value (section 17).
- Interior nodes and the root are parsed after the entry loop (`p2:1744-1747`) by `parse_int_node` (`p2:635-767`): checksum failure first (root PR_2_HTREE_ROOT_CSUM_INVALID, node PR_2_HTREE_NODE_CSUM_INVALID, both CLEAR_HTREE, P; skipped if the directory is already queued); entries start at `buf+24+info_length` (root) or `buf+8`; `expect_limit = (blocksize - (csum_size + (ent - buf))) / 8` with `csum_size = 8` for metadata_csum; `limit != expect_limit` PR_2_HTREE_BAD_LIMIT; `count > expect_limit` PR_2_HTREE_BAD_COUNT (both CLEAR_HTREE, P; there is no test for `count == 0`, nor for `count > limit` when `limit` itself is fine since both equal `expect_limit`); per entry `i`: `hash = i ? ent[i].hash & ~1 : 0`; `blk = ent[i].block & 0x0FFFFFFF` (`EXT4_DX_BLOCK_MASK`; the high 4 bits are masked silently, HTREE-020); `blk >= numblocks` PR_2_HTREE_BADBLK (CLEAR_HTREE, no P; only the block number is in range-tested, so a hole inside `i_size` is not seen here, INV-HTREE-8081 goes through the dblist holes); `hash < prev_hash` (entries 1..count-1) PR_2_HTREE_HASH_ORDER (CLEAR_HTREE, P); the entry marks the target block `REFERENCED` (a second reference: `DUP_REF`), sets `parent`, `node_min_hash = hash`, `node_max_hash = next entry's hash & ~1` (last entry `0xfffffffe`, `FLAG_LAST`). On a `clear_and_exit` path: `clear_htree`, `numblocks = 0`, `e2fsck_rehash_dir_later`. A count of 1 (HTREE-2000) works: entry 0 gets `FIRST|LAST` and range `0 .. 0xfffffffe`. `info_length > 8` shifts the entry array and the expected limit (HTREE-021); the checksum code refuses `info_length != 8` (`csum:216`) so on metadata_csum the root fails its checksum instead (section 13).
- After the whole dblist (`p2:206-279`): for every indexed directory not queued and with `numblocks != 0`: block 0 gets `REFERENCED` (or `DUP_REF` if an entry already points at 0); `update_parents` propagates leaf and node min/max up; then per block `b`: `!(FIRST) && min_hash < node_min_hash` PR_2_HTREE_MIN_HASH; leaf whose `htree_depth` != `dx_dir->depth` PR_2_HTREE_BAD_DEPTH; `b != 0 && max_hash > node_max_hash` PR_2_HTREE_MAX_HASH; not `REFERENCED` PR_2_HTREE_NOTREF; else `DUP_REF` PR_2_HTREE_DUPREF; all PROMPT_NONE and each does `bad_dir++`; then `bad_dir && fix_problem(PR_2_HTREE_CLEAR)` (CLEAR_HTREE, no P: `-p` aborts): yes: `clear_htree` (INDEX_FL off, queue for 3A), `numblocks = 0`. Comparisons are strict, so a name hashing exactly at a range end is accepted (HTREE-015: a leaf holding the same hash as the next entry's hash passes; the `& ~1` mask drops the continuation bit); 0xFFFFFFFE (HTREE-959) is accepted as the last range; neither `ext2fs_dirhash` nor `rehash.c` remaps it (`dh:266` only `& ~1`; no `0xfffffffe` handling in `rh`). Every one of these ends in a rebuild: `fix-no-loss`, because pass 3A rereads all leaf blocks linearly.
- Unreferenced new leaf (HTREE-2301): `NOTREF` (and `MAX_HASH` for the same block since `node_max_hash` stays 0) then CLEAR: tree cleared; pass 3A fills `harray` from every leaf of the directory including the unreferenced one (`rh:120-231`), so its names survive; names present in both leaves become duplicates handled by `duplicate_search_and_fix` (section 11). `fix-no-loss`.
- INDEX_FL cleared with index blocks present (DIR-973, HTREE-7000, 7001): no `dx_dir_info` exists for the inode, so every block is a plain leaf; the index bytes in block 0 sit in the `..` slack; nothing reports (`not-detected`) as long as entry geometry and checksums hold. HTREE-7000 (tail on every block, checksums valid, `..` rec_len `blocksize - 24`): no problem. HTREE-7001 (a former dx_node block keeping `dx_countlimit` + `dx_tail`, no dirent tail, INDEX_FL clear, metadata_csum): `ext2fs_dir_block_csum_verify` finds no dirent tail (`NO_SPACE_FOR_CSUM`) then finds the count/limit (`rec_len == blocksize`, `name_len == 0`) and verifies the dx checksum, which passes; the block is a leaf with `de_csum_size = 12`, the fake entry `rec_len == blocksize` overruns `max_block_size` (`blocksize - 12`): PR_2_DIR_CORRUPTED; salvage rule 3 shortens it to `blocksize - 12` and `insert_dirent_tail` writes a tail over the last 12 bytes (`p2:856-883`, `1756-1766`): a repair with no name loss, exit status reports the fix. U for the unconfirmed block layouts.
- Encrypted+casefolded interior node (HTREE-940, 941): the classification test above expects the plain limit; a kernel node with one entry less stays a leaf: no `parse_int_node`; with metadata_csum the leaf then fails `rec_len == blocksize` against `max_block_size = blocksize - 12`: PR_2_DIR_CORRUPTED (rule 3 shortens); the blocks it indexed stay unreferenced: PR_2_HTREE_NOTREF, plus BAD_DEPTH, then PR_2_HTREE_CLEAR (rebuild, `fix-no-loss`). A plain-limit node as written by `rh:706-726` (`set_int_node` has no encrypted-casefold adjustment): accepted, the limit test uses the plain formula (`p2:693-696`): `no-change` (HTREE-941).
- Stored hashes in encrypted+casefolded directories (EXT4-VAL-CASEFOLD-006, 013, DIR-6016, INV-DIR-2350): in an htree they feed `min_hash`/`max_hash` of the leaf and are compared with the index ranges: a stored hash outside the leaf's range gives PR_2_HTREE_MIN_HASH / MAX_HASH (report) then PR_2_HTREE_CLEAR (fix; rebuild trusts the stored value: `rh:214-216` uses `EXT2_DIRENT_HASH` for extended entries, so the stored value is carried over). A stored hash that is wrong but inside the range, and any stored hash in a linear directory, is `not-detected`. e2fsck has no key and no lookup: no `-ENOENT`/fallback behaviour (CASEFOLD-035: a directory hashed under a different casefold gives hashes in ranges that disagree with `ext2fs_dirhash2` over the current table, so PR_2_HTREE_MIN_HASH/MAX_HASH and a rebuild, `fix-no-loss`, for the non-encrypted case).
- `readdir`-order / lookup-landing claims (HTREE-002..004 etc.) are kernel behaviour: e2fsck's counterpart is "classified, parsed, ranges consistent": `no-change`.
- HTREE-2001 (node at capacity, `count == limit`): `count > expect_limit` is false at equality: accepted. HTREE-003 root at capacity: same. HTREE-2300: with metadata_csum `expect_limit = (bs - (8 + 32))/8` for the root (123 at 1 KiB); a root with the plain `limit` (124): PR_2_HTREE_BAD_LIMIT, CLEAR_HTREE (`fix-no-loss`).

## 13. Pass 2: directory block checksums (`csum:192-450`, `p2:1095-1098`, `1272-1286`, `1818-1826`)

Verifier `ext2fs_dir_block_csum_verify` (`csum:438-450`): no metadata_csum: always 1. Else (a) `__get_dirent_tail` succeeds: verify `crc32c(seed, ino, i_generation, block up to tail)` against `det_checksum` (`csum:301-344`); (b) else `__get_dx_countlimit` succeeds: verify the dx checksum (`csum:366-422`: over seed, ino, generation, the block up to `count` entries, the 4 bytes of `dt_reserved`, a zero word); (c) else 0.
- `__get_dirent_tail` (`csum:254-293`): walks entries from the start with raw `rec_len` (`< 8` or `& 3` returns `EXT2_ET_DIR_CORRUPTED`, so `ext2fs_dirent_has_tail` is TRUE for a corrupt chain); must land exactly on `blocksize - 12`; then `det_reserved_zero1 == 0`, `det_rec_len == 12`, `det_reserved_name_len == 0xDE00` else `NO_SPACE_FOR_CSUM`.
- `__get_dx_countlimit` (`csum:192-235`): raw `rec_len == blocksize && name_len == 0` (count at 8); or `rec_len == 12` and the next entry's `rec_len == blocksize - 12` and `reserved_zero == 0` and `info_length == 8` (count at 32); else not found. `limit` and `count` above `(blocksize - offset) / 8` give `NO_SPACE_FOR_CSUM`; `ext2fs_dx_csum` also fails if `offset + limit*8 > blocksize - 8`.
- Raw `rec_len` (no 64 KiB mapping): on 65536-byte blocks the fake entry of an interior node reads `65535` (or 0), never equal to `blocksize`: `__get_dirent_tail` returns `DIR_CORRUPTED` (`65535 & 3`, or `< 8`), `__get_dx_countlimit` returns not-found, verify returns 0: `EXT2_ET_DIR_CSUM_INVALID`, `failed_csum = 1` for the interior node (DIR-940, DIR-941): PR_2_HTREE_NODE_CSUM_INVALID (CLEAR_HTREE, P), directory cleared and rebuilt in 3A (`fix-no-loss`; the check exists since the csum code of v1.43). The root block is unaffected: its `.` entry is 12 and its `..` entry is `65524`, so the count/limit lookup succeeds (`csum:209-218`). Without metadata_csum no verification happens and pass 2 accepts the node (the classification test uses the decoded `rec_len`, `p2:1260-1262`).
- Leaf without a tail (`is_leaf && failed_csum && !has_tail`, `p2:1272-1286`): `de_csum_size = 0`; queued already: `failed_csum = 0`; else PR_2_LEAF_NODE_MISSING_CSUM (FIX, P): yes: `e2fsck_rehash_dir_later`, `failed_csum = 0`; no: failed_csum stays and the ONLY_CSUM path may ask again. Pass 3A writes a tail in every block (`rh:599-603`, `647-650`). Applies to: a leaf with < 12 spare bytes (EXT4-VAL-CSUM-012), a leaf whose chain ends past `blocksize - 12`, a tail with wrong fields, and a dx node with `count == limit` and no room (its limit differs from the expected one so it is not a node: it is a leaf; a root with no room instead gets PR_2_HTREE_ROOT_CSUM_INVALID because `ext2fs_dx_csum` fails with `NO_SPACE_FOR_CSUM`). `-n`: nothing queued. `fix-no-loss`.
- Leaf passes all geometry checks but the stored checksum differs (`is_leaf && failed_csum && !dir_modified`, `p2:1818-1826`): PR_2_LEAF_NODE_ONLY_CSUM_INVALID (FIX, P): block rewritten with a correct checksum (`write_and_fix`): `fix-no-loss`. When geometry fixes already modified the block it is written with a fresh checksum without this question. An empty leaf of an indexed directory is a leaf block of `rec_len == blocksize - 12` + tail: verified normally (the kernel anomaly in EXT4-VAL-CSUM-012 does not exist here).
- A tail missing after a geometry fix: `metadata_csum && is_leaf && !inline && !has_tail` after `dir_modified`: `insert_dirent_tail` (`p2:856-883`): fits: tail added; `EXT2_ET_DIR_NO_SPACE_FOR_CSUM`: `e2fsck_rehash_dir_later` (`p2:1759-1766`).
- Writes use `ext2fs_write_dir_block4` -> `ext2fs_dir_block_csum_set` (`csum:452-466`): returns `EXT2_ET_DIR_NO_SPACE_FOR_CSUM` unless IGNORE_CSUM_ERRORS (pass 2 sets the flag while the directory is queued for rehash, `p2:1769-1773`).
- CSUM-001 (no checksum features): `dx_csum_size = de_csum_size = 0`, no verification (`p2:1095`, `csum:441`). EXT4-VAL-CSUM-011: node limit minus the 8-byte tail (section 12). HTREE-6051: `dt_reserved` is covered by the checksum as read (`csum:402`) but its value is never tested; `e2fsck -fD` writes zero (`rh:669`, memset): `no-change`. INV-DIR-020/021/011: the codes above. INV-DIR-2000-type structure `.`/`..` for the htree root (INV-HTREE-2000): a root whose `.` is not 12 or `..` is not `blocksize - 12` fails the csum lookups (`csum:209-213`), and fails the entry tests only if the lengths are invalid; PR_2_DIR_CORRUPTED / salvage per section 7.
- Seeds and primitives (library, read for completeness): `ext2fs_init_csum_seed` (`csum:33-41`): `csum_seed` feature: `s_checksum_seed`; else metadata_csum or ea_inode: `crc32c(~0, s_uuid)`; called at open (`openfs.c:389`). `ext2fs_verify_csum_type` returns 1 when metadata_csum is off (`csum:75-81`) and `s_checksum_type == 1` otherwise; failure at open is `EXT2_ET_UNKNOWN_CSUM` (`openfs.c:241-244`); superblock checksum `crc32c(~0, sb up to s_checksum)` (`csum:83-107`), failure `EXT2_ET_SB_CSUM_INVALID` after 3 retries (`openfs.c:245-249`); inode checksum `crc32c(seed, ino, generation, whole inode)` with lo/hi split decided by `inode_size > 128 && i_extra_isize >= EXT4_INODE_CSUM_HI_EXTRA_END` (`csum:621-692`, no `s_creator_os` test: CSUM-029 for the verifier; an all-zero inode verifies); group descriptor crc16/crc32c (`csum:716-794`).

## 14. Pass 2: `e2fsck_process_bad_inode` (`p2:1981-2121`; runs from a directory entry for inodes in `inode_bad_map`, and from pass 4 for unattached inodes)

Pass 1 marks an inode bad (`mark_inode_bad`) for: nonzero `i_faddr`/Hurd frag/fsize, directory with `i_size_high` without `largedir`, `l_i_file_acl_high` without 64bit, `l_i_blocks_hi` without huge_file (`p1:1939-1950`), and an inode whose type check failed (symlink `e2fsck_pass1_check_symlink` false, device/fifo/socket check false, unknown type) (`p1:2011-2040`). Sequence (`p2:2008-2114`): PR_2_BAD_MODE / PR_2_BAD_CHAR_DEV / BAD_BLOCK_DEV / BAD_FIFO / BAD_SOCKET / PR_2_INVALID_SYMLINK (all CLEAR, no P): yes: `deallocate_inode` (`p2:1882-1964`: frees blocks via block iterate, EA block refcount, inode bitmap, clears the inode, `e2fsck_clear_inode`) and the entry is cleared: `fix-discards-data`. Then, each individually fixed: PR_2_FADDR_ZERO, PR_2_FILE_ACL_ZERO (acl without xattr feature), Hurd frag/fsize, PR_2_BLOCKS_HI_ZERO, PR_2_I_FILE_ACL_HI_ZERO, PR_2_FILE_ACL_BAD (out of range), PR_2_DIR_SIZE_HIGH_ZERO (`i_size_high && !largedir && i_blocks < 1 << (29 - blocksize bits) && directory`): value zeroed (`fix-no-loss` for the field; for DIR_SIZE_HIGH_ZERO the size changes). All CLEAR, no P except PR_2_I_FILE_ACL_HI_ZERO (P). Not-largedir directories with `i_size_high` and a large `i_blocks` are not touched here (HTREE-008 form with largedir set is simply not marked bad).
Symlink checks (`p1:176-258`) relevant to the inputs (each failing check marks the inode bad; the pass 2 consequence is PR_2_INVALID_SYMLINK + `deallocate_inode`, `fix-discards-data`; the symlink's name is dropped and its data block freed):
- reject: `i_size_high != 0`, `i_size == 0`, `INDEX_FL` set (`p1:182-184`);
- inline data: reject if `EXTENTS_FL` also set, if `ext2fs_inline_data_size` fails, or `i_size != inline size` (`p1:186-197`);
- fast (`ext2fs_is_fast_symlink`: symlink, `0 < size < 60`, `symlink.c:208-212`): reject if `EXTENTS_FL`; target buffer = `i_block` (60 bytes);
- slow: extent-mapped: handle must have exactly 1 entry at depth 0 whose extent has `e_lblk == 0` and `e_len == 1`; block-mapped: `i_block[1..14]` must be 0; the block must be inside the volume; read one block; buffer = block;
- length: encrypted symlink `len = le16(first 2 bytes) + 2` else `strnlen(buf, buflen)`; `len >= buflen` reject (so a 60-byte fast and a blocksize-byte slow target without NUL are rejected: SYMLINK-317, EXT4-VAL-SYMLINK-005's blocksize-1 limit passes); `len != i_size` reject.
Results by record: EXT4-VAL-SYMLINK-001, 002 (59 bytes, `len 59 < 60`) pass; 003 (60-byte slow, `i_size == 60` is not fast) pass; 004, 005, 006 pass when single-block shapes hold; 007, 008 (fast with xattr block): the fast test is by size, not by `i_blocks`, so pass in pass 1/2; but `ext2fs_inode_has_valid_blocks2` (`valid_blk.c:27-64`) used by `deallocate_inode` and pass 1 block iteration decides by `i_file_acl`: with `i_file_acl != 0` and `i_size >= 60` returns 1, else `i_size > 4 && i_block[1] == 0` returns 1, else 0 (`valid_blk.c:48-54`) (SYMLINK-7040: with `i_size >= 60` and an xattr block (`i_file_acl != 0`) the helper returns 1 for an inline-data symlink, because the symlink branch returns before the inline-flag test at `valid_blk.c:61`; `deallocate_inode` (`p2:1923-1927`) calls the helper first and tests `EXT4_INLINE_DATA_FL` second, so it would iterate the inline bytes as block pointers only on that path if reached; U for every other `ext2fs_inode_has_valid_blocks2` caller (pass 1 block iteration, 1B, resize2fs): not traced; pass 1 tests the inline flag before the symlink-type check, `p1:2016-2018`, `p1:186-197`); 009, 010, 011, 318 (inline data symlink): inline branch above (`i_size == inline size`); 009 passes if sizes agree; EXT4-GRD-SYMLINK-018 (size must equal target length, at least 1): PR_2_INVALID_SYMLINK; INV-LINKS-002 (block 0 inside the volume): the `blk < s_first_data_block || blk >= blocks_count` test, then read error; INV-LINKS-8180 (single extent length 1 depth 0): same function, PR_2_INVALID_SYMLINK; the extra PR_1_TOOBIG_SYMLINK is raised in `process_block` (`p1:3858-3859`) for a block-mapped symlink with `blockcnt > 0` (CLEAR via latch PR_LATCH_TOOBIG, deallocates the extra block mapping, pass 1). EXT4-DMG-LINK-004 fast symlink with EXTENTS_FL: `p1:1974-1981` PR_1_FAST_SYMLINK_EXTENT_FL (FIX): clears the flag: `fix-no-loss`; the inode then passes the fast check. INV-LINKS-006 (orphan fast symlink with nonzero count): orphan processing is not in this unit (`sup` release_orphan_inodes): not covered.

## 15. Pass 3 and pass 3A

- `e2fsck_pass3` (`p3:53-150`): `check_root`: root in `inode_used_map` but not in `inode_dir_map`: PR_3_ROOT_NOT_DIR_ABORT (fatal): `abort`; root not allocated: PR_3_NO_ROOT_INODE (ALLOCATE); declined: PR_3_NO_ROOT_INODE_ABORT (`abort`); yes: a new root (mode 040755, one block, links 2) is created (`p3:181-272`). Then every directory in `dir_info` order: `check_directory`.
- `check_directory` (`p3:291-385`): walk `dir_info.parent` upward marking `inode_done_map`; stop at a marked inode (root is pre-marked, `p3:92`). `!parent` (never named by a directory entry in pass 2, parent 0): PR_3_UNCONNECTED_DIR (CONNECT, no P); `parent` seen before in the loop-detect pass (`> 2048` steps or a revisit): PR_3_LOOPED_DIR (CONNECT). Yes: `e2fsck_reconnect_file` links it in `lost+found` as `#<ino>` and `fix_dotdot` rewrites its `..` (`fix-no-loss`: the directory and its subtree are kept, a name is invented); no: stays unattached, `unmark_valid`. After the walk: `dotdot != parent` (`p3:380-383`): PR_3_BAD_DOT_DOT (FIX, no P): `fix_dotdot` iterates the directory with `DIRENT_FLAG_INCLUDE_EMPTY`, finds the entry named `..` (even with inode 0), adjusts counts (`e2fsck_adjust_inode_count` -1 on the old target, +1 on the new, which also edits on-disk `i_links_count`, `p3:651-688`), writes the parent; `fix-no-loss`. This runs for the root too: root `..` must equal the root's recorded parent (itself) (EXT4-VAL-DIR-013, INV-DIR-009); LINK-995 (`..` still names the old parent): `dotdot (a) != parent (b)`: PR_3_BAD_DOT_DOT. After the fix pass 4 compares counts again: the final state U (depends on stored counts).
- A `..` entry zeroed in pass 2 for an illegal number is still repaired here (empty entries are included, `p3:761`).
- `e2fsck_get_lost_and_found(ctx, 1)` is called unless `-n` (`E2F_OPT_READONLY`, `p3:116-117`): `ext2fs_lookup(root, "lost+found")`; found: inline data PR_3_LPF_INLINE_DATA or encrypted PR_3_LPF_ENCRYPTED (CLEAR; unlink then recreate); `ext2fs_check_directory == 0` accepted; not a directory: PR_3_LPF_NOTDIR (UNLINK): `ext2fs_unlink`, `e2fsck_dir_info_set_parent(ino, 0)`, `e2fsck_adjust_inode_count(ino, -1)` (decrements both counters and the on-disk count; for a file with count 1 the disk count becomes 0); a directory in that role forces a restart (`E2F_FLAG_RESTART`, `p3:468-469`). Then (also when missing: DIR-2301) PR_3_NO_LF_DIR (CREATE, P): `ext2fs_new_block2` from the found map, `ext2fs_new_inode(root, 040700, inode_used_map)`, inode mode 040700 one block with `i_block[0]` = the block (block-mapped: no extents flag is set, `p3:530-538`), a new empty directory block (`ext2fs_new_dir_block`, entries typed when filetype), `ext2fs_link(root, "lost+found", ino, EXT2_FT_DIR | EXPAND)`, root link count +1, counts for the new inode stored as 2 (`p3:581-590`). DIR-025 form: block-mapped, mode 0700, links 2, size one block (T). `-n`: nothing is created here; later `e2fsck_reconnect_file` finds no `lost_and_found`: PR_3_NO_LPF (NONE) and the inode stays unattached (`report-only`). A `lost+found` that is a regular file (DIR-6101): the old inode gets its name unlinked and its count decremented; the new directory takes a NEW inode number (inode 11 is still in `inode_used_map`, so `ext2fs_new_inode` picks the next free one, 12 or later); the old file, now counted 0 against stored 0: `link_counted == 0` in pass 4 (section 16): zero-length regular inodes are offered clearing, otherwise reconnected as `#11` in the new `lost+found` (`fix-no-loss` if it has blocks; `fix-discards-data` if it has no blocks and no EA, PR_4_ZERO_LEN_INODE).
- Rehash trigger list `dirs_to_hash` (section 11, 12) and `-D`; `e2fsck_rehash_directories` (`rh:1126-1204`) prints PR_3A_PASS_HEADER once, then per directory `e2fsck_rehash_dir`; an error: PR_3A_OPTIMIZE_DIR_ERR (NONE, message only; the directory is left as it was or partly written). `e2fsck_rehash_dir` (`rh:985-1124`): inline directories return at once; `fd.compress = 1` (compact linear rebuild, INDEX_FL cleared) if `dir_index` is off or `i_size/blocksize < 2`, or if the entries total less than `blocksize - 24` (`rh:1045-1050`); blocks are read with the checksum flag ignored (`rh:149-154`); each block's entries are validated with an own copy of the geometry test (`rh:166-181`; failure returns `EXT2_ET_DIR_CORRUPTED` and aborts the rebuild); `name_len == 0` on a live entry aborts too; entries are sorted, duplicates handled (section 11), `E2F_OPT_NO` stops before writing (`rh:1072-1075`); `copy_dir_entries` repacks with the 20% slack default (`indexed_dir_slack_percentage`), writes a tail in each block under metadata_csum; `calculate_tree` builds root (+ interior nodes; limit = `(blocksize - (32+csum))/8` for the root, `(blocksize - (8+csum))/8` for nodes, no encrypted-casefold adjustment), `root->hash_version = s_def_hash_version` (unsigned variants are NOT stored, the `+3` is local), `SIPHASH` for encrypted+casefolded, `info_length = 8`, `unused_flags = 0`, `dt_reserved` 0 (`rh:656-726`); `write_directory` expands/truncates blocks. Result is `fix-no-loss` apart from the duplicate handling; `fill_dir_block` carries the stored hash for encrypted+casefolded entries and calls `ext2fs_dirhash2` otherwise, aborting the directory on a non-zero return (section 17).
- Other `p3` problem codes (`PR_3_LPF_NO_SPACE`, `PR_3_CANT_EXPAND_LPF`, `PR_3_CANT_RECONNECT`, `PR_3_ERR_LPF_*`) are allocation/IO errors, not input-record outcomes.
- ENOSPC for `lost+found`: `PR_3_LPF_NO_SPACE`/`NO_SPACE_TO_RECOVER`: U for any record.

## 16. Pass 4 (`p4:153-318`)

For each inode `1..s_inodes_count`, skipping the project quota inode, the orphan file inode, the bad-blocks inode and `1 < ino < s_first_ino` other than root (`p4:212-215`), and inodes not in `inode_used_map`, in the imagic or bad-block maps: `link_count = icount(inode_link_info)` (stored `i_links_count`, 0 if the stored value was 0), `link_counted = icount(inode_count)` (pass 2 entries); both fetched through `icount_16_xlate` so each reads at most 65500 (`icount.c:529-551`).
- `link_counted == 0` (`p4:240-252`): `e2fsck_process_bad_inode(ctx, 0, ino, buf)` (section 14, deallocates a bad inode: `fix-discards-data`); then `disconnect_inode`: no blocks, no EA magic, regular or directory: PR_4_ZERO_LEN_INODE (CLEAR, P, N): yes: inode cleared and bitmaps fixed (`fix-discards-data`: a zero-length file is removed); else PR_4_UNATTACHED_INODE (CONNECT, no P): yes: `e2fsck_reconnect_file` (`#<ino>` into `lost+found`, count +1) `fix-no-loss`; no: skip further checks (`unmark_valid`, return 1). Aborting `-p`: PR_4_UNATTACHED_INODE is not P, `preenhalt`.
- Directory with `link_counted > EXT2_LINK_MAX (65000)`: if `dir_nlink` is off PR_4_DIR_NLINK_FEATURE (FIX, no P) sets the feature; then `link_counted := 1` (`p4:253-262`). A directory with 1 stored and > 65000 counted therefore compares equal: no count problem; the feature bit is added if missing (LINK-6007: `fix-no-loss`; the feature set is the only change).
- `link_counted != link_count` (`p4:263-302`): inode read; `link_count != i_links_count && !isdir && i_links_count <= 65000`: PR_4_INCONSISTENT_COUNT (internal-error text, no code branch change). Then: `isdir && link_counted > 1 && (INDEX_FL) && link_count == 1`: only if not `-n`: PR_4_DIR_OVERFLOW_REF_COUNT (FIX, P) sets the exact count (`fix-no-loss`; LINK-007; under `-n` silent, no problem, no `unmark_valid`); everything else PR_4_BAD_REF_COUNT (FIX, P): `i_links_count := link_counted` (`fix-no-loss`; the stored count changes, the data stays). A directory without INDEX_FL stored with 1 and counted 2 gets PR_4_BAD_REF_COUNT instead (LINK-007 variant). LINK-006 (stored 1 on a directory counted above 65000): `link_counted` becomes 1, equals the stored 1, no problem; stored 1 is not accepted as a distinct "overflow" state in any other case (an empty directory counts 2, so stored 1 differs).
- Regular files: stored 65100 counted 65100 equal (LINK-003; both under the 65500 cap). Stored 65535 and 65535 entries: both read 65500, equal (no change though real count differs). A wrapped stored 1 with 65537 entries: counted reads 65500, stored 1: PR_4_BAD_REF_COUNT sets `i_links_count = 65500` (LINK-6017, INV-LINKS-8141). Stored 0 (65536 entries): section 9.
- Directory counts: `.` counts the directory itself, `..` counts the parent, so a directory with `n` subdirectories counts `2 + n` (EXT4-VAL-LINK-002, INV-LINKS-010); hard-linked regular file: counted per entry (LINK-001).
- INV-LINKS-8082/8121 (unattached, connectivity): PR_4_UNATTACHED_INODE, PR_3_UNCONNECTED_DIR/LOOPED_DIR as above; INV-LINKS-8121's PR_2_LINK_DIR, PR_2_LINK_DOT in section 8/11; PR_2_LINK_ROOT (INV-LINKS-8140) in section 9.
- EA inode accounting (`check_ea_inode`, `p4:98-151`): not in the inputs; PR_4_EA_INODE_REF_COUNT, PR_4_EA_INODE_SPURIOUS_FLAG exist.

## 17. Hash and casefold library behaviour (libext2fs, used by passes 2 and 3A)

- `ext2fs_dirhash` (`dh:199-270`): versions 0 legacy, 1 half_md4, 2 tea and their unsigned forms 3, 4, 5 (`+3` applied by callers when `s_flags & EXT2_FLAGS_UNSIGNED_HASH`; neither signedness flag set means signed); seed: `s_hash_seed` words used only if any is nonzero, else the fixed constants `0x67452301 0xefcdab89 0x98badcfe 0x10325476` (`dh:211-225`) (EXT4-VAL-HTREE-020, 019); half_md4 consumes 32-byte chunks (`len -= 32`), tea 16-byte chunks (`len -= 16`) with `str2hashbuf` padding the last chunk from the remaining length (`dh:238-261`, `148-179`) (HTREE-016); result `hash & ~1`; any other version returns `EXT2_ET_DIRHASH_UNSUPP` with `*ret_hash = 0`. Siphash (6) is not computed by e2fsck.
- `PR_0_DIRHASH_HINT` (`sup:856-871`): `dir_index` on and neither signedness flag set: FIX sets SIGNED (if `char` is signed) or UNSIGNED; not asked under `-n`/read-only. Pass 2/3A use the flags as found (HTREE-010; EXT4-VAL-HTREE-020). `s_def_hash_version` is read only by `rehash.c` (`rh:160`, `472`, `689`); an out-of-range value is not checked anywhere in passes 2-5 (INV-HTREE-019 `not-detected`; a bad value makes `ext2fs_dirhash` fail only when a directory is rebuilt).
- `ext2fs_dirhash2` (`dh:278-307`): with `len != 0`, `charset` and `CASEFOLD_FL`: `charset->ops->casefold(name, len, buff[PATH_MAX], PATH_MAX)` (4096-byte buffer, so no 255-byte fold limit: CASEFOLD-024, 2002 hold for any fold, `-ENAMETOOLONG` only past 4096); a result of `-EINVAL` falls back to hashing the raw bytes (`opaque_seq`); any other negative result is returned with `*ret_hash` untouched. `utf8_casefold` (`nls:892-921`): `utf8ncursor` fails (first byte is a continuation byte, or no table) -> `invalid_seq` -> `-EINVAL` (raw hash); an invalid sequence reached after the cursor started (`utf8byte` returns -1) breaks the loop and falls to the end: `-ENAMETOOLONG` (not `-EINVAL`). Pass 2 ignores the return value (`hash` keeps the previous entry's value); `fill_dir_block` treats any nonzero return as an error and aborts the directory rebuild (PR_3A_OPTIMIZE_DIR_ERR). So EXT4-VAL-CASEFOLD-003 in an htree rebuild path: a name with a lone continuation byte first hashes raw; a name with an invalid sequence mid-string aborts 3A for that directory.
- `ext2fs_casefold_cmp` (`nls:944-968`): returns -1 if either cursor fails to start or either side hits an invalid byte; otherwise compares the folded byte streams; `dict_de_cf_cmp` and `name_cf_cmp` use it, so invalid names compare "less than" everything in strict/check_encoding mode and in 3A sorting (ordering inconsistencies: U for the resulting dedupe).
- Fold data: `utf8nfdicf(maxage 12.1.0)` = NFD + Default_Ignorable removal + full casefold (`nls:864-890` comment, 881-890). Hangul syllables U+AC00..U+D7A3 are decomposed algorithmically in `utf8nlookup` (`nls:462-463`, `utf8hangul` `352-387`), so NFC/jamo spellings fold to the same byte stream (CASEFOLD-025, 008). Canonically equivalent and Default_Ignorable-different spellings compare equal under `casefold_cmp`; used only when `cf_dir` (pass 2) or in 3A (dedupe) (CASEFOLD-008, 2003 four-byte sequences handled by the trie: any 4-byte well-formed sequence resolves).
- Table loading: `openfs.c:537-538` `fs->encoding = ext2fs_load_nls_table(s_encoding)` returns the UTF-8 12.1 table for `s_encoding == EXT4_ENC_UTF8_12_1 (1)`, NULL otherwise (`nls:981-987`); `unix:1853-1857`: casefold feature with no table: "unsupported encoding", `get_newer` -> `fatal_error("Get a newer version of e2fsck!")` (`unix:1716-1717`): `abort` before pass 1 (EXT4-CHK-SUPER-022; EXT4-VAL-CASEFOLD-001 with value 1 loads).
- INV-HTREE-020/021 (casefold flag on a non-directory / without the feature): PR_1_CASEFOLD_NONDIR / PR_1_CASEFOLD_FEATURE (`p1:1545-1552`), flag cleared: `fix-no-loss`, pass 1.

## 18. Not checked / used as is

| Field or property | Where used | Pointer |
|---|---|---|
| `bg_itable_unused` value vs table content | only compared to a directory entry's inode (section 9) and to `bg_free_inodes_count`/`ipg` in pass 0; pass 5 never recomputes it, `set_gdt_csum` rewrites it at exit | `p2:1551-1591`, `sup:1191-1200`, `csum:823-869` |
| INODE_ZEROED | never read | no reference outside `p5:738-740` |
| `s_overhead_clusters` | never read | grep `e2fsck/*.c`, `lib/ext2fs/*.c`: only `swapfs.c:123` |
| Directory free space / slack sufficiency | no check | EXT4-GRD-DIR-016 |
| Entry order, name sorting in linear directories | not checked | DIR-021 |
| `i_size` of a block directory vs blocks | pass 1 only (`p1:3621-3683`): `size & (blocksize-1)` (5), `nblock > last_block+1` (1), `nblock < last_block+1` and difference `> s_prealloc_dir_blocks` (2): PR_1_BAD_I_SIZE (FIX): sets size from the mapped blocks | DIR-2303, INV-DIR-8060 |
| Directory block that is a hole inside `i_size` | pass 2 `allocate_dir_block` (section 6); extent directories first get PR_1_COLLAPSE_DBLOCK (`p1:3205-3237`, FIX, closes the gap by moving the logical block down); a trailing hole is shortened by PR_1_BAD_I_SIZE bad_size 1; a directory with no block: PR_1_ZERO_LENGTH_DIR (`p1:3589-3596`, CLEAR: inode cleared, `fix-discards-data`) | INV-DIR-8060, INV-HTREE-8081 |
| ext4_dir_entry_hash value of entries | read only for hash ranges (section 12) and by 3A | `p2:1648`, `rh:214-216` |
| `dx_root_info.unused_flags` bits 1-7, `dt_reserved`, `s_encoding_flags` bit 1, entry `name_len` high byte on a no-filetype volume (taken as file type) | as above | HTREE-969, 6051, CASEFOLD-003 |
| `hash_version`/`indirect_levels` beyond pass 1/2 tests | as section 12 | |
| `s_first_ino` lower-bound/`s_inodes_per_group` minimum | `sup` `check_super_value`, not read | ALLOC-3400, 3801, 4142 |
| Block bitmap bits of a BLOCK_UNINIT group on disk | never read (when descriptor csum valid) and never compared: stale bytes survive until the group's bitmap is rewritten | ALLOC-4001, 3800, section 1 |
| Inode checksum, extent block checksum, EA block checksum, MMP checksum handling | pass 1 / super (`ext2fs_inode_csum_verify` `csum:651-692`, `ext2fs_extent_block_csum_verify` `csum:502-522`, `ext2fs_ext_attr_block_csum_verify` `csum:148-163`, `ext2fs_mmp_csum_verify` `csum:50-60`): primitives read, the callers are outside passes 2-5 | EXT4-VAL-CSUM-007..015, 019, 020 |

## 19. Index: record ID -> section

Format: `ID -> sections: effect for the check unit`. `not covered` = the code read for this unit does not settle it (reason given).

EXT4-ALLOC-001 -> 2: found vs bitmap, `-` bit means free, marked-but-unused PR_5_BLOCK_UNUSED / used-unmarked PR_5_BLOCK_USED, fix-no-loss
EXT4-ALLOC-001 -> 2, 4: cluster stepping, bit n = cluster n
EXT4-ALLOC-001 -> 4: last-group padding, PR_5_BLOCK_BMAP_PADDING if clear
EXT4-ALLOC-001 -> 1, 4: no tail, no padding test
EXT4-ALLOC-001 -> 1, 2: UNINIT bitmap synthesized in e2fsck (not read from disk)
EXT4-ALLOC-013 -> 1, 5: descriptor count compared to synthesized count, PR_5_FREE_BLOCK_COUNT_GROUP
EXT4-ALLOC-001 -> 1, 2: PR_5_BLOCK_USED + PR_5_BLOCK_UNINIT when the group hosts used blocks beyond base metadata
EXT4-ALLOC-001 -> not covered: PR_0_BB_UNINIT_LAST at `sup:1182-1189` (pass 0), pointer in 2
EXT4-ALLOC-009 -> 1, 3: bit n = inode n+1, used map vs bitmap
EXT4-ALLOC-009 -> 1, 4: inode tail bytes `ipg/8..` must be 0xFF else PR_5_INODE_BMAP_PADDING
EXT4-VAL-GROUP-004 -> 9, 18: only a directory entry naming an inode `>= first_unused_inode` is reported (PR_2_INOREF_IN_UNUSED); nothing else uses the field
EXT4-ALLOC-009 -> 9, 18: nothing to skip, nothing checked
EXT4-ALLOC-013 -> 5: PR_5_FREE_BLOCK_COUNT_GROUP
EXT4-ALLOC-013 -> 5: PR_5_FREE_INODE_COUNT_GROUP
EXT4-ALLOC-013 -> 5: PR_5_FREE_DIR_COUNT_GROUP
EXT4-ALLOC-013 -> 5: `EXT2FS_C2B` conversion of the cluster total before comparing with the superblock
EXT4-ALLOC-013 -> 5: hi word joined only with 64bit
EXT4-ALLOC-013 -> 5: PR_5_FREE_BLOCK_COUNT / PR_5_FREE_INODE_COUNT, silent under -p, no unmark under -n
EXT4-ALLOC-013 -> 18: never read by e2fsck/libext2fs
EXT4-ALLOC-001 -> 1, 2, 3: flags honoured as stored; the last-group rule is pass 0
EXT4-ALLOC-001 -> 1, 4: tail bytes not 0xFF -> PR_5_BLOCK_BMAP_PADDING
EXT4-ALLOC-009 -> 4: inode tail test is from `ipg/8`, not from `blocks_per_group`; only a tail beyond `blocks_per_group/8` inside the block exists on small-group geometries
EXT4-ALLOC-013 -> 5: PR_5_FREE_BLOCK_COUNT and PR_5_FREE_INODE_COUNT, fix-no-loss, silent under -p
EXT4-VAL-GROUP-001 -> 1: no gdt csum: both bitmaps read, flags/itable_unused ignored by the loader; PR_0_GDT_UNINIT in pass 0 if set
EXT4-ALLOC-001 -> 1, 5: `alloc_sb.c`/`closefs.c` meta_bg marks, no reserved GDT
EXT4-ALLOC-013 -> 1: cluster-granular marks, shared clusters counted once
EXT4-ALLOC-009 -> 3: reserved inodes always in the used map; clear bit -> PR_5_INODE_USED
EXT4-ALLOC-009 -> 18: INODE_ZEROED never read
EXT4-BIGALLOC-001 -> 2, 4: `end = B2C(blocks_count-1)` rounds up
a removed case -> 5: PR_5_FREE_BLOCK_COUNT_GROUP rewrites the descriptor to the bitmap's count
EXT4-VAL-GROUP-002 -> 3, 4: 8 inodes, tail test from byte 1; limits at open U (4)
EXT4-VAL-GROUP-004 -> 1, 3, 5: INODE_UNINIT bitmap not read, checksum skipped, stale bytes stay
EXT4-VAL-GROUP-003 -> 4: group of 8 accepted at open (`openfs.c:395`); tail test from byte 1
EXT4-ALLOC-013 -> 2, 5: no problem
EXT4-ALLOC-001 -> 1, 5, 18: block bitmap of a valid-csum BLOCK_UNINIT group not read, csum not compared
EXT4-VAL-GROUP-003 -> 4: same tail test, 256 bits real
EXT4-VAL-GROUP-003 -> 4: bound at open is 8; the other bounds not read (`sup`), U
EXT4-ALLOC-013 -> 18: `s_overhead_clusters` never read by e2fsck: no report
EXT4-VAL-CASEFOLD-001 -> 17: table for encoding 1 loaded at open
EXT4-VAL-CASEFOLD-001 -> 10: bit 0 enables the name-encoding test in pass 2 (`p2:1085`)
EXT4-VAL-CASEFOLD-001 -> 10: bit 1 never read by e2fsck: no effect
EXT4-VAL-CASEFOLD-003 -> 10, 12: casefold flag chooses `cf_dir` and the hash flag
EXT4-VAL-CASEFOLD-002 -> 12, 17: hash over the folded name for the index ranges
EXT4-VAL-CASEFOLD-011 -> 10, 17: default `not-detected`; `-E check_encoding` or strict: PR_2_BAD_ENCODED_NAME, bytes from first invalid position become `.`
EXT4-VAL-CASEFOLD-003 -> 11, 17: byte compare in pass 2 unless `cf_dir`; casefold compare in 3A
EXT4-VAL-CASEFOLD-012 -> 10, 17: unassigned code points are valid UTF-8 for the table
EXT4-VAL-CASEFOLD-004 -> 7, 12: hash read after the name; length enters the geometry test
EXT4-VAL-CASEFOLD-005 -> 12: root hash_version 6, stored hashes used for the ranges
EXT4-VAL-CASEFOLD-009 -> 17: 4096-byte fold buffer; no 255-byte limit in e2fsck
EXT4-VAL-CASEFOLD-006 -> 17: Hangul decomposition in the trie lookup
EXT4-VAL-CASEFOLD-007 -> 12: e2fsck rehashes with its own fold; ranges compared; no lookup fallback exists (U for kernel-side wording)
EXT4-VAL-CASEFOLD-008 -> 7: rec_len 272 meets `dir_rec_len(255, extended)` exactly
EXT4-VAL-CASEFOLD-009 -> 17: any fold length (buffer 4096)
EXT4-VAL-CASEFOLD-010 -> 17: 4-byte sequences valid; duplicates need `cf_dir` or 3A
EXT4-VAL-CASEFOLD-004 -> 7: rec_len 32 passes, 24 corrupts
EXT4-SB-053 -> 10: only bit 0 read; other bits ignored
EXT4-VAL-CSUM-001 -> 13: no verification without metadata_csum
EXT4-VAL-CSUM-002 -> not covered: group descriptor crc16/crc32c verify is `csum:786-794`, pass 0 caller `sup:1157-1167`; gate for UNINIT reads traced in 1
EXT4-VAL-CSUM-003 -> not covered: same (64-byte descriptor covered by `size = EXT2_DESC_SIZE`, `csum:716-770`)
EXT4-VAL-CSUM-004 -> not covered: same (metadata_csum branch `csum:737-757`)
EXT4-CSUM-005 -> 5: 16 bits only when `EXT2_DESC_SIZE < ..._HI_END`
a removed case -> 5: 32 bits with hi field when descriptor is large enough
a removed case -> 13: `ext2fs_verify_csum_type`; the caller is open (not pass 2-5)
EXT4-CSUM-008 -> 13: superblock checksum verify `csum:83-107`, open caller; not pass 2-5
EXT4-VAL-CSUM-005 -> 13: seed from UUID
EXT4-VAL-CSUM-006 -> 13: seed from `s_checksum_seed` when the feature is set
EXT4-VAL-CSUM-006 -> 13: stored seed used; all csums use `fs->csum_seed`
EXT4-VAL-CSUM-007 -> 13, 18: verify logic traced; caller pass 1, not covered
EXT4-VAL-CSUM-008 -> 13, 18: same
EXT4-VAL-CSUM-009 -> 13, 18: same
EXT4-CSUM-015 -> 13, 18: primitive only
EXT4-VAL-CSUM-010 -> 12, 13: dx tail position and limit
EXT4-VAL-CSUM-011 -> 13: PR_2_LEAF_NODE_MISSING_CSUM -> pass 3A rebuild, fix-no-loss
EXT4-VAL-CSUM-012 -> 13, 18: primitive only
a removed case -> 13, 18: primitive only
a removed case -> 1, 5: UNINIT group skipped in read and in checksum compare
a removed case -> 1, 5: same for inode bitmap
EXT4-CSUM-022 -> 13: no creator-OS test in `ext2fs_inode_csum_verify`
EXT4-VAL-CSUM-014 -> not covered: PR_0_CSUM_SEED_WITHOUT_META_CSUM `sup:1068-1075` (pass 0): FIX clears feature and zeroes seed; seed derivation `csum:33-41` read
a removed case -> not covered: `check_backup_super_block` `sup:1411-1477` compares features, counts, UUID of the FIRST backup only and never its `s_checksum`: `not-detected` (pass 0/exit, outside)
EXT4-VAL-CSUM-008 -> 13: inode seed construction `csum:621-649`
EXT4-CSUM-024 -> 13: type byte ignored without metadata_csum
EXT4-VAL-CSUM-013 -> 13: seed from UUID when the feature is off, field ignored
EXT4-VAL-DIR-003 -> 7, 10: type byte, nonzero clears with PR_2_CLEAR_FILETYPE
EXT4-VAL-DIR-004 -> 10: type validated against the inode
EXT4-VAL-DIR-004 -> 10: `should_be` from maps/inode
a removed case -> 7, 8: `.`/`..` only, passes
EXT4-VAL-DIR-005 -> 7, 13: tail outside `max_block_size`
EXT4-VAL-DIR-007 -> 7: inode 0 entry skipped
EXT4-VAL-DIR-006 -> 7: inode 0 entries ignored (old bytes unread)
EXT4-VAL-DIR-006 -> 7: same
EXT4-VAL-DIR-007 -> 7: inode 0 skipped, name bytes unread
EXT4-VAL-DIR-008 -> 7: same
EXT4-VAL-DIR-006 -> 7: slack accepted
a removed case -> 7, 18: not checked
EXT4-VAL-DIR-009 -> 7: 65535 decoded to 65536 on 64 KiB only
EXT4-VAL-DIR-010 -> 7: 0 decoded to 65536 on 64 KiB only
EXT4-VAL-HTREE-003 -> 6, 12, 18: no check; with dir_index and >= 3 blocks queued for 3A (`p1:3717-3721`); without dir_index nothing
EXT4-VAL-EXTENT-001 -> 15: creation path
a removed case -> 8, 15: `..` = self checked in pass 3 (root parent set at `p2:173`)
EXT4-VAL-DIR-012 -> 6, 7: inline tiling, exact end passes
EXT4-VAL-DIR-007 -> 7, 12: empty leaf passes; index untouched
a removed case -> 15: PR_3_NO_LF_DIR create (not under -n), counts +1 on root
EXT4-VAL-DIR-013 -> 6: dblist form independent of mapping
EXT4-DMG-DIR-015 -> 18: pass 1 PR_1_BAD_I_SIZE (bad_size 2) and PR_1_BAD_I_BLOCKS, not pass 2-5
EXT4-GRD-DIR-016 -> 7: rec_len < `dir_rec_len(16,1) = 32` -> PR_2_DIR_CORRUPTED, salvage rule 4/5 drops the entry
EXT4-VAL-DIR-014 -> 12: stored hash used only for ranges; linear dir: not-detected
a removed case -> 15, 16: PR_3_LPF_NOTDIR, unlink, new directory on a different inode, old file reconnected as `#11` in pass 4
EXT4-NAME-003 -> 7: `name_len` low byte; slack ignored
EXT4-VAL-DIR-009 -> 7, 13: 64 KiB raw rec_len defeats the csum locators -> csum invalid -> HTREE_ROOT/NODE_CSUM_INVALID, rebuild
EXT4-VAL-DIR-009 -> 13: same with rec_len 0
EXT4-VAL-DIR-011 -> 10: PR_2_SET_FILETYPE, silent under -n, fix-no-loss
EXT4-VAL-HTREE-018 -> 12: no dx info, not-detected; pass 1 queues >= 3 blocks only when dir_index is on
EXT4-VAL-HTREE-003 -> 6, 12: pass 1 queues rebuild (`>= 3` blocks) with dir_index; < 3 untouched
EXT4-VAL-HTREE-004 -> 12: classified root + leaves, ranges consistent: no-change
EXT4-VAL-HTREE-005 -> 12: `count == limit` accepted
EXT4-VAL-HTREE-006 -> 12: nodes parsed, depth compared
EXT4-VAL-HTREE-007 -> 12: `indirect_levels >= level` -> PR_2_HTREE_BAD_ROOT without largedir (differs from the record text)
EXT4-VAL-HTREE-008 -> 12, 14: `largedir` raised by PR_2_FEATURE_LARGE_DIRS (`p1:2159`); `i_size_high` without largedir marks bad (PR_2_DIR_SIZE_HIGH_ZERO)
EXT4-VAL-HTREE-019 -> 12, 17: hash version/signedness as stored, unsigned +3
EXT4-VAL-HTREE-009 -> 12: strict compares, `& ~1`
EXT4-VAL-HTREE-010 -> 17: chunk sizes 32 and 16
EXT4-VAL-HTREE-011 -> 17: zero seed -> default constants
EXT4-VAL-HTREE-004 -> 17: seed words used as stored
EXT4-VAL-HTREE-012 -> 12: 28-bit mask, silent
EXT4-VAL-HTREE-013 -> 12: entries from `24 + info_length`, expected limit follows
EXT4-VAL-HTREE-006 -> 12: count 1 works
EXT4-VAL-HTREE-005 -> 12: `count == limit` fine
EXT4-VAL-HTREE-005 -> 12, 13: root limit `(bs-40)/8`, mismatch PR_2_HTREE_BAD_LIMIT
EXT4-DMG-HTREE-017 -> 12: PR_2_HTREE_NOTREF (+ PR_2_HTREE_MAX_HASH on the same block), PR_2_HTREE_CLEAR, 3A keeps all names
EXT4-VAL-CSUM-010 -> 13: dt_reserved untested
EXT4-VAL-HTREE-018 -> 12, 13: linear read, no problem
EXT4-VAL-HTREE-018 -> 12, 13: PR_2_DIR_CORRUPTED, tail inserted (U for layout details)
EXT4-VAL-HTREE-014 -> 12: node stays a leaf; NOTREF/BAD_DEPTH then PR_2_HTREE_CLEAR; with csum also PR_2_DIR_CORRUPTED
EXT4-VAL-HTREE-015 -> 12: plain limit accepted: no-change
EXT4-VAL-HTREE-016 -> 12: 0xFFFFFFFE accepted as last range; no remap
EXT4-HTREE-017 -> 12: only the INCOMPAT bit tested (pass 1); rebuild writes 0
EXT4-LINK-001 -> 11, 16: per-entry counts
EXT4-VAL-LINK-001 -> 16: under the 65500 cap, equal
a removed case -> 16: `2 + n`
EXT4-VAL-LINK-002 -> 16: counted > 65000 becomes 1, equals stored 1
EXT4-VAL-LINK-002 -> 16: PR_4_DIR_OVERFLOW_REF_COUNT (indexed) or PR_4_BAD_REF_COUNT, silent under -n for the former
EXT4-VAL-LINK-002 -> 16: PR_4_DIR_NLINK_FEATURE (FIX, no P)
EXT4-VAL-LINK-003 -> 9, 11, 16: wrapped count: BAD_REF_COUNT to 65500; stored 0: PR_2_UNUSED_INODE on every entry, fix-discards-data
a removed case -> 15, 16: PR_3_BAD_DOT_DOT, counts adjusted by `fix_dotdot`
EXT4-VAL-NAME-001 -> 7: one byte passes
EXT4-VAL-NAME-001 -> 7: 255 passes
EXT4-NAME-003 -> 7: `rec_len >= dir_rec_len(name_len)`
EXT4-VAL-NAME-002 -> 10: no normalization; distinct entries
EXT4-VAL-NAME-003 -> 10: not examined in a plain directory
EXT4-VAL-NAME-004 -> 10, 11: case differs, byte compare: distinct
EXT4-VAL-NAME-005 -> 10: only `/` and NUL flagged
EXT4-VAL-NAME-006 -> 8: ordinary names
a removed case -> 8: `check_dot`
a removed case -> 8: `check_dotdot`
EXT4-VAL-NAME-007 -> 10: encrypted branch skips `check_name`
EXT4-NAME-012 -> 10: only length >= 16 required
EXT4-VAL-NAME-008 -> 10: same
EXT4-VAL-SYMLINK-001 -> 14: pass
EXT4-VAL-SYMLINK-002 -> 14: pass
EXT4-VAL-SYMLINK-003 -> 14: pass
EXT4-VAL-SYMLINK-003 -> 14: single extent len 1 depth 0 passes
EXT4-VAL-SYMLINK-004 -> 14: only `i_block[0]` nonzero passes
EXT4-VAL-SYMLINK-005 -> 14: `len < buflen` passes at blocksize-1
EXT4-VAL-SYMLINK-006 -> 14: fast by size; `has_valid_blocks2` branch noted
EXT4-VAL-SYMLINK-007 -> 14: same
EXT4-VAL-SYMLINK-008 -> 14: inline branch, `i_size == inline size`
EXT4-VAL-SYMLINK-003 -> 14: slow branch
EXT4-VAL-SYMLINK-009 -> 14: bytes verbatim; NUL in target shortens `strnlen` and fails `len != i_size`
EXT4-VAL-SYMLINK-010 -> 14: rejected (`len >= buflen`)
EXT4-VAL-SYMLINK-011 -> 14: inline branch (no `system.data` makes `ext2fs_inline_data_size` fail: reject)
EXT4-VAL-SYMLINK-012 -> 14: helper order traced; other callers U
EXT4-INV-ALLOC-001 -> 5: PR_5_BLOCK_BITMAP_CSUM_INVALID
EXT4-INV-ALLOC-002 -> 2: PR_5_BLOCK_USED (+ PR_5_BLOCK_BITMAP_END)
EXT4-INV-ALLOC-003 -> 2: PR_5_BLOCK_UNUSED
EXT4-INV-ALLOC-004 -> 1, 2: non-flex group metadata blocks used vs bitmap: PR_5_BLOCK_USED
EXT4-INV-ALLOC-005 -> 4: PR_5_BLOCK_BMAP_PADDING
EXT4-INV-ALLOC-006 -> 5: PR_5_INODE_BITMAP_CSUM_INVALID
EXT4-INV-ALLOC-007 -> 3: PR_5_INODE_USED
EXT4-INV-ALLOC-008 -> 3: PR_5_INODE_UNUSED
EXT4-INV-ALLOC-009 -> 4: PR_5_INODE_BMAP_PADDING
EXT4-GRD-GROUP-027 -> not covered: PR_1_BB_CONFLICT/IB_CONFLICT/ITABLE_CONFLICT are pass 1 (`p1:1xx mark_table_blocks`), not read
EXT4-GRD-GROUP-028 -> not covered: pass 1 (`p1:3871-3879` PR_1_CRITICAL_METADATA_COLLISION seen), pass 1B/1D not read
EXT4-INV-ALLOC-012 -> 5: PR_5_FREE_BLOCK_COUNT_GROUP
EXT4-INV-ALLOC-013 -> 5: PR_5_FREE_INODE_COUNT_GROUP; the `> ipg` form also `unmark_valid` in `sup:1151-1154`
EXT4-INV-ALLOC-014 -> 5: PR_5_FREE_DIR_COUNT_GROUP
EXT4-INV-ALLOC-015 -> 5: PR_5_FREE_BLOCK_COUNT
EXT4-INV-ALLOC-016 -> 5: PR_5_FREE_INODE_COUNT
EXT4-INV-ALLOC-017 -> 2: PR_5_BLOCK_UNINIT when a block beyond the synthesized metadata is in use in group 0
EXT4-INV-ALLOC-018 -> 3: PR_5_INODE_UNINIT (group 0 always holds used inodes)
EXT4-INV-ALLOC-019 -> 1: PR_0_GDT_UNINIT at `sup:1169-1180` (pass 0)
EXT4-DMG-GROUP-029 -> 9: PR_2_INOREF_IN_UNUSED (and PR_2_INOREF_BG_INO_UNINIT); PR_0_GDT_ITABLE_UNUSED does not test entries
EXT4-INV-ALLOC-021 -> 2: PR_5_BLOCK_USED + PR_5_BLOCK_UNINIT
EXT4-INV-ALLOC-022 -> not covered: PR_1D_CLONE_QUESTION is pass 1B-1D (not read)
EXT4-CHK-CSUM-015 -> not covered: open-time `EXT2_ET_SB_CSUM_INVALID` (`openfs.c:245-249`), printed via PR_0_OPEN_FAILED; retry 3 times; `csum:83-107`
EXT4-CHK-SUPER-022 -> not covered: `EXT2_ET_UNKNOWN_CSUM` at open (`openfs.c:241-244`), `csum:75-81`
EXT4-VAL-CSUM-016 -> not covered: PR_0_META_AND_GDT_CSUM_SET `sup:1058-1066` (pass 0)
EXT4-INV-CSUM-004 -> 13: every checksum uses `fs->csum_seed`; first detected as PR_0_GDT_CSUM (`sup:1157-1167`, clears UNINIT flags and `bg_itable_unused`, FIX latched, preen ok)
EXT4-CHK-CSUM-017 -> not covered: PR_1_INODE_ONLY_CSUM_INVALID is pass 1; verify logic 13
EXT4-GRD-DIR-016 -> 7: PR_2_DIR_CORRUPTED then salvage, discards unless rule 3
EXT4-GRD-DIR-017 -> 7: overrun with fitting name: rule 3 (no loss), else rule 4/5
EXT4-GRD-DIR-017 -> 7: trailing 1-11 bytes: forced corrupt, absorbed by prev (no loss); PR_2_FINAL_RECLEN on csum/inline after rule 5
EXT4-GRD-DIR-018 -> 9: PR_2_BAD_INO, entry cleared
EXT4-INV-DIR-005 -> 8: PR_2_SPLIT_DOT only when `rec_len > 24`
EXT4-GRD-LINK-006 -> 8: PR_2_1ST_NOT_DOT (wrong name), PR_2_BAD_INODE_DOT (wrong number)
EXT4-VAL-DIR-019 -> 8: PR_2_DOT_NULL_TERM / PR_2_DOT_DOT_NULL_TERM
EXT4-GRD-LINK-006 -> 8: PR_2_MISSING_DOT_DOT / PR_2_2ND_NOT_DOT_DOT
EXT4-INV-DIR-009 -> 8, 15: PR_3_BAD_DOT_DOT (illegal number also PR_2_BAD_INO)
EXT4-INV-DIR-010 -> 8, 9: PR_2_DUP_DOT / PR_2_DUP_DOT_DOT
EXT4-INV-DIR-011 -> 9: PR_2_NULL_NAME
EXT4-GRD-DIR-020 -> 10: PR_2_BAD_NAME (not for encrypted dirs)
EXT4-VAL-DIR-021 -> 10: PR_2_BAD_FILETYPE
EXT4-INV-DIR-014 -> 13: PR_2_LEAF_NODE_MISSING_CSUM
EXT4-CHK-DIR-022 -> 13: PR_2_LEAF_NODE_ONLY_CSUM_INVALID
EXT4-VAL-DIR-023 -> 7: raw rec_len 0/65535 on < 64 KiB blocks
EXT4-INV-DIR-017 -> not covered: PR_1_TREAT_AS_DIRECTORY is pass 1 (`p1:709-859`: only for modes that are not dir/reg/lnk and `i_block[0] != 0`; fix sets S_IFDIR)
EXT4-GRD-DIR-016 -> 7: PR_2_DIR_CORRUPTED
EXT4-INV-DIR-019 -> 12: PR_2_HTREE_MIN_HASH / MAX_HASH only if outside the range, then PR_2_HTREE_CLEAR; else not-detected
EXT4-INV-DIR-020 -> 11: PR_2_REPORT_DUP_DIRENT (per block), 3A PR_2_DUPLICATE_DIRENT / NON_UNIQUE_FILE(_NO_RENAME)
EXT4-DMG-DIR-024 -> 6, 18: PR_2_DIRECTORY_HOLE; PR_1_COLLAPSE_DBLOCK / PR_1_ZERO_LENGTH_DIR / PR_1_BAD_I_SIZE pass 1
EXT4-VAL-HTREE-023 -> 12: PR_1_HTREE_SET (any volume without dir_index; pass 1)
EXT4-INV-HTREE-002 -> 12: PR_1_HTREE_NODIR (pass 1)
EXT4-INV-HTREE-003 -> 12: PR_1_HTREE_BADROOT (pass 1) and PR_2_HTREE_BAD_ROOT
EXT4-CHK-HTREE-024 -> 12: PR_1_HTREE_HASHV
EXT4-CHK-HTREE-024 -> 12: PR_1_HTREE_NEEDS_SIPHASH / CANNOT_SIPHASH
EXT4-CHK-HTREE-024 -> 12: PR_1_HTREE_INCOMPAT
EXT4-GRD-HTREE-025 -> 12: PR_1_HTREE_DEPTH (> 3, or > level when small) and PR_2_HTREE_BAD_ROOT (`>=` level)
EXT4-GRD-INODE-033 -> 12: PR_2_FEATURE_LARGE_DIRS raised in pass 1 (`p1:2159`)
EXT4-GRD-HTREE-026 -> 12: PR_2_HTREE_BAD_LIMIT
EXT4-GRD-HTREE-026 -> 12: PR_2_HTREE_BAD_COUNT (`count > limit`); count 0 gives PR_2_HTREE_NOTREF for all blocks
EXT4-CHK-HTREE-027 -> 13: PR_2_HTREE_ROOT_CSUM_INVALID / NODE_CSUM_INVALID
EXT4-GRD-HTREE-028 -> 12: PR_2_HTREE_BADBLK
EXT4-INV-HTREE-013 -> 12: PR_2_HTREE_HASH_ORDER (entries 1..count-1)
EXT4-INV-HTREE-014 -> 12: PR_2_HTREE_MIN_HASH / MAX_HASH then PR_2_HTREE_CLEAR
EXT4-INV-HTREE-015 -> 12: PR_2_HTREE_NOTREF / DUPREF
EXT4-GRD-HTREE-029 -> 12: second reference = DUP_REF (cycle or repeat)
EXT4-INV-HTREE-017 -> 12: PR_2_HTREE_BAD_DEPTH
EXT4-VAL-HTREE-020 -> 17: PR_0_DIRHASH_HINT (pass 0)
EXT4-INV-HTREE-019 -> 17: not detected
EXT4-INV-HTREE-020 -> 17: PR_1_CASEFOLD_NONDIR (pass 1)
EXT4-INV-HTREE-021 -> 17: PR_1_CASEFOLD_FEATURE (pass 1)
EXT4-CHK-SUPER-022 -> 17: abort before pass 1
EXT4-GRD-HTREE-030, EXT4-DMG-HTREE-031 -> 12, 13: PR_2_DIR_CORRUPTED / csum locators fail
EXT4-GRD-HTREE-032 -> 6: PR_2_DIRECTORY_HOLE; PR_1_COLLAPSE_DBLOCK pass 1
EXT4-GRD-SYMLINK-018 -> 14: PR_2_INVALID_SYMLINK
EXT4-INV-LINKS-002 -> 14: PR_2_INVALID_SYMLINK
EXT4-VAL-SYMLINK-019 -> 14: PR_1_FAST_SYMLINK_EXTENT_FL (pass 1)
EXT4-INV-LINKS-004 -> not covered: orphan processing (`sup`), not read
EXT4-DMG-LINK-004 -> 9: PR_2_UNUSED_INODE
EXT4-INV-LINKS-006 -> 16: PR_4_BAD_REF_COUNT
EXT4-INV-LINKS-007 -> 16: PR_4_UNATTACHED_INODE / PR_4_ZERO_LEN_INODE
EXT4-DMG-LINK-005 -> 11, 15: PR_3_UNCONNECTED_DIR, PR_3_LOOPED_DIR, PR_2_LINK_DIR, PR_2_LINK_DOT
EXT4-GRD-LINK-006 -> 9: PR_2_LINK_ROOT
EXT4-INV-LINKS-010 -> 16: PR_4_BAD_REF_COUNT
EXT4-INV-LINKS-011 -> 14: PR_2_INVALID_SYMLINK (+ PR_1_TOOBIG_SYMLINK pass 1)
