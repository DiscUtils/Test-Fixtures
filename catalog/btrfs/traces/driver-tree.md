# Driver as writer of volumes and trees (linux v7.3)

Source paths are `L:` = linux v7.3 `fs/btrfs/`, `P:` = btrfs-progs v7.3. Reading side: `reader-kernel-volume.md`, `reader-kernel-tree.md`. File extents, inline, fallocate: `driver-file.md`; device operations: `driver-dev.md` "Common: what a commit writes".

## operation: commit and fsync, super block copies [BTRFS-SB]

- Offsets: 65536 (primary), 67108864, 274877906944 (`L:disk-io.h:38 btrfs_sb_offset`).
- Copy i is written only if `offset + 4096 < device total_bytes` (strict; the loop stops at the first that does not fit, `L:disk-io.c:3873 write_dev_supers`). So copy 1 needs total_bytes > 67112960, copy 2 needs > 274877911040 (about 256 GiB + 4 KiB; a sparse image will do).
- Transaction commit writes all copies that fit; each has its own `bytenr` field and checksum, otherwise the same bytes. Only the primary is FUA.
- fsync (log sync) writes the **primary only** (`L:disk-io.c:4137 write_all_supers`, max_mirrors 1): after fsync without commit the primary has `log_root` != 0 and copies 1 and 2 do not (same generation).
- Every written super has flag WRITTEN (1) added. `dev_item` is per device, so copies on different devices differ in devid, uuid, sizes.
- A filesystem shrunk below 64 MiB, or grown past it, keeps a stale copy or gains one at the next commit; a stale copy past total_bytes is not cleared.

## operation: backup roots [BTRFS-SB]

- 4 slots `super_roots`; one is filled at each transaction commit, not at fsync (`L:disk-io.c:1624 backup_super_roots`), slot order round robin.
- After a mount, writing starts at (slot whose tree_root_gen equals the super generation) + 1; slot 0 if none matches (`L:disk-io.c:2757`). So the newest slot can be any of 0..3; after 5+ commits all four are used, with generations N..N-3.
- Each slot: root, chunk, extent, fs (subvolume 5 only), dev, csum roots with generation and level, plus total_bytes, bytes_used, num_devices; the slot is zeroed first. No free space tree, block group tree or other subvolume.
- Older slots point to blocks that may since have been overwritten: only the newest is guaranteed intact.

## operation: generations [BTRFS-TREE BTRFS-SB]

- One transid per commit; super `generation` = generation of the root tree root (`L:transaction.c:1990`). Commits happen on sync, unmount, ioctls (snapshot, quota) and every 30 s by default; a clean period makes none.
- A tree block's generation is the transid of its last COW; unchanged subtrees keep older ones; a parent's key pointer records the child's.
- `chunk_root_generation` changes only when the chunk tree was COWed (chunk allocation or removal, device changes), so it is normally lower than `generation`.
- `cache_generation`: = generation while space cache v1 is on, 0 once v1 is removed, otherwise left as it was (`L:transaction.c:1994`). `uuid_tree_generation` is updated only when the UUID tree is marked for it.
- fsync does not advance the super generation; log tree blocks carry committed generation + 1.

## operation: leaf and node splits, depth [BTRFS-TREE]

Formulas: leaf space = nodesize - 101; item = 25-byte header + data; node holds (nodesize - 101) / 33 pointers.

| nodesize | leaf bytes | node max | node split at insert when |
|---|---|---|---|
| 4096 | 3995 | 121 | nritems >= 118 |
| 16384 | 16283 | 493 | nritems >= 490 |
| 65536 | 65435 | 1982 | nritems >= 1979 |

- Leaf full: first push items to the right, then left sibling; else split at the middle, or at the insert slot; an append past the last item starts an empty new leaf (old stays full); one large item can force a double split into three leaves (`L:ctree.c:3669 split_leaf`). A root leaf that splits gets a level 1 root.
- Node: split at the middle once nritems >= max - 3 during an insert descent (`L:ctree.c:1625`, `ctree.c:2994 split_node`), after trying to push into siblings (non-root). Level k+1 appears when the level k root does this. Nodes are typically between half full and max-3.
- Shrinking: a node below max/2 met during a delete is balanced, below max/4 merged; a root with one pointer is replaced by its child (`L:ctree.c:916 balance_level`). A leaf used below 1/3 is pushed into siblings and dropped if emptied (`L:ctree.c:4541`). Hence a tree that once was deep can be left with sparse leaves and lower level.

