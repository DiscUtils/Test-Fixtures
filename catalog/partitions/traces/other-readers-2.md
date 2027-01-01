# Trace: the independent readers, part 2 (other than linux)

Continues `other-readers.md` (same programs, same tags, nothing run); what that file holds is not repeated. util-linux is libfdisk, with a libblkid row where it differs; libfdisk has no APM reader, so APM rows are libblkid. gptfdisk and edk2 have no APM reader. Not in the sources, so `unobserved`: edk2 `GptLib`, parted `libparted/cs/geom.c`, the converter in Apple's `ucs2_to_utf8`. `lib/encode.c` of util-linux (UTF-16 decoding) was not read (access refused).

## APM: finding the map, block size [PARTITIONS-VAL-APM-001, -007, -008, -009, PARTITIONS-GRD-APM-017]

| program | what it returns | pointer |
|---|---|---|
| libblkid | needs `ER` and a block size of at least the entry struct; entry n at byte n * block size; start and length times (block size / 512, integer). sbBlkCount not read. Packed 2048 CD map: reads byte 2048, 4096 and so on (every fourth packed entry) and scales by 4 | util-linux:libblkid/src/partitions/mac.c:95 probe_mac_pt; util-linux:libblkid/src/partitions/mac.c:163 probe_mac_pt |
| parted | `ER` required (else Ignore/Cancel); block size not a multiple of 512: refused; differs from the device sector size: warning, Ignore adopts it. sbBlkCount not used here. Packed 2048 map: searches block 1, 2, 4 ... for the first signature; what it returns there is `unobserved` | parted:libparted/labels/mac.c:630 _disk_analyse_block_size; parted:libparted/labels/mac.c:684 _disk_analyse_ghost_size |
| grub | `ER` required; entries from byte = block size, step block size; start and length times block size / 512; block size 0: "not found" error; 513: reads unaligned offsets. sbBlkCount not read. Packed 2048 map: every fourth entry | grub:grub-core/partmap/apple.c:118 apple_partition_map_iterate; grub:grub-core/partmap/apple.c:150 apple_partition_map_iterate |
| freebsd | only if the DDR block size equals the sector size and sbBlkCount <= the disk; entry 1's count must be below sbBlkCount. sbBlkCount 0: no APM. sbBlkCount smaller than a partition's end: integrity check fails, table rejected | freebsd-src:sys/geom/part/g_part_apm.c:418 g_part_apm_probe; freebsd-src:sys/geom/part/g_part_apm.c:466 g_part_apm_read; freebsd-src:sys/geom/part/g_part.c:370 g_part_check_integrity |
| Apple | DDR optional (without it the media block size); block size from the DDR; 2048 with `PM` at byte 512: entries every 512 bytes, start and length in 512-byte units (some driver types at every fourth place in 2048). sbBlkCount not read. Block size 0: reads block 0 again, no signature, nothing | IOStorageFamily:IOApplePartitionScheme.cpp:355 scan; IOStorageFamily:IOApplePartitionScheme.cpp:390 scan; IOStorageFamily:IOApplePartitionScheme.cpp:441 scan |

agreed: block size comes from the DDR and counts both entry spacing and start/length (libblkid, parted, grub, Apple; freebsd only when it equals the sector size). sbBlkCount does not limit (libblkid, grub, Apple). Packed 2048 map: only Apple detects it.
defined: the block size is sbBlkSize of the driver descriptor record (inside-macintosh-devices:scsi-manager.txt:509); map starts at block 1 (inside-macintosh-devices:scsi-manager.txt:540); packed CD form and bad values: silent.

## APM: entry count, its limits, stale blocks, a bad or inconsistent entry [PARTITIONS-VAL-APM-005, -006, PARTITIONS-INV-APM-001, -002, -003]

