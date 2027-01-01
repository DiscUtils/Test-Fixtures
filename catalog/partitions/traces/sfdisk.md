# sfdisk 2.42.4 (libfdisk), script input on an image file

Pointers: `dos.c`, `gpt.c`, `script.c`, `context.c`, `alignment.c`, `label.c`, `partition.c` are under `util-linux:libfdisk/src/`; `sfdisk.c` is `util-linux:disk-utils/`; `pt-mbr.h` is `util-linux:include/`.
Brackets give the stub IDs a section answers. "Field edit" means sfdisk and sgdisk code writes no such form.

## Sector size and geometry on a regular file [PARTITIONS-VAL-GPT-001, PARTITIONS-VAL-MBR-012]
- `--sector-size` accepts only 512, 1024, 2048, 4096, else error; it saves the size as both physical and logical (util-linux:disk-utils/sfdisk.c:2479 main).
- On device assignment the user size replaces the discovered one: total sectors = file size / new size, min and optimal I/O = sector size, alignment reset (util-linux:libfdisk/src/context.c:595 fdisk_assign_fd; util-linux:libfdisk/src/alignment.c:369 fdisk_apply_user_device_properties).
- A regular file has total = st_size / sector size, heads 255, sectors 63 (util-linux:libfdisk/src/alignment.c:483 fdisk_discover_geometry; alignment.c:198 recount_geometry).
- With 4096 every LBA in MBR, EBR and GPT counts 4096-byte sectors; the file is not marked with the size, so the reader must be told.
- sgdisk cannot make a 4096-byte table on a file (see sgdisk.md).

## Script lines and headers
- Run: `sfdisk [--sector-size N] disk.img < script`. Label = `-X`, else the existing label, else dos; a `label:` header overrides (util-linux:disk-utils/sfdisk.c:1826 command_fdisk).
- Headers: `label`, `unit` (only `sectors`), `label-id`, `device`, `grain`, `first-lba`, `last-lba`, `table-length`, `sector-size` (multiple of 512); an unknown one is ignored with a warning (util-linux:libfdisk/src/script.c:775 parse_line_header).
- Headers are applied when the first partition line is read, or at EOF when a label is forced and there are no lines (util-linux:disk-utils/sfdisk.c:1826 command_fdisk). If the script `sector-size` differs from the device, `first-lba` and `last-lba` are ignored; `grain` must be a multiple of 512 and is raised to at least the physical/minimum I/O size; then the label is created; `table-length` calls the GPT resize, which fails with EINVAL on dos (util-linux:libfdisk/src/script.c:1549 fdisk_apply_script_headers; gpt.c:2854 fdisk_gpt_set_npartitions). `--force` drops `last-lba` (sfdisk.c:1826).
- Fields: `start=`, `size=`, `type=`/`Id=`, `bootable`, `attrs=`, `uuid=`, `name=`; partno, start and end follow the default when absent (util-linux:libfdisk/src/script.c:1136 parse_line_nameval).
- A plain number in `start=`/`size=` is sectors (a numeric size is exact); a suffixed value is bytes divided by sector size (util-linux:libfdisk/src/script.c:1012 parse_start_value; script.c:1069 parse_size_value).
- A failing line in non-interactive mode aborts and nothing is written; the table is written once at EOF, never with `--no-act` (util-linux:disk-utils/sfdisk.c:650 write_changes; sfdisk.c:1826).

## Alignment defaults
- Grain = max(optimal I/O, 1 MiB); if the disk is smaller than 4 grains, the physical sector size (util-linux:libfdisk/src/alignment.c:645 topology_get_grain).
- first_lba = 1 MiB / sector size: 2048 at 512, 256 at 4096 (util-linux:libfdisk/src/alignment.c:605 topology_get_first_lba). last_lba = total - 1 before the label adjusts it (alignment.c:691 fdisk_reset_alignment).
- Alignment helpers: util-linux:libfdisk/src/alignment.c:75 fdisk_align_lba; alignment.c:138 fdisk_align_lba_in_range.

