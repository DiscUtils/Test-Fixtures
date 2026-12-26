# Trace: kernel-pdata (drivers/md persistent-data, dm-thin, dm-log, dm-snap, linux v7.3)

Conventions: all integers are little-endian. `pd/` = `linux:drivers/md/persistent-data/`, `md/` = `linux:drivers/md/`. A metadata block is 4096 bytes. "Derived" means concluded from code order or arithmetic, not from a single statement. Superblock field layout: see thin-write.md and lvm2-cache.md; not repeated.

## Block writes: checksum and blocknr (all persistent-data blocks)

- Each block type has a validator. `prepare_for_write` runs on every dirty buffer just before it is written, so `blocknr` and `csum` are filled at write time, not when the structure is edited (`pd/dm-block-manager.c:364-372 dm_block_manager_write_callback`).
- csum = crc32c(seed ~0, bytes 4..4095) XOR a per-type constant (`pd/dm-block-manager.c:650 dm_bm_checksum`). csum is at offset 0, 4 bytes.

| block | XOR | blocknr offset | pointer |
|---|---|---|---|
| thin superblock | 160774 | 8 | `md/dm-thin-metadata.c:251-263 sb_prepare_for_write` |
| btree node | 121107 | 8 | `pd/dm-btree-spine.c:17-30` |
| space map index (metadata sm) | 160478 | 8 | `pd/dm-space-map-common.c:23-35` |
| space map bitmap | 240779 | 8 | `pd/dm-space-map-common.c:73-85` |
| array block | 595846735 (0x2383e64f) | 16 | `pd/dm-array.c:39` |

- New blocks are zeroed whole before use (`pd/dm-block-manager.c:571 dm_bm_write_lock_zero`; `pd/dm-transaction-manager.c:259 dm_tm_new_block`). Bytes a structure does not use are therefore zero in a new block; later shifts and splits do not clear stale entries.
- A read-only block manager refuses write locks with -EPERM (`pd/dm-block-manager.c:571`).

## Transaction: shadowing, commit order and crash state

- `dm_tm_shadow_block`: a block already shadowed in this transaction and referenced once is modified in place. Otherwise a new block is allocated, the old one's count decremented and the 4096 bytes copied; if the old count was above 1 the caller also increments the children (`pd/dm-transaction-manager.c:288 __shadow_block`, `:328 dm_tm_shadow_block`).
- A block freed in this transaction is not reused before commit: allocation requires it free in both the last committed and the current space map (`pd/dm-space-map-metadata.c:449-484 sm_metadata_new_block_`; `pd/dm-space-map-disk.c:130`).
- Commit order: `dm_tm_pre_commit` commits the metadata space map, then flushes all dirty blocks (`pd/dm-transaction-manager.c:232`). `dm_tm_commit` then writes the superblock and flushes again (`:247`). The shadow table is wiped there, so the next transaction shadows to new blocks.
- Crash: the superblock still names the previous trees, which were never overwritten. Blocks written since then are unreferenced and free in the committed space maps (derived). There is no "clean" flag for thin metadata; a clean stop differs from a crash only in that a last commit happened.

## Space map: roots (disk_sm_root)

- Both maps store a 32-byte root in the superblock: `nr_blocks` @0:8, `nr_allocated` @8:8, `bitmap_root` @16:8, `ref_count_root` @24:8 (`pd/dm-space-map-metadata.c:543-559 sm_metadata_copy_root`; `pd/dm-space-map-disk.c:180`). The rest of the 128-byte superblock field is zero at format (superblock block is zeroed).
- Metadata sm: `bitmap_root` = block number of the single index block. Data sm: `bitmap_root` = root of a btree of index entries.
- `ref_count_root` = btree for counts of 3 or more.
- Updated at every commit (`md/dm-thin-metadata.c:887-941 __commit_transaction` via `save_sm_roots`). After a crash: the last committed values.

## Space map: index entries and metadata index block

