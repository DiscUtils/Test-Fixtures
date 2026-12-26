# Trace: reader-repair-log (xfs_repair and xfs_logprint, log handling)

Tags: xfsprogs-dev v7.3.0 (X: = xfsprogs-dev:). Kernel replay is traced in reader-kernel-log, not here. Older eras: none named; `unobserved`.

## check: xfs_repair phase 2 log location (internal / external, -l)
- Phase 2 entry: X:repair/phase2.c:505 tests `sb_logstart`; zero means external log.
- External log and no `-l`: `do_error("This filesystem has an external log.  Specify log device with the -l option.")`, X:repair/phase2.c:508 do_error. do_error ends in exit(1) (X:repair/xfs_repair.c do_error). Verdict: aborted.
- External log with `-l`: prints "Phase 2 - using external log on %s", X:repair/phase2.c:511. Option parse: X:repair/xfs_repair.c:383 `log_name = optarg; log_spec = 1`.
- Internal log: "Phase 2 - using internal log", X:repair/phase2.c:513. `-l` given on an internal-log fs: unobserved (not tested in phase2.c).
- `-f` marks data/log as files (X:repair/xfs_repair.c `isa_file`); the rules' command line uses it.
- xlog_init (X:libxlog/util.c:15 xlog_init): l_logBBsize = sb_logblocks in BB, l_logBBstart = daddr of sb_logstart (0 for external: log starts at block 0 of the log device), sector size from sb_logsectlog when the SECTOR feature is set (util.c:26).

## check: superblock log geometry (verify_sb_loginfo, log sector)
- X:repair/sb.c:300 verify_sb_loginfo returns false when: (CRC/v5 only) `sb_logblocks == 0`, `> XFS_MAX_LOG_BLOCKS` (1M blocks, X:libxfs/xfs_fs.h:261), or log bytes `> XFS_MAX_LOG_BYTES`; (v4 and v5) `sb_logsunit > 1` and not a multiple of `sb_blocksize`.
- X:repair/sb.c:456 `sb_logsunit > XLOG_MAX_RECORD_BSIZE` also fails; X:repair/sb.c:461 a false verify_sb_loginfo gives `XR_BAD_LOG_GEOMETRY` (message "inconsistent log geometry information", X:repair/xfs_repair.c:164).
- X:repair/sb.c:464-485 (SECTOR feature set): `sb_logsectsize == 0`, log2 outside XFS_MIN/MAX_SECTORSIZE_LOG, or `sb_logsectlog` not log2 of `sb_logsectsize` gives `XR_BAD_SECT_SIZE_DATA`.
- Bad primary with good secondaries (secondary search): unobserved for this unit.
- Sb without SECTOR bit but non-zero `sb_logsectsize`/`sb_logsectlog`: X:repair/agheader.c:597-602 zeroes them (a repair; with `-n` a warning only).
- Minimum log size: X:repair/phase2.c:403 `libxfs_log_calc_minimum_size` sits in the geometry-upgrade path, not the plain repair path; verdict for sb_logblocks below the minimum is `unobserved`.
- Internal log extent is marked in use in the in-core block map: X:repair/incore.c:338-341 set_bmap_ext (XR_E_INUSE_FS), only when `sb_logstart != 0`.

## check: dirty log refusal (xlog_find_tail, head != tail)
- Path: phase 2 -> X:repair/phase2.c:527 zero_log -> :36 xlog_init -> :44 xlog_find_tail (X:libxlog/xfs_log_recover.c:671).
- Dirty means `head_blk != tail_blk` (X:repair/phase2.c:60). On a clean unmount the last record is one unmount op and xlog_find_tail moves `tail_blk` to the block after it (X:libxlog/xfs_log_recover.c xlog_find_tail, `after_umount_blk`, XLOG_UNMOUNT_TRANS).
- Outcomes for head != tail:
  - no `-n`, `-L` given: ALERT "valuable metadata changes in a log which is being destroyed" and go on to zeroing (X:repair/phase2.c:62-66).
  - `-n`: ALERT "...being ignored because the -n option was used. Expect spurious inconsistencies" and go on (X:repair/phase2.c:67-71). It is a do_warn, which sets `fs_is_dirty` (X:repair/xfs_repair.c do_warn), so a `-n` run ends with exit 1 (X:repair/xfs_repair.c:1485-1490).
  - neither `-n` nor `-L`: ERROR "valuable metadata changes in a log which needs to be replayed. Mount the filesystem..." and `exit(2)` (X:repair/phase2.c:72-82). Nothing is written by repair before this point (no writeback yet; the NEEDSREPAIR primary-sb write on this path is unobserved). Verdict: aborted (rules section 3).