| program | what it returns | pointer |
|---|---|---|
| libblkid | count of entry 1, capped at 256 (the rest silently left out); a counted entry without signature: no table at all; differing counts: ignored | util-linux:libblkid/src/partitions/mac.c:127 probe_mac_pt; util-linux:libblkid/src/partitions/mac.c:146 probe_mac_pt |
| parted | count of entry 1; bad signature: entry skipped, later numbers kept; differing count: Ignore/Cancel; no cap; a read past the disk fails the label | parted:libparted/labels/mac.c:758 mac_read; parted:libparted/labels/mac.c:764 mac_read; parted:libparted/labels/mac.c:770 mac_read |
| grub | count of the first entry; bad signature: stops, earlier entries already reported, no error; other counts ignored; no cap | grub:grub-core/partmap/apple.c:138 apple_partition_map_iterate; grub:grub-core/partmap/apple.c:147 apple_partition_map_iterate |
| freebsd | count of entry 1; signature of later entries not checked: a zeroed one becomes a 0-length entry and the integrity check rejects the table; unreadable entry skipped; differing counts ignored | freebsd-src:sys/geom/part/g_part_apm.c:469 g_part_apm_read |
| Apple | count from a map-type entry (wherever met), else from entry 1; bad signature: whole map rejected; a huge count ends at the first bad or unreadable block, with nothing returned | IOStorageFamily:IOApplePartitionScheme.cpp:399 scan; IOStorageFamily:IOApplePartitionScheme.cpp:420 scan; IOStorageFamily:IOApplePartitionScheme.cpp:431 scan |

agreed: only counted entries are read, so blocks after the count are ignored (all). Damaged counted entry: none (nothing: libblkid, freebsd, Apple; partial: parted, grub). More than 256: parted, grub, Apple read them; libblkid stops at 256.
defined: the count is pmMapBlkCnt of the first entry, and the number of entries is not restricted (inside-macintosh-devices:scsi-manager.txt:544; inside-macintosh-devices:scsi-manager.txt:539); damaged entry: silent.

## APM: which entries are listed, numbering, map entry not first [PARTITIONS-VAL-APM-002, -003, -004, -014, PARTITIONS-GRD-APM-018, -011]

| program | what it returns | pointer |
|---|---|---|
| libblkid | every counted entry, map and Apple_Free too, numbered by place; entry 1 need not be the map; status ignored; end of disk and overlap not checked | util-linux:libblkid/src/partitions/mac.c:135 probe_mac_pt |
| parted | omits Apple_Free named `Extra` or empty, Apple_Void, Apple_Scratch, Apple_Extra; numbers = place; no map-type entry: offers to add one; overlap or outside the disk: exception (overlap, outside: Ignore/Cancel); status does not filter | parted:libparted/labels/mac.c:478 _rawpart_is_active; parted:libparted/labels/mac.c:790 mac_read; parted:libparted/labels/mac.c:817 mac_read; parted:libparted/disk.c:2143 ped_disk_add_partition; parted:libparted/disk.c:2091 _check_partition |
| grub | every entry, no type filter, index from 0 by place (the displayed number is `unobserved`); no bounds or overlap test | grub:grub-core/partmap/apple.c:157 apple_partition_map_iterate |
| freebsd | entry 1 must be of type Apple_partition_map, else no APM; omits entry 1 and Apple_Free; index = place - 1; past the end or overlapping: table rejected | freebsd-src:sys/geom/part/g_part_apm.c:448 g_part_apm_probe; freebsd-src:sys/geom/part/g_part_apm.c:469 g_part_apm_read; freebsd-src:sys/geom/part/g_part.c:370 g_part_check_integrity |
| Apple | omits Apple_Free (and a map with no map-type entry gives nothing); number = place; size 0 or start past the media skipped, a partition running past the end clipped; overlap listed; a type CD_ROM_Mode_1 rejects the map | IOStorageFamily:IOApplePartitionScheme.cpp:548 isPartitionInvalid; IOStorageFamily:IOApplePartitionScheme.cpp:589 instantiateMediaObject; IOStorageFamily:IOApplePartitionScheme.cpp:597 instantiateMediaObject; IOStorageFamily:IOApplePartitionScheme.cpp:520 isPartitionCorrupt |

agreed: numbers follow the place in the map, not the disk order (all, freebsd shifted by one). Free entries: none (libblkid, grub list them). Past the end: none. Overlap: listed (libblkid, grub, Apple); rejected or asked (parted, freebsd).
defined: entries are in any order and the map's own entry need not be first (inside-macintosh-devices:scsi-manager.txt:534); Apple_Free means unused (inside-macintosh-devices:scsi-manager.txt:1351); out-of-disk and overlap: silent.

