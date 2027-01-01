# Trace: linux-partitions (reader), linux v7.3 `block/partitions/`

Reader: `linux` v7.3. Pointers are `linux:block/partitions/<file>:<line> <symbol>`. Units in the code are 512-byte sectors (`sector_t`);
`ss = logical_block_size / 512` (1 or 8). "Listed" means a partition device of the kernel: `/proc/partitions` has number and `#blocks`
(1 KiB units), start and size are in sysfs `start` and `size` (512-byte units; `core.c:184 part_start_show`). The `/proc/partitions` format
itself is in `block/genhd.c`, which is not in the cached sources: **unobserved**. Names are `<disk><N>`, or `<disk>p<N>` when the disk name ends
in a digit (`core.c:337 add_partition`). Which parsers are built depends on the kernel configuration of the build VM: **unobserved**.

## Scan order and return values [all]

- `core.c:17 check_part[]`: Acorn, cmdline, of, **efi**, sgi, ldm, **msdos**, osf, sun, amiga, atari, **mac**, ultrix, ibm, karma, sysv68 (each under its CONFIG). So efi runs before msdos, and msdos before mac.
- `core.c:141 check_partition`: parsers run until one returns > 0; `parts[]` is cleared before each. **0** = not mine, try the next. **1** = done, stop, even with no partition put. **-1** (read error) is recorded and the next parser runs.
- All returned 0 and no read past the end: no message, no partitions, only the whole disk (`core.c:167`, `core.c:592`). With an error, or a read past the end (`state->access_beyond_eod`, turned into -ENOSPC, `core.c:160`): "unable to read partition table", then `-EIO`; no partitions.
- A successful parse that also read past the end only logs "partition table partially beyond EOD, truncated" on a disk without `unlock_native_capacity` (loop, virtio-blk: driver behaviour unobserved) and continues (`core.c:623`).
- `efi_partition` returns only 0 or 1 (`efi.c:712`). `msdos_partition` returns -1 (sector 0 unreadable), 0 or 1 (`msdos.c:560`).
- Scanning needs a disk with partition scan on (`core.c:588`; for a loop device `losetup -P`).

## What core.c does with each partition [PARTITIONS-GRD-MBR-030 PARTITIONS-GRD-MBR-031]

