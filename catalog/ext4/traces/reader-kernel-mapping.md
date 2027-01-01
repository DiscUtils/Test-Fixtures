# Reader trace: ext4 driver, file mapping (extents, block map, inline data, block validity)

Reader: linux `v7.3` `fs/ext4` (reference reader), unless `@tag`. Pointers are `linux:fs/ext4/<file>:<line> symbol`. Marks: `traced` (followed in the
code), `documented` (stated by a comment or by the input record only), `unobserved` (the code read does not settle it; the reason is given).
Outcome words are the reader actions of conventions section 3. Inputs: 120 records; the index is section 17.

## 1. Error handling and switches (apply to every check below)

### 1.1 What a detected corruption does (`ext4_error_inode`, `ext4_error_file`, `EXT4_ERROR_INODE`, `ext4_error`)

| Step | Behaviour | Pointer |
|---|---|---|
| mode choice | superblock `s_errors` == PANIC -> `ERRORS_PANIC`; == CONTINUE -> `ERRORS_CONT`; any other value (2 = remount-ro, unset) -> `ERRORS_RO`. A mount option `errors=` replaces it (option table not read: `unobserved`). The `s_errors` value mke2fs writes is not in the kernel: `documented` by the input records only | traced `super.c:4444-4449` |
| report | `__ext4_error_inode` / `__ext4_error_file` / `__ext4_error` print once (rate limited), then call `ext4_handle_error`. If the fs is already in the emergency state the call returns at once, nothing logged, no mode applied | traced `super.c:840-873`, `875-911`, `821` |
| `ext4_handle_error` | sets `EXT4_ERROR_FS` in `s_mount_state`; with a journal and not `ERRORS_CONT` aborts the journal; records error info; `ERRORS_PANIC` -> `panic()` (unless the system is going down); `ERRORS_CONT` -> returns (the operation carries on or returns its own error); `ERRORS_RO` -> sets `EXT4_FLAGS_EMERGENCY_RO` ("Remounting filesystem read-only"; `SB_RDONLY` is not set, reads still work, writes fail) | traced `super.c:696-749` |
| returned value | the detecting function returns `-EFSCORRUPTED` (`-EFSBADCRC` for checksum failures) whatever the mode, except under panic | traced per section |
| vocabulary | `error-on-access` = the access returns the error (inode load, mapping lookup); `remount-ro` = the same plus emergency read-only under `ERRORS_RO`; `warn-continue` = logged, the operation goes on. Which of them a record names depends on `errors=`; every `ext4_error*` row below carries that dependency | |

Errors that go through `ext4_warning*` (not `ext4_error*`) never apply `errors=`: they are marked "warning only" where met.

### 1.2 Switches

| Switch | Effect on the checks here | Default build | Pointer |
|---|---|---|---|
| mount `block_validity` / `noblock_validity` | on: `ext4_setup_system_zone` builds the system-zone tree after the root inode is read; off: `s_system_blks` stays NULL and `ext4_sb_block_valid` applies only the range test | on (`set_opt(BLOCK_VALIDITY)`); built after root iget | traced `super.c:4451`, `5660-5667`, `6832-6859`; `block_validity.c:304-317` |
| `metadata_csum` feature | extent-block tail checksum is verified only when set; inode checksum likewise | volume setting | traced `extents.c:64-65`, `inode.c:5403-5420` |
| `AGGRESSIVE_TEST_`, `CHECK_BINSEARCH__`, `EXTENTS_STATS__`, `ES_AGGRESSIVE_TEST__`, `EXT_DEBUG__` | spelled with a trailing underscore, so undefined: no 6-entry capacity caps, no `BUG_ON` binsearch check, no ES recheck | off | traced `ext4_extents.h:18,25,31`, `extents_status.h:28`, `ext4.h:87` |
| `CONFIG_EXT4_DEBUG` | only `ext4_check_map_extents_env` `WARN_ON_ONCE` (no outcome change) | `unobserved` (kernel config) | `inode.c:436-455` |
| `CONFIG_UNICODE` | casefold volume refused at mount without it | `unobserved` | traced `super.c:3658-3663` |
| `CONFIG_FS_VERITY` | `ext4_readpage_limit` returns `s_maxbytes` instead of `i_size` for a verity inode | `unobserved` | traced `readpage.c:129-135` |
| page size | inline read limit is `PAGE_SIZE` | `unobserved` (arch) | traced `inline.c:525` |
| read-only mount | `ext4_feature_set_ok` returns before the unknown-ro-compat and bigalloc-needs-extents tests | mount option | traced `super.c:3665-3694` |
| `dir_index` feature | decides whether readdir of an inline directory takes the htree path (`is_dx_dir`) or the plain inline path | volume setting | traced `dir.c:46-57` |

## 2. When each mapping check runs

| Moment | Function | What runs |
|---|---|---|
| mount: journal inode | `ext4_get_journal_inode` -> `ext4_iget(EXT4_IGET_SPECIAL)` | section 3 for the journal inode (system zone not yet built: range test only) | `super.c:4988`, `5937` |
| mount: root inode | `ext4_iget(EXT4_ROOT_INO, SPECIAL)`, then `S_ISDIR && i_blocks && i_size` test | section 3; failure refuses the mount ("get root inode failed" / "corrupt root inode"), before the system zone exists | traced `super.c:5630-5642` |
| mount: system zone | `ext4_setup_system_zone` -> `ext4_protect_reserved_inode` maps every block of the journal inode with `ext4_map_blocks` | a mapping error (`n < 0`) aborts the setup and refuses the mount ("failed to initialize system zone") | traced `block_validity.c:147-191`, `super.c:5660-5666` |
| mount: fast-commit replay | `ext4_fc_replay*` | section 14 | |
| inode load (open, lookup, readdir child, nfs handle) | `__ext4_iget` | section 3: root extent header or `i_block[0..11]` pointers | `inode.c:5317` |
| first mapping access | `ext4_find_extent` (extents) / `ext4_get_branch` (block map) | sections 5, 10: each child node or indirect block is checked when first read | |
| every mapping result with `EXT4_MAP_MAPPED` | `ext4_map_blocks` -> `__check_block_validity` | section 9 | traced `inode.c:788-793`, `831-834` |
| read of regular file | `ext4_read_folio` / `ext4_readahead` -> `ext4_mpage_readpages` (inline: `ext4_readpage_inline`) | section 7.1 | `readpage.c:321-357` |
| read of directory | `ext4_readdir`, `__ext4_find_entry` | section 7.2, 13 | |
| truncate, unlink, punch | `ext4_ext_remove_space`, `ext4_ind_truncate`, `ext4_free_branches` | section 11 | |

## 3. `__ext4_iget`: mapping-relevant checks in order (`inode.c:5317-5700`)

Each failure is `ext4_error_inode` (errors= applies) unless noted, `goto bad_inode`, `iget_failed`, error returned to the caller (lookup/open return it; root or journal inode: mount refused).

| # | Test | Result | Pointer |
|---|---|---|---|
| 1 | inode size > 128 and `EXT4_GOOD_OLD_INODE_SIZE + i_extra_isize > inode size` or `i_extra_isize & 3` | `-EFSCORRUPTED` | traced 5386-5398 |
| 2 | `metadata_csum` and inode checksum mismatch (not during fast-commit replay) | `-EFSBADCRC` | traced 5413-5420 |
| 3 | `i_links_count == 0` and (`i_mode == 0` or `EXT4_IGET_SPECIAL` or mount state lacks `EXT4_ORPHAN_FS`), inode not 5 | `-ESTALE` (special: `-EFSCORRUPTED`, logged); no `ext4_error` for `-ESTALE`. Orphan cleanup passes an unlinked inode with a mode | traced 5449-5461 |
| 4 | `EXT4_INLINE_DATA_FL` and `EXT4_EXTENTS_FL` both set | `-EFSCORRUPTED` "inode has both inline data and extents flags". Present in v7.0 (`@v7.0:fs/ext4/inode.c:5272`), absent in v6.12 (`git grep` empty): introduced between them | traced 5471-5478 |
| 5 | `i_size < 0` or `i_size > ext4_get_maxbytes()` (extents flag: `s_maxbytes`; else `s_bitmap_maxbytes`) | `-EFSCORRUPTED` "iget: bad i_size value". `s_maxbytes` = `(2^32-1) << blkbits`, capped to `((2^32-1) >> (blkbits-9)) << blkbits` without `huge_file` (about 2 TiB) and to `MAX_LFS_FILESIZE` | traced 5486-5491, `ext4.h:3570-3575`, `super.c:3467-3495`, `5309-5312` |
| 6 | dir has `EXT4_INDEX_FL`, volume lacks `dir_index`, has `metadata_csum` | `-EFSCORRUPTED` (without `metadata_csum` the flag is only ignored) | traced 5497-5504 |
| 7 | inode size > 128: `i_extra_isize == 0` on disk -> in-memory `i_extra_isize` forced to 32 and the in-inode xattr area is not scanned (so `i_inline_off` stays 0); otherwise `ext4_iget_extra_inode` | see 3.2 | traced 5546-5557 |
| 8 | `i_file_acl` set and `ext4_inode_block_valid(i_file_acl, 1)` false | `-EFSCORRUPTED` "bad extended attribute block" | traced 5576-5582 |
| 9 | not `ext4_has_inline_data()`, not fast-commit replay, and (regular file, directory, or slow symlink): `EXT4_EXTENTS_FL` set -> `ext4_ext_check_inode`; else `ext4_ind_check_inode` | section 4 / 10.1. The choice is the inode flag only: the `extents` feature is not consulted. Chr/blk/fifo/sock and fast symlinks are not checked | traced 5583-5596; `extents.c:519-522`; `ext4.h:3752-3755` |
| 10 | i_mode dispatch, casefold flag without feature (`-EFSCORRUPTED`) | not mapping | 5598-5673 |

