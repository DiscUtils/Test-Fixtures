# Trace: mechanisms settled by runs (linux v7.3, xfsprogs-dev v7.3.0)

Forms given here by their words and not by a number were cases until 2026-12-27; [reduced.tsv](../reduced.tsv) has the case that stays for each.

This trace reports runs of the official programs, not a reading alone. Each section gives the commands, the output lines that decide it, the
result, and the reason in the source.

Pointers: `linux:<path>:<line> <symbol>`, `xfsprogs-dev:<path>:<line> <symbol>`; `run:<id>` is the output `<id>.txt` in
`.corpus-work/xfs/runs-mech/runs/`, `run:base-<name>` the listing of a base. A sentence marked "derived" is a reading that no run separates from
another cause. LSNs are `cycle:block`; blocks are 512-byte log blocks from the log start.

## operation: versions and method

- Kernel 7.3.0 in a QEMU/KVM guest; xfsprogs 7.3.0 (`mkfs.xfs`, `xfs_db`, `xfs_logprint`, `xfs_repair`, `xfs_io`). 1092 experiments (`run:summary.tsv`).
- Bases: `mkfs.xfs -f --unsupported -d file=1,size=512m <img>`; v4 adds `-m crc=0`. The internal log is 131072 blocks and starts at image byte 268464128 (v5) or 268451840 (v4).
- An experiment copies the base, edits it, mounts it (rw unless said), unmounts, and on fresh copies of the edited image runs `xfs_logprint -t` and then `xfs_repair -n`, `xfs_repair -e`, `xfs_repair -n`. "Repair a/b/c" is the exit codes of the last three.
- Repair on unedited images: clean log 0/0/0, dirty log 1/2/1. With `-e -L`: clean v5 4, clean v4 0, dirty 4.
- Result words are those of the record format and of `catalog/xfs/rules.md` version 2, section 3: a mount that prints only the two recovery notices is `reads-as-valid`; repair exit 2 on a dirty log is `abort`.

| Base | Steps | Head/tail v5 | Head/tail v4 |
|---|---|---|---|
| fresh | none | 2/2 clean | 2/2 clean |
| clean | 3 times `echo n >fn; sync`, unmount | 25/25 clean | 21/21 clean |
| one | `touch f`, `xfs_io -x -c 'shutdown -f'` | 6/2 dirty | 6/2 dirty |
| short | as clean, ended by the shutdown | 19/2 dirty | 15/2 dirty |
| dirty | 12 synced files, the shutdown | 73/2 dirty | 51/2 dirty |
| hand022, hand145 | record 0 rewritten as a never mounted log with one record that wraps or fills it build it | 2/0 dirty | 2/0 dirty |

## operation: head and tail after an edited record header

**Result.** The CRC pass acts on v4 as on v5: `crc-bad` gives the same torn-write result on both. The versions differ only when the stored `h_crc` is 0. Both pass the head check; at replay v4 goes on and v5 refuses.

- `run:ht-one-v4-first-crc-bad`, `run:ht-one-v5-first-crc-bad`: "Torn write (CRC failure) detected at log block 0x2. Truncating head block", then a clean mount.
- The pass: linux:fs/xfs/xfs_log_recover.c:2926-2930 xlog_recover_process (a non-zero stored CRC that does not match returns EFSBADCRC; no version test). The replay: :2937-2954 (v4 with 0 is accepted, v5 is not).
- The mount order: :1236 xlog_find_tail, :1165-1186 the unmount-record test, :1313-1331 the CRC pass only when the log is not clean, :1020 xlog_verify_head, :935 xlog_verify_tail, :1604 xlog_clear_stale_blocks, then the `sb_lsn` test :3448-3450 before replay.

How to read the tables:

- Column: base and edited record. `0` is the record at block 0, `first` the first driver record (block 2), `last-1` and `last` the end of the log.
- Row: the header field and its new value; `data-cycleN` is the cycle stamp of the first data block. `tail=log` is 131072, `tail-beyond` 200000, `tail-farahead` 100000.
- `K` kernel: `clean` or `dirty head/tail` (replayed), or a refusal. `R`: head/tail by `xfs_logprint -t` (`none`: it printed none, see below the tables), then the three repair exits.
- `=` the same as the first row; `rec:` with `h_crc` recomputed, `stale:` without; no prefix: both the same, or only one was run. Empty: not run.
- `zeroed`: "totally zeroed log". `torn@N`: head cut to N. `tail>N`: "Tail block ... overwrite detected", tail moved to N.

| Code | Meaning | Pointer |
|---|---|---|
| STALE(-117) | head and tail do not fit in cycle or block | linux:fs/xfs/xfs_log_recover.c:1604 xlog_clear_stale_blocks |
| LSN(-22) | "Metadata has LSN ... ahead of current LSN": `sb_lsn` is past the head found | linux:fs/xfs/xfs_log_recover.c:3448 xlog_recover |
| LSN in replay | the same message for a block written by the replay itself | linux:fs/xfs/xfs_log.c:3467 xfs_log_check_lsn |
| CRC(-117) | "log record CRC mismatch" at replay | linux:fs/xfs/xfs_log_recover.c:2937 |
| FMT, UUIDR(-5) | `h_fmt`, `h_fs_uuid` at replay | linux:fs/xfs/xfs_log_recover.c:209 xlog_header_check_recover |
| UUIDM(-117) | `h_fs_uuid` of the record found at mount | linux:fs/xfs/xfs_log_recover.c:240 xlog_header_check_mount |
| OPS(-117) | an op header check | linux:fs/xfs/xfs_log_recover.c:2400-2426, :2479 xlog_recover_process_data |
| NOHDR(-5) | no record header found | linux:fs/xfs/xfs_log_recover.c:1389 xlog_find_zeroed |
| TAIL(-74, -117, -5) | the CRC pass finds no usable tail: bad CRC, bad header, or read error | linux:fs/xfs/xfs_log_recover.c:935 xlog_verify_tail |

