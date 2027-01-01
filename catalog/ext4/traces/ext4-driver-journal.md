# Trace: ext4 driver, journal, fast commits, orphans, state, MMP (linux v7.3)

Pointers: `path:line symbol` in linux `v7.3` (`fs/jbd2/`, `fs/ext4/`, `include/linux/jbd2.h`) unless `@tag` or another source is
named. Marks: **traced** = followed in the code to the write; **documented** = stated by a comment, a record or another trace, not
followed; **unobserved** = the code does not settle it (runtime state, kernel config, race, timing, a path not read; the reason is
given). Layouts and offsets of mke2fs-made structures are not repeated: `catalog/ext4/traces/mke2fs.md` section 12 (G1 = `-t ext4`
64 MiB, BS 1024; G2 = `-t ext4 -b 4096` 64 MiB, BS 4096). Quota, extent and allocator-heavy forms are in `ext4-driver-quota.md` and
`ext4-driver-extents.md`. `BS` = block size, `tid` = jbd2 transaction id, `jsb` = journal superblock, `esb` = ext4 superblock.
All jbd2 on-disk fields are big-endian; all fast-commit and ext4 fields little-endian.

## 0. Record to section map

| Records | Sections |
|---|---|
| EXT4-VAL-FASTCOMMIT-015..039, 046, 047, 070, 073, 078, 113, 2000..2008, 2150, 2451, 3705 | 8 (fast commit), 3.4 (fc_debug_force, data=journal), 2 |
| EXT4-VAL-JOURNAL-018, 034..036 (revoke), 041/2401 (checkpoint ioctl), 1046, 2402, 757, 028, 027, 030, 045, 048, 1037, 1040, 1042, 1044 | 4, 5, 6, 7 |
| EXT4-VAL-JOURNAL-011, 017, 018, 020, 021, 022, 025, 026, 031..033, 038, 039 (feature sets, tag forms, commit forms) | 3 (features), 4.2 to 4.5 |
| EXT4-VAL-SUPER-004..006, 018..020, 932, 933, 963, 964, 1024, 2250 | 9 |
| a removed case, 011, 013, 014, 4002, 4120 | 10 |
| a removed case..006, 008, 011, 015, 668 | 11 |
| bases | 12, 13 |

## 1. What a mount and an unmount write (the order decides every crash state)

Entry: `ext4_fill_super` (super.c:5347 s_mount_state read ... 5764). Every row is a write to disk unless marked memory.

| Step | Code | Write | Mark |
|---|---|---|---|
| 1 | `sbi->s_mount_state = es->s_state & ~FC_REPLAY` | memory: the state restored at unmount | traced super.c:5347 |
| 2 | `ext4_check_journal_data_mode` | memory: `data=journal` clears the fast-commit option (opt2 JOURNAL_FAST_COMMIT), delalloc, dioread_nolock | traced super.c:5065-5097 |
| 3 | `needs_recovery = s_last_orphan != 0 \|\| orphan_present \|\| journal_needs_recovery` (on-disk values, before this mount changes them) | memory | traced super.c:5524-5526 |
| 4 | `ext4_multi_mount_protect` (feature mmp and not read-only) | MMP block, section 10 | traced super.c:5530-5534 |
| 5 | journal load (section 2.1): `ext4_load_and_init_journal` -> `ext4_load_journal` -> `jbd2_journal_load` | possible jsb write (s_start != 0), possible esb write (restored error info), recovery replay | traced super.c:5541-5543, 6126-6257 |
| 6 | `ext4_setup_super` (rw only) | **esb written directly** (`ext4_commit_super`): `s_mnt_count`+1, `s_mtime`, and with a journal `journal_needs_recovery` set, `orphan_present` set when `orphan_file` is on; without a journal `s_state &= ~VALID_FS` | traced super.c:3131-3187, 5652 |
| 7 | `ext4_init_orphan_info` | memory (orphan file blocks pinned); refuses on bad magic or checksum | traced super.c:5716, orphan.c:567-647 |
| 8 | `ext4_orphan_cleanup` | deletes or truncates orphans through journal transactions | traced super.c:5735; section 9.4 |
| 9 | `ext4_mark_recovery_complete` only if step 3 was true | `jbd2_journal_flush` (journal emptied, jsb written); read-only mounts also clear needs_recovery and orphan_present | traced super.c:5745-5750, 6385-6418 |

Facts that follow (each traced from the rows):

- A read-write mount of a volume with a journal sets `journal_needs_recovery` in the esb **at mount**, before any transaction. An
  idle mount that is cut off leaves needs_recovery set, `s_start` 0 (journal empty) and, with `orphan_file`, orphan_present set
  (super.c:3170-3174). The esb copy is written with `s_wtime`, `s_kbytes_written` and the free counts of that moment
  (`ext4_update_super`, super.c:6260-6333).
- The driver never sets or clears `has_journal`, `fast_commit`, `orphan_file`, `mmp`, `journal_dev` or writes `s_jnl_blocks`,
  `s_jnl_backup_type`, `s_errors`, `s_lastcheck`, `s_last_mounted`, `s_mmp_block`, `s_orphan_file_inum`: grep of the setters in
  `fs/ext4/*.c` finds only needs_recovery and orphan_present (super.c:1338-1339, 3171-3173, 6411-6412, 6547-6549, 6571-6573); the
  only esb journal fields written are `s_journal_inum` when a mount passes a different number (super.c:6246-6249) and, on an
  external journal, `s_journal_dev`. traced.
- `s_max_mnt_count` is rewritten only when it is 0 (to `EXT4_DFL_MAX_MNT_COUNT` 20) (super.c:3166-3167); mke2fs writes -1 so it
  stays. traced.
- esb offsets written by the driver (struct `ext4_super_block`, ext4.h:1369-1500, offsets derived): `s_free_blocks_count_lo` 0x0C, `s_free_inodes_count`
  0x10, `s_mtime` 0x2C, `s_wtime` 0x30, `s_mnt_count` 0x34, `s_state` 0x3A, `s_feature_incompat` 0x60 (needs_recovery bit 0x4),
  `s_feature_ro_compat` 0x64 (orphan_present 0x10000, ext4.h:2217), `s_last_orphan` 0xE8, `s_kbytes_written` 0x178, error block
  0x194..0x1FF (section 11), `s_wtime_hi`/`s_mtime_hi` 0x274/0x275, `s_checksum` 0x3FC.

### 1.1 Unmount (clean)

`ext4_put_super` (super.c:1290-1380): quota off, `ext4_release_orphan_info`, then `ext4_journal_destroy` (ext4_jbd2.h:432-455:
sets MF_JOURNAL_DESTROY, `ext4_force_commit`, flushes `s_sb_upd_work`, `jbd2_journal_destroy`), then, when not in an emergency state
and not read-only and the journal was not aborted: clear needs_recovery, clear orphan_present, `s_state = s_mount_state`, and
`ext4_commit_super` (super.c:1336-1343). `ext4_stop_mmpd` follows (super.c:1382). traced.

- `s_state` is restored to the value read at mount, not set to VALID: an `ERROR_FS` that was on at mount, or set by an error during
  the mount (`s_mount_state |= ERROR_FS`, super.c:703), stays on. traced.
- `aborted` (journal aborted, including `errors=remount-ro` after an error) skips the flag and state restore; the on-disk
  needs_recovery stays set. traced super.c:1322, 1337.
- `s_last_orphan` and orphan-file slots are **not** cleared at unmount; they are empty only because every inode left the list
  during the session (section 9). traced.

## 2. The journal superblock state machine (jbd2)

### 2.1 Load

`jbd2_journal_init_inode` (journal.c:1666) -> `journal_init_common` (1519: `j_flags = JBD2_ABORT`, `j_wbufsize = BS / 8`, 1577-1578)
-> `journal_load_superblock` (1457). Then `jbd2_journal_wipe` when needs_recovery is off (super.c:6198), `jbd2_journal_load`
(journal.c:2061) = `jbd2_journal_recover` + `journal_reset`.

| Item | Value | Mark |
|---|---|---|
| `journal_check_superblock` refusals | magic or `s_blocksize` mismatch; blocktype not 3/4; `s_maxlen > j_total_len` (journal file shorter than `s_maxlen`); `s_first` 0 or >= total; unknown feature bit (known incompat: REVOKE 1, 64BIT 2, ASYNC_COMMIT 4, CSUM_V2 8, CSUM_V3 0x10, FAST_COMMIT 0x20; known compat: CHECKSUM 1; ro_compat none); `s_maxlen < 1024` or `s_maxlen - 1024 < num_fc_blks` (FC on); V2 and V3 both set; V1 (compat checksum) with V2/V3; csum type != 4 (crc32c); jsb checksum mismatch when V2/V3 | traced journal.c:1308-1394; jbd2.h:276-295 |
| `j_tail_sequence` / `j_tail` / `j_first` / `j_last` | `s_sequence` / `s_start` / `s_first` / `s_maxlen` (minus `num_fc_blks` when FAST_COMMIT is on in the jsb, with `j_fc_first = j_last + 1`) | traced journal.c:1482-1503 |
| clean journal (`s_start == 0`): `j_transaction_sequence`, `j_head` | `s_sequence + 1`, `s_head` | traced recovery.c:296-303 |
| `journal_reset` | `j_first/j_last` from the jsb (`j_last = s_maxlen`); **`j_head = s_head` if non-zero and in `[s_first, s_maxlen)`, else `s_first`** (JBD2_CYCLE_RECORD is always set by ext4); `j_tail = j_head`; `j_free = j_last - j_first`; `j_tail_sequence = j_transaction_sequence`; `j_commit_sequence = j_transaction_sequence - 1` | traced journal.c:1705-1741; super.c:5923 |
| FAST_COMMIT bit | `jbd2_clear_feature_fast_commit` in memory at every load | traced journal.c:1748 |
| `s_start == 0` | `JBD2_FLUSHED` set, **no jsb write** | traced journal.c:1756-1761 |
| `s_start != 0` (after recovery) | jsb written now with `s_sequence = j_tail_sequence`, `s_start = j_tail` (= recovery head), REQ_FUA | traced journal.c:1763-1774 |
| recovery done | `j_transaction_sequence = last tid + 1`, `j_head = head of recovered log` | traced recovery.c:320-321 |

Consequences, all traced from the rows:

- **First tid on a mke2fs journal is 2.** mke2fs writes `s_sequence = 1`, `s_start = 0`, `s_first = 1`, `s_maxlen = journal + fc`,
  `s_num_fc_blks`, `s_nr_users 1`, the fs uuid in `s_uuid` and **no feature bits** (e2fsprogs `lib/ext2fs/mkjournal.c:46-84`). The
  driver loads `j_transaction_sequence = 1 + 1`. The first commit writes the jsb with `s_sequence = 2` and `s_start = s_first = 1`
  and the first descriptor block (h_sequence 2) at journal block 1.
