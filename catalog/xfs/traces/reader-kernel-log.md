# Trace: kernel log reader and recovery (linux v7.3, fs/xfs)

Pointers: `linux:fs/xfs/<path>:<line> <symbol>`. Outcomes: REFUSE-MOUNT (mount fails), REFUSE-REPLAY (recovery aborts, mount fails with "log mount/recovery failed", linux:fs/xfs/xfs_log.c:608 xfs_log_mount), WARN (message, continue), SKIP (item or record ignored). `unobserved` = the code read does not settle it. xfsprogs-side log handling (mkfs log write, xfs_repair -L, logprint) is outside this unit: `unobserved` here. Older eras: none named by a stub, `unobserved`.

## check: mount entry order
- Superblock verifier runs first (see `check: superblock log geometry`). `xfs_log_mount` is called with the log buftarg, sb_logstart and sb_logblocks (linux:fs/xfs/xfs_mount.c:1031 xfs_mountfs).
- norecovery: prints a "no-recovery mode" notice and skips `xlog_recover` (linux:fs/xfs/xfs_log.c:549 xfs_log_mount; :602 `xfs_has_norecovery`). `xfs_log_mount_finish` returns 0 at once under norecovery (linux:fs/xfs/xfs_log.c:674 xfs_log_mount_finish); else `xlog_recover_finish` runs only if recovery was needed.
- `xlog_recover_finish` order: intents, log force, AGI unlinked lists, CoW staging (linux:fs/xfs/xfs_log_recover.c:3526 xlog_recover_finish).
- A read-only mount that recovered writes a clean log (`xfs_log_clean`) so replay is not repeated (linux:fs/xfs/xfs_mount.c:1174 xfs_mountfs). With norecovery nothing is written.

## check: norecovery and read-only mount options
- `norecovery` without ro: EINVAL "no-recovery mounts must be read-only" (linux:fs/xfs/xfs_super.c:1625 xfs_fs_validate_params). ro->rw remount on a norecovery mount is refused (linux:fs/xfs/xfs_super.c:2057 xfs_fs_reconfigure).
- ro without norecovery: recovery runs and writes (linux:fs/xfs/xfs_log_recover.c:3452 xlog_recover). Only a read-only device stops it (next check).
- norecovery on a dirty log: no head/tail search, CRC or uuid check; metadata is read pre-replay and judged by the per-structure verifiers. `xfs_log_check_lsn` returns true under norecovery (linux:fs/xfs/xfs_log.c:3467 xfs_log_check_lsn). Reader outcomes for the later metadata reads: `unobserved`.
- NEEDSREPAIR superblock bit: mount refused unless norecovery (linux:fs/xfs/xfs_super.c:1835 xfs_fs_fill_super).

## check: read-only device
- Dirty log (tail != head) and data, log or rt device read-only: `xfs_dev_is_read_only("recovery")` returns -EROFS, REFUSE-MOUNT (linux:fs/xfs/xfs_log_recover.c:3464 xlog_recover; linux:fs/xfs/xfs_mount.c:1534 xfs_dev_is_read_only). Clean log mounts. norecovery avoids it.
- `xlog_clear_stale_blocks` is skipped on a read-only log buftarg (linux:fs/xfs/xfs_log_recover.c:1361 xlog_find_tail).

## check: superblock log geometry
- sb_logblocks above XFS_MAX_LOG_BLOCKS (1 Mi, linux:fs/xfs/libxfs/xfs_fs.h:261) or bytes above XFS_MAX_LOG_BYTES: EFSCORRUPTED, REFUSE-MOUNT (linux:fs/xfs/libxfs/xfs_sb.c:658 xfs_validate_sb_common).
- SECTOR feature bit set: sb_logsectsize must equal 1<<sb_logsectlog; clear: both must be 0 (linux:fs/xfs/libxfs/xfs_sb.c:679). sb_logsunit > 1: must be a multiple of the block size and <= 256 KiB (linux:fs/xfs/libxfs/xfs_sb.c:692). EFSCORRUPTED.
- `xlog_alloc_log`: with SECTOR feature, logsectlog < 9 -> "Log sector size too small"; log2 above m_sectbb_log -> "too large"; log sector above 512 on an internal log (l_logBBstart > 0) without LOGV2 -> "invalid for configuration"; each REFUSE-MOUNT (linux:fs/xfs/xfs_log.c:1387 xlog_alloc_log). Roundoff comes from logsunit (LOGV2, >1), else logsectsize, else 512 (linux:fs/xfs/xfs_log.c:1364 xlog_alloc_log).
- Minimum size: `xfs_log_calc_minimum_size` against sb_logblocks. Too small on v5: EINVAL, REFUSE-MOUNT; on v4: warn "Log size out of supported range" and continue (linux:fs/xfs/xfs_log.c:585 xfs_log_mount; linux:fs/xfs/libxfs/xfs_log_rlimit.c:198 xfs_log_calc_minimum_size). The numeric minimum: `unobserved`.
- XFS_MIN_LOG_BLOCKS 512 is only a constant (linux:fs/xfs/libxfs/xfs_fs.h:260); no kernel check of it in the paths read: `unobserved`. Internal log past an AG boundary or past sb_dblocks: no check in the log paths read: `unobserved`.

