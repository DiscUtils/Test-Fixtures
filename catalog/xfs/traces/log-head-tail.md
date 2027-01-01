# Trace: where the log head and tail land (linux v7.3, xfsprogs-dev v7.3.0)

Forms given here by their words and not by a number were cases until 2026-12-27; [reduced.tsv](../reduced.tsv) has the case that stays for each.

Pointers: `linux:<path>:<line> <symbol>` and `xfsprogs-dev:<path>:<line> <symbol>`. Blocks are 512-byte log blocks from the log start; an LSN is
written `cycle:block`. "Repair" is xfs_repair, which reaches libxlog through zero_log. The single checks are in reader-kernel-log.md and
reader-repair-log.md; this trace walks them in order to a result. Everything here is read from code and, where the tables say so, run through a
small model of that code. No official program was run.

Four parts: 1 logs of the usual bases (`base:`), 2 head and tail after one edit (`search:`, `edit:`), 3 how to reach a check (`check:`),
4 in-place superblock writes (`operation:`).

# Part 1: Logs of the usual bases

## base: never mounted, mkfs.xfs defaults (v5) and crc=0
- mkfs clears the log with `libxfs_log_clear(..., XLOG_INIT_CYCLE, false)` (xfsprogs-dev:mkfs/xfs_mkfs.c:5643; xfsprogs-dev:libxfs/rdwr.c:1172 libxfs_log_clear). For the first cycle it writes one record and leaves the rest zero (xfsprogs-dev:libxfs/rdwr.c:1238 libxfs_log_clear).
- **Log record 0** is this record, at block 0. It is an unmount record: one op, no transaction, no item. There is no other record in the log.

| Block | Field | Value | Pointer |
|---|---|---|---|
| 0 | h_magicno, h_cycle | 0xFEEDbabe, 1 | xfsprogs-dev:libxfs/rdwr.c:1322 libxfs_log_header |
| 0 | h_version | 2; 1 only with `-l version=1` (crc=0 alone keeps 2) | xfsprogs-dev:libxfs/rdwr.c:1323 libxfs_log_header; xfsprogs-dev:mkfs/xfs_mkfs.c:6129 main |
| 0 | h_lsn, h_tail_lsn | 1:0, 1:0 | xfsprogs-dev:libxfs/rdwr.c:1216 libxfs_log_clear; :1330 libxfs_log_header |
| 0 | h_crc | 0, on v5 and v4 | xfsprogs-dev:libxfs/rdwr.c:1324 libxfs_log_header |
| 0 | h_prev_block, h_num_logops, h_fmt | -1, 1, XLOG_FMT | xfsprogs-dev:libxfs/rdwr.c:1325 libxfs_log_header |
| 0 | h_size | max(log stripe unit, 32768), also for version 1 | xfsprogs-dev:libxfs/rdwr.c:1328 libxfs_log_header |
| 0 | h_len | max(1024, stripe unit) minus the header blocks: 512 by default, 3584 with a 4 KiB log sector | xfsprogs-dev:libxfs/rdwr.c:1379 libxfs_log_header |
| 1 | op 0 | oh_tid 0xb0c0d0d0 (its first word is the cycle word 1 on disk), oh_len 8, oh_clientid 0xaa, oh_flags 0x20 (UNMOUNT), then magic 0x556e | xfsprogs-dev:libxfs/rdwr.c:120 unmount_record; :1385 libxfs_log_header |
| 2 to end | all | zero, cycle 0 | xfsprogs-dev:libxfs/rdwr.c:1199 libxfs_log_clear |

- Head 2, tail 2, clean, in the kernel and in repair (model: base F, no edit). With a 4 KiB log sector the record fills blocks 0 to 7 and head is 8; with a log stripe unit the record is as long as the unit and head is its size in blocks.
- A later cycle (`xfs_db logformat`, `xfs_repair -L`) fills the whole log instead: the first record at block 0 has cycle c, the rest are records of cycle c-1 (xfsprogs-dev:libxfs/rdwr.c:1246 libxfs_log_clear).

## base: mounted and cleanly unmounted once
- **Log record 0 is still the mkfs unmount record at block 0**, untouched, with h_crc 0 and no item. The driver takes it as the end of the log: it sets the tail and the head LSN to the block after it (linux:fs/xfs/xfs_log_recover.c:1179 xlog_check_unmount_rec) and goes on from there.
- **The first driver record starts at block 2** (8 with a 4 KiB log sector; the stripe unit in blocks with one).
- The mount itself writes up to 4096 empty headers from the head on: magic, h_cycle 0, h_len 0, h_num_logops 0, h_size 0, h_crc 0 (linux:fs/xfs/xfs_log_recover.c:1604 xlog_clear_stale_blocks; :1483 xlog_add_record). There is no test on the cycle distance, so every mount on a writable log device does it, also of a never written log. Blocks after the last driver record are therefore not zero: up to block 4097 they are header blocks of cycle 0, and zero after it.
- An unmount covers the log first: the superblock is logged and forced at least once with lazy counters, more often if changes were made (linux:fs/xfs/xfs_log.c:1141 xfs_log_cover; :2280 xlog_covered_state). Then the unmount record is written (linux:fs/xfs/xfs_log.c:834 xlog_write_unmount_record; :992 xfs_log_clean).

| Records, in order | Cycle | h_num_logops | What the ops carry | h_tail_lsn | h_crc |
|---|---|---|---|---|---|
| block 0: mkfs | 1 | 1 | unmount op | 1:0 | 0 |
| block 2 on: checkpoints of any changes | 1 | 5 or more in a whole checkpoint | START, transaction header, item regions, COMMIT | 1:2 for the first record | computed |
| covering checkpoint(s) | 1 | 5 | START, header, superblock buffer format, superblock region, COMMIT | the AIL minimum, or the LSN of the last commit when the AIL is empty (linux:fs/xfs/xfs_trans_ail.c:765) | computed |
| last: unmount record | 1 | 1 | op with clientid 0xaa, flags 0x20, oh_len 8, magic 0x556e in host order (linux:fs/xfs/xfs_log.c:843 xlog_write_unmount_record) | LSN of the last covering checkpoint's commit | computed |

- **h_crc is computed for v4 too**: `xlog_sync` calls `xlog_cksum` without a test of the superblock version (linux:fs/xfs/xfs_log.c:1774 xlog_sync). Only the xfsprogs writers (mkfs, xfs_db, xfs_repair) write h_crc 0 (xfsprogs-dev:libxfs/rdwr.c:1324 libxfs_log_header).
- h_len on a v2 log is the data length rounded up to the log's round-off (512, the log sector size or the stripe unit) (linux:fs/xfs/xfs_log.c:1759 xlog_sync; :1364 xlog_alloc_log). h_size is the iclog size, 32768 unless `logbsize` or a stripe unit changes it (linux:fs/xfs/xfs_log.c:1425 xlog_alloc_log).
- Head = the block after the unmount record = tail; clean (model: bases C and C3, no edit).
- How many records a mount without changes logs besides the covering checkpoint: `unobserved`.