## Guards before writing [PARTITIONS-VAL-GPT-031]
- A piped script does not wipe inside new partitions (wipe AUTO needs a tty) (util-linux:disk-utils/sfdisk.c:1768 wipe_partition); collision signatures of an old table are wiped unless `--wipe never` (sfdisk.c:1826, follow_wipe_mode). Which bytes libblkid wipes over an old GPT is `unobserved`.
- "All partitions used" once no unused slot and no container is left (util-linux:disk-utils/sfdisk.c:1632 has_container_or_unused).
- `label: dos` over a GPT disk builds a new MBR in a zeroed buffer with no 0xEE entry (util-linux:libfdisk/src/dos.c:683 dos_create_disklabel). Whether the GPT headers survive depends on the wipe step above (`unobserved`); with `--wipe never` sfdisk code does not erase them.
- The reverse form (GPT with LBA 0 zeroed or without 0xEE): sfdisk's probe then does not take the disk as GPT (util-linux:libfdisk/src/gpt.c:1647 gpt_probe_label; gpt.c:896 valid_pmbr). Make it by field edit, or `sgdisk -m` / `-z` (sgdisk.md).

## dos: creating the label
- `label-id:` is parsed base 16, else random; the sector buffer is zeroed (boot-bits protection may keep the first 440/446 bytes); ID at byte 440 LE, bytes 444-445 zero, 55 AA at 510 (util-linux:libfdisk/src/dos.c:683 dos_create_disklabel).
- dos ignores `first-lba`, `last-lba`, `table-length` (no use in dos.c). Compatibility mode only changes dos.c:914 dos_reset_alignment.

## dos: primary and extended partitions [PARTITIONS-VAL-MBR-008, PARTITIONS-INV-MBR-008, PARTITIONS-GRD-MBR-028]
- Limit 60 partitions (util-linux:libfdisk/src/dos.c:20 MAXIMUM_PARTS).
- A start inside the extended partition adds a logical (partno below 5 refused); a start outside is a primary; a second extended partition is refused "Extended partition already exists."; all four slots used and an explicit start outside the extended gives "All primary partitions are in use." (util-linux:libfdisk/src/dos.c:1870 dos_add_partition). Lines take the first unused slot.
- The extended partition may be slot 1 (first line `type=5`), with primaries after it, or with slots left empty; logicals still number from 5 (dos.c:1870).
- Primary range is first_lba .. min(total-1, 0xFFFFFFFE) (util-linux:libfdisk/src/dos.c:1245 get_disk_ranges). Default type 0x83; a used slot gives "Partition N is already defined" (dos.c:1290 add_partition).
- Explicit start at or above 1 but below first_lba lowers first_lba to 1 for this and later lines (dos.c:1290 add_partition). A start outside the free range: "Start sector N out of range." (dos.c:1042 get_start_from_user). A numeric size larger than the free area: "No free sectors available." (dos.c:1290).
- So an extended partition at LBA 0 cannot be created (first usable start is 1); PARTITIONS-GRD-MBR-028 is a field edit.
- End: default = last free sector; numeric size: start + size - 1 exactly; a suffixed size is aligned at the end when alignment is required (dos.c:1290).
- Entry: boot 0x80 or 0, type, start relative to the table's sector, size; CHS from absolute start and end with 255/63, clamped to cylinder 1023 (util-linux:libfdisk/src/dos.c:1005 set_partition; util-linux:include/pt-mbr.h:65 dos_partition_sync_chs). Types 05, 0F, 85 all mark extended.

## dos: logical partitions and the EBR chain [PARTITIONS-VAL-MBR-001, PARTITIONS-VAL-MBR-002, PARTITIONS-VAL-MBR-002, PARTITIONS-VAL-MBR-003, PARTITIONS-VAL-MBR-004, PARTITIONS-VAL-MBR-005, PARTITIONS-VAL-MBR-007, PARTITIONS-VAL-MBR-009, PARTITIONS-VAL-MBR-010, PARTITIONS-MBR-015, PARTITIONS-MBR-023, PARTITIONS-VAL-MBR-011, PARTITIONS-VAL-MBR-012, PARTITIONS-INV-MBR-004]
- First logical's EBR is the extended partition's first sector whatever its start; a later EBR is start - first_lba (bumped by one if it would equal the extended start) (util-linux:libfdisk/src/dos.c:1290 add_partition). So entry 1 of each EBR has a start relative to that EBR (normally first_lba), and a logical never has relative start 0 (INV-MBR-004 is a field edit).
- Used areas for logicals are [start - first_lba, end], so the next logical needs start >= previous end + 1 + first_lba (dos.c:1191 find_first_free_sector_in_range).
- EBR buffer is a zeroed sector; entry 1 (byte 446) = data, entry 2 (byte 462) = link (util-linux:libfdisk/src/dos.c:1558 add_logical).
- Link in the previous EBR: type always 0x05 (also under extended 0x0F/0x85), boot 0, start = new EBR - extended start, size = new logical's end - new EBR + 1 (dos.c:1290). The last EBR's entry 2 stays zero; entries 3 and 4 are zero.
- Numbering is chain order = creation order. A later line with a lower free start gives a link pointing to a lower LBA (MBR-009); the first-created logical stays at the extended start.
- Write: MBR if changed, then (nparts_max <= 4, extended present and changed) an empty EBR with 55 AA at the extended start, then each changed EBR with 55 AA at bytes 510-511 (util-linux:libfdisk/src/dos.c:2134 dos_write_disklabel; dos.c:2115 write_sector writes one whole sector).
- Extended with no logicals: that empty EBR (PARTITIONS-VAL-MBR-005). sfdisk always signs it, so MBR-015 is a field edit. With 4096-byte sectors the empty EBR is written from a 512-byte stack array, so bytes 512-4095 are `unobserved` stack content (dos.c:2134).
- At most 60 partitions, so up to 56 logicals with one primary entry used by the extended; 6+ logicals give number 10 and up (MBR-023). A chain over 60 (MBR-011) is a field edit.
- Primary and extended ends are capped at 0xFFFFFFFE (dos.c:1245), so a logical starting past 2^32 sectors (PARTITIONS-VAL-MBR-010) is a field edit.
- Link sizes are written exact; a wrong one (PARTITIONS-VAL-MBR-011) is a field edit, or the stale size left by `--reorder` below.
- MBR-002/003: `type=f` or `type=85` on the extended line.