| Edit | fresh 0 | clean 0 | clean first | clean last-1 | clean last | one first | short first | short last-1 | short last | dirty 0 | dirty first | dirty last-1 | dirty last |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| (no edit) | K clean<br>R clean 2/2 0/0/0 | K clean<br>R v4: clean 21/21 0/0/0; v5: clean 25/25 0/0/0 | K clean<br>R v4: clean 21/21 0/0/0; v5: clean 25/25 0/0/0 | K clean<br>R v4: clean 21/21 0/0/0; v5: clean 25/25 0/0/0 | K clean<br>R v4: clean 21/21 0/0/0; v5: clean 25/25 0/0/0 | K dirty 6/2<br>R dirty 6/2 1/2/1 | K v4: dirty 15/2; v5: dirty 19/2<br>R v4: dirty 15/2 1/2/1; v5: dirty 19/2 1/2/1 | K v4: dirty 15/2; v5: dirty 19/2<br>R v4: dirty 15/2 1/2/1; v5: dirty 19/2 1/2/1 | K v4: dirty 15/2; v5: dirty 19/2<br>R v4: dirty 15/2 1/2/1; v5: dirty 19/2 1/2/1 | K v4: dirty 51/2; v5: dirty 73/2<br>R v4: dirty 51/2 1/2/1; v5: dirty 73/2 1/2/1 | K v4: dirty 51/2; v5: dirty 73/2<br>R v4: dirty 51/2 1/2/1; v5: dirty 73/2 1/2/1 | K v4: dirty 51/2; v5: dirty 73/2<br>R v4: dirty 51/2 1/2/1; v5: dirty 73/2 1/2/1 | K v4: dirty 51/2; v5: dirty 73/2<br>R v4: dirty 51/2 1/2/1; v5: dirty 73/2 1/2/1 |
| crc-bad | = | = |  |  | = | K torn@2 clean<br>R = | K torn@2 clean<br>R = |  |  | = | K TAIL(-74)<br>R = | K v4: torn@43 dirty 43/2; v5: torn@61 dirty 61/2<br>R = | K v4: torn@47 dirty 47/2; v5: torn@67 dirty 67/2<br>R = |
| cycle+1 | K STALE(-117)<br>R none 1/2/1 | K =<br>R none 1/2/1 |  | = | K STALE(-117)<br>R = | K rec: STALE(-117); stale: torn@2 clean<br>R = | K v4 rec: dirty 15/2; stale: torn@2 clean; v5 rec: dirty 19/2<br>R = |  |  | K =<br>R none 1/2/1 | K v4 rec: dirty 51/2; stale: TAIL(-74); v5 rec: dirty 73/2<br>R = | K v4 rec: dirty 51/2; v4 stale: torn@43 dirty 43/2; v5 rec: dirty 73/2; v5 stale: torn@61 dirty 61/2<br>R = | K rec: STALE(-117); v4 stale: torn@47 dirty 47/2; v5 stale: torn@67 dirty 67/2<br>R = |
| cycle0 | K zeroed clean<br>R v4: clean 0/0 0/0/0; v5: clean 0/0 1/4/0 | K v4: zeroed clean; v5: zeroed LSN(-22)<br>R v4: clean 0/0 0/0/0; v5: clean 0/0 1/4/0 |  | K v4: dirty 17/11; v5: dirty 21/13<br>R v4: dirty 17/11 1/2/1; v5: dirty 21/13 1/2/1 | K v4: dirty 19/15; v5: dirty 23/19<br>R v4: dirty 19/15 1/2/1; v5: dirty 23/19 1/2/1 | K clean<br>R clean 2/2 0/0/0 |  |  |  | K zeroed clean<br>R v4: clean 0/0 0/0/0; v5: clean 0/0 1/4/0 | K clean<br>R clean 2/2 0/0/0 |  | K v4: dirty 47/2; v5: dirty 67/2<br>R v4: dirty 47/2 1/2/1; v5: dirty 67/2 1/2/1 |
| fmt0 | = | = |  |  | = | K rec: FMT(-5) in replay; stale: torn@2 clean<br>R = |  |  |  | = | K rec: FMT(-5) in replay; stale: TAIL(-74)<br>R = |  | K rec: FMT(-5) in replay; v4 stale: torn@47 dirty 47/2; v5 stale: torn@67 dirty 67/2<br>R = |
| fmt2 | = | = |  |  | = | K rec: FMT(-5) in replay; stale: torn@2 clean<br>R = |  |  |  | = | K rec: FMT(-5) in replay; stale: TAIL(-74)<br>R = |  | K rec: FMT(-5) in replay; v4 stale: torn@47 dirty 47/2; v5 stale: torn@67 dirty 67/2<br>R = |
| len+512 | K zeroed STALE(-117)<br>R clean 0/0 0/0/0 | = |  |  | K v4: dirty 19/15; v5: dirty 23/19<br>R v4: dirty 19/15 1/2/1; v5: dirty 23/19 1/2/1 | K clean<br>R clean 2/2 0/0/0 | K rec: torn@8 dirty 8/2; stale: torn@2 clean<br>R = |  |  | = | K rec: TAIL(-117); stale: TAIL(-74)<br>R = | K v4 rec: torn@48 dirty 48/2; v4 stale: torn@43 dirty 43/2; v5 rec: torn@68 dirty 68/2; v5 stale: torn@61 dirty 61/2<br>R = | K v4: dirty 47/2; v5: dirty 67/2<br>R v4: dirty 47/2 1/2/1; v5: dirty 67/2 1/2/1 |
| len-over | K zeroed torn@0 STALE(-117)<br>R clean 0/0 0/0/0 | = |  |  | K v4: dirty 19/15; v5: dirty 23/19<br>R v4: dirty 19/15 1/2/1; v5: dirty 23/19 1/2/1 | K clean<br>R clean 2/2 0/0/0 | K torn@2 clean<br>R none 1/2/1 |  |  | = | K TAIL(-117)<br>R none 1/2/1 |  | K v4: dirty 47/2; v5: dirty 67/2<br>R v4: dirty 47/2 1/2/1; v5: dirty 67/2 1/2/1 |
| len0 | K zeroed torn@0 STALE(-117)<br>R clean 0/0 0/0/0 | = |  | = | K v4: dirty 19/15; v5: dirty 23/19<br>R v4: dirty 19/15 1/2/1; v5: dirty 23/19 1/2/1 | K clean<br>R clean 2/2 0/0/0 | K torn@2 clean<br>R = |  |  | = | K TAIL(-117)<br>R = | K v4: torn@43 dirty 43/2; v5: torn@61 dirty 61/2<br>R = | K v4: dirty 47/2; v5: dirty 67/2<br>R v4: dirty 47/2 1/2/1; v5: dirty 67/2 1/2/1 |
| len1M | K zeroed torn@0 STALE(-117)<br>R clean 0/0 0/0/0 | = |  |  | K v4: dirty 19/15; v5: dirty 23/19<br>R v4: dirty 19/15 1/2/1; v5: dirty 23/19 1/2/1 | K clean<br>R clean 2/2 0/0/0 |  |  |  | = | K TAIL(-117)<br>R = |  | K v4: dirty 47/2; v5: dirty 67/2<br>R v4: dirty 47/2 1/2/1; v5: dirty 67/2 1/2/1 |
| magic0 | K zeroed clean<br>R v4: clean 0/0 0/0/0; v5: clean 0/0 1/4/0 | K v4: zeroed clean; v5: zeroed LSN(-22)<br>R v4: clean 0/0 0/0/0; v5: clean 0/0 1/4/0 | K v4: clean; v5: LSN(-22)<br>R v4: clean 2/2 0/0/0; v5: clean 2/2 1/4/0 | K v4: dirty 17/11; v5: dirty 21/13<br>R v4: dirty 17/11 1/2/1; v5: dirty 21/13 1/2/1 | K v4: dirty 19/15; v5: dirty 23/19<br>R v4: dirty 19/15 1/2/1; v5: dirty 23/19 1/2/1 | K clean<br>R clean 2/2 0/0/0 | K clean<br>R clean 2/2 0/0/0 | K dirty 7/2<br>R dirty 7/2 1/2/1 |  | K zeroed clean<br>R v4: clean 0/0 0/0/0; v5: clean 0/0 1/4/0 | K clean<br>R clean 2/2 0/0/0 | K v4: dirty 43/2; v5: dirty 61/2<br>R v4: dirty 43/2 1/2/1; v5: dirty 61/2 1/2/1 | K v4: dirty 47/2; v5: dirty 67/2<br>R v4: dirty 47/2 1/2/1; v5: dirty 67/2 1/2/1 |
| magicX | K NOHDR(-5)<br>R none 1/2/1 | K =<br>R none 1/2/1 | = | = | K v4: dirty 17/11; v5: dirty 21/13<br>R v4: dirty 17/11 1/2/1; v5: dirty 21/13 1/2/1 | K zeroed torn@4090 TAIL(-117)<br>R clean 0/0 0/0/0 | K v4: tail>7 dirty 15/7; v5: tail>7 dirty 19/7<br>R = |  |  | K =<br>R none 1/2/1 | K v4: tail>7 dirty 51/7; v5: tail>7 dirty 73/7<br>R = | K v4: torn@43 dirty 43/2; v5: torn@61 dirty 61/2<br>R = | K v4: dirty 43/2; v5: dirty 61/2<br>R v4: dirty 43/2 1/2/1; v5: dirty 61/2 1/2/1 |
| ops+1 | K v4: OPS(-117) in replay; v5: CRC(-117) in replay<br>R dirty 2/0 1/2/1 | = |  |  | K rec: OPS(-117) in replay; v4 stale: torn@19 dirty 19/15; v5 stale: torn@23 dirty 23/19<br>R v4: dirty 21/17 1/2/1; v5: dirty 25/21 1/2/1 | K rec: OPS(-117) in replay; stale: torn@2 clean<br>R = |  |  |  | = | K rec: OPS(-117) in replay; stale: TAIL(-74)<br>R = |  | K rec: OPS(-117) in replay; v4 stale: torn@47 dirty 47/2; v5 stale: torn@67 dirty 67/2<br>R = |
| ops0 | K v4: dirty 2/0; v5: CRC(-117) in replay<br>R dirty 2/0 1/2/1 | = |  |  | K v4 rec: dirty 21/17; v4 stale: torn@19 dirty 19/15; v5 rec: dirty 25/21; v5 stale: torn@23 dirty 23/19<br>R v4: dirty 21/17 1/2/1; v5: dirty 25/21 1/2/1 | K rec: dirty 6/2; stale: torn@2 clean<br>R = |  |  |  | = | K v4 rec: dirty 51/2; stale: TAIL(-74); v5 rec: dirty 73/2<br>R = |  | K v4 rec: dirty 51/2; v4 stale: torn@47 dirty 47/2; v5 rec: dirty 73/2; v5 stale: torn@67 dirty 67/2<br>R = |
| size0 | K =<br>R clean 0/0 0/0/0 | = |  |  | K =<br>R v4: dirty 19/15 1/2/1; v5: dirty 23/19 1/2/1 | K torn@2 clean<br>R clean 2/2 0/0/0 | K torn@2 clean<br>R = | K v4 rec: dirty 15/2; stale: torn@7 dirty 7/2; v5 rec: dirty 19/2<br>R = |  | = | K TAIL(-117)<br>R = |  | K v4 rec: dirty 51/2; v4 stale: torn@47 dirty 47/2; v5 rec: dirty 73/2; v5 stale: torn@67 dirty 67/2<br>R v4: dirty 47/2 1/2/1; v5: dirty 67/2 1/2/1 |
| size1024 | = | = |  |  | = | K torn@2 clean<br>R none 1/2/1 |  |  |  | = | K TAIL(-117)<br>R none 1/2/1 |  | K v4 rec: dirty 51/2; v4 stale: torn@47 dirty 47/2; v5 rec: dirty 73/2; v5 stale: torn@67 dirty 67/2<br>R = |
| size1M | K zeroed STALE(-117)<br>R clean 0/0 0/0/0 | = |  |  | K v4: dirty 19/15; v5: dirty 23/19<br>R v4: dirty 19/15 1/2/1; v5: dirty 23/19 1/2/1 | K clean<br>R clean 2/2 0/0/0 |  |  |  | = | K TAIL(-74)<br>R = |  | K v4: dirty 47/2; v5: dirty 67/2<br>R v4: dirty 47/2 1/2/1; v5: dirty 67/2 1/2/1 |
| size64k | K zeroed STALE(-117)<br>R clean 0/0 0/0/0 | = |  |  | K v4: dirty 19/15; v5: dirty 23/19<br>R v4: dirty 19/15 1/2/1; v5: dirty 23/19 1/2/1 | K clean<br>R clean 2/2 0/0/0 |  | K v4 rec: dirty 15/2; stale: torn@7 dirty 7/2; v5 rec: dirty 19/2<br>R = |  | = | K TAIL(-74)<br>R = |  | K v4: dirty 47/2; v5: dirty 67/2<br>R v4: dirty 47/2 1/2/1; v5: dirty 67/2 1/2/1 |
| uuid | K UUIDM(-117)<br>R v4: clean 2/2 0/0/0; v5: clean 2/2 0/0/1 | = |  |  | K UUIDM(-117)<br>R v4: clean 21/21 0/0/0; v5: clean 25/25 0/0/1 | K UUIDM(-117)<br>R = |  |  |  | = | K rec: UUIDR(-5) in replay; stale: TAIL(-74)<br>R = |  | K UUIDM(-117)<br>R = |
| uuid0 | = | = |  |  | = | K rec: UUIDR(-5) in replay; stale: torn@2 clean<br>R = |  |  |  | = | K rec: UUIDR(-5) in replay; stale: TAIL(-74)<br>R = |  | K rec: UUIDR(-5) in replay; v4 stale: torn@47 dirty 47/2; v5 stale: torn@67 dirty 67/2<br>R = |
| version0 | = | = |  |  | = | K torn@2 clean<br>R = |  |  |  | = | K TAIL(-117)<br>R = |  | K v4: torn@47 dirty 47/2; v5: torn@67 dirty 67/2<br>R = |
| version1 | = | = |  |  | = | K torn@2 clean<br>R = | K torn@2 clean<br>R = |  |  | = | K TAIL(-117)<br>R = |  | K v4: torn@47 dirty 47/2; v5: torn@67 dirty 67/2<br>R = |
| version3 | = | = |  |  | = | K torn@2 clean<br>R = |  |  |  | = | K TAIL(-117)<br>R = |  | K v4: torn@47 dirty 47/2; v5: torn@67 dirty 67/2<br>R = |
| zero-hdr | K zeroed clean<br>R v4: clean 0/0 0/0/0; v5: clean 0/0 1/4/0 | K v4: zeroed clean; v5: zeroed LSN(-22)<br>R v4: clean 0/0 0/0/0; v5: clean 0/0 1/4/0 |  |  | K v4: dirty 19/15; v5: dirty 23/19<br>R v4: dirty 19/15 1/2/1; v5: dirty 23/19 1/2/1 | K clean<br>R clean 2/2 0/0/0 | K clean<br>R clean 2/2 0/0/0 |  |  | K zeroed clean<br>R v4: clean 0/0 0/0/0; v5: clean 0/0 1/4/0 | K clean<br>R clean 2/2 0/0/0 | K v4: dirty 43/2; v5: dirty 61/2<br>R v4: dirty 43/2 1/2/1; v5: dirty 61/2 1/2/1 | K v4: dirty 47/2; v5: dirty 67/2<br>R v4: dirty 47/2 1/2/1; v5: dirty 67/2 1/2/1 |
| zero-rec | K zeroed clean<br>R v4: clean 0/0 0/0/0; v5: clean 0/0 1/4/0 | K v4: zeroed clean; v5: zeroed LSN(-22)<br>R v4: clean 0/0 0/0/0; v5: clean 0/0 1/4/0 |  |  | K v4: dirty 19/15; v5: dirty 23/19<br>R v4: dirty 19/15 1/2/1; v5: dirty 23/19 1/2/1 | K clean<br>R clean 2/2 0/0/0 | K clean<br>R clean 2/2 0/0/0 |  |  | K zeroed clean<br>R v4: clean 0/0 0/0/0; v5: clean 0/0 1/4/0 | K clean<br>R clean 2/2 0/0/0 | K v4: dirty 43/2; v5: dirty 61/2<br>R v4: dirty 43/2 1/2/1; v5: dirty 61/2 1/2/1 | K v4: dirty 47/2; v5: dirty 67/2<br>R v4: dirty 47/2 1/2/1; v5: dirty 67/2 1/2/1 |
| data-cycle0 |  |  |  | K v4: dirty 17/11; v5: dirty 21/13<br>R v4: dirty 17/11 1/2/1; v5: dirty 21/13 1/2/1 |  | K clean<br>R clean 2/2 0/0/0 |  | K dirty 7/2<br>R dirty 7/2 1/2/1 | K v4: dirty 11/2; v5: dirty 13/2<br>R v4: dirty 11/2 1/2/1; v5: dirty 13/2 1/2/1 |  |  |  |  |
| crc0 |  |  |  |  | = | K v4: dirty 6/2; v5: CRC(-117) in replay<br>R = |  |  |  |  | K v4: dirty 51/2; v5: CRC(-117) in replay<br>R = |  | K v4: dirty 51/2; v5: CRC(-117) in replay<br>R = |
| tail+1 | = |  |  |  | = | K rec: TAIL(-117); stale: torn@2 clean<br>R dirty 6/3 1/2/1 |  |  |  |  |  |  | K v4 rec: tail>7 dirty 51/7; v4 stale: torn@47 dirty 47/2; v5 rec: tail>7 dirty 73/7; v5 stale: torn@67 dirty 67/2<br>R v4: dirty 51/3 1/2/1; v5: dirty 73/3 1/2/1 |
| tail-beyond | K STALE(-117)<br>R = |  |  |  | K STALE(-117)<br>R = | K rec: tail>0 STALE(-117); stale: torn@2 clean<br>R dirty 6/200000 1/2/1 |  |  |  |  |  |  | K rec: tail>0 STALE(-117); v4 stale: torn@47 dirty 47/2; v5 stale: torn@67 dirty 67/2<br>R v4: dirty 51/200000 1/2/1; v5: dirty 73/200000 1/2/1 |
| tail-blk0 |  |  |  |  | = | K v4 rec: dirty 6/0; stale: torn@2 clean; v5 rec: CRC(-117) in replay<br>R dirty 6/0 1/2/1 |  |  |  |  |  |  | K v4 rec: dirty 51/0; v4 stale: torn@47 dirty 47/2; v5 rec: CRC(-117) in replay; v5 stale: torn@67 dirty 67/2<br>R v4: dirty 51/0 1/2/1; v5: dirty 73/0 1/2/1 |
| tail-cycle+1 | K STALE(-117)<br>R = |  |  |  | K STALE(-117)<br>R = | K rec: STALE(-117); stale: torn@2 clean<br>R = |  |  |  |  |  |  | K rec: STALE(-117); v4 stale: torn@47 dirty 47/2; v5 stale: torn@67 dirty 67/2<br>R = |
| tail-farahead | K STALE(-117)<br>R = |  |  |  | K STALE(-117)<br>R = | K rec: tail>0 STALE(-117); stale: torn@2 clean<br>R dirty 6/100000 1/2/1 |  |  |  |  |  |  | K rec: tail>0 STALE(-117); v4 stale: torn@47 dirty 47/2; v5 stale: torn@67 dirty 67/2<br>R v4: dirty 51/100000 1/2/1; v5: dirty 73/100000 1/2/1 |
| ops1 |  |  |  |  |  | K rec: dirty 6/2; stale: torn@2 clean<br>R = |  |  |  |  | K v4 rec: dirty 51/2; stale: TAIL(-74); v5 rec: dirty 73/2<br>R = |  | K v4 rec: dirty 51/2; v4 stale: torn@47 dirty 47/2; v5 rec: dirty 73/2; v5 stale: torn@67 dirty 67/2<br>R = |
| data-cycle2 |  |  |  |  |  | K rec: dirty 6/2; stale: torn@2 clean<br>R = |  |  | K v4 rec: dirty 15/2; v4 stale: torn@11 dirty 11/2; v5 rec: dirty 19/2; v5 stale: torn@13 dirty 13/2<br>R = |  |  |  |  |
| data-cycle7 |  |  |  |  |  | K rec: dirty 6/2; stale: torn@2 clean<br>R = |  |  |  |  |  |  |  |
| lsn+7 |  |  |  |  |  | K v4 rec: dirty 6/2; stale: torn@2 clean; v5 rec: LSN in replay<br>R = |  |  | K v4 rec: dirty 15/2; v4 stale: torn@11 dirty 11/2; v5 rec: LSN in replay; v5 stale: torn@13 dirty 13/2<br>R = |  |  |  |  |
| tail=head |  |  |  |  |  | K rec: torn@4092 TAIL(-117); stale: torn@4092 TAIL(-74)<br>R clean 6/6 0/0/0 |  |  | K rec: torn@4094 TAIL(-117); stale: torn@4094 TAIL(-74)<br>R v4: clean 15/15 0/0/0; v5: clean 19/19 0/0/0 |  |  |  |  |
| tail=log |  |  |  |  |  | K rec: tail>0 STALE(-117); stale: torn@2 clean<br>R dirty 6/131072 1/2/1 |  |  | K rec: tail>0 STALE(-117); v4 stale: torn@11 dirty 11/2; v5 stale: torn@13 dirty 13/2<br>R v4: dirty 15/131072 1/2/1; v5: dirty 19/131072 1/2/1 |  |  |  |  |