## base: mounted, changed, shut down with the log flushed (dirty)
- Log record 0 is still the mkfs unmount record at block 0. It carries no item, and replay never reads it: the tail is 1:2 or later. An edit meant for "the record with the item" has to name a record from block 2 on.
- The first driver record starts at block 2 and its h_tail_lsn is 1:2, its own start, because the tail was set to the head at mount (linux:fs/xfs/xfs_log_recover.c:1182 xlog_check_unmount_rec). As long as nothing was written back, later records have tail 1:2 as well. The tail is never block 0.
- Order of ops of a checkpoint: op 0 START, length 0, flags 0x01 (linux:fs/xfs/xfs_log_cil.c:1245); op 1 the 16-byte transaction header, flags 0 (linux:fs/xfs/xfs_log_cil.c:1255); then per item its format region first and its data regions after it; last a COMMIT op, length 0, flags 0x02 (linux:fs/xfs/xfs_log_cil.c:1191).
- The smallest whole checkpoint has 5 ops (START, header, a format region, a data region, COMMIT), or 4 when its only item has one region (an intent, a buffer cancel).
- A record is an iclog, not a checkpoint. A large checkpoint runs over several records; then only the first holds START and the header, only the last holds COMMIT, and a region cut at the record end is continued with the CONTINUE and WAS_CONT flags. A small record may hold several checkpoints. "At least 5 ops" holds for a record that has a whole checkpoint, not for every record.
- Cycle 1, h_crc computed (v4 and v5), h_version 2, h_size 32768 by default, as above. No unmount record. Shutdown with a log flush forces the log first (linux:fs/xfs/xfs_log.c:3376), so completed transactions are in it.
- Head = the block after the last record; tail = its h_tail_lsn; dirty in the kernel, "valuable metadata changes" and exit 2 in repair (model: bases D1, D3 and L12, no edit).
- The hand-built forms of a never mounted log with one record that wraps or fills it are the exception: there record 0 at block 0 is the edited mkfs record and does hold the transaction. In them the tail record, the last record and the only record are the same one.

# Part 2: Head and tail after one edit

## search: the kernel's steps, in order
1. `xlog_find_zeroed` (linux:fs/xfs/xfs_log_recover.c:1389 xlog_find_zeroed). Cycle of block 0 is 0: "totally zeroed log", head 0, nothing else read (:1412). Cycle of the last block not 0: the log is fully written, step 2b (:1423). Else it is partly zeroed: the head candidate is the first cycle-0 block (:1430), moved back to the first cycle-0 block in the 4096 blocks before it (:1453).
2. a. Partly zeroed: `xlog_find_verify_log_record` looks back for a header magic; if h_len plus the header blocks do not end at the candidate, the head becomes the start of that header (linux:fs/xfs/xfs_log_recover.c:394 xlog_find_verify_log_record; :475). No header at all: EIO (:1465).
   b. Fully written: `xlog_find_head` finds where the cycle drops, checks the 4096 blocks before it for the stop cycle, then does the same header test over 512 blocks (linux:fs/xfs/xfs_log_recover.c:498 xlog_find_head; :633; :699). A head equal to the log size is returned as 0 (:735).
   `xlog_get_cycle` takes h_cycle only behind the exact magic; else it returns the block's first word (linux:fs/xfs/libxfs/xfs_log_format.h:76 xlog_get_cycle). So magic 0 is cycle 0, and another magic value is an odd cycle number.
   The uuid of that last header is compared here, on clean logs too (linux:fs/xfs/xfs_log_recover.c:463 xlog_find_verify_log_record).
3. `xlog_find_tail`: head 0 with cycle 0 in block 0 ends the search, clean (linux:fs/xfs/xfs_log_recover.c:1260 xlog_find_tail). Else `xlog_rseek_logrec_hdr` takes the last header before the head, wrapping if needed (:1277); the tail is its h_tail_lsn block (:1286); `xlog_set_state` takes the cycle from its h_cycle, plus 1 if the search wrapped (:1193 xlog_set_state).
4. `xlog_check_unmount_rec`: clean only if the record ends at the head, h_num_logops is 1 and the first op has the UNMOUNT flag (linux:fs/xfs/xfs_log_recover.c:1165 xlog_check_unmount_rec; :1173). Then tail = head and no CRC, version, h_fmt or length check follows.
5. Not clean: `xlog_verify_head` runs a CRC pass over the last 8 records (linux:fs/xfs/xfs_log_recover.c:1020 xlog_verify_head; :1046). A bad CRC or a bad header there is not a refusal: "Torn write (CRC failure) detected at log block 0x%llx. Truncating head block from 0x%llx." (:1067), the head becomes the start of the bad record and the tail comes from the record before it. Then `xlog_verify_tail` runs the CRC pass from the tail to the head (:935 xlog_verify_tail). A bad record at most 8 * h_size bytes past the head moves the tail to the next record ("Tail block (0x%llx) overwrite detected. Updated to 0x%llx", :998); one further away fails the mount with "failed to locate log tail" (:981; :1368).
6. After a truncation the unmount test runs again (linux:fs/xfs/xfs_log_recover.c:1322 xlog_find_tail). **If the record before the bad one is the mkfs unmount record, the log is now clean: the mount works, nothing is replayed and the changes are lost.**
7. `xlog_clear_stale_blocks`, on a writable log device, tests head against tail with the h_tail_lsn as stored, for clean logs as well: same cycle needs head block >= tail block; else head block < tail block and head cycle = tail cycle + 1; else EFSCORRUPTED and "failed to locate log tail" (linux:fs/xfs/xfs_log_recover.c:1633 xlog_clear_stale_blocks; :1644).
8. v5: superblock sb_lsn must not be ahead of the head found, else EINVAL (linux:fs/xfs/xfs_log_recover.c:3448 xlog_recover). This also stops a log that an edit made "clean" at an earlier block.
9. Dirty: `xlog_do_recovery_pass`, passes 1 and 2, from tail to head (linux:fs/xfs/xfs_log_recover.c:3011 xlog_do_recovery_pass).

## search: libxlog's steps, as zero_log calls it
- `zero_log` calls `xlog_find_tail` (xfsprogs-dev:repair/phase2.c:28 zero_log). It uses the same steps 1 to 4 with these differences:
  - Partly zeroed log and block 0's cycle not 1: "Log inconsistent or not a log (last==0, first!=1)", EINVAL (xfsprogs-dev:libxlog/xfs_log_recover.c:910 xlog_find_zeroed). The kernel has no such test.
  - Header blocks in the length test come from h_size alone, without h_version; h_size 0 gives 0 header blocks, so the test fails and the head moves back (xfsprogs-dev:libxlog/xfs_log_recover.c:367 xlog_find_verify_log_record). In the kernel h_size 0 gives 1 (linux:fs/xfs/xfs_log_recover.c:369 xlog_logrec_hblks).
  - A uuid mismatch prints "* ERROR: mismatched uuid in log", takes the log's uuid into the in-core superblock and goes on (xfsprogs-dev:libxlog/util.c:70 header_check_uuid).
  - No CRC pass, no `xlog_verify_head` or `xlog_verify_tail`; `xlog_clear_stale_blocks` does nothing (xfsprogs-dev:libxlog/xfs_log_recover.c:12). `xlog_valid_rec_header` and `xlog_do_recovery_pass` are in the library, but repair does not call them (xfsprogs-dev:libxlog/xfs_log_recover.c:1366 xlog_valid_rec_header).
- What zero_log then does:
  - **error**: "zero_log: cannot find log head/tail (xlog_find_tail=%d)", then "ERROR: The log head and/or tail cannot be discovered", exit 2; with -n or -L it goes on (xfsprogs-dev:repair/phase2.c:46 zero_log; :50).
  - **dirty** (head != tail): "ERROR: The filesystem has valuable metadata changes in a log which needs to be replayed", exit 2 (xfsprogs-dev:repair/phase2.c:73 zero_log). -n prints an ALERT and goes on (:68), -L prints an ALERT and clears the log (:64; :92).
  - **clean**: goes on with the log as it is. On v5 a log position not above the highest metadata LSN seen makes repair write a new log at that cycle plus 3 (xfsprogs-dev:repair/xfs_repair.c:755 format_log_max_lsn). A log found "clean" at 1:0 is always rewritten this way unless every LSN seen is lower.