### 3.1 Flag-only decisions
- Block map vs extent tree: `ext4_map_blocks` and `ext4_map_query_blocks` test `EXT4_INODE_EXTENTS` per inode (`inode.c:566`, `629`), not the volume feature: a block-mapped inode on an `extents` volume and an `EXTENTS_FL` inode on a volume without the feature both read through their flag. traced.
- `ext4_has_inline_data()` is `INLINE_DATA_FL && i_inline_off` (`ext4.h:3823`). The flag alone does not make an inode inline: the in-inode xattr `system.data` must be found at iget (3.2). traced.

### 3.2 In-inode xattr scan (`ext4_iget_extra_inode`, `inode.c:5198-5222`)
Runs only when `i_extra_isize != 0` on disk, `EXT4_INODE_HAS_XATTR_SPACE` (`xattr.h:107`) and the 4 bytes after the extra fields equal `EXT4_XATTR_MAGIC`. Then in order:
1. `xattr_check_inode` = `check_xattrs` over the in-inode table (`xattr.c:187-297`): table size, magic, entry names inside the area, `strnlen(name) == e_name_len`, `e_value_inum` set without the `ea_inode` feature, invalid inode number, `e_value_inum` with size 0, `e_value_size > 1<<24`, value offset/size outside the area or overlapping the names. Failure: `ext4_error_inode`, `-EFSCORRUPTED` (iget fails). traced.
2. `ext4_find_inline_data_nolock` (`inline.c:143-180`): looks for `system.data` (index 7, name "data"); found with `e_value_inum != 0` -> `ext4_error_inode` "inline data xattr refers to an external xattr inode", `-EFSCORRUPTED`; found otherwise -> `i_inline_off` = offset of the entry, `i_inline_size` = 60 + `e_value_size`; not found -> `i_inline_off` stays 0 (no error). Runs whether or not `INLINE_DATA_FL` is set. traced.
3. if the flag is set and the entry found: state `MAY_INLINE_DATA`. traced.
With no xattr magic: `i_inline_off = 0` (`inode.c:5220`). With a 128-byte inode: step 7 never runs, `i_inline_off` stays 0 from `5441`. traced.

## 4. Extent node check `__ext4_ext_check` (`extents.c:455-514`)

Called with `eh`, expected `depth`, `pblk`, parent `lblk`. Root: `ext4_ext_check_inode` (`ext4_ext_check(inode, ext_inode_hdr, ext_depth(inode), 0)`, so expected depth == its own `eh_depth`, `lblk` 0). Child: `__read_extent_tree_block` (`extents.c:551-593`) with `depth` = parent depth minus 1 and `lblk` = the parent index entry's `ei_block`. Every failure is one `ext4_error_inode_err` (errors= applies), `-EFSCORRUPTED`, except the checksum (`-EFSBADCRC`). Tests run in this order; the first failing one reports:

| # | Test (operands) | Message | Notes |
|---|---|---|---|
| 1 | `eh_magic != 0xF30A` | invalid magic | |
| 2 | `le16(eh_depth) != depth` | unexpected eh_depth | always passes for the root |
| 3 | `eh_max == 0` | invalid eh_max | |
| 4 | `eh_max > max`; `max` = `ext4_ext_max_entries`: root (`depth == ext_depth(inode)`): `(60-12)/12 = 4` for leaf and index; below root: `(blocksize-12)/12` for both | too large eh_max | smaller `eh_max` (1..max) passes; `extents.c:344-362`, `277-329` |
| 5 | `eh_entries > eh_max` | invalid eh_entries | equality passes |
| 6 | `eh_entries == 0 && depth > 0` | eh_entries is 0 but eh_depth is > 0 | applies to root and blocks; an empty leaf (`depth == 0`) passes |
| 7 | `ext4_valid_extent_entries` (returns 1 at once if `eh_entries == 0`): see 4.1 | invalid extent entries | |
| 8 | `depth > 32` | too large eh_depth | after test 7 |
| 9 | `ext_depth(inode) != depth` (non-root) and `!ext4_extent_block_csum_verify` | extent tree corrupted, `-EFSBADCRC` | see 4.3 |

### 4.1 Entries (`ext4_valid_extent_entries`, `extents.c:388-453`)
- Non-root node (`depth != ext_depth(inode)`): the first entry's `ee_block` (leaf) or `ei_block` (index) must equal the parent's `ei_block`, else fail. Not applied to the root. An empty node skips it. traced 410-412, 434-436.
- Leaf, per extent: `ext4_valid_extent`: `ee_block + len <= ee_block` in `u32` arithmetic (so `len == 0` fails and `ee_block + len == 2^32` fails: no extent may map logical block 0xFFFFFFFF; ending at 0xFFFFFFFF, i.e. last block 0xFFFFFFFE, passes); then `ext4_inode_block_valid(start, len)` (section 9; `start` = 48-bit `ee_start_hi:lo`); then `ee_block < cur` where `cur` = previous `ee_block + previous len` (overlap or disorder fails; touching extents pass). traced 364-378, 413-426.
- Index, per entry: `ext4_inode_block_valid(ei_leaf, 1)`; then `ei_block < cur` where `cur` = previous `ei_block + 1` (equal or lower fails). traced 380-386, 437-450.
- Nothing compares an extent with the parent index range, with `i_size`, with the cluster size, or with another inode: `Not checked`, section 16.
- Fast-commit replay skips the root check at iget (section 3 row 9, section 14).

### 4.2 Result by input rule (reader part)

| Rule (record) | Test | Moment | Outcome |
|---|---|---|---|
| magic (EXT4-CHK-EXTENT-022) | 1 | root: iget; child: first lookup through the block | `-EFSCORRUPTED`; root of a regular file/dir: iget fails (open/lookup error; root dir: mount refused) |
| depth (002) | 2; root cannot fail it. A child whose `eh_depth` differs from parent-1 fails at first read of that child | first lookup | `-EFSCORRUPTED` |
| depth > 5 (003, 8061) | root passes 1-9 for depth 6..32 (tests 7 reads entries as index entries); `ext4_find_extent` then refuses | first `ext4_find_extent` (section 5.1) | iget ok; `-EFSCORRUPTED` on first mapping access. `eh_depth > 32`: test 8 at iget |
| `eh_max` 0 / above capacity (004) | 3, 4 | as 001 | `-EFSCORRUPTED` |
| `eh_max` below capacity (934, 5000, 944) | passes 4 | | read as stored. Reading unchanged; the checksum tail moves, see 4.3 |
| `eh_entries > eh_max` (005) | 5 | | `-EFSCORRUPTED` |
| index node 0 entries (006) | 6 | root: iget; child: first lookup | `-EFSCORRUPTED` |
| leaf block 0 entries (007) | passes 1-9 (6 needs `depth > 0`; 7 returns 1) | | the node check does not refuse; the lookup does: `ext4_ext_map_blocks` finds `path[depth].p_ext == NULL && depth != 0` and logs "bad extent address", `-EFSCORRUPTED` (`extents.c:4307-4313`); an empty leaf caches nothing. Outcome `error-on-access` at the lookup, not at the node read. traced |
| `ee_len == 0` (008) | 7 (leaf entry) | | `-EFSCORRUPTED`; root: iget |
| wrap past 0xFFFFFFFE (009) | 7 | | `-EFSCORRUPTED`; root: iget |
| blocks outside volume / first data block / system zone (010) | 7 via section 9 (`start <= s_first_data_block`, `start + len > blocks_count`, system-zone overlap with another owner) | node read; root: iget. Fast-commit replay form: section 14 | `-EFSCORRUPTED`; the system-zone part exists only with `block_validity` and only after mount completed the zone build (root and journal inode are read before it) |
| index target outside volume (011) | 7 via `ext4_valid_extent_idx` | as 010 | `-EFSCORRUPTED` |
| order and overlap in a node (013) | 7 (`lblock < cur`) | | `-EFSCORRUPTED` |
| first entry of child equals parent `ei_block` (014) | 7 (non-root first-entry test) | child read | `-EFSCORRUPTED`; the same test is what EXTENTS-967 meets for a leading hole: equality passes |
| extent past the parent index range (015) | none: no cross-node comparison | | `not-detected`: lookup by `ext4_ext_binsearch_idx` picks the last index whose `ei_block <= block` (`extents.c:754-778`), so blocks of an overshooting extent that lie in the next index's range are resolved through the next node; the part inside the first node's range is mapped from the first leaf. traced |
| checksum (016) | 9 | non-root block read | `-EFSBADCRC`; none without `metadata_csum`; the root has no checksum |
| loop (020) | 2 (each level expects parent depth minus 1, a block has one `eh_depth`) | | `-EFSCORRUPTED` when the block is checked at the second level. Exception in 5.3 |