- **The log head carries across mounts**: a clean unmount stores `s_head` (2.4); the next mount starts its first transaction at
  `s_head`, not at `s_first`, as long as `s_head` is in range. The first mount of a fresh journal has `s_head = 0`, so it starts at
  `s_first`. A mount of a volume whose jsb was never rewritten (nothing committed) also keeps `s_head = 0`.
- An unmount of a mount that committed nothing writes **nothing** to the jsb (`jbd2_mark_journal_empty` returns when `s_start == 0`,
  journal.c:1900-1903). The esb is still rewritten (1.1).
- Journal features set by the driver at mount (section 3) are **in memory only** until the jsb is next written: a commit while
  FLUSHED, a tail update, `mark_empty`, an abort. An idle mount followed by a clean unmount leaves the mke2fs jsb (no feature
  bits) unchanged. traced: `jbd2_journal_set_features` locks the buffer, edits and recomputes `s_checksum`, but never submits
  (journal.c:2326-2352).

### 2.2 When the jsb is written (all writes of `jbd2_write_superblock`, journal.c:1783-1837)

`jbd2_write_superblock` recomputes `s_checksum` (crc32c(~0, 1024-byte jsb with `s_checksum` 0), journal.c:117-128, 1820-1821) only when
CSUM_V2/V3 is on, writes the whole block synchronously (waits), flags per caller (REQ_FUA when `j_flags & JBD2_BARRIER`).

| Caller | Fields written | Flags | When | Mark |
|---|---|---|---|---|
| `jbd2_journal_update_sb_log_tail` | `s_sequence = tail tid`, `s_start = tail block`; clears FLUSHED | as passed | (a) commit start while FLUSHED, flags 0 (no FUA), commit.c:416-428; (b) commit end when `update_tail` (freed space >= `j_max_transaction_buffers`), via `jbd2_update_log_tail` with REQ_FUA, commit.c:779-791, 925-926; (c) `journal_reset` with `s_start != 0`, FUA; (d) checkpoint cleanup | traced |
| `jbd2_mark_journal_empty` | `s_sequence = j_tail_sequence`, `s_start = 0`, `s_head = j_head`; **FAST_COMMIT bit cleared in the written copy and set back in memory** | FUA (flush: REQ_FUA; destroy: PREFLUSH\|FUA) | `jbd2_journal_flush`, `jbd2_journal_destroy`, `jbd2_journal_wipe(write)`; returns without writing if `s_start` is already 0; sets FLUSHED | traced journal.c:1893-1929 |
| `jbd2_journal_update_sb_errno` | `s_errno = j_errno` (0 if `-ESHUTDOWN`) | FUA | `jbd2_journal_abort`; `ext4_clear_journal_err` after moving the error to the esb | traced journal.c:2037-2050, 2603; super.c:6459-6460 |

Rules read from the table:

- **The (a) write uses no FUA and is not followed by a flush**: it can sit in the device cache while the log blocks of the same
  commit are written. A crash after it can leave `s_start` naming a block that never reached disk (EXT4-VAL-JOURNAL-034). traced
  commit.c:416-428 (`jbd2_journal_update_sb_log_tail(..., 0)`), unobserved for what the device did.
- (a) only runs when FLUSHED is set (clean load, or after `mark_empty`). When the journal was dirty at load, the tail is rewritten
  only by (b) or (c).
- A clean-journal jsb on disk **never carries FAST_COMMIT** even on a volume with `fast_commit` and 20 fast commits behind it:
  `mark_empty` clears the bit in the copy it writes (journal.c:1911-1923). The dirty journal does carry it (the first (a) write
  after a mount that set the feature, or any later write).

### 2.3 Sequence numbers

- Commit tid: `j_transaction_sequence++` per new transaction (first tid = `s_sequence + 1` of the clean jsb at load). traced
  recovery.c:301 plus the use in jbd2 transaction creation (transaction.c not read: unobserved for the increment site).
- `jbd2_journal_flush` (the `EXT4_IOC_CHECKPOINT` and freeze path) writes `s_sequence = j_transaction_sequence` (asserted equal to
  `j_tail_sequence`, journal.c:2473-2474). `jbd2_journal_destroy` first does `j_tail_sequence = ++j_transaction_sequence` and so writes
  `s_sequence = next tid + 1` (journal.c:2160-2164): a clean unmount skips one number that a flush does not. traced.
- A tid is consumed by every transaction the driver opens that reaches commit, including ones with no buffers (an empty
  transaction still commits, section 4.1). How many transactions a given workload opens is unobserved (ext4 handles start in
  many paths, not enumerated here).

### 2.4 Clean and dirty, in the fields

| State | jsb `s_start` | jsb `s_sequence` | jsb `s_head` | jsb features | esb |
|---|---|---|---|---|---|
| fresh from mke2fs | 0 | 1 | 0 | none | needs_recovery off |
| after the first commit of a mount (FLUSHED path) | `j_tail` (= `s_head` or `s_first`) | tid of the oldest live transaction | unchanged (stale) | everything set in memory so far (REVOKE only after a revoke, section 5) | needs_recovery on since mount |
| after clean unmount with commits | 0 | next tid + 1 | `j_head` | the set from memory, minus FAST_COMMIT | needs_recovery off |
| after unmount with no commits | unchanged | unchanged | unchanged | unchanged | needs_recovery off |
| after `jbd2_journal_flush` (checkpoint ioctl, freeze, remount-ro) | 0 | next tid | `j_head` | as above | freeze: needs_recovery cleared (and orphan_present only if the orphan file is empty); ioctl: unchanged |
| aborted journal | unchanged unless a tail update ran; `s_errno` = -errno (0 for ESHUTDOWN) | | | | unmount skips flag/state restore |

All traced from 2.1 and 2.2. Rows with "set from memory" depend on `s_start != 0` at the time of the writing call for the
non-FLUSHED path (unobserved per workload).

## 3. Journal feature bits set by mount (`ext4_load_and_init_journal`, super.c:4981-5063)

| Condition | jbd2 call | Resulting jsb bits (in memory; on disk per 2.1/2.2) | Mark |
|---|---|---|---|
| esb `64bit` | `jbd2_journal_set_features(INCOMPAT_64BIT)` | `s_feature_incompat |= 0x2`; the driver **never clears** it, so a 64bit journal of a volume that later lost 64bit stays 64bit | traced super.c:4992-4997 |
| esb `metadata_csum` (default `journal_checksum` on, super.c:4433-4435) | `set_journal_csum_feature_set`: clear COMPAT_CHECKSUM and CSUM_V3/V2; then, **if `journal_checksum` or `journal_async_commit`**, set CSUM_V3 (clears COMPAT_CHECKSUM, `s_checksum_type = 4`, `j_csum_seed = crc32c(~0, jsb.s_uuid)`) | `s_feature_incompat |= 0x10`, `s_feature_compat &= ~1`; CSUM_V2 is never asked: a request for V2 becomes V3 (journal.c:2304-2307) | traced super.c:4140-4177; journal.c:2288-2358 |
| `metadata_csum` and `nojournal_checksum` | the clear calls run, nothing is set | bits 0x10 and 0x8 and compat 1 cleared; `s_checksum_type` and `s_checksum` field are left as they were | traced super.c:1927-1928, 4156-4174 |
| no `metadata_csum`, `-o journal_checksum` | compat CHECKSUM set (v1), incompat none; ASYNC_COMMIT cleared | `s_feature_compat \|= 1` | traced super.c:4150-4170 |
| no `metadata_csum`, `-o journal_async_commit` | `journal_async_commit` also sets `JOURNAL_CHECKSUM` (option table), so compat CHECKSUM and incompat ASYNC_COMMIT | `compat 1`, `incompat 0x4` (with metadata_csum: `0x4 \| 0x10`) | traced super.c:1931-1933, 4160-4164 |
| neither option and no metadata_csum | ASYNC_COMMIT cleared, nothing set | no checksum bits | traced super.c:4171-4173 |
| `fast_commit` in esb (or `fc_debug_force`) and not `data=journal` | `jbd2_journal_set_features(FAST_COMMIT)` -> `jbd2_journal_initialize_fast_commit` | `s_feature_incompat \|= 0x20`; `j_last = s_maxlen - num_fc_blks`, `j_fc_first = j_last + 1`, `j_fc_last = s_maxlen`, `j_free = j_last - j_first`; **fails** (mount refused) with `-EFSCORRUPTED` if `num_fc_blks > j_last` and `-ENOSPC` if `j_last - num_fc_blks < 1024` | traced super.c:5005-5011; journal.c:2248-2274, 2319-2324 |
| `num_fc_blks == 0` in the jsb | `jbd2_journal_get_num_fc_blks` returns 256 (`JBD2_DEFAULT_FAST_COMMIT_BLOCKS`) | the FC area is the last 256 blocks | traced jbd2.h:1763-1767 |
| first revoke of the mount | `jbd2_journal_revoke` calls `jbd2_journal_set_features(INCOMPAT_REVOKE)` | `incompat \|= 0x1` | traced revoke.c:339 |

Data mode check (super.c:5015-5049): with no `data=` and no JMODE in `s_default_mount_opts` (mke2fs sets only acl, user_xattr) the mode
becomes ordered (needs the REVOKE feature to be *available*, which it always is). **`journal_async_commit` with ordered data is
refused** (`can't mount with journal_async_commit in data=ordered mode`): a mount with `-o journal_async_commit` and no
`data=writeback` or `data=journal` fails. traced super.c:5044-5049, 4437-4442.

### 3.1 Block tag forms the driver can write

`journal_tag_bytes` (journal.c:2675-2691), `jbd2_journal_get_descriptor_buffer` and the tag writer (commit.c:340-369, 696-709):

| Journal features | Tag bytes | Layout | Mark |
|---|---|---|---|
| none or COMPAT_CHECKSUM, no 64BIT | 8 | `t_blocknr` 4, `t_checksum` 2 (**always 0**), `t_flags` 2 | traced |
| none or COMPAT_CHECKSUM, 64BIT | 12 | + `t_blocknr_high` 4 | traced |
| CSUM_V3 (with or without 64BIT) | 16 | `journal_block_tag3`: `t_blocknr` 4, `t_flags` 4 (be32; the driver stores a be16 value at offset 6, so bits 0..15), `t_blocknr_high` 4 (**zero when no 64BIT**), `t_checksum` 4 | traced commit.c:343-346, 704, 365-367 |
| CSUM_V2 (10 or 14 bytes) | the v7.3 driver cannot set V2 | `journal_tag_bytes` still reads it | traced journal.c:2304-2307; **@v3.16 `fs/ext4/super.c:3190` sets `JBD2_FEATURE_INCOMPAT_CSUM_V2`** for metadata_csum |

