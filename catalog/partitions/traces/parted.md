# parted 3.8: label `mac` (APM) on an image file, and GPT names

Pointers: `parted:<path>:line symbol`; `mac.c` and `gpt.c` are under `libparted/labels/`. Brackets give the stub IDs a section answers.
"Observed" = bytes of a run of the pinned build on a sparse 64 MiB file (2026-12-29); the rest is read from the code.

## mklabel mac [PARTITIONS-VAL-APM-001, PARTITIONS-VAL-APM-005, PARTITIONS-VAL-APM-007, PARTITIONS-VAL-APM-013]
- `parted -s disk.img mklabel mac` (parted:parted/parted.c:531 do_mklabel). A device under 256 sectors is refused (parted:libparted/labels/mac.c:268 mac_alloc).
- Makes `Apple` / `Apple_partition_map` at sectors 1..63 (size rounded to 64) (mac.c:220 _disk_add_part_map_entry) and one `Extra` / `Apple_Free` entry over the rest (observed: count 2, free 64..131071, status 0 on both).
- The whole 63-sector map is rewritten from a zeroed buffer on every write, so no stale entries survive (mac.c:1044 mac_write). A map larger than the entries in it (APM-005) is the normal result.
- Block 0: signature `45 52`, sbBlkSize = the device sector size, sbBlkCount = device sectors; other bytes of the old sector 0 are kept; the driver list is rebuilt from driver partitions, none here (mac.c:1022 write_block_zero).

## mkpart, name [PARTITIONS-VAL-APM-001, PARTITIONS-VAL-APM-002, PARTITIONS-VAL-APM-004, PARTITIONS-VAL-APM-011]
- `mkpart NAME [fstype] START END` (name first for `mac`) (parted:parted/parted.c:658 do_mkpart). `START`/`END` with `s` are exact sectors, END inclusive.
- Type and status from fstype: `hfs`/`hfs+` = `Apple_HFS`, status |= 0x7f; `hfsx` = `Apple_HFSX`, |= 0x7f; anything else (default `ext2`) = `Apple_UNIX_SVR2`, 0x33; boot flag = `Apple_Bootstrap`, 0x33 (mac.c:1183 mac_partition_set_system).
- A partition takes the lowest free number (map entry 1 = the map); free areas are then given the empty numbers in disk order, each named `Extra`, type `Apple_Free`, data count = length, status 0; the entry count covers all of them (mac.c:1415 mac_partition_enumerate; mac.c:959 _generate_raw_freespace_part; mac.c:1452 _disk_count_partitions). So map order differs from disk order when there is a gap before a partition (APM-004), and free entries lie between and after data (APM-002; observed).
- Name and type are cut to 31 bytes plus NUL, so parted never writes a 32-byte unterminated string (APM-011: pdisk.md, or field edit); bytes are stored as given; trailing spaces are stripped by `name` (mac.c:901 _generate_raw_part; mac.c:1331 mac_partition_set_name).
- `name N NEW` (parted:parted/parted.c:894 do_name). Observed: a 36-character name stored as its first 31.
- Data start is 0, data count = length (driver partitions keep theirs) (mac.c:901). A non-zero data start is a field edit (PARTITIONS-VAL-APM-012); parted itself refuses to open one (mac.c:495 _rawpart_analyse).

## set: flags [PARTITIONS-VAL-APM-014]
- `set N boot|root|swap|lvm|raid on|off`: boot = type `Apple_Bootstrap`, status 0x33 when no file system is detected; root and swap set the NAME to `root`/`swap`; lvm/raid set the type `Linux_LVM`/`Linux_RAID` (mac.c:1214 mac_partition_set_flag). No command sets other status bits: PARTITIONS-VAL-APM-014 patterns beyond 0x7f and 0x33 are pdisk (0x4000037f) or field edit.

## Map size and entry limit [PARTITIONS-VAL-APM-006]
- New maps are 63 sectors; parted keeps an existing map's size and refuses an add when it is full ("the partition map is too small") (mac.c:1415; mac.c:1534 mac_get_max_primary_partition_count). It has no resize command: more than 256 entries is pdisk `s` (pdisk.md).