## APM: strings, data area, status bits, large values [PARTITIONS-VAL-APM-010, -011, -013, -015]

| program | what it returns | pointer |
|---|---|---|
| libblkid | name and type bounded to 32 bytes; data area and status ignored; 64-bit start and length | util-linux:libblkid/src/partitions/mac.c:163 probe_mac_pt; util-linux:libblkid/src/partitions/mac.c:170 probe_mac_pt |
| parted | copies at most 32 bytes; non-zero pmLgDataStart: error, label rejected; data count smaller than the partition (not boot, no driver): Ignore/Cancel; length 0: label rejected; whole 32-bit status read | parted:libparted/labels/mac.c:536 _rawpart_analyse; parted:libparted/labels/mac.c:551 _rawpart_analyse; parted:libparted/labels/mac.c:578 _rawpart_analyse; parted:libparted/labels/mac.c:519 _rawpart_analyse; parted:libparted/labels/mac.c:598 _rawpart_analyse |
| grub | name and type not used for the list; data area and status ignored; 64-bit product | grub:grub-core/partmap/apple.c:150 apple_partition_map_iterate |
| freebsd | 32-byte strings compared with strcmp (an unterminated type runs on); data area and status not read; start + size - 1 is 32-bit and can wrap | freebsd-src:sys/geom/part/g_part_apm.c:204 apm_read_ent; freebsd-src:sys/geom/part/g_part_apm.c:475 g_part_apm_read |
| Apple | strings cut at 32; data area ignored; status only marks read-only (valid without writable); 64-bit bytes | IOStorageFamily:IOApplePartitionScheme.cpp:574 instantiateMediaObject; IOStorageFamily:IOApplePartitionScheme.cpp:607 instantiateMediaObject |

agreed: the partition is pmPyPartStart and pmPartBlkCnt, not the data area, and status bits never remove an entry (libblkid, grub, freebsd, Apple); parted refuses or asks when the data area differs.
defined: the data area and status fields are separate from the partition's extent (inside-macintosh-devices:scsi-manager.txt:628; inside-macintosh-devices:scsi-manager.txt:1362).

## MBR: ordinary table, empty slots, slot order, unknown type, no used entry [PARTITIONS-VAL-MBR-014, -031, -032, -035, -038]

| program | what it returns | pointer |
|---|---|---|
| libfdisk | numbers = slot; lists any entry that is not all zero (also size 0 or type 0); boot shown only for 0x80; empty table: no partitions | util-linux:libfdisk/src/dos.c:193 is_cleared_partition; util-linux:libfdisk/src/dos.c:2318 dos_get_partition; util-linux:libfdisk/src/dos.c:2323 dos_get_partition |
| libblkid | numbers = slot (empty ones used up); size 0 skipped, type 0 with a size listed; empty table: listed empty with the disk ID | util-linux:libblkid/src/partitions/dos.c:302 probe_dos_pt; util-linux:libblkid/src/partitions/dos.c:311 probe_dos_pt |
| parted | slot number; type 0 or length 0 skipped; boot = any non-zero; empty table accepted | parted:libparted/labels/dos.c:1161 read_table; parted:libparted/labels/dos.c:1195 read_table |
| gptfdisk | slot; every entry with a length, whatever the type | gptfdisk:basicmbr.cc:195 ReadMBRData |
| grub | slot; type 0 skipped, size not tested | grub:grub-core/partmap/msdos.c:173 grub_partition_msdos_iterate; grub:grub-core/partmap/msdos.c:191 grub_partition_msdos_iterate |
| edk2 | slot + 1; type 0 or size 0 skipped; no used entry: not an MBR | edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Mbr.c:55 PartitionValidMbr; edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Mbr.c:216 PartitionInstallMbrChildHandles |
| freebsd | slot; type 0, 0xEE, start 0 or size 0 skipped; an all-zero table with a BPB-like sector is refused | freebsd-src:sys/geom/part/g_part_mbr.c:505 g_part_mbr_read; freebsd-src:sys/geom/part/g_part_mbr.c:461 g_part_mbr_probe |
| Apple | slot + 1; type 0 or size 0 skipped; empty table: no partitions | IOStorageFamily:IOFDiskPartitionScheme.cpp:476 isPartitionUsed; IOStorageFamily:IOFDiskPartitionScheme.cpp:394 scan |