- phase7.c has nothing about head or tail. `xfs_db` uses the same search through `xlog_is_dirty`: error "ERROR: cannot find log head/tail, run xfs_repair", dirty "ERROR: The filesystem has valuable metadata changes in a log" (xfsprogs-dev:libxlog/util.c:46 xlog_is_dirty; xfsprogs-dev:db/sb.c:251 sb_logcheck). `logformat` prints "could not find log head/tail" or "The log is dirty. Please mount to replay the log." (xfsprogs-dev:db/logformat.c:75). `xfs_logprint` starts from the same search (xfsprogs-dev:logprint/log_print_trans.c:39).

## search: version tests that exist and those that do not
- Exists: h_version exactly 2 with LOGV2, exactly 1 without (linux:fs/xfs/xfs_log_recover.c:2981 xlog_valid_rec_header). It runs in every recovery pass, so only on a dirty log. 3 is refused too.
- Exists: the V2 bit of h_version, only to decide whether h_size above 32768 adds header blocks (linux:fs/xfs/xfs_log_recover.c:369 xlog_logrec_hblks; xfsprogs-dev:libxlog/xfs_log_recover.c:786 xlog_find_tail).
- Does not exist: any h_version test in xlog_find_zeroed, xlog_find_head, xlog_rseek_logrec_hdr or xlog_check_unmount_rec, and any in repair's path. A clean log with a wrong h_version mounts and repairs without a message.

## edit: how to read the tables
- Log: 20480 blocks, 512-byte log sector, mkfs record at 0, 4096 empty cycle-0 headers written by the mount except in F and H. Driver records in the model are 2 blocks each (1 header, 1 data) with 5 ops. Real records are longer; the block numbers move, the outcome per position does not.
- Bases: **F** never mounted. **H** the only record, at block 0, is a dirty transaction (a hand-built form). **C** clean: driver record at 2, unmount record at 4. **C3** clean: records at 2, 4, 6, unmount record at 8. **D1** dirty: one driver record at 2. **D3** dirty: records at 2, 4, 6. **L12** dirty: 12 records at 2 to 24, so 2 to 8 are more than 8 records before the head.
- Cell: `K` kernel, `R` repair, `head/tail`. `clean`: mounts, or repair goes on. `dirty`: replays (kernel; the first and last replayed record follow) or exit 2 (repair). `=` the same as without the edit. `rec:` the record CRC was recomputed after the edit, `stale:` it was not; no prefix: no difference. `v5:`/`v4:` only where they differ.
- `torn@b`: "Torn write" warning, head truncated to b. `tail>b`: "Tail block overwrite detected", tail moved to b. `zeroed`: "totally zeroed log" is printed.
- Kernel refusals (mount fails with "log mount/recovery failed: error %d", linux:fs/xfs/xfs_log.c:623 xfs_log_mount):

| Code | Text and error | Pointer |
|---|---|---|
| NOHDR | "empty log check failed", EIO | linux:fs/xfs/xfs_log_recover.c:1465 xlog_find_zeroed; :513 xlog_find_head |
| UUIDM | "log has mismatched uuid - can't recover", then "empty log check failed" (partly zeroed log) or "failed to find log head", EFSCORRUPTED | linux:fs/xfs/xfs_log_recover.c:253 xlog_header_check_mount |
| STALE | "failed to locate log tail", EFSCORRUPTED, from the head/tail test of step 7 | linux:fs/xfs/xfs_log_recover.c:1633 xlog_clear_stale_blocks |
| TAIL | "failed to locate log tail", EFSBADCRC or EFSCORRUPTED, from the CRC pass of step 5 | linux:fs/xfs/xfs_log_recover.c:981 xlog_verify_tail |
| LSN | "Metadata has LSN (%d:%d) ahead of current LSN", EINVAL (v5) | linux:fs/xfs/xfs_log_recover.c:3448 xlog_recover; linux:fs/xfs/xfs_log.c:3467 xfs_log_check_lsn |
| CRC | "log record CRC mismatch", EFSCORRUPTED (v5) | linux:fs/xfs/xfs_log_recover.c:2937 xlog_recover_process |
| FMT | "dirty log written in incompatible format - can't recover", EIO | linux:fs/xfs/xfs_log_recover.c:220 xlog_header_check_recover; :2496 xlog_recover_process_data |
| UUIDR | "dirty log entry has mismatched uuid - can't recover", EIO | linux:fs/xfs/xfs_log_recover.c:226 xlog_header_check_recover |
| OPS | the bytes after the last op are read as an op header: "bad clientid 0x0", EFSCORRUPTED, if they are zero. No error if the ops end exactly at h_len, because the loop stops there | linux:fs/xfs/xfs_log_recover.c:2410 xlog_recover_process_ophdr; :2500 xlog_recover_process_data |
| UNINIT | the search finds no record and the caller goes on with a block number it never set; result `unobserved` | linux:fs/xfs/xfs_log_recover.c:1046 xlog_verify_head; :957 xlog_verify_tail |

- Repair errors: **NOTLOG** "Log inconsistent or not a log (last==0, first!=1)", EINVAL, then zero_log's "cannot find log head/tail", exit 2.
- Edit values: "magic other" is 0x12345678 (the value 1 in block 0 is the exception: it reads as cycle 1, so repair gets EIO instead of NOTLOG when no other header follows). "h_len over" is 1 MiB. "h_size 64K" stands for any h_size above 32768 on a LOGV2 log, 262656 too. A nonzero h_size up to 32768 changes no header block count; it has an effect only in the tail record, when it is smaller than an h_len. "tail = own block", "tail = head", "tail past head" (1000), "tail = log size" and "tail inside a record" (3) set the block of h_tail_lsn and keep its cycle.

