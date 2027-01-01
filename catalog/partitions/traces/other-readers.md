# Trace: the independent readers (other than linux)

Programs: util-linux (libfdisk; a libblkid row where it differs), parted, gptfdisk, grub, edk2, freebsd-src, Apple (IOStorageFamily). util-linux counts once. "What it returns" is read from the code; nothing was run. Read at the tags of `sources.json`. edk2's GPT header and entry checks (`PartitionValidGptTable`, `PartitionRestoreGptTable`, `PartitionCheckGptEntry`) are in `GptLib`, which is not in the sources: `unobserved`.

## GPT: primary header bad, backup sound [PARTITIONS-DMG-GPT-033, PARTITIONS-DMG-GPT-034, -002, -004, -006]

| program | what it returns | pointer |
|---|---|---|
| libfdisk | the backup's partitions, read at the last LBA; warns | util-linux:libfdisk/src/gpt.c:1675 gpt_probe_label |
| libblkid | the backup at the last LBA (only if the primary failed with no errno) | util-linux:libblkid/src/partitions/gpt.c:330 probe_gpt_pt |
| parted | signature at LBA 1 destroyed: no GPT, because the probe reads the last LBA only when the read of LBA 1 fails; other damage: backup at the last LBA after an OK/Cancel question | parted:libparted/labels/gpt.c:555 gpt_probe; parted:libparted/labels/gpt.c:926 gpt_read_headers; parted:libparted/labels/gpt.c:1062 gpt_read |
| gptfdisk | backup at the last sector; primary regenerated in memory | gptfdisk:gpt.cc:928 ForceLoadGPTData; gptfdisk:gpt.cc:959 ForceLoadGPTData |
| grub | never reads the backup: without the "EFI PART" magic, no GPT; with the magic and other damage, the primary's entries as they are | grub:grub-core/partmap/gpt.c:82 grub_gpt_partition_map_iterate |
| edk2 | backup at LastBlock, writes the primary back from it; no partitions if that write fails | edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Gpt.c:146 PartitionInstallGptChildHandles |
| freebsd | backup at the last LBA | freebsd-src:sys/geom/part/g_part_gpt.c:460 gpt_read_hdr; freebsd-src:sys/geom/part/g_part_gpt.c:1022 g_part_gpt_read |
| Apple | nothing: only block 1 is read | IOStorageFamily:IOGUIDPartitionScheme.cpp:417 scan |

agreed: the backup's partitions (libfdisk, parted except for a destroyed signature, gptfdisk, edk2, freebsd); grub and Apple have no backup path.
defined: the backup at the last LBA, if valid, restores the primary (efi-spec:efi-1.10.txt:16972 11.2.2; efi-spec:efi-1.10.txt:16959 11.2.2).

## GPT: backup bad or missing, primary sound [PARTITIONS-CHK-GPT-036]

| program | what it returns | pointer |
|---|---|---|
| libfdisk | primary; warns, rebuilds the backup in memory | util-linux:libfdisk/src/gpt.c:1681 gpt_probe_label |
| libblkid | primary; the backup is never read | util-linux:libblkid/src/partitions/gpt.c:328 probe_gpt_pt |
| parted | primary after an OK/Cancel question | parted:libparted/labels/gpt.c:1050 gpt_read |
| gptfdisk | primary; backup regenerated in memory | gptfdisk:gpt.cc:953 ForceLoadGPTData |
| grub | primary; backup never read | grub:grub-core/partmap/gpt.c:82 grub_gpt_partition_map_iterate |
| edk2 | primary; tries to rewrite the backup, goes on if that fails | edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Gpt.c:174 PartitionInstallGptChildHandles |
| freebsd | primary; table flagged corrupt | freebsd-src:sys/geom/part/g_part_gpt.c:1033 g_part_gpt_read |
| Apple | primary; backup never read | IOStorageFamily:IOGUIDPartitionScheme.cpp:417 scan |

agreed: the primary's partitions.
defined: the primary is used and the backup must be restored (efi-spec:efi-1.10.txt:16974 11.2.2).

## GPT: both copies sound but different [PARTITIONS-DMG-GPT-009]

| program | what it returns | pointer |
|---|---|---|
| libfdisk | primary | util-linux:libfdisk/src/gpt.c:1668 gpt_probe_label |
| libblkid | primary | util-linux:libblkid/src/partitions/gpt.c:328 probe_gpt_pt |
| parted | primary | parted:libparted/labels/gpt.c:1037 gpt_read |
| gptfdisk | primary's table; warns that the tables differ | gptfdisk:gpt.cc:1166 CheckTable; gptfdisk:gpt.cc:994 ForceLoadGPTData |
| grub | primary | grub:grub-core/partmap/gpt.c:84 grub_gpt_partition_map_iterate |
| edk2 | primary | edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Gpt.c:191 PartitionInstallGptChildHandles |
| freebsd | primary (secondary marked invalid); the secondary only if the primary's table is bad | freebsd-src:sys/geom/part/g_part_gpt.c:1006 g_part_gpt_read |
| Apple | primary | IOStorageFamily:IOGUIDPartitionScheme.cpp:417 scan |

agreed: primary.
defined: silent on which wins; the primary is updated first (efi-spec:efi-1.10.txt:16966 11.2.2).

## GPT: backup not at the last LBA (disk grown) [PARTITIONS-VAL-GPT-008]

| program | what it returns | pointer |
|---|---|---|
| libfdisk | primary; reads the backup at AlternateLBA; warns, moves it only on write | util-linux:libfdisk/src/gpt.c:1670 gpt_probe_label; util-linux:libfdisk/src/gpt.c:1703 gpt_probe_label |
| libblkid | primary | util-linux:libblkid/src/partitions/gpt.c:328 probe_gpt_pt |
| parted | primary; asks Fix/Ignore about the backup's place and the unused space | parted:libparted/labels/gpt.c:1020 gpt_read; parted:libparted/labels/gpt.c:820 _parse_header |
| gptfdisk | primary; backup read at AlternateLBA | gptfdisk:gpt.cc:926 ForceLoadGPTData |
| grub | primary | grub:grub-core/partmap/gpt.c:82 grub_gpt_partition_map_iterate |
| edk2 | primary; backup checked at AlternateLBA | edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Gpt.c:174 PartitionInstallGptChildHandles |
| freebsd | primary; flagged corrupt | freebsd-src:sys/geom/part/g_part_gpt.c:1039 g_part_gpt_read |
| Apple | primary | IOStorageFamily:IOGUIDPartitionScheme.cpp:417 scan |

