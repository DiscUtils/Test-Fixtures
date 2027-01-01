# Trace of `mke2fs` builds (e2fsprogs v1.47.4)

Pointers: `path:line symbol` in e2fsprogs v1.47.4 (`misc/` and `lib/...` paths relative to the source root). Marks: **traced** = followed
in the code; **derived** = computed by hand from traced rules, not run; **assumed** = not followed (reason given); **unobserved** =
runtime / kernel / host state, left to Phase 2. Only v1.47.4 was read; records with an `older:` era are listed at the end.
`BS` = block size, `L` = leaf capacity of an extent block = (BS-12)/12.

## 0. Pipeline of one `mke2fs` run (the order decides every layout)

| Step | Function | Pointer |
|---|---|---|
| 1 | read profile (`MKE2FS_CONFIG` env or built-in default) | misc/mke2fs.c:1772-1788 PRS |
| 2 | getopt, `-E` strings queued | misc/mke2fs.c:1816-2075 |
| 3 | size from arg, else device/file size | misc/mke2fs.c:2128-2218 |
| 4 | fs_types list + size type | misc/mke2fs.c:2235, 1424-1539 parse_fs_type |
| 5 | features: base_features, default_mntopts, `fs_types.<t>.features`, default_features, then `-O` | misc/mke2fs.c:2246-2298 |
| 6 | block size, cluster, inode ratio, profile `options`, then `-E` | misc/mke2fs.c:2350-2684 |
| 7 | consistency checks, inode count, reserved blocks | misc/mke2fs.c:2687-2899 |
| 8 | superblock + group geometry (`ext2fs_initialize`) | misc/mke2fs.c:3278; lib/ext2fs/initialize.c:88 |
| 9 | uuid, hash seed, label, checksum seed/type | misc/mke2fs.c:3377-3489 |
| 10 | group tables placed (`ext2fs_allocate_tables`) | misc/mke2fs.c:3512-3516; lib/ext2fs/alloc_tables.c:257 |
| 11 | zero tail of device, inode tables, root dir, lost+found, reserved inodes, bad-block inode, resize inode | misc/mke2fs.c:3590-3630 |
| 12 | journal (or none) | misc/mke2fs.c:3666-3697 |
| 13 | MMP block | misc/mke2fs.c:3699-3712 |
| 14 | overhead, bigalloc cluster counts, **quota inodes**, **orphan file** (in this order) | misc/mke2fs.c:3714-3738 |
| 15 | huge files, then `-d` populate | misc/mke2fs.c:3740-3756 |
| 16 | close: bitmaps, backup superblocks + descriptor copies, primary superblock last | misc/mke2fs.c:3763; lib/ext2fs/closefs.c:278 ext2fs_flush2 |

Consequences, all traced: quota usage is computed at step 14, **before** `-d` files exist (section 6); the orphan file is created
after the quota files (inode numbers, section 7); data blocks are handed out first-fit (section 8).

Determinism knobs: `SOURCE_DATE_EPOCH` / `E2FSPROGS_FAKE_TIME` set `fs->now` (lib/ext2fs/initialize.c:128-136); `-U <uuid>`
(misc/mke2fs.c:3377-3391); `-E hash_seed=<uuid>` (misc/mke2fs.c:908-920, 3409-3414); `MKE2FS_CONFIG` pins the profile (1772).

## 1. Profile, fs_type and size type (defaults every record depends on)

`misc/mke2fs.conf.in` at v1.47.4 (traced, whole file):

| Key | Value | Where |
|---|---|---|
| `[defaults] base_features` | sparse_super,large_file,filetype,resize_inode,dir_index,ext_attr | mke2fs.conf.in:2 |
| `default_mntopts` | acl,user_xattr | :3 |
| `enable_periodic_fsck` | 0 (so `s_max_mnt_count = -1`, `s_checkinterval 0`) | :4; mke2fs.c:3430-3442 |
| `blocksize` / `inode_size` / `inode_ratio` | 4096 / 256 / 16384 | :5-7 |
| `[defaults] fs_type` | **absent** | whole file |
| `ext3` features | has_journal | :11 |
| `ext4` features | has_journal,extent,huge_file,flex_bg,metadata_csum,metadata_csum_seed,64bit,dir_nlink,extra_isize,orphan_file | :14 |
| `small` (< 512 MiB) | blocksize 1024, inode_ratio 4096 | :16-19 |
| `floppy` (< 3 MiB) | blocksize 1024, inode_ratio 8192 | :20-23 |
| `big` (4 TiB..16 TiB) / `huge` (>= 16 TiB) | inode_ratio 32768 / 65536 | :24-29 |
| `hurd` | blocksize 4096, inode_size 128 | :41-45 |

fs_type resolution (traced, misc/mke2fs.c:1442-1471): `-t X` wins; else `mke3fs`/`mke4fs` program names; else `mkfs.<X>` from
`argv[0]`; else `[defaults] fs_type`, which is not in the file, so **`ext2`** (and `ext3` if a journal was requested by -j/-J,
:1469). So a bare `mke2fs ...` is an ext2 profile: no has_journal, no extent, no flex_bg, no metadata_csum, no 64bit.
`mkfs.ext4` or `-t ext4` is needed for the ext4 profile. The type list is `[ext_type, size_type]` (size_type only if it has a
section, :1501-1533), later entries override earlier ones (`get_int_from_profile` loops forward, :1558-1567; `get_string_from_profile`
loops backward and takes the last, :1541-1556).

Size type (traced, :1489-1499) uses `fs_blocks_count` in units of the block size known at that moment (1024 when `-b` is absent,
`-b` value when given, because `parse_num_blocks2(arg, s_log_block_size)` at :2129):

| Size type | Condition (meg = 1 MiB / BS) | Effect on `-t ext4` without `-b` |
|---|---|---|
| floppy | < 3 meg | BS 1024, ratio 8192 |
| small | < 512 meg | **BS 1024, ratio 4096** |
| default | < 4 Mi meg (4 TiB) | BS 4096, ratio 16384 |
| big / huge | < 16 Mi meg / more | ratio 32768 / 65536 |

Trap-level fact: `mke2fs -t ext4 img 64M` makes a 1024-byte-block fs (65536 blocks); `-b 4096` is needed for 4096
(`blocksize` only taken from the profile when `-b` is absent, :2350-2363). With `-b` the ratio of `small` still applies (:2503-2510,
:2503 `inode_ratio==0`), clamped up to BS and to the cluster size (:2506-2509).

## 2. Feature selection (`-O`) and its guards

Path: `-O` strings are concatenated with commas (misc/mke2fs.c:1995-2010) and applied last (`edit_feature(fs_features,...)`,
:2290-2291) through `e2p_edit_feature` (lib/e2p/feature.c:321-405): `^x`/`-x` clears, `+x` or `x` sets, a name unknown or not in
`ok_features` (mke2fs.c:1264-1300) aborts with `Invalid filesystem option set` (:1319). `ok_features` holds quota, project,
bigalloc, metadata_csum, huge_file, extra_isize, dir_nlink, gdt_csum, orphan_file, metadata_csum_seed (CSUM_SEED), inline_data,
64bit, flex_bg, extent, has_journal, resize_inode, filetype, meta_bg, ea_inode, mmp, encrypt, casefold, largedir, verity,
fast_commit, stable_inodes, sparse_super2 (all traced in the list). Names: `extent` and `extents` both exist (feature.c:97-99).

Guards after features are known (all traced; condition -> effect):

| Guard | Condition | Effect | Pointer |
|---|---|---|---|
| orphan_file without journal | default had orphan_file and `has_journal` removed (e.g. `^has_journal`) | orphan_file cleared silently | mke2fs.c:2286-2294 |
| csum_seed without metadata_csum | default had csum_seed and `^metadata_csum` | csum_seed cleared silently | mke2fs.c:2288-2296 |
| csum_seed set explicitly without metadata_csum | feature present after step 5 | `The metadata_csum_seed feature requires ...`, **exit(1)** | mke2fs.c:3311-3316 |
| 64bit needs extents | 64bit and not extent | `Extents MUST be enabled for a 64-bit filesystem`, **exit(1)** | mke2fs.c:2459-2465 |
| verity needs extents | verity and not extent | exit(1) | mke2fs.c:2467-2473 |
| bigalloc needs extents | bigalloc and not extent | exit(1) | mke2fs.c:2746-2753 |
| meta_bg + resize_inode | both | exit(1) | mke2fs.c:2755-2762 |
| resize_inode needs sparse_super | resize_inode and not sparse_super | exit(1) | mke2fs.c:2775-2781 |
| metadata_csum and gdt_csum | both | gdt_csum cleared | mke2fs.c:2741-2744 |
| inline_data with 128-byte inodes | inline_data and inode size 128 | exit(1) | mke2fs.c:2833-2840 |
| flex_bg size without flex_bg | `-G` and no flex_bg | exit(1) | mke2fs.c:2806-2811 |
| project with 128-byte inodes | `-I 128` | exit(1); no `-I`: inode_size from profile, raised to 256 if <= 256 | mke2fs.c:2721-2739 |
| revision 0 | `-E revision=0` | all feature words zeroed, `-O` refused | mke2fs.c:2687-2707 |
| journal_dev | `-O journal_dev` | other features dropped, no group tables | mke2fs.c:2420-2457 |

Implication for records: **`mke2fs -t ext4 -O quota,^extent` aborts** at :2459-2465 because the ext4 profile also sets 64bit.
A build of EXT4-QUOTA-001 needs `-O quota,^extent,^64bit` (then no more guards fire; metadata_csum alone only prints a hint,
:3293-3309). `-O ^extent` alone has the same abort.

64bit above 2^32 blocks: `fs_blocks_count > 2^32 and 64bit` clears resize_inode (mke2fs.c:2385-2387); without 64bit it fails
(:2394-2402) unless profile `auto_64-bit_support` (default 0, :2388-2393). Inode count is capped at 2^32-1 for 64bit
(mke2fs.c:2854-2860; initialize.c:311-315). Upper device bound `2^(BS bits + 3 + 32) - 1` blocks (:2408-2416).

## 3. Block size, cluster size, inode size and counts

| Option | Parse | Guards | Pointer |
|---|---|---|---|
| `-b N` | `parse_num_blocks2(arg,-1)`; negative = minimum | N in 1024..65536 (`EXT2_MIN/MAX_BLOCK_SIZE`), else exit(1); `> 4096` prints a warning unless `/sys/fs/ext4/features/blocksize_gt_pagesize` exists; `BS > sys page size` later asks `proceed_question` unless `-F`: non-interactive stdin -> abort | :1819-1837, :2591-2602 |
| `-C N` | cluster size | only valid with bigalloc, else exit(1) (:2495-2499); `N <= 1024` or `> max` exit(1) (:1843); `cluster < block` exit(1) (:2488-2494); default `BS*16` (profile `cluster_size`) | :1841-1850, :2480-2501 |
| `-g N` | blocks per group | multiple of 8; 256 <= N <= 8*BS; with bigalloc it becomes clusters per group | :1881-1893, :2783-2799 |
| `-G N` | flex size | power of 2 <= 2^31; needs flex_bg | :1894-1913, :2803-2814 |
| `-i N` | bytes per inode | 1024 <= N <= 64 MiB (MAX_BLOCK_SIZE*1024) | :1914-1924 |
| `-I N` | inode size | power of two, 128 <= N <= BS, rev >= 1 | :1925-1932, :2816-2827 |
| `-N N` | inode count | <= 2^32-1 | :1984-1991, :2854-2873 |
| `-m N` | reserved percent | 0..50 | :1968-1977 |
| size arg | `parse_num_blocks2(arg, s_log_block_size)` | 0 -> exit(1) | :2129-2136 |

Computation (traced): `inode_ratio` default from profile (:2503-2510); `s_inodes_count = blocks*BS/inode_ratio` (:2877-2878) (or `-N`);
check `inodes*inode_size >= blocks*BS` -> exit(1) (:2880-2893). `ext2fs_initialize` then rounds (initialize.c:323-387):
`ipg = ceil(inodes/groups)`, `inode_blocks_per_group = ceil(ipg*isize/BS)`, `ipg = inode_blocks_per_group*BS/isize` (round up to fill
the table blocks), `ipg &= ~7`, `inodes_count = ipg*groups`; at least `first_ino + 1` inodes; `ipg <= BS*8` else block count
retried with `blocks_per_group -= 8` (:324-335). Group count `ceil((blocks - first_data_block)/blocks_per_group)` (:294-296).
`s_first_data_block` is 1 only when BS = 1024 and not bigalloc (initialize.c:181, `s_log_cluster_size ? 0 : 1`). Block count is
masked to whole clusters (:272). **A short last group is dropped** when its remainder `rem < overhead + 50`
(initialize.c:451-470) (overhead = 2 + itable blocks, +1+desc+reserved gdt when it has a backup), and a one-group fs with
`rem < overhead` fails `EXT2_ET_TOOSMALL` (:453-456). Reserved blocks = `reserved_ratio*blocks/100` (mke2fs.c:2898, default 5.0, :2441).

Group descriptor sizes: 32 bytes, or 64 with 64bit (`s_desc_size`, initialize.c:302-304; mke2fs.c:2587-2588); descriptors per
block = BS/desc_size; `desc_blocks = ceil(groups/that)` (initialize.c:306-307).
Reserved GDT blocks (`resize_inode`): `calc_reserved_gdt_blocks` (initialize.c:58-86): `max_blocks = min(2^32-1, blocks*1024)`,
`rsv_groups = ceil((max_blocks - first_data_block)/bpg)`, `rsv = ceil(rsv_groups/desc_per_block) - desc_blocks`, capped at `BS/4`.
If `rsv + desc_blocks > bpg*3/4`, meta_bg is turned on and resize_inode off (initialize.c:401-407).

Lazy tables: `lazy_itable_init` default 1 (kernel >= 2.6.37 or `/sys/fs/ext4/features/lazy_itable_init`, profile key, `-E lazy_itable_init`)
(mke2fs.c:2615-2625). With it, `write_inode_tables` writes only `ceil((ipg - itable_unused)*isize/BS)` blocks of each group
(:417-421); `EXT2_BG_INODE_ZEROED` is set only when not lazy or when the storage is known zeroed (:422-426). `-E assume_storage_prezeroed`
or a successful discard that zeroes forces `itable_zeroed` (mke2fs.c:3331-3355). Therefore **the target file must be new or
zero-filled**: mke2fs does not truncate an existing file, and the tail zeroing covers only the last 64 KiB (:3590-3610).
`discard` defaults to 1 (mke2fs.c:90) but is skipped when `dev_size == 0` (a file mke2fs just created, :2175-2182, :3344) and with undo.

File length (traced): `ext2fs_zero_blocks2` of the tail extends a regular file with `ftruncate` to `(block+count)*BS + offset`
(lib/ext2fs/unix_io.c:1625-1644, called from mke2fs.c:3605-3610); so length = `blocks_count * BS` (+ `-E offset`) when
`start > 0`. A file that did not exist is created only when a size argument is given (:2163-2183).

## 4. `-O flex_bg` and group tables (where bitmaps and inode tables land)

Path: `ext2fs_allocate_tables` -> `ext2fs_allocate_group_table` per group (alloc_tables.c:257-277, 84-255). With `packed_meta_blocks`
(`-E packed_meta_blocks`, profile) mke2fs uses its own `packed_allocate_tables` (mke2fs.c:3512-3514) and journal goal 0 (:971-972,
:2643-2644).

| Item | Rule (traced) | Pointer |
|---|---|---|
| flex size | `-G`, else profile `flex_bg_size` default 16 -> `s_log_groups_per_flex = log2` | mke2fs.c:2803-2814 |
| without flex_bg | bitmaps and table at the start of each group after sb/gdt/reserved gdt; stride shifts them when `-E stride` | alloc_tables.c:110-121 |
| with flex_bg | per flex group of `F` groups: `block_bitmap(g)` consecutive, then `inode_bitmap(g)` at `block_bitmap(first) + table_offset + (g-first)`, then `inode_table(g)` at `inode_bitmap(first)+table_offset + (g-first)*inode_blocks_per_group` | alloc_tables.c:123-217 |
| `table_offset` | `F`, except for the **last** flex group: `(last_grp & (F-1))`, `+1` if nonzero, `F` if zero | alloc_tables.c:126-139 |
| search start | first free block from the flex group's first block, skipping sb/gdt/reserved gdt blocks already marked | alloc_tables.c:38-82 flexbg_offset |
| side effect | block groups that receive tables lose `BLOCK_UNINIT`, free counts adjusted | alloc_tables.c:157-163, 190-196, 228-250 |

So with fewer groups than `F` the gaps stay (e.g. one group: bitmap at B, inode bitmap at B+16, table at B+32, 15 free blocks
between), and later first-fit allocations fill those holes (journal, section 8).

## 5. Journal (`-O has_journal`, `-j`, `-J`)

