# Trace: kernel space-allocating writer (linux v7.3, fs/xfs)

Pointers: `linux:fs/xfs/<path>:<line> <symbol>`. `unobserved` = only a run can show it, or the code was not read.
Defaults assume the standard build host (rules.md section 4: `CONFIG_XFS_DEBUG` off) and no special mount option. Worked numbers assume 4096-byte blocks.

## op: errortag knobs on the build host
- `XFS_TEST_ERROR` is a constant `false` unless the kernel is built with DEBUG (linux:fs/xfs/xfs_error.h:54 XFS_TEST_ERROR). The errortags (FREE_EXTENT 22, RMAP_FINISH_ONE 23, REFCOUNT_CONTINUE_UPDATE 24, REFCOUNT_FINISH_ONE 25, BMAP_FINISH_ONE 26; linux:fs/xfs/libxfs/xfs_errortag.h:45-49) cannot be armed on the standard host.
- Wrongly assumed: "stop between intent and done with an errortag". Only `shutdown`/crash routes work there.

## op: buffered write, delayed allocation
- Path: `xfs_file_buffered_write` (linux:fs/xfs/xfs_file.c:1024) → `xfs_buffered_write_iomap_begin` → `xfs_bmapi_reserve_delalloc`.
- `if (xfs_get_extsz_hint(ip))` the write takes the direct-write mapping path instead: real unwritten extents at write time, no delalloc (linux:fs/xfs/xfs_iomap.c:1816 xfs_buffered_write_iomap_begin). `if (xfs_is_zoned_inode(ip))` the zoned path is used (xfs_iomap.c:1812).
- Delalloc is in-core only. `alen = min(len + prealloc, XFS_MAX_BMBT_EXTLEN)`, clipped at the next extent (linux:fs/xfs/xfs_iomap.c:1492 xfs_bmapi_reserve_delalloc). One iteration maps at most 1024 pages in a hole (linux:fs/xfs/xfs_iomap.c:~2000 xfs_buffered_write_iomap_begin).
- ENOSPC/EDQUOT on reservation: retry without preallocation (linux:fs/xfs/xfs_iomap.c:1578-1586); the whole write then retries once after flushing inodes and a sync eofblocks/cowblocks scan (linux:fs/xfs/xfs_file.c:1056-1078 xfs_file_buffered_write).
- Writeback converts the WHOLE delalloc extent from its own start, not just the dirty range (linux:fs/xfs/libxfs/xfs_bmap.c:4353 xfs_bmapi_convert_one_delalloc; call at linux:fs/xfs/xfs_aops.c:284 xfs_map_blocks), as an UNWRITTEN extent (`bma.flags = XFS_BMAPI_PREALLOC`). Only completed written ranges are converted to normal (linux:fs/xfs/xfs_ioend.c:104 → xfs_iomap_write_unwritten, linux:fs/xfs/xfs_iomap.c:613).
- Result: a delalloc range with never-written blocks stays partly unwritten on disk; blocks written and flushed give normal extents, merged when adjacent in file and disk (xfs_bmap.c:1437 xfs_bmap_add_extent_delay_real).
- Wrongly assumed: every unwritten extent comes from fallocate; a gap in a write pattern is always a hole (see next section).