## Sector size 4096 [PARTITIONS-VAL-APM-007]
- `PARTED_SECTOR_SIZE=4096 parted -s disk.img mklabel mac ...` (run-facts). Observed: block 0 `45 52 10 00 00 00 40 00` (block size 4096, 16384 blocks); entry N at byte N x 4096, only its first 512 bytes used; map 1..63; starts and lengths in 4096-byte blocks.
- On reading, a block 0 size that differs from the device's is taken over after a warning; a size not divisible by 512 is an error (mac.c:626 _disk_analyse_block_size).

## Block size 2048 with 512-byte entries, Apple_Void [PARTITIONS-VAL-APM-008, PARTITIONS-VAL-APM-002]
- On read the entry spacing ("ghost size") is the first of 1, 2, 4 .. 32 whose sector holds a map entry that is not `Apple_Void`; above 1, the other slots are written as `Apple_Void` copies (mac.c:674 _disk_analyse_ghost_size; mac.c:839 _pad_raw_part; mac.c:990 _generate_empty_part). parted cannot create such a label: `mklabel` always uses spacing 1 (mac.c:268).

## Damaged maps [PARTITIONS-INV-APM-001, PARTITIONS-DMG-APM-015, PARTITIONS-GRD-APM-016, PARTITIONS-GRD-APM-017, PARTITIONS-GRD-APM-018, PARTITIONS-INV-APM-011]
- parted writes none of these: field edits. As a reader it skips a counted entry with a bad signature, asks about a different count, errors on a length of 0, and adds each partition with an exact constraint, so overlap or out-of-disk fails the open (mac.c:707 mac_read; mac.c:495). Entry count = pmMapBlkCnt of entry 1 (mac.c:613 _rawpart_get_partmap_size).

## base: parted apm, 64 MiB, 2 data partitions [PARTITIONS-VAL-APM-001, PARTITIONS-VAL-APM-002, PARTITIONS-VAL-APM-004, PARTITIONS-VAL-APM-013]
```
truncate -s 64M disk.img
parted -s disk.img mklabel mac
parted -s disk.img mkpart data1 hfs+ 2048s 18431s mkpart data2 ext2 18432s 26623s
```
File 67108864 bytes, 131072 sectors of 512. Observed.
- Block 0 (byte 0): `45 52 02 00 00 02 00 00`, rest zero.

| entry (byte) | count (off 4) | start (8) | blocks (12) | name (16) | type (48) | data start/count (80/84) | status (88) |
|---|---|---|---|---|---|---|---|
| 1 (512) | 5 | 1 | 63 | Apple | Apple_partition_map | 0 / 63 | 0 |
| 2 (1024) | 5 | 2048 | 16384 | data1 | Apple_HFS | 0 / 16384 | 0x7f |
| 3 (1536) | 5 | 18432 | 8192 | data2 | Apple_UNIX_SVR2 | 0 / 8192 | 0x33 |
| 4 (2048) | 5 | 64 | 1984 | Extra | Apple_Free | 0 / 1984 | 0 |
| 5 (2560) | 5 | 26624 | 104448 | Extra | Apple_Free | 0 / 104448 | 0 |

Every entry byte from 92 on is zero. data1 is bytes 1048576..9437183; data2 9437184..13631487. No checksums. `parted print` lists 1, 2, 3 only (free entries are not partitions to it).

## GPT: name and rename [PARTITIONS-VAL-GPT-022, PARTITIONS-VAL-GPT-023]
- `name` converts to UCS-2LE and writes only the new units plus one NUL into the 36-unit array; it does not clear it first, so a shorter name over a longer one leaves old units after the NUL (PARTITIONS-VAL-GPT-023) (parted:libparted/labels/gpt.c:1702 gpt_partition_set_name; all 36 units go to disk, gpt.c near :1248). `unobserved` run.
- A name of 36 or more characters overflows the 72-byte buffer: warning "failed to translate partition name", with the units already converted left in place (36, no NUL) (gpt.c:1702). Non-BMP characters do not fit UCS-2 (`unobserved`).
- Recipe (PARTITIONS-VAL-GPT-023): `parted -s disk.img name 1 longoldname name 1 ab` on a GPT disk.