agreed: numbers are the slot, no sorting by start, any non-zero type is listed (all).
defined: four entries; an entry of type 0 or size 0 is not a partition: `unobserved` in the spec text read for this unit.

## MBR: CHS fields, disk signature, top bit, start beyond 4 GiB [PARTITIONS-VAL-MBR-017, -034, -044, -046]

| program | what it returns | pointer |
|---|---|---|
| libfdisk | LBA fields only for start and size (CHS only shown); disk ID read at 440 (display form `unobserved`); unsigned, 64-bit | util-linux:libfdisk/src/dos.c:2324 dos_get_partition; util-linux:libfdisk/src/dos.c:2335 dos_get_partition |
| libblkid | LBA only; ID `%08x` of the little-endian word; unsigned 64-bit | util-linux:libblkid/src/partitions/dos.c:269 probe_dos_pt; util-linux:libblkid/src/partitions/dos.c:305 probe_dos_pt |
| parted | LBA for extent (CHS only to guess geometry); disk signature not reported; 64-bit | parted:libparted/labels/dos.c:716 linear_start |
| gptfdisk | LBA; signature from offset 440; 64-bit | gptfdisk:basicmbr.cc:193 ReadMBRData |
| grub | LBA; signature not reported by the partmap; 64-bit | grub:grub-core/partmap/msdos.c:177 grub_partition_msdos_iterate |
| edk2 | LBA; copies the 4 signature bytes into the device path | edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Mbr.c:236 PartitionInstallMbrChildHandles |
| freebsd | LBA for extent (end sector field only for geometry); unsigned | freebsd-src:sys/geom/part/g_part_mbr.c:503 g_part_mbr_read; freebsd-src:sys/geom/part/g_part_mbr.c:509 g_part_mbr_read |
| Apple | LBA; signature not reported; 64-bit byte product | IOStorageFamily:IOFDiskPartitionScheme.cpp:546 instantiateMediaObject |

agreed: CHS never decides start or length; the fields are unsigned.
defined: LBA fields are 32-bit (ms-disks:how-basic-disks-work.txt:604).

## MBR: 55AA missing, boot flag other than 0x00/0x80 [PARTITIONS-CHK-MBR-032, PARTITIONS-VAL-MBR-024]

| program | what it returns | pointer |
|---|---|---|
| libfdisk | no signature: no table; boot flag not checked | util-linux:libfdisk/src/dos.c:949 dos_probe_label |
| libblkid | no signature: no table (magic); other flag: no table | util-linux:libblkid/src/partitions/dos.c:394 dos_pt_idinfo; util-linux:libblkid/src/partitions/dos.c:226 probe_dos_pt |
| parted | both refused | parted:libparted/labels/dos.c:466 msdos_probe; parted:libparted/labels/dos.c:495 msdos_probe |
| gptfdisk | bad signature: MBR invalid; flag not checked | gptfdisk:basicmbr.cc:213 ReadMBRData |
| grub | error "no signature"; flag with low bits set: error "bad boot flag" | grub:grub-core/partmap/msdos.c:165 grub_partition_msdos_iterate; grub:grub-core/partmap/msdos.c:169 grub_partition_msdos_iterate |
| edk2 | no signature: no MBR; flag not checked | edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Mbr.c:46 PartitionValidMbr |
| freebsd | both refused | freebsd-src:sys/geom/part/g_part_mbr.c:443 g_part_mbr_probe; freebsd-src:sys/geom/part/g_part_mbr.c:448 g_part_mbr_probe |
| Apple | bad signature: nothing; flag with low bits: whole map rejected | IOStorageFamily:IOFDiskPartitionScheme.cpp:361 scan; IOStorageFamily:IOFDiskPartitionScheme.cpp:491 isPartitionCorrupt |

