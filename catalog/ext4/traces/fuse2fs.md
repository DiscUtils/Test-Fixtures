# Trace: fuse2fs (and e2fsdroid -s) builds, e2fsprogs v1.47.4

Sources read: `e2fsprogs` `v1.47.4` only (`linux` not needed: fuse2fs is user space and writes through libext2fs). Nothing was run.
Tree layout: only `misc/fuse2fs.c` exists at v1.47.4 (no `fuse4fs`). `misc/fuse2fs.1.in` exists (not read).
Marks: `traced` = followed in code; `assumed` = not followed (reason given); `unobserved` = code does not settle it (runtime, kernel, FUSE library).
Short names used below inside pointers' prose only: `fs.c` = `misc/fuse2fs.c`; every pointer is written in full.

## 0. What the inputs use

`inputs-fuse2fs.jsonl`: 19 build entries, all `build.by: writer`, no `recipe` lines, no `base_layout` lines (so section 12 has no base to describe; it
gives instead the layouts fuse2fs leaves for the forms the entries build).

| entry | writer | options | what it builds | sections |
|---|---|---|---|---|
| EXT4-VAL-INODE-006 | fuse2fs | none | empty regular file, extents feature | 2, 3 |
| EXT4-EXTENTS-002 | fuse2fs | none | one contiguous run (<32769 blocks), regular file or directory; variants 2/3 extents in root, ee_len 1 | 3, 4, 5 |
| EXT4-EXTENTS-003 | fuse2fs | none | 8 blocks, 4 non-adjacent extents (punch or sparse write) | 5, 6, 7, 8 |
| EXT4-VAL-EXTENT-002 | fuse2fs | none | 5 non-adjacent extents (root overflow, depth 1), block sizes 1024..65536 | 5, 6, 7, 8, 9 |
| EXT4-VAL-EXTENT-003 | fuse2fs | none | more extents than one leaf (700 at 4096) | 6, 7 |
| EXT4-EXTENTS-003 | fuse2fs | none | 1021..1360 extents (3 full leaves .. 4 leaves) | 6 |
| EXT4-VAL-EXTENT-004 | fuse2fs | none | >1360 extents (depth 2); depth 3 and 4 as variants | 6, 10 |
| EXT4-VAL-EXTENT-005 / 010 | fuse2fs | none (`-b 1024` required by 010) | >4*84^3 and >4*84^4 extents (depth 4 / 5) | 6, 10 |
| EXT4-EXTENTS-003 | fuse2fs | none | exactly eh_max extents in first leaf plus one in a following leaf | 6 |
| EXT4-VAL-EXTENT-002 | fuse2fs | none | leaf split by append or middle insert; fill levels one / half / other | 6 |
| EXT4-VAL-CSUM-001 | fuse2fs | none (`^metadata_csum` in image) | depth-1 tree without metadata_csum | 6, 11 |
| EXT4-VAL-EXTENT-006 / 016 | fuse2fs | none (`64bit` in image) | file / leaf block past block 2^32 | 5, 6, 10a |
| EXT4-VAL-EXTENT-008 / 018 | fuse2fs | none | 32768 / >=32769 contiguous blocks in one file | 5 |
| a removed case | fuse2fs | none | depth-1 tree, halves of one split extent in adjacent leaves | 6, 8 |
| EXT4-VAL-EXTENT-002 | fuse2fs | none | depth-1 tree reduced to 1-3 extents, not collapsed | 8 |
| EXT4-VAL-SUPER-010 | e2fsdroid | `-s` (+`-f <dir>`, requires EXT4-VAL-SUPER-010) | two files / two blocks with identical content share a block | 13 |

fuse2fs is a mounted file system: every build is a sequence of POSIX calls from the host kernel into `op_*` (section 1). The image
itself is made by another tool (mke2fs); fuse2fs only opens an existing image. The `mke2fs.conf` defaults, image size class and block size
come from that tool and are not traced here; this trace states what fuse2fs does with whatever geometry it finds.

## 1. Operation map (FUSE operation table)

| POSIX call from the user | fuse op | pointer |
|---|---|---|
| open(O_CREAT) / creat / `touch` | `op_create` | e2fsprogs:misc/fuse2fs.c:3476 op_create; table e2fsprogs:misc/fuse2fs.c:4482 `.create` |
| mknod of a regular file | `op_mknod` returns -EINVAL (only chr/blk/fifo/sock accepted) | e2fsprogs:misc/fuse2fs.c:1316-1327 |
| mkdir | `op_mkdir` | e2fsprogs:misc/fuse2fs.c:1391 |
| write / pwrite | `op_write` | e2fsprogs:misc/fuse2fs.c:2805 |
| truncate / ftruncate / open(O_TRUNC) | `op_truncate` (FUSE 3: also for ftruncate), `fuse2fs_truncate` | e2fsprogs:misc/fuse2fs.c:2591 op_truncate, e2fsprogs:misc/fuse2fs.c:2543 fuse2fs_truncate, e2fsprogs:misc/fuse2fs.c:2720 |
| fallocate (modes 0, KEEP_SIZE, PUNCH_HOLE, ZERO_RANGE) | `op_fallocate` | e2fsprogs:misc/fuse2fs.c:4420 |
| close | `op_release` (flush no-sync if opened for write) | e2fsprogs:misc/fuse2fs.c:2878 |
| fsync | `op_fsync` (full `ext2fs_flush2`) | e2fsprogs:misc/fuse2fs.c:2907 |
| unmount | `op_destroy` | e2fsprogs:misc/fuse2fs.c:777 |

`op_fallocate` is compiled only when `FALLOC_FL_KEEP_SIZE` is defined (`SUPPORT_FALLOCATE`): e2fsprogs:misc/fuse2fs.c:176-181 and :4508-4510; and needs FUSE >= 2.9: e2fsprogs:misc/fuse2fs.c:4187.
Whether this holds in a given build (libc headers, libfuse version) is `unobserved`.

## 2. Mounting: `main`, `op_init`, `op_destroy`

**Path.** `main` (e2fsprogs:misc/fuse2fs.c:4680) -> `fuse_opt_parse` (:4695) -> `ext2fs_open2(device, "offset=N", flags, ...)` (:4774) -> `fuse2fs_check_support` (:4817)
-> journal handling (:4828-4859) -> bitmaps read (:4867-4876) -> superblock update + `ext2fs_flush2` (:4896-4907) -> `fuse_main` (:4953).
At unmount `op_destroy` (:777-828).

**Flags.** `EXT2_FLAG_64BITS | EXT2_FLAG_THREADS | EXT2_FLAG_EXCLUSIVE | EXT2_FLAG_RW` (:4688-4689); plus `EXT2_FLAG_DIRECT_IO` with `-o directio` (:4772-4773).
`EXT2_FLAG_SHARE_DUP` is never set by fuse2fs (traced: no occurrence in e2fsprogs:misc/fuse2fs.c), so fuse2fs never deduplicates blocks.

**Guards (all refuse the mount unless noted).**

| condition | effect | pointer |
|---|---|---|
| feature `quota` | refuse ("quotas not supported.") | e2fsprogs:misc/fuse2fs.c:751-754 |
| feature `verity` | refuse | e2fsprogs:misc/fuse2fs.c:755-758 |
| feature `encrypt` | refuse | e2fsprogs:misc/fuse2fs.c:759-762 |
| feature `casefold` | refuse | e2fsprogs:misc/fuse2fs.c:763-766 |
| `s_state & EXT2_ERROR_FS` | refuse | e2fsprogs:misc/fuse2fs.c:768-772 |
| feature `shared_blocks` | forced read-only (`ro=1`) | e2fsprogs:misc/fuse2fs.c:4825-4826 |
| `needs_recovery` and `-o norecovery`/`noload` | read-only, no replay | e2fsprogs:misc/fuse2fs.c:4829-4833 |
| `needs_recovery`, no norecovery, device opened read-only | refuse ("Cannot replay journal on read-only device.") | e2fsprogs:misc/fuse2fs.c:4834-4838 |
| `needs_recovery`, no norecovery, RW | replays journal (`ext2fs_run_ext3_journal`), re-checks support | e2fsprogs:misc/fuse2fs.c:4839-4852 |
| `has_journal`, no recovery needed | `ext2fs_check_ext3_journal`; failure refuses | e2fsprogs:misc/fuse2fs.c:4853-4859 |
| open EACCES/EPERM | retries read-only, sets `ro` | e2fsprogs:misc/fuse2fs.c:4776-4788 |
| `s_error_count != 0` | every write op returns -EROFS (`fs_writeable`) | e2fsprogs:misc/fuse2fs.c:608-611, e2fsprogs:misc/fuse2fs.c:2825-2828, e2fsprogs:misc/fuse2fs.c:4434-4437 |
| image has no `lockfile` option | no lock | e2fsprogs:misc/fuse2fs.c:4734-4766 (only with `-o lockfile=`) |

Other features are not checked: `extent`, `64bit`, `flex_bg`, `bigalloc`, `inline_data`, `metadata_csum`, `huge_file`, `sparse_super2` all mount.
A journal is never used: with `has_journal` and RW fuse2fs prints "does not support using the journal" (:4862-4866); no transaction is
written, the jbd2 superblock is not touched (traced: no journal write in e2fsprogs:misc/fuse2fs.c apart from replay at :4841).

**Defaults.** Disk cache: `default_cache_size` = min(32 MiB, RAM/20) (:4659-4678), applied as `cache_blocks=` (:4799-4814). No mke2fs.conf use: fuse2fs reads
no profile. Default FUSE mount options (unless `-o no_default_opts`): `-okernel_cache,subtype=<ext2|ext3|ext4 from argv0 else ext4>,fsname=<device>,attr_timeout=0` plus
`FUSE_PLATFORM_OPTS` (:4913-4918, :4641-4656). `-o kernel` adds `allow_other,default_permissions,suid,dev` and forces ACLs (:4932-4940).

**Writes at mount.** If RW: `s_mnt_count++`, `s_mtime = now`, `s_state &= ~EXT2_VALID_FS`, `ext2fs_flush2(fs, 0)` (e2fsprogs:misc/fuse2fs.c:4896-4907).
`ext2fs_flush2` stamps `s_wtime` and writes the primary superblock and group descriptors (e2fsprogs:lib/ext2fs/closefs.c:304); backups are written unless
`EXT2_FLAG_MASTER_SB_ONLY`/`SUPER_ONLY` is set (e2fsprogs:lib/ext2fs/closefs.c:390-399); fuse2fs sets neither flag at open (flags above), so backup superblocks
and backup descriptors are rewritten at every flush (`traced` for flags; `assumed` that SUPER_ONLY is not set later by the `s_kbytes_written` branch, closefs.c:496-506 not followed in detail).
At unmount (`op_destroy`): `s_state |= EXT2_VALID_FS` (plus `ERROR_FS` if `s_error_count`), `ext2fs_set_gdt_csum`, `ext2fs_flush2(fs, 0)` (:793-805).
`ext2fs_set_gdt_csum` (only with `gdt_csum`/`metadata_csum`): sets `BLOCK_UNINIT` on every non-last group whose free-block count equals `s_blocks_per_group`;
sets `INODE_UNINIT` + `itable_unused = s_inodes_per_group` on groups with all inodes free; otherwise clears `INODE_UNINIT` and sets `bg_itable_unused` from the last used inode
(e2fsprogs:lib/ext2fs/csum.c:823-870). After a clean unmount the image is therefore not guaranteed to keep the mke2fs flag values (`traced`).
An unclean end (process killed, no `op_destroy`) leaves `s_state` without `VALID_FS` and the bitmaps/descriptors as last flushed (`unobserved`: when `op_release` flushes).

**Parameter rules (options table, e2fsprogs:misc/fuse2fs.c:4541-4570).** Accepted by fuse2fs itself: `ro`, `rw`, `errors=panic`, `minixdf`, `bsddf`, `fakeroot`,
`fuse2fs_debug`, `no_default_opts`, `norecovery`, `noload`, `offset=N`, `kernel`, `directio`, `acl`, `noacl`, `lockfile=F`, `cache_size=N[KMG]` (1 block..INT32_MAX bytes,
:4585-4593). Ignored silently: `user_xattr`, `noblock_validity`, `nodelalloc`. Everything else goes to libfuse. `FUSE2FS_ALLOC_ALL_BLOCKS` (environment) disables the
reserve guard of `fs_can_allocate` (:4728-4732, :594-595). Environment `FUSE2FS_LOGFILE` redirects stdout/stderr (:922-927).
No option controls extents, block allocation policy or extent merging. `-o ro` makes every build impossible (write ops return -EROFS or libfuse rejects).

## 3. Empty regular file: `op_create` (EXT4-VAL-INODE-006)

**Path.** `op_create` -> `fs_can_allocate(ff, 1)` -> `ext2fs_namei(parent)` -> `check_inum_access` -> `ext2fs_new_inode` -> `ext2fs_link` -> inode built in memory
-> `ext2fs_extent_open2` (when `extents` feature) -> `ext2fs_write_new_inode` -> `fuse2fs_write_inode` -> `ext2fs_inode_alloc_stats2` -> `__op_open`.
Pointers: e2fsprogs:misc/fuse2fs.c:3508, :3513, :3520, :3532, :3540, :3551-3570, :3572, :3580, :3586, :3593.

**Guards.**
- `fs_can_allocate(ff, 1)` (e2fsprogs:misc/fuse2fs.c:581-606): refuses (-ENOSPC) unless `free_blocks > r_blocks` (if `s_r_blocks_count == 0`, then 10 % of `blocks_count`) `+ num`. Needs at least that much free space even for an inode-only create.
- Parent permission check `A_OK|W_OK` (:3520) unless `fakeroot`/uid 0 (:613-618).
- `ext2fs_new_inode(fs, parent, mode, 0, &child)`: first free inode from the first inode of the parent's group, wrapping; never below `EXT2_FIRST_INODE` (e2fsprogs:lib/ext2fs/alloc.c:88-141).
- With the `extent` feature the inode gets an empty extent root: `i_flags &= ~EXTENTS_FL` then `ext2fs_extent_open2` finds all-zero `i_block`, writes header magic 0xF30A,
  `eh_entries=0`, `eh_max=4`, `eh_depth=0`, and sets `EXTENTS_FL` (e2fsprogs:lib/ext2fs/extent.c:250-263). Without the `extent` feature nothing is set: block-mapped file.
- `inline_data` is NOT honoured for regular files: `op_create` never sets `EXT4_INLINE_DATA_FL` (traced: no such assignment in :3476-3601). With `inline_data` + `extent` the file is extent-mapped (contrast e2fsdroid, section 13).

**Writes (traced).** Dirent: `ext2fs_link(..., EXT2_FT_REG_FILE | EXT2FS_LINK_EXPAND)` (:3540-3541). Inode: `i_mode` = kernel mode, `i_links_count=1`, `i_extra_isize = 32`
(`sizeof(struct ext2_inode_large)` 160 - 128; struct at e2fsprogs:lib/ext2fs/ext2_fs.h:452-504), uid/gid (gid from parent when parent has setgid), generation `ff->next_generation++` (random start, :4910),
atime/ctime/mtime(+extra)/crtime(+extra) = now, `i_version` incremented (e2fsprogs:misc/fuse2fs.c:443-453, :430-441). `ext2fs_write_new_inode` (e2fsprogs:lib/ext2fs/inode.c:1038-1074) sets
`i_extra_isize` and `i_crtime` in the on-disk copy; the later `fuse2fs_write_inode` writes the 160-byte structure again (:3580). No blocks allocated; `i_size=0`, `i_blocks=0`.
Inode bitmap bit, `bg_free_inodes_count`, `bg_used_dirs_count` (dirs only), `INODE_UNINIT` cleared, `bg_itable_unused` lowered, `s_free_inodes_count` (e2fsprogs:lib/ext2fs/alloc_stats.c:20-54).