### 4.3 Checksum (`extents.c:48-71`, `495-501`)
- Computed as `crc32c(i_csum_seed, eh, 12 + 12 * eh_max)`, compared with the `le32` at that offset: the tail is located by the node's own `eh_max` (`find_ext4_extent_tail`, `ext4_extents.h:89-98`), not by the end of the block. A node whose `eh_max` is below capacity has its tail earlier; the check passes if the stored value matches the CRC over that shorter span. traced.
- `i_csum_seed` = `crc32c(crc32c(s_csum_seed, inum_le32), i_generation_le32)` set at iget (`inode.c:5403-5411`) from the raw inode. traced.
- `metadata_csum` off: `ext4_extent_block_csum_verify` returns 1 (`extents.c:64-65`), so a block without a tail is read unchecked (EXTENTS-013). traced.
- A non-root `eh_max` smaller than capacity on a `metadata_csum` volume: if the writer put the tail at the capacity offset instead, test 9 fails (`-EFSBADCRC`) at the first lookup through that block; if the tail is at `12 + 12*eh_max` it passes (EXTENTS-944, INV-EXTENTS-5000 variant). traced.
- Verified blocks are not re-checked: section 5.3.

## 5. Extent lookup `ext4_find_extent` (`extents.c:886-968`)

### 5.1 Depth limit
`depth = ext_depth(inode)`; `depth < 0 || depth > EXT4_MAX_EXTENT_DEPTH (5)` -> `EXT4_ERROR_INODE` "inode has invalid extent depth", `-EFSCORRUPTED` (`extents.c:902-907`). The limit is the constant 5 at every block size (`ext4_extents.h:87`); `>`, so depth 5 is accepted. traced. Depth 0..5 reads normally; `ext4_ext_remove_space` allocates `depth + 1` path entries.
Callers that skip it: `ext4_ext_remove_space` with `end == EXT_MAX_BLOCKS - 1` (section 11.2) and `ext4_ext_precache` (reads the tree with its own loop, `extents.c:603-663`).

### 5.2 Walk
Root header from `i_data` (checked at iget, not re-checked here; for depth 0 it caches the root extents in the extent-status tree: `ext4_cache_extents`, `extents.c:524-548`, `927-928`). Per level: `ext4_ext_binsearch_idx` (picks the last index with `ei_block <= block`; the first index when `block` is below all of them, `754-778`), `read_extent_tree_block(inode, idx, --i, flags)`, descend. Leaf: `ext4_ext_binsearch` (last extent with `ee_block <= block`; the first extent when `block` is below all; `p_ext` NULL for an empty leaf, `815-851`). Read errors (`-EIO`, `-ENOMEM`) or `__ext4_ext_check` errors return `ERR_PTR`. traced.

### 5.3 `buffer_verified` shortcut
`__read_extent_tree_block` returns the buffer without `__ext4_ext_check` when `buffer_verified(bh)` and `EXT4_EX_FORCE_CACHE` is not set (`extents.c:574-575`); `set_buffer_verified` is set after the first successful check (`580`). The flag belongs to the buffer, not to a depth: a block verified as an index node at depth 1 and reached again as the expected depth-0 child (a self-referencing index block) is not re-checked at the new depth and is then searched as a leaf (its index entries read as extents: `ei_block` as `ee_block`, low 16 bits of `ei_leaf_lo` as `ee_len`, etc.). traced in code; `unobserved` at run time (depends on buffer state; no other check intervenes in the lookup path read). A later buffer re-read from disk clears the flag (generic buffer-head behaviour, `unobserved` here).

## 6. Mapping result: `ext4_map_blocks` and `ext4_ext_map_blocks`

### 6.1 `ext4_map_blocks` (`inode.c:700-862`) for a lookup (flags 0)
1. `m_lblk >= EXT_MAX_BLOCKS (0xFFFFFFFF)` -> `-EFSCORRUPTED`, no log (`724-725`). Not reachable from `read(2)`: the readers stop at `i_size` (7.1) and `i_size <= maxbytes` (3 row 5).
2. Extent-status cache hit: result taken from the cache without touching the tree (`738-772`); the cache is filled by `ext4_cache_extents` (root and leaf blocks after a successful check) and by lookups (`ext4_es_cache_extent` conflicts log `ext4_warning_inode` only, `extents_status.c:1079`). `unobserved`: cache contents depend on history.
3. Otherwise `ext4_map_query_blocks` -> `ext4_ext_map_blocks` / `ext4_ind_map_blocks` under `i_data_sem` read.
4. `retval > 0 && (m_flags & MAPPED)` -> `__check_block_validity(m_pblk, m_len)` (section 9). Unwritten results are not range-checked here (the extent was range-checked at node check, 4.1). traced 788-793.

### 6.2 `ext4_ext_map_blocks` (`extents.c:4277-4381`)
- `ext4_find_extent`; error -> returned.
- `path[depth].p_ext == NULL && depth != 0` -> "bad extent address", `-EFSCORRUPTED` (4307-4313). traced.
- `ex = p_ext`; `in_range(lblk, ee_block, ee_len)` (`ee_len` = actual length): initialized -> `MAPPED`, `m_pblk = lblk - ee_block + ee_start`, `m_len` = remaining blocks in the extent, capped to the request (4332-4357); unwritten -> `ext4_ext_handle_unwritten_extents`: no CREATE flag -> `EXT4_MAP_UNWRITTEN`, `m_pblk` set, not `MAPPED` (4041-4050; `3985-3997`). traced.
- No extent covers `lblk`: `ext4_ext_determine_insert_hole` -> `ext4_ext_find_hole` (2280-2307): empty root -> hole from 0 to `EXT_MAX_BLOCKS`; `lblk < ee_block` -> hole of `ee_block - lblk`; `lblk >= ee_end` -> `next` = next extent's `ee_block` in the leaf, else the next index entry's `ei_block` up the path (`ext4_ext_next_allocated_block`, 1640-1666), else `EXT_MAX_BLOCKS`; length `next - lblk`. Returns `0` with `m_len` = hole length (4373-4381). traced.
- Hole between two leaf blocks (SPARSE-031): the lookup for a block in the gap descends to the leaf whose index range contains it (`binsearch_idx` stops at the last `ei_block <= block`); the gap length is up to the next index entry's `ei_block`. traced.

### 6.3 Unwritten extents and EOF
- `ee_len > 0x8000` = unwritten, length `ee_len - 0x8000` (max 32767); `ee_len == 0x8000` = initialized, length 32768; `ee_len == 0` = invalid (4.1). traced `ext4_extents.h:197-208`.
- Regular-file read treats a result without `MAPPED` as a hole: unwritten ranges read as zeros (7.1). Directory and other `ext4_getblk` users do not: 7.2.
- Beyond `i_size`: the mpage reader never maps past `i_size` (7.1); an unwritten or initialized extent past `i_size` is neither read nor compared with `i_size` (EXTENTS-022, INV-EXTENTS-8080). traced.

### 6.4 Adjacent unmerged extents (EXTENTS-956)
Each extent is found by binary search on its own `ee_block`; the result length stops at the end of the found extent. Contiguous blocks across two extents are merged only in the extent-status cache when the first is last in its leaf (`inode.c:503-556`) and by the mpage reader when physically contiguous (`readpage.c:238-252`). No check requires merged extents. traced.

### 6.5 Interrupted split / growth (EXTENTS-3250, 3251)
The kernel reads only what the inode root reaches. 3250: an unreferenced leaf block is never read; moved extents missing from the old leaf are holes (zeros); `i_blocks` is not compared (`Not checked`). 3251: root passes iget (depth 1, one index entry; the index target passes `ext4_valid_extent_idx`); the first lookup reads the leaf block: zero or stale content fails test 1 (magic) -> `ext4_error_inode_err`, `-EFSCORRUPTED`, the read of the file fails (mpage `set_error_page`, 7.1); if `metadata_csum` and stale content with valid magic, test 9. traced; content of block F `unobserved` (image).

