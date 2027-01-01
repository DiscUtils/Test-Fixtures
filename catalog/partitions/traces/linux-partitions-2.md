# Trace: linux-partitions, second part (reader), linux v7.3 `block/partitions/`

Reader: `linux` v7.3. Conventions, units (`ss`), scan order, `core.c` handling of each partition and the msdos and efi code paths are in
`linux-partitions.md`; this file adds `mac.c` and the answers for the MBR-table, APM, mixed and GPT-entry items. The build VM kernel of
APM images has `CONFIG_MAC_PARTITION` set (default is `y` only on Mac platforms, `Kconfig:114`).

## mac.c: when the Apple map is read [PARTITIONS-VAL-APM-001 PARTITIONS-VAL-APM-007 PARTITIONS-GRD-APM-017]

`linux:block/partitions/mac.c:33 mac_partition`, asked after efi and msdos (`core.c:75`).

- A block 0 that ends in `55 AA` with boot bytes 0x00/0x80 is claimed by msdos first, even with four empty entries; the map is then never read.
- Block 0: `ER` (0x4552, big-endian) at byte 0, else 0. Block size S = big-endian u16 at byte 2. `sbBlkCount` and the rest are not read.
- S not a power of two (0, 513) -> -1 (`mac.c:64`). S a power of two below 512 -> -1 (`:71`, the entry cannot fit).
- A -1 that no later parser overrides gives "unable to read partition table", -EIO, no partitions. No division by zero, no loop.
- S >= 512: entry n is at byte n * S, read through 512-byte sectors, whatever the device's logical sector size. There is no 512-byte fallback.
- Entry 1 must carry `PM`, else 0. All fields are big-endian.
- PARTITIONS-GRD-APM-017: 0, 513 and 256 all end as -1 above. PARTITIONS-VAL-APM-007 (S = 2048 or 4096, one entry per block): listed correctly, start and count times S/512.

## mac.c: entry count [PARTITIONS-VAL-APM-005 PARTITIONS-VAL-APM-006 PARTITIONS-INV-APM-001 PARTITIONS-DMG-APM-015 PARTITIONS-GRD-APM-016]

`mac.c:80`-`:101`.

- The count is `pmMapBlkCnt` of **entry 1 only**, as a signed int. Negative or >= 256 -> return 0: nothing from the map (`:81`). 0 -> returns 1 with no partitions.
- Entries 1..count are read. A block without `PM` ends the loop (`break`): earlier partitions stay, later ones are missing, no message. A block that cannot be read (past the disk end) -> -1: the whole table is lost.
- APM-005: the map partition's own block count plays no part; blocks after the count are not read.
- PARTITIONS-VAL-APM-006: 256 or more entries -> no partitions at all (not the first 255).
- INV-APM-001: cut short at the bad entry (entry 1 bad: nothing).
- PARTITIONS-DMG-APM-015: other entries' counts are ignored. A first entry with a smaller count cuts the list; a larger one reads on to the first non-`PM` block or the disk end.
- PARTITIONS-GRD-APM-016: 0xFFFFFFFF (negative) and any count >= 256 -> nothing, no loop. A count below 256 that runs past the disk -> the previous rules.

## mac.c: numbers, starts, lengths, and what is ignored [PARTITIONS-VAL-APM-001 PARTITIONS-VAL-APM-002 PARTITIONS-VAL-APM-003 PARTITIONS-VAL-APM-004 PARTITIONS-VAL-APM-009 PARTITIONS-VAL-APM-010 PARTITIONS-VAL-APM-011 PARTITIONS-VAL-APM-012 PARTITIONS-VAL-APM-013 PARTITIONS-VAL-APM-014]

`mac.c:99`-`:104`, `mac.h:12`.

- Number = place in the map (slot), never re-sorted. start = `pmPyPartStart` (byte 8) * S/512, size = `pmPartBlkCnt` (byte 12) * S/512, in 512-byte units. A size of 0 is not added; its number stays free.
- The type is not tested: the map's own entry, `Apple_Free`, `Apple_Scratch`, `Apple_Void` are all listed (APM-001, APM-002). The map entry need not be first (APM-003). APM-004: numbers follow map order, not disk order.
- The type is compared only for the RAID flag (`Linux_RAID`, first 10 characters, case ignored). The name is not read on x86. No `PARTNAME`, `PARTUUID` or type is reported, so APM-011 (unterminated strings) changes nothing observable.
- PARTITIONS-VAL-APM-012: `pmLgDataStart` and `pmDataCnt` are ignored; the whole partition is listed.
- PARTITIONS-VAL-APM-013, PARTITIONS-VAL-APM-014: `pmPartStatus` is read only under `CONFIG_PPC_PMAC` (to pick a boot partition, `:105`); no entry is filtered and no attribute is reported.
- PARTITIONS-VAL-APM-009: `sbBlkCount` is not read; only the real device size bounds a partition.
- PARTITIONS-VAL-APM-010: the multiplication `be32 * (S/512)` is done in **32 bits** (`:100`). With S = 512 the factor is 1 and all 32-bit values survive (top bit included, unsigned; byte offsets beyond 4 GiB are fine). With S > 512 a product of 2^32 sectors or more wraps silently.

