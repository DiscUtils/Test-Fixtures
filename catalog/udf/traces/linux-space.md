# Trace: linux v7.3 fs/udf, area space (reader)

Pointers are `linux:fs/udf/<file>:<line> <symbol>` (tag v7.3). ro = read-only mount; RW_INCOMPAT = `UDF_FLAG_RW_INCOMPAT`. A read-only mount reads the LVID (and its free-space table) at mount and, on statfs only, the bitmap or table; it never allocates, so the allocation paths below matter only for a read-write mount.

## check: LVID location and choice (udf_load_logicalvolint)
- Entered from `udf_load_logicalvol` when `integritySeqExt.extLength` is non-zero (super.c:1594-1595, see trace linux-partition). Loop up to UDF_MAX_LVID_NESTING = 1000 indirections (super.c:82, 1638).
- Within one extent the reader walks consecutive blocks while `loc.extLength > 0` and each block reads as a tagged block (`udf_read_tagged`); a block whose ident is not TAG_IDENT_LVID stops the walk; the last LVID read is `final_bh` (super.c:1640-1653). The extent length is decremented by one block size per block.
- No LVID found in the extent (`final_bh` NULL): return, `s_lvid_bh` keeps its previous value (super.c:1655-1656).
- `udf_lvid_valid` (super.c:1613-1625): invalid if `numOfPartitions >= blocksize`, `lengthOfImpUse >= blocksize`, or `sizeof(LVID) + lengthOfImpUse + 2*numOfPartitions*4 > blocksize`. Invalid: warn "Corrupted LVID ... ignoring", the previous `s_lvid_bh` stays (super.c:1659-1667); the chain still follows `nextIntegrityExt`.
- Valid: replaces `s_lvid_bh` (super.c:1660-1661). Then `nextIntegrityExt.extLength == 0` ends the chain, else continue with that extent (super.c:1669-1672). The last valid LVID of the chain wins; integrityType (open/close) is not consulted here.
- More than 1000 indirections: warn, drop `s_lvid_bh` to NULL (super.c:1675-1678).
- Tag CRC and checksum checks happen inside `udf_read_tagged`: unobserved in this unit (see trace linux-partition or tag reading).

## check: missing LVID (udf_load_logicalvol tail)
- `s_lvid_bh == NULL` after loading: ro mount sets RW_INCOMPAT and mounts; rw mount -EACCES "Damaged or missing LVID, forcing readonly mount" (super.c:1598-1606). The comment gives the reason: unique IDs cannot be generated without an LVID.
- Other effects of a NULL `s_lvid_bh`: `udf_sb_lvidiu` returns NULL (super.c:115-116), so statfs `f_files` omits numFiles+numDirs (super.c:2445-2447); `udf_count_free` skips the LVID table (super.c:2550); `lvid_get_unique_id` returns 0 (super.c:2154-2156); `udf_add_free_space` returns (balloc.c:112-113).

## check: LVID revision and implementation use (udf_fill_super, udf_sb_lvidiu)
- `udf_sb_lvidiu` places the implementation use after `lvid + 1` plus `numOfPartitions * 2 * 4` bytes, i.e. after the freeSpaceTable and sizeTable arrays (super.c:109-123).
- `minUDFReadRev`/`minUDFWriteRev` from it are read at mount (super.c:2252-2263); the gates on them (read rev > 0x0260 refuses; write rev > 0x0201 RW_INCOMPAT or -EACCES) are in trace linux-partition (super.c:2262-2276). A NULL lvidiu with an LVID present: branch at super.c:2258, outcome not read (unobserved).

## check: LVID open and close on mount (udf_open_lvid, udf_close_lvid)
- Only for a rw mount: `if (!sb_rdonly(sb)) udf_open_lvid` (super.c:2315-2318). A ro mount does not modify the LVID.
- `udf_open_lvid`: sets impl ident suffix to UDF_OS_CLASS_UNIX / UDF_OS_ID_LINUX; integrityType CLOSE becomes OPEN; `udf_finalize_lvid` rewrites recordingDateAndTime, descCRC (over `descCRCLength`), tagChecksum (super.c:2081-2105, 2069-2078).
- `udf_close_lvid` (called at super.c:678, 2345, 2396): raises maxUDFWriteRev to UDF_MAX_WRITE_VERSION, and minUDFReadRev and minUDFWriteRev to `s_udfrev` when lower (2128-2133); the integrityType close is at 2135 (its condition line was not read: unobserved).
- LVID writeback when `s_lvid_dirty` (super.c:2409-2421, sync path).

