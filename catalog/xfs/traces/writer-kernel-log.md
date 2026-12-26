# Writer trace: the Linux driver as writer of the XFS log (linux v7.3)

Paths are under `linux:fs/xfs/`. Byte order: record headers and op headers are big-endian; item format structures are host order (little-endian on x86) except where noted. Nothing was run; what only a run can show is `unobserved`. `older:` eras are not traced.

## log: record layout, header fields, roundoff (v1/v2, l_sunit)

- Every iclog header is preset once: magic 0xFEEDbabe, `h_version` 2 if the filesystem has logv2 else 1, `h_size` = iclog size, `h_fmt`, `h_fs_uuid` = `sb_uuid` (`linux:fs/xfs/xfs_log.c:1427`, `:1429`, `:1430`, `linux:fs/xfs/libxfs/xfs_log_format.h:26`).
- Roundoff unit: `sb_logsunit` if logv2 and `> 1`; else `sb_logsectsize` if > 0; else 512 (`linux:fs/xfs/xfs_log.c:1364-1369`). A record's on-disk length is `roundup(hsize + ic_offset, unit)` (`:1686`).
- `h_len` = data bytes, **plus the roundoff on v2 only**; v1 `h_len` excludes it (`linux:fs/xfs/xfs_log.c:1761-1762`).
- `h_lsn` = (current cycle, current block) set on the first write into the iclog (`:2536`). `h_prev_block` = block of the previous record, set when the iclog is switched; the first record after a fresh log init has -1 in the in-core value (`:1359`, `:2726`).
- `h_tail_lsn` = in-core tail, stamped when the iclog is released for sync or marked FUA, only if still 0 (`:492`). The in-core tail is the oldest AIL item (`linux:fs/xfs/xfs_trans_ail.c:772`).
- The block pointer is rounded to the unit and wraps modulo the log size; the cycle is bumped, skipping 0xFEEDbabe (`linux:fs/xfs/xfs_log.c:2714-2752`).
- Wrong assumption: a small record is not 1 block long; with sunit set it is padded to the stripe unit.

## log: cycle words, extended headers, record CRC, wrap

- Each 512-byte data block (roundoff included) has its first word moved into `h_cycle_data` (or an extended header) and replaced by the record's cycle; each ext header gets `xh_cycle` (`linux:fs/xfs/xfs_log.c:1482`).
- Header count: the iclog's header size is `struct_size(h_ext, DIV_ROUND_UP(logbsize, 32768) - 1)` (`:1235`; `linux:fs/xfs/libxfs/xfs_log_format.h:33`). It follows the **mount's iclog size**, not the record length.
- A record straddling the physical end is split into two bios; every 512-byte block past the end has its cycle word incremented (skip magic) before the CRC is taken (`linux:fs/xfs/xfs_log.c:1667`, `:1728`).
- `h_crc` = crc32c over the record header up to `XLOG_REC_SIZE` (crc field zero), then the v2 ext headers that `size` needs, then `size` data bytes, cycle words as stored (`:1509`). `XLOG_REC_SIZE` depends on the build's arch layout (`linux:fs/xfs/libxfs/xfs_log_format.h:193-197`). Written for v4 filesystems too.
- A deliberately bad CRC exists only under DEBUG errortag `LOG_BAD_CRC` (`linux:fs/xfs/xfs_log.c:1784`).

## log: iclog size and count (logbsize, logbufs)

- Defaults: 8 iclogs, 32 KiB (`linux:fs/xfs/xfs_log.c:1235`).
- logv2 and `sb_logsunit` > 32 KiB and no `logbsize=`: iclog = sunit. An explicit `logbsize` below sunit fails the mount. v1 logs refuse `logbsize` > 32 KiB (`linux:fs/xfs/xfs_super.c:1104`).
- So a record with `h_size` > 32768 needs v2 log plus `logbsize=` 64k..256k, or a large sunit.