## check: record header version and size (LOGV2)
- `xlog_valid_rec_header`: h_magicno must be 0xFEEDbabe; h_version must equal 2 with LOGV2 and 1 without (exact compare); `h_len <= 0 || h_len > bufsize`; blkno > l_logBBsize; each EFSCORRUPTED (linux:fs/xfs/xfs_log_recover.c:2963 xlog_valid_rec_header).
- Non-LOGV2: buffer fixed at XLOG_BIG_RECORD_BSIZE (32768), h_size not read. LOGV2: h_size from the tail record header sets buffer and header blocks, hblks = DIV_ROUND_UP(h_size, 32K) (linux:fs/xfs/xfs_log_recover.c:3011 xlog_do_recovery_pass; :368 xlog_logrec_hblks).
- h_size workaround: h_len > h_size with h_len <= m_logbsize and h_num_logops == 1 -> WARN "invalid iclog size ... using lsunit", continue (linux:fs/xfs/xfs_log_recover.c:3070 xlog_do_recovery_pass). Else the h_len check refuses. h_size 0: any h_len > 0 fails the bufsize test.
- A v5 fs always has LOGV2. Writer defaults: iclog 32K, 8 iclogs (linux:fs/xfs/xfs_log.c:1235 xlog_get_iclog_buffer_size).

## check: record header format and uuid
- Mount-time (`xlog_header_check_mount`): null h_fs_uuid -> WARN "IRIX style log", continue; mismatch with sb_uuid -> EFSCORRUPTED (linux:fs/xfs/xfs_log_recover.c:240 xlog_header_check_mount).
- Replay-time (`xlog_header_check_recover`, per record): h_fmt != XLOG_FMT -> "dirty log written in incompatible format - can't recover", EFSCORRUPTED returned as EIO; uuid mismatch likewise (linux:fs/xfs/xfs_log_recover.c:209 xlog_header_check_recover; :2496 xlog_recover_process_data). Values: UNKNOWN 0, LINUX_LE 1, LINUX_BE 2, IRIX_BE 3; XLOG_FMT depends on XFS_NATIVE_HOST (linux:fs/xfs/libxfs/xfs_log_format.h:130 XLOG_FMT). So a record whose h_fmt differs from the build's native value is refused on replay, including the other Linux endianness. Whether x86 defines XFS_NATIVE_HOST: `unobserved`.
- The CRC pass does not call this check (it returns before `xlog_recover_process_data`). A clean log is never replayed, so its h_fmt matters only via the mount check.
- External log: same checks, uuid is the data device's.

## check: record CRC per log version
- `xlog_cksum`: crc32c over the header up to XLOG_REC_SIZE with h_crc zeroed, the ext headers' cycle data (LOGV2), then h_len bytes of data (linux:fs/xfs/xfs_log.c:1509 xlog_cksum). XLOG_REC_SIZE differs by `__i386__`; the other size is retried (linux:fs/xfs/libxfs/xfs_log_format.h:192 xlog_rec_header).
- Retry with the other size that matches: NOTICE "Fixing up incorrect CRC due to padding", accepted (linux:fs/xfs/xfs_log_recover.c:2891 xlog_recover_process).
- CRC pass: h_crc 0 passes; nonzero mismatch -> EFSBADCRC (linux:fs/xfs/xfs_log_recover.c:2925 xlog_recover_process).
- Normal pass: mismatch -> alert "log record CRC mismatch" with dump; fatal EFSCORRUPTED only when `xfs_has_crc` (v5); on v4 the alert is logged and replay continues (linux:fs/xfs/xfs_log_recover.c:2937 xlog_recover_process). h_crc 0 on v4: accepted. h_crc 0 on v5 in the normal pass: computed crc differs -> EFSCORRUPTED.
- The CRC covers the on-disk data before `xlog_unpack_data` restores the cycle words (linux:fs/xfs/xfs_log_recover.c:2874 xlog_unpack_data).
- v4 logs written by older kernels with h_crc 0: handled by the v4 rule above; era behaviour `unobserved`.

