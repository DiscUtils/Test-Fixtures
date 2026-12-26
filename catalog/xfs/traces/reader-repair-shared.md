# Trace: reader-repair-shared (xfs_repair rmap and refcount handling)

Tags: xfsprogs-dev v7.3.0 (X: = xfsprogs-dev:). "-n" = `no_modify`; "default" = repair mode. Messages go through `do_warn` (run continues). Exit status is from rules section 3 (-n exit 1 when something is found) and is `unobserved` per check here. Older eras: none named; `unobserved`. The kernel side is in reader-kernel-shared, not here.

## flow: where rmap and refcount are checked and rebuilt
- Phase 3/4 inode scan: with `collect_rmaps` (set when `rmap_needs_work`, X:repair/phase4.c:402; `rmap_needs_work` is `reflink || rmapbt`, X:repair/rmap.c:68) every data/attr extent and bmbt block of every inode is added as an observed rmap: X:repair/dinode.c:859 rmap_add_rec; bmbt blocks X:repair/scan.c:434 rmap_add_bmbt_rec. Fixed AG metadata is added in phase 4 by X:repair/phase4.c:158 rmap_add_fixed_ag_rec.
- Phase 2 AG scan (X:repair/scan.c:3116-3170) walks the on-disk rmapbt and refcountbt, checks the AGF root/level/blocks, and may set `rmapbt_suspect` / `refcbt_suspect` through rmap_avoid_check (X:repair/rmap.c:1167) / refcount_avoid_check (X:repair/rmap.c:1709).
- Phase 4 `process_rmap_data` (X:repair/phase4.c:236): (1) per AG `check_rmap_btrees` = fixed records + `rmaps_verify_btree`; (2) per AG `compute_refcounts` from the observed rmaps (reflink only); (3) per AG `fix_inode_reflink_flags` and `check_refcounts`. Realtime-group versions run when rtrmapbt / rtreflink (:248, :260, :271).
- Phase 5 rebuilds both trees from the observed data in default mode: X:repair/phase5.c:559 build_rmap_tree (rmapbt), :564 build_refcount_tree (reflink); AGF root/level/blocks overwritten at X:repair/phase5.c:269-284. With -n phase 5 writes nothing. So every on-disk rmap/refcount mismatch is repaired by regeneration, not edited in place.
- Rebuild helpers: X:repair/agbtree.c:629 init_rmapbt_cursor, :660 build_rmap_tree (error "Error %d while creating rmap btree for AG %u."), :713 init_refc_cursor, :744 build_refcount_tree. Their error paths are `unobserved` for Phase 2 (need memory or space failure).

## check: AGF rmapbt root, level, block count
- Applies only if `xfs_has_rmapbt` (X:repair/scan.c:3114).
- `agf_rmap_level == 0 || > m_rmap_maxlevels`: `bad levels %u for rmapbt root, agno %d`, then rmap_avoid_check (X:repair/scan.c:3125-3128).
- `agf_rmap_root` not a valid agbno: `bad agbno %u for rmapbt root, agno %d`, rmap_avoid_check (X:repair/scan.c:3141-3143); the tree is not scanned.
- Root valid: scan_sbtree runs, then `agf_rmap_blocks != nr_blocks counted`: `bad rmapbt block count %u, saw %u` (X:repair/scan.c:3136-3139; the arguments are printed counted-first, then the AGF value). Warning only, no suspect flag; phase 5 rewrites agf_rmap_blocks (X:repair/phase5.c:274).
- -n: warnings, then phase 4 prints `would rebuild corrupt rmap btrees.` once (agno 0 only) if suspect (X:repair/rmap.c:1344) and skips the compare. Default: phase 5 rebuilds and the AGF fields are rewritten. Exit codes `unobserved`.

## check: AGF refcountbt root, level, block count
- Applies only if `xfs_has_reflink` (X:repair/scan.c:3147).
- `agf_refcount_level == 0 || > m_refc_maxlevels`: `bad levels %u for refcountbt root, agno %d`, refcount_avoid_check (X:repair/scan.c:3149-3152).
- Root not a valid agbno: `bad agbno %u for refcntbt root, agno %d` (spelling "refcntbt"), refcount_avoid_check (X:repair/scan.c:3168-3170).
- `agf_refcount_blocks != counted`: `bad refcountbt block count %u, saw %u` (X:repair/scan.c:3164).
- -n: warnings; phase 4 `would rebuild corrupt refcount btrees.` (agno 0, X:repair/rmap.c:1791 check_refcounts, refcbt_suspect) and the compare is skipped. Default: phase 5 rebuilds (X:repair/phase5.c:564) and rewrites the AGF fields (:279-284).

