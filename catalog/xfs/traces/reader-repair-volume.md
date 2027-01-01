# Trace: reader-repair-volume (xfs_repair phases 1, 2 and 5: superblock, AG headers, free space)

Forms given here by their words and not by a number were cases until 2026-12-27; [reduced.tsv](../reduced.tsv) has the case that stays for each.

Tags: xfsprogs-dev v7.3.0 (X: = xfsprogs-dev:, paths under repair/). Kernel mount is traced in reader-kernel-*, not here. Older eras: none named; `unobserved`. "-n" = `xfs_repair -n` (no_modify set); "repair" = default run. Stub cases served: XFS-VAL-SUPER-017, SB-061, INV-SB-020, INV-SB-030, AG-035, AG-009, AG-007, ALLOC-007, ALLOC-009, INV-ALLOC-006/008/009, INV-AG-010, SB-034, XFS-GRD-SUPER-027, INV-SB-018, XFS-CHK-SUPER-026, INV-SB-012.

## check: phase 1 flow (primary superblock read and verify)
- X:repair/phase1.c:40 phase1 prints "Phase 1 - find and verify superblock..." (phase1.c:46). Reads sector 0 with `get_sb(sb, 0, MAX_SECTSIZE, 0)` (phase1.c:63); `XR_EOF` -> do_error "error reading primary superblock" (exit 1).
- X:repair/sb.c:568 get_sb reads, converts with libxfs_sb_from_disk and runs `verify_sb(buf, sbp, agno == 0)` (sb.c:602).
- verify fails: warn "bad primary superblock - <err_string> !!!" (phase1.c:71), then `find_secondary_sb`; no hit -> `no_sb`: "Sorry, could not find valid secondary superblock" / "Exiting now." exit(1) (phase1.c:14 no_sb). Hit -> `primary_sb_modified = 1` (phase1.c:75). Same in -n and repair up to here.
- verify passes: `verify_set_primary_sb(sb, 0, &primary_sb_modified)` (phase1.c:76; sb.c:707). Non-OK return warns "couldn't verify primary superblock - <err> !!!" (phase1.c:78) and goes to find_secondary_sb as above.
- features2: `sb_bad_features2 != 0 && != sb_features2` -> OR into features2, set both, warn "superblock has a features2 mismatch, correcting", primary_sb_modified=1 (phase1.c:91-97). Stub the form "both copies of the v4 feature word equal": equal or zero -> silent; different -> this warning (also under -n).
- `sb_shared_vn != 0` -> warn "resetting shared_vn to zero", set 0, primary_sb_modified=1 (phase1.c:132-136). verify_sb has no shared_vn test (XR_BAD_SVN is declared at X:repair/globals.h:31 but sb.c:391-529 never returns it), so INV-SB-018 is repaired here, not refused.
- Write: repair prints "writing modified primary superblock" and `write_primary_sb(sb, sb->sb_sectsize)` (phase1.c:140-141; X:repair/sb.c:532 write_primary_sb: zero-filled sector buffer, sb_to_disk, CRC updated on v5, written at offset 0). -n prints "would write modified primary superblock" (phase1.c:143) and writes nothing (sb.c:536).
- -n gate: after phase 1, `no_modify && primary_sb_modified` -> "Primary superblock would have been modified. / Cannot proceed further in no_modify mode. / Exiting now." and returns 1 (X:repair/xfs_repair.c:1134-1143). So under -n a damaged primary stops the run; phase 2 onward does not run. Verdict: -n reports and aborts; repair repairs and continues.
- `convert_lazy_count` branch (phase1.c:107-129) belongs to xfs_admin -c: unobserved for these stubs.

