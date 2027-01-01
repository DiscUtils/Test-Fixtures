# Reader trace: e2fsck pass 1 file mapping (e2fsprogs v1.47.4)

Reader: e2fsck (checker), `e2fsprogs` `v1.47.4`. Paths are `e2fsck/...` or `lib/ext2fs/...` of that tree. Pointers are `path:line symbol`.
Marks: **T** traced (followed in code), **D** documented (a comment or the problem table states it), **U** unobserved (code does not settle it; reason given).
Not read: pass 2, 3, 4, 5 (`pass2.c`, `pass3.c`, `pass5.c`), `check_ext_attr` body (`pass1.c:2493-2770`), `ext2fs_extent_fix_parents`, older e2fsprogs tags (cut-off v1.41.0). Records that need them are `not covered` in the index.

## 0. How a problem becomes an outcome (all sections use this)

`fix_problem` (`problem.c:2514-2680`) T:
- `-n` (E2F_OPT_NO): `def_yn=0`, `ask()` returns 0 without prompting (`util.c:287-290`). The problem is printed; if the entry lacks `PR_NO_OK`, `ext2fs_unmark_valid` is called (`problem.c:2648`), which is what makes the run end "not clean" (exit-code mapping in `unix.c`: U, not read).
- `-y`: `ask()` returns 1 (`util.c:291-293`). Interactive: asks.
- `-p` (preen, E2F_OPT_PREEN): answer is `def_yn`, which is 0 for entries with `PR_PREEN_NO`, else 1. Before that, an entry with a prompt and **without** `PR_PREEN_OK` calls `preenhalt` (`problem.c:2620-2621`): message "UNEXPECTED INCONSISTENCY; RUN fsck MANUALLY", `s_state |= ERROR_FS`, `exit(FSCK_UNCORRECTED)` (`util.c:352-368`). So in preen mode every problem below without `PR_PREEN_OK` is an **abort** (nothing fixed).
- `PR_FATAL` entries: `fatal_error` (abort) after printing (`problem.c:2623-2624`).
- `PR_NOT_A_FIX`: an answered yes does not set `E2F_FLAG_PROBLEMS_FIXED` (`problem.c:2669-2673`).
- Latches: a problem with a latch flag first asks the latch question once, then reuses the answer (`problem.c:2569-2581, 2639-2644`). `PR_LATCH_BLOCK` -> `PR_1_INODE_BLOCK_LATCH` (PROMPT_CLEAR); `PR_LATCH_TOOBIG` -> `PR_1_INODE_TOOBIG` (PROMPT_TRUNCATE) (`problem.c:2374-2386`).
- `e2fsck.conf` `[problems]` can override flags per code (`preen_ok`, `no_ok`, `force_no`, `no_default`, `max_count`) (`problem.c:2530-2556`). Default config: none (U: no config on the checked image's host).

Problem table flags used below (`problem.c`):

| Problem | Prompt | Flags | Line |
|---|---|---|---|
| PR_1_ILLEGAL_BLOCK_NUM | CLEAR | LATCH_BLOCK | 624 |
| PR_1_TOO_MANY_BAD_BLOCKS | CLEAR_INODE | NO_OK | 640 |
| PR_1_BLOCK_ITERATE | none | FATAL | 773 |
| PR_1_TOOBIG_DIR / TOOBIG_REG | CLEAR | LATCH_TOOBIG | 905, 910 |
| PR_1_BAD_I_SIZE, PR_1_BAD_I_BLOCKS | FIX | PREEN_OK | 614, 619 |
| PR_1_ZERO_LENGTH_DIR | CLEAR | PREEN_OK | 583 |
| PR_1_ZERO_DTIME | FIX | PREEN_OK | 571 |
| PR_1_HTREE_BADROOT | CLEAR_HTREE | PREEN_OK | 932 |
| PR_1_MISSING_EXTENT_HEADER | CLEAR_INODE | 0 | 1239 |
| PR_1_READ_EXTENT, PR_1_EXTENT_ITERATE_FAILURE | CLEAR_INODE | 0 | 1002, 1008 |
| PR_1_EXTENT_BAD_START_BLK, ENDS_BEYOND, OUT_OF_ORDER_EXTENTS, EXTENT_HEADER_INVALID, LENGTH_ZERO, END_OUT_OF_BOUNDS, EXTENT_COLLISION | CLEAR | 0 | 1014, 1019, 1048, 1052, 1083, 1129, 1218 |
| PR_1_EXTENT_INDEX_START_INVALID, PR_1_EXTENT_ONLY_CSUM_INVALID | FIX | 0 | 1123, 1109 |
| PR_1_UNINIT_DBLOCK | FIX | PREEN_OK | 1159 |
| PR_1_EXTENT_BAD_MAX_DEPTH | FIX | NO_OK, PREEN_NO, PREEN_OK | 1228 |
| PR_1_EXTENT_FEATURE | FIX | 0 | 1030 |
| PR_1_EXTENTS_SET | CLEAR | 0 | 1024 |
| PR_1_INLINE_DATA_FEATURE | FIX | PREEN_OK | 1134 |
| PR_1_INLINE_DATA_SET | CLEAR | 0 | 1140 |
| PR_1_INLINE_DATA_NO_ATTR | TRUNCATE | 0 | 1170 |
| PR_1_CLEAR_INLINE_DATA_FOR_EXTENT, _CLEAR_EXTENT_FOR_INLINE_DATA, _CLEAR_EXTENT_INLINE_DATA_FLAGS | FIX | 0 | 1184, 1190, 1196 |
| PR_1_CLEAR_EXTENT_INLINE_DATA_INODE | CLEAR_INODE | 0 | 1202 |
| PR_1_NO_BIGALLOC_BLOCKMAP_FILES | FIX | 0 | 1233 |
| PR_1_MISALIGNED_CLUSTER, PR_1_CRITICAL_METADATA_COLLISION | none | 0 | 1165, 1148 |
| PR_1E_CAN_COLLAPSE / CAN_NARROW_EXTENT_TREE | OPTIMIZE | NO_OK, PREEN_NO, PREEN_OK, NOT_A_FIX | 1458, 1463 |
| PR_1E_MAX_EXTENT_TREE_DEPTH | none | FATAL | 1453 |
| PR_1D_CLONE_QUESTION | CLONE | NO_OK | 1412 |
| PR_1D_DELETE_QUESTION | DELETE | 0 | 1416 |

Mapping to conventions vocabulary: CLEAR/CLEAR_INODE of a mapping or inode = `fix-discards-data`; FIX/FIX-like that rewrites a field or flag with the mapping kept = `fix-no-loss`; a PROMPT_OPTIMIZE whose answer yes only rebuilds = `fix-no-loss`, whose answer no (or `-n`, `-p`) = `report-only` with no failing status (NO_OK); PR_FATAL, preenhalt, or an error that ends the run = `abort`.

## 1. Which inodes reach the mapping checks (pass 1 inode loop, `e2fsck_pass1`)

All **T**, `pass1.c`:
1. Scan: with `has_group_desc_csum` (metadata_csum or uninit_bg) the scan stops at `inodes_per_group - bg_itable_unused` per group and skips `INODE_UNINIT` groups (`lib/ext2fs/inode.c:198-207, 639-642`). Inodes past that are not seen by any check below.
2. `i_links_count == 0` and `ino >= EXT2_FIRST_INODE` and not a reserved quota inode: only `PR_1_ZERO_DTIME` (when `i_dtime == 0 && i_mode`, FIX, sets dtime), then `continue` (`pass1.c:1530-1543`). `check_blocks` never runs: its blocks and extent leaf are not marked in `block_found_map`, it is not in `inode_used_map`, pass 1B skips it (`pass1b.c:332-334`).
3. Reserved inodes (`ino < first_ino`): root, journal, quota, resize, orphan file and others go through `check_blocks` (`pass1.c:1811, 1838, 1864, 1902`); a reserved inode with `i_links_count == 0` is skipped at `pass1.c:1907-1910` after its own handling.
4. Both `INLINE_DATA_FL` and `EXTENTS_FL`: `fix_inline_data_extents_file` (`pass1.c:1566-1575, 1039-1116`), see section 7.
5. `INLINE_DATA_FL` set, volume lacks `inline_data`, `ino >= first_ino`: `pass1.c:1578-1594`, section 7.
6. `INLINE_DATA_FL` set, volume has `inline_data`, `ino >= first_ino`: system.data presence test, `pass1.c:1597-1652`, section 7.
7. `EXTENTS_FL` set, volume lacks `extents`, and (`i_links_count` or ino is bad-blocks, root, journal): `pass1.c:1669-1687`. If `ext2fs_extent_header_verify(i_block)==0` and `PR_1_EXTENT_FEATURE` answered yes: sets the `extents` feature in the superblock (fix-no-loss). Else `PR_1_EXTENTS_SET` yes: `e2fsck_clear_inode` (fix-discards-data). `-n`: both no, mapping then read as extents anyway (`check_blocks` tests `extent_fs && EXTENTS_FL` against the superblock, `pass1.c:3503, 3515`, so with the feature absent the extent inode is walked as a **block map**, section 3, U for what garbage that produces).
8. Extents feature on, `EXTENTS_FL` clear, linked (or bad/root/journal), regular file or directory, and `i_block` parses as an extent header (`ext2fs_extent_header_verify == 0`): `PR_1_UNSET_EXTENT_FL` (FIX, PREEN_OK) sets the flag (`pass1.c:1697-1723`). A block-mapped file whose first 12 bytes of `i_block` look like a header is read as extents after this fix (lead).
9. `check_inode_extra_space` (in-inode EA structure, `pass1.c:620-699`, `check_ea_in_inode:461-603`) runs at `pass1.c:1967`, **after** steps 4-7. A damaged in-body EA area is wiped (`*header = 0`, `pass1.c:598`) only after the inline-data tests already ran.
10. Inodes with `i_block[IND/DIND/TIND]` or an EA block are queued and handled by `process_inodes` at the end of the group (`pass1.c:2050-2067, 2237-2278`): ordering only.

`check_blocks` dispatch (`pass1.c:3512-3559`) T:
- `inlinedata_fs && INLINE_DATA_FL` -> `check_blocks_inline_data` (section 7).
- else `ext2fs_inode_has_valid_blocks2` (`valid_blk.c:27-64`): dir, regular file, slow symlink only; inline flag -> 0 -> no mapping walk.
  - `extent_fs && EXTENTS_FL` -> `check_blocks_extents` (sections 4-6).
  - else block map: `ext2fs_block_iterate3(... process_block ...)` with `EXT2_FLAG_IGNORE_CSUM_ERRORS` set around it (section 2).

## 2. Block-mapped files (`ext2fs_block_iterate3` + `process_block`)

Walk (`lib/ext2fs/block.c:321-568`) T:
- Order: i_block[0..11] each via callback when nonzero (`523-532`); i_block[12] through `block_iterate_ind` (`534-540`), [13] `dind` (`541-547`), [14] `tind` (`548-553`).
- For IND/DIND/TIND blocks the callback runs **first** on the pointer (pre-order, no `BLOCK_FLAG_DEPTH_TRAVERSE`; `block.c:69-76, 158-165, 244-251`) with `blockcnt` = -1/-2/-3. If it returns 0 and the pointer is zero: skipped. Then the iterator itself tests `*ind >= blocks_count || *ind < s_first_data_block` and fails with `EXT2_ET_BAD_IND_BLOCK` (`DIND`, `TIND` likewise) + `BLOCK_ERROR` (`block.c:82-87, 171-176, 257-262`). Then reads the block; entries with value 0 are skipped (`block.c:113-114, 200-203, 286-289`).
- `BLOCK_FLAG_HOLE` only for directories (`pass1.c:3531`); regular files never see holes.
- Return: `(ret & BLOCK_ERROR) ? ctx.errcode : 0` (`block.c:567`) -> `pctx->errcode` -> `PR_1_BLOCK_ITERATE` (PR_FATAL, **abort**) at `pass1.c:3564-3565`.

`process_block` (`pass1.c:3783-3993`) per pointer T, in this order:
1. Dir block 0 unmapped is still registered (`3806-3814`). `blk == 0` returns (`3816`).
2. Problem selection, later assignments override earlier: `PR_1_TOOBIG_DIR` (dir, no largedir, `i_size_high==0`, `blockcnt > 1<<(21-s_log_block_size)`, `3850-3853`); `PR_1_TOOBIG_DIR` (dir, `num_blocks+1 >= max_blocks`, `3854`); `PR_1_TOOBIG_REG` (regular, `num_blocks+1 >= max_blocks`, `3856`); `PR_1_TOOBIG_SYMLINK` (neither, `blockcnt>0`, `3858`); `PR_1_ILLEGAL_BLOCK_NUM` if `blk < s_first_data_block || blk >= blocks_count` (`3861-3863`, unsigned 64-bit compare, so values with the top bit set are legal when below the count). `max_blocks = 1 << (31 - s_log_block_size)` (`3494`); `num_blocks` counts data **and** IND/DIND/TIND blocks (and EA-block quota blocks, `3482-3510`), in clusters on bigalloc. The k-th owned block triggers when `k-1+1 >= max_blocks`, i.e. a file may own at most `max_blocks - 1`.
3. Metadata collision note: an IND/DIND/TIND block (`blockcnt<0`) lying in `block_metadata_map` (superblock, GDT, bitmaps, inode table) gets `PR_1_CRITICAL_METADATA_COLLISION` (message only) and sets `E2F_FLAG_RESTART_LATER` unless `-n` (`3871-3879`).
4. If `problem`: `num_illegal_blocks++`; if the pointer was read through a referencing block lying in `block_metadata_map`, the in-core pointer is zeroed and 0 returned **silently** (`3898-3904`); else every 12th illegal pointer asks `PR_1_TOO_MANY_BAD_BLOCKS` (`num_illegal_blocks % 12 == 0`, `3905-3909`): yes -> `pb.clear`, `BLOCK_ABORT`, then `e2fsck_clear_inode(... E2F_FLAG_RESTART)` (`pass1.c:3574-3578`, `e2fsck_clear_inode` `2860-2896`: flags 0, links 0, dtime set, `i_block` zeroed only if `ino < first_ino`); no -> `PR_1_SUPPRESS_MESSAGES`. Then `fix_problem(problem)`: yes -> pointer set to 0, `BLOCK_CHANGED`, `inode_modified`; for TOOBIG_DIR returns at once; no -> returns 0 and the block is **not** counted or marked (`3916-3935`).
5. Valid pointer: resize inode special case (`3938-3948`); otherwise `mark_block_used` (`3949-3956`) and `num_blocks++`. Bigalloc same-cluster handling `3949-3964`. `blockcnt >= 0` -> `last_block = blockcnt`.

Consequences T:
- **Pointer equal to `s_first_data_block` is accepted by `process_block`** (strict `<`). That block is the superblock's block in group 0 (at 1 KiB blocks, block 1; at larger blocks `s_first_data_block` is 0 and block 0 holds the superblock): `mark_table_blocks` marks it in `block_found_map` and `block_metadata_map` (`pass1.c:4296-4300` via `ext2fs_reserve_super_and_bgd`, U for the exact range since `ext2fs_reserve_super_and_bgd` was not read). `mark_block_used` then finds it already found and sets `block_dup_map` (`2394-2423`). Pass 1B/1D report it as shared with filesystem metadata (`PR_1D_SHARE_METADATA`) and ask `PR_1D_CLONE_QUESTION` (section 9). An IND block equal to it triggers the critical-metadata note (item 3).
- Illegal pointer that is a **direct** block under `-n`: printed, not fixed, iteration continues (report-only, status not clean). An illegal **IND/DIND/TIND** pointer under `-n` or answered no: callback returns 0, then `block_iterate_*` sets `EXT2_ET_BAD_*_BLOCK` -> `PR_1_BLOCK_ITERATE` FATAL (**abort**, `block.c:82-87` + `pass1.c:3564`). Answered yes: pointer zeroed, subtree skipped, no abort. Under `-p`: `preenhalt` first (PR_1_ILLEGAL_BLOCK_NUM lacks PREEN_OK).
- A pointer that names a block already claimed (including the IND block referencing itself or an ancestor): no loop is possible in the walk (levels are fixed at 3); the second claim sets `block_dup_map` (section 9).
- Holes (zero pointers, zero entries inside IND blocks) cost nothing; they only lower `num_blocks`.

Not checked: nothing compares a pointer's value with the file's `i_size`. Block-mapped `EXT4_EXTENTS_FL` clear on an extents volume is read as a block map (section 1 item 8 excepted).

## 3. Extent-mapped files: root and handle (`check_blocks_extents`, `pass1.c:3333-3413`)

T, in order:
1. `ext2fs_extent_header_verify(i_block, 60)` (`lib/ext2fs/extent.c:166-189`): fails (`EXT2_ET_EXTENT_HEADER_BAD`) when `eh_magic != 0xF30A`, or `eh_entries > eh_max`, or `eh_max > (size-12)/12` or `eh_max < (size-12)/12 - 2`. Size 60 -> capacity 4, so root `eh_max` must be 2, 3 or 4. **`eh_depth` is not tested** (only picks the entry size, 12 either way). `eh_generation` and the other reserved bytes are never read.
   Failure -> `PR_1_MISSING_EXTENT_HEADER` (CLEAR_INODE): yes -> `e2fsck_clear_inode(.., flags 0)` (inode cleared, no restart); no/`-n` -> `pctx->errcode = 0`, return, then `check_blocks` continues with `num_blocks == 0` (follow-on `PR_1_BAD_I_BLOCKS` if `i_blocks` was nonzero, `PR_1_ZERO_LENGTH_DIR` for a directory) (`3345-3354`).
   An `EXTENTS_FL` inode whose `i_block` is **all zero** also fails here (the comment at `3356` says `ext2fs_extent_open2` would silently build an empty header, `extent.c:252-263`).
2. `ext2fs_extent_open2` (`extent.c:218-301`) re-verifies; error -> `PR_1_READ_EXTENT` (CLEAR_INODE) (`3357-3364`). `max_depth = eh_depth` of the **root only**; `path[]` sized `max_depth+1`.
3. Depth statistic `extent_depth_count` (`3366-3373`), depth limit: `blk2 = ext2fs_max_extent_depth` (`extent.c:1746-1765`, = `1 + (log2(0xFFFFFFFF)=31 - log2(4)=2) / log2(extents_per_block)`: **5 at 1024 and 2048-byte blocks, 4 at 4096 and 8192, 3 at 65536**; computed from the formula, floor logs assumed (U: `ext2fs_log2_u*` not read)). `if (blk2 < max_depth) PR_1_EXTENT_BAD_MAX_DEPTH` (strict `<`, so a depth equal to the limit is silent) (`3375-3380`): yes -> `eti.force_rebuild = 1`. The prompt sets no field; the repair is the pass 1E rebuild (section 6). `PR_1E_MAX_EXTENT_TREE_DEPTH` (FATAL) if the limit exceeds `MAX_EXTENT_DEPTH_COUNT` (**8**, `e2fsck.h:236`): unreachable for block sizes 1024-65536.
4. `eof_lblk = ceil(i_size / bs) - 1` (`3391`); `scan_extent_node(ctx, pctx, pb, 0, 0, eof_lblk, ehandle, 1)` (`3393`): root scanned with `start_block 0`, `end_block 0` (end test off), `try_repairs 1`.
5. Scan error (`pctx->errcode` nonzero after the scan): `PR_1_EXTENT_ITERATE_FAILURE` (CLEAR_INODE); yes -> `num_blocks = 0; i_blocks = 0; e2fsck_clear_inode(.., E2F_FLAG_RESTART)` (**fix-discards-data**, restarts pass 1); no -> falls out with the error cleared only by the caller path: `-n` prints and continues (`3394-3401`).
6. Rebuild decision `e2fsck_should_rebuild_extents` unless the directory will be rehashed (`3405-3412`), section 6.

## 4. Per-entry checks (`scan_extent_node`, `pass1.c:2932-3331`)

Each node: `curr_level` stats (section 6), then entries from `EXT2_EXTENT_FIRST_SIB`. For entry fields `lib/ext2fs/extent.c:541-569` T: leaf `e_pblk = ee_start | ee_start_hi<<32`, `e_lblk = ee_block`, `e_len = ee_len`, **`ee_len > 32768` -> UNINIT with `e_len -= 32768`** (so `ee_len == 0x8000` is an initialized extent of 32768, `0xFFFF` an unwritten extent of 32767, `0` is length 0); index `e_pblk = ei_leaf | ei_leaf_hi<<32`, `e_lblk = ei_block`, `e_len = (next ei_block, or the node's end_blk if last) - e_lblk` (assigned to a 32-bit `e_len`). `ei_unused` and `eh_generation` are never read.
Whether an entry is a leaf is decided by `handle->level == handle->max_depth` (root `eh_depth`), **not** by the child's own `eh_depth` (`extent.c:546`).

The problem chain (`2987-3008`), first match wins, `last_lblk = e_lblk + e_len - 1`:

| # | Condition | Problem |
|---|---|---|
| 1 | `e_pblk == 0 \|\| e_pblk < s_first_data_block \|\| e_pblk >= blocks_count` (leaf start or **index leaf pointer**) | PR_1_EXTENT_BAD_START_BLK |
| 2 | `e_lblk < start_block` | PR_1_OUT_OF_ORDER_EXTENTS |
| 3 | `end_block && last_lblk > end_block && !(last_lblk > eof_block && (UNINIT \|\| inode VERITY_FL))` | PR_1_EXTENT_END_OUT_OF_BOUNDS |
| 4 | leaf and `e_len == 0` | PR_1_EXTENT_LENGTH_ZERO |
| 5 | leaf and `e_pblk + e_len > blocks_count` (strict `>`: ending at the last block is legal) | PR_1_EXTENT_ENDS_BEYOND |
| 6 | leaf, dir, `i_size_high == 0`, no `largedir`, `e_lblk + e_len > 1U << (21 - s_log_block_size)` | PR_1_TOOBIG_DIR (latch question PR_1_INODE_TOOBIG first) |

Then (`3010-3022`), leaf, no problem so far, `e_len > 0`: `e_lblk < pb->next_lblock` -> **PR_1_EXTENT_COLLISION**; else `next_lblock = max(next_lblock, e_lblk + e_len)`.
Then (`3028-3038`), `try_repairs`, directory, no problem, UNINIT flag: `PR_1_UNINIT_DBLOCK` (FIX, PREEN_OK): yes -> clears the flag in place via `ext2fs_extent_replace` (**fix-no-loss**, mapping kept). The regular-file twin `PR_1_CLEAR_UNINIT_EXTENT` exists only under `#ifdef CONFIG_DEVELOPER_FEATURES` and `E2F_OPT_CLEAR_UNINIT` (`3039-3052`): off in a default build (U: build config not visible).

Problem handling (`3053-3101`), only when `try_repairs`:
- yes: `ext2fs_extent_delete` of this entry (for an index entry the whole subtree is dropped; blocks stay allocated and are reported later by pass 5, not read), `ext2fs_extent_fix_parents` (U, not read), re-read current; empty root after the last delete: `eh_depth` is reset to 0 (`extent.c:1705-1708`), so the root becomes an empty **leaf** root. **fix-discards-data.** `ctx->invalid_bitmaps` set: skip and restart later instead (`3056-3075`).
- no (`-n`): `goto next`, the entry is skipped and not counted (`3100`).
- `try_repairs == 0` (a lower node reached through an index whose block lies in `block_metadata_map`): the problem is **not even reported** (`3053`, `3109-3125`): `PR_1_CRITICAL_METADATA_COLLISION` instead, restart later unless `-n`; pass 1B reassigns the block.

Ordering subtleties T:
- `start_block` becomes `last_lblk` of the previous leaf extent (`3310`), not `last_lblk + 1`. For two consecutive extents in one node: next `e_lblk < prev_last_lblk` -> **OUT_OF_ORDER** (check 2 fires before the collision test); `e_lblk == prev_last_lblk` -> passes check 2 and fires **COLLISION** (`< next_lblock`); a gap or adjacency is fine. Both are `fix-discards-data` (the later extent is deleted).
- Sibling **index** entries get no direct ascending check: `goto next` skips the `start_block` update (`3175`). An index entry is validated only through its own pointer (check 1), its child's first entry (below), and the child's extents against `end_block` (check 3, where `end_block` = `last_lblk` of the index entry, which for the last index of a node is `path->end_blk` = parent's end, and at the root `ceil(i_size/bs)`, `extent.c:287-289, 509-513`). U for index entries out of order (e_len wraps in 32 bits at `extent.c:568`).
- Check 3 is off at the root (`end_block == 0`): depth-0 files get `PR_1_BAD_I_SIZE` (section 8) for an initialized extent past `i_size`; in a depth >= 1 tree an initialized extent past `i_size` inside the last index range gets PR_1_EXTENT_END_OUT_OF_BOUNDS (clear the extent). An unwritten extent (or any extent of a VERITY inode) past EOF is exempt only when `last_lblk > eof_block`.
- Bigalloc: `has_unaligned_cluster_map` (`2904-2930`) for an extent whose `e_lblk & mask != e_pblk & mask`, or whose lblk cluster repeats with a different pblk cluster: `PR_1_MISALIGNED_CLUSTER` (message only) per block, `mark_block_used` twice per block so pass 1B treats it as duplicate (`3272-3283`). A cluster shared by the end of one extent and the start of the next, same pblk cluster, is accepted and counted once: `blk` is advanced to the next cluster start when `B2C(e_pblk) == B2C(previous_block)` (`3288-3307`).
- Directory extents: gaps in logical blocks offer `PR_1_COLLAPSE_DBLOCK` (FIX, moves the extent down) (`3205-3237`); `ext2fs_add_dir_block2` loops fill missing logical blocks (`3239-3271`).

## 5. Descent, node errors, checksums (`scan_extent_node`, non-leaf branch `3103-3176`)

T. For an index entry (after chain checks pass):
1. Metadata collision of `e_pblk` (not resize inode): `next_try_repairs = 0`, `PR_1_CRITICAL_METADATA_COLLISION`, restart later (`3114-3125`).
2. `ext2fs_extent_get(EXT2_EXTENT_DOWN)` (`extent.c:457-533`), in this order:
   - `!curr || level >= max_depth` -> `EXT2_ET_EXTENT_NO_DOWN`.
   - `blk == path[l].blk` for `l = level..1` (own block and ancestors below the root; **the root has no block, so a root index cannot match**) -> `EXT2_ET_EXTENT_CYCLE` (`472-475`).
   - read the block (error -> that errno).
   - `ext2fs_extent_header_verify(eh, blocksize)`: magic, `eh_entries <= eh_max`, `eh_max` within `[cap-2, cap]` with `cap = (blocksize-12)/12` (so 338..340 at 4 KiB, 82..84 at 1 KiB) -> `EXT2_ET_EXTENT_HEADER_BAD`, level restored.
   - if the `IGNORE_CSUM_ERRORS` fs flag is **not** set (it is not set in this path; only the block-map branch sets it) and `ext2fs_extent_block_csum_verify` fails -> remember `failed_csum`, continue. The verify returns success when `metadata_csum` is off (`lib/ext2fs/csum.c:513-514`); the tail sits at byte `12 + 12*eh_max` (`csum.c:468-475`), crc32c over `csum_seed`, inode number, inode generation (read from the inode table), and bytes `0..tail_offset` (`csum.c:477-500`).
   - `eh_entries == 0` -> `EXT2_ET_EXTENT_NO_DOWN` (level not decremented).
3. Caller (`3128-3137`): errcode set and not `CSUM_INVALID`: `pctx->str = "EXT2_EXTENT_DOWN"`, `problem = PR_1_EXTENT_HEADER_INVALID`. If `!next_try_repairs` return. **If errcode is `EXT2_ET_EXTENT_HEADER_BAD`: `goto report_problem`** = ask PR_1_EXTENT_HEADER_INVALID, yes deletes the **index entry** (not the inode; section 4 delete handling; subtree discarded, **fix-discards-data**). **Any other errcode (NO_DOWN for an empty child, CYCLE, read error): return** with `pctx->errcode` set -> propagates up -> section 3 item 5, `PR_1_EXTENT_ITERATE_FAILURE`, inode cleared with restart (**fix-discards-data**).
4. After a successful DOWN: `if (extent.e_lblk != lblk)` (child's **first** entry vs the index's `ei_block`): `PR_1_EXTENT_INDEX_START_INVALID` (FIX): yes -> `ext2fs_extent_fix_parents` (U: not read; expected to rewrite the index `ei_block`), mapping kept (`3138-3161`).
5. Recurse `scan_extent_node(start = child's first e_lblk, end = this index's last_lblk, ..., next_try_repairs)`. On return `EXT2_EXTENT_UP`, `mark_block_used(blk)`, `num_blocks++` for the node block (`3162-3175`).
6. Checksum: `scan_extent_node` entry sets `failed_csum` when `pctx->errcode == EXT2_ET_EXTENT_CSUM_INVALID` (`2947-2948`, the DOWN return value); after the entry loop, `failed_csum` still set (no repair rewrote the node) -> `PR_1_EXTENT_ONLY_CSUM_INVALID` (FIX): yes -> `ext2fs_extent_replace` of the current extent (rewrites the node, `update_path` recomputes the tail, `extent.c:589-616`) (**fix-no-loss**) (`3320-3327`). A node that fails the checksum **and** has a bad entry is not reported for the checksum if the entry repair rewrote it (`failed_csum = 0`, `3037, 3050, 3097`). Root: no checksum.

A zero-entry **root** index (`eh_depth > 0`, `eh_entries == 0`, header valid): `ext2fs_extent_get(FIRST_SIB)` returns `EXT2_ET_EXTENT_NO_NEXT` (`extent.c:411-417`), which `scan_extent_node` converts to 0 (`3329-3330`): **no error**; the rebuild test (section 6) then offers `PR_1E_CAN_COLLAPSE_EXTENT_TREE` (level 1: `0 < root max_extents 4`). A zero-entry **non-root** node: NO_DOWN -> ITERATE_FAILURE (item 3).

## 6. Extent-tree shape decisions and pass 1E (`extents.c`)

Statistics (`scan_extent_node` `2953-2970`, only when **not** `E2F_OPT_FIXES_ONLY` and not `force_rebuild`, `curr_level < 8`): per level `num_extents += eh_entries`, `max_extents += eh_max`, and for non-root nodes with `eh_entries < eh_max` `max_extents -= 1`. T.
`e2fsck_should_rebuild_extents` (`extents.c:569-618`) T:
1. `force_rebuild` (from BAD_MAX_DEPTH answered yes) -> rebuild with no further prompt.
2. `E2F_OPT_NOOPT_EXTENTS` (`-E no_optimize_extents`, `e2fsck.conf [options] no_optimize_extents`, `unix.c:732-737, 1069-1072`) -> return, no offer.
3. `extents_per_block = (blocksize - 12) / 12` (no checksum-tail adjustment).
4. `info->max_depth > 7` (`MAX_EXTENT_DEPTH_COUNT - 1`, `e2fsck.h:236`) -> `PR_1E_CAN_COLLAPSE_EXTENT_TREE`. (Depth 5 is **not** forced: the condition is `> 7`.)
5. For `i = 0 .. max_depth` (levels of the **pre-scan** `top_info`): if `ei->max_extents - ei->num_extents > extents_per_block` -> `PR_1E_CAN_NARROW_EXTENT_TREE` (level `i`); else for each `j < i` if `ei->num_extents < ext_info[j].max_extents` -> `PR_1E_CAN_COLLAPSE_EXTENT_TREE` (level `i`).
   - Single-leaf depth-1: `leaf entries < 4` -> collapse; exactly 4 -> nothing (EXTENTS-026). Two non-full leaves: counted capacity `2*(eh_max-1)`; with `eh_max = 340`: narrow when `678 - n > 340`, i.e. `n < 338` (EXT4-VAL-EXTENT-013); collapse still wins earlier when `n < 4`.
   - Depth-5 chain, one entry per level (EXTENTS-010): level 1: `1 < 4` -> collapse at level 1.
6. Prompt: `fix_problem(op)`; yes -> `e2fsck_rebuild_extents_later` (`extents.c:28-51`): returns 0 (nothing done, silently) unless `extents` feature on, not `-n`, and (`ino == root` or `ino >= s_first_ino`). **So journal and other reserved inodes are offered but never rebuilt.** Before `E2F_FLAG_ALLOC_OK` (set at end of pass 1, `pass1.c:2184`) it only sets a bit in `inodes_to_rebuild`.
   - `-n`: answer 0, message printed, `PR_NO_OK` keeps the run valid, nothing scheduled: **report-only**. `-p`: `PR_PREEN_NO` makes the answer 0: **report-only**. `-y` / interactive yes: scheduled.
   - `PR_NOT_A_FIX`: an accepted rebuild does not mark the run as "problems fixed".
7. Pass 1E (`rebuild_extents`, `extents.c:405-465`): discards the whole schedule if `!ext2fs_test_valid(fs)` (any earlier answered-no problem without NO_OK) or `ctx->invalid_bitmaps` (`416-422`), or the `extents` feature is off. Otherwise per inode: `rebuild_extent_tree` (`349-380`): skips `i_links_count == 0` and inline inodes; extent inode -> `load_extents` (leaves only, internal nodes freed with `ext2fs_block_alloc_stats2(-1)`, adjacent leaf extents merged when pblk, lblk contiguous, same UNINIT flag and sum `< 2^32`, `extents.c:61-139, 92-110`); block-mapped inode (only via `-E bmap2extent`, `PR_1_NO_BIGALLOC_BLOCKMAP_FILES`) -> `ext2fs_block_iterate3(READ_ONLY, find_blocks)` (`141-197`); then `rewrite_extent_replay` (`199-287`): zero `i_block`, clear and re-open, insert extents re-split at 32768 initialized / 32767 unwritten (`231-254`), `iblk_sub_blocks(blocks_freed)`. Nothing is lost. Failure: `PR_1E_OPTIMIZE_EXT_ERR` (message).
8. `-E bmap2extent` (`E2F_OPT_CONVERT_BMAP`): `e2fsck_rebuild_extents_later` for every block-mapped inode in `check_blocks` (`3550-3557`) (unless a directory to be rehashed). Not default.

## 7. Inline data (`pass1.c`)

Inode-level tests (section 1 items 4-6), all T:
- **Both flags** (`1566-1575`; function `1039-1116`): not applicable if neither `extents` nor `inline_data` is on the volume (`1050-1052`). Special files: `check_extents_inlinedata` (`PR_1_SPECIAL_EXTENTS_IDATA`, clears both flags). Then in order, each only if its test holds **and** its question is answered yes:
  1. `ext2fs_extent_header_verify(i_block)==0` -> `PR_1_CLEAR_INLINE_DATA_FOR_EXTENT`: clears `INLINE_DATA_FL` (**fix-no-loss**).
  2. `i_size < 60 + max_inline_ea_size` (`inode_size - 128 - i_extra_isize` for inodes over 128 bytes, else 0) -> `PR_1_CLEAR_EXTENT_FOR_INLINE_DATA`: clears `EXTENTS_FL` (**fix-no-loss**, `i_block` kept as inline text).
  3. `could_be_block_map` (all 15 `i_block[i] < blocks_count`, `1018-1033`) -> `PR_1_CLEAR_EXTENT_INLINE_DATA_FLAGS`: clears both flags (**fix-no-loss**, now block map).
  4. else `PR_1_CLEAR_EXTENT_INLINE_DATA_INODE` (CLEAR_INODE): `e2fsck_clear_inode` (**fix-discards-data**); `-n`: nothing fixed, the inode continues down the loop with both flags.
  Preen: none of the four has PREEN_OK: **abort**.
- **Inline flag, no `inline_data` on the volume**, `ino >= first_ino` (`1578-1594`): `get_inline_data_ea_size` (`969-993`: `ext2fs_xattrs_open` fails with `EXT2_ET_MISSING_EA_FEATURE` if the volume has neither `ext_attr` nor `inline_data`, `ext_attr.c:1753-1755`). If it succeeds (system.data present) and `PR_1_INLINE_DATA_FEATURE` is answered yes: sets `inline_data` in the superblock (**fix-no-loss**). Otherwise `PR_1_INLINE_DATA_SET` yes -> `e2fsck_clear_inode` (**fix-discards-data**). With the error return, only the CLEAR question is asked.
- **Inline flag, `inline_data` on**, `ino >= first_ino` (`1597-1652`): `get_inline_data_ea_size` = `ext2fs_xattrs_read_inode` then `ext2fs_xattr_get("system.data")` (`ext_attr.c:1047-1131, 1183-1213`). Error codes `BAD_EA_BLOCK_NUM, BAD_EA_HASH, BAD_EA_HEADER, EA_BAD_NAME_LEN, EA_BAD_VALUE_SIZE, EA_KEY_NOT_FOUND, EA_NO_SPACE, MISSING_EA_FEATURE, INLINE_DATA_*, NO_INLINE_DATA, EXT_ATTR_CSUM_INVALID, EA_BAD_VALUE_OFFSET, EA_INODE_CORRUPTED` -> `PR_1_INLINE_DATA_NO_ATTR` (TRUNCATE): yes -> `i_size = 0`, `INLINE_DATA_FL` cleared, `i_block` zeroed, inode written (**no loss** if `i_size` and `i_block` were already empty, else **fix-discards-data**); no -> continues. Any other errno -> **abort** (`E2F_FLAG_ABORT`, `1646-1650`). Preen: not PREEN_OK: **abort**.
  - 128-byte inode: `ext2fs_xattrs_read_inode` skips the in-body area when `EXT2_INODE_SIZE <= 128 + i_extra_isize + 4` (`ext_attr.c:1062-1066`), no EA block -> `EA_KEY_NOT_FOUND` -> NO_ATTR (INLINE-003).
  - EA entry with `e_value_inum != 0` and no `ea_inode` feature: `EXT2_ET_BAD_EA_BLOCK_NUM` (`ext_attr.c:933-935`) -> NO_ATTR. With the feature: the entry is read from the EA inode (valid inode: in range, `EA_INODE_FL`, nonzero links, size equal) and **nothing checks that system.data is in-body**; `check_large_ea_inode` (`pass1.c:328-394`, run later via `check_inode_extra_space`) checks only the EA inode's validity.
  - `system.data` present on an inode **without** `INLINE_DATA_FL`: no test anywhere in this path (U for `check_ea_in_inode` only checking structure, `461-603`).
  - Reserved inodes (`ino < first_ino`) skip all three tests.
- `check_blocks_inline_data` (`3420-3461`): regular files return immediately (no size or content test). Directories: `ext2fs_add_dir_block2(ino, 0, 0)` (the `i_block` part); `ext2fs_inline_data_size` (`inline_data.c:92-113`, `60 + len(system.data)`, a missing system.data counts as 0 here) with `IGNORE_CSUM_ERRORS`; error -> return silently; `size <= 60` -> only block 0; else block 1 too. Dirent contents are checked in pass 2 (not read).
- Directory size (`check_blocks` `3622-3640`): `INLINE_DATA_FL`: `err || sz != i_size` -> `bad_size = 7`, `pctx->num = sz` (0 on error) -> `PR_1_BAD_I_SIZE` (FIX, PREEN_OK, `3667-3683`): yes -> `i_size = sz` (**fix-no-loss**), but if the result is 0 (error path, or `sz == 0`) the inline flag is cleared and `i_block` zeroed (`3674-3679`) (**fix-discards-data**).
- Inline directories and `EXT2_INDEX_FL`: `handle_htree` (`3580-3587`, `2772-2858`): `ext2fs_bmap2` on an inline inode returns `EXT2_ET_INLINE_DATA_NO_BLOCK` (`lib/ext2fs/bmap.c:343-344`) -> `PR_1_HTREE_BADROOT` (CLEAR_HTREE, PREEN_OK): yes -> clears `EXT2_INDEX_FL` (**fix-no-loss**, `3581-3583`); no -> `e2fsck_add_dx_dir(.., last_block+1)` (U).
- Regular inline file size: only the generic limits apply, section 8 (`size > ext2_max_sizes[log]` -> `bad_size 4`, `PR_1_BAD_I_SIZE`; the fix computes `(last_block+1)*bs = 0` and clears the inline flag).
- Not checked: that `i_size` relates to the inline bytes of a regular file; `i_block` bytes of an inline file; whether the inline file is larger than a page.

## 8. `i_size`, `i_blocks`, empty directories (`check_blocks` `3567-3699`)

T.
- `num_blocks` (in clusters) starts with the in-body EA inode quota blocks and gains the EA block (`3482, 3506-3510`), then the walk adds data, IND/DIND/TIND blocks and extent tree nodes (`3173-3174` for nodes, `3301-3307` for extent data). After the walk: `*= bs/512` unless (`huge_file` and `HUGE_FILE_FL`), then `*= cluster_ratio` (`3611-3614`).
- `PR_1_BAD_I_BLOCKS` when `creator_os != HURD` and (`num_blocks != ext2fs_inode_i_blocks` (raw `i_blocks | i_blocks_hi<<32` with `huge_file`, `blknum.c:80-86`) **or** (`huge_file` and `HUGE_FILE_FL` and `l_i_blocks_hi != 0`)) (`3687-3699`; the second term fires whenever hi is nonzero with HUGE_FILE_FL). Fix: `i_blocks = num_blocks`, hi = `num_blocks >> 32`: **fix-no-loss**.
- Sizes (`3621-3665`), `size = EXT2_I_SIZE`:
  - directory: inline (section 7); else `size & (bs-1)` -> bad_size 5; `nblock > last_block+1` -> 1; `nblock < last_block+1` and difference `> s_prealloc_dir_blocks` -> 2.
  - non-directory: `last_init_lblock >= 0 && size < last_init_lblock * bs && !VERITY_FL` -> **bad_size 3** (so `i_size` may equal exactly `last_init_lblock*bs`; the last initialized block may lie wholly beyond EOF by one block); else block-mapped (not `extent_fs && EXTENTS_FL`) and `size > ext2_max_sizes[s_log_block_size]` -> bad_size 4 (`ext2_max_sizes = (12 + p + p^2 + p^3) * bs`, `p = bs/4`, `pass1.c:1260-1266`); else extent file and `size > 2^(32+log2 bs) - 1` -> bad_size 6.
  - `last_init_lblock` is the last initialized leaf extent's last block for extent regular files (`3311-3313`; unwritten extents do not move it), the last `blockcnt >= 0` for block maps (`3537`).
  - Symlinks are skipped (`3667`).
  - `PR_1_BAD_I_SIZE` (FIX, PREEN_OK): yes -> `i_size = (last_block + 1) * bs` where `last_block` is the **last visited** extent's last block (`pctx->num`, `3669-3673`); `last_block = ~0` (no mapping) gives 0. **fix-no-loss** (size changes, mapping kept). Under `-n`: report-only.
- Extent covering `ee_block + ee_len` past `2^32` (no wrap check anywhere in `scan_extent_node`): for an **initialized** leaf, `last_init_lblock = e_lblk + e_len - 1 >= 2^32` makes either bad_size 3 (`size < last*bs`) or bad_size 6 (`size > 2^(32+bits)-1`) true for every `i_size`, so `PR_1_BAD_I_SIZE` fires (U whether the fixed size converges: the fix writes `(last_block+1)*bs`, which is again > the bad_size 6 bound). An **unwritten** wrapped extent leaves `last_init_lblock` alone: not detected. A directory extent: `PR_1_TOOBIG_DIR` first (section 4 check 6).
- Extent files at the representable edge: extent ending at logical `0xFFFFFFFE` or `0xFFFFFFFF` is initialized-valid only when `i_size` lies in `[last*bs, 2^(32+bits) - 1]` (windows of about one block); otherwise `PR_1_BAD_I_SIZE`.
- `PR_1_ZERO_LENGTH_DIR` (CLEAR, PREEN_OK): `num_blocks == 0`, directory, not inline: yes -> `e2fsck_clear_inode(flags 0)` (`3589-3596`). An empty extent root on a directory goes here.
- `PR_1_NO_BIGALLOC_BLOCKMAP_FILES` (`3706-3715`): `bigalloc`, regular or dir, `ext2fs_inode_data_blocks2 > 0` (raw i_blocks minus one EA cluster when `i_file_acl`, `blknum.c:68-75`), `ino == root || ino >= first_ino`, neither EXTENTS_FL nor INLINE_DATA_FL -> FIX: yes -> `e2fsck_rebuild_extents_later` (no effect without the `extents` feature, or under `-n`, or for reserved inodes; section 6 item 6) -> pass 1E converts the block map to an extent tree (**fix-no-loss**). Not PREEN_OK: **abort** in preen.

## 9. Shared and duplicate blocks (`mark_block_used`, pass 1B)

T.
- `mark_block_used` (`pass1.c:2394-2423`): block already in `block_found_map` -> if the volume has `shared_blocks` and not `-E unshare_blocks`: **return, nothing recorded**; else mark `block_dup_map`. Otherwise mark found. `mark_blocks_used` (`2429-2440`) takes the range shortcut when the whole range is clear.
- After the loop: `block_dup_map` present -> `-p` prints `PR_1_DUP_BLOCKS_PREENSTOP` (PROMPT_NONE) then still runs `e2fsck_pass1_dupblocks` (`pass1.c:2172-2177`); the clone question halts in preen (`PR_1D_CLONE_QUESTION` lacks PREEN_OK).
- Pass 1B (`pass1b.c:289-373`): scans every inode in `inode_used_map` (and the bad-blocks inode) with `block_iterate3(READ_ONLY)`; each duplicate block hits `process_pass1b_block` (`375-428`); `add_dupe` per (inode, cluster) when `blockcnt < 0` (an IND/DIND/TIND or extent node block), or the logical cluster changed, or the physical cluster changed (`421-422`). `add_dupe` counts `num_bad` per call (`121-170`), so a block named twice by one inode (the IND block that lists itself: once as the IND block with `blockcnt < 0`, once as data) has `num_bad = 2`.
- Pass 1D (`pass1b.c:497-624`): `file_ok` stays 1 only if every cluster has `num_bad <= 1` and none lies in `block_metadata_map` (`543-548`). Not ok: list files; `PR_1D_CLONE_QUESTION` (CLONE, NO_OK) unless `-E unshare_blocks`; yes -> `clone_file` (`914-1018`: each shared block is copied to a new block, the pointer rewritten via `BLOCK_CHANGED`, EA block too): **fix-no-loss**. No/`-n`: `PR_1D_DELETE_QUESTION` (DELETE, no NO_OK) and, if also no, `ext2fs_unmark_valid`: **report-only**, not clean. Clone failure: `PR_1D_CLONE_ERROR`, then the delete question.
- `shared_blocks` volume: pass 1B is not entered for shared blocks, because `block_dup_map` is never set; `i_blocks` is still the per-file sum (`3482-3511`, `3611-3614`); pass 5's bitmap comes from `block_found_map`. Result: **no-change** (EXTENTS-034). With `-E unshare_blocks` (`E2F_OPT_UNSHARE_BLOCKS`): clones without asking (`pass1b.c:604`) and clears the feature when nothing remains (`249-264`).
- A block mapped by a **linked-count-0** inode is not counted (section 1 item 2).

## 10. Switches summary

| Switch | Effect on this trace | Default |
|---|---|---|
| `-n` / `-y` / `-p` | sections 0-9 | interactive |
| `-E fixes_only` or env `E2FSCK_FIXES_ONLY` | no tree statistics, no optimize offers (`2953`, `extents.c:514`); `max_depth > 7` and BAD_MAX_DEPTH still apply | off |
| `-E no_optimize_extents` or `e2fsck.conf [options] no_optimize_extents` | `should_rebuild` returns before the narrow/collapse tests (`extents.c:581-582`); `force_rebuild` from BAD_MAX_DEPTH still rebuilds | off |
| `-E bmap2extent` | every block-mapped inode scheduled for pass 1E (`pass1.c:3550-3557`, `extents.c:480-484`) | off |
| `-E unshare_blocks` | section 9 | off |
| `-D` (compress dirs) | directories skip the rebuild offer (`pass1.c:3405-3407`, `rehash.c:66-73`) | off |
| `e2fsck.conf [problems]` | per-code flag overrides, `max_count` suppresses messages | none |
| `CONFIG_DEVELOPER_FEATURES` | `PR_1_CLEAR_UNINIT_EXTENT` and `E2F_OPT_CLEAR_UNINIT` (`pass1.c:3039-3052`) | U (build config; normally off) |
| `WORDS_BIGENDIAN` | byte swaps in `could_be_block_map` and the extent-flag tests | U (host) |
| Volume features | `extents`, `inline_data`, `ext_attr`, `ea_inode`, `bigalloc`, `huge_file`, `metadata_csum` (extent-block checksum and itable_unused skipping), `largedir`, `64bit`, `shared_blocks`, creator OS Hurd (skips `i_blocks`) | per image |
| Block size | `ext2fs_max_extent_depth` 5/5/4/4/3 for 1K/2K/4K/8K/64K; extents per block 84/169/340/681/5461 | per image |

## 11. Index: record ID -> section and what pass 1 does

Result column is what the trace settles for `checker`; "no-change" = pass 1 raises nothing and no later check read here changes the image. `not covered` names what was not read.

| ID | Section | Pass 1 result |
|---|---|---|
| EXT4-VAL-BLOCKMAP-001..005 | 2, 8 | no-change (valid pointers marked once, `i_blocks` = (data+IND/DIND/TIND) x bs/512; `i_size` within `ext2_max_sizes`) |
| EXT4-VAL-BLOCKMAP-004 | 2, 8 | no-change; `i_size >= last_block*bs` needed (bad_size 3). Whether the writer left mapped zero blocks: not covered (writer) |
| EXT4-VAL-BLOCKMAP-005 | 2, 8 | no-change when owned blocks < `max_blocks` (2^29 at 4 KiB, 2^31 at 1 KiB; a file owning that many triggers `PR_1_TOOBIG_REG`, an `i_size` above `ext2_max_sizes` triggers bad_size 4) |
| EXT4-VAL-BLOCKMAP-006 | 2 | no-change (`0xFFFFFFFF < 2^32` blocks, unsigned compare, `process_block` 3861); bitmap width for block 2^32-1: U (`ext2fs_allocate_*bitmap` not read) |
| EXT4-VAL-BLOCKMAP-006 | 2 | no-change when `P < blocks_count` (unsigned) |
| EXT4-VAL-BLOCKMAP-002 | 2, 8 | no-change (`3955-3956` counts IND/DIND/TIND); a short `i_blocks` -> PR_1_BAD_I_BLOCKS |
| EXT4-VAL-INODE-006 | 3, 5 | no-change for a valid empty header (`eh_entries 0`, `eh_max 2..4`); an all-zero `i_block` with EXTENTS_FL -> PR_1_MISSING_EXTENT_HEADER; empty extent directory -> PR_1_ZERO_LENGTH_DIR |
| EXT4-EXTENTS-002, -003 | 3, 4 | no-change |
| EXT4-VAL-EXTENT-002 | 5, 6 | leaf with fewer than 4 entries: PR_1E_CAN_COLLAPSE_EXTENT_TREE offer; 4 or more: no-change |
| EXT4-VAL-EXTENT-003, -006, -007 | 5, 6 | no-change unless a level meets the narrow/collapse tests of section 6 (U: depends on entry counts) |
| EXT4-VAL-EXTENT-005 | 3, 6 | no PR_1_EXTENT_BAD_MAX_DEPTH at any block size (limit 5 at 1K/2K, 4 at 4K/8K; depth 4 is not above either, strict `<` at `pass1.c:3378`). Narrow/collapse offers depend on node fill (section 6); the claim about libext2fs-built trees: U |
| EXT4-VAL-EXTENT-005 | 3, 6 | depth 5: no BAD_MAX_DEPTH at 1K/2K (limit 5); **PR_1_EXTENT_BAD_MAX_DEPTH at 4K/8K** (5 > 4); one entry per level -> PR_1E_CAN_COLLAPSE_EXTENT_TREE at level 1 (`extents.c:604-609`) |
| EXT4-EXTENTS-003, -012 | 6 | no-change, stats: a non-root block below `eh_max` counts `eh_max-1` |
| EXT4-VAL-CSUM-001 | 5 | no-change (`csum.c:513-514`) |
| EXT4-VAL-EXTENT-006, -016 | 4 | no-change when `e_pblk` / `ei_leaf` (+ hi<<32) is below `blocks_count`; else PR_1_EXTENT_BAD_START_BLK |
| EXT4-VAL-EXTENT-008 | 4 | no-change (`ee_len 0x8000` = initialized, 32768) |
| EXT4-VAL-EXTENT-008, -021 | 4, 6 | no-change in pass 1 (no adjacency test); a rebuild merges and re-splits (`extents.c:98-103, 231-254`) |
| EXT4-VAL-EXTENT-009, -020 | 4, 8 | no-change for a regular file (UNINIT flag, `last_init_lblock` unmoved); a directory: PR_1_UNINIT_DBLOCK |
| EXT4-VAL-EXTENT-011 | 4, 8 | no-change (unwritten past EOF exempt, `2995-2996`; root end test off) |
| EXT4-VAL-EXTENT-017 | 4 | no-change |
| a removed case | 6 | PR_1E_CAN_NARROW_EXTENT_TREE when `n < 338` (4 KiB, `eh_max` 340 each) else none; collapse first when `n < 4`; fix-no-loss under `-y`, report-only under `-n`/`-p` |
| EXT4-VAL-EXTENT-002 | 6 | PR_1E_CAN_COLLAPSE_EXTENT_TREE when the leaf holds `< 4`, none at exactly 4; same mapping of answers |
| EXT4-VAL-EXTENT-012, -030 | 8 | no-change only when `i_size` is in the one-block window `[last*bs, 2^(32+bits)-1]`; otherwise PR_1_BAD_I_SIZE |
| EXT4-BIGALLOC-001 | 4 | no-change (aligned) |
| EXT4-BIGALLOC-001 | 4 | no-change (cluster counted once, `3288-3307`) |
| EXT4-VAL-SUPER-010 | 9 | no-change with `shared_blocks`; without it: PR_1D_CLONE_QUESTION |
| a removed case | 1, 8 | pass 1 sees only reachable nodes; first stage no-change in pass 1 (orphan leaf is a pass 5 matter, not covered); second stage PR_1_BAD_I_BLOCKS when `i_blocks` still counts the moved blocks |
| EXT4-VAL-EXTENT-002 | 5 | PR_1_EXTENT_HEADER_INVALID (`HEADER_BAD`), index entry deleted, root becomes empty leaf (`extent.c:1705-1708`), then PR_1_BAD_I_BLOCKS and the PR_1E collapse offer; fix-discards-data. Leaf block bit in the bitmap: pass 5, not covered |
| a removed case, -983 | 1 | linked count 0 and `ino >= first_ino`: PR_1_ZERO_DTIME only if `i_dtime == 0 && i_mode`, then skipped; its leaf block and blocks never counted; pass 5/4 effects not covered; vocabulary: fix-no-loss |
| a removed case, -611 | 4 | not covered (kernel policy); the forms are ordinary extents to pass 1 |
| EXT4-VAL-EXTENT-001 | 1, 2 | block map read unless `i_block` parses as an extent header (PR_1_UNSET_EXTENT_FL); otherwise no-change |
| EXT4-VAL-EXTENT-016 | 3, 4 | no-change: `ei_unused`, `eh_generation` never read (`extent.c:166-189, 541-569`) |
| EXT4-VAL-EXTENT-014 | 3 | no-change (`eh_max` 2 or 3 passes `eh_max >= cap-2`) |
| EXT4-VAL-EXTENT-014 | 5 | no-change: tail located by `eh_max` (`csum.c:468-475`) |
| a removed case | 4, 6 | no-change (no adjacency test) |
| EXT4-VAL-EXTENT-015 | 5 | no-change (child's first `e_lblk == ei_block`) |
| EXT4-VAL-INLINE-001..005 | 7 | no-change (`system.data` found, regular file: no size test; `i_size` within `ext2_max_sizes`) |
| EXT4-VAL-INLINE-010, -009 | 7 | no-change for the inline tests; EA block internals (`check_ext_attr`): not covered |
| EXT4-VAL-INLINE-004..013, -015, -016 | 7 | pass 1: no-change, blocks 0 (and 1) registered; dirent checks in pass 2: not covered |
| EXT4-VAL-INLINE-001 | 7 | no-change (block directories) |
| EXT4-VAL-INLINE-006 | 7 | PR_1_INLINE_DATA_NO_ATTR (TRUNCATE, not PREEN_OK) when `system.data` is absent: size 0, flag cleared, `i_block` zeroed; no loss when already empty |
| EXT4-VAL-INLINE-007 | 7, 8 | no-change unless `i_size > ext2_max_sizes` (then bad_size 4 and the fix empties the file) |
| EXT4-VAL-EXTENT-021 | 3, 8 | empty valid root: no-change; one-extent root: marked and counted, PR_1_BAD_I_BLOCKS if `i_blocks` lags; stale-bytes root without a valid header: PR_1_MISSING_EXTENT_HEADER (lead) |
| EXT4-VAL-INLINE-008 | 7 | pass 1: PR_1_BAD_I_SIZE (bad_size 7) if `i_size != 60 + len`; PR_2_BAD_INLINE_DIR_SIZE: not covered (pass 2) |
| EXT4-VAL-INLINE-005 | 7 | pass 1: no-change; PR_3_LPF_INLINE_DATA: not covered (pass 3) |
| EXT4-VAL-INLINE-009 | 7 | no-change (no inline size test for regular files) |
| EXT4-VAL-BLOCKMAP-010..007 | 2 | no-change (zero pointers and zero IND entries skipped) |
| EXT4-VAL-EXTENT-018..011 | 4, 8 | no-change (holes are not tested; an empty extent root with a size is valid) |
| a removed case | 4 | no-change (zero-filled data is not inspected) |
| EXT4-VAL-EXTENT-003 | 4 | no-change (the gap lies inside the first leaf's index range) |
| EXT4-BIGALLOC-001 | 4, 8 | no-change (cluster counted whole, `3301-3307`) |
| EXT4-GRD-BLOCKMAP-015, EXT4-GRD-BLOCKMAP-016 | 2, 9 | direct illegal pointer: PR_1_ILLEGAL_BLOCK_NUM (latch question PR_1_INODE_BLOCK_LATCH), fix-discards-data; 12th: PR_1_TOO_MANY_BAD_BLOCKS clear inode; illegal IND/DIND/TIND under `-n`: PR_1_BLOCK_ITERATE abort; `-p`: abort. A pointer equal to `s_first_data_block` raises nothing in pass 1 and is caught in pass 1B (metadata share, clone) |
| EXT4-INV-BLOCKMAP-002 | 8 | PR_1_NO_BIGALLOC_BLOCKMAP_FILES (fix-no-loss, pass 1E); PR_1_ILLEGAL_BLOCK_NUM only if a pointer is out of range: no bigalloc-specific path produces it (not covered) |
| EXT4-GRD-BLOCKMAP-017 | 2 | PR_1_TOOBIG_REG (latch question PR_1_INODE_TOOBIG), fix-discards-data: pointers from that block on are zeroed; threshold section 2 item 2 |
| EXT4-GRD-BLOCKMAP-017 | 2, 9 | self-referencing IND: no abort; second claim -> `block_dup_map`; 1D: `num_bad = 2` -> PR_1D_CLONE_QUESTION, fix-no-loss (clone), `-n` report-only |
| EXT4-CHK-EXTENT-022 | 3, 5 | root: PR_1_MISSING_EXTENT_HEADER (clear inode); non-root: PR_1_EXTENT_HEADER_INVALID (delete index entry); fix-discards-data |
| EXT4-INV-EXTENTS-002 | 4, 5 | child `eh_depth` never read: not-detected when the root depth matches the real depth; a wrong **root** `eh_depth` is detected indirectly (leaf parsed as index: PR_1_EXTENT_BAD_START_BLK or header errors) |
| EXT4-GRD-EXTENT-023 | 3, 5, 6 | root depth above the limit: PR_1_EXTENT_BAD_MAX_DEPTH (fix-no-loss: force rebuild, only for `ino >= first_ino`); mismatched real tree: PR_1_EXTENT_BAD_START_BLK / header errors, fix-discards-data |
| EXT4-GRD-EXTENT-024, -005, -5000 | 3, 5 | `eh_entries > eh_max`, or `eh_max` outside `[cap-2, cap]` (root `[2,4]`): same as -001 |
| EXT4-GRD-EXTENT-026 | 5, 6 | non-root index with 0 entries: PR_1_EXTENT_ITERATE_FAILURE (clear inode, restart); **root** index with 0 entries: only PR_1E_CAN_COLLAPSE_EXTENT_TREE (fix-no-loss under `-y`, rebuilt as an empty extent file) |
| EXT4-GRD-EXTENT-027 | 5 | leaf block with 0 entries: PR_1_EXTENT_ITERATE_FAILURE |
| EXT4-GRD-EXTENT-028 | 4 | PR_1_EXTENT_LENGTH_ZERO (check 4), delete extent, fix-discards-data |
| EXT4-GRD-EXTENT-029 | 8 | no wrap test; an initialized extent whose end exceeds `0xFFFFFFFF` is caught only as PR_1_BAD_I_SIZE (regular file) or PR_1_TOOBIG_DIR (directory); unwritten: not-detected |
| EXT4-GRD-EXTENT-030, EXT4-GRD-EXTENT-031, EXT4-GRD-EXTENT-032 | 4 | start: PR_1_EXTENT_BAD_START_BLK (accepts `== s_first_data_block`, rejects 0); end: PR_1_EXTENT_ENDS_BEYOND (`> blocks_count`); fix-discards-data |
| EXT4-GRD-EXTENT-033 | 4 | index `ei_leaf`: PR_1_EXTENT_BAD_START_BLK, fix-discards-data (subtree) |
| EXT4-INV-EXTENTS-012 | 4 | leaf overlap: PR_1_OUT_OF_ORDER_EXTENTS (start before the previous last block) or PR_1_EXTENT_COLLISION (start equal to the previous last block); sibling index order: no direct test (U) |
| EXT4-INV-EXTENTS-013 | 5 | PR_1_EXTENT_INDEX_START_INVALID (FIX via `ext2fs_extent_fix_parents`, not read), fix-no-loss |
| EXT4-INV-EXTENTS-014 | 4 | PR_1_EXTENT_END_OUT_OF_BOUNDS (not at the root level); exemptions as chain check 3 |
| EXT4-CHK-EXTENT-034 | 5 | PR_1_EXTENT_ONLY_CSUM_INVALID, fix-no-loss; needs `metadata_csum` |
| EXT4-VAL-EXTENT-035 | 4 | PR_1_UNINIT_DBLOCK, fix-no-loss |
| EXT4-INV-EXTENTS-017 | 4 | PR_1_TOOBIG_DIR (check 6; latch question first), fix-discards-data |
| EXT4-VAL-GROUP-034 | 1 | PR_1_EXTENT_FEATURE (fix-no-loss, sets feature) if the header verifies, else PR_1_EXTENTS_SET (clear inode, fix-discards-data) |
| EXT4-GRD-EXTENT-036 | 5 | loop to the node's own block or an ancestor at level >= 1: `EXT2_ET_EXTENT_CYCLE` -> PR_1_EXTENT_ITERATE_FAILURE (clear inode); a loop through the root index is not matched (root has no block) |
| EXT4-INV-EXTENTS-021 | 3, 6 | PR_1_EXTENT_BAD_MAX_DEPTH, fix-no-loss, rebuild only for `ino >= first_ino` |
| EXT4-INV-EXTENTS-022 | 8 | depth 0: PR_1_BAD_I_SIZE (bad_size 3), fix-no-loss; in a tree of depth >= 1 and inside the last index range: PR_1_EXTENT_END_OUT_OF_BOUNDS first |
| EXT4-INV-EXTENTS-023 | 3, 6 | PR_1_EXTENT_BAD_MAX_DEPTH, report-only for `ino < first_ino` (the journal inode is never rebuilt, `extents.c:34`); fix-no-loss for ordinary inodes |
| EXT4-INV-INLINE-001 | 7 | four outcomes of section 7 (three fix-no-loss, one fix-discards-data), preen aborts |
| EXT4-VAL-INLINE-012 | 7 | PR_1_INLINE_DATA_FEATURE (fix-no-loss) or PR_1_INLINE_DATA_SET (fix-discards-data); `ino >= first_ino` only |
| EXT4-INV-INLINE-003 | 7 | PR_1_INLINE_DATA_NO_ATTR (truncate), fix-discards-data |
| EXT4-INV-INLINE-004 | 7 | not-detected when `ea_inode` is on and the EA inode is valid; without `ea_inode`: PR_1_INLINE_DATA_NO_ATTR through `EXT2_ET_BAD_EA_BLOCK_NUM` |
| EXT4-INV-INLINE-005 | 7 | not-detected in this path |
| EXT4-GRD-DIR-018 | 7 | pass 1 registers block 0 only; PR_2_MISSING_DOT_DOT: not covered (pass 2) |
| EXT4-GRD-INLINE-013 | 7, 8 | PR_1_BAD_I_SIZE (bad_size 7), fix-no-loss, size := `60 + len` |
| EXT4-VAL-DIR-023 | 7 | not covered (pass 2 `PR_2_DIR_CORRUPTED`, `PR_2_BAD_INO`, `PR_2_FINAL_RECLEN`; only their prompts are in `problem.c:1481, 1568, 1621`) |
| EXT4-INV-INLINE-009 | 7 | PR_1_HTREE_BADROOT via `ext2fs_bmap2` -> `INLINE_DATA_NO_BLOCK`; clears `EXT2_INDEX_FL`, fix-no-loss |