## check: head search
- `xlog_find_zeroed`: block 0 cycle 0 -> totally zeroed log, head 0, WARN; last block nonzero -> fully written; else binary search for the first cycle-0 block, verify, back over a partial record (linux:fs/xfs/xfs_log_recover.c:1389 xlog_find_zeroed).
- `xlog_find_head`: compares first and last block cycles. Equal: head scan back for a lower cycle; different: binary search the cycle change (`xlog_find_cycle_start`). Then `xlog_find_verify_cycle` over the XLOG_TOTAL_REC_SHIFT window, then `xlog_find_verify_log_record` so the head is not mid-record (linux:fs/xfs/xfs_log_recover.c:498 xlog_find_head; :312 xlog_find_verify_cycle; :394 xlog_find_verify_log_record).
- Failures: no previous header -> WARN "Log inconsistent (didn't find previous header)", EFSCORRUPTED; "failed to find log head" (linux:fs/xfs/xfs_log_recover.c:394 xlog_find_verify_log_record).
- Cycle 0xFEEDbabe is invalid as a cycle; the writer skips it when incrementing (linux:fs/xfs/xfs_log.c:2751 xlog_state_switch_iclogs). Reader behaviour on such a cycle in data: `unobserved`. 32-bit cycle wrap: no reader special case: `unobserved`.

## check: tail search and clean/dirty detection
- `xlog_find_tail`: head; if head 0 and block 0 cycle 0 -> empty log, tail 0. Else seek back for a record header; none -> WARN "couldn't find sync record", EFSCORRUPTED, "failed to locate log tail" (linux:fs/xfs/xfs_log_recover.c:1236 xlog_find_tail). Tail = BLOCK_LSN(h_tail_lsn).
- Clean detection `xlog_check_unmount_rec`: clean only if head == block after the record, h_num_logops == 1, and the first op header has XLOG_UNMOUNT_TRANS in oh_flags. Then `xfs_set_clean`. The clientid, the op length and the 0x556e magic are not checked (linux:fs/xfs/xfs_log_recover.c:1134 xlog_check_unmount_rec).
- Dirty: `xlog_verify_head` CRC-checks up to 8 (XLOG_MAX_ICLOGS) records at the head; failure -> WARN "Torn write (CRC failure) detected ...Truncating head block", head moves to the first bad record; no good record -> EIO (linux:fs/xfs/xfs_log_recover.c:1020 xlog_verify_head).
- `xlog_verify_tail`: CRC pass tail to head; failures within 8 records of the head advance the tail with WARN "Tail block overwrite detected", farther away fail the mount (linux:fs/xfs/xfs_log_recover.c:935 xlog_verify_tail).
- Out-of-range reads: "Invalid log block/length", EFSCORRUPTED (linux:fs/xfs/xfs_log_recover.c:120 xlog_do_io).
- `xlog_clear_stale_blocks` (not on a read-only log): writes empty records with cycle-1 after the head; head/tail cycle inconsistency -> EFSCORRUPTED (linux:fs/xfs/xfs_log_recover.c:1604 xlog_clear_stale_blocks). Runs on ro (not norecovery) mounts and for clean logs.
- v5: `xfs_log_check_lsn(sb_lsn)` false -> EINVAL, WARN "Metadata has LSN ahead" (linux:fs/xfs/xfs_log_recover.c:3448 xlog_recover; linux:fs/xfs/xfs_log.c:3467 xfs_log_check_lsn).
- Consequence for stubs: a wrong 0x556e magic still reads as clean (flag only); the stub that says dirty is not what v7.3 does.

## check: replay start and LOG_INCOMPAT bits
- `tail_blk != head_blk` starts replay; equal means nothing to do (linux:fs/xfs/xfs_log_recover.c:3432 xlog_recover). Dirty order: read-only device check, LOG_INCOMPAT check, "Starting recovery", `xlog_do_recover`.
- v5 and any bit in XFS_SB_FEAT_INCOMPAT_LOG_UNKNOWN (everything but LOG_XATTRS bit 0) -> three warnings, EINVAL, before anything is written; a clean log with unknown bits mounts; v4 not checked (linux:fs/xfs/xfs_log_recover.c:3475 xlog_recover; linux:fs/xfs/libxfs/xfs_format.h:425 XFS_SB_FEAT_INCOMPAT_LOG_XATTRS).
- With LOG_XATTRS clear, a logged ATTRI set/replace/remove fails validation at pass 2 (see attr check).
- After replay: shutdown -> EIO; sb re-read and re-verified (linux:fs/xfs/xfs_log_recover.c:3365 xlog_do_recover).