## dos: reading and repairing the chain [PARTITIONS-GRD-MBR-028, PARTITIONS-GRD-MBR-029, PARTITIONS-GRD-MBR-030, PARTITIONS-INV-MBR-005, PARTITIONS-INV-MBR-006, PARTITIONS-INV-MBR-007, PARTITIONS-INV-MBR-008, PARTITIONS-GRD-MBR-031, PARTITIONS-INV-MBR-011, PARTITIONS-VAL-MBR-006, PARTITIONS-MBR-008]
- Probe needs 55 AA on the MBR; extra extended entries are ignored "Ignoring extra extended partition N" (util-linux:libfdisk/src/dos.c:936 dos_probe_label). Geometry is derived from existing CHS (dos.c:812 get_partition_table_geometry).
- Extended start 0: "Bad offset in primary extended partition", no walk (util-linux:libfdisk/src/dos.c:524 read_extended).
- Walk: at 60 partitions "Omitting partitions after #N. They will be deleted if you save"; next EBR = extended start + link start; a next outside the extended partition stops the walk; a read failure ends it; no 55 AA check in the walk (dos.c:524 read_extended). A loop is bounded by the 60 cap.
- All four entries are scanned (size != 0): the first extended type is the link ("Extra link pointer" for more), the first other type the data ("Ignoring extra data"); entries are taken by type, not by slot (dos.c:524). A trailing empty EBR and size-0 partitions are dropped (dos.c:524).
- An EBR with a bad signature: "Invalid flag 0x.... of EBR ... will be corrected by w(rite)", marked changed and rewritten with 55 AA on the next write (dos.c:936, dos.c:2134).
- Logical ends beyond the extended partition or disk: no check is in the walk (dos.c:524).
- No sfdisk operation creates a loop, a link outside the extended partition, junk entries, two links, two extended entries, or a link-first EBR: all field edits.

## dos: deleting a logical partition [PARTITIONS-VAL-MBR-006, PARTITIONS-MBR-027]
- `sfdisk --delete disk.img N...` (no numbers = all), then write (util-linux:disk-utils/sfdisk.c:989 command_delete; util-linux:libfdisk/src/partition.c:1565 fdisk_delete_partition; no wipe). An unused N is EINVAL (util-linux:libfdisk/src/dos.c:509 dos_delete_partition). Later logicals renumber down.
- All cases: util-linux:libfdisk/src/dos.c:409 delete_partition.
- Delete the extended partition: all logicals go; EBR sectors stay as stale data.
- Delete the last of several logicals: the previous EBR's link is zeroed; the old EBR stays, signed.
- Delete a middle logical: previous link gets the deleted EBR's link entry; its LBA fields are right but its CHS is computed against the deleted EBR's position instead of the extended start (dos.c:466). Base example (delete 6): EBR1 entry 2 = `00 d7 14 04 05 3e 38 06 00 78 00 00 00 58 00 00`, where a consistent CHS would be `00 f2 30 03 05 5a 15 05 ...`.
- Delete the first logical when others exist: the second logical's data moves into the EBR at the extended start (start = absolute - extended start) keeping the second EBR's link; the second's old EBR stays stale. The first EBR's data entry is therefore NOT empty.
- Delete the only logical: data entry cleared; an empty signed EBR is written at the extended start.
- So an EBR with an empty data entry and a used link (MBR-007) is not made by sfdisk delete; use a field edit (zero entry 1 of the first EBR). fdisk uses the same libfdisk delete; parted is not traced here.