agreed: both signature bytes are required (all). Odd boot flag: rejected by libblkid, parted, grub, freebsd, Apple; accepted by libfdisk, gptfdisk, edk2.
defined: the signature word is part of a valid MBR (efi-spec:efi-1.10.txt:17173 11.2.2.3); odd flag for a reader: silent here.

## MBR: partition past the disk, overlap, start 0, end above 2^32 [PARTITIONS-GRD-MBR-033, PARTITIONS-DMG-MBR-034, -016, PARTITIONS-VAL-MBR-020, -039]

| program | what it returns | pointer |
|---|---|---|
| libfdisk | all listed as written (start 0 too); no bounds or overlap test at load; 64-bit end | util-linux:libfdisk/src/dos.c:2324 dos_get_partition; util-linux:libfdisk/src/dos.c:965 dos_probe_label |
| libblkid | all listed as written; 64-bit | util-linux:libblkid/src/partitions/dos.c:314 probe_dos_pt |
| parted | past the disk: Ignore/Cancel; overlap: Ignore/Cancel; start 0: "recursive partition", Ignore skips the entry; 64-bit end | parted:libparted/labels/dos.c:1172 read_table; parted:libparted/disk.c:2091 _check_partition; parted:libparted/disk.c:2143 ped_disk_add_partition |
| gptfdisk | listed as written; 64-bit | gptfdisk:basicmbr.cc:195 ReadMBRData |
| grub | listed as written; 64-bit | grub:grub-core/partmap/msdos.c:177 grub_partition_msdos_iterate |
| edk2 | past the last block or overlapping: the whole MBR is invalid; start 0 accepted; the validity sums are 32-bit, so an end above 2^32 wraps and passes the end test | edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Mbr.c:61 PartitionValidMbr; edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Mbr.c:86 PartitionValidMbr |
| freebsd | start 0 skipped; past the disk or overlap: whole table rejected by the integrity check (default on); start + size - 1 is 32-bit, a wrapped end rejects it | freebsd-src:sys/geom/part/g_part_mbr.c:507 g_part_mbr_read; freebsd-src:sys/geom/part/g_part_mbr.c:521 g_part_mbr_read; freebsd-src:sys/geom/part/g_part.c:370 g_part_check_integrity |
| Apple | start 0 or past the media skipped; running past the end clipped; overlap listed; 64-bit | IOStorageFamily:IOFDiskPartitionScheme.cpp:520 isPartitionInvalid; IOStorageFamily:IOFDiskPartitionScheme.cpp:553 instantiateMediaObject |

agreed: none for past-the-disk or overlap. Start 0: listed by libfdisk, libblkid, gptfdisk, grub, edk2; skipped by freebsd, Apple, parted (asked).
defined: a partition must lie on the disk and not overlap, else the MBR is invalid (efi-spec:efi-1.10.txt:17173 11.2.2.3); start 0: silent.

## MBR: 4096-byte sectors [PARTITIONS-VAL-MBR-023]

| program | what it returns | pointer |
|---|---|---|
| libfdisk | entries in device sectors | util-linux:libfdisk/src/dos.c:2324 dos_get_partition |
| libblkid | times sector size / 512 | util-linux:libblkid/src/partitions/dos.c:291 probe_dos_pt |
| parted | device sectors; signature at byte 510 | parted:libparted/labels/dos.c:456 msdos_probe |
| gptfdisk | device blocks; reads the MBR as 512 bytes | gptfdisk:basicmbr.cc:222 ReadMBRData |
| grub | shifted by the log sector size | grub:grub-core/partmap/msdos.c:177 grub_partition_msdos_iterate |
| edk2 | media block size | edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Mbr.c:154 PartitionInstallMbrChildHandles |
| freebsd | provider sectors | freebsd-src:sys/geom/part/g_part_mbr.c:486 g_part_mbr_read |
| Apple | media block size | IOStorageFamily:IOFDiskPartitionScheme.cpp:546 instantiateMediaObject |

agreed: starts and sizes count logical sectors and the table is in the first 512 bytes (all).
defined: silent beyond the 32-bit sector fields (ms-disks:how-basic-disks-work.txt:604).