| Edit | hand022 | hand145 |
|---|---|---|
| crc-bad | K torn@0 STALE(-117)<br>R dirty 2/0 1/2/1 | K torn@0 STALE(-117)<br>R dirty 2/0 1/2/1 |
| crc0 | K v4: dirty 2/0; v5: CRC(-117) in replay<br>R dirty 2/0 1/2/1 | K v4: dirty 2/0; v5: CRC(-117) in replay<br>R dirty 2/0 1/2/1 |
| cycle+1 | K rec: STALE(-117); stale: torn@0 STALE(-117)<br>R none 1/2/1 | K STALE(-117)<br>R none 1/2/1 |
| cycle0 | K zeroed clean<br>R v4: clean 0/0 0/0/0; v5: clean 0/0 1/4/0 |  |
| cycleM | K rec: STALE(-117); stale: torn@0 STALE(-117)<br>R none 1/2/1 | K STALE(-117)<br>R none 1/2/1 |
| data-cycle0 | K zeroed STALE(-117)<br>R clean 0/0 0/0/0 | K zeroed STALE(-117)<br>R clean 0/0 0/0/0 |
| data-cycle2 | K rec: dirty 2/0; stale: torn@0 STALE(-117)<br>R dirty 2/0 1/2/1 | K dirty 2/0<br>R dirty 2/0 1/2/1 |
| fmt0 | K rec: FMT(-5) in replay; stale: torn@0 STALE(-117)<br>R dirty 2/0 1/2/1 |  |
| fmt2 | K rec: FMT(-5) in replay; stale: torn@0 STALE(-117)<br>R dirty 2/0 1/2/1 |  |
| len+512 | K zeroed STALE(-117)<br>R clean 0/0 0/0/0 |  |
| len-over | K zeroed torn@0 STALE(-117)<br>R clean 0/0 0/0/0 |  |
| len0 | K zeroed torn@0 STALE(-117)<br>R clean 0/0 0/0/0 | K zeroed torn@0 STALE(-117)<br>R clean 0/0 0/0/0 |
| len1M | K zeroed torn@0 STALE(-117)<br>R clean 0/0 0/0/0 | K zeroed torn@0 STALE(-117)<br>R clean 0/0 0/0/0 |
| lsn-cycle2 | K rec: clean then HUNG; stale: torn@0 STALE(-117)<br>R dirty 2/0 1/2/1 | K clean then HUNG<br>R dirty 2/0 1/2/1 |
| magic0 | K zeroed clean<br>R v4: clean 0/0 0/0/0; v5: clean 0/0 1/4/0 | K zeroed clean<br>R v4: clean 0/0 0/0/0; v5: clean 0/0 1/4/0 |
| magicX | K NOHDR(-5)<br>R none 1/2/1 |  |
| ops+1 | K rec: dirty 2/0; stale: torn@0 STALE(-117)<br>R dirty 2/0 1/2/1 |  |
| ops0 | K rec: dirty 2/0; stale: torn@0 STALE(-117)<br>R dirty 2/0 1/2/1 |  |
| ops3-len46 | K OPS(-117) in replay<br>R dirty 2/0 1/2/1 |  |
| ops3 | K rec: dirty 2/0; stale: torn@0 STALE(-117)<br>R dirty 2/0 1/2/1 | K dirty 2/0<br>R dirty 2/0 1/2/1 |
| size0 | K torn@0 STALE(-117)<br>R clean 0/0 0/0/0 | K torn@0 STALE(-117)<br>R clean 0/0 0/0/0 |
| size1024 | K rec: dirty 2/0; stale: torn@0 STALE(-117)<br>R dirty 2/0 1/2/1 |  |
| size1M | K zeroed STALE(-117)<br>R clean 0/0 0/0/0 |  |
| size262656 | K zeroed STALE(-117)<br>R clean 0/0 0/0/0 | K zeroed STALE(-117)<br>R clean 0/0 0/0/0 |
| size32700 | K rec: dirty 2/0; stale: torn@0 STALE(-117)<br>R dirty 2/0 1/2/1 | K dirty 2/0<br>R dirty 2/0 1/2/1 |
| size64k | K zeroed STALE(-117)<br>R clean 0/0 0/0/0 |  |
| tail-beyond | K rec: tail>0 STALE(-117); stale: torn@0 TAIL(-5)<br>R dirty 2/200000 1/2/1 | K tail>0 STALE(-117)<br>R dirty 2/200000 1/2/1 |
| tail-cycle+1 | K rec: STALE(-117); stale: torn@0 clean<br>R dirty 2/0 1/2/1 |  |
| tail-farahead | K rec: tail>0 STALE(-117); stale: torn@0 TAIL(-5)<br>R dirty 2/100000 1/2/1 |  |
| tail100 | K rec: tail>0 STALE(-117); stale: torn@0 TAIL(-5)<br>R dirty 2/100 1/2/1 | K tail>0 STALE(-117)<br>R dirty 2/100 1/2/1 |
| unedited | K dirty 2/0<br>R dirty 2/0 1/2/1 | K dirty 2/0<br>R dirty 2/0 1/2/1 |
| uuid | K UUIDM(-117)<br>R dirty 2/0 1/2/1 |  |
| uuid0 | K rec: UUIDR(-5) in replay; stale: torn@0 STALE(-117)<br>R dirty 2/0 1/2/1 |  |
| uuidAA | K UUIDM(-117)<br>R dirty 2/0 1/2/1 | K UUIDM(-117)<br>R dirty 2/0 1/2/1 |
| version0 | K torn@0 STALE(-117)<br>R dirty 2/0 1/2/1 |  |
| version1 | K torn@0 STALE(-117)<br>R dirty 2/0 1/2/1 |  |
| version3 | K torn@0 STALE(-117)<br>R dirty 2/0 1/2/1 |  |
| zero-hdr | K zeroed clean<br>R v4: clean 0/0 0/0/0; v5: clean 0/0 1/4/0 |  |
| zero-rec | K zeroed clean<br>R v4: clean 0/0 0/0/0; v5: clean 0/0 1/4/0 |  |

