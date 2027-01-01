# sgdisk 1.0.10 (gptfdisk) on an image file

Pointers: `gptfdisk:<file>:line symbol`. Brackets give the stub IDs a section answers. "Field edit" means neither writer makes the form.

## Option processing, saving and guards [PARTITIONS-VAL-GPT-031]
- Options run in command-line order after loading; the save happens at the end only if something changed, no error occurred, the disk is GPT (or `-g`), and not `--pretend` (gptfdisk:gptcl.cc:66 DoOptions; gptcl.cc:502).
- A non-GPT disk without `-g`: "Non-GPT disk; not saving changes. Use -g to override.", exit 3; any failed option: "Error encountered; not saving changes.", exit 4; load failure allows only `-l -o -v -z -Z`, exit 2 (gptfdisk:gptcl.cc:502; gptcl.cc:460).
- Valid GPT with an MBR that has no 0xEE: the MBR is chosen (abort); invalid MBR with valid GPT: GPT used and a new PMBR written on save; invalid GPT with valid MBR: converted in memory (gptfdisk:gpt.cc:1634 UseWhichPartitions). So PARTITIONS-VAL-GPT-031 forms are read as MBR or repaired, never written as such by a normal save; see `-m`, `-z`.

## Sector size on a file [PARTITIONS-VAL-GPT-001]
- Sector size comes from the device ioctl and falls back to 512 on a regular file; there is no option (gptfdisk:diskio-unix.cc:157 GetBlockSize). Geometry falls back to 255 heads, 63 sectors (diskio-unix.cc:224; diskio-unix.cc:242). So sgdisk makes only 512-byte-sector images here.

## Loading and alignment
- A new disk gets empty GPT data and a protective MBR; a disk not larger than 2 arrays + 3 is refused; alignment is computed after load (gptfdisk:gpt.cc:839 LoadPartitions).
- Default alignment 2048 sectors (gptfdisk:gpt.h:19); on a disk with partitions it is the largest power of two up to 2048 dividing all starts (gptfdisk:gpt.cc:2524 ComputeAlignment; gpt.h:21).
- `-a n` sets it (n > 0, warns when not a multiple of the physical size) (gptfdisk:gpt.cc:2496 SetAlignment).

## -o: clear [PARTITIONS-VAL-GPT-010]
- 128 entries, revision 0x00010000, HeaderSize 92, header at LBA 1, array at LBA 2, FirstUsable 34, LastUsable = total - 34, backup at total-1 with array at LastUsable+1, random disk GUID (gptfdisk:gpt.cc:2030 ClearGPTData; gptcl.cc:357). Old moved arrays are not erased.
- Revision, HeaderSize and entry size are fixed (entry size != 128 is forced to 128 on load, gpt.cc:1053 LoadHeader): GPT-004, GPT-005 are field edits.

## -n: new partition
- `-n num:start:end`; num 0 = first free slot. Default start = aligned start of the largest free block; default end = end of that free run (`-I` aligns it) (gptfdisk:gptcl.cc:321; gpt.cc:2345 FindFirstInLargest; gpt.cc:2398 FindLastInFree).
- Values: empty or 0 = default; suffix K M G T P E = bytes divided by sector size; `+x` = relative to the default (end: start + x - 1), `-x` = high - x (gptfdisk:support.cc:135 IeeeToInt).
- Even an explicit start is aligned (down when possible, else up) with "Information: Moved requested sector..." (gptfdisk:gpt.cc:2179 Align; gpt.cc:1976 CreatePartition). Slot must be free and the range free, else "Could not create partition" and nothing is saved (gpt.cc:1976).
- Type 0x8300 = 0FC63DAF-8483-4772-8E79-3D69D8477DE4 (gptfdisk:support.h:45), random unique GUID, attributes 0. Name stays empty: a blank entry has name "" and type change renames only when the name equals the old type name (gptfdisk:gptpart.cc:164 GPTPart::SetType; parttypes.cc:78).

## -t -c -u -U -A: entry fields [PARTITIONS-VAL-GPT-005]
- `-t num:hex|GUID` (num 0 = the one just made); fewer than 32 characters is a hex code (8200 = 0657FD6D-..., 0700 = EBD0A0A2-...) (gptfdisk:parttypes.cc:567; gptcl.cc:400).
- `-c num:name` UTF-16LE, max 36 units; unused slot errors (gptfdisk:gptpart.cc:199 SetName).
- `-u num:guid`; unused slot silently ignored but still saved (gptfdisk:gpt.cc:2123 SetPartitionGUID; gptcl.cc:423). `-U guid|R` disk GUID (gpt.cc:2115 SetDiskGUID; gptcl.cc:433). GUIDs stored mixed-endian (GPT-006).
- `-A num:set|clear|toggle|...:bit` (gptfdisk:attributes.cc:144; gpt.cc:2615 ManageAttributes).