- Log head/tail not found (xlog_find_tail returns an error): do_warn "zero_log: cannot find log head/tail (xlog_find_tail=%d)" (X:repair/phase2.c:45-48). Without `-n` and `-L`: ERROR "The log head and/or tail cannot be discovered..." and `exit(2)` (:49-55). With `-n`: continues (exit 1 because of the warn). With `-L`: continues to zeroing.
- What makes xlog_find_tail fail (X:libxlog/xfs_log_recover.c): no record header (magic XLOG_HEADER_MAGIC_NUM) found scanning back from the head, then from the end of the log: warn "couldn't find sync record", EIO (xlog_find_tail; the `ASSERT(0)` next to it is a no-op unless built with debug: unobserved for the release build); read errors from xlog_bread; any error gives the warn "failed to locate log tail".
- `xlog_clear_stale_blocks` is a macro that does nothing in xfsprogs (X:libxlog/xfs_log_recover.c:12) and `xfs_readonly_buftarg` is 0 (:8): the stale-block clearing the kernel does is NOT done by repair.
- Totally zeroed log: xlog_find_head calls xlog_find_zeroed (X:libxlog/xfs_log_recover.c:873), which returns -1 with blk 0 when block 0 has cycle 0; xlog_find_head warns "totally zeroed log" and returns 0; in xlog_find_tail the `head_blk == 0` special case sees cycle 0 and sets `tail_blk = 0`: head == tail, clean; repair goes on.
- Partly zeroed log: the head is the first block with cycle 0 (xlog_find_zeroed `*blk_no`); the zeroed part counts as not yet written.
- Record header validity (`xlog_valid_rec_header`, X:libxlog/xfs_log_recover.c:1366: magic, h_version bits, h_len, blkno) is used only by xlog_do_recovery_pass (:1410), which repair does not call. Repair reads from records only `h_cycle`, `h_tail_lsn`, `h_lsn`, `h_size`, `h_version` (V2 bit), `h_len`, `h_num_logops` (xlog_find_tail).
- Log version: with `xfs_has_logv2` the final record's header-block count `hblks` is h_size/XLOG_HEADER_CYCLE_SIZE rounded up when `h_version & XLOG_VERSION_2` and h_size > XLOG_HEADER_CYCLE_SIZE, else 1 (xlog_find_tail). A v2 record on a log without the LOGV2 bit is read with `hblks = 1`: effect on the unmount test is unobserved.

## check: xfs_repair -L (zero the log)
- Option: X:repair/xfs_repair.c:404 `zap_log = 1`; help text :101.
- Guard: only when `!no_modify && zap_log` (X:repair/phase2.c:91). With `-n -L` no zeroing happens.
- Write: X:repair/phase2.c:93 `libxfs_log_clear(l_dev, NULL, daddr(sb_logstart), sb_logblocks in BB, &sb_uuid, logv2 ? 2 : 1, sb_logsunit, XLOG_FMT, XLOG_INIT_CYCLE, true)`.
  - The function is X:libxfs/rdwr.c:1172 libxfs_log_clear: zeroes the whole log (`libxfs_device_zero`, :1190), then writes ONE record header (`libxfs_log_header`, :1225) of `len = max(2, (version==2 && sunit) ? BTOBB(sunit) : 2)` basic blocks (:1206) at the start with `lsn = tail_lsn` = cycle XLOG_INIT_CYCLE, block 0 (:1214-1219), and returns at :1238 because `cycle == XLOG_INIT_CYCLE`; the rest of the log stays zero ("the kernel detects the rest of the log is zeroed and starts at cycle 1", comment :1233-1237). Value of XLOG_INIT_CYCLE: unobserved here (definition line not read; the comment says cycle 1).
  - Record carries `sb_uuid` and format XLOG_FMT (X:libxfs/xfs_log_format.h:137, BE or LE by host). Whether libxfs_log_header also writes an unmount op in the record: body not read, unobserved; Phase 2 checks with xfs_logprint.