## check: verify_sb (what makes a superblock bad, in order)
X:repair/sb.c:391 verify_sb returns the first failing code; texts at X:repair/xfs_repair.c:120 err_string.
1. magic != XFSB -> XR_BAD_MAGIC "bad magic number" (sb.c:399).
2. `!xfs_sb_good_version` -> XR_BAD_VERSION "bad or unsupported version" (sb.c:402). Helper body is in libxfs: unobserved; XFS-CHK-SUPER-026 (low nibble 1..3) lands here.
3. primary only and `sb_inprogress` -> XR_BAD_INPROGRESS "filesystem mkfs-in-progress bit set" (sb.c:406).
4. sectsize 0, log2 outside 9..15, or != sb_sectlog -> XR_BAD_SECT_SIZE_DATA "bad sector size" (sb.c:415-429).
5. v5 only: CRC over sb_sectsize bytes at XFS_SB_CRC_OFF bad -> XR_BAD_CRC "bad CRC in superblock" (sb.c:432). v4 has no CRC.
6. X:repair/sb.c:77 verify_sb_blocksize: blocksize 0 -> XR_BAD_BLOCKSIZE; blocklog outside 9..16 or blocksize != 1<<blocklog -> XR_BAD_BLOCKLOG. INV-SB-012: 256 (log 8) and 131072 (log 17) -> BAD_BLOCKLOG; blocksize != 1<<blocklog -> BAD_BLOCKLOG.
7. dblocks 0, > XFS_MAX_DBLOCKS or < XFS_MIN_DBLOCKS -> XR_BAD_FS_SIZE_DATA "inconsistent filesystem geometry information" (sb.c:443); `sb_agblklog != log2_roundup(sb_agblocks)` -> same (sb.c:448). Macro bodies: unobserved.
8. inodesize outside min..max, inodelog outside range, inodesize != 1<<inodelog, `sb_logsunit > XLOG_MAX_RECORD_BSIZE`, inopblock != howmany(blocksize, inodesize), or blocklog - inodelog != inopblog -> XR_BAD_INO_SIZE_DATA (sb.c:451-459).
9. `verify_sb_loginfo` false -> XR_BAD_LOG_GEOMETRY (sb.c:461; body sb.c:300: v5 only logblocks 0, > XFS_MAX_LOG_BLOCKS or bytes > XFS_MAX_LOG_BYTES; any version logsunit > 1 and not a multiple of blocksize).
10. SECTOR feature set: logsectsize 0, log2 outside 9..15, or != logsectlog -> XR_BAD_SECT_SIZE_DATA (sb.c:464-485).
11. `libxfs_validate_rt_geometry` false -> XR_BAD_RT_GEO_DATA (sb.c:487; body in libxfs: unobserved).
12. `sb_validate_ino_align` false -> XR_BAD_INO_ALIGN (sb.c:493; body sb.c:253: only with ALIGN; accepts 8192>>blocklog; v5 also inodesize-scaled; sparse inodes need spino_align = scaled and inoalignmt = inodesize*64>>blocklog).
13. sb_imax_pct > 100 -> XR_BAD_INO_MAX_PCT (sb.c:499).
14. DALIGN: unit 0 with width, or unit and agblocks % unit -> XR_BAD_SB_UNIT; unit without width or width % unit -> XR_BAD_SB_WIDTH. No DALIGN and unit or width non-zero -> XR_BAD_SB_WIDTH (sb.c:505-513).
15. blocklog + dirblklog > 16 -> XR_BAD_DIR_SIZE_DATA (sb.c:516).
16. METADIR: sb_pad non-zero -> XR_SB_GEO_MISMATCH; X:repair/sb.c:317 verify_sb_rtgroups codes XR_BAD_RT_GEO_DATA (sb.c:519-526).
- Not checked: rootino, fname, logstart, uuid, rt fields, counters (sb.c:379-387). No ZONED/ZONE_GAPS-specific test: SB-031/032 outcome depends on xfs_sb_good_version, unobserved.

## check: find_secondary_sb (secondary superblock search)
- X:repair/sb.c:203 find_secondary_sb prints "attempting to find secondary superblock..." (sb.c:216). Three passes through `__find_secondary_sb(rsb, start, skip)`:
  1. blocksize sane (`verify_sb_blocksize == 0`) and `skip = sb_agblocks * sb_blocksize` within XFS_AG_MIN_BYTES..XFS_AG_MAX_BYTES: start = skip, step = skip (sb.c:218-222).
  2. else default geometry (`guess_default_geometry`, blocklog 12, calc_default_ag_geometry from the device size; sb.c:177, 226-228): unobserved arithmetic (libxfs).
  3. else brute force from XFS_AG_MIN_BYTES in BSIZE steps (sb.c:233); BSIZE value unobserved.
- X:repair/sb.c:97 __find_secondary_sb: reads BSIZE bytes per probe, prints "." each, scans in 512-byte steps with `verify_sb(..., 0)` (is_primary 0: inprogress ignored). Candidate: "found candidate secondary superblock...", copied to rsb with `sb_inprogress = 0`, then `verify_set_primary_sb(rsb, 0, &dirty)` must be XR_OK: "verified secondary superblock..." and stop; else "unable to verify superblock, continuing..." (sb.c:143-168). Seek or read failure ends the pass (sb.c:131-135).
- With METADIR after success: "quota accounting and enforcement flags lost" (sb.c:235).
- Normally the first hit is AG 1. INV-SB-020 (magic one byte off, AG 1 intact) and SB-061: pass 1 works because blocksize and agblocks are still valid in the damaged primary; if those are damaged too, passes 2 or 3 are used. Phase 1 then writes the primary (repair) or stops at the -n gate.