## Mixed: hybrid MBR read as GPT and as MBR [PARTITIONS-VAL-GPT-028, -002]

| program | what it returns | pointer |
|---|---|---|
| libfdisk | GPT (any 0xEE slot; see the protective MBR section of other-readers.md). Asked for the MBR: lists its entries, 0xEE among them | util-linux:libfdisk/src/gpt.c:954 valid_pmbr; util-linux:libfdisk/src/dos.c:949 dos_probe_label |
| libblkid | GPT; the DOS prober returns nothing when any entry is 0xEE | util-linux:libblkid/src/partitions/dos.c:234 probe_dos_pt |
| parted | GPT; msdos probe refuses a sector with 0xEE | parted:libparted/labels/dos.c:506 msdos_probe |
| gptfdisk | GPT, state `hybrid`; the MBR entries are kept by slot, numbers and starts as written | gptfdisk:basicmbr.cc:257 ReadMBRData |
| grub | GPT; msdos reader errors "dummy mbr" on any 0xEE | grub:grub-core/partmap/msdos.c:147 grub_partition_msdos_iterate |
| edk2 | GPT; the MBR driver, if reached, skips 0xEE and lists the other entries | edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Mbr.c:223 PartitionInstallMbrChildHandles |
| freebsd | GPT: 0xEE raises the GPT probe to high priority, above MBR | freebsd-src:sys/geom/part/g_part_gpt.c:906 g_part_gpt_probe; freebsd-src:sys/geom/part/g_part_mbr.c:464 g_part_mbr_probe |
| Apple | the FDisk scheme has no 0xEE test and would list every used entry; the scheme that wins is set outside the sources (`unobserved`) | IOStorageFamily:IOFDiskPartitionScheme.cpp:390 scan |

agreed: the GPT's partitions (libfdisk, libblkid, parted, gptfdisk, grub, edk2, freebsd). The MBR's entries only on request or where GPT fails.
defined: one 0xEE entry and nothing else in the protective MBR (efi-spec:efi-1.10.txt:17188 11.2.2.4); hybrid: silent.

## GPT: one-sector partition, end below start, past the disk, outside the usable range, overlap [PARTITIONS-VAL-GPT-013, PARTITIONS-GRD-GPT-041, -023, -024, -025]

| program | what it returns | pointer |
|---|---|---|
| libfdisk | one sector listed; end < start: listed with size 0; outside the range, past the disk, overlapping: listed as written (only `verify` reports) | util-linux:libfdisk/src/gpt.c:209 gpt_partition_size; util-linux:libfdisk/src/gpt.c:1917 gpt_get_partition; util-linux:libfdisk/src/gpt.c:2307 gpt_verify_disklabel |
| libblkid | outside FirstUsable..LastUsable (so past the disk too): left out, number used up; end < start with start usable passes that test: listed with a wrapped huge size; overlap listed | util-linux:libblkid/src/partitions/gpt.c:375 probe_gpt_pt; util-linux:libblkid/src/partitions/gpt.c:384 probe_gpt_pt |
| parted | end < start: partition cannot be created (geom.c `unobserved`) and the label is rejected; outside the disk and overlap: exception (outside-range: no test seen) | parted:libparted/labels/gpt.c:864 _parse_part_entry; parted:libparted/labels/gpt.c:1106 gpt_read; parted:libparted/disk.c:2143 ped_disk_add_partition |
| gptfdisk | listed as written; end < start: length 0 | gptfdisk:gptpart.cc:73 GPTPart::GetLengthLBA |
| grub | listed as written; end = start - 1 gives length 0, less wraps | grub:grub-core/partmap/gpt.c:106 grub_gpt_partition_map_iterate |
| edk2 | entries flagged out of range or overlapping are left out (the flags are set in `GptLib`, `unobserved`) | edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Gpt.c:236 PartitionInstallGptChildHandles |
| freebsd | one sector listed; end < start, outside the range or overlapping: whole table rejected | freebsd-src:sys/geom/part/g_part.c:363 g_part_check_integrity; freebsd-src:sys/geom/part/g_part.c:393 g_part_check_integrity |
| Apple | **one sector (start = end) skipped**; past the media skipped; end = start - 1 listed with length 0, smaller wraps to a huge size that passes the test; no range or overlap test | IOStorageFamily:IOGUIDPartitionScheme.cpp:615 isPartitionInvalid; IOStorageFamily:IOGUIDPartitionScheme.cpp:619 isPartitionInvalid |

