# Trace: qemu v11.2.0, VHDX driver (tool and reader)

Source: qemu v11.2.0 (`catalog/vhdx/sources.json`). Nothing was run except one CRC-32C calculation over a region table built from the constants below (marked "computed"). Block-layer files (`block.c`, `block/io.c`, `file-posix.c`) are not in the source cache; what depends on them is `unobserved`. Nothing here says how Windows behaves (the specification is `ms-vhdx`; the Windows reader is `unobserved`).

## qemu-img:create (options, defaults, guards)

- Options: `size`, `log_size`, `block_size`, `subformat`, `block_state_zero` (`qemu:block/vhdx.c:2225 vhdx_create_opts`).
- Size is silently rounded up to 512 bytes; `log_size` and `block_size` are rounded up to 1 MiB; `block_size=0` means automatic; `block_size` over 256 MiB is clamped to 256 MiB (`qemu:block/vhdx.c:2151 vhdx_co_create_opts`, `qemu:block/vhdx.c:2155 vhdx_co_create_opts`, `qemu:block/vhdx.c:2159 vhdx_co_create_opts`).
- Refused: size over 64 TiB; log size over 4 GiB or not a multiple of 1 MiB or below 1 MiB; block size not a multiple of 1 MiB, not a power of two, or over 256 MiB (the last only reachable without the rounding path) (`qemu:block/vhdx.c:1951 vhdx_co_create`, `qemu:block/vhdx.c:1960 vhdx_co_create`, `qemu:block/vhdx.c:1966 vhdx_co_create`, `qemu:block/vhdx.c:2011 vhdx_co_create`). So `block_size=3M` is refused.
- Default log size 1 MiB (`qemu:block/vhdx.h:22 DEFAULT_LOG_SIZE`). Default block size by virtual size: over 32 TiB 64 MiB; over 100 GiB 32 MiB; over 1 GiB 16 MiB; else 8 MiB (`qemu:block/vhdx.c:1996 vhdx_co_create`).
- Logical and physical sector size are always 512; there is no option (`qemu:block/vhdx.c:1928 vhdx_co_create`, the two calls pass 512; `qemu:block/vhdx.c:1599 vhdx_create_new_metadata`). There is no differencing option.
- Write order at create: file identifier; header 1, header 2 (each written and flushed); file extended to its final length; BAT (if written); region table 1, region table 2; metadata table (64 KiB), metadata items (`qemu:block/vhdx.c:1928 vhdx_co_create`, `qemu:block/vhdx.c:1533 vhdx_create_new_headers`, `qemu:block/vhdx.c:1811 vhdx_create_new_region_table`, `qemu:block/vhdx.c:1719 vhdx_create_bat`). No explicit flush after the last writes (`unobserved` whether closing flushes).
- File identifier: `vhdxfile`, then `QEMU v<version>` in UTF-16 (`qemu:block/vhdx.c:2039 vhdx_co_create`).
- Headers: `head`, version 1, log version 0, sequence number random 32-bit in header 1 and that plus 1 in header 2 (so header 2 is current), random FileWriteGuid and DataWriteGuid, zero LogGuid, LogOffset 1 MiB (`qemu:block/vhdx.c:1546 vhdx_create_new_headers`, `qemu:block/vhdx.c:1564 vhdx_create_new_headers`). The checksum covers 4 KiB (`qemu:block/vhdx.c:311 vhdx_write_header`, `qemu:block/vhdx.h:86 VHDX_HEADER_SIZE`).
- Region table: `regi`, 2 entries (BAT first, then Metadata), **Required flag not set on either** (the entries are zero-filled and only guid, offset, length are assigned) (`qemu:block/vhdx.c:1857 vhdx_create_new_region_table`); checksum over 64 KiB; both copies identical.
- Layout: log at 1 MiB; BAT at 1 MiB + log size, length BAT entries x 8 rounded up to 1 MiB; metadata 1 MiB long right after the BAT; data start = BAT offset + BAT length + 5 MiB (`qemu:block/vhdx.c:1860 vhdx_create_new_region_table`, `qemu:block/vhdx.c:1865 vhdx_create_new_region_table`, `qemu:block/vhdx.c:1738 vhdx_create_bat`).
- BAT entry count: data blocks plus one slot per full chunk already passed, `data + (data-1)/chunk_ratio`; chunk ratio = 2^23 x 512 / block size (`qemu:block/vhdx.c:890 vhdx_calc_bat_entries`). Sector bitmap slots stay zero.
- Metadata: 5 entries at item offsets 64 KiB + 0 (File Parameters, 8), +8 (Virtual Disk Size, 8), +16 (Page 83, 16), +32 (Logical Sector Size, 4), +36 (Physical Sector Size, 4). File Parameters has IsRequired only; the other four have IsRequired and IsVirtualDisk; IsUser is never set (`qemu:block/vhdx.c:1650 vhdx_create_new_metadata`, `qemu:block/vhdx.c:1657 vhdx_create_new_metadata`, `qemu:block/vhdx.c:1664 vhdx_create_new_metadata`).

