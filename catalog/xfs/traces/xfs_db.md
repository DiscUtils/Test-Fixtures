# Trace: xfs_db (field editor for crafted forms) and xfs_io shutdown

Forms given here by their words and not by a number were cases until 2026-12-27; [reduced.tsv](../reduced.tsv) has the case that stays for each.

Source: xfsprogs-dev v7.3.0 (`X:` = xfsprogs-dev), linux v7.3 where named. All claims are `source`-read, not run (Phase 2 observes). What was not read is marked `unobserved`.

## xfs_db:-x
- X:db/init.c:57 getopt "c:fFip:rR:xVl:"; init.c:84 `-x` sets `expert_mode=1` (global init.c:24).
- Expert mode gates registration of `write` (X:db/write.c:35) and `logformat` (X:db/logformat.c:138). It gates at run time (message "not in expert mode, writing disabled") `uuid <value>` (X:db/sb.c:471), `label <value>` (sb.c:658), `version <opts>` (sb.c:856), `crc -i|-r` (X:db/crc.c:100). Reads (`print`, `crc`/`crc -v`, `uuid`, `sb`, `inode`) need no -x.
- `-r` sets LIBXFS_ISREADONLY (init.c:75): `write` refused "started in read only mode" (write.c:91); uuid/label/version/crc writes refused. `-i` read only + inactive.
- `-f` = image is a regular file (init.c:63); `-c <cmd>` repeatable, run in order (init.c:59); `-l <log>` external log (init.c:81); `-R <rt>` rt device (init.c:78); `-F` force read of a non-XFS magic (init.c:66,129).
- The superblock is read unverified (init.c:107-113), libxfs_mount with LIBXFS_MOUNT_DEBUGGER (init.c:136): a busted fs opens. A bad agcount is limited and sets exit code 1 (init.c:147). I/O is direct (init.c:98).

## xfs_db:sb
- X:db/sb.c:178 sb_f `sb [agno]`: agno < sb_agcount else "bad allocation group number"; sets TYP_SB at `XFS_AG_DADDR(mp, agno, XFS_SB_DADDR)`, one sector (sb.c:195-197). = reference "superblock of AG k".
- Field names are the sb_ names without the prefix (sb.c:82 `uuid`, :132 `crc`, :136 `meta_uuid`): `write logstart 0`.
- v5: row sb has `xfs_sb_buf_ops` (X:db/type.c:117,171): the write verifier recomputes the sb CRC. Only that AG's sb is written; other AG copies stay as they were (edit each with `sb k`).
- `agf [agno]` (X:db/agf.c:23), `agi` (agi.c:23), `agfl` (agfl.c:24), argmax 1; sectors 1, 2, 3 of the AG. v5 rows have buf ops (type.c:78 agf). `unobserved`: the exact v5 rows for agi and agfl.

## xfs_db:inode
- X:db/inode.c:55 `inode [inode#]`: sets TYP_INODE at that inode. v5 row: `inode_crc_hfld`, `xfs_inode_buf_ops`, TYP_F_CRC_FUNC, `xfs_inode_set_crc` (type.c:110,164). write_cur calls `xfs_inode_set_crc` for inode buffers unless the verifier is dummy (X:db/io.c:532-534).
- Fork reference: data fork at the start of the literal area, attr fork at `di_forkoff*8` (rules 5). Exact field spellings of inode_hfld (`core.format`, `core.forkoff`, `core.size`, `u.`...) are `unobserved` (inode.c field table not read).
- `dblock <filoff>` / `ablock <filoff>` (X:db/block.c:238, :72): pushes the inode (`set_cur_inode(iocur_top->ino)` :258), takes `inode_next_type()` (:260; a directory gives TYP_DIR2, a regular file TYP_DATA), maps the file offset with `bmap(...XFS_DATA_FORK...)` for `nb` blocks (nb = `mp->m_dir_geo->fsbcount` for a dir, :266) and sets the cur buffer there; more than one extent builds a `bbmap` (:276). Errors: "file data block is unmapped" (:271), "no type for file data" (:263). It needs a current inode (run `inode N` first). The argument is a file offset in fs blocks.

## xfs_db:addr
- X:db/addr.c:23 `addr [field-expression]` (alias `a`): moves to the address held in a field of the current object (follow a bmbt pointer, dir block). `unobserved` beyond the command table.
- `daddr [-r|-l] [d]` (X:db/block.c:145): TYP_DATA, one sector, at 512-byte daddr d; `-l` external log (refused "filesystem has internal log" if sb_logstart > 0, :172); `-r` rt device; bound check "bad daddr" (:198-201); no argument prints the current daddr. TYP_DATA has no CRC and no verifier (type.c:102 TYP_F_NO_CRC_OFF): byte-exact edits; `write -d` refused on v5 (write.c:128).
- `fsblock [fsb]` (block.c:303): TYP_DATA, one fs block, at `XFS_AGB_TO_DADDR` (:333). `logblock` (block.c:464): TYP_DATA at a block of the internal log (set_cur :523) or external (set_log_cur :527).
- `type <t>` (X:db/type.c:39): retypes the cur buffer. v5 table names include agf agfl agi attr3 bmapbta bnobt cntbt data dir3 dqblk inobt inodata inode log rtbitmap rtsummary sb symlink text (type.c:78-175). TYP_DIR2 is named `dir3` on a v5 fs (type.c:103,157: `xfs_dir3_db_buf_ops`, TYP_F_CRC_FUNC, `xfs_dir3_set_crc`) and `dir2` on a v4 fs (type.c:58, TYP_F_NO_CRC_OFF). `unobserved`: whether the other fs-kind's name is accepted.

