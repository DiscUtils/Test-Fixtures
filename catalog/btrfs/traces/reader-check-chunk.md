# Trace: `btrfs check` on chunks, devices and the device set

Sources: btrfs-progs v7.3 (`P:`). Read from source, nothing run. "Inferred" marks a consequence that follows from the cited lines but
that no run confirmed. Original (default) check mode only; `--mode=lowmem` is not traced. The phase named here is
`[3/8] checking extents`, which holds every chunk and device check.

Exit status: `err` is OR-ed per phase and returned. The closing line is `found N bytes used, error(s) found` or `no error found`
(P:check/main.c:11360 cmd_check; pre-flight (b)). A run that ends before that line is "aborted".

## check: open, device scan and the device set

- The given device is scanned first (`check_mounted`). Other devices are scanned only when its super `num_devices != 1`
  (P:common/open-utils.c:67-77 check_mounted_where; P:kernel-shared/disk-io.c:1465-1476 btrfs_scan_fs_devices). The scan goes over
  block devices that blkid reports as btrfs (P:common/device-scan.c:444-500 btrfs_scan_devices). So the members of a set made of
  plain image files are not found unless they are attached as block devices (inferred). Editing `num_devices` to 1 on a multi-device
  set makes the others look missing (inferred).
- The super used is the one of the **given** device, not of the newest member: `check` does not set `OPEN_CTREE_USE_LATEST_BDEV`
  (P:check/main.c:10793-10795 cmd_check; P:kernel-shared/disk-io.c:1615-1627 __open_ctree_fd). A stale member given on the command
  line makes the check start from its older roots.
- Two paths with the same fsid, devid and device UUID: the lower generation is refused (`adding device ... gen ... but found an
  existing device ...`, then `cannot scan`, and the scan goes on). A higher or equal generation replaces the path
  (P:kernel-shared/volumes.c:488-620 device_list_add; P:common/device-scan.c:486-495).
- Super refusals that stop the open: `number of devices is 0`, `system chunk array too big` / `too small`, followed by
  `superblock checksum matches but it has invalid members` (P:kernel-shared/disk-io.c:1920-1962 btrfs_check_super).
  `BTRFS_SUPER_FLAG_CHANGING_FSID` gives `Filesystem UUID change in progress` (disk-io.c:1634-1638).
- The open ends with `cannot open file system` (no "found" line) when `open_ctree` returns NULL (P:check/main.c:11002-11008).
- `--repair` only: a reloc tree, or a dev replace item in state STARTED or SUSPENDED, gives `please finish/cancel the running
  replace/balance` and ends the run before any check (P:check/main.c:11010-11022; P:common/clear-cache.c:180-217
  has_running_replace_or_balance).
- After the open: an unreadable tree, device or chunk root gives `critical root X corrupted` (P:check/main.c:10710-10727
  check_early_critical_roots).

## check: system chunk array and chunk tree open

- Order: system chunk array, then chunk root, then chunk tree (device items before chunk items)
  (P:kernel-shared/disk-io.c:1480-1543 btrfs_setup_chunk_tree_and_device_map; P:kernel-shared/volumes.c:2778 btrfs_read_chunk_tree).
- System array errors: `invalid number of stripes`, `unexpected item type`, `sys_array too short`; all stop the open
  (volumes.c:2687-2776 btrfs_read_sys_array).
- Each chunk, from the array or the tree, goes through `btrfs_check_chunk_valid`; a failure prints `corrupt superblock syschunk array`
  or `corrupt leaf ... chunk_start=...` plus `Superblock|Metadata checksums match, but it has an invalid chunk`, and the open
  fails, with or without `--repair` (volumes.c:2510-2534 read_one_chunk; P:kernel-shared/tree-checker.c:793-1017).
  Conditions: `num_stripes` 0 or below `ncopies`, or equal to `nparity`; logical or length unaligned, length 0, overflowing or too
  large; chunk `sector_size` not the super's; `stripe_len` not 64 KiB; unknown type bits; two profile bits; no type bit; SYSTEM
  mixed with DATA or METADATA; DATA|METADATA without MIXED_GROUPS; stripe count wrong for the profile (RAID1 2, C3 3, C4 4, DUP 2,
  single 1, RAID5 >= 2, RAID6 >= 3, RAID10 `sub_stripes` 2) (tree-checker.c:826-1017 valid_stripe_count, btrfs_check_chunk_valid).
