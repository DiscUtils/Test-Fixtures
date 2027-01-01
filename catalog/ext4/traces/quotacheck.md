# Trace: quotacheck (quota-tools v4.11), fresh visible quota files, `-F vfsv0` and `-F vfsv1`

Sources read: `quota-tools` `v4.11` (commit b3d30798d98efc5493e9f8331246561c3d7cacd9), files `quotacheck.c`, `quotacheck_v2.c`, `quotaio.c`, `quotaio_v2.c`,
`quotaio_v2.h`, `quota_tree.h`, `quotaio_tree.c`, `quotaops.c`, `quota.h`, `quotaio.h`. Nothing was run.
Marks: `traced` = followed in code; `unobserved` = code does not settle it (kernel, ioctl results, host fs). Pointers are `quota-tools:<file>:<line>`.
Scope: the file quotacheck writes for the visible `aquota.user` / `aquota.group` of an ext4 volume mounted without the `quota` feature
(old-style quota; the hidden-inode form of the feature is written by the kernel and e2fsprogs, not by this tool). All numbers below are bytes unless
noted. The writer is a `foreign-creator` of these files; the ext4 volume only holds them as regular files.

## 1. -F vfsv0 and -F vfsv1: the path from the option to the write

- `-F <name>`: `name2fmt` over `fmtnames` {vfsold, vfsv0, vfsv1, ...} (quota-tools:quotasys.c:45-47), result in `fmt` (quota-tools:quotacheck.c:391). `vfsv0` = `QF_VFSV0`,
  `vfsv1` = `QF_VFSV1` (quota-tools:quotaio.h:39). Both are `is_tree_qfmt` (quota-tools:quotaio.h:45), so both go through the same tree code (`quotaio_v2.c`,
  `quotaio_tree.c`); only the entry layout and the version word differ. `vfsold` is the other writer path (`quotaio_v1.c`), not traced here.
- Per type (`-u` user, `-g` group): `process_file` (quota-tools:quotacheck.c:629) -> `v2_buffer_file` (quota-tools:quotacheck_v2.c:381) (reads the old file unless `FL_NEWFILE`),
  then the filesystem scan accumulates one dquot per owner id, then `dump_to_file` (quota-tools:quotacheck.c:795) -> `new_io` (quota-tools:quotaio.c:207) -> `v2_new_io`
  (quota-tools:quotaio_v2.c:315), then `commit_dquot` per dquot, `end_io`, then `rename_files` (quota-tools:quotacheck.c:689).

## 2. Guards

- Quota on and mounted for that type without `-f`: die(6) (non-interactive) or ask (`-i`) (quota-tools:quotacheck.c:637-650). Not on the path of a fresh file on an unmounted-quota volume.
- `new_io` refuses `QF_RPC`/`QF_XFS`, and a mount whose type has system-file quotas (`meta_qf_fstype`, `QF_META`) with "must be manipulated by fs tools"
  (quota-tools:quotaio.c:216-230). For an ext4 volume with the `quota` feature this refuses: quotacheck cannot write the hidden-inode files (`unobserved`: whether
  `meta_qf_fstype("ext4")` is true depends on `me_qfmt[type]`, which is set from the mount state read at run time).
- The new file is created as `<name>.new` with `O_RDWR|O_CREAT|O_EXCL`, mode `S_IRUSR|S_IWUSR` (before umask) (quota-tools:quotaio.c:233-240); an existing `.new` makes it fail.
- Without an old file (ENOENT on open) `FL_NEWFILE` is set (quota-tools:quotacheck.c:661-672); `-c` sets `FL_NEWFILE` directly (quota-tools:quotacheck.c:373).
- Dquots with every field zero (usage and limits) are deleted rather than written (`v2_commit_dquot`, quota-tools:quotaio_v2.c:428-430), but a scan that counts at least one inode
  gives the owner `curinodes >= 1`, so every owner id found is written. The quota files themselves (owner 0) are among the scanned files.

## 3. File name, ownership and mode

- Name: `aquota.user` / `aquota.group` at the mount point (`get_qf_name` with format not `vfsold`) (quota-tools:quotaio.c:231). The file is written to `<name>.new` and renamed
  over the final name by `rename_files` (quota-tools:quotacheck.c:759-768); when no old file exists the mode becomes `S_IRUSR|S_IWUSR` (0600) via `chmod`
  (quota-tools:quotacheck.c:693, 769). The owner is the invoking user (no `chown` anywhere in the path; root in practice) and the group is the creator's.
- With an old file: its mode is copied (quota-tools:quotacheck.c:715), the `EXT2_IMMUTABLE_FL` flag is cleared before the rename and the old flags are restored on the new file
  (quota-tools:quotacheck.c:727-741, 775-783); with `-b` the old file is renamed to `<name>~` first (quota-tools:quotacheck.c:743-757).

## 4. What is written (header, info, tree, entries)