- After clearing: xlog_find_tail is run again; on error or `head_blk != tail_blk`, `do_error("failed to clear log")`, exit 1 (X:repair/phase2.c:101-103).
- v5 only: `libxfs_max_lsn = l_last_sync_lsn` (X:repair/phase2.c:109-113). Later format_log_max_lsn may reformat the log again (next section).
- External log: l_dev is the log device target and sb_logstart is 0, so the clear starts at daddr 0 of the log device (X:libxlog/util.c:23-25).
- NEEDSREPAIR is independent of -L: set via force_needsrepair (X:repair/xfs_repair.c:968), cleared at the end by clear_needsrepair (:921, called at :1548).
- Exit code of a plain `-L` run: the ALERT is a do_warn, `fs_is_dirty` is set (:1572 `if (fs_is_dirty && report_corrected)`, exit 4 with `-e`); exact exit code unobserved, Phase 2 observes.

## check: format_log_max_lsn (v5 log behind metadata LSN)
- X:repair/xfs_repair.c:755 format_log_max_lsn; called at :1481 (inside the `-n` branch) and :1546 (after repair).
- Guards: v4 returns at once (`!xfs_has_crc`, :768). If max metadata LSN is below the log's current (cycle, block) nothing happens (:775-778).
- Otherwise: do_warn "Maximum metadata LSN (%d:%d) is ahead of log (%d:%d)." (:788); `new_cycle = max_cycle + 3` (:790). With `-n`: "Would format log to cycle %d." and return (:792-794). Else "Format log to cycle %d." and `libxfs_log_clear(..., XLOG_FMT, new_cycle, true)` (:796-798): a fully formatted log (record at block 0 of the new cycle, the rest filled with records of the cycle before: X:libxfs/rdwr.c:1240-1275), clean.
- The warn sets fs_is_dirty (a `-n` run exits 1). The current cycle/block come from xlog_find_tail (`l_curr_cycle`, `l_curr_block`).
- Case it serves: a log zeroed (cycle 1) on a v5 fs whose metadata carry LSNs of higher cycles.

## check: xfs_repair -n on a dirty or damaged log (no refusal)
- `-n` continues past a dirty log or an undiscoverable head/tail (messages in the sections above, X:repair/phase2.c:45-48, :67-71). Repair reads on-disk metadata without replay, so findings may be ones replay would fix.
- `-n` never calls libxfs_log_clear in phase 2 (guard :91); only format_log_max_lsn prints "Would format log" (X:repair/xfs_repair.c:792).
- Exit: 1 if any do_warn was issued, else 0 (X:repair/xfs_repair.c:1485-1490). So an unreadable log under `-n` is exit 1, not 2.

## check: log checks repair does not make
- Not checked by repair: record `h_magicno`, `h_version`, `h_len`, `h_fmt` or UUID except in what xlog_find_head/xlog_find_tail read; per-record CRC; op headers and items; transaction ids; sb_logblocks against the minimum from reservations (kernel xfs_log_mount, see reader-kernel-log). xlog_do_recovery_pass and xlog_valid_rec_header exist in libxlog (X:libxlog/xfs_log_recover.c:1366, :1410) but phase2.c does not call them; `xlog_recover_do_trans` is stubbed to return 0 (X:repair/phase2.c:22-25, comment "workaround craziness in the xlog routines").
- So a log with a bad record body, a findable head and tail and head == tail is accepted: verdict clean. With head != tail the dirty refusal applies, not a per-record error.
- Log sector size is used only for l_sectBBsize (X:libxlog/util.c:26-28); the ASSERTs at util.c:32-37 are compiled out without debug (unobserved for the release build).