## op: speculative preallocation (when, how much)
- Condition: `if (eof && offset + count > XFS_ISIZE(ip))` (no data extent at or after the offset and the write extends the file) (linux:fs/xfs/xfs_iomap.c:2024 xfs_buffered_write_iomap_begin). Writes inside i_size or before an existing extent never preallocate.
- Default (no `allocsize`): `xfs_iomap_prealloc_size` (linux:fs/xfs/xfs_iomap.c:479):
  - `XFS_ISIZE < allocsize_blocks` → 0 (xfs_iomap.c:504). Default allocsize is 64 KiB, `m_allocsize_log = 16` (linux:fs/xfs/xfs_super.c:2319; raised to at least the block size, linux:fs/xfs/xfs_mount.c:933-935).
  - `ISIZE < sunit`, no previous extent, or previous extent ends before the offset (write after a hole) → allocsize_blocks (16 blocks) (xfs_iomap.c:510-514).
  - Else `plen` = length of the run of contiguous previous extents; size = 2*plen; `if > XFS_MAX_BMBT_EXTLEN` use offset in blocks; low-space throttle shift 2..6 when free space is under 5..1 % of dblocks (xfs_iomap.c:449-470, xfs_mount.c:389-395); quota throttle; rounddown to a power of two; cap XFS_MAX_BMBT_EXTLEN (2^21-1); `while size >= freesp: size >>= 4`; floor allocsize_blocks (xfs_iomap.c:517-609).
- `allocsize=` given: fixed `m_allocsize_blocks`, and the small-file exception is skipped (xfs_iomap.c:2029). Valid log range XFS_MIN_IO_LOG..XFS_MAX_IO_LOG (xfs_super.c:1675-1679).
- End: `p_end = block(rounddown(offset+count-1, allocsize)) + prealloc`, then rounded up to sunit/swidth (`swalloc`) when ISIZE >= that unit, capped at s_maxbytes; only `p_end - end_fsb` is added (xfs_iomap.c:2038-2053; xfs_eof_alignment 201). With `allocsize=4k` the addition is 0 for 4 KiB blocks: the way to switch preallocation off.
- Extending a write past EOF first zeroes [old EOF, pos) (linux:fs/xfs/xfs_file.c:372 xfs_file_write_zero_eof). `if (isnullstartblock(..) && offset_fsb >= eof_fsb) goto convert_delay`: a post-EOF delalloc extent met by zeroing is converted to a real unwritten extent right then (xfs_iomap.c:1932-1935 and convert_delay at 2085). Holes are skipped by zeroing; truncate-up uses the same zero range (linux:fs/xfs/xfs_iops.c:993).
- Consequence (from the code; the exact records are unobserved): appending writes "one block at every second block" on a file past 64 KiB with default mount do NOT leave holes. The preallocation covers the gap blocks, which end up unwritten: records alternate normal/unwritten (about twice the intended count), di_nblocks is larger. To keep holes: `truncate` the file to its final size first (then no write extends EOF), write in descending offset order, or mount `allocsize=4k`. Same for "write, jump far forward, write": post-EOF preallocation left by the first run remains as an unwritten extent in the gap.

## op: trim of post-EOF blocks
- Last-close: `xfs_file_release` trims only `if` the file was opened for write, has links, is not APPEND, is not zoned, and `XFS_EOFBLOCKS_RELEASED` is not yet set (linux:fs/xfs/xfs_file.c:1815-1888). So only the FIRST close trims; repeated open/write/close keeps later preallocations.
- `xfs_can_free_eofblocks`: regular file, extents read, something past EOF or delalloc; `XFS_DIFLAG_PREALLOC` without delalloc → no (linux:fs/xfs/xfs_bmap_util.c:503-570). `xfs_free_eofblocks` with PREALLOC or APPEND punches delalloc only, real preallocated extents stay (xfs_bmap_util.c:~610-625); else truncates the data fork to ISIZE.
- Also: inactivation at eviction (linux:fs/xfs/xfs_inode.c:1438), background blockgc every `speculative_prealloc_lifetime` seconds, default 300 (linux:fs/xfs/xfs_globals.c:28; dirty files skipped unless sync, xfs_icache.c:~1243), ENOSPC/EDQUOT scan.
- `fsync` does not trim. A crash image can keep unwritten extents past EOF (allocated by writeback) though a clean unmount would have trimmed them; unobserved which.
- Truncate-down sets `XFS_ITRUNCATED`, removes post-EOF blocks and, on the next close, clears EOFBLOCKS_RELEASED and flushes delalloc (xfs_iops.c:1095-1109; xfs_file.c:1836-1842). Truncate does not write the data fork unless blocks exist.