## 7. Consumers

### 7.1 Regular file read (`ext4_mpage_readpages`, `readpage.c:137-319`)
- `ext4_read_folio`: `ext4_has_inline_data` -> `ext4_readpage_inline` (section 12); `-EAGAIN` falls to the mapping reader. `ext4_readahead` returns at once for inline files. traced 321-357.
- Loop limit: `last_block_in_file = ceil(ext4_readpage_limit / blocksize)`, `ext4_readpage_limit = i_size` (verity: `s_maxbytes`); `ext4_map_blocks` is called only for `block_in_file < last_block` (181-184, 215-219). Blocks at or past `i_size` are never mapped; the tail of the last folio is zero-filled. traced.
- `ext4_map_blocks < 0` -> `set_error_page`: the whole folio is zero-filled and unlocked without being marked up to date (219-225). The detecting function already logged (`ext4_error_inode` for corruption; `-EIO` from the buffer read without an `ext4_error` for the indirect block read failure). The errno that `read(2)` returns is generic page-cache behaviour: `unobserved` here (EIO expected). A folio with buffers or a hole -> non-hole transition goes to `block_read_full_folio(ext4_get_block)` (`confused`, 235-236, 304-312), same mapping function (`_ext4_get_block`: inline -> `-ERANGE`, `inode.c:917`).
- Not `MAPPED` (hole or unwritten): block counted as a hole, zero-filled (227-236, 254-256); `MAPPED`: read from `m_pblk`.
- Holes and unwritten extents therefore read as zeros; allocated blocks holding zeros are data (SPARSE-012; SEEK_DATA/SEEK_HOLE use the same mapping: `unobserved`, `ext4_llseek` not read).

### 7.2 Directory block read (`ext4_getblk`, `inode.c:976-1046`)
`ext4_map_blocks` result `0` -> NULL (hole); `> 0` -> `getblk(m_pblk)` whatever the flags: an unwritten extent (not `MAPPED`) is read as an ordinary block with its disk content, not zero-filled. `ext4_readdir` hole handling (`dir.c:187-219`): `err == 0` -> skip `m_len` blocks; `bh == NULL` after `err > 0` -> `ctx->pos += blocksize - offset`. `__ext4_read_dirblock` (`namei.c:124-213`): `block >= i_size >> blkbits` -> `ext4_error_inode` "past i_size", `-EFSCORRUPTED`; a hole at block 0 or for index/htree leaf types -> `ext4_error_inode`, `-EFSCORRUPTED`. Neither readdir nor lookup tests the directory size against `large_dir`: traced (no such test in `dir.c`/`namei.c` read paths); a mapped block beyond `i_size` is simply never visited.

## 8. Extent field semantics and special forms

### 8.1 Lengths
Initialized max 32768 (`ee_len == 0x8000`), unwritten max 32767 (`ee_len == 0xFFFF`); both pass 4.1 and map normally. Longer runs are several extents, each checked and found separately; the mpage reader merges contiguous mapped ones. EXTENTS-017, 018, 020, 021. traced.

### 8.2 Unwritten (EXT4-GRD-EXTENT-036, 020, 021, 022, 024)
Read as zeros through 6.3 / 7.1; in a directory read raw (7.2).

### 8.3 Reserved bytes (EXTENTS-6050)
`eh_generation` and `ei_unused` are never read: every occurrence in `fs/ext4` is an assignment of 0 (`extents.c:881,1144,1223`; grep `eh_generation|ei_unused` over `fs/ext4`). Physical blocks come from `ee_start_lo/hi` and `ei_leaf_lo/hi` only (`ext4_extents.h:219-239`). A root index with `eh_entries == 1` is searched over that one entry; bytes of later slots (24..59 of `i_block`) are outside `EXT_LAST_INDEX` and never examined (test 7 loops `eh_entries` times). traced.

### 8.4 Last logical blocks (EXTENTS-029, 030)
- Extent whose last block is 0xFFFFFFFE (`ee_block + len == 0xFFFFFFFF`): passes `ext4_valid_extent`. Reading it through `read(2)` needs `i_size > 0xFFFFFFFE * blocksize`; iget refuses `i_size > s_maxbytes` (3 row 5), which without `huge_file` is about 2 TiB: with `huge_file` and 64-bit `loff_t` the cap is `(2^32-1) << blkbits` (equal to the end of block 0xFFFFFFFE). So reading it as data requires `huge_file`. Block 0xFFFFFFFF is not mappable: `ee_block + len` wraps (4.1). 32-bit `loff_t` or arch limits lower `s_maxbytes` further: `unobserved`. traced.
- Extent covering 0xFFFFFFFF: v7.3 refuses it at the node check (`-EFSCORRUPTED`; root: iget). @v2.6.28 (`extents.c:302-341`, `539-608`): only the header tests (magic, depth, eh_max, entries), `-EIO`, run at each `ext4_ext_find_extent`; no entry validation, so that release maps it. documented from reading `@v2.6.28`.

### 8.5 Bigalloc (EXTENTS-031, 032, SPARSE-050)
The read path is cluster-blind: `ext4_ext_map_blocks` maps `lblk - ee_block + ee_start` with no alignment test, and nothing in section 4 compares `ee_start % cluster_ratio` with `ee_block % cluster_ratio`. Cluster logic (`get_implied_cluster_alloc`, `EXT4_LBLK_COFF`) is in the create branch only (`extents.c:4387-4419`, reached only with `EXT4_GET_BLOCKS_CREATE`). A block of a cluster without an extent is a hole (zeros). traced. Mount refuses a bigalloc volume without `extents` (read-write mounts only: `ext4_feature_set_ok` returns earlier for read-only), and with non-zero `s_first_data_block` (same place). traced `super.c:3665-3694`.

### 8.6 Shared blocks (EXTENTS-034)
No test compares ownership between inodes or against bitmaps on read; each inode maps and reads the physical block. `fs/ext4` has no reference to the `shared_blocks` ro-compat bit (grep `SHARED_BLOCKS|shared_blocks`: none), so it is an unknown ro-compat feature: a read-only mount succeeds (`super.c:3665-3666`), a read-write mount is refused ("couldn't mount RDWR because of unsupported optional features", `3674-3680`; the same test on remount to rw `6760`). traced. `i_blocks` is taken from the inode (`inode.c:5479`) and not reconciled.

### 8.7 Past forms (EXTENTS-600, 611, 651)
600 and 611 differ only in the stored mapping (zeroed pieces, an extent split by a writer); the reader sees ordinary extents. 651: block-mapped inode on an `extents` volume: 3.1. traced.

## 9. Block validity (`block_validity.c:295-369`)

`ext4_inode_block_valid(inode, start, count)` = `ext4_sb_block_valid(sb, inode, start, count)`:
1. `start <= s_first_data_block`, or `start + count < start`, or `start + count > blocks_count` -> invalid. `<=`: the first data block itself is invalid (`0` on 4 KiB, `1` on 1 KiB volumes); the last block (`blocks_count - 1`, count 1) is valid. `blocks_count` is 64-bit (`ext4_blocks_count`). Always applied, also with `noblock_validity`. traced 304-307.
2. With the system zone built: binary search of `[start, start+count)` against zones; an overlap is valid only if the zone's `ino` equals the caller's `i_ino` (journal inode blocks are owned by inode 8; zone `ino 0` entries never match an inode: superblock+GDT+reserved GDT of each group, block and inode bitmaps, inode tables). traced 309-335; zone content `block_validity.c:211-255`. Layout-dependent which blocks are covered: `unobserved` (image geometry).
3. `ext4_check_blockref` (block-map pointers): for each non-zero `u32` pointer `blk`, `ext4_inode_block_valid(blk, 1)` else `ext4_error_inode(blk, "invalid block")`, `-EFSCORRUPTED`; returns 0 for the journal inode when `journal->j_inode == inode` (not yet set while the journal inode is being loaded). traced 349-369.
4. `__check_block_validity` (mapping result): the same test on `(m_pblk, m_len)`, `ext4_error_inode` "mapped to illegal pblock", `-EFSCORRUPTED`; skipped for the journal inode. `m_len` is a run of contiguous blocks, so the whole run is tested at once (block map: the run counted in `ext4_ind_map_blocks`). traced `inode.c:392-409`.

## 10. Block-mapped files

