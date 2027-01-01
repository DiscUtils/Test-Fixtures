# Trace: debugfs as a field-edit build method (e2fsprogs v1.47.4)

Sources: `e2fsprogs` = `e2fsprogs/v1.47.4`, `linux` = `linux/v7.3`. Pointer form `path:line symbol`; paths are relative to the
source root. Marks: `traced` = followed in the code, `assumed` = not followed (reason given), `unobserved` = code does not settle it
(Phase 2 observes).

Inputs: 62 lines, 23 `field_edit` (cases) and 39 `break` (invariants). No `recipe` line and no `base_layout` line: the
**Base layouts** section therefore gives layout rules (extents, quota, inode, superblock, group descriptor), not per-base layouts.
Commands the inputs use: `ssv set_super_value`, `sif set_inode_field`, `set_bg set_block_group`, `setb`, `seti`, `clri`,
`copy_inode`, `link/ln`, `unlink`, `write`, `punch`, `fallocate`, `feature`, `zap_block`, `extent_open/root_node/split_node/
replace_node/extent_close`, `bmap`, `ffb`, plus read-only `ex`, `stat`, `bd`, `bmap`.

---

## 1. Session model (applies to every command)

| Topic | What the code does | Pointer |
|---|---|---|
| Command forms | `-R "<one request>"` runs exactly one request; `-f <file>` runs one command per line; interactive otherwise. Extent commands exist only after `extent_open` in the same session, so `extent_open ... split_node ... extent_close` needs `-f` | `debugfs/debugfs.c:2666-2677` main; `debugfs/debugfs.c:2487-2531` source_file; `debugfs/extent_inode.c:113` ss_add_request_table |
| Exit status | `-R`: nonzero only if the request line cannot be parsed. `-f`: counts only lines `ss_execute_line` rejects. A command that fails (`com_err`) returns void: **exit status 0 on a failed command**. The builder must read stderr/stdout | `debugfs/debugfs.c:2666-2672,2522-2526`; every `do_*` returns void |
| Read-write | needs `-w` (sets `EXT2_FLAG_RW`). Without it: `CHECK_FS_RW` commands print "Filesystem opened read/only"; `zap_block`, `setb`, `freeb`, `seti`, `features <arg>` check it | `debugfs/debugfs.c:2606-2608`; `debugfs/util.c:171-178,364`; `debugfs/zap.c:44` |
| Open flags | `EXT2_FLAG_SOFTSUPP_FEATURES | EXT2_FLAG_64BITS | EXT2_FLAG_THREADS` (+ RW with `-w`, + `IGNORE_CSUM_ERRORS` with `-n`, + `SKIP_MMP|IGNORE_SB_ERRORS` with `-c`) | `debugfs/debugfs.c:2544-2545,2602-2603,170-171` |
| Superblock checksum on open | invalid `s_checksum` (metadata_csum on): open retries 3 times, then debugfs retries once with `IGNORE_CSUM_ERRORS` and prints "Checksum errors in superblock!  Retrying..." | `lib/ext2fs/openfs.c:241-250`; `debugfs/debugfs.c:182-187` |
| Feature refusal on open | unknown incompat bit: refused (`EXT2_ET_UNSUPP_FEATURE`) unless `-f`/`EXT2_FLAG_FORCE`; unknown ro_compat bit refused only for RW open | `lib/ext2fs/openfs.c:275-302` |
| Group descriptor checksums on open | not verified (no `group_desc_csum_verify` in open) | `lib/ext2fs/openfs.c` (no call; grep of `csum` lists only 241-248, 389, 501-510) |
| Bitmaps | read at open unless `-c`. A stale **block/inode bitmap checksum** (metadata_csum) fails the read: "while reading allocation bitmaps", the filesystem is closed and every later command prints "Filesystem not open" (not with `-n`). A BLOCK_UNINIT/INODE_UNINIT group whose descriptor checksum verifies is not read, it is synthesised | `debugfs/debugfs.c:198-205`; `lib/ext2fs/rw_bitmaps.c:363-427` |
| MMP | with `mmp` feature and RW, open runs `ext2fs_mmp_start` (writes the MMP block, waits) | `lib/ext2fs/openfs.c:516-525` (`unobserved` timing) |
| Backups | `ext2fs_open` sets `EXT2_FLAG_MASTER_SB_ONLY` always. Flush then writes only the primary superblock and the primary descriptor blocks; **backup superblocks and backup descriptor tables stay as the earlier writer left them** (they only change with `close_filesys -a` inside a `-f` session) | `lib/ext2fs/openfs.c:149`; `lib/ext2fs/closefs.c:390-404`; `debugfs/debugfs.c:346-372` |
| Undo | `-z <file>` only; no undo file otherwise | `debugfs/debugfs.c:173-177` |
| Time | `SOURCE_DATE_EPOCH` / `E2FSPROGS_FAKE_TIME` fix "now" for `s_wtime` and new-inode timestamps | `lib/ext2fs/openfs.c:152-160` |
| Close (end of main) | `close_filesystem`: writes inode bitmap if `IB_DIRTY`, block bitmap if `BB_DIRTY`, then `ext2fs_close_free` | `debugfs/debugfs.c:324-344,2681-2682` |

### 1.1 What closing rewrites (`ext2fs_close2` -> `ext2fs_flush2`)

| Step | Condition | Effect | Pointer |
|---|---|---|---|
| bitmaps | `fs->write_bitmaps` set at read time and a dirty flag | `write_bitmaps`: for **every** non-UNINIT group writes the bitmap block, sets the bitmap checksum in the descriptor, calls `ext2fs_group_desc_csum_set(group)`, sets `EXT2_FLAG_DIRTY`. Groups with `BLOCK_UNINIT` (`INODE_UNINIT`) are skipped for the block (inode) bitmap and get no checksum update | `lib/ext2fs/rw_bitmaps.c:673-679,94-96,114-119,137-151` |
| `s_kbytes_written` | field non-zero (mke2fs sets 1 when flex_bg, huge_file, gdt_csum, dir_nlink, metadata_csum or extra_isize is on) and bytes were written | adds written KiB (+ descriptor blocks); if not DIRTY it forces `SUPER_ONLY|DIRTY`. So **any RW session that wrote anything rewrites the primary superblock** (new `s_wtime`, new `s_kbytes_written`, new `s_checksum`) | `lib/ext2fs/closefs.c:496-507`; `misc/mke2fs.c:3360-3366` |
| flush entry | DIRTY | `s_wtime = now`; `s_block_group_nr = 0` | `closefs.c:304-305` |
| backups | not `MASTER_SB_ONLY` | writes backup superblocks with `s_state` minus VALID_FS and `needs_recovery` cleared, `s_block_group_nr` = group, checksum recomputed. **Skipped in debugfs** (flag set at open) | `closefs.c:322-328,390-395,253-271` |
| descriptors | not `SUPER_ONLY` | writes the in-memory descriptor table to the primary location(s) (`old_desc_blk`, meta_bg blocks); **does not recompute any descriptor checksum** | `closefs.c:396-412` |
| primary superblock | always | restores `s_state` and `s_feature_incompat` from before the backup pass (so the primary keeps `needs_recovery` and VALID_FS), `ext2fs_superblock_csum_set` (only when metadata_csum is on), writes only the 16-bit words that differ from the copy read at open | `closefs.c:427-446,192-233` |
| not touched | | inode table, inode checksums, extent blocks, quota files, journal | |

### 1.2 Checksum matrix (who recomputes what)

| Structure | Recomputed by | Not recomputed by | Pointer |
|---|---|---|---|
| inode (`i_checksum_lo`, and `_hi` when `i_extra_isize >= 4`) | every inode write through the library: `sif`, `clri`, `copy_inode`, `write`, `punch`, `fallocate`, extent commands (`link`/`unlink` only read the inode). Computed over the **whole** `s_inode_size` bytes with the checksum fields zeroed, seed = crc32c(~0, uuid) (or `s_checksum_seed`), then inum LE32, then `i_generation` | `zap_block` on an inode-table block; `sif <ino> checksum <v>` (written with `WRITE_INODE_NOCSUM`) | `lib/ext2fs/csum.c:621-649,694-714,33-41`; `lib/ext2fs/inode.c:960-964`; `debugfs/set_fields.c:232-233,908-914` |
| superblock `s_checksum` (offset 1020) | every flush of the primary (crc32c(~0, first 1020 bytes)) | backups (not written) | `csum.c:83-127`; `closefs.c:435` |
| group descriptor `bg_checksum` (offset 30:2) | `ext2fs_group_desc_csum_set` from: `write_bitmaps` (all non-UNINIT groups, only when a bitmap is dirty), `ext2fs_block_alloc_stats2`, `..._range`, `ext2fs_inode_alloc_stats2`, `clear_block_uninit`, `set_bg <n> checksum calc` | **`set_bg` with any other field; `ssv`; closing a session with no dirty bitmap** | `csum.c:716-804`; `rw_bitmaps.c:118,150`; `alloc_stats.c:48,79,145`; `debugfs/set_fields.c:714-725,975-978` |
| descriptor algorithm | metadata_csum: `crc32c(seed, group LE32, whole descriptor of EXT2_DESC_SIZE with checksum 0) & 0xFFFF`; gdt_csum (uninit_bg without metadata_csum): crc16(~0, uuid, group, descriptor except checksum) | | `csum.c:737-781` |
| block bitmap / inode bitmap checksum (in descriptor: lo 24:2 / 26:2, hi 56:2 / 58:2 when desc size >= 64 / >= 62) | `write_bitmaps` only. crc32c(seed, bitmap bytes) over `clusters_per_group/8` (block) or `inodes_per_group/8` (inode) bytes | `setb`/`freeb`/`seti`/`freei` update memory only; the checksum appears on close, through `write_bitmaps` | `csum.c:545-619`; `rw_bitmaps.c:75,82,114,146` |
| extent block tail (`et_checksum`) | `ext2fs_extent_block_csum_set` inside `update_path` (every extent-library write below the root), `extent_node_split` for the new block, `fix_extents_checksums`. crc32c(seed, inum LE32, `i_generation` LE32 of the **current inode on disk**, block bytes `0 .. 12+12*eh_max`); tail at `12 + 12*eh_max` | `zap_block`, any byte write, `sif` (the in-inode root has no tail) | `csum.c:468-543`; `lib/ext2fs/extent.c:589-616,1075` |
| directory block tail / dx tail | `ext2fs_link`/`ext2fs_unlink` via `ext2fs_write_dir_block4` (htree path: `traced` call sites; linear path through `ext2fs_dir_iterate`: `assumed`) | `zap_block` | `lib/ext2fs/link.c:370,433,440,546,551,609-674` |
| quota file | no checksum exists | | `lib/support/quotaio_v2.h:19-67` |
| journal superblock / blocks | not touched by these commands | | |

The extent-block checksum reads the inode with `ext2fs_read_inode` (checksum-verified), so an extent write on an inode whose own checksum is
stale fails first (`EXT2_ET_INODE_CSUM_INVALID`) unless `-n`: `csum.c:489-491`; `inode.c:873-875`.

---

## 2. `set_super_value` (`ssv`)

**Path.** `do_set_super` -> `find_field(super_fields)` -> `parse_*` fills the static copy `set_sb` -> copy back into `current_fs->super` ->
`ext2fs_mark_super_dirty`. `debugfs/set_fields.c:847-873`.

**Guards.** exactly 2 arguments (`-l` lists); fs open and RW (`CHECK_FS_RW`); unknown name -> "invalid field specifier", nothing
written (`:860-866`); value that does not parse (`strtoull` base 0, whole string) -> EINVAL, nothing written (`:481-486`); value above
the field limit -> "exceeds field ... maximum" (`:493-497`). Names accept an optional `s_` prefix and `_lo`/`_hi` suffix (`:384-425`).
No cross-field check: no feature test, no range test, no consistency with the bitmaps or descriptors.

**Writes (in memory, flushed on close, section 1.1).**

| Name | Superblock offset:size | Notes | Pointer |
|---|---|---|---|
| `free_blocks_count` | 12:4 and `s_free_blocks_hi` 344:4 | size 4 with a second pointer: the value limit is 64 bits; the high 32 bits are written to 344 **whether or not 64bit is on** | `set_fields.c:95-96,490-491,513-516`; `ext2_fs.h:657,726` |
| `feature_compat` / `feature_incompat` / `feature_ro_compat` | 92 / 96 / 100, 4 each | raw word replace | `set_fields.c:122-124` |
| `usr_quota_inum`, `grp_quota_inum`, `prj_quota_inum` | 576, 580, 620 (4 each) | raw number | `set_fields.c:164-166`; `ext2_fs.h:757-764` |
| `jnl_blocks[i]` | 268 + 4*i, i < 17 | array, 17 words: 15 words of the journal inode `i_block`, then `i_size_high`, `i_size`. Name syntax `jnl_blocks[3]` | `set_fields.c:147-148,430-434` |
| `state` 58:2, `errors`, `first_ino` 84:4, `inode_size` 88:2, `desc_size`, `checksum` 1020:4, `checksum_type` | | `checksum` is overwritten at flush when metadata_csum is on | `set_fields.c:109,119-120,142,170-171` |

**Checksums.** Superblock: recomputed at flush (primary only, only if metadata_csum). Nothing else changes: `ssv free_blocks_count` does
not change a descriptor or a bitmap. `ssv blocks_count`/`inodes_count` etc. do not resize any table.

**Defaults.** None from `mke2fs.conf`; the value is whatever is on disk (`set_sb = *current_fs->super`, `:868`).

**Parameter rules.** One field per call; several `-R` calls are separate opens (each flush rewrites `s_wtime` and `s_kbytes_written`).

---

## 3. `set_inode_field` (`sif`)

**Path.** `do_set_inode` -> `find_field(inode_fields)` -> `string_to_inode(argv[1])` -> `debugfs_read_inode2(..., sizeof(struct
ext2_inode_large)=160, flags)` -> `parse_*` edits `set_inode` -> `debugfs_write_inode2` -> `ext2fs_write_inode2`. `set_fields.c:875-915`.

**Guards.**

| Guard | Behaviour | Pointer |
|---|---|---|
| args | exactly `<ino> <field> <value>` | `set_fields.c:888-890` |
| inode spec | `<N>` form: N <= `s_inodes_count` (0 accepted by the range test but `if (!ino)` stops it); otherwise a pathname lookup from `root`/`cwd` | `debugfs/util.c:109-137` |
| inode checksum on read | metadata_csum and checksum wrong -> "Inode checksum does not match inode while reading inode N", nothing written. Skipped for the field `checksum` (`READ_INODE_NOCSUM`) and with `-n`. An all-zero first 128 bytes always passes | `inode.c:858,873-875`; `csum.c:686-691`; `set_fields.c:901-905` |
| bad inode number | `ino > s_inodes_count` -> `EXT2_ET_BAD_INODE_NUM` | `inode.c:788-789` |
| 128-byte inodes | read and write memcpy are clipped to `s_inode_size`: **a field beyond the inode record (`projid`, `extra_isize`, `crtime`, `*_extra`) is accepted and silently not stored** | `inode.c:871,949`; `set_fields.c:236-248` |
| value | EINVAL when the string does not parse or exceeds the field maximum; no semantic check (mode, flags, link count, block numbers are not validated) | `set_fields.c:481-497` |

**Writes.** `ext2fs_write_inode2` with `bufsize` 160 against an inode record of `s_inode_size` bytes: because `bufsize < length` it first
reads the whole record (`READ_INODE_NOCSUM`) and overlays the first 160 bytes (`inode.c:927-933,949`). Bytes 160..`s_inode_size`
(inline xattr area) are kept. Then the checksum is set over the whole record and the record is written back (read-modify-write of the
inode table block). Also updates the inode cache entry (`inode.c:936-944`).

Field map (byte offsets inside the inode record; `ext2_inode_large`, `ext2_fs.h:452-504`; hex comments in the header are hex, so
`/*28*/` = 40):