## check: unmount record
- Writer: op header clientid XFS_LOG, flags XLOG_UNMOUNT_TRANS, then xfs_unmount_log_format magic 0x556e; skipped on shutdown or sick counters (linux:fs/xfs/xfs_log.c:834 xlog_write_unmount_record; :917 xfs_log_unmount_write). Exact oh_len: `unobserved`.
- Reader: see tail check. An unmount op inside a replayed record: WARN "Unmount LR", transaction dropped (linux:fs/xfs/xfs_log_recover.c:2288 xlog_recovery_process_trans).

## check: record data, cycle words, wrap
- Records can wrap the log end; header and data are read in two parts (linux:fs/xfs/xfs_log_recover.c:3011 xlog_do_recovery_pass). A wrapped log (tail > head) replays tail to end, then 0 to head.
- On error buffers are submitted after a shutdown, so nothing partial is written back (linux:fs/xfs/xfs_log_recover.c:3011 xlog_do_recovery_pass).
- h_prev_block and h_lsn are not validated by the reader: `unobserved` beyond the functions read.

## check: op headers and transaction assembly
- `xlog_recover_process_data`: loops while `dp < end && num_logops`; header overrun -> "op header overrun" EFSCORRUPTED; a record count above the ops present ends at end of data with no error (linux:fs/xfs/xfs_log_recover.c:2479 xlog_recover_process_data).
- `xlog_recover_process_ophdr`: clientid not 0x69 or 0xaa -> "bad clientid" EFSCORRUPTED; `dp + len > end` -> "bad length" EFSCORRUPTED (linux:fs/xfs/xfs_log_recover.c:2395 xlog_recover_process_ophdr). Transaction found by oh_tid in 16 buckets; a non-START op for an unknown tid is SKIP (linux:fs/xfs/xfs_log_recover.c:2351 xlog_recover_ophdr_to_trans; linux:fs/xfs/libxfs/xfs_log_recover.h:92 XLOG_RHASH_SIZE).
- Flags: END masked off; WAS_CONT clears CONTINUE; 0 or CONTINUE adds a region; WAS_CONT appends; COMMIT commits; UNMOUNT WARN and skip; START or anything else -> "bad flag", EFSCORRUPTED (linux:fs/xfs/xfs_log_recover.c:2288 xlog_recovery_process_trans).
- A transaction never committed before the head is freed with no error.
- First region must start with TRAN magic 0x5452414e else "bad header magic number"; longer than the header -> "bad header length" (EFSCORRUPTED); th_type, th_num_items not validated (linux:fs/xfs/xfs_log_recover.c:2171 xlog_recover_add_to_trans; :2112 xlog_recover_add_to_cont_trans).
- Item region count: ilf_size 0 or above XLOG_MAX_REGIONS_IN_ITEM -> "bad number of regions", more regions than declared -> overflow, both EFSCORRUPTED. The XLOG_MAX_REGIONS_IN_ITEM value: `unobserved`.

## check: reorder, pass 1 and pass 2
- `xlog_recover_reorder_trans`: item with no regions -> "committed log item has no regions", EFSCORRUPTED; type not in the ops table -> "unrecognized type of log operation", EFSCORRUPTED (linux:fs/xfs/xfs_log_recover.c:1893 xlog_recover_reorder_trans). A commit with zero items is fine.
- Four lists: buffers (not cancel, not inode-buf), other items, inode-buf buffers, cancel buffers; icreate reorder rule is in `xfs_icreate_item.c` (`unobserved` its return).
- Item types with handlers: BUF, INODE, DQUOT, QUOTAOFF, ICREATE, EFI, EFD, RUI, RUD, CUI, CUD, BUI, BUD, ATTRI, ATTRD, XMI, XMD and the six RT variants (linux:fs/xfs/xfs_log_recover.c:1804 xlog_recover_item_ops). XFS_LI_IUNLINK 0x1238 has no handler: refused as unrecognized.
- Pass 1 builds the buffer-cancel table and the quotaoff flags; pass 2 replays in batches of 100 items (linux:fs/xfs/xfs_log_recover.c:2036 xlog_recover_commit_trans; :3326 xlog_do_log_recovery).