| Item | Rule | Pointer |
|---|---|---|
| requested | feature in the fs type, or `-j` / `-J size=` (MB, `journal_size` -1 = default) | mke2fs.c:1933-1938, 2436-2437, 3319-3321 |
| default size | blocks: <2048 -> **no journal** (message `Filesystem too small for a journal`); <32768 -> 1024; <256Ki -> 4096; <512Ki -> 8192; <4Mi -> 16384; <8Mi -> 32768; <16Mi -> 65536; <32Mi -> 131072; else 262144 | lib/ext2fs/mkjournal.c:359-378; misc/util.c:267-276 |
| explicit `-J size=N` | blocks = N*1024/(BS/1024); must be 1024..10240000 and `<= free blocks / 2`, else exit(1) | util.c:278-305; mkjournal JBD2_MIN 1024 (kernel-jbd.h:60) |
| fast commit | `+fast_commit` adds `journal/64` blocks (or `-J fast_commit_size=KB`) | mkjournal.c:411-413; util.c:285-291 |
| journal dropped | `num_journal_blocks == 0` -> `has_journal` **and `orphan_file`** cleared in sb and param | mke2fs.c:3675-3680 |
| `-O has_journal` without `-j` | still creates it (`ext2fs_has_feature_journal(&fs_param)`) | mke2fs.c:3319-3320, 3666-3667 |
| goal | `journal_location` unset -> midpoint group: group of block `(blocks-first_data)/2`; when `s_log_groups_per_flex` and that group > flex size, round to flex start and skip groups with no free blocks; else candidates `group-1..group+1`, pick the one with strictly most free blocks (ties keep the lowest) | mkjournal.c:248-272 |
| write | `write_journal_inode` -> `ext2fs_fallocate(FORCE_INIT [|ZERO_BLOCKS])`, inode `i_mode 0100600`, links 1, `EXTENTS_FL` iff extents, size = BS*(journal+fc blocks); jsb written at logical block 0; sb gets `s_jnl_blocks[0..14]=i_block, [15]=i_size_high, [16]=i_size`, `s_jnl_backup_type = 1` | mkjournal.c:277-350 |
| placement | `ext2fs_new_range` with flags 0 returns **any** free run (`EXT2_NEWRANGE_MIN_LENGTH` not set), each extent <= 32768 blocks, so the journal fills free holes first and may be several extents | fallocate.c:601-667; alloc.c:445-491 |
| jsb | magic 0xC03B3998, blocktype 4 (v2; 3 with `-J v1_superblock`), `s_blocksize`, `s_maxlen = journal+fc`, `s_nr_users 1`, `s_first 1`, `s_sequence 1`, uuid = fs uuid | mkjournal.c:46-84 |
| `^extent` | journal inode block-mapped: `ext2fs_bmap2` per block, zeroing runs | fallocate.c:843-870 |

Lazy journal (`lazy_journal_init`) skips zeroing only (mkjournal.c:310-311).

## 6. Quota: `-O quota`, `-O project`, `-E quotatype=`

**Path.** PRS stores `quotatype_bits` (default `QUOTA_USR_BIT|QUOTA_GRP_BIT`, mke2fs.c:110) -> `-E quotatype=` rewrites it (1141-1162) ->
project feature forces the PRJ bit (2721-2725) -> main: after journal/MMP/overhead, `if quota feature: create_quota_inodes`
(3720-3721; 3149-3170) -> `quota_init_context` (mkquota.c:294) -> `quota_compute_usage` (472) -> `quota_write_inode` (165) ->
per type `quota_file_create` (quotaio.c:312), `write_dquots`, `quota_file_close`, `quota_set_sb_inum` (mkquota.c:191-222, 94-106).

**Guards and defaults** (traced):

| Item | Condition | Effect | Pointer |
|---|---|---|---|
| quota feature | `-O quota` (profile `ext4` does not set it) | needed for any quota inode; `-E quotatype=` alone does **not** set it | mke2fs.c:3720 |
| quotatype parse | `quotatype=` resets bits to 0 first, then tokens `usr|usrquota|grp|grpquota|prj|prjquota`, `^` removes, separators `:` or `,`; unknown token -> usage, exit(1); no `=value` -> usage | mke2fs.c:1141-1162; parse_qtype.c:17-75 |
| `quotatype=^usr` | start 0, remove usr -> empty set; `quota_init_context` with 0 bits looks at sb inodes (all 0) so no dict; nothing written | feature stays set, `s_usr/grp/prj_quota_inum` 0 | mkquota.c:309-327, 191-222 |
| `quotatype=prj` (no -O project) | `quotatype_bits & PRJ` sets the project feature | `project` feature, then inode size forced >= 256 | mke2fs.c:2721-2739 |
| project feature | PRJ bit added to the set; `-I 128` exit(1); `-I` absent: `inode_size` from profile, if <= 256 becomes 256 | | mke2fs.c:2724-2739 |
| `-O project` without `-O quota` | no quota inodes at all (create_quota_inodes not called) | feature only | mke2fs.c:3720 |
| user / group inode numbers | fixed 3 and 4 (`EXT4_USR_QUOTA_INO`, `EXT4_GRP_QUOTA_INO`), stored `s_usr_quota_inum` (0x240), `s_grp_quota_inum` (0x244) | | quotaio.c:52-66; ext2_fs.h:68-69, 757-758 |
| project inode | `s_prj_quota_inum` (0x26C) is 0 -> `ext2fs_new_inode(root, ...)` = first free inode >= `s_first_ino` (11) after lost+found: **12** on a fresh fs; `inode_alloc_stats` +1 | quotaio.c:324-330; alloc.c:88-141 |
| order | usr, grp, prj (loop by type) | mkquota.c:191 |
| quota inode | zeroed then `i_mode 0100600`, `i_links_count 1`, `i_flags = IMMUTABLE_FL (0x10) | EXTENTS_FL (0x80000 only if extents)`, atime/ctime/mtime = now, uid/gid 0, via `ext2fs_write_new_inode` (large inode: `i_extra_isize 32`, crtime = now) | quotaio.c:271-307; inode.c:1038-1074 |
| hard failure | I/O failure -> truncate, exit(1) | mke2fs.c:3161-3166 |

**What is charged** (`quota_compute_usage`, mkquota.c:472-524): inode scan; skips `i_links_count == 0`; counts inode 2 and every inode
>= `s_first_ino` **except** the project-quota inode and `s_orphan_file_inum`; `space = i_blocks << 9` (`ext2fs_get_stat_i_blocks`), +1
inode per id (usr = `i_uid` incl. high, grp = `i_gid` incl. high, prj = `i_projid` only when `i_extra_isize >= 32`, else 0;
PRJ skipped entirely when inode size is 128). So on a fresh fs: id 0 only; `curinodes = 2` (root + lost+found); `curspace` = root
blocks + lost+found blocks (+ extent-index/xattr blocks, none) in bytes; journal (8), resize (7), quota (3,4), reserved inodes
are not charged. This runs **before** the orphan file exists (mke2fs.c:3720 vs 3722) and **before `-d`**.
`create_inode.c` never touches quota (grep: no "quota" match) so **files copied with `-d` are not in the quota files**; ids present are
only the id-0 entry. The in-memory sets stay as computed (:3167 releases the context).

**Quota file format written** (`quota_file_create` -> `v2_new_io`, quotaio_v2.c:298-331; tree ops quotaio_tree.c):

| Item | Value (traced) | File offset |
|---|---|---|
| header magic | `0xd9c01f11` usr, `0xd9c01927` grp, `0xd9c03f14` prj (little endian) | 0, 4 bytes (quotaio.h:73-77) |
| header version | 1 (`V2_VERSION_R1`) | 4, 4 bytes |
| info: `dqi_bgrace`, `dqi_igrace` | 604800, 604800 | 8, 12 |
| `dqi_flags` | 0 (mask `V2_DQF_MASK` 0) | 16 |
| `dqi_blocks` | initial 2 (`QT_TREEOFF+1`), final per tree growth | 20 |
| `dqi_free_blk`, `dqi_free_entry` | 0 / data block holding a free slot | 24, 28 |
| tree block size | 1024 (`QT_BLKSIZE`), depth 4 (`QT_TREEDEPTH`), root at block 1 (`QT_TREEOFF`) | quotaio_tree.h:12-15 |
| entry | `v2r1_disk_dqblk` 72 bytes: id u32, pad u32, ihard, isoft, curinodes, bhard, bsoft, curspace, btime, itime (u64 each); itime forced 1 if all-zero | quotaio_v2.h:54-67; v2.c:133-149 |
| data block header | `qt_disk_dqdbheader`: next_free u32, prev_free u32, entries u16, pad1 u16, pad2 u32 = 16 bytes; `(1024-16)/72 = 14` entries | quotaio_tree.c:45-49 |
| grace times | `update_grace_times` zero unless a soft limit is exceeded (limits 0) | quotaio.c:84-106 |

Tree walk for one dquot of id 0 (derived from quotaio_tree.c:252-302, 194-249): the root (block 1) is read as zero; depth 0..2 each
take a new block (2, 3, 4), the leaf level takes block 5 (data) via `find_free_dqentry`; ref slot `(id >> 24-8*depth) & 0xff` = 0 at
every level; block 5 gets `dqdh_entries = 1`, the entry at offset 16 of block 5 (file offset 5136), `dqi_free_entry = 5`
(1 < 14 so it is not removed from the free list), final `dqi_blocks = 6`. **File size = 6144 bytes (6 tree blocks)** because the
last write is the 1024-byte block 5 at offset 5120 and `ext2fs_file_write` sets `i_size` to the write end (fileio.c:527-535).
This differs from the "5 tree blocks / i_size 5120" in the text of a removed case (derived; Phase 2 to confirm). Data written
with the final `write_info` at close (`IOFL_INFODIRTY`, quotaio.c:384-399). A dquot whose every value is 0 is deleted, not written
(`v2_commit_dquot`, quotaio_v2.c:361-371): an fs where id 0 has no inodes/space would give a 2-block file; a fresh fs always has
`curinodes >= 2`.

Mapping of the file in the fs: written block by block by `ext2fs_file_write`/`write_blk` (partial writes of 1024 bytes into BS-sized
buffers; read-modify-write when BS > 1024) through `ext2fs_bmap2(BMAP_ALLOC)`; so the file occupies `ceil(6144/BS)` fs blocks: 6
(BS 1024), 3 (2048), 2 (4096), 1 (>= 8192). Extent-mapped (depth 0, one extent if allocation is contiguous) when extents are on,
direct block pointers otherwise. `i_blocks` = fs blocks * BS/512 (bigalloc: one cluster, e.g. 128 for 64 KiB, derived).

Parameter rules: `-O quota` needs no other feature; quota + `^extent` is blocked by the ext4 profile's 64bit (section 2);
quota + bigalloc works (`fix_cluster_bg_counts` runs first, mke2fs.c:3718-3721); quota + `-d`: see above; quota + `orphan_file`
(profile default): orphan inode gets the next free number.

## 7. Orphan file (profile default `orphan_file`) and reserved inode numbers

Path: `ext2fs_has_feature_orphan_file` -> requires has_journal (`cannot set orphan_file feature without a journal`, exit(1),
mke2fs.c:3722-3727) -> size `orphan_file_size` (`-E orphan_file_size=`) else `ext2fs_default_orphan_file_blocks`
(mke2fs.c:3728-3731) -> `ext2fs_create_orphan_file` (orphan.c:122-217).

| Item | Rule (traced) | Pointer |
|---|---|---|
| default blocks | `num_blocks < 128*1024` -> 32; `< EXT4_DEFAULT_ORPHAN_FILE_SIZE` (2 << 20, **no parentheses**) -> `num_blocks / BS`; else `2 << 20 / BS`, which C parses as `2 << (20/BS)` = 2 for BS > 20; then rounded up to a cluster | orphan.c:224-234; ext2fs.h:1822-1823 |
| inode | `ext2fs_new_inode(root)` = first free >= 11 after the quota inodes: **12** (no project) or **13** (project quota took 12) | orphan.c:142-146 |
| mapping | `ext2fs_block_iterate3(BLOCK_FLAG_APPEND)` with `ext2fs_new_block2(goal=last block, initially 0)`; contiguous | orphan.c:75-120, 177-180 |
| block content | zero + tail `ob_magic = 0x0b10ca04`, checksum when metadata_csum | orphan.c:163-166, 99-107 |
| inode | `EXTENTS_FL` iff extents, mode 0100600, links 1, size = BS*blocks, `i_blocks` allocated | orphan.c:149-204 |
| sb | `s_orphan_file_inum` (0x280), feature set | orphan.c:206-207; ext2_fs.h:776 |

Note: for fs with 4096-byte blocks and < 128Ki blocks (512 MiB) the file is 32 blocks (128 KiB).

## 8. Block and inode allocation order (first-fit rules used by every base)

- Inodes: `ext2fs_new_inode(dir, ...)` scans from the first inode of `dir`'s group, never below `s_first_ino` (alloc.c:88-141). The
  fresh fs: root 2, lost+found 11, then the order of section 0.
- Blocks, directories: `ext2fs_mkdir2` takes `ext2fs_new_block2(goal = ext2fs_find_inode_goal(..., zero inode))`; with no blocks the goal
  is the first block of the inode's flex group (alloc.c:347-388) and `new_block` scans forward for the first zero bit (alloc.c:147-202).
  First free block of the fs after the metadata is therefore the root directory block (mkdir.c:73-81).
- lost+found: `ext2fs_mkdir`, then up to 11 `ext2fs_expand_dir` calls: it stops when size >= 16 KiB and >= 2 blocks
  (mke2fs.c:573-585): BS 1024 -> 12 blocks, 2048 -> 8, 4096 -> 4, 8192 -> 2, 16384 and larger -> 2. Blocks are the next free ones.
  With `inline_data`, `ext2fs_mkdir2` makes lost+found inline (ino >= 11, mkdir.c:54-56) and `expand_dir` converts it; the **root
  is never inline** (`ino == 2`).
- Directory block: `.` `rec_len 12`, `..` the rest (minus 12 with metadata_csum); tail `0xDE` entry with the csum (newdir.c:29-93).
  Root/lost+found `i_links_count 2`; `lost+found` mode 0700 (`fs->umask = 077`, mke2fs.c:558); root mode 0755.
  Root inode ownership/perms from `-E root_owner / root_perms` (mke2fs.c:489-518).
- Resize inode (7): `ext2fs_alloc_block(goal = sb_blk + desc_blocks + reserved + 2 + itable blocks)`, i.e. the first free block at or after
  that number; `i_mode 0100600`, links 1, `i_size = (apb^2 + apb + 12) * BS`, dind in `i_block[13]` (index 13 = EXT2_DIND_BLOCK),
  `i_blocks` counts the dind block + each reserved-gdt block + backup gdt copies (res_gdt.c:82-249).
- Journal: after the resize inode (section 5). Quota files then orphan file: next free blocks from `goal` 0/parent (sections 6-7).
- Data of `-d`: next free blocks, first-fit (section 9).
- Reserved inodes: with metadata_csum, inodes 1..10 are written as zeroed inodes with correct checksums (mke2fs.c:339-362, 471-473);
  inodes 3 (usr quota) and 4 (grp quota) are rewritten by the quota code; inode 5, 6, 9, 10 stay zero; bad-block inode 1 is created via
  `create_bad_block_inode` (mke2fs.c:588-601); `reserve_inodes` marks 3..10 used (:603-610).

## 9. `-d <directory>` (misc/create_inode.c) and how files land

Path: `populate_fs3` (create_inode.c:1189) -> `__populate_fs` (939): `chdir`, `scandir` alphabetical, per entry `lstat`, hard links via
`add_link`, then by type: regular `do_write_internal` (768), directory `do_mkdir_internal` -> `ext2fs_mkdir2` (378), symlink `ext2fs_symlink`,
special `do_mknod_internal` (260); then `set_inode_extra` (123) and `set_inode_xattr` (151).

| Item | Rule (traced) | Pointer |
|---|---|---|
| source kind | a **regular file** argument is parsed as a tarball (libarchive), `-` is stdin tar; a directory is walked | create_inode.c:1222-1240 |
| populate flags | `POPULATE_FS_LINK_APPEND` default: new dirents appended, not reusing holes; `-E no_copy_xattrs` | mke2fs.c:106, 948-950; create_inode.c:1215-1217 |
| new file inode | `ext2fs_new_inode(parent, ...)`; `i_mode` from host (type forced REG), times now, links 1, `i_size = st_size` set **before** data | create_inode.c:811-831 |
| mapping choice | `inline_data` feature -> `EXT4_INLINE_DATA_FL` + `ext2fs_inline_data_init`; else `extents` feature -> `ext2fs_extent_open2` on a zero `i_block` (header magic 0xF30A, `eh_entries 0`, `eh_max 4`, depth 0) and `EXTENTS_FL`; else block map | create_inode.c:834-854; extent.c:250-263 |
| flags copied | host `lsattr` flags `& COPY_FLAGS_MASK` (immutable, append, nodump, noatime, projinherit, casefold, ...); **EXTENTS_FL is not copied**; VERITY only with libfsverity | create_inode.c:53-58, 845, 984-985 |
| data copy | `try_lseek_copy` (SEEK_DATA/SEEK_HOLE), else FIEMAP, else whole file | create_inode.c:476-509, 727-739 |
| **hole creation** | in `copy_file_chunk`, every **BS-sized piece of the host file that is all zero is skipped** (`memcmp` with a zero block); only non-zero pieces are written with `ext2fs_file_write` at their offset. Holes come from zero **content**, not from host sparseness; a dense host file with zero blocks and a sparse one give the same image | create_inode.c:437-474, 458-465 |
| unwritten extents | never made: `-d` never passes `BMAP_UNINIT`/fallocate | fileio.c:492-496; no fallocate in create_inode.c |
| punch | `punch.c` is not called by `-d` (grep: no match) | create_inode.c |
| owner | `set_inode_extra` sets uid/gid (incl. high halves), permission bits and a/c/mtime from the host `stat` **after** the data; `i_ctime` is copied too | create_inode.c:123-148 |
| quota | not updated (section 6) | create_inode.c (no match) |
| xattrs | host `llistxattr` copied (`security.*`, `user.*`), unless `no_copy_xattrs`; `ENOTSUP` ignored | create_inode.c:151-248 |
| names | no htree: `ext2fs_link` only appends in linear blocks (expand dir on `DIR_NO_SPACE`); an indexed directory needs `e2fsck -fD` | create_inode.c:303, 817 |
| lost+found | an existing `lost+found` in the source directory is reused, not recreated | create_inode.c:1088-1090 |