| `sif` name | Inode bytes written | Value handling | Pointer |
|---|---|---|---|
| `mode` | 0:2 | | `set_fields.c:197` |
| `uid` | 2:2 and `l_i_uid_high` 120:2 | value up to 32 bits, split | `:198-199` |
| `size` | `i_size` 4:4 and `i_size_high` 108:4 | 64-bit value split; `size 0x80000000` -> 4:4 = 0x80000000, 108:4 = 0 | `:200` |
| `atime` 8:4 / `ctime` 12:4 / `mtime` 16:4 (+ `*_extra` 140 / 132 / 136) | | value is `@N`, `now`, `YYYYMMDD[HHMM[SS]]` or a plain integer (`strptime` tried first); the `_extra` word is also written | `:201-206,615-641`; `util.c:219-277` |
| `dtime` | 20:4 | | `:207` |
| `gid` | 24:2 and `l_i_gid_high` 122:2 | | `:209-210` |
| `links_count` | 26:2 | | `:211` |
| `blocks` | `i_blocks` 28:4 and `l_i_blocks_hi` 116:2 | raw 512-byte units (no scaling, no HUGE_FILE test) | `:213-214` |
| `flags` | 32:4 | | `:215` |
| `version` | `l_i_version` 36:4 and `i_version_hi` 152:4 | | `:216-217` |
| `block[n]`, 0 <= n <= 11 | 40 + 4n : 4 | `n >= 12` is not found ("invalid field specifier"); words 12-14 are `block[IND]` (88), `block[DIND]` (92), `block[TIND]` (96) | `:220-224`; `find_field` `:430-434` |
| `generation` | 100:4 | changes every extent-block checksum of the inode | `:225` |
| `file_acl` | 104:4 and `l_i_file_acl_high` 118:2 | | `:227-228` |
| `faddr` 112:4, `frag` 116:1, `fsize` 117:1, `author` 116/... (Hurd aliases) | | | `:229-235` |
| `checksum` | `i_checksum_lo` 124:2 and `i_checksum_hi` 130:2 | `calc` computes and stores; any number is written raw and **not** recomputed (`WRITE_INODE_NOCSUM`) | `:232-233,727-786` |
| `extra_isize` | 128:2 | | `:236-237` |
| `crtime` | 144:4 (+ `crtime_extra` 148) | | `:244-247` |
| `projid` | 156:4 | only stored when `s_inode_size >= 160` | `:248` |
| `bmap[n]` | none directly | calls `ext2fs_bmap2(BMAP_ALLOC|BMAP_SET)`: allocates blocks / rewrites the map | `:249,690-712` |

**i_block word <-> extent header/entry** (for the extent-tree edits the inputs make; `ext3_extents.h:36-64`): `block[0]` = `eh_magic` (low 16, byte
40) | `eh_entries` (high 16, byte 42); `block[1]` = `eh_max` (44) | `eh_depth` (46); `block[2]` = `eh_generation` (48:4); entry `k`
starts at byte 52 + 12k = `block[3+3k]`: for a leaf extent `block[3+3k]` = `ee_block`, `block[4+3k]` = `ee_len` (low) |
`ee_start_hi` (high), `block[5+3k]` = `ee_start_lo`; for an index entry `block[3+3k]` = `ei_block`, `block[4+3k]` = `ei_leaf_lo`,
`block[5+3k]` = `ei_leaf_hi` (low) | `ei_unused` (high). Only `block[0..11]` are addressable by number: entry 3 (bytes 88-99)
needs `block[IND]`, `block[DIND]`, `block[TIND]` for its three words, and a root with 4 entries reaches byte 99 (`block[14]`).

**Checksums.** Inode checksum recomputed on every successful write (except `checksum`). No bitmap, descriptor or extent-block
update: `i_blocks`, extent contents and block bitmaps are independent edits.

**Defaults / parameter rules.** None. Fields that have a `_hi` pointer take a value wider than the low field (`uid`, `size`,
`blocks`, `file_acl`, times); `_lo`/`_hi` suffix selects one half.

---

## 4. `set_block_group` (`set_bg`)

**Path.** `do_set_block_group_descriptor`: table chosen by descriptor size: `EXT2_DESC_SIZE >= 64` (64bit feature) -> `ext4_bg_fields`
else `ext2_bg_fields`; `strtoul` group number (`<` `group_desc_count`); `find_field`; copy descriptor to `set_gd4` (or `set_gd`),
parse, copy back, `ext2fs_mark_super_dirty`. `set_fields.c:917-979`.

**Guards.** 4 arguments; RW; group number must be `< group_desc_count`; a descriptor larger than 64 bytes has only its first 64
bytes nameable (`:930-936`).

**Writes.** In memory; written to the primary descriptor block at close. **No descriptor checksum update** (the only way is
`set_bg <n> checksum calc`, `:714-725`) and no bitmap update. Descriptor offsets (64-byte `ext4_group_desc`, `ext2_fs.h:189-214`): `block_bitmap` 0, `inode_bitmap` 4,
`inode_table` 8 (hi 32/36/40), `free_blocks_count` 12:2 (hi 44), `free_inodes_count` 14 (hi 46), `used_dirs_count` 16 (hi 48),
`flags` 18, `exclude_bitmap` 20, `block_bitmap_csum` 24:2 (hi 56), `inode_bitmap_csum` 26:2 (hi 58), `itable_unused` 28 (hi 50),
`checksum` 30:2. With a 32-byte descriptor (no 64bit) the `ext2_bg_fields` set is used and `_hi` fields do not exist.

**When the checksum happens anyway.** Only if the same session leaves a bitmap dirty (`setb`, `seti`, `freeb`, `freei`, an allocating
command): `write_bitmaps` then recomputes the checksum of every non-UNINIT group from the in-memory descriptor, **including the new
value** (`rw_bitmaps.c:114-119`). Separate `-R` sessions: the later `set_bg` session has no dirty bitmap and leaves `bg_checksum` stale.
`unobserved`: ordering inside one `-f` session (bitmaps are flushed once, at the end).

---

## 5. Bitmap and inode-record commands

| Command | Path / guards | Writes | Does not do | Pointer |
|---|---|---|---|---|
| `setb <blk> [n]` | RW; bitmaps loaded; `blk` 0 refused ("Invalid block number 0"); each already-set block only warns; no range check against `s_blocks_count` here | sets bits in memory, `mark_bb_dirty` | no descriptor/superblock free count, no `BLOCK_UNINIT` clear: **on a BLOCK_UNINIT group the bit is never written** (`write_bitmaps` skips it) | `debugfs.c:1242-1260`; `util.c:391-413`; `rw_bitmaps.c:94-96` |
| `freeb <blk> [n]` | same | clears bits | same | `debugfs.c:1222-1240` |
| `seti <ino> [n]` / `freei` | RW; bitmaps; warns when already set | inode bitmap bits, `mark_ib_dirty` | no `bg_free_inodes_count`, no `s_free_inodes_count`, no `itable_unused`, no `INODE_UNINIT` clear | `debugfs.c:1144-1204` |
| `clri <ino>` | RW; reads the inode with checksum verify (`ext2fs_read_inode`, 128 bytes), memsets a `struct ext2_inode` (**128 bytes**), `ext2fs_write_inode` (`bufsize` 128) | first 128 bytes of the record become 0; checksum recomputed over the whole record. **Bytes 128..`s_inode_size` are read back from disk and kept** (i_extra_isize, i_checksum_hi, `*_extra`, i_crtime, i_projid, inline xattrs) | does not touch bitmaps, `i_links_count` is 0 now, blocks of the old file stay marked in the block bitmap | `debugfs.c:1128-1142`; `inode.c:927-933` |
| `copy_inode <src> <dst>` | RW; both specs via `string_to_inode`; reads `sizeof(buf)=4096` (clipped to `s_inode_size`) with checksum verify; writes the same | whole record (all `s_inode_size` bytes) of src into dst incl. `i_block`, `i_size`, `i_blocks`, `i_generation`, xattr area; dst checksum recomputed with dst's number | no bitmap, no directory entry, no link count, no block bitmap (both inodes then own the same blocks) | `debugfs.c:1635-1660`; `inode.c:871,949` |
| `link <src> <name>` (`ln`) | RW; src via `string_to_inode` (`<12>` ok); destination: if `name` resolves it uses the **source's last path component** as the entry name in that dir, otherwise `name` in `cwd`; reads src inode (checksum-verified) for the file type | `ext2fs_link`: new dirent in the directory (rec_len split, file type byte from the mode when `filetype` is on; dir block checksum recomputed; expands the directory if full; htree dir -> `dx_link`) | **does not change `i_links_count`**, does not touch bitmaps | `debugfs.c:1484-1546`; `lib/ext2fs/link.c:609-674` (`dx_link` 557-602 not followed: `assumed`) |
| `unlink <path>` | RW; `ext2fs_unlink(dir, name)` | removes the entry (merges rec_len into the previous entry, or inode 0 for the first) | no link count change, no inode/blocks freed | `debugfs.c:1603-1633` |
| `ffb [count [goal]]` | no RW check. Calls `ext2fs_new_block2` repeatedly: each result is the next free block `>=` previous+1 (not necessarily consecutive), starting at `goal` (default `s_first_data_block`) | prints block numbers; marks nothing. **`ext2fs_clear_block_uninit` runs on the found block's group**: a BLOCK_UNINIT group loses the flag, its descriptor checksum is recomputed and `SB`/`BB` dirty flags are set, so a following close rewrites the bitmaps | | `debugfs.c:1664-1716`; `alloc.c:42-55,150-202` |
| `bmap [-a] <file> <lblk> [pblk]` | read-only unless `-a` (allocate) or a `pblk` (set; `-a` and `pblk` refused together). Hole -> prints `0`; an unwritten extent prints `(uninit)` | `-a`: `ext2fs_alloc_block3` (zeroed block, bitmap + descriptor + superblock counts via `alloc_stats2`), `extent_set_bmap`, `i_blocks += 1 block`, inode write; **no `i_size` change** | | `debugfs.c:2063-2126`; `lib/ext2fs/bmap.c:203-278,302-361,471-479` |

---

## 6. `feature`

**Path.** `do_features`: for each argument `e2p_edit_feature(arg, &super->s_feature_compat, 0)` (compat, incompat, ro_compat are
consecutive words, order `E2P_FEATURE_COMPAT=0, INCOMPAT=1, RO_INCOMPAT=2`), `ext2fs_mark_super_dirty`, then prints the set.
`debugfs.c:2041-2060`; `lib/e2p/feature.c:321-405`.

**Guards.** With arguments needs RW. **No allowed-feature mask** (`ok_array` = 0): any known name can be set or cleared, including
those tune2fs refuses to clear (`extent`). Unknown name -> "Unknown feature", that argument skipped. Prefix `^` or `-` clears, `+`
sets; `none`/`clear` zero all three words. Names: `quota` (ro_compat 0x100), `project` (ro_compat 0x2000), `extent` and `extents`
(incompat 0x40), see `feature.c:69-70,79-80,96-99`.

**Writes.** Only the feature word(s) in the in-memory superblock; flush writes the primary superblock with a recomputed checksum.
**No other structure is created, converted or cleaned**: `feature quota` creates no quota inode (and does not set
`s_usr_quota_inum`); `feature ^quota` leaves `s_*_quota_inum` and the inodes; `feature ^project` leaves `s_prj_quota_inum`;
`feature extent` leaves existing block-mapped inodes block-mapped; `feature ^extent` leaves `EXT4_EXTENTS_FL` in inodes.
Descriptor checksum type does not change (the algorithm is chosen by the feature bits at the time of the next checksum computation,
so toggling `metadata_csum`/`uninit_bg` leaves every old checksum wrong: `csum.c:737`).

**Parameter rules.** Several names in one call are applied in order. Interaction with `ext2fs_open`: a set of feature bits that
this e2fsprogs does not support makes the next open fail without `-f`.

---

## 7. `zap_block` and `block_dump`

**Path.** `do_zap_block`: `getopt "b:f:l:o:p:"`; optional `-f <file>`: logical block -> physical through `ext2fs_bmap2(flags 0)`;
reads the whole block, modifies, writes it back through the io channel. `zap.c:28-172`.

**Guards.** fs open and RW (`:42-45`). `-p` is one byte (< 256) and fills `length` bytes with that one byte (`memset(buf+offset,
pattern, length)`, `:159`): a multi-byte value needs one call per differing byte. `offset < blocksize`; `offset + length <=
blocksize` (cannot cross a block); default `length` = rest of block, default `offset` 0, default pattern 0; `-b <bit>` flips one bit
(xor) and ignores `-p`/`-l`. `-o` with `-b` refused only when both are > 0 (`:101-104`). `-f` with a **hole** in the file: `bmap2`
returns physical block 0 and **block 0 of the filesystem is zapped** (no "hole" error) (`:132-139`; `bmap.c:225-232`). `-f` maps
through an extent tree with the library: a bad tree or stale extent checksum returns an error (the mapping verifies checksums
unless `-n`). The block number is the filesystem logical block, not a 1 KiB quota block.

**Writes.** One block via `io_channel_write_blk64`. **Recomputes nothing**: extent tail, directory tail, inode, bitmap, descriptor and
superblock checksums all stay stale unless a later flush of the same structure recomputes them. The inode cache and bitmaps held in
memory are not refreshed: a zap on an inode-table block followed in the same session by an inode write can be overwritten with the
cached block (`inode.c:992-1002`, `unobserved`).

`block_dump [-x] [-f ino] <blk>` is read-only and has no RW check. `ex <file>` (dump_extents) and `stat` are read-only.

---

## 8. `write` (host file -> new regular file)

**Path.** `do_write` -> `do_write_internal(fs, cwd, src, dest, flags=0, root)` -> `ext2fs_new_inode` -> `ext2fs_link` ->
`ext2fs_inode_alloc_stats2` -> `ext2fs_write_new_inode` -> `copy_file`. `debugfs.c:1760-1772`; `misc/create_inode.c:768-863`.

**Guards.** 2 arguments (`<native file> <new file>`); RW; destination name must not exist (`EXT2_ET_FILE_EXISTS`); a host
`open` failure aborts; no free inode -> error.

**Defaults.**

| Value | Source | Pointer |
|---|---|---|
| inode number | first free inode `>= s_first_ino` searching from the group of the parent directory (cwd = root -> group 0), per the inode bitmap | `lib/ext2fs/alloc.c:88-135`; `create_inode.c:811` |
| `i_mode` | host permission bits `| S_IFREG` | `create_inode.c:825` |
| owner | `i_uid`/`i_gid` 0 (never set) | `create_inode.c:824-830` |
| times | atime = ctime = mtime = now (or `E2FSPROGS_FAKE_TIME`); `i_crtime` = now for large inodes | `create_inode.c:826-829`; `inode.c:1047-1069` |
| `i_links_count` | 1 | `create_inode.c:830` |
| `i_size` | host file size (`ext2fs_inode_size_set`); holes keep the size | `create_inode.c:831` |
| `i_extra_isize` | 32 (`sizeof(ext2_inode_large) - 128`) for inode size > 128 | `inode.c:1066-1067` |
| mapping type | **`inline_data` feature on -> `EXT4_INLINE_DATA_FL`** (checked first); else **`extents` feature on -> an empty extent header is created** (`ext2fs_extent_open2` on an all-zero `i_block` writes magic 0xF30A, entries 0, `eh_max` 4, depth 0, sets `EXT4_EXTENTS_FL`); else block map | `create_inode.c:834-844`; `extent.c:252-263` |
| directory entry | file type byte `EXT2_FT_REG_FILE` | `create_inode.c:817` |

