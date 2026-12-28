# Reader trace: Linux v7.3 `fs/btrfs`, tree blocks and checksums

All pointers are `linux:fs/btrfs/…` at v7.3 unless marked. Not repeated here: super block choice, checksum, validation, flags and `rescue=`
(`reader-kernel-volume.md`: "check: super checksum", "check: btrfs_validate_super", "check: super flags", "option: rescue=", "check: order of
trees"); which copy is read, RAID rebuild (`reader-kernel-chunk.md`: "check: which copy is read first", "check: bad copy, metadata",
"check: bad copy, data", "check: RAID5 and RAID6 rebuild"); per-item checks of dir, reference and chunk items (`reader-kernel-dir.md`,
`reader-kernel-chunk.md`).

## operation: read_tree_block, retries and what a failure returns [BTRFS-TREE BTRFS-CSUM]

- `disk-io.c:610 read_tree_block` -> `disk-io.c:214 btrfs_read_extent_buffer` -> `extent_io.c:4395 read_extent_buffer_pages` -> `extent_io.c:4296 end_bbio_meta_read`, which runs `btrfs_validate_extent_buffer` on every block read from disk.
- Any failed check marks the block not uptodate; the caller gets `-EIO` (`extent_io.c:4395`). With one copy that is final. With more, every other mirror is read and checked the same way (`disk-io.c:226-247`).
- A good mirror is used; the bad copy is rewritten only on a read-write mount (`disk-io.c:183`, `-EROFS` on `ro`, result ignored at 249-250).
- At mount a needed root that fails fails the mount (volume trace, "check: order of trees"). Later, the failing search returns the error to the operation (lookup, readdir, read).
- A block already cached is not revalidated: only generation and level/first key are rechecked (`disk-io.c:112 btrfs_buffer_uptodate`); owner is not.

## check: btrfs_validate_extent_buffer, in order [BTRFS-TREE BTRFS-CSUM]

`disk-io.c:358-459`. The expected values ("check") come from whatever led to the block.

| # | test | refused when | line |
|---|---|---|---|
| 1 | bytenr | header `bytenr` != logical address read | 373 |
| 2 | fsid | header `fsid` != `metadata_uuid` and != any seed device set's `fsid` (`disk-io.c:332`) | 379 |
| 3 | level range | `level` >= 8 | 385 |
| 4 | checksum | first `csum_size` bytes != checksum of bytes 32..nodesize; bytes `csum_size`..31 are never compared (`disk-io.c:67`, 396). `rescue=ignoremetacsums` warns and goes on (368, 404); all other checks stay | 396 |
| 5 | level | `level` != expected | 408 |
| 6 | generation | expected generation != 0 and header `generation` != it. No comparison with the super block generation here | 414 |
| 7 | first key | only when reached through a key pointer: key of slot 0 != the pointer's key | 422 |
| 8 | owner | see "check: owner" | 441 |
| 9 | tree-checker | leaf or node check | 447-452 |

- Header `chunk_tree_uuid` is not checked. Header flags: only `WRITTEN` (required) and `RELOC` (empty-leaf rule) are tested; other bits and the top-byte backref revision are ignored by these checks (`tree-checker.c:2449, 2462, 2603`).

Where the expected values come from:

| reached from | level, generation | first key | owner passed | pointer |
|---|---|---|---|---|
| super `root`, `chunk_root` | super root level/generation fields | none | tree id (1, 3) | `disk-io.c:2647 load_super_root` |
| ROOT_ITEM | item `level`, `generation` | none | objectid of the item | `disk-io.c:989 read_tree_root_path` |
| super `log_root` | super log level, super generation + 1 | none | -6 (not checked) | `disk-io.c:2047-2051` |
| key pointer, search | parent level - 1, pointer generation | pointer key | id of the tree searched | `ctree.c:1462 read_block_for_search` |
| key pointer, `btrfs_read_node_slot` | same | pointer key | owner of the parent block | `ctree.c:821` |

## check: owner [BTRFS-TREE BTRFS-SUBVOL]

- Key pointer and super root (`tree-checker.c:2662 btrfs_check_eb_owner`): owner 0 passed, or the log or reloc tree: skipped. A tree that is no file tree (includes data reloc, -9): header `owner` must equal the tree id. A file tree (5, or 256..-256): header `owner` must only be some file tree id, so blocks shared with a snapshot's source pass.
- Root block named by a ROOT_ITEM: stricter, `owner` must equal the objectid for every tree except log and reloc (`disk-io.c:1030-1045`), snapshots included.

## check: tree-checker, node [BTRFS-TREE]

`tree-checker.c:2594 __btrfs_check_node`; any failure is as in "operation: read_tree_block".

- `WRITTEN` set; level 1..7; 1 <= `nritems` <= (nodesize - 101) / 33.
- For slots 0..nritems-2: `blockptr` != 0, aligned to sectorsize, key(slot) < key(slot+1). The last pointer's `blockptr` is not checked here.