## check: buffer item (0x123c)
- Pass 1: `xfs_buf_log_check_iovec` failure -> "bad buffer log item size", EFSCORRUPTED (linux:fs/xfs/xfs_buf_item_recover.c:186 xlog_recover_buf_commit_pass1). CANCEL items go in a 64-bucket table keyed by (blkno, len) with a refcount (linux:fs/xfs/xfs_buf_item_recover.c:34 XLOG_BC_TABLE_SIZE).
- Pass 2: a cancel item drops one reference; a buffer whose key is in the table is SKIP (linux:fs/xfs/xfs_buf_item_recover.c:1030 xlog_recover_buf_commit_pass2).
- LSN rule: v4 always replays; v5 SKIP when the block's lsn is nonzero and >= current_lsn; unknown magic, remote-attr, dquot, inode blocks always replay (linux:fs/xfs/xfs_buf_item_recover.c:843 xlog_recover_get_buf_lsn).
- Bitmap bounds: a run past the buffer -> "Bad buffer log item dirty bitmap", EFSCORRUPTED (linux:fs/xfs/xfs_buf_item_recover.c:464 xlog_recover_do_reg_buffer).
- Inode buffers copy only di_next_unlinked; a logged 0 -> EFSCORRUPTED (linux:fs/xfs/xfs_buf_item_recover.c:625 xlog_recover_do_inode_buffer). Dquot buffers: SKIP if m_qflags is 0 or the type was quotaoff'd (linux:fs/xfs/xfs_buf_item_recover.c:575 xlog_recover_do_dquot_buffer). Primary sb buffer: grow/shrink checks (linux:fs/xfs/xfs_buf_item_recover.c:734 xlog_recover_do_primary_sb_buffer).
- Type check after replay, v5 only: unknown type -> WARN "Unknown buffer type", continue (linux:fs/xfs/xfs_buf_item_recover.c:216 xlog_recover_validate_buf_type; :419). The per-type magic table was not read: `unobserved`.

## check: inode item (0x123b)
- Order in `xlog_recover_inode_commit_pass2`: cancelled cluster buffer SKIP; bad on-disk magic EFSCORRUPTED; bad logged di_magic EFSCORRUPTED; v3 SKIP when on-disk lsn is newer than current_lsn; pre-v3 flushiter compare; regular file format not extents/btree, directory format not extents/btree/local -> EFSCORRUPTED; extent-count checks; di_forkoff > sb_inodesize EFSCORRUPTED; oversize log dinode EFSCORRUPTED (linux:fs/xfs/xfs_inode_item_recover.c:308 xlog_recover_inode_commit_pass2; :222 xlog_dinode_verify_extent_counts).
- ilf_size has ASSERTs only; an unknown attr-fork ilf_fields value -> "Invalid flag", EFSCORRUPTED (linux:fs/xfs/xfs_inode_item_recover.c:561 xlog_recover_inode_commit_pass2).
- After the copy `xfs_dinode_verify` failure -> "Bad dinode after recovery", EFSCORRUPTED (linux:fs/xfs/xfs_inode_item_recover.c:576 xlog_recover_inode_commit_pass2). DOWNER/AOWNER trigger an owner change of bmbt blocks.
- 32-bit ilf layouts are converted by `xfs_inode_item_format_convert` (body `unobserved`). ilf_boffset bounds: no check in the lines read: `unobserved`.

## check: icreate (0x123f)
- All failures return EINVAL with a warning: bad type, icl_size != 1, agno, agbno (0, NULLAGBLOCK or >= agblocks), isize, count 0, length, unsupported chunk length, count/length mismatch (linux:fs/xfs/xfs_icreate_item.c:140 xlog_recover_icreate_commit_pass2). Cancelled cluster buffers SKIP the item; partial cancellation WARNs.

## check: dquot (0x123d) and quotaoff (0x123e)
- Dquot: SKIP if m_qflags is 0 or the type was quotaoff'd; NULL or too-small dquot -> EFSCORRUPTED; `xfs_dquot_verify` failure -> EFSCORRUPTED; v5 SKIP if disk lsn >= current_lsn (linux:fs/xfs/xfs_dquot_item_recover.c:60 xlog_recover_dquot_commit_pass2).
- Quotaoff: pass 1 sets l_quotaoffs_flag; no pass 2 action, no flag validation (linux:fs/xfs/xfs_dquot_item_recover.c:190 xlog_recover_quotaoff_commit_pass1).