## -S: array size [PARTITIONS-VAL-GPT-007]
- Rounds n up to a multiple of 4 ("Adjusting GPT size from ...") (gptfdisk:gpt.cc:1846 SetGPTSize; gpt.h:143). Refused if the highest used entry >= n; FirstUsable = array LBA + sectors; the backup moves to the end (gpt.cc:1846). Overlaps with partitions abort the save (gpt.cc:452 CheckGPTSize).
- So sgdisk cannot write 9 entries; use sfdisk `table-length` (sfdisk.md). 56 and 256 work with either.

## -j: move the main array [PARTITIONS-VAL-GPT-006]
- `-j sector` needs sector >= 2 and sector + array <= first used LBA (gptfdisk:gpt.cc:1909 MoveMainTable). Sets FirstUsable = sector + array; the backup array stays at LastUsable+1; LastUsable is not recomputed; the old array at LBA 2 is not erased, so LBA 2 keeps stale entries unless overwritten by field edit.
- GPT-007 recipe: `sgdisk -n 1:4096:+8M -j 2048 disk.img` (other bytes at LBA 2: field edit or keep the stale array and then change partitions so they differ).

## -k: move the backup array [PARTITIONS-GPT-010]
- `-k sector` needs sector > last used LBA and sector + array < total (gptfdisk:gpt.cc:1926 MoveSecondTable). LastUsable = sector - 1, backup array at sector, header stays at total-1, so a gap follows the array when sector + array < total-1. Old array not erased. (FindLastUsedLBA has a quirk, gpt.cc:2331.)
- GPT-010 recipe: `sgdisk -o -n 1:2048:+8M -k 100000 disk.img`, then damage the primary by field edit.

## -e: move the backup to the end [PARTITIONS-VAL-GPT-008]
- Sets the backup header to total-1 and LastUsable = total - FirstUsable; regenerates the protective MBR when LastUsable changed (hybrid: resize and recompute CHS) (gptfdisk:gpt.cc:2084 MoveSecondHeaderToEnd). After `-j` with a smaller array position this shrinks LastUsable differently and can leave a gap before the backup header.
- GPT-009 is made by enlarging the file without running sgdisk: any save moves the backup to the end (gpt.cc:1183 SaveGPTData).

## -d and -s
- `-d num` zeroes the entry, no renumbering; num outside the used low..high range fails, an unused slot inside it succeeds (gptfdisk:gpt.cc:1953 DeletePartition; gptcl.cc:238).
- `-s` sorts entries by first LBA, unused last (gptfdisk:gpt.cc:2000 SortGPT; gptpart.cc:287).

## -g: MBR to GPT
- `-g` enables saving a converted disk; MBR slots map by index, types 05/0F/85/00/EE skipped, so logicals keep index 4+ (entries 5+); entries get the type name; protective MBR written, boot code kept (gptfdisk:gptcl.cc:264; gpt.cc:1704 XFormPartitions; mbr.cc:133). A first partition below LBA 34 fails the save (gpt.cc:452).

## -m: GPT to MBR [PARTITIONS-VAL-GPT-031]
- `-m n:n...` max 4 entries; MBR type = hex code / 0x100 (8300 to 83, 0700 to 07), status 0, too-large partitions refused (gptfdisk:gptcl.cc:521 BuildMBR; gptpart.cc:150). Unless pretending, SaveMBR then DestroyGPT (gptcl.cc:307; gpt.cc:1476; basicmbr.cc:374).
- DestroyGPT clears to defaults first and zeroes the DEFAULT positions only (LBA 1, 16384 bytes at LBA 2 and at the default backup array, last LBA), so arrays moved with -j/-k survive (gptfdisk:gpt.cc:1483). The new MBR's boot code is zeroed; its disk signature is not set by the constructor: `unobserved` (basicmbr.cc:33; basicmbr.cc:1014).

## -z, -Z: destroy [PARTITIONS-VAL-GPT-031]
- `-z` DestroyGPT (above), keeps MBR; `-Z` also zeroes sector 0 (512 bytes) (gptfdisk:gptcl.cc:441; gptcl.cc:448; gpt.cc:1545 DestroyMBR). `-z` leaves a 0xEE entry over no GPT, not the PARTITIONS-VAL-GPT-031 form; zeroing only LBA 0 with the GPT intact is a field edit.