## check: tree-checker, leaf [BTRFS-TREE]

`tree-checker.c:2433 __btrfs_check_leaf`.

- Level 0; `WRITTEN` set.
- `nritems` 0 without `RELOC`: refused for owner 1 (root), 2 (extent, unless extent tree v2), 3 (chunk), 4 (device), 5 (top file tree), -9 (data reloc) and 0. Accepted for every other owner, including subvolumes >= 256, the checksum tree and unknown ids (2462-2495). An empty leaf reached through a key pointer also fails the first-key comparison (`disk-io.c:429`: slot 0 bytes of an empty leaf; result not guaranteed by any nritems test).
- Per slot: key strictly greater than the previous one; `offset + size` of slot 0 == nodesize - 101, of slot n == `offset` of slot n-1 (no gap, no overlap); item data does not overlap the item header array (2519-2568). Item offsets are relative to the end of the 101-byte header. A size of 0 is allowed by these generic checks.
- Then the per-type check (`tree-checker.c:2348 check_leaf_item`). Bytes past the last item header and below the lowest item data are not examined (stale content is harmless).

## check: unknown key type in a leaf [BTRFS-TREE]

- `check_leaf_item` has no default case: an unknown type gets no content check and the leaf is clean (`tree-checker.c:2356-2430`). Order and offset checks still apply.
- Lookups compare the whole key or test the type, so the item is passed over (e.g. `root-tree.c:67 btrfs_find_root` requires `ROOT_ITEM`). Behaviour of each individual iterator: not all traced.

## operation: key search and leaf to leaf [BTRFS-TREE]

- Keys compare objectid, type, offset, each unsigned (`ctree.h:518 btrfs_comp_keys`); -5 and -9 sort last.
- Binary search over `nritems` entries (`ctree.c:735 btrfs_bin_search`). In a node, a key not found takes the previous slot, or slot 0 when it is below all (`ctree.c:2160-2169`). In a leaf the result is the insertion slot, which can be `nritems`.
- The next leaf is found by walking up to the parents, then down the next pointer (`ctree.c:4792 btrfs_next_old_leaf`); leaves have no sibling links. The previous item is found by stepping the slot back, across leaves (`ctree.c:5002 btrfs_previous_item`, `ctree.c:2456 btrfs_search_slot_for_read`).

## operation: finding tree roots [BTRFS-TREE]

- Root tree and chunk tree come from the super block; the chunk tree has no ROOT_ITEM lookup (`disk-io.c:2647`).
- Other trees: search `(id, ROOT_ITEM, -1)` and step back one slot; the item found must have that objectid and type, so the highest offset wins (`root-tree.c:67 btrfs_find_root`).
- On demand only file trees and the data reloc tree are read from disk; any other id not loaded at mount is `-ENOENT` (`disk-io.c:1301 btrfs_get_root_ref`). ROOT_ITEMs of unknown ids are therefore never opened by it. A root item with `refs` 0 is `-ENOENT` when the caller checks refs (`disk-io.c:1330`).

## check: checksum type [BTRFS-CSUM]

- `csum_type` 0 crc32c (4 bytes, LE of `~crc32c(~0)`), 1 xxhash64 (8, LE, seed 0), 2 sha256 (32), 3 BLAKE2b with 32-byte digest, unkeyed (32) (`fs.c:13-16, 44-60`). Used for super block, tree blocks and data.
- Any other value: mount refused (`disk-io.c:3421`), before the super checksum is verified.
- Super block: checksum of bytes 32..4095, `csum_size` bytes compared (`disk-io.c:156 btrfs_check_super_csum`).
- Flags `CHANGING_DATA_CSUM` (bit 39) and `CHANGING_META_CSUM` (bit 40) are not in `BTRFS_SUPER_FLAG_SUPP` (`disk-io.c:54-59`): mount refused "unrecognized or unsupported super flag", unless `rescue=ignoresuperflags` (`disk-io.c:2411`).

## check: checksum tree items (tree-checker) [BTRFS-CSUM]

`tree-checker.c:392 check_csum_item`; key `(-10, EXTENT_CSUM, logical of first sector)`. The whole leaf is refused when:

- objectid != -10; key offset not sector aligned; item size not a multiple of `csum_size` (size 0 passes);
- the previous item in the same leaf is a csum item and `its offset + (size / csum_size) * sectorsize` > this offset. An overlap across two leaves is not checked.

## operation: checksum lookup for a data read [BTRFS-CSUM]