- A second chunk that starts inside an already mapped range is silently not mapped (volumes.c:2536-2541 read_one_chunk).
- Unreadable chunk root: `cannot read chunk root`, open fails (disk-io.c:1521-1531). `--chunk-root BYTENR` names another block.
- The per-item leaf checkers (chunk item size, device item, dev extent item, block group item) are **off** in `btrfs check`:
  it sets `OPEN_CTREE_SKIP_LEAF_ITEM_CHECKS` (P:check/main.c:10795; tree-checker.c:1839-1840). So a `devid` differing from the key,
  `bytes_used > total_bytes` in the leaf checker, or a bad dev extent `chunk_tree` field are not rejected at read time.
  `bytes_used > total_bytes` is still found later (see check: device items).

## check: device tree and block groups at open

- Device tree root unreadable: `Couldn't setup device tree`. Without `--repair` the open fails. With `--repair` (partial open) the
  open goes on and then stops at `critical root dev_root` or earlier (disk-io.c:1295-1306 btrfs_setup_all_roots).
- Block group items are read at open. An item whose start no chunk covers gives -ENOENT, which is ignored: that group is just not
  cached (P:kernel-shared/extent-tree.c:2757-2763 read_one_block_group, 2928-2930 read_block_groups_from_root). Other errors:
  `failed to read block groups` stops the open, or warns with `--repair` (disk-io.c:1347-1361).

## check: tree block reads over copies

- Mirrors 1..n are tried until header checks, checksum and parent generation pass. n = stripes for DUP and RAID1*, `sub_stripes` for
  RAID10, 2 for RAID5, 3 for RAID6, 1 otherwise (disk-io.c:353-433 btrfs_read_extent_buffer; volumes.c:1832-1868 btrfs_num_copies).
- A bad copy next to a good one prints `checksum verify failed` / `bad tree block` / `parent transid verify failed`
  (disk-io.c:140, 206, 288) and does not set `err`. `--repair` does not rewrite the bad copy on account of it (inferred: nothing
  records it).
- Header `bytenr`, level, `nritems` or fsid wrong on every copy: the read fails (disk-io.c:79-127 check_tree_block).
- Every copy has the wrong generation: `check` sets `ALLOW_TRANSID_MISMATCH`, so the best copy is taken, queued in `recow_ebs`, and
  the run ends with `transid errors in file system`, exit 1 (disk-io.c:373-377, 409-431; P:check/main.c:11355 cmd_check).
  `--repair` rewrites those blocks.
- A stale mirror beside a current one: the current copy is used and only the message appears, exit 0 (inferred).

## check: device extents (dev tree walk)

`check_dev_extents` (P:check/main.c:9284-9369). Each ends phase 3 at once, `err` set, exit 1; no chunk, extent, block group or device
check runs after it, and `--repair` changes nothing:
- `failed to find device with devid N` (dev extent for an unknown devid);
- `dev extent devid N physical offset X overlap with previous dev extent end Y`;
- `dev extent devid N physical offset X len L is beyond device boundary T` (T = dev item `total_bytes`).
Followed by `errors found in extent allocation tree or chunk allocation` (P:check/main.c:11204-11208).

## check: chunk against dev extent and block group

`check_chunks` / `check_chunk_refs` (P:check/main.c:8546-8731).

| Inconsistency | Message | Status from `check_chunks` |
|---|---|---|
| no block group item at the chunk's range | `Chunk[...] ... is not found in block group` | chunk: none (returns 1, not stored) |
| block group start, length or flags differ from the chunk | `Chunk[...] ... mismatch with block group[...]` | error (-1) |
| a stripe has no dev extent | `stripe[d, o] is not found in dev extent` | error (-1) |
| dev extent devid, offset, chunk_offset or length differs | `mismatch dev extent[...]` | error (-1) |
| block group item with no chunk | `Block group[...] didn't find the relative chunk.` | 1 |
| dev extent with no chunk | `Device extent[...] didn't find the relative chunk.` | 1; `--repair` deletes it (`btrfs_remove_dev_extent`) and it then counts 0 |
| chunk not aligned to 64 KiB | warning `is not fully aligned` | none (error only with env `BTRFS_DEBUG_STRICT_CHUNK_ALIGNMENT`) |

