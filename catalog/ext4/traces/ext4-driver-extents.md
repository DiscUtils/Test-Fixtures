# Trace: ext4 driver, extent-mapped files (extents, fallocate, unwritten conversion, migrate)

Writer: `ext4 driver` (reference-writer, reference-reader). Sources: `linux` v7.3 (current), older forms from `linux` v2.6.28 and v3.1
(the only older trees present; v3.6, v3.9, v2.6.39 are not in the sources: file/era need named in the summary). Profile:
`e2fsprogs:misc/mke2fs.conf.in` v1.47.4.

Pointer abbreviations: `X` = `linux:fs/ext4/extents.c`, `I` = `linux:fs/ext4/inode.c`, `H` = `linux:fs/ext4/ext4_extents.h`,
`E` = `linux:fs/ext4/ext4.h`, `M` = `linux:fs/ext4/migrate.c`, `S` = `linux:fs/ext4/super.c`, `IO` = `linux:fs/ext4/ioctl.c`,
`B` = `linux:fs/ext4/balloc.c`, `A` = `linux:fs/ext4/ialloc.c`, `MV` = `linux:fs/ext4/move_extent.c`. `X@3.1` = `linux:fs/ext4/extents.c@v3.1`.
Marks: `traced` = followed in the code, `assumed` = not followed (reason given), `unobserved` = code does not settle it (runtime
state, allocator choice, timing, kernel config): Phase 2 observes.

The kernel is not run here; "kernel builds" are mounts of an image made by another writer (mke2fs, not traced in this unit) and
syscalls on it. Records name no mount option: every default below is the mount default of v7.3 unless stated.

---

## 0. Constants and layouts used by every section

### 0.1 Extent node format (traced)

| thing | value | pointer |
|---|---|---|
| header `ext4_extent_header` | 12 bytes: eh_magic 0xF30A @0 (2), eh_entries @2 (2), eh_max @4 (2), eh_depth @6 (2), eh_generation @8 (4) | H:78-86 |
| leaf entry `ext4_extent` | 12 bytes: ee_block @0 (4), ee_len @4 (2), ee_start_hi @6 (2), ee_start_lo @8 (4) | H:56-61 |
| index entry `ext4_extent_idx` | 12 bytes: ei_block @0 (4), ei_leaf_lo @4 (4), ei_leaf_hi @8 (2), ei_unused @10 (2) | H:67-73 |
| tail (non-root nodes only) | 4 bytes `et_checksum` at 12 + 12*eh_max (from the node start) | H:48-50, 89-98 |
| entry i of a node | at 12 + 12*i | H:153-158 |
| depth limit | `EXT4_MAX_EXTENT_DEPTH` 5; `ext4_find_extent` refuses depth > 5 | H:87, X:902 |
| initialized / unwritten length | ee_len 1..32768 initialized; ee_len 32769..65535 = unwritten of ee_len-32768 (1..32767); ee_len 32768 is initialized, never unwritten | H:149-150, 197-208 |
| physical block | lo 32 bits + (hi 16 bits << 32): max 2^48 blocks | H:219-252 |
| index leaf pointer | `ei_leaf_lo` + `ei_leaf_hi` << 32 | H:232-239, 259-270 |

In an inode the root is `i_block` (inode offset 40..99, 60 bytes): header 40..51, entry i at 52 + 12*i, so 4 entries at 52, 64, 76, 88
(`ext4_inode.i_block` at 40: E:817; `ext4_ext_space_root` = (60-12)/12 = 4: X:303-315, `ext4_ext_space_root_idx` = 4: X:317-329).
The root has no tail and no checksum of its own (inode checksum covers it).

Entry overlay (decides stale bytes after growth): index entry at offset o overlays extent entry at o: ei_block = ee_block (o..o+3);
ei_leaf_lo (o+4..o+7) = ee_len + ee_start_hi; ei_leaf_hi (o+8..o+9) = low 16 bits of ee_start_lo; ei_unused (o+10..o+11) = high 16
bits of ee_start_lo (traced from the two struct definitions above).

### 0.2 Capacity of a non-root node (traced, X:277-301 `ext4_ext_space_block`, `ext4_ext_space_block_idx`)

eh_max = floor((blocksize - 12) / 12) for leaf and for index blocks (same). Tail at 12 + 12*eh_max; 4 bytes follow.

| block size | eh_max | tail offset | slack after tail | depth 1 holds (4*eh_max) | depth 2 (4*eh_max^2) | depth 3 | depth 4 |
|---|---|---|---|---|---|---|---|
| 1024 | 84 | 1020 | 0 | 336 | 28224 | 2370816 | 199148544 |
| 2048 | 169 | 2040 | 4 | 676 | 114244 | 19307236 | 3262922884 |
| 4096 | 340 | 4092 | 0 | 1360 | 462400 | 157216000 | 53453440000 |
| 8192 | 681 | 8184 | 4 | 2724 | 1855044 | 1263284964 | above 2^32 |
| 16384 | 1364 | 16380 | 0 | 5456 | 7441984 | 10150866176 (above 2^31) | above 2^32 |
| 32768 | 2729 | 32760 | 4 | 10916 | 29789764 | above 2^32 | above 2^32 |
| 65536 | 5460 | 65532 | 0 | 21840 | 119246400 | above 2^32 | above 2^32 |

(Computed from the formula; the formula is traced. The counts are leaf-resident extents when every node on the way is full, which is
what in-order appends produce: section 2.3.) Isolated one-block extents need two logical blocks each, so more than 2^31 extents cannot exist
(`EXT_MAX_BLOCKS` 0xffffffff: E:3904). Depth 5 is entered only at 1024-byte blocks (above 199148544 extents; a full depth-5 tree would
hold 4*84^5 = 16.7e9, beyond the logical space, so it can be entered but never filled); the depth limit 5 is the kernel's own (X:902).

### 0.3 Checksums (traced)

- Non-root node: `crc32c(i_csum_seed, node[0 .. 12+12*eh_max))`, stored at the tail. Only when `metadata_csum` is on: `ext4_extent_block_csum`
  X:48-57; set X:73-83; verify (non-root only, `ext_depth(inode) != depth`) X:59-71, 496-501.
- `i_csum_seed` = `crc32c(crc32c(s_csum_seed, le32 inum), le32 i_generation)` (A:1299-1303, I:5406-5410). `s_csum_seed` is derived from the
  UUID, or from `s_checksum_seed` with `metadata_csum_seed` (ext4 fs_type enables it: `mke2fs.conf.in:14`; the derivation is
  `assumed`, in the mke2fs/superblock trace).
- Inode checksum: `crc32c(i_csum_seed, inode bytes)` with i_checksum_lo (offset 124, osd2.linux2.l_i_checksum_lo) and i_checksum_hi (offset 130)
  zeroed while summing; lo 16 bits at 124, hi 16 bits at 130 only when `i_extra_isize` covers it: I:60-126; field offsets E:794-853.
  Only when `metadata_csum` and `s_creator_os == Linux` (I:95-98, 116-119).
- Fresh inode bytes: `ext4_do_update_inode` zeroes the whole raw inode when `EXT4_STATE_NEW` (I:5787-5788): `i_block` outside the header is zero in a new file.

### 0.4 Mount defaults that decide the on-disk form (traced)

| default | value | pointer |
|---|---|---|
| delalloc | on unless `nodelalloc`, `data=journal`, ext2/ext3 mount, or `EXT4_DEFM_NODELALLOC` | S:4462-4464 |
| dioread_nolock | `set_opt DIOREAD_NOLOCK` by default; cleared by `data=journal` (S:5072-5073) | S:4466 |
| `ext4_should_dioread_nolock` | needs the option, regular file, EXTENTS_FL, not journaled data, **and delalloc** (`nodelalloc` turns it off) | `linux:fs/ext4/ext4_jbd2.h:412-426` |
| `extent_max_zeroout_kb` | 32 (sysfs `extent_max_zeroout_kb`, writable); in blocks = kb >> (blkbits-10): 8 blocks at 4096, 32 at 1024, 4 at 8192 | S:5489, I/X:3729 |
| delalloc falls back to allocate-at-write | when free < 150% of dirty clusters or below the watermark: `ext4_nonda_switch` | I:3090-3122, 3140 |
| writeback map size | at most `MAX_WRITEPAGES_EXTENT_LEN` 2048 blocks per `ext4_map_blocks` call | I:2104, 2146 |

### 0.5 Volume defaults the kernel builds start from (`assumed`: the choices are mke2fs's, to be taken from its trace)