## xfs_db:write
- X:db/write.c:79 `write [-c|-d] [field value]...`, only with -x (:35). Refused: `-r` (:91), no current type (:97), type without handler (:103).
- Modes (write.c:45-69): struct mode (`write core.uid 23`, `write uuid <uuid>`, hex strings `#6669736800`); data mode when the type is `data` (`write fill 0xff`, `lshift`, `rshift`, `sequence a b`; the other data-mode verbs `unobserved`); string mode for symlinks.
- CRC handling (write.c:128-171):
  - default, or a buffer with no verifier: the buffer's own write verifier runs at write; on v5 it recomputes the CRC, so the CRC is valid after the edit. The db write verifier may refuse structurally bad data (dir: X:db/dir2.c:1060); which checks: `unobserved`.
  - `-d`: write invalid data with a recomputed CRC: `type->set_crc` if TYP_F_CRC_FUNC else `xfs_verify_recalc_crc` (io.c:511) (:159-164). Refused for a type with TYP_F_NO_CRC_OFF on v5: "Cannot recalculate CRCs on this type of object" (:128-133). Prints "Allowing write of corrupted data with good CRC".
  - `-c`: write invalid data and do not recompute the CRC (verify_write = xfs_dummy_verify, :156-158). Prints "Allowing write of corrupted data and bad CRC". The CRC stays as it was before the edit (stale).
  - `-c` with `-d` refused (:123). On v4 both only drop the verifier (:154).
- write_cur (X:db/io.c:518): CRC skipped on v4, with no b_ops or the dummy verifier (:527-530); else inode/dquot buffers call `xfs_inode_set_crc`/`xfs_dquot_set_crc` (:532-537); then libxfs_bwrite (:475, direct) and re-read (:480). After a skipped CRC an inode buffer's `ino_crc_ok` is recomputed (:543-548). A buffer over several extents is written by write_cur_bbs (:487).
- xfs_dir3_set_crc (X:db/dir2.c:977) picks the CRC offset by magic: data/block XFS_DIR3_DATA_CRC_OFF (:989), free (:992), leaf (:1001), da node (:1004). Whether the recompute covers a dir block of several fs blocks (bbmap buffer; the form "One checksum over a directory block of several filesystem blocks") is `unobserved`.

## xfs_db:crc
- X:db/crc.c:25 `crc [-i|-r|-v]`; registered only on a v5 fs (crc.c:32): absent on v4.
- No option = `-v` (:92): prints "Verifying CRC:" and the field list (:171-175). Needs a current structure type (:66-75) and a CRC field (:116-121).
- `-r`: "Recalculating CRC:", `write_cur()` with the normal verifier (:159-165). `-i`: reads the CRC field and adds 1 ("Off by one, ignore endianness", :146-150), installs xfs_dummy_verify (:153-156), writes, then re-verifies (:169): result CRC = old + 1, so never valid. `-i`/`-r` need -x (:100).
- Applies to types with a CRC field (sb, agf, agi, agfl, inode, dir3 blocks, symlink, dquot, btree blocks). Not to `data` (no fields) nor the log.

## xfs_db:type dir2/dir3
- See xfs_db:addr. Verifier `xfs_dir3_db_buf_ops` (X:db/dir2.c:1067-1070; read :1017, write :1060).
- Route to a crafted dir block: `inode <N>`, `dblock <off>` (typed by inode_next_type, block.c:260), then `write` (-c / -d); a block not reachable through the inode: `daddr`/`fsblock` then `type dir3`.

## xfs_db:logformat
- X:db/logformat.c:21 `logformat [-c cycle] [-s sunit]`, expert only (:138). Defaults: cycle = current `l_curr_cycle` from xlog_find_tail (:90), sunit = sb_logsunit (:92); log version 2 if logv2 else 1 (:31).
- Guards: `-c 0` "invalid cycle" (:37); `-s` > 1 must be a multiple of the block size, and for v2 at most 256K (MAX_LSUNIT :18; :48-51) else "invalid log stripe unit"; head/tail not found -> "could not find log head/tail" (:75); dirty log (head != tail) -> "The log is dirty. Please mount to replay the log." (:80). So logformat only makes a CLEAN log.
- Write: `libxfs_log_clear(logdev, ..., &mp->m_sb.sb_uuid, version, lsunit, XLOG_FMT, cycle, false)` (:97-101): the records carry the sb uuid. Inside libxfs_log_clear (CRC, fill pattern) `unobserved`.
- Consequence: it reaches clean logs at a chosen cycle and stripe unit (also an external log with `-l`). It cannot make log record content (h_crc, h_fs_uuid mismatch, IRIX header, END bit, buffer-type tags, torn record). For those: byte writes through `logblock` or `daddr -l` and `type data` (no CRC; `write -d` refused), the record CRC32C computed outside xfs_db (no db command computes h_crc: `unobserved`), or a kernel-made dirty log (xfs_io:shutdown). xfs_logprint is read only.