## check: extent-free intents (EFI/EFD and RT)
- Pass 2 EFI: short region -> EFSCORRUPTED; `xfs_efi_copy_format` accepts native, 32-bit and 64-bit extent layouts, else EFSCORRUPTED (linux:fs/xfs/xfs_extfree_item.c:858 xlog_recover_efi_commit_pass2; :184 xfs_efi_copy_format). EFD releases the EFI with the same id; size mismatch EFSCORRUPTED (linux:fs/xfs/xfs_extfree_item.c:955 xlog_recover_efd_commit_pass2).
- At finish each extent is verified (`xfs_efi_validate_ext`); bad -> EFSCORRUPTED and the mount fails with "Failed to recover intents" (linux:fs/xfs/xfs_extfree_item.c:611 xfs_efi_validate_ext).
- RT variants: validation by RT extent check; feature test `unobserved`.

## check: rmap and refcount intents
- RUI: pass 2 size must equal `xfs_rui_log_format_sizeof`; finish validates: rmapbt feature, flags within XFS_RMAP_EXTENT_FLAGS, valid type, valid owner or inode, valid file and fs extents; EFSCORRUPTED (linux:fs/xfs/xfs_rmap_item.c:740 xlog_recover_rui_commit_pass2; :468 xfs_rui_validate_map).
- CUI: needs reflink, valid type and extent (linux:fs/xfs/xfs_refcount_item.c:711 xlog_recover_cui_commit_pass2; :449 xfs_cui_validate_phys). Flag values: `unobserved`.

## check: bmap intents (0x1244)
- Pass 2: bui_nextents must be 1 and size must match, else EFSCORRUPTED (linux:fs/xfs/xfs_bmap_item.c:644 xlog_recover_bui_commit_pass2). Finish: flags, type MAP or UNMAP, `xfs_verify_ino`, file extent (linux:fs/xfs/xfs_bmap_item.c:419 xfs_bui_validate).

## check: attr intents (0x1246)
- `xfs_attri_validate`: op mask, filter mask, namespace, name length 1..XATTR_NAME_MAX, value-length rules per op, parent-pointer or logged-xattr feature per op, `xfs_verify_ino`; EFSCORRUPTED (linux:fs/xfs/xfs_attr_item.c:546 xfs_attri_validate). Op and filter flag values: `unobserved`.
- Pass 2: iovec count per op (PPTR_SET/REMOVE 3, SET/REPLACE 2 + value, REMOVE 2, PPTR_REPLACE 5) (linux:fs/xfs/xfs_attr_item.c:996 xlog_recover_attri_commit_pass2). Finish runs `xfs_attr_namecheck`. Later pass-2 lines: `unobserved`.

## check: exchange-mappings intents (0x1248)
- Pass 2: length and `__pad == 0` (linux:fs/xfs/xfs_exchmaps_item.c:563 xlog_recover_xmi_commit_pass2). `xfs_xmi_validate`: exchange-range feature, flags within XFS_EXCHMAPS_LOGGED_FLAGS, valid inodes and extents, SET_SIZES sizes non-negative (linux:fs/xfs/xfs_exchmaps_item.c:325 xfs_xmi_validate). Recover work body: `unobserved`.

## check: intent finish and unlinked lists
- `xlog_recover_process_intents` finishes each intent; error cancels the rest, alert "Failed to recover intents", log shutdown, REFUSE-MOUNT (linux:fs/xfs/xfs_log_recover.c:2600 xlog_recover_process_intents; :2674 xlog_recover_finish_intent).
- Unlinked lists: per AG, per bucket via `xfs_iget`; an error clears the AGI bucket and continues (linux:fs/xfs/xfs_log_recover.c:2732 xlog_recover_iunlink_bucket; :2692 xlog_recover_clear_agi_bucket; :2817 xlog_recover_iunlink_ag).

## check: external log device
- `logdev=` opens a separate buftarg; internal log uses the data target (linux:fs/xfs/xfs_super.c:478 xfs_open_devices). Recovery code is the same; I/O goes through l_targ (linux:fs/xfs/xfs_log_recover.c:120 xlog_do_io). Header uuid is the data sb uuid. A missing logdev with an external-log sb: `unobserved`.

## Summary
Sections written: 24. `unobserved` claims: see occurrences in text (about 25). Items without code: mkfs log writing, xfs_repair/logprint handling, older eras, per-type buffer magic table, XLOG_MAX_REGIONS_IN_ITEM.