## qemu-img:create -o subformat=dynamic

- The default subformat (`qemu:block/vhdx.c:1928 vhdx_co_create`). File length = data start; no payload blocks (`qemu:block/vhdx.c:1738 vhdx_create_bat`).
- With `block_state_zero` on (the default) every payload entry is written as state ZERO (2), offset 0 (`qemu:block/vhdx.c:1777 vhdx_create_bat`, `qemu:block/vhdx.c:1319 vhdx_update_bat_table_entry`).

## qemu-img:create -o subformat=fixed

- File length = data start + virtual size; File Parameters has LeaveBlocksAllocated (`qemu:block/vhdx.c:1631 vhdx_create_new_metadata`, `qemu:block/vhdx.c:1738 vhdx_create_bat`).
- **With the default `block_state_zero=on` the fixed file's payload entries are all ZERO (2) with offset 0** although the space is allocated (`qemu:block/vhdx.c:1777 vhdx_create_bat`, `qemu:block/vhdx.c:1319 vhdx_update_bat_table_entry`). Only with `block_state_zero=off` are they FULLY_PRESENT (6) with offsets `data start + i x block size` (`qemu:block/vhdx.c:1775 vhdx_create_bat`).
- Consequence (from the code, `unobserved`): in a default fixed image, the first write to a block takes the allocation path and appends a new block after the preallocated area; the preallocated space stays unused (`qemu:block/vhdx.c:1393 vhdx_co_writev`, `qemu:block/vhdx.c:1276 vhdx_allocate_block`).

## qemu-img:create -o block_size

- Values accepted: powers of two from 1 MiB to 256 MiB (see the guards above). Block size changes only the chunk ratio and BAT length: 1 MiB gives 4096, 8 MiB 512, 32 MiB 128, 256 MiB 16 (`qemu:block/vhdx.c:1811 vhdx_create_new_region_table`).

## qemu-img:create -o log_size

- Multiple of 1 MiB, at least 1 MiB (after the rounding up; 0 refused). Moves the BAT, metadata and data start by the same amount (`qemu:block/vhdx.c:1861 vhdx_create_new_region_table`, `qemu:block/vhdx.c:1966 vhdx_co_create`).

## qemu-img:create -o block_state_zero

- Default on (`qemu:block/vhdx.c:1971 vhdx_co_create`). The help text calls it non-standard and says not to turn it off for `convert` with `subformat=dynamic` (`qemu:block/vhdx.c:2257 vhdx_create_opts`).
- Off, dynamic: the BAT is not written at all when the underlying file is zero-initialised; all entries read NOT_PRESENT (0) (`qemu:block/vhdx.c:1767 vhdx_create_bat`). If the underlying storage is not zero-initialised the BAT is written with NOT_PRESENT entries.
- Off, fixed: entries FULLY_PRESENT with offsets (above).

## qemu-img:convert

- Target block size is the cluster size that convert works with (`qemu:block/vhdx.c:1187 vhdx_co_get_info`, `qemu:qemu-img.c:2861 img_convert`).
- A new target that reports zero initialisation has its zero areas skipped, not written (`qemu:qemu-img.c:2101 convert_do_copy`, `qemu:qemu-img.c:1915 convert_co_write`). VHDX reports it for a file whose first BAT entry is not FULLY_PRESENT, so for every dynamic image and for a default fixed image; for a `block_state_zero=off` fixed image it passes on the file's own answer (`qemu:block/vhdx.c:2201 vhdx_has_zero_init`).
- Result for a default dynamic target: blocks with only zeros stay ZERO; data blocks are appended in the order written, each logged (see "write: block allocation"). Zero runs inside a data block are not all written; they rely on the newly truncated file reading as zero (`qemu:block/vhdx.c:1297 vhdx_allocate_block`).
- Zero-write and discard requests: the driver has no write-zeroes or discard operation (`qemu:block/vhdx.c:2264 bdrv_vhdx`), so it never sets ZERO or UNMAPPED on a written image; how the block layer emulates them is `unobserved`.