## Loading damaged or changed disks [PARTITIONS-VAL-GPT-003, PARTITIONS-GRD-GPT-032, PARTITIONS-DMG-GPT-033, PARTITIONS-DMG-GPT-034, PARTITIONS-CHK-GPT-035, PARTITIONS-INV-GPT-005, PARTITIONS-CHK-GPT-036, PARTITIONS-GRD-GPT-037, PARTITIONS-INV-GPT-008, PARTITIONS-CHK-GPT-036, PARTITIONS-INV-GPT-010, PARTITIONS-DMG-GPT-038]
- An oversized 0xEE is auto-repaired when the GPT is valid (gptfdisk:gpt.cc:800 PartitionScan); other sizes are kept. The backup is read at the primary's AlternateLBA if the header CRC is good and it is within the disk, else at the last LBA (gptfdisk:gpt.cc:921 ForceLoadGPTData).
- Saving moves a backup beyond the disk or short of the last LBA to the end without asking (sgdisk is quiet) (gpt.cc:1183 SaveGPTData). sgdisk writes none of the INV-GPT damaged forms: field edits or truncation.

## Writing on save and the protective MBR [PARTITIONS-VAL-GPT-002, PARTITIONS-VAL-GPT-003, PARTITIONS-DMG-GPT-009, PARTITIONS-VAL-GPT-011]
- Order: backup array, backup header, primary array, primary header, then the 512-byte protective MBR (gptfdisk:gpt.cc:1183 SaveGPTData; gpt.cc:1374 SaveHeader; gpt.cc:1394 SavePartitionTable). Array write = entry size x entry count. An interrupted update leaves the backup new and the primary old (PARTITIONS-DMG-GPT-009: combine two images).
- A newly made PMBR: entry 1 status 0, type EE, start 1, size total-1 (capped 0xFFFFFFFF), disk signature 0, CHS computed from the LBAs, FF FF FF only when unrepresentable (gptfdisk:mbr.cc:47 MakeProtectiveMBR; mbrpart.cc:176 SetLocation; mbrpart.cc:258 LBAtoCHS). An existing PMBR is kept unless one of the rules above remakes it.
- Only slot 1 is made (GPT-002), no boot flag (PARTITIONS-VAL-GPT-011: `sfdisk --activate`, sfdisk.md).

## base: sgdisk gpt, 64 MiB, 2 partitions
```
truncate -s 64M disk.img
sgdisk -U 11111111-2222-3333-4444-555555555555 \
  -n 1:2048:+8M  -t 1:8300 -c 1:root -u 1:A1111111-B222-4333-8444-C55555555551 \
  -n 2:40960:+4M -t 2:0700 -c 2:data -u 2:A1111111-B222-4333-8444-C55555555552 \
  -A 2:set:0 -A 2:set:60 disk.img
```
File 67108864 bytes, 131072 sectors of 512. CRCs computed from the field values, not run.
- PMBR (LBA 0): entry 1 `00 00 02 00 ee 28 20 08 01 00 00 00 ff ff 01 00`, 55 AA.
- Primary header LBA 1 (byte 512): Alternate 131071, FirstUsable 34, LastUsable 131038, array LBA 2, 128 x 128, HeaderCRC 0x3c699e2b, ArrayCRC 0x1fdb5323.
- Primary array LBA 2..33 (byte 1024, 16384 bytes). Entry 1: 2048-18431 (byte 1048576, 8388608 bytes). Entry 2: 40960-49151 (byte 20971520, 4194304 bytes), attrs 0x1000000000000001.
- Backup array LBA 131039..131070 (byte 67091968); backup header LBA 131071 (byte 67108352): Alternate 1, array LBA 131039, HeaderCRC 0xb26552ee.
- Free: 34-2047, 18432-40959, 49152-131038.

## -h: hybrid MBR [PARTITIONS-VAL-GPT-028, PARTITIONS-VAL-GPT-029]
- `-h n[:n...][:EE]`: at most 3 GPT partitions (4 minus the 0xEE); any unused or too big one aborts with "Problem creating MBR!" (gptfdisk:gptcl.cc:521 GPTDataCL::BuildMBR; gptpart.cc:150 IsSizedForMBR: start and length must fit 32 bits).
- Real entries: start and length of the GPT partition, type = GPT hex code / 0x100 (8300 to 83, 0700 to 07, EF00 to EF), boot flag 0; put in slots 2..4 in the order LISTED, or slots 1..3 with `:EE`. No overlap or order check (gptcl.cc:521; basicmbr.cc:1030 AddPart).
- 0xEE: start 1, boot 0, length = last free sector before the first mirrored partition (basicmbr.cc:1443 FindLastInFree), so it covers only LBA 1..that; slot 1, or with `:EE` the slot after the real ones. Space after later partitions is not covered.
- The new MBR replaces the whole sector: boot code zero (basicmbr.cc:993 EmptyMBR); the disk signature is not set by the constructor: `unobserved` (basicmbr.cc:33).
- A later save keeps the hybrid MBR as loaded; GPT edits are not mirrored into it (see "Writing on save"). So PARTITIONS-VAL-GPT-029's stale entry is `-h`, then delete and re-make that GPT partition with another size (`-d 1 -n 1:2048:+4M`). PARTITIONS-VAL-GPT-028's last-slot form is `-h 1:2:EE`.