## log: op headers, transaction framing, continuation

- A CIL checkpoint is one on-disk transaction: op `START_TRANS` (len 0), op with `xfs_trans_header` (16 bytes), item regions, then a separate commit op (len 0, `COMMIT_TRANS`); clientid `XFS_TRANSACTION` (`linux:fs/xfs/xfs_log_cil.c:1233`, `:1186`; flags `linux:fs/xfs/libxfs/xfs_log_format.h:114`).
- The trans header is **host order**: magic, type `XFS_TRANS_CHECKPOINT` (40), tid, `th_num_items` = **number of regions (iovecs)**, not items (`linux:fs/xfs/xfs_log_cil.c:1260-1263`).
- All ops of a checkpoint carry the ticket's `oh_tid` (`linux:fs/xfs/xfs_log.c:1945`, `:1998`).
- Item regions are 8-byte aligned and zero-padded; `oh_len` is the padded length (`linux:fs/xfs/xfs_log_cil.c:435`, `:467`). Items are ordered by first-logged order id, not by commit of the last change (`:1287`, `:1308`).
- Split: when a region does not fit, the first part gets `CONTINUE_TRANS`; each following record starts with a new op header `WAS_CONT_TRANS` plus `CONTINUE_TRANS` or `END_TRANS`. A region is not started with 12 bytes or less left in the iclog (`linux:fs/xfs/xfs_log.c:1998`, `:2036`, `:2097`). A new write needs room for 2 op headers or moves to the next iclog (`:2590`).
- A split needs no special operation: any checkpoint larger than the iclog does it.

## log: when a checkpoint is written (force, sync transactions, background push)

- Commit only puts items in the CIL (`linux:fs/xfs/xfs_log_cil.c:1820`). Nothing reaches disk until a push.
- Pushes: log force (`linux:fs/xfs/xfs_log.c:2818`; `xfs_log_cil.c:1909`), a sync transaction (`XFS_TRANS_SYNC` forces the log at commit, `linux:fs/xfs/xfs_trans.c:876`), the 30 s log worker (`xfs_log.c:1292`; period `linux:fs/xfs/xfs_globals.c:19`), or background push when CIL space >= `min(logsize/8, BBTOB(4096 for v2, 512 for v1) << 4)`, i.e. 32 MiB (v2) / 4 MiB (v1) (`linux:fs/xfs/xfs_log_priv.h:392-396`, `linux:fs/xfs/xfs_log_cil.c:1629`).
- `wsync`/`dirsync` mounts make namespace operations synchronous (`linux:fs/xfs/xfs_inode.c:737`).
- The commit iclog gets FUA; a multi-iclog checkpoint also gets a preflush (`linux:fs/xfs/xfs_log_cil.c:1376`, `:1568-1581`).
- Wrong assumption: one operation = one record or one transaction. Many operations merge into one checkpoint and an object relogged several times appears once per checkpoint.

## fsync, directory fsync, sync, syncfs

- File fsync writes data, then forces the log to the inode's commit sequence (`fdatasync`: datasync sequence); with no log force it only flushes the device cache (`linux:fs/xfs/xfs_file.c:102`, `:125`). Directory fsync forces the log to the inode's commit sequence (`:69`; `linux:fs/xfs/xfs_inode.c:2675`).
- syncfs/`sync`: XFS only does a synchronous log force (`linux:fs/xfs/xfs_super.c:859`). Metadata is **not** written in place; the AIL writes it later. File data is written by the VFS (`unobserved`: VFS code not read).
- Wrong assumption: `sync` leaves a clean log. It leaves a dirty log with metadata still pending.

## AIL push and write-back

