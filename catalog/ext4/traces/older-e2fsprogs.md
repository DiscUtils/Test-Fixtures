# Writer trace: older e2fsprogs (mke2fs, tune2fs, e2fsck, resize2fs, fuse2fs, libext2fs at the `older:` eras)

Source: `e2fsprogs` tags read with `git show <tag>:<path>` / `git grep <tag>`. Pointers are `e2fsprogs:path:line symbol@tag`.
Marks: **traced** (followed in the code), **documented** (stated in a comment, release note or commit message I read), **unobserved**
(the code does not settle it; reason given). No program was run. Tools reused by reference: `traces/mke2fs.md`, `tune2fs.md`,
`e2fsck.md`, `fuse2fs.md`, `debugfs.md` cover v1.47.4; this file covers the older tags only.

Era index (route era -> section): mke2fs v1.41.0 (S1, S3, S8, S9), v1.41.6 (S5), v1.41.14 (S6, S12), v1.42.4 (S11), v1.42.7 (S10),
v1.42.8 (S4, S7), v1.42.9 (S2, S4), v1.42.11 (S7), v1.42.13 (S8, S9, S12), v1.43.1 (S3), v1.43.3 (S13), v1.43.9 (S14),
v1.44.2 (S4), v1.45.4 (S10), v1.45.7 (S2), v1.47.0 (S2), v1.47.1 (S12), v1.47.3 (S15); tune2fs v1.41.0 (S9), v1.42.4 (S11),
v1.42.8 (S4), v1.42.13 (S16), v1.46.3 (S11), v1.47.0 (S17), v1.47.3 (S15); e2fsck v1.41.0 (S9), v1.41.6 (S5), v1.41.12 (S18),
v1.42.13 (S9), v1.47.0 (S17); resize2fs v1.41.7 (S19); fuse2fs v1.43.9 (S14), v1.45.4 (S10), v1.45.7 (S20).

## S1. Shared: the profile an older mke2fs reads (the defaults every option below inherits)

**Path (traced, mke2fs.c@v1.41.0):** `main` -> `PRS` -> `parse_fs_type` (lines 921-1013) -> `get_*_from_profile` (1015-1052) -> feature edit (1470-1493)
-> `ext2fs_initialize` (lib/ext2fs/initialize.c) -> `ext2fs_allocate_tables` -> `write_inode_tables` -> `create_root_dir` -> `create_lost_and_found` ->
`ext2fs_create_resize_inode` -> journal -> `ext2fs_flush`/`ext2fs_close` (main, 1805-2064).

| Item | Rule (traced) | Pointer |
|---|---|---|
| Type list | `[ext_type, size_type, usage...]`; `ext_type` from `-t`, else program name `mkfs.<x>`, else `[defaults] fs_type`, else `ext2`; `size_type` = `floppy` if blocks*bs < 3 MiB, `small` if < 512 MiB, else `default` | mke2fs.c:921-1013@v1.41.0 `parse_fs_type` (meg at :969-975) |
| Int / string lookup | ints: `[defaults]` then each type in list order, the last type that sets it wins (so `small` overrides `ext4`); strings (`base_features`): last type that sets it | :1015-1041@v1.41.0 |
| Features | `base_features`, then `features` of every type in list order (all applied), then `default_features`, then `-O` | :1472-1493@v1.41.0; :1874-1902@v1.42.13 |
| Revision 0 | feature edit skipped when `s_rev_level == 0`; `-r 0` with any feature set after `-O` exits ("Filesystem features not supported with revision 0"); journal on rev 0 exits | :1473, :1506-1534@v1.41.0; :1874, :1995-2019@v1.42.13 |
| Blocksize | from the type (`small`/`floppy` = 1024, else `[defaults] 4096`); `-b` overrides; `-b >4096` only prints a warning; max `EXT2_MAX_BLOCK_SIZE` 65536 | :1151-1168, :1570-1585@v1.41.0 |
| Inode size | `-I`, else profile `inode_size`; refused unless power of two, 128..blocksize | :1635-1663@v1.41.0 |
| Inode count | `inodes = blocks*bs / inode_ratio` (`-N` overrides); `ext2fs_initialize` rounds per group | :1683-1685@v1.41.0 |

**Profile tables (traced).** `[defaults]`, `ext4` features, and the `small`/`floppy` rows that decide inode size and block size on small images:

| Tag | `base_features` | `ext4` features | `small` (<512 MiB) | other defaults | Pointer |
|---|---|---|---|---|---|
| v1.41.0 | sparse_super,filetype,resize_inode,dir_index,ext_attr | has_journal,extents,huge_file,flex_bg,uninit_bg,dir_nlink,extra_isize | bs 1024, inode_size 128, ratio 4096 | bs 4096, inode_size 256, ratio 16384; no `enable_periodic_fsck`, no `default_mntopts` | misc/mke2fs.conf@v1.41.0 |
| v1.42.13 | + large_file | has_journal,extent,huge_file,flex_bg,uninit_bg,dir_nlink,extra_isize (`auto_64-bit_support = 1`, `inode_size = 256`) | same; `floppy` 1024/128/8192 | `default_mntopts = acl,user_xattr`, `enable_periodic_fsck = 0` | misc/mke2fs.conf.in@v1.42.13 |
| v1.43.3 | same | has_journal,extent,huge_file,flex_bg,64bit,dir_nlink,extra_isize (no uninit_bg, no metadata_csum) | same | same | misc/mke2fs.conf.in@v1.43.3 |
| v1.45.7 | same | has_journal,extent,huge_file,flex_bg,metadata_csum,64bit,dir_nlink,extra_isize | same | same | misc/mke2fs.conf.in@v1.45.7 |
| v1.47.3 | same | has_journal,extent,huge_file,flex_bg,metadata_csum,metadata_csum_seed,64bit,dir_nlink,extra_isize,orphan_file | bs 1024, ratio 4096 (inode_size 128 gone) | same | misc/mke2fs.conf.in@v1.47.3 |

Changes between tags (traced by `git tag --contains`): `uninit_bg` dropped from `ext4` at v1.43 and re-added by d33e690f in **v1.43.4**;
`metadata_csum` replaces it by default from d0b9e0a6 in **v1.44.0**; `small`/`floppy` `inode_size = 128` removed by a23b50cd in **v1.46.4**.
`mke2fs.conf` is read from `MKE2FS_CONFIG`, else the system file, else the compiled-in default (`profile_set_default`, mke2fs.c:1114-1121@v1.41.0).
**Which file the old binary reads is a property of the build environment: unobserved.**

**Trap.** `mkfs.ext4` on an image under 512 MiB at v1.41.0 to v1.46.3 gets 128-byte inodes and 1 KiB blocks from `small`, even though `ext4` says
`inode_size = 256`. A route that needs 256-byte inodes must pass `-I 256` (the routes TIME-650, SB-075, EXT4-VAL-INODE-014 do).

**Defaults written by `ext2fs_initialize` (traced, initialize.c@v1.41.0 :84-209, @v1.47.0 :169-260).**

| Field | v1.41.0 | v1.47.0 | Note |
|---|---|---|---|
| `s_max_mnt_count` | `EXT2_DFL_MAX_MNT_COUNT` (20) then mke2fs adds `uuid-byte-sum % 20` | 0 | v1.42 moves it behind `enable_periodic_fsck` (mke2fs.c:2682@v1.42.13) |
| `s_checkinterval` | 180 days (86400*180) | 0 | `EXT2_DFL_CHECKINTERVAL` override in initialize.c:59@v1.41.0 |
| `s_min/want_extra_isize` | `sizeof(ext2_inode_large)-128` = 28 when inode_size >= 160 | same 32 from v1.43 (i_projid added) | ext2_fs.h:412-419@v1.41.0 |
| `s_default_mount_opts` | 0 (no code sets it) | profile `default_mntopts` | initialize.c@v1.41.0 has no assignment; v1.42 mke2fs.c:1656 |
| `s_flags` | SIGNED_HASH or UNSIGNED_HASH from `(char)255 == -1` of the build machine | same | initialize.c:~270@v1.41.0 |
| `s_def_hash_version` | mke2fs sets TEA unconditionally (mke2fs.c:1867@v1.41.0) | half_md4 | changed by d1070d91b4de, first in v1.41.1 |
| `s_creator_os` | Linux | | |

## S2. Group-descriptor flags: `-O uninit_bg` (BG-015, BG-650)

**Path:** `PRS` feature edit -> `ext2fs_initialize` group loop -> `ext2fs_reserve_super_and_bgd` -> `ext2fs_allocate_group_table` -> `ext2fs_flush` (writes descriptors, group_desc_csum set per group).