## edit: mkfs record at block 0
| Edit | F (block 0) | H (block 0) | C (block 0) | D3 (block 0) |
|---|---|---|---|---|
| (no edit) | K clean 2/2<br>R clean 2/2 | K dirty 2/0, replays 0<br>R dirty 2/0 | K clean 6/6<br>R clean 6/6 | K dirty 8/2, replays 2 to 6<br>R dirty 8/2 |
| h_magicno 0 | K zeroed, clean 0/0<br>R clean 0/0 | K zeroed, clean 0/0<br>R clean 0/0 | K v5: zeroed, LSN; v4: zeroed, clean 0/0<br>R clean 0/0 | K zeroed, clean 0/0<br>R clean 0/0 |
| h_magicno other | K NOHDR<br>R NOTLOG | K NOHDR<br>R NOTLOG | K =<br>R NOTLOG | K =<br>R NOTLOG |
| h_cycle 0 | K zeroed, clean 0/0<br>R clean 0/0 | K zeroed, clean 0/0<br>R clean 0/0 | K v5: zeroed, LSN; v4: zeroed, clean 0/0<br>R clean 0/0 | K zeroed, clean 0/0<br>R clean 0/0 |
| h_cycle +1 (or more) | K STALE<br>R NOTLOG | K rec: STALE; stale: torn@0, STALE<br>R NOTLOG | K =<br>R NOTLOG | K =<br>R NOTLOG |
| h_version 1 or 3 | = | K torn@0, STALE<br>R = | = | = |
| h_len 0 | K zeroed, torn@0, STALE<br>R clean 0/0 | K zeroed, torn@0, STALE<br>R clean 0/0 | = | = |
| h_len +512 | K zeroed, STALE<br>R clean 0/0 | K zeroed, STALE<br>R clean 0/0 | = | = |
| h_len over | K zeroed, torn@0, STALE<br>R clean 0/0 | K zeroed, torn@0, STALE<br>R clean 0/0 | = | = |
| h_size 0 | K =<br>R clean 0/0 | K torn@0, STALE<br>R clean 0/0 | = | = |
| h_size 64K | K zeroed, STALE<br>R clean 0/0 | K zeroed, STALE<br>R clean 0/0 | = | = |
| h_lsn | = | K rec: =; stale: torn@0, STALE<br>R = | = | = |
| h_tail_lsn: tail = own block | = | K rec: =; stale: torn@0, STALE<br>R = | = | = |
| h_tail_lsn: tail = head | = | K rec: UNINIT; stale: torn@0, TAIL<br>R clean 2/2 | = | = |
| h_tail_lsn: tail past head | K STALE<br>R = | K rec: tail>0, STALE; stale: torn@0, TAIL<br>R dirty 2/1000 | = | = |
| h_tail_lsn: tail = log size | K STALE<br>R = | K rec: tail>0, STALE; stale: torn@0, TAIL<br>R dirty 2/20480 | = | = |
| h_tail_lsn: tail inside a record | K STALE<br>R = | K rec: tail>0, STALE; stale: torn@0, TAIL<br>R dirty 2/3 | = | = |
| h_tail_lsn: cycle 0 | K STALE<br>R = | K rec: STALE; stale: torn@0, STALE<br>R = | = | = |
| h_tail_lsn: cycle +1 | K STALE<br>R = | K rec: STALE; stale: torn@0, clean 0/0<br>R = | = | = |
| h_crc wrong, not 0 | = | K torn@0, STALE<br>R = | = | = |
| h_crc 0 | = | K v5: CRC; v4: =<br>R = | = | = |
| h_num_logops 0 | K rec: dirty 2/0, replays 0; stale: v5 CRC, v4 dirty 2/0, replays 0<br>R dirty 2/0 | K rec: =; stale: torn@0, STALE<br>R = | = | = |
| h_num_logops +1 | K rec: OPS; stale: v5 CRC, v4 OPS<br>R dirty 2/0 | K rec: OPS; stale: torn@0, STALE<br>R = | = | = |
| h_fmt other | = | K rec: FMT; stale: torn@0, STALE<br>R = | = | = |
| h_fs_uuid other | K UUIDM<br>R uuid text, clean 2/2 | K UUIDM<br>R uuid text, dirty 2/0 | = | = |
| h_fs_uuid null | = | K rec: UUIDR; stale: torn@0, STALE<br>R = | = | = |
| header block zeroed | K zeroed, clean 0/0<br>R clean 0/0 | K zeroed, clean 0/0<br>R clean 0/0 | K v5: zeroed, LSN; v4: zeroed, clean 0/0<br>R clean 0/0 | K zeroed, clean 0/0<br>R clean 0/0 |
| data block cycle word 0 | K zeroed, STALE<br>R clean 0/0 | K zeroed, STALE<br>R clean 0/0 | K zeroed, torn@4090, TAIL<br>R clean 0/0 | K zeroed, torn@4090, TAIL<br>R clean 0/0 |
| data block cycle word +1 | = | K rec: =; stale: torn@0, STALE<br>R = | = | = |
| data block cycle word 7 | = | K rec: =; stale: torn@0, STALE<br>R = | = | = |

- On F, h_len, h_size and data-word edits make the head fall back to block 0, whose cycle is 1, not 0. The search goes on, wraps, finds block 0 again and sets cycle 2; step 7 then refuses. Repair sees head 0 = tail 0 and calls the log clean.
- Once a driver record exists, only a block 0 record that starts or holds a cycle-0 block matters to the kernel, and to repair also a cycle other than 1.

## edit: first driver record (block 2)
| Edit | C (block 2) | D1 (block 2) | D3 (block 2) | L12 (block 2) |
|---|---|---|---|---|
| (no edit) | K clean 6/6<br>R clean 6/6 | K dirty 4/2, replays 2<br>R dirty 4/2 | K dirty 8/2, replays 2 to 6<br>R dirty 8/2 | K dirty 26/2, replays 2 to 24<br>R dirty 26/2 |
| h_magicno 0 | K clean 2/2<br>R clean 2/2 | K clean 2/2<br>R clean 2/2 | K clean 2/2<br>R clean 2/2 | K clean 2/2<br>R clean 2/2 |
| h_magicno other | = | K zeroed, torn@4090, TAIL<br>R clean 0/0 | K tail>4, dirty 8/4, replays 4 to 6<br>R = | K tail>4, dirty 26/4, replays 4 to 24<br>R = |
| h_cycle 0 | K clean 2/2<br>R clean 2/2 | K clean 2/2<br>R clean 2/2 | K clean 2/2<br>R clean 2/2 | K clean 2/2<br>R clean 2/2 |
| h_cycle +1 (or more) | = | K rec: STALE; stale: torn@2, clean 2/2<br>R = | K rec: =; stale: torn@2, clean 2/2<br>R = | K rec: =; stale: TAIL<br>R = |
| h_version 1 or 3 | = | K torn@2, clean 2/2<br>R = | K torn@2, clean 2/2<br>R = | K TAIL<br>R = |
| h_len 0 | = | K clean 2/2<br>R clean 2/2 | K torn@2, clean 2/2<br>R = | K TAIL<br>R = |
| h_len +512 | = | K clean 2/2<br>R clean 2/2 | K rec: torn@5, dirty 5/2, replays 2; stale: torn@2, clean 2/2<br>R = | K TAIL<br>R = |
| h_len over | = | K clean 2/2<br>R clean 2/2 | K torn@2, clean 2/2<br>R = | K TAIL<br>R = |
| h_size 0 | = | K torn@2, clean 2/2<br>R clean 2/2 | K torn@2, clean 2/2<br>R = | K TAIL<br>R = |
| h_size 64K | = | K clean 2/2<br>R clean 2/2 | K rec: torn@5, dirty 5/2, replays 2; stale: torn@2, clean 2/2<br>R = | K TAIL<br>R = |
| h_lsn | = | K rec: =; stale: torn@2, clean 2/2<br>R = | K rec: =; stale: torn@2, clean 2/2<br>R = | K rec: =; stale: TAIL<br>R = |
| h_tail_lsn: tail = own block | = | K rec: =; stale: torn@2, clean 2/2<br>R = | K rec: =; stale: torn@2, clean 2/2<br>R = | K rec: =; stale: TAIL<br>R = |
| h_tail_lsn: tail = head | = | K torn@4092, TAIL<br>R clean 4/4 | K rec: =; stale: torn@2, clean 2/2<br>R = | K rec: =; stale: TAIL<br>R = |
| h_tail_lsn: tail past head | = | K torn@4092, TAIL<br>R dirty 4/1000 | K rec: =; stale: torn@2, clean 2/2<br>R = | K rec: =; stale: TAIL<br>R = |
| h_tail_lsn: tail = log size | = | K rec: tail>0, STALE; stale: torn@2, clean 2/2<br>R dirty 4/20480 | K rec: =; stale: torn@2, clean 2/2<br>R = | K rec: =; stale: TAIL<br>R = |
| h_tail_lsn: tail inside a record | = | K UNINIT<br>R dirty 4/3 | K rec: =; stale: torn@2, clean 2/2<br>R = | K rec: =; stale: TAIL<br>R = |
| h_tail_lsn: cycle 0 | = | K rec: STALE; stale: torn@2, clean 2/2<br>R = | K rec: =; stale: torn@2, clean 2/2<br>R = | K rec: =; stale: TAIL<br>R = |
| h_tail_lsn: cycle +1 | = | K rec: STALE; stale: torn@2, clean 2/2<br>R = | K rec: =; stale: torn@2, clean 2/2<br>R = | K rec: =; stale: TAIL<br>R = |
| h_crc wrong, not 0 | = | K torn@2, clean 2/2<br>R = | K torn@2, clean 2/2<br>R = | K TAIL<br>R = |
| h_crc 0 | = | K v5: CRC; v4: =<br>R = | K v5: CRC; v4: =<br>R = | K v5: CRC; v4: =<br>R = |
| h_num_logops 0 | = | K rec: =; stale: torn@2, clean 2/2<br>R = | K rec: =; stale: torn@2, clean 2/2<br>R = | K rec: =; stale: TAIL<br>R = |
| h_num_logops +1 | = | K rec: OPS; stale: torn@2, clean 2/2<br>R = | K rec: OPS; stale: torn@2, clean 2/2<br>R = | K rec: OPS; stale: TAIL<br>R = |
| h_fmt other | = | K rec: FMT; stale: torn@2, clean 2/2<br>R = | K rec: FMT; stale: torn@2, clean 2/2<br>R = | K rec: FMT; stale: TAIL<br>R = |
| h_fs_uuid other | = | K UUIDM<br>R uuid text, dirty 4/2 | K rec: UUIDR; stale: torn@2, clean 2/2<br>R = | K rec: UUIDR; stale: TAIL<br>R = |
| h_fs_uuid null | = | K rec: UUIDR; stale: torn@2, clean 2/2<br>R = | K rec: UUIDR; stale: torn@2, clean 2/2<br>R = | K rec: UUIDR; stale: TAIL<br>R = |
| header block zeroed | K clean 2/2<br>R clean 2/2 | K clean 2/2<br>R clean 2/2 | K clean 2/2<br>R clean 2/2 | K clean 2/2<br>R clean 2/2 |
| data block cycle word 0 | K clean 2/2<br>R clean 2/2 | K clean 2/2<br>R clean 2/2 | K clean 2/2<br>R clean 2/2 | K clean 2/2<br>R clean 2/2 |
| data block cycle word +1 | = | K rec: =; stale: torn@2, clean 2/2<br>R = | K rec: =; stale: torn@2, clean 2/2<br>R = | K rec: =; stale: TAIL<br>R = |
| data block cycle word 7 | = | K rec: =; stale: torn@2, clean 2/2<br>R = | K rec: =; stale: torn@2, clean 2/2<br>R = | K rec: =; stale: TAIL<br>R = |