## dos: reorder [PARTITIONS-VAL-MBR-011, PARTITIONS-MBR-028]
- `sfdisk --reorder disk.img` (`-r`); if already ordered nothing is written (util-linux:disk-utils/sfdisk.c:1026 command_reorder).
- Primaries (extended included) swap MBR slots into start order; the extended index is not updated (util-linux:libfdisk/src/dos.c:2584 dos_reorder; dos.c:2237 wrong_p_order).
- Logicals: EBRs sorted by position and the data entries swapped so starts ascend, each recomputed relative to its EBR with CHS resynced; EBR positions never move; a link is rewritten only if its start differs; the last link is cleared (dos.c:2506 fix_chain_of_logicals; dos.c:2483 cmp_ebr_offsets). So after a data swap a link whose start is unchanged keeps a stale size (PARTITIONS-VAL-MBR-011).
- Recipe (MBR-028): create two logicals with the second line at the lower start, then `sfdisk --reorder`.

## gpt: creating the label [PARTITIONS-GPT-004, PARTITIONS-VAL-GPT-004, PARTITIONS-VAL-GPT-005, PARTITIONS-VAL-GPT-007, PARTITIONS-VAL-GPT-010]
- Entry count = `table-length` or 128 (reduced if the disk is too small); array sectors = ceil(n*128/S); first usable must be >= array sectors + 2 and last usable <= total - 2 - array sectors, else "First LBA specified by script is out of range." (same for last-lba); default last = total-2-sectors, default first = 2048 (256 at 4096) (util-linux:libfdisk/src/gpt.c:383 gpt_calculate_sizeof_entries .. gpt.c:450; gpt.c:748 count_first_last_lba).
- Header: signature, revision 0x00010000, HeaderSize 92, entry size 128, disk GUID from `label-id` else random, stored mixed-endian (util-linux:libfdisk/src/gpt.c:838 gpt_mknew_header). Primary AlternateLBA = total-1, array at LBA 2; backup at total-1, array at total-1-sectors (gpt.c:625 gpt_mknew_header_common).
- `table-length: 9`, `56`, `256` and so on are accepted through fdisk_gpt_set_npartitions (gpt.c:2854), which recalculates the usable range; CRC covers n*128 bytes (gpt.c:1080 gpt_recompute_crc) (GPT-008).
- Revision other than 1.0 and HeaderSize other than 92 are never written (GPT-004, GPT-005: field edits).

## gpt: adding partitions
- Slot = first unused (util-linux:libfdisk/src/partition.c:738 fdisk_partition_next_partno); default type 0FC63DAF-8483-4772-8E79-3D69D8477DE4 (util-linux:libfdisk/src/gpt.c:2390 gpt_add_partition).
- Explicit start must be free and usable, else "Sector N already used."; a default start is the first aligned sector of the largest free area, not the first free one; "No enough free sectors" if that is under one grain (gpt.c:1468 find_first_available; gpt.c:1577 find_first_in_largest; gpt.c:2390).
- End = start + size - 1 for numeric sizes (suffixed aligned); default = end of the free area; beyond last usable is refused (gpt.c:2390).
- `uuid=` else random; `name=` stored UTF-16LE, max 36 units, non-BMP refused (gpt.c:277 gpt_entry_set_name); `attrs=` RequiredPartition bit 0, NoBlockIOProtocol bit 1, LegacyBIOSBootable bit 2, GUID:48..63 (gpt.c:1814 gpt_entry_attrs_from_string).