## op: mount:allocsize, swalloc, sunit/swidth effects on allocation
- `stripe_align = swidth if swalloc else dalign` (linux:fs/xfs/libxfs/xfs_bmap.c:3287 xfs_bmap_compute_alignments). Used for EOF allocations (xfs_bmap_btalloc_at_eof, 3407): exact-block next to the previous extent first, then stripe-aligned, then unaligned.

## op: direct I/O write
- Alignment: position and length aligned to the logical sector, else EINVAL; sub-block → unaligned path (linux:fs/xfs/xfs_file.c:960 xfs_file_dio_write). Unaligned on a reflink/COW inode returns -ENOTBLK (buffered fallback) (xfs_file.c:~915).
- Allocation: `xfs_direct_write_iomap_begin` → `xfs_iomap_write_direct` with XFS_BMAPI_PREALLOC: unwritten, converted at completion (linux:fs/xfs/xfs_iomap.c:268-362; xfs_file.c:668-672). No speculative preallocation; past EOF the end is rounded only to extsize/stripe unit (`xfs_iomap_eof_align_last_fsb`, xfs_iomap.c:233-265). Length per call at most 1024 pages (xfs_iomap.c:~1003).
- Wrongly assumed: O_DIRECT appends get buffered-style post-EOF blocks.

## op: fallocate preallocate (falloc, falloc -k)
- `xfs_falloc_allocate_range` → `xfs_alloc_file_space(PREALLOC)`: holes get unwritten extents; sets `XFS_DIFLAG_PREALLOC` in di_flags (linux:fs/xfs/xfs_bmap_util.c:~770; xfs_file.c:1511). Without KEEP_SIZE and `offset+len > size` di_size grows (xfs_file.c:1232 xfs_falloc_setsize). Zoned or always-COW: -EOPNOTSUPP.
- Range rounded out to whole blocks (and to extsize). Each mapping at most XFS_MAX_BMBT_EXTLEN; the loop repeats, so one huge request gives records of 2^21-1 then the rest. `-ENOSR` loops.
- falloc does not flush dirty pages first: an earlier un-synced pwrite is still delalloc and is allocated later, possibly elsewhere (record count unobserved).
- Over an existing delalloc range the blocks become unwritten; over written blocks nothing changes (xfs_bmap.c:3997 xfs_bmapi_convert_unwritten).
- PREALLOC flag stops later close-trim of real extents (see trim section). Wrongly assumed: falloc leaves di_flags zero.

## op: fallocate punch, zero, collapse, insert, unshare, write-zeroes
- Punch: whole blocks unmapped (rt extents rounded inward), edges zeroed; flushes first (linux:fs/xfs/xfs_bmap_util.c:871-940).
- Zero range: punch then prealloc (unwritten), not in-place conversion (linux:fs/xfs/xfs_file.c:1447-1483); DEBUG errortag can force real zeroing.
- Collapse/insert need alignment (`xfs_is_falloc_aligned`); collapse must end before EOF, insert must start before EOF (xfs_file.c:1248-1330).
- Unshare: `xfs_reflink_unshare` then prealloc (xfs_file.c:1485-1508). Write-zeroes needs device unmap-zeroes support and no bigrtalloc (xfs_file.c:1361-1384).

## op: extent size hint (extsize, rtinherit hint)
- `xfs_get_extsz_hint`: di_extsize when `XFS_DIFLAG_EXTSIZE` and not always-COW; else sb_rextsize for rt files with rextsize > 1 (linux:fs/xfs/libxfs/xfs_bmap.c:6221-6238).
- Effect: no delalloc; offset and length rounded to the hint (`xfs_bmap_extsize_align`, xfs_bmap.c:2815-2985), clipped by neighbours; extents unwritten; start block aligned only with XFS_BMAPI_EXTSZALIGN (xfs_bmap.c:3302-3320). Writes of a few blocks leave unwritten padding before and after.
- Rt: an allocation failing with alignment retries without it (linux:fs/xfs/xfs_rtalloc.c:2185-2210).