- On C the head falls back to 1:2, and the mount works only because the superblock's sb_lsn there is 1:2 as well. With a later covering checkpoint a v5 mount ends in LSN.
- D1 is the usual small base: its one record is both first and last. Most edits of it give a mount that succeeds with the changes lost, not a refusal, unless the CRC is recomputed.

## edit: a middle record
| Edit | C3 (block 4) | D3 (block 4) | L12 (block 6) |
|---|---|---|---|
| (no edit) | K clean 10/10<br>R clean 10/10 | K dirty 8/2, replays 2 to 6<br>R dirty 8/2 | K dirty 26/2, replays 2 to 24<br>R dirty 26/2 |
| h_magicno 0 | K v5: LSN; v4: dirty 4/2, replays 2<br>R dirty 4/2 | K dirty 4/2, replays 2<br>R dirty 4/2 | K dirty 6/2, replays 2 to 4<br>R dirty 6/2 |
| h_magicno other | = | K torn@4, dirty 4/2, replays 2<br>R = | K TAIL<br>R = |
| h_cycle 0 | K v5: LSN; v4: dirty 4/2, replays 2<br>R dirty 4/2 | K dirty 4/2, replays 2<br>R dirty 4/2 | K dirty 6/2, replays 2 to 4<br>R dirty 6/2 |
| h_cycle +1 (or more) | = | K rec: =; stale: torn@4, dirty 4/2, replays 2<br>R = | K rec: =; stale: TAIL<br>R = |
| h_version 1 or 3 | = | K torn@4, dirty 4/2, replays 2<br>R = | K TAIL<br>R = |
| h_len 0 | = | K torn@4, dirty 4/2, replays 2<br>R = | K TAIL<br>R = |
| h_len +512 | = | K rec: torn@7, dirty 7/2, replays 2 to 4; stale: torn@4, dirty 4/2, replays 2<br>R = | K TAIL<br>R = |
| h_len over | = | K torn@4, dirty 4/2, replays 2<br>R = | K TAIL<br>R = |
| h_size 0 | = | K rec: =; stale: torn@4, dirty 4/2, replays 2<br>R = | K rec: =; stale: TAIL<br>R = |
| h_size 64K | = | K rec: =; stale: torn@4, dirty 4/2, replays 2<br>R = | K rec: =; stale: TAIL<br>R = |
| h_lsn | = | K rec: =; stale: torn@4, dirty 4/2, replays 2<br>R = | K rec: =; stale: TAIL<br>R = |
| h_tail_lsn: tail = own block | = | K rec: =; stale: torn@4, dirty 4/2, replays 2<br>R = | K rec: =; stale: TAIL<br>R = |
| h_tail_lsn: tail = head | = | K rec: =; stale: torn@4, dirty 4/2, replays 2<br>R = | K rec: =; stale: TAIL<br>R = |
| h_tail_lsn: tail past head | = | K rec: =; stale: torn@4, dirty 4/2, replays 2<br>R = | K rec: =; stale: TAIL<br>R = |
| h_tail_lsn: tail = log size | = | K rec: =; stale: torn@4, dirty 4/2, replays 2<br>R = | K rec: =; stale: TAIL<br>R = |
| h_tail_lsn: tail inside a record | = | K rec: =; stale: torn@4, dirty 4/2, replays 2<br>R = | K rec: =; stale: TAIL<br>R = |
| h_tail_lsn: cycle 0 | = | K rec: =; stale: torn@4, dirty 4/2, replays 2<br>R = | K rec: =; stale: TAIL<br>R = |
| h_tail_lsn: cycle +1 | = | K rec: =; stale: torn@4, dirty 4/2, replays 2<br>R = | K rec: =; stale: TAIL<br>R = |
| h_crc wrong, not 0 | = | K torn@4, dirty 4/2, replays 2<br>R = | K TAIL<br>R = |
| h_crc 0 | = | K v5: CRC; v4: =<br>R = | K v5: CRC; v4: =<br>R = |
| h_num_logops 0 | = | K rec: =; stale: torn@4, dirty 4/2, replays 2<br>R = | K rec: =; stale: TAIL<br>R = |
| h_num_logops +1 | = | K rec: OPS; stale: torn@4, dirty 4/2, replays 2<br>R = | K rec: OPS; stale: TAIL<br>R = |
| h_fmt other | = | K rec: FMT; stale: torn@4, dirty 4/2, replays 2<br>R = | K rec: FMT; stale: TAIL<br>R = |
| h_fs_uuid other | = | K rec: UUIDR; stale: torn@4, dirty 4/2, replays 2<br>R = | K rec: UUIDR; stale: TAIL<br>R = |
| h_fs_uuid null | = | K rec: UUIDR; stale: torn@4, dirty 4/2, replays 2<br>R = | K rec: UUIDR; stale: TAIL<br>R = |
| header block zeroed | K v5: LSN; v4: dirty 4/2, replays 2<br>R dirty 4/2 | K dirty 4/2, replays 2<br>R dirty 4/2 | K dirty 6/2, replays 2 to 4<br>R dirty 6/2 |
| data block cycle word 0 | K v5: LSN; v4: dirty 4/2, replays 2<br>R dirty 4/2 | K dirty 4/2, replays 2<br>R dirty 4/2 | K dirty 6/2, replays 2 to 4<br>R dirty 6/2 |
| data block cycle word +1 | = | K rec: =; stale: torn@4, dirty 4/2, replays 2<br>R = | K rec: =; stale: TAIL<br>R = |
| data block cycle word 7 | = | K rec: =; stale: torn@4, dirty 4/2, replays 2<br>R = | K rec: =; stale: TAIL<br>R = |