Files in one directory (level = level of the tree's root). Bytes per empty file with an 8-byte name: INODE_ITEM 185 + INODE_REF 43 + DIR_ITEM 63 + DIR_INDEX 63 = **354** (general: 330 + 3 x name length). With 2048 bytes of inline data (max_inline default 2048, `L:fs.h:352`): +2094 = **2448**. Ranges run from full leaves to half-full ones (dir items are hash ordered); exact thresholds are estimates, check the level in the dump.

| fs tree root level | 4 KiB nodes, empty files | 4 KiB, 2 KiB inline files (about 1 leaf each) | 16 KiB, empty | 16 KiB, 2 KiB inline (6 per leaf) |
|---|---|---|---|---|
| 0 | at most 11 (leaf also holds the directory inode) | 1 | at most 45 | at most 6 |
| 1 | 12 to about 1,300 | 2 to about 118 | 46 to about 22,000 | 7 to about 2,900 |
| 2 | about 1,500 up to 80,000-150,000 | about 150 up to 7,000-14,000 | about 25,000 up to millions | about 4,000 up to 0.7-1.4 million |
| 3 | above about 150,000 | above about 15,000 | impractical | above about 1.5 million |

Cheapest depth 3: nodesize 4096, about 20,000 inline files of 2 KiB (mkfs `-n 4096`). One file's items span several leaves once it has many xattrs, refs or extent items (53-byte data + 25 per extent: about 51 per 4 KiB leaf).

## operation: checksum items, size limit, split and merge [BTRFS-CSUM]

- One item: key (EXTENT_CSUM -10, type 128, logical of first sector), one digest per sector. Max entries = min((nodesize - 101 - 50) / csum_size - 1, 4096 [PAGE_SIZE]) (`L:file-item.c:22 MAX_CSUM_ITEMS`).

| entries (data covered at 4 KiB sectors) | csum 4 (crc32c) | 8 (xxhash64) | 32 (sha256, blake2b) |
|---|---|---|---|
| nodesize 4096 | 985 (3.85 MiB) | 492 (1.92 MiB) | 122 (488 KiB) |
| nodesize 16384 | 4057 (15.8 MiB) | 2028 (7.9 MiB) | 506 (1.98 MiB) |

- Extend (the only merge): new sums that start exactly where the preceding item ends are appended to it, up to the max and leaf free space (may split the leaf first) (`L:file-item.c:1126 btrfs_insert_data_csums`). So adjacent extents share one item (item starting before an extent); a gap starts a new item; two existing items are never joined.
- Split: a contiguous run longer than the max continues in further items (write one 8 MiB file at 4 KiB nodes, 32 MiB at 16 KiB nodes).
- Freeing an extent (`L:file-item.c:952 btrfs_del_csums`): whole item removed; front cut (key offset moves up); tail cut; a middle range splits the item in two (`btrfs_split_item`). Overwrite in the middle of a large file therefore leaves split items once the old extent is fully unreferenced.
- A partly referenced extent keeps all its checksums (freed only with the extent).

## option: nodatasum, nodatacow [BTRFS-CSUM BTRFS-FILE]

- Inode flags NODATASUM (1), NODATACOW (2), set at creation: from mount `-o nodatasum` / `nodatacow` (nodatacow implies nodatasum) (`L:inode.c:6729`), or inherited from a NODATACOW directory (`L:inode.c:6622`). Existing files are not changed by a mount option.
- `chattr +C` works only on an empty regular file and sets both; `chattr -C` leaves NODATASUM unless the mount has datasum behaviour (`L:ioctl.c:353-375`).
- Effects: no checksum items; never compressed (`L:btrfs_inode.h:474`). nodatacow overwrites stay in place (same extent, unchanged address) unless the extent is shared (snapshot, reflink), then one COW (`L:inode.c:2298 should_nocow`).
- One volume with both kinds: create some files, remount `-o nodatasum` (or `chattr +C`), create more.

## operation: prealloc and checksums [BTRFS-CSUM BTRFS-FILE]

- Extent states and splitting on write: `driver-file.md` "operation: fallocate ...". Here: fallocate writes no checksum; a write into the preallocation goes in place (`L:inode.c:1900 nocow_one_range`) and adds checksums for the written sectors only (none if NODATASUM). One disk extent then has PREALLOC and REG file extents and partial checksum coverage.

## operation: free space tree (v2) [BTRFS-SPACE]

- Default from mkfs. Per block group a FREE_SPACE_INFO and then extents or bitmaps (256-byte bitmap = 2048 sectors = 8 MiB at 4 KiB).
- Becomes bitmaps when extent_count > high threshold = ceil(bg_length / 8 MiB) x 281 / 25; back to extents below high - 100 (`L:free-space-tree.c:37`). 1 GiB group: 1438 / 1338; 256 MiB: 359 / 259; 8 MiB: 11 / 0.
- Bitmap recipe (1 GiB data group, DIR of 4 KiB non-inline files): write more than 3,000, sync, delete every other one, sync.
- Rw mount options: `clear_cache` rebuilds the tree; `space_cache=v1` or `nospace_cache` on a tree volume deletes it (`L:disk-io.c:3062-3103`; refused with block group tree, which needs the tree); `space_cache=v2` on a volume without builds it (`disk-io.c:3150`).

## operation: free space cache v1 [BTRFS-SPACE]

- Needs a volume without the tree (`mkfs -O ^block-group-tree,^free-space-tree`, mount `-o space_cache=v1`); forced to v2 when sector size differs from the page size (`L:super.c:730`).
- Written at commit for dirtied block groups of at least 100 MiB only; smaller ones (mkfs system group) get none (`L:block-group.c:3376 cache_save_setup`). So the volume needs data/metadata groups >= 100 MiB (device of several GiB, or check in the dump).
- Items: root tree header (FREE_SPACE -11, type 0, bg start) naming an inode with flags NODATASUM, NODATACOW, NOCOMPRESS, PREALLOC, mode 0600 (`L:free-space-cache.c:176`); its data is a preallocation of max(bg_len / 256 MiB, 1) x 16 sectors (64 KiB per 256 MiB) in a data chunk.
- Content is filled only if the group's free space was already loaded; needs a change and another commit. A group with delalloc is skipped and its inode generation left 0 (stale cache, ignored by the reader).
- Entries are extents; bitmaps (32 KiB free-space range each sector = 128 MiB) only when there are many small free ranges (threshold from at most 32 KiB of in-memory entries per GiB; ranges >= 1 MiB always extents) (`L:free-space-cache.c:689, 2257`). Delete many interleaved small files to get them.
- Super `cache_generation` = generation; disagreement makes the next mount clear it (`L:block-group.c:2693`). Turning v1 off removes the inodes and items and sets 0.

## operation: inode_cache of old kernels [BTRFS-SPACE]

- v7.3 writes nothing of it; the last tag with the writer is **unobserved** (no older btrfs source is pinned; removal in v5.11 is recollection, hypothesis). Built only by an older kernel with `-o inode_cache`.
- What the tools know of it: items of objectid FREE_INO (-12) in each subvolume tree (inode, free space header, file extent items, bitmaps), removed by `btrfs rescue clear-ino-cache` (`P:common/clear-cache.c:870 truncate_free_ino_items`, `:1011`).

## operation: quota enable, full and simple [BTRFS-SPACE]

`btrfs quota enable` / `enable --simple` (`L:qgroup.c:997 btrfs_quota_enable`):

- Creates quota tree (objectid 8): STATUS item (0, type 240, 0) with version 1, generation, flags, rescan position; INFO and LIMIT items for qgroup 0/5 and one per subvolume found by ROOT_REF items. Higher levels only from `btrfs qgroup create` / `assign` (relation items both directions).
- Full: flags ON | INCONSISTENT (1|4), then a rescan is started (RESCAN 2 while running); finished rescan clears them to ON. Unmounting during rescan leaves RESCAN and a progress position in the status item.
- Simple: flags ON | SIMPLE_MODE (1|8), `enable_gen` = enable transid + 1, sets incompat SIMPLE_QUOTA (bit 16), which disable does not clear; no rescan. Extents written from then on carry an owner ref in the extent item; older ones are not counted.
- INCONSISTENT also appears later (e.g. large subtree drop, `qgroup.c:391`, `:1557`).
- Limit reached: set `btrfs qgroup limit`, write until EDQUOT; items only.
- Disable: tree deleted with its ROOT_ITEM.

## operation: balance paused at unmount [BTRFS-SPACE]

- Start writes (BALANCE -4, TEMPORARY_ITEM 248, 0) in the root tree: flags (DATA 1, SYSTEM 2, METADATA 4) and three argument blocks; kept until the balance finishes or is cancelled (`L:volumes.c:3923 insert_balance_item`).
- `btrfs balance pause`, or unmount (or remount ro) while running, pauses between extents and leaves the item (`L:disk-io.c:4373`, `super.c:1387 btrfs_pause_balance`). A later rw mount resumes it unless `-o skip_balance`; `ro` changes nothing.
- The paused block group still runs `prepare_to_merge` and `merge_reloc_roots` (`L:relocation.c:3767`), so a clean unmount should leave no relocation trees; those come from a crash mid-balance (hypothesis).
- Recipe: several GiB of data, start balance in background, pause, unmount; view with `ro` or `skip_balance`.

## operation: device statistics item [BTRFS-SPACE BTRFS-DEV]

- Key (DEV_STATS 0, PERSISTENT_ITEM 249, devid) in the device tree; five u64: write, read, flush, corruption, generation errors.
- mkfs writes a zero item for device 1 (`P:mkfs/common.c:714`); device add marks the new device so that the next commit creates it (`L:volumes.c:3010`). Otherwise rewritten only when a counter changed (`L:volumes.c:8447 btrfs_run_dev_stats`); a shorter item is deleted and recreated full size (`:8383`).
- Non-zero counters: corrupt a data or metadata copy offline, then read it or `btrfs scrub` (corruption_errs, generation_errs: `L:scrub.c:1102`), then sync. Write/read/flush errors need a failing device (dm-flakey or similar). `btrfs device stats -z` zeroes and rewrites.