### 10.1 At iget: direct pointers only (`ext4_ind_check_inode`)
`ext4_check_blockref` over `i_data[0..11]` (`EXT4_NDIR_BLOCKS`, `ext4.h:3752-3755`), for regular files, directories and slow symlinks without inline data, not in fast-commit replay. A non-zero pointer failing section 9 test 1 or 2 -> `ext4_error_inode`, `-EFSCORRUPTED`, iget fails (mount refused for root/journal inode). `i_data[12..14]` are not tested here. Versions: @v2.6.30 `__ext4_check_blockref` tested only `pointer >= blocks_count`, `ext4_error` + `-EIO` (`inode.c:374-391`); @v2.6.31 `ext4_data_block_valid` (`block_validity.c:224-238`) adds `start <= first_data_block` and the system zone. traced both tags.
- Which test fires first on an extent header read as pointers (EXT4-GRD-BLOCKMAP-017 first build, INV-INLINE-003): `i_data[0]`, `[1]`, ... are tested in order; the first non-zero invalid pointer reports. The header words (127754, 4, 0, 0, 1) fail only if 127754 is at or above `blocks_count`, or any of 127754, 4, 1 lies in the system zone or at or below `s_first_data_block`; which of these holds is layout-dependent: `unobserved` (image geometry).

### 10.2 Read walk (`ext4_ind_map_blocks`, `indirect.c:530-673`; `ext4_get_branch`, `144-195`)
1. `ext4_block_to_path` (74-112): offsets for direct (`< 12`), single (`< p`), double (`< p*p`), triple (`< p` after the previous subtractions) with `p = blocksize/4`; beyond the triple range -> `ext4_warning` and depth 0 -> `ext4_ind_map_blocks` returns `err` still `-EIO` (`err = -EIO` initial, `goto out`, `551-552`); not reachable by `read(2)` because `i_size <= s_bitmap_maxbytes` (3 row 5). EXT4-VAL-BLOCKMAP-005: the last mappable block is the last pointer of the last indirect block of the triple range; "one further": warning and `-EIO`. traced.
2. `ext4_get_branch`: `chain[0]` = `i_data[offsets[0]]`; zero key -> no block. For each indirect level the key (pointer to the indirect block) must satisfy `key > blocks_count` false, else `ret = -EFSCORRUPTED`, `goto failure`, **no `ext4_error`**; equal to `blocks_count` passes this test and `sb_getblk(sb, key)` (block layer; beyond the device usually fails -> `-ENOMEM`, or reads the block when the device is larger: `unobserved`). The indirect buffer is read; `ext4_check_indirect_blockref` (section 9 test 3 over all `blocksize/4` entries) runs only when the buffer was not already up to date (172-182): once cached the entries are not re-checked. A read error or a failed entry check leaves `ret = -EIO` (`failure`, error already logged by `ext4_check_blockref`). Zero key at any level: `no_block`, `*err = 0`. traced. v6.2 and earlier: `sb_getblk` failure `-ENOMEM` for the same pointer: the input record's statement, not traced (`unobserved`).
3. Found: `first_block` = final key as `u64` (so 0xFFFFFFFF stays positive); the run extends while `blk == first_block + count` up to the boundary and `m_len` (561-570). `m_pblk = first_block`, `MAPPED`. The final data pointer is **not** range-tested in `ext4_get_branch`; the test is `__check_block_validity` on the run (section 9 test 4). traced.
4. Not found, no CREATE (read): `m_pblk = 0`, `m_len = min(m_len, count)` where `count` is the number of blocks in the empty subtree below the zero pointer (574-593), `goto cleanup`, **returns `err`** which is 0 for a plain hole and the negative value left by `ext4_get_branch` for a failure: a bad IND/DIND/TIND key returns `-EFSCORRUPTED`, an indirect block that failed entry validation returns `-EIO`. traced. (With CREATE, `-EIO` returns at 596-597 but `-EFSCORRUPTED` falls through to allocation: lead.)
5. No `bigalloc` test on the read path (the test is at 602, after the CREATE branch): a block-mapped inode on a bigalloc volume with valid pointers reads normally (EXT4-GRD-BLOCKMAP-017 second build, read: `not-detected`). traced.