- Within the 4096 blocks before the head a cycle-0 block truncates the log there without any message, in the kernel and in repair. A zeroed data block moves the head to the start of its record. A zeroed block more than 4096 blocks before the head can be missed, or the binary search may land on it: `unobserved` per position.

## edit: last record before the head
| Edit | C (block 4) | D1 (block 2) | D3 (block 6) |
|---|---|---|---|
| (no edit) | K clean 6/6<br>R clean 6/6 | K dirty 4/2, replays 2<br>R dirty 4/2 | K dirty 8/2, replays 2 to 6<br>R dirty 8/2 |
| h_magicno 0 | K dirty 4/2, replays 2<br>R dirty 4/2 | K clean 2/2<br>R clean 2/2 | K dirty 6/2, replays 2 to 4<br>R dirty 6/2 |
| h_magicno other | K clean 2/2<br>R clean 2/2 | K zeroed, torn@4090, TAIL<br>R clean 0/0 | K dirty 4/2, replays 2<br>R dirty 4/2 |
| h_cycle 0 | K dirty 4/2, replays 2<br>R dirty 4/2 | K clean 2/2<br>R clean 2/2 | K dirty 6/2, replays 2 to 4<br>R dirty 6/2 |
| h_cycle +1 (or more) | K STALE<br>R = | K rec: STALE; stale: torn@2, clean 2/2<br>R = | K rec: STALE; stale: torn@6, dirty 6/2, replays 2 to 4<br>R = |
| h_version 1 or 3 | = | K torn@2, clean 2/2<br>R = | K torn@6, dirty 6/2, replays 2 to 4<br>R = |
| h_len 0 | K dirty 4/2, replays 2<br>R dirty 4/2 | K clean 2/2<br>R clean 2/2 | K dirty 6/2, replays 2 to 4<br>R dirty 6/2 |
| h_len +512 | K dirty 4/2, replays 2<br>R dirty 4/2 | K clean 2/2<br>R clean 2/2 | K dirty 6/2, replays 2 to 4<br>R dirty 6/2 |
| h_len over | K dirty 4/2, replays 2<br>R dirty 4/2 | K clean 2/2<br>R clean 2/2 | K dirty 6/2, replays 2 to 4<br>R dirty 6/2 |
| h_size 0 | K =<br>R dirty 4/2 | K torn@2, clean 2/2<br>R clean 2/2 | K rec: =; stale: torn@6, dirty 6/2, replays 2 to 4<br>R dirty 6/2 |
| h_size 64K | K dirty 4/2, replays 2<br>R dirty 4/2 | K clean 2/2<br>R clean 2/2 | K dirty 6/2, replays 2 to 4<br>R dirty 6/2 |
| h_lsn | = | K rec: =; stale: torn@2, clean 2/2<br>R = | K rec: =; stale: torn@6, dirty 6/2, replays 2 to 4<br>R = |
| h_tail_lsn: tail = own block | = | K rec: =; stale: torn@2, clean 2/2<br>R = | K rec: dirty 8/6, replays 6; stale: torn@6, dirty 6/2, replays 2 to 4<br>R dirty 8/6 |
| h_tail_lsn: tail = head | = | K torn@4092, TAIL<br>R clean 4/4 | K torn@4094, TAIL<br>R clean 8/8 |
| h_tail_lsn: tail past head | K STALE<br>R = | K torn@4092, TAIL<br>R dirty 4/1000 | K torn@4094, TAIL<br>R dirty 8/1000 |
| h_tail_lsn: tail = log size | K STALE<br>R = | K rec: tail>0, STALE; stale: torn@2, clean 2/2<br>R dirty 4/20480 | K rec: tail>0, STALE; stale: torn@6, dirty 6/2, replays 2 to 4<br>R dirty 8/20480 |
| h_tail_lsn: tail inside a record | = | K UNINIT<br>R dirty 4/3 | K rec: tail>4, dirty 8/4, replays 4 to 6; stale: torn@6, dirty 6/2, replays 2 to 4<br>R dirty 8/3 |
| h_tail_lsn: cycle 0 | K STALE<br>R = | K rec: STALE; stale: torn@2, clean 2/2<br>R = | K rec: STALE; stale: torn@6, dirty 6/2, replays 2 to 4<br>R = |
| h_tail_lsn: cycle +1 | K STALE<br>R = | K rec: STALE; stale: torn@2, clean 2/2<br>R = | K rec: STALE; stale: torn@6, dirty 6/2, replays 2 to 4<br>R = |
| h_crc wrong, not 0 | = | K torn@2, clean 2/2<br>R = | K torn@6, dirty 6/2, replays 2 to 4<br>R = |
| h_crc 0 | = | K v5: CRC; v4: =<br>R = | K v5: CRC; v4: =<br>R = |
| h_num_logops 0 | K rec: dirty 6/2, replays 2 to 4; stale: torn@4, dirty 4/2, replays 2<br>R dirty 6/2 | K rec: =; stale: torn@2, clean 2/2<br>R = | K rec: =; stale: torn@6, dirty 6/2, replays 2 to 4<br>R = |
| h_num_logops +1 | K rec: OPS; stale: torn@4, dirty 4/2, replays 2<br>R dirty 6/2 | K rec: OPS; stale: torn@2, clean 2/2<br>R = | K rec: OPS; stale: torn@6, dirty 6/2, replays 2 to 4<br>R = |
| h_fmt other | = | K rec: FMT; stale: torn@2, clean 2/2<br>R = | K rec: FMT; stale: torn@6, dirty 6/2, replays 2 to 4<br>R = |
| h_fs_uuid other | K UUIDM<br>R uuid text, clean 6/6 | K UUIDM<br>R uuid text, dirty 4/2 | K UUIDM<br>R uuid text, dirty 8/2 |
| h_fs_uuid null | = | K rec: UUIDR; stale: torn@2, clean 2/2<br>R = | K rec: UUIDR; stale: torn@6, dirty 6/2, replays 2 to 4<br>R = |
| header block zeroed | K dirty 4/2, replays 2<br>R dirty 4/2 | K clean 2/2<br>R clean 2/2 | K dirty 6/2, replays 2 to 4<br>R dirty 6/2 |
| data block cycle word 0 | K dirty 4/2, replays 2<br>R dirty 4/2 | K clean 2/2<br>R clean 2/2 | K dirty 6/2, replays 2 to 4<br>R dirty 6/2 |
| data block cycle word +1 | = | K rec: =; stale: torn@2, clean 2/2<br>R = | K rec: =; stale: torn@6, dirty 6/2, replays 2 to 4<br>R = |
| data block cycle word 7 | = | K rec: =; stale: torn@2, clean 2/2<br>R = | K rec: =; stale: torn@6, dirty 6/2, replays 2 to 4<br>R = |