`mke2fs.conf.in` v1.47.4: `[defaults]` blocksize 4096, inode_size 256, inode_ratio 16384, base_features
`sparse_super,large_file,filetype,resize_inode,dir_index,ext_attr` (lines 1-7); fs_type `ext4` features
`has_journal,extent,huge_file,flex_bg,metadata_csum,metadata_csum_seed,64bit,dir_nlink,extra_isize,orphan_file` (13-15); size types
`small` blocksize 1024 / inode_ratio 4096 (16-19), `floppy` 1024 / 8192 (20-23), `big` ratio 32768, `huge` ratio 65536. Size type is chosen from
the block count: floppy < 3 MiB, small < 512 MiB, default < 4 TiB, big < 16 TiB, else huge (`e2fsprogs:misc/mke2fs.c:1489-1499`).
**A `-t ext4` image under 512 MiB without `-b` is a `small` image: its block size comes from that type (1024), not the 4096 of
`[defaults]`** (the order of the block-size lookup is `assumed`, not followed here). Features of the volume that matter below:
`extent` (EXTENTS_FL on new regular files, directories and non-fast symlinks: A:1341-1347), `huge_file`, `64bit`, `metadata_csum`,
`flex_bg`, `has_journal`, `bigalloc` (only if `-O bigalloc`).

---

## 1. Creating an extent-mapped inode (`touch`, new file, new directory)

Records: EXT4-CHK-EXTENT-022, 002 (file kind: directory), base layouts 001/002.

- Path: `ext4_create` -> `ext4_new_inode` -> (A:1341-1347) -> `ext4_ext_tree_init` (X:872-883) -> `ext4_mark_inode_dirty`.
- Guard: only when the volume has `extent` (A:1341) and the mode is regular, directory or symlink (A:1343); other file types stay
  block-mapped. A symlink short enough for the fast form (i_block holds the target) is later converted to a non-extent fast
  symlink by the symlink code (`I`, `ext4_inode_is_fast_symlink` I:151; not followed for extents).
- Guard: with `inline_data` on, A:1310-1314 sets `EXT4_STATE_MAY_INLINE_DATA` on new files and directories; a small file or directory then
  stores data in i_block with no extent header until it outgrows it (conversion writes the tree: `linux:fs/ext4/inline.c:482-483`
  `ext4_set_inode_flag EXTENTS` + `ext4_ext_tree_init`). Not default; a base with an extent header needs `^inline_data` or a larger file.
- Writes (traced, X:872-883): eh_magic 0xF30A, eh_entries 0, eh_max 4 (`ext4_ext_space_root(inode, 0)`), eh_depth 0, eh_generation 0 at i_block;
  EXTENTS_FL 0x80000 in i_flags (`E:503`); rest of i_block zero (0.3). i_size 0, i_blocks 0.
- Directory kind (traced): the first directory block comes from `ext4_ext_map_blocks` too; for non-regular inodes `ar.flags = 0` (no data hint,
  no in-core preallocation, X:4458-4462). Same tree layout and the same capacity numbers.

## 2. Allocating data blocks into the tree (`ext4_ext_map_blocks`, insert, merge)

Records: EXTENTS-002..007, 009..013, 017, 018, 025, 026, 029, 031, 032, 6050, 967, 3250, 3251.

### 2.1 Path

Buffered `write` -> (delalloc) `ext4_da_write_begin` (I:3124) reserves; writeback `mpage_map_one_extent` (I:2345-2393) ->
`ext4_map_blocks` (I:700-862) -> `ext4_ext_map_blocks` (X:4277-4549) -> `ext4_mb_new_blocks` -> `ext4_ext_insert_extent` (X:1992-2219) -> (leaf full)
`ext4_ext_create_new_leaf` (X:1400-1458) -> `ext4_ext_split` (X:1053-1302) or `ext4_ext_grow_indepth` (X:1312-1392) -> `ext4_ext_try_to_merge`
(X:1912-1932) -> `ext4_ext_correct_indexes` (X:1703-1784).

### 2.2 Guards and decisions (traced)

| step | rule | pointer |
|---|---|---|
| lookup | block already inside an extent: no new extent; unwritten extent: section 4 | X:4316-4366 |
| logical limit | `m_lblk >= EXT_MAX_BLOCKS` (0xffffffff) -> -EFSCORRUPTED | I:723-725 |
| length cap | request longer than 32768 clamped to 32768 (initialized); with `EXT4_GET_BLOCKS_UNWRIT_EXT` clamped to 32767 | X:4427-4432 |
| overlap | new extent shortened to stop at the next extent; wrap through zero cut at EXT_MAX_BLOCKS | X:1942-1983, 4436-4440 |
| goal | `ext4_ext_find_goal`: physical = neighbour extent's pblock +- logical distance; empty tree: `ext4_inode_to_goal_block` | X:215-259, 4444 |
| inode goal | group of the inode; **with flex_bg and flexgroup size >= 4 (`EXT4_FLEX_SIZE_DIR_ALLOC_SCHEME`) a regular file's goal is the second group of the flexgroup** (`block_group &= ~(flex-1); block_group++`); with delalloc no colour offset | B:966-1004 (976-988, 996-997) |
| try append | newext merges into `ex` when: both same state, logically adjacent (`ee_block+len == next`), combined length <= 32768 (init) / <= 32767 (unwritten), physically adjacent | X:1786-1816 |
| try prepend | same test with newext first; the code picks left or right neighbour first by position | X:2022-2094 |
| room | `eh_entries < eh_max` -> insert in place (memmove to keep order) | X:2098-2099, 2142-2198 |
| next leaf | when the leaf is full and `newext->ee_block > last extent's ee_block`, the next leaf is tried first; if it has room the extent goes there | X:2101-2127 |
| new leaf | otherwise `ext4_ext_create_new_leaf` | X:2133-2136 |
| merge after insert | `ext4_ext_try_to_merge` (left neighbour first, then right) **and then** `ext4_ext_try_to_merge_up` (collapse, section 6) unless `SPLIT_NOMERGE` | X:2200-2203, 1912-1932 |
| index fix | if the inserted extent is first in its leaf, `ei_block` of the parent index entries (up the left spine) is set to its `ee_block` | X:1703-1784 |

Extents that stay separate need a hole, not just physical non-adjacency: logical adjacency plus physical adjacency merges, and the allocator
(goal = neighbour pblock + distance) often places neighbours physically so. Blocks 0 and 2 (hole at 1) never merge (X:1798-1800).

### 2.3 Tree growth (traced)