**Writes.** Data copied block by block (`SEEK_DATA/SEEK_HOLE`, else FIEMAP, else sequential); **a block that is all zero in the
host file is skipped** (hole), the final size stays `i_size` (`create_inode.c:462-465,708-753`). Blocks come from
`ext2fs_bmap2(BMAP_ALLOC)` with the library goal (`find_inode_goal`); each allocation updates bitmap, descriptor free count,
superblock free count and clears BLOCK_UNINIT (`alloc_stats2`) (`bmap.c:244-276`, `traced`). Merging of contiguous blocks into one
extent and "each isolated logical block is its own extent" come from `ext2fs_extent_set_bmap` (`extent.c:1266-1632`), **not
followed: `assumed`**. The root extent node holds 4 entries; an insert into a full node calls `extent_node_split(expand_allowed=1)`
(`extent.c:1191-1204`): at level 0 all entries move into a new block, root becomes `eh_entries 1`, `eh_depth 1` (section 11,
`traced`). Inode written with checksum; directory block rewritten with its tail checksum (`assumed` for the linear dir path).

**Parameter rules.** `write` allocates exactly one inode per call; `inode.i_flags` gets no flags (`flags` 0). A zero-length file has
`i_size 0`, extent header with 0 entries.

---

## 9. `punch` (alias `truncate`)

**Path.** `do_punch` -> `ext2fs_punch(fs, ino, NULL, NULL, start, end)` -> `ext2fs_punch_extent` (EXTENTS_FL) / `ext2fs_punch_ind`
(block map) / `ext2fs_punch_inline_data`. `debugfs.c:2322-2356`; `punch.c:489-521`.

**Guards.** 3-4 arguments (`<file> start [end]`, `end` default `~0`); RW **and bitmaps loaded**; `start > end` -> EINVAL; a freed
range outside the filesystem -> `EXT2_ET_BAD_BLOCK_NUM`. Inline-data files: `start > 0` is a no-op; `start == 0` clears `i_block`,
sets `i_size 0`, removes the `system.data` xattr. `punch.c:211-214,497-498,467-483`.

**Writes (extent file).** The extent covering `start` is shortened/removed/split, `ext2fs_extent_replace`/`insert`/`delete` (inode
checksum, extent block checksums through `update_path`); freed blocks go through `ext2fs_block_alloc_stats2(-1)` (bitmap, descriptor
free count and checksum, superblock free count); then `ext2fs_iblk_sub_blocks(freed)` and the inode is written.
- `punch <f> a b` with `a > e_lblk` and `b < e_lblk + e_len - 1` -> case 3: the extent is **split in two** (first keeps `[e_lblk, a)`,
  new one covers `[b+1, end)`, pblk advanced), `freed = b-a+1` (`punch.c:349-382`). Inserting the second extent into a full node
  splits it.
- An extent that becomes empty is deleted; an empty non-root node is freed with its parent entry, `i_blocks` reduced by one
  block, block released (`extent.c:1683-1701`).
**Does not change `i_size`, mtime, or the quota/xattr state.** An unwritten extent keeps its flag.

---

## 10. `fallocate`

**Path.** `do_fallocate` -> `ext2fs_fallocate(fs, EXT2_FALLOCATE_INIT_BEYOND_EOF, ino, NULL, ~0ULL, start, end-start+1)` ->
`extent_fallocate` -> `ext_falloc_helper` (extent files) or per-block `ext2fs_bmap2(BMAP_ALLOC)` + `ext2fs_zero_blocks2`
(block-mapped files). `debugfs.c:2358-2393`; `fallocate.c:809-879`.

**Guards.**
- 3-4 arguments; RW; bitmaps. `end` default `~0` makes `len = ~0 - start + 1`: **larger than the block count -> `EXT2_ET_BLOCK_ALLOC_FAIL`**
  (`fallocate.c:823-824`). So the end block is mandatory in practice; `fallocate <f> S S` allocates exactly one block (`len 1`).
- `len == 0` returns success without a write.
- flags: only `INIT_BEYOND_EOF` is passed; **no `FORCE_INIT`, no `ZERO_BLOCKS`** (`debugfs.c:2384`).

**Behaviour for an extent-mapped file (flags as passed).**
| Case | Result | Pointer |
|---|---|---|
| range in a hole or past the last extent | new extent(s) with `e_flags = UNINIT`: **`ee_len = 0x8000 + length` (unwritten)** | `fallocate.c:605-612` |
| adjacent **initialized** extent | not extended (`fillable = 0` unless `ZERO_BLOCKS`); the new unwritten extent is separate, never merged into it | `fallocate.c:336-343,268-271` |
| adjacent unwritten extent | extended (up to 32767) | `fallocate.c:338-339` |
| data blocks | **not zeroed** (`ZERO_BLOCKS` not set): the unwritten extent maps whatever the block holds | `fallocate.c:653-658` |
| allocation | `ext2fs_new_range(fs, 0 or FIXED_GOAL, goal, len)`; goal = physical position implied by the neighbour extent (`left.pblk + (start - left.lblk)`), `s_first_data_block` when the goal is past the end of the filesystem or 0, scanning upward then wrapping; a free run longer than requested is cut to the request | `fallocate.c:705-785,618-621`; `alloc.c:404-508,442-443` |
| bookkeeping | `claim_range`: `ext2fs_block_alloc_stats_range(+1)` (bitmap, descriptor free count + checksum, superblock free count, BLOCK_UNINIT cleared), `ext2fs_iblk_add_blocks`; the inode is written | `fallocate.c:83-93`; `alloc_stats.c:110-154` |
| `i_size` | **unchanged** | no `inode_size_set` in `fallocate.c` |
| a node full | `ext2fs_extent_insert` splits (`expand_allowed=1`) | `extent.c:1191-1204` |

**Behaviour for a block-mapped file.** every unmapped block in the range is allocated with `BMAP_ALLOC` and **zeroed**
(`fallocate.c:843-877`).

**Directories.** Treated as any inode: a directory with `fallocate d S S` gets an unwritten extent at logical block S and no size
change (`unobserved`: no directory-specific guard found in `ext2fs_fallocate`).

---

## 11. Extent-tree commands (`extent_open` family)

**Path.** `extent_open <ino>` -> `ext2fs_extent_open2` keeps a handle across commands until `extent_close` (which only frees the
handle: it writes nothing). Each modifying command writes immediately through `update_path`: level 0 -> `ext2fs_write_inode` (inode
checksum), deeper levels -> `ext2fs_extent_block_csum_set` + block write. `extent_inode.c:68-139`; `extent.c:589-616`.

**Guards of `ext2fs_extent_open2`.** inode number in range; `i_block` **all zero** -> a fresh header is built (magic, entries 0, depth
0, `eh_max` 4) and `EXT4_EXTENTS_FL` is set **in the memory copy** (not written unless an edit follows); else `EXT4_EXTENTS_FL`
required (`EXT2_ET_INODE_NOT_EXTENT`); `ext2fs_extent_header_verify` of the root (size 60): magic, `eh_entries <= eh_max`, `eh_max` in
`[(size-12)/12 - 2, (size-12)/12]` = 2..4 for the in-inode root (so `eh_max` 1 or 0 or 5 is refused with `EXT2_ET_EXTENT_HEADER_BAD`); the
depth is trusted. `extent.c:218-301,166-189`.

**Guards when descending (`down`, `goto`, `next` ...).** block read; header verify with `blocksize` (`eh_max` must be within two
of `(blocksize-12)/12`: 82..84 at 1 KiB, 338..340 at 4 KiB; bad magic, `eh_entries > eh_max` -> `EXT2_ET_EXTENT_HEADER_BAD`); the
tail checksum is verified (unless `-n`) and a failure is reported **after** the move (`EXT2_ET_EXTENT_CSUM_INVALID`, handle
already at the child); 0 entries -> `EXT2_ET_EXTENT_NO_DOWN`; a child block equal to an ancestor's -> `EXT2_ET_EXTENT_CYCLE`. The
expected depth of the child is **not** checked against the parent. `extent.c:457-533`.

| Command | Requirements | Writes | Pointer |
|---|---|---|---|
| `replace_node [--uninit] <lblk> <len> <pblk>` | RW + bitmaps; a current node | overwrites the current entry: leaf -> `ee_block`, `ee_len` (`+0x8000` with `--uninit`, refused above 32767/32768), `ee_start_hi/lo`; index -> `ei_leaf`, `ei_leaf_hi`, `ei_block`, **`ei_unused` = 0**. Then `update_path` (inode or block + checksum). No parent fix-up, no bitmap or `i_blocks` change. The return code of `update_path` is ignored | `extent_inode.c:265-308`; `extent.c:830-881` |
| `split_node` | RW + bitmaps; a current node; at level 0 needs `eh_entries >= 1` (else `EXT2_ET_CANT_SPLIT_EXTENT`) | allocates one block (`ext2fs_alloc_block2`: new block zeroed, bitmap + descriptor + superblock counts), goal = first physical block of the node minus 1; copies the entries (root: all; else half) to it, header copied from the current node with `eh_entries` and `eh_max = (blocksize-12)/12` (**84 at 1 KiB, 340 at 4 KiB, tail position 1020 / 4092**), tail checksum set, block written; root: `eh_entries 1`, `eh_depth += 1`, `ei_block` = first entry's block, `ei_leaf` = new block, `ei_unused` 0; `i_blocks += blocksize/512`; inode written. **No depth limit** (`ext2fs_max_extent_depth` is not consulted): six `root`+`split_node` rounds give root depth 6 over single-entry blocks of depth 5,4,3,2,1,0 | `extent_inode.c:310-325`; `extent.c:906-1161` (goal 948-965, root 1008-1015, header 1059-1064, csum 1075, depth 1089-1099, i_blocks 1149) |
| `insert_node [--after] [--uninit] <lblk> <len> <pblk>` | same | inserts an entry, splitting a full node first (`expand_allowed` 1); entry fields as `replace` | `extent_inode.c:327-384`; `extent.c:1168-1242` |
| `delete_node` | RW + bitmaps | removes the entry; an emptied non-root node is freed (block released, `i_blocks` reduced); emptied root -> `eh_depth 0` | `extent.c:1633-1712` |
| `set_bmap [--uninit] <lblk> <pblk>` | RW + bitmaps | `ext2fs_extent_set_bmap` (single-block map/unmap/remap, may split extents) | `extent_inode.c:386-433` (`extent.c:1266-` not followed further: `assumed`) |
| `fix_parents` | RW | rewrites index `ei_block` up the path | `extent_inode.c:487-501` |

A `replace_node`/`insert_node` that lengthens a leaf extent or points an index at an arbitrary block does **not** mark any blocks in
the bitmap or adjust `i_blocks`: the form's duplicate-block / counting consequences are real (section 13 traps).

`ext2fs_extent_goto` positions on the extent containing a logical block, or on the nearest lower extent when the block is in a hole.

---

## 12. Layout rules the edits must keep

### 12.1 Extent structures (`lib/ext2fs/ext3_extents.h:28-66,99-100`)

| Structure | Size | Fields (offset:size inside it) |
|---|---|---|
| `ext3_extent_header` | 12 | `eh_magic` 0:2 (0xF30A), `eh_entries` 2:2, `eh_max` 4:2, `eh_depth` 6:2, `eh_generation` 8:4 |
| `ext3_extent` (leaf entry) | 12 | `ee_block` 0:4, `ee_len` 4:2, `ee_start_hi` 6:2, `ee_start_lo` 8:4; `ee_len > 32768` = unwritten with length `ee_len - 32768`; `ee_len == 32768` = initialized, length 32768 |
| `ext3_extent_idx` (index entry) | 12 | `ei_block` 0:4, `ei_leaf_lo` 4:4, `ei_leaf_hi` 8:2, `ei_unused` 10:2 |
| `ext3_extent_tail` | 4 | `et_checksum` 0:4, at block offset `12 + 12*eh_max` (`EXT3_EXTENT_TAIL_OFFSET`, `csum.c:468-469`) |

Placement: header at inode byte 40; entry `k` at 52 + 12k (k = 0..3, `eh_max` 4 for a 60-byte `i_block`); in a block, entry `k` at
12 + 12k. Capacity of a block = `(blocksize - 12)/12` = 84 (1 KiB), 169 (2 KiB), 340 (4 KiB); the tail then sits at 1020 / 2040 / 4092
(bytes after the tail are unused). The tail position follows **the block's own `eh_max`** (4068 for `eh_max` 338 at 4 KiB). Library
verification accepts `eh_max` in `[capacity-2, capacity]` for node blocks (`extent.c:166-189`).

Checksum coverage (block): `crc32c(csum_seed, inum_le32)`, then `i_generation` (4 bytes LE), then block bytes `[0, 12+12*eh_max)`;
seed = `crc32c(~0, s_uuid)` or `s_checksum_seed` with the `metadata_csum_seed` feature; `csum_seed` also exists with `ea_inode`
(`csum.c:33-41,477-500`). Not checksummed: the in-inode root (the inode checksum covers it).

Depth limit used by the checker (not by debugfs): `ext2fs_max_extent_depth` = `1 + (log2(2^32-1) - log2(4)) / log2(entries per block)`:
5 at 1 KiB (84 entries), 4 at 4 KiB (340) (`extent.c:1746-1765`, arithmetic `assumed` from the formula).

### 12.2 Inode record (`ext2fs/ext2_fs.h:404-508`)

Offsets: `i_mode` 0:2, `i_uid` 2:2, `i_size` 4:4, `i_atime` 8, `i_ctime` 12, `i_mtime` 16, `i_dtime` 20, `i_gid` 24:2,
`i_links_count` 26:2, `i_blocks` 28:4, `i_flags` 32:4, `l_i_version` 36:4, `i_block[15]` 40:60, `i_generation` 100:4, `i_file_acl` 104:4,
`i_size_high` 108:4, `i_faddr` 112:4, `l_i_blocks_hi` 116:2, `l_i_file_acl_high` 118:2, `l_i_uid_high` 120:2, `l_i_gid_high` 122:2,
`l_i_checksum_lo` 124:2, `i_extra_isize` 128:2, `i_checksum_hi` 130:2, `i_ctime_extra` 132, `i_mtime_extra` 136, `i_atime_extra` 140,
`i_crtime` 144, `i_crtime_extra` 148, `i_version_hi` 152, `i_projid` 156:4; end of the struct 160. Checksum: `i_checksum_hi` is used
only when `s_inode_size > 128` and `i_extra_isize >= 4` (`ext2_fs.h:506-508`; `csum.c:662-663,704-705`).
`EXT4_EXTENTS_FL` = 0x80000, `EXT4_IMMUTABLE_FL` = 0x10 (`flags 0x80010` is both). `i_blocks` unit = 512 bytes unless HUGE_FILE + `EXT4_HUGE_FILE_FL`
(`i_block.c:30-51`).

### 12.3 Superblock and descriptor offsets
Superblock (at byte 1024 of the device): `s_inodes_count` 0:4, `s_blocks_count` 4:4, `s_free_blocks_count` 12:4, `s_first_ino` 84:4,
`s_inode_size` 88:2, `s_feature_compat` 92, `s_feature_incompat` 96, `s_feature_ro_compat` 100, `s_jnl_blocks` 268:68, `s_free_blocks_hi`
344:4, `s_usr_quota_inum` 576:4, `s_grp_quota_inum` 580:4, `s_prj_quota_inum` 620:4, `s_checksum_seed` 624, `s_checksum` 1020:4
(`ext2_fs.h:654-778` hex comments). Descriptor table: block after the superblock group's block (block 2 at 1 KiB, block 1 at >= 2 KiB),
descriptor size 32, or 64 with `64bit` (`closefs.c:71-130`, `ext2_fs.h:284`). Field offsets in section 4.

### 12.4 Quota file (format `QFMT_VFS_V1`, `v2r1`)