`core.c:531 blk_add_partition`, for numbers 1..255 (`state->limit` = `DISK_MAX_PARTS` = 256; the constant's header is not in the cached paths):

- size 0: not added (its number stays free; later numbers do not move).
- start >= disk capacity: warning "p%d start ... is beyond EOD", **not added**.
- start + size > capacity: warning, **size cut to capacity - start**, added.
- **No overlap check** at scan time (`partition_overlaps` is used only by the add and resize ioctls, `core.c:446`, `:507`). Overlapping and identical partitions are all listed.
- `put_partition` ignores numbers >= 256 (`check.h:38`).

## PMBR test [PARTITIONS-VAL-GPT-002 PARTITIONS-VAL-GPT-003 PARTITIONS-VAL-GPT-011 PARTITIONS-VAL-GPT-031 PARTITIONS-INV-GPT-010]

`efi.c:172 is_pmbr_valid`, `:140 pmbr_part_valid`; sector 0 is read with `read_lba(0)`, the first 512 bytes of LBA 0 (`efi.c:602`).

- Needs signature 0xAA55 and, in **any** of the four slots, an entry with type 0xEE **and** `starting_lba == 1` (the first such entry counts). CHS fields and boot indicator are not read.
- Hybrid: any of the four entries with a type other than 0xEE and 0x00 (only the type is tested). Protective and hybrid are treated alike afterwards.
- `size_in_lba`: only for a pure protective MBR, compared with disk sectors - 1 and 0xFFFFFFFF; a difference is a debug message, never a rejection (`efi.c:214`).
- The PMBR is not tested at all with the kernel parameter `gpt` (`efi.c:596`).

Answers:
- GPT-002 (0xEE in slot 2, 3 or 4): accepted, GPT listed. GPT-003 (any size): accepted. PARTITIONS-VAL-GPT-011 (boot flag 0x80): accepted.
- PARTITIONS-VAL-GPT-031 (no PMBR: sector zeroed, no 55AA, or no 0xEE): default: efi returns 0; msdos then returns 0 if there is no 55AA, or lists the MBR's own entries if the table is a plain MBR (possibly none). With `gpt`: the GPT partitions are listed.
- INV-GPT-010 (0xEE with start != 1): efi returns 0, and msdos also returns 0 because it sees type 0xEE (`msdos.c:622`): **nothing is listed**, not even the other entries of a hybrid. With `gpt` and a sound GPT: listed.

## find_valid_gpt: primary, alternate, the `gpt` option [PARTITIONS-DMG-GPT-033, PARTITIONS-DMG-GPT-034 PARTITIONS-GPT-010 PARTITIONS-CHK-GPT-036]

`efi.c:580 find_valid_gpt`.

1. Without `gpt`: the PMBR test must pass, else 0.
2. Primary header and array at LBA 1 (`is_gpt_valid`).
3. **Only if the primary is valid**, the alternate is read at the primary's `alternate_lba` (`efi.c:616`).
4. **Only with `gpt`**: if no valid alternate yet, try the last LBA (`:620`); then, if the driver has `alternative_gpt_sector`, its sector (`:623`; loop and virtio: unobserved).
5. Primary valid → the primary is used, whatever the alternate says (an invalid one gives "Alternate GPT is invalid, using primary GPT"). Else alternate valid → it is used ("Primary GPT is invalid, using alternate GPT."). Else 0.

So **with default parameters a damaged primary yields no partitions, even with a sound backup**: the backup is never read. Only `gpt` reaches it, and then only at the last LBA (the damaged primary's `alternate_lba` is not used).

Answers:
- INV-GPT-003 (primary destroyed): default: nothing (msdos returns 0 on the 0xEE). With `gpt`: the backup's partitions.
- GPT-010 (primary damaged, gap between backup array and backup header): default: nothing. With `gpt`: the backup at the last LBA is read with its own `partition_entry_lba`, so the right entries are listed.
- PARTITIONS-CHK-GPT-036 (backup damaged or missing, primary sound): the primary's partitions, with a warning. The alternate is never preferred.

## compare_gpts: two valid copies that differ [PARTITIONS-DMG-GPT-009 PARTITIONS-VAL-GPT-008]

`efi.c:480 compare_gpts` only **warns**: `my_lba`/`alternate_lba` cross-check, first and last usable LBA, disk GUID, entry count, entry size, array CRC, primary's `alternate_lba` != last LBA, alternate's `my_lba` != last LBA. It never rejects.

- PARTITIONS-DMG-GPT-009: the primary's list (including the partition the backup lacks).
- GPT-009 (disk grown): the primary is valid; the backup at `alternate_lba` also validates; warnings "not at the end of the disk"; the primary's partitions are listed.

## Header checks [PARTITIONS-GPT-004 PARTITIONS-VAL-GPT-004 PARTITIONS-VAL-GPT-010 PARTITIONS-GRD-GPT-032 PARTITIONS-CHK-GPT-035 PARTITIONS-INV-GPT-005 PARTITIONS-INV-GPT-008]

`efi.c:334 is_gpt_valid`, in this order; any failure makes that copy invalid (the outcome then follows find_valid_gpt):

1. Header read: one logical block at the LBA; the LBA must be <= last LBA (`efi.c:241 read_lba`, `:309`).
2. Signature `EFI PART` (`:346`).
3. `header_size` <= logical block size (`:355`) and >= 92 (`sizeof(gpt_header)`, `:364`).
4. CRC32 (seed ~0, final XOR ~0, `:119 efi_crc32`) over `header_size` bytes with the CRC field zeroed (`:371`).
5. `my_lba` == the LBA read (`:385`).
6. `first_usable_lba` <= last LBA; `last_usable_lba` <= last LBA; `last_usable_lba` >= `first_usable_lba` (equal is accepted) (`:396`-`:408`).
7. `sizeof_partition_entry` == **128 exactly** (`:415`).
8. `num_partition_entries * 128` <= `KMALLOC_MAX_SIZE` (`:423`; the value is configuration dependent, 4 MiB on a common x86-64 build: **unobserved**).
9. Array read (see Entry array), 10. array CRC.

Not checked: revision, reserved fields, disk GUID, `alternate_lba` (except as above), where the array lies relative to the header or usable range.

- GPT-004 (revision > 1.0): accepted.
- GPT-005 (header_size 93..block size, non-zero tail, CRC over header_size): accepted.
- PARTITIONS-VAL-GPT-010: CRC as defined in step 4; listed.
- PARTITIONS-GRD-GPT-032 (header_size < 92 or > block size): that copy invalid; no overrun. Primary broken: default nothing; `gpt`: backup.
- PARTITIONS-CHK-GPT-035 (stale header CRC): as PARTITIONS-GRD-GPT-032.
- INV-GPT-005 (`my_lba` wrong): as PARTITIONS-GRD-GPT-032.
- INV-GPT-008 (usable range inverted or beyond last LBA): copy invalid. Primary only: default nothing; `gpt`: backup. Image cut into the partition area so `last_usable_lba` > last LBA: the primary is invalid; default: nothing; `gpt`: the backup at the new last LBA is gone, so nothing.

## Entry array [PARTITIONS-VAL-GPT-006 PARTITIONS-VAL-GPT-007 PARTITIONS-CHK-GPT-036 PARTITIONS-GRD-GPT-037 PARTITIONS-DMG-GPT-038]

`efi.c:270 alloc_read_gpt_entries`: `count = num * size`; **0 entries → invalid**; read `count` bytes from `partition_entry_lba` in 512-byte pieces, `lba` must be <= last LBA; a short read → invalid. CRC32 over exactly `count` bytes (`:433`), so it need not be 16384 or fill sectors.

- GPT-007 (array not at LBA 2): read at `partition_entry_lba`; listed.
- GPT-008 (9, 56, 256 entries of 128): accepted; but only entries 1..255 become partitions.
- PARTITIONS-CHK-GPT-036 (array CRC wrong): copy invalid; default nothing (when primary), `gpt`: backup.
- PARTITIONS-GRD-GPT-037 (`partition_entry_lba` > last LBA): read returns 0, copy invalid, no error raised by itself; default nothing, `gpt`: backup. An array that starts inside the disk and runs past its end also sets `access_beyond_eod`: if nothing else claims the disk, "unable to read partition table".
- PARTITIONS-DMG-GPT-038 (cut behind `last_usable_lba`, `alternate_lba` beyond the end): the alternate read returns nothing; the primary is used and listed, provided usable range and array still fit (and `gpt` is not needed). Entries whose LBAs exceed the new last LBA are omitted (next section).

## Entries: which are listed, numbers, sizes, information [PARTITIONS-VAL-GPT-001 PARTITIONS-VAL-GPT-005]

`efi.c:727`-`:751`, `:460 is_pte_valid`.

- Entries `i` < min(`num_partition_entries`, 255); **number = i + 1** (the slot), unused slots leave gaps.
- Listed if type GUID is not zero **and** `starting_lba` <= last LBA **and** `ending_lba` <= last LBA. An entry reaching past the disk end is **omitted, not cut**. First and last usable LBA are **not** applied to entries; overlaps are not checked; start 0 is accepted.
- start = `starting_lba` * ss; size = (`ending_lba` - `starting_lba` + 1) * ss, 64-bit. `ending == starting - 1`: size 0, omitted. `ending < starting - 1`: the size wraps to a huge value that passes the end-of-disk check in `core.c` (start + size wraps back inside the disk); what appears is **unobserved**.
- Information: `PARTUUID` = the entry's unique GUID; `PARTNAME` = first 36 UTF-16 units, low 7 bits of each, non-printable as `!` (`:677`). Type GUID only sets the RAID flag. The kernel gives **no disk GUID** and no type or attributes here.
- GPT-001 (4096-byte sectors): the header is at byte 4096, all LBAs are multiplied by 8 into 512-byte units; `/proc/partitions` shows the right byte sizes. A 512-sector GPT on a 4096 device (or the reverse) finds no header at LBA 1: nothing.
- GPT-006: the disk GUID is not reported by the kernel; take it from another program. Partition GUIDs are formatted in the mixed-endian order (`efi_guid_to_str`).

## msdos: sector 0, signature, boot flags, 0xEE [all MBR IDs]

`msdos.c:560 msdos_partition`.

1. Read 512-byte sector 0 (on 4096-byte disks the first 512 bytes of LBA 0); failure → -1.
2. AIX magic `C9 C2 D4 C1` at byte 0 is handled first (out of scope).
3. No `55 AA` at bytes 510, 511 → 0.
4. All four entries' boot byte must be 0x00 or 0x80, else 0 (several 0x80 are accepted, empty entries count). Exception: the bad byte is in slot 1 and the sector looks like a FAT boot sector (reserved sectors != 0, FATs != 0, media 0xF0 or >= 0xF8) → **1 with no partitions** (`:601`-`:618`).
5. Any entry of type 0xEE (any slot, any start, size) → 0 (`:622`, when CONFIG_EFI_PARTITION).
6. Otherwise 1, even with all entries empty.

## msdos: primaries and the extended partition [PARTITIONS-VAL-MBR-002 PARTITIONS-VAL-MBR-002 PARTITIONS-VAL-MBR-008 PARTITIONS-MBR-023 PARTITIONS-INV-MBR-008]

`msdos.c:633`-`:673`.

- Disk signature = LE u32 at byte 440. `state->next = 5`.
- Slots 1..4: entry skipped only if `nr_sects == 0`. **Type 0x00 with a size is listed**; start 0 is accepted. Number = slot; start and size times ss.
- Extended types: **0x05, 0x0F, 0x85** (`:51 is_extended_partition`). The extended entry itself is listed at its start with size `min(size, max(ss, 2))`: 1 KiB (2 sectors) with 512-byte sectors, one 4096-byte sector with 4096 (`/proc/partitions` 1 or 4 blocks); then `parse_extended(start, size)`.
- **Every** extended entry in the MBR is walked, in slot order; logical numbers continue across them.
- `PARTUUID` = `%08x-%02x` of disk signature and number, **number in hex** (`:108 set_info`); not set for the extended container. No `PARTNAME`.
- A second pass looks inside primaries of types 0xA5, 0xA6, 0xA9, 0x81, 0x63, 0x82, 0xBF for BSD, Minix, Unixware and Solaris tables; if found, their partitions are appended after the logicals (out of scope).

Answers:
- MBR-002 (0x0F or 0x85 outer, links 0x05): all logicals listed; any of the three types works as container and link.
- MBR-003 (0x85 extended): logicals listed; the container too (2 sectors).
- MBR-010 (extended in slot 1 or with fewer primaries): logicals still from 5.
- MBR-023 (number >= 10): suffix hex, e.g. number 10 → `xxxxxxxx-0a`.
- INV-MBR-008 (two extended entries): both chains walked, numbers continue; both containers listed.

## parse_extended, step by step [PARTITIONS-VAL-MBR-001 PARTITIONS-VAL-MBR-003 PARTITIONS-VAL-MBR-004 PARTITIONS-VAL-MBR-006 PARTITIONS-MBR-008 PARTITIONS-VAL-MBR-007 PARTITIONS-VAL-MBR-010 PARTITIONS-VAL-MBR-011 PARTITIONS-VAL-MBR-012]

`msdos.c:130`-`:221`. `this_sector = first_sector` = extended start; `this_size` = extended size.

1. Loop: `++loopct > 100` → stop. `next == 256` → stop. Read `this_sector`; unreadable or past the end → stop. No `55 AA` → stop. In all cases what was already put stays.
2. **Data pass**, all four entries in slot order: skip if `nr_sects == 0` or an extended type (type is otherwise not tested, 0x00 and 0xEE included; boot byte not tested). start = `this_sector + start_sect*ss` (**relative to this EBR**), size = `nr_sects*ss`.
   - Entries 1 and 2: **no bounds check**.
   - Entries 3 and 4: taken only if `start_sect*ss + size <= this_size`, start >= `first_sector`, and end <= `first_sector + first_size`. In the first EBR `this_size` is the extended size; later it is the **size field of the link** that led here.
   - Number = `next++`; `loopct = 0`.
3. **Link pass**: the **first** entry in slot order with `nr_sects != 0` and an extended type. None → stop. A link with size 0 is ignored. `this_sector = first_sector + start_sect*ss` (**relative to the outer extended start**), `this_size = nr_sects*ss`. No check of the target: backwards, the same EBR, outside the extended partition or past the disk end are all followed.

Arithmetic is 64-bit (`sector_t`); the 32-bit fields are widened before adding and multiplying.

Answers:
- MBR-001: container in its slot plus logicals 5, 6, 7.
- MBR-004: data start added to the EBR's own sector: correct for every EBR.
- MBR-005: link added to the outer extended start: correct.
- MBR-007 (first EBR has only a link): nothing put for it; the first logical is 5.
- MBR-008 (link before data, or link in entry 1): chosen by type, not slot; same result.
- MBR-009 (backward link): followed; numbers in chain order, not disk order.
- PARTITIONS-VAL-MBR-010 (beyond 2^32 sectors): 64-bit sums, no wrap. (The disk must be that large, else the clip/omit rules apply.)
- PARTITIONS-VAL-MBR-011 (link size too small or too large): entries 1 and 2 are unaffected, the chain and all logicals listed; only entries 3 and 4 are bounded by it.
- PARTITIONS-VAL-MBR-012 (4096-byte sectors): EBR position, data and link starts all multiplied by 8.

## Empty, unsigned and odd EBRs [PARTITIONS-VAL-MBR-005 PARTITIONS-MBR-015 PARTITIONS-INV-MBR-004 PARTITIONS-INV-MBR-005 PARTITIONS-INV-MBR-006 PARTITIONS-INV-MBR-007 PARTITIONS-INV-MBR-011]

- PARTITIONS-VAL-MBR-005 (signed EBR, four empty entries): no logical; primaries and the 2-sector container.
- MBR-015 (first EBR without `55 AA`): chain stops at once; msdos still returns 1: primaries and container listed.
- INV-MBR-004 (relative start 0): a partition that begins at the EBR is listed.
- INV-MBR-005 (signature cleared or EBR past the end): stops there; earlier partitions stay. A read past the end adds only the "partially beyond EOD" message.
- INV-MBR-006 (junk in entries 3, 4): skipped when it fails a bound of step 2; junk that lies inside is listed. Junk of an extended type in slot 3 or 4 is followed only if no earlier extended entry exists.
- INV-MBR-007 (two links): only the first in slot order.
- INV-MBR-011 (second data partition in entry 3): listed, numbered after entries 1, 2 of that EBR, if it fits `this_size` and the extended partition.

## Loops and limits [PARTITIONS-GRD-MBR-028 PARTITIONS-GRD-MBR-029 PARTITIONS-GRD-MBR-028 PARTITIONS-VAL-MBR-009]

- `loopct` counts EBRs read since the last data partition: at most 100 in a row without data. No visited set. The number limit: the last number is 255 (251 logicals).
- PARTITIONS-GRD-MBR-028: a loop **with** data partitions repeats them until number 255 is used (identical partitions listed again and again, no hang); a loop **without** data stops after 100 EBRs. A link with start 0 names the first EBR: same.
- PARTITIONS-GRD-MBR-029 (link past the extended end): followed; if the sector there has `55 AA`, its entries are listed (entries 1, 2 unbounded).
- PARTITIONS-GRD-MBR-028 (extended entry with start 0): the MBR is read as the first EBR. Its non-extended entries with a size are listed again as 5, 6, ... (entries 3, 4 only if within `this_size`); the link pass picks the first extended entry, and if that is the start-0 one it repeats until number 255 (or 100 reads when no entry qualifies as data). The container starts at 0 (2 sectors).
- MBR-011 (more than 60 or 100 logicals with data): all listed up to number 255; the count of 100 does not apply.

## Partitions beyond the extended partition or the disk [PARTITIONS-GRD-MBR-030 PARTITIONS-GRD-MBR-031]

- PARTITIONS-GRD-MBR-030: entries 1 and 2 are listed as written, even beyond the extended partition; beyond the disk end `core.c` cuts the size, or omits the partition if its start is past the end (its number stays used).
- PARTITIONS-GRD-MBR-031 (extended size runs past the disk): the chain is walked all the same; logicals on the disk are listed; the container is 2 sectors and is not affected.

## Sector size 4096 and the extended partition's own device [PARTITIONS-VAL-MBR-012 PARTITIONS-VAL-GPT-001]

Covered above: every LBA of MBR, EBR and GPT is multiplied by `ss`; the extended container device is `min(size, max(ss, 2))` 512-byte units, so 2 sectors of 512 bytes or 1 sector of 4096.

## Recipes [PARTITIONS-MBR-027 PARTITIONS-MBR-028]

Writer operations; the reader needs nothing beyond parse_extended (numbers follow chain order).

## Disagreements with the rules and stubs

- A damaged primary with a sound backup: the default kernel lists **nothing**; `rules.md` section 7 says the backup's partitions are the answer. Fixtures for PARTITIONS-GRD-GPT-032..008 and GPT-010 need a second observation with the `gpt` parameter, or must record the default kernel as deviating.
- PARTITIONS-GRD-MBR-029: linux follows a link out of the extended partition (no bound).
- The extended container is listed by linux; `rules.md` section 7 does not compare it.