## check: xfs_logprint (reader of the log)
- Entry: X:logprint/logprint.c main; getopt string `"bC:cdefl:iqnors:tDVv"`. Modes: default print (OP_PRINT, xfs_log_print, X:logprint/log_misc.c:1434), `-t` transactional, `-d` dump, `-C file` copy (log_copy.c). `-e` (exit on error) is the default (`print_exit = 1`), `-c` turns it off; `-f` sets `print_skip_uuid` and `x.data.isfile` (no UUID comparison); `-l <file>` external log (`x.log.isfile = 1`); `-s N` start block; `-n -o -D -i -q -b -v` change what is printed.
- Setup (X:logprint/logprint.c logstat): opens the data device and reads its first 512 bytes (failure: "Can't open device" or "read of XFS superblock failed", exit 1). Without `-f`: parses the sb (`libxfs_sb_from_disk`), calls xlog_init; `sb_logstart == 0` and no `-l`: "external log device not specified" then usage(), exit 1. With `-f`: log size is `st_size >> 9` of the file and the log is taken to start at block 0 (`l_logBBstart = 0`), i.e. for a whole image with an internal log the scan starts at block 0 of the file, not `sb_logstart`: whether the output is meaningful is unobserved, Phase 2 observes.
- External log file named but missing: "Can't open file %s", exit 1.
- Header lines: "xfs_logprint:", "data device: 0x...", "log device"/"log file", "daddr: N length: M".
- Print loop (X:logprint/log_misc.c:1434 xfs_log_print):
  - xlog_print_find_oldest failing: "problem finding oldest LR" on stderr, return (exit 0) (:1458-1462).
  - Per record a 512-byte header is read and classified by xlog_print_rec_head: BAD_HEADER (-1, :1165, :1195) or ZEROED_LOG (-4, :1187).
  - Zeroed blocks are counted: "skipped %d zeroed blocks in range", "totally zeroed log" when all blocks are zero.
  - Data after zeroed blocks: "ERROR: found data after zeroed blocks block=N" (print_xlog_bad_zeroed, :1271); bad header: "ERROR: header cycle=... block=..." (:1283); bad data: "ERROR: data block=N" (:1296); missing extended headers: print_xlog_bad_reqd_hdrs (:1308). These print and the scan goes on.
  - Header checks (X:libxlog/util.c:86 xlog_header_check_recover): "* ERROR: bad magic number in log header", "* ERROR: mismatched uuid in log" (header_check_uuid, util.c:70; skipped with `-f`), "* ERROR: log format incompatible (log=%d, ours=%d)". With `print_exit` (default) each then calls `xlog_exit("Bad log")`: message on stderr, exit(1); `-c` goes on.
  - xlog_header_check_mount: UUID mismatch only, ignored when `h_fs_uuid` is null.
  - xlog_panic aborts (e.g. "xlog_find_head: bad read" in xfs_log_print).
- Exit codes: 0 on normal completion even when the log is damaged; 1 for xlog_exit, usage and open errors; abort for xlog_panic.
- After `xfs_repair -L` the log is one record then zeros; the print shows the record and "skipped N zeroed blocks" (follows from X:libxfs/rdwr.c:1238); exact text unobserved.
- Role: reader/view of the log, not the checker (rules section 3).

## check: v1 and v2 log format and log stripe unit in repair
- `logv2 ? 2 : 1` selects the version written by -L (X:repair/phase2.c:96); `sb_logsunit` is passed, and with version 2 and sunit set the first record is `BTOBB(sunit)` blocks, minimum 2 (X:libxfs/rdwr.c:1206).
- Record header body for version 1: libxfs_log_header not read, unobserved.

## unobserved (summary)
- ASSERT(0) behaviour at "couldn't find sync record" in release builds; exact exit code of a plain `xfs_repair -L`; body of libxfs_log_header (unmount op, uuid); XLOG_INIT_CYCLE value line; bad primary superblock with log geometry errors (secondary search); logprint on an internal log with `-f`; `-l` on an internal-log fs; older eras (none named).