- The log worker pushes the whole AIL every 30 s (`linux:fs/xfs/xfs_log.c:1292`). Log space pressure also pushes (`unobserved` thresholds here).
- Inodes are flushed into their cluster buffer by `xfs_iflush` (`linux:fs/xfs/xfs_inode.c:2374`; push `linux:fs/xfs/xfs_inode_item.c:746`); v2 inodes bump `di_flushiter`, wrapping before DI_MAX_FLUSH (`xfs_inode.c:2469`).
- Buffers go through `linux:fs/xfs/xfs_buf_item.c:565`. Items with no push routine (intents) are reported pinned (`linux:fs/xfs/xfs_trans_ail.c:376-393`).
- So the in-place state at a shutdown is timing-dependent: finish the workload and shut down well under 30 s after mount, or treat in-place bytes as `unobserved`.

## shutdown: xfs_io shutdown with and without -f (GOINGFLAGS)

- `xfs_io -x -c 'shutdown'` sends `NOLOGFLUSH` (the default in xfs_io, `xfsprogs-dev:io/shutdown.c shutdown_f`); `-f` sends `LOGFLUSH`. The ioctl's `DEFAULT` value (freeze first) is **not** reachable from xfs_io.
- `LOGFLUSH`: `xfs_force_shutdown(SHUTDOWN_FORCE_UMOUNT)` (`linux:fs/xfs/xfs_fsops.c:463`), which forces the log synchronously before marking it dead (`linux:fs/xfs/xfs_log.c:3376`): committed transactions are in the log, no unmount record.
- `NOLOGFLUSH`: adds `SHUTDOWN_LOG_IO_ERROR` (`xfs_fsops.c:466`): no force. Only what earlier forces wrote is on disk; unforced CIL contents are lost.
- `DEFAULT`: `bdev_freeze` (quiesce) then shutdown: a covered log, metadata written in place (`xfs_fsops.c:456`).
- After shutdown the unmount writes no unmount record: the log is not writable (`linux:fs/xfs/xfs_log.c:917`).
- Wrong assumption: a shutdown after a flush always leaves replay work visible in place. Whether metadata was already written back depends on timing (AIL section).

## freeze, thaw, remount-ro

- Freeze: syncfs (log force), then `xfs_log_quiesce` (`linux:fs/xfs/xfs_super.c:1042`): force, `xfs_ail_push_all_sync`, wait, cover (`linux:fs/xfs/xfs_log.c:956`). **No unmount record**: a snapshot of a frozen fs looks dirty; replay is of superblock changes only.
- remount ro and ro mount after recovery call `xfs_log_clean` = quiesce + unmount record (`linux:fs/xfs/xfs_super.c:2165`, `linux:fs/xfs/xfs_mount.c:1175`, `xfs_log.c:992`).

## log covering (idle filesystem)

- The worker, when the CIL is empty, the AIL empty and iclogs idle, logs the superblock synchronously; after two such records the log is "covered" (`linux:fs/xfs/xfs_log.c:1098`, `:1292`; state machine `:2280-2310`). Quiesce does the same explicitly, at most twice, always once when lazy-count is on (`:1141`).
- A covered but not unmounted log ends in SB-buffer checkpoints with no unmount record; an idle mounted image is therefore not "clean".
- Log-incompat bits are cleared before the second covering commit (`:1271`) and at quiesce (`:956`), only after `xfs_set_done_with_log_incompat`, i.e. at unmount (`linux:fs/xfs/xfs_mount.c:1639`).

## unmount record

- Unmount: flush inodes (log force, AIL push, reclaim: `linux:fs/xfs/xfs_mount.c:613`), then `xfs_log_unmount` -> quiesce + unmount record (`xfs_mount.c:1362`, `linux:fs/xfs/xfs_log.c:1007`).
- Record: one op, clientid `XFS_LOG` (0xaa), flags `UNMOUNT_TRANS` 0x20, data = `xfs_unmount_log_format` with `magic` 0x556e **host order** ('nU' bytes on LE) (`linux:fs/xfs/xfs_log.c:834`; `linux:fs/xfs/libxfs/xfs_log_format.h:88`). No trans header, no commit op.
- Skipped when the log is not writable, shut down, or summary counters are flagged sick (DEBUG errortag `FORCE_SUMMARY_RECALC` too): the next mount then replays (`linux:fs/xfs/xfs_log.c:917-936`).
- The record's `h_tail_lsn` follows the covering records; the unmount record is the last record.