Points the tables show:

- **Magic 0 is a cycle 0.** The first word of a block is the magic or the cycle stamp, so a zero `h_magicno` reads as a block that was never written. The head search ends there: on record 0 the log is "totally zeroed", on the first driver record the log is clean at 2/2 and all later records are dropped with no warning. Any other bad magic is not a cycle change and gives a different result (row `magicX`).
- **Repair exits 1/4/0 on v5 for a log that looks empty.** `run:hand022-v5-magic0-recompute`: "Maximum metadata LSN (0:0) is ahead of log (0:0). Would format log to cycle 3." v4 has no such check and exits 0/0/0.
- **A dirty log can look clean to repair.** Where the tables show `R clean`, repair does not exit 2, though the kernel may refuse the mount.
- **`R none` has two causes.** For `cycle+1`, `cycleM` and `magicX` on record 0 both tools fail to find the log: repair prints "zero_log: cannot find log head/tail", exits 1/2/1. For `size1024` and `len-over` on the tail record only `xfs_logprint` fails: it aborts with "malloc(): corrupted top size" (`run:ht-one-v5-first-size1024-recompute`), while repair finds the dirty log and prints its usual refusal.
- **`h_fs_uuid` on a clean v5 log: `xfs_repair -e` damages the filesystem.** The kernel refuses the edited image (UUIDM), repair exits 0/0/1. libxlog copies the log's uuid over the in-core `sb_uuid` and returns success (xfsprogs-dev:libxlog/util.c:70-88 header_check_uuid). After that repair, `run:uuid-fresh-v5-then-repaired` and `run:uuid-clean-v5-then-repaired`: "bad uuid ... for agf", repair 1/1/1, and the mount is refused with "Metadata corruption detected ... inode 0x81 dinode". v4 has no uuid in its blocks: 0/0/0 and it mounts afterwards.

