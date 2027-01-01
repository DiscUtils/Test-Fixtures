# Reader trace: ext4 driver + jbd2 (linux v7.3), journal / fast commit / orphans

Reader: linux `v7.3` (reference reader). Scope: journal superblock load, journal location, recovery, fast-commit replay, orphan list and orphan file at mount.
Pointers are `path:line symbol` under linux v7.3 unless `@tag`. Marks: `traced` (followed in code), `documented` (a comment or the input says it),
`unobserved` (code does not settle it: kernel config, runtime state, a path not read).
Checker (e2fsck) clauses in the inputs are NOT traced here (reader only). Outcome words follow conventions section 3.

Default-build assumptions (all `unobserved` as to the real kernel config): `CONFIG_EXT4_DEBUG` off (so `fc_debug_force` / `fc_debug_max_replay` do not exist,
fast_commit.c:2596, super.c:1860); `CONFIG_UNICODE` and `CONFIG_FS_ENCRYPTION` on (casefold match and encrypted-name paths exist, namei.c:1420, fname.c); `CONFIG_JBD2_DEBUG` irrelevant.

## S1. Mount order (where each check runs)

| step | function | moment |
|---|---|---|
| 1 | `__ext4_fill_super` super.c:5347 | `s_mount_state = es->s_state & ~EXT4_FC_REPLAY` (before the journal) |
| 2 | super.c:5524-5526 | `needs_recovery = s_last_orphan != 0 || orphan_present || journal_needs_recovery` (feature flags read from the on-disk sb) |
| 3 | super.c:5541 | journal branch: `!NOLOAD && has_journal` -> `ext4_load_and_init_journal` (4981) |
| 4 | `ext4_load_journal` 6126 | open journal (S3-S5), wipe or load (S7-S12), `ext4_clear_journal_err` |
| 5 | `ext4_load_and_init_journal` 4992-5049 | set 64bit / csum / fast_commit journal features, data-mode check (S13) |
| 6 | super.c:5630 | root inode read (after recovery; group descriptors / sbi fields read before recovery are not re-read: `unobserved` whether a replayed sb/gdt block matters) |
| 7 | `ext4_setup_super` 5652 -> 3131 | sets needs_recovery (+ orphan_present with orphan_file) on a rw mount |
| 8 | `ext4_fc_replay_cleanup` 5668 | clears `EXT4_FC_REPLAY` from `s_mount_state` |
| 9 | `ext4_init_orphan_info` 5716 | loads the orphan file (S17), unconditional when the feature is set |
| 10 | `ext4_orphan_cleanup` 5735 | S18 |
| 11 | `ext4_mark_recovery_complete` 5747 (if `needs_recovery`) | flush; RO special case (S18) |

Failure of steps 3-5: fill_super returns the errno (`failed_mount3a`); nothing mounted. Mount failure through the journal leaves the journal dirty on disk when
`JBD2_ABORT` is still set (set in `journal_init_common` journal.c:1565, cleared only after a successful `jbd2_journal_recover`, journal.c:2083): `jbd2_journal_destroy` marks
the journal empty only when not aborted (journal.c:2156). `traced`.

## S2. Journal branch selection (super.c:5541-5570)

| condition | outcome | notes |
|---|---|---|
| `!NOLOAD && has_journal` | load journal | |
| `NOLOAD && !sb_rdonly && needs_recovery(feature flag)` | `ext4_msg "required journal recovery suppressed and not mounted read-only"`, `goto failed_mount3a`: refuse-mount | `traced` 5547-5551; applies with or without `has_journal` only when NOLOAD; the flag tested is the feature flag, not `s_last_orphan` |
| else (no `has_journal`, or NOLOAD with ro or no flag) | no-journal mode: `s_journal = NULL`, `needs_recovery = 0`; journal mount options illegal (`ext4_has_journal_option` 5099: journal_async_commit, journal_checksum explicit, commit=, data=, data_err=abort) -> refuse | `s_journal_inum`, `s_jnl_*` not read here; with `NOLOAD`+ro and a dirty log the volume mounts showing pre-transaction blocks |
| `bdev_read_only(sb->s_bdev)` after a successful load | `needs_recovery = 0` | 5545 |

Without `has_journal` a set `needs_recovery` flag is left on disk (not cleared, no error): default mount, `traced` 5552-5570. `noload` is `norecovery` (super.c:1803).

## S3. `ext4_load_journal` prechecks (super.c:6126-6252), in order

| # | condition | outcome |
|---|---|---|
| 1 | `!has_journal` (WARN) | -EFSCORRUPTED (unreachable from fill_super) |
| 2 | `journal_devnum` (mount option `journal_dev=`/`journal_path=`) nonzero and differs from `es->s_journal_dev` | `ext4_msg KERN_INFO "external journal device major/minor numbers have changed"`; device number taken from the option (6140-6146) |
| 3 | `s_journal_inum != 0 && journal_dev != 0` (`new_decode_dev(s_journal_dev or option)`) | `"filesystem has both journal inode and journal device!"` -EINVAL: refuse-mount (6148-6152). `s_journal_dev` is read even for an internal journal |
| 4 | `s_journal_inum != 0` -> S4; else -> S5 with `journal_dev` (may be 0) | errors returned as is |
| 5 | journal bdev read-only and fs not ro | -EROFS "journal device read-only, try mounting with '-o ro'" (6167) |
| 6 | feature `needs_recovery` and fs ro and (`really_read_only`: sb bdev or journal bdev read-only) | -EROFS "write access unavailable"; if not really read-only: INFO "write access will be enabled during recovery" and recovery replays on a ro mount (6179-6193) |
| 7 | `!needs_recovery` flag -> `jbd2_journal_wipe(journal, !really_read_only)` (S7); an error -> "error loading journal" | 6198 |
| 8 | `save` 108 bytes `EXT4_S_ERR_START..END` (offset of `s_error_count` .. `s_mount_opts`, ext4.h:1462-1502) around `jbd2_journal_load`; restored if recovery changed them (6201-6215); then `es->s_state |= s_mount_state & ERROR_FS`; if changed and not really_read_only -> `ext4_commit_super` | `traced` |
| 9 | `err` from load -> "error loading journal", `ext4_journal_destroy`, return err | 6229-6232 |
| 10 | `s_journal = journal`; `ext4_clear_journal_err` (S12) | |
| 11 | `!really_read_only && journal_devnum && differs` -> write `s_journal_dev` back; `journal_inum != es->s_journal_inum` is never true (journal_inum was read from es) | 6241-6250 |

## S4. Internal journal inode (`ext4_open_inode_journal` 5986 -> `ext4_get_journal_inode` 5927)

| step | condition | outcome |
|---|---|---|
| iget | `ext4_iget(sb, s_journal_inum, EXT4_IGET_SPECIAL)` fails | `"no journal found"`, error passed up (5937-5941). Inode number `< 2` or `> s_inodes_count` -> `ext4_error "iget: illegal inode #"` + -EFSCORRUPTED (inode.c:5334-5343; with SPECIAL the reserved-number test is skipped, only `< EXT4_ROOT_INO` or `> s_inodes_count` fires) |
| iget | `i_links_count == 0` and flags SPECIAL | `ext4_error_inode "iget: special inode unallocated"` -EFSCORRUPTED (inode.c:5449-5460). So the later `!i_nlink` test "journal inode is deleted" (super.c:5942) is not reachable for a zero link count: `traced` |
| iget | `i_extra_isize` bad, metadata_csum inode checksum bad (`ext4_inode_csum_verify`, `EFSBADCRC`, inode.c:5413-5420), `i_size` < 0 or `> ext4_get_maxbytes` (extent flag: `s_maxbytes`, else `s_bitmap_maxbytes`; inode.c:5484-5491, ext4.h:3570), both INLINE_DATA and EXTENTS flags, i_file_acl invalid | -EFSCORRUPTED / -EFSBADCRC, same "no journal found" |
| iget | bad i_mode (not reg/dir/lnk/chr/blk/fifo/sock) | "iget: bogus i_mode" -EFSCORRUPTED (5663) |
| iget | has extents flag: `ext4_ext_check_inode` (inode.c:5589-5590, not in FC replay): magic, `eh_depth == ext_depth`, `eh_max` nonzero and `<= ext4_ext_max_entries`, `eh_entries <= eh_max`, entries non-overlapping with `ee_len` nonzero (`lblock + len > lblock`), `ext4_inode_block_valid` of each extent (extents.c:364-378, 455-514); depth > 5 -> `ext4_find_extent` fails (extents.c:902, `EXT4_MAX_EXTENT_DEPTH` 5, ext4_extents.h:87) | -EFSCORRUPTED via `ext4_error_inode_err`. `ext4_inode_block_valid` at this time: the system zone is not built yet (built at super.c:5660, after the journal), so only the range test applies (`start > s_first_data_block`, `start + count <= blocks_count`, block_validity.c:304-306) - `traced` for the range part, system-zone part `unobserved` |
| iget | no extents flag (block map): `ext4_ind_check_inode` checks the 12 direct pointers (inode.c:5592, ext4.h:3752); indirect blocks are checked when read | `traced`. The extents *feature* flag is not consulted: mapping follows `EXT4_INODE_EXTENTS` of the inode (inode.c:478, 5589), so a block-mapped journal on an extent volume and the reverse are read alike |
| inode kind | `i_nlink == 0` (dead code, above); `!S_ISREG` or `IS_ENCRYPTED` (flag `EXT4_ENCRYPT_FL`) | `"invalid journal inode"` -EFSCORRUPTED (5948-5952) |
| init | `jbd2_journal_init_inode` (journal.c:1666): `bmap(inode, &blocknr)` for logical block 0 returns error or 0 | `"Cannot locate journal superblock"`, `-EINVAL` (or the error); refuse-mount (journal.c:1672-1677) |
| size | `j_total_len = i_size >> blocksize_bits` passed as `int len` (journal.c:1684); `i_size` read with `i_size_high` for a regular file whatever `large_file` says (`ext4_isize`, ext4.h:3529) | no `large_file` test anywhere on this path (`traced` for ext4.h:3529; feature word not consulted) |
| later | `jbd2_journal_bmap` -> `ext4_journal_bmap` (super.c:5964): `ext4_map_blocks(NULL, inode, &map, 0)`; `ret < 0` -> msg "journal bmap failed", `jbd2_journal_abort`, return ret; **`ret == 0` (hole) also logs and aborts but `return ret` is 0 with `*block` unchanged**, so `jbd2_journal_bmap` (journal.c:928-931) returns success with the *logical* number as physical block; during recovery `JBD2_ABORT` is already set so the abort call returns early (journal.c:2574-2584) | `traced`; unwritten extents: only `m_pblk` is used (`map.m_flags` ignored, 5982), so unwritten journal extents read through the block device |