Allocation of file blocks (traced): `ext2fs_file_write` -> `ext2fs_bmap2(BMAP_ALLOC)` -> `extent_bmap` (bmap.c:203-278):
goal = physical block of `lblk-1` when `lblk-1` is mapped, **otherwise 0, which means the first free block of the fs**
(retval is 0 for an unmapped `lblk-1`, so `ext2fs_find_inode_goal` is not used, bmap.c:248-251); `ext2fs_alloc_block3` takes the
first zero bit at or after the goal (alloc.c:225-264, 147-202), zeroes the block, and `ext2fs_extent_set_bmap(lblk, pblk)` maps a
**single** block (extent.c:1266). Therefore: consecutive written blocks are physically consecutive; a block after a hole gets the
lowest free block, which on a fresh fs is the block right after the previous data (earlier holes in the metadata area get
filled first, section 4).

Extent merging (`ext2fs_extent_set_bmap`, extent.c:1400-1441): mapping an unmapped block extends the neighbour extent when
logically and physically adjacent and `e_len < EXT_INIT_MAX_LEN - 1` (EXT_INIT_MAX_LEN = 32768, ext3_extents.h:99), so **an extent made
by `-d` never exceeds 32767 blocks**; 32768 contiguous blocks make two extents (32767 + 1). Extents made by fallocate (journal) may reach
32768 (`max_init_len`). A written 32769-block file is 32767 + 2.

Extent tree growth under append (all traced, extent.c:906-1161, 1168-1242; ordering of `-d` writes is ascending):

| Event | Rule | Result |
|---|---|---|
| 1..4 extents | in `i_block` (`eh_max 4`, 60 bytes, `EXT4_EXTENTS_FL`) | depth 0 |
| 5th extent | root full -> `extent_node_split(expand_allowed)` at level 0: **all 4** entries move to a new leaf block, root keeps 1 index (depth 1); the new extent is then inserted after | leaf has 5; leaf `eh_max = L` |
| leaf full, append at end of file | `splitting_at_eof` (current extent last in its leaf and every parent index last) -> `no_balance`, `tocopy = 1`: the **last 1** entry moves to a new leaf, then the new extent follows it | old leaf keeps `L-1`, new leaf has 2 |
| leaf full, insert in middle | half split `tocopy = entries/2` | two half-full leaves |
| root index full (4 leaves) and another leaf is needed | split the parent first: level 0 -> all 4 index entries move to a new index block (depth +1), root keeps 1 | depth 2; deeper the same way, index block capacity `L` |
| new index/leaf block goal | first block of the node being split minus one cluster, rounded to a cluster, then first free | extent.c:948-965, 1044-1050 |
| checksum | `ext2fs_extent_block_csum_set` on every new node (tail after `12 + eh_max*12`) | extent.c:1075 (function not read: **assumed** layout) |
| `i_blocks` | +1 block per node block added | extent.c:1148-1153 |

Leaf capacity `L = (BS-12)/12`: 1024: 84; 2048: 169; 4096: 340; 8192: 681; 16384: 1365; 32768: 2730; 65536: 5460
(extent.c:1062-1064; extent header 12 bytes, extent and index entries 12 bytes). Derived thresholds for ascending single-block extents:
leaf `k` (k >= 2) exists from extent number `(k-1)*(L-1)+2`; depth 1 holds at most `4L-3` extents (L=340: 1357; L=84: 333); a 4-leaf
tree needs extent number `>= 3L-1` (1019 at 4096); **depth 2 starts at extent `4L-2`** (1358 at 4096; 334 at 1024). The numbers in
EXT4-VAL-EXTENT-003/006/007/011 (`340`, `1021..1360`, `1360`) assume balanced full leaves and are off by a few extents for `-d`: leaves
hold `L-1` after their split, not `L` (derived). Depth 3 and above: each full node keeps `cap-1` entries, capacity of depth `d`
about `4*(L-1)^(d-1)` leaf-level extents (derived approximation); `ext2fs_max_extent_depth` (extent.c:1746) is used only by the checker, the
writer does not stop at it (set_bmap has no depth check), so depth beyond e2fsck's limit can be written.
`ext2fs_file_block_offset_too_big`: lblk >= 2^32-1 -> `EXT2_ET_FILE_TOO_BIG` (bmap.c:280-300).

Cost (traced from the rules): every extent in these records is one non-zero host block, i.e. one data block plus 1/(L-1) of a node
block; a 2,370,816-extent file at BS 1024 needs about 2.4 GB of image and a 4.7 M-block host file (sparse is enough).

Other `-d` forms: symlinks `ext2fs_symlink` (fast < 60 bytes unless inline), devices `i_block[0]` encoded (create_inode.c:318-330),
directories `ext2fs_mkdir2` with `COPY_FLAGS_MASK` flags (create_inode.c:399). File type bits from host.

## 10. `-O extent` / `^extent`, `-O huge_file`, `-O 64bit`, `-O bigalloc`, `-O metadata_csum`, `-O inline_data`

| Option | Writes / effect (traced) | Pointer |
|---|---|---|
| `extent` | `EXT3_FEATURE_INCOMPAT_EXTENTS` 0x40; root, lost+found, journal, quota, orphan, resize? (resize inode is **always block-mapped**, FIXME-64 comment) and `-d` files get `EXTENTS_FL` | mkdir.c:113-116; res_gdt.c:89; quotaio.c:298; orphan.c:150 |
| `^extent` | root/lost+found: `i_block[0] = blk` (block map); journal and orphan file via block map and indirect blocks; quota file block-mapped | mkdir.c:116; fallocate.c:843-870 |
| `huge_file` | sets the feature only at mke2fs; `i_blocks` unit stays 512 until a file exceeds 2^32 sectors | mke2fs.c:3360-3366 |
| `64bit` | `s_desc_size = 64`, `s_blocks_count_hi`; needs extents; > 2^32 blocks clears resize_inode | initialize.c:302-304; mke2fs.c:2385 |
| `bigalloc` | `s_log_cluster_size` from `-C` or `BS*16`; `s_first_data_block 0`; `s_clusters_per_group = BS*8` clusters (or `-g`); `s_blocks_per_group = clusters*ratio`; inode ratio raised to the cluster size; `fix_cluster_bg_counts`; warns if cluster > 16 * BS | mke2fs.c:2480-2501, 2764-2769; initialize.c:236-264 |
| `metadata_csum` | `s_checksum_type = 1`; superblock csum at 0x3FC; group desc csum + bitmap csums; inode csum (lo 0x7C, hi 0x82); extent block, dir block, orphan block csums; `s_checksum_seed` only when metadata_csum_seed | mke2fs.c:3393-3397, 3488-3489; csum.c:716-760 |
| `^metadata_csum` | no group-descriptor checksum at all unless `uninit_bg` is added (profile ext4 lacks it): no BG flags, no `bg_itable_unused` | mke2fs.c:2741-2744; initialize.c:530-562 `csum_flag` |
| `inline_data` | files in `-d` get `EXT4_INLINE_DATA_FL`; > 60 bytes (+ ea) expands to extent/block map; needs inode size >= 256 | create_inode.c:834-835; mke2fs.c:2833-2840; fileio.c:347-415 |
| `^dir_index`, `^resize_inode`, `^flex_bg` | clear the corresponding default; no guard except resize/sparse and flex size | mke2fs.c:2775-2781, 2806-2811 |
| `sparse_super2` | `-E num_backup_sb=0..2` | mke2fs.c:951-965, 2901-2906 |

## 11. `-E` options the inputs rely on

| Option | Effect | Guards | Pointer |
|---|---|---|---|
| `quotatype=` | section 6 | needs value | mke2fs.c:1141-1162 |
| `lazy_itable_init[=0|1]` | section 3 | | :1079-1083 |
| `assume_storage_prezeroed` | itable not zeroed, journal lazy | | :1084-1088, 3331-3341 |
| `lazy_journal_init` | skip zeroing of the journal | | :1089-1094 |
| `offset=N` | image starts N bytes in; with no explicit size the fs shrinks by N | | :921-933, 2709-2719 |
| `resize=N` | reserved gdt for growth to N blocks: needs `N > current`; `rsv_gdb` capped at BS/4; rev 0 refused | `resize` must precede `desc-size` | :1002-1058 |
| `stride`, `stripe_width` | sb fields; stride shifts non-flex tables | warns if width % stride | :973-1001, 1236-1240 |
| `root_owner`, `root_perms` | root inode uid/gid/mode | | :1095-1121; 489-518 |
| `num_backup_sb` | 0..2, only with sparse_super2 | > 2 usage error | :951-965 |
| `packed_meta_blocks` | tables contiguous from the start, journal goal 0 | needs flex_bg | :966-972; 3512-3514 |
| `orphan_file_size=N` | orphan file blocks | N > 0 | :1185-1199 |
| `encoding`, `hash_seed`, `mmp_update_interval`, `test_fs`, `discard`/`nodiscard` | as named | | :877-921, 1077, 1137-1139, 1165-1184 |
| profile `[fs_types] options=` | parsed before the command line | | mke2fs.c:2673-2684 |

Any unknown token prints the option list and exits (:1200-1235).

## 12. Base layouts

All layouts below are for a **fresh, zero-filled, never-mounted** image written by mke2fs v1.47.4 with `-U`/timestamps free. Where a
number depends on the image size the record leaves open, two concrete geometries are given (chosen because they are the
smallest-effort probes the records name; the size is the choice of the builder, say so in the build):

- **G1** = `mke2fs -t ext4 <img> 64M`: BS 1024 (small), 65536 blocks, 8 groups, 16384 inodes.
- **G2** = `mke2fs -t ext4 -b 4096 <img> 64M`: BS 4096, 16384 blocks, 1 group, 16384 inodes. (Same as the size named by a removed case.)

### 12.1 Common structure offsets (valid for every base with 256-byte inodes, 64-byte descriptors)

| Structure | Where | Size | Checksum | Mark |
|---|---|---|---|---|
| boot area | byte 0..1023 | 1024 | none (`zap_sector` clears sectors 0-1 only with ZAP_BOOTBLOCK, mke2fs.c:3596-3598 compiled-in conditional) | traced |
| primary superblock | byte 1024 (block 1 for BS 1024, block 0 for BS > 1024) | 1024 | `s_checksum` 0x3FC, crc32c of sb[0..0x3FB] (when metadata_csum) | traced (closefs.c:192-233, 435; ext2_fs.h:778) |
| backup superblocks | first block of groups 1, 3, 5, 7, 9, 25, 27, 49, ... (sparse_super: group 0, 1 and powers of 3, 5, 7; sparse_super2 `-E num_backup_sb`) | 1024 | recomputed | traced closefs.c:36-55, 253-271 |
| backup superblock content | same as the primary except `s_block_group_nr = group` (capped 65535) and **`s_state` has `EXT2_VALID_FS` cleared** (state 0) and `journal_needs_recovery` cleared | | | traced closefs.c:327-328, 263 |
| group descriptor table | block after the superblock (`first_data_block + 1`, i.e. block 2 for BS 1024, block 1 otherwise), `desc_blocks` blocks, backup copies after each backup superblock | 64 B per group | `bg_checksum` at desc+0x1E, `crc16` (gdt_csum) or crc32c low 16 bits over `[seed][group][desc with csum 0]` (metadata_csum) | traced csum.c:716-770; ext2_fs.h:189-214 |
| descriptor field offsets | bb 0x00, ib 0x04, it 0x08, free_blocks 0x0C, free_inodes 0x0E, used_dirs 0x10, flags 0x12, block_bitmap_csum_lo 0x18, inode_bitmap_csum_lo 0x1A, itable_unused 0x1C, checksum 0x1E, hi parts at 0x20-0x3B (bb_hi, ib_hi, it_hi, ..., itable_unused_hi 0x32, bb_csum_hi 0x38, ib_csum_hi 0x3A) | | | traced ext2_fs.h:189-214 |
| reserved GDT | the next `s_reserved_gdt_blocks` blocks after the GDT in each backup group and group 0 | | | traced alloc_sb.c:44-80 |
| block bitmap, inode bitmap, inode table | flex_bg: section 4, usually all in group 0; else per group | 1 block, 1 block, `ceil(ipg*256/BS)` blocks | bitmap csums in the descriptor (lo16 + hi16) when metadata_csum | traced (bitmap content and csum computation **assumed**: rw_bitmaps.c not read) |
| inode N | `group = (N-1)/ipg`, offset `inode_table(group)*BS + ((N-1) % ipg) * 256` | 256 | `i_checksum_lo` 0x7C, `i_checksum_hi` 0x82 (needs `i_extra_isize >= 4`), crc32c(seed, ino, generation, inode) | traced csum.c:700-714; ext2_fs.h:452-504 |
| `i_block` | inode + 0x28, 60 bytes | | | traced ext2_fs.h:472 |
| extent header in `i_block` | inode + 0x28: magic 0xF30A (bytes 0A F3), `eh_entries` +2, `eh_max` +4 = 4, `eh_depth` +6 = 0, `eh_generation` +8; first extent at +12: `ee_block` +0, `ee_len` +4, `ee_start_hi` +6, `ee_start_lo` +8 | 12 + 4*12 | none in inode | traced extent.c:250-263, 855-870 |
| `i_extra_isize` | 32; `i_crtime` = now | | | traced inode.c:1065-1069 |
| journal superblock | logical block 0 of the journal | BS | none (jbd2 v2 csum off) | traced mkjournal.c:46-84, 333-337 |

Superblock values common to all ext4-profile bases (traced): `s_rev_level 1`, `s_first_ino 11`, `s_inode_size 256`, `s_min_extra_isize` and
`s_want_extra_isize` 32 (initialize.c:215-219), `s_state 1`, `s_errors 1` (continue; profile `errors`/`-e`), `s_max_mnt_count -1`,
`s_def_hash_version 1` (half_md4), `s_log_groups_per_flex 4`, `s_checksum_type 1`, `s_creator_os 0` (Linux), `s_flags` signed-hash
bit 0x1 or unsigned 0x2 **by the platform's `char` signedness** (initialize.c:577-582, x86 signed), `s_default_mount_opts 0xC`
(acl|user_xattr, assumed values of the constants), `s_desc_size 64`, `s_kbytes_written` nonzero (mke2fs.c:3360-3366), `s_jnl_backup_type 1`,
`s_overhead_clusters` = used clusters after table allocation + journal blocks + first-data cluster (mke2fs.c:3549-3556, 3668, 3714-3716),
`s_checksum_seed = crc32c(~0, uuid)` with metadata_csum_seed (mke2fs.c:3393-3395; 0x270), `s_lpf_ino` 0 (never set).

### 12.2 Worked geometry G2 (`-t ext4 -b 4096`, 64 MiB; derived from the traced rules)

| Quantity | Value | Derivation |
|---|---|---|
| blocks / groups | 16384 / 1 | size arg in 4096 units; bpg 32768 |
| inode ratio, inodes | 4096 (`small`), 16384 | mke2fs.c:2503-2510, 2877; itable 1024 blocks, ipg 16384 |
| reserved GDT | 7 | `max_blocks 16777216`, `rsv_groups 512`, `ceil(512/64) - 1` |
| r_blocks | 819 | `5.0*16384/100` truncated |
| block 0 | superblock at byte 1024 | |
| block 1 | GDT (1 block; descriptor 0 at byte 4096) | |
| blocks 2-8 | reserved GDT | |
| block 9 | block bitmap | first free after reserved GDT |
| block 25 | inode bitmap | `table_offset` 16 (one-group last flex group) |
| blocks 41-1064 | inode table (inode N at `41*4096 + (N-1)*256`; root inode 2 at byte 168192) | |
| blocks 10-24, 26-40 | free holes (first-fit fills them) | |
| block 10 | root directory (1 block, 1 extent) | first free |
| blocks 11-14 | lost+found (4 blocks, one extent of 4) | section 8 |
| block 1065 | resize inode dind block | goal 1034 lands in the table, first free = 1065 |
| journal | 1024 blocks (4 MiB), inode 8, 3 extents: 15-24 (10), 26-40 (15), 1066-2064 (999), `s_jnl_blocks` mirrors them | mkjournal goal 0, any-length runs (section 5) -- **derived; `fallocate` helper not followed line by line: unobserved** |
| quota inodes 3, 4 | file 6144 bytes, 2 blocks (1 extent of 2); `i_blocks 16` | after the journal |
| orphan file inode 12 | 32 blocks, `i_size 131072` | after the quota files |
| file length | 67108864 bytes | tail zeroing |

G2 free-space accounting, bitmap padding, `bg_itable_unused` (assumed `ipg - 12` before orphan etc. then updated by `ext2fs_inode_alloc_stats2`),
`bg_flags` (INODE_UNINIT cleared by first inode allocation in the group, BLOCK_UNINIT cleared by table allocation, INODE_ZEROED absent with
lazy_itable_init) are **assumed**: rw_bitmaps.c, alloc_stats and csum bitmap code were not read.

### 12.3 Worked geometry G1 (`-t ext4`, 64 MiB, BS 1024)