## item: buffer (0x123c)

- Format region: `xfs_buf_log_format` (type, `blf_size` = 1 + data regions, flags, `blf_len` in BB, `blf_blkno`, map size, bitmap, one bit per 128-byte chunk), then one region per **contiguous run** of dirty chunks (`linux:fs/xfs/xfs_buf_item.c:124`, `:278`, `:332`). All fields host order; data regions are raw buffer bytes (big-endian metadata).
- Map size = `DIV_ROUND_UP(DIV_ROUND_UP(len,128),32)` per segment (`:850`). A compound (discontiguous) buffer writes one format per segment (`:354`); a segment with no dirty bit is skipped unless stale.
- Buffer type: `blf_flags` bits 11-15 (`XFS_BLFT_*`), set by `xfs_trans_buf_set_type` (`linux:fs/xfs/xfs_trans_buf.c:722`; values `linux:fs/xfs/libxfs/xfs_log_format.h:563`). The writer sets it on v4 too (ASSERT `xfs_buf_item.c:354`); a case stating v4 = type 0 is `unobserved` against that assert.
- Ordered buffers write **nothing** (`linux:fs/xfs/xfs_buf_item.c:199-228`, `xfs_trans_buf.c:693`).
- Wrong assumption: the logged range is exactly the changed bytes. It is rounded to 128-byte chunks and accumulates across relogging until written back.

## item: buffer cancel (XFS_BLF_CANCEL)

- `xfs_trans_binval` (freeing a metadata block or inode cluster) sets CANCEL 0x2, clears INODE_BUF, the BLFT type and the bitmap (`linux:fs/xfs/xfs_trans_buf.c:565`). Written as the format structure alone, `blf_size` 1, no data regions (`linux:fs/xfs/xfs_buf_item.c:278`, `:199`). `blf_map_size` keeps its value with an all-zero map.
- A freed-then-reallocated block within one checkpoint relogs the same buffer item; whether the cancel survives depends on the checkpoint boundary (`unobserved`).

## item: inode cluster buffer (when an inode buffer is logged)

- Inode core changes are **not** logged as buffers; they are inode items. A buffer of inodes is logged for: unlinked-list pointer changes, v4 chunk allocation, chunk freeing (cancel).
- Unlinked list: `di_next_unlinked` is changed in the buffer and only those 4 bytes logged (`linux:fs/xfs/xfs_iunlink_item.c:51`; CRC recalculated in the buffer but outside the logged chunk). It is written only when a neighbour pointer must change: the first inode on an empty bucket already holds NULLAGINO, so only the AGI buffer is logged (`xfs_iunlink_item.c:140`, `linux:fs/xfs/libxfs/xfs_inode_util.c:520`).
- `XFS_BLF_INODE_BUF` (1) is set when the item is formatted if the buffer was marked inode-buf, except a v4 chunk being allocated in the current checkpoint (`linux:fs/xfs/xfs_buf_item.c:387`).
- A buffer with `INODE_ALLOC_BUF` keeps its first LSN in the AIL (`:789`).

## item: inode chunk allocation (icreate 0x123f) and freeing

- v3 inodes: one `xfs_icreate_log` region (28 bytes; type/size host order, `ag, agbno, count, isize, length, gen` **big-endian**) and the cluster buffers are ordered, so no inode bytes are logged (`linux:fs/xfs/libxfs/xfs_ialloc.c:296`, `:354`, `:413`; `linux:fs/xfs/xfs_icreate_item.c:88`; struct `xfs_log_format.h:1018`).
- v4: no icreate; each inode's `XFS_DINODE_SIZE` core is logged in the cluster buffers (`xfs_ialloc.c:296-413`).
- Freeing a chunk (`xfs_ifree_cluster`, `linux:fs/xfs/xfs_inode.c:1699`) logs a stale/cancel buffer per cluster (`:1780-1781`) plus the btree and extent-free changes.