## check: rmapbt block header (magic, crc, level) and multiple claim
- scan_sbtree reads each block with the rmapbt verifier (`xfs_rmapbt_buf_ops`) through salvage_buffer; a read error is fatal (`can't read btree block %d/%d`, X:repair/scan.c:108). A bad CRC or verifier failure (wrong magic, bb_blkno, uuid, owner) prints `btree block %d/%d is suspect, error %d` and sets suspect=1 (X:repair/scan.c:111-114). The verifier is the kernel's (linux:fs/xfs/libxfs/xfs_rmap_btree.c).
- `bb_level != expected`: `expected level %d got %d in bt%s block %d/%d`, hdr_errors++; goto out when suspect (X:repair/scan.c:1064-1068).
- Block already claimed (state not UNKNOWN / FS_MAP1): `%s rmap btree block claimed (state %d), agno %d, bno %d, suspect %d`, state set XR_E_MULT, return (X:repair/scan.c:1077). Covers a block also owned by another structure (free space btrees, inode chunk, file extent).
- `suspect` at `out:` calls rmap_avoid_check (X:repair/scan.c:1350-1352): no compare; rebuild in phase 5 (default); `would rebuild corrupt rmap btrees.` in -n.
- Sibling pointers (bb_leftsib/rightsib) are not read by scan_rmapbt, only by the verifier: `unobserved` beyond that.

## check: rmapbt numrecs bounds
- Leaf: `numrecs > m_rmap_mxr[0]` clamps and hdr_errors++; non-root `numrecs < m_rmap_mnr[0]` clamps up and hdr_errors++ (X:repair/scan.c:1085-1090). Message `bad btree nrecs (%u, min=%u, max=%u) in bt%s block %u/%u` (X:repair/scan.c:1098), suspect++.
- Node: same with `m_rmap_mxr[1]` / `m_rmap_mnr[1]` (X:repair/scan.c:1228-1245); if already suspect goto out, else suspect++; a clean block resets suspect to 0.
- Node pointer not a valid agbno: `bad btree pointer (%u) in %sbt block %u/%u`, suspect++, return (X:repair/scan.c:1336 region).
- Outcome as the previous check (suspect -> rebuild).

## check: rmapbt records (owner, flags, offset, order, merge, high key)
- Per record: unpack with libxfs_rmap_irec_offset_unpack (X:repair/scan.c:1118); a bad flag combination prints a message of the form `invalid flags in record ...` (verbatim text `unobserved`).
- Start or end outside the AG: verify_rmap_agbno (X:repair/scan.c:976) at :1129 and :1136; message text `unobserved`; record skipped.
- Impossible owner (not a special owner in (XFS_RMAP_OWN_MIN, OWN_FS] and inode number outside the fs): `invalid owner in rmap btree record %d (%PRId64 %u) block %u/%u` (X:repair/scan.c:1151).
- Non-inode owner with flags or offset set: message at X:repair/scan.c:1156-1170 (text `unobserved`). Order is checked with rmap_in_order when reflink, else `b <= lastblock`: `out-of-order rmap btree record %d (%u %PRId64 %PRIx64 %u) block %u/%u` (X:repair/scan.c:1184).
- Adjacent mergeable records: `record %d in block (%u/%u) of %s tree should be merged with previous record` (X:repair/scan.c:1193); record past the high key: `record %d greater than high key of block (%u/%u) in %s tree` (:1208).
- Then each block of the record is checked against the in-core block map for owner collisions (:1215).
- Default and -n: warnings only; phase 5 rebuilds the tree from observation regardless.

## check: rmapbt node keys, high keys, and the unwritten-flag key bit
- Node key or high key whose `rm_offset` carries XFS_RMAP_OFF_UNWRITTEN: warn_rmap_unwritten_key prints once: -n `would clear unwritten flag on rmapbt key in agno 0x%x` (do_log); default `clearing unwritten flag on rmapbt key in agno 0x%x` (do_warn) (X:repair/scan.c:985-1004, called at :1262 and :1285).
- Invalid flags in a key: `invalid flags in key %u of %s btree block %u/%u` (X:repair/scan.c:1266 region).
- High key above the parent's high key: `key %d greater than high key of block (%u/%u) in %s tree` (X:repair/scan.c:1271 region). Low keys out of order: rmap_diffkeys(oldkey, key) > 0 at :1299, message text `unobserved`.
- Whether the node key equals the child's first record, and the high key the child's highest record: only ordering is checked; exact equality is `unobserved`.
- Outcome: warnings; the phase 5 rebuild writes fresh keys (the bit is gone). The fix is the rebuild, not an in-place edit.