## qemu-img:resize

- Not supported: the driver table has no truncate operation (`qemu:block/vhdx.c:2264 bdrv_vhdx`). The error message comes from the block layer: `unobserved`. The code has no other route that changes the virtual size.

## write: block allocation (order of writes)

Order for a write to a block that is NOT_PRESENT, UNDEFINED, UNMAPPED (3 or 5) or ZERO, in a file opened read-write (`qemu:block/vhdx.c:1352 vhdx_co_writev`, `qemu:block/vhdx-log.c:1048 vhdx_log_write_and_flush`):

1. First write of the session only: headers updated twice (new FileWriteGuid = session value, new DataWriteGuid), each with a synchronous write of the header (`qemu:block/vhdx.c:1344 vhdx_user_visible_write`, `qemu:block/vhdx.c:357 vhdx_update_header`).
2. File truncated to (length rounded up to 1 MiB) + block size; for a ZERO block, truncate is asked to zero the new range, and if unsupported the whole block is written with zero padding (`qemu:block/vhdx.c:1276 vhdx_allocate_block`, `qemu:block/vhdx.c:1397 vhdx_co_writev`).
3. In-memory BAT entry set to FULLY_PRESENT; data written into the new block, not flushed (`qemu:block/vhdx.c:1414 vhdx_co_writev`).
4. Flush (data durable) (`qemu:block/vhdx-log.c:1059 vhdx_log_write_and_flush`).
5. New random LogGuid written to both headers (`qemu:block/vhdx-log.c:898 vhdx_log_write`).
6. Log entry written to the log, 4 KiB at a time (descriptor sector, then data sector) (`qemu:block/vhdx-log.c:1024 vhdx_log_write`, `qemu:block/vhdx-log.c:201 vhdx_log_write_sectors`).
7. Flush (log durable) (`qemu:block/vhdx-log.c:1071 vhdx_log_write_and_flush`).
8. The 4 KiB BAT sector written to its place (synchronous), flush, then both headers rewritten with zero LogGuid (`qemu:block/vhdx-log.c:476 vhdx_log_flush_desc`, `qemu:block/vhdx-log.c:579 vhdx_log_flush`, `qemu:block/vhdx-log.c:117 vhdx_log_reset`).

A write into a FULLY_PRESENT block is step 1 plus a plain data write, with no log and no flush (`qemu:block/vhdx.c:1457 vhdx_co_writev`). Write errors after allocation restore only the in-memory BAT entry (`qemu:block/vhdx.c:1513 vhdx_co_writev`); the appended space stays.

Crash windows (from the order, `unobserved`): after step 2 or 3 the file is longer with no BAT reference; after step 5 and before the entry is complete the header names a log GUID with no valid entry (ignored on open); after step 7 the log is dirty and must be replayed.

## write: metadata update through the log

- Only BAT entries go through the log; metadata region, region tables and headers are never logged, and no metadata item is rewritten after creation (`qemu:block/vhdx.c:1491 vhdx_co_writev` is the only caller of `vhdx_log_write_and_flush`).
- Entry: 8 bytes are widened to the containing 4 KiB sector, read from the file and merged (`qemu:block/vhdx-log.c:980 vhdx_log_write`, `qemu:block/vhdx-log.c:990 vhdx_log_write`). One data descriptor, never a zero descriptor, so the entry is 8 KiB.
- Log entry header: Tail = previous end of log use (0 first), SequenceNumber from 1 or continuing from a replayed sequence, FlushedFileOffset = LastFileOffset = current file length, LogGuid from the header; checksum over the whole entry (`qemu:block/vhdx-log.c:910 vhdx_log_write`, `qemu:block/vhdx-log.c:946 vhdx_log_write`, `qemu:block/vhdx-log.c:1020 vhdx_log_write`).
- Within one session successive entries follow one another in the circular log (`qemu:block/vhdx-log.c:1081 vhdx_log_write_and_flush`); after reopening, the position starts at 0.
- An entry larger than the log buffer's free space, or a LogGuid already non-zero, fails the write (`qemu:block/vhdx-log.c:892 vhdx_log_write`, `qemu:block/vhdx-log.c:902 vhdx_log_write`, `qemu:block/vhdx-log.c:197 vhdx_log_write_sectors`).