## item: inode (0x123b)

- Format region `xfs_inode_log_format` (56 bytes, host order): `ilf_size` (regions: format + core + forks), `ilf_fields`, `ilf_asize`, `ilf_dsize`, `ilf_ino`, `ilfu_rdev`, `ilf_blkno` = daddr of the cluster buffer, `ilf_len` = cluster length in BB, `ilf_boffset` (`linux:fs/xfs/xfs_inode_item.c:648-660`; struct `xfs_log_format.h:287`).
- `ilf_fields` accumulates: bits of the last flush that has not completed are OR'ed back (`linux:fs/xfs/xfs_inode_item.c:102`); `XFS_ILOG_TIMESTAMP` is not written; `IVERSION` becomes CORE. The core is always logged.
- Precommit also sets the BIGTIME flag on a timestamp/core change on a bigtime fs (`:130`).
- Wrong assumption: an inode item shows only what the last operation changed.

## item: inode data and attr fork regions

- Extents: `DEXT`/`AEXT` region of 16-byte big-endian records; only when nextents > 0 (`linux:fs/xfs/xfs_inode_item.c:340`, `:420`).
- Btree root: `DBROOT`/`ABROOT` region is the **in-memory** `if_broot` (a `xfs_btree_block` header form), not the on-disk bmdr block (`:340`).
- Local: `DDATA`/`ADATA` raw fork bytes (8-byte padded in the op; `ilf_dsize`/`asize` = true length). A flag whose fork is empty is dropped.
- Device: `DEV` puts `sysv_encode_dev` in `ilfu_rdev`, no extra region (`:411`).
- No attr fork: A* bits cleared (`:648`).

## item: log dinode (host-order core)

- `xfs_log_dinode` is host order, so LE bytes in a LE log (`linux:fs/xfs/libxfs/xfs_log_format.h:403`; `linux:fs/xfs/xfs_inode_item.c:555`). `di_next_unlinked` is always NULLAGINO (`:586`).
- v3: `di_version` 3, `di_lsn` = the item's last LSN (not the record's LSN, 0 the first time: `:596`), `di_crc` 0, `di_uuid` = meta uuid. v2: `di_flushiter` (`:610`), 96-byte core; v3 is 176 bytes (`xfs_log_dinode_size`).
- Extent counters follow NREXT64 (`:540`); timestamps follow BIGTIME (`:495`).

## item: DOWNER and AOWNER (swapext)

- `XFS_ILOG_DOWNER` is set only by `swapext` of a v3 btree-format fork (`linux:fs/xfs/xfs_bmap_util.c:1439-1441`), in the non-rmapbt path (`:1694-1697`): **on an rmapbt filesystem (mkfs default) swapext moves extents with BUI instead and never sets DOWNER**. `xfs_io swapext` exists (`xfsprogs-dev:io/swapext.c`). No writer sets `AOWNER` in these paths (`unobserved` elsewhere).

## item: superblock buffer and counters

- Superblock changes are buffer items: `xfs_log_sb` logs the whole `xfs_dsb` (`linux:fs/xfs/libxfs/xfs_sb.c:1323`), with lazy counters summed into it; without lazy-count, deltas are applied per transaction.
- Label change (`xfs_io -c 'label -s X'`): sync commit of the SB buffer, then the buffer is written in place at once (`linux:fs/xfs/libxfs/xfs_sb.c:1468-1489`, `linux:fs/xfs/xfs_ioctl.c:1081`) and secondaries updated (`:1088`).

## item: AGF, AGFL, AGI, btree, directory, attr, symlink buffers