### 4a. Header (offset 0, 8 bytes) `struct v2_disk_dqheader`
- `dqh_magic` (u32 LE) = `0xd9c01f11` for user quota, `0xd9c01927` for group (quota-tools:quota.h:31-34; written in quota-tools:quotaio_v2.c:330).
- `dqh_version` (u32 LE) = 0 for vfsv0, 1 for vfsv1 (quota-tools:quotaio_v2.c:322-331).

### 4b. Info (offset 8, `V2_DQINFOOFF = sizeof(header) = 8`, 24 bytes) `struct v2_disk_dqinfo` (quota-tools:quotaio_v2.h:13, 25-32)
Written once in `v2_new_io` and again by `end_io` -> `v2_write_info` when the info is dirty (any tree block allocation marks it dirty) (quota-tools:quotaio.c:273-276,
quota-tools:quotaio_tree.c:99).
- `dqi_bgrace` = `dqi_igrace` = 604800 (`MAX_DQ_TIME`/`MAX_IQ_TIME`, 1 week) (quota-tools:quotaio.h:59-60, quota-tools:quotaio_v2.c:336-337).
  With an old file: the old file's grace times replace them (quota-tools:quotacheck.c:815-817, quota-tools:quotacheck_v2.c:394-395 gives the default when none).
- `dqi_flags` = 0 (and masked with `V2_DQF_MASK = 0`, so always 0 on write) (quota-tools:quotaio_v2.h:22, quota-tools:quotaio_v2.c:194). `v2_merge_info` copies the old flags
  into memory but the mask still clears them on write.
- `dqi_blocks`: initial value in memory `QT_TREEOFF + 1 = 2` (quota-tools:quotaio_v2.c:339), the number of blocks the file is counted to have (root block 1, next free index 2);
  it grows by one per allocated block, final value in 5.
- `dqi_free_blk` = 0 and `dqi_free_entry` = 0 initially (quota-tools:quotaio_v2.c:340-341). `dqi_free_entry` ends as the number of the last data block that still has a
  free entry, or 0 when that block is full (quota-tools:quotaio_tree.c:178-194).
- **No block is written by `v2_new_io` beyond these 32 bytes** (quota-tools:quotaio_v2.c:333, 359): a file with no dquot is 32 bytes long, with `dqi_blocks` = 2 yet no block 1.
  Quotacheck writes dquots for every owner it finds, and the quota file itself is a counted owner-0 file, so a real run always has at least one dquot per type.

### 4c. Tree (block size 1024 = `QT_BLKSIZE`, root at block 1 = `QT_TREEOFF`, depth 4 = `QT_TREEDEPTH`) (quota-tools:quota_tree.h:7-10)
- Blocks are 1024 bytes, numbered from 0 (block 0 holds header and info; bytes 32..1023 are zero or a hole). Block `b` sits at offset `b * 1024` (quota-tools:quotaio_tree.c:55, 68).
- A reference block is an array of 256 `u32` LE block numbers. Index at depth d (0..3) is `(id >> ((3 - d) * 8)) & 0xff` (quota-tools:quotaio_tree.c:45-48). Depth 0 is the root (block 1);
  depth 3 references the data blocks.
- Insertion (`do_insert_tree`, quota-tools:quotaio_tree.c:212-252): a missing reference block is allocated by `get_free_dqblk`: from the free list if `dqi_free_blk != 0`
  (always 0 in a fresh run), else a zero block is written at index `dqi_blocks` and `dqi_blocks` is incremented (quota-tools:quotaio_tree.c:90-98). The root (block 1) is never
  allocated: it is read as a hole/EOF (zero-filled by `read_blk`, quota-tools:quotaio_tree.c:59-60) and written after its first child is linked.
- Order of allocation for the first id: depth 1 reference block = 2, depth 2 = 3, depth 3 = 4, data block = 5 (the data block is allocated from `find_free_dqentry` at the bottom,
  after the three reference blocks). `dqi_blocks` = 6 and the file is 6144 bytes long after one dquot. Reference block contents: block 1 index `id>>24` -> 2; block 2 index
  `(id>>16)&0xff` -> 3; block 3 index `(id>>8)&0xff` -> 4; block 4 index `id&0xff` -> 5. Ids that share the leading bytes reuse the reference blocks already linked (e.g. ids 0..255
  share blocks 1-4; id 1000 = 0x3e8 has `id>>24` = `id>>16` = 0, so it shares blocks 1 and 2; its `(id>>8)&0xff` = 3 differs from 0, so it gets a new depth-2 slot in block 3 pointing at a new
  depth-3 reference block, whose slot `id&0xff` = 0xe8 points at the data block with room, normally the existing data block).
- Data blocks: header `struct qt_disk_dqdbheader` (16 bytes: `dqdh_next_free` u32, `dqdh_prev_free` u32, `dqdh_entries` u16, pad u16, pad u32) then entries (quota-tools:quota_tree.h:16-22). Entries per block
  `(1024 - 16) / entry_size` (quota-tools:quotaio_tree.c:40-43): **21 for vfsv0** (entry 48), **14 for vfsv1** (entry 72) (the "18 entries" comment in the header is stale).
  A new entry goes into the data block `dqi_free_entry` points to, in the first all-zero entry slot (quota-tools:quotaio_tree.c:197-206). When the block becomes full it leaves the free-entry list
  (`remove_free_dqentry`, `dqi_free_entry` = its `dqdh_next_free`, quota-tools:quotaio_tree.c:193-194, 137-139); `dqdh_next_free`/`dqdh_prev_free` stay 0 in a fresh single-pass file because
  no block is ever freed or double-listed.