## base: sgdisk hybrid, 64 MiB [PARTITIONS-VAL-GPT-028, PARTITIONS-VAL-GPT-029]
The `sgdisk gpt, 64 MiB, 2 partitions` base above, then `sgdisk -h 1:2 disk.img`. GPT bytes as there; only LBA 0 changes. CHS with 255/63, computed, not run.

| slot (byte) | type | start | size | 16 bytes |
|---|---|---|---|---|
| 1 (446) | EE | 1 | 2047 | 00 00 02 00 ee 20 20 00 01 00 00 00 ff 07 00 00 |
| 2 (462) | 83 | 2048 | 16384 | 00 20 21 00 83 25 24 01 00 08 00 00 00 40 00 00 |
| 3 (478) | 07 | 40960 | 8192 | 00 8c 0b 02 07 0f 0c 03 00 a0 00 00 00 20 00 00 |

Slot 4 zero; 55 AA at 510. File 67108864 bytes.

## Entry forms: names, attributes, types, GUIDs, gaps [PARTITIONS-VAL-GPT-013, PARTITIONS-VAL-GPT-014, PARTITIONS-VAL-GPT-015, PARTITIONS-VAL-GPT-016, PARTITIONS-VAL-GPT-017, PARTITIONS-VAL-GPT-018, PARTITIONS-VAL-GPT-019, PARTITIONS-VAL-GPT-020, PARTITIONS-VAL-GPT-021, PARTITIONS-VAL-GPT-022, PARTITIONS-VAL-GPT-023, PARTITIONS-VAL-GPT-024, PARTITIONS-VAL-GPT-025, PARTITIONS-VAL-GPT-026, PARTITIONS-VAL-GPT-026, PARTITIONS-VAL-GPT-027, PARTITIONS-GRD-GPT-040, PARTITIONS-GRD-GPT-041, PARTITIONS-GRD-GPT-042, PARTITIONS-INV-GPT-024, PARTITIONS-INV-GPT-025, PARTITIONS-GRD-GPT-043]
- `-c n:name`: the argument is split at ':', so a name cannot hold one (gptfdisk:gptcl.cc:598 GetString; gptcl.cc:216). The pinned Makefile builds without `USE_UTF16` (Makefile:69): UTF-8 is converted to UTF-16LE, non-BMP to a surrogate pair (dropped if only one unit is left), at most 36 units, rest of the array zeroed; spaces are kept (gptfdisk:gptpart.cc:199 GPTPart::SetName). 36 units = no NUL (PARTITIONS-VAL-GPT-022); no old tail (PARTITIONS-VAL-GPT-023: parted.md); `'data  '` = PARTITIONS-VAL-GPT-027; accented, CJK, emoji = PARTITIONS-VAL-GPT-024.
- PARTITIONS-VAL-GPT-025: the converter does not reject surrogate code points written as 3-byte UTF-8, so `-c "1:$(printf '\xed\xa0\x80')"` stores the unit D800 alone (code-derived, gptpart.cc:199; `unobserved`). 35 letters before it puts it in unit 36.
- `-A n:set|clear|toggle:bit` (any bit 0..63), `n:=:hexmask`, `n:or|nand|xor:hexmask` (gptfdisk:attributes.cc OperateOnAttributes; gptcl.cc:173). PARTITIONS-VAL-GPT-026: `-A 1:set:0 -A 1:set:60 -A 1:set:62 -A 1:set:63`; PARTITIONS-VAL-GPT-026: `-A 1:set:1 -A 1:set:5`.
- `-t n:GUID` takes any GUID (GPT-025); the unused (all-zero) type is refused (gptcl.cc:400), so a zero type with residue (GPT-023) is a field edit; `-d` zeroes the whole entry.
- PARTITIONS-VAL-GPT-013: `-n 1:2048:2048`. GPT-022: `-n 2:... -n 5:... -n 128:...` leaves the other slots zero. GPT-024: `-n 1:40960:+4M -n 2:2048:+4M`; `-s` would remove it. PARTITIONS-VAL-GPT-018: `-o` alone. GPT-027: `-S 256 -n 200:0:+1M`. PARTITIONS-VAL-GPT-020: `-S 4`; stale bytes after the fourth entry need a field edit, because `-S` refuses while a higher slot is used.
- Field edits (sgdisk writes none): entry size 256 or below 128 (PARTITIONS-VAL-GPT-021, PARTITIONS-GRD-GPT-040), end below start (PARTITIONS-GRD-GPT-041), outside the usable range (INV-GPT-024), overlap (INV-GPT-025), huge count or size (PARTITIONS-GRD-GPT-043). PARTITIONS-GRD-GPT-042: truncate the file or field edit.