## base: qemu-img create -f vhdx 64M

Block size 8 MiB, chunk ratio 512, 8 BAT entries. File length **8 388 608 (8 MiB)**. Offsets:

| Structure | Offset | Size |
|---|---|---|
| File identifier | 0 | signature 8 bytes + creator UTF-16 |
| Header 1 (sequence S) | 65536 (0x10000) | 4 KiB checksummed |
| Header 2 (sequence S+1, current) | 131072 (0x20000) | 4 KiB |
| Region table 1 | 196608 (0x30000) | 64 KiB |
| Region table 2 | 262144 (0x40000) | 64 KiB |
| Log | 1 MiB (0x100000) | 1 MiB, empty (LogGuid zero) |
| BAT | 2 MiB (0x200000) | 1 MiB region; 8 entries of 8 bytes, each 0x2 |
| Metadata table | 3 MiB (0x300000) | region 1 MiB |
| File Parameters / Size / Page 83 / Logical / Physical | 0x310000 / 0x310008 / 0x310010 / 0x310020 / 0x310024 | 8 / 8 / 16 / 4 / 4 |
| First payload block | none; the first write appends at 8 MiB (0x800000) | 8 MiB |

Checksums: headers random (sequence and GUIDs); region table CRC-32C **0x2c6fce83** (computed; both copies); metadata has none. (Offsets: `qemu:block/vhdx.c:1860 vhdx_create_new_region_table`.)

## base: qemu-img create -f vhdx -o subformat=fixed 64M

Same offsets and region table (CRC 0x2c6fce83) as the default base; File Parameters has LeaveBlocksAllocated; BAT entries 0..7 = **0x2 (ZERO, offset 0)**; file length **75 497 472 (72 MiB)**; data area 8 MiB to 72 MiB allocated but referenced by no entry (`qemu:block/vhdx.c:1777 vhdx_create_bat`).

## base: qemu-img create -f vhdx -o block_state_zero=off 64M

Dynamic. Same offsets and region table as the default base; BAT region not written (all entries 0, NOT_PRESENT); file length 8 MiB (`qemu:block/vhdx.c:1767 vhdx_create_bat`). Combined with `subformat=fixed`: entry i = 0x800000 + i x 0x800000, state 6 (0x800006, 0x1000006, ... 0x4000006), length 72 MiB, first payload block at 8 MiB.

## base: qemu-img create -f vhdx -o block_size=1M 64M

Dynamic. 64 BAT entries, each 0x2; chunk ratio 4096; BAT region still 1 MiB; offsets, region table CRC 0x2c6fce83, file length 8 MiB as in the default base; File Parameters BlockSize 0x100000; first write appends a 1 MiB block at 8 MiB (`qemu:block/vhdx.c:890 vhdx_calc_bat_entries`).

## reader: open order

`vhdx_open`: signature `vhdxfile` (8 bytes only; creator never read) else invalid; headers; log; region table; metadata; BAT size; BAT read; BAT entry check (`qemu:block/vhdx.c:1042 vhdx_open`, `qemu:block/vhdx.c:1059 vhdx_open`, `qemu:block/vhdx.c:1064 vhdx_open`, `qemu:block/vhdx.c:1069 vhdx_open`). Probing also uses only the signature (`qemu:block/vhdx.c:296 vhdx_probe`).

## reader: header choice

- A header is valid if the CRC over 4 KiB matches and signature `head` and Version 1; FileWriteGuid, DataWriteGuid, LogVersion, LogOffset are not part of validity (`qemu:block/vhdx.c:421 vhdx_parse_header`).
- One valid: used. None: refused ("No valid VHDX header found"). Both: the higher SequenceNumber (`qemu:block/vhdx.c:480 vhdx_parse_header`, `qemu:block/vhdx.c:484 vhdx_parse_header`).
- Equal sequence numbers: accepted (header 1) only if the two structs are byte-identical (the Disk2vhd case), else refused (`qemu:block/vhdx.c:498 vhdx_parse_header`). The defining text's rule differs: a candidate valid case.
- The current header's log region is registered for overlap checks; its LogOffset/LogLength are not checked here (`qemu:block/vhdx.c:506 vhdx_parse_header`).