agreed: the primary's partitions.
defined: the backup belongs in the last block and must be moved there when the volume grows (efi-spec:efi-1.10.txt:16982 11.2.2); what a reader returns before that: silent.

## GPT: disk shorter than AlternateLBA (image cut behind LastUsableLBA) [PARTITIONS-DMG-GPT-038, -008]

| program | what it returns | pointer |
|---|---|---|
| libfdisk | primary (backup read fails, treated as corrupt), if LastUsableLBA is still on the disk | util-linux:libfdisk/src/gpt.c:1670 gpt_probe_label; util-linux:libfdisk/src/gpt.c:1144 gpt_check_lba_sanity |
| libblkid | primary, under the same usable-range condition | util-linux:libblkid/src/partitions/gpt.c:260 get_gpt_header |
| parted | read error at AlternateLBA; its test answers "ignore" and then gets the primary; unanswered: table rejected | parted:libparted/labels/gpt.c:932 gpt_read_headers; parted:tests/t0203-gpt-shortened-device-primary-valid.sh:1 test |
| gptfdisk | primary; looks for the backup in the last sector, warns | gptfdisk:gpt.cc:929 ForceLoadGPTData |
| grub | primary | grub:grub-core/partmap/gpt.c:96 grub_gpt_partition_map_iterate |
| edk2 | primary if GptLib accepts it (`unobserved`); a failed backup restore is ignored | edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Gpt.c:174 PartitionInstallGptChildHandles |
| freebsd | rejects: AlternateLBA > last LBA makes the primary invalid (default `check_integrity=1`), and no backup is in the last sector | freebsd-src:sys/geom/part/g_part_gpt.c:497 gpt_read_hdr; freebsd-src:sys/geom/part/g_part.c:144 geom_part_check_integrity |
| Apple | primary; entries ending past the media are skipped | IOStorageFamily:IOGUIDPartitionScheme.cpp:623 isPartitionInvalid |

agreed: the primary's partitions (libfdisk, gptfdisk, grub, Apple); freebsd refuses.
defined: silent.

## GPT: HeaderSize above 92 or out of range [PARTITIONS-VAL-GPT-004, PARTITIONS-GRD-GPT-032]

| program | what it returns | pointer |
|---|---|---|
| libfdisk | accepts 92..sector size, CRC over HeaderSize; else the copy is invalid | util-linux:libfdisk/src/gpt.c:1201 gpt_read_header |
| libblkid | accepts sizeof(struct gpt_header)..sector size | util-linux:libblkid/src/partitions/gpt.c:236 get_gpt_header |
| parted | accepts 92..sector size | parted:libparted/labels/gpt.c:706 _header_is_valid |
| gptfdisk | out of range: warns and computes the CRC over 92; reads 512 bytes and zero-fills past its struct, so non-zero bytes past 512 fail the CRC | gptfdisk:gpt.cc:564 CheckHeaderCRC; gptfdisk:gpt.cc:575 CheckHeaderCRC; gptfdisk:gpt.cc:1058 LoadHeader |
| grub | field not read | grub:grub-core/partmap/gpt.c:82 grub_gpt_partition_map_iterate |
| edk2 | `unobserved` (GptLib) | edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Gpt.c:146 PartitionInstallGptChildHandles |
| freebsd | accepts 92..sector size | freebsd-src:sys/geom/part/g_part_gpt.c:474 gpt_read_hdr |
| Apple | accepts 92..block size | IOStorageFamily:IOGUIDPartitionScheme.cpp:434 scan |

agreed: 92..logical block size is valid, the CRC covers HeaderSize bytes.
defined: the size may grow, not beyond one block; the CRC range is HeaderSize (efi-spec:efi-1.10.txt:16817 11.2.2).

## GPT: revision not 1.0 [PARTITIONS-GPT-004]

| program | what it returns | pointer |
|---|---|---|
| libfdisk | not checked: partitions returned | util-linux:libfdisk/src/gpt.c:1196 gpt_read_header |
| libblkid | not checked | util-linux:libblkid/src/partitions/gpt.c:228 get_gpt_header |
| parted | above 0x00010200: warning, Ignore/Cancel | parted:libparted/labels/gpt.c:786 _parse_header |
| gptfdisk | any other revision marks that header invalid; both: no GPT | gptfdisk:gpt.cc:516 CheckHeaderValidity; gptfdisk:gpt.cc:527 CheckHeaderValidity |
| grub | not checked | grub:grub-core/partmap/gpt.c:87 grub_gpt_partition_map_iterate |
| edk2 | `unobserved` (GptLib) | edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Gpt.c:146 PartitionInstallGptChildHandles |
| freebsd | rejects below 0x00010000, accepts above | freebsd-src:sys/geom/part/g_part_gpt.c:489 gpt_read_hdr |
| Apple | not checked | IOStorageFamily:IOGUIDPartitionScheme.cpp:424 scan |

agreed: a higher revision is accepted (libfdisk, grub, freebsd, Apple).
defined: 1.0 is 0x00010000; other values silent (efi-spec:efi-1.10.txt:16895 11.2.2).

## GPT: header CRC stale, MyLBA wrong [PARTITIONS-CHK-GPT-035, -005]