## check: verify_set_primary_sb (do enough secondaries agree with the primary)
- X:repair/sb.c:707 verify_set_primary_sb. Geometry key (`fs_geometry_t`, X:repair/sb.c:668 get_sb_geometry): blocksize, dblocks, rblocks, rextents, logstart, rextsize, agblocks, agcount, rbmblocks, logblocks, sectsize, inodesize, plus ialign, salign, extflg bits.
- For AG 1..agcount-1: reads at `agno * agblocks << blocklog` (sb.c:746-749); `get_sb` OK -> geometry added (sb.c:753-764); XR_EOF -> stop with retval 0 (sb.c:750); a bad secondary is skipped silently here.
- `num_ok < agcount/2` -> XR_INSUFF_SEC_SB "not enough secondary superblocks with matching geometry" (sb.c:771); phase 1 then searches secondaries (phase1.c:78).
- Best geometry = most refs (sb.c:609 get_best_geo; the primary counts 1, sb.c:739-740).
- agcount 2: best refs != 2 and no `-o force_geometry` -> "Only two AGs detected and they do not match - cannot validate filesystem geometry. / Use the -o force_geometry option to proceed." exit(1) (sb.c:784-801). agcount 1: "Only one AG detected - cannot validate filesystem geometry. / Use the -o force_geometry option to proceed." exit(1) unless force_geo (sb.c:802-816). Repairing a one-AG image needs `-o force_geometry` (AG-001 one AG alone).
- agcount >= 3: best refs < agcount/2 -> "Not enough matching superblocks - cannot proceed." exit(1) (sb.c:824-828).
- Best geometry not the primary's (`current->index != sb_index`): `*sb_modified = 1`, read that secondary, `copy_sb` (X:repair/sb.c:23 copy_sb: keeps the primary's rootino, rbmino, rsumino, quota inos, metadirino, versionnum; sets DALIGN if the source has it, EXTFLG; zeroes icount, ifree, fdblocks, frextents), `sb_inprogress = 0`, remembers inoalignmt, unit, width (sb.c:835-853).
- INV-SB-030 / SB-060 (a secondary differing in geometry): outvoted secondaries are rewritten later (next-but-one check); a majority differing from the primary replaces the primary.

## check: phase 2 entry and what -n does
- X:repair/phase2.c:495 phase2: log location lines and zero log are traced in reader-repair-log; then "        - scan filesystem freespace and inode maps..." (phase2.c:530) and `scan_ags` (phase2.c:536). -n runs phase 2 with "would" wording and writes nothing.
- Root inode chunk not in the scanned inode btrees: "root inode chunk not found", first inodes marked used in memory (phase2.c:543-570); ASSERTs on rbmino/rsumino/metadirino at phase2.c:546-550 (behaviour under NDEBUG: unobserved). Found: "        - found root inode chunk", then "root inode marked free, ", "metadata root inode marked free, ", "realtime bitmap inode marked free, ", "realtime summary inode marked free, " plus "correcting" or (-n) "would correct" (phase2.c:572-620).
- Then `discover_rtgroup_inodes`, quota inode discovery, `upgrade_filesystem` (only with an upgrade option; phase2.c:626-634): unobserved here.
- XFS-SB-062 (xfs_admin -U/-L/-O): another tool; unobserved here. XFS-VAL-SUPER-018 (rootino/rbmino/rsumino target unallocated): not checked by verify_sb (sb.c:380); decided in phases 2-6 inode scans: unobserved here beyond the phase2.c lines above.