- Ordinary buffer items with their BLFT type (buffer section). Which block types a given operation touches is determined by the libxfs code of that operation, not read here; assume allocation -> AGF(+AGFL) and btree blocks; inode alloc/unlink -> AGI and inobt/finobt. v5 LSN fields inside buffers (`agf_lsn`, ...) are stamped at write-back with the buffer item's LSN (`linux:fs/xfs/libxfs/xfs_alloc.c:3348`), not in the log copy.

## item: dquot (0x123d) and quota buffers

- Dquot item: `xfs_dq_logformat` (host order: type, size 2, id, blkno, len 1, boffset) + a 136-byte `xfs_disk_dquot` in big-endian disk form (`linux:fs/xfs/xfs_dquot_item.c:45`; struct `xfs_log_format.h:954`).
- Allocating a dquot cluster logs the block as a buffer with `UDQUOT/PDQUOT/GDQUOT_BUF` 0x4/0x8/0x10 and BLFT type 1/2/3 (`linux:fs/xfs/xfs_dquot.c:250-286`, `linux:fs/xfs/xfs_trans_buf.c:764`).
- Requires quota accounting on the mount; which inode operations modify a dquot is `unobserved` (trans-dquot code not read).

## item: quotaoff (0x123e)

- **v7.3 logs no QUOTAOFF items.** `xfs_qm_scall_quotaoff` ignores accounting bits, clears enforcement only and syncs the superblock (`linux:fs/xfs/xfs_qm_syscalls.c:23-50`). The item exists only in recovery code. Needs an older kernel or a field edit.

## deferred operations: intent/done chain, relog, finish

- One transaction logs the intent, the roll commits it, the next transaction(s) log the done item and do the work (`linux:fs/xfs/libxfs/xfs_defer.c:277`, `:580`, `:655`). Partial progress (-EAGAIN) logs a new intent for the remainder in the same transaction as the done (`:597`).
- Long chains relog: an intent not in the current checkpoint and older than the AIL push target is replaced by a done plus a new intent (`:509`, `:532`, `:695`).
- Chains of several kinds are finished in queue order, newest work added by a finish going on the queue after (`:655`).

## intent and done in one checkpoint: both are dropped

- At commit of a done item, if its intent is **in the current CIL checkpoint**, the intent is whiteouted and the done item discarded: neither is written (`linux:fs/xfs/xfs_log_cil.c:1780`, `:1321`).
- Intent and done therefore appear only if a CIL push fell between the two transactions. An EFI/RUI/CUI/BUI/ATTRI/XMI without its done, or an intent in one record and done in a later one, is **not** a normal writer outcome: it needs DEBUG errortags (standard build host has DEBUG off: `linux:fs/xfs/xfs_error.h:41-54`) or lucky timing (`unobserved`), or a field edit.
- A shutdown does not stop a chain between those commits by itself in any controlled way.

## item: EFI/EFD (0x1236/0x1237) and realtime EFI_RT/EFD_RT

- Every freed data extent, including btree and bmbt blocks, is deferred through `xfs_free_extent_later` (`linux:fs/xfs/libxfs/xfs_alloc.c:2687`, `libxfs/xfs_bmap.c:606`, `:5140`).
- Layout: `efi_type, efi_size 1, efi_nextents, efi_id` then extents (`xfs_fsblock_t start, len`; 16 bytes each on 64-bit, 4 bytes pad) (`linux:fs/xfs/xfs_extfree_item.c:99`; `xfs_log_format.h:604`, `:632`). Max 16 extents per item (`xfs_extfree_item.h:17`); more extents make more items. EFD carries `efd_efi_id` (`xfs_extfree_item.c:456`). Realtime frees on rtgroups use the RT types (`:818` onwards); which needs a realtime device with rtgroups.

## item: RUI/RUD (0x1240/0x1241) and RT