- `disk_index_entry` (16 bytes): `blocknr` @0:8 (bitmap block), `nr_free` @8:4, `none_free_before` @12:4 (`pd/dm-space-map-common.h:33-37`).
- Metadata sm index block: `csum` @0:4, `padding` @4:4, `blocknr` @8:8, 255 entries from @16 (`:41-47 disk_metadata_index`).
- Capacity: a bitmap block covers (4096-16)*4 = 16320 blocks (`pd/dm-space-map-common.c:227-228`), so the metadata sm covers at most 255*16320 = 4161600 blocks (`pd/dm-space-map-metadata.h:25`). More gives -EINVAL "space map too large" (`pd/dm-space-map-common.c:237-278 sm_ll_extend`). The data sm has no such limit.
- First use (extend): each new bitmap block is zeroed; entry = {block, nr_free 16320, none_free_before 0}. `nr_free` is 16320 even for the last, partial bitmap, not limited to nr_blocks (`sm_ll_extend`).
- Metadata commit: the index block is shadowed (when changed) and the whole in-core struct copied in (`pd/dm-space-map-common.c:1011 metadata_ll_commit`).
- Data sm: entries are values (size 16) in a btree keyed by bitmap number (u64), buffered in a 64-slot cache written back on slot collision and at commit (`disk_ll_commit`, `pd/dm-space-map-common.c:1191`).

## Space map: bitmap block (disk_bitmap_header, ENTRIES_PER_BYTE)

- Header: `csum` @0:4, `not_used` @4:4, `blocknr` @8:8; entries from @16 (`pd/dm-space-map-common.h:110-114`).
- 2 bits per block (4 per byte), 32 per le64 word. For entry n the count's high bit is bit 2n and its low bit is bit 2n+1, little-endian bit numbering (`pd/dm-space-map-common.c:153-169 sm_set_bitmap`). So entry 0 with count 1 gives first byte 0x02, count 2 gives 0x01, "3 or more" gives 0x03.
- Values: 0 free; 1, 2 the count; 3 = look up `ref_count_root`.
- After a clean stop or crash: the content of the last commit.

## Space map: reference count changes (sm_ll_insert and inc/dec)

- `sm_ll_insert` (set a count): shadow the bitmap; count <= 2 sets the 2 bits (removing the overflow key if the old count was > 2); count > 2 sets 3 and inserts le32 count under key = block number in the ref count btree; adjusts `nr_free`, `none_free_before` and `nr_allocated` (`pd/dm-space-map-common.c:422-504`).
- Increment: 0->1 (`nr_allocated`++, `nr_free`--, `none_free_before` moves past the bit if it equalled it); 1->2; 2->3 and insert le32 3; already 3 -> overflow value + 1, leaf shadowed (`:647-710 sm_ll_inc_bitmap`; `pd/dm-btree.c:1202 btree_get_overwrite_leaf`).
- Decrement: 0 -> -EINVAL "unable to decrement block"; 1->0 (`nr_free`++, `none_free_before` = min); 2->1; 3 with stored count 3 removes the key and sets 2; larger counts are decremented in the tree (`:840-897`).
- So the overflow tree holds only counts >= 3 and is a single empty leaf when none exists.
- `ref_count_root` value_size is 4 (le32 count).

## sm_ll_lookup_big_ref_count, find_free

Read only: looks up the le32 count (`pd/dm-space-map-common.c:309`). The free search starts at `none_free_before` and skips entries with `nr_free` 0 (`:337-391`). Left to the reader traces.

## Metadata space map: first use and extend (sm_metadata_copy_root, DM_SM_METADATA_BLOCK_SIZE)

- `DM_SM_METADATA_BLOCK_SIZE` = 4096 >> 9 = 8 sectors (`pd/dm-space-map-metadata.h:17`).
- Create: allocation cursor starts at superblock+1 and hands out blocks in order while bootstrapping: index block (`pd/dm-space-map-common.c:974 metadata_ll_init_index`), then the empty ref count btree (`:1028-1050 sm_ll_new_metadata`), then bitmap blocks (`sm_ll_extend`). Then every block in [superblock, cursor) is incremented, so block 0 and all bootstrap blocks have count 1; then commit (`pd/dm-space-map-metadata.c:641 sm_bootstrap_new_block`, `:784-824 dm_sm_metadata_create`).
- Derived from that order: index = block 1, ref_count_root = block 2, bitmaps from block 3. The data sm then adds its empty index-entry tree and ref count tree, and thin format adds the empty mapping and details roots (`md/dm-thin-metadata.c:600-659 __format_metadata`). Exact numbers after block 2 should be confirmed on a built image.
- Later allocation is linear from a `begin` cursor that wraps to 0. Count changes made while the sm is itself updating are queued (ring of 1024) and applied afterwards (`:84`, `:218-259`).
- Extend: new bitmap blocks are taken from the newly added area, then those blocks are incremented and committed until no further allocation happens (`:719-767`). `nr_blocks` in the sm root grows.