## check: unique ID (lvid_get_unique_id, udf_new_inode)
- Source of the counter: `logicalVolContentsUse` of the LVID read as a `logicalVolHeaderDesc`, field `uniqueID` (le64) (super.c:2158-2162).
- Returns the current value, stores value+1; if the low 32 bits of the incremented value are zero, 16 is added (skips 0..15 in each 2^32 range) (super.c:2162-2165). It then calls `udf_updated_lvid`, which marks dirty and warns once if the LVID is not OPEN (udfdecl.h:116-125). No LVID: returns 0 (super.c:2154-2156).
- Used only on creation: `udf_new_inode` sets `iinfo->i_unique = lvid_get_unique_id(sb)` and `i_generation` (ialloc.c:76-77) after `udf_new_block` succeeds (ialloc.c:67-74). Existing inodes keep the uniqueID of their File Entry; a ro mount never calls it. Whether the reader checks a File Entry's uniqueID against the LVID counter: not seen in the code read (unobserved).
- How `i_unique` is written into the File Entry: unobserved (see trace linux-file).

## check: partition allocation info for space (udf_fill_partdesc_info)
- Skipped entirely when RW_INCOMPAT is set (super.c:1151-1152): then no bitmap or table is loaded and `s_partition_flags` has neither UNALLOC flag. A ro mount of an ordinary volume is not RW_INCOMPAT unless `check_partition_desc` forced it (conditions in trace linux-partition, super.c:1060-1106), so it loads the allocation info too.
- `phd` = `partitionContentsUse` as `partitionHeaderDesc` (super.c:1154). `unallocSpaceTable.extLength != 0`: `udf_iget_special` at (extPosition, partition index); an error is returned and the open fails (super.c:1155-1170); flag UNALLOC_TABLE (0x0002, udf_sb.h:39) set.
- `unallocSpaceBitmap.extLength != 0`: `udf_sb_alloc_bitmap`, `s_extPosition` = bitmap `extPosition`, flag UNALLOC_BITMAP (0x0001, udf_sb.h:38); `partitionLength + (sizeof(spaceBitmapDesc) << 3)` overflowing u32 -> -EFSCORRUPTED (super.c:1175-1190). The bitmap is not read here, and `extLength` is used only as the non-zero test; the size comes from `numOfBytes` of the descriptor (super.c:2482). The size of `spaceBitmapDesc` is unobserved (header not read).
- Both table and bitmap present: `check_partition_desc` forces ro (linux-partition); with a ro mount both are loaded here.
- Freed space table or bitmap: never loaded by this function (no reference in super.c:1154-1195); presence forces ro (super.c:1090-1091).

## check: free space counting (udf_statfs, udf_count_free)
- statfs: `f_blocks = s_partmaps[s_partition].s_partition_len`; `f_bfree = udf_count_free`; `f_bavail = f_bfree`; `f_files = numFiles + numDirs (if lvidiu) + f_bfree`; `f_ffree = f_bfree` (super.c:2436-2448). Mount does not read the bitmap or table; only statfs does.
- `udf_count_free` (super.c:2531-2577), in order:
  1. Metadata map: `part` is replaced by the map's `s_phys_partition_ref`; virtual map (VAT, 1.50 or 2.00): return 0 at once (2539-2548). `ptype` is read from the original index, `map` below is indexed by the replaced `part`.
  2. LVID free space: if `s_lvid_bh` and `numOfPartitions > part`, take `freeSpaceTable[part]`; the value 0xFFFFFFFF (unknown) becomes 0 (2550-2559). If non-zero it is returned and nothing else is read, even if it contradicts the bitmap (2562-2563). It is not checked against `partitionLength`.
  3. Else, if UNALLOC_BITMAP: `udf_count_free_bitmap`; a non-zero count is returned (2565-2571).
  4. Else, if UNALLOC_TABLE: `udf_count_free_table`, its result is returned (2573-2577).