## mac.c: packed map on 2048-byte blocks [PARTITIONS-VAL-APM-008]

`mac.c:66`-`:101`. There is no detection of a 512-byte-packed map. With S = 2048, "entry 1" is the block at byte 2048, which is the 4th packed
entry. If it has no `PM` (fewer than four entries): nothing. Otherwise its count is used and the loop reads bytes n * 2048: packed entries
4, 8, 12, ... are listed as numbers 1, 2, 3, with start and size multiplied by 4, until a block without `PM` or the count. Starts past the
disk are dropped or cut by `core.c`.

## APM partitions past the disk, or overlapping [PARTITIONS-GRD-APM-018 PARTITIONS-INV-APM-011]

- PARTITIONS-GRD-APM-018: `core.c:541`-`:564`: start past the end -> not added, with a warning; end past the end -> size cut to the disk end, with a warning. Other numbers do not move.
- INV-APM-011: no overlap check; both, including one that covers the map, are listed as written.

## msdos: signature, range and overlap of primaries [PARTITIONS-CHK-MBR-032 PARTITIONS-GRD-MBR-033, PARTITIONS-DMG-MBR-034 PARTITIONS-INV-MBR-016]

- PARTITIONS-CHK-MBR-032: both bytes (510 = 0x55, 511 = 0xAA) are tested (`msdos.c:62 msdos_magic_present`, `:589`); otherwise msdos returns 0 and lists nothing.
- INV-MBR-015: msdos puts the entry as written; `core.c` omits it (start past the end, number stays used) or cuts its size to the disk end, with a kernel warning.
- INV-MBR-016: no overlap check, for primaries or the extended container; every entry is listed as written.

## msdos: ordinary primary entries [PARTITIONS-VAL-MBR-014 PARTITIONS-VAL-MBR-015 PARTITIONS-VAL-MBR-016 PARTITIONS-VAL-MBR-017 PARTITIONS-VAL-MBR-019 PARTITIONS-VAL-MBR-020 PARTITIONS-MBR-046]

`msdos.c:641`-`:672`, `include/linux/msdos_partition.h:10`.

- Read per entry: boot byte (validity test only), type (offset 4), LE start (offset 8) and size (offset 12). The CHS bytes are never read (PARTITIONS-VAL-MBR-017: no effect).
- PARTITIONS-VAL-MBR-014: start, size and number are reported; the type and the 0x80 flag are not exposed by the partition device.
- PARTITIONS-VAL-MBR-015, PARTITIONS-VAL-MBR-016: the number is the slot; an empty slot leaves a gap, nothing is sorted.
- PARTITIONS-VAL-MBR-019: any type byte is listed (only extended, 0xEE and the RAID and subtable types change anything).
- PARTITIONS-VAL-MBR-020: start 0 with a size is listed.
- MBR-046: `start_sect()` returns a 64-bit `sector_t`, so the product with `ss` does not wrap.

## msdos: disk signature, empty table, 4096-byte sectors, large values [PARTITIONS-VAL-MBR-018 PARTITIONS-VAL-MBR-021 PARTITIONS-VAL-MBR-022 PARTITIONS-VAL-MBR-023 PARTITIONS-VAL-MBR-025]

- PARTITIONS-VAL-MBR-018: LE u32 at byte 440 (`msdos.c:633`), visible only as the `PARTUUID` prefix (8 hex digits).
- PARTITIONS-VAL-MBR-021: all entries empty -> msdos returns 1 with no partitions (later parsers, mac included, are not asked). The disk signature is then not visible through any partition.
- PARTITIONS-VAL-MBR-022, PARTITIONS-VAL-MBR-025: fields are unsigned and widened to 64 bits before adding or multiplying; listed exactly on a disk that large (else cut or omitted by `core.c`).
- PARTITIONS-VAL-MBR-023: the first 512 bytes of LBA 0 hold table and signature; start and size are multiplied by 8 into 512-byte units.

## msdos: a boot byte other than 0x00 or 0x80 [PARTITIONS-VAL-MBR-024]

`msdos.c:600`-`:619`. msdos returns 0 and **nothing is listed** from the table. The one exception: the bad byte is in slot 1 and the sector
passes the FAT test (reserved sector count, FAT count and media byte), which returns 1 with no partitions either.

## Hybrid MBR read by linux [PARTITIONS-VAL-GPT-028 PARTITIONS-VAL-GPT-029]

`core.c:52`, `efi.c:172 is_pmbr_valid`, `msdos.c:621`.

- PARTITIONS-VAL-GPT-028: efi accepts a 0xEE entry with start LBA 1 in any slot beside real entries, and lists the GPT partitions with GPT slot numbers; the MBR entries, their order and the 0xEE size are ignored.
- PARTITIONS-VAL-GPT-029: linux never gives the MBR view of a table with 0xEE (with `CONFIG_EFI_PARTITION`): a sound GPT gives the GPT partitions; a damaged primary (without `gpt`), a missing GPT or a 0xEE whose start is not 1 gives nothing, because msdos returns 0 on any 0xEE. The differing mirrored entry is never seen.