| Quantity | Value | Derivation |
|---|---|---|
| blocks / first data block / groups | 65536 / 1 / 8 (bpg 8192, last group 8191 blocks) | initialize.c:181, 294 |
| inodes | 16384 (ratio 4096), ipg 2048, itable 512 blocks/group | |
| reserved GDT | 256 (capped at BS/4) | `max_blocks 67108864`, `rsv_groups 8192`, `512 - 1 = 511 -> 256` |
| flex table_offset | 8 (last flex group with 8 groups) | alloc_tables.c:126-139 |
| block 1 / 2 / 3-258 | superblock / GDT / reserved GDT | |
| blocks 259-266 | block bitmaps of groups 0..7 | first free |
| blocks 267-274 | inode bitmaps | `bb + 8` |
| blocks 275-4370 | inode tables (512 blocks each) | |
| block 4371 | root directory | first free |
| blocks 4372-4383 | lost+found, 12 blocks | |
| block 4384 | resize inode dind (goal 772 inside tables) | |
| journal | 4096 blocks starting at 16385 (group 2 start = 1 + 2*8192), 1 extent | midpoint group 2 (ties keep lowest), mkjournal.c:248-272 |
| quota file | 6 blocks of 1024, 1 extent | |
| orphan file | inode 12, 32 blocks | |
| file length | 67108864 | |

### 12.4 Per `base_layout` line

**fresh image** (EXT4-VAL-EXTENT-005/6050/934/944/956/983, a removed case/4261/667/668/688/707/743): the layout is whatever the options in the
edit give; for the records that name no options use G1 or G2 above with the profile defaults of the build. `traced` for formulas.

**EXT4-VAL-DIR-004** (`mke2fs -O filetype`, then mount + files; used by EXT4-VAL-EXTENT-035/018): as written the command is a **bare
`mke2fs`** with no `-t`: fs_type `ext2` (section 1). Layout: features sparse_super,large_file,filetype,resize_inode,dir_index,ext_attr
only; **no extents, no journal, no flex_bg, no metadata_csum**; 128 or 256-byte inodes: `[defaults] inode_size 256` applies to every type
(mke2fs.conf.in:6), `blocksize` and ratio by size type; root and lost+found are block-mapped (`i_block[0]` = the dir block). Files the
kernel makes afterwards on a mounted ext2-profile fs are block-mapped (no `extents` feature, unless the kernel mounts it through
the ext4 driver, which then creates extents only if the feature is on). The extent-header edits of the two users (INV-EXTENTS-017/018) need
`-t ext4` or `-O extent` explicitly; with `-t ext4` the base is G1/G2 plus the mounted files. Group descriptors are 32 bytes (no 64bit),
no checksums (no csum feature unless `uninit_bg`/`metadata_csum` is added). traced.

**EXT4-VAL-JOURNAL-021** (`mke2fs -O has_journal,extent`, `mkfs.ext4` named in how; used by EXT4-INV-EXTENTS-023): with the program name
`mkfs.ext4` the ext4 profile applies (G1/G2 form: journal inode 8, extents, csum, 64bit). With `mke2fs -O has_journal,extent` (program
`mke2fs`) it is an **ext2 profile plus journal and extents**: no 64bit/flex_bg/metadata_csum/huge_file/dir_nlink/extra_isize
and no orphan file; journal size by the default table; inodes 256 bytes. Journal inode 8 extent-mapped at goal = midpoint group. traced.

**EXT4-QUOTA-001** (`mke2fs -t ext4 -O quota`; used by INV-QUOTA-001/3452/4001/8160/8260, QUOTA-010/690/693): G1 or G2 plus
quota inodes 3 (usr) and 4 (grp) as in section 6 (inode 3 at `itable + 512`, inode 4 at `itable + 768`; each: mode 0100600, flags 0x80010,
links 1, size 6144, `i_block` extent header with one extent of `ceil(6144/BS)` blocks); `s_usr_quota_inum 3` (0x240), `s_grp_quota_inum 4`
(0x244), `s_prj_quota_inum 0` (0x26C), `s_orphan_file_inum 12` (0x280). User file: header `11 1F C0 D9 | 01 00 00 00`, info
`604800, 604800, 0, 6, 0, 5`, one entry id 0, `curinodes 2`, `curspace = root + lost+found bytes` at file offset 5136 (entry) (G2: 4096 + 16384 =
20480; G1: 1024 + 12288 = 13312), limits 0. Group file likewise with magic `27 19 C0 D9`. traced/derived. Other writers in these
`base_build` lines (tune2fs, e2fsck, ext4 driver) are outside this trace.

**EXT4-QUOTA-001** (`-I 256 -O quota,project` without `-E quotatype`; used by EXT4-VAL-INODE-027): as QUOTA-001 plus the project quota
inode **12** (`ext2fs_new_inode`), `s_prj_quota_inum 12`, file magic `14 3F C0 D9`; the orphan file moves to inode **13**; project dquot id 0 has the
same numbers (the project id of root/lost+found is 0, `i_extra_isize 32` includes `i_projid`). Feature `project` set (0x2000 ro_compat is
named, value assumed). traced.

**EXT4-QUOTA-001** (`-t ext4 -O quota,extent`): identical to QUOTA-001 because the ext4 profile already has `extent`. traced.

**a removed case** (several uid/gid files on a mounted quota volume; used by EXT4-INV-QUOTA-003): the mke2fs part is QUOTA-001; the kernel
updates the files afterwards. This trace stops at the mke2fs image: ids above 0 appear only after mounting (or after `e2fsck`). unobserved.

## 13. Traps (guards or defaults a build from intent would miss)

1. Bare `mke2fs` is **ext2** (no `[defaults] fs_type`, mke2fs.c:1465-1471; mke2fs.conf.in): any record whose how says "default features"/"ext4
   default" needs `-t ext4` or `mkfs.ext4` (EXT4-VAL-DIR-004, EXT4-GRD-JOURNAL-054 bases, EXTENTS-651).
2. Images < 512 MiB default to **1024-byte blocks** and inode ratio 4096 (`small`); < 3 MiB: `floppy`. Every record that says BS 4096 must pass `-b 4096`.
3. `-t ext4 -O ...,^extent` **aborts** (64bit needs extents, mke2fs.c:2459-2465): EXT4-QUOTA-001 needs `^64bit` too.
4. `-b` > 4096 needs `-F` (non-interactive) and images with fewer than 2048 blocks get **no journal and no orphan file** (mkjournal.c:359-362,
   mke2fs.c:3675-3680): 64 MiB with BS 32768/65536 is 2048/1024 blocks; a removed case at 65536 has no journal.
5. Quota files do not include `-d` files and are written before them; a removed case/024/025 style "ids with several owners" cannot come from
   `mke2fs -d` alone (needs mount, `e2fsck`, or `quotacheck`-style rewrite by another writer).
6. Quota file i_size is **6144** (6 tree blocks) for the single id-0 dquot, not 5120 (a removed case text); `dqi_blocks 6`; at BS 4096 it is
   2 fs blocks, at 65536 one. A zero-usage dquot would be deleted and not written.
7. `-E quotatype=...` without `-O quota` makes no quota file; `quotatype=prj` alone turns on the `project` feature and forces 256-byte inodes.
   `-O project` alone makes no quota inode.
8. `project` quota inode is the first free inode (12), so the orphan file inode moves to 13; both are > `s_first_ino`, which is why they are
   counted/uncounted differently (mkquota.c:510-513).
9. `-d` makes holes only from all-zero **blocks of content**; the sparse/dense state of the host file is irrelevant; no unwritten
   extents and no `punch` ever; extents never exceed 32767 blocks; leaves end with `L-1` entries after a split at end-of-file, so
   thresholds in EXT4-VAL-EXTENT-003..007/011 shift by a few extents and the first-leaf-full-plus-one case (011) comes out as `L-1` + 2.
10. `-d` sets uid/gid/mode/times from the host after writing, does not copy EXTENTS_FL, makes linear dirs only (no htree), appends
   dirents (`LINK_APPEND`), treats a regular-file argument as a tar archive, and needs a POSIX host (`chdir`, `scandir`, `lstat`).
11. Extent files with `inline_data`: `-d` files start inline and expand on write; with `inline_data` lost+found is created inline then expanded;
   the root never is.
12. `lazy_itable_init` is on by default: inode tables are not zeroed and `INODE_ZEROED` is clear, so reuse of a dirty image file gives garbage
   inodes (use a new file, `-E lazy_itable_init=0`, or `assume_storage_prezeroed`); mke2fs never truncates an existing file.
13. ext4 profile enables `orphan_file` and `metadata_csum_seed` by default: an inode (12/13) and 32+ blocks are used, `s_checksum_seed` is set,
    and they are cleared silently when `^has_journal` / `^metadata_csum` (mke2fs.c:2286-2296). The default orphan size has a macro precedence slip
    for >= 128Ki blocks (orphan.c:224-234); under that size it is 32 blocks.
14. Backup superblocks carry `s_state = 0` and `s_block_group_nr`; a field edit of the primary does not touch them; descriptor copies follow
    each backup superblock (closefs.c:390-413); sparse_super leaves only groups 0, 1, 3, 5, 7, 9, 25, 27, 49...
15. flex_bg leaves 15 free blocks between bitmaps and table when there is one group; first-fit data (root, lost+found, journal pieces) fills them,
    so inode-table adjacent blocks are not "after the table" (section 4, 12.2).
16. A journal made on a small flex_bg image can be 2-3 extents (any-length runs), so "journal is one extent" is false on G2-type images.
17. 64bit > 2^32 blocks: resize_inode cleared, inode count capped at 2^32-1, inode_ratio from `big`/`huge`; the image is a sparse file of full length
    (tail zeroing by `ftruncate`); EXTENTS-015/016 need `-O 64bit,extent` and an explicit size (not an existing smaller file).
18. Record `era` entries (`older:mke2fs v1.41.14`, `v1.42.4`, `v1.46.3`) cannot be traced here: only v1.47.4 was read. Known from the v1.47.4
    code: root and lost+found are extent-mapped when the feature is on (mkdir.c:113), contrary to the v1.41 text in EXT4-VAL-EXTENT-001; the
    project-quota inode creation is in `quota_file_create` (quotaio.c:324-330); whether v1.46.3 differs is **unobserved**.

## 14. Coverage of the inputs

| Input group | Section |
|---|---|
| EXT4-VAL-INODE-006..026 (`-d`, `-O extent`, 64bit) | 9, 10, 4, 3 |
| EXT4-VAL-EXTENT-001 (older mke2fs) | 13.18 |
| EXT4-QUOTA-001/002/004/005/006/008/009/016/017/018/019/020/022/024/025/027/034/667/685/660/015 | 6, 7, 10, 13 |
| base_layout lines | 12.4 |
| recipe lines | none in the inputs |

Source files not in the tree and needed for full closure: `lib/ext2fs/rw_bitmaps.c`, `lib/ext2fs/alloc_stats.c` (bitmap content, `bg_itable_unused`,
BG flags), `lib/ext2fs/extent.c` `ext2fs_extent_block_csum_set` area (csum offsets), `lib/ext2fs/csum.c` bitmap/dir/inode csum bodies. All present in
the e2fsprogs tree; named here because they were not read (marked assumed above).

<!-- trace round 2026-12-11 -->
# Trace round (whole catalog), 2026-12-11

<!-- Appended to catalog/ext4/traces/mke2fs.md. e2fsprogs v1.47.4 only. Pointers `path:line symbol`, paths relative to the source root. -->
<!-- Marks: traced = followed in the code; traced (computed) = arithmetic on traced rules, not run; unobserved = runtime / host / kernel / build config, code does not settle it. -->
<!-- Section numbers continue the existing file (it ends at 14). `BS` block size, `D` descriptor blocks, `R` reserved GDT blocks, `ipg` inodes per group, `N` groups. -->

## 15. Command-line front end: options the existing trace does not cover

Parse order (traced): `getopt` string `b:cd:e:g:i:jl:m:no:qr:s:t:vC:DE:FG:I:J:KL:M:N:O:R:ST:U:Vz:` (misc/mke2fs.c:1816-1817). `-E` and `-O` are queued/concatenated and applied later; `-s` and `-r` (other than `-r 1`) exit(1) (:2014-2039).

| Option | Effect / guard (traced) | Pointer |
|---|---|---|
| `-r N` | `N != 1` -> "the -r option has been removed", exit(1); `N > 1` -> `EXT2_ET_REV_TOO_HIGH` exit(1). Revision 0 is only reachable by `-E revision=0`. A record that says `-r 0` (EXT4-VAL-SUPER-017 `mke2fs:-r=0`) cannot be built that way | :2014-2034 |
| `-E revision=R` | parsed after features were applied (:2683 vs :2246): with `R=0`: any `-O` -> exit(1) (:2688-2693); `-j`/`-J` -> exit(1) (:2694-2698); then all three feature words and `s_default_mount_opts` are zeroed (:2704-2706); `ext2fs_initialize` writes `s_first_ino 11`, `s_inode_size 128`, no `s_min/want_extra_isize` (initialize.c:221-224). `fs_param.s_desc_size` was already set to 64 at :2587 if 64bit was in the profile, so `mkfs.ext4 -E revision=0` still writes `s_desc_size = 64` (field only; no 64bit feature). `R > 1` exit(1) | :1059-1076, 2687-2707; initialize.c:302-304 |
| `-t X` / `-T Y` | `-t`/`-T` once each (else exit(1)). `-T Y` **replaces the size type** (`usage_types` default is the size type, :1501-1502): a name not defined in the profile only prints a warning and is skipped (:1523-1527), so `-T foo` removes `small`/`floppy` and the build gets blocksize 4096 / ratio 16384 regardless of size. `-T` is a usage type, not a timestamp | :2043-2058, 1501-1533 |
| `-o OS` | `creator_os`: digit, `linux`, `GNU`/`hurd`, `freebsd`, `lites`, else exit(1). `s_creator_os` written after `ext2fs_initialize` (which wrote Linux 0) | :829-844, 3447-3450 |
| `-o hurd` (or `GNU`) | `parse_fs_type`: with no `-t`, `ext_type = ext2` **whatever the program name** (:1444-1445), and the type `hurd` is appended last (:1536-1537): profile `hurd` = blocksize 4096, inode_size 128, warn_y2038_dates 0 (mke2fs.conf.in:41-45); `get_int_from_profile` takes the last type, so blocksize 4096 beats `small`'s 1024, while `inode_ratio` still comes from `small` (4096). After the profile features: `filetype`, `huge_file`, `metadata_csum`, `ea_inode`, `casefold` are cleared (:2272-2278); then `-O` re-adding any of the first four -> exit(1) (:2302-2323); `s_creator_os = 1`; `filetype` cleared again at :3456-3457. `default_mntopts acl,user_xattr` is **not** masked. With `-t ext4 -o hurd` the ext4 profile applies, then the mask. Hurd-specific inode fields (translator, mode_high) are not written by mke2fs: grep of lib/ext2fs finds `EXT2_OS_HURD` only in block.c:383 and swapfs.c | :1424-1539, 2272-2323, 3456 |
| `-e continue|remount-ro|panic` | `s_errors` 1/2/3; any other value -> usage exit(1). Profile key `errors` is read first, `-e` overrides (set_error_behavior); a bad profile value -> usage exit(1). Default 1 (`EXT2_ERRORS_DEFAULT`) | :1864-1877, 3172-3202; ext2_fs.h:595-598 |
| `-U X` | `clear`/`null` -> all-zero UUID; `time` -> time UUID; `random` -> random; else `uuid_parse`, failure exit(1). No `-U`: random. `s_checksum_seed` (only with csum_seed) and the csum seed are derived **after** the UUID is set, so a zero UUID gives `crc32c(~0, 16 zero bytes)` | :3377-3397; csum.c:33-41 |
| `-L label` | longer than 16 -> truncated at 16 with a warning (:1962-1966); written with `strncpy(.., 16)`: exactly 16 bytes leaves **no NUL** (:3462-3467). Bytes are copied verbatim (no encoding check) | |
| `-M dir` | `s_last_mounted` 64 bytes via `strncpy`, no warning, silently cut at 64, no NUL when 64 | :3472-3477 |
| `-m P` | float 0..50 else exit(1); `r_blocks = P * blocks / 100.0` truncated (:2898). Profile `reserved_ratio` (default 5.0) when absent. `ext2fs_initialize` refuses `r_blocks >= blocks` (initialize.c:275-278) and recomputes it from the ratio when the last short group is dropped (:464-467) | :1968-1977, 2439-2449 |
| `-N N` | `s_inodes_count = N` before rounding; `ext2fs_initialize` rounds per group: `ipg = ceil(N/groups)`, itable blocks `ceil(ipg*isize/BS)`, `ipg = blocks*BS/isize`, minimum 8, `&= ~7`, then grows `ipg += 8` until `inodes_count >= first_ino + 1 = 12` (initialize.c:341-385). `-N 1` gives 8 inodes/group (BS 1024, 256-byte inodes: itable 2 blocks, 64 inodes at 8 groups) or 16/group at BS 4096 | :1984-1991, 2877; initialize.c:323-385 |
| `-i N` | 1024 <= N <= 64 MiB else exit(1); **not** clamped up to BS or cluster (only the profile ratio is, :2503-2510); `n*isize >= blocks*BS` -> exit(1) (:2880-2893) | :1914-1924 |
| `-F` | needed only to pass `proceed_question` (block size > host page size without `/sys/fs/ext4/features/blocksize_gt_pagesize`; mounted/busy needs `-F -F`). Not needed for files otherwise | :2591-2602; util.c:140-158 |
| `-q`, `-v`, `-V`, `-D`, `-z`, `-K` | output / O_DIRECT / undo file / `-K` = `-E nodiscard`; no on-disk effect except `-z`/undo, which also disables the discard path (:3344) | |
| `-n` | stops after `show_stats` (`exit(0)`, :3494-3495): nothing written, but a missing file is still created by `ext2fs_open_file(O_CREAT)` at :2172 when a size is given | |
| `-S` | superblock-only: no root/lost+found/resize/journal inode/MMP; group tables are still *allocated in memory* and descriptors rewritten; `s_state |= EXT2_ERROR_FS` (:3577); `INODE/BB dirty` cleared so bitmaps are not written; `bg_itable_unused = 0` in every group when group csums are on; `s_journal_inum = 8` set without a journal (:3671); no `s_overhead_clusters` | :3571-3588, 3669-3672, 3699-3716 |
| `-c`, `-l file` | `-c` runs `badblocks` through `popen` (host program); `-l` reads block numbers (one per line, out-of-range ignored with a message). Blocks in the primary sb/GDT area (`first_data_block .. first_data_block+1+D`) -> exit(1); backup-sb/GDT bad blocks only warn and give their free count back; all listed blocks are marked used **before** `ext2fs_allocate_tables` so tables skip them; inode 1 is then built block-mapped by `ext2fs_update_bb_inode` (indirect blocks; mapping is never extents) | :214-337, 3503-3507; bb_inode.c:90-146 |
| `-d src` | section 9 + section 22. A regular file is a tarball (libarchive), `-` is a stdin tarball | create_inode.c:1219-1240 |