## gpt: writing and the protective MBR [PARTITIONS-VAL-GPT-002, PARTITIONS-VAL-GPT-003, PARTITIONS-DMG-GPT-009, PARTITIONS-VAL-GPT-011]
- Refused if AlternateLBA > total-1 or < total-1 (checked before minimizing) or partitions overlap (util-linux:libfdisk/src/gpt.c:2168 gpt_write_disklabel).
- Order: backup array, backup header, primary array, primary header, PMBR (not for a hybrid). An interrupted update therefore leaves a NEW backup and OLD primary; the stub PARTITIONS-DMG-GPT-009 order (primary new, backup old) is made by combining two images (gpt.c:2168).
- New PMBR: entry 1 boot 0, CHS start 00 02 00, type EE, CHS end FF FF FF, LBA 1, size min(total-1, 0xFFFFFFFF), other records and disk signature zero (util-linux:libfdisk/src/gpt.c:484 gpt_mknew_pmbr; gpt.c:2106 gpt_write_pmbr; write skipped if the sector is identical). Only slot 1 (GPT-002: field edit).
- GPT-003: sfdisk writes only total-1 (capped) and rewrites the PMBR on the next write; other values are field edits or growing the file.
- PARTITIONS-VAL-GPT-011: `sfdisk --activate disk.img 1` on a GPT disk toggles the boot flag of the PMBR entry (refused for hybrid) (util-linux:disk-utils/sfdisk.c:910 command_activate). A later GPT write rewrites the PMBR with boot 0 (gpt.c:2106). parted's pmbr_boot is not needed.

## gpt: reading, repair, delete, reorder [PARTITIONS-VAL-GPT-008, PARTITIONS-GPT-010, PARTITIONS-GRD-GPT-032, PARTITIONS-DMG-GPT-033, PARTITIONS-DMG-GPT-034, PARTITIONS-CHK-GPT-035, PARTITIONS-INV-GPT-005, PARTITIONS-CHK-GPT-036, PARTITIONS-GRD-GPT-037, PARTITIONS-INV-GPT-008, PARTITIONS-CHK-GPT-036, PARTITIONS-INV-GPT-010, PARTITIONS-DMG-GPT-038]
- A PMBR is required, else the disk is not read as GPT (util-linux:libfdisk/src/gpt.c:896 valid_pmbr; gpt.c:1647 gpt_probe_label).
- A header is valid only with: signature, 92 <= HeaderSize <= sector, header CRC, MyLBA = LBA read, entry size >= 128, FirstUsable <= LastUsable <= last LBA, array CRC (gpt.c:1173 gpt_read_header; gpt.c:1129 gpt_check_lba_sanity). On a header CRC mismatch gpt.c:1095 gpt_check_header_crc can retry with a recomputed array CRC only when entries are passed.
- Primary from LBA 1; backup from AlternateLBA if the primary is good, else from the last LBA; with one good copy the other is rebuilt from it and written on the next write ("The backup/primary GPT table is corrupt...") (gpt.c:1647). If AlternateLBA is not at the end (grown or cut file): "problem will be corrected by write", AlternateLBA and backup array are moved, LastUsable = total-2-sectors; the old backup is not erased (gpt.c:1698; gpt.c:517 gpt_fix_alternative_lba).
- GPT-009: make by enlarging the file without running a writer. PARTITIONS-GRD-GPT-032..010 and -018 (cut file) are field edits or truncation; sfdisk never writes them. The PMBR entry always starts at LBA 1 (INV-GPT-010: field edit).
- Delete zeroes the entry without renumbering and recomputes CRCs (gpt.c:2360 gpt_delete_partition). `--reorder` sorts entries by start, unused last (gpt.c:3156 gpt_reorder).
- GPT-010: a gap between backup array and backup header is not made by sfdisk (array always directly before the header); use sgdisk -k (sgdisk.md).

## gpt: --relocate [PARTITIONS-GPT-010]
- `sfdisk --relocate gpt-bak-std|gpt-bak-mini disk.img`; anything else "unsupported relocation operation" (util-linux:disk-utils/sfdisk.c:1486 command_relocate).
- mini: with E = end of the last used partition and S = array sectors, the disk is treated as E+S+3 sectors: backup header at E+S+2, backup array at E+2, LastUsable = E+1 (512: header E+34; base GPT above: header 49185, array 49153); primary AlternateLBA updated; the old backup at the disk end stays; PMBR size still total-1 (util-linux:libfdisk/src/gpt.c:563 gpt_calculate_minimal_size; gpt.c:607 gpt_minimize_alternative_lba; gpt.c:2168).
- Applying mini twice fails the write check (AlternateLBA < total-1) with EINVAL (code-derived, gpt.c:2168). Any other later sfdisk write moves the backup back to the end (gpt.c:1698). std: the probe fixes AlternateLBA, then writes.