## op: CoW write and cowextsize
- `xfs_get_cowextsz_hint` = max(di_cowextsize, extsize hint; rt: di_extsize), default 32 blocks (linux:fs/xfs/libxfs/xfs_bmap.c:6244-6264; `XFS_DEFAULT_COWEXTSZ_HINT`, linux:fs/xfs/xfs_inode.h:641).
- Buffered overwrite of a shared range: delalloc in the in-core CoW fork from the write offset to the end of the shared extent, rounded to cowextsize when no speculative prealloc applies (linux:fs/xfs/xfs_iomap.c:~1975-1990, 1507-1520). Unshared neighbours inside the hint range are therefore CoWed too.
- Writeback: CoW delalloc converted to unwritten real extent plus refcount "CoW staging" record (domain flag bit 31, refcount 1) and OWN_COW rmap via `xfs_refcount_alloc_cow_extent` (linux:fs/xfs/libxfs/xfs_bmap.c:4459; hole allocation path 4282). Before IO the range is turned normal in-core (xfs_reflink.c:336, call linux:fs/xfs/xfs_aops.c:369). The CoW fork itself never reaches disk; the on-disk trace is the staging record.
- Direct I/O CoW: `xfs_reflink_fill_cow_hole` allocates unwritten CoW-fork extents, resv rounded to cowextsize (linux:fs/xfs/xfs_reflink.c:432-510).
- IO completion: `xfs_reflink_end_cow` remaps written CoW extents one transaction per extent: unmap old data extent + refcount decrease, free staging record, map new extent (linux:fs/xfs/xfs_reflink.c:825-1028; xfs_ioend.c:103). Unused preallocated CoW blocks stay unwritten in the CoW fork.
- Leftover CoW blocks: freed at inactivation/blockgc (not for files open for write; linux:fs/xfs/xfs_icache.c:1348-1382) and on a dirty-log mount by `xfs_reflink_recover_cow` (xfs_reflink.c:1102).
- Wrongly assumed: a clean unmount leaves a staging record (it is normally removed; only a crash keeps it).

## op: reflink (clone, dedupe) and the inode flag
- Sets `XFS_DIFLAG2_REFLINK` on source and destination in one transaction, and inits CoW forks (linux:fs/xfs/xfs_reflink.c:1211-1263). The flag stays until truncate/unshare finds no shared extents (`xfs_reflink_clear_inode_flag`, xfs_reflink.c:1824-1855).
- Destination cowextsize copied only when the whole source maps to the whole destination from offset 0, source has the flag and destination not (linux:fs/xfs/xfs_file.c:1747-1757; xfs_reflink.c:1294-1297).
- Refuses in an AG/filesystem critically short of rmap or metadata reserve when rmapbt is on (xfs_reflink.c:1318-1345). Remap skips when both sides are unwritten (xfs_reflink.c:1442-1444). The partial EOF block is shared only if it becomes the destination EOF (xfs_reflink.c:1688 xfs_reflink_remap_prep).
- Refcount: shared record created with refcount 2 (`1 + adj`), records below 2 are removed, pinned at `XFS_REFC_REFCOUNT_MAX` (~0U) once reached (linux:fs/xfs/libxfs/xfs_refcount.c:896-898, ~1190-1200); adjacent same-count records merge unless the length would reach XFS_REFC_LEN_MAX (xfs_refcount.c:941-1010, 1020; xfs_format.h:1813-1814).
- Refcount btree blocks come from free space near the refcount root with the METADATA reservation, not from the AGFL; agf_refcount_blocks counts them (linux:fs/xfs/libxfs/xfs_refcount_btree.c:57-112).