**Inode size.** With 128-byte inodes (`mke2fs -I 128`) the large-inode fields do not exist: `EXT4_FITS_IN_INODE` is false, so `*_extra`, `crtime`, `i_version_hi` are skipped
(e2fsprogs:misc/fuse2fs.c:314-318, :359-380); `i_extra_isize` is truncated away by `ext2fs_write_inode2` (copies `min(bufsize, inode_size)`, e2fsprogs:lib/ext2fs/inode.c:949). The EXTENTS_FL/root header still fit in `i_block`.

**Result for EXT4-CHK-EXTENT-022.** Inode: `i_flags` has `EXT4_EXTENTS_FL` (0x80000), `i_block` = header only (12 bytes) `0A F3 00 00 04 00 00 00 00 00 00 00` then 48 zero bytes (`traced`: header fields at extent.c:256-262; `eh_generation` stays 0 from the zeroed `i_block`).
Requires only: image with `extent`. `touch` is enough, no data. (`unobserved`: kernel may call `mknod`+`open` instead of `create` only if create returns ENOSYS; this version implements create.)

## 4. Directory: `op_mkdir` (EXT4-EXTENTS-002 directory variant)

**Path.** `op_mkdir` -> `fs_can_allocate(ff, 1)` -> `ext2fs_mkdir2(fs, parent, 0, 0, EXT2FS_LINK_EXPAND, name, NULL)` -> inode fixup (uid/gid/mode/generation/times) -> dir-block checksum rewrite when `metadata_csum`.
Pointers: e2fsprogs:misc/fuse2fs.c:1425, :1447, :1459-1486, :1488-1503; e2fsprogs:lib/ext2fs/mkdir.c:40-202.

**Guards / defaults.**
- `inline_data` feature set and `ino >= EXT2_FIRST_INO`: the directory is created inline (`EXT4_INLINE_DATA_FL`, `i_size = 60`, no data block, no extent root) (e2fsprogs:lib/ext2fs/mkdir.c:54-56, :86-88, :109-111). A directory with an extent tree needs an image without `inline_data`.
- Data block goal: `ext2fs_new_block2(fs, ext2fs_find_inode_goal(fs, ino, &inode(empty), 0), NULL, &blk)` (mkdir.c:75-78). With an empty inode `find_inode_goal` returns the first block of the inode's group, rounded down to the flex group when `s_log_groups_per_flex` != 0 (e2fsprogs:lib/ext2fs/alloc.c:381-387); the block is the first free block at or after that.
- With `extent`: `EXTENTS_FL` set, then `ext2fs_extent_set_bmap(handle, 0, blk, 0)` on the empty root: exactly one extent `ee_block=0, ee_len=1, ee_start=blk` (mkdir.c:113-114, :139-147; empty-tree special case e2fsprogs:lib/ext2fs/extent.c:1315-1318). `i_size = blocksize`, `i_blocks = 1 block`, `i_links_count = 2`.
- Without `extent`: `i_block[0] = blk`.
- `op_mkdir` then rewrites uid/gid, `i_mode = S_IFDIR | (mode & ~S_ISUID)` (+S_ISGID if parent has it), generation, times, and rewrites the dir block so its checksum (seeded by generation) is right (:1474-1503). Skipped when `EXT4_INLINE_DATA_FL` or no `metadata_csum` (:1489-1491).

**Variant "extents in the root = 2 or 3"** (EXTENTS-002): not producible by a plain mkdir (always one extent). More extents in a directory need a directory that grows: `ext2fs_link` with `EXT2FS_LINK_EXPAND` adds directory blocks (not traced: dir expand path, `ext2fs_expand_dir` not read). Mark `assumed`. A regular file is the traced route (sections 5-7).

## 5. Data write path (EXTENTS-002, 017, 018, and every sparse build)

**Path.** `op_write` (e2fsprogs:misc/fuse2fs.c:2805) -> `ext2fs_file_open(ino, open_flags)` (:2835) -> `ext2fs_file_llseek` (:2841) -> `ext2fs_file_write` (e2fsprogs:lib/ext2fs/fileio.c:418) -> per block:
`sync_buffer_position` (:183) -> `load_buffer` (:208) -> `ext2fs_bmap2(..., BMAP_ALLOC, lblk)` (:492) -> `extent_bmap` (e2fsprogs:lib/ext2fs/bmap.c:203) -> `ext2fs_alloc_block3` (e2fsprogs:lib/ext2fs/alloc.c:225)
-> `ext2fs_extent_set_bmap` (e2fsprogs:lib/ext2fs/extent.c:1266). Then `ext2fs_file_flush` + close (:2853, :2861), then `update_mtime`.

**Guards.**
- `fs_writeable` (:2825); `fs_can_allocate(ff, ceil(len/bs))` per `write` call: refused with -ENOSPC if the call alone is larger than the volume or free space does not exceed `r_blocks` (10 % default when `s_r_blocks_count==0`) plus the call length (e2fsprogs:misc/fuse2fs.c:2830, :581-606). It counts only the data blocks of this call.
- Blocks past `2^32-2`, and for block-mapped files past the 12+ind+dind+tind limit, return `EXT2_ET_FILE_TOO_BIG` (e2fsprogs:lib/ext2fs/bmap.c:280-300, :336-337).
- Inline-data inodes take the inline route (`ext2fs_file_write_inline_data`, e2fsprogs:lib/ext2fs/fileio.c:435-442) and are expanded when they outgrow `i_block`+EA; not reached for files created by `op_create` (section 3).
- No zero-block skipping: every block of every `write` is allocated, including all-zero blocks (traced: `load_buffer` + `BMAP_ALLOC` unconditional, fileio.c:445-519). Holes appear only where no `write` covers a block (seek, `truncate` growth, punch).
- `EXT2_FLAG_SHARE_DUP` unset: no dedup (fileio.c:471).

**Allocation goal (the load-bearing rule).** In `extent_bmap` the goal is `phys(lblk-1)` when `lblk-1` is mapped; otherwise the inner lookup returns 0 with no error, and `ext2fs_find_inode_goal` is used ONLY on an error return (e2fsprogs:lib/ext2fs/bmap.c:248-251):
```
retval = extent_bmap(..., block-1, ..., &blk64);   /* flags 0: unmapped -> retval 0, blk64 stays 0 */
if (retval) blk64 = ext2fs_find_inode_goal(...);
ext2fs_alloc_block3(fs, blk64, ...)
```
`ext2fs_new_block3` turns goal 0 (or `>= blocks_count`) into `s_first_data_block` and returns the first zero bit of the block bitmap at or after it, wrapping once (e2fsprogs:lib/ext2fs/alloc.c:184-192).
Consequences (`traced`):
- First block of a file, or any block whose predecessor is a hole: the lowest free block of the whole volume, wherever the inode or its directory lives. Not the inode's group.
- Block `n` after mapped block `n-1`: first free block after `phys(n-1)` (`phys(n-1)+1` when free, so a sequential write is physically contiguous unless a used block intervenes).
- Writes with holes between them (blocks 0,2,4,6,8): `phys(0)=F`, `phys(2)=F+1`, `phys(4)=F+2`... physically adjacent but logically separated: set_bmap sees `logical != e_lblk+e_len`, so each is its own extent (merge tests below).
- Reverse-order writes do not merge either (block 6 gets F, block 4 gets F+1: the "prepend" test needs `physical == e_pblk-1`).
- Cluster-aligned for `bigalloc` (`blk64 &= ~CLUSTER_MASK`, bmap.c:260-261); not traced further.

**Merge rules in `ext2fs_extent_set_bmap`** for an unmapped block (e2fsprogs:lib/ext2fs/extent.c:1400-1441), `max_len = EXT_INIT_MAX_LEN = 32768` (e2fsprogs:lib/ext2fs/ext3_extents.h:99):
1. append to the extent before it: `logical == e_lblk+e_len && physical == e_pblk+e_len && same uninit state && e_len < max_len-1` -> `e_len++`;
2. prepend to the extent holding the hint: `logical == e_lblk-1 && physical == e_pblk-1 && ... e_len < max_len-1`;
3. prepend to the next leaf extent (same test with `next_extent`);
4. otherwise insert a new 1-block extent (`INSERT_AFTER`, or before when `logical < e_lblk`), then `ext2fs_extent_fix_parents`.
Because of `e_len < max_len-1` an initialized extent built by writes tops out at **32767** blocks, never 32768: when `e_len == 32767` the next contiguous block starts a new 1-block extent, which later blocks then extend.
A 32768-block contiguous write therefore gives extents (32767, 1); 32769 blocks give (32767, 2) (`traced`: extent.c:1407, :1413, :1422).
EXTENTS-017 (one extent of ee_len 32768) cannot be produced by `write`; the 32768 boundary is not reachable from this path. EXTENTS-018 needs only >=32769 blocks and gives several extents.
The `fallocate` path produces only unwritten extents, max 32767 (section 9), so it cannot make `ee_len = 32768` either (`traced`).

**Inode updates per allocated block.** `ext2fs_bmap2` adds `i_blocks` (blocksize/512 per block) and writes the inode when `blocks_alloc` > 0 (bmap.c:477-480); `extent_bmap` re-reads the inode after set_bmap (:270-273). `i_size` is extended in `ext2fs_file_write` when `pos > i_size` (fileio.c:528-535) after the loop, i.e. once per `write` call.
`ext2fs_alloc_block3` zero-fills the new block, then the data block is overwritten at flush (alloc.c:251-257; fileio.c:170).

**What arrives per `write` is the host kernel's choice** (`unobserved`): sizes of FUSE write requests (max_write), page-size splitting when the fs block is smaller than the host page, ordering of writeback. With the default `kernel_cache` and no `writeback_cache`, writes are sent as the application issues them (assumed, libfuse/kernel not traced). Block sizes larger than the host page (16384..65536) work in user space (no kernel block-size limit applies); mke2fs must create such an image first.

## 6. Extent tree growth (EXTENTS-003..013, 025, depth variants)

**Capacity facts (traced).** Root in the inode: `eh_max = (60-12)/12 = 4` entries (e2fsprogs:lib/ext2fs/extent.c:259-261). Leaf or index block: `eh_max = (bs-12)/12`
(e2fsprogs:lib/ext2fs/extent.c:1062-1065 for new nodes), the 12-byte tail slot at offset `12 + 12*eh_max` holds the csum (e2fsprogs:lib/ext2fs/csum.c:468-469):

| block size | eh_max | tail offset | spare bytes after tail slot |
|---|---|---|---|
| 1024 | 84 | 1020 | 0 (tail is 4 bytes: offsets 1020-1023) |
| 2048 | 169 | 2040 | 4 |
| 4096 | 340 | 4092 | 0 |
| 8192 | 681 | 8184 | 4 |
| 16384 | 1364 | 16380 | 0 |
| 32768 | 2729 | 32760 | 4 |
| 65536 | 5460 | 65532 | 0 |

(Computed from the formula; 4096 and 1024 agree with the record texts, 340 and 84.)

**Insert path.** `ext2fs_extent_insert` (extent.c:1168): if `entries >= max_entries` -> `extent_node_split(handle, expand_allowed=1)` (:1199) unless `INSERT_NOSPLIT`. set_bmap uses flags 0 or `INSERT_AFTER` only, so it always splits.