- `udf_count_free_bitmap` (super.c:2455-2506): reads block 0 of the bitmap at (`s_extPosition`, `s_partition`) via `udf_read_ptagged`; read failure, or ident not TAG_IDENT_SBD: `udf_err "udf_count_free failed"` and returns 0 (2470-2479). The byte count is `numOfBytes` of the SBD (2482), not `numOfBits`, not the partition length. Counts set bits (`bitmap_weight`; a set bit is a free block) over those bytes: first block from offset `sizeof(spaceBitmapDesc)` for `min(bytes, blocksize - index)` bytes, further blocks (`++block`) from offset 0 (2483-2502). A later block read failure returns the count so far (2495-2498). Padding bits past `numOfBits` are counted if set (no use of numOfBits in this function). Block addresses use `s_partition`, the root partition, even when the count was redirected to a physical partition for a metadata map (2469, 2493). The numeric value of TAG_IDENT_SBD: unobserved.
- `udf_count_free_table` (super.c:2508-2529): under `s_alloc_mutex`, walks the allocation descriptors of the space entry from offset `sizeof(unallocSpaceEntry)` (`udf_next_aext`) and sums `elen >> blocksize_bits` for each; extent type is not tested. Whether `udf_next_aext` strips the type bits from `elen`: unobserved.
- The count is `unsigned int`; no clamp to the partition length.

## check: bitmap integrity on read (read_block_bitmap, load_block_bitmap)
- These run on allocation and free paths of a rw mount, not on ro mount or statfs.
- `load_block_bitmap`: `block_group >= s_nr_groups` -> -EFSCORRUPTED; a cached `ERR_PTR` from an earlier failed check is returned again (balloc.c:84-98). Where `s_nr_groups` is set: unobserved (`udf_sb_alloc_bitmap` not read).
- `read_block_bitmap` (balloc.c:31-75): block read at (`s_extPosition`, `s_partition`) + `block`; failure -EIO (43-46). Consistency check: for group 0, `off = sizeof(spaceBitmapDesc) << 3`, `count = min(blocksize*8 - off, s_nr_groups)`; for later groups, return 0 unchecked if `bitmap_nr > (s_nr_groups >> (blocksize_bits+3)) + 2`, else `off = 0` and count is the remaining bits capped at `blocksize*8` (49-65). A bit that tests set within `count` marks that group `ERR_PTR(-EFSCORRUPTED)` and returns -EFSCORRUPTED (67-73). What `s_nr_groups` counts and so which bit positions are tested: unobserved.
- `udf_bitmap_free_blocks` (balloc.c:120-173): freeing sets the bit; a bit already set gives only a debug message (157-161); `udf_add_free_space` adds `count` to `freeSpaceTable[partition]` of the LVID (107-118) and marks the LVID dirty.

## check: allocation by table and bitmap (rw mount only)
- Entry points: `udf_free_blocks` (balloc.c:664), `udf_prealloc_blocks` (696), `udf_new_block` (722); bitmap versions at 120, 175, 223; table versions at 361, 493, 562. Branches inside `udf_bitmap_new_block`, the `udf_table_*` functions and the wrappers were not read: unobserved. A ro mount does not reach them.
- `udf_bitmap_prealloc_blocks`: `first_block >= part_len` exits (balloc.c:188-190); the rest is unobserved.
- Decrement of `freeSpaceTable` on allocation: unobserved.

## check: what a read-only mount reads of the space structures
- At mount: the LVID chain (super.c:1594-1679); the PD's `partitionContentsUse` allocation extents; and, unless RW_INCOMPAT, the unalloc space entry inode via `udf_iget_special` (a read of that inode; an invalid inode fails the open, super.c:1155-1170), or only the recorded bitmap position (1175-1182, no read of the bitmap).
- At statfs: LVID `freeSpaceTable[part]` and `numFiles`/`numDirs`, then if needed the bitmap or table (super.c:2428-2577).
- Not read at ro mount: the bitmap blocks, `uniqueID`, `sizeTable`, freed-space structures. `integrityType` is only written in `udf_open_lvid`/`udf_close_lvid` in the lines seen (super.c:2098, 2135); a full search for other uses was not made: unobserved.
- Compile-time or mount-option switches in the space code read: none found.