Feature editing (`-O`): `e2p_edit_feature2` (lib/e2p/feature.c:321-400) splits on blanks and commas; `none`/`clear` zero **all three** words (also the profile's); names are matched case-insensitively; both setting and clearing a feature that is not in `ok_features` fails the whole call (`clear_ok_array = ok_array`, :331-332, :375-377) -> "Invalid filesystem option set", exit(1). Names: `uninit_bg` and `uninit_groups` are the only names of `GDT_CSUM` (there is no `gdt_csum`); the large-directory name is **`large_dir`** (feature.c:115), `largedir` is rejected; `extent` and `extents` both exist. Not in `ok_features`, so refused: `dir_prealloc`, `imagic_inodes`, `lazy_bg`, `exclude_bitmap`, `snapshot`, `replica`, `readonly`, `shared_blocks`, `orphan_present`, `compression`, `dirdata`, `recover`/`needs_recovery`. `-O` is applied **after** profile features and the Hurd mask, and `default_features` from the profile is applied only when **no** `-O` was given (:2279-2280). The `-O` string is applied at :2290-2291; the silent drops (orphan_file without journal, csum_seed without metadata_csum) run right after (:2293-2296) and see the journal state **before** `-J`/`-j` can add one (:2436-2437): `-O ^has_journal -J size=64` creates a journal and no orphan file. All traced.

Environment (traced): `MKE2FS_CONFIG` (profile path, :1772), `MKE2FS_FIRST_META_BG` (only if `meta_bg`, :2477-2479), `MKE2FS_DEVICE_SECTSIZE` / `MKE2FS_DEVICE_PHYS_SECTSIZE` (:2339-2344; `blocksize < lsector_size` -> EINVAL exit(1), :2365-2369), `MKE2FS_SYNC`, `MKE2FS_SKIP_CHECK_MSG` (message only), `SOURCE_DATE_EPOCH` / `E2FSPROGS_FAKE_TIME` (initialize.c:128-136). `SOURCE_DATE_EPOCH` also sets `EXT2_FLAG2_USE_FAKE_TIME`; `E2FSPROGS_FAKE_TIME` sets only `fs->now`. `ext2fsP_get_time` returns `fs->now` in both cases (ext2fsP.h:29-34), but only the first makes `-d` clamp host times to `fs->now` (create_inode.c:115-120). The MMP block time is `gettimeofday` (mmp.c:133), never the fake time.

Time fields (traced): superblock times go through `ext2fs_set_tstamp` = `lo = sec & 0xffffffff`, `hi = (sec >> 32) & 3` (ext2fs.h:635-654), so `E2FSPROGS_FAKE_TIME=4294967296` gives `s_mkfs_time = 0`, `s_mkfs_time_hi = 1` and the same for `s_lastcheck`, `s_wtime` (a removed case). Inode times in every mke2fs path that passes a `struct ext2_inode` go through `ext2fs_inode_xtime_set` whose small-inode branch is `clamp(sec, INT32_MIN, INT32_MAX)` (ext2fs.h:626): after 2038 they are stored as `0x7fffffff` and no `*_extra` field is written. `i_crtime` is the 32-bit `(__u32) t` of `ext2fs_write_new_inode` (inode.c:1068-1069), `i_crtime_extra` stays 0. (The large-inode branch of the same macro masks with `0xfffffff`, 28 bits, ext2fs.h:622; no path read here passes a large-inode pointer: lead.)

## 16. Profile, device and discard facts that change the bytes

| Fact | Detail (traced) | Pointer |
|---|---|---|
| Existing file vs new file (**INODE_ZEROED**) | A file that exists with size > 0 has `dev_size > 0`; with `discard` default 1 (profile key `discard`, `-E nodiscard`) mke2fs punches the whole `[0, blocks)` range (`fallocate(PUNCH_HOLE|KEEP_SIZE)`, unix_io.c:1559-1572). A regular file gets `CHANNEL_FLAGS_DISCARD_ZEROES` (unix_io.c:966-968), so mke2fs sets `lazy_itable_init = 1`, `itable_zeroed = 1`; `write_inode_tables` then sets `EXT2_BG_INODE_ZEROED` in **every** group and writes no zeros. A file mke2fs creates itself (size argument, file absent: `dev_size = 0`, :2177) skips the discard and, with lazy init, leaves `INODE_ZEROED` clear. Same file name, two different `bg_flags`. `-E assume_storage_prezeroed` forces the first outcome | mke2fs.c:2172-2182, 3331-3355, 417-426 |
| Discard on a file the host FS cannot punch | `EOPNOTSUPP` -> `CHANNEL_FLAGS_NODISCARD`, returns `EXT2_ET_UNIMPLEMENTED`, mke2fs goes on as the non-discard path | unix_io.c:1573-1576; mke2fs.c:3345 | 
| `INODE_ZEROED` without group checksums | set whenever `!lazy_flag || itable_zeroed`, even if `ext2fs_has_group_desc_csum` is false (the flag is set, `ext2fs_group_desc_csum_set` is a no-op). So `^uninit_bg,^metadata_csum -E lazy_itable_init=0` has `bg_flags = 0x4` in every group | mke2fs.c:422-426; csum.c:796-799 |
| Zeroing a regular file | `ext2fs_zero_blocks2` first tries `io_channel_zeroout`: a regular file is **extended with `ftruncate`** to `(block+count)*BS + offset` then `fallocate(ZERO_RANGE)` / punch (unix_io.c:1615-1664). The tail zeroing (`[blocks & ~(rsv-1) - rsv, blocks)`, rsv = 65536/BS blocks) therefore fixes the file length to `blocks*BS (+offset)` on a fresh file | mke2fs.c:3590-3610 |
| Lazy tables | with lazy init each group's table gets `ceil((ipg - itable_unused)*isize / BS)` blocks zeroed **at that moment** (before root/lost+found exist): group 0 `itable_unused = ipg - 11` (the 11 reserved inodes are charged to group 0 first, initialize.c:531-561) so `ceil(11*isize/BS)` blocks (256-byte inodes: 3 at BS 1024, 1 at BS 4096); groups >= 1: 0 blocks. Reserved inodes with `metadata_csum` are rewritten with real checksums (below) | mke2fs.c:417-421, 471-473 |
| `lazy_journal_init`, `lazy_itable_init`, `discard`, `packed_meta_blocks`, `num_backup_sb`, `journal_location`, `cluster_size`, `encoding`, `encoding_flags`, `hash_alg`, `flex_bg_size`, `inode_size`, `inode_ratio`, `reserved_ratio`, `blocksize`, `auto_64-bit_support`, `errors`, `set_raid_stride/stripe`, `enable_periodic_fsck`, `warn_y2038_dates`, `force_undo`, `options` | profile keys read by mke2fs, each through `get_*_from_profile` (types resolved last-wins for strings, forward-overriding for ints) | mke2fs.c:2441, 2482, 2504, 2578, 2615-2644, 2647-2669, 2734, 2802-2805, 2849, 2935, 3177, 3402, 3430 |
| `hash_alg` is **not** an `-E` option | `s_def_hash_version` comes only from profile key `hash_alg` (default `half_md4`): `e2p_string2hash` knows `legacy` 0, `half_md4` 1, `tea` 2 and `HASHALG_<0..255>`; an unknown string silently becomes `half_md4` (mke2fs.c:3402-3407; lib/e2p/hashstr.c). `-E hash_alg=...` (EXT4-VAL-HTREE-019) is an unknown extended option -> usage, exit(1) (:1200-1235). The value is written whether or not `dir_index` is on. Needs `MKE2FS_CONFIG` to build | |
| `s_hash_seed` | random UUID unless `-E hash_seed=<uuid>` (a non-zero parsed seed is copied, :3409-3414); written regardless of `dir_index` | |
| `s_flags` | `EXT2_FLAGS_SIGNED_HASH` (1) or `UNSIGNED_HASH` (2) by host `char` signedness (initialize.c:577-582); `-E test_fs` ORs `0x4` (:1077-1078, 3357-3358) | |
| `s_kbytes_written` | set to 1 only when one of flex_bg, huge_file, gdt_csum, dir_nlink, metadata_csum, extra_isize is on (:3360-3366); at close it grows by `bytes_written>>10 + (desc_blocks+1)/(BS/1024)` only if it was non-zero (closefs.c:496-507): **0 on a plain ext2-profile image**, a host-dependent non-constant otherwise | |
| `s_max_mnt_count` | -1 unless profile `enable_periodic_fsck`, then `20 + (sum of uuid bytes) % 20` plus `s_checkinterval = 180 d` | :3430-3442 |
| `s_encrypt_algos` | with `encrypt`: `[0] = 1` (AES_256_XTS), `[1] = 4` (AES_256_CTS) at 0x254-0x255; `s_encrypt_pw_salt` stays zero | :3481-3486; ext2_fs.h:611,614 |
| `s_encoding` / `s_encoding_flags` | with `casefold`: profile `encoding` (default `utf8`) and `encoding_flags`, then `-E encoding[=..]` and `-E encoding_flags=strict`. `utf8` and `utf8-12.1` are both magic 1; default flags 0, `strict` = `EXT4_ENC_STRICT_MODE_FL`; `no`-prefix clears. `-E encoding=X` **sets the casefold feature itself**; `-E encoding_flags` without casefold -> exit(1) (:1254-1258). `-t hurd`-style mask clears casefold | :1165-1184, 1242-1259, 2646-2671; lib/e2p/encoding.c |
| root and lost+found are never casefolded | `create_root_dir` and `create_lost_and_found` call `ext2fs_mkdir(.., flags 0)`; no `EXT4_CASEFOLD_FL` on them. A casefolded directory on a mke2fs image comes only from `-d` copying a host `+F` directory | mke2fs.c:482, 559; mkdir.c:120 |

## 17. Guards and layout rules for `-O` features not covered before

| Feature / option | Guards (condition -> effect) | Writes / layout (traced unless marked) | Pointer |
|---|---|---|---|
| `uninit_bg` (alias `uninit_groups`) | on the ext4 profile `metadata_csum` is already on, so `-O uninit_bg` is **a no-op** (`gdt_csum` cleared, :2742-2744); `-O ^uninit_bg` is also a no-op there. Real gdt_csum needs `-O uninit_bg,^metadata_csum` (EXT4-VAL-GROUP-004/4001 pattern); no group checksum at all needs `^uninit_bg,^metadata_csum` (EXT4-VAL-CSUM-001) | gdt_csum: `bg_checksum` = crc16 over `uuid`, `group` (le32), desc bytes `[0,0x1E)` and `[0x20, desc_size)`; with 64bit that includes the 64-byte tail. Flags written by `ext2fs_initialize` for csum groups: `INODE_UNINIT` in all groups; `BLOCK_UNINIT` in every group except the last whose `numblocks == 0` where `numblocks` = blocks used by sb + GDT + reserved GDT **at that point** (so groups without a backup are `BLOCK_UNINIT` even when they will hold bitmaps and tables on non-flex layouts); `bg_itable_unused = ipg` (group 0: `ipg - 11`). Later: any block allocation in a group clears its `BLOCK_UNINIT` (alloc_stats.c:78, 144; flex table allocation, alloc_tables.c:161, 194, 244), any inode allocation clears `INODE_UNINIT` and, when `ino >= first_unused`, sets `itable_unused = group_end - ino` (alloc_stats.c:40-48). **mke2fs never calls `ext2fs_set_gdt_csum`** (grep: only fuse2fs, tune2fs, e2fsck), so no end-of-run recomputation | initialize.c:530-573; csum.c:716-804; alloc_stats.c |
| bitmaps on disk | `write_bitmaps`: a group with csum and `BLOCK_UNINIT` gets **no** block bitmap write (the block keeps what the file had; zero on a fresh file) and no csum update; same for `INODE_UNINIT` and the inode bitmap. Written bitmaps: buffer pre-filled `0xFF`, then `clusters_per_group/8` bytes from the bitmap (so with `bpg < 8*BS` the tail of the block is `0xFF`); the **last group** additionally has bits `nbits .. 8*BS-1` set where `nbits` = clusters left in the last group (0 means no extra forcing); inode bitmap buffer `0xFF` past `(ipg+7)/8` bytes. With metadata_csum: `bg_block_bitmap_csum` = crc32c(csum_seed, bitmap, `clusters_per_group/8` bytes) (lo16 at 0x18, hi16 at 0x38 when `desc_size >= 64`), `bg_inode_bitmap_csum` over `ipg/8` bytes (lo 0x1A, hi 0x3A) | rw_bitmaps.c:53-165; csum.c:545-619 |
| `meta_bg` | with the profile's `resize_inode` -> exit(1) ("not compatible"): **`-O meta_bg` alone always aborts on every profile that has resize_inode (all of them via base_features); it needs `-O meta_bg,^resize_inode`** (mke2fs.c:2755-2762). Also auto-enabled by `ext2fs_initialize` when `R + D > bpg*3/4` (resize_inode cleared, `s_reserved_gdt_blocks = 0`, initialize.c:401-407). `s_first_meta_bg` = 0 unless `MKE2FS_FIRST_META_BG=n` (:2477-2479) | per group `g`: `meta = g / dpb` (`dpb = BS/desc_size`); if `meta < s_first_meta_bg` the old layout (sb + D + R blocks) in groups with a backup; otherwise only groups with `g % dpb` in `{0, 1, dpb-1}` carry **one** descriptor block `meta`, at `group_start + has_super` (right after the superblock, or at the first block when the group has none) (closefs.c:100-118). Written in `ext2fs_flush2` once per such group from `group_ptr + meta*BS` (closefs.c:405-412). Primary descriptor block 0 at `fd + 1`. Groups with an sb but outside `{0,1,dpb-1}` carry a superblock copy and **no** descriptor copy. Overhead counted `+1` not `+D` (initialize.c:418-421) | closefs.c:71-130, 370-413; alloc_sb.c:54-80 |
| `sparse_super` / `sparse_super2` | `^sparse_super` with `resize_inode` -> exit(1) ("reserved online resize blocks not supported on non-sparse filesystem", :2775-2781): needs `^resize_inode` too. Without sparse_super every group has sb + GDT (`ext2fs_bg_has_super` returns 1, closefs.c:46). `sparse_super2` (compat 0x200): `num_backups` from profile `num_backup_sb` (default 2) or `-E num_backup_sb=0|1|2` (> 2 exit(1)); `s_backup_bgs[0] = 1` if `>= 1`, `[1] = ~0` if `>= 2`; `ext2fs_initialize` clamps both to `N-1`, sets `[1] = 0` if equal, swaps if unordered (initialize.c:479-491). With 1 group both become 0; with 2 groups `[0] = 1`, `[1] = 0`; with `N >= 3` `[0] = 1`, `[1] = N-1` | backups only at `s_backup_bgs[0/1]` (0 = none), at 0x24C/0x250; sparse_super stays set from base_features but `ext2fs_bg_has_super` tests `sparse_super2` first (closefs.c:40-45). `ext2fs_list_backups` (resize inode backup GDT list) follows `s_backup_bgs` too (res_gdt.c:35-48) | initialize.c:438-449, 479-491; mke2fs.c:2901-2906 |
| `resize_inode` / `-E resize=N` | `-E resize` needs `N > blocks`, `desc_size` must come **before** `resize` (error "'desc_size' must be before 'resize=..'" when reserved GDT already set, :885-891); `rev 0` -> exit(1). Cleared silently when `blocks > 2^32-1` with 64bit (:2385-2387). Needs `sparse_super` (guard above) and excludes `meta_bg` | `R` = per initialize: `min(ceil(rsv_groups/dpb) - D, BS/4)` with `max_blocks = min(2^32-1, blocks*1024)` (initialize.c:58-86); with `-E resize=N`: same with `N` blocks and **`rsv_gdb` capped at `BS/4`** (mke2fs.c:1038-1058). Resize inode 7: mode 0100600, links 1, `i_size = (apb^2 + apb + 12)*BS`, `i_block[13]` = dind block (goal `sb + D + R + 2 + itable blocks`, **always block-mapped**, no EXTENTS_FL), dind slot `D + k` (mod apb) points at reserved GDT block `fd + 1 + D + k`, whose slots list the backup copies at groups from `ext2fs_list_backups`; `i_blocks = 1 + (R + backups)*BS/512`; `i_ctime/atime/mtime = now` (res_gdt.c:82-249) | |
| `large_file` auto-set | `ext2fs_inode_size_set` sets `large_file` whenever a regular file gets `i_size >= 2^31` and the feature is off, `largedir` for a directory, and returns `EXT2_ET_FILE_TOO_BIG` for any other type (blknum.c:570-604). **The resize inode at BS >= 4096 has `i_size = (apb^2+apb+12)*BS` > 2^31** (apb 1024: 4,299,210,752; at BS 2048: 538,...,000 < 2^31), so `-O ^large_file -b 4096` still ends with `large_file` set unless `^resize_inode`; a `-d` file or sparse file of >= 2 GiB does the same; so does a journal of >= 2 GiB. EXT4-VAL-INODE-004/650/006 need `^resize_inode` (and no big journal) to leave it off | res_gdt.c:132-143; blknum.c:577-583; ext2fs.h:822-825 |
| `huge_file`, `dir_nlink`, `extra_isize`, `^dir_index`, `ext_attr`, `filetype` | feature bits only at format time: `^extra_isize` still writes `i_extra_isize 32` in every new large inode (inode.c:1066) and still sets `s_min/want_extra_isize 32` when inode size >= 160 (initialize.c:215-219). `^dir_index` writes no `INDEX_FL` anywhere (no code in mke2fs or lib sets `EXT2_INDEX_FL`: grep misc/{mke2fs,create_inode,util}.c and lib/ext2fs/*.c finds only the *test* in link.c:625). `^ext_attr`: `ext2fs_xattrs_open` returns `EXT2_ET_MISSING_EA_FEATURE` unless `ext_attr` or `inline_data` is on (ext_attr.c:1753-1755): `-d` silently skips xattrs, **`-E root_selinux` exits 1** (mke2fs.c:520-527). `^filetype`: dirents get type 0 (newdir.c:57-59) | |
| `mmp` | needs build `CONFIG_MMP` (else `EXT2_ET_OP_NOT_SUPPORTED`, mmp_init message and exit(1)): **unobserved** (build config). `-E mmp_update_interval=N`: `s_mmp_update_interval = N`; N = 0 -> 5; N > 300 -> `EXT2_ET_INVALID_ARGUMENT`, "Error while enabling multiple mount protection feature", exit(1) (mmp.c:260-264) | MMP block allocated by `ext2fs_alloc_block2(goal 0)` = **first free block of the whole fs after the journal** (mke2fs.c:3699 follows 3666-3697) and zeroed, then rewritten: magic `0x004D4D50` (+0), `mmp_seq = 0xFF4D4D50` clean (+4; stays clean because `ext2fs_mmp_stop` skips when `mmp_cmp` is NULL, mmp.c:405-408, never set on this path), `mmp_time` u64 = **wall clock** (+8), `mmp_nodename[64]` = hostname (+16), `mmp_bdevname[32]` = `strncpy` of the device argument as typed (+80, no NUL at 32), `mmp_check_interval u16 = max(update_interval, 5)` (+112), `mmp_checksum` (+1020) = crc32c(csum_seed, bytes 0..1019) only with metadata_csum (csum.c:43-73; the header comment "uuid+mmp_block" is not what the code does). Superblock: `s_mmp_block` (0x168, u64), `s_mmp_update_interval` (0x166, u16). The block is written for `sizeof(struct mmp_struct) = 1024` bytes, rest of the block zero. Time and host name make two runs differ | mmp.c:126-163, 197-229, 253-287; ext2_fs.h:1158-1174 |
| `encrypt`, `casefold`, `verity`, `stable_inodes`, `large_dir`, `ea_inode`, `fast_commit`, `project` | all in `ok_features`. `verity` needs extents (:2467-2473). `encrypt`: bits 0x10000 + algos (section 16). `casefold`: 0x20000 + encoding (section 16). `stable_inodes`: compat 0x800, nothing else. `large_dir`: incompat 0x4000, nothing else (and auto-set by `inode_size_set` for a directory over 4 GiB). `ea_inode`: incompat 0x400; **`ext2fs_init_csum_seed` also derives `csum_seed = crc32c(~0, uuid)` for ea_inode without metadata_csum** (csum.c:37-40), used as the EA-inode hash seed. `fast_commit`: compat 0x400, journal size section 19; **no guard requires has_journal** | |
| `journal_dev` | see section 19 | |
| `bigalloc` | extra guards: `-C` only with bigalloc (:2495-2499); `cluster < block` exit(1); `-C 1024` or smaller exit(1) at option parse (`<= EXT2_MIN_CLUSTER_SIZE`, :1843); requires extents (:2746-2753); `-g` then means clusters per group (:2796-2799) and the range check `256 <= g <= 8*BS` is applied to it as typed (:2783-2790); `s_clusters_per_group` default `BS*8` (initialize.c:252-257); `blocks_per_group = clusters*ratio`; `blocks_count` is masked down to a multiple of the ratio (initialize.c:272-273); inode ratio raised to the cluster size (:2508-2509); 1024-byte blocks: `first_data_block = 0` yet the superblock is in block 1 and **block 0 is reserved** in the bitmap (alloc_sb.c:62-64); `ext2fs_iblk_set/add` count `blocks * (BS/512) * cluster_ratio` (i_block.c:30-90), so a 1-block directory has `i_blocks = ratio * BS/512`. After journal/MMP, `fix_cluster_bg_counts` rewrites every group's free count in clusters and the superblock free count in blocks (:3108-3147, 3718-3719). Placement of data blocks inside clusters (implied cluster allocation in `ext2fs_bmap2`): **unobserved** (bmap.c cluster logic not read) | |

## 18. Group-table placement corner cases (additions to section 4)

- `-G 1` with flex_bg: `s_log_groups_per_flex = 0`; `ext2fs_allocate_group_table` tests `s_log_groups_per_flex` (not the feature) so the **non-flex path** is used, and `ext2fs_initialize` subtracts `2 + inode_blocks` per group (initialize.c:564-565). Feature flag set, layout classic. (alloc_tables.c:98-99)
- Non-flex layout with `-E stride=S` (no flex): per group `start_blk` = first free + `inode_blocks_per_group` + `(S*group) % (last_blk - start_blk + 1)`; if `start_blk >= last_blk` it falls back to the group start. The inode table is searched from the group start for a free run of `inode_blocks_per_group`, so it lands **before** the bitmaps when the gap fits (group 0: table first, then block bitmap, then inode bitmap). (alloc_tables.c:110-121, 219-222)
- Flex layout runs `flexbg_offset` per element: `size = rem_grps*elem` capped at `bpg/4`; the search starts from the previous element's end, skipping backup GDT blocks inside the run (alloc_tables.c:38-82). Order inside the first flex group: all block bitmaps, then all inode bitmaps (`F` or `table_offset` apart), then tables.
- `packed_meta_blocks`: see Corrections; `packed_allocate_tables` puts all block bitmaps, then all inode bitmaps, then tables in the lowest free blocks of the filesystem, one `ext2fs_get_free_blocks2` run per table (mke2fs.c:364-397).
- Bad-block lists (`-l`) are marked before allocation, so a table run steps over them (mke2fs.c:3503-3516).

## 19. Journal variants (`-J`, `-j`, `journal_dev`, fast commit)

| Item | Rule | Pointer |
|---|---|---|
| `-J` grammar | `size=` (MiB), `fast_commit_size=` (KiB), `location=`, `device=`, `v1_superblock`; anything else -> "Bad journal options", exit(1). `-J size` / `-j` imply `has_journal` (:2436-2437). `journal_fc_size = -1` with `-j` | util.c:162-245 |
| `-J size=N` | applied by `figure_journal_size` **only if the filesystem is not too small** (`ext2fs_get_journal_params` returned 0, i.e. `blocks >= 2048`): on a smaller image `-J size=...` is ignored, `jparams` stays zero, the journal is dropped and `has_journal` + `orphan_file` are cleared (:3675-3681). Else `journal blocks = N*1024/(BS/1024)`, fast-commit blocks `KiB*1024/BS` (only with `fast_commit`; forced 0 otherwise, util.c:289-290); total must be in `[1024, 10,240,000]` and `<= free blocks / 2` where *free blocks* is the superblock count **right after `ext2fs_initialize`** (before group tables, flex tables not yet charged), else exit(1) | util.c:267-306 |
| default fast commit | `ext2fs_get_journal_params`: `num_fc_blocks = num_journal_blocks / 64` (journal 1024 -> 16, 4096 -> 64). `jsb.s_maxlen = journal + fc` (jsb +0x10), `s_num_fc_blks = fc` (jsb +0x54, kernel-jbd.h:223-224), `s_first 1` (+0x14), `s_sequence 1` (+0x18), `s_nr_users 1` (+0x40), `s_uuid` = fs UUID (+0x30), all big-endian; inode `i_size = BS*(journal+fc)` | mkjournal.c:406-413, 67-71, 313-314 |
| `v1_superblock` | only `h_blocktype` becomes 3 (`JBD2_SUPERBLOCK_V1`) instead of 4; every other field (nr_users, first, sequence, num_fc) is still filled. Applies to the inode journal (flag passes through `journal_flags`) and to a journal device only if created with the same flag path (`create_journal_dev` passes flags 0, so the external device is always V2). `-J device=` **requires V2** (`EXT2_ET_NO_JOURNAL_SB` otherwise) | mkjournal.c:62-65, 450-453; mke2fs.c:672 |
| `-J location=B` / profile `journal_location` | `parse_num_blocks2(str, log_block_size)` -> `journal_location` (goal), used as `goal` of `ext2fs_fallocate` (mkjournal.c:324-326); `packed_meta_blocks` forces goal 0. Default `~0` = midpoint group heuristic (section 5). A goal beyond the device is not checked by mke2fs: **unobserved** (fallocate path not read here) | mke2fs.c:2632-2644, 3687 |
| `-J device=X` | `get_devname` resolves `X` (label/UUID/path); **`ext2fs_add_journal_device` refuses anything that is not a block device** (`S_ISBLK`, else `EXT2_ET_JOURNAL_NOT_BLOCK`, mke2fs exit(1)), so an image file cannot be the journal device; blocksize taken from the device (:2094-2125) unless `-b` given (then the device must match: `EXT2_ET_UNEXPECTED_BLOCK_SIZE`). Effect: the journal superblock at `journal_sb_start` (block 2 at BS 1024, block 1 otherwise) gets this fs's UUID appended to `s_users[]` and `s_nr_users + 1` (max 48 users, else `EXT2_ET_CORRUPT_JOURNAL_SB`), the fs gets `s_journal_inum = 0`, `s_journal_dev = st_rdev`, `s_journal_uuid = jsb.s_uuid` (the **journal device's own fs UUID** copied into the jsb at creation, mkjournal.c:72), `s_jnl_blocks` zero, `has_journal` set; **`s_jnl_backup_type` stays 0**. No journal blocks in this fs, no orphan-file guard change (orphan_file allowed: `fs_param` has_journal is set) | mkjournal.c:427-486; mke2fs.c:3633-3665 |
| `-O journal_dev` | features reduced to `JOURNAL_DEV` (incompat 0x8) + `metadata_csum` if it was on; compat 0, `reserved_ratio = 0`, `fs_types = ["journal"]` (:2420-2457). `ext2fs_initialize` returns right after `s_mmp_update_interval` (initialize.c:286-291): **no `s_inodes_count`, `s_inodes_per_group`, `s_free_*`, group descriptors, bitmaps or backups**; `s_blocks_count` set, `s_r_blocks_count 0`, `s_first_data_block` 1 (BS 1024) else 0, `s_first_ino 11`, `s_inode_size` from profile (256), `s_log_groups_per_flex 0`. mke2fs then zeroes **every block** of the device (1024-block steps; skipped by `lazy_journal_init`/`assume_storage_prezeroed`, :679-704) and writes the jsb at block `first_data_block + 1` (= block 2 at BS 1024, block 1 otherwise): `s_blocksize`, `s_maxlen = blocks` (or `blocks*64/65` + `blocks - that` fc blocks with fast_commit; min 1024), `s_nr_users 0`, `s_first = journal_sb_start + 1` (3 at BS 1024, 2 otherwise), `s_sequence 1`, `s_uuid` = the device's fs UUID. Device smaller than 1024 blocks -> `EXT2_ET_JOURNAL_TOO_SMALL`, exit(1). Close writes **only the primary superblock** (closefs.c:362-363); with metadata_csum its csum is set, the jsb has none | mke2fs.c:656-716, 3497-3501; mkjournal.c:46-84, 380-404 |
| inode journal contents | `i_mode 0100600`, links 1, `i_flags EXTENTS_FL` iff extents, size `BS*(journal+fc)`, `i_mtime/ctime = now`, `atime` and extra fields from `ext2fs_write_new_inode`; blocks allocated by `ext2fs_fallocate(FORCE_INIT [|ZERO_BLOCKS])` (extents **initialized**, never unwritten); jsb at logical block 0 via `ext2fs_bmap2`; `s_jnl_blocks[0..14]` = `i_block`, `[15] = i_size_high`, `[16] = i_size`, `s_jnl_backup_type = 1`. `write_journal_inode` fails with `EEXIST` if `i_blocks > 0` | mkjournal.c:277-350 |
| `^has_journal` on the ext4 profile | journal inode stays all-zero (written zero by `write_reserved_inodes`), `s_journal_inum 0`, `s_jnl_blocks` zero, `s_jnl_backup_type 0`, orphan file and its inode dropped silently, `s_overhead_clusters` has no journal | mke2fs.c:2293-2294, 3666 |

## 20. `-E` options not covered in section 11

| Option | Effect / guard | Pointer |
|---|---|---|
| `desc_size=N` / `desc-size=N` | needs 64bit (else "requires '-O 64bit'", usage exit(1)); `N` a power of two in `[64, 1024]` (`EXT2_MIN_DESC_SIZE_64BIT 64`, `EXT2_MAX_DESC_SIZE = EXT2_MIN_BLOCK_SIZE = 1024`, ext2_fs.h:281-282; test `ulong < 64 || ulong > 1024 || ulong & (ulong-1)` -> "Invalid desc_size", usage exit(1)); must precede `resize=`. `dpb = BS/N`. With 1024-byte blocks and `desc_size=1024` there is one descriptor per block. Group checksums cover all `N` bytes (csum.c:720, 744-746, 761-770); fields past byte 64 stay zero | mke2fs.c:877-907 |
| `hash_seed=<uuid>` | `uuid_parse` failure -> usage exit(1); copied to `s_hash_seed` unless all-zero | :908-920, 3409-3414 |
| `offset=N` | image data starts `N` bytes in; with an explicit size nothing else changes, otherwise `blocks -= N/BS` with a warning | :921-933, 2709-2719 |
| `mmp_update_interval=N` | section 17 | :934-947 |
| `no_copy_xattrs` | `-d` skips `llistxattr` copying, **including the root directory's own xattrs** | :948-950; create_inode.c:1242-1249 |
| `num_backup_sb=N` | section 17 | |
| `root_owner[=uid:gid]` | with no value: the **real uid/gid of the process** (:1114-1117). Applied by rewriting the root inode with `ext2fs_write_new_inode` (so atime/ctime/mtime of root keep their first values but `i_crtime` is re-evaluated only if zero) | :1095-1121, 489-518 |
| `root_perms=O` | `strtoul(arg, &p, 8)`, no validation; root `i_mode = S_IFDIR | O` (full value, bits above 0777 allowed) | :1118-1121, 507-509 |
| `root_selinux=L` | no value -> usage exit(1); `security.selinux = L` (no trailing NUL) set on inode 2 **after** its mkdir and **before** lost+found: in-inode if `ibody_free >= EXT2_EXT_ATTR_LEN(7) + pad(len)` (256-byte inodes: 88 bytes free), else EA block (128-byte inodes always: `ibody_free = 0`) allocated by `ext2fs_alloc_block2(goal = find_inode_goal)` = first free block, i.e. the block **between** root dir and lost+found | :1122-1136, 520-547; ext_attr.c:1644-1657, 502-560 |
| `quotatype`, `lazy_*`, `assume_storage_prezeroed`, `discard/nodiscard`, `test_fs`, `stride`, `stripe_width`, `packed_meta_blocks`, `resize`, `revision`, `encoding`, `encoding_flags`, `orphan_file_size`, `android_sparse` | `android_sparse` produces a container (out of scope, rules section 1). `lazy_journal_init[=0|1]`: `=0` **does not clear** an earlier flag (`journal_flags |= x ? LAZY : 0`, :1091-1092) | :1002-1199 |
| unknown token | usage with the valid list printed, exit(1). Listed names: `mmp_update_interval num_backup_sb stride stripe-width offset resize packed_meta_blocks lazy_itable_init lazy_journal_init root_owner root_perms root_selinux test_fs discard nodiscard revision encoding encoding_flags hash_seed quotatype assume_storage_prezeroed`; also accepted but not listed: `desc_size`, `no_copy_xattrs`, `orphan_file_size`, `android_sparse` | :1200-1235 |

`-E` strings are parsed **twice in order**: first every `[fs_types] options=` of the matched types, then every `-E` (:2674-2684). A `-E` token on the command line overrides an earlier profile token, and `desc_size` after `resize` fails whichever source each came from.

## 21. Orphan file: three additions (section 7 stays valid)

- **The 8 MiB clamp is the same macro slip.** `EXT4_MAX_ORPHAN_FILE_SIZE` is `8 << 20` unparenthesized; the clamp `num_blocks = EXT4_MAX_ORPHAN_FILE_SIZE / fs->blocksize` is `8 << (20 / BS)` = **8 blocks** for every BS > 20 (orphan.c:167-168; ext2fs.h:1822). The test above it, `num_blocks * BS > 8 << 20`, is correct. So `-E orphan_file_size=<more than 8 MiB>` yields an 8-block orphan file; sizes up to 8 MiB are honoured exactly (not cluster-rounded: only the *default* is rounded to a cluster, orphan.c:233).
- Default sizes by block count (derived from orphan.c:224-234): `< 131072` blocks -> 32; `131072 .. 2,097,151` -> `blocks / BS` (e.g. 262144 blocks at BS 4096 -> 64; 131072 at BS 1024 -> 128); `>= 2,097,152` -> `2 << (20/BS)` = 2.
- With **`orphan_file` forced into an ext2-profile build** (`mke2fs -O orphan_file`, no `-t ext4`): `default_orphan_file` was 0, so nothing clears it; if no journal exists -> "cannot set orphan_file feature without a journal", exit(1) (mke2fs.c:3722-3727). On the ext4 profile `-O ^has_journal,orphan_file` **silently drops** orphan_file (default flag was set, :2293-2294). Layout of the file: tail `ob_magic` at `BS-8`, `ob_checksum` at `BS-4`; per-block csum = crc32c(csum_seed, ino le32, generation le32 (0: new inode), block number le64, first `(BS-8)/4*4` bytes) (orphan.c:45-61); blocks allocated one by one with goal = previous block (new cluster only when the previous cluster is full); `i_blocks` = allocated data blocks only (extent-tree blocks, if the tree grew, are not added back by `ext2fs_iblk_set(0)` + `add(alloc_blocks)`, orphan.c:190-197).

## 22. `-d` (create_inode.c): additions to section 9

| Item | Rule (traced) | Pointer |
|---|---|---|
| order and inode numbers | `scandir` + `alphasort` = `strcoll` (create_inode.c:933-935); mke2fs sets only `LC_MESSAGES` and `LC_CTYPE` (mke2fs.c:3224-3225), so collation is the C locale = byte order. Depth-first pre-order: a directory's children are created before the next sibling. Inodes come from `ext2fs_new_inode(parent, ...)` = first free from the parent's group; on a fresh ext4-profile image the first `-d` inode is **13** (orphan file took 12; 14 with a project-quota inode; 12 without orphan file) because the orphan file and quota files are created **before** `populate_fs3` (mke2fs.c:3720-3756) | create_inode.c:938-1187 |
| root | root's own xattrs are copied (`set_inode_xattr(root, source)`) but root's mode, owner and times are **not** copied from the source directory (only children get `set_inode_extra`) | create_inode.c:1242-1249 |
| `set_inode_extra` | uses `ext2fs_read_inode`/`write_inode` (128-byte view): `uid/gid` with high halves, `i_mode = type | (st_mode & ~S_IFMT)` (**keeps setuid/setgid/sticky**), atime/ctime/mtime = host values (clamped to `fs->now` only under `SOURCE_DATE_EPOCH`, then clamped to int32). It runs **after** the data is copied and, for directories, after their children (so host mtime of a directory wins over the creation time). `i_crtime`, `*_extra` untouched | create_inode.c:115-148, 1129 |
| regular file | `ext2fs_new_inode(parent, 010755)`; `ext2fs_link` with `EXT2_FT_REG_FILE | link_append_flag` **before** the inode body is written; mode `(st_mode & ~S_IFMT) | S_IFREG`; times now; `i_size = st_size` is set through `ext2fs_inode_size_set` *before* data (so `large_file` is set at >= 2 GiB, and a regular file of any size gets `i_size` even if it is all holes); `inline_data` feature -> `EXT4_INLINE_DATA_FL` and `ext2fs_inline_data_init` (empty `system.data`); else extents -> empty extent header via `ext2fs_extent_open2`; else block map; copies `COPY_FLAGS_MASK` host flags (immutable, append, nodump, noatime, sync, dirsync, topdir, projinherit, casefold, journal-data, notail, compr/secrm/unrm, DAX; **not** `EXT4_ENCRYPT_FL`, `VERITY`, `EXTENTS`, `INDEX`) | create_inode.c:53-58, 768-863 |
| holes | `copy_file`: `SEEK_DATA/SEEK_HOLE` first, then FIEMAP, then plain read; each chunk is cut into BS pieces, **an all-zero piece (even a final short piece) is not written** (create_inode.c:458-466). A host file of N zero blocks followed by one non-zero byte gives a sparse file with one block | create_inode.c:437-474, 708-753 |
| hard links | files with `st_nlink > 1` that are not directories or symlinks are tracked by `(st_dev, st_ino)`; the 2nd and later names call `add_link` = `ext2fs_link` + `i_links_count++` (file type from the inode's mode). No inode body is written again | create_inode.c:86-113, 987-1004 |
| special files | `do_mknod_internal`: types char/block/fifo/socket; `i_mode` = type bits only (permissions come from `set_inode_extra`), links 1, times now; device number: `major < 256 && minor < 256` -> `i_block[0] = major*256 + minor`, `i_block[1] = 0`; else `i_block[0] = 0`, `i_block[1] = (minor & 0xff) | (major << 8) | ((minor & ~0xff) << 12)` (new encoding). The `filetype != S_IFIFO` test compares an `EXT2_FT_*` value with `S_IFIFO` and is always true: FIFOs and sockets also get `i_block[0] = 0*256+0` = 0 (no visible effect). Unknown types print "ignoring entry" and are skipped | create_inode.c:260-338, 1117-1119 |
| symlinks | `ext2fs_symlink(parent, 0, name, target)`: `target_len >= BS` -> `EXT2_ET_INVALID_ARGUMENT`. **fast** iff `target_len < 60` (a 59-byte target is fast, 60 is slow); fast: target in `i_block`, `i_blocks 0`, `i_size = len`; `inline_data` and `!fast`: tries `ext2fs_inline_data_set`, on failure falls back to a block; slow: one block, `EXTENTS_FL` iff extents (bmap set at logical 0) else `i_block[0]`; mode `0777`, links 1. The dirent is added with plain `EXT2_FT_SYMLINK` (**no** append/expand flags: first fit, may reuse holes); on `DIR_NO_SPACE` `do_symlink_internal` expands the directory and retries (create_inode.c:361-370). Then `set_inode_extra` gives it the host lstat mode/owner/times | symlink.c:47-201 |
| directories | `ext2fs_mkdir2(parent, 0, flags & COPY_FLAGS_MASK, link_append_flag, name)`: with `inline_data` every non-root directory is created **inline** (`i_size 60`, system.data) and grows to a block when full; flags & `EXT2_FL_USER_MODIFIABLE & ~EXTENTS` (casefold is in it, 0x40000000 within 0x604B80FF); `i_links_count 2` and the **parent's `i_links_count` +1**; one data block placed by `ext2fs_new_block2(find_inode_goal)` = first free block of the flex group; `i_blocks = 1 block` (x cluster ratio) | mkdir.c:35-202 |
| linking | `ext2fs_link` with `EXT2FS_LINK_EXPAND | EXT2FS_LINK_APPEND`: tries **only the last block** of the directory (`lblk = i_size/BS - 1`); no room -> `ext2fs_expand_dir` (new block) and retry. Directories flagged `EXT2_INDEX_FL` would go to `dx_link` (link.c:625), but nothing in mke2fs or `-d` sets that flag, so all directories stay linear | link.c:609-680 |
| xattrs | host `llistxattr`/`lgetxattr` (follows no symlink): each name goes through `ext2fs_xattr_set`. Placement: **in-inode first** if `needed = EXT2_EXT_ATTR_LEN(len(name_without_prefix)) + EXT2_EXT_ATTR_SIZE(vlen)` fits `ibody_free = isize - 128 - i_extra_isize - 8 - used` (256-byte inode, extra 32: 88 bytes), else the **single EA block** (header 32 bytes, entries sorted by (index, name length, name), values at the end; `h_refcount 1`, `h_blocks 1`; entry hash only in block entries; block allocated by `ext2fs_alloc_block2(goal = find_inode_goal)`; **no sharing of identical blocks**); name prefixes mapped to indexes: `user.` 1, `system.posix_acl_access` 2, `system.posix_acl_default` 3, `trusted.` 4, `security.` 6, `system.` 7, `system.richacl` 8, `gnu.` 10; POSIX ACL values are converted from the host userspace form to the 4/8-byte on-disk entries. Value > `bs - 56` (`EXT4_XATTR_MIN_LARGE_EA_SIZE`) or no space with `ea_inode` on -> EA inode (flags `EA_INODE_FL [| EXTENTS_FL]`, mode 0100600, `i_ctime` = ref high, `i_version` = ref low = 1, `i_atime` = crc32c(csum_seed, value) hash, data via `ext2fs_file_write`; inode from `ext2fs_new_inode(0,...)`); without ea_inode and no space: `EXT2_ET_EA_NO_SPACE` -> mke2fs exits 1 ("while setting xattrs"). `ENOTSUP` from the host and `EXT2_ET_MISSING_EA_FEATURE` are ignored. EA block checksum (metadata_csum): `ext2fs_write_ext_attr3`, **unobserved** (not read) | create_inode.c:150-256; ext_attr.c:380-428, 695-862, 1275-1324, 1368-1701 |
| verity | the host's merkle tree and descriptor are copied only if the **host** file has `FS_VERITY_FL` (from `fgetflags`), the host kernel supports `FS_IOC_READ_VERITY_METADATA` and e2fsprogs was built with `linux/fsverity.h`: **unobserved** (host and build). When it happens: file inode must be extent-mapped and not inline; merkle tree at `round_up(st_size, 65536)`, descriptor at the next block boundary after it, a 4-byte LE descriptor size in the last 4 bytes of the block following the descriptor, `i_size` reset to `st_size`, `EXT4_VERITY_FL` set | create_inode.c:572-706, 741-744 |
| tarball (`-d file` / `-d -`) | `__populate_fs_from_tar` (create_inode_libarchive.c): **not read** — unobserved (needs libarchive at build time; without it the call is an error) | create_inode.c:1219-1240 |

## 23. Reserved and special inodes written at format time (what every base starts from)

| Inode | State after mke2fs (traced) | Pointer |
|---|---|---|
| 1 (bad blocks) | `ext2fs_update_bb_inode` with an empty list: `mode 0`, links 0, size 0, blocks 0, `atime = mtime = now`, `ctime = now` if zero; allocated in the inode bitmap (`ext2fs_inode_alloc_stats2`) | mke2fs.c:588-601; bb_inode.c:119-139 |
| 2 (root) | `ext2fs_mkdir(2,2)`: mode `040755`, **links 3** (2 at creation, +1 when lost+found is created inside it), one block, extent-mapped when `extent` is on, `.` and `..` both inode 2; `i_size = BS`; `-E root_*` rewrite | mkdir.c:107-121, 180-189; mke2fs.c:482-547 |
| 3..10 | zeros. With `metadata_csum`, `write_reserved_inodes` rewrites inodes `1..first_ino-1` as full-size zero inodes so each has a valid checksum: `i_extra_isize = 0`, so only `i_checksum_lo` is computed (`has_hi` false, csum.c:704-705) and it is **non-zero** (crc32c of the zero inode with seed, ino, generation). Inodes later rewritten by `ext2fs_write_new_inode` (3 and 4 quota, 7 resize, 8 journal) get `i_extra_isize 32`, `crtime`, and a 32-bit checksum. 5, 6, 9, 10 stay as written (extra 0, lo16 checksum). `reserve_inodes` marks 3..10 used | mke2fs.c:339-362, 603-610; csum.c:694-714 |
| 7 (resize) | section 17 | |
| 8 (journal) | section 19 | |
| 11 (lost+found) | `ext2fs_mkdir(2, 0, "lost+found")` with `umask 077`: mode `040700`, links 2; 1 block then `ext2fs_expand_dir` x (11 max) until `lpf_size >= 16 KiB` and `>= 2 blocks`: 12 blocks at BS 1024, 8 at 2048, 4 at 4096, 2 at 8192 and above (loop `i = 1..11`, first check before the first expand, :573-585). With `inline_data` it starts inline (ino >= 11) and `expand_dir` converts it. Each added block is an empty dirent covering the block (`rec_len = BS`, or `BS - 12` + tail with csum; at BS 65536 the whole-block `rec_len` is stored as `65535`, dir_iterate.c:52-58) | mke2fs.c:550-586; newdir.c:29-93 |
| 12 / 13 | orphan file (section 7 and 21); project quota takes 12 first | |
| every inode written with `ext2fs_write_new_inode` | `i_extra_isize 32` (inode size >= 160), `i_crtime = now` (32-bit), atime/ctime/mtime = now when zero, **`i_generation` stays 0** (no assignment in inode.c:1038-1074) | inode.c:1038-1074 |
| inode checksum seed | `csum_seed = s_checksum_seed` (csum_seed feature) else `crc32c(~0, uuid)` (metadata_csum or ea_inode); inode csum = crc32c(seed, ino le32, generation le32, whole inode with csum fields zero) | csum.c:33-41, 621-649 |

## 24. Base layouts added by this unit

Conventions: `-t ext4` is meant wherever a record says "mkfs.ext4"; sizes are the builder's choice (said below); formulas first, worked numbers second. All values computed from section 12.1-12.3 plus the rules above (**traced (computed)** unless a row says otherwise). Sizes used: **G1** (64 MiB, BS 1024, 65536 blocks, 8 groups), **G2** (64 MiB, `-b 4096`, 16384 blocks, 1 group) as in 12.2/12.3.

### 24.1 Superblock accounting and group descriptors of G1/G2 (completes the "assumed" lines of 12.2)

| Field | G2 (default ext4, journal + orphan file, no quota) | G1 | Rule |
|---|---|---|---|
| used blocks | sb 1 + GDT 1 + rsvGDT 7 + bb 1 + ib 1 + itable 1024 + root 1 + l+f 4 + dind 1 + journal 1024 + orphan 32 = **2097** (blocks 0..2096 all used) | group 0: sb 1 + GDT 1 + rsvGDT 256 + 8 bb + 8 ib + itable 4096 + root 1 + l+f 12 + dind 1; journal 4096 (group 2 start 16385); orphan 32; backup groups 1,3,5,7: 258 each | flex: `initialize` charges only sb/GDT/rsv per group (initialize.c:564-567), each later table/bitmap/file block decrements the group and total free counts (alloc_tables.c:157-163, 190-196, 228-250; alloc_stats.c:77-82) |
| `s_free_blocks_count` | `16384 - 2097 = 14287` | `65535 - (258 + 8 + 8 + 4096 + 1 + 12 + 1 + 4096 + 32 + 4*258)` = `65535 - 9544 = 55991` (65535 = group blocks 7*8192 + 8191, block 0 is outside the fs; traced (computed); the journal size 4096 is traced, its extent split is not) | sum of the above (every group with a backup pays 258 = sb + GDT + 256 rsv, including group 0) |
| `s_r_blocks_count` | 819 | 3276 | `5.0 * blocks / 100` truncated |
| `s_free_inodes_count` | `16384 - 12 = 16372` | `16384 - 12 = 16372` | inodes 1..11 plus the orphan file (12); inode 1 counted by `create_bad_block_inode` |
| descriptor 0 | bb 9, ib 25, it 41, `bg_used_dirs 2`, `bg_free_inodes = 16372`, `bg_itable_unused = 16372`, `bg_flags 0x0` (INODE_UNINIT cleared by allocation; BLOCK_UNINIT never set on the last group; INODE_ZEROED clear on a fresh file, set if the file pre-existed non-empty, section 16) | `bg_flags`: group 0 `0`; groups 1,3,5,7 `0x1` (INODE_UNINIT; sb copies, so no BLOCK_UNINIT); group 2 `0x1` (BLOCK_UNINIT set at init, cleared when the midpoint journal lands there); groups 4, 6 `0x3`; the last group (7) never has BLOCK_UNINIT. All groups +`0x4` when the file pre-existed non-empty | initialize.c:546-562; alloc_stats.c; mke2fs.c:422-426 |
| group descriptor csum | crc32c(seed, group, 64-byte desc with csum 0) low 16 bits (metadata_csum); the same descriptor is the one copied to backup GDTs | | csum.c:737-757 |
| block bitmap block (bb) | bits 0..(used) set per the layout; `nbits = 16384 % 32768 = 16384`, so bits 16384..32767 forced 1 (second half of the 4096-byte block is `0xFF`); csum over 4096 bytes | last group 7: `nbits = 8191`, bit 8191 forced 1; groups 0 and 2 get bitmaps written; groups 4 and 6 (BLOCK_UNINIT) **not written** | rw_bitmaps.c:94-117 |
| inode bitmap (ib) | inodes 1..12 set; bytes `ipg/8 = 2048`..4095 `0xFF` (ipg 16384 < 32768 bits) | group 0 only written (others INODE_UNINIT); `ipg/8 = 256` of 1024 bytes, rest `0xFF` | rw_bitmaps.c:137-162 |

(Arithmetic check for G1: 258 + 16 + 4096 + 1 + 12 + 1 = 4384 blocks in group 0 up to the dind block, matching 12.3 (dind at 4384, first free 4385); `s_free_blocks_count` assumes no quota and the default 32-block orphan file; the exact bytes depend on the unobserved fallocate placement only for *which* free blocks the journal takes, not for the count.)

### 24.2 Variants of the fresh ext4 image (group by writer, options and size)

| Base(s) | Options | Delta from G1/G2 |
|---|---|---|
| EXT4-VAL-JOURNAL-002, a removed case (`^has_journal`, `^resize_inode,^has_journal`) | `-O ^has_journal[,^resize_inode]` | no journal blocks, no orphan file; root dir block still the first free after the tables; with `resize_inode` the dind block at the same goal (G2: 1065, then lost+found already placed 11-14); without it inodes 3..10 are all zero (with csum_lo only); `itable_unused(group 0) = ipg - 11`; free inodes `ipg - 11`; `s_feature_compat` has no `has_journal` (0x4) and no `orphan_file` (0x1000) |
| EXT4-VAL-GROUP-001 | `-t ext3` (+ `^uninit_bg` etc. are already off) | features: base + `has_journal` only; 32-byte descriptors, **non-flex** layout: per group sb/GDT/rsvGDT then bb, ib, itable. G1-size worked numbers (BS 1024, ratio 4096 from `small`, 16384 inodes, 8 groups, ipg 2048, itable 512 blocks, rsvGDT: `gdpb 32`, `ceil(8192/32) - 1 = 255`): group 0 sb 1, GDT 2, rsv 3..257, **bb 258, ib 259, itable 260..771**; group 1 sb 8193, GDT 8194, rsv 8195..8449, bb 8450, ib 8451, itable 8452..8963; group 2 (no backup) bb 16385, ib 16386, itable 16387..16898; journal/resize/root block-mapped (indirect blocks). `bg_flags` 0 (lazy) or 0x4 with `-E lazy_itable_init=0`; no `itable_unused`; `s_min/want_extra_isize 32` still set (inode 256); inodes carry `i_extra_isize 32` |
| EXT4-VAL-INODE-013, -006, -950, EXT4-VAL-TIME-001/014/019, EXT4-VAL-CSUM-007, EXT4-XATTR-014/951, EXT4-VAL-CRYPT-002, EXT4-VAL-GROUP-025, EXT4-VAL-INODE-013 (`-I 128`) | `-I 128` | itable = `ipg*128/BS` blocks (G1: 256 per group; G2: 512); inode `N` at `itable + (N-1)*128`; no `i_extra_isize`, no crtime, 32-bit timestamps; `s_min/want_extra_isize 0` (initialize.c:215); `bg_itable_unused` unchanged; with metadata_csum the inode checksum is 16 bits (`i_checksum_lo` at 0x7C only, csum.c:704-705); prints the y2038 warning unless profile `warn_y2038_dates = 0`; `inline_data` or `project` with 128 -> exit(1); xattrs never in-inode (`ibody_free = 0`) |
| EXT4-INODE-002, -074 (`-I 256`) | default | G1/G2 as written |
| EXT4-ALLOC-001 padding variant | `-b 1024 -g 4096` | bpg 4096, 16 groups (`ceil(65535/4096)`), ipg 1024 (itable 256 blocks), one flex group of 16 (last flex group, `table_offset = (15 & 15) + 1 = 16`); every written block bitmap is 512 bytes of bitmap then 512 bytes `0xFF`; inode bitmap 128 bytes then `0xFF` |
| EXT4-ALLOC-009, EXT4-VAL-GROUP-002 (`-N`), EXT4-VAL-GROUP-025, EXT4-VAL-GROUP-005/1001 (`-i 1024`, `-N 16384`, `-i 4096`, `-N 131072`) | `-N n` / `-i n` | ipg and itable per section 15 (`-N` rounding); `ipg > 8*BS` triggers the `blocks_per_group -= 8` retry (initialize.c:324-332) |
| EXT4-BG-001, EXT4-BG-001, EXT4-SB-053, EXT4-RESIZE-001 (`sparse_super2`); EXT4-BG-001/002 (`sparse_super` on/off) | `-O sparse_super2` (+ `^resize_inode` optional) | backups only in groups `s_backup_bgs[0..1]` = `{1, N-1}` (G1: 1 and 7, blocks 8193 and 57345), each followed by its GDT copy; the resize inode's backup list follows the same groups |
| EXT4-VAL-GROUP-005/006/007/920/921, EXT4-VAL-GROUP-010/991/992, EXT4-RESIZE-001/313/314, EXT4-ALLOC-001 (`meta_bg`) | `-O meta_bg,^resize_inode` | `R = 0`. G1: groups 0 and 1 (and group 15 if it existed, 8 groups only) carry descriptor block 0 at `group_start + 1` (blocks 2 and 8194); superblock copies at 8193, 24577, 40961, 57345 (groups 1,3,5,7) but **descriptor copy only in group 1**; tables start at block 3 (bb 3..10, ib 11..18, itable 19..) because there is no reserved GDT. `MKE2FS_FIRST_META_BG=k` keeps the classic layout (sb + D + R... with `R = 0`, `D` blocks) in meta groups `< k` |
| EXT4-ALLOC-001/007/009/014, EXT4-ALLOC-009/015/016 (`uninit_bg`) | `-O uninit_bg` | identical to default ext4 (metadata_csum wins). For real gdt_csum: `-O ^metadata_csum,uninit_bg` -> crc16 descriptors, no bitmap/inode/extent/dir csums, `s_checksum_type 0`, no csum_seed, orphan file has no block csum |
| EXT4-ALLOC-001/018, EXT4-ALLOC-009 | `^uninit_bg,^metadata_csum -E lazy_itable_init=0` | no group csums; `bg_flags 0x4` in every group; no `bg_itable_unused`; whole tables zeroed; `lazy_itable_init=1,nodiscard` leaves `bg_flags 0` on a fresh file |
| EXT4-VAL-CSUM-001 | `^uninit_bg,^metadata_csum` | as above, lazy default: `bg_flags 0` |
| a removed case/008/009/012/015, EXT4-VAL-DIR-005 | `-O metadata_csum` (already default) / `^metadata_csum_seed` | default; with `^metadata_csum_seed` the `csum_seed` feature (0x2000) is off and `s_checksum_seed` stays 0 (every checksum then uses `crc32c(~0, uuid)`) |
| a removed case, EXT4-ORPHAN-014 (`^metadata_csum`) | `-O ^metadata_csum` | no group/bitmap/inode/dir/extent/orphan checksums; `csum_seed` and `gdt_csum` both off (gdt_csum is not in the profile) so **no group descriptor checksum at all**; dir blocks are `.` 12, `..` `BS-12`, no tail |
| EXT4-VAL-DIR-003 (`^filetype`) | `-O ^filetype` | dirents type byte 0; `.` and `..` rec_len as usual |
| EXT4-ORPHAN-014/009/2504/945/933 | `-O has_journal,orphan_file[,extent]` | section 7 + 21: inode 12, `s_orphan_file_inum` 0x280; `-b 1024` and `-b 4096` both 32 blocks (< 128Ki blocks); each block zero entries + tail |
| EXT4-ORPHAN-014 | `+metadata_csum_seed` | `s_checksum_seed = crc32c(~0, uuid)` (0x270); orphan block csums use it |
| EXT4-MMP-001/004/005/007/016/017, a removed case, -3050, -4000..4004 | `-O mmp` | MMP block per section 17. Block numbers (goal 0 = lowest free block, taken after the journal): G2 with the journal placement of 12.2: **2065** (the journal's last extent ends at 2064); G1: **4385** (the first block after the dind block 4384; the journal sits in group 2 at 16385). Both traced (computed) on top of the journal placement, which stays unobserved in 12.2 (G2) / traced (G1, single extent). `mmp_update_interval 5` unless `-E`; with metadata_csum the MMP checksum is present |
| EXT4-BIGALLOC-001/005/920, EXT4-ALLOC-001/020/1022, EXT4-BIGALLOC-001/007, EXT4-VAL-GROUP-018/4000 | `-O bigalloc,extent [-C n]` | G1-size worked (BS 1024, `-C` absent = 16384, ratio 16, `s_log_cluster_size 4`): `first_data_block 0`, `clusters_per_group 8192`, `blocks_per_group 131072`, **1 group**, inode ratio raised to 16384 -> 4096 inodes (itable 1024 blocks), `R = ceil(512/16) - 1 = 31` (`rsv_groups = ceil(67108864/131072) = 512`, `dpb 16`), block 0 reserved, sb block 1, GDT 2, rsv 3..33, bb 34, ib 50 (`table_offset 16`), itable 66..1089; bitmaps and tables are block-granular during allocation then **converted to cluster granularity** (`ext2fs_convert_subcluster_bitmap`, mke2fs.c:3542), so the free holes between table elements are not usable. Placement of root/lost+found/journal clusters: **unobserved** (implied cluster allocation not read). `s_overhead_clusters` = used clusters + journal clusters + 0 (first_data_block 0 -> `NUM_B2C(0) = 0`). Warning printed when cluster > 16 x BS |
| EXT4-VAL-VERITY-001, -002/-010 | `-O verity,extent` | ro_compat 0x8000 only; no inode created. `-d` cases: section 22 (host-dependent) |
| a removed case | `-O encrypt` | incompat 0x10000, `s_encrypt_algos = {1, 4, 0, 0}` |
| EXT4-VAL-CASEFOLD-001/002/004, EXT4-SB-053 | `-O casefold -E encoding=utf8[,encoding_flags=strict]` | incompat 0x20000, `s_encoding = 1` (0x27C), `s_encoding_flags` 0 or 1 (0x27E); root and lost+found not casefolded; `-d` copies a host `+F` directory flag |
| EXT4-VAL-SUPER-007 (`-o hurd`), EXT4-VAL-SUPER-007 | `-o hurd` | section 15: ext2 profile + hurd type: BS 4096, 128-byte inodes, no filetype/huge_file/metadata_csum, `s_creator_os 1`. G2-like size: 64 MiB -> 16384 blocks, 1 group, `inode_ratio` from `small` 4096 -> 16384 inodes, itable `16384*128/4096 = 512` blocks, rsvGDT `gdpb 128`, `ceil(512/128) - 1 = 3`, no flex, no journal, no extents: sb at 1024 in block 0, GDT 1, rsv 2..4, bb 5, ib 6, itable 7..518 (32-byte descriptors) |
| EXT4-VAL-SUPER-006 (`-E revision=0`, `-j=1`) | `-E revision=0` | rev 0 superblock: no feature words, `s_first_ino 11`, `s_inode_size 128`, 128-byte inodes, no resize inode (feature zeroed after parse, but `s_reserved_gdt_blocks` was set from `-E resize` only) ; `-j` with it exits 1 |
| EXT4-SB-046/067/068 (`-m`) | `-m 0`, `-m 50` | `s_r_blocks_count = 0` / `blocks/2` (tune2fs `-r` is not mke2fs `-r`) |
| EXT4-VAL-SUPER-008/023/4000 (`-L`), -031 (`-M`) | see section 15 | 16 bytes without NUL at exactly 16; label bytes verbatim |
| EXT4-SPECIAL-002 (`-l file`) | bad-block list | inode 1: block-mapped, `i_blocks = bad_count * BS/512` (data blocks only; indirect blocks are not counted: `ext2fs_iblk_set(bad_block_count)`, `lib/ext2fs/bb_inode.c:132, 225-231`; corrected in the trace round, w0-special-1), `i_size = bad_count * BS`; bad blocks marked used before tables |
| EXT4-VAL-INODE-028, EXT4-VAL-INODE-025, EXT4-VAL-INODE-009 (`-E root_owner`, `root_perms`) | | root inode 2 rewritten: `i_uid/i_gid` with high halves (`4294967295:4294967295` fits both), mode `S_IFDIR | perms` |
| EXT4-VAL-XATTR-015 (`-E root_selinux`) | | root inode xattr in-inode (256-byte) or EA block between root dir and lost+found (128-byte) |
| EXT4-VAL-JOURNAL-049/960/1081 (`journal_dev`) | `-O journal_dev [-b 1024] [,metadata_csum]` | section 19: superblock at byte 1024, jsb at block 2 (BS 1024) / block 1, whole device zeroed |
| EXT4-VAL-JOURNAL-005 (`-J v1_superblock`), -6150/-6151/-6180 | | jsb `h_blocktype 3`, rest as G1/G2 |
| EXT4-VAL-JOURNAL-021/052/311/312/2403/2400 (`-J size`) | | section 19: blocks = `size*1024/(BS/1024)`; `-J size=40000` at BS 1024 = 40,960,000 blocks > 10,240,000 -> exit(1) (EXT4-VAL-JOURNAL-025 is an error path, not a base); `-J size=4` at BS 4096 = 1024 blocks (minimum), `-J size=1` at BS 1024 = 1024 blocks |
| EXT4-VAL-FASTCOMMIT-015/002/004/008/045/070/078/084/087/089/113/2002.. (`fast_commit`) | `-O has_journal,fast_commit [-J size=..,fast_commit_size=..]` | journal blocks + fc blocks in one inode extent set; `s_num_fc_blks` at jsb +0x54 (kernel-jbd.h:223-224), inode size covers both; compat bit 0x400; `-J fast_commit_size=KiB` needs `fast_commit` to take effect; `fast_commit` without `has_journal` is not refused by mke2fs (no journal, bit still set) |
| EXT4-EXTENTS-*, EXT4-FILESIZE-*, EXT4-INLINE-*, a removed case/025/029/1083, EXT4-LINK-001/004, EXT4-SPECIALFILE-*, EXT4-SYMLINK-*, a removed case/019, EXT4-VAL-CASEFOLD-003, EXT4-VAL-CSUM-010, EXT4-VAL-DIR-004/021, EXT4-VAL-HTREE-003 (`-d`) | `-d <dir>` on top of G1/G2 | everything of 12.2/12.3 plus section 22; the first `-d` inode is 13; data blocks start at the first free block after the journal/orphan allocations as in section 9 (G2: the holes 10..40 are already consumed by root/l+f/journal pieces, so `-d` data begins after the orphan file, block 2065+32 = **2097** for a default image: used blocks 0..2096; derived, with the journal placement unobserved) |

### 24.3 What each base's file length is

`blocks * BS` (+ `-E offset`) from the tail zeroing on a fresh file (section 16); `journal_dev`: the device length is whatever the caller made (the tool writes through `blocks` only if zeroing is not lazy); `-S` does not zero the tail (no `ftruncate`).

## 25. Traps (additional to section 13)

1. **`mke2fs -O meta_bg` alone exits 1** (resize_inode from base_features): `-O meta_bg,^resize_inode`. Likewise `-O ^sparse_super` alone exits 1 (resize_inode needs sparse_super). 8 records name `meta_bg` without `^resize_inode` in their option text (EXT4-ALLOC-001, EXT4-VAL-GROUP-010/991/992, a removed case, EXT4-RESIZE-001/313/314).
2. `-O uninit_bg` and `-O ^uninit_bg` do **nothing** on the ext4 profile (metadata_csum overrides). `bg_flags` differences come from `lazy_itable_init`, discard and allocation, not from these options.
3. `-E hash_alg=` and `-T <timestamp>` are not mke2fs options (the first is a usage error, the second silently replaces the size type). `hash_alg` is profile-only.
4. `-r 0` exits 1; `-E revision=0` is the only way, and it rejects `-O` and `-j`/`-J`.
5. The same command produces different `bg_flags` depending on whether the target file already exists with non-zero size (discard + `DISCARD_ZEROES` -> `INODE_ZEROED` in all groups) or is created by mke2fs (clear).
6. `-O ^large_file` is undone by the resize inode at BS >= 4096 and by any >= 2 GiB `-d` file or journal.
7. `-d`: first inode is 13 on the default ext4 image (orphan file 12); `-d` never makes indexed directories; times from the host unless `SOURCE_DATE_EPOCH` clamps them; directories' host mtime wins over creation time; hard links need the same host `st_ino`.
8. `-E orphan_file_size` above 8 MiB gives 8 blocks (macro slip); the default for `>= 2^21` blocks is 2 blocks.
9. `-J device=` needs a real block device (host-dependent); `-J size=` on an image of fewer than 2048 blocks silently yields **no journal and no orphan file**.
10. `mmp_time`, hostname and device name are in the MMP block: two builds differ in that block; `mke2fs -O mmp` needs a build with `CONFIG_MMP`.
11. Root directory has `i_links_count 3` right after format, not 2.
12. Reserved inodes with `metadata_csum` have a non-zero 16-bit checksum and no high half (`i_extra_isize 0`); quota/journal/resize/orphan inodes have both halves.
13. `E2FSPROGS_FAKE_TIME` does not clamp `-d` host times (only `SOURCE_DATE_EPOCH` does) and does not touch the MMP time.
14. `-L` of exactly 16 bytes and `-M` of exactly 64 bytes have no terminating NUL; a longer `-L` is cut with a warning, a longer `-M` silently.
15. `-G 1` with flex_bg uses the classic (non-flex) table layout while the feature bit is set.
16. `-E root_selinux` needs `ext_attr`; with 128-byte inodes the label lives in an EA block placed between the root directory block and lost+found.

## Corrections

1. Section 8, "Root/lost+found `i_links_count 2`": root has **3**, lost+found 2. `ext2fs_mkdir(root)` writes links 2 (mkdir.c:121); creating lost+found re-reads the parent and does `parent_inode.i_links_count++` (mkdir.c:180-189) -> 3. (Same fix for the "directory" rows of 12.2/12.3: root `i_links_count = 3`.)
2. Section 11, `resize=N ... | `resize` must precede `desc-size``: reversed. `desc_size` **must precede** `resize=` (error "'desc_size' must be before 'resize=%u'" when `s_reserved_gdt_blocks != 0` already, mke2fs.c:885-891).
3. Section 11, `packed_meta_blocks | needs flex_bg`: not refused. Without flex_bg the option is accepted and only (a) forces `journal_location = 0` (mke2fs.c:966-972, 2641-2644) and (b) is ignored for tables (`packed_allocate_tables` runs only when `flex_bg && packed_meta_blocks`, :3512-3516).
4. Section 13 trap 13 / section 7 sentence "for >= 128Ki blocks" slip: the slip starts at **2^21 blocks** (`2 << 20`), not 128Ki: between 131072 and 2,097,151 blocks the default is `blocks / BS` (orphan.c:229-233); see section 21.
5. Section 1, "`discard` ... skipped when `dev_size == 0`": correct but incomplete; the pre-existing-file case also changes `INODE_ZEROED` (section 16).
6. Section 12.1, "`s_min_extra_isize` and `s_want_extra_isize` 32": only when `s_inode_size >= sizeof(struct ext2_inode_large)` (160); with `-I 128` both are 0 (initialize.c:215-219).

## Unresolved by the rules file (no ruling made)

- Whether the `-E hash_alg=` / `mke2fs:-r=0` / `-T timestamp` forms that the records name are to be kept as builds of the case (they cannot be run as written) is not answered by rules.md; recorded here as facts only.