## operation: messages of a clean and a recovering mount

Runs `run:ctl-*`: `mount -o rw`, `-o ro`, `-o ro,norecovery` on fresh, clean and dirty logs, v4 and v5. Every mount exits 0.

| Log | Option | Lines in dmesg | Result |
|---|---|---|---|
| clean | rw or ro | "Mounting V5 Filesystem <uuid>", "Ending clean mount" | `reads-as-valid` |
| dirty | rw or ro | "Mounting V5 Filesystem <uuid>", "Starting recovery (logdev: internal)", "Ending recovery (logdev: internal)" | `reads-as-valid` |
| any | ro,norecovery | "Mounting V5 filesystem <uuid> in no-recovery mode. Filesystem will be inconsistent." | the state before replay is read |

- A read-only mount without `norecovery` replays, with the same lines as a read-write one.
- v4 adds "Deprecated V4 format (crc=0) will not be supported after September 2030." at the first v4 mount of a boot, and "xfs filesystem being mounted at ... supports timestamps until 2038-01-19".
- Sources: linux:fs/xfs/xfs_log_recover.c:3501 xlog_recover ("Starting recovery"); linux:fs/xfs/xfs_log.c:718 and :721 ("Ending recovery", "Ending clean mount").

## operation: contents of the usual logs

Runs: `xfs_logprint -t`, `-d`, `-c` and a listing of every op, `run:base-*`.

- **Record 0** is the unmount record of mkfs at log block 0: `h_len` 512, one op, tid 0xb0c0d0d0, client 0xaa, flags 0x20, `h_crc` 0, `h_lsn` = `h_tail_lsn` = 1:0. The first driver record is at block 2 and carries tail 1:2.
- **Every checkpoint** is a START op (length 0), a 16-byte transaction header op, the items, a COMMIT op (length 0). `th_num_items` counts the regions of all items: 21 for 24 ops. `h_len` is rounded up to 512; the ops end earlier.
- **Clean unmount** adds two checkpoints with only the superblock buffer (5 ops, `h_len` 512, log covering), then the unmount record, whose `h_crc` is not 0. Blocks 19, 21, 23 (v5) and 15, 17, 19 (v4) in the clean base.
- **Inode numbers**: the first file is inode 130 on v5 (128 root, 129 metadir root) and 131 on v4 (129 and 130 are the rt bitmap and summary).

Items in order (`blkno` in 512-byte blocks):

| Checkpoint | v5 | v4 |
|---|---|---|
| `touch f` (one) | block 2, `h_len` 1536, 15 ops: INODE 128; BUF 2 (AGI), 32 (finobt), 24 (inobt); INODE 130 with the attribute fork (parent pointer) | 14 ops: INODE 128; BUF 2, 24, 0 (superblock); INODE 131, core only |
| `echo one >f1; sync`, record 1 | block 2, `h_len` 2048, 24 ops: INODE 128; BUF 2, 32, 24, 1 (AGF), 16 (cntbt), 8 (bnobt); INODE 130; BUF 40 (rmapbt) | block 2, `h_len` 2048, 21 ops: INODE 128; BUF 2, 24, 0, 1, 16, 8; INODE 131 |
| record 2 | block 7, `h_len` 2560, 24 ops | block 7, `h_len` 1536, 19 ops, no superblock |
| record 3 | block 13, 24 ops | block 11 |

What `xfs_logprint` prints:

```
-t   log tail: 2 head: 7 state: <DIRTY>
-d   0 HEADER Cycle 1 tail 1:000000 len 512 ops 1
     2 HEADER Cycle 1 tail 1:000002 len 2048 ops 24
-c   Oper (0): tid: b0c0d0d0 len: 8 clientid: LOG flags: UNMOUNT
```

After a mount `-d` also lists the empty headers ("Cycle 0 ... len 0 ops 0") that the mount writes ahead of the head (linux:fs/xfs/xfs_log_recover.c:1604 xlog_clear_stale_blocks).

## operation: online label change, then shutdown

`touch a; sync; xfs_io -c 'label -s ONLINE' <mnt>; xfs_io -x -c 'shutdown -f' <mnt>`, unmount. Head 8, tail 2; the label checkpoint is the record at block 6.