| program | what it returns | pointer |
|---|---|---|
| libfdisk | both checked; the copy is rejected | util-linux:libfdisk/src/gpt.c:1204 gpt_read_header; util-linux:libfdisk/src/gpt.c:1208 gpt_read_header |
| libblkid | both checked | util-linux:libblkid/src/partitions/gpt.c:244 get_gpt_header; util-linux:libblkid/src/partitions/gpt.c:250 get_gpt_header |
| parted | both checked | parted:libparted/labels/gpt.c:720 _header_is_valid; parted:libparted/labels/gpt.c:746 _header_is_valid |
| gptfdisk | CRC checked; MyLBA not checked at load (only `verify` reports it) | gptfdisk:gpt.cc:1067 LoadHeader; gptfdisk:gpt.cc:248 Verify |
| grub | neither checked: returns what the bad header points at | grub:grub-core/partmap/gpt.c:87 grub_gpt_partition_map_iterate |
| edk2 | `unobserved` (GptLib) | edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Gpt.c:146 PartitionInstallGptChildHandles |
| freebsd | both checked | freebsd-src:sys/geom/part/g_part_gpt.c:483 gpt_read_hdr; freebsd-src:sys/geom/part/g_part_gpt.c:492 gpt_read_hdr |
| Apple | CRC checked (nothing returned), MyLBA not | IOStorageFamily:IOGUIDPartitionScheme.cpp:448 scan |

agreed: CRC: a mismatch rejects the header. MyLBA: rejected (libfdisk, parted, freebsd).
defined: both are tests of a valid table (efi-spec:efi-1.10.txt:16951 11.2.2; efi-spec:efi-1.10.txt:16952 11.2.2).

## GPT: entry array CRC, its length, a damaged entry [PARTITIONS-VAL-GPT-007, PARTITIONS-CHK-GPT-036]

| program | what it returns | pointer |
|---|---|---|
| libfdisk | CRC over the array size from the header; mismatch invalidates that copy, the other is used; arrays reaching FirstUsableLBA in size (sectors >= FirstUsableLBA) rejected | util-linux:libfdisk/src/gpt.c:1223 gpt_read_header; util-linux:libfdisk/src/gpt.c:1023 gpt_read_entries |
| libblkid | CRC over count * size; SizeOfPartitionEntry must be exactly 128 | util-linux:libblkid/src/partitions/gpt.c:273 get_gpt_header; util-linux:libblkid/src/partitions/gpt.c:296 get_gpt_header |
| parted | CRC over count * size; mismatch invalidates the header | parted:libparted/labels/gpt.c:652 gpt_read_PE_array; parted:libparted/labels/gpt.c:733 _header_is_valid |
| gptfdisk | CRC over count * size; bad primary table and good, matching backup table: the backup | gptfdisk:gpt.cc:1114 LoadPartitionTable; gptfdisk:gpt.cc:994 ForceLoadGPTData |
| grub | not checked | grub:grub-core/partmap/gpt.c:96 grub_gpt_partition_map_iterate |
| edk2 | `unobserved` (GptLib) | edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Gpt.c:197 PartitionInstallGptChildHandles |
| freebsd | CRC over count * size; mismatch: the secondary; count > 4096 or size > 1024 unsupported | freebsd-src:sys/geom/part/g_part_gpt.c:583 gpt_read_tbl; freebsd-src:sys/geom/part/g_part_gpt.c:557 gpt_read_tbl |
| Apple | CRC over count * size; mismatch: nothing | IOStorageFamily:IOGUIDPartitionScheme.cpp:510 scan |

agreed: the CRC covers NumberOfPartitionEntries * SizeOfPartitionEntry bytes; on mismatch the backup where one is read.
defined: the same length, and the check is part of validity (efi-spec:efi-1.10.txt:16841 11.2.2; efi-spec:efi-1.10.txt:16953 11.2.2).

## GPT: entry array not at LBA 2, or past the disk [PARTITIONS-VAL-GPT-006, -010, PARTITIONS-GRD-GPT-037]

| program | what it returns | pointer |
|---|---|---|
| libfdisk | follows PartitionEntryLBA (of the backup too); unreadable: copy invalid | util-linux:libfdisk/src/gpt.c:1033 gpt_read_entries |
| libblkid | follows it; unreadable: copy invalid (whether the backup is then tried depends on errno: `unobserved`) | util-linux:libblkid/src/partitions/gpt.c:288 get_gpt_header; util-linux:libblkid/src/partitions/gpt.c:329 probe_gpt_pt |
| parted | follows it | parted:libparted/labels/gpt.c:665 gpt_read_PE_array |
| gptfdisk | follows it; unreadable primary table: the backup table | gptfdisk:gpt.cc:1107 LoadPartitionTable; gptfdisk:gpt.cc:994 ForceLoadGPTData |
| grub | follows it; unreadable: read error | grub:grub-core/partmap/gpt.c:95 grub_gpt_partition_map_iterate |
| edk2 | follows it | edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Gpt.c:200 PartitionInstallGptChildHandles |
| freebsd | follows it; rejects the header if it is < 2, >= last, or the array touches the usable range | freebsd-src:sys/geom/part/g_part_gpt.c:515 gpt_read_hdr |
| Apple | follows it; unreadable: nothing | IOStorageFamily:IOGUIDPartitionScheme.cpp:503 scan |

agreed: PartitionEntryLBA is followed.
defined: the array starts at PartitionEntryLBA; backup array after LastUsableLBA, before the backup header, no adjacency required (efi-spec:efi-1.10.txt:16837 11.2.2; efi-spec:efi-1.10.txt:16874 11.2.2).

## GPT: usable range invalid [PARTITIONS-INV-GPT-008]