## check: per-AG header scan (scan_ag, verify_set_agheader)
- X:repair/scan.c:3291 scan_ag, once per AG: reads sb sector, AGF, AGI with `salvage_buffer` and the sb/agf/agi buf_ops (scan.c:3310-3338). Read failure: do_error "can't get <root superblock|agf block|agi block> for ag %d" (scan.c:3453; exit 1). Bad CRC buffers warn "superblock has bad CRC for ag %d", "agf has bad CRC for ag %d", "agi has bad CRC for ag %d" (scan.c:3315, 3326, 3337). Repair then marks them dirty and rewrites with a good CRC (scan.c:3392-3396); -n changes nothing.
- X:repair/agheader.c:659 verify_set_agheader: `verify_sb` on the AG's sb sector (agheader.c:666; primary test only AG 0), then `compare_sb` (agheader.c:209) against the primary's geometry up to shared_vn: mismatch -> XR_SB_GEO_MISMATCH "AG superblock geometry info conflicts with filesystem geometry". Warns "bad on-disk superblock %d - <err>" and "primary/secondary superblock %d conflict - <err>" (agheader.c:669, 676). Either failing: when not -n the AG sb becomes a copy of the primary with inprogress=1, counters 0, qflags 0 (non-metadir) and returns XR_AG_SB (agheader.c:680-699). INV-SB-030: repair rewrites the secondary; -n only warns.
- Flags (X:repair/agheader.h:83-86): XR_AG_SB 0x1, XR_AG_AGF 0x2, XR_AG_AGI 0x4, XR_AG_SB_SEC 0x8 (silent rewrite). In scan_ag: SB_SEC -> sb marked dirty, no message (scan.c:3346-3354). AG_SB: "reset bad sb for ag %d" / -n "would reset bad sb for ag %d"; AGF: "reset bad agf for ag %d" / "would reset bad agf for ag %d"; AGI: "reset bad agi for ag %d" / "would reset bad agi for ag %d" (scan.c:3355-3379).
- -n and any flag still set: "bad uncorrected agheader %d, skipping ag..." and that AG's freelist and btree scan is skipped (scan.c:3381-3385).
- AG-035 zeroed AGF or AGI in a middle AG: X:repair/agheader.c:19 verify_set_agf: "bad magic # 0x%x for agf %d", "bad version # %d for agf %d", "bad sequence # %d for agf %d", "bad length %d for agf %d, should be %d" (last AG: dblocks - agblocks*i), v5 "bad uuid %s for agf %d" (vs sb_meta_uuid) (agheader.c:26-113). X:repair/agheader.c:118 verify_set_agi: same set with "agi", length text "bad length # %d for agi %d, should be %d" (agheader.c:125-192). Repair fixes each field in place; the AGF/AGI are rebuilt wholesale in phase 5. -n: the warnings, "would reset bad agf|agi for ag N", then "bad uncorrected agheader N, skipping ag...". A zeroed v5 sector also warns bad CRC.
- AGF flfirst or fllast >= AGFL size: "flfirst %d in agf %d too large (max = %u)" / "fllast %d in agf %d too large (max = %u)", reset to 0 when not -n; sets no return flag (agheader.c:82-96), so -n does not skip the AG; scan_freelist rechecks (AG-009).
- Not checked in verify_set_agf: free space btrees (agheader.c:98); inode btree not in verify_set_agi (agheader.c:177).

## check: secondary_sb_whack (garbage after valid fields, flags, quota, alignment, features)
- X:repair/agheader.c:466 secondary_sb_whack runs for every AG's sb including AG 0 (agheader.c:701).
- Valid size by version: zoned -> end of sb_rtreserved; metadir -> sb_pad; metauuid -> sb_meta_uuid; v5 -> sb_lsn; MOREBITS -> sb_bad_features2; LOGV2 -> sb_logsunit; SECTOR -> sb_logsectsize; else sb_dirblklog (agheader.c:488-503). Non-zero bytes from there to sb_sectsize: XR_AG_SB_SEC; repair warns "zeroing unused portion of primary|secondary superblock (AG #%u)", -n "would zero unused portion of primary|secondary superblock (AG #%u)" (agheader.c:505-538).
- `sb_flags != 0` -> reset; warn "bad flags field in superblock %d" unless the zeroing already ran (agheader.c:549-557).
- Not metadir: X:repair/agheader.c:378 secondary_sb_quota, only when `sb_inprogress == 1` (secondary copies): non-NULLFSINO u/g/p quota inode or non-zero qflags reset; warns "non-null user quota inode field in superblock %d", "non-null group quota inode field ...", "non-null project quota inode field ...", "non-null quota flags in superblock %d" (agheader.c:388-446). Metadir: `check_pre_metadir_sb_inodes` demands zero quota inodes, rbmino, rsumino, warns "non-zero %s inode field in superblock %d" (agheader.c:323-365).
- No ALIGN bit with inoalignmt != 0: "bad inode alignment field in superblock %d". No DALIGN bit with unit or width: "bad stripe unit/width fields in superblock %d". No SECTOR bit with sectsize != 512, sectlog != 9 or log sector fields non-zero: reset to 512/9/0/0 with "bad log/data device sector size fields in superblock %d" (agheader.c:570-611); silent if the zeroing ran. XFS-CHK-SUPER-026: SECTOR clear with sectsize 4096 -> reset to 512 here.
- v5 feature words (SB-060): X:repair/agheader.c:228 check_v5_feature_mismatch, AG > 0 only: compat, incompat (ignoring NEEDSREPAIR), ro_compat, log_incompat vs the primary. Repair: "will fix compat feature mismatch in AG %u super, 0x%x != 0x%x" (same for "incompat", "ro compat"; log_incompat "will sync log incompat feature in AG %u super"), copies the four words from the primary, XR_AG_SB_SEC. -n: "would fix ... mismatch" and for log_incompat only a do_log "would sync log incompat feature in AG %u super" (agheader.c:238-310). v4: no check.
- NEEDSREPAIR in an sb (SB-034): AG 0: "clearing needsrepair flag and regenerating metadata" (-n: "would clear needsrepair flag and regenerate metadata"), sets `features_changed` (agheader.c:615-630). AG > 0: silently cleared and rewritten (agheader.c:631-641). The primary's flag is set by a first-write hook (X:repair/xfs_repair.c:966 force_needsrepair) and cleared at the end (xfs_repair.c:921 clear_needsrepair) after everything is flushed. -n sets and clears nothing.