- Data reads load checksums before the I/O (`bio.c:812-816`); an error there fails the read, so an unreadable or refused checksum leaf gives `-EIO` although the data is intact.
- No lookup, no verification: the inode has `NODATASUM`, or state `NO_DATA_CSUMS` is set (`file-item.c:363`): by `rescue=ignoredatacsums`, or when the checksum tree did not load under `rescue=ignorebadroots` (`disk-io.c:2093-2155`; without that option the mount fails).
- Key: the logical address of each stored sector (not file offset). `file-item.c:199 btrfs_lookup_csum` takes the exact key, else the previous item; entry = (address - key offset) / sectorsize. The item found may start before the extent and cover neighbouring extents too.
- One run spans several items and leaves: the loop searches again at the first address not covered (`file-item.c:277 search_csum_tree`, 441-489).
- Non-zero file extent offset: looked up at `disk_bytenr + offset` for uncompressed extents (`extent_io.c:1134-1137`).

## check: missing checksum entry [BTRFS-CSUM]

- `file-item.c:467-489`: a sector of a datasum file with no entry gets an expected value of all zero bytes and the warning "csum hole found"; the lookup itself succeeds. (One retry in the transaction tree when the commit root was searched.)
- The comparison then fails for any data whose checksum is not all zeros: handled as a mismatch, so the read returns `-EIO` after the mirrors are tried. It is not treated as nodatasum.
- Checker (`btrfs-progs:check/main.c:643`): "some csum missing".

## check: data checksum mismatch and what the read returns [BTRFS-CSUM BTRFS-RAID]

- Verified per sector over the whole stored sector, zero padding of a file's last sector included (`inode.c:3563 btrfs_data_csum_ok`, `bio.c:303 btrfs_check_read_bio`).
- Mismatch: "csum failed" message, device corruption counter, the buffer zeroed (`inode.c` label `zeroit`), then one-sector reads of the other mirrors (`bio.c:240 repair_one_sector`, `bio.c:177 btrfs_end_repair_bio`). A good mirror supplies the data and is written back over the bad ones (read-only behaviour of that write: not traced).
- One copy, or no mirror left: `BLK_STS_IOERR` (`bio.c:265-268, 211-214`): the read returns `-EIO`, never the zeros or the bad bytes as success. A buffered read returns data before the failing page as a short read, then `-EIO` (VFS behaviour, not traced). A direct read returns the error for the request.

## operation: what has no data checksum [BTRFS-CSUM BTRFS-FILE]

- `NODATASUM` is a per-inode flag, set at creation under mount `nodatasum`, and with `NODATACOW` on regular files (`inode.c:6624, 6729`). The reader acts only on the file's own flag; other files on the volume keep checksums.
- Preallocated extent: treated as a hole, zero-filled, no read and no lookup (`extent_io.c:1140, 1191`). So unwritten ranges need no entries.
- Hole (item or gap): zero-filled, no lookup (`extent_io.c:1191`).
- Inline data: copied from the leaf, no lookup; covered only by the leaf checksum (`extent_io.c:1197`, `inode.c:7192 read_inline_extent`). Compressed inline data is decompressed from the leaf, output limited to min(sectorsize, `ram_bytes`), the rest of the sector zeroed; a decompression error fails the read (`inode.c:7151 uncompress_inline`).

## operation: compressed extent read [BTRFS-CSUM BTRFS-COMP]

- The whole stored extent is read: `disk_bytenr`, `disk_num_bytes` (`compression.c:522 btrfs_submit_compressed_read`). Checksums are those of the compressed sectors, keyed from `disk_bytenr`; the reading inode's `NODATASUM` decides verification.
- Verification and mirror repair come first (`bio.c:303`); only an error-free read is decompressed (`compression.c:231 end_bbio_compressed_read`). An unrepairable sector anywhere in the stored extent, or a decompression error, fails the whole request with `-EIO`, including file ranges whose own data came from other sectors.
- Output shorter than the request is zero-filled (`compression.c btrfs_decompress_bio`, `zero_fill_bio`).

## operation: direct read [BTRFS-FILE BTRFS-CSUM]

- Falls back to the buffered path: fs-verity files, offset or buffer not sector aligned (`direct-io.c:865, 1085-1096`), and compressed or inline extents (`direct-io.c:492-506`, `-ENOTBLK`; `file.c:3799`).
- Regular uncompressed extents go through the same checksum lookup, verification and repair as buffered reads (`bio.c:812`); the difference is only the granularity of the error returned. The user buffer may have been written before `-EIO`.

## Corrections to the tree and csum stubs [BTRFS-TREE BTRFS-CSUM]

- BTRFS-INV-TREE-010: only the top file tree (owner 5) of the file trees must not be empty; an empty leaf of a subvolume >= 256 passes the leaf check (`tree-checker.c:2466-2495`). The root, chunk, device, extent and data reloc trees are also refused.
- BTRFS-INV-TREE-006: "a subvolume id for a subvolume tree" holds below the root; the root block itself must carry the tree's own id (`disk-io.c:1030-1045`).
- BTRFS-INV-CSUM-003: the outcome is a failed checksum comparison against zeros (`-EIO`), not an unverified read (`file-item.c:467-489`).