Tag flags written: ESCAPE 1 (block starts with 0xC03B3998), SAME_UUID 2 (every tag but the first of a descriptor), LAST_TAG 8 (last
tag of a descriptor). `JBD2_FLAG_DELETED` (4) is never written by the commit path. traced commit.c:696-700, 731.

### 3.2 Defaults the path takes from elsewhere

| Value | Source | Mark |
|---|---|---|
| `errors=` behaviour | `s_errors` of the esb (mke2fs: 1 continue) | traced super.c:4444-4449 |
| default mount options | `s_default_mount_opts` of the esb; mke2fs profile `default_mntopts = acl,user_xattr` (mke2fs trace section 1) | documented |
| journal size, FC size | mke2fs (mke2fs trace section 5); `s_maxlen = journal + journal/64` with `fast_commit` (mkjournal.c:411-413, 67) | traced |
| commit interval | `JBD2_DEFAULT_MAX_COMMIT_AGE` 5 s (`j_commit_interval`), `commit=` overrides | traced journal.c:1557, super.c:5909 |
| fast commit on | esb `fast_commit` feature -> `JOURNAL_FAST_COMMIT` opt2 (super.c:4431-4432) | traced |
| barrier | on unless `nobarrier` / s_default_mount_opts NOBARRIER (super.c:4455-4456) | traced |

### 3.3 Mount-option combinations (refused, overridden)

| Combination | Result | Mark |
|---|---|---|
| `journal_async_commit` + ordered data (the default) | mount fails (3) | traced |
| `journal_async_commit` + `data=writeback` or `data=journal` | accepted; ASYNC_COMMIT + checksum bits | traced |
| `data=journal` | warns; clears FC option, DIOREAD_NOLOCK, DELALLOC; refuses explicit delalloc and dax | traced super.c:5065-5097 |
| any journal option on a volume without `has_journal` (async commit, checksum, commit=, data=, data_err=abort) | mount fails (`can't mount with %s, fs mounted w/o journal`); `JOURNAL_CHECKSUM`, `DATA_FLAGS`, FC option cleared | traced super.c:5099-5115, 5552-5570 |
| `journal=<n>` | `fsparam_u32` marked `Opt_removed` (accepted and ignored); **`journal=update` is not a u32: parse failure** | traced super.c:1881; the parse failure itself unobserved (fs_parse not read) |
| `noload` + needs_recovery + rw | mount fails | traced super.c:5547-5551 |

### 3.4 `fc_debug_force` and `data=journal` with `fast_commit`

- `fc_debug_force` exists only `#ifdef CONFIG_EXT4_DEBUG` (super.c:1970-1973); on such a kernel it sets opt2 JOURNAL_FAST_COMMIT without
  the esb feature. Then the journal gets FAST_COMMIT (steps above) and the FC area is the last `s_num_fc_blks` blocks, **or 256 when the
  jsb holds 0**. A mke2fs default journal of 1024 blocks (G2) has `1024 - 256 < 1024`: `jbd2_journal_set_features` returns 0 and the
  mount fails (`Failed to set fast commit journal feature`). traced journal.c:2257-2258, super.c:5005-5011. A journal of 1280 blocks
  or more mounts. A journal made with `fast_commit` has `s_num_fc_blks` non-zero and is unaffected.
- `data=journal` on a `fast_commit` volume: the option is cleared before the journal load (step 2 of section 1), so the FAST_COMMIT
  incompat bit is not asked for; `journal_reset` has already cleared it in memory (journal.c:1748), so the next jsb write has it off,
  while the esb keeps `fast_commit`. When the journal needed recovery, the cleared bit is written by the `journal_reset` write
  (journal.c:1771). traced.

## 4. What a full commit writes

Entry `jbd2_journal_commit_transaction` (commit.c:376-1186). Log blocks come from `jbd2_journal_next_log_block` (journal.c:814-828):
`j_head++`, wraps `j_last -> j_first`, then `jbd2_journal_bmap` (journal inode extent map).

### 4.1 Order of the writes of one transaction (traced)

| Order | Writer | Blocks | Pointer |
|---|---|---|---|
| 0 | jsb (FLUSHED path only, section 2.2 (a)) | jsb at journal block 0 | commit.c:416-428 |
| 1 | data of data=ordered inodes (to the filesystem, not the log) | n/a | commit.c:572 `journal_submit_data_buffers` |
| 2 | **revoke blocks first**: `jbd2_journal_write_revoke_records` | one or more blocks type 5 at the first free log blocks | commit.c:577; revoke.c:532-566 |
| 3 | per metadata buffer: a descriptor block (type 1) then the buffers it names | descriptor, then up to its tag count of data blocks, repeat | commit.c:602-762 |
| 4 | `journal_finish_inode_data_buffers`, tail computation, device flush when the journal is external | | commit.c:764-804 |
| 5 | commit block (type 2) | one block | commit.c:900-905 (sync) or 807-812 (async) |

A transaction with no buffers and no revokes writes only the commit block: the descriptor loop runs while `t_buffers` is non-empty
(commit.c:602) and the commit record is submitted whatever the transaction holds (commit.c:114-158; `if (is_journal_aborted)
return 0`, 126-127, is the only skip). traced. Which ext4 operation yields such a transaction is unobserved.

### 4.2 Descriptor block (type 1)

| Offset | Field | Value | Mark |
|---|---|---|---|
| 0 | `h_magic` | 0xC03B3998 | traced journal.c:982 |
| 4 | `h_blocktype` | 1 | traced journal.c:983 |
| 8 | `h_sequence` | the transaction tid | traced journal.c:984 |
| 12 | tag 0 | tag form per 3.1; `t_blocknr` = **low 32 bits** of the filesystem block, `t_blocknr_high` = bits 32.. only with 64BIT; flags: ESCAPE if escaped, no SAME_UUID on the first tag | traced commit.c:343-346, 696-704 |
| 12 + tag bytes | 16 bytes | `journal->j_uuid`, copied after the first tag only. **`j_uuid` is never assigned anywhere in `fs/jbd2` or `fs/ext4` (grep), so the 16 bytes are zero** | traced commit.c:711-716; grep j_uuid: only the field and this memcpy |
| next tags | tags 1..n | flags SAME_UUID (+ESCAPE), no uuid | traced |
| last tag | | flags `\|= LAST_TAG (8)` | traced commit.c:731 |
| BS - 4 | `t_checksum` (tail) | with CSUM_V2/V3: crc32c(j_csum_seed, whole descriptor block with this field 0) | traced journal.c:991-1004 |
| rest | zero | the block is memset to 0 at allocation | traced journal.c:980 |

`j_csum_seed` = crc32c(~0, jsb `s_uuid`) (journal.c:1491-1493, 2333-2334).

Tags per descriptor (traced from commit.c:647-649, 721-723; `csum_size` = 4 with V2/V3 else 0): the descriptor is submitted after the
tag number `n` that first satisfies `space_left < tag_bytes + 16 + csum_size` where `space_left = BS - 12 - 16 - n * tag_bytes`, or when
`1 + n == j_wbufsize` (`BS/8`). Closed form `n = floor((BS - 44 - tb - cs) / tb) + 1`, capped at `BS/8 - 1`:

| BS | tag bytes | n (tags per descriptor) | cap BS/8-1 |
|---|---|---|---|
| 4096 | 8 | 506 | 511 |
| 4096 | 12 | 337 | |
| 4096 | 16 (V3) | 253 | |
| 1024 | 8 | 122 | 127 |
| 1024 | 12 | 81 | |
| 1024 | 16 (V3) | 61 | |

(`jbd2_descriptor_blocks_per_trans` uses a different formula, `(tag_space - 16) / tag_bytes` with the uuid and tail subtracted, journal.c:1419-1436:
506 / 253 for BS 4096; it is a reservation, not what is written.) derived from traced code.

### 4.3 Data blocks in the log and the data-block tag checksum

- A journaled buffer is written verbatim to the next log block. If its first four bytes are 0xC03B3998 the written copy has them
  zeroed and the tag gets ESCAPE. traced journal.c:283-291, 324-433 (`jbd2_data_needs_escaping`).
- With V2/V3 the tag checksum is crc32c(crc32c(`j_csum_seed`, be32(tid)), the block **as written** (after escaping)); V3 stores 32
  bits, V2 stores the low 16. traced commit.c:348-369.
- With compat CHECKSUM (v1) the tag checksum field stays 0; a running crc32_be (initial ~0, **not reset between descriptors**) over every
  descriptor block and every data block as written, in submission order, goes in the commit block. Revoke blocks are **not** part of it.
  traced commit.c:743-746, 328-338.

### 4.4 Commit block (type 2)

`struct commit_header` (jbd2.h:164-174): `h_magic` 0, `h_blocktype` 4, `h_sequence` 8, `h_chksum_type` 12 (1 byte), `h_chksum_size` 13, `h_padding` 14,
`h_chksum[8]` 16..47, `h_commit_sec` 48 (be64), `h_commit_nsec` 56 (be32). traced.

| Journal features | Fields | Mark |
|---|---|---|
| none | type/size 0, `h_chksum[0]` 0; time fields set | traced commit.c:134-137 |
| compat CHECKSUM (v1) | `h_chksum_type = 1` (CRC32), `h_chksum_size = 4`, `h_chksum[0] = ` the running crc32_be | traced commit.c:139-143 |
| V2 or V3 | `h_chksum_type = 0`, `h_chksum_size = 0`, `h_chksum[0] = crc32c(j_csum_seed, the whole block with these three fields 0)`; the other `h_chksum[1..7]` zero | traced commit.c:90-104 |

`h_commit_sec/nsec` = `ktime_get_coarse_real_ts64` at submission. Write flags: PREFLUSH|FUA when the journal has `JBD2_BARRIER` (i.e. the
mount has barrier on) and **no** ASYNC_COMMIT; with ASYNC_COMMIT the commit block is submitted *before* the descriptor and data
writes are waited for and a `blkdev_issue_flush` follows (commit.c:151-153, 807-812, 909-912). traced.

### 4.5 Order inside the log and what a torn commit looks like

- Sync commit: descriptors and data are written and waited for (commit.c:827-891), **then** the commit block is submitted and
  waited for (900-907). A cut before the commit block leaves descriptor and data blocks with no commit block for the tid: the log tail
  is these blocks (unobserved for what a particular cut leaves; the writes go through a plug and may reach the disk in any order).
- Async commit: the commit block is submitted before the wait on data; a commit block can reach the disk before the data it
  covers. With v1 or V2/V3 checksums the commit block carries the proof (4.3, 4.4); without them async_commit is not possible
  (the option implies the checksum features, section 3). traced.
- On abort (`is_journal_aborted`) the buffers are un-journaled, no commit block is written, and descriptor blocks already allocated
  are still submitted (`goto start_journal_io`, commit.c:611-625). traced.