Depth 0 -> 1, the fifth extent (X:1400-1458, 1312-1392):
1. `ext4_ext_create_new_leaf`: root has no free entry (4/4) -> `ext4_ext_grow_indepth`.
2. `ext4_ext_grow_indepth`: allocates one metadata block (goal: inode goal, or for depth>0 the first index's block - 1, X:1322-1329); copies the 60 bytes
   of i_block to the start of the new block, zeroes the rest of the block (X:1347-1351); eh_max of the new block = `ext4_ext_space_block` (leaf, depth 0) or
   `ext4_ext_space_block_idx` (X:1357-1361); sets magic; writes the tail checksum (X:1362); marks it uptodate+verified.
   Then rewrites the root: eh_entries = 1, `ei_leaf_lo/hi` = new block, `eh_max` = 4 (`ext4_ext_space_root_idx`), and **when the old depth was 0**
   `ei_block = old first extent's ee_block` (X:1371-1380); `eh_depth += 1` (X:1386); inode marked dirty (X:1387, after the buffer was
   dirtied at X:1367).
   The old root's entry slots 1..3 (inode offsets 64..99) are **not cleared**: stale extents 2..4 remain after the single index entry.
   `ei_unused` (inode offsets 62..63) keeps the high 16 bits of the old first extent's `ee_start_lo` (0.1 overlay): non-zero when that extent
   started at physical block >= 65536. `ee_len`/`ee_start_hi` of extent 1 are overwritten by `ei_leaf_lo`, the low 16 bits of `ee_start_lo` by `ei_leaf_hi`.
3. Back in `create_new_leaf`: root had no free index but depth is now 1, the leaf has 4 of eh_max entries -> returns, the new (fifth) extent is inserted in the leaf:
   leaf eh_entries 5 (X:1443-1453). Leaf block: eh_depth 0, eh_generation copied (0), eh_max per 0.2.
   For depth > 0 the same function copies the old root index node into the new block (eh_depth stays the old depth in the block, root eh_depth + 1) and `ei_block` of root slot 0 is left unchanged (guarded by `eh_depth == 0`, X:1375).

Leaf full, index has room (`ext4_ext_split`, X:1053-1302):
- Split point is the **current extent**, not the middle: everything after `path[depth].p_ext` moves to the new leaf (X:1156-1163; the
  loop `m = last - p_ext++`). Border (`ei_block` of the new index entry) is `p_ext[1].ee_block` when something moves, else `newext->ee_block` (X:1078-1092).
- Appending (the extent sorts after the last one): m = 0, the new leaf is created **empty** (eh_entries 0, X:1139-1144), written (dirty at X:1173), the index entry
  inserted in the parent (X:1280, `ext4_ext_insert_index` X:975-1041), then the new extent is inserted into the new leaf: so the old leaf stays full
  (eh_entries = eh_max) and the new leaf holds 1 entry. In-order isolated extents therefore leave every leaf full except the last
  (this is why 1360 = 4*340 extents fit depth 1 at 4096 and the 1361st grows depth 2).
- Insert in the middle of a full leaf: the part after `p_ext` moves (old leaf shortened by m with `le16_add_cpu(&eh_entries, -m)` X:1184, **after** the new leaf is dirtied),
  the new extent then goes to whichever leaf covers it. No balanced (half) split exists: "half full" needs the insert point at the middle. New leaf slots beyond eh_entries are zeroed (X:1166-1168); the old leaf's moved slots are **not** cleared (stale copies remain past eh_entries in the old leaf).
- A new index block (depth > 1) is created with eh_entries 1 (X:1219) holding the moved lower index entries.

Depth 1 -> 2 (the 1361st extent at 4096; first extent past 4*eh_max, X:1400-1458): root index full (4/4) and leaf full -> `grow_indepth` (root index node moved into a new
block with eh_depth 1, root eh_depth 2, eh_entries 1, **ei_block of slot 0 unchanged**) -> `goto repeat` -> `ext4_ext_split` at level 1 allocates one new leaf under the
new index block. Result: root(1 index) -> index block (5 entries: the 4 old leaves + the new one) -> leaves. Same step again for each deeper level.

Order of writes without a journal (records 3250, 3251): `ext4_handle_dirty_metadata` is `mark_buffer_dirty` (no ordering); new leaf buffer dirtied before the
parent index entry / root change; inode dirtied last (X:1173 < X:1280-1281; X:1367 < X:1387). Which blocks reach the disk before a stop is `unobserved`.
Content of an unwritten new block if the stop precedes its writeback: whatever the block held (zeros if never used; stale bytes of a freed block otherwise): `unobserved`.

### 2.4 Parameters and options of this path

| option | effect | pointer |
|---|---|---|
| `-o nodelalloc` | allocation in `ext4_get_block` at write time; also turns dioread_nolock off | S:4462-4464; `ext4_jbd2.h:423-424` |
| `-o dioread_nolock` (default) | writeback allocates **unwritten** extents, converted after the I/O; the final tree is initialized again, the intermediate commit is not | I:2375-2377; X:4007-4088 |
| `-o data=journal` | no delalloc, no dioread_nolock | S:5072-5073, 6680 |
| delalloc fallback (low free space) | allocates at write_begin instead of writeback | I:3090-3122 |
| `sync`/`fsync` between writes | splits writes into separate writebacks; does not change the extent form | `unobserved` for allocator placement |
| `stripe=`, mballoc tunables, `/proc` preallocation | change physical placement only: `unobserved` | not followed |
| mmap / O_DIRECT | O_DIRECT allocates through `ext4_iomap_alloc`: `EXT4_GET_BLOCKS_CREATE` past i_size, `CREATE_UNWRIT_EXT` inside (I:3700-3734) | traced |

### 2.5 What each record's form needs (checks against 2.1-2.4)

| record | form | needs | status |
|---|---|---|---|
| 001 | depth 0, 0 entries, eh_max 4 | section 1 | traced |
| 002 | 1 extent (or 2, 3 in root); ee_len 1 variant | gaps (holes) for 2 and 3 extents; length < 32769 | traced |
| 003 | 4 extents in root | 4 isolated runs; fifth would grow depth | traced |
| 004 | depth 1, one leaf, 5 extents | 5 isolated runs; the 5th insert grows (2.3). At block sizes where one leaf holds eh_max >= 5 (all) | traced |
| 005 | depth 1, 2 to 4 leaves | more than eh_max isolated extents, at most 4*eh_max; 700 at 4096 gives leaves of 340, 340, 20 (in-order) | traced |
| 006 | depth 1, 4 leaves | 1021..1360 at 4096 with in-order appends: last leaf holds count - 1020 | traced |
| 007 | depth 2 | more than 4*eh_max extents (1361 at 4096) | traced |
| 009/010 | depth 3 or 4 (and 5) at 1024 | 4*84^3 + 1 and 4*84^4 + 1 isolated extents (0.2): data space = one block per extent plus about 1/84 for leaves (about 190 GiB at 199148544 extents) and logical span 2 blocks per extent (about 400 million blocks); `-O 64bit` or 2^32 blocks or less | traced |
| 011 | first leaf holds eh_max, second holds 1 | 341 in-order extents at 4096 | traced |
| 012 | leaf fill levels | one entry (append split), middle split fill = entries after the insert point, no balanced split | traced |
| 013 | depth 1 without metadata_csum | no tail checksum is written, but the tail slot stays: eh_max unchanged (X:73-82 returns early; capacity formula has no csum term) | traced |
| 025 | split extent halves in two leaves | produced by the kernel only with a tail split of a unwritten/initialized extent whose halves land across a leaf boundary: `ext4_split_extent_at` insert path can create the second half in the next leaf (X:3259, 2101-2127); **not constructible by plain writes** (the next-leaf rule needs the new extent to have `ee_block` greater than the leaf's last) | `unobserved` |
| 026 | depth 1 with 1..4 leaf entries | section 6: only a punch or truncate leaves it; a later insert, merge or conversion collapses it | traced |

---

## 3. Length limits and large contiguous writes

Records: 017, 018, 020, 021.

- Initialized extent max 32768 (`EXT_INIT_MAX_LEN`, ee_len 0x8000); unwritten max 32767 (ee_len 0xFFFF): H:149-150.
- `ext4_ext_map_blocks` clamps one call to those (X:4427-4432) and `ext4_can_extents_be_merged` refuses merging beyond them (X:1802-1806). A run longer than the cap is therefore **always** at least two extents.
- Buffered write path: writeback maps in chunks of at most 2048 blocks (I:2104, 2146), so a 32768-block file is allocated in at least 16 calls. Whether the
  chunks are physically adjacent (they merge into one 32768 extent) depends on `ext4_mb_new_blocks`: `unobserved`. With dioread_nolock (default) the chunks
  are inserted unwritten (merge only up to 32767: the sixteenth chunk of 2048 cannot join) and converted afterwards; each conversion
  calls `ext4_ext_try_to_merge` (X:3890-3895) which merges initialized neighbours up to 32768. Final extent count (1 or 2) `unobserved`.
- 017: 32768 contiguous blocks give one extent only if the allocator and merges produce it (above); 018: 32769 or more blocks give at least 2 extents with the first ee_len = 32768 at most (merge cap) - traced.
- `fallocate` (section 5): 020: `len` 32767 blocks -> one unwritten extent, ee_len 0xFFFF (traced); 021: 32768 blocks -> first extent 32767 (ee_len 0xFFFF), then a second request of 1 block, unmerged (sum 32768 > 32767): ee_len 0x8001 (traced, X:4622-4730, 4427-4432, 1805-1806).
  `EXT4_GET_BLOCKS_NO_NORMALIZE` is set only when the request is <= 32767 blocks (X:4622-4623); larger requests are normalized by mballoc (placement only; the on-disk ee_len is still clamped, X:4476-4477).
- Free space: a contiguous 128 MiB (4096) run must exist; otherwise the allocator returns shorter runs and the file has more extents: `unobserved`.

---

## 4. Unwritten extent to initialized (write into preallocated space, zeroing)

Records: EXT4-R-055, 024, 600 (older), 611 (older), 019.

### 4.1 Path (traced)

- Default mount (dioread_nolock on): writeback `mpage_map_one_extent` calls `ext4_map_blocks(... CREATE | UNWRIT_EXT ...)` (I:2370-2379); on an existing unwritten extent
  `ext4_ext_handle_unwritten_extents` with `EXT4_GET_BLOCKS_UNWRIT_EXT` just returns it, unwritten (X:4035-4038). After the I/O, `ext4_convert_unwritten_io_end_vec`
  (X:5199) calls `ext4_map_blocks` with CONVERT -> `ext4_convert_unwritten_extents_endio` (X:3921-3941) -> `ext4_split_convert_extents` (X:3824-3919).
  `ext4_split_convert_extents`: no split when the extent equals the map (X:3850); `EXT4_EXT_MAY_ZEROOUT` set only when the extent end <= i_disksize or the map end (X:3857);
  `ext4_split_extent` (X:3417-3542) splits first at the end of the map, then at the start, both with `SPLIT_NOMERGE`; after the split `convert` marks the mapped part
  initialized and calls `ext4_ext_try_to_merge` (X:3885-3895). **Zero-out happens only when a split fails with ENOSPC, EDQUOT or ENOMEM** (`try_zeroout` X:3481-3520;
  with `CONVERT_UNWRITTEN` only when `m_len <= extent_max_zeroout_kb` blocks, X:3496-3503).
- `-o nodioread_nolock` or `nodelalloc` (or the non-delalloc `ext4_get_block` path, O_DIRECT excepted): a write at an unwritten extent falls to the default case of
  `ext4_ext_handle_unwritten_extents` (X:4053-4062) -> `ext4_ext_convert_to_initialized` (X:3565-3796). This is where **R-056 happens**:
  1. fast path: when the write starts at the extent's first block (or ends at its last), does not cover the whole extent (`map_len < ee_len`), and the neighbour **in the same leaf** is initialized, logically and physically adjacent and has room
     (`prev_len < 32768 - map_len`), blocks move from the unwritten extent to the neighbour by adjusting both extents; no new extent (X:3618-3721). `ee_block`/`ee_start`/`ee_len` of the
     unwritten extent shift by `map_len`.
  2. else zero-out: `max_zeroout = extent_max_zeroout_kb >> (blkbits-10)` blocks **only if the extent ends at or before eof_block** (max of i_disksize rounded up and the map end) (X:3724-3730).
     If `*allocated > map_len` and `*allocated <= max_zeroout`, the tail after the written range is zeroed (`ext4_ext_zeroout` -> `ext4_issue_zeroout`, X:3170-3181) and included in the initialized part (case 3/5, X:3746-3761);
     if `map_start - ee_block + map_len < max_zeroout` the head before the written range is zeroed and included (case 2/5, X:3762-3779). Both are strict as written (`<` for the head, `<=` for the tail).
  3. the remainder is split by `ext4_split_convert_extents` with `EXT4_GET_BLOCKS_CONVERT` (X:3783-3784).
  So: a unwritten extent of at most 8 blocks (4096) fully inside i_disksize, written anywhere inside, becomes one initialized extent with the unwritten blocks physically zeroed; larger remainders keep unwritten parts.
- Parameter rules: `extent_max_zeroout_kb` is a sysfs knob (`/sys/fs/ext4/<dev>/extent_max_zeroout_kb`, S:5489 default 32, E:1739); 0 disables zero-out (`max_zeroout` 0: X:3746); the value is in kB and the unit conversion depends on block size (8 blocks at 4096, 32 at 1024).
- Record 024: `fallocate` of 1024 blocks (4 MiB at 4096; file size grows: new_size = end, X:4918-4924, i_disksize updated at X:4758) then one block written in the middle. Default mount: conversion via end_io split -> 3 extents: unwritten [0,k), initialized [k,k+1), unwritten [k+1,1024) (traced). Non-default mount: `allocated` (about 512) exceeds `max_zeroout` (8): no zero-out, same 3 extents (traced). The record's "32 KiB below the remaining range" holds on both paths.
- Initialized -> unwritten: `convert_initialized_extent` (X:3943-3997) for ZERO_RANGE: `m_len > 32767` becomes 16383 (X:3959-3960), splits, may merge.

### 4.2 Older forms (era records)

- 611 (`ext4 driver v3.1` left neighbour, `v3.9` right neighbour): v3.1 `ext4_ext_convert_to_initialized` (X@3.1:2913-3016) zeroes whole extents of up to 14 blocks (`2*EXT4_EXT_ZERO_LEN`, EXT4_EXT_ZERO_LEN 7, X@3.1:2902, 2948-2962) and
  then `ext4_ext_try_to_merge` (no merge_up in v3.1: X@3.1:1597-1616). `ext4_split_extent_at` in v3.1 merges when `split == ee_block` and the flags carry no `PRE_IO` (X@3.1:2773-2789): writing the first block of an unwritten extent next to a
  physically contiguous initialized extent in v3.1 splits at the end of the written block (PRE_IO, no merge, X@3.1:2866-2877) then converts the first part and **merges it into the left initialized extent** (X@3.1:2884-2895 then 2773-2789).
  Four extents in the root plus this split need a fifth slot: the insert grows depth (X@3.1:1673+), so the "four extents" start is only the pre-write state. The v3.9 (right neighbour) tree is not in the sources: `assumed`, name `linux v3.9` in the summary.
  `ext4_can_extents_be_merged` in v3.1 differs from v7.3: no 32767 unwritten cap, an XOR test of the unwritten state, `max_len` by state (X@3.1:1506-1545).
- 600 (`v3.6` and earlier): v3.1 zeroes an unwritten extent of up to 14 blocks entirely on a write inside it, only if it is inside i_size (`eof_block`, X@3.1:2930-2962): "preallocate 14 blocks or fewer, then write inside" gives one initialized extent after the write; v3.6 itself is not in the sources: `assumed` from v3.1.
- In v7.3 the proactive zero-out is the `extent_max_zeroout_kb` form (section 4.1), no constant 14.

---

## 5. `fallocate` modes

Records: 019, 020, 021, 022, 024, 956 (collapse, insert), EXTENTS-003/004 (punch routes), 030 (old).

### 5.1 Entry and common guards (traced, X:4949-5029)

- `ext4_fallocate`: `FALLOC_FL_COLLAPSE_RANGE`/`INSERT_RANGE` on an encrypted inode -> EOPNOTSUPP (X:4961-4963); `WRITE_ZEROES` needs a block device with unmap write-zeroes (X:4968-4970); an unknown mode bit -> EOPNOTSUPP (X:4973-4976);
  `ext4_convert_inline_data` first (X:4979); then mode dispatch: plain allocate -> `ext4_do_fallocate` (X:4901-4940), PUNCH_HOLE -> `ext4_punch_hole`, COLLAPSE, INSERT, ZERO_RANGE / WRITE_ZEROES -> `ext4_zero_range`.
- Block-mapped files: `ext4_do_fallocate`, `ext4_zero_range`, `ext4_collapse_range`, `ext4_insert_range` return EOPNOTSUPP (X:4913-4916, 4795-4796, 5653-5654, 5755-5756); `ext4_punch_hole` works on both.
- Mode checks in the VFS before the call: offset+len beyond `s_maxbytes` -> EFBIG (`linux:fs/open.c:329-332` v7.3; v3.1 `open.c:263`, v2.6.28 `open.c:407`); PUNCH_HOLE requires KEEP_SIZE (VFS, `assumed`: not followed).

### 5.2 Plain allocate (mode 0 or KEEP_SIZE)

- `ext4_do_fallocate`: `new_size = end` only when no `KEEP_SIZE` and `end > i_size || end > i_disksize` (X:4918-4924); `inode_newsize_ok` (X:4921).
- `ext4_alloc_file_blocks` (X:4598-4774): flags `EXT4_GET_BLOCKS_CREATE_UNWRIT_EXT` (+ `NO_NORMALIZE` when len <= 32767 blocks, X:4622-4623); loops `ext4_map_blocks` per
  extent; every extent it creates is **unwritten** (`ext4_ext_mark_unwritten`, X:4485-4488); existing holes only: blocks already mapped are skipped (X:4332-4366: already-written blocks return as mapped, unwritten return as unwritten). i_size/i_disksize advance to the end only when `new_size` is set (X:4742-4758), partial progress advances to the last processed block (X:4735-4743).
  With `new_size > old_size` the tail of the old last block is zeroed first (X:4643-4646).
- 019: `truncate` to a size then `fallocate` inside it: `new_size = 0` (end <= i_size and i_disksize): size unchanged; unwritten extents inside the file. i_disksize equals i_size only after the truncate wrote them (`ftruncate` extension updates both: assumed, `I`, not followed).
- 020/021: section 3. 022: `--keep-size` on an empty file: `new_size` 0: extents unwritten beyond i_size (0); i_size stays 0 (X:4735-4736); the extent form is the same as 020.
- Result extent boundaries: each `ext4_map_blocks` call clamps at 32767 blocks (X:4430-4432) and unwritten extents merge only up to 32767 (X:1805-1806).
- A fallocated range over already-allocated blocks: no change (X:4332-4366). A fallocate that spans a hole between two extents creates unwritten extents there, merging with an unwritten neighbour when physically and logically contiguous (X:2044-2065).

### 5.3 Punch hole (`FALLOC_FL_PUNCH_HOLE | KEEP_SIZE`, also `debugfs punch` equivalent for kernel builds)

- `ext4_punch_hole` (I:4458-4565): nothing happens at `offset >= i_size` (I:4481-4482); `end` clamped to the block holding i_size (I:4488-4491); partial edge blocks are zeroed in page cache, whole blocks removed by
  `ext4_ext_remove_space(start_lblk, end_lblk-1)` (I:4538-4541).
- `ext4_ext_remove_space` (X:2845-3099): if the last block to remove lies strictly inside an extent, the extent is first split with `ext4_force_split_extent_at(.., end+1, nofail)` (`SPLIT_NOMERGE`, X:331-342, 2912-2936); this can allocate a new leaf (and so a deeper tree) even though it is a removal.
  `ext4_ext_rm_leaf` (X:2622-2822) removes whole extents or trims their tails; for a punch (`end != EXT_MAX_BLOCKS-1`) it memmoves the later extents up **and zeroes the last slot** (X:2761-2776); for a truncate (`end == EXT_MAX_BLOCKS-1`) it leaves the removed slot's old bytes except `ee_len` 0 and pblock 0 (X:2746-2750, 2761-2776).
  An emptied leaf is freed and its index entry removed (X:2817-2818, `ext4_ext_rm_idx` X:2313-2370); only when the **root** ends with eh_entries 0 are eh_depth reset to 0 and eh_max to 4 (X:3077-3090). There is no other tree shrink: "TODO: flexible tree reduction" (X:3077). Punching does not collapse a one-leaf depth-1 tree.
- Fixture routes in the records: 003 (punch every second block of 8): punches of single blocks 1, 3, 5, 7 leave 4 extents (initialized) of one block each; sequence of splits: the first punch splits one extent into two at `end+1` then removes the tail (X:2931), all within the root capacity 4 only if the file had at most 4 extents at every moment: an 8-block single extent punched at block 1 gives extents [0,1) and [2,8): 2 extents; then block 3: 3 extents; block 5: 4; block 7 (last block) trims: 4 extents. Traced.
  004 by punch: the same chain with 4 more splits; the fifth extent arrives while the root holds 4: the split insert (`ext4_split_extent_at` -> `ext4_ext_insert_extent`, X:3259) calls `create_new_leaf`; the result is depth 1 (traced).
- Zero-range partial edge: `ext4_zero_range` (X:4780-4899): rounds to blocks; unaligned edges allocate unwritten and zero the partial block in cache (X:4811-4819); aligned middle uses `CONVERT_UNWRITTEN` (X:4848-4859) so the middle becomes **unwritten** (zeroing as unwritten extents, no data written) and splits/merges follow.

### 5.4 Collapse range and insert range (956, base for same-state contiguous pairs)

- Collapse (X:5637-5728): offset and len multiples of the cluster size (X:5656); `end < i_size` else EINVAL (X:5662-5663); removes [start,end) with `ext4_ext_remove_space` (X:5698), then `ext4_ext_shift_extents(.., SHIFT_LEFT)` (X:5705-5706, 5494-5630); i_size -= len.
  `ext4_ext_shift_path_extents` (X:5396-5484) moves `ee_block` and **merges** each shifted extent into its left neighbour when `ext4_ext_try_to_merge_right(ex_start - 1)` succeeds (X:5439-5444); merge only within one leaf.
- Insert (X:5738-5852): offset and len cluster-aligned, `offset < i_size`, `len <= s_maxbytes - i_size` (X:5758-5765); splits the extent at `offset` with `SPLIT_NOMERGE | METADATA_NOFAIL` (X:5817-5823), then shifts the tail right by `len` (X:5839-5840, SHIFT_RIGHT: `ext4_ext_try_to_merge_right(ex_last)` after each shift, X:5448-5451).
  A right shift opens a logical gap of `len` blocks, so the two halves of the split extent are never logically adjacent after it.
- Same-state contiguous pair in one leaf: the kernel code paths that split with `SPLIT_NOMERGE` (X:2931 truncate boundary, X:3864 conversion, X:5819 insert range, `ext4_swap_extents` X:5949+ `ext4_force_split_extent_at`) leave halves unmerged, but each is followed by a removal, a conversion (changes state), a shift (opens a gap) or `try_to_merge` (swap: X:6019-6020).
  The code does not show an operation that leaves two same-state, logically and physically adjacent extents in one leaf; across two leaves, `ext4_ext_try_to_merge` never looks into the neighbouring leaf (X:1912-1932), so an adjacent pair split across a leaf boundary (e.g. after `ext4_ext_split` at the boundary) can exist. **Which operation produces a pair: `unobserved`** (record 956 states the same).
- `EXT4_IOC_MOVE_EXT` (`ext4_move_extents`, MV:574-658) guards: not the same inode, same fs, both regular, not bigalloc (EOPNOTSUPP, MV:442-446), not DAX, not data-journal, not encrypted, both extent-mapped, donor not suid/sgid/immutable/append, not swap or quota files, both sizes non-zero (MV:416-510); start offsets equal modulo the page (MV:524-529); ranges below 0xffffffff blocks (MV:531-540); length clipped to both EOFs (MV:542-556). The swap is `ext4_swap_extents` (X:5875+), which splits at both ends with `ext4_force_split_extent_at` and merges after the swap (X:6019-6020).

### 5.5 Old fallocate (record 030, `v2.6.39` and earlier)

- v2.6.28: `s_maxbytes` for an extent file = `(1 << 32) << blkbits) - 1` (`linux:fs/ext4/super.c@v2.6.28:1735-1738`); with no `huge_file` it is lowered to `((2^32-1) >> (blkbits-9)) << blkbits` (same file, 1722-1733, 1741-1742), which is below 2^32 blocks for every block size >= 1024. So the form of 030 needs `huge_file` (the record lists it).
- v3.1 and v7.3: `s_maxbytes = (2^32 - 1) << blkbits` (`S` v7.3: 3467-3495; v3.1 `super.c:2300-2301`). Offset 4294967295*bs + len (bs-1) = (2^32-1)*bs + bs - 1 is **above** that, so the VFS refuses it with EFBIG (`open.c@v3.1:263-264`) before `ext4_fallocate`. The call as the record states it (`offset + len` equals `s_maxbytes`) is therefore valid for the v2.6.28 arithmetic only; where the era boundary between the two formulas lies (`v2.6.39` or `v3.0`) is not in the sources (the v2.6.39 tree is missing): `assumed`.
- Neither v2.6.28 nor v3.1 `ext4_fallocate` has an explicit guard against block 0xffffffff in `ext4_map_blocks` (v3.1 `extents.c:3754-3845` calls `inode_newsize_ok`; `EXT_MAX_BLOCKS` guard on `m_lblk` is v7.3 only, I:723-725). The BUG_ON the record mentions is not located in the available trees: `unobserved`.

---

## 6. Tree collapse (`ext4_ext_try_to_merge_up`), shrink and the "one leaf of at most four extents" form

Records: 026, 004 (variant), base layouts.

- `ext4_ext_try_to_merge_up` (X:1866-1906) runs from `ext4_ext_try_to_merge` (X:1931), which `ext4_ext_insert_extent` calls after every insert (X:2200-2203), `ext4_convert_to_initialized` (X:3890-3895) and the shift paths call. It collapses only when: depth is 1, the root has exactly one index entry, and the leaf's `eh_entries <= 4` (X:1874-1877); needs 2 credits (`ext4_journal_extend`, X:1884-1886: if extending fails the collapse is silently skipped). It copies the leaf entries into the root (X:1897), sets root `eh_max` to 4 (X:1901), and frees the leaf block (X:1904-1905).
- Not called from truncate/punch (`ext4_ext_remove_space`: no merge call; trees shrink only to depth 0 when empty, X:3077-3090), nor from `SPLIT_NOMERGE` operations.
- Hence 026 is built by a punch or truncate after the tree grew (section 5.3), and stays collapsed-free only if nothing inserts, converts or merges afterwards (including the writeback conversion of a dioread_nolock write; a sync between the punch and unmount is harmless, an append after it is not).
  A leaf of exactly 4 collapses too (`> max_root` is the refusal, X:1876); so "a leaf of exactly four is the same reader form" holds on disk only when no merge runs. The record's "fewer than four" comment concerns e2fsck, not this code: with the kernel, a leaf of up to 4 entries collapses at the next merge call.
- `ext4_ext_rm_idx` (X:2313-2370) fixes `ei_block` of parent entries on the left spine (X:2346-2356).

---

## 7. `chattr +e` / `EXT4_IOC_MIGRATE` (block-mapped file to extents) and the reverse

Records: EXT4-R-017, 983, 3252.

### 7.1 Path (traced)

- `chattr +e` -> `EXT4_IOC_SETFLAGS` / `FS_IOC_SETFLAGS` -> `ext4_ioctl_setflags` (IO:590-713): `migrate = 1` when the EXTENTS_FL bit changes (IO:619-620); the flag loop skips `EXT4_EXTENTS_FL` (IO:670); after the other flags are written, `ext4_ext_migrate` for +e, `ext4_ind_migrate` for -e (IO:704-709).
- `EXT4_IOC_MIGRATE` (IO:1686-1706): owner or capable (IO:1689), then `ext4_ext_migrate` with `inode_lock`.
- Guards `ext4_ext_migrate` (M:427-436): returns EINVAL when the volume lacks `extent`, the inode is already extent-mapped, or has inline data; a **fast symlink** (`i_blocks == 0`) returns 0 with nothing done (M:432-436).
- `ext4_ext_migrate` (M:410-599): creates a temporary inode in the original's group (goal = first inode of that group, M:458-459) owned like the original (M:460-463): `ext4_new_inode(S_IFREG, ...)` -> mode 0x8000 (no permission bits), extent flag and an empty tree from A:1341-1347.
  Order: (1) new inode, tmp `i_csum_seed` := **the original's seed** (M:475-477, so tree blocks carry checksums valid for the original inode number/generation); (2) `i_size_write(tmp, size of original)` (M:478); `clear_nlink(tmp)` (M:483); `ext4_ext_tree_init(tmp)`
  marks it dirty (M:485), then `ext4_journal_stop` (M:486): **this transaction holds the tmp inode: i_links_count 0, i_size = original size, EXTENTS_FL, empty header** (record 983 stage 1).
  (3) `EXT4_STATE_EXT_MIGRATE` set on the original (M:504-506); (4) the block map is walked: direct slots 0-11, then indirect, double, triple (M:518-547) with `update_extent_range` (M:65-88) merging
  runs that are logically and physically adjacent, `finish_range` (M:21-63) inserting each run into the tmp inode with `ext4_ext_insert_extent(.., 0)` (flags 0: merge and `merge_up` allowed; M:55); each insert can restart the handle (credits via `ext4_datasem_ensure_credits`, M:52) so each extent or growth step may be a separate transaction (`unobserved`);
  (5) `ext4_ext_swap_inode_data` (M:287-351): fails with EAGAIN when a block allocation happened since (`EXT4_STATE_EXT_MIGRATE` cleared, M:313-317); copies the tmp `i_data` into the original, sets EXTENTS_FL, adds tmp `i_blocks` (M:323-337), frees the indirect, double-indirect, triple-indirect blocks (M:344, 179-285), marks the original dirty;
  (6) the tmp inode is reset (size 0, blocks 0, seed restored, tree re-init; M:576-590) and dropped (`iput`, evicted because nlink 0).
- Guard: a run of more than 32768 contiguous blocks is written with `ee_len = last - first + 1` **without a cap** (M:33): lengths above 32768 turn into ee_len > 0x8000, i.e. an unwritten extent of the wrong length. Reachable only by a block-mapped file with a contiguous run of at least 32769 blocks (traced).
- Resulting form on a file with a single contiguous run: depth 0, one extent (the indirect blocks are freed). With five or more runs: depth 1 through the same `ext4_ext_grow_indepth` (2.3); the leaf block is allocated for the **tmp inode** (goal from the tmp inode), charged to the owner (quota via `ext4_new_inode`'s owner argument, M:460-463).
  A hole in the block map is a gap in the tree (curr_block advanced, M:526, 534, 141, 171).
- Reverse (`chattr -e`, `ext4_ind_migrate`, M:604-685): EINVAL without `extent` or EXTENTS_FL; EOPNOTSUPP with bigalloc (M:622-623), volume > `EXT4_MAX_BLOCK_FILE_PHYS`, depth != 0, more than one extent, or an extent whose end reaches block 12 (M:654-669). So only files of at most 12 blocks in one extent convert back.

### 7.2 Interrupted states (983, 3252): what a stop leaves (traced from the order above; the timing itself is `unobserved`)

| stage | state of tmp inode (on disk) | other |
|---|---|---|
| after (2), before the first `finish_range` | links 0, i_size = orig, EXTENTS_FL, root header eh_entries 0, eh_max 4, depth 0, rest of i_block zero | original untouched, block-mapped |
| partial (4), extents 1..4 | the same with eh_entries 1..4; extent k at 52+12*(k-1); `ee_len` = run length (no unwritten bit); the data blocks are those of the original's runs | the blocks are also referenced by the original: double reference |
| partial (4), 5th run | depth 1: root index at 52 (`ei_block` first run start, leaf in `ei_leaf_lo/hi`); leaf block with the runs, **tail checksum computed with the original's seed** | the leaf block belongs to the tmp inode (allocated with its goal) but verifies only against the original inode's number+generation |
| after (5) | original is extent-mapped; tmp inode is reset | complete |

Mapping to the field edits in 983: i_links_count offset 26, i_size_lo offset 4, header at 40..51, first extent at 52..63 (ee_block 52, ee_len 56, ee_start_hi 58, ee_start_lo 60) match the layout in 0.1 and E:794-853 (traced). Differences between the field-edit base and a kernel-made tmp inode: mode 0x8000 vs the debugfs file's mode; uid/gid = original's; the kernel header has `eh_generation` 0; i_blocks 0 in the tmp inode in the kernel flow until swap, whereas a debugfs-written B has its own blocks (`assumed`: not followed for debugfs).

---

## 8. Bigalloc clusters (031, 032)

- Needs `-O bigalloc` and `extent` (kernel: `ext4_ext_map_blocks` cluster logic; mke2fs refuses bigalloc without extents: not followed here). Cluster ratio 2^(s_log_cluster_size - s_log_block_size) from the superblock: 2 and 16 in the records.
- First write at logical block `L` with `c = L mod ratio` (X:4387): allocation request length = clusters covering `c + len` blocks; goal and logical shifted back by `c` (X:4454-4456), physical block = cluster start + c (X:4481): **`ee_start` has the same offset inside the cluster as `ee_block`** (so that `get_implied_cluster_alloc` works, X:4446-4453). For L = 3, ratio 16: `ee_block` 3, `ee_start & 15 == 3`, one whole cluster allocated; blocks 0..2 of the cluster unused.
- Second extent in the same cluster (032): block 0 written first (cluster allocated: `ee_block` 0 len 1), then block 2: `get_implied_cluster_alloc` (X:4131-4190) finds `rr_cluster_start == ex_cluster_end`, so no new cluster: `newblock = (cluster start of the last block of ex) + c_offset`, `m_len` limited to the rest of the cluster and to the next extent (X:4151-4182); the extent is inserted separately (hole at block 1 prevents the merge, X:1798-1800): two extents `ee_block` 0 len 1 and `ee_block` 2 len 1, `ee_start` p and p+2.
- Collapse and insert range need cluster-aligned offset and length (X:5656, 5758); `EXT4_IOC_MOVE_EXT` is refused (MV:442-446); `ext4_ind_migrate` refused (M:622-623).
- Delalloc: cluster reservations (`ext4_es` pending tree) change only accounting; same on-disk extents (`unobserved` for the interplay with `fsync` batching).
- `extent_max_zeroout_kb`: in blocks as ever, not clusters.

## 9. 64bit volumes above 2^32 blocks (015, 016)

- Superblock `s_blocks_count` 64 bits only with `64bit` (S:4754 region, 5315). Mount refuses when `blocks_count > device size` (`bad geometry ... exceeds size of device`, S:4867-4874): the block device or loop file must be at least the filesystem size (a sparse file over 16 TiB for 4096-byte blocks, backed by a host file system that supports it): `traced`; `generic_check_addressable` (S:4859-4865) needs a 64-bit `sector_t` (always in v7.3).
- Extent pointers carry the high 16 bits in `ee_start_hi` and `ei_leaf_hi` (0.1): `ee_start_hi` is 0 only below 2^32.
- **Data goal is the second group of the flexgroup of the inode's group** (B:985-987, regular file, flex size >= 4; default flex_bg 16 from mke2fs, `assumed`). The file's data lands past block 2^32 only if group `((g & ~15) + 1) * blocks_per_group >= 2^32`, i.e. the directory's group g is at least group number 2^32 / blocks_per_group (131072 at 4096-byte blocks, 32768 blocks per group); a directory group in the last flexgroup before the boundary yields data below it.
  The inode goes to the parent's group when it has free inodes (`unobserved`: `find_group_other`/Orlov not followed).
- 016: leaf allocation (`ext4_ext_new_meta_block`, X:264-275) takes the goal near the file's extents (`ext4_ext_find_goal`, X:215-259), then mballoc; in `ext4_ext_grow_indepth` the goal is the inode goal (depth 0, X:1329) or just below the first index's block (X:1323-1328). If the goal group is full the allocator scans on: whether the leaf lands past 2^32 when free space exists only there: `unobserved`.

## 10. File size limits (029)

- `s_maxbytes = ext4_max_size(blkbits, has_huge_files)` (S:3467-3495, set at S:5312): `res = (2^32 - 1) << blkbits`, capped by `upper_limit`; **without `huge_file`** `upper_limit = ((2^32 - 1) >> (blkbits - 9)) << blkbits` (about 2 TiB at 4096), which is below `res` for every block size (blkbits >= 10). So `huge_file` is required at every ext4 block size; "or a block size where that offset is allowed" matches none (a 512-byte block, not an ext4 size, would equal it).
- With `huge_file`: last writable block is 2^32 - 2 (`EXT4_MAX_LOGICAL_BLOCK` 0xFFFFFFFE, E:789; I:3776, 3861), end offset (2^32-1)*bs = `s_maxbytes` (`generic_write_checks`; allowed with `pos + count <= s_maxbytes`, `assumed`: VFS not followed).
  A write at block 2^32 - 1 is refused by `ext4_map_blocks` (I:723-725: `m_lblk >= EXT_MAX_BLOCKS` is EFSCORRUPTED).
- Written form: one extent `ee_block` 0xFFFFFFFE, `ee_len` 1 in the root (`ext4_valid_extent`: `lblock + len <= lblock` refuses wrap, X:375-376; 0xFFFFFFFF does not wrap), depth 0 (`ext4_ext_check_overlap` X:1970 does not trigger); i_size = (2^32 - 1) * bs, `i_size_high` non-zero (E:820); `i_blocks` holds the one data block (i_blocks_lo; `huge_file` makes it 48-bit: osd2 l_i_blocks_high at inode offset 116, `assumed` not followed).
- A write at the file end with delalloc reserves a cluster: needs free space; the host-file offset (a 16 TiB file) is a page-cache index of 2^32-2 pages at 4096 (fits 64-bit).

## 11. Kernel built with `AGGRESSIVE_TEST` (934, 944)

- The switch is the commented macro `AGGRESSIVE_TEST_` in `ext4_extents.h:18` (trailing underscore: disabled); a build defines `AGGRESSIVE_TEST`. It is a stock-kernel source change; `unobserved` for Phase 2.
- With it: `ext4_ext_space_block` (check 0) = min(capacity, 6), `ext4_ext_space_block_idx` = min(capacity, 5), `ext4_ext_space_root` = min(4, **3**), `ext4_ext_space_root_idx` = min(4, 4) = 4 (X:277-329). New depth-0 roots (`ext4_ext_tree_init`, X:880; `ext4_ext_remove_space` reset, X:3086) get eh_max **3**; **no code gives eh_max 2** (record 934 variant "2" is not produced).
  Non-root leaf eh_max 6 -> tail at 12 + 72 = 84, non-root index eh_max 5 -> tail at 12 + 60 = 72 (H:89-91). Root of depth 1 after growth: eh_max 4 (X:1377).
- `ext4_can_extents_be_merged` refuses merging when `ext1_ee_len >= 4` (X:1808-1811).
- Reader checks use `check = 1` capacities (`ext4_ext_max_entries` X:344-362, check at X:474-478: `eh_max > max` is "too large eh_max"), so the kernel's smaller eh_max passes its own reader.
- Capacity numbers of 944 (eh_max below capacity by 1 or 2): the libext2fs verify bound is outside this unit.

## 12. Extent status tree (`extents_status.c`)

Not on a path that decides on-disk form (grep of the file: no `ext4_ext_*` writer calls; only `ES_AGGRESSIVE_TEST` code at `extents_status.c:670-696` reads `ext4_find_extent` to cross-check). The delalloc `EXTENT_STATUS_DELAYED` state affects only whether `ext4_map_blocks` queries disk
(I:738-759). Zero-out and merge decisions are in `extents.c` (sections 2 and 4). No claim depends on the cache.

---

## 13. Records traced to sections (cross-reference)

| record | sections | notes for the check unit |
|---|---|---|
| 001 | 1 | needs `extent`; `inline_data` volume: small file may be inline |
| 002 | 1, 2.2, 3 | directory kind: same layout (2.2 goal flags differ only for non-regular) |
| 003 | 2.5, 5.3 | holes needed; punch of single blocks yields it; `merge` rule |
| 004 | 2.3, 2.5, 5.3 | the fifth insert grows; stale slots 64..99 |
| 005-007, 011, 012 | 2.3 (split, depth 2), 0.2 | in-order appends fill leaves; no half split |
| 009, 010 | 0.2, 2.3 | data space is the binding constraint (190 GiB at 1024 for depth 5) |
| 013 | 0.3 | no checksum, same capacity |
| 015, 016 | 9 | device size at least fs size; data goal = second flexgroup group |
| 017, 018 | 3 | clamp 32768; writeback 2048-block chunks |
| 019 | 5.2 | `new_size` 0 inside i_size |
| 020, 021 | 3, 5.2 | 32767 / 32767+1 (ee_len 0xFFFF, 0x8001) |
| 022 | 5.2 | keep-size: i_size unchanged |
| 024 | 4.1 | three extents on both mount paths |
| 025 | 2.5, 6 | not constructible by plain writes; `unobserved` |
| 026 | 5.3, 6 | collapse on any later merge |
| 029 | 10 | `huge_file` at every block size |
| 030 | 5.5 | era arithmetic of `s_maxbytes` |
| 031, 032 | 8 | `ee_start` mod ratio == `ee_block` mod ratio |
| 600, 611 | 4.2 | v3.1 only; v3.6, v3.9 missing |
| 934, 944 | 11 | eh_max 3 (not 2); leaf 6 / index 5 |
| 956 | 5.4 | no operation shown to leave a same-state pair in one leaf |
| 967 | 2.3 | `ei_block` = first extent's `ee_block` (X:1378-1379); depth-2 variant after the 1361st extent |
| 3250 | 2.3 | tail split makes an empty new leaf (m = 0) first; middle split shortens the old leaf after the new one is dirtied |
| 3251 | 2.3 | inode dirtied after the buffer (X:1367 < X:1387) |
| 3252, 983 | 7 | leaf checksum uses the original's seed; tmp inode state table |
| 6050 | 2.3, 0.1 | `ei_unused` = high half of `ee_start_lo`; needs first extent at pblock >= 65536; stale slots 64..99; other reserved bytes (`eh_generation`, `ei_unused` of block nodes): the kernel never sets them (zero-init X:1144, 1223, 1348-1351) |
| EXT4-R-017 | 7 | chattr +e / EXT4_IOC_MIGRATE |
| EXT4-R-055 | 4.1 | needs non-default mount or a failed split; i_disksize bound |

---

## 14. Base layouts (kernel-written bases of the inputs)

Common to every base. All offsets are bytes from the start of the image file unless "inode+" or "block+" is written.

### 14.1 Fixed by mke2fs, not by the kernel (`assumed`: belongs to the mke2fs trace; the kernel only rewrites fields in place)

| structure | where | size | checksum | status |
|---|---|---|---|---|
| boot area | 0 | 1024 | none | assumed |
| superblock | 1024 | 1024 | crc32c of bytes 0..1019 at offset 1020 (`s_checksum`) with `metadata_csum` | assumed (primary copy; kernel rewrites s_free_*, s_mtime, s_wtime, s_mnt_count, `s_state`, lifetime writes at each commit/unmount) |
| group descriptors | block after the superblock (block 1 at 4096-byte blocks, block 2 at 1024) | 32 (no 64bit) or 64 (64bit, `mke2fs.conf.in:14`) per group | crc16/crc32c per descriptor | assumed |
| block/inode bitmaps, inode table | per group, in flex groups for `flex_bg` (first group of the flexgroup holds the tables of 16 groups) | inode table: inodes_per_group * 256 | bitmap checksums in the descriptor; inode checksum per 0.3 | assumed |
| journal inode | inode 8, size chosen by mke2fs | | jbd2 superblock in its first block | assumed; clean after unmount (`s_start` 0) assumed |
| quota inodes | none unless `quota` is on; none of these bases uses them | | | assumed (not applicable) |
| file length of the image | set by mke2fs (the kernel mounts through a loop device or direct file; it never changes the length of the backing file) | | | assumed |

Kernel-modified fields the bases depend on: bitmaps and group descriptors (free counts, `bg_flags` such as `ITABLE_ZEROED`, `INODE_UNINIT`/`BLOCK_UNINIT` cleared on first use) and the inode table slot of each file (inode number from the Orlov allocator: `unobserved`).

### 14.2 Inode of an extent-mapped file as the kernel leaves it (traced where marked)

| field | offset | size | value | source |
|---|---|---|---|---|
| i_mode | 0 | 2 | regular 0x8000 | permission bits from the creating process (umask), `unobserved` |
| i_size_lo | 4 | 4 | file size low 32 bits (high 32 at 108) | traced, E:794-853 |
| i_links_count | 26 | 2 | 1 for a file | traced |
| i_blocks_lo | 28 | 4 | (data blocks + extent blocks) * (bs/512) | `assumed` |
| i_flags | 32 | 4 | has 0x80000 (EXTENTS_FL) | A:1344, E:503 |
| i_block | 40 | 60 | root node (0.1) | traced |
| i_generation | 100 | 4 | random at creation (seed input) | `assumed` |
| i_checksum_lo | 124 | 2 | with `metadata_csum` | I:60-126 |
| i_extra_isize | 128 | 2 | 32 (kernel writes `sizeof(ext4_inode) - 128` for new inodes at 256-byte inodes) | `assumed` |
| i_checksum_hi | 130 | 2 | present when i_extra_isize >= 4 | I:123-126 |

### 14.3 Per base

**EXT4-VAL-INODE-006** (empty regular file; also base of EXT4-CHK-EXTENT-022, 004, 005, 019): inode as 14.2 with i_size 0, i_blocks 0, root: header @40: `0A F3` magic, eh_entries 0 @42, eh_max 4 @44, eh_depth 0 @46, eh_generation 0 @48; bytes 52..99 zero (traced: X:872-883, I:5787-5788). Other writers (mke2fs -d, fuse2fs, libext2fs mkdir) are not this tool: no claim here.

**EXT4-EXTENTS-002** (one contiguous run, below 32769 blocks): root header eh_entries 1; extent 1 @52: ee_block 0 @52, ee_len n @56 (n <= 32768, initialized), ee_start_hi @58, ee_start_lo @60; bytes 64..99 zero. i_size = n*bs when the last block is full. Physical start: goal is the second group of the flexgroup for a regular file with flex_bg 16 (B:985-987): a pblock of at least `blocks_per_group + first_data_block` is expected, exact value `unobserved`. A directory of this kind has the same root, ee_len = directory blocks, ee_block 0.

**EXT4-EXTENTS-003** (four isolated extents): eh_entries 4; extents @52, 64, 76, 88 with ee_block 0, 2, 4, 6 (write route) or the punched form; ee_len 1 each; 88..99 occupied. No leaf block. i_blocks = 4*(bs/512). Physical placement `unobserved` (may be adjacent physically; logically gapped, so no merge).

**EXT4-VAL-EXTENT-002** (depth 1, five extents): root @40: eh_entries 1 @42, eh_max 4 @44, eh_depth 1 @46, eh_generation 0 @48; index entry @52: ei_block = first extent's ee_block (`ee_block` of extent 1) @52, ei_leaf_lo @56, ei_leaf_hi @60, ei_unused @62 (high half of the old first extent's `ee_start_lo`, non-zero when it started at >= 65536); inode bytes 64..99 = old extents 2, 3, 4 (stale, `ee_block` 2, 4, 6 at 64, 76, 88 etc.). Leaf block (one block, `blocksize` bytes, at physical `ei_leaf`): header @0: magic, eh_entries 5, eh_max per 0.2, depth 0, generation 0; extents @12, 24, 36, 48, 60 (blocks 0, 2, 4, 6, 8 in the record's write route); zero up to the tail; tail at 12 + 12*eh_max: `crc32c(i_csum_seed, block[0 .. tail))`; i_blocks includes the leaf block. All traced (X:1312-1392, 73-83). Placement of the leaf: at depth 0 the goal is `ext4_inode_to_goal_block` (X:1323-1329: `goal` stays 0, so the else branch applies), exact block `unobserved`.

**EXT4-VAL-EXTENT-003** (several leaves): root eh_entries k (2..4) index entries @52 + 12*i with ei_block = first logical block of each leaf (in-order appends: leaf 0 starts at the first extent's ee_block, leaf j at the `ee_block` of the extent whose insertion created it, X:1088); leaves: all full except the last (eh_entries = eh_max for full ones; 700 extents at 4096: 340, 340, 20). Leaf slots beyond eh_entries are zero in a split-created leaf (X:1166-1168); in the leaf that was created by growth, bytes between eh_entries and the tail are zero (X:1351). Index entries of the root past eh_entries: zero (new root slots are never written beyond slot 0 and the stale ones from depth 0 at 64..99: **the stale extent bytes of the old root slots 2..4 survive until overwritten by index entries 2..4**: after 4 leaves all of 64..99 are rewritten).

**EXT4-VAL-EXTENT-004** (depth 2): root eh_entries 1, eh_depth 2, one index entry whose `ei_block` = first logical block (unchanged from the depth-1 root slot 0, X:1375-1380 guard) and `ei_leaf` -> an index block: header eh_depth **1**, eh_entries 5 (more than 1360 extents at 4096: 4 full leaves + 1), eh_max per 0.2, tail checksum; the stale slots 64..99 of the inode keep the old depth-1 root's index entries 2, 3, 4 (stale index bytes). Leaves as in 005. At 1024-byte blocks with depth 3 (4*84^2+1 = 28225 extents) the same step repeats: root -> index (depth 2) -> index (depth 1) -> leaves. For depth 4 and 5 see 0.2. Index-block `ei_unused` bytes: zero (a new index entry is stored by `ext4_idx_store_pblock`, which writes lo and hi only; the block is zero-filled first X:1351 or fully set X:1219-1226).

**EXT4-VAL-EXTENT-012** (sparse file, last block): root eh_entries 1, one extent @52: ee_block 0xFFFFFFFE, ee_len 1, ee_start from the allocator; i_size_lo/hi = (2^32 - 1)*bs split across offsets 4 and 108; needs `huge_file` (section 10); no leaf block. Traced from X:4427-4490 and S:3467-3495; physical start `unobserved`.

**EXT4-CSUM-015** (extent block on `metadata_csum,extent`): as EXTENTS-004 with the tail checksum computed over `block[0 .. 12+12*eh_max)` with the inode's seed; the seed derives from `s_csum_seed` (UUID based, or `s_checksum_seed` with `metadata_csum_seed`), inode number and `i_generation` (0.3): the same bytes are valid only for that inode. Traced.

**a removed case** (migrate interruption): tmp inode layout in 7.2: i_mode 0x8000, i_uid/gid the original's, i_links_count 0, i_size = original size, i_flags EXTENTS_FL, root header (eh_entries 0 or 1..4 or depth 1), i_checksum: the tmp inode's `i_csum_seed` is set to the original's seed before the first `ext4_mark_inode_dirty` (M:475-477, then `ext4_ext_tree_init` M:485), and `ext4_do_update_inode` computes the inode checksum from `ei->i_csum_seed` (I:5728 -> I:60-126). **The tmp inode's on-disk inode checksum, and the checksum of every extent block it owns, are therefore computed with the original's inode number and generation**; read back as the tmp inode (its own number/generation) both fail verification. The field-edit base of 983 uses `checksum: recompute`, which gives a valid checksum for the tmp inode: a difference from the kernel state (traced; whether e2fsck reports it is Phase 2). The original inode: block-mapped (i_block 12 direct pointers @40..87, IND @88, DIND @92, TIND @96), EXTENTS_FL clear, `EXT4_STATE_EXT_MIGRATE` is in-memory only.

---

## 15. Traps (a build from what an option is for would miss these)

1. **Small images are 1024-byte-block images.** `mke2fs -t ext4` of a file under 512 MiB without `-b` takes the `small` size type: block size 1024, inode ratio 4096 (`mke2fs.conf.in:16-19`, `mke2fs.c:1489-1499`). All capacity numbers (0.2) change (84 per leaf), and group size is 8192 blocks.
2. **dioread_nolock is on by default**; writeback allocates unwritten extents and converts after the I/O. A kernel stop between those leaves unwritten extents of a file that was never fallocated; zero-out (R-056) needs `nodioread_nolock` or `nodelalloc`, an extent inside `i_disksize`, and at most `extent_max_zeroout_kb` (8 blocks at 4096).
3. **Extent merges are physical as well as logical** (X:1786-1816): two writes with a hole between never merge; two adjacent writes do, so "write blocks 0 and 1" is one extent.
4. **No balanced splits**: the split point is the current extent; appends leave full leaves and a one-entry new leaf (so "half full" needs a middle insert, and a 50/50 leaf appears only from a middle insert at the median).
5. **Growth leaves stale root slots and `ei_unused`**; a punch zeroes its freed slot, a truncate does not (X:2761-2776): unused slot bytes of a "clean" file depend on the history.
6. **One merge collapses a one-leaf tree** with at most 4 entries (X:1866-1906); punch and truncate never do. A write after the punch (even a writeback conversion) destroys 026.
7. **Punch and truncate can grow the tree** (boundary split needs a slot, X:2931) and fail with ENOSPC only if no metadata block is free (NOFAIL, X:339).
8. **`fallocate` makes unwritten extents of at most 32767 blocks**; 32768 blocks is two extents, 0xFFFF and 0x8001. Collapse/insert range need cluster-aligned values and `end < i_size` / `offset < i_size`.
9. **`fallocate` without KEEP_SIZE moves i_size and i_disksize** (X:4918-4924, 4742-4758), keep-size does not; a punch past i_size does nothing (I:4481).
10. **029 needs `huge_file` at every block size**; a write at block 0xFFFFFFFF is EFSCORRUPTED. Era 030: the `s_maxbytes` formula changed between v2.6.28 and v3.1, so the call of the record is EFBIG in the VFS on v3.1 and later.
11. **015/016**: the data goal is the *second* group of the flexgroup, and the mount fails when the device is smaller than the fs (`bad geometry`).
12. **Migrate**: `ee_len` unbounded in `finish_range` (runs over 32768 become unwritten-looking extents); the leaf block checksum uses the original inode's seed while the tmp inode owns the block; a fast symlink is a silent no-op; `EAGAIN` if an allocation happened during the walk; nothing is journaled as one transaction (the tmp inode is committed first, `ext4_journal_stop` at M:486).
13. **Bigalloc**: `ee_start` keeps the cluster offset of `ee_block`; one cluster serves several extents; collapse/insert and `EXT4_IOC_MOVE_EXT` refuse it.
14. **Without a journal** (3250, 3251): the order of the three writes (new leaf buffer, old leaf, inode) is the order of dirtying, not of disk I/O; the stage reached is a probe choice. With a journal the transaction makes them atomic after replay.
15. **`inline_data`** volumes keep small files inline: no extent header until they outgrow i_block (A:1310-1314; `inline.c:482-483`).
16. **AGGRESSIVE_TEST** build: eh_max 3 root (not 2), leaf 6, index 5; macro spelled `AGGRESSIVE_TEST_` in the header (disabled).
17. **Allocator placement is `unobserved`** everywhere (mballoc goal, preallocation, `stripe`): any record that depends on a physical value (6050's 65536 threshold, 015's 2^32, 017's contiguity) needs a probe after the build; use `debugfs stat`/`filefrag` outputs only as Phase 2 oracles.