agreed: one sector: listed (all but Apple). Bad extents: none.
defined: the partition is the blocks start to end inclusive (efi-spec:efi-1.10.txt:17028 11.2.2) within the usable range (efi-spec:efi-1.10.txt:16876 11.2.2); reader behaviour on breach silent.

## GPT: unused entries, residue, slot order, unknown type, empty table [PARTITIONS-VAL-GPT-014, -023, -024, -025, -026]

| program | what it returns | pointer |
|---|---|---|
| libfdisk | numbers = slot, table order; **lists an entry with zero type if its start is non-zero**; unknown types listed; empty table accepted | util-linux:libfdisk/src/gpt.c:1917 gpt_get_partition |
| libblkid | slot numbers; zero type skipped; any type listed; empty table: GPT with no partitions | util-linux:libblkid/src/partitions/gpt.c:379 probe_gpt_pt |
| parted | slot numbers; zero type skipped | parted:libparted/labels/gpt.c:1102 gpt_read; parted:libparted/labels/gpt.c:1110 gpt_read |
| gptfdisk | slot numbers; used = non-zero type | gptfdisk:gptpart.cc:145 GPTPart::IsUsed |
| grub | index = slot; zero type skipped | grub:grub-core/partmap/gpt.c:102 grub_gpt_partition_map_iterate |
| edk2 | slot + 1; zero type skipped | edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Gpt.c:235 PartitionInstallGptChildHandles |
| freebsd | slot + 1; zero type skipped; zero entry count is invalid | freebsd-src:sys/geom/part/g_part_gpt.c:1069 g_part_gpt_read; freebsd-src:sys/geom/part/g_part_gpt.c:511 gpt_read_hdr |
| Apple | slot + 1; zero type skipped | IOStorageFamily:IOGUIDPartitionScheme.cpp:577 isPartitionUsed |