## check: AGFL (scan_freelist, scan_agfl)
- X:repair/scan.c:3015 scan_freelist: marks the AGFL sector XR_E_INUSE_FS (scan.c:3028); `agf_flcount == 0` returns (scan.c:3033). Read via salvage_buffer; failure: "can't read agfl block for ag %d" abort; bad CRC: "agfl has bad CRC for ag %d".
- -n only: flfirst or fllast >= AGFL size -> "agf %d freelist blocks bad, skipping freelist scan" and return (scan.c:3047-3053). Repair already zeroed them (agheader.c:82-96).
- X:repair/scan.c:2994 scan_agfl: each entry, valid agbno -> `set_bmap(agno, bno, XR_E_FREE)`; invalid -> "bad agbno %u in agfl, agno %d". Count mismatch: "freeblk count %d != flcount %d in ag %d" (scan.c:3062). AGFL blocks add to the AG's fdblocks.
- INV-AG-010 (AGFL block also in free trees or owned): AGFL sets FREE without checking; the later bno/cnt scan reports "block (%d,%d-%d) multiply claimed by %s space tree, state - %d" for an extent over an already FREE block (scan.c:790-800). Overlap with an inode owner: exact message unobserved. Fix: phase 5 rebuild.

## check: validate_agf (free space roots, counters)
- X:repair/scan.c:3084 validate_agf, per AG after scan_freelist.
- bno or cnt level 0 or > m_alloc_maxlevels -> "bad levels %u for btbno root, agno %d" / "bad levels %u for btbcnt root, agno %d". Root not a valid agbno -> "bad agbno %u for btbno root, agno %d" / "bad agbno %u for btbcnt root, agno %d" and no scan of that tree. Else `scan_sbtree` with `scan_allocbt`, magic ABTB/ABTC (CRC variants on v5).
- RMAPBT (AG-007): "bad levels %u for rmapbt root, agno %d" (+ rmap_avoid_check), "bad agbno %u for rmapbt root, agno %d", `agf_rmap_blocks` != seen -> "bad rmapbt block count %u, saw %u". REFLINK: "bad levels %u for refcountbt root, agno %d", "bad agbno %u for refcntbt root, agno %d", "bad refcountbt block count %u, saw %u". Without the feature those AGF words are not examined here.
- Counters: "agf_freeblks %u, counted %u in ag %u", "agf_longest %u, counted %u in ag %u", and with LAZYSBCOUNT "agf_btreeblks %u, counted %llu in ag %u" (ALLOC-007; on v4 without lazysbcount not compared; the count excludes tree roots, scan_allocbt scan.c:634).
- These only warn, identically with and without -n; the fix is the phase 5 rebuild.
- X:repair/scan.c:3461 scan_ags totals: "sb_icount %llu, counted %llu", "sb_ifree %llu, counted %llu", "sb_fdblocks %llu, counted %llu", "used blocks %llu, counted %llu" (scan.c:3490-3512): warnings only (on lazysbcount fs these legally differ after a crash).