## base: sfdisk dos, 64 MiB, 2 primary + extended with 3 logical
```
truncate -s 64M disk.img; sfdisk disk.img <<EOF
label: dos
label-id: 0x12345678
unit: sectors
start=2048,  size=16384, type=83
start=20480, size=8192,  type=7
start=32768, size=94208, type=5
start=34816, size=10240, type=83
start=49152, size=12288, type=b
start=65536, size=20480, type=82
EOF
```
File 67108864 bytes, 131072 sectors of 512. Computed from the code paths above (dos.c:1290, dos.c:1005, pt-mbr.h:65), not run. MBR: ID `78 56 34 12` at 440, 55 AA at 510; entry 4 zero.

| entry (byte) | start | size | end | type | 16 bytes |
|---|---|---|---|---|---|
| 1 (446) | 2048 | 16384 | 18431 | 83 | 00 20 21 00 83 25 24 01 00 08 00 00 00 40 00 00 |
| 2 (462) | 20480 | 8192 | 28671 | 07 | 00 46 06 01 07 c8 07 01 00 50 00 00 00 20 00 00 |
| 3 (478) | 32768 | 94208 | 126975 | 05 | 00 0a 09 02 05 e6 1f 07 00 80 00 00 00 70 01 00 |

Free: 18432-20479, 28672-32767, 126976-131071.

| EBR (LBA, byte) | entry 1 rel start, size, type (absolute) | entry 1 bytes | entry 2 rel start (from 32768), size | entry 2 bytes |
|---|---|---|---|---|
| 1 (32768, 16777216) | 2048, 10240, 83 (34816-45055) | 00 2a 29 02 83 cd 0b 02 00 08 00 00 00 28 00 00 | 14336, 14336 | 00 ed 2c 02 05 d2 0f 03 00 38 00 00 00 38 00 00 |
| 2 (47104, 24117248) | 2048, 12288, 0b (49152-61439) | 00 0f 0d 03 0b d2 0f 03 00 08 00 00 00 30 00 00 | 30720, 22528 | 00 f2 30 03 05 5a 15 05 00 78 00 00 00 58 00 00 |
| 3 (63488, 32505856) | 2048, 20480, 82 (65536-86015) | 00 14 11 04 82 5a 15 05 00 08 00 00 00 50 00 00 | zero | zero |

Entries 3 and 4 of every EBR are zero; each EBR has 55 AA at byte 510. No checksums in MBR/EBR. Bytes 0-439 of the MBR are `unobserved` beyond being whatever the zeroed/protected buffer holds.

## base: sfdisk dos, 64 MiB, 4096-byte sectors [PARTITIONS-VAL-MBR-012]
```
truncate -s 64M disk.img; sfdisk --sector-size 4096 disk.img <<EOF
label: dos
label-id: 0x12345678
start=256,  size=2048,  type=83
start=2560, size=1024,  type=7
start=4096, size=11776, type=5
start=4352, size=1280,  type=83
start=6144, size=1536,  type=b
start=8192, size=2560,  type=82
EOF
```
16384 sectors; file 67108864 bytes; MBR at byte 0 (ID at 440, 55 AA at 510). Computed, not run.

| entry | start | size | end | 16 bytes |
|---|---|---|---|---|
| 1 | 256 | 2048 | 2303 | 00 04 05 00 83 24 24 00 00 01 00 00 00 08 00 00 |
| 2 | 2560 | 1024 | 3583 | 00 28 29 00 07 38 38 00 00 0a 00 00 00 04 00 00 |
| 3 | 4096 | 11776 | 15871 | 00 41 02 00 05 fb 3b 00 00 10 00 00 00 2e 00 00 |

| EBR (LBA, byte) | entry 1 rel, size (absolute) | entry 1 bytes | entry 2 rel, size | entry 2 bytes |
|---|---|---|---|---|
| 1 (4096, 16777216) | 256, 1280 (4352-5631) | 00 45 06 00 83 59 19 00 00 01 00 00 00 05 00 00 | 1792, 1792 | 00 5d 1e 00 05 79 39 00 00 07 00 00 00 07 00 00 |
| 2 (5888, 24117248) | 256, 1536 (6144-7679) | 00 61 22 00 0b 79 39 00 00 01 00 00 00 06 00 00 | 3840, 2816 | 00 7d 3e 00 05 aa 2a 00 00 0f 00 00 00 0b 00 00 |
| 3 (7936, 32505856) | 256, 2560 (8192-10751) | 00 82 03 00 82 aa 2a 00 00 01 00 00 00 0a 00 00 | zero | zero |

Each EBR is a 4096-byte sector with 55 AA at bytes 510-511. CHS is computed from the 4096-byte LBAs with 255/63.