**`extent_node_split` rules** (e2fsprogs:lib/ext2fs/extent.c:906-1161):
- New block goal: `first_entry_pblk - cluster_ratio` of the node being split (leaf: first extent's `ee_start`; index: first `ei_leaf`), via `ext2fs_alloc_block2` -> first free block at or after that (:948-965, :1044-1048). The new leaf lands just before the file's first data block when that block is free, otherwise at the first free block after it.
- Parent full (`entries >= max_entries` one level up): split the parent first (recursively; for the root this raises depth by one) (:967-989).
- Root (`level == 0`): ALL root entries are moved into one new block; root keeps 1 index entry, `eh_depth++` (:1008-1012, :1089-1099, :1112-1121). The leaf is a 4-entry leaf at that moment; the pending insert then lands in it (5 entries).
- Non-root: `no_balance = expand_allowed ? splitting_at_eof(handle, path) : 0` (:1002). `splitting_at_eof` is true when the current entry is the last one at its level and at every level above (extent.c:883-899). Then `tocopy = 1` (only the last entry moves); else `tocopy = entries/2` (:1016-1021).
- New node header copied from the old (`eh_depth` preserved), `eh_entries = tocopy`, `eh_max = (bs-12)/12`, checksum set with `ext2fs_extent_block_csum_set` (:1059-1076). Then the old node's count is lowered, parent index inserted `INSERT_AFTER`, `i_blocks` +1 block, inode written (:1101-1153).
- No depth limit is enforced anywhere in split (traced: no check in extent.c; `ext2fs_max_extent_depth` at :1746 is only a query used by e2fsck).

**Resulting shapes for a sequential append of single-block extents (writes 0,2,4,... or punches), 4096-byte blocks (traced by following the rules above; `unobserved` until built):**

| extents in file | shape |
|---|---|
| 1..4 | depth 0, all in the inode root |
| 5 | root split: depth 1, one leaf of 5 entries; root = 1 index |
| 6..340 | depth 1, one leaf, filling to 340 |
| 341 | leaf split at EOF: `tocopy=1`: leaf 1 keeps 339, leaf 2 gets the 340th extent, then the new 341st is inserted after it: leaf 2 has 2 entries |
| 341..679 | two leaves; leaf 1 stays at 339 |
| 680 | leaf 2 (340) splits: 339 + 2 (leaf 3 has 2) |
| up to 1357 | depth 1, root has up to 4 index entries (leaves 339, 339, 339, up to 340) |
| 1358 | 4th leaf full and a 5th leaf needed but root has 4 index entries: root splits first (depth 2), then the leaf split proceeds |
Sequential append therefore leaves every leaf but the last at **eh_max-1** entries and the newest leaf with 2..eh_max. A leaf holding exactly 1 entry does not arise from an append split (the inserted extent joins the moved one); it can only arise from other operations (a punch emptying a leaf to one entry).
The record thresholds "1021" and "1360" (3 and 4 full leaves) do not hold for fuse2fs appends: depth 1 ends at 1357 extents (4096), depth 2 starts at 1358. Same arithmetic for other block sizes: depth 1 maximum = `3*(eh_max-1) + eh_max` = `4*eh_max - 3`.
Middle inserts split in half (`tocopy = entries/2`), leaving half-full leaves: this is the route to "half full" and "any other count" (EXTENTS-012).

**Depth growth beyond 2.** Index nodes also split with `no_balance` when appending (same function), so a depth-3 tree starts earlier than `4*eh_max^2`: the 5th level-1 node is not needed until the root's 4 slots hold 4 level-1 nodes of `eh_max-1` entries each (appends). Exact thresholds `unobserved`; the code has no cap, so depth 3, 4, 5 are reachable in principle. Cost: at 1024-byte blocks depth 5 (EXTENTS-010) needs > 4*84^4 = 199,148,544 extents (> 199 M data blocks plus > 2.3 M leaf blocks, about 190 GiB of data) and logical offsets up to 2*that (4.0e8 < 2^32-1, within `ext2fs_file_block_offset_too_big`, bmap.c:287). Feasibility of that run time through FUSE is `unobserved`.

**Checksums.** With `metadata_csum` every new or rewritten non-root node gets `et_checksum = crc32c(csum_seed, inode_number_le32, i_generation_le32, node[0 .. 12+12*eh_max))` stored at offset `12+12*eh_max` (e2fsprogs:lib/ext2fs/csum.c:477-500, :524-543, `update_path` e2fsprogs:lib/ext2fs/extent.c:589-616). The inode's `i_generation` is read at call time: ok because `op_create` fixes the generation before any data is written (:3578). Root (in inode) has no own checksum; the inode checksum covers it.
Without `metadata_csum` the tail is not written (`ext2fs_extent_block_csum_set` returns 0, csum.c:531-532); header and entries are identical; the 4 tail bytes stay zero (the block was zero-filled by `ext2fs_alloc_block2`).

**Header/entry layout (traced, e2fsprogs:lib/ext2fs/ext3_extents.h:36-66).** Header 12 bytes: `eh_magic` u16 (0xF30A) @0, `eh_entries` u16 @2, `eh_max` u16 @4, `eh_depth` u16 @6, `eh_generation` u32 @8.
Leaf entry 12 bytes: `ee_block` u32 @0, `ee_len` u16 @4 (> 32768 means unwritten, `ee_len - 32768` blocks), `ee_start_hi` u16 @6, `ee_start` u32 @8. Index entry 12 bytes: `ei_block` u32 @0, `ei_leaf` u32 @4, `ei_leaf_hi` u16 @8, `ei_unused` u16 @10.
In the inode the root starts at `i_block` = inode offset 0x28 (e2fsprogs:lib/ext2fs/ext2_fs.h:472, `/*28*/`), so entry `k` is at inode offset `0x28 + 12 + 12k`.

**EXT4-VAL-EXTENT-013 (adjacent halves of one split extent in adjacent leaves).** Reachable only if a leaf boundary falls inside what was one extent: `set_bmap` and `punch` split extents only by inserting a new extent after the current one (:1594-1609; e2fsprogs:lib/ext2fs/punch.c:354-367), and a leaf split puts the split point between entries, never inside one. A logically and physically contiguous pair of extents in neighbouring leaves arises when an extent hits 32767 (merge cap above) and the next block's extent lands as the first entry of the next leaf, or after a punch that splits an extent exactly at a leaf boundary. Which of these happens is `unobserved`; the first is constructible by the 32767 cap with a leaf already full at that point.

## 7. Sparse files, `truncate`, holes

**Growing with truncate.** `op_truncate` -> `fuse2fs_truncate` -> `ext2fs_file_open` + `ext2fs_file_set_size2(new_size)` (e2fsprogs:misc/fuse2fs.c:2551-2566; e2fsprogs:lib/ext2fs/fileio.c:652-688):
- sets `i_size` (error `EXT2_ET_FILE_TOO_BIG` if the last block index is >= 2^32-1 or beyond the block-map limit, fileio.c:660-662);
- zeroes the tail of the last partial block (`ext2fs_file_zero_past_offset`, fileio.c:602-646) only if that block is mapped and not unwritten;
- no blocks are allocated: growth makes a hole. Truncating to `<` size punches `[ceil(size/bs), ~0]` (fileio.c:683-687).
- Truncate to the *same* size also punches everything past EOF (`fuse2fs_punch_posteof`, fuse2fs.c:2585-2586, :2519-2541): this removes unwritten extents past EOF.
- **Trap:** `op_truncate` ends with `return err;` where `err` is the last `ext2fs_namei` result (0), not `ret` (e2fsprogs:misc/fuse2fs.c:2607-2628). Permission or I/O failures from `check_inum_access`/`fuse2fs_truncate` are dropped: the user sees success. A build script must check the result by re-reading the file.

**Hole-making by writes.** A build such as "write blocks 0, 2, 4, 6" uses `pwrite` at offsets `k*bs` of `bs` bytes (or `dd seek=`/`conv=notrunc`). Non-written blocks stay unmapped.
Do not use tools that write zeros: all-zero writes allocate (section 5). `cp --sparse=auto` of a sparse host file seeks over holes (host behaviour, `unobserved`).

**Physical layout of those builds.** Because allocation takes the lowest free block when the predecessor is unmapped (section 5), data blocks of non-adjacent logical blocks are physically adjacent: for blocks 0,2,4,6 the physical blocks are consecutive. That does not merge extents (merge needs logical adjacency). The extent tree is: `[0,1)->F`, `[2,3)->F+1`, `[4,5)->F+2`, `[6,7)->F+3` (assuming nothing else used F..F+3 in between: another file allocating between two writes would shift later blocks).

**Dense-then-punch builds** (as in EXTENTS-003 "punch every second block"): section 8.

## 8. Punch, truncate shrink: `ext2fs_punch` (EXTENTS-003/004/025/026)

**Path.** `fallocate(fd, FALLOC_FL_PUNCH_HOLE|FALLOC_FL_KEEP_SIZE, off, len)` -> `op_fallocate` -> `punch_helper` -> (`clean_block_edge` / `clean_block_middle`) -> `ext2fs_punch(fs, ino, inode, NULL, start, end-1)` -> `ext2fs_punch_extent` -> `ext2fs_extent_insert` / `replace` / `delete` + `punch_extent_blocks`.
Pointers: e2fsprogs:misc/fuse2fs.c:4420-4448, :4324-4408; e2fsprogs:lib/ext2fs/punch.c:489-521, :273-458, :201-271.

**Guards.**
- `punch_helper` returns -EINVAL unless `FALLOC_FL_KEEP_SIZE` is set (:4343-4345) (`fallocate -p` sets both; a bare `PUNCH_HOLE` is refused by the kernel anyway).
- Unknown mode bits -> -EOPNOTSUPP (:4429-4431). `ZERO_RANGE` on a block-mapped file -> -EOPNOTSUPP (:4369-4370).
- Range arithmetic: `start = ceil(off/bs)`, `end = floor((off+len)/bs)`; only whole blocks are unmapped, `[start, end-1]`, and only if `start < end` (:4353-4354, :4392-4397). Partial edge blocks are zeroed in place, not unmapped (`clean_block_edge`, `clean_block_middle`; both skip unmapped/unwritten blocks, :4253-4322). An unaligned or sub-block punch leaves the extent tree unchanged.
- No `fs_can_allocate` check on punch (but splitting an extent may need a new leaf block when the root or leaf is full: `ext2fs_extent_insert` allocates without the reserve guard; ENOSPC then comes from libext2fs).
- Block-mapped inodes use `ext2fs_punch_ind` (not traced; all inputs are extent-mapped).

**Extent edits (traced, punch.c:314-388):** punch covers the first part of an extent -> extent start moves; covers the tail -> `ee_len` shrinks; covers the whole extent -> entry deleted; covers a middle part -> the extent is split by inserting `[end+1, next)` after the shortened extent (`INSERT_AFTER`, :349-382).
Each affected extent's blocks are freed with `ext2fs_block_alloc_stats2(..., -1)` and `i_blocks` is reduced by the total at the end (:216-221, :454). Unwritten flag is carried to the split-off piece (`newex.e_flags = extent.e_flags`, :358).
Single-block punches at blocks 1, 3, 5, 7 of a contiguous 8- or 9-block file give extents at 0, 2, 4, 6 (+8 for nine blocks): the 5th extent of a 9-block file triggers the root split of section 6 during the punch. Punching in ascending order inserts after the current extent each time (`splitting_at_eof` is true when the split piece is the last extent: then `tocopy=1`).
Punching from the last block downwards instead inserts in the middle of the extent list only for the middle cases; the resulting leaf contents are the same extents, but split points differ (`unobserved`).

**No collapse (EXTENTS-026).** After deletions `ext2fs_extent_delete` keeps the tree shape: an emptied leaf block is removed from its parent and freed; when the root has no entries `eh_depth` is reset to 0 (e2fsprogs:lib/ext2fs/extent.c:1680-1710). Nothing moves a leaf's 1-3 remaining extents back into the inode (traced: no such code in punch.c or extent.c). So punching a 5-extent depth-1 file to 1-3 extents leaves depth 1 with a 1-3-entry leaf (the form EXTENTS-026 names). Leaf not emptied -> not freed. Truncate (`ext2fs_punch(..., ~0ULL)`) frees leaves wholly beyond the cut the same way.

**Truncate shrink path.** `ext2fs_file_set_size2` calls `ext2fs_punch(fs, ino, inode, 0, truncate_block, ~0ULL)` (e2fsprogs:lib/ext2fs/fileio.c:686) -> same function. `i_size` is lowered first (fileio.c:669), so an interrupted truncate would leave size < mapped blocks (`unobserved`: not an input).

## 9. fallocate modes (not named by an input, but the option fuse2fs offers for "preallocate")

`fallocate_helper` (e2fsprogs:misc/fuse2fs.c:4189-4251): refuses block-mapped files (-EOPNOTSUPP, :4218-4220); calls `ext2fs_fallocate(fs, flags, ino, inode, ~0ULL, start, len)` with `flags = EXT2_FALLOCATE_INIT_BEYOND_EOF` unless `FALLOC_FL_KEEP_SIZE` (then 0) (:4223-4227). Neither `FORCE_INIT` nor `ZERO_BLOCKS` is passed, so new extents are **unwritten** (`EXT2_EXTENT_FLAGS_UNINIT`) of at most `EXT_UNINIT_MAX_LEN = 32767` blocks (e2fsprogs:lib/ext2fs/fallocate.c:605-612; e2fsprogs:lib/ext2fs/ext3_extents.h:100). `ENOSPC`-like `EXT2_ET_BLOCK_ALLOC_FAIL` is swallowed (:4228). `i_size` is raised unless KEEP_SIZE (:4232-4240).
Goal: with no extent yet, first free block at or after `ext2fs_find_inode_goal` (the inode's group start) plus `start` (e2fsprogs:lib/ext2fs/fallocate.c:700-710); with an extent present, adjacent to it. So `fallocate` allocates near the inode's group, unlike `write` (section 5). Extents allocated by `fallocate` merge with an existing unwritten neighbour only (`try_left` fillable = 0 for initialized, fallocate.c:338-343).
`FALLOC_FL_ZERO_RANGE` = punch then fallocate, giving unwritten extents (:4410-4418). Mixed initialized/unwritten forms are therefore available through fuse2fs, but no input uses them.

## 10. Volumes with more than 2^32 blocks (EXTENTS-015/016) and 64-bit physical blocks

**What fuse2fs needs.** `EXT2_FLAG_64BITS` is always set (:4688), so a `64bit` image opens with 64-bit block numbers; extent entries store `ee_start_hi` (16 bits) and `ee_start`, `ei_leaf_hi` + `ei_leaf` (e2fsprogs:lib/ext2fs/extent.c:858-860, :874-875): block numbers past 2^48 are not representable.
**Allocation does not follow the inode** (section 5): data goal is 0 unless the previous logical block is mapped. A file in a directory located in a group past block 2^32 still gets its first data block from the lowest free block of the volume. EXTENTS-015's "allocation goal lies in a block group past 2^32" is therefore reached only if no free block exists below 2^32 (the lower groups are full) or if the file's earlier block is already mapped past 2^32.
Ways to satisfy that with this tool (code-implied, `unobserved`): fill all lower free blocks first (large files or an image whose lower region is marked used), or format so that the lower groups hold no free blocks (not an mke2fs option in this trace).
**Leaf blocks (EXT4-VAL-EXTENT-035)** are allocated at the first free block at or after `first_extent_pblk - 1` (section 6). If the file's data lies past 2^32 the leaf follows it; the leaf is past 2^32 only when its first extent is. If the free space is exhausted past the goal the search wraps to `s_first_data_block` once (alloc.c:190-192).
**Guards:** `fs_can_allocate`: free blocks must exceed the 5 % (mke2fs default `s_r_blocks_count`) reserve (or 10 % when it is 0) plus the request (:597-605); fine on a large volume.
**Memory/time:** `ext2fs_read_block_bitmap` for the whole volume at mount (:4872) - for a >16 TiB image with 4096-byte blocks the in-memory bitmap is rb-tree based and the read touches every group descriptor and bitmap (BLOCK_UNINIT groups are synthesised, e2fsprogs:lib/ext2fs/alloc.c:42-55 comment); run time and RAM `unobserved`.
`ee_len`: unaffected. e2fsck side not part of this trace.

## 11. Image without `metadata_csum` (EXTENTS-013)

fuse2fs has no code depending on the image being created with a particular profile; with `^metadata_csum` `ext2fs_extent_block_csum_set` is a no-op (csum.c:531-532), inode checksums (`ext2fs_inode_csum_set`, written inside `ext2fs_write_inode2`, inode.c:960-962) are skipped when the feature is off (traced for the call, `assumed` for the body: csum.c:694 not read), and `op_mkdir` skips the dir-block rewrite (:1489-1491). `uninit_bg`/`gdt_csum` may still be on: group-descriptor checksums are then crc16 not crc32c and `ext2fs_set_gdt_csum` still runs at unmount (section 2).
The tree built is identical to the one with `metadata_csum` except the 4 tail bytes of each non-root node are 0 (section 6).

## 12. Base layouts

**No `base_layout` line is in the inputs**: every entry is `build.by: writer` on a fresh or described volume; none starts from an image written by fuse2fs with a field edit.
The layouts below are the ones fuse2fs leaves for the forms the entries build (so a later field edit or check can start from them). All offsets inside an inode are relative to the inode start; inode size and location come from the image (mke2fs), `assumed` here (not a fuse2fs property).

| structure | location and size | value fuse2fs writes | status |
|---|---|---|---|
| inode of a new file | inode table slot `(ino-1) mod s_inodes_per_group`, `s_inode_size` bytes (128 or >=256); 160 bytes written when inode size allows | `i_mode`, `i_links_count=1`, `i_flags` includes `EXT4_EXTENTS_FL` (0x80000) when `extent`; `i_extra_isize=32` (offset 0x80); `i_crtime` offset 0x90; generation random (offset 0x64) | traced (section 3) |
| extent root in the inode | `i_block`, offset 0x28, 60 bytes: header 12 bytes, 4 entries of 12 bytes | `eh_magic=0xF30A`, `eh_max=4`, `eh_depth` 0 or 1 or more, `eh_generation=0` | traced (extent.c:256-262, :1099) |
| depth-1 root | header (`eh_entries=1`, `eh_depth=1`) + index entry `ei_block`=lblk of first leaf entry (0 after fix_parents), `ei_leaf`/`ei_leaf_hi` = leaf block | | traced (extent.c:1105-1121) |
| leaf block | one fs block, header + `eh_max` entries + 4-byte tail slot | see section 6 table for `eh_max`; checksum at `12+12*eh_max` when `metadata_csum` | traced |
| directory block (dir with extent) | one block; dir entries `.` and `..`, tail with csum if `metadata_csum` | `ext2fs_new_dir_block`; csum rewritten after generation set | traced (fuse2fs.c:1488-1503; mkdir.c:90, :135) |
| quota inodes | not created or updated: images with `quota` are refused at mount | | traced (fuse2fs.c:751-754) |
| journal | untouched when `has_journal`; the log is not written, not replayed unless `needs_recovery` (then replay by `ext2fs_run_ext3_journal`) | | traced (section 2) |
| superblock | offset 1024, 1024 bytes; `s_mnt_count`+1, `s_mtime`, `s_wtime`, `s_state` (VALID cleared while mounted, set at unmount), free block/inode counts, `s_checksum` recomputed by flush | backups rewritten (see section 2 caveat) | traced for the mount/unmount writes |
| group descriptors | per touched group: `bg_free_blocks_count`, `bg_free_inodes_count`, `bg_used_dirs_count`, flags (`BLOCK_UNINIT`/`INODE_UNINIT` cleared on use, re-set at unmount for empty groups), `bg_itable_unused`, `bg_checksum` | | traced (alloc_stats.c:34-48, :77-79; csum.c:835-866) |
| file length of the image | unchanged: fuse2fs never resizes or extends the image file; writes go to existing blocks of the image (`offset=` shifts all I/O) | | traced for absence of any resize call; `unobserved` for a sparse host file (writes into holes grow its allocation only) |

## 13. `e2fsdroid -s -f <dir>` (EXTENTS-034)

**Tool.** `contrib/android/e2fsdroid.c`; it is a library client, not a mounted file system. `-s` sets `EXT2_FLAG_SHARE_DUP` in the open flags (e2fsprogs:contrib/android/e2fsdroid.c:269-271); `-f` names the source directory (:263-265).

**Path.** `main` (:203) -> `ext2fs_open(in_file, flags, 0, 0, io_mgr, &fs)` (:301) -> `ext2fs_read_bitmaps` (:308) -> `populate_fs2(fs, EXT2_ROOT_INO, src_dir, EXT2_ROOT_INO, &fs_callbacks)` (:322) -> `populate_fs3` (e2fsprogs:misc/create_inode.c:1189) -> `__populate_fs` (:939) -> per regular file `do_write_internal` (:768) -> `copy_file` (:708) -> `try_lseek_copy`/`try_fiemap_copy`/`copy_file_chunk` -> `write_all` -> `ext2fs_file_write` (e2fsprogs:lib/ext2fs/fileio.c:418). Then `ext2fs_close_free` (:369).

**Critical guard: image I/O manager.** Without `-e`, `android_sparse_file = 1`: `io_mgr = sparse_io_manager` and the image name is wrapped as `"(<image>)"` (e2fsprogs:contrib/android/e2fsdroid.c:43, :291-296). The sparse manager (a) is `EXT2_ET_UNIMPLEMENTED` unless libext2fs was built with `ENABLE_LIBSPARSE` (e2fsprogs:lib/ext2fs/sparse_io.c:14-36); (b) otherwise imports the file as an Android sparse image, and if that fails requires block size and block count in the name (`(file):blocks:blocksize`), else returns `EINVAL` (sparse_io.c:82-124, :136-144, :206-235);
(c) on a RW open truncates the file (`O_CREAT|O_RDWR|O_TRUNC`, sparse_io.c:161-163) and writes an **Android sparse image container** at close (sparse_io.c:301-327).
So a build for a raw ext4 image must pass **`-e`** (`android_sparse_file = 0`, `unix_io_manager`, name used as is, :266-268, :297-300). The input entry has options `["-s"]` only: as written it uses the sparse manager.

**`-s` effect (traced).**
- `ext2fs_open2` creates `fs->block_sha_map` and **sets feature `shared_blocks` in the in-memory superblock** (e2fsprogs:lib/ext2fs/openfs.c:527-535). It is written at close. The record's `requires` EXT4-VAL-SUPER-010 (shared_blocks) is thereby satisfied by `-s` itself; no prior `mke2fs`/`tune2fs` step is needed for the feature bit.
- In `ext2fs_file_write` (fileio.c:469-519): only for a logical block that is not yet mapped (`!file->physblock`): SHA-512 of the **whole block buffer** (the file's buffer: for a partial last block the data padded with zeros from `load_buffer`, fileio.c:221-229); lookup in the map; if found: `physblock = old`, `BMAP_SET` (no allocation), then `ext2fs_iblk_add_blocks(+1)` and `ext2fs_write_inode`; if not found: normal allocation, then the (hash -> physblock) pair is added.
- The hash map lives per open (`fs`), spans files and blocks within one run, and is not persisted.
- The shared block is not refcounted anywhere: the bitmap bit is set once; both files' extents point to it.
- A block that is already mapped is never re-hashed; so a file that overwrites does not dedup.

**Guards on the data path.**
- All-zero blocks are skipped (holes) in every copy route: `copy_file_chunk` compares each fs block with a zero buffer and does not write it (e2fsprogs:misc/create_inode.c:458-470). "Identical content" for dedup must be non-zero.
- `SEEK_DATA/SEEK_HOLE` first, then `FIEMAP`, then plain chunk copy (create_inode.c:728-739); data is aligned to fs blocks (:496-498).
- With the `inline_data` feature a regular file gets `EXT4_INLINE_DATA_FL` at creation (create_inode.c:834-835), contents under about 60 bytes (plus EA) are inline and never reach block dedup. With `extent` and no `inline_data` the inode gets an empty extent root (:836-844). The file is created with `i_size` set first (:831) and data then copied.
- Files are processed in `scandir`+`alphasort` order (create_inode.c:965), directory recursion in the same order: deterministic block assignment: the first file in name order owns the first copy of a duplicate block, later files point to it.
- Block allocation for new (non-duplicate) blocks is the same `bmap2`/`extent_bmap` path as section 5 (lowest free block when the predecessor is unmapped), so `e2fsdroid` data blocks are placed from the start of the volume.
- Other `-` options (`-T -C -S -p -u -g`) set `android_configure` (:226-246, :272-281) and call `android_configure_fs` (not traced); the input uses none.
- `-d basefs_in` would change allocation via `base_fs_alloc_*` (not used by the input; not traced).

**Result forms (traced).** Two files with a first block of identical content: both files' first extent points at the same physical block; extent lengths: a physically contiguous run in file A is `ee_len` long, and file B's identical first block is a 1-block extent at the shared pblock unless its following blocks are also shared in order. For "a file with two identical blocks": the second block maps to the first block's physical block; the two logical blocks are logically adjacent but physically identical, so extent merging (needs `physical == e_pblk+e_len`) does not merge them: two 1-block extents. `i_blocks` counts both. e2fsck behaviour with `shared_blocks`: `unobserved` (e2fsck not part of this trace).

## 14. Per-entry trace result (what the code allows; not a judgment of the record)

| id | result of the trace |
|---|---|
| 001 | Code produces it: `op_create` on an `extent` image gives an empty extent root (section 3). |
| 002 | Regular file: code produces 1 extent per contiguous run up to 32767 blocks; 2 or 3 extents in the root only by deliberate holes (sections 5-7). Directory variant: one extent only; with `inline_data` the directory is inline (section 4). |
| 003 | Code produces 4 extents through hole writes or single-block punches of a dense 8-block file (sections 7, 8). |
| 004 | Code produces the 5th extent, root split, depth 1, one leaf of 5; leaf placement per section 6. Block sizes 1024..65536 all supported by the code. |
| 005 | Depth 1 with two leaves from 341 extents at 4096 (the 340-extent first leaf fills, then 339+2). "More than 340" is true, but the first leaf holds 339 after the split. |
| 006 | Thresholds differ: depth 1 holds up to 1357 extents at 4096 (4 leaves of 339/339/339/340 at most); the record's 1021..1360 range partly falls in depth 1 (up to 1357) and depth 2 (from 1358). |
| 007 | Depth 2 from 1358 extents at 4096; depth 3 and 4: no code cap, thresholds `unobserved` (section 6). |
| 009, 010 | No depth guard in split; sizes in section 6; time/space `unobserved`. 010 needs `mke2fs -b 1024` in the image (the record's `requires` lists it). |
| 011 | Leaf with exactly `eh_max` extents plus one in the next leaf: after a sequential append the first leaf holds `eh_max-1` (section 6). A first leaf with exactly `eh_max` entries is reached only before the 341st extent; one more in a following leaf needs a mid-file insert or another route. |
| 012 | Append split gives new leaf of 2 entries (not 1); middle insert gives halves (section 6). "one entry" fill is reachable only by punching a leaf down. |
| 013 | Same as 004 on an image without `metadata_csum` (section 11). |
| 015, 016 | Allocation is not group-local; reachable only as in section 10. |
| 017 | NOT reachable via fuse2fs: merge cap 32767 (section 5). |
| 018 | Reachable: gives several extents (32767 + ...). |
| 025 | Constructible only as discussed in section 6; `unobserved`. |
| 026 | Code leaves the 1-3 extent leaf uncollapsed (section 8). |
| 034 | e2fsdroid requires `-e` for a raw image; `-s` sets `shared_blocks`; zero blocks are skipped (section 13). |

## 15. Traps (what a build written from what an option is *for* would miss)

1. **`e2fsdroid` without `-e` opens an Android-sparse I/O manager**, truncates the image file and writes a sparse container (or fails with `EINVAL`/`UNIMPLEMENTED`). The input lists only `-s`. (e2fsprogs:contrib/android/e2fsdroid.c:291-300; sparse_io.c:14-36, :161-163, :325)
2. **`e2fsdroid -s` sets `shared_blocks` by itself** (openfs.c:534); a plan that adds a `tune2fs -O shared_blocks` step or treats SB-097 as a separate prerequisite is redundant, and the result is not the same as a hand-edited feature word on an image with no sharing.
3. **fuse2fs refuses images with `quota`, `verity`, `encrypt`, `casefold`, or with `s_state & ERROR_FS`** (fuse2fs.c:751-772). A base with these cannot be modified by fuse2fs. fuse2fs also never updates quota usage.
4. **No journaling**: a `has_journal` image mounts RW with a warning; data/metadata are not journaled and `needs_recovery` makes fuse2fs replay the log (changing the image) unless `-o norecovery` (read-only).
5. **Merge cap 32767**: no write-built initialized extent has `ee_len = 32768`; 32768 contiguous blocks make (32767, 1) (extent.c:1407).
6. **Allocation goal is "first free block" unless the previous block is mapped**, not the inode's group (bmap.c:248-251, alloc.c:184-186). Group-local or past-2^32 placement (015/016) is not obtained by locating the directory in that group. `fallocate` is group-local (fallocate.c:703-710) but gives unwritten extents.
7. **Writes allocate zero blocks**: sparse results need real holes (seek, truncate growth, punch), never zero-filled writes. (fileio.c:445-519; compare `e2fsdroid`/`mke2fs -d`, which skip zero blocks, create_inode.c:462)
8. **`fallocate` makes unwritten extents of max 32767 blocks** (never initialized, never 32768), and `punch` needs `KEEP_SIZE`; sub-block punches only zero bytes.
9. **Append leaf split yields eh_max-1 / 2 entries** (not half/half and not 1): fill levels "one entry" and "half" need different operations; the 1021/1360 thresholds shift to 1357/1358 at 4096 (`4*eh_max-3`).
10. **Root split moves all four extents to the new leaf**; the leaf is allocated near the *first data block of the file* (goal first pblk - 1), so with data starting right after metadata the leaf block is placed *before* the data (or just after, if that slot is used).
11. **No collapse on punch/truncate**: removing extents never returns a tree to depth 0 unless the last entry goes; a depth-1 tree with 1-3 extents stays depth 1 (this is what 026 needs, but a build that expects fuse2fs to produce a fully collapsed inode from a punch will not get it).
12. **`op_truncate` returns success even when it fails** (fuse2fs.c:2628). Verify truncation by re-reading.
13. **`inline_data` image**: `mkdir` makes inline directories, `op_create` does not inline files; mixed expectations break EXTENTS-002's directory variant. e2fsdroid and `mke2fs -d` *do* inline files.
14. **`fs_can_allocate` reserve**: even `create` is refused when free blocks <= reserved + n (default reserved = `s_r_blocks_count`, or 10 % of the volume if 0), so a nearly full image refuses file creation (fuse2fs.c:597-605). `FUSE2FS_ALLOC_ALL_BLOCKS` disables it.
15. **Unmount flips `BLOCK_UNINIT`/`INODE_UNINIT`/`itable_unused`** on groups with `gdt_csum`: a "fresh mke2fs" group descriptor state is not preserved by a mount/unmount cycle even if no file touched the group (csum.c:842-857). Backups are rewritten too (closefs.c:390-399).
16. **Mount state**: while mounted `VALID_FS` is cleared (fuse2fs.c:4899); an image captured before `op_destroy` is flagged "not cleanly unmounted" (`unobserved` which tools copy it that way).
17. **Per-record buildability limits not decided by code**: FUSE request sizes/order, `FALLOC` support in the compiled binary, FUSE version, `/dev/fuse` access, root or `allow_other` requirements, and the time to create 2.4 M to 199 M extents are `unobserved` (Phase 2).

## 16. Unobserved (Phase 2)

- FUSE write request sizes and order for block sizes below or above the page size; whether single-block writes at bs 1024/2048 arrive as single-block `op_write` calls.
- Whether the compiled fuse2fs has `SUPPORT_FALLOCATE` and which FUSE ABI (2.9 vs 3).
- Exact depth-3/4/5 extent-count thresholds for each block size (rules in section 6; simulate or build).
- Whether a clean `op_release`/`op_destroy` always produces the shape in section 12 (flush ordering).
- Cost/feasibility of 2.37 M and 199 M extent builds; RAM and time of mounting a >16 TiB image.
- e2fsck's view of any of the produced forms (not a trace task).
- Directory growth (`ext2fs_link` expand) path for EXTENTS-002's "2 or 3 extents in a directory" variant: not traced (`ext2fs_expand_dir` not read).
- `ext2fs_inode_csum_set` body and `ext2fs_punch_ind` (block-mapped punch): not read; no input needs them.

<!-- trace round 2026-12-11 -->
# Trace round (whole catalog), 2026-12-11

## Corrections

Pointers are `e2fsprogs:` at v1.47.4 unless marked. Marks: `traced` / `documented` / `unobserved`.

**C1. Backup superblocks and backup group descriptors are NOT rewritten by fuse2fs or e2fsdroid.** Existing trace section 2 ("Writes at mount"): "fuse2fs sets neither flag at open (flags above), so backup superblocks and backup descriptors are rewritten at every flush (`traced` for flags; `assumed` that SUPER_ONLY ...)"; section 12 row "superblock": "backups rewritten"; trap 15: "Backups are rewritten too (closefs.c:390-399)".
Right value: `ext2fs_open2` sets `fs->flags |= EXT2_FLAG_MASTER_SB_ONLY` for every opener ("don't overwrite sb backups unless flag is explicitly cleared", e2fsprogs:lib/ext2fs/openfs.c:148-149). Nothing in `lib/`, `misc/` or `contrib/` clears it except `tune2fs` (e2fsprogs:misc/tune2fs.c:3329); fuse2fs.c and e2fsdroid.c never mention it (traced: Grep `MASTER_SB_ONLY` over lib, misc, contrib). So `ext2fs_flush2` skips every backup superblock (e2fsprogs:lib/ext2fs/closefs.c:390) and writes the group descriptor table only for group 0 (:399); the one exception is `meta_bg` images, where `new_desc_blk` is written for every group (:405-411). Backup superblocks and backup descriptor tables keep the bytes mke2fs wrote (their `s_state` has VALID_FS cleared and `needs_recovery` cleared, because `ext2fs_flush2` writes backups with `s_state &= ~VALID_FS` and `journal_needs_recovery` cleared, closefs.c:327-328, :355-413; `s_block_group_nr` = group number, closefs.c:263). Free counts, group flags (`BLOCK_UNINIT`/`INODE_UNINIT`), `s_free_*`, `s_mnt_count`, `s_mtime`, `s_wtime` in the backups stay stale. `traced`.
The "`assumed` SUPER_ONLY" is settled: `ext2fs_close2` (called by fuse2fs `main` at exit, e2fsprogs:misc/fuse2fs.c:4991, and by e2fsdroid, e2fsprogs:contrib/android/e2fsdroid.c:369) adds `bytes_written>>10 + (desc_blocks+1)/(bs/1024)` KiB to `s_kbytes_written` and, if the flags are not DIRTY, sets `SUPER_ONLY|DIRTY`, then flushes: a primary-superblock-only write (e2fsprogs:lib/ext2fs/closefs.c:496-512). This only happens when `s_kbytes_written != 0` and `bytes_written > 0` (:496-499). mke2fs sets `s_kbytes_written = 1` when flex_bg, huge_file, gdt_csum, dir_nlink, metadata_csum or extra_isize is on (e2fsprogs:misc/mke2fs.c:3360-3366), so every default-ext4-profile image qualifies. After a fuse2fs run the primary superblock is therefore written once more at exit, after `op_destroy`'s flush. `traced`.

**C2. `-o ro` and `shared_blocks` still modify the image.** Existing section 2: "`-o ro` makes every build impossible (write ops return -EROFS or libfuse rejects)" and the guard row "feature `shared_blocks` | forced read-only (`ro=1`)". `ro` only adds `-oro` to the libfuse arguments (e2fsprogs:misc/fuse2fs.c:4920-4921) and sets `fctx.ro`; `global_fs->flags` keeps `EXT2_FLAG_RW`, so the mount-time superblock update (`s_mnt_count++`, `s_mtime`, VALID_FS cleared, flush, :4896-4907) and `op_destroy` (`VALID_FS` set, `ext2fs_set_gdt_csum`, flush, :793-805) run for a `ro` mount and for a `shared_blocks` image, both rewriting the primary superblock and group descriptors. Only `norecovery` on a needs_recovery image clears `EXT2_FLAG_RW` (:4833). `traced`.

**C3. Section 7, "Truncating to `<` size punches `[ceil(size/bs), ~0]`".** `ext2fs_file_set_size2` punches only when `truncate_block < old_truncate` (both `ceil(size/bs)`); a shrink inside the last block only zeroes the tail past the new size (e2fsprogs:lib/ext2fs/fileio.c:679-687). Truncating to 0 an already-empty (size 0) file does not call `ext2fs_punch`.

**C4. Section 13 / trap 2: "`-s` sets `shared_blocks` ... It is written at close."** `ext2fs_open2` sets the bit in memory without marking the superblock dirty (e2fsprogs:lib/ext2fs/openfs.c:527-535). The bit reaches disk only if something later flushes the superblock: an inode or block allocation/free (`ext2fs_*_alloc_stats2` mark it dirty, e2fsprogs:lib/ext2fs/alloc_stats.c:52, :83), or the `s_kbytes_written` branch of `ext2fs_close2` (C1: needs `bytes_written > 0` and `s_kbytes_written != 0`). `e2fsdroid -e -s image` with nothing else to do writes nothing, so the feature bit is not stored. `traced`; whether a given invocation wrote bytes is `unobserved`.

## 17. Mount options and mount state not covered above

| option / condition | effect | pointer | mark |
|---|---|---|---|
| `-o acl` | `ff->acl=1`: `FUSE_CAP_POSIX_ACL` requested in `op_init` (only `#ifdef FUSE_CAP_POSIX_ACL`) and `propagate_default_acls` active | e2fsprogs:misc/fuse2fs.c:4555, :965-968, :1208 | traced; kernel use of the cap `unobserved` |
| `-o noacl`, none | `acl=0`: no propagation. The default is 0 (`memset(&fctx,0)`), not the `acl` in `s_default_mount_opts` | e2fsprogs:misc/fuse2fs.c:4691, :4556 | traced |
| `s_default_mount_opts` | never read (no occurrence in fuse2fs.c). mke2fs.conf `default_mntopts = acl,user_xattr` (e2fsprogs:misc/mke2fs.conf.in:3) has no effect on fuse2fs | grep | traced |
| `-o user_xattr`, `noblock_validity`, `nodelalloc` | accepted and dropped (`FUSE2FS_IGNORED`) | e2fsprogs:misc/fuse2fs.c:4558-4560, :4595 | traced |
| `-o nouser_xattr` | not a fuse2fs key: passed to libfuse and the kernel; fuse2fs implements no `user.` on/off switch (xattr ops never test a user_xattr flag). A "nouser_xattr" state cannot be produced by fuse2fs | e2fsprogs:misc/fuse2fs.c:2993-3004, :3158-3250 | traced; what libfuse does with the unknown key `unobserved` |
| `-o kernel` | `acl=1`; adds `allow_other,default_permissions,suid,dev`; `want_check_owner()` false so fuse2fs does no permission checks of its own | e2fsprogs:misc/fuse2fs.c:4932-4940, :620-630, :703-704 | traced |
| `-o fakeroot` | `is_superuser()` true for everyone; adds `-onodev -onosuid` where compiled | e2fsprogs:misc/fuse2fs.c:613-618, :4923-4930 | traced |
| no `-o kernel`, no `-o fakeroot` | fuse2fs does the owner/mode checks itself with the request uid/gid (`check_inum_access`: owner, then group by primary gid only, then other) | e2fsprogs:misc/fuse2fs.c:666-745 | traced |
| env `E2FSPROGS_FAKE_TIME` / `SOURCE_DATE_EPOCH` | read by `ext2fs_open2`: sets `fs->now`; changes `s_wtime`, `ext2fs_write_new_inode` default times, `ext2fs_set_dtime`. Does NOT change fuse2fs's own timestamps (`get_now` = `clock_gettime`) | e2fsprogs:lib/ext2fs/openfs.c:152-160; e2fsprogs:lib/ext2fs/ext2fsP.h:29-34; e2fsprogs:misc/fuse2fs.c:419-428 | traced |
| `/dev/urandom` unreadable | `next_generation` stays 0: every new inode has `i_generation` 0, 1, 2... | e2fsprogs:misc/fuse2fs.c:4514-4529, :4910 | traced |

**Superblock states fuse2fs leaves** (`s_state` at offset 0x3A, `s_mnt_count` 0x34, `s_mtime` 0x2C, `s_wtime` 0x30):

| moment | s_state | other | pointer |
|---|---|---|---|
| after mount, before any op (RW) | `VALID_FS` (1) cleared; `ERROR_FS` bit unchanged | `s_mnt_count`+1, `s_mtime`=now; flushed (primary only, C1) | e2fsprogs:misc/fuse2fs.c:4896-4907 |
| after clean `op_destroy` | `VALID_FS` set; `ERROR_FS` set iff `s_error_count != 0` | `ext2fs_set_gdt_csum`; then the close-time primary write (C1) | e2fsprogs:misc/fuse2fs.c:793-805 |
| process killed, no `op_destroy` | whatever the last flush wrote: VALID_FS clear | `needs_recovery` is never set by fuse2fs (traced: no setter in fuse2fs.c) | traced |
| after `translate_error` with `is_err` | `ERROR_FS` (2) set, flushed at once (`ext2fs_flush`, flags 0) | see error block table | e2fsprogs:misc/fuse2fs.c:5163-5166 |

Which flushes happen between mount and kill (STATE-003 route 1): `op_release` of a handle opened for write (`ext2fs_flush2(EXT2_FLAG_FLUSH_NO_SYNC)`, :2894-2895), `op_fsync`, `op_rename` (always, :2179), `translate_error`. Metadata of `create`/`mkdir`/`symlink`/`link`/`unlink`/`setxattr`/`chmod` ops sits in libext2fs memory (bitmaps, group descriptors, superblock counts) and in the unix_io write-back cache (`cache->dirty = !writethrough`, e2fsprogs:lib/ext2fs/unix_io.c:1355; cache sized by fuse2fs, default `min(32 MiB, RAM/20)`) until a flush. The primary superblock is written by `write_primary_superblock`: it compares the new 1024 bytes with `fs->orig_super` and writes only the changed 16-bit word runs with `io_channel_write_byte` (e2fsprogs:lib/ext2fs/closefs.c:192-233; fallback to a `-SUPERBLOCK_SIZE` block write when `write_byte` is unimplemented, as with `-o directio`), and `unix_write_byte` first flushes and invalidates the whole write-back cache (e2fsprogs:lib/ext2fs/unix_io.c:1429-1435); a block write with `count < 0` or `count > 4` does the same (unix_io.c:1325-1330). A flush in which no superblock word changed (same `s_wtime` second, no count changed) therefore does not push the cache out. Image bytes at a SIGKILL are: everything up to the last flush that changed a superblock word, nothing of the cached blocks after (`unobserved` which flush was last; the host page cache is outside the process). Journal untouched, no orphan list entries are ever written (traced: no `s_last_orphan` write; only a warning when it is non-zero, :4891-4893).

**Error block (STATE-010 route 0).** `translate_error` (e2fsprogs:misc/fuse2fs.c:5010-5171) marks the superblock only when `is_err`: `EXT2_ET_DIR_NO_SPACE`; the corruption set (`EXT2_ET_FILESYSTEM_CORRUPTED`, `DIR_CORRUPTED`, `INODE_CORRUPTED`, `CORRUPT_SUPERBLOCK`, `EA_INODE_CORRUPTED`, magic errors, ... -> `-EUCLEAN`); host errno `EIO`, `EILSEQ`, `EUCLEAN`; and every other ext2 error code >= 256 not listed (-> `-EIO`). Not marked: `ENOSPC`-class (`BLOCK_ALLOC_FAIL`, `INODE_ALLOC_FAIL`, `EA_NO_SPACE`, `TOOSMALL`), `FILE_NOT_FOUND`, `FILE_EXISTS`, `EA_KEY_NOT_FOUND`, `FILE_TOO_BIG`, errno < 256 in general. Fields written (offsets from e2fsprogs:lib/ext2fs/ext2_fs.h:743-754): `s_error_count` (0x194) +1; first error only if `s_first_error_time == 0`: `s_first_error_time` (0x198, +`_hi`), `s_first_error_ino` (0x19C) = inode argument (0 for most call sites), `s_first_error_block` (0x1A0, u64) = the ext2 error code, `s_first_error_func` (0x1A8, 32 bytes, `strncpy` of `__FILE__`, so the build's source path, not a function name; no NUL when the path is >= 32 bytes), `s_first_error_line` (0x1C8); always `s_last_error_time` (0x1CC), `_ino` (0x1D0), `_line` (0x1D4), `_block` (0x1D8, u64), `_func` (0x1E0); `s_state |= ERROR_FS`. `s_first_error_errcode`/`s_last_error_errcode` (the u8 fields at e2fsprogs:lib/ext2fs/ext2_fs.h:772-773) are not written. Afterwards `fs_writeable()` is false: every op that calls `check_inum_access`/`check_iflags_access` with W_OK/A_OK returns `-EROFS` (:608-611, :643-644, :676-677); `op_destroy` still sets `VALID_FS|ERROR_FS`. A remount is refused by `fuse2fs_check_support` (`s_state & ERROR_FS`, :768-772). traced.
What raises such an error from a host-side action (deleting a backing-file region, a sparse hole read as zeros) is `unobserved`: a zeroed inode table block reads as inodes with mode 0, which `ext2fs_namei` and the op code may or may not report.

## 18. Timestamps, version and owner fields written by every create path (op_create, op_mkdir, op_symlink, op_mknod)

All four call `init_times()` after the new inode is written once by libext2fs, then rewrite the 160-byte large-inode structure (e2fsprogs:misc/fuse2fs.c:443-453, :3578-3584, :1479-1482, :1918-1921, :1371-1373). Inode offsets (from e2fsprogs:lib/ext2fs/ext2_fs.h:452-504 and the field order): `i_mode` 0x00, `i_uid` 0x02, `i_atime` 0x08, `i_ctime` 0x0C, `i_mtime` 0x10, `i_dtime` 0x14, `i_gid` 0x18, `i_links_count` 0x1A, `i_flags` 0x20, `l_i_version` 0x24, `i_block` 0x28, `i_generation` 0x64, `i_file_acl` 0x68, `l_i_uid_high` 0x78, `l_i_gid_high` 0x7A, `i_extra_isize` 0x80, `i_ctime_extra` 0x84, `i_mtime_extra` 0x88, `i_atime_extra` 0x8C, `i_crtime` 0x90, `i_crtime_extra` 0x94, `i_version_hi` 0x98, `i_projid` 0x9C.

| field | value | pointer |
|---|---|---|
| `i_atime/ctime/mtime` | `clock_gettime(CLOCK_REALTIME)` seconds, stored as the low 32 bits | misc/fuse2fs.c:419-428, :364 |
| `*_extra` (when the field fits, see below) | `(tv_nsec << 2) | epoch`, `epoch = ((sec - (s32)sec) >> 32) & 3` | misc/fuse2fs.c:320-326 |
| `i_crtime`, `i_crtime_extra` | same value, written only if they fit | misc/fuse2fs.c:370-380 |
| `l_i_version` (0x24), `i_version_hi` (0x98) | 64-bit counter `ver = lo | hi<<32` (hi only if it fits); `++ver` once per `init_times`, `update_ctime`, `update_mtime`; a new inode ends at 1 | misc/fuse2fs.c:430-441 |
| `i_generation` | `ff->next_generation++` (random start) | misc/fuse2fs.c:3578, :4910 |
| `i_extra_isize` | 32 (`sizeof(struct ext2_inode_large)` 160 minus 128), only stored on inodes larger than 128 bytes | misc/fuse2fs.c:3554; lib/ext2fs/inode.c:1066 |
| `i_projid` | 0 | memset |
| uid/gid | request uid; gid = request gid, or the parent's gid when the parent has `S_ISGID`; split as `i_uid` low 16 bits + `l_i_uid_high` = `uid >> 16` (same for gid) | misc/fuse2fs.c:1229-1263; lib/ext2fs/ext2_fs.h:543-544 |

**"Fits" rule** (`EXT4_FITS_IN_INODE`): `offsetof(field) + sizeof(field) <= 128 + i_extra_isize` of the inode as read from disk (misc/fuse2fs.c:314-318). Required `i_extra_isize`: `i_ctime_extra` >= 8, `i_mtime_extra` >= 12, `i_atime_extra` >= 16, `i_crtime` >= 20, `i_crtime_extra` >= 24, `i_version_hi` >= 28, `i_projid` >= 32. On a 128-byte inode `i_extra_isize` is not stored (0): none fit. traced.

**Clamp** (every `EXT4_INODE_SET_XTIME`, used by `init_times`, `update_ctime`, `update_mtime`, `op_utimens`): `sec < INT32_MIN` becomes `INT32_MIN`; with the `*_extra` field present `sec > (2^34 - 1) + INT32_MIN = 0x37FFFFFFF` becomes `0x37FFFFFFF`; without it `sec > INT32_MAX` becomes `INT32_MAX` (misc/fuse2fs.c:343-357; lib/ext2fs/ext2_fs.h:804-806). The clamp also applies to atime/mtime set by `touch -d`. traced.

**Stored form for a given `sec` with the extra field** (u32 raw = `sec mod 2^32`; `epoch = floor((sec + 2^31) / 2^32)`):

| sec | raw u32 | epoch (bits 0-1 of `*_extra`) |
|---|---|---|
| -2147483649 (EXT4-VAL-TIME-007) | clamped to -2147483648: 0x80000000 | 0 |
| -2147483648 ..2147483647 (1901..2038, EXT4-VAL-TIME-002/003) | `sec mod 2^32` | 0 |
| 2147483648 .. 6442450943 (2038..2174; 2070-01-01 = 3155760000, EXT4-VAL-TIME-003) | `sec mod 2^32` | 1 |
| 6442450944 .. 10737418239 (2174..2310; 2200-01-01, TIME-006) | `sec mod 2^32` | 2 |
| 10737418240 .. 0x37FFFFFFF (2310..2446; 2350-01-01, TIME-008) | `sec mod 2^32` | 3 |
| 16299260424191 (TIME-017) | clamped to 0x37FFFFFFF: raw 0x7FFFFFFF | 3 |
| any sec on a 128-byte inode | clamped to INT32_MAX at most; no epoch | n/a |

The nanosecond field is `tv_nsec << 2`; `touch -d <date>` passes 0, so the extra word is just the epoch. Whether the FUSE layer rounds `tv_nsec` (FUSE 3: `conn->time_gran = 1`, :970-974) is `unobserved`.
`op_utimens` (misc/fuse2fs.c:3680-3752): `UTIME_NOW` -> `get_now`; `UTIME_OMIT` skips the field; atime and mtime are set from the request; then `update_ctime` sets `i_ctime` = now and ++version; `i_crtime` is never touched; the op needs W_OK (and A_OK only if both are NOW). EXT4-VAL-TIME-002..008 are `touch -d` (one of atime/mtime, or both; ctime is always now).
`op_chmod`, `op_chown`, `op_link`, `op_setxattr`, `op_removexattr`, ioctls: `update_ctime` (ctime = now, ++version) only; `op_unlink`/`op_rmdir`/`op_symlink`/`op_create`/`op_mkdir`/`op_mknod`/`op_link`/`op_rename`: parent `update_mtime` (mtime+ctime = now, ++version). `op_write`, `op_truncate`: `update_mtime` on the file. traced.

## 19. op_chmod, op_chown (INODE-020, EXT4-VAL-INODE-024)

`op_chmod` (misc/fuse2fs.c:2372-2444): `i_mode = (i_mode & ~0xFFF) | (mode & 0xFFF)`: the type nibble is kept, setuid/setgid/sticky (04000/02000/01000) are taken from the request as is. For a non-superuser caller whose primary gid is not the file's gid (and, FUSE 3, whose supplementary groups do not hold it either), `S_ISGID` is cleared (:2416-2423); root (uid 0) or `fakeroot`, and `-o kernel` for the owner check (:2406), skip these. The ACL xattrs are not read or rewritten (traced: no xattr call in the function): `i_mode` group bits and `system.posix_acl_access` stay independent. Result for 4755, 2755, 1777 on files and directories: `i_mode` low 12 bits equal to the requested mode. traced; what the kernel sends for `chmod` on a file with ACLs `unobserved`.
`op_chown` (:2446-2517): `owner != ~0` sets uid, `group != ~0` sets gid, split into 16+16 bits as in section 18 (uid 65536 -> `i_uid` 0, `l_i_uid_high` 1; uid 70000 -> `i_uid` 0x1170, high 1). `i_mode` is NOT modified (setuid/setgid bits survive a chown at the fuse2fs layer; whether the kernel clears them first `unobserved`). Without `-o kernel`/`fakeroot`: only root may change the uid, and only the owner/root the gid, with no group-membership check (:2484-2501). traced.

## 20. Symlinks: op_symlink -> ext2fs_symlink (EXT4-VAL-SYMLINK-001..011, EXT4-GRD-DIR-017)

**Path.** `op_symlink` (misc/fuse2fs.c:1828-1931): `fs_can_allocate(1)` -> `ext2fs_namei(parent)` -> `check_inum_access(parent, A_OK|W_OK)` -> `ext2fs_symlink(fs, parent, 0, name, target)`; on `EXT2_ET_DIR_NO_SPACE` -> `ext2fs_expand_dir(parent)` and `ext2fs_symlink` again; then `update_mtime(parent)`; then re-lookup the child and rewrite uid, gid, `i_generation`, times via `init_times` (the inode keeps mode `LNK|0777` from libext2fs).
**Guards and rules in `ext2fs_symlink`** (e2fsprogs:lib/ext2fs/symlink.c:47-201), `ino` is passed as 0:

| condition | outcome | pointer |
|---|---|---|
| `strnlen(target) >= blocksize` | `EXT2_ET_INVALID_ARGUMENT` -> `-EINVAL`, nothing written, no error state | symlink.c:65-69; fuse2fs.c:5026-5029 |
| `target_len < 60` | fast symlink: target + NUL copied into `i_block` (0x28), `i_size` = len, `i_blocks` 0, `i_flags` 0 (no EXTENTS_FL, no INLINE) | symlink.c:81, :111-113 |
| `target_len >= 60` and `inline_data` | tries inline: inode written with `EXT4_INLINE_DATA_FL` (0x10000000), `ext2fs_inline_data_set`: <= 60 bytes all in `i_block` (no NUL); more: first 60 bytes in `i_block`, rest in the `system.data` entry in the inode body | symlink.c:110-126; lib/ext2fs/inline_data.c:552-582 |
| inline capacity | `size <= 60 + ext2fs_xattr_inode_max_size`; for a 256-byte inode with `i_extra_isize` 32 and no other xattrs that is 60 + 68 = 128 bytes (`(256-160-4) - 20 - 3 - 4 = 65`, rounded to 68); 129 or more: `EXT2_ET_INLINE_DATA_NO_SPACE` and the code falls to the block form | inline_data.c:570-572; ext_attr.c:1246-1267 |
| 128-byte inode with `inline_data` | `ext2fs_xattr_inode_max_size` returns `INLINE_DATA_NO_SPACE` for every size > 60 -> block form (mke2fs refuses `inline_data` with `-I 128`, so unreachable for fresh images) | ext_attr.c:1239-1244 |
| block form (`>= 60` without inline, or inline failed) | data block = `ext2fs_new_block2(goal)`, where goal = `ext2fs_find_inode_goal(fs, 0, ...)`: with `ino` 0 the group is `(0-1)/ipg` (unsigned, huge), so the goal is past the volume and `ext2fs_new_block3` takes `s_first_data_block`: the LOWEST FREE BLOCK of the volume, not the inode's group. Content = target padded with zeros to the block. `i_blocks` = 1 block; with `extent`: `EXTENTS_FL` + one extent `[0,1)->blk` via `ext2fs_bmap2(BMAP_SET)`; without: `i_block[0]` = blk | symlink.c:83-89, :131-141, :155-164; e2fsprogs:lib/ext2fs/ext2fs.h:2213-2216; alloc.c:184-186 |
| `fs->umask` | not used | n/a |
| dirent | `ext2fs_link(..., EXT2_FT_SYMLINK)` WITHOUT `EXT2FS_LINK_EXPAND`; file-type byte 7 only if `filetype` is on | symlink.c:186; lib/ext2fs/link.c:256-258 |
| directory full | `ext2fs_symlink` fails after allocating, rolls back the bitmaps (`drop_refcount`) and fuse2fs retries after `ext2fs_expand_dir`; the first attempt's inode and block bytes were already written (stale, bitmap clear) and are normally overwritten by the second attempt, which picks the same inode and block | symlink.c:166-199; fuse2fs.c:1881-1889 |

Because `fs_can_allocate(1)` is required even for a fast symlink, symlink creation is refused on an image with free blocks <= reserve + 1.
Host limits that are not fuse2fs's: `symlink(2)` targets longer than `PATH_MAX` (4096) are refused by the host before fuse2fs, so "block size minus 1" (EXT4-VAL-SYMLINK-005) and the refused "block size" length reach fuse2fs only for block sizes <= 4096 (`unobserved`, VFS). Name and target bytes are never validated (0x80..0xFF, leading/trailing `/`, `..` are stored as given, EXT4-VAL-SYMLINK-009). traced.

## 21. Special files: op_mknod (INODE-002)

Accepts only chr, blk, fifo, sock; a regular-file mknod returns `-EINVAL` (:1316-1327). Needs `fs_can_allocate(2)`. Writes the dirent first (`ext2fs_link`, EXPAND), then the inode: `i_mode` = request mode, `i_links_count` 1, `i_extra_isize` 32, uid/gid, `i_block[1] = dev` when `dev & ~0xFFFF` else `i_block[0] = dev` (the raw `dev_t` passed by FUSE), no extent root and no `EXTENTS_FL` (the inode body is memset 0), `i_size` 0, `i_blocks` 0; then `init_times`, `ext2fs_inode_alloc_stats2`, `propagate_default_acls` (copies a parent default ACL to the node, section 22) (misc/fuse2fs.c:1265-1389). traced. The dirent exists before the inode is initialised and before the inode bitmap bit is set (:1341-1379), same order in `op_create` (:3540-3586).

## 22. Extended attributes and ACLs (ACL-*, XATTR-*, EXT4-VAL-INODE-012, INLINE-6009, SYMLINK-7040)

**Entry guards.** `op_setxattr`: flags other than CREATE/REPLACE -> `-EOPNOTSUPP`; name must start with `user.`, `trusted.`, `security.`, `gnu.` or `system.` else `-EINVAL` (get/remove: `-ENODATA`); the image needs the `ext_attr` feature (`xattr`) else `-ENOTSUP` (an `inline_data` image without `ext_attr` is refused too, although `ext2fs_xattrs_open` itself would accept it, e2fsprogs:lib/ext2fs/ext_attr.c:1753-1755); `check_inum_access(W_OK)` with `-EACCES` turned into `-EPERM`; after a successful set `update_ctime` (also when libext2fs skipped the write because the value was identical, ext_attr.c:1622-1634). No size limit in fuse2fs (host limit 65536). `op_removexattr`: empty key returns 0; needs `fs_can_allocate(1)`; a missing key returns `-ENODATA` EXCEPT a missing name beginning `security.` returns 0 (a comment says ACLs; the code tests `security.`, whereas ACLs are `system.posix_acl_*`) (misc/fuse2fs.c:3158-3346). traced.

**Name -> index** (`ea_names`, tried in this order, e2fsprogs:lib/ext2fs/ext_attr.c:393-428): `gnu.` 10; `system.posix_acl_default` 3; `system.posix_acl_access` 2; `system.richacl` 8 (empty short name); `security.` 6; `trusted.` 4; `system.` 7; `user.` 1. So `system.foo` -> index 7 name `foo` (XATTR-4000), `system.richacl` -> index 8 with an EMPTY name, `gnu.translator` -> index 10 name `translator` (EXT4-VAL-INODE-012), ACL names -> index 2/3 with an empty name. A name that matches no prefix cannot reach libext2fs (index 0 is unreachable through fuse2fs). traced.

**Placement** (`ext2fs_xattr_set`, ext_attr.c:1591-1701; sizes: entry = `(16 + name_len + 3) & ~3`, value = `(len + 3) & ~3`):
- `ibody_free = inode_size - 128 - extra_isize - 8 - sum(entries and values already in the body)`, `extra_isize` from the inode, or if 0: `s_want_extra_isize`, or 4 (the write then stores that `i_extra_isize`, ext_attr.c:770-780); 128-byte inode: `ibody_free = 0`. For a 256-byte inode with `i_extra_isize` 32: 88 bytes.
- A new attribute goes to the inode body if `entry + value <= ibody_free`, else to the external block if it fits there (`bs - 32 - 4 - used`), else `EXT2_ET_EA_NO_SPACE` (-> `-ENOSPC`, not an error state); with `ea_inode` on, a value longer than `bs - 56` or one that fits nowhere goes to an EA inode (`xattr_create_ea_inode`, ext_attr.c:1275-1324). `system.data` can only live in the body.
- An existing attribute that grows past the body moves to the block (entries there are sorted by index, then name length, then name bytes); one that shrinks is moved from block to body only if it then fits.
- Body layout: magic `0xEA020000` at `128 + extra_isize` (0xA0 for 32), entries after it, the whole area zeroed and rewritten at each write (an empty set leaves magic + zeros); in-body entries have `e_hash` 0 and `e_value_offs` relative to the first entry; values are packed from the end of the area downwards.
- Block layout: 32-byte header (`h_magic 0xEA020000`, `h_refcount` 1, `h_blocks` 1, **`h_hash` 0**: `ext2fs_ext_attr_block_rehash` has no caller in lib/ext2fs, grep), entries from offset 32 with `e_hash` filled, values packed from the block end, `e_value_offs` relative to the block start; checksum in the header when `metadata_csum` (`ext2fs_ext_attr_block_csum_set`, body at e2fsprogs:lib/ext2fs/csum.c:165 not read). traced.
- The block is allocated lazily by `prep_ea_block_for_write` (ext_attr.c:502-562): goal `ext2fs_find_inode_goal(ino, inode, 0)` (for an inode with no blocks: first block of the inode's group, rounded down to the flex group; for an extent-mapped file with an extent at logical 0: that extent's physical block), `ext2fs_alloc_block2` (zeroes the block), `i_file_acl` set, `i_blocks` +bs/512, `bg_free_blocks_count`, `s_free_blocks_count`. Removing the last block attribute leaves an EMPTY block (header only, `i_file_acl` kept): the block is freed only when `ibody_count == count` and there never was a block, or via `ext2fs_free_ext_attr` on inode deletion (ext_attr.c:805-849). traced.
- An identical value is not rewritten (ext_attr.c:1622-1634).

**ACL value conversion** (`system.posix_acl_access` / `system.posix_acl_default`, unless the handle is RAW; fuse2fs never sets RAW): input must have `a_version == 2` (POSIX_ACL_XATTR_VERSION), length `4 + 8n`, `n > 0`, every tag one of USER_OBJ 1, USER 2, GROUP_OBJ 4, GROUP 8, MASK 0x10, OTHER 0x20 (else EINVAL, which `translate_error` passes as `-EINVAL`). Disk form: `a_version` = 1 (4 bytes), USER_OBJ/GROUP_OBJ/MASK/OTHER as 4-byte `{tag u16, perm u16}`, USER/GROUP as 8-byte `{tag, perm, id u32}`. No ordering, mask-presence or "equals the mode bits" test (ext_attr.c:581-635). So the 28-byte buffer of ACL-701 becomes 16 bytes `01 00 00 00 | 01 00 06 00 | 04 00 04 00 | 20 00 00 00`. No mode bit is changed by `op_setxattr` (traced: no `i_mode` write). traced.

**Default ACL propagation** (`propagate_default_acls`, misc/fuse2fs.c:1201-1227, active only with `-o acl`/`-o kernel`): called from `op_create`, `op_mknod`, `op_mkdir`. Returns immediately for directories (`S_ISDIR(mode)`): a subdirectory does NOT inherit the default ACL through fuse2fs. For any other node: reads the parent's `system.posix_acl_default` (the macro `XATTR_NAME_POSIX_ACL_DEFAULT` comes from `<linux/xattr.h>`, included on Linux at fuse2fs.c:17-19: `"system.posix_acl_default"`, e2fsprogs-side fallback `"posix_acl_default"` only if the header lacks it, :85-87; the uapi header at linux v7.3 defines it, include/uapi/linux/xattr.h:92-93; the build's header is `unobserved`), and stores the SAME bytes on the child as `system.posix_acl_default` (index 3). It does NOT create `system.posix_acl_access` on the child and does not mask `i_mode`. A parent without the xattr (`ENODATA`) -> nothing. So ACL-6060's file carries the 16-byte default ACL (3 short entries) and `i_mode` = the create mode (umask applied by the kernel) unchanged. In `op_mkdir` the call is also skipped for inline or non-`metadata_csum` images by an earlier `goto` (:1489-1491), irrelevant for directories. traced.

**Inline-data attributes.** INLINE-6009: `op_setxattr` with `system.data` hits the `system.data` branch of `ext2fs_xattr_set` (needs an existing entry, else `EXT2_ET_FILESYSTEM_CORRUPTED` -> `-EUCLEAN` and the error state of section 17), updates it in place (value `ab` -> 2 bytes, stored as 4); fuse2fs touches neither `i_size` (stays 60) nor `i_block` (ext_attr.c:1659-1672). traced.
SYMLINK-7040 (inline symlink of 80 bytes, then a 200-byte `trusted.big`): inline symlink = 60 bytes in `i_block` + `system.data` of 20 bytes (entry 20 + value 20 = 40 bytes of the 88); `trusted.big` needs 20 + 200 > 48 free -> EA block with one entry: index 4, name `big`, `e_value_size` 200, value at `bs - 200`; `system.data` stays in the body. traced.

**Project id (INODE-857 route 2).** `ioctl_fssetxattr` (misc/fuse2fs.c:3963-4000): allowed bits `IMMUTABLE|APPEND|SYNC|NOATIME|NODUMP|PROJINHERIT` (other -> `-EINVAL`); writes `i_projid` (0x9C) whenever the on-disk inode includes it (`i_extra_isize >= 32`) with NO test for the `project` feature, then `update_ctime`. Compiled only if `FS_IOC_FSGETXATTR` is defined; whether the kernel forwards the ioctl to a FUSE daemon is `unobserved`. traced.

## 23. Unlink, rmdir, rename, hard links (DIR-2301, TIME-016, LINK-*)

- `op_unlink` (:1695): `unlink_file_by_name` (dirent removal through `ext2fs_unlink`, parent `update_mtime`) then `remove_inode`. `remove_inode` (:1606-1665): links 0 -> return; links 1 -> 0 and `ext2fs_set_dtime`; else just decrement; `update_ctime`; at 0 links: `ea_inode` feature -> `remove_ea_inodes`; `ext2fs_free_ext_attr` (EA block refcount--, block freed at 0); if blocks are valid -> `ext2fs_punch(0, ~0)`; `ext2fs_inode_alloc_stats2(-1, isdir)`; inode written. The inode is NOT zeroed: it stays in the table with `i_links_count` 0, `i_dtime` set, `i_size` unchanged, `i_blocks` 0 after the punch, extent root emptied.
- **`i_dtime`** = `time(NULL) & 0xFFFFFFFF`, or `fs->now & 0xFFFFFFFF` if a fake time is set (section 17), raised to `s_inodes_count` when smaller (e2fsprogs:lib/ext2fs/ext2fs.h:2400-2411). So the "clock below `s_inodes_count`" and "after 2038" cases of TIME-016 need `E2FSPROGS_FAKE_TIME=<n>` (or `SOURCE_DATE_EPOCH`) in fuse2fs's environment; the stored dtime then equals `s_inodes_count` exactly. traced.
- **`op_rmdir`** (:1736-1826): refuses non-empty (`rmdir_proc` counts every entry except `.`/`..`, skipping inode 0) with `-ENOTEMPTY`; `rds.parent` from `..`; unlinks the name, calls `remove_inode` TWICE (links 2 -> 1 -> 0, dtime set on the second), then decrements the parent's `i_links_count` only if it is > 1 and `update_mtime(parent)`. `rmdir /lost+found` therefore: root `i_links_count` -1 (3 -> 2 on a fresh image), root mtime/ctime now, inode 11 `i_links_count` 0, `i_dtime` set, its blocks freed (`i_blocks` 0, extent root `eh_entries` 0, `i_size` unchanged), inode bitmap bit 11 cleared, `bg_used_dirs_count`-1, free counts +. No superblock field remembers lost+found. The path `/lost+found` makes `unlink_file_by_name` look up the parent with an empty path string (:1531-1543): resolves to the root in `ext2fs_namei` (`assumed`, namei.c not read). traced otherwise.
- **`op_link`** (:2191-2283): needs `fs_can_allocate(2)`; `i_links_count++` as a `__u16` with NO limit test: a new file has count 1, the Nth `link()` call makes N+1, so the 65535th call wraps `i_links_count` to 0 (:2254; LINK-003's 65100 calls give 65101, LINK-6017's 65537 calls wrap); `update_ctime`; dirent type from the inode mode; parent mtime. A failed parent lookup sets `err = -ENOENT` but returns `ret` 0, i.e. success without a link (:2229-2232). Directories accumulate links with `ext2fs_mkdir2` (`i_links_count++` on the parent, no cap, no `dir_nlink` handling, e2fsprogs:lib/ext2fs/mkdir.c:180-189). Whether the host kernel/FUSE stops at an earlier link count (`s_max_links`) is `unobserved`.
- **`op_rename`** (:1956-2189): needs `fs_can_allocate(5)`; deletes an existing target first (`__op_rmdir`/`__op_unlink`); `ext2fs_link` in the new parent; for a directory updates `..` and moves one link count from the old parent to the new; `update_ctime`, new parent mtime; unlink of the old name; `renameat2` flags -> `-ENOSYS`; ends with a full `ext2fs_flush2(0)`. traced.

## 24. Directory growth and htree (EXT4-VAL-CSUM-011, EXTENTS-002 directory variant)

- A directory grows by `ext2fs_link(..., EXT2FS_LINK_EXPAND)` -> `ext2fs_expand_dir` (lib/ext2fs/expanddir.c:87-143): one new block at goal = the directory's last mapped block (or `find_inode_goal` of the directory when nothing is mapped), first free block at or after it; the block is an empty dirent covering the block (`ext2fs_new_dir_block(fs, 0, 0)`; with `metadata_csum` followed by a `ext2_dir_entry_tail`, checksum seeded with the directory's inode number and `i_generation` by `ext2fs_write_dir_block4`); `i_size` += bs; `i_blocks` += new blocks. For an `inline_data` directory the first overflow converts it (`ext2fs_inline_data_expand`, :117-118). With the `extent` feature the new block extends the last extent (merge) or starts a new one, so a directory's extent count follows the allocation gaps (EXTENTS-002 directory variant with 2-3 extents needs foreign blocks between growth steps: allocate another file's blocks between two `mkdir`/`creat` batches). traced; the extent-merge result is derived from section 5, `unobserved` for directories.
- Dirent insertion in a linear directory (`link_proc`, link.c:183-262): scans blocks from 0, absorbs a free entry after the current one, splits a used entry that has room (`rec_len - EXT2_DIR_REC_LEN(namelen)` of slack), or reuses an inode-0 entry. New names land in the first block with room, not at the end.
- **No code in lib/ext2fs, misc or contrib sets `EXT2_INDEX_FL`**; `ext2fs_link` takes the `dx_link` path only when the directory ALREADY has `EXT2_INDEX_FL` (link.c:625-626); `tune2fs` only clears it (misc/tune2fs.c:721). So a directory filled through fuse2fs on a `dir_index` + `metadata_csum` image stays LINEAR (`i_flags` without 0x1000); fuse2fs never turns it into an htree. An htree can only be maintained after something else (e2fsck -D, the kernel) created one; then `dx_link` splits leaves in hash order (half by `move_size`), adds index entries, grows the tree (`dx_grow_tree`, depth limit `ext2_dir_htree_level`, `EXT2_ET_DIR_NO_SPACE` when exhausted) (link.c:557-600, :374-555). e2fsck's own writer was not read (leaves open whether `e2fsck -fD` is the only e2fsprogs writer of the flag): `unobserved`. traced for the three source directories.

## 25. Inode exhaustion (ALLOC-015)

`ext2fs_new_inode(fs, parent, ...)` starts at the first inode of the PARENT's group (never below `s_first_ino`), takes the first clear bit, wraps once (e2fsprogs:lib/ext2fs/alloc.c:88-141); no Orlov-style spreading. Files created in one directory therefore fill its group's inodes first, then the next group. `check_inode_uninit` (alloc.c:60-80) clears `INODE_UNINIT` AND `BLOCK_UNINIT` of a group when its first inode is taken; `ext2fs_inode_alloc_stats2` clears `INODE_UNINIT`, decrements `bg_free_inodes_count`, raises `bg_used_dirs_count` for directories, and with gdt csum sets `bg_itable_unused = group*ipg + ipg - ino` when `ino` >= first unused (alloc_stats.c:18-54), then recomputes the descriptor checksum. After the last inode of group g is taken: `bg_free_inodes_count` 0, `bg_itable_unused` 0, `INODE_UNINIT` clear, all `ipg` bits set. `op_destroy`'s `ext2fs_set_gdt_csum` does not set `INODE_UNINIT` again for it (it re-sets the flag only for groups with all inodes free, csum.c:842-857). Each create is one `op_create` (section 3 cost: `fs_can_allocate(1)` needs free blocks above the reserve even though no block is taken). Group 0 starts with the reserved inodes (1..`s_first_ino`-1), lost+found (11), journal (8) and, on the 1.47.4 default ext4 profile, whatever mke2fs allocated for `orphan_file` (e2fsprogs:misc/mke2fs.conf.in:14); the creates needed = `ipg - used`. traced; the count used by mke2fs `unobserved`.

## 26. Truncate and inline data (INLINE-050)

`truncate -s 0 f` on an inline file: `op_truncate` -> `fuse2fs_truncate` -> `ext2fs_file_set_size2(0)`: `i_size` 0 written first, `ext2fs_file_zero_past_offset(0)` returns at once (offset 0), then, only if the old `ceil(size/bs)` > 0 (i.e. old size > 0), `ext2fs_punch` -> `ext2fs_punch_inline_data`: zeroes the 60 bytes of `i_block`, `i_size = 0` (low word only), writes the inode, then `ext2fs_inline_data_ea_remove` (removes the `system.data` entry: the body EA area is rewritten without it). `EXT4_INLINE_DATA_FL` stays set on the inode (e2fsprogs:lib/ext2fs/fileio.c:652-688; e2fsprogs:lib/ext2fs/punch.c:460-483, :507-508; e2fsprogs:lib/ext2fs/inline_data.c:254-271). traced.
**Nonzero target size on an inline file** (e.g. 10 -> 5 bytes): `ext2fs_file_zero_past_offset` calls `ext2fs_bmap2` on the inode, which returns `EXT2_ET_INLINE_DATA_NO_BLOCK` for inline inodes (lib/ext2fs/bmap.c:343-344); `translate_error` takes it as an unlisted code >= 256 -> `is_err`, `-EIO`: the superblock gets `ERROR_FS` and the error fields (section 17) while `op_truncate` still returns 0 (the `return err` trap). traced.
fuse2fs cannot create inline regular files: an inline file for INLINE-050 must come from another writer (mke2fs -d, e2fsdroid -f, the kernel) (section 3, existing trace).

## 27. e2fsdroid: options of the inputs (EXTENTS-034, SB-097, INODE-020, EXT4-VAL-INODE-024, EXT4-VAL-TIME-001/012, EXT4-VAL-XATTR-017)

e2fsdroid is not built by the e2fsprogs autotools tree: `contrib/android/` holds only `Android.bp` and sources, no Makefile (Glob of the folder), and `perms.h` includes `<private/android_filesystem_config.h>`, `<private/canned_fs_config.h>`, `<private/fs_config.h>` and libselinux (e2fsprogs:contrib/android/perms.h:46-53), none of which is in the tree. The `fs_config()` table and the canned-file parser are therefore not readable here (`fs_config`, `load_canned_fs_config`, `canned_fs_config`: files not obtained). Which binary a build uses is `unobserved`.

**Order in `main`** (contrib/android/e2fsdroid.c:203-382): open (`EXT2_FLAG_RW`, + `SHARE_DUP` with `-s`) with the sparse manager unless `-e` (existing trace section 13) -> `ext2fs_read_bitmaps` ONLY if `-f` was given (:307-308) -> `populate_fs2` (`-f`) -> `android_configure_fs` if any of `-T -C -S -p -u -g` was given (they set `android_configure`; `-a`, `-D`, `-d`, `-B`, `-f`, `-e`, `-s` do not) -> `-B`/`-D` maps -> `ext2fs_close_free`. Without `-f` the bitmaps are NOT loaded: an operation that must allocate a block (an `-S`/`-C` xattr that does not fit the inode body, an EA block) fails with `EXT2_ET_NO_BLOCK_BITMAP` (lib/ext2fs/alloc.c:180-183); inode-body xattrs and inode field writes do not need them. traced.

**Tree walk** (`android_configure_fs`, contrib/android/perms.c:238-376): visits the root and every directory entry recursively except `.` and `..` and any entry whose name BEGINS with `lost+found` (`strncmp(name, "lost+found", 10)`, any depth, e.g. `lost+found2` too); for those only `set_selinux_xattr` runs. For each visited inode in this order: `set_timestamp`, `set_selinux_xattr`, `set_perms_and_caps`. traced.

| option | effect on disk | pointer |
|---|---|---|
| `-T n` | `n = strtoul(optarg, 0, 0)` (a leading `-` negates modulo 2^64; low 32 bits are what is stored). `i_atime = i_ctime = i_mtime = (u32)n` via `ext2fs_write_inode` of a 128-byte `struct ext2_inode` (read-modify-write of the 256-byte slot, first 128 bytes replaced): **`*_extra` and `i_crtime` are not touched**, so on a 256-byte inode the old epoch bits/nanoseconds stay and the three raw times are the same value. 1901..2038 values reach disk as the signed 32-bit raw value (EXT4-VAL-TIME-001, TIME-012). | perms.c:169-211; e2fsdroid.c:224-227 |
| no `-T` but another configure option, with `-f` | times = `lstat(src).st_mtime` of the source file for all three fields (32-bit) | perms.c:184-196 |
| no `-T`, no `-f`, but `-C`/`-S`/`-u`/`-g`/`-p` | `fixed_time` stays -1: every visited inode gets `i_atime = i_ctime = i_mtime = 0xFFFFFFFF` (1969-12-31 23:59:59 as signed) | perms.c:184-198; e2fsdroid.c:36 |
| `-C file` | `load_canned_fs_config(file)`; without `-C` the default `mountpoint` is `""` (non-NULL) so `fs_config` (built-in table) still runs on every inode. Per inode: `uid`, `gid`, `mode`, `capabilities` from the config; `i_uid` = low 16 bits, `l_i_uid_high` = `uid >> 16` (same for gid), `i_mode = (i_mode & S_IFMT) | (mode & 0xFFFF)`. So `-C` always rewrites ownership and permissions of the whole tree (also when `-f` made them from the source tree). Setuid/setgid/sticky come from the config's `mode`. | perms.c:118-156, :370-372 |
| capabilities != 0 | xattr `security.capability`, 20 bytes `struct vfs_cap_data`: `magic_etc = VFS_CAP_REVISION_2 | VFS_CAP_FLAGS_EFFECTIVE` (0x02000001), `permitted[0]` = low 32 bits, `permitted[1]` = high 32 bits, inheritable 0; stored by `ext2fs_xattr_set` (section 22 placement: body if it fits, else EA block) | perms.c:158-166 |
| `-S file_contexts[,file2...]` (<= 8) | `selabel_open`; per inode `selabel_lookup(path, i_mode)` and xattr `security.selinux` = context + NUL (index 6); lookup failure aborts with `errno`; for lost+found the same xattr is set. Needs libselinux; with no `-S` nothing | perms.c:65-96, :340-349, e2fsdroid.c:232-246 |
| `-u map`, `-g map` | line `child parent length`; id in `[parent, parent+length)` becomes `id + child - parent`, applied to the uid/gid obtained from the config before the 16+16 split; at most 340 lines, no overlapping ranges either side, no overflow, else exit 1. Without `-C` the ids come from the built-in `fs_config` table. | e2fsdroid.c:73-201; perms.c:102-116, :143-148 |
| `-s` | section 13 of the existing trace and C4 above | e2fsdroid.c:269-271 |
| `-e` | `unix_io_manager`, raw image (required for any raw-image build) | e2fsdroid.c:266-268, :297-300 |

EXT4-VAL-INODE-024 route 1: the 65536 owner arises only from a config entry or map producing 65536 (`i_uid` 0, `l_i_uid_high` 1); it is not a `chown`. `traced` for the field split; the table contents `unobserved`.
EXT4-VAL-XATTR-017 routes 4, 5: `-S` writes `security.selinux`, `-C` with capabilities writes `security.capability`; a `security.k` xattr set "as root" belongs to a mounted writer, not to e2fsdroid.
Persistence (C1, C4): `-T`-only runs write inode bytes; the superblock gets only the `s_kbytes_written` flush (primary only, if `s_kbytes_written != 0`); the free counts do not change. Allocations (EA blocks, `-f` data) mark the superblock dirty and `ext2fs_close2` flushes primary superblock and primary group descriptors (not backups). traced.

## 28. Base layouts (bases whose last writer is fuse2fs)

Geometry (block size, groups, inode table position, journal, reserved GDT blocks, flex_bg packing, `lost+found` size) comes from mke2fs and is not traced here (`assumed`): with the pinned profile `[defaults]` `blocksize 4096`, `inode_size 256`, `inode_ratio 16384`, type `small` (< 512 MiB per mke2fs size classes, `assumed`) `blocksize 1024`, `inode_ratio 4096`, type `ext4` features `has_journal,extent,huge_file,flex_bg,metadata_csum,metadata_csum_seed,64bit,dir_nlink,extra_isize,orphan_file` plus base features `sparse_super,large_file,filetype,resize_inode,dir_index,ext_attr` (e2fsprogs:misc/mke2fs.conf.in:1-19). The inputs name a size only for EXTENTS-005 and EXTENTS-007 (`-b 4096`); no image size is named anywhere, so no worked absolute block numbers are given: the numbers below are relative to `F` = the lowest free block of the volume when the first data block is written (`unobserved`, set by mke2fs), `T0`/`Tg` = `bg_inode_table` of group 0 / g, `ipg` = `s_inodes_per_group`, `isz` = `s_inode_size`, `bs` = block size.

**Locations written by fuse2fs for any base below** (formulas, `traced` from lib/ext2fs/inode.c:966-983):
| structure | location | notes |
|---|---|---|
| inode `n` | byte `(Tg_of(n)) * bs + ((n-1) mod ipg) * isz`, `g = (n-1) div ipg`; inode checksum in `l_i_checksum_lo` (0x7C) and `i_checksum_hi` (0x82) when `metadata_csum` and `isz > 128` | fuse2fs writes the first 160 bytes (128 on a 128-byte inode) and preserves the rest (inode.c:927-933, :949) |
| first free inode | lowest clear bit of the inode bitmap at or after `max(s_first_ino, group start of the parent)`; the first file of a fresh volume is 12 unless mke2fs already took 12 (orphan file, `unobserved`) | alloc.c:88-141 |
| superblock | primary at byte 1024: `s_mnt_count`+1, `s_mtime`, `s_wtime`, `s_state`, `s_free_blocks_count`, `s_free_inodes_count`, `s_kbytes_written`, `s_checksum`; backups untouched (C1) | |
| group descriptors | primary table only: touched groups' `bg_free_blocks_count`, `bg_free_inodes_count`, `bg_used_dirs_count`, `bg_itable_unused`, flags, `bg_checksum`; at unmount every group's flags/`itable_unused` are normalised by `ext2fs_set_gdt_csum` | |
| bitmaps | block/inode bitmaps of touched groups, rewritten at flush; `BLOCK_UNINIT` groups synthesised on read | |
| journal | untouched | |
| image length | unchanged | |

**EXT4-CHK-EXTENT-022, 002, 003, 004, 005, 007, 013** (options none; `extent` required; 013 also `^metadata_csum`; fuse2fs only mounts the mke2fs image):
| item | value |
|---|---|
| file inode | `i_flags` 0x80000, `i_extra_isize` 32, `i_links_count` 1, `i_generation` random, extent root at 0x28 |
| 001 | root `0A F3 00 00 04 00 00 00 00 00 00 00`, 48 zero bytes, `i_size` 0, `i_blocks` 0 |
| 003 (writes at blocks 0,2,4,6) | root header `0A F3 04 00 04 00 00 00 00 00 00 00`; entry k at `0x28+12+12k`: `ee_block` 2k, `ee_len` 1, `ee_start_hi` 0, `ee_start` F+k; `i_size` 7*bs; `i_blocks` 4*bs/512 |
| 003 (8 blocks then punch 1,3,5,7, KEEP_SIZE) | same four entries with `ee_start` F, F+2, F+4, F+6; `i_size` 8*bs; `i_blocks` 4*bs/512; blocks F+1, F+3, F+5, F+7 free |
| 004 / 013 (5 extents) | root `0A F3 01 00 04 00 01 00 00 00 00 00` (1 entry, depth 1) + index entry at 0x34: `ei_block` 0, `ei_leaf` = L, `ei_leaf_hi` 0, 2 unused bytes 0; leaf block L: header `eh_entries` 5, `eh_max` (bs-12)/12 (84 at 1024, 340 at 4096), `eh_depth` 0, then 5 entries; tail `et_checksum` (u32) at `12 + 12*eh_max` (offset 1020 at 1024, 4092 at 4096): crc32c when `metadata_csum`, 0 when not (013). L for the write variant: first free block at or after F-1, which is F+5 (data F..F+4 already taken; F-1 is metadata); for the punch variant (9 blocks, punch 1,3,5,7): first free at or after F-1 at the moment of the 5th insert, which is a block freed by an earlier punch (F+1 when blocks are released before the insert: order inside `ext2fs_punch_extent` not followed, `unobserved`) |
| 005 (700 extents, bs 4096) / 007 (> 1357 extents) | shapes and thresholds of existing section 6; leaf blocks hold 339/339/22 (005); depth 2 from extent 1358 (007) |
| directory growth blocks | none for these files |
Same table row formulas for `i_blocks`: data blocks + leaf blocks, in 512-byte units, `bs/512` per block (lib/ext2fs/bmap.c:477-480 and extent split, existing sections 5-6).

**EXT4-VAL-CSUM-011 (htree directory)**: the base fuse2fs leaves is a LINEAR directory (section 24): inode `i_flags` without `EXT2_INDEX_FL` (0x1000), blocks = N blocks, each a run of dirents; with `metadata_csum` each block ends with a 12-byte `ext2_dir_entry_tail` (`link_proc` reserves `sizeof(struct ext2_dir_entry_tail)` at the end, link.c:206-207, :213); no `dx_root` in block 0 (block 0 holds `.` and `..`). Derived from `ext2fs_new_dir_block`/`link_proc` (`traced` for the reservation; the tail field values come from `ext2fs_initialize_dirent_tail`, not read here).

**EXT4-GRD-DIR-017, EXT4-VAL-SYMLINK-001, EXT4-VAL-SYMLINK-004**: symlink inode `i_mode` 0xA1FF, `i_size` = target length, uid/gid of the request, times per section 18; fast (<60): bytes of the target at 0x28 + NUL, `i_flags` 0, `i_blocks` 0 (EXT4-VAL-SYMLINK-001, 10 bytes: `i_block[0..9]` target, byte 10 NUL, rest zero). Slow (EXT4-VAL-SYMLINK-004, `^extent`, 100 bytes): `i_flags` 0, `i_block[0]` = lowest free block of the volume, `i_blocks` bs/512, that block holds the 100 bytes then zeros. Directory entry type 7 when `filetype` is on (EXT4-GRD-DIR-017); with `^filetype` the type byte is not written (link.c:256-258), so a reused entry keeps its old high name_len byte (`unobserved` which bytes).

**INODE-002**: kinds created through fuse2fs: regular (extent root or empty `i_block`), directory (`mkdir`: `i_links_count` 2, one data block with `.` and `..`, `i_size` bs, with `inline_data` an inline directory of size 60 and no block), fast symlink, chr/blk (device number in `i_block[0]`, or `[1]` when > 0xFFFF), fifo and socket (`i_block` zero). Inode size 256 from the profile `[defaults]` `inode_size = 256` (the `hurd` type uses 128, mke2fs.conf.in:6, :41-45).

**ACL-701** (`-o acl`, default 256-byte inode): regular file, `i_mode` as created (0640 plus S_IFREG), `i_file_acl` 0; body xattr area at inode offset 0xA0 (`i_extra_isize` 32): bytes 0xA0..0xA3 `00 00 02 EA`, entry at 0xA4: `e_name_len` 0, `e_name_index` 2, `e_value_offs` 76, `e_value_inum` 0, `e_value_size` 16, `e_hash` 0, no name bytes (16-byte entry), terminator `00 00 00 00` at 0xB4, value at 0xA4+76 = 0xF0..0xFF: `01 00 00 00 01 00 06 00 04 00 04 00 20 00 00 00` (92 bytes of area: 256-128-32-4). Mode bits unchanged: `i_mode` low 9 bits 0640 and the ACL's three entries `rw- r-- ---` agree with them, so ACL-4000's `chmod 0777` is the step that makes them differ (traced: `op_chmod` does not rewrite the ACL, section 19). On a 128-byte inode the xattr goes to a block (section 22).

**TIME-016**: unlinked inode as in section 23 (`i_links_count` 0, `i_dtime` = max(now32, `s_inodes_count`), bitmap bit clear, `i_size` kept, blocks freed, extent root emptied).

## 29. Traps new to this round

1. **Backups stay stale** (C1): a base built by fuse2fs has backup superblocks/GDTs from mke2fs, with `s_state` lacking VALID_FS (mke2fs flush rule), old free counts and no `s_mnt_count`/`s_mtime`; a record that expects consistent backups, or `uses-redundant-copy` differing from the primary, is satisfied by every fuse2fs run, a record that expects them updated is not.
2. **`-o ro` / shared_blocks mounts still rewrite superblock and group descriptors** (C2).
3. **fuse2fs and mke2fs -d/e2fsdroid do not create htrees** (section 24): `dir_index` is only a feature bit for them.
4. **Symlink blocks are placed at the lowest free block** because `ino` is 0 in the goal call (section 20); inline symlink capacity is 60 + 68 = 128 bytes on 256-byte inodes, not "60 + whatever fits".
5. **Default ACL propagation copies a default ACL, only to non-directories, and creates no access ACL** (section 22).
6. **`op_removexattr` of a missing `security.*` returns 0** while other missing names give ENODATA; `op_setxattr` of the same value is a no-op on disk but still bumps ctime and version.
7. **`op_link` has no limit and `__u16` wraps**; a failed parent lookup returns success.
8. **`op_utimens` and every clamp**: out-of-range seconds are clamped, not rejected; on 128-byte or short-`extra_isize` inodes `*_extra` is absent and the cap is `INT32_MAX` (section 18).
9. **`i_version_hi` stays 0 unless `l_i_version` overflows**: fuse2fs increments a 64-bit counter by 1 per change, so a nonzero high word needs a file whose low word is already 0xFFFFFFFF (INODE-019 cannot arise from small runs; a field edit or another writer must supply it).
10. **e2fsdroid without `-T` but with another configure option writes 0xFFFFFFFF into every atime/ctime/mtime** (no `-f`), or the source file's mtime (with `-f`); `-T` leaves `*_extra`/`i_crtime` untouched; `-C` rewrites uid/gid/mode of every inode; entries named `lost+found*` are skipped.
11. **e2fsdroid reads bitmaps only with `-f`**; `-s` alone may not even write the superblock (C4).
12. **`i_dtime` is clamped to `s_inodes_count`** and fake time comes from the environment, not from a mount option (section 23).
13. **ERROR_FS is set by code paths that look like ordinary failures** (truncate of an inline file to a nonzero size, `system.data` set on a file without the entry), and `op_truncate` still returns success (section 26).
14. **Error-state fields hold the source path, not a function name** (`s_first_error_func`).
15. **Inode allocation is group-sequential**: a file in a group past block 2^32 (XATTR-970 route) needs all inodes of the earlier groups taken; the EA block goal is the first block of the inode's flex group (section 22), so ordinary fuse2fs runs do not reach it (`unobserved` by build).
16. **No directory is created with a default ACL by propagation**, so `setfacl -d` on a subdirectory made after a parent default must be repeated on the subdirectory itself.

## 30. Unobserved in this unit

- Whether the compiled fuse2fs sees `XATTR_NAME_POSIX_ACL_DEFAULT` from `<linux/xattr.h>` (fallback name has no `system.` prefix and would make propagation a no-op).
- Kernel FUSE behaviour: whether `FUSE_CAP_POSIX_ACL` is granted, whether `ioctl(FS_IOC_FSSETXATTR)` reaches the daemon, hard-link limit, setuid clearing on chown, nanosecond rounding, request sizes.
- Contents of `fs_config` / canned fs_config / libselinux lookups used by e2fsdroid; whether the e2fsdroid in use is built from this tree.
- mke2fs geometry of every base (see section 28) and the inode number mke2fs gives the orphan file.
- `ext2fs_namei` on an empty path (rmdir `/lost+found`), `ext2fs_inode_csum_set` body, `ext2fs_ext_attr_block_csum_set` body, `write_primary_superblock`.
- Order of block release against the insert inside `ext2fs_punch_extent` (leaf position in the punch variant of EXTENTS-004).
- e2fsck as a writer of `EXT2_INDEX_FL`.