## op: data/attr fork extents to btree and back
- `xfs_bmap_needs_btree`: not CoW fork, format EXTENTS and `if_nextents > XFS_IFORK_MAXEXT` (linux:fs/xfs/libxfs/xfs_bmap.c:134-141). MAXEXT is fork bytes / 16, so it depends on di_forkoff.
- `xfs_bmap_extents_to_btree` makes a level-1 root in the inode plus one leaf block holding all records (delalloc records are not copied); leaf block allocated near the inode (xfs_bmap.c:628-720). di_nblocks and quota count it.
- Back: `xfs_bmap_wants_extents`: BTREE and `if_nextents <= MAXEXT` (xfs_bmap.c:146-152), applied after unmaps and remaps (`xfs_bunmapi`, xfs_bmap.c:5428-5440; btree_to_extents 560-625; needs root numrecs 1). Truncate/punch therefore returns a fork to extents format when the records fit; leaves merge first. So a btree-format fork with fewer records than fit cannot be produced by truncation (only an edit).
- Further bmbt blocks: start_ag near the previous block, falling back to any AG with TRANS_LOWMODE (linux:fs/xfs/libxfs/xfs_bmap_btree.c:208-260).

## op: btree insert, split and join (bnobt, cntbt, rmapbt, refcountbt, bmbt)
- Full block order: root-in-inode grows (`xfs_btree_new_iroot`) else rshift to right sibling, then lshift to left, then split (linux:fs/xfs/libxfs/xfs_btree.c:3437-3498 xfs_btree_make_block_unfull). So full leaves do not split while a sibling has room.
- Split: `rrecs = lrecs/2`, +1 if lrecs odd and insert position <= rrecs+1; rest stays left (xfs_btree.c:2865-2875 __xfs_btree_split). A new root level is added when the old root splits (xfs_btree.c:3310).
- bnobt/cntbt blocks come from the AGFL and are returned to it (`agf_btreeblks` changes; freed blocks marked busy) (linux:fs/xfs/libxfs/xfs_alloc_btree.c:68-113). rmapbt same, plus `agf_rmap_blocks` and RMAPBT reservation (xfs_rmap_btree.c:83-143). refcountbt see reflink.
- Stale content of freed tree blocks and of merged blocks remains; exact record placement after deletes is history-dependent (unobserved).

## op: AG free-space allocation choice
- Data blocks: start at the inode's AG; `xfs_bmap_adjacent` prefers the block after the previous extent (linux:fs/xfs/libxfs/xfs_bmap.c:3016-3040, 3589). `xfs_bmap_btalloc_select_lengths` walks AGs from there until one has a free extent >= the request, else takes the longest seen as minlen (xfs_bmap.c:3172-3232). Then start_ag; then minlen 1 over all AGs; then first_ag from AG 0 and LOWMODE (xfs_bmap.c:3510-3530).
- Request capped to `m_ag_max_usable` = agblocks minus headers, AGFL reserve and roots (xfs_bmap.c:~3652; linux:fs/xfs/libxfs/xfs_alloc.c:135-152).
- `inode32` mounts rotate the AG for a file's first block (`agfrotor`, xfs_alloc.c:3826-3850). Directory inodes rotate AGs (`m_agirotor`); other inodes start in the parent's AG (linux:fs/xfs/libxfs/xfs_ialloc.c:1855-1877): files in one directory and their data tend to one AG.
- Exact block choice inside an AG (cntbt best fit, locality near the hint: `xfs_alloc_ag_vextent_near`/`_size`, xfs_alloc.c:1674, 1790) is history-dependent; placement is unobserved. Phase 2 must check with xfs_db.
- A free merges with both neighbours in bnobt/cntbt (xfs_alloc.c:2039 xfs_free_ag_extent). Recently freed (busy) extents are skipped or force a log flush (xfs_alloc.c:1877).