`s_jnl_blocks`, `s_jnl_backup_type`, inode 8 as such: never read by ext4 or jbd2 (`grep` over `fs/`: only the struct definition, ext4.h:1434-1439; `EXT4_JOURNAL_INO` only defined, ext4.h:320; `is_special_ino` treats numbers below `s_first_ino` as reserved, ext4.h:3229). `traced`.
Overhead: internal journal counted as `EXT4_NUM_B2C(j_total_len)` clusters (super.c:4298-4299) with `j_total_len = s_maxlen` after load (not the inode block count); before load from `i_size >> bits` (4300-4306). `traced`.

## S5. External journal device (`ext4_open_dev_journal` 6087, `ext4_get_journal_blkdev` 6008)

| # | condition | outcome |
|---|---|---|
| 1 | `fs_bdev_file_open_by_dev(j_dev)` fails (device 0, not found, busy) | `"failed to open journal device unknown-block(M,N)"` error returned: refuse-mount. No UUID search; only the stored/option device number is tried |
| 2 | fs blocksize < device logical block size | -EINVAL |
| 3 | ext2-style sb read at byte 1024 (`sb_block = 1024/blocksize`, offset `1024 % blocksize`): `s_magic != 0xEF53` or no `journal_dev` incompat | `"external journal has bad superblock"` -EFSCORRUPTED |
| 4 | device-sb `ro_compat & METADATA_CSUM` and `es->s_checksum != ext4_superblock_csum(es)` | `"external journal has corrupt superblock"` -EFSCORRUPTED. The sb checksum is verified only when the *journal device's* ro_compat has the bit (not the fs feature); `s_checksum_type` not examined here |
| 5 | `memcmp(fs->s_journal_uuid, devsb->s_uuid, 16)` | `"journal UUID does not match"` -EFSCORRUPTED |
| 6 | `j_start = sb_block + 1` (journal superblock block: 2 at 1 KiB, 1 at larger), `j_len = ext4_blocks_count(devsb)` (device-sb field, not the real device size) | journal block numbers are device block numbers: `jbd2_journal_bmap` returns `blocknr` unchanged for a device journal (journal.c:946; `getblk(j_blk_offset)` for the sb, 1463); so `s_first` / `s_start` / tags are absolute device blocks |
| 7 | `jbd2_journal_init_dev` runs S6 checks; error -> `"failed to create device journal"` | |
| 8 | `be32(journal sb s_nr_users) != 1` | `"External journal has more than one user (unsupported) - %d"` -EINVAL, journal destroyed: refuse-mount (6107-6113). 0 users, 2, 48 and 49 alike. Read from the raw bytes whatever the blocktype |
| 9 | `s_users[]` content vs fs UUID | not compared anywhere (grep `s_users`: no use in `fs/`): not checked |

`noload` skips S3-S5 entirely when not (rw && needs_recovery) (S2). `traced`.

## S6. jbd2 superblock load and checks

`journal_init_common` (journal.c:1519) -> `journal_load_superblock` (1457): read block `j_blk_offset`; read error -> -EIO "Cannot read journal superblock"; then `journal_check_superblock` (1308), in this order:

| # | condition (operands) | outcome |
|---|---|---|
| 1 | `h_magic != 0xc03b3998` or `s_blocksize != fs blocksize` | -EINVAL "no valid journal superblock found" |
| 2 | `h_blocktype` not 3 (V1) and not 4 (V2) | -EINVAL "unrecognised superblock format ID" |
| 3 | `s_maxlen > j_total_len` (strict; `j_total_len`: inode `i_size>>bits`, device `blocks_count` of the device sb) | -EINVAL "journal file too short" |
| 4 | `s_first == 0` or `s_first >= j_total_len` (against the untrimmed length, not `s_maxlen`) | -EINVAL "Invalid start block of journal" |
| 5 | blocktype V1 -> return 0 here: no feature, fast-commit, checksum or min-size test | `jbd2_format_support_feature` false makes every `jbd2_has_feature_*` false (jbd2.h:1329-1383), so all v2 fields of a V1 superblock (feature words, `s_num_fc_blks`, `s_checksum_type`) are ignored; read raw whatever the blocktype: `s_start`, `s_sequence`, `s_first`, `s_maxlen`, `s_errno` (load_superblock 1482-1486), `s_head` (recovery.c:302), `s_nr_users` (S5) |
| 6 | V2: `s_feature_ro_compat != 0` (known set 0) or `s_feature_incompat & ~(REVOKE 1,64BIT 2,ASYNC 4,CSUM_V2 8,CSUM_V3 0x10,FAST_COMMIT 0x20)` | -EINVAL "Unrecognised features on journal". `s_feature_compat` is never tested (jbd2.h:288 knows only COMPAT_CHECKSUM) |
| 7 | `num_fc_blks = FAST_COMMIT bit ? (s_num_fc_blks ?: 256) : 0`; `s_maxlen < 1024` or `s_maxlen - 1024 < num_fc_blks` | -EINVAL "journal file too short %u,%d" (journal.c:1354-1361). `s_num_fc_blks` is ignored without the incompat bit (1354) |
| 8 | CSUM_V2 and CSUM_V3 both set | -EINVAL |
| 9 | (V2 or V3) and COMPAT_CHECKSUM | -EINVAL |
| 10 | (V2 or V3): `s_checksum_type != 4` | -EINVAL "Unknown checksum type" |
| 11 | (V2 or V3): `s_checksum != crc32c(~0, 1024 sb bytes, s_checksum zeroed)` (journal.c:117-128) | -EFSBADCRC "journal checksum error" |

Any failure: `journal_fail_superblock`, `err_cleanup`, `ERR_PTR`: journal not opened, mount fails with that errno (`ext4_open_inode_journal` 5997-6001, `ext4_open_dev_journal` 6102-6106). No fsck-style repair. Also applies with a clean log and with `needs_recovery` clear. `traced`.

Then `journal_load_superblock` 1482-1503: `j_tail_sequence = s_sequence`, `j_tail = s_start`, `j_first = s_first`, `j_errno = s_errno`, `j_last = s_maxlen`, `j_total_len = min(s_maxlen, j_total_len)`; csum v2/v3: `j_csum_seed = crc32c(~0, s_uuid, 16)`; with the FAST_COMMIT bit: `j_fc_last = s_maxlen`, `j_last = s_maxlen - N`, `j_fc_first = j_last + 1` (N = `jbd2_journal_get_num_fc_blks`: `s_num_fc_blks`, or 256 when 0, jbd2.h:1763). `traced`.

`journal_reset` (called from `jbd2_journal_load` after a successful recovery, journal.c:2088; runs for V1 and V2): `s_first + 1024 > s_maxlen + 1` -> -EINVAL "Journal too short" (`journal_fail_superblock`, mount fails after the replay already happened; 1712-1717). So the 1024-block minimum for a V1 superblock is tested only here, after recovery. `traced`.

Journal tag size (`journal_tag_bytes` journal.c:2675): CSUM_V3 -> 16 whatever 64bit; else 12 (+2 if CSUM_V2) - 4 when not 64bit: 8 (none), 12 (64bit), 10 (v2), 14 (v2+64bit). Revoke record 8 bytes with 64bit else 4. Tag flags are read as be16 at tag offset 6 (low half of the be32 `t_flags` of a v3 tag). `traced`.

## S7. Recovery entry (`jbd2_journal_load` 2061, `jbd2_journal_recover` recovery.c:282, `jbd2_journal_wipe` journal.c:2493)

| when | condition | outcome |
|---|---|---|
| feature `needs_recovery` clear | `j_tail (= s_start) != 0` | `jbd2_journal_wipe`: KERN_WARNING "Clearing" (writable) / "Ignoring" (really read-only) "recovery information on journal"; `jbd2_journal_skip_recovery` runs **one scan pass** (`do_one_pass(PASS_SCAN)`, which also runs the fast-commit scan, recovery.c:939-943) and sets `j_transaction_sequence = end_transaction+1`, `j_head = head_block`, `j_tail = 0`; with write, `jbd2_mark_journal_empty` writes `s_start=0, s_sequence=j_tail_sequence, s_head=j_head` (journal.c:1893-1929). Nothing is replayed |
| same | the scan returns an error (S8/S9/FC scan errors) | `skip_recovery` logs "error %d scanning journal", sets `j_head = j_first`; the error is returned by wipe -> "error loading journal": refuse-mount. So a stale/odd log with the flag clear can still refuse the mount |
| same | the scan sets `j_failed_commit` (bad commit checksum, journal not async) | `jbd2_journal_recover` then returns 0 at once (`j_tail == 0`), but `jbd2_journal_load` tests `j_failed_commit` (journal.c:2073-2078) -> -EFSCORRUPTED: refuse-mount `traced` |
| same, scan clean | mount continues; the "warn" is a log line only (`warn-continue`) | |
| feature `needs_recovery` set or clear | `j_tail == 0` | `jbd2_journal_recover` returns 0: "No recovery required"; `j_transaction_sequence = s_sequence + 1`, `j_head = s_head` (recovery.c:296-304); the flag is left for `ext4_mark_recovery_complete` / `setup_super` (S18) |
| `j_tail != 0` | `do_one_pass` PASS_SCAN, then PASS_REVOKE, then PASS_REPLAY, each only if the previous returned 0 (recovery.c:306-310) | scan error: nothing replayed; revoke error: nothing replayed; replay error: partial replay |
| after the passes | `j_transaction_sequence = ++end_transaction`; `j_head = head_block`; revoke table cleared; `sync_blockdev(j_fs_dev)` and write-error check, barrier flush, **run even when a pass failed** (318-343) | error from any pass is returned: `jbd2_journal_load` "journal recovery failed", mount refused |