| Item | Value | Pointer |
|---|---|---|
| block size | **always 1 KiB** (`QT_BLKSIZE_BITS` 10 / `V2_DQBLKSIZE_BITS` 10), independent of the filesystem block size; quota block `N` starts at file byte `N*1024` | `lib/support/quotaio_tree.h:12-16`; `linux fs/quota/quotaio_v2.h:74`; `linux fs/quota/quota_v2.c:152-153` |
| header, block 0 | `v2_disk_dqheader`: `dqh_magic` 0:4 (user 0xd9c01f11, group 0xd9c01927, project 0xd9c03f14), `dqh_version` 4:4 (1) | `linux fs/quota/quotaio_v2.h:15-31`; `quotaio_v2.c:308-309` |
| info, file byte 8 (`V2_DQINFOOFF`) | `dqi_bgrace` +0, `dqi_igrace` +4, `dqi_flags` +8, `dqi_blocks` +12 (file byte 20), `dqi_free_blk` +16 (24), `dqi_free_entry` +20 (28); all le32 | `quotaio_v2.h:13-38` |
| tree | root at block `QT_TREEOFF` 1; depth 4 for 1 KiB blocks; a tree block is 256 le32 slots; slot of an id at depth d is `(id >> (8*(3-d))) & 0xff`; the last level's slot holds the data block of the id | `quotaio_tree.h:12-13`; `quotaio_tree.c:51-54`; kernel `quota_tree.c:32-40` (depth `dqi_qtree_depth` set in `quota_v2.c:154`, value for 1 KiB `assumed` = 4) |
| data block | `qt_disk_dqdbheader` 16 bytes: `dqdh_next_free` 0:4, `dqdh_prev_free` 4:4, `dqdh_entries` 8:2, pad 10:2, pad 12:4; entries start at byte 16, entry size 72 (`v2r1_disk_dqblk`) -> 14 entries (`(1024-16)/72`) | `quotaio_tree.h:22-30`; `quotaio_tree.c:45-49` |
| `v2r1_disk_dqblk` (72) | `dqb_id` 0:4, `dqb_pad` 4:4, `dqb_ihardlimit` 8:8, `dqb_isoftlimit` 16:8, `dqb_curinodes` 24:8, `dqb_bhardlimit` 32:8, `dqb_bsoftlimit` 40:8, `dqb_curspace` 48:8, `dqb_btime` 56:8, `dqb_itime` 64:8 | `quotaio_v2.h:54-67` |
| a fresh file | `v2_new_io` writes header + info with `dqi_blocks = QT_TREEOFF + 1 = 2`; inserting id 0 allocates tree blocks 2, 3, 4 (the root block 1 is passed in) and data block 5: **`dqi_blocks` 6, blocks 0..5** | `quotaio_v2.c:298-331`; `quotaio_tree.c:255-312,89-118` |
| free lists | `get_free_dqblk` takes `dqi_free_blk` when non-zero (next = its `dqdh_next_free`), else `dqi_blocks++` | `quotaio_tree.c:89-118`; kernel `quota_tree.c:115-146` |
| kernel read checks | magic must equal the type's magic, version `<=` 1; `dqi_blocks*1024 <= i_size`; `dqi_free_blk` and `dqi_free_entry` zero or in `(1, dqi_blocks)` | `quota_v2.c:78-84,164-183` |
| e2fsprogs read checks | big-endian magic swap -> "wrong endianness"; version 0 or 1; `dqi_blocks` vs file size; `dqi_free_blk`/`dqi_free_entry` `< dqi_blocks` | `quotaio_v2.c:212-231,261-290` |
| checksum | none | |

---

## 13. Base layouts

No `base_layout` line is in the inputs (62 lines: 23 `field_edit`, 39 `break`), so there is no per-base layout to give here; the bases
the records name are built by `mke2fs`, `debugfs write` and `e2fsck` and belong to those tools' traces. The debugfs-side facts
a base's layout depends on: where `write` puts the inode and the file (section 8, `traced`), what an extent root looks like after each
step (section 11), and the structure offsets above. Image size effects specific to debugfs commands: none (it never resizes; it
only reads `s_blocks_count`).

---

## 14. Traps (guards or defaults a build written from "what the option is for" would miss)

1. **Exit status is 0 on a failed command** (`-R` and `-f`). Check the output; verify with a read command afterwards. Section 1.
2. **`clri <ino>` clears only 128 bytes.** Inodes larger than 128 keep `i_extra_isize`, `i_crtime`, `i_projid`, the inline xattr area, and
   the checksum is recomputed (so the record is not all zero). Affects records that say "all bytes 0, size 256" (EXT4-QUOTA-001, a removed case).
   `copy_inode` copies the full record.
3. **`fallocate` makes unwritten, unzeroed extents** (`ee_len = 0x8000+n`), never extends an initialized extent, does not change
   `i_size`, and needs the end block (`fallocate f S E`). Affects a removed case ("zero-filled block"), EXT4-INV-EXTENTS-017 (second form: leaf
   `ee_len 1`), and any record that expects an initialized extent. For a block-mapped file it zeroes.
4. **`set_bg`, `ssv` never recompute descriptor checksums**; only a session that dirties a bitmap does (and then for every non-UNINIT
   group). Add `set_bg <n> checksum calc`, or end the session with a bitmap-dirtying command. Affects EXT4-VAL-EXTENT-005, EXT4-INV-EXTENTS-023
   (free-count edits after `setb`) on metadata_csum / gdt_csum volumes.
5. **`setb`, `freeb`, `seti`, `freei` do not adjust any free count and `setb`/`freeb` on a BLOCK_UNINIT group is lost** (the bitmap of that
   group is not written). `ffb` may clear BLOCK_UNINIT as a side effect and then forces a bitmap rewrite. Groups other than 0 are
   BLOCK_UNINIT on a fresh `uninit_bg`/`metadata_csum` image (`csum.c:842-844`, `unobserved` for a given size). Affects every "choose a free block X" edit outside group 0
   (a removed case, -3251, -3252).
6. **Backups are not rewritten**: after any debugfs edit the backup superblocks and backup descriptor tables hold the pre-edit values
   (`MASTER_SB_ONLY`). Records that edit the superblock or a descriptor leave backups that disagree with the primary
   (visible to `e2fsck -b`, to a reader that falls back to a backup, and to redundancy-class cases).
7. **Primary superblock changes on every writing session** (`s_wtime`, `s_kbytes_written` when non-zero, checksum) even for an inode-only edit,
   so an "edit only field X" claim holds for the edited structure, not for the superblock. `SOURCE_DATE_EPOCH` / `E2FSPROGS_FAKE_TIME`
   make `s_wtime` reproducible; `s_kbytes_written` depends on bytes written.
8. **`sif` of a field beyond the inode record is silently dropped** on 128-byte inodes (`projid`, `extra_isize`, `crtime`). EXT4-VAL-INODE-027
   needs `-I 256` (it states it).
9. **`zap_block` writes one repeated byte** (`-p` < 256) over `-l` bytes at `-o`, inside one block, and recomputes nothing. A multi-byte
   little-endian number needs one call per differing byte; a tail checksum needs an external calculation (rules section 3: a byte
   editor is a build method). With `-f` and a hole in the file it **zaps filesystem block 0**.
10. **A stale extent tail makes the later extent commands in the same debugfs session report `EXT2_ET_EXTENT_CSUM_INVALID`** when they descend into
    that block; run the byte-level edit as the last step, or use `-n`.
11. **A stale inode checksum blocks later `sif`/`clri`/`copy_inode`/`link` on that inode** ("Inode checksum does not match"), and a stale bitmap checksum
    makes debugfs fail to open ("while reading allocation bitmaps", then "Filesystem not open") unless `-n`.
12. **`feature` has no allowed mask and converts nothing**: `feature quota` makes a volume with the quota feature and no quota inode;
    `feature ^extent` leaves `EXTENTS_FL` inodes; toggling `metadata_csum` leaves all checksums of the old algorithm.
13. **`link` does not change `i_links_count`; `unlink` frees nothing; `seti` leaves descriptor/superblock free inode counts and `itable_unused` untouched.**
    Affects EXT4-QUOTA-001, a removed case (the record notes the stale count).
14. **`write` picks `inline_data` before `extents`** when both features are on, writes the host file's permission bits, uid/gid 0, and skips
    all-zero blocks (holes), so a "sparse five-block file" needs five non-zero blocks and a "contiguous" file needs no zero block
    (`create_inode.c:462`).