- C edits the unmount record (block 4), D1 the only record (block 2), D3 the record at block 6.
- "magic other" moves the head one record further back than magic 0: the backward scan passes the damaged header, meets the previous one and finds that it does not end at the head.
- An h_cycle or h_tail_lsn edit with a good CRC is refused by step 7, also in a clean log; the same edit with a stale CRC in a dirty log is a torn write and mostly only truncates.

## edit: fully written (wrapped) log
Model base W: cycle 3 up to head 8192, cycle 2 after it, tail 2:12288, records of 4 blocks. Edits not named have the outcome of the tables above.

| Edit and position | Kernel | Repair |
|---|---|---|
| Last record: magic 0, magic other, zeroed header | dirty, head 8184 (one record more is lost), tail 12288 | the same, exit 2 |
| Last record: h_cycle 0 or other | rec: STALE; stale: torn@8188 | dirty at 8192, exit 2 |
| Last record: h_len, h_size 64K | dirty, head 8188 | the same, exit 2 |
| Last record: data word = the previous cycle | dirty, head 8188, no message | the same, exit 2 |
| Last record: data word 0 or a later cycle | rec: no effect; stale: torn@8188 | no effect |
| Last record: tail block at or before the head, tail cycle other | rec: STALE; stale: torn@8188 | exit 2 (clean when tail = head) |
| Last record: tail block = log size | rec: `tail>0`, dirty 8192/0, replays from block 0 only; stale: torn@8188 | dirty, exit 2 |
| Last record: h_fs_uuid other | UUIDM with "failed to find log head" | prints the mismatch, exit 2 |
| Middle record more than 8 records back: magic 0, zeroed header | TAIL (the head does not move, cycle 0 is not the stop cycle) | no effect |
| Middle record: data word = the previous cycle, within 4096 blocks of the head | dirty, head = start of that record, no message | the same |
| Tail record far from the head: bad header or CRC | TAIL; magic 0, magic other or a zeroed header instead moves the tail to the next record | no effect |
| Tail record at most 8 * h_size bytes past the head: bad header or CRC | `tail>` next record, replays from there | no effect |
| Block 0: magic 0, h_cycle 0, zeroed | head 0, `zeroed`, clean; v5 refuses with LSN if sb_lsn is above 1:0 | clean at 0; v5 rewrites the log |
| Block 0: h_cycle or magic other | as a middle record | no effect; NOTLOG is not reached, the last block's cycle is not 0 |

- An unmount record that ends exactly at the last log block: the head is returned as 0 (linux:fs/xfs/xfs_log_recover.c:735 xlog_find_head), the backward search wraps to the unmount record, the block after it modulo the log size is 0, so the log is clean, and the cycle is raised by 1 because of the wrap (linux:fs/xfs/xfs_log_recover.c:1162 xlog_check_unmount_rec; :1193 xlog_set_state).

# Part 3: How to reach a check

## check: record header checks of xlog_valid_rec_header (magic, version, h_len)
- Not reached on a clean log. In the last 8 records the CRC pass meets the bad header first and truncates the head (part 2, step 5).
- Position that reaches it as a refusal: a dirty log with more than 8 records between tail and head, the edit in a record before the last 8, and that record more than 8 * h_size bytes (512 blocks by default) from the head, counted from the head on past the log end. The CRC may be recomputed or left stale; the header test runs before the CRC. The text is "failed to locate log tail" with EFSCORRUPTED, from the CRC pass of xlog_verify_tail, not from replay (linux:fs/xfs/xfs_log_recover.c:981 xlog_verify_tail; :2963 xlog_valid_rec_header).
- The same test in the replay passes cannot be the first to fail: xlog_verify_tail has run it over the same records just before.
- h_magicno: use a value other than 0, or the head moves instead (partly zeroed log).
- Block number above the log size (linux:fs/xfs/xfs_log_recover.c:2996 xlog_valid_rec_header): not reached by one edit of h_tail_lsn; xlog_verify_tail first looks for a record from there, wraps to block 0 and moves the tail (:957 xlog_verify_tail).

## check: h_size workaround ("invalid iclog size")
- Tested on the tail record only, with h_len > h_size, h_len <= the mount's logbsize and h_num_logops 1 (linux:fs/xfs/xfs_log_recover.c:3068 xlog_do_recovery_pass). A driver record that holds a checkpoint has more ops, so h_size 0 in it fails the h_len test instead.
- To reach it: a tail record with one op that is not the last record of a clean log, for example a record with a single continued region. h_size below h_len, CRC recomputed.

## check: record CRC, refusal at replay
- A wrong nonzero h_crc never gets there: it truncates (last 8 records), moves the tail, or fails in xlog_verify_tail.
- **h_crc = 0 in any replayed record of a v5 log** passes every CRC pass, which skips a zero h_crc (linux:fs/xfs/xfs_log_recover.c:2925 xlog_recover_process), and fails in pass 1 with "log record CRC mismatch: found 0x0", EFSCORRUPTED (:2937; :2950). On v4 h_crc 0 is accepted without a message.
- v4 with a wrong nonzero h_crc: the same truncation as v5; the replay-time branch that only warns is hidden behind it.

## check: torn write, truncation and lost changes
- Any CRC or header error in the last 8 records of a dirty log, CRC left stale (linux:fs/xfs/xfs_log_recover.c:1067 xlog_verify_head). To see a replay after it, the bad record must not be the first driver record: use at least two driver records and edit the last.

## check: h_fmt and h_fs_uuid at replay
- Any replayed record of a dirty log, CRC recomputed (v4: or h_crc 0) (linux:fs/xfs/xfs_log_recover.c:209 xlog_header_check_recover). Stale, it is a torn write.
- h_fs_uuid: use a replayed record that is not the last one; the last one is refused earlier, by the mount-time check (linux:fs/xfs/xfs_log_recover.c:463 xlog_find_verify_log_record). A null uuid passes the mount-time check with a warning and then fails at replay (:246 xlog_header_check_mount; :226 xlog_header_check_recover).

## check: h_fs_uuid at mount
- The last record before the head, clean or dirty, any CRC (linux:fs/xfs/xfs_log_recover.c:463 xlog_find_verify_log_record). In a middle record of a clean log it is never read.

## check: h_num_logops
- Overstated: dirty log, any replayed record, CRC recomputed, and free bytes after the last op within h_len (linux:fs/xfs/xfs_log_recover.c:2500 xlog_recover_process_data; code OPS).
- Understated (also 0): the ops left out are not replayed and nothing is reported; a transaction without its COMMIT op is dropped at the end of the pass (linux:fs/xfs/xfs_log_recover.c:3301 xlog_do_recovery_pass).
- Unmount record with a value other than 1: the log is dirty. CRC recomputed, the record is replayed (0 ops: nothing happens; 2 ops: OPS). CRC stale, the head is truncated to the unmount record and the log is replayed from its tail.