So a journal that fails recovery leaves replayed blocks written but `s_start` unchanged. `traced`.

## S8. Scan pass walk (`do_one_pass` recovery.c:588-950)

Start: `next_commit_ID = s_sequence`, `next_log_block = head_block = s_start` (not wrapped, not range-checked other than by `jread`). Loop per block:

| # | step | outcome |
|---|---|---|
| 1 | (pass != SCAN) `tid_geq(next_commit_ID, end_transaction)` -> stop | modulo-2^32 signed compare (jbd2.h:1742-1752); scan uses equality only |
| 2 | `jread(next_log_block)`: `offset >= j_total_len` -> -EFSCORRUPTED "corrupted journal superblock" (134-137); bmap error -> error; read error -> -EIO | `goto failed`: return err immediately: recovery aborted, no fast-commit scan, refuse-mount |
| 3 | `next_log_block++; wrap` (`>= j_last` -> `-= j_last - j_first`, 227-231; one subtraction; `j_last` excludes the fast-commit area when the incompat bit is on) | |
| 4 | `h_magic != 0xc03b3998` -> `break` -> `done` (silent end of log) | JOURNAL-050/1046/758 |
| 5 | `h_sequence != next_commit_ID` -> `break` (silent end) | JOURNAL-1044/759 |
| 6 | blocktype: 1 descriptor, 2 commit, 5 revoke; anything else (incl. 3, 4) -> `done` (silent end) | 906-909 |
| 7 | descriptor, SCAN: `jbd2_descriptor_block_csum_verify` (csum v2/v3 only: crc32c(seed, block with tail zeroed) vs be32 at `blocksize-4`) fails -> `need_check_commit_time = true` (never reset in this pass), continue scanning; REPLAY pass failure -> -EFSBADCRC `goto failed` | 706-722 |
| 8 | descriptor, SCAN, COMPAT_CHECKSUM and `!end_transaction`: `calc_chksums` (crc32_be over the descriptor block and each described data block, `jread` of each); read error -> `break` (leaves the `switch` only, the loop reads the next block); else `next_log_block += count_tags; wrap` | 728-740 |
| 9 | `count_tags`: steps `tag_bytes` while `tagp + tag_bytes <= blocksize - (4 if csum v2/v3)`, +16 after a tag without SAME_UUID, stops after LAST_TAG; **no LAST_TAG: runs to the block end** (zero tag slots count) (198-223) | JOURNAL-029/755 |
| 10 | revoke block, SCAN: csum failure (same tail test) -> `need_check_commit_time = true`; then `scan_revoke_records` (S10) | 892-904 |
| 11 | commit block in SCAN: S9. In REVOKE/REPLAY passes a commit block only does `next_commit_ID++` | 759-762 |

`done`: SCAN sets `end_transaction = next_commit_ID` (if still 0) and `head_block = head` (if still 0); other passes require `end_transaction == next_commit_ID` else "recovery pass ended at transaction %u, expected %u" -> -EIO (930-936). Then `if FAST_COMMIT bit and pass != REVOKE: fc_do_one_pass` (S15); its error overrides `success` (939-943). A first log block that is not a block of `s_sequence` ends the scan with `end_transaction = s_sequence`, `head_block = s_start`: nothing replayed, `j_transaction_sequence = s_sequence + 1`. `traced`.

## S9. Commit block checks (SCAN pass only, recovery.c:758-878)

`commit_time = be64(h_commit_sec)`. Order:

| # | condition | outcome |
|---|---|---|
| 1 | `need_check_commit_time` (a descriptor/revoke csum failed earlier in this pass): `commit_time >= last_trans_commit_time` | -EFSBADCRC "Invalid checksum found in transaction" `goto failed`: refuse-mount (no replay). First transaction: `last_trans_commit_time = 0`, so any commit time qualifies |
| 1b | same, `commit_time < last_trans_commit_time` | `ignore_crc_mismatch`: end of log, success (`goto done`, "likely stale data") |
| 2 | COMPAT_CHECKSUM (v1): if `end_transaction` already set (only after an async-commit failure) -> `j_failed_commit = end_transaction`, `break` (switch only); else accept when `crc32_sum == h_chksum[0]` and `h_chksum_type == 1` and `h_chksum_size == 4`, or when `h_chksum_type == 0 && h_chksum_size == 0 && h_chksum[0] == 0`; otherwise `chksum_error` | 826-851 |
| 3 | not v1: `jbd2_commit_block_csum_verify` (v2/v3: crc32c(seed, whole block, `h_chksum[0]` zeroed) == `h_chksum[0]`; a journal with no checksum feature always passes) | 853 |
| 4 | v2/v3 failed: `jbd2_commit_block_csum_verify_partial` (same over header-only copy, rest zero): OK -> `pr_notice "Find incomplete commit block in transaction"` and accept | 856-861 |
| 5 | `chksum_error`: `commit_time < last_trans_commit_time` -> `ignore_crc_mismatch` (success, end of log); else `end_transaction = next_commit_ID`, `head_block = head`; **not async**: `j_failed_commit = next_commit_ID`, then `break` (leaves the `switch` only; the next loop iteration reads the next block, whose `h_sequence` is not `next_commit_ID` because the id was not incremented, so the loop ends there). `jbd2_journal_recover` then replays the transactions before the failed one (REPLAY stops at `end_transaction`) and returns 0; `jbd2_journal_load` returns -EFSCORRUPTED because `j_failed_commit` is set: refuse-mount with the earlier transactions already written. **async_commit**: fall through to `chksum_ok` (`end_transaction` already set, so replay stops before this transaction; the scan continues with the next one) | 863-872 |
| 6 | `chksum_ok`: `last_trans_commit_time = commit_time`, `head_block = next_log_block`, `next_commit_ID++` | |

Notes: `h_commit_sec` / `h_commit_nsec` are used only for the ordering tests above (never validated against real time); a sync journal's `j_failed_commit` mount error comes after replaying the transactions before the failed one (REPLAY runs to `end_transaction`). `h_chksum_type` is not checked for v2/v3. With v1, only a transaction with descriptor blocks adds to `crc32_sum` (revoke blocks are not summed). `traced`.

## S10. Revoke records (recovery.c:954-996, revoke.c:685-721)