| program | what it returns | pointer |
|---|---|---|
| libfdisk | copy invalid if last < first or either is past the disk | util-linux:libfdisk/src/gpt.c:1138 gpt_check_lba_sanity |
| libblkid | same; an entry outside the usable range is left out (number kept free) | util-linux:libblkid/src/partitions/gpt.c:260 get_gpt_header; util-linux:libblkid/src/partitions/gpt.c:384 probe_gpt_pt |
| parted | copy invalid if first < 3 or last < first; a LastUsableLBA past the disk rejects the table, no fallback | parted:libparted/labels/gpt.c:737 _header_is_valid; parted:libparted/labels/gpt.c:812 _parse_header |
| gptfdisk | not checked at load | gptfdisk:gpt.cc:946 ForceLoadGPTData |
| grub | not checked | grub:grub-core/partmap/gpt.c:96 grub_gpt_partition_map_iterate |
| edk2 | entries marked out of range are left out; the header check is `unobserved` | edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Gpt.c:235 PartitionInstallGptChildHandles |
| freebsd | header invalid; an entry outside the range rejects the whole table | freebsd-src:sys/geom/part/g_part_gpt.c:501 gpt_read_hdr; freebsd-src:sys/geom/part/g_part.c:349 g_part_check_integrity |
| Apple | not checked (only entries past the media are skipped) | IOStorageFamily:IOGUIDPartitionScheme.cpp:623 isPartitionInvalid |

agreed: none (libfdisk, parted, freebsd check the header; gptfdisk, grub, Apple do not).
defined: entries lie within FirstUsableLBA..LastUsableLBA (efi-spec:efi-1.10.txt:16876 11.2.2); not one of the four validity tests (efi-spec:efi-1.10.txt:16949 11.2.2).

## Protective MBR: none (zeroed, unsigned, or no 0xEE entry) [PARTITIONS-VAL-GPT-031]

| program | what it returns | pointer |
|---|---|---|
| libfdisk | no GPT | util-linux:libfdisk/src/gpt.c:1660 gpt_probe_label |
| libblkid | no GPT (unless the caller sets FORCE_GPT) | util-linux:libblkid/src/partitions/gpt.c:170 is_pmbr_valid |
| parted | no GPT | parted:libparted/labels/gpt.c:517 _pmbr_is_valid |
| gptfdisk | sector not a valid MBR: GPT used; a valid MBR without 0xEE: aborts | gptfdisk:gpt.cc:1676 UseWhichPartitions; gptfdisk:gpt.cc:1681 UseWhichPartitions |
| grub | no GPT | grub:grub-core/partmap/gpt.c:71 grub_gpt_partition_map_iterate |
| edk2 | no GPT (the MBR driver then tries) | edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Gpt.c:126 PartitionInstallGptChildHandles |
| freebsd | signed MBR without 0xEE: GPT only at low probe priority, so MBR wins; unsigned sector 0: GPT found through the backup signature at the last LBA | freebsd-src:sys/geom/part/g_part_gpt.c:902 g_part_gpt_probe; freebsd-src:sys/geom/part/g_part_gpt.c:922 g_part_gpt_probe |
| Apple | no GPT | IOStorageFamily:IOGUIDPartitionScheme.cpp:393 scan |

agreed: no GPT (libfdisk, parted, grub, edk2, Apple).
defined: a protective MBR precedes the header on all GPT disks (efi-spec:efi-1.10.txt:17185 11.2.2.4).

## Protective MBR: wrong size, wrong start, 0xEE not in slot 1, boot flag, hybrid [PARTITIONS-VAL-GPT-002, -003, -016, PARTITIONS-INV-GPT-010]

| program | what it returns | pointer |
|---|---|---|
| libfdisk | any slot; wrong size: warning only; start not 1: no GPT, unless other entries make it hybrid | util-linux:libfdisk/src/gpt.c:911 valid_pmbr; util-linux:libfdisk/src/gpt.c:936 valid_pmbr; util-linux:libfdisk/src/gpt.c:954 valid_pmbr |
| libblkid | any 0xEE in any slot; size, start, flag not checked | util-linux:libblkid/src/partitions/gpt.c:183 is_pmbr_valid |
| parted | any slot; size, start, flag not checked (flag of entry 1 remembered) | parted:libparted/labels/gpt.c:525 _pmbr_is_valid; parted:libparted/labels/gpt.c:906 gpt_read_headers |
| gptfdisk | any slot; start not checked; an oversized 0xEE is repaired in memory; active flag is a `verify` warning | gptfdisk:basicmbr.cc:249 ReadMBRData; gptfdisk:gpt.cc:812 PartitionScan; gptfdisk:gpt.cc:392 Verify |
| grub | any slot; size, start, flag not checked | grub:grub-core/partmap/gpt.c:75 grub_gpt_partition_map_iterate |
| edk2 | any slot, start must be 1; size and flag not checked | edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Gpt.c:117 PartitionInstallGptChildHandles |
| freebsd | any slot; only raises the probe priority | freebsd-src:sys/geom/part/g_part_gpt.c:904 g_part_gpt_probe |
| Apple | any slot; two 0xEE entries: no GPT; size, start, flag not checked | IOStorageFamily:IOGUIDPartitionScheme.cpp:400 scan |

agreed: slot, size and boot flag do not stop GPT recognition. Start not 1: none (libfdisk, edk2 reject; parted, grub, gptfdisk, Apple accept).
defined: one 0xEE entry, boot indicator zero, starting LBA 1, size the disk or all Fs if it does not fit (efi-spec:efi-1.10.txt:17188 11.2.2.4; efi-spec:efi-1.10.txt:17197 Table 11-7); slot: silent.

## GPT: 4096-byte sectors and disk GUID [PARTITIONS-VAL-GPT-001, -006, -012]

| program | what it returns | pointer |
|---|---|---|
| libfdisk | header at LBA 1 of the sector size, LBAs in sectors | util-linux:libfdisk/src/gpt.c:1000 read_lba |
| libblkid | same, scaled to 512-byte units; GUID bytes swapped from mixed-endian | util-linux:libblkid/src/partitions/gpt.c:366 probe_gpt_pt; util-linux:libblkid/src/partitions/gpt.c:346 probe_gpt_pt |
| parted | device sectors | parted:libparted/labels/gpt.c:911 gpt_read_headers |
| gptfdisk | device blocks | gptfdisk:gpt.cc:924 ForceLoadGPTData |
| grub | looks for the magic at byte 512 << k and scales LBAs by the k that matched | grub:grub-core/partmap/gpt.c:82 grub_gpt_partition_map_iterate; grub:grub-core/partmap/gpt.c:106 grub_gpt_partition_map_iterate |
| edk2 | LBAs times the media block size | edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Gpt.c:200 PartitionInstallGptChildHandles |
| freebsd | provider sector size | freebsd-src:sys/geom/part/g_part_gpt.c:464 gpt_read_hdr |
| Apple | media block size; disk GUID unswapped | IOStorageFamily:IOGUIDPartitionScheme.cpp:417 scan; IOStorageFamily:IOGUIDPartitionScheme.cpp:481 scan |