15. **`split_node` has no depth limit and gives `eh_max` = `(blocksize-12)/12` (84 at 1 KiB, 340 at 4 KiB) to the new blocks**; a root with `eh_max` 4 stays 4.
    The allocation goal is the node's first physical block minus 1 (first free block at or above it, wrapping); the block is zeroed, then
    written with a valid tail on metadata_csum. `ext2fs_max_extent_depth` is 5 at 1 KiB and 4 at 4 KiB (section 12.1, formula
    `traced`, arithmetic and the checkers' use of it `assumed`): six splits exceed it at both sizes. `i_blocks` grows by one block per split;
    the new blocks' bitmap bits and the free counts are updated by the allocator (no manual `setb` needed on this path).
16. **`replace_node` leaves `ei_unused` 0, leaves bitmaps and `i_blocks` alone, ignores the write result**, and fixes no parent (a
    leaf extent lengthened over the next leaf's range has no matching `ei_block`: EXT4-INV-EXTENTS-014).
17. **`punch` and `fallocate` leave `i_size`.** `punch <f> a b` inside one extent splits it into two and frees blocks through the
    allocator (bitmap, descriptor count, superblock count, `i_blocks`), so only the extent list differs from what a raw edit would
    give (EXT4-INV-QUOTA-014 expects exactly that).
18. **The quota fresh-file numbers in the records differ**: a removed case says `dqi_blocks 5`, `i_size 5120`; EXT4-INV-QUOTA-014/-4001/-4261 say data block 5, root
    block 1, 4 tree levels (root + 3 index = blocks 1-4), i.e. `dqi_blocks 6`. The code gives 6 (section 12.4, `traced` for the insertion path;
    the resulting `i_size` is the written length, 6144 if block 5 is fully written, `quota_write_inode` size handling not followed: `assumed`).
19. **Quota blocks are 1 KiB at any filesystem block size**, so with a 4 KiB filesystem quota blocks 0-3 share filesystem logical block 0 (`zap_block -f <3> -o <N*1024 + k> ... 0`).
20. `extent_open` (and `fallocate`, `punch`, `bmap -a`) on an inode whose `i_block` is all zero builds an empty extent header and sets `EXTENTS_FL` in
    memory; the first library write stores it. A "no extent header" inode becomes an extent inode as a side effect.
21. `ssv free_blocks_count N` writes the high word (344:4) too, from the upper 32 bits of the value; a value above 2^32 on a volume without `64bit` still lands there.
22. `set_inode_field` times: use `@<seconds>` or `YYYYMMDD...`; a plain number such as `20240101` is read as a date, one such as `1700000000` falls back to seconds
    (`util.c:225-236`, `strptime` result `unobserved`).

---

## 15. `unobserved` for Phase 2

- Which group the first five free blocks of a given image fall in, and whether those groups are BLOCK_UNINIT (depends on image size, `flex_bg`, journal size).
- Final `i_size` of a fresh quota file and whether `quota_write_inode` leaves block 1 etc. unmapped (holes) (`mke2fs` trace).
- Exact physical placement of nodes allocated by `split_node` / `write` (allocator goal arithmetic is traced; free-space layout is not).
- Kernel read result of an unwritten quota block (`fallocate` output); `ext4_bread` handling of unwritten extents is a driver question.
- Sequencing of several commands inside one `-f` session (bitmaps are flushed once at the end; cached inode buffer vs `zap_block`).
- MMP start delay when the `mmp` feature is on.

<!-- trace round 2026-12-11 -->
# Trace round (whole catalog), 2026-12-11

---

# Round 2 additions (trace round, unit `debugfs`)

Paths: `E:` = `e2fsprogs/v1.47.4`, `L:` = `linux/v7.3`. Marks: `traced` (followed in code), `documented`, `unobserved` (code does not settle it).
Inputs: `debugfs.jsonl` 387 routes, `debugfs.options.tsv` 83 keys, `bases.jsonl` 333 lines (29 mention debugfs). Commands the routes use that the first
trace does not cover: `mkdir rmdir rm kill_file mknod symlink link/unlink (new guards) expand_dir ea_set ea_rm journal_open journal_write journal_close
set_mmp_value dirty set_current_time imap inode_dump punch(truncate) feature(extra names)`; read-only: `stat ex bmap bd htree_dump dx_hash ls ea_list
logdump stats dump_mmp orphan`. Aliases (`debug_cmds.ct`): `ln unlink mkdir ... expand=expand_dir smmp=set_mmp_value eo=extent_open zap=zap_block bd=bdump=block_dump
id=idump=inode_dump jo jc jw jr orphan=orphan_inodes truncate=punch features=feature dirty=dirty_filesys` (traced, `debug_cmds.ct`).

## R1. Option keys of `debugfs.options.tsv`: who owns them

| Key (examples) | Owner | Note |
|---|---|---|
| `mkfs.ext4:-O/-I/-b/-E/-J/-r/-t`, `mke2fs:*`, `-t ext4`, `-b 1024`, `-I 128/256`, `-O has_journal,^extent`, `-J size=`, `-E lazy_*` | mke2fs trace | not debugfs |
| `tune2fs:*` | tune2fs trace | not debugfs |
| `-d`, `-d <dir>`, `-d <directory>` | `mke2fs -d` (populate_fs) | **debugfs `-d` is a different option**: data source of an e2image file, refused unless `-i` ("The -d option is only valid when reading an e2image file") `E:debugfs/debugfs.c:155-161`, `:2596-2597` (traced) |
| `-D` | `e2fsck -D` (rehash) | in debugfs `-D` = `EXT2_FLAG_DIRECT_IO` `E:debugfs.c:2610-2611` |
| `-f` | `e2fsck -f` in the records that name it (HTREE-2000.., MMP-838, INODE-3151) | in debugfs `-f <cmdfile>` = command file `:2593-2594`; `open -f` = `EXT2_FLAG_FORCE` `:250-252` |
| `-y` | `e2fsck -y` | debugfs has no `-y`: getopt string `niwcR:f:b:s:Vd:Dz:` `:2556`, default branch prints usage, exit 1 `:2637-2639` |
| `-o journal_checksum`, `-o journal_async_commit`, `-o data=journal`, `-o debug_want_extra_isize=<n>`, `mount=*` | kernel mount | not debugfs |
| `truncate` | debugfs alias of `punch` (`debug_cmds.ct`), see section 9 of the first trace | inode size is NOT changed |
| `-n`, `-c`, `-w`, `-R`, `-b`, `-s`, `-z`, `-i` | debugfs own (not in the tsv; in `how` texts) | R2 |
| `e2fsck.conf [options]`, `FS_IOC_SET_ENCRYPTION_POLICY` | e2fsck / kernel ioctl | not debugfs |

## R2. Session options not covered by the first trace

| Option | Effect | Pointer |
|---|---|---|
| `-w` | `EXT2_FLAG_RW`; also makes `ext2fs_open` run `ext2fs_mmp_start` on an `mmp` volume (R3) | `E:debugfs.c:2606-2607`; `openfs.c:516-525` traced |
| `-n` | `EXT2_FLAG_IGNORE_CSUM_ERRORS` on open: superblock csum retry loop skipped, MMP csum, EA block csum, dir block csum, inode csum verify skipped (verify functions test the flag) | `debugfs.c:2602-2603`; `openfs.c:241`; `mmp.c:103`; `ext_attr.c:226`; `dirblock.c:34` traced |
| `-c` (catastrophic) | adds `SKIP_MMP | IGNORE_SB_ERRORS`; **bitmaps not read** (`current_fs->block_map == NULL`): every command with `CHECK_FS_BITMAPS` fails "Filesystem bitmaps not loaded" (`setb freeb seti freei punch fallocate write mkdir ea_set ea_rm journal_open ...`); `ssv sif set_bg zap_block set_mmp_value feature link unlink` still work | `debugfs.c:170-171,198-205`; `util.c:185-192`; `xattrs.c:282`, `do_journal.c:876` traced |
| `-s <sb> -b <bs>` | open from a backup superblock; `-s` without `-b` refused ("you must also specify the block size"). With a group-desc-csum fs and `sb > 1`: UNINIT flags cleared, `bg_itable_unused` 0, checksums recomputed, super marked dirty (RW) | `debugfs.c:149-153`; `openfs.c:501-514` traced |
| `-i` | `EXT2_FLAG_IMAGE_FILE` (e2image file) | out of scope (container) |
| `-z <undo>` | `undo_io_manager`, prints the `e2undo` command; any setup failure `exit(1)` | `debugfs.c:173-177`, `:121-139` traced |
| `open -w -f <img>` in a `-f` command file | `EXT2_FLAG_FORCE` skips the unknown-incompat test **and the `journal_dev` refusal** (the journal-device check sits inside `if (!(flags & FORCE))`) | `openfs.c:275-302` traced |

### Refusals of `ext2fs_open` that a multi-edit route can trip (all `traced`, `E:lib/ext2fs/openfs.c`)
After an `ssv` edit makes one of these true, the NEXT debugfs session cannot open the image (use one `-f` session, put the refused edit last, or use `-f`/`-c`/`-n` as noted).
| Condition | Result | Bypass |
|---|---|---|
| `s_checksum` wrong (metadata_csum) | retried 3x; debugfs then retries once with IGNORE_CSUM_ERRORS (prints "Checksum errors in superblock!  Retrying...") `:241-250`; `debugfs.c:182-187` | automatic |
| `s_checksum_type != 1` with metadata_csum and valid `s_checksum` | `EXT2_ET_UNKNOWN_CSUM` `:243-244`; debugfs does NOT retry (only `SB_CSUM_INVALID`) | `-n` |
| `s_magic` != 0xEF53; `s_rev_level` > 1 | `BAD_MAGIC`, `REV_TOO_HIGH` `:262-270` | none |
| unknown bit in `s_feature_incompat`; (RW) unknown bit in `s_feature_ro_compat`; `journal_dev` | `UNSUPP_FEATURE` / `RO_UNSUPP_FEATURE` `:275-301` | `open -f` / `-f` in open |
| `log_block_size > 6`, `log_cluster_size > 16-10`... (`> EXT2_MAX_*-MIN`), `log_block_size > log_cluster_size`, `log_groups_per_flex > 31` | `CORRUPT_SUPERBLOCK` `:304-312` | none |
| `s_log_block_size != s_log_cluster_size` without bigalloc | `CORRUPT_SUPERBLOCK` `:324-328` | none |
| `s_inode_size` < 128, > blocksize, or not a power of 2 | `CORRUPT_SUPERBLOCK` `:331-336` | none |
| 64bit and `s_desc_size == 0` (always) or (not IGNORE_SB_ERRORS and > 1024, < 64, not a power of 2) | `BAD_DESC_SIZE` `:339-350` | `-c` relaxes the range part only |
| `blocks_per_group != clusters_per_group << (log_cluster - log_block)` | `CORRUPT_SUPERBLOCK` `:352-358` | none |
| `inodes_per_group == 0` | `CORRUPT_SUPERBLOCK` `:384-387` | none |
| `blocks_per_group < 8`, `> EXT2_MAX_BLOCKS_PER_GROUP`, `inode_blocks_per_group > EXT2_MAX_INODES_PER_GROUP`, `EXT2_DESC_PER_BLOCK == 0`, `first_data_block >= blocks_count`, `groups_cnt >> 32` | `CORRUPT_SUPERBLOCK` `:395-409` | none |
| `group_desc_count * inodes_per_group != s_inodes_count` | `CORRUPT_SUPERBLOCK` `:411-416` | `-c` |
| meta_bg and `s_first_meta_bg > desc_blocks` | `CORRUPT_SUPERBLOCK` `:419-424` | `-c` |
| bigalloc without `EXT2_FLAG_64BITS` | (debugfs always passes 64BITS) | n/a |
Not checked at open: `blocks_count * blocksize` against the file length, group descriptor contents, group descriptor checksums, `s_first_ino`, `s_reserved_gdt_blocks`, `s_mmp_block` range (checked later by `ext2fs_mmp_read`: `mmp_blk <= s_first_data_block || >= blocks_count` -> `EXT2_ET_MMP_BAD_BLOCK`, `mmp.c:50-52`).

## R3. MMP: what `debugfs -w` does to an `mmp` volume, and `set_mmp_value`

**Open (RW or EXCLUSIVE, no `-c`)**: `ext2fs_open` -> `ext2fs_mmp_start` (`openfs.c:516-525`; failure aborts the open, `Filesystem not open` after). `mmp.c:296-391` (traced):
| Step | What it does |
|---|---|
| read | `ext2fs_mmp_read(s_mmp_block)`: refuses `mmp_blk <= s_first_data_block` or `>= blocks_count` (`MMP_BAD_BLOCK`); reads through its own fd (O_DIRECT unless regular file); csum checked when metadata_csum and not `-n` (`MMP_CSUM_INVALID`); `mmp_magic != 0x004D4D50` -> `MMP_MAGIC_INVALID` (`:44-117`) |
| check interval | `ci = max(s_mmp_update_interval, 5)` (`:316-318`); `mmp_check_interval` of the block overrides only when the seq is not clean (`:337-338`) |
| seq CLEAN (0xFF4D4D50) | skip to write |
| seq FSCK (0xE24D4D50) | `EXT2_ET_MMP_FSCK_ON`, open fails |
| seq > FSCK (unknown) | `EXT2_ET_MMP_UNKNOWN_SEQ`, open fails |
| other seq (<= 0xE24D4D4F) | `sleep(min(2*ci+1, ci+60))`, re-read, changed -> `MMP_FAILED` |
| write | new random seq (`<= SEQ_MAX`), `mmp_nodename` = `gethostname()` (64 bytes, not NUL-guaranteed), `mmp_bdevname` = `strncpy(device_name as typed, 32)`, `mmp_time` = now; `sleep(min(2*ci+1, ci+60))`; re-read; seq must be unchanged; then `mmp_seq = EXT4_MMP_SEQ_FSCK` and write again (`:355-382`) |
Delay: 11 s at ci 5, 360 s at ci 300 (`min(601, 360)`); an image with a non-clean unknown-but-small seq sleeps twice. Wall time `unobserved` (sleep only).
**Close**: `ext2fs_close2` -> `ext2fs_mmp_stop` (`closefs.c:514`; `mmp.c:399-431`): skipped when not mmp/RW, `SKIP_MMP` (`-c`), or `mmp_buf`/`mmp_cmp` NULL; else re-reads; if the block differs from `fs->mmp_buf` -> `EXT2_ET_MMP_CHANGE_ABORT` (nothing written, close returns an error); else `mmp_seq = CLEAN`, `ext2fs_mmp_write`.
**`ext2fs_mmp_write`** (`mmp.c:126-163`): **overwrites `mmp_time` with `gettimeofday` now**, checks `s_mmp_block` in `[first_data_block, blocks_count]`, sets `mmp_checksum` only with metadata_csum (`csum.c:62-73`), writes **1024 bytes** (`sizeof(struct mmp_struct)`) at the start of the block (rest of a larger block untouched).
Result of a plain `debugfs -w` session (any command) on an mmp volume: block = seq CLEAN, `nodename`/`bdevname` = this host / the path argument (first 32 bytes), `mmp_time` = close time, `mmp_check_interval` unchanged, pad untouched, checksum fresh. `traced`.

| `set_mmp_value <field> <v>` | Effect | Pointer |
|---|---|---|
| guards | fs open; `s_mmp_block != 0` ("no MMP block allocated"); RW; args 2-3 (field value); `-l` lists | `set_fields.c:997-1022` |
| buffer | `fs->mmp_buf` if present (RW open without `-c`), else a local buffer read with `ext2fs_mmp_read` (leaks) | `:1024-1040` |
| fields | `magic` 4 (parse_uint), `seq` 4, `time` 8, `nodename` 64 (parse_string), `bdevname` 32 (parse_string), `check_interval` 2, `checksum` 4, `clear` | `:292-305` |
| write | `ext2fs_mmp_write` -> **`time` is replaced by now, `checksum` by the computed one (metadata_csum)**; without metadata_csum `checksum` is stored raw | `:1048-1053`; `mmp.c:134,145` |
| strings | `parse_string` refuses `strlen >= size` (max 63 / 31 chars), copies with `strcpy`: **old bytes after the NUL stay** | `set_fields.c:572-584` |
| `clear` | `ext2fs_mmp_clear` -> `mmp_reset`: whole `mmp_buf` zeroed, magic, seq CLEAN, hostname, device_name, `check_interval = max(s_mmp_update_interval,5)`, written once | `:981-994`; `mmp.c:197-251` |
| no field for | `mmp_pad1` 114:2, `mmp_pad2` 116:904 | `set_fields.c:292-305` |
| **session end** | in a session without `-c` the close **rewrites seq to CLEAN** (`seq <n>` is lost) and, for `magic <bad>`, `mmp_stop`'s read fails (`MMP_MAGIC_INVALID`) so nothing more is written; with `-c` neither start nor stop run and the edit stays | `mmp.c:399-431`, `:114-117` traced |
`ssv mmp_interval <n>` sets `s_mmp_update_interval` (358:2); the name `mmp_update_interval` does not exist; `ssv mmp_block <n>` 8 bytes (360:8) `set_fields.c:153-154` (traced). `dump_mmp [blk]` is read-only: reads the block (`-n` for bad checksums), prints; requires only an open fs `debugfs.c:2412-2475`.

## R4. Directory-creating and deleting commands

### R4.1 `mkdir <name>` (`do_mkdir` -> `do_mkdir_internal` -> `ext2fs_mkdir2`)
Path: `debugfs.c:1828-1841` -> `create_inode.c:378-405` (`strrchr('/')` splits the parent via `ext2fs_namei`) -> `mkdir.c:35-202`.
| Item | Behaviour (traced) | Pointer |
|---|---|---|
| guards | 1 arg; RW; parent lookup; existing name -> `EXT2_ET_DIR_EXISTS` (inode/block accounting rolled back `:195-199`); full parent: `link_append_flag` = `EXT2FS_LINK_EXPAND` so `ext2fs_link` expands the directory (R4.5) | `create_inode.c:51,399-400`; `mkdir.c:161-175` |
| inline | `inline_data` feature on and (`ino == 0`) -> **inline directory regardless of inode size** (no `s_inode_size` test); `i_flags |= INLINE_DATA_FL`, `i_size = 60`, `i_block[0] = parent ino (LE)`, one empty dirent `inode 0, rec_len 56` at byte 4; `ext2fs_inline_data_init` then creates the empty `system.data` xattr; no data block | `mkdir.c:54-56,86-88,109-112,131-133`; `newdir.c:98-126` |
| block dir | block from `ext2fs_new_block2(find_inode_goal)`; block = `.` (rec_len 12, file_type 2 only if `filetype`) + `..` (rec_len `blocksize - csum_size - 12`); with metadata_csum the 12-byte tail at `blocksize-12` (inode 0, rec_len 12, name_len 0, file_type 0xDE, csum) | `newdir.c:29-93` |
| inode | `i_mode = S_IFDIR | (0777 & ~umask)` with `fs->umask = 022` -> **0755**; uid/gid 0; `i_links_count 2`; extents on -> `EXTENTS_FL` and the mapping made by `ext2fs_extent_set_bmap(0)` after the inode write, else `i_block[0] = blk`; `i_size = blocksize`; `i_blocks = 1 block`; times = now (or `fs->now`); large inodes: `i_extra_isize 32`, `i_crtime = now` | `mkdir.c:107-148`; `openfs.c:150`; `inode.c:1038-1074` |
| flags | `flags = 0` from `do_mkdir_internal(..., 0, root)`: no `i_flags` besides extents/inline | `debugfs.c:1837` |
| accounting | `ext2fs_block_alloc_stats2(+1)` (bitmap, bg free blocks, sb free blocks, clears BLOCK_UNINIT, descriptor csum), `ext2fs_inode_alloc_stats2(+1, isdir=1)` (bitmap, bg free inodes, `used_dirs_count`, itable_unused, clears INODE_UNINIT, csum), parent `i_links_count++` (read again, 128-byte write keeps extra bytes) | `mkdir.c:153-189` |
| inode number | `ext2fs_new_inode(parent, ...)`: first free inode `>= max(first_ino, first inode of the parent's group)` | `alloc.c:88-141` |
| not done | no htree index (`EXT2_INDEX_FL` is set only by e2fsck rehash, `grep` of `E:*.c`: `rehash.c:971`), no `casefold`/`encrypt` flag | traced by search |
### R4.2 `rmdir`, `rm`, `kill_file`, `unlink`, `undel`
| Command | Behaviour | Pointer |
|---|---|---|
| `rm <file>` | resolve; read inode (csum-verified); directory -> "file is a directory"; `i_links_count--` written; `ext2fs_unlink(dir, basename)`; if count reaches 0 -> `kill_file_by_inode` | `debugfs.c:1893-1925` |
| `kill_file <ino>` | `i_dtime = max(now, s_inodes_count)` (`fs->now` if set, else `time`); inode written; if the inode has valid blocks: every block through `ext2fs_block_iterate3` -> `block_alloc_stats2(-1)` (one per cluster); `ext2fs_inode_alloc_stats2(-1, isdir)`. **`i_links_count` untouched, dirent untouched, `i_size`/`i_block` untouched** | `:1843-1879,1882-1891`; `ext2fs.h:2400-2411` |
| `rmdir` | dir must be empty (only `.`/`..`; entries with inode 0 ignored); `i_links_count = 0` written, unlink entry, `kill_file`, parent `i_links_count--` only if `> 1` | `:1932-2010` |
| `unlink <path>` | `ext2fs_unlink(dir, base, 0, 0)`: the entry at block offset 0 gets `inode = 0` (name and rec_len stay); any other entry is merged into its predecessor (`prev->rec_len += rec_len`); only the first matching entry; not found -> `EXT2_ET_DIR_NO_SPACE`; block rewritten through `ext2fs_write_dir_block4` (dirent/dx csum recomputed, `dir_iterate.c:265,299`); no link-count change | `unlink.c:34-99`; `debugfs.c:1603-1633` |
| `undel <ino> [name]` | inode must be clear in the bitmap; `i_links_count = 2 (dir) or 1`, `i_dtime = 0`, marks every block (`block_alloc_stats2(+1)`) and the inode; optional link | `:1561-1601` |
### R4.3 `mknod <name> p | c|b <major> <minor>`
`debugfs.c:1774-1826` -> `create_inode.c:260-338`. Guards: fs open only (RW enforced by the library: `ext2fs_link` returns `RO_FILSYS`); `major`, `minor` <= 65535 and fully numeric; `p` takes no numbers (`argc == 3`), `c`/`b` take both (`argc == 5`), anything else prints the usage. Inode: `i_mode = file type bits only` (**no permission bits: 0**), uid/gid 0, `i_links_count 1`, times = `fs->now ? fs->now : time` (atime = ctime = mtime), no flags, no blocks. Device number: both `< 256` -> `i_block[0] = major*256 + minor`, `i_block[1] = 0`; else `i_block[0] = 0`, `i_block[1] = (minor & 0xff) | (major << 8) | ((minor & ~0xff) << 12)`. A fifo (`filetype != S_IFIFO` is always true since `filetype` is an `EXT2_FT_*`) takes the same branch with major = minor = 0: `i_block[0..1] = 0`. dirent type 3/4/5. Socket not reachable from the command. traced.
### R4.4 `symlink <name> <target>` (`create_inode.c:342-375` -> `symlink.c:47-201`)
`target_len = strnlen`; `>= blocksize` -> `EXT2_ET_INVALID_ARGUMENT`. **fast link**: `target_len < 60`: target + NUL in `i_block`, `i_size = len`, no blocks, no EXTENTS_FL. **otherwise** with `inline_data`: tried as inline data (`INLINE_DATA_FL`, `ext2fs_inline_data_set`; on failure falls back to a block); else one block (target zero padded to the block), `i_blocks` 1 block, `EXTENTS_FL` if extents. `i_mode = S_IFLNK|0777`, links 1, dirent type 7. Full parent: `EXT2_ET_DIR_NO_SPACE` -> `ext2fs_expand_dir`, retry. Existing name -> `EXT2_ET_FILE_EXISTS` (inode and block released). traced.
### R4.5 `link`, `expand_dir`, directory full / htree behaviour
| Item | Behaviour | Pointer |
|---|---|---|
| `link <src> <dst>` | see Corrections C2: **no expand** for a linear dir; `dst` existing -> entry named after the source basename in that dir | `debugfs.c:1484-1535` |
| entry insertion | `link_proc` over `DIRENT_FLAG_INCLUDE_EMPTY`: absorbs a following unused entry into the current one when `offset + rec_len < blocksize - (8 + csum_size)`; splits a used entry when `curr_rec_len >= min_rec_len + new_rec_len` (new rec_len = remainder, `inode 0, name_len 0, file_type 0`); reuses an unused entry when it fits; new entry gets the file type only if `filetype`, `name_len` low byte only | `link.c:183-262` |
| indexed dir | `i_flags & EXT2_INDEX_FL` -> `dx_link`: hash with `s_hash_seed`, root `hash_version` (legacy/half_md4/tea; `+3` if `EXT2_FLAGS_UNSIGNED_HASH`), refuses `indirect_levels >= ext2_dir_htree_level(fs)`; full leaf -> `dx_grow_tree` (needs a free block; `i_size += blocksize`, `ext2fs_fallocate(FORCE_INIT|ZERO_BLOCKS)`, leaf split by hash, parent `dx_entry` inserted, possibly index node split or tree deepened; limit `EXT2_ET_DIR_NO_SPACE`) | `link.c:91-169,356-600` |
| `expand_dir <dir>` | appends ONE block: `ext2fs_new_dir_block(0,0)` = empty block (one dirent, inode 0, `rec_len = blocksize - csum_size`, plus the csum tail), `i_size += blocksize`, `i_blocks += 1 block`; **not aware of htree**: on an `INDEX_FL` dir the new block is a plain leaf no `dx_entry` points to. Inline dir -> `ext2fs_inline_data_expand` (not followed: `unobserved`). Dir check: `EXT2_ET_NO_DIRECTORY` for non-dirs | `expanddir.c:31-143`; `debugfs.c:2026-2039` |
| dirent csum | every dir write goes through `ext2fs_write_dir_block4` -> `ext2fs_dir_block_csum_set`: leaf with a tail -> tail csum, else a dx block -> dx csum, else (metadata_csum) `EXT2_ET_DIR_NO_SPACE_FOR_CSUM` unless `-n` | `csum.c:452-466`; `dirblock.c:82` |

## R5. `ea_set`, `ea_rm` (`debugfs/xattrs.c`, `lib/ext2fs/ext_attr.c`)
| Item | Behaviour | Pointer |
|---|---|---|
| syntax | `ea_set [-r] <file> <attr> <value>` or `ea_set -f <valuefile> [-r] <file> <attr>`; the value is `parse_c_string`ed (escapes `\a \b \f \n \t \v \xHH \ooo`; stops at an unescaped `"`); `-f` reads at most **blocksize** bytes; `-r` = raw (no POSIX ACL conversion). `ea_rm <file> <attr>...` | `xattrs.c:239-364`; `cstring.c:16-93` |
| guards | open, RW, **bitmaps loaded**; `ext2fs_xattrs_open` needs `ext_attr` **or** `inline_data` else `EXT2_ET_MISSING_EA_FEATURE` and **`ea_set` returns silently** (no message) | `xattrs.c:278-291`; `ext_attr.c:1753-1755` |
| ACL names | `system.posix_acl_access/default` values are converted from POSIX xattr format to the on-disk `ext4_acl` form unless `-r` | `ext_attr.c:581-635,1612-1620` |
| unchanged value | identical name+value -> no write | `ext_attr.c:1622-1634` |
| name index | longest prefix in order `gnu.`10 `system.posix_acl_default`3 `system.posix_acl_access`2 `system.richacl`8 `security.`6 `trusted.`4 `system.`7 `user.`1; the stored name is the rest; **a name with no known prefix gets `e_name_index 0` and the full name** | `ext_attr.c:393-428,1467` |
| placement | in-inode when `needed <= ibody_free` else in the block (`block_free`) else `EXT2_ET_EA_NO_SPACE`; `ibody_free = inode_size - 128 - extra_isize - 8 - used`, `extra_isize` = inode's, or `s_want_extra_isize`, or 4 if the inode has 0; `system.data` only in-inode; with `ea_inode` and value > `blocksize - 56` (`EXT4_XATTR_MIN_LARGE_EA_SIZE` = bs - 20 - 32 - 4, `ext_attr.c:1588-1589`) (or when it does not fit) the value goes to a new EA inode | `ext_attr.c:1453-1567,1591-1701` |
| order | in-inode entries keep insertion order (new one last); block entries sorted by (name_index, name length, name bytes) | `:1426-1451,1483,1541` |
| write | `ext2fs_xattrs_write`: reads the full inode; **if `i_extra_isize == 0` on a >128-byte inode: zeroes `extra` bytes after 128 and stores `i_extra_isize = s_want_extra_isize or 4`**; `i_extra_isize & 3` -> `INODE_CORRUPTED`; in-inode region only when `i_extra_isize >= 2` and room; writes magic `0xEA020000` at `128 + extra_isize` then entries; block: new block via `ext2fs_alloc_block2` (goal `find_inode_goal`), `i_file_acl` set, `i_blocks += 1 block`; shrinking to no block frees it (`h_refcount--`, release at 0); whole inode record written with csum | `:744-862,502-562,430-500` |
| layout written (R10.5) | in-inode: `e_hash = 0`; block: `e_hash` computed, `h_magic 0xEA020000`, `h_refcount 1`, `h_blocks 1`, **`h_hash` stays 0** (the block rehash exists only in tune2fs), `h_checksum` via `ext2fs_write_ext_attr3` | `ext_attr.c:695-742,825-840`; `grep ext_attr_block_rehash`: `tune2fs.c:828` only |
| EA inode | `ext2fs_new_inode(0,...)`, `i_flags = EA_INODE_FL (|EXTENTS_FL)`, mode `0100600`, links 1; **`i_atime` = crc32c(csum_seed, value) (the hash), `i_ctime` = ref count high, `l_i_version` = ref count low (1)**; value written with `ext2fs_file_write` | `:1275-1324,185-204` |
| refcount | block with `h_refcount > 1`: copy-on-write (old `h_refcount--`) | `:534-541` |
| `ea_rm` | removes the entry and rewrites; missing key -> success, nothing written; EA inode refs decremented | `:1703-1727` |

## R6. Journal commands (`debugfs/do_journal.c`, `debugfs/journal.c`)
### R6.1 `journal_open [-c] [-v 2|3] [-f <extjournal>]` (alias `jo`) — `do_journal_open` `do_journal.c:865-933`
Guards (in order): fs open; RW; **bitmaps loaded** (`-c` session: no); journal not already open ("Journal is already open."); `has_journal` feature ("Journalling is not enabled on this filesystem."); `ext2fs_open_journal` -> `ext2fs_get_journal` + `ext2fs_journal_load`:
| Check in `ext2fs_journal_load` | Result | Pointer |
|---|---|---|
| `s_journal_uuid` null -> internal: inode `s_journal_inum` read; bad inode/not a regular file/too small (`< 1024` blocks)/last mapped block short -> fall back to `s_jnl_blocks` backup once (`s_jnl_backup_type == 1`) and **rewrite the journal inode from it when RW** | `journal.c:327-379` |
| non-null uuid -> external: `fs->journal_name` or blkid lookup, else `EXT2_ET_LOAD_EXT_JOURNAL`; ext sb magic, `journal_dev`, uuid and (metadata_csum) csum checked | `journal.c:399-499` |
| jsb magic `0xC03B3998`; `h_blocktype` 3 (v1) or 4 (v2); v2 with `s_nr_users > 1` -> `JOURNAL_UNSUPP_VERSION`; unknown incompat/ro bits -> `UNSUPP_FEATURE`; csum2 + csum3 together, or csum v2/3 with COMPAT_CHECKSUM -> `CORRUPT_JOURNAL_SB`; csum type != 4 or `s_checksum` wrong -> `CORRUPT_JOURNAL_SB`; `s_blocksize != fs blocksize`; `s_maxlen` > inode length -> corrupt (smaller is clamped) | `journal.c:554-644` |
| state loaded | `j_tail_sequence = j_transaction_sequence = s_sequence`, `j_tail = s_start`, `j_first = s_first`, `j_last = s_maxlen` | `:637-641` |
Then, in order: `update_uuid`, `update_64bit_flag`, (`-c`) `update_journal_csum`, `journal_find_head`.
| Step | Condition and effect (in memory; written by `journal_close`) | Pointer |
|---|---|---|
| `update_64bit_flag` | jsb v2, **fs has `64bit`**, journal lacks JBD2 64bit, journal empty (`s_start == 0`) and no `needs_recovery`: **sets `JBD2_FEATURE_INCOMPAT_64BIT`**. Otherwise prints "Journal needs recovery, will not set 64bit." | `do_journal.c:843-863` |
| `update_uuid` | fs 64bit, journal not 64bit-flagged, empty journal, and (the loop test `z == 0` returns when the first uuid byte is non-zero): copies `fs->s_uuid` into `jsb->s_uuid` | `:811-841` |
| `-c` `update_journal_csum(ver)` | refused when jsb v1 or journal non-empty or needs_recovery ("Journal needs recovery, will not add csums."). metadata_csum fs: `csum3` (ver 3, default) or `csum2` (`-v 2`) set, the other and COMPAT_CHECKSUM cleared, `s_checksum_type = 4`, `j_csum_seed = crc32c(~0, jsb->s_uuid)`. Without metadata_csum: csum2/3 cleared and **`COMPAT_CHECKSUM` (v1) set** | `:768-809` |
| `journal_find_head` | when `s_start != 0`: walks descriptor/commit/revoke blocks with the expected sequence, `j_head` = block after the last commit, `j_transaction_sequence` = next tid; a bad magic or sequence ends the walk silently; unknown block type -> error "while examining journal" | `:651-766` |
`-v` outside 2/3 prints "Unknown journal csum" and uses 3; `-f` sets `fs->journal_name`.
### R6.2 `journal_write [-b <blocks>] [-r <revoke blocks>] [-c] <datafile>` (alias `jw`) — `do_journal_write` `:537-611`
| Item | Behaviour (traced) | Pointer |
|---|---|---|
| guards | journal open ("Journal not open."); `-b` list with no file -> "Need a file to read blocks from."; list syntax `read_list` (comma list and `a-b` ranges); a block number `>= s_blocks_count` -> `EXT2_ET_BAD_BLOCK_NUM` (data blocks and revoke blocks alike) | `:547-597`; `:225-229,343-347` |
| `-c` | **do not commit**: descriptor + data (+ revoke) blocks are written, no commit block, `needs_recovery` not set, `journal_close_trans` returns early (tail and head untouched), `s_start` stays 0 | `:526-532,472-473` |
| feature | `revoke_len > 0` -> `jbd2_set_feature_revoke` on the jsb buffer before the transaction (no version check) | `:508-511` |
| position | empty journal (`j_tail == 0`): `tid = j_tail_sequence`, `start = j_first`; else `tid = j_transaction_sequence`, `start = j_head`. `ENOSPC` when `start + estimate > j_last`. **No wrap** | `:438-464` |
| estimate | `1 + revoke*sz/bs + data*tag_bytes/(bs-16) + data` (integer division, `bs` less the 4-byte tail with csum v2/3) | `:413-436` |
| order | descriptor+data blocks first, then revoke blocks, then the commit block (the kernel writes revoke first) | `:518-527` |
| close of trans | on commit: first transaction -> `j_tail_sequence = tid`, `j_tail = start`, **`jsb->s_start = start` (memory)**; always `j_head = trans->end + 1` where `end = start + estimate` (**not** the real end), `j_transaction_sequence = tid + 1`; `needs_recovery` set in the fs superblock | `:466-496`, commit `:147-152` |
Consequence (traced arithmetic): with data blocks AND revoke blocks the estimate omits the revoke block(s) (integer division gives 0), so in one session the next `journal_write` starts at `end + 1`, i.e. **overwrites the previous transaction's commit block**; with data only (`n` blocks, one descriptor) estimate `n+1`, actual `n+2`, `end+1` is exact. A fresh `journal_open` re-finds the head from the real blocks.
### R6.3 Blocks written (offsets in the journal block; all BE; sizes in bytes)
| Block | Layout | Checksum |
|---|---|---|
| descriptor | header 12 (`h_magic 0xC03B3998`, `h_blocktype 1`, `h_sequence tid`); tags from byte 12; csum v2/3: 4-byte tail `t_checksum` at `blocksize-4` | tail: `crc32c(j_csum_seed, whole block with t_checksum 0)`, `j_csum_seed = crc32c(~0, jsb->s_uuid)` (`journal.c:907-920`) |
| tag size | `journal_tag_bytes`: csum3 -> 16; else 12 (+2 with csum2), minus 4 when no JBD2 64bit: **8 (plain 32-bit), 12 (64bit), 10 (csum2), 14 (csum2+64bit), 16 (csum3, 64bit or not)** | `kernel-jbd.h:386-402` |
| tag | `t_blocknr 0:4` (low 32 bits), `t_checksum 4:2` (csum2 only), `t_flags 6:2` (csum3: the 32-bit flags at 4:4, same low half), `t_blocknr_high 8:4` (written only with JBD2 64bit); csum3: `t_checksum 12:4` | `kernel-jbd.h:139-153`; `do_journal.c:350-369` |
| tag flags | `SAME_UUID 2` on every tag except the first of each descriptor block; `LAST_TAG 8` only on the tag of the LAST block of the whole list (`i == block_len-1`), so a full earlier descriptor has no LAST_TAG; `ESCAPE 1` when the data block's first 4 bytes equal the magic (those 4 bytes are zeroed in the journal copy) | `do_journal.c:352-365` |
| tag checksum | `crc32c(j_csum_seed, tid BE32)` then `crc32c(.., data block as written, i.e. after escaping)`; stored low 16 bits (csum2) or 32 bits (csum3) | `journal.c:922-940` |
| **UUID after the first tag (bug)** | `memcpy(jdbt + tag_bytes, jsb->s_uuid, 16)` with `jdbt` a `journal_block_tag_t *` (12 bytes): the 16 bytes land at **descriptor + 12 + 12*tag_bytes** (8 -> byte 108, 12 -> 156, 10 -> 132, 14 -> 180, 16 -> 204), not right after the tag; `tag_bytes += 16` only advances the next tag position (tag 1 at `12 + tag_bytes + 16`, then `+ tag_bytes` each). Bytes right after tag 0 stay 0 (fresh `getblk` buffer); later tags may overwrite the misplaced UUID (8-byte tags: tag 9 at 108) | `do_journal.c:354-358,386` |
| second and later descriptors | the buffer is **reused without clearing**: tags of the previous descriptor stay behind the new ones; the first tag of each descriptor again has no SAME_UUID and gets the misplaced UUID | `:300-341` |
| data block | the host file's blocks in order (`fread` of `blocksize` each; a short file -> error after earlier blocks were written, no commit) at `trans->block` after its descriptor | `:313-385` |
| revoke | header 16 (`h_blocktype 5`, `r_count` BE32 at 12 = bytes used **including the 16-byte header**), records BE32 (BE64 with JBD2 64bit); csum v2/3 tail; one reused buffer, restarted at offset 16 **without clearing** so a later revoke block keeps earlier records after its `r_count`; always written at the end (`offset > 0` always true) | `:160-262` |
| commit | `h_magic`, `h_blocktype 2`, `h_sequence`; `h_chksum_type 12:1`, `h_chksum_size 13:1`, `h_chksum[8] 16:32`, `h_commit_sec 48:8`, `h_commit_nsec 56:4`. csum v2/3: type/size 0, `h_chksum[0]` = `crc32c(j_csum_seed, whole block)` with `h_chksum[0]` 0. COMPAT_CHECKSUM (v1): type 1, size 4, `h_chksum[0] = crc32_be(~0, every journal block from the transaction start to the block before the commit)`. None: all 0. `h_commit_sec = cpu_to_be32(tv_sec)` assigned to the 64-bit field: on a little-endian host bytes 48..51 = tv_sec big-endian, 52..55 = 0 (reads as `tv_sec << 32` BE64); `h_commit_nsec = be32(usec*1000)`; time comes from `gettimeofday`, not `fs->now` | `:67-158`; `journal.c:886-900` |
| journal sb | `journal_close` -> `ext2fs_journal_release`: `s_sequence = j_tail_sequence`, jsb csum set (csum2/3: `crc32c(~0, 1024 bytes with s_checksum 0)`, BE at 0xFC, **seed ~0 not the uuid seed**), buffer written. `s_start`, feature words changed earlier in memory are only written here | `journal.c:646-678,47-94,873-884` |
**If the session ends without `journal_close`** (`close_filesystem` does not close the journal, `debugfs.c:324-344`): the journal superblock is never written (no `s_start`, no new feature bits, no `s_sequence`), the log blocks stay, and the fs superblock carries `needs_recovery` (set by the commit and flushed). `traced` (`current_journal` is file-static, no reference at exit).
`journal_close` (`jc`): "Journal not open." when not open. `journal_run` (`jr`): requires RW, bitmaps, journal closed; `ext2fs_run_ext3_journal`: flush, replay (`recover`), reopen the fs (**MMP and open rules apply again**), then `needs_recovery` cleared by the caller; replay needs a valid chain (`journal.c:802-871`, `do_journal.c:948-972`). `logdump`, `orphan` are read-only.

## R7. Other commands used by the routes
| Command | Behaviour | Pointer |
|---|---|---|
| `dirty [-clean]` | RW; `s_state &= ~EXT2_VALID_FS` (or `|= VALID_FS` with `-clean`), super dirty. Flush keeps the in-memory state for the primary (`fs_state` restored) | `debugfs.c:533-548`; `closefs.c:301,327,428` |
| `set_current_time <t>` | `current_fs->now = t` (formats of `string_to_time`: `now`, `@N`, `YYYYMMDD[HHMM[SS]]`, integer). Affects: new-inode times (`write`, `mknod`, `write_new_inode`), `s_wtime`, `kill_file` dtime. Does **not** affect `gettimeofday` users: journal commit time, MMP time. Does not set `USE_FAKE_TIME` | `debugfs.c:2231-2251`; `create_inode.c:313,826`; `ext2fs.h:2404-2410` (`ext2fsP_get_time`: `assumed`) |
| `imap <file>` | read-only: group, block (`itable + (ino-1)%ipg*isize / bs`), offset | `debugfs.c:2128-2158` |
| `inode_dump [-b|-e|-x] <file>` | read-only hexdump of the record / `i_block` / bytes after `128 + extra_isize` | `:2160-2228` |
| `ffb`, `bmap`, `stat`, `ex`, `bd`, `htree_dump`, `dx_hash`, `ls`, `ea_list`, `stats`, `logdump`, `dump_mmp`, `orphan` | read-only (do not set the dirty flags). Exceptions: `ffb` (first trace), `bmap -a` | first trace sections 5, 13 |
| `init_filesys`, `lsdel`, `mi` | not used by any route (`mi` is interactive) | grep of the `how` texts |

## R8. Field tables not in the first trace
### R8.1 `ssv` / `set_super_value` (`set_fields.c:89-194`; one name = one field, `s_` prefix optional, `_lo`/`_hi` pick a half; arrays `name[i]`)
| Name | Offset:size | Parser | Notes |
|---|---|---|---|
| `def_hash_version` | 252:1 (0xFC) | `parse_hashalg` | **only `legacy`, `half_md4`, `tea` (case-insensitive) or `HASHALG_<0..255>`; a plain number (`3`) is rejected: "Invalid hash algorithm"** (`hashstr.c:26-71`) |
| `hash_seed`, `uuid`, `journal_uuid`, `encrypt_pw_salt` | 236:16, 104:16, 208:16, 600:16 | `parse_uuid` | `null`/`clear`, `time`, `random`, or a UUID string; `random` is not reproducible |
| `flags` | 352:4 | uint | `s_flags` (signed/unsigned hash 1/2, ...) |
| `min_extra_isize`, `want_extra_isize` | 348:2, 350:2 | uint | no check against `s_inode_size` |
| `mmp_interval`, `mmp_block` | 358:2, 360:8 | uint | name is `mmp_interval` |
| `log_groups_per_flex`, `checksum_type`, `encryption_level` | 372:1, 373:1, 374:1 | uint | |
| `kbytes_written` | 376:8 | uint | re-added to at close when non-zero |
| `last_orphan`, `orphan_file_inum`, `usr_quota_inum` .. | 232:4, 640:4, 576:4 | uint | no validity check |
| `checksum_seed`, `checksum`, `lpf_ino`, `overhead_clusters`, `backup_bgs[0..1]`, `encrypt_algos[0..3]`, `jnl_blocks[0..16]` | 624:4, 1020:4, 616:4, 584:4, 588+4i, 596+i, 268+4i | uint | `checksum` is overwritten at flush with metadata_csum; with `checksum_seed` changed, the NEXT open derives a different `csum_seed` (`csum.c:33-41`) |
| times `mtime wtime lastcheck mkfs_time first_error_time last_error_time` | 4 bytes + `_hi` byte | `parse_sb_time` | value via `string_to_time`; `_hi` byte holds the 2 epoch bits (`EXT4_EPOCH_MASK`); the plain name writes both; `wtime` is overwritten at flush anyway |
| `encoding` | 636:2 | `parse_encoding` | name or number |
| **not settable by name** | `s_magic` 56, `s_encoding_flags` 638, `s_first_error_errcode`/`s_last_error_errcode` 634/635, `s_reserved[94]`, `s_reserved_pad` 375 | | need `zap_block` on the superblock block |
Value limit: `limit` from `info->size`, doubled when a second pointer exists (so `blocks_count`, `free_blocks_count`, `r_blocks_count` accept 64 bits and write the high half to the `_hi` word whether or not `64bit` is on). Superblock offsets (hex comments `ext2_fs.h:653-779`): `s_inodes_count 0, s_blocks_count 4, s_r_blocks 8, s_free_blocks 12, s_free_inodes 16, s_first_data_block 20, s_log_block_size 24, s_log_cluster_size 28, s_blocks_per_group 32, s_clusters_per_group 36, s_inodes_per_group 40, s_mtime 44, s_wtime 48, s_mnt_count 52, s_max_mnt_count 54, s_magic 56, s_state 58, s_errors 60, s_minor_rev 62, s_lastcheck 64, s_creator_os 72, s_rev_level 76, s_first_ino 84, s_inode_size 88, s_block_group_nr 90, features 92/96/100, s_uuid 104, s_volume_name 120, s_last_mounted 136, s_journal_inum 224, s_journal_dev 228, s_last_orphan 232, s_hash_seed 236, s_def_hash_version 252, s_jnl_backup_type 253, s_desc_size 254, s_default_mount_opts 256, s_first_meta_bg 260, s_mkfs_time 264, s_jnl_blocks 268, s_blocks_count_hi 336, s_r_blocks_hi 340, s_free_blocks_hi 344`. (The first trace's list is consistent; `traced` against the struct.)
### R8.2 `sif` fields the first trace does not list
`translator` 36:4 (Hurd alias of version), `frag` 116:1, `fsize` 117:1, `author` 124:4 (Hurd aliases; `FLAG_ALIAS`: share bytes with `blocks_hi`/`file_acl_high`/`uid_high`... — writing one changes the Linux field), `ctime_extra` 132:4, `mtime_extra` 136:4, `atime_extra` 140:4, `crtime_extra` 148:4, `version_hi` 152:4, `bmap[n]` (allocating `ext2fs_bmap2(BMAP_ALLOC|BMAP_SET)` through the in-memory copy; extents or block map by `EXTENTS_FL`). `block[IND|DIND|TIND]` 88/92/96. time names write the low 32 bits and the `_extra` word (`__encode_extra_time(t, 0)`: epoch bits, nsec 0), so a plain `mtime` edit zeroes `mtime_extra`'s nsec; `dtime` has no extra. `size_hi` selects `i_size_high` 108. (`set_fields.c:196-251,615-641`, traced)
### R8.3 `set_bg` fields not listed
ext4 table (desc size >= 64): `block_bitmap`/`inode_bitmap`/`inode_table` (4+4 hi), `free_blocks_count`/`free_inodes_count`/`used_dirs_count`/`itable_unused` (2+2 hi), `flags`, `exclude_bitmap` (4+4), `block_bitmap_csum`, `inode_bitmap_csum` (2+2 hi), `checksum` (`calc`). ext2 table (32-byte descriptors): the same without `_hi`, no `exclude_bitmap`, no `*_csum`. **A descriptor of 32 bytes with metadata_csum cannot have its bitmap csums edited by name** (`set_fields.c:253-290`). Descriptors larger than 64: only the first 64 bytes are nameable (`:930-946`).

## R9. Checksums and defaults added to the matrix
| Structure | Recomputed by | Not recomputed by | Pointer |
|---|---|---|---|
| dir leaf tail, dx block | every `ext2fs_write_dir_block4` (link, unlink, mkdir, symlink, expand_dir, dx split, `write`) | `zap_block` | `dirblock.c:82`; `csum.c:452-466` |
| xattr block `h_checksum` | `ext2fs_write_ext_attr3` (`ea_set`, `ea_rm`, refcount change) | `zap_block` | `ext_attr.c:251-278` |
| MMP block | `ext2fs_mmp_write` (open start, stop, `set_mmp_value`) | `zap_block` | `mmp.c:126-163` |
| journal sb, descriptor, revoke, commit, tags | `journal_write`/`journal_close` as in R6.3 | `zap_block` on a journal block | `journal.c` |
| orphan file block | not written by any debugfs command (`lib/ext2fs/orphan.c` is used by mke2fs/tune2fs/resize2fs) | `zap_block` | `orphan.c:122-217` |
Defaults: `fs->umask` 022 (`openfs.c:150`); `fs->now` from `SOURCE_DATE_EPOCH` (also sets USE_FAKE_TIME) or `E2FSPROGS_FAKE_TIME` (`openfs.c:152-160`); `link_append_flag` = `EXT2FS_LINK_EXPAND` (`create_inode.c:51`); new large inodes `i_extra_isize 32`, `i_crtime = now`, bytes 160..`s_inode_size` zero (`inode.c:1062-1069`); inode allocation start group = parent's (`alloc.c:104-109`).

## R10. Layout rules the edits must keep (structures not in section 12 of the first trace)
### R10.1 jbd2 superblock (`kernel-jbd.h:183-233`, BE, in journal block 0 = first block of the journal inode / ext journal block `sb+1`)
`s_header 0:12` (`h_magic 0xC03B3998`, `h_blocktype` 3 or 4, `h_sequence`), `s_blocksize 12:4`, `s_maxlen 16:4`, `s_first 20:4`, `s_sequence 24:4`, `s_start 28:4`, `s_errno 32:4`, `s_feature_compat 36:4` (COMPAT_CHECKSUM 1), `s_feature_incompat 40:4` (REVOKE 1, 64BIT 2, ASYNC_COMMIT 4, CSUM_V2 8, CSUM_V3 0x10, FAST_COMMIT 0x20), `s_feature_ro_compat 44:4`, `s_uuid 48:16`, `s_nr_users 64:4`, `s_dynsuper 68:4`, `s_max_transaction 72:4`, `s_max_trans_data 76:4`, `s_checksum_type 80:1` (4 = crc32c), `s_padding2 81:3`, `s_num_fc_blks 84:4`, `s_padding 88:164`, `s_checksum 252:4`, `s_users 256:768`; struct size 1024. Checksum: `crc32c(~0, 1024 bytes, s_checksum 0)`. Feature rules the loader enforces: csum2 and csum3 exclusive; csum2/3 with COMPAT_CHECKSUM refused; unknown bits refused (`journal.c:604-620`). v1 superblock (`h_blocktype 3`): bytes `>= 0x24` are cleared when any feature/`nr_users` set (`clear_v2_journal_fields`, `:543-551,572-577`). `s_first` >= 1 (log starts at block `s_first`, `j_first`).
### R10.2 Descriptor / revoke / commit / tags: R6.3. Escape rule and tag sizes there; kernel reader skips a 16-byte UUID after every tag lacking SAME_UUID (`count_tags` in `do_journal.c:624-649` uses the same).
### R10.3 Directory structures (`ext2_fs.h:239-275,1042-1123`; `csum.c:192-466`)
| Structure | Layout | Checksum / coverage |
|---|---|---|
| dirent | `inode 0:4`, `rec_len 4:2` (min 8, multiple of 4; `rec_len` encoding for 64 KiB blocks via `ext2fs_set_rec_len`), `name_len 6:1`, `file_type 7:1` (low 3 bits: 0 unknown, 1 reg, 2 dir, 3 chr, 4 blk, 5 fifo, 6 sock, 7 symlink), `name 8:` ; min rec_len = `(name_len + 8 + 3) & ~3` | — |
| leaf tail (metadata_csum) | last 12 bytes: `det_reserved_zero1 0:4 = 0`, `det_rec_len 4:2 = 12`, `det_reserved_name_len 6:2 = 0xDE00` (name_len 0, file_type 0xDE), `det_checksum 8:4`; the previous entry's rec_len ends at `blocksize - 12` | `crc32c(csum_seed, ino LE32, i_generation LE32, bytes 0 .. blocksize-12)` (the dir's own generation) |
| dx root (block 0) | `.` dirent rec_len 12 (0:12); `..` dirent rec_len `blocksize - 12` (12:12 incl. name); `dx_root_info` at 24: `reserved_zero 4`, `hash_version 1` (0 legacy, 1 half_md4, 2 tea), `info_length 1 = 8`, `indirect_levels 1`, `unused_flags 1`; `dx_countlimit` at 32 (`limit 2`, `count 2`) overlays the first entry's hash; entries `{hash 4, block 4}` from 32 (the first entry's hash slot is the countlimit, its block at 36) | dx tail `{dt_reserved 4, dt_checksum 4}` at `32 + limit*8` |
| dx node (index block) | fake dirent: `inode 0`, `rec_len = blocksize`, `name_len 0` (0:8); `dx_countlimit` at 8; entries from 8; tail at `8 + limit*8` | |
| dx csum | `crc32c(csum_seed, ino LE32, gen LE32, bytes [0, count_offset + count*8), first 4 bytes of the dx tail, 4 zero bytes)` where `count_offset` 32 (root) or 8 (node); refused when `count_offset + limit*8 > blocksize - 8` | `csum.c:366-408` |
| limits written by the library | without metadata_csum `limit = (blocksize - (32|8)) / 8`; with it minus one entry (8 bytes for the tail) | `link.c:514-516,534-536`; `ext2fs.h:2246-2248` |
| inline dir | `i_block[0]` = parent ino (LE32, 0:4), then dirents from byte 4 in the 56 bytes left of `i_block`; entries beyond 60 bytes in the `system.data` xattr value | `newdir.c:98-126` |
### R10.4 Inode extra fields (`inode.c:1062-1069`, `ext_attr.c:771-790`)
`i_extra_isize` (128:2) must be a multiple of 4 for the xattr code (`& 3` -> corrupt); in-inode xattr magic lives at `128 + i_extra_isize`; `i_checksum_hi` (130) is covered only when `i_extra_isize >= 4`; the extra area ends at `s_inode_size`.
### R10.5 Extended attribute structures (`ext2_ext_attr.h:18-58`)
| Structure | Layout | Rules written by `ext2fs_xattrs_write` |
|---|---|---|
| block header 32 | `h_magic 0:4 = 0xEA020000`, `h_refcount 4:4`, `h_blocks 8:4 = 1`, `h_hash 12:4`, `h_checksum 16:4`, `h_reserved 20:12` | `h_hash` left 0 by debugfs; checksum `crc32c(csum_seed, blocknr LE64, whole block with h_checksum 0)` (`csum.c:129-180`; the inode number is not in the seed) |
| entry 16 + name | `e_name_len 0:1`, `e_name_index 1:1`, `e_value_offs 2:2`, `e_value_inum 4:4`, `e_value_size 8:4`, `e_hash 12:4`, name at 16; entry length `(name_len + 16 + 3) & ~3`; list ends at a 4-byte zero word | values packed from the end of the region downward, each rounded up to 4; block: offsets from the block start; in-inode: offsets from the first entry; `e_hash`: name chars (unsigned) rotate-5 xor, then value as LE32 words rotate-16 xor (`ext_attr.c:48-73`), 0 in-inode, with `ea_inode` also the EA inode hash |
| in-inode region | magic `0xEA020000` at `128 + extra_isize`, entries after it, `s_inode_size - 128 - extra_isize - 4` bytes | |
### R10.6 MMP block: R3 and `ext2_fs.h:1158-1189`
`mmp_magic 0:4 = 0x004D4D50`, `mmp_seq 4:4` (CLEAN 0xFF4D4D50, FSCK 0xE24D4D50, valid range `<= 0xE24D4D4F`), `mmp_time 8:8`, `mmp_nodename 16:64`, `mmp_bdevname 80:32`, `mmp_check_interval 112:2` (min 5), `mmp_pad1 114:2`, `mmp_pad2 116:904`, `mmp_checksum 1020:4`; checksum `crc32c(csum_seed, bytes 0..1019)` only with metadata_csum (the struct comment says "uuid+mmp_block"; the code covers uuid seed + the first 1020 bytes, `csum.c:43-48`). `s_mmp_update_interval` 0..300 (`ext2fs_mmp_init`: 0 -> 5, > 300 `INVALID_ARGUMENT` `mmp.c:260-264`; debugfs `ssv` has no such check).
### R10.7 Orphan file block (`ext2_fs.h:1125-1131`; `L:fs/ext4/ext4.h:1530-1546`; `L:fs/ext4/orphan.c:520-565`; `E:lib/ext2fs/orphan.c:45-62`)
Block = `(blocksize - 8)/4` LE32 inode slots, tail at `blocksize - 8`: `ob_magic 0x0b10ca04`, `ob_checksum`. Checksum (both implementations): `crc32c(csum_seed, orphan-file ino LE32, its i_generation LE32, physical block number LE64, first (blocksize-8) bytes)` (kernel `of_csum_seed = i_csum_seed`, `orphan.c:600`). mke2fs/tune2fs/resize2fs write these; **debugfs has no command that does** (`orphan_inodes` is a read-only listing, `do_orphan.c`).
### R10.8 Fast commit area (`L:fs/ext4/fast_commit.h:11-71`; `E:lib/ext2fs/fast_commit.h` same bytes)
Records are TLV `ext4_fc_tl {fc_tag LE16, fc_len LE16}` + value: `ADD_RANGE 1` {ino LE32, ex 12 = struct ext4_extent}; `DEL_RANGE 2` {ino, lblk, len}; `CREAT 3`/`LINK 4`/`UNLINK 5` {parent_ino LE32, ino LE32, name[]} (len = 8 + name length); `INODE 6` {ino LE32, raw inode}; `PAD 7`; `TAIL 8` {tid LE32, crc LE32}; `HEAD 9` {features LE32 (supported 0), tid LE32}. The area is the last `s_num_fc_blks` blocks of the journal (default 256, `kernel-jbd.h:62`). **No debugfs command writes fast-commit blocks** (`do_journal.c` handles descriptor, revoke, commit only); CRC coverage of the TAIL `unobserved` (not read).

## R11. Base layouts (bases whose last writer is debugfs: `by: field-edit`)
Common to all: debugfs never changes the image length (the library writes inside the existing blocks, `unobserved` only for an `ssv blocks_count` that names blocks beyond the file); primary superblock rewritten at close with a fresh `s_wtime` (and `s_kbytes_written` if non-zero), checksum fresh; **backup superblocks and non-meta_bg backup descriptor tables keep the mke2fs values** (C1). Inode record position: block `itable(g) + ((ino-1) % ipg) * isize / bs`, offset `((ino-1) % ipg) * isize % bs`, `g = (ino-1)/ipg` (`inode.c:966-983`); group descriptor `g` at descriptor-table byte `g * desc_size` (32, or `s_desc_size` with 64bit). The block/inode table positions come from the mke2fs trace (`itable`, bitmaps, journal, flex_bg).
| Base | Steps and what debugfs leaves | Structures touched (offset:size) | Checksums |
|---|---|---|---|
| **a removed case** (`mke2fs -O ^extent,^64bit`, then debugfs) | (1) `write <host> A` on an image without extents/inline: block-mapped inode **12** (first free `>= first_ino 11` in group 0 after lost+found 11; `traced`, `alloc.c:104-139`), `i_blocks` = 3 blocks in 512-byte units, `i_block[0..2]` direct blocks from the library goal, dirent type 1; (2) `feature extent`: `s_feature_incompat` (96:4) `|= 0x40`, nothing else; (3) `write <host> B`: now `extents` is on -> inode **13** with `EXTENTS_FL 0x80000` in `i_flags` (32:4) and a fresh empty header at 40 (`F3 0A`, entries 0, `eh_max 4`, depth 0) plus B's own data blocks mapped by it; (4) `sif B block[..]`, `sif B links_count 0`, `unlink B`: only the inode record and B's directory entry (rec_len merged into the previous entry, `inode` not zeroed unless offset 0). B's own data blocks stay marked in the block bitmap, inode 13 stays marked in the inode bitmap, `i_dtime` stays 0, `bg_free_*` as left by (3) | sb 96:4, inodes 12 and 13 (records, 256 or 128 bytes), root dir block(s), bitmaps via alloc stats | inode csum recomputed at each `sif`/`write`; sb csum at each close; **the root dir block keeps its tail csum** (unlink writes through `write_dir_block4`); each step is a separate session unless `-f` |
| **EXT4-VAL-INODE-005** (extents fs, empty regular file) | `write` of a host file (empty file: header only; a sparse host file: only data blocks copied) then `sif <ino> size <v>`: `i_size` 4:4 = low 32 bits, `i_size_high` 108:4 = high 32 (`5 GiB` = 0x1_4000_0000 -> 0x40000000 / 1; 2^32 -> 0 / 1). Nothing else (no `i_blocks`, no extent change). Needs `huge_file`? no: the library does not test features here | inode record | inode csum recomputed |
| **EXT4-VAL-HTREE-019** (`dir_index` fs) | `ssv def_hash_version legacy|half_md4|tea` -> sb 252:1 = 0/1/2 (names only, R8.1). **debugfs cannot build the htree**: `link`/`mkdir`/`write` leave `EXT2_INDEX_FL` unset; only `dx_link` works on an already indexed dir. The "grow the directory" step needs `e2fsck -fD` or the kernel (that the rehash copies `s_def_hash_version` into `dx_root_info.hash_version` was not read here: `unobserved`); signedness: `s_flags` (352:4) bit 1 signed / 2 unsigned set by mke2fs, not by this edit | sb 252:1 | sb csum |
| **EXT4-INODE-020** (any fs) | `feature imagic_inodes`: `s_feature_compat` (92:4) `|= 0x2`; `sif <dir> flags <old|0x2000>`: `i_flags` 32:4 (`EXT2_IMAGIC_FL 0x2000`) on the directory inode; no other change. The flag is not interpreted by any debugfs command | sb 92:4; inode 32:4 | sb csum; inode csum |
| **EXT4-VAL-SUPER-004** (`mke2fs -O ^has_journal`, small image) | `write f` -> inode **12** (links 1, size = host size); `unlink f` -> directory entry gone (`inode` 0 if first in its block, else merged); `sif <12> links_count 0`; `sif <12> dtime 0` (parses as seconds 0 via the `fallback`, `util.c:231-235`); `ssv last_orphan 12` -> sb 232:4 = 12. The inode keeps its blocks, its bitmap bits and `EXTENTS_FL`; `i_dtime 0` ends the chain; no `s_state` change (the ORPHAN_FS bit 0x4 is not set by any of these) | sb 232:4; inode 12 (links 26:2, dtime 20:4); root dir block | inode csum, sb csum; `bg_free_inodes_count` still counts inode 12 as used |
| **EXT4-SB-002** | `ssv first_ino 20` -> sb 84:4 = 20 (sb csum recomputed). Order matters for later `write`s: new inodes start at `max(first_ino, group start)` (`alloc.c:108-109`), existing inodes 11..19 (e.g. lost+found 11) stay | sb 84:4 | sb csum |
| **EXT4-VAL-INODE-014** (`-I 256`) | `ssv min_extra_isize 20` -> sb 348:2 = 20 (also `want_extra_isize` 350:2 on request); no per-inode change | sb 348:2 | sb csum |
| **EXT4-VAL-SPECIAL-001** (variant both words non-zero) | `mknod n c|b <maj> <min>` (inode, `i_mode` = type bits only, `i_block[0..1]` per R4.3) then `sif <ino> block[0] <old>` / `block[1] <new>`: 40:4 and 44:4; `i_blocks` 0, `i_size` 0 | inode i_block 40:8 | inode csum |
Worked numbers (smallest build): not derivable without the mke2fs layout of the chosen size/block size; the debugfs-side formulas above are exact. `unobserved`: the physical block numbers chosen for `write` data (allocator goal arithmetic is in the first trace section 8).

## R12. Traps (new; numbering continues the first trace)
24. **`debugfs -w` on an `mmp` volume** sleeps `2*ci+1` s (11 s default) at open, rewrites the MMP block (seq FSCK during the session, CLEAN at close, host/device name, time), and **`set_mmp_value seq/time/checksum` cannot persist**: seq is reset to CLEAN at close, time is always now, checksum always recomputed. Only a `-c` session leaves a `set_mmp_value seq <n>` edit. (R3)
25. **`journal_open` on a `64bit` filesystem sets JBD2 `64BIT` on a clean journal**, so tags are 12 bytes (not 8) and revoke records 8 bytes, even when the route expects the 32-bit forms; use an fs made `^64bit` for 8-byte tags. (R6.1)
26. **No `journal_close` = no journal superblock update** (no `s_start`), yet `needs_recovery` is set in the fs superblock. `journal_write -c` leaves written but uncommitted blocks. (R6.2/R6.3)
27. **The descriptor UUID is written 12*tag_bytes bytes after the first tag** (byte 108 for 8-byte tags), not at byte 20; bytes 20..35 stay 0. A route that says "UUID at 20:16" describes the kernel layout, not debugfs output. (R6.3, `do_journal.c:355-357`)
28. **Several `journal_write` in one session**: next transaction starts at `estimate+1`; with revoke blocks it overwrites the previous commit block. Use a `journal_close`/`journal_open` pair between transactions. (R6.2)
29. **`debugfs link` does not expand a full directory; `write`/`mkdir`/`mknod`/`symlink` do.** `link` also never changes `i_links_count`. (C2)
30. **`ssv def_hash_version <number>` is refused**; use `legacy|half_md4|tea|HASHALG_<n>`. The records EXT4-SB-062 ("a number is accepted") describes the opposite. `hashstr.c:49-71`.
31. **`mkdir`, `symlink`(slow), `write` on an `inline_data` volume create inline objects regardless of the inode size**; and **`ea_set` on a volume with neither `ext_attr` nor `inline_data` does nothing and prints nothing.**
32. **Every command that writes a directory re-creates the tail checksum**; a route that wants a stale dir csum must `zap_block` last, and that block must not be touched by a later `link`/`unlink`/`mkdir` in the same directory.
33. **`ea_set` writes `h_hash 0` in the block header and `e_hash 0` in in-inode entries** (the kernel writes a block hash and, for block entries, nonzero entry hashes; for in-inode entries the kernel also leaves 0). A record that needs a non-zero `h_hash` needs a byte edit or tune2fs.
34. **`mknod` makes mode 0 permission bits** (type bits only), uid/gid 0; fifo and device share the `i_block[0..1] = 0` branch for major=minor=0.
35. **Edits that make the next open fail** (R2 table): put them last or in a `-f` command file; `-c`, `-n` and `open -f` bypass only the rows marked.
36. **`rm` is not `kill_file`**: `rm` decrements the link count and only kills at 0; `kill_file` leaves links, dirent and blocks fields, sets only `i_dtime` and frees bitmap bits.
37. **`unlink` the first entry of a block leaves its name bytes and rec_len** (only `inode` is zeroed): a deleted-entry form, not an absorbed one; later entries are absorbed into the predecessor.
38. **`debugfs -d` and `-D` mean something else than `mke2fs -d` and `e2fsck -D`** (R1).
39. **Orphan-file blocks and fast-commit blocks cannot be produced by any debugfs command**; they need `zap_block`/byte edits with the checksums of R10.7 / R10.8.

## Corrections

**C1.** Existing, section 1 table row "Backups" (and the matching phrases in section 1.1 "backups" / "descriptors" and trap 6): "Flush then writes only the primary superblock and the primary descriptor blocks; **backup superblocks and backup descriptor tables stay as the earlier writer left them**".
Right value: true for backup superblocks (`closefs.c:390`) and for the classic backup descriptor tables (`old_desc_blk` is written only when `!MASTER_SB_ONLY || i == 0`, `closefs.c:398-399`). **Not true with `meta_bg`**: `new_desc_blk` is written for every group that has one, with no `MASTER_SB_ONLY` test (`closefs.c:405-412`); `ext2fs_super_and_bgd_loc2` gives one to groups `g` with `g % desc_per_block` in `{0, 1, desc_per_block-1}` for meta groups `>= s_first_meta_bg` (`closefs.c:103-118`). So on a meta_bg volume all three copies of each meta-group descriptor block are rewritten from the in-memory table (they agree with the primary), and only backup superblocks and the descriptor tables of groups below `s_first_meta_bg` stay stale. `traced`.
**C2.** Existing, section 5 table row `link <src> <name>` (`ln`): "... `ext2fs_link`: new dirent in the directory (rec_len split, file type byte ...; dir block checksum recomputed; **expands the directory if full**; htree dir -> `dx_link`)".
Right value: `make_link` calls `ext2fs_link(current_fs, dir, dest, ino, ext2_file_type(mode))` with no `EXT2FS_LINK_EXPAND` (`debugfs.c:1530-1531`), so a full linear directory returns `EXT2_ET_DIR_NO_SPACE` (`link.c:671-673`) and nothing is written (message "make_link: No free space in the directory"). The expansion belongs to `write`, `mkdir`, `mknod` (they pass `link_append_flag`, initialised to `EXT2FS_LINK_EXPAND`, `create_inode.c:51,303,400,818`) and to `symlink` (explicit `ext2fs_expand_dir` on `DIR_NO_SPACE`, `create_inode.c:362-370`). An indexed directory grows through `dx_grow_tree` for every caller (`link.c:586-588`). `dx_link` is now `traced` (`link.c:557-600`), no longer `assumed`. `traced`.
**C3 (completion, not a contradiction).** Existing, section 1 row "MMP": "with `mmp` feature and RW, open runs `ext2fs_mmp_start` (writes the MMP block, waits) (`unobserved` timing)". The sleeps, the intermediate seq values, the failure rules and the close-time `ext2fs_mmp_stop` rewrite are traced in R3 above; the delay is `2*ci+1` seconds (`min(2*ci+1, ci+60)`) per sleep.