## base: sfdisk gpt, 64 MiB, 2 partitions
```
truncate -s 64M disk.img; sfdisk disk.img <<EOF
label: gpt
label-id: 11111111-2222-3333-4444-555555555555
start=2048,  size=16384, type=0FC63DAF-8483-4772-8E79-3D69D8477DE4, uuid=A1111111-B222-4333-8444-C55555555551, name="root"
start=40960, size=8192,  type=EBD0A0A2-B9E5-4433-87C0-68B6B72699C7, uuid=A1111111-B222-4333-8444-C55555555552, name="data", attrs="RequiredPartition GUID:60"
EOF
```
File 67108864 bytes. CRCs computed from the field values above, not run.
- PMBR (LBA 0): entry 1 `00 00 02 00 ee ff ff ff 01 00 00 00 ff ff 01 00`, 55 AA.
- Primary header LBA 1 (byte 512): MyLBA 1, Alternate 131071, FirstUsable 2048, LastUsable 131038, array LBA 2, 128 x 128, HeaderCRC 0x5c475ac6, ArrayCRC 0x1fdb5323.
- Primary array LBA 2..33 (byte 1024, 16384 bytes). Entry 1: LBA 2048-18431 (byte 1048576, 8388608 bytes), attrs 0. Entry 2: 40960-49151 (byte 20971520, 4194304 bytes), attrs 0x1000000000000001.
- Backup array LBA 131039..131070 (byte 67091968); backup header LBA 131071 (byte 67108352): MyLBA 131071, Alternate 1, array LBA 131039, HeaderCRC 0xd24b9603, same ArrayCRC.
- Free: 18432-40959, 49152-131038.

## base: sfdisk gpt, 64 MiB, 4096-byte sectors [PARTITIONS-VAL-GPT-001]
Command `sfdisk --sector-size 4096 disk.img`, script as above but `start=256, size=2048` and `start=5120, size=1024`. File 67108864 bytes, 16384 sectors. CRCs computed, not run.
- PMBR: `00 00 02 00 ee ff ff ff 01 00 00 00 ff 3f 00 00`.
- Primary header LBA 1 (byte 4096): Alternate 16383, FirstUsable 256, LastUsable 16378, array LBA 2, HeaderCRC 0x1c50b43e, ArrayCRC 0x31e9897b.
- Array: 4 sectors, LBA 2..5 (byte 8192). Entry 1: 256-2303 (byte 1048576, 8388608 bytes); entry 2: 5120-6143 (byte 20971520, 4194304 bytes).
- Backup array LBA 16379..16382 (byte 67088384); backup header LBA 16383 (byte 67104768): HeaderCRC 0xfc741a59.

## --label-nested dos: hybrid MBR [PARTITIONS-VAL-GPT-028, PARTITIONS-VAL-GPT-029]
- `-Y dos` makes a child context over LBA 0 that probes the existing protective MBR as dos; only that sector is edited, the GPT is not touched (util-linux:disk-utils/sfdisk.c:239; util-linux:libfdisk/src/context.c:147 fdisk_new_nested_context).
- A plain script run would CREATE a new dos label at the first partition line, losing the 0xEE entry; `-N n` or `--append` skip that step (sfdisk.c:1826 command_fdisk).
- In a dos context under GPT, a primary may start at LBA 1 and grain is 1 (util-linux:libfdisk/src/dos.c:1317; dos.c:1968). The 0xEE covers the disk, so shrink it first:
  `echo 'size=2047' | sfdisk -Y dos -N 1 disk.img`, then `echo 'start=2048, size=16384, type=83' | sfdisk -Y dos --append disk.img` (second entry goes to slot 2). Recipe is code-derived, `unobserved` run (dos.c:2363 dos_set_partition sets size and CHS; no check for hybrid use).
- A later `sfdisk` GPT write on a hybrid writes the GPT only and warns, leaving the MBR as is (util-linux:libfdisk/src/gpt.c:2168 gpt_write_disklabel). Entries are written with the CHS and boot flag rules of "dos: primary and extended partitions", so `bootable` gives 0x80.