## Data space map: first use and growth

- Format creates it with 0 blocks (`md/dm-thin-metadata.c:613`; `pd/dm-space-map-disk.c:217 dm_sm_disk_create`, `pd/dm-space-map-common.c:1206 sm_ll_new_disk`).
- It grows at pool resume (`md/dm-thin.c:3453 maybe_resize_data_dev` -> `md/dm-thin-metadata.c:2023 dm_pool_resize_data_dev` -> `:2003 __resize_space_map`), followed by a commit (`md/dm-thin.c:3585-3586`). Shrinking is refused ("cannot reduce size of space map"). The metadata device grows the same way (`md/dm-thin.c:3501`).
- So a superblock written by format and not yet resumed has data `nr_blocks` 0.
- Data block allocation: free in both committed and current map, from a wrapping cursor (`pd/dm-space-map-disk.c:130`).

## Btree: node header and layout (node_header, INTERNAL_NODE, LEAF_NODE)

- `csum` @0:4, `flags` @4:4, `blocknr` @8:8, `nr_entries` @16:4, `max_entries` @20:4, `value_size` @24:4, `padding` @28:4 (`pd/dm-btree-internal.h:29-38`).
- Keys: le64 array from @32. Values: array from @32 + 8*`max_entries` (`:114-117 value_base`).
- `flags`: INTERNAL_NODE = 1, LEAF_NODE = 2.
- `max_entries` = 3 * (((4096-32)/(8+value_size))/3) (`pd/dm-btree.c:117-127 calc_max_entries`): value_size 8 -> 252; 4 -> 336; 16 -> 168; 24 -> 126. Internal nodes have value_size 8 (child block number).
- Empty tree: one zeroed node, flags LEAF, nr 0 (`pd/dm-btree.c:129-155 dm_btree_empty`).
- Internal key[i] is the lowest key of child i; inserting a smaller key rewrites keys[0] (`pd/dm-btree.c:1139-1143`).
- Which leaf values increment: internal nodes increment children, leaves call the tree's `inc` (`:74-84 inc_children`).

## node_check

Read-side check of blocknr, csum and entry bounds (`pd/dm-btree-spine.c:32 node_check`). No write. Reader trace.

## Btree: insert, split and redistribution (split_one_into_two)

- Insert shadows each node on the path and patches the parent's value (`pd/dm-btree.c:1092-1154 btree_insert_raw`). Entries are shifted and `nr_entries` + 1 (`:86-109 insert_at`).
- Full root: `btree_split_beneath` allocates two children, left nr/2, right the rest; the root keeps its block and becomes INTERNAL with nr 2, max_entries 252, value_size 8 (`:838-908`). Old bytes beyond are not cleared.
- Full non-root: `rebalance_or_split` (`:1001-1058`): shift into an unshared left, else right, sibling with at least 8 free slots; otherwise `split_one_into_two` if a sibling is shared, the parent has <= 2 entries, or this is the first or last child; otherwise `split_two_into_three`.
- `split_one_into_two`: new right node with the same flags, max and value_size; left gets total/2, right the rest; (right first key, block) inserted into the parent at index+1 (`:654-700`, `:553-576 redistribute2`).
- `split_two_into_three`: left total/3, middle (total-left)/2, right the rest (`:737-813`).
- Derived: ascending keys first split at the rightmost child; later redistribution can move entries into the left sibling, so final fill depends on history. Exact fill of a sequentially written tree: unobserved.
- Full leaf with an existing key (overwrite) does not split (`:1078 has_space_for_insert`).

## Btree: multi-level insert and overwrite (thin mapping tree)

- Two levels: top tree key = device id, value (8) = root of that device's tree; bottom tree key = thin block, value (8) = block_time (`pd/dm-btree.c:1234-1319 insert`). A missing device subtree is created empty (`:1256-1270`).
- Overwriting a value calls the value type's `dec` on the old one unless `equal` says same; thin's equality compares the data block only, so a time-only change does not decrement (`:1292-1307`; `md/dm-thin-metadata.c:369 data_block_equal`).

## Btree: remove and merge