## check: rmapbt contents versus observed mappings (phase 4 compare)
- Runs per AG after the fixed records are added, only if `xfs_has_rmapbt` and not suspect (X:repair/rmap.c:1329 rmaps_verify_btree).
- For each observed record, look up the on-disk rmapbt (rmap_lookup, :1176); with reflink and no match or a bad match also try rmap_lookup_overlapped (:1190; loop :1241-1300).
- No record found: `Missing reverse-mapping record for (%u/%u) %slen %u owner %PRId64 %s%soff %PRIu64`, with optional "unwritten ", "attr ", "bmbt " (X:repair/rmap.c:1280).
- Record found but flags or owner differ, or it does not cover the observed range physically (and logically for file data): `Incorrect reverse-mapping: saw (%u/%u) ... ; should be (%u/%u) ...` (X:repair/rmap.c:1298; rmap_is_good :1207). A longer covering record is accepted.
- Cursor and AGF errors: `Could not read reverse-mapping record for (%u/%u).`, `Could not read AGF %u to check rmap btree.`, `Not enough memory to check reverse mappings.`
- A btree record with no observation (extra record) is not reported by this compare (observed-to-btree direction only); `unobserved` otherwise.
- -n: warnings only. Default: phase 5 rebuilds the rmapbt from the observed data, so the mismatch is fixed by regeneration.

## check: rmap record owner classes (AG metadata, inode data, bmbt, attr, unwritten)
- Observed owners come from X:repair/rmap.c:420 rmap_add_bmbt_rec (BMBT_BLOCK flag), :349 rmap_add_rec (data fork; ATTR_FORK; UNWRITTEN from br_state), :530 rmap_add_fixed_ag_rec (fixed AG metadata and the special owners; per-owner detail `unobserved` here, read :530-578 in Phase 2).
- AG btree blocks of the new trees are added through rmap_add_agbtree_mapping (X:repair/rmap.c:470) from X:repair/agbtree.c:108, so the rebuilt rmapbt records its own blocks.
- A wrong owner class on disk (e.g. a data extent recorded as OWN_AG) shows as the "Missing" / "Incorrect reverse-mapping" lines above.

## check: overlapping rmap records and mergeability (reflink)
- With reflink several records may overlap physically; ordering uses rmap_in_order (X:repair/scan.c:954) instead of strict `b <= lastblock` (:1177). Without reflink an overlap is `out-of-order rmap btree record`.
- Mergeable rule: rmaps_are_mergeable (X:repair/rmap.c:233), used by the scan at X:repair/scan.c:1191.

## check: refcountbt block header, claim, numrecs
- Verifier and suspect handling as for the rmapbt (scan_sbtree, X:repair/scan.c:108-114; verifier linux:fs/xfs/libxfs/xfs_refcount_btree.c:205 xfs_refcountbt_verify).
- Wrong level: `expected level %d got %d in bt%s block %d/%d`, hdr_errors++ (X:repair/scan.c scan_refcbt, start).
- Block already used by another structure: `%s btree block claimed (state %d), agno %d, bno %d, suspect %d`, XR_E_MULT (X:repair/scan.c:1815 region; the accepted states are UNKNOWN and XR_E_REFC).
- Leaf numrecs above `m_refc_mxr[0]` or non-root below `m_refc_mnr[0]`: hdr_errors, `bad btree nrecs (%u, min=%u, max=%u) in %s btree block %u/%u`, suspect++. Node: same with [1], bail out at a second suspect (X:repair/scan.c:1820-1960).
- Bad node pointer: `bad btree pointer (%u) in %sbt block %u/%u` (X:repair/scan.c:1970 region).
- `suspect` at `out:` calls refcount_avoid_check (X:repair/scan.c:1982 region): -n `would rebuild corrupt refcount btrees.`; default phase 5 rebuild.