## check: scan_allocbt (bnobt and cntbt blocks)
- X:repair/scan.c:590 scan_allocbt (INV-ALLOC-006/008/009). Per block, in order:
  - bb_magic != expected: "bad magic # %#x in bt%s block %d/%d" (bno or cnt); suspect -> return.
  - non-root: counted in agfbtreeblks and fdblocks (scan.c:634).
  - bb_level != expected: "expected level %d got %d in bt%s block %d/%d"; suspect -> return.
  - already claimed (bmap state != UNKNOWN): XR_E_MULT, "%s freespace btree block claimed (state %d), agno %d, bno %d, suspect %d", return (scan.c:654-662); else marked XR_E_FS_MAP.
  - leaf: numrecs above max or (non-root) below min is clamped: "bad btree nrecs (%u, min=%u, max=%u) in bt%s block %u/%u", suspect++ (scan.c:672-697).
  - record: invalid start -> "invalid start block %u in record %u of %s btree block %u/%u"; length 0, overflow or past the AG -> "invalid length %u in record %u of %s btree block %u/%u"; both skipped (scan.c:706-718).
  - bno: `b <= lastblock` -> "out-of-order bno btree record %d (%u %u) block %u/%u" (catches unsorted and overlapping) (scan.c:722-730). Unmerged adjacent extents: not detected here (unobserved).
  - cnt: sums agffreeblks, agflongest, fdblocks; `len < lastcount` -> "out-of-order cnt btree record %d (%u %u) block %u/%u"; startblock order within equal counts is not checked (scan.c:732-745).
  - per block of an extent: UNKNOWN -> FREE1; FREE1 seen by cnt -> FREE; anything else -> "block (%d,%d-%d) multiply claimed by %s space tree, state - %d" (scan.c:747-775). An extent in one tree only stays FREE1 ("we'll catch FREE1 blocks later", scan.c:762); the later catch (phases 4-5 mk_incore_fstree phase5.c:31): details unobserved; the fix is the rebuild.
  - interior: nrecs bounds as above; bad pointer -> "bad btree pointer (%u) in %sbt block %u/%u" and stop (scan.c:785-833); two suspect levels in a row stop the descent.
- ALLOC-009's overlap with an inode/inobt/log owner (INV-ALLOC-009): ordering of owner scans against free trees and the resulting message: unobserved here.

## check: phase 5 free space rebuild (bnobt, cntbt, AGFL, AGF)
- X:repair/phase5.c:749 phase5: "Phase 5 - rebuild AG headers and trees..." (phase5.c:756); `keep_fsinos`; per-AG counters; `are_packed_btrees_needed` (phase5.c:266: only with realtime rmap/reflink btrees; true if metadata blocks exceed free blocks, then btree blocks are packed full instead of 75%); `phase5_func` per AG; "        - reset superblock..." then `sync_sb` (phase5.c:816-821).
- -n: phase 5 is skipped, "No modify flag set, skipping phase 5" (X:repair/xfs_repair.c:1382). -n output is only the phase 2 warnings.
- X:repair/phase5.c:438 phase5_func: builds in-core bno/cnt extent trees from the block map (`mk_incore_fstree`, phase5.c:31; every block with state < XR_E_INUSE is free). No extents -> do_error "unable to rebuild AG %u.  Not enough free space in on-disk AG." (phase5.c:479) or "unable to rebuild AG %u.  No free space." (phase5.c:517), exit 1.
- Rebuild: `init_freespace_cursors` sizes the new trees (blocks come from free space; height may change), `build_freespace_btrees` builds both (phase5.c:550), `build_agf_agfl` (phase5.c:214) zeroes and rewrites the AGF and fills the AGFL, extra blocks go to `lost_blocks` and `inject_lost_extent` (phase5.c:162) frees them back. Exact AGF field list from cursors: unobserved beyond build_agf_agfl.
- X:repair/phase5.c:395 sync_sb: writes sb_icount, sb_ifree, sb_fdblocks, sb_frextents from the sums, update_sb_version, primary sb_to_disk. Secondary counters stay 0 from the scan_ag rewrite (agheader.c:689-692).
- ALLOC-009: after repair the trees are fully coalesced and may have different block count and height; blocks of freed inodes show free.

## check: no repair branch in this unit
- SB-041 (sector size 4096), SB-043 (inode size 256), SB-048 (label): verify_sb accepts them (steps 4 and 8); sb_fname gets no check in repair (copy_sb clears the source's fname only, sb.c:73).
- SB-002, SB-031, SB-032: acceptance lives in libxfs `xfs_sb_good_version`: unobserved. Older eras of xfs_repair: unobserved.