| item | detail |
|---|---|
| bound | `rcount = be32(r_count)`; `rcount > blocksize - (4 if csum v2/v3)` (strict `>`) -> -EINVAL. Done in the SCAN pass for every revoke block carrying the current sequence and magic, committed or not -> `goto failed`: refuse-mount. `rcount < 16` is not an error (loop does not run; SCAN counts `(max-16)/record_len`, negative) |
| records | PASS_REVOKE only: `while (offset + record_len <= max)`: whole records from offset 16; record_len 8 with 64bit else 4; trailing partial bytes ignored; block numbers not range-checked against the volume |
| table | `jbd2_journal_set_revoke`: one record per block, keeps the greatest sequence by `tid_gt` (modulo-2^32) |
| use | `jbd2_journal_test_revoke(block, seq)`: revoked unless `tid_gt(seq, record_seq)`, so a revoke at tid R hides logged copies from tids <= R, not later ones |
| csum | revoke-block tail checked in SCAN only (S8 #10); not rechecked in PASS_REVOKE |
| feature | blocks of type 5 are read whatever the REVOKE incompat bit says (no `has_feature_revoke` test in recovery.c); the bit is set by `jbd2_journal_revoke` at the first runtime revoke (revoke.c:339), not at mount |
| allocation failure | `jbd2_journal_set_revoke` error propagates (`unobserved`: ENOMEM) |

## S11. Replay pass and tags (`jbd2_do_replay` recovery.c:490-586)

For a descriptor block with the current sequence (REPLAY pass only), per tag while `tagp + tag_bytes <= blocksize - csum_tail`:

| step | condition | outcome |
|---|---|---|
| read | `jread(io_block)` of the logged block; error -> `ret = err`, "IO error", continue with the next tag | recovered blocks stay written |
| revoked | `jbd2_journal_test_revoke(blocknr, next_commit_ID)` | skip, no checksum test, no write |
| csum v2/v3 | `crc32c(seed, be32(tid))` then block, compared with the tag's `t_checksum` (be32 for v3, low 16 bits of the sum vs be16 for v2) | mismatch: `ret = -EFSBADCRC`, "Invalid checksum recovering data block", **skip this block, continue with the rest** (the whole recovery returns the error at the end; mount refused, rest of the log replayed and synced) |
| write | `__getblk(j_fs_dev, blocknr)` copy; `JBD2_FLAG_ESCAPE` -> first 4 bytes set to 0xc03b3998; dirty | `blocknr = t_blocknr | t_blocknr_high<<32` (high only if 64bit); no bounds test against the volume: a number past the device fails in the block layer, `unobserved` |
| walk | `tagp += tag_bytes`; `+16` if `!SAME_UUID` (the 16 UUID bytes are never compared); stop after LAST_TAG | |

Whole-recovery view: a tag count of 0 (empty descriptor) is not possible (at least one tag slot is read). A tag slot in a block without LAST_TAG that holds zeros replays journal block `io_block` into filesystem block 0 (flags 0, no UUID flag: skips 16 bytes). `traced`.
Two tags for one fs block: replayed in order, last wins (no dedupe). Several transactions: PASS_REPLAY walks `next_commit_ID` up to `end_transaction`; revoke test uses the transaction's own id.

Wrap: only the `next_log_block` increments wrap (`wrap` after `++` and after `+= count_tags`), so the first read (`s_start`) and a block read at `s_start >= j_last` are not wrapped; `s_start` in `[1, s_first)` or in the fast-commit area is read without error (only `>= j_total_len` fails, S8 #2). `traced`.

## S12. After recovery and `s_errno` (journal.c:2061-2096, 1705-1777; super.c:6425-6463)

| item | detail |
|---|---|
| `j_failed_commit` | -EFSCORRUPTED "journal transaction %u ... is corrupt": refuse-mount (S9) |
| `journal_reset` | S6; `j_head`: `j_head != 0 && CYCLE_RECORD (set by ext4 for every journal, super.c:5923)`: if `j_head < s_first || j_head >= s_maxlen` -> KERN_WARNING "JBD2: Incorrect Journal head block %lu, disable journal_cycle_record" and `j_head = s_first`; else the head is kept; `j_head == 0` -> `s_first`. `last` here is `s_maxlen` (includes a fast-commit area), so a head inside the fast-commit area is accepted (journal.c:1727) |
| `s_head` source | clean journal: `s_head` (recovery.c:302); dirty: scan `head_block`; written by `jbd2_mark_journal_empty` (`s_head = j_head`) at flush/unmount (journal.c:1910) |
| fast-commit bit | `journal_reset` clears FAST_COMMIT in memory (1748) before `update_sb_log_tail` writes the sb when `s_start != 0`; `jbd2_mark_journal_empty` clears it for the write and sets it again (1911-1923) |
| `s_start == 0` | `JBD2_FLUSHED`, sb write deferred (1756-1761); else sb rewritten with `s_sequence = j_tail_sequence`, `s_start = j_head` |
| `s_errno` | `j_errno = s_errno` (any nonzero be32). `ext4_clear_journal_err`: `jbd2_journal_errno` (-EROFS if `JBD2_ABORT`, which was cleared by load, else `j_errno`); nonzero -> `ext4_warning "Filesystem error recorded from previous mount: %s"`, `s_mount_state |= ERROR_FS`, `es->s_state |= ERROR_FS`, `ext4_commit_super` (error returned as mount error), `ext4_warning "Marked fs in need of filesystem check."`, `jbd2_journal_clear_err`, `jbd2_journal_update_sb_errno` (writes `s_errno = 0` to the journal sb). Done on ro mounts as well (the commit/write are not skipped for ro) |
| superblock logged | a logged copy of the sb block replaces the buffer; error fields saved/restored (S3 #8); `s_state` OR-ed with the old `ERROR_FS`; other sb values reread? `unobserved` (sbi fields were set before recovery) |

## S13. Journal features set at mount (`ext4_load_and_init_journal` super.c:4981-5063)

Each failure -> `goto out` -> journal destroyed, -EINVAL: refuse-mount. Runs after recovery, on ro mounts too (the sb buffer is modified in memory, written later).

| # | call | condition | result |
|---|---|---|---|
| 1 | `jbd2_journal_set_features(64BIT)` if fs has `64bit` | `jbd2_journal_check_used_features`: returns 1 if the journal has it; else `check_available`: blocktype V1 -> 0 -> `"Failed to set 64-bit journal feature"` | V2: bit set (journal.c:2288-2358). Fs without 64bit: not touched, tags keep the journal's own width |
| 2 | `set_journal_csum_feature_set` (super.c:4140): clears COMPAT_CHECKSUM, CSUM_V2, CSUM_V3; then `JOURNAL_ASYNC_COMMIT` -> set ASYNC (+ v3 or v1), else `JOURNAL_CHECKSUM` -> set v3 (metadata_csum) or v1; else only ASYNC cleared | `JOURNAL_CHECKSUM` is on by default only with `metadata_csum` (super.c:4434) or `journal_checksum`; off with `nojournal_checksum`. A V1 journal superblock: `set_features` returns 0 -> `"Failed to set journal checksum feature set"`: refuse-mount unless `nojournal_checksum` (then only the clear calls, harmless on V1) |
| 3 | FAST_COMMIT if `test_opt2(JOURNAL_FAST_COMMIT)` | default on when fs compat `fast_commit` (super.c:4431); cleared by `data=journal` (5074) and in no-journal mode. `set_features`: journal already has bit -> ok; V1 -> 0 -> `"Failed to set fast commit journal feature"`; else `jbd2_journal_initialize_fast_commit` (journal.c:2249): `N = s_num_fc_blks ?: 256`; `N > j_last` -> -EFSCORRUPTED; `j_last - N < 1024` -> -ENOSPC (`j_last` is `s_maxlen` after `journal_reset`); success: `j_fc_last = j_last`, `j_last -= N`, `j_fc_first = j_last+1` -> "Cannot enable fast commits" -> same refuse-mount | `s_num_fc_blks` itself is not written back here; sb written later |
| 4 | data mode: `DATA_FLAGS == 0` -> `ORDERED_DATA` if `jbd2_journal_check_available_features(REVOKE)` (true only for V2) else `JOURNAL_DATA`; explicit/default ordered or writeback with a V1 journal -> `"Journal does not support requested data journaling mode"` -EINVAL | `DATA_FLAGS` comes from the mount option or `s_default_mount_opts` JMODE (super.c:4437-4442): `unobserved` for a given image |
| 5 | `data=ordered` + `journal_async_commit` -> refuse | mount option |

Past-form 64bit journal missing the bit: tags are 8/4-byte during recovery (read from the on-disk sb before step 1), then the bit is set. `traced`. COMPAT_CHECKSUM + metadata_csum: step 2 replaces v1 by v3 (in memory).

## S14. Fast-commit area: layout and gating

| item | detail |
|---|---|
| gate | recovery reaches the fast-commit area only when `j_tail != 0` (dirty log or the wipe scan, S7) **and** the journal sb has the FAST_COMMIT incompat bit **and** `j_fc_replay_callback` is set (always set by `ext4_fc_init`, even with `fast_commit` off: fast_commit.c:2662-2669) - the fs compat flag and mount options do not gate replay (JOURNAL_FAST_COMMIT only gates `j_fc_cleanup_callback`) |
| layout | `N = s_num_fc_blks ?: 256` (jbd2.h:1763); log blocks `[s_first, s_maxlen - N)` (`wrap` at `j_last`), block `s_maxlen - N` in neither, fast-commit blocks `s_maxlen-N+1 .. s_maxlen-1` (N-1 usable), `j_fc_last = s_maxlen` is one past the end |
| external device | same code (device journal: `j_total_len` is the device-sb block count); no 64:1 ratio or 1024-log-block rule beyond S6 #7 |
| without the incompat bit | `jbd2_has_feature_fast_commit` false: `j_last = s_maxlen`, the log may use the area; nonzero `s_num_fc_blks` ignored (journal.c:1354, 1497) |
| compat flag only | fs `fast_commit` + journal without the bit: area not scanned; at the next mount S13 #3 sets the bit with `N` (ENOSPC when `s_maxlen - N < 1024`) |
| `mke2fs` default sizing, `s_num_fc_blks = regular/64`, bit not written by mke2fs | reader needs none of it: no ratio test; bit absent -> S6/S14 "without the bit" |
| debug | `fc_debug_force` / `fc_debug_max_replay`: `CONFIG_EXT4_DEBUG` only |

Quirk: `fc_replay_expected_off` is never reset after a scan (fast_commit.h:150), harmless for the single scan of a mount.

## S15. Fast-commit scan (`fc_do_one_pass` recovery.c:233-268 -> `ext4_fc_replay_scan` fast_commit.c:2447-2564)

Driver loop: `next_fc_block = j_fc_first; while (next_fc_block <= j_fc_last)`: `jread` (so block `j_fc_last = s_maxlen` is requested after a full area and `jread` refuses `offset >= j_total_len`: -EFSCORRUPTED, "JBD2: corrupted journal superblock"), callback with `off = block - j_fc_first` and `expected_commit_id = end_transaction`; `err < 0` or `err == JBD2_FC_REPLAY_STOP (0)` ends the loop; a negative `err` is returned and aborts recovery (nothing replayed, not even the ordinary log transactions of the same journal, because the scan pass failed). `traced`.

Scan callback, per block:

| step | condition | result |
|---|---|---|
| first block (`expected_off == 0`) | state reset; first tag's `fc_tag != HEAD(9)` (tag read without a length test) | return 0 = STOP, no error: area ignored (FC-045, FC-2007 first branch) |
| tag loop | `cur <= end - 4` (4-byte tag header: tag le16, len le16); 1-3 trailing bytes are skipped | FC-8240 |
| length | `tl.fc_len > end - val` (does not fit the block) or `!ext4_fc_value_len_isvalid` (2403): ADD_RANGE len == 16; DEL_RANGE == 12; CREAT/LINK/UNLINK `len - 8` in 1..255; INODE `len - 4` in 128..`s_inode_size`; PAD any; TAIL >= 8; HEAD == 8; any other tag value invalid | `fc_replay_num_tags ? STOP : -ECANCELED`. `fc_replay_num_tags` is the tag count at the last *valid TAIL* |
| ADD_RANGE | `ext4_fc_record_regions` (allocation only; ENOMEM -> error); counted in the CRC | no range test of ino or physical block |
| DEL_RANGE, LINK, UNLINK, CREAT, INODE, PAD | counted; `fc_crc = crc32c(fc_crc, tag+value)` (`ext4_chksum`, seed 0) | no inode-number test |
| TAIL | CRC over the TAIL header and `fc_tid` only (`4 + offsetof(fc_crc)` = 8 bytes); `tail.fc_tid == expected_tid && tail.fc_crc == fc_crc` -> `fc_replay_num_tags = fc_cur_tag`, regions valid; else `STOP` if `num_tags` else `-EFSBADCRC`. Then `fc_crc = 0` | CRC restarts per commit; PAD bytes and the HEAD are inside the CRC |
| HEAD | `fc_features & ~0` (`EXT4_FC_SUPPORTED_FEATURES` = 0, fast_commit.h:22) -> -EOPNOTSUPP (checked before the tid, whatever `num_tags`); `fc_tid != expected_tid` -> STOP (no error); else counted and CRC started | a HEAD is accepted at any offset (second commit in mid-block) |
| other tag value | not reached (rejected by the length test) | |
| order | `off != expected_off` -> -EFSCORRUPTED (never true with consecutive reads) | |

Errors from the scan: -ECANCELED (bad/unknown tag, bad length, zero tag before any valid TAIL), -EFSBADCRC (TAIL tid ok, CRC wrong, no earlier valid TAIL), -EOPNOTSUPP (unknown feature bits), -EFSCORRUPTED (past the end): all abort recovery -> "journal recovery failed" -> "error loading journal": refuse-mount. A zero tag block after a valid TAIL: STOP (the usual end). `traced`.
No jbd2 block checksum (csum v2/v3) is applied to fast-commit blocks; only the TAIL CRC (journal v2 or v3 or none alike). The csum v2 -> v3 conversion happens only in `jbd2_journal_set_features` after recovery. `traced`.

## S16. Fast-commit replay (`ext4_fc_replay` fast_commit.c:2570-2660, PASS_REPLAY)

Setup: first replay callback sets `EXT4_FC_REPLAY` in `s_mount_state` (2586-2589): `ext4_iget` then skips the inode checksum test (inode.c:5415) and the block-reference validation (inode.c:5585) until `ext4_fc_replay_cleanup` (super.c:5668). `fc_replay_num_tags == 0` -> `ext4_fc_set_bitmaps_and_counters`, STOP. Loop over tags: each tag (HEAD, TAIL, PAD included) decrements `num_tags`; at 0 -> STOP + `set_bitmaps_and_counters`; a handler returning `< 0` ends the loop and the error aborts recovery (refuse-mount, tags before it stay applied). Tags are applied in order; unknown tag -> -ECANCELED (not reachable after the scan).
`ext4_iget(.., EXT4_IGET_NORMAL)` of a number below `s_first_ino` (not 2), above `s_inodes_count`, or a quota/orphan-file inode number: `ext4_error "iget: illegal inode #"` + -EFSCORRUPTED (inode.c:5334-5343, ext4.h:3229): the error is logged and counted (errors=: `ext4_handle_error`, super.c:696-749; the journal pointer is still NULL during recovery so no journal abort; errors=panic panics), and handlers that ignore the failure continue. An inode with `i_links_count == 0` -> -ESTALE (the ORPHAN_FS exemption is not set during replay: inode.c:5449-5461; `s_mount_state |= EXT4_ORPHAN_FS` only around `ext4_orphan_cleanup`, super.c:5734).

| tag | handler | traced behaviour |
|---|---|---|
| ADD_RANGE | `ext4_fc_replay_add_range` 2129 | `ext4_iget(ino)` error -> return 0 (skip, `Inode not found`); else per remaining block: `ext4_map_blocks` lookup; unmapped -> `ext4_find_extent` + insert (new extent with `ee_len = map.m_len`, unwritten flag copied from the tag's `ee_len > 32768`); mapped at another physical start -> `ext4_ext_replay_update_ex` and old blocks marked free (`ext4_mb_mark_bb`); mapped at the same start -> `update_ex` toggles the unwritten state; later tags win on overlap; `len = ext4_ext_get_actual_len` (`ee_len` 0 -> 0: loop skipped, `ext4_ext_replay_shrink_inode`, return 0); physical start `ee_start_hi<<32 | ee_start_lo` (`ext4_ext_pblock`, no 64bit/volume-size test: `unobserved` whether `ext4_ext_insert_extent`/`mark_bb` reject it); errors from map/insert abort |
| DEL_RANGE | `ext4_fc_replay_del_range` 2256 | `iget` error -> 0; loop frees mapped ranges with `mark_bb(false)`; then `ext4_ext_remove_space(lblk, lblk + len - 1)` (u32 arithmetic). `len == 0`: loop skipped; `lblk == 0` -> end `0xFFFFFFFF == EXT_MAX_BLOCKS` -> **all extents removed** (extents.c:2879, 2970+); `lblk > 0` -> `end = lblk-1 < start`: `end < EXT_MAX_BLOCKS - 1` branch splits the extent holding `end` at `lblk` when it spans it, then `ext4_ext_rm_leaf` removes nothing for extents ending at `end` (loop exits when `ex_ee_block+len > start` is false) but can raise `EXT4_ERROR_INODE "can not handle truncate"` -EFSCORRUPTED for extent shapes where `b != ex_end` (extents.c:2693-2700); exact result per mapping shape `unobserved` |
| CREAT | `ext4_fc_replay_create` 2031 | `ext4_mark_inode_used(ino)`: `< s_first_ino` or `> s_inodes_count` -> -EFSCORRUPTED (ialloc.c:770); sets the bitmap bit (+ block-bitmap init for BLOCK_UNINIT). `ext4_iget(ino)` fails (nlink 0 -> -ESTALE) -> -EINVAL. Directory: parent `iget` failure -> `goto out` with `ret` 0 (tag skipped, no link); `ext4_init_new_dir` error ignored (ret 0). Then `ext4_fc_replay_link_internal`: parent `iget` failure -> ret 0, nothing linked; `__ext4_link` -> `__ext4_add_entry`: `generic_ci_validate_strict_name` (invalid UTF-8 in a casefolded dir of a strict-encoding fs -> -EINVAL -> replay error; `CONFIG_UNICODE` only), `ext4_fname_setup_filename(dir, name, lookup=0)`: encrypted parent without key -> -ENOKEY (fname.c:377); only -EEXIST is swallowed -> other errors abort recovery. No NUL or '/' test on the name (grep namei.c: none). Success: `set_nlink(inode, 1)` |
| LINK | `ext4_fc_replay_link` 1870 | inode `iget` error -> 0; then `link_internal` as above |
| UNLINK | `ext4_fc_replay_unlink` 1795 | inode or parent `iget` error -> 0; `__ext4_unlink` (namei.c:3228): `ext4_find_entry(dir, name, lookup=1)`: encrypted parent without key: name decoded as no-key name (base64, needs >= 9 decoded bytes else -ENOENT; `fname.c:393-399`) -> ENOENT -> `NULL` -> -ENOENT -> mapped to 0: tag has no effect; casefolded parent: `ext4_match` -> `generic_ci_match` (casefold compare, `CONFIG_UNICODE`; namei.c:1420-1446); entry found with a **different inode number**: during `EXT4_FC_REPLAY` the dentry is kept but `drop_nlink` still runs (3249-3287); -ENOENT -> 0 |
| INODE | `ext4_fc_replay_inode` 1925 | `ext4_iget(ino)` result only used to `ext4_ext_clear_bb`; `ext4_fc_record_modified_inode`; `ext4_get_fc_inode_loc`: `ino < 2` or `> s_inodes_count` -> -EFSCORRUPTED (inode.c:4895); copies tag bytes `[0,40)` and `[100, inode_len)` (`inode_len = fc_len - 4`, 128..`s_inode_size`) over the on-disk inode: `i_block` (40..100) is not copied, except for an INLINE_DATA inode (copied) and an extents inode whose header magic is wrong (header recreated); checksum fields are inside the copied range; written and `sync_dirty_buffer` immediately; then `ext4_mark_inode_used(ino)`: `ino < s_first_ino` (special inodes 3..10 etc.) -> -EFSCORRUPTED **after** the inode table was already overwritten; then `ext4_iget(ino)`: failure (e.g. `i_links_count == 0` -> -ESTALE, bad extra_isize, bad mode) -> **-EFSCORRUPTED**: abort; `ext4_ext_replay_set_iblocks` unless inline data; `ext4_inode_csum_set` (recomputes only when `s_creator_os == Linux` and metadata_csum: inode.c:116-126; without metadata_csum the tag's bytes remain). Old tags (128 + extra_isize bytes only) leave the on-disk bytes past that range untouched |
| PAD | counted | no effect |
| HEAD | no-op | |
| TAIL | `WARN_ON(tid != expected)` only | |

Idempotence (second replay of the same area): ADD_RANGE finds the same mapping and re-applies the state (2228-2240); INODE rewrites the same bytes; CREAT: `mark_inode_used` no-op, `__ext4_link` -> -EEXIST swallowed (`drop_nlink` undone by `set_nlink(1)`); UNLINK -> -ENOENT -> 0. `traced`.
Scan/replay exclusion: area replayed from the first HEAD every time (nothing records progress). After replay: `ext4_fc_set_bitmaps_and_counters` re-marks blocks of modified inodes (2317-2369).
`unobserved`: allocator behaviour (`ext4_mb_mark_bb`), ENOMEM paths, whether replayed sb/gdt blocks are used by later mount steps.

## S17. Orphan file load (`ext4_init_orphan_info` orphan.c:567-647, super.c:5716)

Runs on every mount (rw and ro) when the `orphan_file` feature is set, after journal recovery and before `ext4_orphan_cleanup`; failure -> `failed_mount7`: refuse-mount.

| # | condition | outcome |
|---|---|---|
| 1 | `ext4_iget(s_orphan_file_inum, EXT4_IGET_SPECIAL)` fails (number < 2 or > `s_inodes_count`, zero links, checksum, extents, size) | `"get orphan inode failed"`, error returned. No test that it is a regular file, outside `s_first_ino`, or unlinked from directories |
| 2 | `i_size > (512 << i_blkbits)` (strict) | `"orphan file too big: %llu"` -EFSCORRUPTED: 512 blocks mount, 513 refuse. Limit is in bytes via `i_blkbits` |
| 3 | `of_blocks = i_size >> blocksize_bits` (floor; 0 allowed -> nothing loaded, `kvmalloc_objs` of 0) | |
| 4 | per block `ext4_bread(NULL, inode, i, 0)`: error -> that error; NULL (hole / unmapped) -> -EIO; unwritten extents are read as stored (`ext4_getblk` maps the block and `getblk` on the bdev, inode.c:976-1046; unwritten flag not tested) | refuse-mount |
| 5 | `ob_magic != 0x0b10ca04` (tail = last 8 bytes: magic, checksum) | `ext4_error "orphan file block %d: bad magic"`, -EIO (errors= policy applies first: panic / remount-ro flag) |
| 6 | `metadata_csum` only: `ob_checksum != crc32c(of_csum_seed = i_csum_seed of the orphan inode, le64(bh->b_blocknr), entries [0, (bs-8)/4))` | `"bad checksum"` -EIO. Without `metadata_csum` the field is never read (orphan.c:537): stale values not detected |
| 7 | `ob_free_entries` = count of zero slots (`(blocksize-8)/4` slots per block: 254 at 1 KiB, 1022 at 4 KiB) | |

Orphan file needs no journal at load; `ext4_orphan_add` returns 0 without a journal (orphan.c:110), the file stays as is. `traced`.
Size tiers of mke2fs (ORPHAN-2500..2502): reader accepts every file up to 512 blocks, so tiers up to 512 blocks mount; 2500 tier above 512 blocks refuses (S17 #2).

## S18. Orphan cleanup and RO special case

`ext4_orphan_cleanup` (orphan.c:379-506), called for every mount:

| # | condition | outcome |
|---|---|---|
| 1 | `s_last_orphan == 0 && orphan file empty` | return ("no orphan inodes to clean up") |
| 2 | `bdev_read_only(sb bdev)` | "write access unavailable, skipping orphan cleanup" |
| 3 | `!ext4_feature_set_ok(sb, 0)` (unknown rocompat) | skip, INFO |
| 4 | `s_mount_state & ERROR_FS` (from `es->s_state`, or set by `ext4_clear_journal_err`) | rw mount with `s_last_orphan`: "Errors on filesystem, clearing orphan list." `s_last_orphan = 0`; ro mount: list kept; **orphan file entries are left untouched in both**; return |
| 5 | ro mount: `sb->s_flags &= ~SB_RDONLY` temporarily ("orphan cleanup on readonly fs"), quotas enabled if needed | cleanup runs on ro mounts too |
| 6 | list: `while (s_last_orphan)`: `ext4_orphan_get`: number `< s_first_ino` or `> s_inodes_count`, inode bitmap bit clear, `ext4_iget` error, `nlink && !ext4_can_truncate`, bad inode, or `NEXT_ORPHAN (i_dtime) > s_inodes_count` -> `ext4_error "bad orphan inode"` and `s_last_orphan = 0`, chain cut (rest of the chain not processed); else `ext4_process_orphan`: `i_nlink` > 0 -> `ext4_truncate` to `i_size` (blocks past `i_size` freed), `== 0` -> `iput` deletes it (`ext4_evict_inode`, not traced here) | ialloc.c:1378-1448; the iget during cleanup has `ORPHAN_FS` set, so a zero-link inode with nonzero mode is returned (inode.c:5449); an orphan fast symlink skips size checks and requires nlink 0 (inode.c:5626-5633) |
| 7 | orphan file: for each block, each nonzero slot (zero slots skipped, scanning continues), `ext4_orphan_get(slot)` (same checks); error -> `continue` (that entry skipped, others processed); state `EXT4_STATE_ORPHAN_FILE`; processed after the list | all blocks scanned |
| 8 | no journal: `needs_recovery` forced 0 (super.c:5569) but cleanup still runs and deletes (`ext4_orphan_del` works while `EXT4_ORPHAN_FS` is set) | |

`ext4_mark_recovery_complete` (super.c:6385-6418), when `needs_recovery` (list nonzero, `orphan_present` or `needs_recovery` flag): `jbd2_journal_flush`; if **ro mount** and (needs_recovery flag or `orphan_present`): orphan file not empty (any free count != slots) -> `ext4_error "Orphan file not empty on read-only fs."` -EFSCORRUPTED: refuse-mount (`failed_mount9`); else clear both flags and commit the sb. On a **rw mount** nothing is cleared here: `ext4_setup_super` (super.c:3170-3174) sets `needs_recovery` and, with `orphan_file`, `orphan_present`; they are cleared at unmount (super.c:1336-1341), freeze (6546-6549) or the ro case above. So `orphan_present` with no entries is not cleared by a rw mount. `traced`.

## S19. Not checked (read and used as stored)

| field / item | where used | pointer |
|---|---|---|
| `s_jnl_blocks[17]`, `s_jnl_backup_type` | never read | ext4.h:1434-1439 (definition only) |
| journal inode number 8 | not special-cased; `s_journal_inum` is used as is | super.c:6131 |
| `large_file` with a journal over 2 GiB | not consulted | ext4.h:3529 |
| journal sb `s_nr_users`, `s_users[]` for an internal journal | never read; `s_users` never read at all | super.c:6107 (device only) |
| `s_dynsuper`, `s_max_transaction`, `s_max_trans_data`, `s_padding2`, `s_padding[40]` | never read | grep jbd2 / ext4: none |
| `s_uuid` of the journal sb vs descriptor first-tag UUID (16 bytes after the first tag) | skipped, never compared; vs filesystem UUID never compared | recovery.c:578-579 |
| `s_checksum_type` / `s_checksum` with csum v1 or none | not read | journal.c:1379 |
| journal sb `s_feature_compat` unknown bits | ignored | journal.c:1346-1349 |
| `h_commit_sec/nsec` | only compared with the previous commit time in the failure paths | recovery.c:794-865 |
| commit `h_chksum_type`/`h_chksum_size` with v2/v3 | not read | recovery.c:853 |
| tag block number range, revoke block number range | not compared with the volume | recovery.c:551, 987-991 |
| `JBD2_MAX_JOURNAL_BLOCKS` (10,240,000) | does not exist in v7.3 code: no upper bound on `s_maxlen` besides S6 #3 | grep: none |
| `s_first` upper bound vs `s_maxlen` | only `s_first < j_total_len` and the 1024-block rule | journal.c:1331, 1712 |
| fast-commit area 64:1 ratio, `s_num_fc_blks` upper bound | only `s_maxlen - 1024 >= N` | journal.c:1357 |
| descriptor tag `t_blocknr_high` without 64bit | not read (read only with the feature) | recovery.c:393-395 |
| inode numbers in fast-commit tags | not tested at scan time | fast_commit.c:2403-2428 |
| fast-commit ADD_RANGE physical block | not range-tested at scan | fast_commit.c:2499-2509 |
| orphan inode: regular file, unlinked, >= first_ino | not tested | orphan.c:583 |
| `i_links_count`, `i_mode` of an orphan-file slot's inode vs the slot | checked only through `ext4_orphan_get` | ialloc.c:1387-1421 |

## Index: record ID -> section

Format `ID -> sections`; `note` = trace-specific remark for the check unit. `not covered` = the reader code read does not settle it.

### FC records
EXT4-VAL-FASTCOMMIT-015 -> S13#3, S14 (fs compat flag only turns `JOURNAL_FAST_COMMIT` on; reader unaffected otherwise)
EXT4-VAL-FASTCOMMIT-015 -> S6#7, S14
EXT4-VAL-FASTCOMMIT-015 -> S14 (same code for a device journal), S5
EXT4-VAL-FASTCOMMIT-039 -> S6#7, S14, S13#3 (0 means 256)
EXT4-VAL-FASTCOMMIT-015 -> S14 (`j_last = s_maxlen - N`; block `s_maxlen - N` unused; N-1 usable; `j_fc_last` is past the end)
EXT4-VAL-FASTCOMMIT-015 -> S14 gate, S8 end, S15
a removed case -> S7 (`j_tail == 0`: no recovery, area unread)
EXT4-VAL-FASTCOMMIT-001 -> S14 gate (replay does not need the fs flag; `fc_debug_force` is debug-config only)
EXT4-VAL-FASTCOMMIT-002 -> S15 driver loop (`jread(s_maxlen)` -EFSCORRUPTED), S7; also on the wipe path
EXT4-VAL-FASTCOMMIT-015 -> S15 HEAD (`fc_len == 8`, features must be 0)
EXT4-VAL-FASTCOMMIT-003 -> S15 (no HEAD needed after block 0; CRC restarts after each TAIL)
EXT4-VAL-FASTCOMMIT-015 -> S15 TAIL (CRC over tags up to and including `fc_tid`; `fc_len >= 8`)
EXT4-VAL-FASTCOMMIT-004 -> S15 loop condition (`cur <= end-4`; tail bytes 1-3 skipped)
EXT4-VAL-FASTCOMMIT-005 -> S15 HEAD (stale tid: STOP, no error, kernel); note: nonzero `fc_features` or `fc_len != 8` on a stale HEAD errors first
EXT4-VAL-FASTCOMMIT-017 -> S15 (PAD any length counted into CRC)
EXT4-VAL-FASTCOMMIT-006 -> S15 (PAD length 0 valid; loop bound 4 bytes)
EXT4-VAL-FASTCOMMIT-007 -> S15 loop condition
EXT4-VAL-FASTCOMMIT-027 -> S15 length 16, S16 ADD_RANGE
EXT4-VAL-FASTCOMMIT-040 -> S16 ADD_RANGE (unwritten flag from `ee_len > 32768`)
EXT4-VAL-FASTCOMMIT-008 -> S16 ADD_RANGE (`ee_len` 32768 = written 32768)
EXT4-VAL-FASTCOMMIT-029 -> S16 ADD_RANGE
EXT4-VAL-FASTCOMMIT-009 -> S15 length 12, S16 DEL_RANGE
EXT4-VAL-FASTCOMMIT-015 -> S15 INODE length, S16 INODE (`i_block` not copied for extent inodes)
EXT4-VAL-FASTCOMMIT-010 -> S15 INODE (`len-4 >= 128`), S16 INODE
EXT4-VAL-FASTCOMMIT-033 -> S16 INODE (INLINE_DATA: `i_block` copied; whole tag bytes copied)
EXT4-VAL-FASTCOMMIT-011 -> S16 INODE (bytes past `128+extra` left as on disk)
EXT4-FC-027 -> S16 INODE; note: `i_links_count == 0` makes the re-read `ext4_iget` fail -ESTALE -> -EFSCORRUPTED, recovery aborts (traced fast_commit.c:1992-1998, inode.c:5449-5460)
EXT4-VAL-FASTCOMMIT-015 -> S16 CREAT (after INODE; `mark_inode_used`, link, `set_nlink(1)`)
EXT4-VAL-FASTCOMMIT-012 -> S16 CREAT (`ext4_init_new_dir`; parent iget failure skips)
EXT4-VAL-FASTCOMMIT-012 -> S16 CREAT (any type is linked; only dir special-cased)
EXT4-VAL-FASTCOMMIT-013 -> S16 LINK
EXT4-VAL-FASTCOMMIT-013 -> S16 UNLINK (-ENOENT ignored)
EXT4-VAL-FASTCOMMIT-013 -> S16 (tags applied in order)
EXT4-VAL-FASTCOMMIT-013 -> S15 name length 1
EXT4-VAL-FASTCOMMIT-014 -> S15 name length 255 (`<= EXT4_NAME_LEN`)
EXT4-VAL-FASTCOMMIT-027 -> S16 (order of application)
EXT4-VAL-FASTCOMMIT-037 -> S15 first block
EXT4-VAL-FASTCOMMIT-015 -> S7, S14, S15, S16
EXT4-VAL-FASTCOMMIT-016 -> S15 TAIL (STOP when an earlier TAIL was valid), S16 (only `num_tags` tags replayed)
EXT4-VAL-FASTCOMMIT-017 -> S15 (CRC runs across blocks)
EXT4-DMG-FASTCOMMIT-018 -> S15; note: zero tag with `num_tags == 0` -> -ECANCELED -> recovery fails -> refuse-mount (traced fast_commit.c:2553-2555)
EXT4-VAL-FASTCOMMIT-019 -> S14 (bit absent: not scanned), S13#3
EXT4-VAL-FASTCOMMIT-015 -> S14 (no ratio test), S6#7
EXT4-VAL-FASTCOMMIT-015 -> S6#7 (`s_maxlen - 1024 < N` false at equality), S13#3 (`j_last - N < 1024` false at equality)
a removed case -> S13#3 (`-ENOSPC` when `s_maxlen - 256 < 1024`), S14
EXT4-VAL-FASTCOMMIT-020 -> S8#3, S11 (kernel wraps at `j_last`; e2fsck not covered)
EXT4-VAL-FASTCOMMIT-021 -> S16 CREAT/LINK (raw bytes; no UTF-8 test unless strict casefold dir)
EXT4-VAL-FASTCOMMIT-022 -> S16 UNLINK/CREAT/LINK (casefold: `ext4_match` `generic_ci_match`; `CONFIG_UNICODE`)
EXT4-VAL-FASTCOMMIT-019 -> S6#7, S14
EXT4-VAL-FASTCOMMIT-023 -> S16 ADD_RANGE (`ext4_ext_pblock`, no range test)
EXT4-VAL-FASTCOMMIT-034 -> S16 INODE (recompute requires metadata_csum and `s_creator_os == Linux`)
EXT4-VAL-FASTCOMMIT-015 -> S15 (no jbd2 csum on fc blocks)
EXT4-VAL-FASTCOMMIT-024 -> S16 idempotence
EXT4-VAL-FASTCOMMIT-005 -> S15 (first tag not HEAD: silent STOP; HEAD stale tid: STOP; unknown features or `fc_len != 8`: error)
EXT4-VAL-FASTCOMMIT-027 -> S16 ADD_RANGE
EXT4-CHK-FASTCOMMIT-041 -> S15 TAIL (-EFSBADCRC / STOP), S7
EXT4-VAL-CSUM-001 -> S16 INODE (without metadata_csum nothing recomputed)
EXT4-GRD-FASTCOMMIT-025 -> S16 ADD_RANGE (`len 0`), S15
a removed case -> S16 DEL_RANGE (`lblk 0` removes all extents; `lblk > 0` see table)
EXT4-VAL-FASTCOMMIT-026 -> S15 HEAD at any offset
EXT4-VAL-FASTCOMMIT-030 -> S16 ADD_RANGE (iget error returns 0)
EXT4-FC-062 -> S15 (no jbd2 csum), S13#2
EXT4-VAL-FASTCOMMIT-027 -> S16 ADD_RANGE (remap, old blocks freed)
EXT4-FC-064 -> S16 UNLINK (encrypted parent without key; names under 12 base64 chars always -ENOENT; others not traced, `unobserved`)
EXT4-VAL-FASTCOMMIT-028 -> S16 CREAT/LINK (encrypted parent: -ENOKEY from `fscrypt_setup_filename` lookup=0, aborts recovery; `keysetup.c:707` not read, `unobserved`)

### JOURNAL records
EXT4-VAL-JOURNAL-001 -> S4 (mapping follows i_flags), S6
EXT4-VAL-JOURNAL-021 -> S4
EXT4-JOURNAL-003 -> S19 (never read)
EXT4-VAL-JOURNAL-002 -> S2 (no-journal branch)
EXT4-VAL-JOURNAL-049 -> S5 (sb at block `1024/bs`, journal sb `+1`)
EXT4-VAL-JOURNAL-003 -> S5
EXT4-VAL-JOURNAL-004 -> S5, S3#3, S19
EXT4-JOURNAL-083 -> S5#8
EXT4-VAL-JOURNAL-005 -> S6#5, S13#2-4 (V1: csum/fc/64bit feature sets fail; data mode depends on `data=`/`s_default_mount_opts`)
EXT4-VAL-JOURNAL-006 -> S6, S12, S13 (revoke bit set at first runtime revoke, not at mount; 64bit and csum at mount)
EXT4-VAL-JOURNAL-018 -> S10
EXT4-VAL-JOURNAL-011 -> S6 (tag size), S11
EXT4-VAL-JOURNAL-007 -> S13#1, S6 (tag size)
EXT4-VAL-JOURNAL-008 -> S8#8, S9#2
EXT4-VAL-JOURNAL-020 -> S9#5
EXT4-VAL-JOURNAL-009 -> S6 (tag 10/14 bytes), S9, S11
EXT4-JOURNAL-017 -> S6, S9, S11
EXT4-VAL-JOURNAL-010 -> S6 tag size, S11 walk
EXT4-VAL-JOURNAL-011 -> S6 tag size, S11
EXT4-VAL-JOURNAL-052 -> S6 tag size, S11
EXT4-VAL-JOURNAL-009 -> S6 tag size, S11
EXT4-VAL-JOURNAL-012 -> S6 tag size, S11
EXT4-JOURNAL-017 -> S6 tag size, S11
EXT4-VAL-JOURNAL-010 -> S11 walk (+16 after a tag without SAME_UUID)
EXT4-VAL-JOURNAL-013 -> S8#8-9, S11
EXT4-VAL-JOURNAL-014 -> S8#9, S11 (tags to block end)
EXT4-VAL-JOURNAL-015 -> S11 (ESCAPE)
EXT4-VAL-JOURNAL-039 -> S10
EXT4-VAL-JOURNAL-016 -> S10
EXT4-VAL-JOURNAL-018 -> S10, S8#10
EXT4-VAL-JOURNAL-017 -> S10
EXT4-VAL-JOURNAL-018 -> S10 (`tid_gt` rule), S11
EXT4-VAL-JOURNAL-019 -> S10, S11
EXT4-VAL-JOURNAL-045 -> S8 (commit counts; `next_commit_ID++`)
EXT4-VAL-JOURNAL-010 -> S9#3 (no checksum feature: accepted)
EXT4-VAL-JOURNAL-020 -> S9#5 (async: scan continues, `end_transaction` stops replay; non-async: `j_failed_commit`)
a removed case -> S12 (`j_head == 0` -> `s_first`)
a removed case -> S12 (`s_head`)
EXT4-VAL-JOURNAL-021 -> S7, S11
EXT4-VAL-JOURNAL-021 -> S8, S11
EXT4-VAL-JOURNAL-041 -> S8#4-6 (silent end, no replay of the transaction without commit)
EXT4-VAL-JOURNAL-022 -> S8#3, S11 (wrap at `j_last`)
EXT4-VAL-JOURNAL-023 -> S7 (`s_start == 0`: flag only left for `setup_super`/`mark_recovery_complete`)
EXT4-VAL-JOURNAL-051 -> S12 (`s_errno`)
EXT4-VAL-JOURNAL-024 -> S8#1, S10 (modulo compare for replay end and revoke; scan equality)
EXT4-VAL-JOURNAL-033 -> S8#4-5
EXT4-VAL-JOURNAL-021 -> S6#7, S6 journal_reset (1024 passes)
EXT4-VAL-JOURNAL-025 -> S19 (no upper bound), S4
EXT4-VAL-JOURNAL-010 -> S11
EXT4-VAL-JOURNAL-044 -> S3#8, S11
EXT4-VAL-JOURNAL-030 -> S9#2
EXT4-VAL-JOURNAL-031 -> S9#4
EXT4-VAL-JOURNAL-020 -> S9#5, S12
EXT4-VAL-JOURNAL-032 -> S9#1b/#5
EXT4-VAL-JOURNAL-033 -> S8#5
EXT4-VAL-JOURNAL-034 -> S8 `done`, S12
EXT4-VAL-JOURNAL-002 -> S2, S19
a removed case -> S4 (zero inode 8: iget "special inode unallocated" -> "no journal found" -EFSCORRUPTED)
EXT4-JOURNAL-083 -> S5#8
EXT4-VAL-JOURNAL-035 -> S10
EXT4-VAL-JOURNAL-037 -> S11, S19
EXT4-VAL-JOURNAL-001 -> S4 (block map via `ext4_map_blocks`; `ext4_ind_map_blocks` not read: `unobserved` for the indirect levels)
EXT4-VAL-JOURNAL-006 -> S4, S6 (`j_total_len = s_maxlen`)
EXT4-VAL-JOURNAL-006 -> S6 (size from `s_maxlen`)
a removed case -> S7 (clean: no block read)
EXT4-VAL-JOURNAL-051 -> S12 (`s_errno`)
EXT4-VAL-JOURNAL-001 -> S4 (`ext4_ind_map_blocks`, `unobserved`)
EXT4-VAL-EXTENT-005 -> S4 (depth <= 5 accepted; deeper -EFSCORRUPTED)
EXT4-VAL-JOURNAL-038 -> S4 (bmap ignores unwritten)
EXT4-VAL-JOURNAL-025 -> S4, S19 (`large_file` not read)
EXT4-VAL-JOURNAL-025 -> S4, S19
EXT4-VAL-JOURNAL-025 -> S4 (`i_size_high`), S19
EXT4-VAL-JOURNAL-042 -> not covered (v7.3 has no journal creation at mount: grep `create_journal`: none; past driver not read)
EXT4-VAL-JOURNAL-005 -> S13#1
EXT4-VAL-JOURNAL-005 -> S13#2
EXT4-JOURNAL-083 -> S5#8
EXT4-VAL-JOURNAL-005 -> S13#3 (fc default on with the fs flag; V1 fails `set_features`)
EXT4-VAL-EXTENT-001 -> S4
EXT4-JOURNAL-099 -> S19
EXT4-VAL-JOURNAL-004 -> S19, S6#3
EXT4-VAL-JOURNAL-045 -> S8#6, S10 (block types handled whatever their position)
EXT4-VAL-JOURNAL-037 -> S11, S19
a removed case -> S9, S19
EXT4-VAL-JOURNAL-026 -> S10 (`r_count` bounds)
EXT4-VAL-JOURNAL-014 -> S8#9, S11
a removed case -> S8, S9
a removed case -> S8#4
EXT4-VAL-JOURNAL-046 -> S8#5
EXT4-VAL-JOURNAL-021 -> S11
EXT4-VAL-JOURNAL-045 -> S10
EXT4-JOURNAL-099 -> S12 (`journal_reset` head check; fast-commit area accepted)
EXT4-CSUM-008 -> S5#4
EXT4-VAL-JOURNAL-004 -> S5#8, S19 (`s_users[0]` not compared)
EXT4-VAL-JOURNAL-003 -> S5#8 (no kernel code ever sets `s_nr_users`)
EXT4-VAL-JOURNAL-042 -> S19, S4
EXT4-VAL-JOURNAL-027 -> S4
a removed case -> S6 (`j_total_len = s_maxlen`)
EXT4-BIGALLOC-001 -> S4 overhead note
EXT4-VAL-JOURNAL-028 -> S4 (64-bit `m_pblk`)
EXT4-VAL-JOURNAL-029 -> S6#6

### ORPHAN records
EXT4-VAL-SUPER-004 -> S18#6 (no directory scan; reaches inode through the chain)
EXT4-VAL-SUPER-004 -> S18#6
EXT4-VAL-SUPER-005 -> S18#6 (nlink > 0: `ext4_truncate`)
EXT4-VAL-SUPER-005 -> S18#6
EXT4-VAL-SUPER-004 -> S18#6 (fast symlink path; slow symlink `ext4_ext_check_inode` `unobserved`)
EXT4-ORPHAN-014 -> S18#6-7 (list first, file second)
EXT4-ORPHAN-014 -> S17#1, S19
EXT4-ORPHAN-014 -> S17#4, S4 (block map read by `ext4_bread`)
EXT4-ORPHAN-014 -> S17#5-7
EXT4-ORPHAN-014 -> S17#6
EXT4-ORPHAN-014 -> S17#6 (not read without metadata_csum)
EXT4-ORPHAN-014 -> S17
EXT4-ORPHAN-014 -> S17#2
EXT4-ORPHAN-014 -> S18#7
EXT4-ORPHAN-014 -> S18 end (rw mount does not clear the flag; ro mount and unmount do)
EXT4-ORPHAN-014 -> S18#7
EXT4-ORPHAN-014 -> S17 (loads without journal), S18#8
EXT4-ORPHAN-014 -> S18#7
EXT4-ORPHAN-014 -> S17#2 (tiers above 512 blocks refuse)
EXT4-ORPHAN-014 -> S17#2
EXT4-ORPHAN-014 -> S17#2
EXT4-ORPHAN-014 -> S17#4
EXT4-ORPHAN-014 -> S17#4
EXT4-ORPHAN-014 -> S17#6, S1 (mount fails after recovery)
EXT4-ORPHAN-014 -> S17#6
EXT4-ORPHAN-014 -> S18#4, S18 end (ro mount refuse; rw mount leaves entries)
a removed case -> S18#1
EXT4-VAL-SUPER-004 -> S18#6, S18#8, S2
EXT4-ORPHAN-014 -> S17#7, S18#1
EXT4-ORPHAN-014 -> S17#2
EXT4-ORPHAN-014 -> S17#3, S18
EXT4-VAL-SUPER-004 -> S18#6 reaches `iput`; `ext4_evict_inode` xattr release not read: not covered
EXT4-VAL-SUPER-004 -> S18#6; deletion path (`ext4_evict_inode`) not read: not covered
EXT4-ORPHAN-014 -> S17#4 (reads logical blocks)

### Invariant records
EXT4-DMG-FASTCOMMIT-042 -> S15 TAIL (no earlier valid TAIL: -EFSBADCRC refuse-mount; earlier valid TAIL: STOP, not-detected), S7
EXT4-CHK-FASTCOMMIT-043 -> S15 HEAD (-EOPNOTSUPP)
EXT4-GRD-FASTCOMMIT-046 -> S15 length (-ECANCELED / STOP)
EXT4-CHK-FASTCOMMIT-044 -> S15 length
EXT4-GRD-FASTCOMMIT-045 -> S16 (INODE: -EFSCORRUPTED after `ext4_error`; CREAT: `mark_inode_used` -EFSCORRUPTED; ADD_RANGE/DEL_RANGE/LINK/UNLINK/parent: skipped; `ext4_error` logged by `iget`)
EXT4-INV-FASTCOMMIT-006 -> S16 (no NUL or '/' test)
EXT4-INV-FASTCOMMIT-007 -> S16 CREAT (`mark_inode_used`, then `ext4_iget` -ESTALE -> -EINVAL)
EXT4-GRD-FASTCOMMIT-046 -> S15 loop condition
EXT4-CHK-JOURNAL-053 -> S6#1
EXT4-GRD-JOURNAL-054 -> S6#1
EXT4-CHK-JOURNAL-057 -> S6#2
EXT4-GRD-JOURNAL-054, EXT4-GRD-JOURNAL-055 -> S6#7 (V2), S6 journal_reset (V1 and V2, after recovery)
EXT4-GRD-JOURNAL-056 -> S6#3 (strict `>`)
EXT4-INV-JOURNAL-006 -> S6#4, S6 journal_reset
EXT4-CHK-JOURNAL-057 -> S6#6
EXT4-CHK-JOURNAL-057 -> S6#6
EXT4-INV-JOURNAL-009 -> S6#8
EXT4-INV-JOURNAL-010 -> S6#9
EXT4-INV-JOURNAL-011 -> S6#10
EXT4-CHK-JOURNAL-058 -> S6#11 (-EFSBADCRC)
EXT4-INV-JOURNAL-013 -> S6#5, S19
EXT4-GRD-JOURNAL-059 -> S8#2 (`jread` -EFSCORRUPTED), S11 (wrap), S7
EXT4-INV-JOURNAL-015 -> S3#3
EXT4-GRD-GROUP-039 -> S4 (iget SPECIAL failures: "no journal found"; zero link count never reaches the "deleted" test)
EXT4-INV-JOURNAL-017 -> S4
EXT4-GRD-BLOCKMAP-016 -> S4 (block 0 -> "Cannot locate journal superblock" -EINVAL; later hole: `ext4_journal_bmap` logs and aborts but returns 0 with the logical number as physical block; abort is a no-op during recovery)
EXT4-INV-JOURNAL-019 -> S19
EXT4-CHK-SUPER-021 -> S5#3
EXT4-CHK-CSUM-015 -> S5#4
EXT4-INV-JOURNAL-022 -> S5#5
EXT4-INV-JOURNAL-023 -> S3#2, S5#1
EXT4-INV-JOURNAL-024 -> S2, S4 note (`s_journal_inum` not read without `has_journal`)
EXT4-INV-JOURNAL-025 -> S2 (noload + rw + flag: refuse; default mount without `has_journal`: flag left)
EXT4-INV-JOURNAL-026 -> S7 (wipe: warn and continue only if the scan is clean; scan error or `j_failed_commit` refuses)
EXT4-CHK-JOURNAL-060 -> S8#7, S9#1
EXT4-CHK-JOURNAL-060 -> S8#10, S9#1, S10
EXT4-CHK-JOURNAL-061 -> S11 (csum; other blocks replayed, mount refused after)
EXT4-CHK-JOURNAL-062 -> S9#3-5
EXT4-CHK-JOURNAL-063 -> S9#2, #5
EXT4-GRD-JOURNAL-064 -> S10 (-EINVAL in SCAN)
EXT4-GRD-JOURNAL-054 -> S5#8, S19
EXT4-GRD-JOURNAL-065 -> S11, S10 (no range test; below ext4: `unobserved`)
EXT4-INV-JOURNAL-035 -> S4, S19