## Entry forms: dos slots, boot flag, empty table [PARTITIONS-VAL-MBR-014, PARTITIONS-VAL-MBR-015, PARTITIONS-VAL-MBR-016, PARTITIONS-VAL-MBR-018, PARTITIONS-VAL-MBR-019, PARTITIONS-VAL-MBR-020, PARTITIONS-VAL-MBR-021, PARTITIONS-VAL-MBR-022, PARTITIONS-VAL-MBR-024, PARTITIONS-VAL-MBR-025, PARTITIONS-MBR-046, PARTITIONS-VAL-MBR-023, PARTITIONS-VAL-MBR-017, PARTITIONS-CHK-MBR-032, PARTITIONS-GRD-MBR-033, PARTITIONS-GRD-MBR-034, PARTITIONS-INV-MBR-016]
- A line `disk.img3 : start=..., size=..., type=..` fills slot 3 (the trailing number of the name), leaving others empty (PARTITIONS-VAL-MBR-015) or out of disk order (PARTITIONS-VAL-MBR-016) (util-linux:libfdisk/src/script.c:840 partno_from_devname; script.c:1136). `bootable` sets 0x80 on that line's entry (PARTITIONS-VAL-MBR-014); `label-id:` sets the disk signature (PARTITIONS-VAL-MBR-018); `type=da` any byte (PARTITIONS-VAL-MBR-019).
- `label: dos` with no partition lines writes an empty table with its ID (PARTITIONS-VAL-MBR-021) (sfdisk.c:1826, "create empty disk label").
- Large starts (PARTITIONS-VAL-MBR-025, MBR-046) need only a big sparse file; 4096-byte sectors: the base above (PARTITIONS-VAL-MBR-023).
- Not writable: start 0 (PARTITIONS-VAL-MBR-020), end above 2^32 (PARTITIONS-VAL-MBR-022, ends capped at 0xFFFFFFFE), boot byte other than 0/0x80 (PARTITIONS-VAL-MBR-024): field edits (util-linux:libfdisk/src/dos.c:1245 get_disk_ranges; dos.c:1290).
- sfdisk always writes 55 AA and CHS that match the LBAs, and refuses a primary that overlaps or ends past the disk: stale or saturated CHS (PARTITIONS-VAL-MBR-017), a bad signature (PARTITIONS-CHK-MBR-032), past the end (INV-MBR-015; or truncate the file) and overlap (INV-MBR-016) are field edits (dos.c:1005 set_partition; dos.c:2134; dos.c:1290).

## Entry forms: gpt attrs, name, type, uuid, gaps [PARTITIONS-VAL-GPT-013, PARTITIONS-VAL-GPT-014, PARTITIONS-VAL-GPT-016, PARTITIONS-VAL-GPT-017, PARTITIONS-VAL-GPT-019, PARTITIONS-VAL-GPT-022, PARTITIONS-VAL-GPT-023, PARTITIONS-VAL-GPT-024, PARTITIONS-VAL-GPT-025, PARTITIONS-VAL-GPT-026, PARTITIONS-VAL-GPT-026, PARTITIONS-VAL-GPT-027, PARTITIONS-INV-GPT-024, PARTITIONS-INV-GPT-025]
- `attrs="RequiredPartition NoBlockIOProtocol LegacyBIOSBootable GUID:48,63"` sets bits 0, 1, 2 and 48..63 and REPLACES the whole value; other bits are refused "unsupported GPT attribute bit" (util-linux:libfdisk/src/gpt.c:1814 gpt_entry_attrs_from_string). PARTITIONS-VAL-GPT-026 = `GUID:60,62,63` plus RequiredPartition; bit 1 is NoBlockIOProtocol (PARTITIONS-VAL-GPT-026); bits 3..47 need `sgdisk -A`.
- `name="..."`: UTF-8 to UTF-16LE, cut at 36 units, the whole array rewritten (no old tail). Characters above U+FFFF and encoded surrogates are rejected; on a new partition the name then stays empty without an error (gpt.c:277 gpt_entry_set_name; gpt.c:2647). So PARTITIONS-VAL-GPT-022, PARTITIONS-VAL-GPT-024 (BMP only) and PARTITIONS-VAL-GPT-027 (quoted trailing spaces) work; emoji and PARTITIONS-VAL-GPT-025 need sgdisk (sgdisk.md). Escape handling inside quotes is `unobserved`.
- `type=` any GUID (GPT-025), `uuid=` any GUID, `size=1` one sector (PARTITIONS-VAL-GPT-013). `-N n` or `disk.img5 : ...` sets slot 5 (GPT-022, GPT-024); slot above 128 needs `table-length: 256` first (GPT-027).
- `--part-attrs`, `--part-label`, `--part-type`, `--part-uuid` change an existing entry through the same setters (gpt.c:1947 gpt_set_partition).
- Refused, so field edit: start below FirstUsableLBA or end past LastUsableLBA (gpt.c:1947; INV-GPT-024), overlap (gpt.c:2168; INV-GPT-025).