### 10.3 Outcomes by input rule
| Rule | Moment | Outcome |
|---|---|---|
| direct pointer invalid (INV-BLOCKMAP-001 read #1) | iget | `-EFSCORRUPTED`; `ext4_error_inode` first, so `errors=` applies (panic under `ERRORS_PANIC`) |
| entry of an indirect block invalid (#2) | first read of that indirect block | `-EIO` returned by the lookup; logged by `ext4_check_blockref` (`ext4_error_inode`, errors= applies); a cached (already up-to-date) indirect block is not re-checked |
| IND/DIND/TIND key `> blocks_count` (#3) | lookup that follows it | `-EFSCORRUPTED`, not logged, `errors=` not applied |
| mapped data run invalid (#4) | `ext4_map_blocks` | `-EFSCORRUPTED`, logged, errors= applies; the run (not only its first block) is tested; also against the system zone with `block_validity` |
| block pointer 0xFFFFFFFF on a 2^32-block volume (BLOCKMAP-3200) | data pointer | `start + 1 = 2^32` is not `> blocks_count` (2^32): valid; read from block 4294967295 (`first_block` is `u64`, sector `first_block << (blkbits-9)` in `sector_t`). Must not be in the system zone. traced |
| pointer >= 2^31 (BLOCKMAP-927) | any | all comparisons are unsigned (`unsigned int key/blk`, `u64` counts); valid if below `blocks_count` (`indirect.c:160-161`) |
| holes (EXT4-VAL-BLOCKMAP-010..007, EXT4-VAL-BLOCKMAP-004) | lookup | zero pointer at any level -> hole of the computed length (10.2 step 4); mpage zero-fills. A zero pointer inside an allocated indirect block gives a hole of one block; a zero IND/DIND/TIND slot a hole of the whole subtree. An allocated block full of zeros is data (EXT4-VAL-BLOCKMAP-004 note, SPARSE-012). traced |
| `i_blocks` counting metadata blocks (BLOCKMAP-937) | iget | `i_blocks = ext4_inode_blocks()`: `i_blocks_lo` (and `i_blocks_high` with `huge_file`; shifted by `blkbits-9` when `EXT4_HUGE_FILE_FL`) (`inode.c:5176-5196`); never compared with the map, never used for reading. `stat` reports it (plus delalloc reservation, `inode.c:6335-6365`). traced |
| i_blocks too small/large vs. owned blocks (INV-BLOCKMAP-005) | read | `not-detected`: no code on the read path counts blocks owned |
| self-referencing indirect block (INV-BLOCKMAP-007) | read | `not-detected`: reading follows keys level by level to a depth fixed by the offset; the self-reference is just a data block at the leaf level |
| bigalloc volume (EXT4-GRD-BLOCKMAP-017) | read | first build (extent header words as pointers): 10.1; second build: no test on read (10.2 step 5) |

## 11. Truncate, unlink, punch (write rows)

### 11.1 Block map (`indirect.c:857-1110`)
- `ext4_free_branches(depth)`: walking from the last slot backwards, a non-zero `nr` is tested with `ext4_inode_block_valid(nr, 1)`; invalid -> `EXT4_ERROR_INODE` "invalid indirect mapped block", `break` (the lower-numbered slots and the rest of the branch are not freed). Valid -> read via `ext4_sb_bread_nofail`, recurse, then free the indirect block and zero the parent slot. Read failure -> `ext4_error_inode_block`, `continue`. traced 1019-1038.
- Bottom level `ext4_free_data` accumulates contiguous runs; `ext4_clear_blocks` tests `ext4_inode_block_valid(run)`; invalid -> `EXT4_ERROR_INODE` "attempt to clear invalid blocks", returns 1; `ext4_free_data` `break`s on any non-zero return, so the invalid run and the pointers after it are not freed or zeroed, then it still dirties the indirect buffer (`err` 1 is not `< 0`). traced 857-893, 938-966.
- Valid runs: `EXT4_FREE_BLOCKS_VALIDATED` set, `ext4_free_blocks` does not re-test. A caller without the flag gets `ext4_free_blocks`: `ext4_inode_block_valid` (same `<= s_first_data_block` and range tests as section 9, plus the system zone), `ext4_error` "Freeing blocks not in datazone", return without freeing (`mballoc.c:6716-6721`; `6549-6555`, `6586-6592`). A pointer equal to `s_first_data_block` is rejected there (`start <= first_data_block`): the input record INV-BLOCKMAP-001 write #2 says it passes; the v7.3 code above says it does not (`block_validity.c:304`). traced.
- Self-referencing indirect block: the block is freed as data in the run and forgotten; the buffer then has no journal head; `ext4_free_data` finds `EXT4_JOURNAL(inode) != NULL && !bh2jh(this_bh)` -> `EXT4_ERROR_INODE` "circular indirect block detected"; without a journal (`EXT4_JOURNAL == NULL`) the test is skipped and the freed buffer is dirtied. traced 977-983.

### 11.2 Extents (`extents.c:2845-3099`, `4551-4580`)
- `ext4_ext_truncate` always calls `ext4_ext_remove_space(last_block, EXT_MAX_BLOCKS - 1)` (4574), so unlink and truncate use `end == EXT_MAX_BLOCKS - 1` and **skip** the `ext4_find_extent` at 2879-2889 (taken only when `end < EXT_MAX_BLOCKS - 1`, e.g. punch hole). They test the root with `ext4_ext_check` (2977, `-EFSCORRUPTED`), allocate `depth + 1` path entries, and read children with `read_extent_tree_block(depth - i - 1)` (3022): each child passes section 4 (expected depth strictly decreasing). The depth > 5 refusal (5.1) is therefore not met by unlink/truncate-to-any-size; a punch or a write meets it. A root claiming depth 6 over fewer real levels fails at the first child whose `eh_depth` differs or is not a valid node: `-EFSCORRUPTED`, truncate aborts (EXT4-GRD-EXTENT-023 write: the error is a child check, not the depth constant). traced.
- Empty root after removal: `eh_depth` reset to 0, `eh_max` to 4 (3078-3090). traced.

## 12. Inline data files

### 12.1 Moment and flow
iget: section 3 (flag pair test, i_size cap, extra inode scan 3.2); no block check for an inode with `ext4_has_inline_data()` (3 row 9). Read: `ext4_read_folio` -> `ext4_readpage_inline` (`inline.c:544-569`): under `xattr_sem` read, `!ext4_has_inline_data` -> `-EAGAIN` (mapping reader); folio index 0 -> `ext4_read_inline_folio`; index > 0 -> zero-fill and uptodate. `ext4_read_inline_folio` (502-542): `len = min(i_inline_size, i_size)`; `len > PAGE_SIZE` -> `ext4_error_inode` "inline size exceeds PAGE_SIZE", `-EFSCORRUPTED` (the folio is left not up to date); otherwise `ext4_read_inline_data` and `folio_zero_tail(len)`. traced. The v7.0 change from `BUG_ON` (input record 8220, commit 356227096eb6): not read, `unobserved`.

### 12.2 `ext4_read_inline_data` (`inline.c:182-219`)
`BUG_ON(len > i_inline_size)` (cannot fire with `len = min(...)`); copy `min(len, 60)` bytes from `i_block`; the rest, `min(rest, e_value_size)` bytes from `IFIRST(header) + e_value_offs` of the `system.data` entry. The offset and size were bounded by `check_xattrs` at iget (3.2 step 1). traced.

### 12.3 Outcomes by input form
| Form | Result |
|---|---|
| i_size 1..59 (INLINE-001) | `len = i_size`; bytes from `i_block`; rest of `i_block` and of the folio is not examined/zeroed from disk (zero-filled in memory) |
| 60 with empty value (002) | `i_inline_off` set because the `system.data` entry exists (value length 0); `i_inline_size = 60`; 60 bytes from `i_block`. Without the entry the inode is not inline (12.4) |
| 61 (003), largest (004), with other xattrs (008) or xattr block (009) | 60 from `i_block` + `min(i_size - 60, e_value_size)` from the entry; other in-inode entries are skipped by name match; the xattr block pointer is range-tested at iget (3 row 8), its content is not read |
| empty (005) | `i_size == 0`: nothing is read (VFS stops at EOF); `len = 0` returns 0 |
| i_size above stored bytes (4000) | `len = min(i_inline_size, i_size)` = stored bytes; `folio_zero_tail` zero-fills to the end of the folio; the file reads as stored bytes then zeros up to `i_size` (`stat` size is `i_size`). i_size below stored bytes: only `i_size` bytes. traced |
| read length above 4096 (8220) | 4096-byte page: 12.1 error `-EFSCORRUPTED` (`ext4_error_inode`: errors= applies); larger page: whole length. `PAGE_SIZE` is `unobserved` (arch) |

### 12.4 INLINE_DATA_FL without `system.data` (INLINE-050, lead form)
`i_inline_off == 0` -> `ext4_has_inline_data()` false -> the inode is a block-mapped (EXTENTS_FL clear) regular file: iget runs `ext4_ind_check_inode` on `i_block[0..11]` (3 row 9). With `i_block` zero it passes; `i_size 0` reads as an empty file (no mapping call). A non-zero `i_block` is tested as block pointers (10.1). The kernel never "treats it as inline". traced; e2fsck statements of the record are not this reader's.

### 12.5 Volume with `inline_data` and no inline inode (EXT4-VAL-INLINE-008)
Only feature-level tests: `INLINE_DATA` is in `EXT4_FEATURE_INCOMPAT_SUPP` (`ext4.h:2361`), so mount proceeds; `dax=always` with the feature is refused (`super.c:4820-4825`). Nothing in the mapping path reads the feature bit when a flagged inode is read. traced.

### 12.6 Interrupted conversion (INLINE-4001)
After the inode write the inode is an ordinary extent file (`INLINE_DATA_FL` clear, `EXTENTS_FL` set, `system.data` gone): iget section 3 row 9 with section 4 on the root. Empty root: holes, zeros. One-extent root: reads whatever the target block holds; `i_blocks` and bitmaps are not consulted. A root whose header was not written fails test 1 at iget. traced; block content `unobserved`.

### 12.7 Rules (INV-INLINE-001..005)
| Rule | Result |
|---|---|
| 001 flags both set | iget `-EFSCORRUPTED` (3 row 4); v7.0 and later only |
| 002 flag without feature | no test on read: the reader decides on the flag and `system.data`; feature bit used for DAX at mount (`super.c:4820`) and for creation (`ialloc.c:1310`) |
| 003 128-byte inode | `i_inline_off` stays 0 (3.2, 3 row 7); `INLINE_DATA_FL` set, `EXTENTS_FL` clear -> block-mapped: `ext4_ind_check_inode` over the extent-header words in `i_block` (10.1: layout-dependent, `unobserved`); same outcome for a large inode whose on-disk `i_extra_isize` is 0 (lead) |
| 004 `e_value_inum != 0` | iget: `check_xattrs` first (no `ea_inode` feature, bad inode number, zero size: `-EFSCORRUPTED`), then `ext4_find_inline_data_nolock` error `-EFSCORRUPTED` (3.2). Write: removing another in-inode xattr re-runs the lookup (`xattr.c:1762-1783`, only on removal, `!i->value`) and on error `ext4_warning_inode` "unable to update i_inline_off", the xattr operation returns the error (`goto out` with `ret`) |
| 005 `system.data` without the flag | read: `i_inline_off` set but `ext4_has_inline_data()` false -> non-inline read (no error). Write: `ext4_create_inline_data` finds an existing entry -> `EXT4_ERROR_INODE` "unexpected inline data xattr", `-EFSCORRUPTED` (`inline.c:305-309`), reached only if `ext4_prepare_inline_data` re-finds the entry as absent (`425-429`). Before v6.17 a `BUG_ON`: `unobserved` (tag not read) |

## 13. Inline directories

### 13.1 Path choice (`dir.c:46-57`, `130-168`; `namei.c:1167-1192`)
`ext4_readdir`: `is_dx_dir` = `dir_index` feature and (`EXT4_INDEX_FL` or `i_size >> blkbits == 1` or `ext4_has_inline_data`). True -> `ext4_dx_readdir` -> `ext4_htree_fill_tree`: **INDEX flag clear** -> hash setup and, for an inline directory, `ext4_inlinedir_to_tree`; **INDEX flag set** -> `dx_probe` (`namei.c:1193-1197`). False (feature off) -> `ext4_read_inline_dir` (`dir.c:162-168`). Lookup: `__ext4_find_entry` searches the inline data first and returns before any index code (`namei.c:1542-1550`). Add: `ext4_try_add_inline_entry` first (`2385-2393`). traced.

### 13.2 Readdir variants
| | `ext4_inlinedir_to_tree` (dir_index on, INDEX flag clear) | `ext4_read_inline_dir` (dir_index off) |
|---|---|---|
| buffer | `kmalloc(i_inline_size)`, `ext4_read_inline_data`: bytes 0..59 of `i_block` then the value, as one buffer | same |
| `.` | synthetic, inode = this inode | emitted at pos 0 |
| `..` | synthetic, inode = first 4 bytes; **skipped when it is 0** (`de->inode == 0 -> continue`, `1361`) | emitted with inode 0 (`dir_emit("..", parent_ino)`, `1496`) |
| entries | from offset 4, `de = buf + pos`; `ext4_check_dir_entry(buf, size = inline_size)` after `pos += rec_len` | from `ctx->pos - extra_offset` with the same size; header must fit (`1507`) |
| `inode == 0` | skipped | skipped (`1514`) |
| order | hash order (red-black tree) | stored order |
| on a bad entry | stops; returns the entries stored so far (`ret = count`) | `goto out` with `ret = 0` |
| size used | `i_inline_size` = 60 + value length; `i_size` is never read | same |
Both: the entry error is `ext4_error_file` (errors= applies) and the listing ends short, not an error return to the caller. The region boundary at offset 60 is invisible to the entry check (one buffer): an entry in the `i_block` part whose `rec_len` crosses 60 is not an "overrun". traced.

### 13.3 `__ext4_check_dir_entry` (`dir.c:79-128`), tests in order
`rlen < ext4_dir_rec_len(1)` (12; for fake `.`/`..`/csum entries the no-hash length); `rlen % 4`; `rlen < ext4_dir_rec_len(name_len)`; `next_offset > size` (overrun); `next_offset > size - rec_len(1) && next_offset != size` ("too close to block end"); `de->inode > s_inodes_count` ("inode out of bounds", `>` so equal passes); `next_offset == size && name == "."`. Failure -> `ext4_error_file` (file given) or `ext4_error_inode`, returns 1. `rlen` is read with `s_blocksize`. traced.

### 13.4 Size not a multiple of 4 or 61..71 (INLINE-6009, EXT4-GRD-INLINE-013)
- readdir: `size = 60 + value length`. An entry in the `i_block` part ending at offset 60 with `size` in 61..71: `next_offset (60) > size - 12 && 60 != size` -> "directory entry too close to block end": `ext4_error_file`, listing stops after `.` and `..`. With `size == 60` (empty value) or `size >= 72` this test passes for that entry. So in this reader readdir does report sizes 61..71 as an entry error (errors= applies); the record's "does not test the total size... lists as empty" holds for the listing but not for `not-detected`. traced for the entry layout described; entry layout of the built image `unobserved`.
- lookup: `ext4_find_inline_entry` searches `i_block + 4` (56 bytes) then the value region separately: `ext4_search_dir` loops `while (de < dlimit - 8)`, so a value region shorter than 9 bytes is not searched; no total-size test and no error (`namei.c:1456-1490`, `inline.c:1610-1671`). traced.
- `i_size` is never read by readdir or lookup (EXT4-GRD-INLINE-013 read: `not-detected`). traced.

### 13.5 Directory content rules
| Form | Result |
|---|---|
| empty (INLINE-010): parent in `i_block[0]`, one free entry | listing `.`, `..` (dx variant: `..` absent if parent is 0) |
| entries in 56-byte part (011) / in `system.data` part (012) | listed (hash or stored order); the value region starts at buffer offset 60 |
| deleted entry (013) | `inode == 0`: not listed (`ext4_match` returns false for `!de->inode`, `namei.c:1411`) |
| `metadata_csum` (015) | no dirent tail test on inline directories: neither readdir variant nor the search verifies a directory checksum; the inode checksum is checked at iget (3 row 2) |
| casefold (016) | iget refuses `CASEFOLD_FL` without the feature (`inode.c:5668-5673`); names hashed with `ext4fs_dirhash` (casefold aware) for the dx path; lookup uses `generic_ci_match` (`namei.c:1420-1447`) only with `CONFIG_UNICODE`; folding tables `unobserved` |
| entry bytes bad (INV-INLINE-009) | readdir: 13.2 (`ext4_error_file`, short listing). Lookup: `ext4_search_dir` on a name match runs `ext4_check_dir_entry`; `-EFSCORRUPTED`; `de_len <= 0` -> `-EFSCORRUPTED`. Conversion to a block directory (`ext4_convert_inline_data_nolock`) runs `ext4_check_all_de` over the data after the parent number first and fails `-EFSCORRUPTED` before changing anything (`inline.c:1124-1130`); delete path `ext4_delete_inline_entry` -> `ext4_generic_delete_entry`, `ext4_std_error` on error (`inline.c:1711-1723`). Rmdir: `empty_inline_dir`: `ext4_check_dir_entry` failure -> `ext4_error_inode` (inside the check) then `ext4_warning` "bad inline directory", returns false -> `-ENOTEMPTY` (`inline.c:1794-1805`, `namei.c:3172-3174`) |
| parent number 0 (EXT4-GRD-DIR-018) | rmdir: `empty_inline_dir` `ext4_warning` "no `..'" (warning only), false -> `-ENOTEMPTY`. readdir: 13.2 |
| `EXT4_INDEX_FL` on an inline directory (INV-INLINE-7003) | lookup: inline search first, flag irrelevant (`not-detected`). **readdir with `dir_index` on: `ext4_htree_fill_tree` takes the `dx_probe` branch because the flag is set** (`namei.c:1167`, `1195`); `dx_probe` calls `ext4_read_dirblock(dir, 0, INDEX)` whose first test `block >= i_size >> blkbits` is true for an inline `i_size` below one block: `ext4_error_inode` "Attempting to read directory block (0) that is past i_size", `-EFSCORRUPTED` (`namei.c:134-139`, `791-793`), returned by `ext4_readdir` (`err != ERR_BAD_DX_DIR`, `dir.c:147-150`). With `dir_index` off: `is_dx_dir` false, plain inline path, no error; with `dir_index` off and `metadata_csum`: iget refuses (3 row 6). Write: overflow converts to a block (`ext4_convert_inline_data_nolock`, `inline.c:1099-1191`, INDEX flag not cleared there) then `ext4_add_entry` goes to `ext4_dx_add_entry` (`namei.c:2395-2411`): `ERR_BAD_DX_DIR` -> `-EFSCORRUPTED` with `metadata_csum`, otherwise the flag is cleared and the add continues. traced up to `ext4_dx_add_entry`; its internals (`dx_probe` on the new block) `unobserved` |

### 13.6 `lost+found` as inline directory (INLINE-6010)
Case-insensitive grep of `s_lpf_ino|lost\+found|lpf` over `fs/ext4` (v7.3) finds `s_lpf_ino` only in the superblock structure (`ext4.h:1482`) and "lost+found" only in a `crypto.c` comment: the driver never reads the field nor looks the name up (traced by grep; code outside `fs/ext4`, e.g. generic VFS, not searched). Mount reads only the root inode (`super.c:5630-5642`). The inline directory itself reads as 13.2. e2fsck part not this reader's.

## 14. Fast-commit replay (INV-EXTENTS-010 mount row)
- Replay runs with `s_mount_state & EXT4_FC_REPLAY`: iget skips `ext4_ext_check_inode`/`ext4_ind_check_inode` (`inode.c:5585`) and the inode checksum test (5415); `ext4_es_cache_extent` returns at once (`extents_status.c:1034`). traced.
- `ext4_fc_replay_add_range` (`fast_commit.c:2129-2252`): `ext4_map_blocks` lookups; an unmapped range is inserted with `ext4_ext_insert_extent` with no validity test on the new extent (2185-2200). traced.
- `ext4_fc_set_bitmaps_and_counters` (`2317-2369`), called at the end of replay (`2592`, `2613`): for each modified inode (inline-data ones skipped) loops `ext4_map_blocks`; the first extent with an invalid physical range fails `__check_block_validity` (`ext4_error_inode`, errors= applies) and `ret < 0` -> `break` (2345-2347): the error value is dropped, the loop for that inode ends, replay and mount go on. The `ext4_error` can still panic or set the emergency read-only state per `errors=`. traced; whether a fast-commit area is present is the image's.

## 15. Past kernels
@v2.6.28 (`extents.c:302-341`, `539-608`): header test only (`magic`, `depth`, `eh_max == 0`, `> max`, `entries > max`; no zero-entry-index test, no entry/range/order/csum tests, no depth constant), run on the root and on each child at every `ext4_ext_find_extent`, `-EIO`. No `buffer_verified` shortcut, so a loop is caught by the depth test at each level. @v2.6.30 block map: `>= blocks_count` and `-EIO` (10.1). v2.6.31: `ext4_data_block_valid`. Inline+extents flags test: v7.0. Other tags not read: `unobserved`.

## 16. Not checked (used as stored, no test on the paths read)
| Field or relation | Where used | Pointer |
|---|---|---|
| `i_blocks` against owned blocks, metadata blocks, huge_file scaling | `stat`, quota; never the mapping | `inode.c:5479`, `6335-6365` |
| `i_size` against the mapped range (blocks past EOF; blocks mapped before EOF but absent are holes) | readers bound by `i_size` only | `readpage.c:129-135, 181-184` |
| extent end against the parent index range; index `ei_block` against a first extent below it | `binsearch_idx` picks the first index even for a smaller `block` | 4.2 (015), 5.2 |
| `eh_generation`, `ei_unused`, root slots beyond `eh_entries` | never read | 8.3 |
| cluster alignment of extents on bigalloc; one block mapped by two extents or two inodes | read path | 8.5, 8.6 |
| data pointers of a block map against other inodes' blocks and against metadata outside the system zone (or any metadata with `noblock_validity`) | `ext4_map_blocks` | section 9 |
| `eh_entries == 0` leaf below the root | node check passes; refused at lookup (4.2 007) | `extents.c:4307` |
| unwritten extent in a directory | read raw (7.2) | `inode.c:989-1006` |
| inline directory `i_size`; total inline size parity or multiple of 4 | readdir/lookup | 13.4 |
| in-inode xattr entries other than `system.data` (values may overlap each other; hashes) | `check_xattrs` tests names and each value against the area only | `xattr.c:223-282` |
| `system.data` presence for a flagged inode (flag alone) | 3.1 | |
| volume `inline_data` feature when an inode carries the flag | iget/readpage | `inode.c:5441-5557` |
| bad-block-list inode, other special inodes' mapping | not read here | |

## 17. Index: record ID -> section

| Record | Sections | Note |
|---|---|---|
| EXT4-VAL-BLOCKMAP-001 | 10.1, 10.2, 7.1 | |
| EXT4-VAL-BLOCKMAP-002, 003, 004, 005 | 10.2 step 1-3 | positions follow `ext4_block_to_path` offsets |
| EXT4-VAL-BLOCKMAP-004 | 10.2, 10.3 | holes; the debugfs-write remark is a writer fact, not covered |
| EXT4-VAL-BLOCKMAP-005 | 10.2 step 1, 3 | |
| EXT4-VAL-BLOCKMAP-006 | 10.3, 9 | |
| EXT4-VAL-BLOCKMAP-006 | 10.3, 9 | |
| EXT4-VAL-BLOCKMAP-002 | 10.3 | |
| EXT4-VAL-INODE-006 | 4 (tests 3-6), 6.2 | empty root |
| EXT4-EXTENTS-002 | 6.2, 4.1 | |
| EXT4-EXTENTS-003 | 4 (test 5 equality passes), 6.2 | |
| EXT4-VAL-EXTENT-002, 005, 006, 007 | 4.1, 5.2, 6.2 | |
| EXT4-VAL-EXTENT-005, 010 | 5.1, 5.2 | reader part only; the e2fsck statements are not this reader's |
| EXT4-EXTENTS-003, 012 | 4 | |
| EXT4-VAL-CSUM-001 | 4.3 | |
| EXT4-VAL-EXTENT-006, 016 | 4.1, 8.3, 9 | 48-bit block numbers (`ext4_extents.h:219-239`); need `64bit` for a block count above 2^32 |
| EXT4-VAL-EXTENT-008, 018 | 8.1 | |
| EXT4-VAL-EXTENT-009, 020, 021, 022, 024 | 6.3, 8.2, 7.1 | |
| a removed case, 026 | 5.2, 6.2 | reader part only (e2fsck statements not covered) |
| EXT4-VAL-EXTENT-012, 030 | 8.4 | |
| EXT4-BIGALLOC-001, 032 | 8.5 | |
| EXT4-VAL-SUPER-010 | 8.6 | |
| a removed case, 3251 | 6.5, 4 | |
| a removed case, 983 | 3 (row 3), 10.2 | iget of the leaked inode (`nlink 0`) is `-ESTALE` unless orphan cleanup passes it (3 row 3); no directory reaches it (`unobserved`: not traced over every lookup route; nfs handle route `ext4_iget(EXT4_IGET_HANDLE)` reaches row 3); the original reads through its map (10.2) with no cross-owner test (section 16) |
| a removed case, 611, 651 | 8.7, 3.1 | |
| EXT4-VAL-EXTENT-016 | 8.3 | |
| EXT4-VAL-EXTENT-014 | 4 (test 4) | writer-side statement (tree grows at 3 entries) not covered |
| EXT4-VAL-EXTENT-014 | 4.3 | |
| a removed case | 6.4 | |
| EXT4-VAL-EXTENT-015 | 4.1, 6.2 | |
| EXT4-VAL-INLINE-001, 002, 003, 004, 005 | 12.1-12.3 | |
| EXT4-VAL-INLINE-010, 009 | 12.3 | |
| EXT4-VAL-INLINE-004, 011, 012, 013, 015, 016 | 13.2, 13.5 | |
| EXT4-VAL-INLINE-001 | 12.5 | |
| EXT4-VAL-INLINE-006 | 12.4 | |
| EXT4-VAL-INLINE-007 | 12.3 | |
| EXT4-VAL-EXTENT-021 | 12.6 | |
| EXT4-VAL-INLINE-008 | 13.4 | the traced layout contradicts "not-detected" for readdir |
| EXT4-VAL-INLINE-005 | 13.6 | partly `unobserved` |
| EXT4-VAL-INLINE-009 | 12.1, 12.3 | |
| EXT4-VAL-BLOCKMAP-010 .. 007 | 10.2 step 4, 10.3, 7.1 | |
| EXT4-VAL-EXTENT-018, 009, 010, 011 | 6.2, 7.1 | |
| a removed case | 7.1, 10.3 | SEEK_DATA/SEEK_HOLE `unobserved` |
| EXT4-VAL-EXTENT-003 | 6.2 | |
| EXT4-BIGALLOC-001 | 8.5 | |
| EXT4-GRD-BLOCKMAP-015, EXT4-GRD-BLOCKMAP-016 | 10.1, 10.2, 10.3, 9, 11.1 | six outcomes of the record: iget, indirect entry, key, mapped run, truncate/unlink, free |
| EXT4-INV-BLOCKMAP-002 | 10.1, 10.2 step 5, 10.3 | write row (allocation refusal `indirect.c:602-606`): `-EFSCORRUPTED` via `EXT4_ERROR_INODE`, only on the create branch after `err != -EIO`; traced at that line only |
| EXT4-GRD-BLOCKMAP-017 | 10.3, 16 | write row `unobserved` (`inode.c:4762` store path not traced) |
| EXT4-GRD-BLOCKMAP-017 | 10.3, 11.1 | |
| EXT4-CHK-EXTENT-022 .. 002 | 4, 4.2 | |
| EXT4-GRD-EXTENT-023 | 4.2, 5.1, 11.2 | write rows: map/create path meets 5.1; truncate/unlink do not (11.2) |
| EXT4-GRD-EXTENT-024, 005, 006, 007, 008, 009 | 4, 4.2 | 007: refusal is at the lookup, not at the node check |
| EXT4-GRD-EXTENT-030, EXT4-GRD-EXTENT-031, EXT4-GRD-EXTENT-032 | 4.1, 9, 14 | |
| EXT4-GRD-EXTENT-033 | 4.1, 9 | |
| EXT4-INV-EXTENTS-012, 014 | 4.1, 4.2 | |
| EXT4-INV-EXTENTS-014 | 4.2, 5.2 | |
| EXT4-CHK-EXTENT-034 | 4.3 | |
| EXT4-VAL-EXTENT-035 | 7.2 | |
| EXT4-INV-EXTENTS-017 | 7.2 | |
| EXT4-VAL-GROUP-034 | 3 (row 9), 3.1 | variant (b): iget fails on test 1 of section 4 |
| EXT4-GRD-EXTENT-036 | 4.2, 5.3 | |
| EXT4-VAL-EXTENT-037 | 4 (test 4), 4.3 | |
| EXT4-INV-EXTENTS-021 | 5.1, 11.2 | |
| EXT4-INV-EXTENTS-022 | 6.3, 16 | |
| EXT4-INV-EXTENTS-023 | 2 (mount rows), 5.1, 9 | journal inode read at mount through `ext4_iget(SPECIAL)` and again by `ext4_protect_reserved_inode` and `ext4_journal_bmap`; depth 5 accepted at every block size; depth 6 would refuse the system-zone setup and so the mount |
| EXT4-INV-INLINE-001 | 3 (row 4), 12.7 | |
| EXT4-VAL-INLINE-012 | 12.7 | |
| EXT4-INV-INLINE-003 | 3.2, 12.7 | |
| EXT4-INV-INLINE-004 | 3.2, 12.7 | |
| EXT4-INV-INLINE-005 | 12.7 | |
| EXT4-GRD-DIR-018 | 13.5 | |
| EXT4-GRD-INLINE-013 | 13.4 | |
| EXT4-VAL-DIR-023 | 13.2, 13.3, 13.5 | |
| EXT4-INV-INLINE-009 | 13.1, 13.5 | the traced readdir differs from the record's "never reach the index code" |

Records not settled by the code read: none is `not covered` as a whole; parts marked `unobserved` above (block-layer behaviour for a pointer equal to `blocks_count`, page size, kernel config, buffer-cache state, image geometry, tags other than v7.3/v2.6.28/v2.6.30/v2.6.31/v6.12/v7.0).