## xfs_db:uuid
- X:db/sb.c:455 uuid_f. `uuid` prints the UUID of AG 0 and warns if another AG differs (:537-565).
- Write forms need -x and not -r (:471); refused when NEEDSREPAIR is set (:476): `uuid <uuid>`, `generate`, `nil`, `rewrite` (copy AG 0 UUID to all AGs), `restore` (restore from meta_uuid when the META_UUID feature is set; else nothing) (:482-511).
- Sequence (:513-533): check_rtsb; `sb_logzero(&uu)` (:519): `sb_logcheck` (:251-288) refuses a dirty log (message on valuable metadata changes in the log; returns 0 and NOTHING is written), then clears the log with the NEW uuid, cycle = `l_curr_cycle + 1` on v5, XLOG_INIT_CYCLE on v4 (:300-313); then update_rtsb; then `do_uuid` in every AG (:525-529).
- do_uuid (sb.c:407-451): on v5 without the META_UUID feature, a new uuid different from the meta uuid copies the old sb_uuid into sb_meta_uuid and turns the feature on (:431-435; the bit itself `unobserved`); a new uuid equal to the meta uuid clears sb_meta_uuid (:436-438); then sb_uuid is written (:447). The v4 path (:421) `unobserved`.
- Consequence for XFS-LOG-027 and XFS-LOG-211: `xfs_db uuid` at this tag does not leave old-uuid log records: it refuses a dirty log and re-formats a clean log with the new uuid. A log whose h_fs_uuid differs from the sb uuid is made by `sb 0` + `write uuid <u>` (struct mode, no log clear, only that AG's sb changes), or by editing the log record bytes (see logformat). `xfs_admin -U` is a wrapper X:db/xfs_admin.sh (`unobserved`, not read).

## xfs_io:shutdown
- X:io/shutdown.c:15-38 `shutdown [-f]`: default flag XFS_FSOP_GOING_FLAGS_NOLOGFLUSH (:19); `-f` LOGFLUSH (:23); ioctl XFS_IOC_GOINGDOWN (:32). Needs a mounted fs and an open file on it.
- Kernel linux:fs/xfs/xfs_fsops.c:450 xfs_fs_goingdown: DEFAULT flag: freeze, shutdown (SHUTDOWN_FORCE_UMOUNT), thaw (:456-461); LOGFLUSH: `xfs_force_shutdown(SHUTDOWN_FORCE_UMOUNT)` (:463): committed transactions are flushed to the log first; NOLOGFLUSH: SHUTDOWN_FORCE_UMOUNT | SHUTDOWN_LOG_IO_ERROR (:466-469): in-core log buffers are not flushed (crash-like). Other values: EINVAL.
- Dirty log recipe: operations on the mounted fs, `xfs_io -c "shutdown -f"`, then copy the device without a clean unmount (a shut-down unmount writes no unmount record, so head != tail). With no `-f` the log may hold less or nothing (clean if nothing was flushed since the last sync): `unobserved`. The result is read by a mount (replay) or `xfs_repair -n` (refuses; rules 3). errortag, dm-flakey and freeze: not traced here (`unobserved`).

## xfs_db:build-routes
- Edit protocol: `xfs_db -x -f [-l <log>] [-R <rt>] -c "<nav>" -c "write [-c|-d] <field> <value>" [-c "crc -r|-i"] <image>`.
- Navigation per reference kind: sb/agf/agi/agfl of AG k: `sb k`, `agf k`, `agi k`, `agfl k`; inode N: `inode N`; dir block n of dir D: `inode D`, `dblock n`; bmbt or dir pointer: `inode N`, `addr <ptr field>`; raw sector: `daddr`, `fsblock`; internal log block: `logblock`; external log: `daddr -l`.
- CRC rule: default and `-d` leave a valid CRC; `-c` leaves the old CRC (stale after the edit); `crc -i` leaves valid data and CRC+1; `crc -r` recomputes. `data` buffers and the log: no CRC support.
- Without -x nothing can be written. Kernel-state forms (dirty log from operations, torn writes, errortag) are not reachable by xfs_db: xfs_io shutdown, dm-flakey or a VM.
- Stubs served: XFS-VAL-DIR-008/022/025/031/044/051, XFS-DMG-DIR-047/012/022/023, XFS-INV-LOG-010/011/067, XFS-VAL-LOG-011/025/027/034-037/049/062/069/074/127/152-170/176/179/206/207/211.