## check: refcountbt record fields (domain, startblock, length, refcount)
- Decoding: the startblock bit XFS_REFC_COWFLAG (0x80000000) means the CoW domain; agb = startblock with the bit cleared (X:repair/scan.c:1846 region).
- CoW domain and `rc_refcount != 1`: `leftover CoW extent has incorrect refcount in record %u of %s btree block %u/%u` (X:repair/scan.c:1850).
- `rc_refcount == 1` outside the CoW domain: `leftover CoW extent has invalid startblock in record %u of %s btree block %u/%u` (X:repair/scan.c:1855).
- Start not a valid agbno: `invalid start block %u in record %u of %s btree block %u/%u`. Zero length, wraparound or end outside the AG: `invalid length %u in record %u of %s btree block %u/%u`. Both skip the record (X:repair/scan.c:1862-1873 region).
- Shared domain with `nr < 2 || nr > XFS_REFC_REFCOUNT_MAX`: `invalid reference count %u in record %u of %s btree block %u/%u` (X:repair/scan.c:1898). Refcount 2 and XFS_REFC_REFCOUNT_MAX itself are accepted.
- Out of order (`b && b <= lastblock`): `out-of-order %s btree record %d (%u %u) block %u/%u` (X:repair/scan.c:1906 region).
- Mergeable with the previous record (same domain, contiguous, same refcount): `record %d in block (%u/%u) of %s tree should be merged with previous record` (X:repair/scan.c:1913 region).
- Field problems alone only warn; only the numrecs path sets suspect. Default: phase 5 regenerates the whole refcountbt from the observed rmaps, so these records vanish unless the observation produces them.

## check: leftover CoW staging extents (CoW domain records)
- For `nr == 1` records (valid range) each block is looked up in the in-core map (X:repair/scan.c:1878-1895 region): state UNKNOWN or XR_E_COW prints `leftover CoW extent (%u/%u) len %u` and the range is set XR_E_FREE; any other state prints `extent (%u/%u) len %u claimed, state is %d` and nothing is freed (X:repair/scan.c:1880 region).
- So a CoW extent that an inode also maps shows the "claimed, state is %d" warning and the extent stays with the file. Inode side: `%s fork in %s inode %PRIu64 claims CoW block %PRIu64` when an inode maps a block already in XR_E_COW state (X:repair/dinode.c:788 region).
- Default: CoW records are not carried into the rebuilt refcountbt (compute_refcounts emits only the shared domain, X:repair/rmap.c:882-906), so the staging extents become free space. -n: warnings only. Realtime variant: `leftover rt CoW extent ...` (X:repair/scan.c:2035-2086).

## check: refcount counts versus observed sharing (phase 4)
- compute_refcounts (X:repair/rmap.c:1010) walks the in-memory rmap btree, skipping non-shareable rmaps (AG metadata, superblock inodes, ATTR_FORK, BMBT_BLOCK, UNWRITTEN: rmap_shareable :913). A stack (rcbag) holds the rmaps covering each block; where its depth changes, a refcount record is emitted if the old depth was above 1 (X:repair/rmap.c:1080-1100; refcount = depth capped at XFS_REFC_REFCOUNT_MAX, :893). Sharing is therefore two or more observed written-data rmaps overlapping the same blocks; unwritten extents never count.
- check_refcount_records (X:repair/rmap.c:1717): per observed record, `refcount_lookup_le(SHARED, startblock)`:
  - no record: `Missing reference count record for (%u/%u) len %u count %u` (:1743);
  - record differs in domain, startblock, blockcount or refcount: `Incorrect reference count: saw (%u/%u) len %u nlinks %u; should be (%u/%u) len %u nlinks %u` (:1775). Covers a count too high or too low and a differing boundary.
  - on-disk records with no observation: not compared in this direction (`unobserved`); they vanish at rebuild.
- check_refcounts returns early if not reflink, or if `refcbt_suspect` (X:repair/rmap.c:1791).
- Rebuild replaces the tree in phase 5 whatever the compare found.
- `collect_rmaps` is set by reflink alone (X:repair/rmap.c:68), so the observation exists even without rmapbt.

## check: two inodes mapping the same blocks (reflink versus real duplicate)
- process_bmbt_reclist_int checks each block's state (X:repair/dinode.c:750-860). XR_E_INUSE (already mapped): if `is_reflink_type` (data inode on a reflink fs, rt data on rtreflink, X:repair/dinode.c:524) and the extent is written (XFS_EXT_NORM), the overlap is accepted (:780-783); an unwritten extent prints `%s fork in %s inode %PRIu64 claims shared unwritten block %PRIu64` and the inode is bad (:784-786). Without reflink: `%s fork in %s inode %PRIu64 claims used block %PRIu64` (:788 region) and the inode is cleared in default mode.
- Blocks mapped by two inodes with no refcount record: not an error at scan time on a reflink fs. Phase 4 computes the sharing from the rmaps; `check_refcounts` then prints `Missing reference count record` for the on-disk tree; phase 5 writes the record. `process_inode_reflink_flags` fixes the flag (next check).
- Duplicate extent lists (X:repair/phase4.c:347 process_dup_extents) are for real duplicates; whether they are entered for a reflink fs is `unobserved`.