- `dm_btree_remove` (`pd/dm-btree-remove.c:602`) deletes with memmove, `nr_entries` - 1 (`:129 delete_at`).
- Threshold t = max_entries/3 (`:150`). Two siblings with total < 2*(t+1) merge into the left; the right is removed from the parent and decremented; otherwise entries are evened out (`:236-277 __rebalance2`). Three siblings: below 4t+1 the middle is removed (`:418-443 __rebalance3`).
- A node with a single child takes the child's 4096 bytes and the child is decremented, so the tree loses a level (`:482-531 rebalance_children`).
- Range removal: `:757 remove_leaves`.

## MAX_SPINE_DEPTH

64; only bounds the delete stack used by `dm_btree_del` (`pd/dm-btree.c:164`, `:216 push_frame`). Insert and lookup have no depth limit. Nothing on disk.

## btree node depth and growth (tree shape for fixtures)

- A tree goes from one leaf to two levels at entry max_entries+1 (root split, above).
- A third level needs more than 252 children under the root; the number of keys needed depends on leaf fill: unobserved.

## Array block (dm-array, array_block_check, lookup_ablock)

- `array_block` header (24 bytes): `csum` @0:4, `max_entries` @4:4, `nr_entries` @8:4, `value_size` @12:4, `blocknr` @16:8; elements from @24 (`pd/dm-array.c:24-30`).
- `max_entries` = (4096-24)/value_size: 8-byte elements 509, 4-byte 1018 (`:44`).
- Index: one-level btree, key = element index / max_entries, value = le64 array block number (leaf max 252).
- `array_block_check` verifies blocknr (-ENOTBLK), csum, value_size != 0, max_entries, nr_entries <= max (`:61-107`): read side. `lookup_ablock` (`:280`): read only. Both left to reader traces.

## Array: create, grow (grow_extend_tail_block), set, shrink

- `dm_array_new`: empty btree, then each block filled to min(max, remaining) elements (`pd/dm-array.c:768-806`).
- `fill_ablock` writes the default value from nr_entries up (`:196`); `alloc_ablock` `:173`.
- Grow (`:594-604`): if more blocks are needed, first extend the old tail block to max (`:541-556 grow_extend_tail_block`, via `shadow_ablock` `:362-381`), then insert full blocks, then the partial tail; else extend the tail only. So the last block is partial when size % max != 0.
- A shadowed array block that moves is re-inserted into the index tree (`:337-355 __reinsert_ablock`).
- `array_set_value` shadows the block and writes one element (`:843-882`).
- Shrink (`:501`): `trim_ablock` only lowers `nr_entries` (old bytes remain, `:219`); blocks are dropped only when the new full-block count is below the old one (`:511-533`). Derived quirk: with equal full-block counts and no new partial tail, the old partial tail block stays in the tree.
- Delete = `dm_btree_del` on the index.
- Cache example (derived): the 8-byte mapping array has a partial last block when cache_blocks % 509 != 0; its index tree has 2 levels above 252*509 = 128268 cache blocks.

## Bitset (dm_bitset_new, dm_bitset_resize)

- An array of le64 words (element size 8) (`pd/dm-bitset.c:20-25`). Bit n is word n/64, bit n%64 (`:49-71 pack_bits`).
- `dm_bitset_new`: ceil(size/64) words; bits past size are 0 (`:73-83`). So 63 or 64 bits take 1 entry, 65 take 2.
- `dm_bitset_resize`: old and new word counts are ceil(n/64); new words are all ones or all zero per the default (`:86-97`). Derived: unused bits of the old last word are not set to the default on growth.
- Set/clear change an in-core word, written when another word is accessed or at `flush` (`:106-127`, `:154-160`, `:166-198`).
- Users: cache dirty bitset (metadata version 2) and discard bitset; which version lvm2 selects: lvm2-cache.md.

## dm-thin: open or format (__create_persistent_data_objects)

- Block manager with 4096-byte blocks (`THIN_METADATA_BLOCK_SIZE` = 8 sectors, `md/dm-thin-metadata.h:15`), 6 concurrent locks (`md/dm-thin-metadata.c:93`, `:787-807`).
- All-zero block 0 -> format; if formatting is not allowed (read_only) -> -EPERM; otherwise open (`:455 __superblock_all_zeroes`, `:773-785 __open_or_format_metadata`).
- Format: create both space maps, the two empty trees, then commit the data sm, pre-commit, save the sm roots, write a zeroed superblock with fields, commit (`:554-659`). `time` 0, `trans_id` 0.

## dm-thin: bdev_size and metadata_nr_blocks