## reader: header update on write

- The non-current header gets current sequence + 1, is written and becomes current; done twice (`qemu:block/vhdx.c:357 vhdx_update_header`, `qemu:block/vhdx.c:407 vhdx_update_headers`). The rest of the 4 KiB is read from disk and kept (`qemu:block/vhdx.c:311 vhdx_write_header`).
- If one copy was invalid at open, the update writes that copy's own signature, version, log offset and length with a fresh checksum, so it stays invalid; only the good copy remains valid (from the code, `unobserved`) (`qemu:block/vhdx.c:374 vhdx_update_header`).

## reader: log search

Preconditions in `vhdx_parse_log` (`qemu:block/vhdx-log.c:757 vhdx_parse_log`):
- LogOffset below 1 MiB or not 1 MiB-aligned: refused, even with an empty log (`qemu:block/vhdx-log.c:776 vhdx_parse_log`). LogVersion not 0: refused (`qemu:block/vhdx-log.c:783 vhdx_parse_log`).
- LogGuid zero, or LogLength 0: no replay (`qemu:block/vhdx-log.c:790 vhdx_parse_log`, `qemu:block/vhdx-log.c:794 vhdx_parse_log`). LogLength not a multiple of 1 MiB: refused (only when LogGuid is non-zero) (`qemu:block/vhdx-log.c:798 vhdx_parse_log`).

Entry validity (`qemu:block/vhdx-log.c:218 vhdx_log_hdr_is_valid`, `qemu:block/vhdx-log.c:594 vhdx_validate_log_entry`): `loge` signature; EntryLength not over the log, multiple of 4 KiB; SequenceNumber non-zero; LogGuid equals the current header's; DescriptorCount at most EntryLength/32; every descriptor `desc` or `zero`, its sequence equals the entry's, FileOffset 4 KiB-aligned, zero length a multiple of 4 KiB (`qemu:block/vhdx-log.c:275 vhdx_log_desc_is_valid`); CRC over descriptor sectors and data sectors (`qemu:block/vhdx-log.c:653 vhdx_validate_log_entry`). Data sectors' signature and sequence are **not** checked in the search; the Tail field is **never read**.

Search (`qemu:block/vhdx-log.c:674 vhdx_log_search`):
- Scans from offset 0, collects runs of consecutive entries; the run whose **first** entry has the highest sequence number is chosen (`qemu:block/vhdx-log.c:730 vhdx_log_search`).
- The second entry of a run is accepted with **any** non-zero sequence number: the +1 rule starts with the third, because the expected number is only set after an entry is accepted inside the inner loop (`qemu:block/vhdx-log.c:692 vhdx_log_search`, `qemu:block/vhdx-log.c:617 vhdx_validate_log_entry`, `qemu:block/vhdx-log.c:724 vhdx_log_search`).
- A rejected entry advances the scan by one sector, so an entry that starts a new run right after a sequence break is skipped as a run start (`qemu:block/vhdx-log.c:661 vhdx_validate_log_entry`).
- The scan stops when the read position wraps below the run start (`qemu:block/vhdx-log.c:735 vhdx_log_search`). A run filling the log exactly returns the position to the start rather than below it: possible endless loop (`unobserved`; guard candidate).
- LogGuid set but no valid entry: opens normally, log ignored (`qemu:block/vhdx-log.c:757 vhdx_parse_log`, `logs.valid` false).
- Stale-GUID entries are skipped by the GUID test (`qemu:block/vhdx-log.c:245 vhdx_log_hdr_is_valid`).

## reader: log replay