## 5. Revoke records

Driver side: `__ext4_forget` (ext4_jbd2.c:275-334) calls `jbd2_journal_revoke` when the mount is not `data=journal` and the block is
metadata (`is_metadata`) or the inode journals data; otherwise `jbd2_journal_forget` (no record). With no journal handle it only forgets. traced.
`jbd2_journal_revoke` first sets INCOMPAT_REVOKE (revoke.c:339) and inserts a hash record keyed by block number (revoke.c:404).

Write side `write_one_revoke_record` (revoke.c:573-634) at transaction commit (4.1 step 2):

| Item | Value | Mark |
|---|---|---|
| block header | magic, blocktype **5**, `h_sequence` = tid | traced journal.c:982-984 |
| `r_count` (offset 12, be32) | **bytes used including the 16-byte header**: `offset` after the last record; written by `flush_descriptor` | traced revoke.c:621, 652-653 |
| records | from offset **16**; be32 each, or be64 each with 64BIT (`sz = 8`); in hash-table order (the table bucket order, then insertion order inside a bucket), not sorted | traced revoke.c:598-631 |
| new block when | `offset + sz > BS - csum_size` | traced revoke.c:605 |
| per block | BS 4096: 1020 records (4-byte, no csum), 1019 with V2/V3 (tail 4 bytes), 510 / 509 for 8-byte; BS 1024: 252 / 251 | derived from `journal_revoke_records_per_block` journal.c:1396-1409 |
| tail | with V2/V3 crc32c(`j_csum_seed`, block with tail 0) at BS - 4 via `jbd2_descriptor_block_csum_set` | traced revoke.c:654 |

The tid in the header is the committing transaction's tid; the revoke covers transactions with tid **<=** that value
(`jbd2_journal_test_revoke`, revoke.c:709-721). Revoke blocks are the first blocks of the transaction's log extent (written before descriptors). traced.
A block revoked and journaled again in the **same** transaction has its revoke cancelled (`jbd2_journal_cancel_revoke`, revoke.c:425-479): no record
for it. traced.

## 6. Log space, wrap, tail

- Regular log blocks are `s_first .. j_last - 1`; `j_last` = `s_maxlen` (no FC) or `s_maxlen - num_fc_blks` (FC). `next_log_block` wraps `j_head`
  from `j_last` to `j_first`. With 1024 blocks and no FC the head runs 1..1023 and wraps to 1; block `j_last` itself is never logged. traced journal.c:814-828.
- With FC: `j_fc_first = j_last + 1`, so **block `j_last` belongs to neither area**; the FC area is `j_last + 1 .. s_maxlen - 1`, i.e.
  `num_fc_blks - 1` usable blocks (`jbd2_fc_get_buf` refuses when `j_fc_off + j_fc_first >= j_fc_last`, journal.c:841-842). traced.
- The tail moves forward (jsb `s_start`/`s_sequence`) in `jbd2_cleanup_journal_tail` after checkpointing (checkpoint.c:326-353) and at commit end when at least
  `j_max_transaction_buffers` blocks were freed (commit.c:779-791). `j_max_transaction_buffers = (j_total_len - fc_wbufsize) / 3`
  (journal.c:1411-1414). G2 no FC: 341; G2 FC (1040 total, 16 fc): 341. traced / derived.
- A checkpointed log is **not erased**: old descriptor, data and commit blocks stay in place after the tail passes them, until overwritten or
  until `EXT4_IOC_CHECKPOINT` with ZEROOUT or DISCARD (6.1). A log that wrapped has blocks of an earlier pass behind the head with older
  tids; recovery stops at the tid mismatch (jbd2 recovery, not read here). traced for no erase (no write path in the commit / checkpoint code
  zeroes the log).
- `s_head` is written only by `mark_empty` (journal.c:1910): while the journal is dirty it is stale. traced.

### 6.1 `EXT4_IOC_CHECKPOINT` (ioctl.c:1075-1115) and `jbd2_journal_flush` (journal.c:2410-2478)

| Item | Rule | Mark |
|---|---|---|
| permission | `CAP_SYS_ADMIN`; flags `DISCARD 1`, `ZEROOUT 2`, `DRY_RUN 4` (uapi `linux/ext4.h:67-72`); DISCARD+ZEROOUT together or unknown bits -> `-EINVAL`; no journal -> `-ENODEV`; DISCARD needs `bdev_max_discard_sectors` else `-EOPNOTSUPP`; DRY_RUN returns before doing anything | traced |
| body | `jbd2_journal_lock_updates`, `jbd2_journal_flush(flags)`, unlock | traced ioctl.c:1110-1112 |
| flush | commit running transaction, checkpoint everything, `jbd2_cleanup_journal_tail`, `jbd2_mark_journal_empty(REQ_FUA)` (**no write if `s_start` is already 0**), then `__jbd2_journal_erase` if flags | traced journal.c:2415-2466 |
| erase | for blocks `s_first .. j_total_len - 1` (the jsb at 0 is kept; the FC area **is** wiped), `blkdev_issue_zeroout` (ZEROOUT: real zero writes when no hardware offload) or discard, per contiguous physical run, then `blkdev_issue_flush` | traced journal.c:1943-2028 |
| result after ZEROOUT | jsb alone non-zero (blocktype 4, `s_start 0`, `s_sequence = next tid`, `s_head = j_head`); every other journal block zero | traced; zeroing of discard-capable devices unobserved |

## 7. How to leave a crash state (what is on disk at a given instant)

Everything here is traced from the code above; **what a real cut leaves is unobserved** (write order inside a plug, device cache, flush behaviour).

| Wanted state | How | Disk | Mark |
|---|---|---|---|
| esb needs_recovery, empty journal | mount rw, no activity, cut | esb: needs_recovery (and orphan_present with orphan_file); jsb as before (s_start 0) | traced (1) |
| esb needs_recovery + committed transactions in the journal | mount rw, do work, wait for a commit (5 s timer, `sync`, `fsync` of a directory), cut before unmount | jsb `s_start != 0`; log blocks from `s_start`; fs blocks possibly not yet written (checkpoint pending) | traced |
| transaction committed, metadata not yet in place | cut after the commit block write and before the checkpoint | recovery would replay it; the filesystem metadata is old | traced; timing unobserved |
| `s_start` set, log blocks missing | cut right after the first commit after a flush | EXT4-VAL-JOURNAL-034 | traced (2.2) |
| fast-commit blocks after the last full commit | fsync twice (the first is a full commit) and cut | section 8 | traced |
| a full device snapshot of a live fs | `fsfreeze -f` | **not a crash state**: `ext4_freeze` flushes the journal (jsb s_start 0), clears needs_recovery, clears orphan_present only if the orphan file is empty, rewrites the esb (super.c:6529-6558); `s_last_orphan` chain stays | traced |
| `EXT4_IOC_SHUTDOWN` flag 0 | `bdev_freeze` (same as freeze) then `EXT4_FLAGS_SHUTDOWN`, `bdev_thaw` -> `ext4_unfreeze` returns **without** setting needs_recovery again (emergency state) (ioctl.c:824-831; super.c:6566-6567) | needs_recovery clear, orphan list chain kept; unmount then skips the esb rewrite (put_super tests `!ext4_emergency_state`) | traced |
| `EXT4_IOC_SHUTDOWN` flag 1 (LOGFLUSH) | `ext4_force_commit`, set SHUTDOWN, `jbd2_journal_abort(-ESHUTDOWN)` (writes `s_errno` 0: ESHUTDOWN is stored as 0) | jsb dirty, needs_recovery still set (the mount-time write) | traced ioctl.c:832-844; journal.c:2044-2045 |
| `EXT4_IOC_SHUTDOWN` flag 2 (NOLOGFLUSH) | set SHUTDOWN, abort(-ESHUTDOWN), **no commit** | journal and fs as of the last commit | traced ioctl.c:845-849 |

Trap-level facts:

- The kernel replays and cleans orphans at the **next mount**, including a read-only mount that needs recovery of the journal
  (`ext4_orphan_cleanup` clears `SB_RDONLY` for its duration, orphan.c:421-424; `ext4_mark_recovery_complete`). The image to keep is the
  one copied **before** any mount; mounting it with the Linux driver changes it. traced.
- Orphan cleanup is skipped when the esb has ERROR_FS (orphan.c:410-419: with a read-write mount it zeroes `s_last_orphan` in memory)
  or when `s_flags` has unknown ro_compat features. traced.

## 8. Fast commits

### 8.1 Geometry and enabling

- Feature chain: esb `fast_commit` (set by mke2fs/tune2fs, never by the driver) -> opt2 JOURNAL_FAST_COMMIT (super.c:4431-4432) -> jsb incompat 0x20 set in
  memory at mount (3). `ext4_fc_init` installs `j_fc_cleanup_callback` only when the option is on, `j_fc_replay_callback` always (fast_commit.c:2662-2673). traced.
- FC area = journal blocks `j_last + 1 .. s_maxlen - 1`. G2 with `fast_commit` (mke2fs `journal/64`): `s_maxlen` 1040, `s_num_fc_blks` 16, log
  blocks 1..1023, block 1024 unused, FC blocks 1025..1039 (15 usable). Journal `-J size=4,fast_commit_size=64` (BS 4096): 1024 + 16 as above; the `size=`
  and `fast_commit_size=` handling is mke2fs (other trace). traced for the driver side, derived for numbers.
- `ext4_fc_disabled` = option off or `s_mount_state & EXT4_FC_REPLAY`; `ext4_fc_eligible` additionally needs `EXT4_MF_FC_INELIGIBLE` clear (fast_commit.c:225-235). traced.

### 8.2 When an fsync produces a fast commit (and when it does not)

Path: `ext4_sync_file` -> `ext4_fsync_journal` (fsync.c:96-115): **non-regular files force a full commit** (`ext4_force_commit`, so an fsync of a
directory never writes FC blocks); regular files -> `ext4_fc_commit(journal, tid)` (fast_commit.c:1567-1654).