- At format the metadata device size is clamped to `THIN_METADATA_MAX_SECTORS` = 4161600*8 = 33292800 (`md/dm-thin-metadata.c:559-562`; `pd/dm-space-map-metadata.h:25-26`), and `metadata_nr_blocks` = size/8 (`md/dm-thin-metadata.c:594`).
- `__commit_transaction` does not rewrite it (`:931-938`), so after metadata growth the superblock keeps the format-time value while the sm root `nr_blocks` grows (derived).

## dm-thin: feature flags (THIN_FEATURE_COMPAT_SUPP)

All three supported masks are 0 (`md/dm-thin-metadata.h:55-57`). Format leaves the three flag words zero and no kernel writer sets them; incompat/compat_ro are checked at open, compat is not (`md/dm-thin-metadata.c:661-687 __check_incompat_features`). Read side.

## dm-thin: needs_check (THIN_METADATA_NEEDS_CHECK_FLAG)

- Bit 0 of superblock `flags` (`md/dm-thin-metadata.h:32`).
- `dm_pool_metadata_set_needs_check` sets it in core and in block 0 under a superblock write lock and unlocks (`md/dm-thin-metadata.c:2091-2116`). Its caller is `abort_transaction` (`md/dm-thin.c:2638-2652`). No flush is called, so when it reaches the disk is unobserved. csum is recomputed at write.
- Later commits rewrite `flags` from the in-core value (`:936`), reloaded at each transaction start (`:845`). The kernel never clears it (no clear path seen in the functions read; userspace repair is in the lvm2 traces).

## dm-thin: commit (superblock, details, time, transaction)

- Start of transaction reads `time`, mapping and details roots, `held_root`, `trans_id`, `flags`, `data_block_size` (`md/dm-thin-metadata.c:824-850 __begin_transaction`).
- `__commit_transaction` (`:887-941`): writes nothing when no operation has put the pool `in_service` (`:899`; `pmd_write_lock` sets it, `:426-431`). Otherwise: pre-commit callback (registered by dm-thin, `md/dm-thin.c:3417-3418`, `:3212`; body not read), changed device details, data sm commit, `dm_tm_pre_commit`, save sm roots, lock the existing superblock (not zeroed), write `time`, `data_mapping_root`, `device_details_root`, `held_root`, `trans_id`, `flags`, both sm roots, `dm_tm_commit`.
- Callers: periodic (1 s, `md/dm-thin.c:33`) or on deferred flush/FUA (`:2358-2395 process_deferred_bios`), skipped when the pool is out of metadata space or worse (`:1483-1499`); when no data block is free (`:1535`); after resize (`:3586`); after a successful pool message (`:3875-3876`); before reserving a held root (`:3809`); status without NOFLUSH (`:3936-3938`).
- Clean stop: pool postsuspend commits (`:3667-3676`); close commits unless failed or read-only (`md/dm-thin-metadata.c:998-1033`).
- Abort discards in-core state and reopens the last superblock (`:1872-1899`).
- `trans_id` changes only by the set_transaction_id message and reaches disk in the commit after it (`:1296-1319`).

## dm-thin: device details (details_le)

- `disk_device_details`, 24 bytes: `mapped_blocks` @0:8, `transaction_id` @8:8, `creation_time` @16:4, `snapshotted_time` @20:4 (`md/dm-thin-metadata.c:141-146`). Key = device id in the details tree.
- First use: mapped 0, transaction_id = current trans_id, both times = current `time` (`:1040-1101 __open_device`, `:1077-1082`).
- Written only for changed devices, at commit (`:852-885 __write_changed_details`).
- `mapped_blocks` + 1 on each new mapping (`:1640-1661 __insert`), reduced by range removal. After a crash: last committed values.

## dm-thin: create, snapshot, delete

- Create: empty bottom tree inserted in the top tree (`md/dm-thin-metadata.c:1108-1149 __create_thin`).
- Snapshot: origin subtree root's count incremented and inserted under the new id; `time`++; new details; origin `snapshotted_time` = new time; snapshot gets origin's `mapped_blocks` and `snapshotted_time` = new time (`:1163-1237`). Its `creation_time` is the new time.
- Delete: remove the details key and the top-tree key (subtree decrement) (`:1253-1281 __delete_device`).

## dm-thin: mapping value (pack_block_time, unpack_block_time)