- Valid sequence and file opened read-only: refused with a hint to run `qemu-img check -r all` (`qemu:block/vhdx-log.c:813 vhdx_parse_log`); no in-memory replay.
- Read-write: first headers updated twice with new FileWriteGuid **and DataWriteGuid** (`qemu:block/vhdx-log.c:509 vhdx_log_flush`, `qemu:block/vhdx.c:1344 vhdx_user_visible_write`). A differencing child that records the parent's DataWriteGuid would no longer match after replay (inference).
- Per entry: FlushedFileOffset over current length: refused as truncated (`qemu:block/vhdx-log.c:529 vhdx_log_flush`). Each descriptor is applied: data = leading 8 bytes (from descriptor) + 4084 bytes + trailing 4; a data sector sequence mismatch gives EINVAL **after earlier entries or descriptors have already been written** (`qemu:block/vhdx-log.c:446 vhdx_log_flush_desc`). Data sector signature `data` is never checked (only written, `qemu:block/vhdx-log.c:856 vhdx_log_raw_to_le_sector`). Zero descriptors write zeros sector by sector.
- FileOffset of a descriptor is not bounded: it may point at headers, region tables or past the end (`qemu:block/vhdx-log.c:476 vhdx_log_flush_desc`). Guard candidate.
- LastFileOffset larger than the file: the file is extended (rounded up to 1 MiB) **only if LastFileOffset is not already 1 MiB-aligned**; an aligned larger value extends nothing (`qemu:block/vhdx-log.c:559 vhdx_log_flush`, `qemu:block/vhdx-log.c:561 vhdx_log_flush`).
- Then flush and headers rewritten with zero LogGuid (`qemu:block/vhdx-log.c:585 vhdx_log_flush`). The sample test expects `check -r all` to report 1 corruption fixed (`qemu:tests/qemu-iotests/070.out:10`).
- Loops and sizes: EntryLength 0 passes the header test (guard candidate, effect `unobserved`) (`qemu:block/vhdx-log.c:234 vhdx_log_hdr_is_valid`); log length is taken from the header without a file-size check.

## reader: region table

- Only the first table (192 KiB) is read; the second is never used, so a bad first table refuses the file (`qemu:block/vhdx.c:522 vhdx_open_region_tables`; `qemu:block/vhdx.c:1897 vhdx_create_new_region_table` is the only use of the second offset).
- CRC over 64 KiB, signature `regi`, EntryCount at most 2047 (`qemu:block/vhdx.c:558 vhdx_open_region_tables`).
- Each entry: offset and length multiples of 1 MiB, offset non-zero, no overlap with the log or earlier entries (`qemu:block/vhdx.c:573 vhdx_open_region_tables`, `qemu:block/vhdx.c:581 vhdx_open_region_tables`, `qemu:block/vhdx.c:231 vhdx_region_check`). Length zero and offsets past the end are accepted here.
- BAT and Metadata must each appear once; duplicate refused. **Required flag is not looked at for them** (qemu writes 0; the text requires 1: candidate valid case). Unknown entry: refused if Required, else ignored (`qemu:block/vhdx.c:611 vhdx_open_region_tables`). Either missing: refused.

## reader: metadata

- 64 KiB read at the metadata region offset; signature `metadata`; EntryCount x 32 at most 64 KiB - 32 (`qemu:block/vhdx.c:650 vhdx_parse_metadata`, `qemu:block/vhdx.c:677 vhdx_parse_metadata`). The region's length is not used.
- Known items: duplicates refused. Unknown item: refused only if IsRequired (`qemu:block/vhdx.c:750 vhdx_parse_metadata`). Known items' flags are never checked. IsUser is never read.
- The present set must be exactly the five base items: a missing one is "not supported", **and a Parent Locator item also makes the set differ**, so any file carrying one is refused, with or without HasParent (`qemu:block/vhdx.c:758 vhdx_parse_metadata`).
- Item offset and length are not validated; each value is read at region offset + item offset with a fixed size (guard candidate) (`qemu:block/vhdx.c:650 vhdx_parse_metadata`).
- HasParent without a Parent Locator: invalid (`qemu:block/vhdx.c:783 vhdx_parse_metadata`). So differencing images cannot be opened.
- LeaveBlocksAllocated has no effect on open. Virtual size over 64 TiB refused; no check that it is a multiple of the sector size (sectors = size/512, the rest is dropped); physical sector size is not validated (`qemu:block/vhdx.c:828 vhdx_parse_metadata`, `qemu:block/vhdx.c:1078 vhdx_open`).
- Block size 1 MiB to 256 MiB and power of two; **logical sector size must be 512; 4096 is refused "not supported"** (`qemu:block/vhdx.c:836 vhdx_parse_metadata`, `qemu:block/vhdx.c:843 vhdx_parse_metadata`).

## reader: BAT