agreed: LBAs count logical sectors, the header is at LBA 1.
defined: primary header in block 1 of the logical device (efi-spec:efi-1.10.txt:16822 11.2.2).

## MBR: extended types 0x05, 0x0F, 0x85 [PARTITIONS-VAL-MBR-001, -002, -003]

| program | what it returns | pointer |
|---|---|---|
| libfdisk | all three, outer and link | util-linux:libfdisk/src/dos.c:31 IS_EXTENDED |
| libblkid | all three | util-linux:libblkid/src/partitions/dos.c:40 is_extended |
| parted | all three | parted:libparted/labels/dos.c:1078 raw_part_is_extended |
| gptfdisk | all three for the outer; the link entry's type is not looked at | gptfdisk:basicmbr.cc:229 ReadMBRData; gptfdisk:basicmbr.cc:342 ReadLogicalParts |
| grub | all three | grub:include/grub/msdos_partition.h:117 grub_msdos_partition_is_extended |
| edk2 | 0x05 and 0x0F only (0x85 is listed as an ordinary partition) | edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Mbr.c:292 PartitionInstallMbrChildHandles |
| freebsd | outer 0x05 and 0x0F only; an EBR's second entry is followed whatever its type | freebsd-src:sys/geom/part/g_part_mbr.c:133 g_part_mbr alias table; freebsd-src:sys/geom/part/g_part_ebr.c:566 g_part_ebr_read |
| Apple | all three | IOStorageFamily:IOFDiskPartitionScheme.cpp:465 isPartitionExtended |

agreed: all three are extended (libfdisk, parted, gptfdisk, grub, Apple).
defined: 0x05 and 0x0F (ms-disks:how-basic-disks-work.txt:516 System ID table); 0x85: silent.

## MBR: what EBR starts are relative to [PARTITIONS-VAL-MBR-003, -005]

| program | what it returns | pointer |
|---|---|---|
| libfdisk | data: that EBR + start; link: outer extended start + start | util-linux:libfdisk/src/dos.c:584 read_extended |
| libblkid | same | util-linux:libblkid/src/partitions/dos.c:102 parse_dos_extended; util-linux:libblkid/src/partitions/dos.c:154 parse_dos_extended |
| parted | same | parted:libparted/labels/dos.c:1170 read_table; parted:libparted/labels/dos.c:1222 read_table |
| gptfdisk | same | gptfdisk:basicmbr.cc:338 ReadLogicalParts; gptfdisk:basicmbr.cc:343 ReadLogicalParts |
| grub | same | grub:grub-core/partmap/msdos.c:177 grub_partition_msdos_iterate; grub:grub-core/partmap/msdos.c:212 grub_partition_msdos_iterate |
| edk2 | same | edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Mbr.c:307 PartitionInstallMbrChildHandles; edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Mbr.c:355 PartitionInstallMbrChildHandles |
| freebsd | same (offsets within the extended slice) | freebsd-src:sys/geom/part/g_part_ebr.c:558 g_part_ebr_read; freebsd-src:sys/geom/part/g_part_ebr.c:569 g_part_ebr_read |
| Apple | same | IOStorageFamily:IOFDiskPartitionScheme.cpp:380 scan; IOStorageFamily:IOFDiskPartitionScheme.cpp:546 instantiateMediaObject |

agreed: data relative to its own EBR, link relative to the outer extended partition.
defined: first entry points to its own boot sector, second to the next EBR (ms-disks:how-basic-disks-work.txt:617); line 651 says the data start counts from the start of the extended partition, which fits the first EBR only.

## MBR: numbering of logical partitions, containers [PARTITIONS-VAL-MBR-001, -010, -023]

| program | what it returns | pointer |
|---|---|---|
| libfdisk | 5 and up in chain order; empty EBRs removed from the numbering | util-linux:libfdisk/src/dos.c:641 read_extended; util-linux:libfdisk/src/dos.c:669 read_extended |
| libblkid | 5 and up; ID `<disk id>-<number in hex, two digits>` | util-linux:libblkid/src/partitions/dos.c:326 probe_dos_pt; util-linux:libblkid/src/partitions/partitions.c:1396 blkid_partition_gen_uuid |
| parted | lowest free number from 5 | parted:libparted/labels/dos.c:2507 next_logical |
| gptfdisk | from 5 | gptfdisk:basicmbr.cc:232 ReadMBRData |
| grub | from 5 (empty primary slots still count) | grub:grub-core/partmap/msdos.c:199 grub_partition_msdos_iterate |
| edk2 | from 1 within the extended partition's own child device | edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Mbr.c:306 PartitionInstallMbrChildHandles |
| freebsd | name from the EBR's LBA / sectors per track; compatibility name from 5 | freebsd-src:sys/geom/part/g_part_ebr.c:555 g_part_ebr_read; freebsd-src:sys/geom/part/g_part_ebr.c:563 g_part_ebr_read |
| Apple | from 5 | IOStorageFamily:IOFDiskPartitionScheme.cpp:435 scan |

agreed: 5 and up in chain order, wherever the extended entry sits.
defined: silent.

## MBR: EBR without 55AA, unsigned empty extended partition [PARTITIONS-INV-MBR-005, PARTITIONS-MBR-015]