## op: AGFL refill, shrink and stale slots
- Before each allocation or free in an AG `xfs_alloc_fix_freelist` sets the list to `need = (min(bnolvl+1,max)*2-2) + (cntlvl same) [+ rmap same]` (linux:fs/xfs/libxfs/xfs_alloc.c:2445-2486): 4 at level 1 without rmapbt, 6 with.
- `while flcount > need`: take from the head and defer-free the block (xfs_alloc.c:2907-2930). `while flcount < need`: allocate from cntbt (largest-first path `vextent_size`), add rmap OWN_AG, append at the tail (xfs_alloc.c:2940-2985). Allocation of one block for an empty cntbt may come from the AGFL (xfs_alloc.c:1206-1260).
- Ring: `get` reads `agfl[flfirst]`, flfirst++, wraps at agfl_size; does not overwrite the slot (xfs_alloc.c:3027-3085). `put`: fllast++ (wrap), writes the slot (xfs_alloc.c:3133-3185). Unused slots keep old block numbers; slots never used keep mkfs/growfs NULLAGBLOCK (linux:fs/xfs/libxfs/xfs_ag.c:527-547).
- agfl_size = (sectsize - 36 on v5) / 4 (xfs_alloc.c:45-55).
- Padding mismatch (flcount inconsistent with first/last): reset to flfirst 0, fllast size-1, flcount 0, blocks leaked, with a warning (xfs_alloc.c:2557-2630).
- Wrongly assumed: entries outside [flfirst, fllast] are zero or NULL; the ring state after a workload is predictable (unobserved).

## op: reverse mapping and refcount growth
- rmap records are merged with contiguous neighbours of the same owner/offset (linux:fs/xfs/libxfs/xfs_rmap.c:1020-1180 xfs_rmap_map), up to XFS_RMAP_LEN_MAX (~0U, xfs_format.h:1712). Tree depth grows only with many distinct fragments or owners; fragment files (alternate deletes) to force it. Split blocks come from the AGFL.
- Level counts needed for a given tree height are geometry-dependent; unobserved for a concrete image.

## op: realtime allocator (non-zoned)
- `xfs_bmap_rtalloc` → align to extsize/cowextsize/rextsize (`xfs_rtallocate_align`, linux:fs/xfs/xfs_rtalloc.c:2091-2160); hint from `xfs_bmap_adjacent`; on failure retry without alignment (2164-2222). No delalloc conversion difference: rt delalloc also converts whole extents.
- Non-rtgroups: a file's first allocation at offset 0 picks a start by `xfs_rtpick_extent`: `seq` kept in the bitmap inode's atime, `XFS_DIFLAG_NEWRTBM` on it; b = rextents*(2*resid+1)/2^(log2+1) (xfs_rtalloc.c:1753-1789): successive new files are spread (start 0, then middle, quarters...). The bitmap inode atime and flags change with each.
- rtgroups: starting group = hint's group else `m_rtgrotor` round-robin, then the next groups (xfs_rtalloc.c:2044-2088). Near search from the hint, then size search (1929-2030).
- Wrongly assumed: rt files fill the device from extent 0 upward; intended positions (RT-011) may differ: unobserved.
- Classic (no rtgroups) frextents deltas are logged to the superblock; rt delalloc reserves frextents (xfs_iomap.c:1537-1542).