- Entry count from virtual size (formula above; the differencing branch is unreachable); refused if more than BAT region length / 8 (`qemu:block/vhdx.c:1084 vhdx_open`). The buffer is the whole region length, read in one piece, with no file-size check beyond the read itself (`qemu:block/vhdx.c:1091 vhdx_open`; guard candidate: up to 4 GiB).
- Size 0: the count underflows to a large number; opening depends on the region length (`unobserved`) (`qemu:block/vhdx.c:890 vhdx_calc_bat_entries`).
- Unless opened for check, every entry with state FULLY_PRESENT is tested; any failure refuses the open (`qemu:block/vhdx.c:1107 vhdx_open`, `qemu:block/vhdx.c:907 vhdx_check_bat_entries`): offset over INT64_MAX - block size; offset at or past the file end; offset + block length past the end, where block length = min(block size, virtual bytes - index x block size) with the BAT index including bitmap slots (so only a final block may be short; past the first chunk the index is ahead of the block number, `qemu:block/vhdx.c:930 vhdx_check_bat_entries`); block overlapping the log, BAT or metadata (`qemu:block/vhdx.c:975 vhdx_check_bat_entries`).
- Not checked: other states' offsets; two entries pointing at one block (payload blocks are never registered); overlap with the 1 MiB header section (an entry at offset 0 overlaps only the log for blocks over 1 MiB, so with a 1 MiB block it passes) (`qemu:block/vhdx.c:907 vhdx_check_bat_entries`).
- The counter that skips bitmap slots counts only FULLY_PRESENT entries, so it skips the wrong ones; skipped entries are not overlap-checked (`qemu:block/vhdx.c:972 vhdx_check_bat_entries`).

## reader: read path by state

- Position: BAT index = block + block / chunk ratio (`qemu:block/vhdx.c:1142 vhdx_block_translate`). Reserved bits 3..19 of an entry are masked off.
- NOT_PRESENT (0), UNDEFINED (1), ZERO (2), UNMAPPED (3) and 5 (pre-release "unmapped"): zeros (`qemu:block/vhdx.c:1226 vhdx_co_readv`, `qemu:block/vhdx.c:1229 vhdx_co_readv`). The offset field of these entries is ignored.
- FULLY_PRESENT (6): read from file offset + position in block (`qemu:block/vhdx.c:1234 vhdx_co_readv`). Offset 0 is read at 0 without adding the position in the block (`qemu:block/vhdx.c:1173 vhdx_block_translate`), returning header bytes.
- PARTIALLY_PRESENT (7) and state 4: I/O error on access, not at open (`qemu:block/vhdx.c:1244 vhdx_co_readv`).
- HasParent: "not supported" (unreachable, open refuses) (`qemu:block/vhdx.c:1214 vhdx_co_readv`).
- Writes: states 0..3 and 5 allocate; 6 overwrites in place (offset below 1 MiB gives EFAULT); 4 and 7 give EIO (`qemu:block/vhdx.c:1399 vhdx_co_writev`, `qemu:block/vhdx.c:1460 vhdx_co_writev`).

## check: qemu-img check

- Driver check (`qemu:block/vhdx.c:2187 vhdx_co_check`): `corruptions_fixed` + 1 if the open replayed a log; then the BAT test above, counting into `corruptions` (one entry can count more than once, e.g. past the end and overlapping). Nothing else is examined (no headers, region tables, metadata, leaks, duplicate block offsets) and nothing is repaired: the `fix` mode is not used.
- Every other fault is found only at open: the file cannot be checked at all, exit 1 (`qemu:qemu-img.c:839 img_check` and the open failure path).
- Without `-r` the file is opened read-only (`BDRV_O_CHECK`, BAT test skipped at open), so a dirty log makes `check` fail: exit 1. `-r leaks` or `-r all` adds read-write, which replays the log at open (`qemu:qemu-img.c:667 img_check`, `qemu:qemu-img.c:734 img_check`).
- Exit codes: 0 good; 1 check not completed (including open failure); 2 corruptions; 3 leaks (VHDX never reports leaks); 63 unsupported format (not reached for VHDX) (`qemu:qemu-img.c:659 img_check`, `qemu:qemu-img.c:839 img_check`).
- After a repair the check runs again without repair; the report keeps the first run's fixed count (`qemu:tests/qemu-iotests/070.out:10`). The exit code comes from the second run, so a replay with a clean BAT exits 0.
- The documentation lists vhdx among the formats with checks (`qemu:docs/tools/qemu-img.rst:344`).