| program | what it returns | pointer |
|---|---|---|
| libfdisk | parses the sector anyway; reports the flag, would fix it on write | util-linux:libfdisk/src/dos.c:594 read_extended; util-linux:libfdisk/src/dos.c:987 dos_probe_label |
| libblkid | stops the chain, keeps what came before | util-linux:libblkid/src/partitions/dos.c:73 parse_dos_extended |
| parted | 0xF6F6 in an extended table: empty, kept; other: Ignore/Cancel, Ignore skips that table, Cancel drops the whole disk label | parted:libparted/labels/dos.c:1140 read_table; parted:libparted/labels/dos.c:1145 read_table |
| gptfdisk | stops, keeps what came before | gptfdisk:basicmbr.cc:314 ReadLogicalParts |
| grub | error; partitions already reported stay | grub:grub-core/partmap/msdos.c:165 grub_partition_msdos_iterate |
| edk2 | first EBR checked (none returned); later EBRs not checked | edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Mbr.c:175 PartitionInstallMbrChildHandles; edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Mbr.c:276 PartitionInstallMbrChildHandles |
| freebsd | first EBR checked at probe (no logicals, primaries kept); later EBRs not checked | freebsd-src:sys/geom/part/g_part_ebr.c:487 g_part_ebr_probe; freebsd-src:sys/geom/part/g_part_ebr.c:523 g_part_ebr_read |
| Apple | the whole FDisk map is rejected, primaries too | IOStorageFamily:IOFDiskPartitionScheme.cpp:361 scan |

agreed: primaries are kept and no partition is taken from an unsigned first EBR (libblkid, gptfdisk, grub, edk2, freebsd).
defined: an EBR includes the signature word (ms-disks:how-basic-disks-work.txt:615); reader behaviour silent.

## MBR: empty extended partition, first EBR empty with a next one [PARTITIONS-VAL-MBR-005, -007]

| program | what it returns (empty, signed / empty data entry with a link) | pointer |
|---|---|---|
| libfdisk | no logicals / follows the link, next logical is 5 | util-linux:libfdisk/src/dos.c:655 read_extended; util-linux:libfdisk/src/dos.c:669 read_extended |
| libblkid | no logicals / follows, 5 | util-linux:libblkid/src/partitions/dos.c:99 parse_dos_extended |
| parted | no logicals / follows, 5 | parted:libparted/labels/dos.c:1161 read_table |
| gptfdisk | no logicals / the empty entry takes slot 5 (length 0), the next logical is 6 | gptfdisk:basicmbr.cc:336 ReadLogicalParts |
| grub | no logicals / follows, 5 | grub:grub-core/partmap/msdos.c:191 grub_partition_msdos_iterate |
| edk2 | no logicals / stops at once: no logicals | edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Mbr.c:288 PartitionInstallMbrChildHandles |
| freebsd | no logicals / stops at once: no logicals | freebsd-src:sys/geom/part/g_part_ebr.c:544 g_part_ebr_read |
| Apple | no logicals / follows, 5 | IOStorageFamily:IOFDiskPartitionScheme.cpp:390 scan |

agreed: empty extended: no logicals. Empty first data entry: follow the link, first logical 5 (libfdisk, parted, grub, Apple).
defined: silent.

## MBR: entries in another order (link before data) [PARTITIONS-MBR-008]

| program | what it returns | pointer |
|---|---|---|
| libfdisk | picks by type: correct | util-linux:libfdisk/src/dos.c:603 read_extended |
| libblkid | by type: correct | util-linux:libblkid/src/partitions/dos.c:90 parse_dos_extended; util-linux:libblkid/src/partitions/dos.c:139 parse_dos_extended |
| parted | by type: correct | parted:libparted/labels/dos.c:1167 read_table |
| gptfdisk | entry 1 is a link: follows it, entry 2's partition is lost | gptfdisk:basicmbr.cc:331 ReadLogicalParts |
| grub | by type: correct | grub:grub-core/partmap/msdos.c:191 grub_partition_msdos_iterate |
| edk2 | entry 1 is a link: follows it, entry 2 lost | edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Mbr.c:292 PartitionInstallMbrChildHandles |
| freebsd | entry 1 type 5 and entry 2 used: lists the link as a partition and follows the data entry as the link | freebsd-src:sys/geom/part/g_part_ebr.c:549 g_part_ebr_read |
| Apple | by type: correct | IOStorageFamily:IOFDiskPartitionScheme.cpp:374 scan |

agreed: by type (libfdisk, parted, grub, Apple).
defined: first entry the logical drive, second the next EBR (ms-disks:how-basic-disks-work.txt:617).

## MBR: used third or fourth EBR entry [PARTITIONS-INV-MBR-006, -011]

| program | what it returns | pointer |
|---|---|---|
| libfdisk | reads all four; keeps the first data entry only, ignores extra data with a warning | util-linux:libfdisk/src/dos.c:616 read_extended |
| libblkid | all four; slots 3 and 4 listed only if inside the extended partition and within the size the link gave | util-linux:libblkid/src/partitions/dos.c:105 parse_dos_extended; util-linux:libblkid/src/partitions/dos.c:112 parse_dos_extended |
| parted | all four listed | parted:libparted/labels/dos.c:1159 read_table |
| gptfdisk | ignored | gptfdisk:basicmbr.cc:336 ReadLogicalParts |
| grub | all four listed | grub:grub-core/partmap/msdos.c:173 grub_partition_msdos_iterate |
| edk2 | ignored | edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Mbr.c:348 PartitionInstallMbrChildHandles |
| freebsd | ignored, table flagged corrupt | freebsd-src:sys/geom/part/g_part_ebr.c:531 g_part_ebr_read |
| Apple | all four listed | IOStorageFamily:IOFDiskPartitionScheme.cpp:370 scan |

agreed: none (a real partition in entry 3: parted, grub, Apple list it; libfdisk, gptfdisk, edk2, freebsd do not).
defined: the third and fourth entries are never used (ms-disks:how-basic-disks-work.txt:617).

## MBR: two link entries in one EBR; extended partition inside a chain [PARTITIONS-INV-MBR-007]