| Check | Outcome | Mark |
|---|---|---|
| option off | `jbd2_complete_transaction` (full) | traced 1577-1578 |
| `jbd2_fc_begin_commit`: `j_stats.ts_tid == 0` (**no full commit yet in this mount**) -> `-EINVAL` | stats FAILED, full commit. **The first fsync after a mount is always a full commit**; the first FC blocks come from a later fsync | traced journal.c:700-709; commit.c:1174 (`ts_tid++` only in a full commit); fast_commit.c:1595-1603 |
| `tid_geq(j_commit_sequence, tid)` (the inode's tid is already committed) | `-EALREADY` -> **skipped, returns 0, nothing written** | traced journal.c:712-715; fast_commit.c:1587-1594 |
| a full or fast commit running | waits, `-EALREADY`; restarts if the sub-tid did not advance and tid not yet committed | traced |
| `EXT4_MF_FC_INELIGIBLE` set (a prior ineligible operation in a transaction not yet committed) | fallback: `jbd2_fc_end_commit_fallback` = full commit of the running transaction | traced fast_commit.c:1609-1612, 1649-1653 |
| `ext4_fc_perform_commit` fails: `-EAGAIN`/`-E2BIG`/`-ECANCELED` -> status INELIGIBLE, anything else (e.g. `-ENOSPC` FC area full) -> FAILED; both fall back to a **full commit** | blocks written so far stay on disk without a TAIL | traced 1624-1631, 1649-1653 |
| after a successful fast commit | `s_fc_subtid++`, `jbd2_fc_end_commit` | traced 1638-1639 |

Operations that mark the fs ineligible until the current transaction commits (`ext4_fc_mark_ineligible`, fast_commit.c:349-378; reasons in `fast_commit.h:89-104`): xattr
change (xattr.c:2494, 2565, 2968), inline-data range tracking (fast_commit.c:650-654), cross rename (namei.c:4003, 4168), directory rename (`RENAME_DIR`), fallocate
ranges (extents.c:5687, 5783), journal flag change (inode.c:6819), data-journalled inode (fast_commit.c:581-585), encrypted names (451), ENOMEM (459, inode.c:332),
resize (ioctl.c:977, 1623, 1755), boot-loader swap (ioctl.c:433), migrate, verity, move_extent. The fallback commits a full transaction, so these produce no FC blocks. traced.
Whether a plain write to an inline-data file marks the fs ineligible is unobserved (the write path to `ext4_fc_track_range` for inline files is inode.c:859, in `ext4_map_blocks`, which an inline write may not reach).

### 8.3 What a fast commit writes (`ext4_fc_perform_commit`, fast_commit.c:1320-1474)

Order (traced 1431-1468): flush data of queued inodes (1-3); `jbd2_journal_lock_updates`; snapshot inodes and their ranges (1392-1422; fails with `-E2BIG` over **1024
inodes** or **2048 ranges** (194-195, 1036-1041), `-EAGAIN` when the extent status tree misses or holds a delayed extent (1015-1026)); then in the locked-out log write:

| Step | Tag | Written | Mark |
|---|---|---|---|
| 6.1 | **HEAD (0x0009)** `fc_len 8`: `fc_features` 0 (`EXT4_FC_SUPPORTED_FEATURES`), `fc_tid` = `j_running_transaction->t_tid` | **only when `s_fc_bytes == 0`**, i.e. the first fast commit since the last full commit; later commits of the same epoch have **no HEAD** and start in a fresh block | traced 1434-1447 |
| 6.2 | dentry updates in queue order. For each CREAT: **INODE tag, then that inode's range tags, then the CREAT tag**; LINK and UNLINK: only the dentry tag. A CREAT whose inode is gone is skipped | | traced 1177-1229 |
| 6.3 | each inode on the fc queue still `FC_COMMITTING`: **range tags first, then the INODE tag** | a create-then-modify inode on both lists is written in 6.2 and again in 6.3 (its snapshot is not cleared between): two INODE tags and repeated range tags for the same inode in one commit | traced 1455-1466, 1219-1226; whether both lists hold the same inode in practice: unobserved |
| 6.4 | **TAIL (0x0008)** | see below | traced 756-793, 1468 |

Tag formats (little endian; `struct ext4_fc_tl { le16 tag; le16 len }` = 4 bytes then `len` bytes; `fast_commit.h:11-71`):

| Tag | Value | `len` | Mark |
|---|---|---|---|
| ADD_RANGE 1 | `fc_ino` 4, `fc_ex[12]` = an `ext4_extent`: `ee_block` = lblk, `ee_len` = length (+32768 if unwritten; **initialized max 32768, unwritten max 32767**, longer runs are split), `ee_start_hi/lo` = pblk bits 47..0 | 16 | traced 939-950, 1067-1069, 1084 |
| DEL_RANGE 2 | `fc_ino` 4, `fc_lblk` 4, `fc_len` 4 (a hole run in the extent status tree) | 12 | traced 929-936, 1056-1057 |
| CREAT 3 / LINK 4 / UNLINK 5 | `fc_parent_ino` 4, `fc_ino` 4, name bytes (the dentry name snapshot: the spelling the **lookup** used, no NUL; for CASEFOLD directories not the on-disk spelling; not interpreted, any bytes) | 8 + name length (max name 255 -> 263) | traced 819-842 |
| INODE 6 | `fc_ino` 4, raw on-disk inode copy of `128 + i_extra_isize` bytes (160 for the usual 256-byte inode, **128 for 128-byte inodes**, **the whole inode size** (256) when `EXT4_INODE_INLINE_DATA` flag is set) | 4 + that (132 / 164 / 260) | traced 1100-1117, 888-890 |
| PAD 7 | `len` = rest of block after the tl; body zero | | traced 732-738 |
| TAIL 8 | `fc_tid` 4, `fc_crc` 4; `len` = **bytes from after the tl to the end of the block** (= `BS - off_of_tl - 4`), so the commit ends exactly at a block boundary; the bytes after `fc_crc` are zero | | traced 756-793 |
| HEAD 9 | `fc_features` 4, `fc_tid` 4 | 8 | traced |

Block packing (`ext4_fc_reserve_space`, 692-746): a tlv never straddles blocks; `len > BS - 4` is refused (`-ECANCELED` for INODE, `-ENOSPC` for tlv). A tlv fits in the current
block only if `len <= BS - 4 - off` (so there is always room for a 4-byte PAD tl). Otherwise the block is closed with PAD (`fc_len = BS - 4 - off`, body zero), its
crc is folded in (`crc = crc32c(crc, whole block)`), the block is submitted without FUA, and the tlv starts at offset 0 of the next block. TAIL is reserved as a 12-byte tlv
(`4 + 8`): when fewer than 16 bytes remain a PAD precedes it. A tlv whose end reaches exactly `BS - 4` is allowed (EXT4-VAL-FASTCOMMIT-006: "preceding TLVs end at BS - 4"
is a valid packing; then the TAIL needs a new block).

CRC (traced 783-786, 736, `crc = 0` start at 1335): `crc32c` (raw `ext4_chksum`, seed 0, no inversion) over every byte of the commit from its first block to
`TAIL.fc_tid` inclusive, padded blocks counted whole; `fc_crc` is the value stored. A later fast commit of the same epoch starts at crc 0 in a new block (`s_fc_bytes` rounded up to `BS`).
The TAIL block is written with PREFLUSH|FUA when barrier is on, the rest with no FUA (664-677).

Counters: `s_fc_bytes` counts bytes written in this epoch; the next fast commit begins at `block index = s_fc_bytes / BS`. A full commit sets `j_fc_off = 0` (commit.c:466)
and `ext4_fc_cleanup(full=1)` sets `s_fc_bytes = 0` (fast_commit.c:1752-1753). **A full commit does not erase the FC blocks**: old fast-commit blocks stay in the area until overwritten.
traced; whether recovery ignores them (it compares tid) is not part of this writer.

### 8.4 Numbers the fast-commit records need (BS 4096, 256-byte inodes, extra_isize 32)

| Quantity | Value | Mark |
|---|---|---|
| first FC block of a commit | `j_fc_first + (s_fc_bytes / BS)` | traced |
| smallest commit | HEAD(12) + INODE(4+4+160=168) [+ ranges] + TAIL(12) in one block | derived |
| ADD_RANGE tlv | 4 + 16 = 20 bytes | derived |
| CREAT tlv for a 1-byte name | 4 + 8 + 1 = 13 bytes | derived |
| creating N files with fsync of one: queue holds N CREAT + N INODE (+ ranges) | all N CREATs of the dentry queue are written by the one commit, not only the fsynced file's | traced 1186-1227 (the whole `s_fc_dentry_q[MAIN]` is walked) |

### 8.5 Fast-commit area full (EXT4-VAL-FASTCOMMIT-002) and regular-log wrap (EXT4-VAL-FASTCOMMIT-020)

- FC area full: `jbd2_fc_get_buf` returns `-EINVAL` at `j_fc_off + j_fc_first >= j_fc_last` (journal.c:841), `ext4_fc_reserve_space` returns NULL, the commit returns
  `-ENOSPC` -> FAILED -> full commit. G2 with 16 FC blocks: 15 usable. The blocks written before the failure remain. traced.
- The fast-commit and the regular log do not share blocks; the regular log wraps `j_last -> j_first` (section 6) independent of FC activity. FC-113's "head crosses the end of the regular
  area" is the regular wrap at block 1024 of the FC variant. traced.

## 9. Orphans

### 9.1 Orphan list in the superblock (`ext4_orphan_add`, orphan.c:102-189)

- Not run when there is no journal (`!sbi->s_journal` -> return 0: **a no-journal mount writes no orphan entries**, EXT4-VAL-SUPER-020 gets no list) and for bad inodes (110-111). traced.
- With an orphan file the add first tries `ext4_orphan_file_add` and **falls back to the list only on `-ENOSPC`** (127-135). traced.
- Add: `journal_get_write_access(esb)`, then, if `NEXT_ORPHAN(inode)` (= `i_dtime`) is 0 or past `s_inodes_count`: `i_dtime = old s_last_orphan`, `s_last_orphan = i_ino`, esb checksum recomputed, esb buffer
  dirtied **in the transaction** (`ext4_handle_dirty_metadata`) and the inode dirtied in the same handle. So `s_last_orphan` reaches the disk with the transaction commit (or the checkpoint), not at once. traced 137-181.
  EXT4-VAL-JOURNAL-044's "kernel that logs the superblock buffer" is this path. The esb copy on disk keeps the *old* `s_last_orphan` until checkpoint; recovery replays the esb block from the journal. traced.
- Callers (v7.3): `ext4_unlink` when `i_nlink` reaches 0 -> namei.c:3289 (any unlink to 0 links, opened or not; the entry leaves at inode eviction), `ext4_setattr` shrink (inode.c:6164-6167), inode.c:4687,
  fallocate zero-out beyond size (extents.c:4715-4719), write paths on failure (inode.c:1387, 1480, 1594), inline data (inline.c:652, 869, 1890), direct IO (file.c:642, 742), verity enable (verity.c:151),
  xattr EA inode (xattr.c:1073), rename overwrite (namei.c:4026, 4037), other namei.c sites (2802, 2908, 3033, 3201, 3444). traced (grep of call sites); the semantics of all but the unlink and setattr sites were not followed.
- The orphan chain lives in `i_dtime` of each inode (`NEXT_ORPHAN`, ext4.h:2130); head in esb 0xE8. A truncate orphan (linked inode, `i_links_count > 0`) is in the chain the same way; at cleanup `i_nlink != 0` means truncate, 0 means delete (orphan.c:329-359). traced.
- `ext4_orphan_del`: unlinks from the chain with `s_last_orphan = ino_next` (esb dirtied) or `prev.i_dtime = ino_next`; `i_dtime` of the removed inode set to 0 by the code, then the delete code writes the real dtime. traced 226-310.

### 9.2 Orphan file (`orphan.c:14-88, 191-220, 567-662`)

| Item | Rule | Mark |
|---|---|---|
| geometry | blocks = `i_size / BS` (limit 512 blocks, else `-EFSCORRUPTED` at mount); entries per block `(BS - 8) / 4` = 1022 (BS 4096), 254 (1024), 510 (2048); tail: `ob_magic` 0x0B10CA04 at `BS - 8`, `ob_checksum` at `BS - 4` | traced orphan.c:12, 593-599; ext4.h:1530-1542 |
| slot | block `i` = first block with a free entry scanning from `start = raw_smp_processor_id() * 13 % of_blocks` (wraps), entry = the **first zero** 4-byte slot of that block (a freed slot is reused), written with `cmpxchg` | traced orphan.c:28-85 |
| content | `__le32` inode number, `i_orphan_idx = block * per_block + slot` kept in memory only | traced 84 |
| per-block free count | in memory, computed at mount from zero slots | traced 630-634 |
| delete | slot zeroed (`bdata[off] = 0`), block dirtied in the handle | traced 211-214 |
| checksum (metadata_csum) | `crc32c(i_csum_seed of the orphan inode, le64(physical block number of this orphan block))` then `crc32c(.., data[0 .. entries*4))`, stored at `BS - 4`; recomputed by the frozen-data trigger **at commit time of the buffer** | traced orphan.c:549-565, 528-546; seed value = `EXT4_I(orphan inode)->i_csum_seed` (ext4_iget, not read) |
| no space | all blocks full (`ob_free_entries` all 0) -> `-ENOSPC` -> fallback to the list; the orphan file and the list can both be non-empty | traced orphan.c:40-48, 127-135 |
| `orphan_present` | set at **every** read-write mount with `orphan_file`, cleared at clean unmount, by `ext4_mark_recovery_complete` on read-only mounts and by freeze only when `ext4_orphan_file_empty` | traced super.c:3172-3173, 1339, 6411-6412, 6548-6549 |
| mount-time cleanup | list first then file slots, in index order; entries are not zeroed by the cleanup loop itself: each `iput` -> `ext4_orphan_del` zeroes it | traced orphan.c:455-488 |

### 9.3 Which crash state each record's build reaches (all traced from the paths above; the timing is unobserved)

| Records | Route result |
|---|---|
| EXT4-VAL-SUPER-004/002 (list, without orphan_file) | each open-unlinked file adds to the head: chain order = reverse of unlink order; inodes carry `i_links_count 0`, `i_dtime` = next ino; esb `s_last_orphan` = last unlinked; esb `needs_recovery` set |
| EXT4-VAL-SUPER-005 (truncate) | `ext4_setattr` shrink adds the inode before the truncate; the entry leaves when the truncate completes (`ext4_orphan_del` at the end of the truncate path, not followed); a multi-transaction truncate that is cut leaves a linked inode in the chain (`i_links_count > 0`) |
| EXT4-VAL-SUPER-005 | `fallocate` zero-out past EOF (`extents.c:4715`) adds the inode after the first conversion commits |
| EXT4-ORPHAN-014 | `-E orphan_file_size=1` (mke2fs) makes one block of 1022 entries (BS 4096) or 254 (BS 1024); the 1023rd open-unlinked file falls back to the list |
| EXT4-ORPHAN-014/019/020/2250/932/933 | slots as in 9.2; ORPHAN-2250 needs three files in one block (pin with `taskset` so `raw_smp_processor_id` picks one block; with 1 CPU all land in block 0) and the middle close zeros slot 1, slot 2 stays |
| EXT4-VAL-SUPER-004 (xattr block of the dead inode) | not followed here (xattr code); the orphan side is the same chain entry |
| EXT4-VAL-SUPER-004 | special files, inline data: unlink to 0 adds the inode like any other; inline and device inodes keep `i_block` content (not examined) |
| EXT4-VAL-JOURNAL-044 | section 9.1: esb dirtied in the transaction |

### 9.4 Cleanup at the next mount (so the build must copy the image first)

`ext4_orphan_cleanup` (super.c:5735) deletes every unlinked orphan (`iput`) and truncates every linked one; it skips if the esb has ERROR_FS (and zeroes the head in memory),
if the device is read-only, if ro_compat features are unknown. traced orphan.c:392-419.

## 10. MMP (`fs/ext4/mmp.c`)

| Step | Behaviour | Mark |
|---|---|---|
| when | rw mount of a volume with `mmp`, and rw remount from ro; **not** for read-only mounts | traced super.c:5530-5534, 6815-6820 |
| block check | `s_mmp_block` must be within `[s_first_data_block, blocks_count)` else `-EINVAL`; the block is read bypassing the cache, magic must be `0x004D4D50`, checksum verified when metadata_csum (`-EFSBADCRC`) | traced mmp.c:285-292, 71-112 |
| interval | `check = max(s_mmp_update_interval, 5)`; raised to the block's `mmp_check_interval` if larger | traced 281, 298-306 |
| clean block (`mmp_seq == 0xFF4D4D50`) | skip the wait | traced 309-310 |
| fsck block (`0xE24D4D50`) | refuse with `-EBUSY` | traced 312-316 |
| any other seq | wait `min(2*check + 1, check + 60)` s, reread, refuse if the seq changed | traced 318-341 |
| take-over write | `mmp_seq = get_random_u32_below(0xE24D4D50)` (0..`EXT4_MMP_SEQ_MAX`), written; wait (0 when the block was clean), reread, must match | traced 347-376 |
| `mmp_bdevname` | `snprintf("%pg", bdev)` (e.g. `loop0`, `sda1`) into 32 bytes, before the thread starts | traced 381 |
| thread `kmmpd` start | `mmp_time = now`; `mmp_check_interval = max(2 * update_interval, 5)` (**600 for interval 300, 10 for the default 5**); `mmp_nodename` = **memcpy of 64 bytes** of `init_utsname()->nodename` (a 64-character hostname leaves no NUL; shorter names leave the rest of the utsname field, normally zero) | traced 153-158 |
| each loop | `seq = 1, 2, ...` (wraps to 1 after `0xE24D4D4F`), `mmp_seq = seq`, `mmp_time = now`, write, sleep `update_interval` s | traced 160-189 |
| check | if the write took longer than `mmp_check_interval`, re-read and abort with `-EBUSY` if seq or nodename changed | traced 196-222 |
| after the sleep | `mmp_check_interval = clamp(2 * elapsed_seconds, 5, 300)` into the buffer (**written by the next loop write or the final write**) | traced 229-232; `EXT4_MMP_MAX_CHECK_INTERVAL` 300 (ext4.h:2858) |
| unmount or ro remount | `kthread_stop` leaves the loop; **final write: `mmp_seq = 0xFF4D4D50`, `mmp_time = now`**, check_interval as then in the buffer | traced 235-241; super.c:1382, 6874 |
| checksum | metadata_csum: `crc32c(s_csum_seed, mmp[0 .. 0x3FC))` stored at **0x3FC**; **no block number or uuid beyond the seed enters it** (the struct comment says `uuid+mmp_block`) | traced mmp.c:11-36; ext4.h:2831; seed super.c:4729-4734 |

MMP block layout (ext4.h:2810-2832): magic 0x00 (`0x004D4D50`), seq 0x04, time 0x08 (le64), nodename 0x10 (64), bdevname 0x50 (32), check_interval 0x70 (le16), pad1 0x72, pad2 0x74..0x3FB, checksum 0x3FC. traced.

Corrections to read next to the records (not judgments): a clean unmount **inside the first update interval** writes `mmp_check_interval = 5`, not the initial `2 * interval`:
the sleep is cut short by `kthread_stop`, `elapsed` is about 0, and `clamp(0, 5, 300)` runs before the loop test (mmp.c:196-232, 244). a removed case's text "check_interval 600" for a quick unmount does not
match this path. traced from the code; the exact elapsed value is unobserved. A snapshot taken during the first interval holds the initial 600 (the first `write_mmp_block` ran before the clamp).
`mmp_seq` of a snapshot is the number of loop writes of this mount (1 at the first interval), not a random value; the random value is overwritten by the first loop write (microseconds after mount returns). traced; unobserved how soon a given capture is taken.

## 11. State and error recording (`s_state`, `s_errors`, error fields)

| Item | Rule | Mark |
|---|---|---|
| `s_errors` | read only (decides ERRORS_PANIC / CONT / RO); the driver never writes it | traced super.c:4444-4449 |
| error entry | `__ext4_error` -> `ext4_handle_error` (super.c:696-749): `s_mount_state \|= ERROR_FS`; if not `errors=continue` (or `force_ro`) and not already in emergency state and there is a journal: `jbd2_journal_abort(journal, -error)` (writes jsb `s_errno` = the negative errno as be32 with FUA, journal.c:2603, 2037-2050); then `save_error_info` (memory); then **write path**: `errors=continue` with a journal and not destroying -> `schedule_work(s_sb_upd_work)` (esb updated through a **journal handle**, deferred); otherwise `ext4_commit_super` directly | traced |
| `errors=remount-ro` (and force_ro) | after the abort: `EXT4_FLAGS_EMERGENCY_RO` set; the journal accepts no more commits | traced 738-748 |
| `errors=panic` | panic after the esb write | traced 733-736 |
| `ext4_update_super` error block (super.c:6291-6328) | when `s_add_error_count > 0`: `s_state \|= 0x2 (ERROR_FS)`; **first-error fields written only when both `s_first_error_time` and `_hi` are 0** (`s_first_error_time` 0x198 + hi 0x278, `ino` 0x19C, `block` 0x1A0, `func` 0x1A8 (32 bytes via `strtomem_pad`, no NUL when the name is >= 32 characters), `line` 0x1C8, `errcode` 0x27A); **last-error fields every time** (time 0x1CC + hi 0x279, ino 0x1D0, line 0x1D4, block 0x1D8, func 0x1E0, errcode 0x27B); `s_error_count += s_add_error_count` | traced |
| errcode map | `err_translation[]`: EIO 1, ENOMEM 2, EFSBADCRC 3, EFSCORRUPTED 4, ENOSPC 5, ENOKEY 6, EROFS 7, EFBIG 8, EEXIST 9, ERANGE 10, EOVERFLOW 11, EBUSY 12, ENOTDIR 13, ENOTEMPTY 14, ESHUTDOWN 15, EFAULT 16 (`EXT4_ERR_*` values assumed in order of declaration: unobserved, ext4.h constants not read); other -> UNKNOWN | traced list; values assumed |
| second error | `s_first_*` stay, `s_last_*` replaced, `s_error_count` includes both when written in two esb writes (or one write after both, `s_add_error_count 2`) | traced; whether the deferred worker coalesces two errors is unobserved |
| mount-time restore | `jbd2_journal_load` can overwrite the error region of the esb (`EXT4_S_ERR_START..END` = 0x194..0x1FF) with what the journal replay brought, so the memory copy saved before the load is copied back and `s_state \|= mount_state & ERROR_FS`, then `ext4_commit_super` when changed | traced super.c:6198-6226 |
| journal error to esb | `ext4_clear_journal_err`: if `jbd2_journal_errno != 0` -> `s_state \|= ERROR_FS`, `ext4_commit_super`, `jbd2_journal_clear_err`, `jbd2_journal_update_sb_errno` (jsb `s_errno` -> 0) | traced super.c:6425-6463 |
| no-journal mount | `s_state &= ~VALID_FS` in the written esb at mount; unmount restores `s_state = s_mount_state` | traced super.c:3164-3165, 1340 |
| journal mount | VALID_FS is **not** cleared at mount: a crash image has `s_state` 1 (+2 if an error was recorded) with needs_recovery set | traced super.c:3145-3174 |
| `s_mnt_count`, `s_mtime`, `s_wtime` | mount: `s_mnt_count++`, `s_mtime = now`; every esb write: `s_wtime = now` (not on read-only mounts) | traced super.c:3168-3169, 6277-6278 |
| `s_lastcheck`, `s_checkinterval`, `s_max_mnt_count` | read for the "maximal mount count / checktime reached" warning only | traced 3152-3163 |
| `s_kbytes_written` | `sbi->s_kbytes_written + (sectors written since mount) / 2` at each esb write | traced 6279-6282 |
| free counts | from the percpu counters at each esb write (not the group descriptors) | traced 6283-6290 |

### 11.1 Records on a forced check (EXT4-STATE-006)

The driver side of "mount a volume whose journal superblock holds an error number": `ext4_clear_journal_err` makes `s_state = old | 0x2` (VALID + ERROR = 3 typically) and writes the esb. `tune2fs -E force_fsck`
and `mke2fs -S` are other writers. traced.

## 12. Per-record check of the builds against the code

Only claims the code answers or contradicts; others pass as `documented`.

| Record | Claim | Code | Mark |
|---|---|---|---|
| EXT4-VAL-FASTCOMMIT-015/007 "fsync a file and crash: FC blocks written from `s_maxlen - s_num_fc_blks + 1`" | holds, **but only from the second fsync of a mount**: the first fsync is a full commit (8.2); `s_maxlen - s_num_fc_blks + 1` = `j_fc_first` | traced |
| a removed case "journal never mounted ... or mount and unmount cleanly after fast commits" | after a clean unmount the jsb has no FAST_COMMIT bit and `s_start 0` (2.2); the FC blocks of the epoch stay in the area | traced |
| EXT4-VAL-FASTCOMMIT-001 `fc_debug_force` (kernel with `CONFIG_EXT4_DEBUG`) | works only if `s_maxlen - 1024 >= 256` (3.4); G2's 1024-block journal is refused | traced |
| EXT4-VAL-FASTCOMMIT-015 "TAIL" per block size | TAIL `fc_len = BS - off - 4`; the first commit of an epoch: HEAD 12 bytes + tlvs + TAIL 12 bytes | traced |
| EXT4-VAL-FASTCOMMIT-017/018 | PAD and the `BS - 4` packing rule, 8.3 | traced |
| EXT4-VAL-FASTCOMMIT-027/021/022/023/3705 | ADD_RANGE lengths and splits, 8.3: 32768 initialized in one tlv (`ee_len = 0x8000`), unwritten 32767 + remainder in a second ADD_RANGE | traced |
| EXT4-FC-027/030 | unlinked-open file: the INODE of an inode with `i_nlink 0` is still written; a CREAT of an inode that is deleted before the commit is dropped (`ext4_fc_del`, 285-342) | traced |
| EXT4-VAL-FASTCOMMIT-012 "mkdir and fsync it" | `fsync` of a directory is a **full commit** (8.2); a directory appears in FC only as a CREAT tag of a queued dentry, committed when a regular file is fsynced | traced fsync.c:107-108 |
| EXT4-VAL-FASTCOMMIT-015/026/027 | INODE tag 164 / 132 / 260 bytes of value (8.3) | traced |
| EXT4-VAL-FASTCOMMIT-021/2001 | CREAT / LINK / UNLINK name = lookup spelling; name bytes are not decoded | traced |
| EXT4-VAL-FASTCOMMIT-023 (64bit, `ee_start_hi`) | `ext4_ext_store_pblk` writes `ee_start_hi` (bits 32..47) into the tag extent; the tag form is the extent form of an inode `i_block` | traced 940-943 |
| EXT4-VAL-FASTCOMMIT-034/2451 | the INODE raw bytes include whatever `i_checksum_lo/hi` the buffer cache copy held at snapshot; without metadata_csum the checksum bytes are what the inode buffer had (usually 0) | traced 1129; value at snapshot unobserved |
| EXT4-VAL-FASTCOMMIT-015 "jsb 0x10 and 0x20, `s_checksum_type` 4" | after the first full commit of the mount: yes; `0x10 \| 0x20` and no REVOKE bit unless a revoke happened; **big-endian** | traced |
| EXT4-VAL-FASTCOMMIT-017 / 073 (multi-block commit) | commit spans blocks with PAD; the second block holds the TAIL unless the commit fits one block | traced |
| EXT4-VAL-FASTCOMMIT-019 | `data=journal` clears FC at `ext4_check_journal_data_mode`; jsb FC bit cleared by `journal_reset`; esb `fast_commit` stays | traced |
| EXT4-CHK-FASTCOMMIT-041 (torn TAIL sector) | `ext4_fc_submit_bh` for the TAIL block writes one 4 KiB block with PREFLUSH|FUA; the crc sits in the last 8 bytes of the first 12 after the tl; sector position depends on `off` | traced; sector split unobserved |
| EXT4-VAL-JOURNAL-018 "delete a directory: `ext4_forget` revokes" | yes if metadata and not `data=journal`; sets REVOKE feature; one block per `r_count` | traced |
| EXT4-VAL-JOURNAL-011/022/026/032 "the driver sets the journal feature at mount" | in memory at mount; on disk after the first jsb write (2.1) | traced |
| EXT4-VAL-JOURNAL-008 | mount without metadata_csum with `-o journal_checksum`: compat CHECKSUM only | traced |
| EXT4-VAL-JOURNAL-020 / 020 / 025 / 026 / 033 / 039 (async commit) | **needs `data=writeback` or `data=journal`**: with the default ordered mode the mount fails (3.3); `-o journal_async_commit` with metadata_csum gives `0x4 \| 0x10` | traced |
| EXT4-JOURNAL-017 "from v3.18 the driver turns `journal_checksum` on" | v7.3: `set_opt(JOURNAL_CHECKSUM)` when `metadata_csum` (super.c:4433-4435) | traced; the v3.18 boundary documented, not followed (v3.16 has no default: `@v3.16 super.c:3190` uses V2) |
| EXT4-VAL-JOURNAL-010..026 "exactly these features and commit one block" | tag forms 8 / 12 / 16 (3.1); no CSUM_V2 from this driver | traced |
| EXT4-VAL-JOURNAL-015 (ESCAPE) | data=journal data blocks and metadata beginning 0xC03B3998 | traced |
| EXT4-VAL-JOURNAL-017 "1020 / 1019" | 4-byte records at BS 4096 | traced (5) |
| EXT4-VAL-JOURNAL-018/036 (`debugfs journal_write`) | debugfs is not a writer; the driver revokes only via `jbd2_journal_revoke`; same-transaction log+revoke cancels | traced |
| a removed case / 2401 | `EXT4_IOC_CHECKPOINT` (6.1): `jbd2_journal_flush`; `FLAG_ZEROOUT` zeroes `s_first .. j_total_len` incl. FC area | traced |
| EXT4-VAL-JOURNAL-022 / 1044 / 1042 (wrap) | head wraps `j_last -> j_first`; old blocks are not erased | traced |
| EXT4-VAL-JOURNAL-024 (`s_sequence` near 2^32) | `tid_gt`-style arithmetic in jbd2; the driver's tid is a `u32` incremented per transaction | documented (increment site unobserved) |
| EXT4-VAL-JOURNAL-034 | `update_sb_log_tail(..., 0)` at commit start; no FUA | traced |
| EXT4-VAL-JOURNAL-051 | jbd2 abort writes jsb errno first; `ext4_handle_error` then writes esb (non-continue modes) | traced |
| a removed case (empty transaction) | commit block only | traced; operation unobserved |
| a removed case | interval 5: first check_interval 10; after the first cycle clamp(10, 5, 300) = 10; unmount: seq CLEAN | traced |
| a removed case | 64-byte memcpy of the nodename | traced |
| a removed case | see section 10 (quick unmount leaves 5) | traced |
| EXT4-ORPHAN-* | section 9 | traced |
| a removed case..004 | section 1.1, 7, 11 | traced |
| EXT4-STATE-006 "repeat with errors=continue and remount-ro" | continue: deferred journaled esb update; remount-ro: abort + direct esb write | traced |
| a removed case | `strtomem_pad(…, 32)`; first error recorded only while `s_first_error_time == 0` | traced super.c:6295-6299 |

## 13. Base layouts

All journal-session bases start from a mke2fs image (mke2fs.md section 12: G1 or G2; the `ext4` profile gives journal inode 8, 64bit, metadata_csum, extents, orphan_file, flex_bg) and then a driver
session. This section gives what the session adds. Block placement of **data files and directories created by the driver** is `mballoc` / the Orlov allocator, not mke2fs first-fit: not traced here
(`fs/ext4/mballoc.c`, `ialloc.c` outside this unit's scope): unobserved; builders must read the layout back (`debugfs`, `e2fsck`) after the build.

### 13.1 Driver-session deltas valid for every base this writer last touches

| Structure | Where | What the session changes | Mark |
|---|---|---|---|
| primary superblock | byte 1024 | section 1 / 11 fields; `s_checksum` (crc32c of the first 1020 bytes) recomputed at each write | traced |
| backup superblocks and backup group descriptors | groups 1, 3, 5, 7, 9, 25, ... | **not rewritten** by the driver at mount or unmount (a resize writes them: outside this unit); they keep mke2fs's values: `s_state` without VALID, no needs_recovery, `s_mnt_count 0`, `s_wtime` of mkfs | traced: the journal paths write only the primary (`ext4_commit_super` writes `s_sbh`) |
| group descriptors | table after the sb | `bg_free_blocks_count`, `bg_free_inodes_count`, `bg_used_dirs_count`, `bg_flags` (INODE_UNINIT / BLOCK_UNINIT cleared when used), `bg_itable_unused`, checksums, per allocation; part of the allocator path: not traced here | unobserved |
| bitmaps | | per allocation; with metadata_csum the checksums live in the descriptor | unobserved |
| journal inode 8 | | untouched (`i_size`, `i_block`, `s_jnl_blocks` unchanged) except possibly times (not followed) | traced for sizes/blocks (grep: no writer); times unobserved |
| journal superblock | journal block 0 | section 2 | traced |
| MMP block | `s_mmp_block` | section 10 | traced |
| orphan file | inode 12 (mke2fs trace section 7) | slots per section 9 | traced |
| file length | | unchanged (image size is the device) | documented |

### 13.2 Journal geometry for the two worked sizes

| Quantity | G2 (BS 4096, 16384 blocks) | G1 (BS 1024, 65536 blocks) | Mark |
|---|---|---|---|
| journal blocks (mke2fs trace 5) | 1024 | 4096 | documented |
| with `fast_commit` | `s_maxlen` 1040, `s_num_fc_blks` 16 | `s_maxlen` 4096 + 64 = 4160, 64 | derived (mkjournal.c:411-413) |
| log blocks (no FC / FC) | 1..1023 / 1..1023 | 1..4095 / 1..4095 | derived |
| FC blocks | 1025..1039 (15) | 4097..4159 (63) | derived |
| `j_max_transaction_buffers` | 341 (both variants: 1024/3, (1040-16)/3) | 1365 (both variants: 4096/3, (4160-64)/3) | derived |
| first tid, `s_start` after first commit of a never-committed journal | 2, 1 | 2, 1 | traced 2.1 |
| revoke records per block (no csum / csum) | 1020 / 1019 | 252 / 251 | derived |
| tags per descriptor (tag 8 / 12 / 16) | 506 / 337 / 253 | 122 / 81 / 61 | derived 4.2 |
| orphan entries per block | 1022 | 254 | derived 9.2 |
| orphan file | 32 blocks, 32 704 entries (mke2fs trace 7) | 32 blocks, 8 128 entries | derived |
| `mmp` block, default interval | `s_mmp_update_interval 5` set by mke2fs (other trace) | same | documented |

Physical block numbers of the journal: mke2fs trace sections 12.2 and 12.3 (G2: logical journal blocks map to extents 15-24, 26-40, 1066-2064 and are **derived, unobserved** there; G1: 16385..20480).
The driver reads the mapping from the journal inode (`jbd2_journal_bmap`, journal.c:921-949); it adds no blocks.

### 13.3 Per base group (writer = ext4 driver as last writer)

| Bases | Layout |
|---|---|
| EXT4-VAL-JOURNAL-006 (both routes), 021, 025, 027, 031, 033, 017, 020 | mke2fs journaled image (G1/G2) + one mount. jsb after one committed transaction per 2.4: blocktype 4, `s_blocksize`, `s_maxlen`, `s_first 1`, `s_sequence` 2, `s_start` 1 (first mount of a fresh journal), `s_head` 0 (written only at a clean flush/unmount), features per section 3 for the mount flags, `s_uuid` = fs uuid (mke2fs), `s_nr_users 1`, `s_checksum_type` 4 and `s_checksum` valid only with CSUM_V3. Log: [revoke blocks] [descriptor, data blocks] ... commit block, all at consecutive journal blocks from 1. 012 route `-o journal=update`: **not parseable** (3.3), the route needs another build |
| EXT4-VAL-JOURNAL-018, 031, 033 (revoke) | as above plus one or more type-5 blocks first in the log: header 12 bytes, `r_count` (offset 12), records from 16; INCOMPAT_REVOKE in the jsb |
| a removed case (three routes), 042, 043, 757 | after unmount or `EXT4_IOC_CHECKPOINT`: jsb `s_start 0`, `s_sequence` next tid (flush) or +1 (unmount), `s_head`; log blocks untouched behind the tail except ZEROOUT (all zero except block 0) |
| EXT4-VAL-FASTCOMMIT-015, 014, 020, 024, 025, 030, 046, 070 | `-O has_journal,fast_commit` (G2: 1040-block journal, FC 1025..1039): tid 2 full commit first (first fsync), FC blocks from 1025 as in 8.3 for the later fsyncs; jsb FAST_COMMIT set (0x20), V3 (0x10) with metadata_csum, 64BIT (0x2) with 64bit; esb needs_recovery on. For 070: ~150 CREATs (13+ bytes each, plus INODE tags of 168 bytes and ADD_RANGE) need more than one 4096-byte block: `ceil(total / 4084)` blocks with PAD tags |
| EXT4-VAL-SUPER-003 | mke2fs `-O mmp` + a rw mount captured while mounted: MMP block of 13.4 below; esb needs_recovery on, jsb as the idle-mount row |
| EXT4-VAL-SUPER-004, 002, 003 (list) | `s_last_orphan` (0xE8) = last added inode, each member `i_links_count 0` (truncate: unchanged), `i_dtime` = next member; esb dirtied in the journal, so the on-disk esb value depends on checkpoint progress (unobserved) |
| EXT4-ORPHAN-014, 018 (orphan file) | orphan file inode 12, block 0 (or the block chosen by CPU) with le32 inode numbers from slot 0, magic 0x0B10CA04 at BS - 8, checksum at BS - 4 (metadata_csum); `orphan_present` set; esb `s_last_orphan` 0 unless fallback |
| a removed case | clean unmount: `s_last_orphan` 0, all slots 0, orphan_present clear |
| EXT4-ALLOC-*, BG-*, BLOCKMAP-*, CASEFOLD-*, CRYPT-*, CSUM-*, DIR-*, EXTENTS-*, FILESIZE-*, EXT4-VAL-GROUP-022, HTREE-*, INLINE-*, INODE-*, LINK-*, NAME-*, QUOTA-*, SB-072, SPECIALFILE-*, SYMLINK-*, TIME-015, VERITY-*, XATTR-*, EXT4-VAL-ACL-001 | mke2fs layout of the options + the journal-session deltas of 13.1; file and directory placement is not traced here (see the traces of their own areas where one exists: quota, extents). EXT4-VAL-GROUP-008/014/017 use online resize (`EXT4_IOC_RESIZE_FS`, `fs/ext4/resize.c`): **not traced** (outside this unit) |

### 13.4 MMP block after a driver session

| Offset | Field | Value | Mark |
|---|---|---|---|
| 0x00 | magic | 0x004D4D50 (mke2fs wrote it) | documented |
| 0x04 | `mmp_seq` | mounted: n-th loop write (1, 2, ...); clean: 0xFF4D4D50; never mounted: mke2fs value | traced |
| 0x08 | `mmp_time` | seconds of the last write | traced |
| 0x10 | `mmp_nodename[64]` | first 64 bytes of the host nodename | traced |
| 0x50 | `mmp_bdevname[32]` | `%pg` of the device (e.g. `loop0`) | traced |
| 0x70 | `mmp_check_interval` | `max(2 * interval, 5)` initially; then `clamp(2 * elapsed, 5, 300)` (section 10) | traced |
| 0x3FC | `mmp_checksum` | `crc32c(s_csum_seed, block[0..0x3FC))` with metadata_csum, else 0 | traced |

## 14. Traps (what a build from the option's purpose would miss)

1. **The first fsync after a mount is a full commit** (`j_stats.ts_tid == 0`): no FC blocks until a second fsync in a later, still-running transaction; an fsync on an inode whose tid already committed writes nothing.
2. **A clean unmount erases the fast-commit evidence**: the jsb is written without FAST_COMMIT, `s_start 0`; the FC blocks stay in the area but no flag says so. Snapshot before unmount.
3. **Directory fsync, mkdir, rename of a directory, xattr set, fallocate range ops, `data=journal`, inline-data range tracking** never or not always produce FC blocks (8.2).
4. **`journal_async_commit` needs `data=writeback` (or `journal`)**; with the default ordered mode the mount is refused, whatever else the record asks.
5. **`fc_debug_force` fails on a journal of fewer than 1280 blocks** (256-block default FC area from a jsb that has `s_num_fc_blks 0`).
6. **Journal feature bits reach the disk only with a jsb write**: an idle mount or an unmount with no commit leaves the mke2fs jsb (no bits). REVOKE appears only after a revoke. `nojournal_checksum` on a metadata_csum volume clears V3 but leaves `s_checksum_type` 4.
7. **First tid is 2 on a fresh journal; the first transaction starts at journal block 1**; a later mount continues at `s_head`.
8. **The first-tag UUID bytes of every descriptor are zero** (`j_uuid` is never set), V3 tags carry a zero `t_blocknr_high` without 64bit, v1/no-csum tags carry a zero `t_checksum`, and the tag uses the **low 32 bits** of the block number.
9. **Revoke blocks come before the descriptors** of their transaction; `r_count` includes the 16-byte header; records are in hash order, not sorted.
10. **A checkpointed log is not erased**: old blocks behind the tail stay readable; only the checkpoint ioctl with ZEROOUT/DISCARD, or mke2fs, clears them.
11. **A mount of the crash image runs recovery and orphan cleanup**: copy the image first; a read-only mount still writes (replay and `ext4_mark_recovery_complete`).
12. **An idle read-write mount already has needs_recovery on disk** and, with `orphan_file`, orphan_present; `s_state` is not cleared (journal) or is cleared (no journal).
13. **A no-journal mount writes no orphan entries** (the add returns 0), so EXT4-VAL-SUPER-020 gives no orphan state.
14. **Orphan entry location by CPU**: the orphan block is chosen by `cpu * 13 % blocks`; "slots 0, 1, 2" needs one CPU or `taskset`.
15. **`s_last_orphan` and the orphan-file blocks are journaled**: on disk they follow the commit and the checkpoint, so the esb on disk right after the unlink may still show the old list head.
16. **MMP**: the block read at an instant holds the loop counter, not a random value; a quick clean unmount writes check_interval 5; the checksum has no block number; `mmp_nodename` is a raw 64-byte copy.
17. **`fsfreeze` and `EXT4_IOC_SHUTDOWN` 0 are not crashes** (needs_recovery cleared, journal empty); the orphan chain still stays. `EXT4_IOC_SHUTDOWN` 1 stores `s_errno` 0 (ESHUTDOWN).
18. **Backup superblocks are not touched** by journal sessions: they keep mke2fs's state; only the primary shows the mounted/dirty state.
19. **The ext4 profile makes a 1024-byte-block fs at 64 MiB**; `-b 4096` is needed for the 4096-byte forms the FC and revoke counts above assume (mke2fs trace section 1).
20. **ASYNC_COMMIT writes the commit block before the data is safe**: only the checksum covers it; a torn commit under async looks different from a sync one (4.5).