**Guards.** `uninit_bg` is `RO_COMPAT_GDT_CSUM`; `csum_flag` = that feature (v1.41.0 initialize.c:~386) or `ext2fs_has_group_desc_csum` (v1.43+: metadata_csum too). Without it no group gets `BG_BLOCK_UNINIT` / `INODE_UNINIT` / `itable_unused`.

**Writes (traced).** For each group `i`: `INODE_UNINIT` set; `BLOCK_UNINIT` set except the last group (the last group's bitmap needs padding); `bg_itable_unused` = `s_inodes_per_group`, minus `s_first_ino` in group 0 (v1.41.0), or minus `reserved_inos` spread over groups (v1.42.4+); then `ext2fs_reserve_super_and_bgd`:
- v1.41.0 to v1.42.9: `if (old_desc_blk) { if (s_reserved_gdt_blocks && fs->block_map == bmap) bg_flags &= ~BLOCK_UNINIT; ... }` (alloc_sb.c:63-66@v1.41.0, :68-70@v1.42.9). A group that holds a backup descriptor table (`old_desc_blk != 0`) loses `BLOCK_UNINIT` only when `s_reserved_gdt_blocks != 0`, i.e. with `resize_inode` on. So **with `resize_inode` (the profile default) backup groups carry no BLOCK_UNINIT (the BG-650 form); with `^resize_inode` they keep it (the BG-015 form, valid from v1.41.0)**. Both traced.
- v1.42.10 and later: no `BLOCK_UNINIT` mention left in alloc_sb.c (grep@v1.42.10), so every group except the last keeps `BLOCK_UNINIT` after `ext2fs_initialize`, backup groups included, with or without resize_inode. First tag with this: **v1.42.10** (commit d7c64cdc9654, `git grep` shows the clear present at v1.42.9, absent at v1.42.10).
- `ext2fs_allocate_group_table` clears `BLOCK_UNINIT` of the group that *receives* a bitmap or inode table (flex_bg, `ext2fs_bg_flags_clear(fs, gr, BLOCK_UNINIT)`: alloc_tables.c:147,178@v1.42.10; :161,194@v1.47.0; alloc_tables.c:148,179,217@v1.42.9).
- v1.47.1 and later (7150bea307a3, first in **v1.47.1**): initialize.c condition becomes `i != last && numblocks == 0` where `numblocks` is the itable_unused counter, so groups that have GDT blocks, bitmaps or inode tables allocated do **not** get `BLOCK_UNINIT`. BG-015 route 1 (v1.47.0) is the last tag with the old condition (initialize.c:525-531@v1.47.0).

**Checksum.** `ext2fs_group_desc_csum_set` after each change: crc16 seeded `~0` over `s_uuid` (16 bytes), the group number (u32 LE), the descriptor up to `bg_checksum` (offset 30), then the bytes after it for larger descriptors (csum.c:33-63@v1.42.9). Without `uninit_bg` the field is untouched (csum.c:99-105@v1.42.9).

**Parameter rules.** `-O uninit_bg` and `^resize_inode` are independent. `resize_inode` is in `base_features` of every profile from v1.41.0, so `^resize_inode` must be given to get `s_reserved_gdt_blocks == 0`. `uninit_bg` needs `sparse_super` for nothing; with `meta_bg` the old descriptor count is `s_first_meta_bg` (alloc_sb.c:55-56@v1.42.8).

## S3. Journal size and creation: `has_journal`, `-J size=`, default table (JOURNAL-2400, JOURNAL-310, JOURNAL-650)

**Path.** mke2fs: `PRS` (`-J` -> `parse_journal_opts` util.c:173; `-j`/has_journal feature sets `journal_size = -1`) -> `main` journal block (mke2fs.c:2019-2043@v1.41.0) -> `figure_journal_size` (util.c:238-265@v1.43.1, :252-279@v1.42.8) -> `ext2fs_add_journal_inode` -> `write_journal_inode` (mkjournal.c). tune2fs: `-j` / `-O has_journal` / `-J` -> `add_journal` (tune2fs.c:696@v1.42.13) -> same library calls.

**Guards (traced).** No journal when `ext2fs_default_journal_size(blocks) < 0` (blocks < 2048): prints "Filesystem too small for a journal", clears `has_journal` (mke2fs.c:2024-2027@v1.41.0). `-J size=N` (MiB): `j_blocks = N*1024/(bs/1024)`; refused (exit 1) when `< 1024` or `> 10240000` blocks, or `> free_blocks/2` (util.c:262-277@v1.42.8). `write_journal_inode` returns `EEXIST` if `i_blocks > 0` (mkjournal.c@v1.41.0). Mounted fs: tune2fs creates `.journal` file instead (mkjournal.c add_journal_inode). Revision 0 refuses a journal (S1).

**Defaults.** Default size table `ext2fs_default_journal_size(blocks)`:

| Blocks of fs | v1.41.0 to v1.43.1 (mkjournal.c:337-350@v1.43.1) | v1.43.2 and later (:340-359@v1.43.2, same at v1.47.4:359-378) |
|---|---|---|
| < 2048 | none | none |
| < 32768 | 1024 | 1024 |
| < 262144 | 4096 | 4096 |
| < 524288 | 8192 | 8192 |
| < 1048576 | 16384 | 16384 |
| < 4194304 | 32768 | 16384 |
| < 8388608 | 32768 | 32768 |
| < 16777216 | 32768 | 65536 |
| < 33554432 | 32768 | 131072 |
| >= 33554432 | 32768 | 262144 |

The table changed in **v1.43.2** (tag check: v1.43.1 has the 6-row table, v1.43.2 the 10-row table). The JOURNAL-2400 route (v1.43.1) therefore differs from the current form only from 1048576 blocks up, as its `how` says (traced).

**Writes (`write_journal_inode`, traced).**
- v1.41.0 (mkjournal.c:~268-345): block map filled with `ext2fs_block_iterate2(BLOCK_FLAG_APPEND)`; **no `EXTENTS_FL`** even on a volume with `extent`; `i_size += blocksize*size` (32-bit, `i_size_high` untouched); `i_links_count 1`, `i_mode 0100600`, times = `fs->now ? : time(0)`; `s_jnl_blocks[0..14] = i_block`, `s_jnl_blocks[16] = i_size`; `s_jnl_backup_type = EXT3_JNL_BACKUP_BLOCKS`; `s_journal_inum = 8`; sets `has_journal`; jsb v2 header, `s_first = 1`, `s_maxlen = size`, `s_nr_users = 1`, uuid = fs uuid, `s_sequence 1`. (JOURNAL-650 form: block-mapped journal on a volume with extent.)
- 961306d31ad3 makes the journal an extent tree when `incompat extents` is set; first tag containing it is **v1.41.1** (mkjournal.c:301-302@v1.41.14 `EXT4_EXTENTS_FL`; absent at v1.41.0).
- v1.42.8 (mkjournal.c:378-395): `inode_size = bs*num_blocks`; `i_size` low word, `i_size_high` high word; `large_file` set **only if `i_size_high != 0`**; `s_jnl_blocks[15] = i_size_high`, `[16] = i_size`.
- v1.42.9 (mkjournal.c:380-396): `large_file` set when `ext2fs_needs_large_file_feature(size)` = `size >= 0x80000000` (ext2fs.h:636@v1.42.9). So a journal of exactly 2 GiB to below 4 GiB leaves `large_file` clear **up to v1.42.8** (JOURNAL-310; first tag with the fix: v1.42.9, from `git show`).
- JOURNAL-310 arithmetic (traced): 2 GiB journal = 524288 blocks at 4 KiB, 2097152 at 1 KiB; `-J size=2048` passes the `1024..10240000` window; image needs `j_blocks <= free/2`, so >= ~4 GiB of blocks.

**`large_file` source.** `-O ^large_file` must be passed explicitly where `base_features` lists `large_file`: the v1.41.0 profile does not list it; the v1.42.13 profile does (S1 table); the tag between them that added it is unobserved (not searched). The route's tag is v1.42.8: **whether the v1.42.8 profile lists `large_file` is unobserved**.

**tune2fs route (JOURNAL-310 route 1, JOURNAL-650 route 1).** `add_journal` (tune2fs.c:696-770@v1.42.13): refuses if `has_journal` already set ("The filesystem already has a journal"); `ext2fs_add_journal_inode2`; then `has_journal` and `s_journal_inum` set, group descriptors rewritten (`fs->flags &= ~SUPER_ONLY`). Same `write_journal_inode`; the only difference is it runs on an already-written fs (existing bitmaps read, `ext2fs_new_block` goal). Tune2fs `-j` at v1.41.0 is equivalent to `journal_size = -1` default (tune2fs.c:509@v1.41.0 add_journal per catalog pointer; not re-read here: unobserved).

**Parameter rules.** `-J size=` implies a journal (`journal_size != 0` sets `has_journal` unless rev 0). `-J device=` makes an external journal (not used by the routes). `mkfs.ext3` program name sets `journal_size = -1` (mke2fs.c:1144-1145@v1.41.0).

## S4. `-O meta_bg` with `resize_inode` (BG-315 routes 0 and 1)

**Route 0 (v1.42.8 and earlier): `mke2fs -O meta_bg -E resize=<blocks>`.**
- `PRS` refuses meta_bg + resize_inode when both are known **before** the extended options are parsed: mke2fs.c:1800-1807@v1.42.8 (v1.41.0: :1544-1551). `-E resize=N` is parsed later (parse_extended_opts called at :1957,:1962@v1.42.8), so the test never sees it. The `resize` token sets `EXT2_FEATURE_COMPAT_RESIZE_INODE` and `s_reserved_gdt_blocks = rsv_gdb` in `fs_param` (:779@v1.42.8; v1.41.0 :787-790, code read: needs `rsv_gdb > 0`, `resize > s_blocks_count`, rev >= 1).
- `rsv_gdb = ceil(ceil(resize/bpg)/gdpb) - desc_blocks`, capped at `EXT2_ADDR_PER_BLOCK` (bs/4). `rsv_gdb <= 0` leaves resize_inode off (route gives no collision).
- cecfb4c04227 moves the pair test after the parse (`git tag --contains`: first tag **v1.42.9**).
- Then `ext2fs_initialize` computes `rsv_gdt` when resize_inode is on (initialize.c:362@v1.42.8; the `set_field` that lets the param value win is the v1.41.0 form at initialize.c, same helper, not re-read at v1.42.8), `ext2fs_reserve_super_and_bgd` uses `old_desc_blocks = s_first_meta_bg` under meta_bg (alloc_sb.c:55-56@v1.42.8), and mke2fs still calls `ext2fs_create_resize_inode` (:2575@v1.42.8). Whether the resize inode creation succeeds with meta_bg on is **unobserved** (res_gdt.c has no meta_bg test: grep@v1.42.8).
- `s_first_meta_bg`: 0 unless env `MKE2FS_FIRST_META_BG` (mke2fs.c:1811-1813@v1.42.8).

**Route 1 (v1.43 to v1.44.2): `-O resize_inode` alone on a huge volume.**
- `ext2fs_initialize` (initialize.c:376-401@v1.44.2): `rsv_gdt = calc_reserved_gdt_blocks` when resize_inode is on; then `if (s_reserved_gdt_blocks + desc_blocks > s_blocks_per_group*3/4) ext2fs_set_feature_meta_bg(...)` with **no clear of resize_inode and no zeroing of the reserved count** until v1.44.3 (initialize.c:385-390@v1.44.3 adds `ext2fs_clear_feature_resize_inode` and `set_field(s_reserved_gdt_blocks, 0)`). So the pair exists on disk from tags with the auto-enable (v1.43) to **v1.44.2**.
- Trigger arithmetic (traced): `rsv = min(ceil(ceil(max/bpg)/gdpb) - desc, bs/4)` with `max = min(2^32-1, 1024*blocks)`. With 4 KiB blocks, `3/4*bpg = 24576` but `desc + rsv` is at most `desc + 1024`, so `desc` alone must exceed 23552 blocks: not reachable on a sparse file. With 1 KiB blocks and default `bpg = 8192`: threshold 6144, `rsv` capped at 256, so `desc_blocks > 5888`, i.e. more than `5888*32 = 188416` groups, more than 1.54e9 blocks (about 1.4 TiB at 1 KiB). A smaller `-g` lowers the threshold but `overhead > s_blocks_per_group` returns `EXT2_ET_TOO_MANY_INODES` first (initialize.c:405-412@v1.44.2), so the minimum viable `-g` must satisfy `3 + inode_blocks + rsv + 1 <= bpg` (meta_bg adds 1, not desc_blocks). The exact smallest size is **unobserved** (not solved here).

**v1.47.0 (current mke2fs, for contrast).** Same test, but it also clears resize_inode and sets `s_reserved_gdt_blocks = 0` (initialize.c@v1.47.0).

## S5. 64 KiB blocks: `-b 65536`, lost+found, `e2fsck -D` (DIR-020, DIR-941)

**mke2fs path (traced, v1.41.0 mke2fs.c).** `-b 65536` passes the `b < MIN || b > MAX` test (MAX 65536) and only warns "blocksize 65536 not usable on most systems" (:1160-1163). `s_log_block_size = int_log2(65536>>10) = 6`. `s_blocks_per_group` default `bs*8` is clamped to `EXT2_MAX_BLOCKS_PER_GROUP` (initialize.c@v1.41.0). Features unchanged by block size; `-O ^metadata_csum` is only needed for v1.43+ profiles that list it (S1: not in v1.41.x profile).

**lost+found sizing (traced, mke2fs.c:431-467@v1.41.0).** `ext2fs_mkdir` makes one block; then `for (i=1; i<12; i++) { lpf_size += bs; if (lpf_size >= 16384 && lpf_size >= 2*bs) break; ext2fs_expand_dir }`. At bs=65536: i=1: lpf_size 65536 < 131072, no break, one `ext2fs_expand_dir`; i=2: 131072 >= 2*bs, break. **lost+found = 2 blocks (mkdir block + 1 expansion), 131072 bytes.** At 4096 it ends at 4 blocks (16 KiB), at 1024 at 12 blocks (loop bound 12).

**Block content (traced).** `ext2fs_new_dir_block` (newdir.c:34-65@v1.41.6) stores `dir->rec_len = fs->blocksize` into the 16-bit field: **65536 becomes 0**. `ext2fs_expand_dir` writes empty blocks the same way. The reader code at v1.41.6 maps 0 to 65536 only inside the library (`rec_len = (dirent->rec_len || bs < 65536) ? rec_len : 65536`, dir_iterate.c:40-41,165-166@v1.41.6); `ext2fs_set_rec_len` (8a480350952f, first in **v1.41.7**) writes `EXT4_MAX_REC_LEN` 65535 in its place (newdir.c:45@v1.41.7, rehash.c:106,536@v1.41.7). Last writer tag for rec_len 0: **v1.41.6**.

**`e2fsck -D` (DIR-941, traced).** `e2fsck_rehash_dir` -> `fill_dir_block` (rehash.c:92-129@v1.41.6) -> `copy_dir_entries` (:407-472) -> `set_root_node` (:494-500: `.` rec_len 12, `..` rec_len `bs-12` = 65524 for 64 KiB, fits) / `set_int_node` (:525: `dir->rec_len = fs->blocksize`, **0 for 64 KiB**). So the dx_root is correct and only **interior index nodes** carry rec_len 0 (a two-level index is needed: more than one index block). Fixed by v1.41.7 (`ext2fs_set_rec_len` at rehash.c:536@v1.41.7).

**Guards.** `-D` needs a directory that was hashed (rehash is triggered for directories e2fsck is told to compress). Requires `dir_index` for the htree output. The directory must have enough entries for a second index level: at 64 KiB a leaf holds ~ 64K/ (8+namelen rounded) entries and an index node ~ 8191 entries (`(bs-32)/8`); the entry count for two levels is therefore very large: **unobserved** (no worked number; depends on name length and e2fsck's `htree_slack_percentage` 255 -> default 20% slack, e2fsck.c:36@v1.47.0).

## S6. Extents on libext2fs-made inodes (EXTENTS-651)

**Traced (v1.41.14 and v1.42 greps).** `mkjournal.c@v1.41.14:301` sets `EXT4_EXTENTS_FL` on the journal (only from v1.41.1). `lib/ext2fs/mkdir.c` has **no** extent code at v1.41.14; at v1.42 it has (`mkdir.c:88-110@v1.42`: `EXTENTS_FL` and `ext2fs_extent_set_bmap`). So **root dir, lost+found and any `ext2fs_mkdir` directory are block-mapped on an extent volume up to v1.41.14**. `debugfs write` file creation: the catalog's pointer to eaf8fedcfec1 (extents in `do_write`, first in v1.41.1) was not re-read: `debugfs/debugfs.c@v1.41.0` `do_write` building a block-mapped inode is **documented** (catalog), unobserved here.

**Guards.** `-O extent` sets `incompat extents`. `ext2fs_initialize` has no extent-specific logic at v1.41.0.

## S7. flex_bg last flex group (BG-010)

**Traced (alloc_tables.c@v1.42.11, 12).** `ext2fs_allocate_group_table(fs, group, bmap)`: `flexbg_size = 1 << s_log_groups_per_flex`; `last_grp = group | (flexbg_size-1)` clamped to `group_desc_count-1`; `rem_grps = last_grp - group + 1`. For the **first group of a flex group** the inode bitmap starts at `block_bitmap_loc(group) + flexbg_size` and the inode table at `inode_bitmap_loc(group) + flexbg_size` (alloc_tables.c@v1.42.11, the two `prev_block = ... + flexbg_size` lines). So if the last flex group holds `rem_grps < flexbg_size` groups, the three tables are separated by `flexbg_size - rem_grps` free blocks: not contiguous. v1.42.12 adds `table_offset`: for the last flex group `table_offset = (last_grp & (flexbg_size-1)) + 1` (or `flexbg_size` when the masked value is 0) and uses it in place of `flexbg_size` (alloc_tables.c:127-139@v1.42.12). **Last tag with the old placement: v1.42.11.**
**Defaults.** `-G`/`flex_bg_size` default 16 (`get_uint_from_profile(fs_types,"flex_bg_size",16)`, mke2fs.c:2232@v1.42.11); `s_log_groups_per_flex = int_log2(size)`. `flex_bg` comes from the `ext4` type features (S1); `-O flex_bg` is explicit in the route. `-G` below 2: v1.41.0 refuses (:1206), v1.42.11 allows 1 (:1581).
**Condition for the form.** The volume needs a last flex group shorter than the flex size: i.e. `group_desc_count % flexbg_size != 0`; with 16 groups per flex and bs 1024 (bpg 8192) that means any group count not a multiple of 16.

## S8. `-I 256` inode extras: i_extra_isize, crtime, superblock hints (TIME-650, SB-075, EXT4-VAL-INODE-014)

**Traced writes.** `ext2fs_write_new_inode` (inode.c:748-774@v1.41.0): if `EXT2_INODE_SIZE > 128` zero a full inode buffer, copy the 128-byte `ext2_inode`, set `i_extra_isize = sizeof(ext2_inode_large) - 128` (28: ext2_fs.h:412-419@v1.41.0 fields i_extra_isize, i_pad1, i_ctime_extra, i_mtime_extra, i_atime_extra, i_crtime, i_crtime_extra, i_version_hi = 28 bytes). **v1.41.0 leaves `i_crtime` 0** (TIME-650). v1.42.13 (inode.c:763-799): sets `i_ctime/mtime/atime` when 0 and `i_crtime = now` when 0 (3bcc6276a0c2, first in **v1.41.1**). `i_extra_isize` stays 28 until `struct ext2_inode_large` gains `i_projid` in v1.43 (ext2_fs.h:477@v1.43; v1.42.13 ends at i_version_hi, :459).
- Callers that reach it: `create_root_dir` (mke2fs.c:396-429@v1.41.0, `ext2fs_mkdir` + write_new_inode when `geteuid()`), `ext2fs_mkdir` (mkdir.c:97@v1.41.0), `create_lost_and_found`, e2fsck `check_root` (pass3.c:225-236@v1.41.0) and `e2fsck_get_lost_and_found` (pass3.c:470-481@v1.41.0; :482-493@v1.42.13), `debugfs_write_new_inode` (debugfs/util.c:398@v1.41.0). Journal inode: `write_journal_inode` uses `ext2fs_write_new_inode`@v1.42.8 (mkjournal.c:389); at v1.41.0 it ends in `ext2fs_write_inode` (128 bytes only, mkjournal.c@v1.41.0 read), so the journal inode's extra area is **not** initialised at v1.41.0 (traced; the route's "journal ... inodes" claim is not supported for v1.41.0). The resize inode (res_gdt.c) was not read: **unobserved**.
- Superblock: `s_min_extra_isize = s_want_extra_isize = 28` when `s_inode_size >= sizeof(ext2_inode_large)` (initialize.c:~177-182@v1.41.0; same at v1.42.13 :188). Written as 28 from v1.41.0 to v1.42.13 (and 32 from v1.43).
- **Guards**: with `-I 128` or profile 128 nothing is written (`size == sizeof(struct ext2_inode)` returns early, inode.c:756-758@v1.41.0). `inode_size` on a rev 0 fs is ignored (mke2fs.c:1652).

## S9. e2fsck pass 3 as writer of a new root or lost+found (TIME-650 route 1, EXT4-VAL-INODE-014 route 2)

**Traced.** `e2fsck_pass3` -> `check_root` (creates root only when inode 2 is unused or invalid) and `e2fsck_get_lost_and_found(ctx, 1)` (pass3.c:95,124@v1.41.0) -> `ext2fs_new_dir_block`, `memset(&inode,0,..)`, set mode/links, `ext2fs_write_new_inode` (pass3.c:204-236, 452-481@v1.41.0; :231-242, :482-493@v1.42.13). The inode therefore has `i_extra_isize 28` and (v1.41.0) `i_crtime` 0 on 256-byte inodes. It only fires on a volume where the root or `lost+found` is missing: **the route needs a volume with that damage already present: unobserved how the builder produces it** (a field edit; outside this writer).

## S10. `mke2fs -d` owner and root ownership (EXT4-VAL-INODE-023, OWNER-013)

- **OWNER-013** (traced, mke2fs.c:396-429@v1.41.0 `create_root_dir`): `ext2fs_mkdir` makes root with uid/gid 0; then **if `geteuid()` != 0** it re-reads the inode, sets `i_uid = getuid()` (+ `uid_high`), and sets `i_gid = getgid()` **only when uid != 0**, then `ext2fs_write_new_inode`. A non-root run therefore changes root's owner; the group stays 0 when `getuid() == 0` (setuid-root run). Removed by dc9cc7006a61 (`git show v1.42.8~7` per catalog; the tag with the change is **v1.42.8**; last older tag v1.42.7). On Windows/WSL hosts the euid is what the host reports: **unobserved**.
- **EXT4-VAL-INODE-023 mke2fs -d** (traced): `populate_fs` -> `set_inode_extra` (misc/create_inode.c:111-134@v1.45.4): `inode.i_uid = st->st_uid; inode.i_gid = st->st_gid;` (assignment to 16-bit fields), **no `ext2fs_set_i_uid_high`**: uid 70000 is stored as 4464 (70000 & 0xFFFF) with `l_i_uid_high` 0. v1.45.5 adds `ext2fs_set_i_uid_high(inode, st_uid >> 16)` and the gid pair (create_inode.c:123-126@v1.45.5; first tag **v1.45.5**). The tree's file must be owned by that uid on the host: `-d` reads `lstat` (host-dependent; on a host that cannot chown the source tree the route cannot be run as written: unobserved).
- **EXT4-VAL-INODE-023 fuse2fs v1.45.4** (traced, fuse2fs.c:1016-1017,1140-1141,1513-1514,2916-2917@v1.45.4 `inode.i_uid = ctxt->uid`; chown at :1978,:1989): 16-bit assignment only; fixed by dae1ecc2442f, first in **v1.45.5** (`git tag --contains`: v1.45.5-v1.45.7). The mount's calling uid is the stored uid; needs FUSE.
- The routes say "mke2fs v1.45.4 or earlier": the 32-bit uid handling was **absent from the start of `-d`** (v1.43) until v1.45.5 for mke2fs and fuse2fs.

## S11. Quota: `mke2fs -O quota`, `tune2fs -O quota`, `tune2fs -Q` (QUOTA-010, QUOTA-015, QUOTA-660)

**mke2fs v1.42.4 (traced).** `quotatype` default -1 (both usr and grp; mke2fs.c:96,796-808 option `quotatype=usr|grp` only; no project). After the journal, MMP and bigalloc fix-up, `create_quota_inodes(fs)` runs if `RO_COMPAT_QUOTA` (mke2fs.c:2574-2579,2207-2214@v1.42.4): `quota_init_context(-1)`, `quota_compute_usage`, `quota_write_inode(qctx, quotatype)`. Order: lost+found, resize inode, journal, then quota inodes.
**Usage rule (traced).** `quota_compute_usage` v1.42.4 (lib/quota/mkquota.c:361-399) charges **every inode with `i_links_count != 0`**, including inodes below `s_first_ino` (resize inode 7, journal 8, root 2), to its `i_uid`/`i_gid`. From v1.42.5 (502775153098) only root and inodes `>= s_first_ino`. v1.46.3 (lib/support/mkquota.c:504-511): links != 0 and (root or `>= first_ino`); v1.47.4 (:508-517) additionally skips the project quota inode and `s_orphan_file_inum`.
**Writes.** `quota_write_inode` -> `quota_file_create` (quotaio.c:295-355@v1.42.4): inode `EXT4_USR_QUOTA_INO` (3) for user, `EXT4_GRP_QUOTA_INO` (4) for group, `quota_inode_init_new`, then `ext2fs_file_open(WRITE|CREATE)`, format `QFMT_VFS_V1` through `quotafile_ops_2` (v2 tree format); `quota_set_sb_inum` writes `s_usr_quota_inum`/`s_grp_quota_inum`; `fs->flags &= ~SUPER_ONLY` (mkquota.c:119-172@v1.42.4). Superblock fields at 576 and 580 (s_usr_quota_inum, s_grp_quota_inum; offsets from the catalog: **documented**, struct not re-read at v1.42.4).

**tune2fs v1.42.4 `-O quota` (QUOTA-010, QUOTA-660 route 1; traced).** `update_feature_set`: `FEATURE_ON(RO_COMPAT_QUOTA)` clears the bit again and sets `Q_flag`, `usrquota = grpquota = QOPT_ENABLE` (tune2fs.c:569-580@v1.42.4). After features: `if (Q_flag) { if mounted -> refuse "may only be changed when unmounted"; handle_quota_options(fs) }` (:2118-2126). `handle_quota_options` (:700-750): `quota_compute_usage`, then per type, **only if the sb inum is 0**: `quota_file_exists(fs, type, ...)` does `ext2fs_lookup(root, "aquota.user"/"aquota.group")` (mkquota.c:52-69@v1.42.4); if found `quota_update_inode(qctx, ino, type)` (opens the existing file, merges limits, rewrites usage) and `quota_set_sb_inum(fs, ino, type)` stores that **visible** inode number; if not found `quota_write_inode` makes hidden inode 3/4. Finally sets `RO_COMPAT_QUOTA`. **QUOTA-010 form**: visible `aquota.*` placed in the root dir beforehand (quotacheck/foreign tool, outside the writer set) -> `s_usr_quota_inum` = that file's inode. From v1.42.5 tune2fs always creates hidden files (502775153098; first tag **v1.42.5**).

**tune2fs v1.46.3 `-Q usrquota,grpquota` (QUOTA-015, traced).** `parse_quota_opts` (tune2fs.c:1740-1760@v1.46.3) accepts `[^]usr[quota]`, `grp`, `prj`; `handle_quota_options` (:1638-1735): `quota_compute_usage` first (:1674), then per type `quota_write_inode(qctx, 1<<qtype)` when the sb inum is 0 (:1677-1696); sets the quota feature; sets `project` only for `prj`. The project inode on the base volume (`mke2fs -O quota -E quotatype=prj -I 256`) has links 1 and `ino >= s_first_ino`, so the v1.46.3 filter (`links && (root || ino >= first_ino)`, lib/support/mkquota.c:504-511@v1.46.3) **charges it to its owner uid/gid** (0/0); v1.47.4 skips it (:511-513). dfe01a11a499 is first in **v1.46.4**. This holds only if the mke2fs that made the base put the project inode at a number `>= s_first_ino` (inode 12 on a fresh volume per the route; traced in v1.47.4's mke2fs by the other trace, not re-read here). The route's older-tool note "code not in the sources" is **false for v1.46.3**: it is readable with `git show v1.46.3:misc/tune2fs.c`; so the era is **traced**, not unobserved.

## S12. Feature defaults of the era: `-r 0`, `enable_periodic_fsck`, kbytes_written (SB-035, EXT4-VAL-SUPER-010, SB-078)

- **SB-035** (traced): at v1.41.x every mke2fs volume has `s_max_mnt_count = 20 + (sum of uuid bytes) % 20` and `s_checkinterval = 15552000` (180 days) (mke2fs.c:1875-1877@v1.41.0; initialize.c:59,154,188@v1.41.0). v1.42 introduces `enable_periodic_fsck` (default 0): when true, mke2fs sets `s_checkinterval = EXT2_DFL_CHECKINTERVAL`, `s_max_mnt_count = EXT2_DFL_MAX_MNT_COUNT` plus uuid jitter (mke2fs.c:2682-2690@v1.42.13); profile lookup through `get_bool_from_profile(fs_types, ...)`. Route 2 (v1.41.14 "default before v1.42"): the form is the plain default; **no option needed**; periodic fsck is on for every volume of that tag.
- **EXT4-VAL-SUPER-010** (traced): `s_default_mount_opts` has **no assignment at v1.41.14** (grep of mke2fs.c, mke2fs.conf and initialize.c finds none), so 0. v1.42 reads `default_mntopts` (default `acl,user_xattr`) inside the `rev != 0` branch (mke2fs.c:1880-1885@v1.42.13). `-r 0` skips that branch (so 0 again), and also skips `base_features` and the `ext4` type features: **`mkfs.ext4 -r 0` silently makes a feature-less volume** unless `-O` adds features, which then exit "Filesystem features not supported with revision 0" (v1.42.13 :1995-2001). Revision comes from `-r`; `-r` is replaced by `-E revision=` in v1.47.2 (commit 3fffe9dd; v1.47.1 mke2fs.c:1920 still has `-r`). Also `fs_param.s_rev_level = 0` when the *running kernel* is older than 2.2 (mke2fs.c:1130-1138@v1.41.0): not a lever on a modern host.
- **SB-078** (traced): s_kbytes_written is set to **1** by mke2fs when the feature words contain `extents|flex_bg|huge_file|gdt_csum|dir_nlink|extra_isize`-class bits (condition ending at mke2fs.c:2633-2637@v1.42.13: `RO_COMPAT_HUGE_FILE|GDT_CSUM|DIR_NLINK|EXTRA_ISIZE` plus an incompat test above it, not re-read in full: **unobserved** for the exact incompat mask). A rev-0 volume (`-r 0`) has none of these and keeps 0; closefs only adds to the counter when it is already non-zero (closefs.c:472-483@v1.42.13). So route 3 ("-O extents ... defaults") gives 1, route 0/1 (`-r 0`) gives 0 (v1.41.0 has no such code: grep of `s_kbytes_written` @v1.41.0 empty).

## S13. mke2fs -d xattr and ACL copy (ACL-013, XATTR-670)

**Path (traced, create_inode.c@v1.43.3).** `populate_fs` -> per file `set_inode_xattr` (:127-215): `llistxattr`/`lgetxattr` of the **host** file, `ext2fs_xattrs_open`, and `ext2fs_xattr_set(handle, name, value, len)` for each name. Guards: `size == 0` returns 0 silently; `EXT2_ET_MISSING_EA_FEATURE` (volume lacks `ext_attr`) returns 0 silently; without `HAVE_LLISTXATTR` the function is a stub returning 0 (:218-223), so **a build for a host without xattr syscalls copies no ACLs or xattrs**.
**ACL (traced).** At v1.43.3 `ext2fs_xattr_set` has no ACL translation (grep of ext_attr.c@v1.43.3: only the name table lines :247-248). The host's `system.posix_acl_access` value (POSIX userspace form, version 2, 8-byte entries) is stored unchanged. v1.43.4 adds `convert_posix_acl_to_disk_buffer` and the `XATTR_HANDLE_FLAG_RAW` bypass (ext_attr.c:473,1052,1147-1150@v1.43.4; commit 0ee1eaf70c25): from v1.43.4 the on-disk form is version 1 (4-byte header, 8/4-byte entries). Last tag with the userspace form via `-d`: **v1.43.3**.
**XATTR order (XATTR-670, traced).** `ext2fs_xattrs_write` sorts the whole array with `qsort(..., attr_compare)` before writing (ext_attr.c:697@v1.43.9); `attr_compare` puts `system.data` first and empty slots last, then orders by name index, suffix length, suffix (:262-294@v1.43.9). The inode body gets the sorted prefix that fits (`write_xattrs_to_buffer(handle,&x,start,storage_size,0,0)` :716), the block gets the rest (:734-735); inode body entries e_hash 0, block entries hashed. The in-memory insertion order is therefore irrelevant. From v1.44.0 (50d0998cfee2 `xattr_array_update`) inode-body entries are kept first in insertion order. The `extra_isize` fix-up: if `i_extra_isize == 0` and inode > 128, set to `s_want_extra_isize` or 4 (:677-686). Needs a 256-byte-inode volume (128-byte inodes have no body space: `goto write_ea_block`, :700-704).

## S14. Symlinks: `ext2fs_symlink` via `mke2fs -d`, debugfs, fuse2fs (SYMLINK-317, SYMLINK-318)

**Traced (lib/ext2fs/symlink.c:31-165@v1.43.9).**
1. `target_len = strnlen(target, bs+1)`; refuse (`EXT2_ET_INVALID_ARGUMENT`) only if `> bs` (so **a target of exactly `bs` bytes passes**; c88970f22584 changes it to refuse the full block, first in v1.44.0 per the catalog: not re-read).
2. `fastlink = target_len < 60`. Not fast -> a block is allocated first (`ext2fs_new_block2`).
3. `inlinelink = !fastlink && inline_data feature && target_len < bs`.
4. Fast: copied into `i_block`. Inline: `EXT4_INLINE_DATA_FL`, `ext2fs_write_new_inode`, then `ext2fs_inline_data_set(fs, ino, &inode, buf, target_len)`. Slow: `ext2fs_iblk_set(...,1)`, `EXTENTS_FL` if `extents` feature (the extent map is set by `ext2fs_bmap2` after the inode is written), block written with `io_channel_write_blk64`.
5. Link by name in the parent with `EXT2_FT_SYMLINK`.
**SYMLINK-318.** `ext2fs_inline_data_set` @v1.43.9 (inline_data.c:543-585): `if (size <= EXT4_MIN_INLINE_DATA_SIZE (60)) { memcpy(i_block); return ext2fs_write_inode }` - **returns without creating the `system.data` xattr**; the 60-byte symlink therefore has the inline flag, 60 bytes in `i_block`, and no `system.data` EA. v1.44.0 (198a2d0a77d1) restructures the function (inline_data.c:552-575@v1.44.0) so the xattr is written for size up to 60 too. Needs `inline_data` and a 256-byte inode (inline_data needs xattr space): the ext4 profile at v1.43.x has no `inline_data` (only `ext4dev` does, mke2fs.conf.in@v1.43.3), so `-O inline_data` must be explicit.
**SYMLINK-317.** Target of length `bs` on a volume **without** inline_data, via `mke2fs -d`, `debugfs symlink` or fuse2fs (the first two reach `ext2fs_symlink` through create_inode.c `do_symlink_internal`; fuse2fs `op_symlink` fuse2fs.c:1464@v1.43 per catalog). Tags: debugfs symlink from v1.42.7, `-d` and fuse2fs from v1.43; fix in v1.44.0. A `bs`-long path component limit on the host: host symlink targets are limited by `PATH_MAX` (4096), so with bs >= 8192 the host cannot supply a target of one block through `-d`: **use debugfs or fuse2fs for bs > 4096; unobserved on the host**.

## S15. orphan_file default size (ORPHAN-2501)

**Path.** mke2fs: `PRS` (feature from profile `ext4` at v1.47.0-v1.47.3: `orphan_file` listed, S1 table; `default_orphan_file` flag :2219-2223) -> silently dropped when no journal (:2228-2230); explicit `-O orphan_file` without journal exits "cannot set orphan_file feature without a journal" (:3656-3661@v1.47.3) -> `ext2fs_default_orphan_file_blocks(fs)` unless `-E orphan_file_size` -> `ext2fs_create_orphan_file(fs, blocks)` (:3662-3666). tune2fs: `-O orphan_file` requires `has_journal` (tune2fs.c:1259-1263@v1.47.3), sets `orphan_file_blocks = ext2fs_default_orphan_file_blocks(fs)` (:1269), creates after the journal step (:3525-3535).
**Size rule (traced).**

| Tag | Code | Result (blocks) |
|---|---|---|
| v1.47.0-v1.47.3 (orphan.c:222-232@v1.47.3) | `blks = 512; if (n < 131072) 32; else if (n < 2097152) n/4096;` then round up to cluster | n < 131072: 32; 131072 <= n < 2097152: n/4096 (32..511); n >= 2097152: 512 |
| v1.47.4 (orphan.c:224-234) | `blks = EXT4_DEFAULT_ORPHAN_FILE_SIZE / bs; if (n < 131072) 32; else if (n < EXT4_DEFAULT_ORPHAN_FILE_SIZE) n/bs;` | middle tier divides by the **block size** instead of 4096 |

Worked (traced arithmetic): 64 MiB at 4 KiB = 16384 blocks -> 32 (both tags). 1 GiB at 4 KiB = 262144 blocks -> v1.47.3 262144/4096 = 64; v1.47.4 262144/4096 = 64 (same). **262144 blocks at 1 KiB (256 MiB)**: v1.47.3 64, v1.47.4 262144/1024 = 256 (the route's "64 vs 256"). 12 GiB at 4 KiB = 3145728 blocks (>= 2097152) -> v1.47.3 512 (v1.47.4: see the trap below).
**Trap (traced from C precedence, not compiled: unobserved at run time).** `ext2fs.h:1823@v1.47.4` is `#define EXT4_DEFAULT_ORPHAN_FILE_SIZE	2 << 20` with **no parentheses**. `EXT4_DEFAULT_ORPHAN_FILE_SIZE / fs->blocksize` expands to `2 << 20 / fs->blocksize` = `2 << (20 / bs)` = `2 << 0` = **2** for any block size >= 1024, so the third tier at v1.47.4 would be 2 blocks, not 512 (the comparison `n < 2 << 20` is unaffected: 2097152). The v1.47.3 value 512 for large volumes is therefore the only 512-block form; the route's v1.47.3 "tier 3: 512" is traced, but a reader comparing with "v1.47.4 current" must not assume 512 there. Whether `ext2fs_create_orphan_file` accepts 2 blocks is not traced (orphan.c creation function not read).
`-E orphan_file_size` is accepted by both tools (mke2fs.c:1140-1148@v1.47.3, tune2fs.c:2429-2437@v1.47.3).

## S16. `tune2fs -O ^has_journal` (CONVERT-316)

**Traced (tune2fs.c@v1.42.13).** `update_feature_set` (:424): `FEATURE_OFF(COMPAT, HAS_JOURNAL)` (:464-489): refused if mounted read-write ("may only be cleared when ... unmounted or mounted read-only"), refused when `needs_recovery` is set and `-f` < 2, then `remove_journal_inode(fs)` if `s_journal_inum` (and `remove_journal_device` if `s_journal_dev`). `remove_journal_inode` (:338-380): reads inode `s_journal_inum`; **if it is inode 8**: `ext2fs_read_bitmaps`, `ext2fs_block_iterate3(READ_ONLY, release_blocks_proc)` frees each block in the bitmap and the group's free count (+ csum), then `memset(&inode,0,sizeof(inode))` (128-byte struct), bitmaps dirty, `fs->flags &= ~SUPER_ONLY`; else clears only `IMMUTABLE_FL`; `ext2fs_write_inode`; **`s_journal_inum = 0`**; superblock dirty. **`s_jnl_blocks` and `s_jnl_backup_type` are not touched** (only `remove_journal_device` zeroes `s_jnl_blocks`, :307) up to v1.42.13; e690eae5134f (zeroing for the internal journal) is first in v1.43 (catalog; not re-read here). The `has_journal` bit is cleared by `e2p_edit_feature2` before (feature word). Journal inode bytes beyond the first 128 (extra area) are left as they were (the write is `ext2fs_write_inode`, 128 bytes).
Guards: `-O ^has_journal` is in `clear_ok_features` (tune2fs.c:160-162@v1.42.13). Needs a journal from `mke2fs -O has_journal` first.

## S17. `tune2fs -T` and `E2FSCK_TIME` (SB-664)

**Traced (v1.47.0).** `parse_time` (tune2fs.c:1927-1955): `"now"` -> `time(0)`; otherwise `strptime("%Y%m%d%H%M%S")` and `mktime` (local time zone; `tm_isdst = -1`); `last_check_time` is a `time_t` (:110). Written with `sb->s_lastcheck = last_check_time;` (:3446-3451), an assignment to a `__u32`: **a 64-bit time_t above 2^32 is truncated to its low word**; `s_lastcheck_hi` exists in the struct (ext2_fs.h:769@v1.47.0) but **no code writes it** (grep of `lastcheck_hi|set_tstamp` in tune2fs.c and e2fsck/unix.c@v1.47.0 empty). `21100101000000` = 2110-01-01 00:00:00 local time; the epoch value depends on `TZ`; the stored low word is `epoch - 2^32` (4294967296 = 2106-02-07 06:28:16 UTC). Arithmetic for `TZ=UTC` (140 years, 34 leap days since 1972 because 2100 is not leap: 51134 days): epoch 4,417,977,600, stored word 123,010,304, +/- the zone offset otherwise. Needs a 64-bit `time_t` host (a 32-bit `time_t` mktime fails or wraps: unobserved).
**e2fsck route (traced).** `e2fsck_allocate_context` (e2fsck.c:38-45@v1.47.0): `E2FSCK_TIME` read with `strtoull`, **bypasses the `E2F_FLAG_TIME_INSANE` check**; at the end of a read-write run `sb->s_lastcheck = ctx->now` (unix.c:2083, only if not TIME_INSANE), a `__u32` truncation, `s_mnt_count = 0`, error area zeroed (:2084-2085). `E2FSCK_TIME=4294967296` stores 0; with it, early checks compare `(__u32) ctx->now` against `s_mtime`/`s_wtime` (super.c:1323-1341) so **mtime > truncated now triggers PR_0_FUTURE_SB_LAST_MOUNT** and may rewrite `s_mtime`/`s_wtime` (fix time_fudge): other fields can change in the same run (unobserved for the exact set).

## S18. e2fsck before the error-record clearing fix (STATE-670)

**Traced.** `ext2_fs.h` of v1.41.12 has **no** `s_error_count` / `s_first_error_*` members (grep empty; the bytes lie in `s_reserved`), v1.41.13 has them (ext2_fs.h:603-620@v1.41.13) and `e2fsck/unix.c:1466-1467@v1.41.13` zeroes `EXT4_S_ERR_START..LEN` after setting `s_state = EXT2_VALID_FS` (:1460). v1.41.12 (unix.c:1432-1445@v1.41.12): on a read-write run that finishes with a valid fs: `sb->s_state = EXT2_VALID_FS` (**drops `EXT2_ERROR_FS`**), `s_mnt_count = 0`, `s_lastcheck = now` (unless TIME_INSANE), `ext2fs_mark_super_dirty`; **nothing touches the bytes at 404 onward**. So kernel-written error counters (s_error_count at 404, first/last error fields) survive with `ERROR_FS` clear. The older tag matters because the same e2fsck release from v1.41.13 (e.g. v1.42.13) clears them (unix.c@v1.47.0:2085). The kernel must have written the record first (EXT4-STATE-006); that is the base the route needs: **unobserved how a builder produces it without a mounted ext4 driver** (a field edit of `s_error_count`/`s_state` gives the same bytes: debugfs `set_super_value`).
**Guards.** Needs a read-write run (`E2F_OPT_READONLY` clear), `ext2fs_test_valid(fs)` true (no unfixed problem), and not an early exit for a clean fs without `-f`: with `-f` it reaches this branch; without it a clean fs is skipped before (unix.c "clean" check, not re-read).

## S19. resize2fs offline resize before the ERROR_FS marker (STATE-650)

**Traced (resize/resize2fs.c@v1.41.7).** `resize_fs` (:79-170): reads bitmaps; `ext2fs_dup_handle` -> `adjust_superblock` -> `blocks_to_move` -> `block_mover` -> `inode_scan_and_fix` -> `inode_ref_fix` -> `move_itables` -> `ext2fs_calculate_summary_stats` -> `fix_resize_inode` -> `fix_sb_journal_backup` -> `ext2fs_close(new_fs)`. **No assignment to `s_state` anywhere in resize/** (`s_state` appears only in main.c:443-444, the start-up refusal when `ERROR_FS` is set or `VALID_FS` clear). On-disk writes before the final close: `block_mover` copies data blocks to new locations; `inode_scan_and_fix` rewrites inodes; `move_itables` writes the moved tables then flushes the **old** handle after each moved group (`old_fs->group_desc[i].bg_inode_table = new_blk; ... ext2fs_flush(rfs->old_fs)`, resize2fs.c:1677-1680@v1.41.7) with `EXT2_FLAG_MASTER_SB_ONLY` set (:1616). So a kill between those steps leaves a mixed state with `s_state` still `VALID_FS`. v1.41.8 (96cdb37e27ff): `s_state |= ERROR_FS` + `ext2fs_flush` at the start (resize2fs.c:87-89@v1.41.8) and `s_state &= ~ERROR_FS` before the close (:160). Last tag without: **v1.41.7**.
Guards: size must differ from the current size; refused when the fs is mounted, or when `ERROR_FS` / not `VALID_FS` unless `-f` (main.c:441-446@v1.41.8; :443-444@v1.41.7). **The interruption point is a timing/signal property: unobserved**; the builder needs a deterministic stop (a block device that errors, or SIGKILL after the first itable move).

## S20. fuse2fs ext2fs_link de-conversion (HTREE-7001)

**Traced (lib/ext2fs/link.c@v1.45.7, whole file read).** `ext2fs_link` -> `ext2fs_dir_iterate(DIRENT_FLAG_INCLUDE_EMPTY, link_proc)`; `link_proc` runs per block, block by block from logical block 0. With `metadata_csum` (`csum_size = 12`):
- "De-convert a dx_node block": `curr_rec_len == blocksize && !dirent->inode` -> shrink to `bs - 12`, write a tail (`ext2fs_initialize_dirent_tail`).
- "De-convert a dx_root block": `curr_rec_len == bs - 12 && offset == 12 && name == ".."` -> shrink by 12, write the tail at the end of the block.
- then, if the entry is used, split it and put the new name in the new unused entry (`curr_rec_len < min+rec_len` -> return). After the first block that takes the name the loop stops (`ls->done`).
`ext2fs_link` then clears `EXT2_INDEX_FL` on the directory inode (`ext2fs_write_inode`, link.c:190-198@v1.45.7: "If this function changes to preserve the htree, remove the two hunks"). The scan stops in block 0 (the dx_root block comes first and has room: `..` has `bs-12` bytes), so **dx_node blocks are never visited** and keep their dx_tail; with a one-level index every other block is a leaf that already ends in a tail, with two levels the interior blocks stay as index nodes under a directory with no INDEX flag. Callers (catalog pointers, fuse2fs.c@v1.45.7 `op_create` :2884, `op_mknod` :970, `op_link` :1844): not re-read here (documented by catalog).
**Guards.** `-o rw` mount of the image via FUSE; `fuse2fs` refuses a volume with unknown feature bits / unsupported metadata_csum versions: not re-traced for v1.45.7 (unobserved). The 8a9a7fd36662 fix (tail space on un-conversion) is already in v1.45.7 (link.c has the tail code); the form is what the fix left, not the pre-fix form. 9a4d2dcc8dea (htree-aware link) is what later releases do instead: tags not checked.

## Base layouts

Only two base families in `bases.jsonl` use a case whose route is an older e2fsprogs writer: **EXT4-ALLOC-001** (three rows: mke2fs `-O ^resize_inode`, mke2fs default, and a field-edit row built on it) and **EXT4-VAL-HTREE-019** (mke2fs `-O dir_index`, tune2fs `-O dir_index`, mke2fs with `hash_alg = tea`). Rows carry no era; I read them as "this writer at the case's `older:` route era" (v1.42.9 for BG-015, v1.41.0 for HTREE-010). **Ambiguity noted for the orchestrator** (rules file silent).

### Superblock and descriptor offsets (traced from `ext2_fs.h@v1.41.0:498-583`, `:138-150`)

| Field | Byte offset in the superblock | Size |
|---|---|---|
| s_inodes_count 0, s_blocks_count 4, s_r_blocks_count 8, s_free_blocks_count 12, s_free_inodes_count 16, s_first_data_block 20, s_log_block_size 24, s_blocks_per_group 32, s_inodes_per_group 40 | as listed | 4 |
| s_magic 56, s_state 58, s_errors 60, s_lastcheck 64, s_checkinterval 68, s_creator_os 72, s_rev_level 76 | | 2/2/2/4/4/4/4 |
| s_feature_compat 92, s_feature_incompat 96, s_feature_ro_compat 100, s_uuid 104 (16) | | |
| s_reserved_gdt_blocks 206 (u16), s_journal_inum 224, s_hash_seed 236 (16), **s_def_hash_version 252 (u8)**, s_jnl_backup_type 253, s_desc_size 254, s_default_mount_opts 256, s_first_meta_bg 260, s_mkfs_time 264, s_jnl_blocks 268 (17 u32), **s_flags 352 (u32; SIGNED_HASH/UNSIGNED_HASH)** | | |
| group descriptor (32 bytes, no 64bit): bg_block_bitmap 0, bg_inode_bitmap 4, bg_inode_table 8, bg_free_blocks_count 12 (u16), bg_free_inodes_count 14, bg_used_dirs_count 16, bg_flags 18 (u16: INODE_UNINIT 1, BLOCK_UNINIT 2, ITABLE_ZEROED 4), bg_itable_unused 28, bg_checksum 30 | | |

The superblock is at byte 1024 of the device in every layout; backups at the first block of each backup group (block `1 + g*bpg` for 1 KiB, `g*bpg` otherwise), with `s_block_group_nr` set. Descriptor table follows at the next block (`s_first_data_block + 1`); reserved GDT blocks follow it.

### BG-015 bases (mke2fs v1.42.9; writer options `-O uninit_bg` plus `^resize_inode` or not; the field-edit row `set_block_group 1 flags 6` then `checksum calc`)

Group sizes, formulas (all traced from initialize.c@v1.41.0/1.44.2/1.47.0, shared across these tags):
- `groups = ceil((blocks - first_data_block) / bpg)`; `bpg = 8*bs` (default); `first_data_block = 1` for bs = 1024, else 0; `desc_blocks = ceil(groups / (bs/32))`.
- `reserved GDT` (with `resize_inode`): `min(ceil(ceil(min(2^32-1, 1024*blocks)/bpg)/(bs/32)) - desc_blocks, bs/4)`; 0 with `^resize_inode`.
- `inode_blocks_per_group = ceil(ipg*isize / bs)`, `ipg = ceil(inodes/groups)` rounded to fill itable blocks and to a multiple of 8; `inodes = blocks*bs/inode_ratio` (profile ratio 4096 on `small`).
- Backup groups with `sparse_super`: 0, 1, powers of 3, 5, 7 (so **group 1 always holds a backup superblock and descriptor table**).
- Flags in the descriptors written: `INODE_UNINIT` on every group, `BLOCK_UNINIT` on every group except the last, subject to S2 (cleared on the group that holds another group's tables under flex_bg, and on backup groups with reserved GDT through v1.42.9).

Worked numbers (smallest I could justify: **2 groups**, bs 1024, 16384 blocks = 16 MiB; the base names no size; chosen by me, flagged): `small` profile -> bs 1024, `inode_size 128`, ratio 4096; `inodes = 16384*1024/4096 = 4096`; `ipg = 2048`; `inode_blocks_per_group = 2048*128/1024 = 256`; `desc_blocks = 1`.

| Item | `-O uninit_bg,^resize_inode` | `-O uninit_bg` (resize_inode on) |
|---|---|---|
| reserved GDT | 0 | `ceil(ceil(16777216/8192)/32) - 1 = 64 - 1 = 63` (blocks 3..65; 63 <= 256) |
| group 0 | blocks 1..8192: block 0 boot, 1 superblock (byte 1024), 2 descriptors, then block bitmap g0, g1 then inode bitmaps then itables (flex_bg: `ext4` type features include flex_bg, `flex_bg_size` 16, 2 groups) | same with 63 extra blocks after block 2 |
| group 1 | blocks 8193..16383: block 8193 backup superblock (`s_block_group_nr 1`), 8194 backup descriptors, (+63 reserved GDT if resize_inode) | same |
| descriptor flags | g0: INODE_UNINIT (itable_unused 2048-11 = 2037, first_ino 11); g1: INODE_UNINIT, **BLOCK_UNINIT absent (last group)** | g1 same |
| field-edit row | `set_block_group 1 flags 6` = BLOCK_UNINIT(2)+ITABLE_ZEROED(4); then `set_block_group 1 checksum calc` writes crc16 (offset 30, S2). The base's descriptor 1 is at byte `(2*1024) + 32` (block 2, offset 32) | same |

Traced vs not: the formulas and per-group flag rules are traced; the **block numbers of bitmaps and tables** come from `flexbg_offset` (read at v1.42.11): block bitmaps for g0,g1 at the first two free blocks after the descriptors (block 3 and 4 without reserved GDT), inode bitmaps at block-bitmap-of-g0 + 16 (19, 20), inode tables at inode-bitmap-of-g0 + 16 (35..290 for g0, 291..546 for g1): **unobserved** (I did not run the allocator, and v1.42.9's alloc_tables.c was not re-read: only v1.42.10/1.42.11/1.42.12 and v1.47.0 greps). Journal (`has_journal` is in the `ext4` features): `ext2fs_default_journal_size(16384) = 1024` blocks; placement unobserved. Root dir, lost+found (4 KiB? no: bs 1024 -> loop `i` to 11 gives **12 blocks**), `.` `..`. File length = 16384*1024 = 16777216 bytes. The superblock checksum: none (no `metadata_csum` at this era). **Group descriptor checksums: crc16 per S2.**
Route 1 of BG-015 (v1.47.0) lays the same except `BLOCK_UNINIT` handling (S2) and features follow the v1.47.0 profile (metadata_csum: superblock csum at 0x3FC and bitmap checksums, uninit_bg as an alias for GDT csum is replaced): **unobserved**, not worked.

### HTREE-010 bases (mke2fs / tune2fs `-O dir_index`, `hash_alg = tea`)

What the writer leaves (traced): `s_def_hash_version` (byte 252) = **TEA (2)** from mke2fs at v1.41.0 regardless of options (mke2fs.c:1867@v1.41.0); `s_hash_seed` (236..251) = fresh random uuid (`uuid_generate`, :1868); `s_flags` bit SIGNED_HASH (0x1) or UNSIGNED_HASH (0x2) per the build machine's `char` signedness (initialize.c@v1.41.0 :~270); `dir_index` in `s_feature_compat` (bit 0x20) from `base_features`; `dx_root` itself is **not** written by mke2fs (lost+found is a linear directory; directories become htrees when a kernel or `e2fsck -D` grows them). tune2fs `-O dir_index` at v1.41.0 (tune2fs.c:401-406): `if (!s_def_hash_version) s_def_hash_version = TEA; if (hash_seed is null) uuid_generate(hash_seed)`; **it does not overwrite a non-zero version**, so a volume that already has `half_md4` keeps it. From v1.41.1 the default is half_md4 (d1070d91b4de), so the "tea" form needs a tag <= v1.41.0 or an explicit `-E hash_alg=tea` (a later tune2fs/`mke2fs.conf hash_alg`).
`mke2fs.conf` `hash_alg` and `tune2fs -E hash_alg=` are **not present at v1.41.0** (commits 10ff68d42d06, d5f57d9553d4 are later; grep of `hash_alg` @v1.41.0 empty): the third HTREE-010 base row (`mke2fs.conf:hash_alg = tea`) cannot run with the v1.41.0 binary; it is a v1.41.1+ form (tag of the first release with it: unobserved, commit not placed on a tag).
Layout: same structure families as BG-015 table; file length = blocks*bs. No directory is an htree until populated.

## Traps (what a build from "what the option is for" misses)

1. `mkfs.ext4` on an image under 512 MiB uses the `small` row: 1 KiB blocks and **128-byte inodes** (v1.41.0 to v1.46.3), overriding `ext4`'s `inode_size = 256`; pass `-I` and `-b`.
2. v1.43.0-v1.43.3 `ext4` has no `uninit_bg` or `metadata_csum`; v1.43.4+ has `uninit_bg`; v1.44.0+ `metadata_csum`. A `-t ext4` base differs by tag.
3. `-r 0` with `mkfs.ext4` silently drops all profile features; adding `-O` features afterwards exits.
4. BLOCK_UNINIT depends on the tag in both directions (S2: v1.42.9 and earlier clear it on backup groups when resize_inode is on; v1.42.10 to v1.47.0 never clear it on backup groups; v1.47.1+ clears it on any group that has GDT, bitmaps or tables). The `^resize_inode` choice is what separates the two old behaviours below v1.42.10.
5. `-b 65536` volumes: rec_len 0 appears in empty directory blocks only through the library helper; e2fsck -D adds it only to interior dx nodes (the dx_root is correct).
6. v1.41.0 journals and `ext2fs_mkdir` directories are block-mapped on extent volumes; i_crtime 0 on 256-byte inodes; i_extra_isize 28 (not 32) until v1.43.
7. `mke2fs -d` before v1.45.5 stores only the low 16 bits of uid/gid; before v1.43.4 stores ACLs in the userspace v2 form; without `HAVE_LLISTXATTR` (non-Linux hosts) copies no xattrs at all.
8. `ext2fs_symlink` at v1.43.9: exactly-60-byte inline symlink has no `system.data` EA; a target of exactly one block is allowed.
9. `tune2fs -O quota` at v1.42-v1.42.4 adopts a visible `aquota.*` in the root; v1.42.5+ always creates hidden inodes 3/4. Usage counted over all linked inodes up to v1.42.4; project inode charged to its owner in v1.43-v1.46.3 (only `tune2fs`/`mke2fs` scans, not e2fsck).
10. `-J size=2048`: needs >= ~4 GiB of blocks (`j_blocks <= free/2`); `large_file` is off only if both the profile and `-O` leave it off (`^large_file`); v1.42.9 sets it for a >= 2 GiB journal.
11. `tune2fs -O ^has_journal` up to v1.42.13 leaves `s_jnl_blocks` and `s_jnl_backup_type` in the superblock (only `s_journal_inum` is zeroed).
12. orphan_file: the v1.47.4 default-size macro has no parentheses (S15); a `-t ext4` default at v1.47.0-v1.47.3 already includes `orphan_file`, which is silently dropped when `has_journal` is off.
13. `tune2fs -T` / `E2FSCK_TIME`: the superblock stores the low 32 bits only; `E2FSCK_TIME` runs also reset `s_mnt_count` and the error area, and may touch `s_mtime`/`s_wtime`.
14. meta_bg + resize_inode via the v1.43-v1.44.2 auto-enable needs more than ~1.4 TiB of 1 KiB-block address space at the default group size (S4 arithmetic).