## check: op header checks (clientid, length, flags, header overrun)
- Dirty log, a record from the tail to the head, **not block 0** on a base the driver wrote, CRC recomputed (v4: or 0). Stale, the edit is hidden behind the torn write.
- clientid and length are tested before the transaction lookup, so any op will do (linux:fs/xfs/xfs_log_recover.c:2410 xlog_recover_process_ophdr; :2422). Flags and region checks need an op of a transaction whose START was seen in a replayed record; an op of an unknown tid is skipped (:2371 xlog_recover_ophdr_to_trans).
- "op header overrun" (linux:fs/xfs/xfs_log_recover.c:2504 xlog_recover_process_data): h_len must end less than 12 bytes after the last op, with h_num_logops one too high. In the last record keep h_len within the same number of blocks, or the head moves.
- When the op sits on a 512-byte boundary its first word is a cycle word on disk; edit h_cycle_data instead.

## check: transaction header and item checks
- The same conditions. th_magic, the header length and the number of regions are in the ops after START (linux:fs/xfs/xfs_log_recover.c:2171 xlog_recover_add_to_trans; :2112 xlog_recover_add_to_cont_trans). Item checks run in pass 1 or 2 after the COMMIT op, so the COMMIT must be in a replayed record.
- The test for more regions than announced cannot be reached: a full item starts a new one first (linux:fs/xfs/xfs_log_recover.c:2240 xlog_recover_add_to_trans).

## check: stale cycle words in the data
- Replay copies h_cycle_data over the first word of each data block and never compares the word on disk (linux:fs/xfs/xfs_log_recover.c:2956 xlog_recover_process). A wrong word has an effect only through the head search (cycle 0 or the stop cycle) or the CRC; the CRC covers the words as stored.

## check: head and tail test of xlog_clear_stale_blocks
- Last record, clean or dirty, h_cycle or h_tail_lsn; CRC recomputed when dirty, any CRC when clean (linux:fs/xfs/xfs_log_recover.c:1604 xlog_clear_stale_blocks). Not reached with a read-only log device (linux:fs/xfs/xfs_log_recover.c:1361 xlog_find_tail) or with norecovery.

## check: xlog_do_io range check
- "Invalid log block/length" (linux:fs/xfs/xfs_log_recover.c:129 xlog_do_io) needs a record whose data runs over the log end while the pass is not in its wrapped part. h_len must still be at most h_size, so the header must lie within h_size of the log end. A partly zeroed log has no such record. In a fully written one xlog_verify_tail meets it first, so the text is followed by "failed to locate log tail". An example base: `unobserved`.

## check: repair's errors
- NOTLOG: block 0 of a log whose last block has cycle 0, h_cycle not 0 or 1, or a wrong nonzero magic; any CRC (xfsprogs-dev:libxlog/xfs_log_recover.c:910 xlog_find_zeroed).
- "couldn't find sync record" (xfsprogs-dev:libxlog/xfs_log_recover.c:743 xlog_find_tail): not reached by any single edit in the tables; the header search fails earlier or finds an older header.
- Repair never reads h_crc, h_fmt, h_lsn's block, an op other than the last record's first, or any record but the last one before the head and block 0. For all those edits the result is the base's own: clean or "valuable metadata changes".

# Part 4: In-place superblock writes

## operation: online label change
- `xfs_ioc_setlabel` calls `xfs_sync_sb_buf` (linux:fs/xfs/xfs_ioctl.c:1081 xfs_ioc_setlabel): a synchronous transaction logs the superblock, then the buffer is written in place at once (linux:fs/xfs/libxfs/xfs_sb.c:1482 xfs_sync_sb_buf; :1489), then the rt superblock (:1494) and all secondaries (linux:fs/xfs/xfs_ioctl.c:1088 xfs_ioc_setlabel).
- The write verifier sets sb_lsn on v5 to the log item's li_lsn, the LSN of the record that holds the checkpoint's START (linux:fs/xfs/libxfs/xfs_sb.c:1179 xfs_sb_write_verify; linux:fs/xfs/xfs_log_cil.c:1053).
- **So after a label change and a shutdown, replay on v5 skips the logged superblock buffer**: sb_lsn on disk equals the LSN of the checkpoint, and the test is `lsn >= current_lsn` (linux:fs/xfs/xfs_buf_item_recover.c:1082; :936). Earlier logged superblock buffers are skipped too; one logged later is applied. An edit of the logged superblock is not seen unless sb_lsn on disk is lowered as well (0 disables the test) with sb_crc recomputed.
- v4 has no such test for the superblock and always applies the buffer (linux:fs/xfs/xfs_buf_item_recover.c:857).

## operation: growfs
- Data growfs logs the superblock in a synchronous transaction and does not write the primary in place (linux:fs/xfs/xfs_fsops.c:180). The secondaries are written in place afterwards (linux:fs/xfs/xfs_fsops.c:331).
- Growfs and shutdown leave the old primary on disk; its sb_lsn is older than the checkpoint, so replay applies the logged buffer and the in-core geometry follows (linux:fs/xfs/xfs_buf_item_recover.c:734). This is the base for checks of the logged superblock.
- Realtime growfs writes the rt superblock and its copies in place (linux:fs/xfs/xfs_rtalloc.c:850; :1516); the primary is only logged (linux:fs/xfs/xfs_rtalloc.c:1068).

## operation: first use of a log-incompat feature
- `xfs_add_incompat_log_feature` forces the log, sets the bit and writes the primary in place **before** it logs it (linux:fs/xfs/xfs_mount.c:1605 xfs_add_incompat_log_feature), then logs it with `xfs_sync_sb` (:1620). So the in-place write cannot have the LSN of that later checkpoint, and replay applies it. The sb_lsn it does write when no superblock was logged before in this mount: `unobserved`.
- Clearing the bits changes only the in-core copy (linux:fs/xfs/xfs_mount.c:1639 xfs_clear_incompat_log_features); the next logged superblock takes it to disk.

## operation: superblock logged only
- Other superblock changes (mount-time updates, quota flags, attr and fork version bits, remount) use `xfs_log_sb` or `xfs_sync_sb` with no write (linux:fs/xfs/xfs_mount.c:1115; linux:fs/xfs/xfs_qm.c:1680; linux:fs/xfs/libxfs/xfs_attr_leaf.c:811; linux:fs/xfs/libxfs/xfs_bmap.c:1077; linux:fs/xfs/xfs_super.c:2079). The in-place superblock follows when the AIL is pushed.

## operation: write-back, freeze, unmount, idle covering
- The AIL push writes the superblock buffer like any other. Unmount, freeze and a read-only remount push the whole AIL (linux:fs/xfs/xfs_log.c:956 xfs_log_quiesce; :983); the log worker logs the superblock on an idle filesystem (linux:fs/xfs/xfs_log.c:1313 xfs_log_worker).
- After a clean unmount sb_lsn on disk is the LSN of the last covering checkpoint. This is why an edit that moves the head of a clean v5 log to an earlier block ends in LSN (C3 in the tables).
- A dirty base needs its shutdown soon after the change: if the worker or an AIL push ran first, the in-place superblock may already have the checkpoint's LSN. How often that happens in a build: `unobserved`.

## Notes on earlier traces
- writer-kernel-log.md says that after mkfs "the log holds one record plus the unmount record". It is one record, and that record is the unmount record.
- reader-kernel-log.md gives h_version, h_len and CRC failures as refusals. For the last 8 records of a dirty log the result is a truncated head, as in part 2.

## Summary
- Sections: 31. Table rows generated from the model: 120. `unobserved` claims: 6. Items without code: 0.