| program | what it returns | pointer |
|---|---|---|
| libfdisk | first link only | util-linux:libfdisk/src/dos.c:607 read_extended |
| libblkid | first link with a non-zero start | util-linux:libblkid/src/partitions/dos.c:139 parse_dos_extended |
| parted | follows every extended entry | parted:libparted/labels/dos.c:1215 read_table |
| gptfdisk | entry 1 if extended, else entry 2 | gptfdisk:basicmbr.cc:331 ReadLogicalParts |
| grub | first only | grub:grub-core/partmap/msdos.c:206 grub_partition_msdos_iterate |
| edk2 | entry 1 if extended, else entry 2 | edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Mbr.c:292 PartitionInstallMbrChildHandles |
| freebsd | entry 2 | freebsd-src:sys/geom/part/g_part_ebr.c:569 g_part_ebr_read |
| Apple | first only | IOStorageFamily:IOFDiskPartitionScheme.cpp:378 scan |

agreed: one link is followed, the first (libfdisk, grub, Apple). An extended-type entry in a chain is a link, never a partition (all but freebsd's case above).
defined: the second entry is the link (ms-disks:how-basic-disks-work.txt:617).

## MBR: two extended partitions [PARTITIONS-INV-MBR-008]

| program | what it returns | pointer |
|---|---|---|
| libfdisk | first chain only, warning | util-linux:libfdisk/src/dos.c:973 dos_probe_label |
| libblkid | both chains | util-linux:libblkid/src/partitions/dos.c:335 probe_dos_pt |
| parted | error "more than one extended partition": label rejected | parted:libparted/disk.c:2037 _check_extended_partition |
| gptfdisk | both chains | gptfdisk:basicmbr.cc:228 ReadMBRData |
| grub | first only | grub:grub-core/partmap/msdos.c:206 grub_partition_msdos_iterate |
| edk2 | each extended entry gets a child device and is parsed (0x05, 0x0F) | edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Mbr.c:247 PartitionInstallMbrChildHandles |
| freebsd | each is an `ebr` slice read on its own (naming of the result `unobserved`) | freebsd-src:sys/geom/part/g_part_mbr.c:520 g_part_mbr_read |
| Apple | first only | IOStorageFamily:IOFDiskPartitionScheme.cpp:378 scan |

agreed: none (first only: libfdisk, grub, Apple; both: gptfdisk, edk2).
defined: one extended partition (ms-disks:how-basic-disks-work.txt:247); reader behaviour silent.

## MBR: loop in the chain [PARTITIONS-GRD-MBR-028]

| program | what it returns | pointer |
|---|---|---|
| libfdisk | no cycle test; ends at 60 partitions | util-linux:libfdisk/src/dos.c:561 read_extended |
| libblkid | stops at a link that does not advance; also 100 EBRs without data | util-linux:libblkid/src/partitions/dos.c:64 parse_dos_extended; util-linux:libblkid/src/partitions/dos.c:161 parse_dos_extended |
| parted | self link: skipped; longer loop with data: overlap rejects the label; loop of link-only EBRs: no bound in the code | parted:libparted/labels/dos.c:1225 read_table; parted:libparted/labels/dos.c:1231 read_table |
| gptfdisk | detects it, reports, truncates | gptfdisk:basicmbr.cc:289 ReadLogicalParts |
| grub | detects it: error, partitions already reported stay | grub:grub-core/partmap/msdos.c:157 grub_partition_msdos_iterate |
| edk2 | only a start of 0 ends it; another loop does not end | edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Mbr.c:359 PartitionInstallMbrChildHandles |
| freebsd | no loop guard | freebsd-src:sys/geom/part/g_part_ebr.c:521 g_part_ebr_read |
| Apple | no loop guard | IOStorageFamily:IOFDiskPartitionScheme.cpp:439 scan |

agreed: none (libfdisk, gptfdisk, grub bound the walk by different means).
defined: silent.

## MBR: link outside the extended partition [PARTITIONS-GRD-MBR-029]

| program | what it returns | pointer |
|---|---|---|
| libfdisk | stops | util-linux:libfdisk/src/dos.c:585 read_extended |
| libblkid | stops if link start + link size passes the end | util-linux:libblkid/src/partitions/dos.c:156 parse_dos_extended |
| parted | follows; a logical found outside raises Ignore/Cancel | parted:libparted/labels/dos.c:1231 read_table; parted:libparted/disk.c:2073 _check_partition |
| gptfdisk | follows | gptfdisk:basicmbr.cc:343 ReadLogicalParts |
| grub | follows | grub:grub-core/partmap/msdos.c:212 grub_partition_msdos_iterate |
| edk2 | stops | edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Mbr.c:362 PartitionInstallMbrChildHandles |
| freebsd | reads within the slice device; a read past it fails the EBR table | freebsd-src:sys/geom/part/g_part_ebr.c:523 g_part_ebr_read |
| Apple | follows while it is on the media | IOStorageFamily:IOFDiskPartitionScheme.cpp:384 scan |

agreed: none (libfdisk, edk2 stop; gptfdisk, grub, Apple follow).
defined: silent.

## MBR: logical outside the extended partition or the disk, or starting at its EBR [PARTITIONS-GRD-MBR-030, -004]

| program | what it returns (outside / relative start 0) | pointer |
|---|---|---|
| libfdisk | listed / listed | util-linux:libfdisk/src/dos.c:616 read_extended |
| libblkid | left out / listed | util-linux:libblkid/src/partitions/dos.c:105 parse_dos_extended |
| parted | Ignore/Cancel / "recursive partition": Ignore skips the entry | parted:libparted/disk.c:2071 _check_partition; parted:libparted/labels/dos.c:1172 read_table |
| gptfdisk | listed / listed | gptfdisk:basicmbr.cc:336 ReadLogicalParts |
| grub | listed / listed | grub:grub-core/partmap/msdos.c:191 grub_partition_msdos_iterate |
| edk2 | ends the walk / ends it in the first EBR (later EBRs pass the test) | edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Mbr.c:309 PartitionInstallMbrChildHandles |
| freebsd | whole EBR table rejected / listed | freebsd-src:sys/geom/part/g_part.c:370 g_part_check_integrity |
| Apple | listed, clipped to the media, skipped if it starts past the end / skipped, number used up | IOStorageFamily:IOFDiskPartitionScheme.cpp:520 isPartitionInvalid; IOStorageFamily:IOFDiskPartitionScheme.cpp:553 instantiateMediaObject |

agreed: none.
defined: a partition must lie on the disk and not overlap, else the MBR is invalid (efi-spec:efi-1.10.txt:17173 11.2.2.3, about the MBR); EBR entries: silent.

## MBR: extended partition with start 0, or running past the disk end [PARTITIONS-GRD-MBR-028, -010]

| program | what it returns (start 0 / past the end with EBRs on disk) | pointer |
|---|---|---|
| libfdisk | refuses the chain / walks it | util-linux:libfdisk/src/dos.c:548 read_extended; util-linux:libfdisk/src/dos.c:585 read_extended |
| libblkid | refuses the chain / walks it | util-linux:libblkid/src/partitions/dos.c:55 parse_dos_extended |
| parted | "recursive partition" (Ignore/Cancel) / "outside the disk" (Ignore/Cancel) | parted:libparted/labels/dos.c:1172 read_table; parted:libparted/disk.c:2091 _check_partition |
| gptfdisk | reads the MBR as an EBR / walks it | gptfdisk:basicmbr.cc:232 ReadMBRData |
| grub | reads LBA 0 as an EBR (outcome `unobserved`) / walks it | grub:grub-core/partmap/msdos.c:212 grub_partition_msdos_iterate |
| edk2 | `unobserved` / the whole MBR is invalid: no partitions | edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Mbr.c:62 PartitionValidMbr |
| freebsd | entry skipped / whole MBR table rejected | freebsd-src:sys/geom/part/g_part_mbr.c:507 g_part_mbr_read; freebsd-src:sys/geom/part/g_part.c:370 g_part_check_integrity |
| Apple | ignored / walks it | IOStorageFamily:IOFDiskPartitionScheme.cpp:439 scan; IOStorageFamily:IOFDiskPartitionScheme.cpp:384 scan |

agreed: start 0 gives no logicals (libfdisk, freebsd, Apple). Past the end: the chain is walked (libfdisk, gptfdisk, grub, Apple).
defined: past the end makes the MBR invalid (efi-spec:efi-1.10.txt:17173 11.2.2.3); start 0: silent.

## MBR: chain order differs from disk order [PARTITIONS-VAL-MBR-007]

| program | what it returns | pointer |
|---|---|---|
| libfdisk | follows; numbers in chain order | util-linux:libfdisk/src/dos.c:585 read_extended |
| libblkid | stops at the first backward link | util-linux:libblkid/src/partitions/dos.c:161 parse_dos_extended |
| parted | follows | parted:libparted/labels/dos.c:1231 read_table |
| gptfdisk | follows | gptfdisk:basicmbr.cc:343 ReadLogicalParts |
| grub | follows | grub:grub-core/partmap/msdos.c:212 grub_partition_msdos_iterate |
| edk2 | follows | edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Mbr.c:362 PartitionInstallMbrChildHandles |
| freebsd | follows | freebsd-src:sys/geom/part/g_part_ebr.c:569 g_part_ebr_read |
| Apple | follows | IOStorageFamily:IOFDiskPartitionScheme.cpp:439 scan |

agreed: follow, numbered in chain order.
defined: a linked list, no order stated (ms-disks:how-basic-disks-work.txt:619).

## MBR: long chain, link size, 2 TiB, 4096-byte sectors [PARTITIONS-VAL-MBR-009, -012, -024, -025]

| program | long chain | link entry's size | start past 2^32 / 4096 sectors | pointer |
|---|---|---|---|---|
| libfdisk | cut at 60 | not used | 64-bit / sector units | util-linux:libfdisk/src/dos.c:561 read_extended; util-linux:libfdisk/src/dos.c:584 read_extended |
| libblkid | no cap while EBRs hold data | a too large one stops the chain | truncated to 32 bits / scaled by sector size | util-linux:libblkid/src/partitions/dos.c:110 parse_dos_extended; util-linux:libblkid/src/partitions/dos.c:156 parse_dos_extended; util-linux:libblkid/src/partitions/dos.c:291 probe_dos_pt |
| parted | numbers up to 64 (MAX_TOTAL_PART) | not used | 64-bit / device sectors | parted:libparted/labels/dos.c:2510 next_logical; parted:libparted/labels/dos.c:1231 read_table |
| gptfdisk | 128 slots in all | not used | 64-bit / device blocks | gptfdisk:basicmbr.cc:288 ReadLogicalParts; gptfdisk:basicmbr.cc:338 ReadLogicalParts |
| grub | no cap | not used | 64-bit / shifted to 512 units | grub:grub-core/partmap/msdos.c:177 grub_partition_msdos_iterate |
| edk2 | no cap | not used | relative sum 32-bit / the extended child has 512-byte blocks, so the chain is read at link * 512 | edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Mbr.c:259 PartitionInstallMbrChildHandles; edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Mbr.c:279 PartitionInstallMbrChildHandles; edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Partition.c:1164 PartitionInstallChildHandle |
| freebsd | no cap | not used | 32-bit within the slice / provider sectors | freebsd-src:sys/geom/part/g_part_ebr.c:512 g_part_ebr_read; freebsd-src:sys/geom/part/g_part_ebr.c:522 g_part_ebr_read |
| Apple | no cap | not used | wraps at 32 bits / media block size | IOStorageFamily:IOFDiskPartitionScheme.cpp:380 scan; IOStorageFamily:IOFDiskPartitionScheme.cpp:546 instantiateMediaObject |

agreed: the data entry alone gives a logical's length; LBAs are logical sectors. Long chains: none.
defined: up to 128 logical drives (ms-disks:how-basic-disks-work.txt:247); 32-bit fields (ms-disks:how-basic-disks-work.txt:604); the rest silent.