The chunk record itself is dropped with `chunk(...) is not valid, ignore it` when `btrfs_check_chunk_valid` fails
(P:check/main.c:5518-5548 process_chunk_item); the open refuses such a chunk first.

**The status of `check_chunks` can be lost** (inferred from the control flow, confirm by a run): it is kept in `err`, `ret` is then
overwritten by `check_extent_refs`, `check_block_groups` and `check_devices`, and `err` is returned only `if (ret && err)`
(P:check/main.c:9475-9500 check_chunks_and_extents). So when the later three checks pass, the messages above are printed and the
phase still returns 0: exit 0 unless another phase fails. In practice:
- a missing, extra or differing dev extent also upsets the per-device byte sum, so `check_devices` fails and the run exits 1;
- a chunk/block group **flags** mismatch alone is expected to print its message and exit 0;
- a missing block group item usually fails `check_block_groups` (`super bytes used ... mismatches`) or the extent refs
  (unobserved which).

`--repair` has no fix for a chunk/block group or chunk/dev extent mismatch; only the orphan dev extent removal above.

## check: block group usage

`check_block_groups` (P:check/main.c:9003-9056): `block group [s l] used X but extent items used Y` and `super bytes used X
mismatches actual used Y`, exit 1. `--repair`: `btrfs_fix_block_accounting`, then the whole pass restarts (-EAGAIN), so run 3 is
expected clean. A failed extent ref repair prints `failed to repair damaged filesystem, aborting` and calls `exit(1)` with no
"found" line: aborted (P:check/main.c:8306 check_extent_refs, label `repair_abort`).

## check: device items

`check_devices`, `check_device_used` (P:check/main.c:8733-8905); `process_device_item` (5551-5610).