- Queued only when rmapbt is on (`linux:fs/xfs/libxfs/xfs_rmap.c:2768-2813`, `:974`), by data and attr fork map/unmap/convert in normal writes, truncate, punch (`libxfs/xfs_bmap.c:1963`, `:2782`, `:5604`). Extent = `xfs_map_extent` (owner, startblock, startoff, len, flags) (`xfs_log_format.h:736`), max 16 per item (`xfs_rmap_item.h:36`).

## item: CUI/CUD (0x1242/0x1243) and RT

- Reflink share (increase), unmap of shared data (decrease), CoW staging alloc/free (`linux:fs/xfs/libxfs/xfs_refcount.c:1601-1617`, `:1979-1998`; `linux:fs/xfs/xfs_reflink.c:891`). Needs reflink. Extent = `xfs_phys_extent` (`xfs_log_format.h:800`), max 16 (`xfs_refcount_item.h:33`).

## item: BUI/BUD (0x1244/0x1245)

- Only `xfs_bmap_map_extent`/`unmap_extent` defer them: CoW remap at I/O completion (`linux:fs/xfs/xfs_reflink.c:890`, `:914`), reflink remap, swapext with rmapbt, exchange-mappings. **Plain writes do not log BUI.** Exactly 1 extent per item (`xfs_bmap_item.h:33`).

## item: ATTRI/ATTRD (0x1246/0x1247)

- Created only if `XFS_DA_OP_LOGGED` (`linux:fs/xfs/xfs_attr_item.c:430`). User/trusted/security attrs get it only under `#ifdef DEBUG` with sysfs `larp`=1 on v5 with reflink or rmapbt, which also sets `LOG_XATTRS` (`linux:fs/xfs/xfs_xattr.c:29-78`, `xfs_sysfs.c:244`). Parent-pointer operations always set it (`linux:fs/xfs/libxfs/xfs_parent.c:150`).
- **Shortform shortcut:** if the file already has a shortform attr fork and no remote value is needed, add/remove/replace is done directly in one transaction with no ATTRI (`linux:fs/xfs/libxfs/xfs_attr.c:1037-1077`). A parent filesystem creates files with an attr fork (`libxfs/xfs_inode_util.c:260`), so parent pointers on ordinary files are usually **not** logged as ATTRI; it happens once shortform overflows (-ENOSPC) or the fork is already leaf/node.
- Format: `alfi_op_flags` (SET 1, REMOVE 2, REPLACE 3, PPTR 4/5/6), name/value lengths or old/new name lengths, `alfi_igen`, filter; then name, new name, value, new value regions (`xfs_attr_item.c:225`, `:366`).

## item: XMI/XMD (0x1248/0x1249)

- Logged by exchange-range (`xfs_io exchangerange`, `xfsprogs-dev:io/exchrange.c`) on exchange-range filesystems; also online repair (`linux:fs/xfs/xfs_exchmaps_item.c:137`, `:500`). Flags `ATTR_FORK 1, SET_SIZES 2, INO1_WRITTEN 4, CLEAR_INO1_REFLINK 8, CLEAR_INO2_REFLINK 16` (`xfs_log_format.h:919-932`). The exchange unmaps/maps through BUI (`linux:fs/xfs/libxfs/xfs_exchmaps.c:390-401`). Same whiteout rule applies.

## log: what a dirty image contains after a mount + workload + shutdown

- After mkfs the log holds one record plus the unmount record (mkfs traces). A kernel mount appends at the head; with `shutdown -f` the log ends in the last checkpoint's commit record with no unmount record; with plain `shutdown` in whatever had already been forced.
- Records before the tail remain on disk as old data; head/tail are not stored anywhere but in record headers.
- Wrapped log: needs more log traffic than the log size; cycle numbers grow per wrap; exact cut points (torn record, split at wrap, head in a given place) cannot be chosen by the workload (`unobserved`; field edit or repeated attempts).
- Log item types/sizes and record counts for any given workload are `unobserved`: confirm with `xfs_logprint`.