- **Before the mount** the superblock on disk already holds the label: `fname = "ONLINE"`, on v5 `lsn = 0x100000006`, the LSN of that record.
- **v5: replay skips the logged superblock.** With the logged copy edited to "LOGGED" (`run:lab-v5-logged-differs`) the label stays ONLINE after the mount. With `sb_lsn` also set to 0 (`run:lab-v5-logged-differs-lsn0`) it becomes LOGGED.
- **v4: replay always applies it** (`run:lab-v4-logged-differs`: LOGGED); v4 has no `sb_lsn`.
- All of them: two recovery notices, `reads-as-valid`; repair 1/2/1, `abort`.
- Reason: linux:fs/xfs/xfs_buf_item_recover.c:1082-1083 xlog_recover_buf_commit_pass2 skips a buffer whose LSN is not older than the record; :936-944 xlog_recover_get_buf_lsn reads `sb_lsn`, which is 0 on v4. The ioctl writes the superblock in place: linux:fs/xfs/libxfs/xfs_sb.c:1487-1489 (from the notes of the form "Superblock buffer of a grown volume in the log").

## operation: growfs, then shutdown

`touch a; sync`, `xfs_growfs -d <mnt>` after the file was extended from 512 MiB to 700 MiB, the shutdown. Head 8, tail 2.

- **Before the mount** the primary superblock is still old: dblocks 131072, agcount 4, `lsn` 0 on v5.
- **Replay applies the logged superblock**, v4 and v5: 179200 blocks, 6 AGs (linux:fs/xfs/xfs_buf_item_recover.c:734-758 xlog_recover_do_primary_sb_buffer). `reads-as-valid`.
- **`xfs_repair -n`**: exit 1, "would write modified primary superblock", "Cannot proceed further in no_modify mode" (xfsprogs-dev:repair/xfs_repair.c:1144).
- **`xfs_repair -e` exits 2, but it has already written the primary superblock**: "writing modified primary superblock" comes in phase 1 (xfsprogs-dev:repair/phase1.c:138-145), the dirty-log refusal in phase 2 (xfsprogs-dev:repair/phase2.c:72-81 zero_log). Afterwards: dblocks 179200, agcount 6, and icount, ifree and fdblocks all 0. The word is `abort`, but "nothing written" is false here.
- The `xfs_repair -n` after that dies with SIGFPE on v5 (`run:grow-v5-plain`, `run:grow-v5-repair-twice`: -8) and exits 1 on v4.

## operation: xfs_repair and a damaged file fork

Edits by `xfs_db write -d` with a valid inode or block CRC, on a file with 3 extents and one with a bmap btree, `-i nrext64=1` (default), `nrext64=0`, and v4. `forka` bases add an attribute fork in extents format. Mounting always succeeds. Repair is 1/4/0 in every run.

**Result.** xfs_repair prints "rebuilding inode N data fork" on every v5 image, but the rebuild fails in the default case and the file is removed.

| Base | What happens | Result |
|---|---|---|
| nrext64=1, no attribute extents (the default) | "rebuilding", the same bad fork is met again, inode cleared, directory entry junked | `fix-discards-data` |
| nrext64=0, no attribute extents | "data fork rebuild failed, error 117, clearing" | `fix-discards-data` |
| nrext64=0, attribute fork in extents, data fork damaged | rebuilt: 3 extents, size 20480, nblocks 4 | `fix-no-loss` |
| nrext64=0, attribute fork in extents, attribute fork damaged | rebuilt: 1 extent | `fix-no-loss` |
| nrext64=1, attribute fork in extents, data fork damaged | error 117, inode cleared | `fix-discards-data` |
| nrext64=1, attribute fork in extents, attribute fork damaged | "clearing inode 130 attributes"; the data stays | `fix-discards-data` |
| v4 | error 95 (no rmapbt), inode cleared | `fix-discards-data` |

This holds for a start block outside the filesystem, records out of order, one block used twice, an extent count of 100, and in the btree: `numrecs` 0, a wrong level, a wrong child pointer, a wrong leaf magic.

Two edits do not reach the rebuild:

- Extent count 1 instead of 3 (extents format): "correcting nblocks ... was 3 - counted 1". The other extents are lost while the size stays 20480: `fix-discards-data`.
- Extent count 50 instead of 112 (btree format): "correcting nextents for inode N, was 50 - counted 112". All data stays: `fix-no-loss`.

Reasons:

- xfsprogs-dev:repair/dinode.c:2509-2527 calls rebuild_bmap for a bad fork; the fork is then checked again.
- nrext64=1: rebuild_bmap tests `di_nextents` at offset 76 (xfsprogs-dev:repair/bmap_repair.c:761-762). With large counters that offset holds `di_big_anextents` (linux:fs/xfs/libxfs/xfs_format.h:937, :943). It is 0 without attribute extents, so the function returns success and has done nothing.
- nrext64=0: it sets the extent count to 0 and loads the inode, and the inode verifier refuses 0 extents with a non-zero block count (xfsprogs-dev:libxfs/xfs_inode_buf.c:790-791). An attribute fork in extents avoids that test.
- v4: xfsprogs-dev:repair/bmap_repair.c:640-641, EOPNOTSUPP without rmapbt.

The kernel on the same images:

| Edit | Reading the file |
|---|---|
| bad start block, extent count 100, btree `numrecs` 0 | EUCLEAN at stat ("Structure needs cleaning"): `error-on-access` |
| btree: extent count 50, leaf magic, level, child pointer | EIO on read ("Corrupt bmapbt pointer at level 1 index 0" for the pointer): `error-on-access` |
| extent count 1, records out of order, one block twice | reads with other content, no message: `not-detected` |

## operation: orphan inodes at mount

Edit (`run:orph-clean-*`, `run:orph-remount-*`): a file's link count set to 0, its directory entry removed, its inode put on its `agi_unlinked` bucket.

| Log | Mount | After it | Repair |
|---|---|---|---|
| clean, rw or ro | "Ending clean mount" | the bucket still names the inode: not processed | 1/4/0, moved to lost+found |
| dirty, rw or ro | the two recovery notices | the bucket is empty, the inode free | 1/2/1 |

- In the state the driver leaves (file open, unlinked, `shutdown -f`; `run:orph-writer-*`) the disk shows no orphan before the mount: the bucket is only in the log. After the mount the inode is free.
- Reason: linux:fs/xfs/xfs_log.c:699-700 calls xlog_recover_finish only if recovery was needed; the buckets are walked there (linux:fs/xfs/xfs_log_recover.c:3554).

## operation: leftover CoW extents at mount

Full edit (`cow-*-full`): a refcount record with `cowflag` 1, an rmap record with owner -9, the block taken out of the free space.

| Log | Edit | Mount | Repair |
|---|---|---|---|
| clean | full | mounts, record stays | "leftover CoW extent (0/32) len 1", 1/4/0 |
| dirty, rw or ro | full | two recovery notices, extent freed | 1/2/1 |
| clean | refcount record only (the form "record of an unfinished copy-on-write") | mounts, record stays: `reads-as-valid` | "extent (0/32) len 1 claimed, state is 2", 1/4/0 |
| dirty | refcount record only | `refuses`, mount exit 32: "Internal error ... xfs_rmap.c", "Failed to recover leftover CoW staging extents, err -117" | 1/2/1 |

- The writer-made state (`run:cow-writer`) is only in the log before the mount and gone after it.
- Reason: linux:fs/xfs/xfs_log_recover.c:3556-3563, inside xlog_recover_finish, so only after recovery, and also on a read-only mount. The refusal: linux:fs/xfs/libxfs/xfs_rmap.c:765 xfs_rmap_unmap finds no staging rmap.

## operation: intent and done items in one checkpoint

| Run | Workload, then `shutdown -f` | Intent items in the log |
|---|---|---|
| `run:int-same` | f and h with a 300-byte xattr, `sync`, `ln f g; rm h`, `setfattr` and `ln` on a shortform file, `setfattr` of a second big value | none; only BUF and INODE items (36 and 31 ops) |
| `run:int-short` | links and a small xattr on shortform forks | none (36 and 17 ops) |
| `run:int-forced` | 400 times `ln f g$i; ln h k$i`, then 200 `rm`, while another process calls `fsync` in a loop | one ATTRI and its ATTRD |