## GPT entries: used or not, numbers, sizes [PARTITIONS-VAL-GPT-013 PARTITIONS-VAL-GPT-014 PARTITIONS-VAL-GPT-015 PARTITIONS-VAL-GPT-016 PARTITIONS-VAL-GPT-017 PARTITIONS-VAL-GPT-018 PARTITIONS-VAL-GPT-019 PARTITIONS-VAL-GPT-020]

`efi.c:727`-`:741`, `:460 is_pte_valid`.

- PARTITIONS-VAL-GPT-013: size = 1 * `ss`; listed.
- GPT-022, GPT-024: number = table place; unused entries are skipped, not a stop; nothing is sorted and lengths come from each entry's own LBAs.
- GPT-023: used is decided by the type GUID alone; residue in a zero-type entry is ignored.
- GPT-025: any non-zero type GUID is listed; the type is not reported.
- PARTITIONS-VAL-GPT-018: all entries zero with sound CRCs: efi returns 1 with no partitions; msdos is not asked, so no 0xEE device appears.
- GPT-027: entries above 128 are read; slots up to 255 become partitions.
- PARTITIONS-VAL-GPT-020: only `num_partition_entries * 128` bytes are read and checksummed; the stale entry behind them is never seen.

## GPT entry size and count out of range [PARTITIONS-VAL-GPT-021 PARTITIONS-GRD-GPT-040 PARTITIONS-GRD-GPT-043]

`efi.c:414`-`:438`.

- PARTITIONS-VAL-GPT-021, PARTITIONS-GRD-GPT-040: any `sizeof_partition_entry` other than 128 (0, 64, 256, 512) makes that copy invalid. With both headers so: nothing, with or without `gpt` (the 0xEE stops msdos).
- PARTITIONS-GRD-GPT-043: the size field is tested first; then `count * 128` in 64 bits against `KMALLOC_MAX_SIZE` (value configuration dependent), so 0xFFFFFFFF entries is refused before allocating. A product below the limit is read: past the disk end it is a short read (invalid, and `access_beyond_eod` is set); over `FirstUsableLBA` but inside the disk it is not tested, and only the array CRC over `count * 128` decides.

## GPT names [PARTITIONS-VAL-GPT-022 PARTITIONS-VAL-GPT-023 PARTITIONS-VAL-GPT-024 PARTITIONS-VAL-GPT-025 PARTITIONS-VAL-GPT-027]

`efi.c:747`-`:749`, `:677 utf16_le_to_7bit`.

- Exactly 36 units are converted into a buffer terminated after the 36th: PARTITIONS-VAL-GPT-022 gives all 36 characters, with no run into the next entry.
- Each unit becomes `unit & 0x7f`; non-printable non-zero results become `!`. The name ends at the first result of 0.
- PARTITIONS-VAL-GPT-023: the old tail behind the first zero unit is not shown.
- PARTITIONS-VAL-GPT-024: high bytes and bit 7 are lost (U+00E9 gives `i`); surrogates are converted one by one. A non-zero unit whose low 7 bits are 0 (U+0080, U+0100, U+4E00) **ends the name** there.
- PARTITIONS-VAL-GPT-025: no UTF-16 validation and no failure; the lone surrogate becomes one 7-bit result.
- PARTITIONS-VAL-GPT-027: trailing spaces are kept.

## GPT attributes [PARTITIONS-VAL-GPT-026 PARTITIONS-VAL-GPT-026]

`efi.c:727`-`:751`: the attributes field is never read. A partition with any bit set (bit 0, bit 1, 48..63, undefined bits) is listed like any other, and no attribute is reported.

## GPT entries with bad ranges [PARTITIONS-GRD-GPT-041 PARTITIONS-GRD-GPT-042 PARTITIONS-INV-GPT-024 PARTITIONS-INV-GPT-025]

- PARTITIONS-GRD-GPT-041: `ending == starting - 1` -> size 0, omitted. Lower ending, both LBAs on the disk -> the unsigned size wraps and also wraps past the `core.c` end test (`from + size`); the resulting device is **unobserved**. An LBA past the last one -> omitted.
- PARTITIONS-GRD-GPT-042: either LBA past the last LBA -> omitted, not cut, and no message from efi (`:734`).
- INV-GPT-024: the usable range is not applied to entries; listed.
- INV-GPT-025: no overlap check; both listed as written.

## Differences from the stubs' "correct" answers

- APM partitions past the end are cut or dropped (PARTITIONS-GRD-APM-018); GPT entries past the end are dropped (PARTITIONS-GRD-GPT-042); neither is an error.
- APM: 256 or more entries gives no list at all (PARTITIONS-VAL-APM-006), and a packed 2048-byte CD map is misread (PARTITIONS-VAL-APM-008), so fixtures for these record linux as deviating.
- PARTITIONS-VAL-GPT-029 cannot be observed with linux: it has no MBR view of a hybrid.