## check: XFS_DIFLAG2_REFLINK flag versus observed sharing
- Phase 3 records the flag per inode: record_inode_reflink_flag sets `was_rl` (X:repair/rmap.c:1529; called from X:repair/dinode.c, `unobserved` line). mark_reflink_inodes sets `is_rl` for every inode in a stack deeper than 1 (X:repair/rmap.c:850).
- fix_inode_reflink_flags (X:repair/rmap.c:1622), per AG in phase 4, for `was != is`:
  - flag set, no sharing: clear it. -n: no write and no message (warn_clearing_reflink is called only when `!no_modify`). Default: warns `clearing reflink flag on inodes when possible` once (or `clearing reflink flag on inode %PRIu64` with -v) and clears the flag and recomputes the inode CRC (X:repair/rmap.c:1558-1618).
  - flag clear, sharing found: `setting reflink flag on inode %PRIu64` (printed also with -n); default sets the flag and CRC, -n sets nothing.
- Phase 3 inode validation (X:repair/dinode.c:3380-3425 region): flag on a non-regular file (di_mode non-zero, not S_ISREG): `reflink flag set on non-file inode %PRIu64`, inode cleared (clear_bad_out); flag on a fs without reflink: `inode %PRIu64 is marked reflinked but file system does not support reflink`, cleared; flag on a realtime inode without rtreflink: `Cannot have a reflinked realtime inode %PRIu64`, cleared.
- CoW extent size hint on a fs without reflink: `inode %PRIu64 has CoW extent size hint but file system does not support reflink`, only DIFLAG2_COWEXTSIZE is cleared (X:repair/dinode.c:3413-3420 region). A hint on a mode that is neither directory nor file: message follows at the next lines (`unobserved` text).
- These messages print only if `!uncertain`. Exit status `unobserved`.

## check: rtgroup rmap and refcount inodes (rtrmapbt, rtrefcountbt)
- `rtrmaps_verify_btree` (X:repair/rmap.c:1389) and `check_rtrefcounts` (:1850): the rt group metadir inode must have the right format and metatype and no xattrs: `rtgroup %u rmap inode has wrong format 0x%x, expected 0x%x`, `... wrong metatype 0x%x, expected 0x%x`, `... should not have extended attributes` (X:repair/rmap.c:1428-1445); the refcount variants at :1895-1912.
- Record scan of the rt trees: X:repair/scan.c:1356 process_rtrmap_reclist; :2008 `no rt group 0x%x but %d rtrefcount records`; `leftover rt CoW extent has incorrect refcount in record %u of %s` (:2035); `... invalid startblock ...` (:2042).
- Inode claiming to be a rtrmapbt or rtrefcountbt file with the feature disabled: `found inode %PRIu64 claiming to be a rtrmapbt file, but rmapbt is disabled` and `... a rtrefcountbt file, but reflink is disabled` (X:repair/dinode.c:2240-2256); returns 1 (inode cleared).
- A bad rt tree calls rmap_avoid_check / refcount_avoid_check, which marks the group inodes bad (mark_rtgroup_inodes_bad, X:repair/rmap.c:1167); the rt rebuild path is `unobserved` here.

## check: filesystem without rmapbt or reflink (AGF fields unused)
- Without rmapbt none of the rmapbt checks run (X:repair/scan.c:3114; X:repair/rmap.c:1329-1339) and the AGF rmap fields are not rewritten (X:repair/phase5.c:269 guard). The same holds for reflink and the refcount fields (X:repair/scan.c:3147; phase5.c:278). Garbage in the unused AGF fields is not diagnosed (`unobserved`).

## check: AG space for rebuilt rmapbt and refcountbt
- Phase 5 reserves space for the rebuilt trees: X:repair/agbtree.c:828-829 `estimate_rmapbt_blocks` / `estimate_refcountbt_blocks` in the per-AG overhead. Failures: `Unable to compute rmap btree geometry, error %d.` (X:repair/agbtree.c:653); `ran out of records while rebuilding AG %u rmap btree` (:617). Whether a too-full AG makes repair fail with a nonzero exit is `unobserved`.