- **An intent whose done item is in the same checkpoint is not written.** No other base (clean, dirty, fork, growfs, orphan, CoW) holds an intent either. linux:fs/xfs/xfs_log_cil.c:1770-1800 xlog_cil_process_intents; :1303-1323 skips such items at the push.
- **A log force between them writes both**: ATTRI in record 149 (block 3767, op 21, 40-byte format, 3 regions, op 4 = PPTR_SET), ATTRD in record 150 (block 3794, 16 bytes). It hit once in about 1000 changes: a timing route.
- **A shortform attribute change logs no intent**: linux:fs/xfs/libxfs/xfs_attr.c:1043-1073 xfs_attr_setname, xfs_attr_removename.
- `int-same` contains the steps of the form "dirty log with finished parent pointer intents". That build therefore leaves no ATTRI in the log.

## operation: replay of an unfinished ATTRI

The log of `int-forced`, zeroed from the record with the ATTRD (block 3794) on; head 3794, tail 2.

| Run | Mount | After it |
|---|---|---|
| `run:int-forced-uncut` | rw | f 401 links and 401 parent pointers, h 201 and 201 |
| `run:int-forced-cut` | rw | f 147 and 147, h 147 and 147: the pointer of the open intent was added |
| `run:int-forced-cut-ro` | ro | the same link counts; pointers not counted |
| `run:int-forced-cut-bit` | rw, with `sb_features_log_incompat` bit 0 set | the same; the bit is 0 afterwards |

- All print only the two recovery notices: `reads-as-valid`. There is no "experimental" or other warning. The state of XFS-VAL-LOG-004 is the last row.
- Repair 1/2/1. `-n` on the image with the bit: "would sync log incompat feature in AG n super, 0x1 != 0x0".

## base: the form "Small dirty log with one record"

`touch f`, `xfs_io -x -c 'shutdown -f'`. Built as written (`run:p-r-log119`). One checkpoint, record at block 2, `h_len` 1536, 15 ops. Head 6, **tail 2**, not block 0. Two recovery notices: `reads-as-valid`; repair 1/2/1.

## base: the form "Smallest hand-made transaction with an empty quotaoff item"

Record 0 rewritten, `h_len` 84, 4 ops (`run:r145-v5`, `run:r145-v4`). It replays; head 2, tail 0; repair 1/2/1.

| Op | Offset in the record data | Content |
|---|---|---|
| 0 START | 0 (image 268464640 v5, 268452352 v4) | length 0 |
| 1 transaction header | 12, its data at 24 | 16 bytes |
| 2 QUOTAOFF | 40, its data at 52 | 20 bytes |
| 3 COMMIT | 72 | length 0 |

- `h_num_logops` 0, 1, 2, 3 or 5 instead of 4: all replay, exit 0, only the notices.
- An op with the UNMOUNT flag among them: "Unmount LR" twice, then it mounts: `warn-continue`.
- `h_crc` 0: v4 replays; v5 refuses (-117).

## base: XFS-VAL-LOG-004

Built from `int-forced` as in "replay of an unfinished ATTRI", because the base of the record (the form "dirty log with finished parent pointer intents") holds no ATTRI.

## base: the form "record of an unfinished copy-on-write"

Built as written; see "leftover CoW extents at mount".

## base: the form "Empty shortform directory"

A fresh image, read by `xfs_db` before its first mount (`run:dir001-v5`, `run:dir001-v4`).

- **v5 root, inode 128**: format local, size 6, `u3.sfdir3.hdr.count` 0, `i8count` 0, parent 128. It also has a shortform attribute fork (`forkoff` 37) with `xfs:autofsck` = "repair".
- **v5 metadir root, inode 129**: not empty; size 22, 3 links.
- **v4 root, inode 128**: inode version 2, `forkoff` 0, `u.sfdir3...`, parent 128. Inode 129 is the rt bitmap.
- Both mount cleanly; repair 0/0/0.

## base: a v5 volume as linux v3.10 wrote it

Made with `mkfs.xfs -m crc=1` of xfsprogs at commit 906b762f, then mounted read-write on linux v3.10 (runs of 2026-12-22, driver v7.3, xfs_repair 7.3.0).

- **Who writes it.** v3.10 raises `di_flushiter` (30:2) each time it flushes an inode, v3 inodes included (`linux:fs/xfs/xfs_inode.c:2894@v3.10`). v3.11 does so only for `di_version < 3`. So v3.10, the first v5 kernel, is the only release that wrote it. In a v3 inode those bytes are the end of `di_v3_pad` (24:8).
- **Image after clean unmounts.** The root, directories and files have values 1 to 3 there. The bitmap and summary inodes 65 and 66, never flushed, have 0.
- **Who refuses it.** v5.17 mounts the volume and reads everything. v7.3 does not mount it, `ro` or `rw`: "Metadata corruption detected at xfs_dinode_verify, inode 0x40", "Failed to read root inode 0x40, error 117". The test `di_v3_pad != 0` is absent in v5.18 and present from v5.19 (`linux:fs/xfs/libxfs/xfs_inode_buf.c:448@v5.19`).
- **Dirty log.** v7.3 stops in replay: "Bad log dinode di_v3_pad at line 246 of file fs/xfs/xfs_inode_item_recover.c", mount fails with 117, also `ro`. v5.17 replays it. `xfs_repair -n` exits 1, `-e` exits 2 (asks for a mount first).
- **First mount only, then shutdown.** 200 files made in the first mount after mkfs, then `shutdown -f`: v7.3 replays and mounts, all 200 files are there, `xfs_repair -n` exits 0. The logged counters are still 0, because no logged inode had been flushed before.
- **xfs_repair 7.3.0 on the clean image** (`-e`, exit 4): "fixing bad v3_pad." per inode, but also "cleared root inode 64" and "reinitializing root directory". The names of the root directory are lost; its files and directories end in `lost+found` under their inode numbers, contents intact.
- **The same pad edit on one inode of a current image** (value 1, CRC recomputed): in `/f` or `/d` that inode gives EUCLEAN, the rest reads, and after `-e` (exit 4) the view is as before the edit. In the root the mount fails and `-e` empties the root into `lost+found`.
- **With the pads zeroed** (field edit on all such inodes, CRC recomputed) the volume is `reads-as-valid` on v7.3 and clean for `xfs_repair -n`.
- **Route to a v5 volume without ftype that v7.3 reads:** the same mkfs, then mounted read-write on v7.3 (or v5.17) itself. It creates entries without the type byte (root of 33 bytes for the names d, big, f1), leaves the pads 0, reads everything back, and `xfs_repair -n` and `-e` exit 0. No v3.10 mount is needed. mkfs with `-p PROTO` and no mount works too.
- A second build of the image by Phase 2 gave the same refusal and repair messages; there too `xfs_repair -e` moved the root's directories to `lost+found`.

## base: a v5 volume without the ftype feature, written by linux v3.13 to v5.4

Same mkfs (`features_incompat` 0), a root with `d`, `big` and `f1`, `big` with 60 files, written on five kernels (runs of 2026-12-22).

- **Cause.** v3.13 to v5.4 choose the directory format with `xfs_dir_get_ops`: every volume with CRCs gets `xfs_dir3_ops`, whose entries have the type byte, without a look at the feature bit (`linux:fs/xfs/xfs_da_format.c:888@v3.13`, `linux:fs/xfs/libxfs/xfs_da_format.c:889@v4.1`, `linux:fs/xfs/libxfs/xfs_da_format.c:869@v5.4`). v3.12 and v5.5 and later go by the bit (`linux:fs/xfs/xfs_dir2_format.h:203@v3.12`, `linux:fs/xfs/libxfs/xfs_dir2_sf.c:51@v5.5`); v3.10 and v3.11 know no type byte.
- **Image.** Written by v4.1 or v5.0 the root fork has 36 bytes: `60 64 02 00 00 00 43` is "d", type 2, inode 0x43. Written by v3.10, v5.17 or v7.3 it has 33 bytes, without the types. The superblock is the same in both: `sb_features_incompat` 0. Nothing on disk announces the difference.
- **Readers.** v5.17 and v7.3 do not mount the v4.1 and v5.0 volumes: the root fails `xfs_dir2_sf_verify`, error 117. v4.1 reads them in full. The other way round, v4.1 mounts the volumes without type bytes but shows garbage names and EUCLEAN.
- **xfs_repair 7.3.0** on the typed volume: "entry "d" in shortform directory 64 references invalid inode 33554432"; `-n` exits 1; `-e` exits 4 and removes the root's entries. The names are lost, what can be reached goes to `lost+found`.
- **Control.** The same steps on v4.1 with a volume of mkfs.xfs 3.2.4, which sets the ftype bit, read in full on v7.3. So the cause is the missing bit, not the kernel build.
- **How common.** Only a volume without the bit is affected, and no released mkfs.xfs made one with CRCs: the bit is set from v3.2.0-alpha1 on. It takes an mkfs from git of 2013.
- `unobserved`: block, leaf and node directories of such a volume on their own; the root fails first.