agreed: slot numbers, no sorting, zero type GUID is unused (all but libfdisk's residue case).
defined: a zero type GUID marks an unused entry (efi-spec:efi-1.10.txt:16993 11.2.2; efi-spec:efi-1.10.txt:17053 Table 11-3).

## GPT: entry count and entry size [PARTITIONS-VAL-GPT-019, -028, -029, PARTITIONS-GRD-GPT-040, -027]

| program | what it returns | pointer |
|---|---|---|
| libfdisk | follows count and stride; size < 128 invalid; a table larger than its limit or reaching FirstUsableLBA invalid | util-linux:libfdisk/src/gpt.c:1212 gpt_read_header; util-linux:libfdisk/src/gpt.c:1023 gpt_read_entries; util-linux:libfdisk/src/gpt.c:360 gpt_get_entry |
| libblkid | follows count; size must be exactly 128; count 0 or product >= 4 GiB invalid | util-linux:libblkid/src/partitions/gpt.c:276 get_gpt_header |
| parted | count and stride from the header; size a multiple of 8 and >= 128; no count limit seen | parted:libparted/labels/gpt.c:714 _header_is_valid; parted:libparted/labels/gpt.c:1096 gpt_read |
| gptfdisk | follows count (128+ ok); size other than 128 is forced to 128 with a warning, so 256 reads padding as entries and the array CRC fails; a huge count allocates that many | gptfdisk:gpt.cc:1069 GPTData::LoadHeader; gptfdisk:gpt.cc:1114 GPTData::LoadPartitionTable |
| grub | count and stride from the header, no checks (size 0 rereads entry 1 count times); huge count loops | grub:grub-core/partmap/gpt.c:96 grub_gpt_partition_map_iterate; grub:grub-core/partmap/gpt.c:123 grub_gpt_partition_map_iterate |
| edk2 | count and stride from the header; the product is 32-bit; header limits `unobserved` | edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Gpt.c:201 PartitionInstallGptChildHandles; edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Gpt.c:234 PartitionInstallGptChildHandles |
| freebsd | count 1..4096, size 128..1024 and a multiple of 8; array must lie outside the usable range | freebsd-src:sys/geom/part/g_part_gpt.c:511 gpt_read_hdr; freebsd-src:sys/geom/part/g_part_gpt.c:557 gpt_read_tbl; freebsd-src:sys/geom/part/g_part_gpt.c:520 gpt_read_hdr |
| Apple | size 128..65535, count at most 65535; empty array: nothing | IOStorageFamily:IOGUIDPartitionScheme.cpp:458 scan; IOStorageFamily:IOGUIDPartitionScheme.cpp:473 scan; IOStorageFamily:IOGUIDPartitionScheme.cpp:494 scan |

agreed: only NumberOfPartitionEntries entries are read; SizeOfPartitionEntry is the stride (all but libblkid, which wants 128, and gptfdisk). Size below 128: rejected by libfdisk, libblkid, parted, freebsd, Apple.
defined: the header's count and size (efi-spec:efi-1.10.txt:16837 11.2.2); unused space at the end of an entry is reserved (efi-spec:efi-1.10.txt:17019 11.2.2).

## GPT: names and attributes [PARTITIONS-VAL-GPT-022, -031, -032, -033, -034, -035, -042]

| program | what it returns | pointer |
|---|---|---|
| libfdisk | at most 36 units; NUL, surrogate and BMP handling `unobserved` (decoder not read); attributes 64-bit, no entry hidden | util-linux:libfdisk/src/gpt.c:1939 gpt_get_partition; util-linux:libfdisk/src/gpt.c:1935 gpt_get_partition |
| libblkid | at most 36 units, decoder `unobserved`; **trailing white space trimmed**; 64-bit attributes kept | util-linux:libblkid/src/partitions/gpt.c:397 probe_gpt_pt; util-linux:libblkid/src/partitions/partitions.c:1378 blkid_partition_set_utf8name |
| parted | 36 units plus a NUL; converts the 72 bytes with iconv UCS-2LE, so a surrogate may fail with a warning (`unobserved`); nothing trimmed; attributes kept | parted:libparted/labels/gpt.c:873 _parse_part_entry; parted:libparted/labels/gpt.c:1740 gpt_partition_get_name |
| gptfdisk | stops at the first NUL or 36 units; non-BMP decoded; unpaired surrogate cuts the name there; spaces kept | gptfdisk:gptpart.cc:92 GPTPart::GetDescription; gptfdisk:gptpart.cc:117 GPTPart::GetDescription |
| grub | name and attributes not used | grub:grub-core/partmap/gpt.c:105 grub_gpt_partition_map_iterate |
| edk2 | passes the raw entry; an entry GptLib marks OS-specific is left out (which attribute bit: `unobserved`) | edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Gpt.c:238 PartitionInstallGptChildHandles; edk2:MdeModulePkg/Universal/Disk/PartitionDxe/Gpt.c:267 PartitionInstallGptChildHandles |
| freebsd | at most 36 units up to NUL; surrogate pairs decoded, unpaired becomes U+FFFD, BOM units dropped; attributes never hide an entry | freebsd-src:sys/geom/part/g_part_gpt.c:1396 g_gpt_printf_utf16; freebsd-src:sys/geom/part/g_part_gpt.c:1409 g_gpt_printf_utf16; freebsd-src:sys/geom/part/g_part_gpt.c:599 gpt_read_tbl |
| Apple | converts the 72-byte field to UTF-8 (converter `unobserved`); 64-bit attributes | IOStorageFamily:IOGUIDPartitionScheme.cpp:642 instantiateMediaObject; IOStorageFamily:IOGUIDPartitionScheme.cpp:702 instantiateMediaObject |

agreed: attributes never remove a partition from the list (all but edk2). Names end at NUL or 36 units (gptfdisk, freebsd); unpaired surrogate: none.
defined: 72 bytes of Unicode string (efi-spec:efi-1.10.txt:17017 11.2.2); attribute bits reserved in 1.10 (efi-spec:efi-1.10.txt:17015 11.2.2).