- Leaf value = (data_block << 24) | time, le64 (`md/dm-thin-metadata.c:309-311 pack_block_time`); unpack: block = v >> 24, time = v & 0xffffff (`:314-317`).
- Written with the current `time` (`:1640-1661`). `time` is not masked when packing; a value >= 2^24 would overlap the block bits (derived).

## __snapshotted_since, unpack_lookup_result, dm_thin_find_mapped_range

Read only: shared = `snapshotted_time` > mapping time (`md/dm-thin-metadata.c:1503-1519`, `:1622-1638`). No write; the result decides whether a write breaks sharing. Reader trace.

## dm-thin: range removal (discard)

`__remove_range`: increment the mapping root, take it out of the top tree, remove leaves in the range, reduce `mapped_blocks`, reinsert the new root (`md/dm-thin-metadata.c:1676-1733`).

## dm-thin: held root (__reserve_metadata_snap)

- -EBUSY if one is held. Commit; increment block 0's count so that shadowing it allocates a copy; shadow block 0 and decrement 0; in the copy zero both 128-byte sm roots; increment `data_mapping_root` and `device_details_root`; `held_root` = copy's block number (`md/dm-thin-metadata.c:1336-1393`, inc at `:1362`).
- The copy's `blocknr` and csum are set by the superblock validator at write (so blocknr = its own location). Its `held_root` is 0.
- The superblock's `held_root` reaches disk in the commit that follows the message.

## dm-thin: __release_metadata_snap

-EINVAL if none. Read the copy with the superblock validator, set in-core `held_root` = 0, delete the copy's mapping and details trees (decrements), decrement the copy block (`md/dm-thin-metadata.c:1407-1435`). On disk at the next commit.

## dm-thin: MAX_DEV_ID

(1<<24)-1 (`md/dm-thin.c:51`); create_thin, create_snap and delete messages with a larger id are refused (`:3689-3699 read_dev_id`). Tree keys are u64. Kernel chooses no ids; the sender does.

## dm-log: header (header_to_disk, header_from_disk)

- `magic` @0:4 = `MIRROR_MAGIC` 0x4D695272 (`md/dm-log.c:195`), `version` @4:4 = 2 (`:200`), `nr_regions` @8:8 (`:285-290 header_to_disk`). `header_from_disk` (`:292-297`) is the read side.
- Bitset starts at byte 1024 (`LOG_OFFSET` 2 sectors, `:201`, `:487-488`).
- When written: at resume and flush; see lvm2-mirror.md "dm-log". Resume writes header plus the whole bitset then flushes (`:645-650`). `log_flush` writes only if bits changed, and issues the extra flush only if bits were dirtied (`:699-734`).
- Crash: the bitset is as of the last flush.

## log_test_bit, log_set_bit, log_clear_bit

`log_test_bit` is read only (`md/dm-log.c:261-264`). Set and clear change the in-core bitset and set the `touched_*` flags (`:266-278`); bit numbering is little-endian, one bit per region. With NOSYNC the bits are preset (`:620-622`).

## dm-snap: persistent store (struct pstore)

In-core only (`md/dm-snap-persistent.c:105-155`); the comment there (`:137-153`) says exceptions may be stored out of order. `next_free` is not stored on disk. Header, exception areas and commit order: lvm2-snap.md. `persistent_usage` computes status sectors only (`:573-591`).

## dm-snap: snapshot_status

Read only: prints "Invalid", "Merge failed", "Overflow" or allocated/total and metadata sectors (`md/dm-snap.c:2318-2354`). Writes nothing. The on-disk `valid` = 0 is written by `persistent_drop_snapshot` -> `write_header` (`md/dm-snap-persistent.c:826-848`, `:383-396`); see lvm2-snap.md.

## Corrections to other traces

1. thin-write "base": `THIN_METADATA_BLOCK_SIZE` is 8 sectors (`md/dm-thin-metadata.h:15`, `pd/dm-space-map-metadata.h:17`), not unobserved. Block numbers of the first metadata sm blocks of a fresh pool are derivable (above).
2. lvm2-mirror "dm-log": `MIRROR_MAGIC` = 0x4D695272 (`md/dm-log.c:195`), not unobserved.
3. reader-thin "check: flags field and needs_check": the set function only dirties block 0; it does not flush (`md/dm-thin-metadata.c:2091-2116`), so "writes at once" is not shown by the code.
4. thin-write: callers of kernel commit and `release_metadata_snap` were unobserved; both are traced above.