## operation: xfs_db field names

Printed by `p` on the default v5 image (`run:base-names`, `run:base-cow-clean`), except the two lists marked as source.

| Structure | Reached by | Names |
|---|---|---|
| AGF | `agf 0` | magicnum versionnum seqno length bnoroot cntroot rmaproot refcntroot bnolevel cntlevel rmaplevel refcntlevel rmapblocks refcntblocks flfirst fllast flcount freeblks longest btreeblks uuid lsn crc (list from xfsprogs-dev:db/agf.c:33 agf_flds) |
| AGI | `agi 0` | magicnum versionnum seqno length count root level freecount newino dirino unlinked uuid crc pad32 lsn free_root free_level ino_blocks fino_blocks (list from xfsprogs-dev:db/agi.c:32 agi_flds) |
| AG btree header, v5 | `addr <root>` | magic level numrecs leftsib rightsib bno lsn uuid owner crc |
| bnobt, cntbt record | `addr bnoroot`, `addr cntroot` | startblock blockcount |
| rmapbt record | `addr rmaproot` | startblock blockcount owner offset extentflag attrfork bmbtblock |
| refcountbt record | `addr refcntroot` | startblock blockcount refcount cowflag |
| inobt, finobt record | `agi 0`, `addr root` or `addr free_root` | startino holemask count freecount free |
| bmap btree root in the inode | `inode N` | u3.bmbt.level, numrecs, keys, ptrs (v4: u.bmbt) |

- `bno` is the 512-byte block address, not the AG block: bnobt 8, inobt 24, rmapbt 40.
- The CoW bit of a refcount record is its own field `cowflag`; `startblock` is shown without it.
- AG 0 of a default v5 image, in 4096-byte blocks: bnobt 1, cntbt 2, inobt 3, finobt 4, rmapbt 5, refcountbt 6.
- Its rmap records: [0,1,-3], [1,2,-5], [3,2,-6], [5,1,-5], [6,1,-8], [7,6,-5], [16,8,-7].

## check: Where run and source reading differ

Compared row by row with `catalog/xfs/traces/log-head-tail.md`, which was read from the source and modelled, not run. The run wins. Cells not listed agree, or one side has no value for them.

| # | Edit | log-head-tail.md | Run | Reason |
|---|---|---|---|---|
| 1 | `h_lsn` past the head (+7), CRC recomputed, v5 | no effect | refuses in replay, "ahead of current LSN"; v4 replays | the replayed blocks get the edited LSN and the v5 verifiers compare it with the head: linux:fs/xfs/xfs_log.c:3467 xfs_log_check_lsn |
| 2 | `h_lsn` with cycle 2 on hand022 and hand145, v4 and v5 | no effect | the mount succeeds; **the unmount hangs** (state D, xlog_grant_head_wait) | derived: linux:fs/xfs/xfs_log_recover.c:1216 takes the AIL head from `h_lsn`; one cycle ahead of the tail means no free log space (linux:fs/xfs/xfs_trans_ail.c:765-770, linux:fs/xfs/xfs_log.c:136) |
| 3 | `h_tail_lsn` + 1, inside the only driver record | UNINIT (the read of an uninitialised value) | rec TAIL(-117), stale torn@2 clean | no header at the tail block: linux:fs/xfs/xfs_log_recover.c:935 xlog_verify_tail |
| 4 | clean log, `h_magicno` 0 in the first driver record, v5 | clean at 2/2 | LSN(-22); repair 1/4/0. v4 as the model | `sb_lsn` holds the LSN of the covering checkpoint, past block 2 |
| 5 | clean log, the record before the unmount record (magic 0, cycle 0, data cycle 0), v5 | LSN | dirty 21/13, replays | that record is the last covering checkpoint: the head found is not behind `sb_lsn` |
| 6 | `h_tail_lsn` far ahead (100000), one driver record | "tail past head" (1000): torn@4092, TAIL | tail>0, then STALE(-117) | another value, not a contradiction: this tail lies beyond the 4096 headers the mount cleared, so the result depends on the distance |
| 7 | `h_num_logops` one too high on hand022 and hand145 | OPS | replays | their ops end exactly at `h_len`, and the loop stops at the end of the data (linux:fs/xfs/xfs_log_recover.c:2500). In driver records padding follows, and OPS is right. With `h_len` 46 as well: refuses, "op header overrun" |
| 8 | `h_tail_lsn` block 0 | no row | v4 replays from block 0; v5 CRC(-117) | the mkfs record at block 0 has `h_crc` 0 |
| 9 | `h_size` 1024 or `h_len` too large on the tail record of a dirty log | repair unedited, which stands for libxlog | repair as the model; `xfs_logprint` aborts, "malloc(): corrupted top size" | derived: the tool sizes its buffer from the edited header; not traced |
| 10 | `h_fs_uuid` on a clean v5 log, repair | goes on | `-e` exits 0 but the image is inconsistent afterwards (-n exit 1, mount refused) | xfsprogs-dev:libxlog/util.c:86 header_check_uuid |

## check: open

- `unobserved`: XFS-VAL-LOG-004 through the exact steps of the form "dirty log with finished parent pointer intents". Those steps leave no ATTRI, so another base was used.
- `unobserved`: a log force between an EFI, RUI, CUI, BUI or XMI and its done item. Only the ATTRI pair was made.
- `unobserved`: every header edit on a wrapped log (base XFS-VAL-LOG-009) and on records with an extended header (base XFS-VAL-LOG-013).
- `unobserved`: the empty cells of the head and tail tables.
- `unobserved`: the cause of the hang in difference 2; the reading fits, no run separates it from another.
- `unobserved`: the line in `xfs_logprint` that overruns its buffer (difference 9).
- `unobserved`: a stale CRC, a wrong owner and a wrong sibling pointer in a bmap btree block, and realtime forks, under the fork rebuild.
- `unobserved`: parent pointers after the read-only replay of an unfinished ATTRI.
- In the `ctl-*` runs `xfs_logprint` exits 1 ("Log inconsistent or not a log"). That was an early way of calling it; the later runs of the same bases print head and tail.

## operation: mount messages that are routine

Runs of 2026-12-22 on v7.3. The reader logs these for sound volumes too, so on their own they leave a case `reads-as-valid`:

- every v4 volume, first mount of a boot: "Deprecated V4 format (crc=0) will not be supported after September 2030.", and "supports timestamps until 2038-01-19" without bigtime. Same with log version 1.
- `ascii-ci=1`: "Deprecated ASCII case-insensitivity feature (ascii-ci=1) will not be supported after September 2030."
- first mount with a quota option: "Quotacheck needed: Please wait." and "Quotacheck: Done."
- a volume with quota flags (v4, `sb_qflags` 0x70 or 0x38) mounted without a quota option: "resetting quota flags". With the matching option nothing is logged and no quotacheck runs.
- a dirty log: "Starting recovery" and "Ending recovery".

Messages about the form, so `warn-continue`: "Superblock has unknown compatible features (0x1) enabled." (`xfs_repair` 7.3.0 stops on that volume with exit 1, with and without `-n`), and "correcting sb_features alignment problem" (`sb_bad_features2` 0 beside a non-zero `sb_features2`; `xfs_repair` exits 0 and reports nothing).