- A data block holds entries of any id, not a block per id range: ids are filed under the tree path of their own bytes, but `find_free_dqentry` takes the current free-entry block regardless
  of the path. **The data block an id's reference points to is therefore the first data block with room at that moment**, and every id gets its own depth-3 reference to it; the data block
  can be referenced from several depth-3 slots (the entry is found by the stored `dqb_off`, and the reader checks the id in the entry).
- Order of insertion is the order of the dquot hash walk: `dquot_hash[type][hash]` for `hash = 0..32767`, each bucket newest first, with
  `hash_dquot(id) = ((id ^ (id << 16)) * 997) & 32767` (quota-tools:quotacheck.c:140-143, 823-836). It is not the order of ids, so which id lands in which slot and data block depends on the
  hash; for ids < 256 the order is fixed by the formula.

### 4d. Entries
`v2r0_disk_dqblk` (vfsv0, 48 bytes, quota-tools:quotaio_v2.h:35-45): `dqb_id` u32, `dqb_ihardlimit` u32, `dqb_isoftlimit` u32, `dqb_curinodes` u32, `dqb_bhardlimit` u32, `dqb_bsoftlimit` u32,
`dqb_curspace` u64 (bytes), `dqb_btime` u64, `dqb_itime` u64. `v2r1_disk_dqblk` (vfsv1, 72 bytes, quota-tools:quotaio_v2.h:47-58): `dqb_id` u32, `dqb_pad` u32 (0), then u64 `ihardlimit`,
`isoftlimit`, `curinodes`, `bhardlimit`, `bsoftlimit`, `curspace` (bytes), `btime`, `itime`. All little-endian (quota-tools:quotaio_v2.c:77-94, 133-150).
Values in a fresh scan-only run: limits 0, `btime` = `itime` = 0 (`update_grace_times` zeroes them with no soft limits, quota-tools:quotaops.c:42-58), `curinodes` = inodes counted for that owner
(hard-linked inodes counted once, quota-tools:quotacheck.c:197-201), `curspace` = `FIOQSIZE` bytes for files and directories, `st_blocks << 9` otherwise or when the ioctl fails
(quota-tools:quotacheck.c:243-264). The scan counts what it sees: its figure for the volume is the host's, `unobserved` here. An all-zero entry is stored with `itime` = 1 instead
(a marker so that it is not read as free, quota-tools:quotaio_v2.c:92-93, 148-149), which cannot happen for a scan result (`curinodes >= 1`), only for limit-set files.
- Range check at commit: vfsv0 limits and `curinodes` are at most 2^32-1, `curspace` at most 2^64-1; vfsv1 all fields 2^64-1; out of range -> `ERANGE` (quota-tools:quotaio_v2.c:293-296, 432-435).

## 5. File layout of the result (`aquota.*`, fresh run)
- Length is `dqi_blocks * 1024` once at least one dquot is written (the last block is written in full by `write_blk`), because every allocation writes its zero block. With ids confined
  to one leaf (e.g. only uid 0 / gid 0, the common freshly made volume) it is 6 blocks = 6144 bytes; `dqi_blocks` = 6; `dqi_free_blk` = 0; `dqi_free_entry` = 5 (the data block has 1 of 21/14 entries).
- Each further owner id: one more entry in data block 5 until it holds 21 (vfsv0) or 14 (vfsv1) entries, when a data block 6 is allocated (and its reference blocks if the id differs in a higher byte).
- Block 0 bytes 32..1023 are zero (a hole until the first block write). Header and info are in block 0.
- Mapping to the kernel reader: header checks `v2_check_quota_file` (linux:fs/quota/quota_v2.c:75) accept magic for the type and version 0 or 1 with the format the mount names;
  the kernel info read and tree walk are in `ext4-driver-quota.md` section 6.

## 6. Differences between the two formats
| | `-F vfsv0` | `-F vfsv1` |
|---|---|---|
| `dqh_version` | 0 | 1 |
| entry size | 48 | 72 |
| entries per data block | 21 | 14 |
| limit and `curinodes` width | 32 bit | 64 bit |
| `dqb_pad` | none (field absent) | 0 |
| max limit values | 2^32-1 | 2^64-1 |

## 7. Unobserved
- What the host's `FIOQSIZE` returns on ext4 (file bytes with or without holes) and so the `curspace` values; the count of inodes seen under the mount point (lost+found, the quota files).
- Whether `meta_qf_fstype`/`me_qfmt` makes `new_io` refuse on a given volume with the `quota` feature.
- `chmod`/owner results on the filesystem and the immutable-flag round trip.