| Inconsistency | Message | exit | `--repair` |
|---|---|---|---|
| `bytes_used > total_bytes` | `device N has incorrect used bytes` | 1 | no fix (returns before the repair) |
| sum of the device's dev extent lengths != `bytes_used` | `Dev extent's total-byte(X) is not equal to byte-used(Y)` | 1 | rewrites the dev item and supers (P:check/mode-common.c:1150 repair_dev_item_bytes_used); run 3 clean expected |
| image/device shorter than `total_bytes` | `block device size is smaller than total_bytes in device item` | 1 | no fix: the size fixer runs only when phase 3 passed (main.c:9548) |
| dev extent whose devid has no device item | `Device extent[...] didn't find its device.` | 1 (but `check_dev_extents` hits first if the devid is unknown) | no |
| `total_bytes` not sector aligned | warning `unaligned total_bytes detected` | 0 | rounded down (volumes.c:3248 btrfs_fix_device_size) |
| super `dev_item` total_bytes / bytes_used differs from the tree item (only the device that is the super's) | warning `device N's total_bytes was ...` | 0 (deliberately not an error) | not for itself |

Also in phase 3, after it passes:
- super `num_devices` != number of device items: `super num devices mismatch, have X expect Y`, exit 1; `--repair` writes all
  supers, `Successfully reset super num devices` (P:check/mode-common.c:1639-1674 check_and_repair_super_num_devs).
- After phase 3, super `total_bytes` < sum of device `total_bytes`: `super total bytes ... smaller than real device(s) size`,
  exit 1; larger or unaligned: warning only, exit 0 (P:check/main.c:8784-8826 is_super_size_valid, 11211).
- `--repair` with phase 3 clean runs `btrfs_fix_device_and_super_size`: rewrites unaligned or oversized `total_bytes` and the super
  total (volumes.c:3190-3361).

## check: missing device

No degraded option and no refusal: `check` opens an incomplete set (inferred; this answers the pre-flight open point, confirm by a
run).
- A device item whose devid was not scanned becomes a placeholder with `fd = -1` (volumes.c:2638-2685 read_one_dev). A stripe of
  a system chunk on it prints `warning, device N is missing` (volumes.c:2557-2575 read_one_chunk, via the system array). No check
  counts missing devices against the profile's tolerance.
- Chunk, dev extent and device checks use only metadata, so they pass for a healthy set with one member left out.
- Metadata: a read from the missing device fails (`fd <= 0` gives -EIO, P:kernel-shared/extent_io.c:470-475 read_data_from_disk)
  and the next mirror is tried. No surviving copy (single, RAID0, two missing in RAID1): the block is unreadable, giving
  `cannot read chunk root`, `cannot open file system` or a phase error, depending on the block (inferred).
- Expected for a healthy redundant set with one device missing: run 1 without `--check-data-csum` exits 0 (inferred).
- A writable open skips missing devices when writing supers (disk-io.c:2247-2281 write_all_supers). Tree block writes to a chunk
  with a stripe on the missing device fail with -EIO (P:kernel-shared/extent_io.c:540-560 write_data_to_disk).
- `--repair`, when phase 3 is otherwise clean, fails in the size fixer: `devid N is missing or not writeable`, `fixing device size
  needs all device(s) to be present and writeable`; so phase 3 errors and run 2 exits 1 (volumes.c:3311-3340
  btrfs_fix_device_and_super_size; P:check/main.c:9547-9556).
- Missing seed device of a sprout: the open goes on with an empty seed set; its chunks are unreadable
  (volumes.c:2607-2636 open_seed_devices, inferred). `--repair` on any seeded set with phase 3 clean fails: `fixing device size with
  seed device is not supported yet` (volumes.c:3319-3322).

## check: data checksums over copies (`--check-data-csum`)

- Without the option only csum items are checked (`[6/8] checking only csums items`). With it, for each csum item every mirror
  1..n is read; each bad sector prints `mirror M bytenr B csum X expected csum Y`, then `errors found in csum tree`, exit 1, even
  when another copy is good (P:check/main.c:5943-6030 check_extent_csums, 11264-11272). Skipped for metadata dumps. Data without
  csums is not read. `--repair` never rewrites data, so run 3 reports it again (problem left).
- RAID5 / RAID6: mirror 1 reads the data stripe; mirror >= 2 reads the full stripe and **rebuilds** the data stripe from parity
  (P:kernel-shared/extent_io.c:320-424 read_raid56, 453-465). So a wrong or stale parity is expected to show as a `mirror 2`
  mismatch on healthy data (inferred). On RAID6 the rebuild that assumes only one bad stripe uses Q, and mirror 3 runs the same
  code as mirror 2.
- **A read error stops the data verification silently.** A negative return from `check_extent_csums` breaks out of the csum walk,
  and `check_csum_root` returns only the mismatch count, so nothing is reported and the rest of the data is not verified
  (P:check/main.c:6162-6281 check_csum_root). A mismatch already printed for the same item is not counted either. Inferred cases:
  - a RAID1/RAID10 (or other redundant) set with a missing device: stops at the first csum item with a copy on it; exit 0;
  - RAID5 data with a missing device: mirror 1 or the rebuild (two failed stripes, tolerance 1) returns -EIO; exit 0;
  - **healthy RAID6 data:** `tolerance` is computed as `multi->type & BTRFS_RAID_RAID6` where `BTRFS_RAID_RAID6` is the enum value 6
    (P:kernel-shared/ctree.h:187-197), not the block group bit. For a DATA chunk that gives 1, while the mirror 2 rebuild marks two
    stripes (the logical one and P), so it returns -EIO at the first range: only that first mirror 1 read is verified, exit 0
    (extent_io.c:324, 381-396). This looks like a progs bug; a run has to confirm it before a case relies on it.
  A clean run 1 therefore does not prove the data of a degraded or RAID6 set.

## check: verdict summary for the chunk and device cases

| Damage | run 1 | `--repair` | run 3 |
|---|---|---|---|
| invalid chunk item or system array, unreadable chunk tree | aborted (cannot open) | aborted | aborted |
| dev extent overlap / beyond device / unknown devid | exit 1 | no change | exit 1 |
| dev extent missing or differing from the chunk stripe | exit 1 (through byte sum) | `bytes_used` may be rewritten to the extents' sum; the mismatch stays | message stays; exit status may become 0 because of the lost `err` (unobserved) |
| orphan dev extent | exit 1 (byte sum) | extent removed | clean expected |
| `bytes_used` wrong | exit 1 | rewritten | clean expected |
| block group used / super bytes_used wrong | exit 1 | rewritten | clean expected |
| super `num_devices` wrong | exit 1 | rewritten | clean expected |
| super `total_bytes` too small | exit 1 | size fixer runs before this test (when phase 3 passes) | clean expected (run 2 itself likely passes) |
| bad data copy | exit 1 | none | exit 1 |
| bad metadata copy with a good one | exit 0 | not run | - |
| missing device, redundant profile | exit 0 (inferred) | not run | - |