## op: zoned allocation
- All writes are out-of-place: buffered writes reserve delalloc in the CoW fork (linux:fs/xfs/xfs_iomap.c:1592-1780; xfs_zone_space_resv.c:219); zoned inodes count as always-COW (linux:fs/xfs/xfs_inode.c:3072). No speculative preallocation, no unwritten extents, fallocate preallocate is EOPNOTSUPP.
- Placement at submit time (`xfs_zone_alloc_and_submit`, xfs_zone_alloc.c:899): inode's cached open zone, else `xfs_select_zone_nowait`: good-hint LRU, MRU if pack-tight, new zone, OK hint, any (667-718). A new zone only if open zones < max_open_zones-1 and >= 2 free zones (475-488). max_open_zones default: device limit, else 128, clamped to max(2, min((rgcount-5)/2+2, rgcount/4)) with rgcount counting zones (1164-1235). Physical order follows write submission order, not file offset; the write pointer advances only.
- Mapping at completion: `xfs_zoned_end_io` → `xfs_zoned_map_extent`: unmap old extent (refcount decrease if reflink flag, else free: rtrmap i_used_blocks decremented), add the new one, i_used_blocks += (linux:fs/xfs/xfs_zone_alloc.c:229-312, 318, 375-410). A raced write leaves the new blocks dead (skip).
- Blocks per extent capped at XFS_MAX_BMBT_EXTLEN and by zone remainder (xfs_zone_alloc.c:745-760).

## op: zoned garbage collection
- `xfs_zoned_need_gc`: reclaimable zones exist and available < (max_open_zones-1) zones; or `zonegc_low_space` sysfs (default 0) percentage of free not directly available (linux:fs/xfs/xfs_zone_gc.c:165-208).
- Victim: lowest-used bucket first, lowest used_blocks, excludes zones with 0 used (only reset) and in GC; under 1 % taken at once (xfs_zone_gc.c:449-535). Live blocks are found via rtrmap and copied into a dedicated GC open zone (570-610), remapped with old_startblock check, then the victim zone is reset.
- GC needs a fill-and-overwrite workload and enough zones; timing is unobserved.

## op: growfs data
- Grow (linux:fs/xfs/xfs_fsops.c:93-215, 292-340): checks device readable at the new end; `xfs_growfs_compute_agcount` drops a tail < 64 blocks (XFS_MIN_AG_BLOCKS) (linux:fs/xfs/libxfs/xfs_ag.c:872-893); new AGs written highest first with initial headers, then the remainder extends the old last AG: agi_length, agf_length, and a free into bnobt/cntbt with no rmap record for the added range beyond SKIP_UPDATE (xfs_fsops.c:45-90; xfs_ag.c:896-950). Then sb_agcount, sb_dblocks, sb_fdblocks logged and secondary superblocks rewritten.
- Refused: internal rt section (sb_rtstart) with a size change; fewer AGs than now.
- Shrink: only the tail of the last AG (never remove an AG), at least 2 AGs; EXPERIMENTAL warning; blocks must be free (exact allocation at the new end), else ENOSPC; inode clusters must not cross (xfs_ag.c:730-865). Shrink lowers agf_length/agi_length and sb_dblocks.
- Wrongly assumed: a 1-block tail remainder is kept; secondary sbs keep the old size.

## op: growfs realtime
- `xfs_growfs_rt` (linux:fs/xfs/xfs_rtalloc.c:1404-1530): CAP_SYS_ADMIN, mounted with rt device; newblocks > sb_rblocks (no shrink); extsize fixed once rblocks > 0, within 4 KiB..1 GiB; without rtgroups refused with rmapbt, quota or reflink; new summary size <= half the log (xfs_growfs_check_rtgeom, 1270-1325).
- Grows the last group then adds groups; bitmap/summary inode sizes grow per bitmap block (951-1090); rtgroups allocate new per-group inodes. Secondary sbs updated.
- Zoned: whole groups only, size aligned to the group size, rextsize 1 (xfs_rtalloc.c:892-950, 1310-1320).

## op: crash routes for in-flight states
- Staging (CoW) record surviving: shutdown after CoW allocation commits but before end-io remap; a race (unobserved). `xfs_reflink_recover_cow` removes it on a dirty-log mount (xfs_reflink.c:1102).
- Delalloc is never in the log or on disk: a crash before writeback loses it. Unwritten extents allocated by writeback but not converted survive as unwritten.
- `shutdown -f` flushes the log only; whether metadata buffers were written home first is unobserved (check with xfs_logprint).
