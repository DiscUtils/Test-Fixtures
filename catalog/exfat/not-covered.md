# What the `exfat` collection does not cover

Every form on disk that we know of and that has no image of its own, with the reason. Written by `candidates.py report` from `candidates.tsv`: change the table,
not this text. What makes a form a case, and what valid, damage, guard and check mean, is in `.claude/skills/_shared/case-rules.md`.

| Part | Forms |
|---|---|
| To become a case | 0 |
| Cannot be built | 1 |
| Not decided | 20 |
| Left out | 105 |

## Cannot be built

These would be cases, but we have no way to make the disk. The reason says what is missing.

### Other

- **a name whose File Name entry holds 0000h before NameLength characters**: The name of /a.bin is a, 0000h, b, i, n with NameLength 5 and a matching NameHash.
  - Reason: Built in round 9 as an image and observed with Linux v7.3: the listing shows /a (the name ends at the first 0000h, NameLength not used), but opening the file fails (error-on-access), so the program does not accept the form; exfatprogs 1.4.5 fixes its name length and hash (exit 1). No case. The leniency of r7 (dropped disk exfat-inv-name-004-b0) is not confirmed.
  - Mistake of a careless reader: Takes the first 0000h for the end of the name and lists /a for the file.
  - Where it comes from: linux:fs/exfat/dir.c:20 exfat_get_uniname_from_ext_entry

## Not decided

Nobody has judged these yet, or no class of the rule book fits them. The reason says which, where there is one.

### DIR: directory as a list of entries: size, end, nesting; system entries of the root

- **EXFAT-VAL-DIR-009: the folder of 256 MiB is made by an edit and not by 386318 files.**: EXFAT-VAL-DIR-009: the folder of 256 MiB is made by an edit and not by 386318 files.
  - Reason: not-covered.md: Held, but not from the writer that the record names

### ENTRY: entry set of a file: checksum, secondary entries, attribute bits

- **AllocationPossible (bit 0 of GeneralSecondaryFlags) is set in every Stream Extension**: AllocationPossible (bit 0 of GeneralSecondaryFlags) is set in every Stream Extension
  - Reason: r14: doubtful (NOTE-14): by the specification place and length are undefined where the bit is clear, and Windows has not read such a disk. | rule B-none: r5: Linux never tests AllocationPossible of a Stream Extension; the field is not looked at. | r4: AllocationPossible cleared on a chained file with checksum recomputed: no cause, and no real reader acts on it. | r3: One chosen bit with checksum recomputed; no reader we hold acts on it,
  - Mistake of a careless reader: A reader that honours the clear bit returns an empty file.
  - Old name: EXFAT-INV-SET-009
  - Where it comes from: linux:fs/exfat/namei.c:672 exfat_find

### FILE: data length, valid data length and first cluster of a file

- **/b.bin has a DataLength and a ValidDataLength of 0 and keeps its first cluster and NoFatCh** (guard): /b.bin has a DataLength and a ValidDataLength of 0 and keeps its first cluster and NoFatChain.
  - Reason: r14: no program is named that leaves such a disk; until one is, it is no guard. a camera or player that takes the first cluster and loses power before it writes the length would leave this, with a right checksum. Likely, but no program is named; Windows gives an error for the file, Linux reads it as empty. Keep without a name?
  - Mistake of a careless reader: Takes the last cluster of the run as FirstCluster + count - 1 with count 0 (unsigned underflow, a huge read), or reads cluster 7 and returns B bytes.
  - Old name: EXFAT-GRD-FILE-009
  - Where it comes from: exfat-spec:exfat-specification.md:1828
- **`silent`: EXFAT-VAL-FILE-006 EXFAT-GRD-FILE-007 (b1) EXFAT-INV-SET-009: the wrong reader**: `silent`: EXFAT-VAL-FILE-006, EXFAT-GRD-FILE-007 (b1), EXFAT-INV-SET-009: the wrong reader gives nothing or zeros.
  - Reason: not-covered.md: Held, but no wrong reader proves it

### NAME: File Name entries, name length and name hash

- **The name of /a.bin is abin its second character is a backslash which the specification for** (valid): The name of /a.bin is a\\bin: its second character is a backslash, which the specification forbids in a name.
  - Reason: no writer makes it (the specification forbids the character in a name, and Windows and Linux refuse to create it). Windows Server 2025 lists the name but cannot open the file by it (error 3); Linux lists and opens it. No cause of damage is known
  - Mistake of a careless reader: Takes the backslash for a path separator, or refuses the name for its character, so that /a\\bin is missing from the listing and its user sees the file lost.
  - Old name: EXFAT-VAL-NAME-013
  - Where it comes from: exfat-spec:exfat-specification.md:3565

### UPCASE: up-case table: place, compression, checksum

- **an up-case table whose DataLength goes beyond the words that complete the mapping of 0000h** (valid): an up-case table whose DataLength goes beyond the words that complete the mapping of 0000h-FFFFh, with TableChecksum over all DataLength bytes (a form no writer is known to make)
  - Reason: r14: no writer makes the form, and Windows Server 2025, like Linux 7.3, does not use the volume's table on this disk: U+00A1 .txt is not found (read on 2026-12-31). Back when an original program reads it right
  - Mistake of a careless reader: Stops checksumming where the 65536th mapping is reached or indexes past 65536 entries, so the valid table is rejected and names do not open by the volume's mappings.
  - Old name: EXFAT-VAL-UPCASE-003
  - Where it comes from: linux:fs/exfat/nls.c:682 exfat_load_upcase_table

### Other

- **`does not end`: EXFAT-GRD-CHAIN-012 EXFAT-GRD-CHAIN-013 EXFAT-GRD-DIR-014**: `does not end`: EXFAT-GRD-CHAIN-012, EXFAT-GRD-CHAIN-013, EXFAT-GRD-DIR-014, EXFAT-GRD-NAME-014.
  - Reason: not-covered.md: Held, but no wrong reader proves it
- **`gate`: the right reader refuses or fails and one without the test gives what the**: `gate`: the right reader refuses or fails, and one without the test gives what the unbroken volume holds. Most rules of the boot sector.
  - Reason: not-covered.md: Held, but no wrong reader proves it
- **`judged`: EXFAT-VAL-TIME-005 and EXFAT-VAL-TIME-007 need a reader in another time zone**: `judged`: EXFAT-VAL-TIME-005 and EXFAT-VAL-TIME-007 need a reader in another time zone than UTC; EXFAT-GRD-BOOT-022 and EXFAT-GRD-BOOT-022 give no volume either way; Linux itself refuses or fails the volume of EXFAT-VAL-BITMAP-004, EXFAT-VAL-BITMAP-006 and both of EXFAT-DMG-BOOT-028, EXFAT-DMG-BOOT-029.
  - Reason: not-covered.md: Held, but no wrong reader proves it
- **`no sibling`: EXFAT-VAL-BITMAP-001 EXFAT-VAL-BOOT-005 EXFAT-VAL-DIR-002**: `no sibling`: EXFAT-VAL-BITMAP-001, EXFAT-VAL-BOOT-005, EXFAT-VAL-DIR-002, EXFAT-VAL-BOOT-016, EXFAT-VAL-ENTRY-002, EXFAT-VAL-TIME-004: the mistake fails on ordinary volumes as well.
  - Reason: not-covered.md: Held, but no wrong reader proves it
- **`prose`: older not-covered.md cases and rules: none is missing.**: `prose`: older not-covered.md, cases and rules: none is missing.
  - Reason: Text of the older not-covered.md (format6 report), kept as a note; the page is now made from this file.
- **`prose`: older not-covered.md held but no wrong reader proves it: pro**: `prose`: older not-covered.md, held but no wrong reader proves it: proof-kinds.tsv has each image, case, mistake and kind.
  - Reason: Text of the older not-covered.md (format6 report), kept as a note; the page is now made from this file.
- **`prose`: older not-covered.md second values without an image: another**: `prose`: older not-covered.md, second values without an image: another image shows the same mistake; the older pruned.tsv had a line for each.
  - Reason: Text of the older not-covered.md (format6 report), kept as a note; the page is now made from this file.
- **`prose`: older not-covered.md: every live case and rule is held in a f**: `prose`: older not-covered.md: every live case and rule is held in a fixture; the page lists what is on no image besides and what no wrong reader proves.
  - Reason: Text of the older not-covered.md (format6 report), kept as a note; the page is now made from this file.
- **a name with a slash in it**: The name of /a.bin holds a slash, 002Fh.
  - Reason: No writer makes it, and it has no image: Linux ends the root listing with EIO at that entry. The form with a backslash is a candidate too.
  - Mistake of a careless reader: Takes the slash for a path separator and loses the file.
  - Where it comes from: exfat-spec:exfat-specification.md:3565
- **Dropped elements of a rule's break: BITMAP-002 BITMAP-004 (the up-case table's cluster)**: Dropped elements of a rule's break: BITMAP-002, BITMAP-004 (the up-case table's cluster), BOOT-004, BOOT-011, CHAIN-001, CHAIN-004, CHAIN-005, CHAIN-007, EXFAT-DMG-CHAIN-019, DIR-001, DIR-003, FILE-002, LABEL-001, LABEL-003, NAME-002, NAME-007, REGION-001, TIME-002, UPCASE-001, UPCASE-006 and UPCASE-009.
  - Reason: not-covered.md: Second values without an image
- **EXFAT-VAL-BOOT-001: sectors of 1024 and 2048 bytes (4096 is held). EXFAT-STATE-003:**: EXFAT-VAL-BOOT-001: sectors of 1024 and 2048 bytes (4096 is held). EXFAT-STATE-003: ClearToZero alone. EXFAT-VAL-LABEL-008: a deleted GUID entry alone.
  - Reason: not-covered.md: Second values without an image
- **EXFAT-VAL-FILE-003 EXFAT-VAL-BOOT-004 and EXFAT-VAL-DIR-007 depart from their records in**: EXFAT-VAL-FILE-003, EXFAT-VAL-BOOT-004 and EXFAT-VAL-DIR-007 depart from their records in how much data is written (\[departures.tsv\](departures.tsv)).
  - Reason: not-covered.md: Held, but not from the writer that the record names
- **The FatFs routes of EXFAT-VAL-FILE-004 EXFAT-VAL-LABEL-006 and EXFAT-VAL-NAME-005: no**: The FatFs routes of EXFAT-VAL-FILE-004, EXFAT-VAL-LABEL-006 and EXFAT-VAL-NAME-005: no FatFs program is built. The forms are edits, or made by the Linux driver.
  - Reason: not-covered.md: Held, but not from the writer that the record names
- **What only relan's exfat-fuse writes is an edit: the guest kernel has no FUSE.**: What only relan's exfat-fuse writes is an edit: the guest kernel has no FUSE.
  - Reason: not-covered.md: Held, but not from the writer that the record names

## Left out

These were cases once, or say the same as another one. They stay here so that nobody adds them again.

### BITMAP: allocation bitmap and the free count from it

- **a volume with NumberOfFats 1 has exactly one Allocation Bitmap entry (broken by a second**: a volume with NumberOfFats 1 has exactly one Allocation Bitmap entry (broken by a second entry with identifier 0 naming other clusters; Linux takes the first)
  - Reason: write-only; a duplicate bitmap entry changes only the free count; whole rule
  - Same as: EXFAT-DMG-BITMAP-008
- **a volume with NumberOfFats 1 has no Second Allocation Bitmap: BitmapIdentifier of its**: a volume with NumberOfFats 1 has no Second Allocation Bitmap: BitmapIdentifier of its only bitmap is 0 (broken by 1; Linux refuses)
  - Reason: write-only; identifier of the bitmap entry only decides which map feeds the free count; refusal by Linux is no reason; whole rule
  - Same as: EXFAT-DMG-BITMAP-008
- **a volume with one FAT has exactly one Allocation Bitmap entry; break: a second bitmap**: a volume with one FAT has exactly one Allocation Bitmap entry; break: a second bitmap entry (81h) naming other clusters
  - Reason: write-only; a second bitmap changes only free space; whole rule
  - Same as: EXFAT-DMG-BITMAP-008
- **ClusterCount not a multiple of 8 last cluster in use and the unused bits past**: ClusterCount not a multiple of 8, last cluster in use and the unused bits past ClusterCount+1 in the last bitmap byte set
  - Reason: rule E: r5: Bitmap bits past ClusterCount+1 are masked out of the free count only; a statistic, nothing read depends on them. | r4: Reserved bitmap bits past ClusterCount only change a free count (a statistic); no reader seen miscounting, no writer sets them. | r3: Torn between valid and out E: only
  - Mistake of a careless reader: Counts whole bytes or words of the bitmap and shows a wrong (too small or negative) free count.
  - Old name: EXFAT-BITMAP-002
  - Where it comes from: exfat-spec:exfat-specification.md:2037 7.1.5
- **DataLength of the Allocation Bitmap entry is at least ceil(ClusterCount / 8)**: DataLength of the Allocation Bitmap entry is at least ceil(ClusterCount / 8)
  - Reason: rule B-none: r4: Bitmap DataLength one byte short with no cause; the record names only a lenient mount, no hang, crash or stated outside read. | r3: settled: Record names no hang, crash, outside read or allocation; an outside read is guessed, not stated (A2).
  - Mistake of a careless reader: Does not check the bitmap length, mounts and lists the files of a volume the reference refuses.
  - Old name: EXFAT-INV-BITMAP-001
  - Where it comes from: linux:fs/exfat/balloc.c:93 exfat_allocate_bitmap
- **Every cluster a file the up-case table or the root directory occupies has its bit set in**: Every cluster a file, the up-case table or the root directory occupies has its bit set in the allocation bitmap
  - Reason: same-mistake; one test: a used cluster whose bit is clear; EXFAT-DMG-BITMAP-008, a cluster of the up-case table is marked free
  - Same as: EXFAT-DMG-BITMAP-008
- **every cluster of a subdirectory is marked allocated in the bitmap (broken by a clear bit;**: every cluster of a subdirectory is marked allocated in the bitmap (broken by a clear bit; Linux fails the listing)
  - Reason: write-only; same allocation-map rule for directory clusters; an I/O error from Linux is no reason; whole rule
  - Same as: EXFAT-DMG-BITMAP-008
- **FirstCluster of the Allocation Bitmap entry lies in 2..ClusterCount+1 and the clusters**: FirstCluster of the Allocation Bitmap entry lies in 2..ClusterCount+1 and the clusters holding the bitmap end inside the cluster heap
  - Reason: same-mistake; one range test; the read past the volume fails by itself, so nothing wrong is shown; EXFAT-GRD-BITMAP-007, FirstCluster is ClusterCount+2
  - Same as: EXFAT-GRD-BITMAP-007
- **the Allocation Bitmap's own clusters are marked allocated in the bitmap (broken by a**: the Allocation Bitmap's own clusters are marked allocated in the bitmap (broken by a clear bit on one of them; Linux refuses the mount)
  - Reason: write-only; same allocation-map rule for the bitmap's own clusters; refusal by Linux is no reason; whole rule
  - Same as: EXFAT-DMG-BITMAP-008
- **The FAT chain of the Allocation Bitmap reaches its end mark no earlier than the cluster**: The FAT chain of the Allocation Bitmap reaches its end mark no earlier than the cluster that covers DataLength
  - Reason: rule B-none: r5: Linux reads the bitmap as DataLength consecutive sectors from FirstCluster and never looks at the bitmap FAT entries. | r4: Bitmap FAT chain cut to EOC by one entry; no cause leaves FFFFFFFFh there and the mistake is a needless refusal. | r3: settled: Record mistake is refusing the
  - Mistake of a careless reader: Loads the bitmap along its FAT chain, meets the end mark before DataLength is covered and refuses the whole volume.
  - Old name: EXFAT-INV-BITMAP-005
  - Where it comes from: exfat-spec:exfat-specification.md:1979 7.1.3
- **The root directory holds an Allocation Bitmap entry for the First Allocation Bitmap**: The root directory holds an Allocation Bitmap entry for the First Allocation Bitmap
  - Reason: rule B-none: r4: No in-use bitmap entry; tune.exfat 1.0.2-1.1.3 (causes e, V-030) leaves that state but with an 83h label in the slot, not this 01h shape. | r3: Forbidden state with no cause; a missing required entry is not one of the four guard kinds nor a check.
  - Mistake of a careless reader: Mounts without the bitmap and shows a made-up free count (all free or zero) and the files.
  - Old name: EXFAT-INV-BITMAP-003
  - Where it comes from: exfat-spec:exfat-specification.md:1856 7.1

### BOOT: boot sector, volume flags, boot checksum and backup boot region

- **BootSignature (bytes 510..511 of the boot sector) is AA55h** (check): BootSignature (bytes 510..511 of the boot sector) is AA55h
  - Reason: Another identity field of the boot sector; one wrong-magic check per format, merged.
  - Mistake of a careless reader: Does not check the boot signature and lists a volume the reference refuses.
  - Same as: EXFAT-CHK-BOOT-021
  - Old name: EXFAT-INV-BOOT-003
  - Where it comes from: linux:fs/exfat/super.c:449 exfat_read_boot_sector
- **BytesPerSectorShift above 9**: BytesPerSectorShift above 9
  - Reason: same-mistake; a reader that assumes 512-byte sectors fails on 4096 as well, the size that disks have; EXFAT-VAL-BOOT-001, sectors of 1024 and 2048 bytes
  - Same as: EXFAT-VAL-BOOT-001
- **BytesPerSectorShift is 13 in both boot sectors a sector of 8192 bytes.** (guard): BytesPerSectorShift is 13 in both boot sectors, a sector of 8192 bytes.
  - Reason: r14: a guard has to be realistic (rule book, class Guard): the boot region has a checksum and a copy, both changed and made right
  - Mistake of a careless reader: Shifts by the unchecked BytesPerSectorShift and crashes, hangs or returns garbage instead of refusing.
  - Old name: EXFAT-GRD-BOOT-022
  - Where it comes from: linux:fs/exfat/super.c:474 exfat_read_boot_sector
- **ClusterCount is 3838 in both boot sectors more clusters than the volume holds and the bi** (guard): ClusterCount is 3838 in both boot sectors, more clusters than the volume holds, and the bitmap length follows it.
  - Reason: r14: a guard has to be realistic (rule book, class Guard): the boot region has a checksum and a copy, both changed and made right; a cut image is a Damage case already
  - Mistake of a careless reader: Trusts ClusterCount, reads past the volume end or shows a size or free count larger than the volume.
  - Old name: EXFAT-GRD-BOOT-023
  - Where it comes from: exfatprogs:fsck/fsck.c:497 read_boot_region
- **Every 4-byte word of the Main Boot Checksum sector is the checksum of sectors 0 to 10 of**: Every 4-byte word of the Main Boot Checksum sector is the checksum of sectors 0 to 10 of the main boot region
  - Reason: same-mistake; the main region's fields stay right, so a reader without the check shows everything right; EXFAT-DMG-BOOT-028, EXFAT-DMG-BOOT-029, the first checksum word is zeroed | r14: the case it was merged into, EXFAT-DMG-BOOT-028, went too (NOTE-14): the same kind of change, judged again and left out
  - Same as: EXFAT-CHK-BOOT-030
- **FatLength is 28 sectors in both boot sectors too short for 3586 FAT entries.** (guard): FatLength is 28 sectors in both boot sectors, too short for 3586 FAT entries.
  - Reason: r14: a guard has to be realistic (rule book, class Guard): the boot region has a checksum and a copy, both changed and made right
  - Mistake of a careless reader: Does not check FatLength against ClusterCount, mounts the volume and lists /a.bin and /b.bin, although the FAT has no room for the entries of clusters 3584 and 3585.
  - Old name: EXFAT-GRD-BOOT-024
  - Where it comes from: linux:fs/exfat/super.c:518 exfat_read_boot_sector
- **FatOffset is at least 24 and ClusterHeapOffset is at least FatOffset + FatLength \*** (guard): FatOffset is at least 24 and ClusterHeapOffset is at least FatOffset + FatLength \* NumberOfFats
  - Reason: r11 NOTE-11j e: the plain overlap of heap and FAT is a candidate, not a guard: EXFAT-GRD-BOOT-033 already bounds the heap's start (a reader without the test ClusterHeapOffset >= FatOffset + FatLength \* NumberOfFats accepts 033 and lists its files); the merge into EXFAT-GRD-BOOT-024 (FatLength against ClusterCount) was wrong (wrong-merges-exfat.tsv) | r14: the case it was merged into, EXFAT-GRD-BOOT-033, went too (NOTE-14): the same kind of change, judged again and left out
  - Mistake of a careless reader: Accepts a heap that overlaps the FAT and returns FAT bytes as directory or file content.
  - Old name: EXFAT-INV-BOOT-008
  - Where it comes from: linux:fs/exfat/super.c:525 exfat_read_boot_sector
- **FirstClusterOfRootDirectory is 1 in both boot regions and a copy of the root with the lab** (guard): FirstClusterOfRootDirectory is 1 in both boot regions, and a copy of the root with the label OUTSIDE lies in the 4096 bytes before cluster 2
  - Reason: r14: a guard has to be realistic (rule book, class Guard): the boot region has a checksum and a copy, both changed and made right
  - Mistake of a careless reader: Computes a sector from cluster 1 without a check, reads the root from outside the heap and lists the files under the label OUTSIDE.
  - Old name: EXFAT-GRD-BOOT-025
  - Where it comes from: exfat-spec:exfat-specification.md:535 3.1.10
- **JumpBoot (bytes 0..2 of the boot sector) is EB 76 90**: JumpBoot (bytes 0..2 of the boot sector) is EB 76 90
  - Reason: rule 2: r4: Record has no mistake sentence; JumpBoot is not the exFAT identifying magic (FileSystemName is), Linux and fsck never look. | r3: settled: No mistake sentence in the record (A2); JumpBoot is not the identifying magic, FileSystemName is.
  - Mistake of a careless reader: Does not check JumpBoot and lists the files of a volume whose boot sector is not exFAT's.
  - Old name: EXFAT-INV-BOOT-012
  - Where it comes from: exfat-spec:exfat-specification.md:457 3.1.1
- **MustBeZero (bytes 11..63 of the boot sector) is all zero** (check): MustBeZero (bytes 11..63 of the boot sector) is all zero
  - Reason: Identity field of the boot sector; only one wrong-magic image per format, merged into the file system name.
  - Mistake of a careless reader: Ignores MustBeZero and lists a volume the reference refuses, or takes the FAT BPB left there and reads the volume as FAT.
  - Same as: EXFAT-CHK-BOOT-021
  - Old name: EXFAT-INV-BOOT-002
  - Where it comes from: linux:fs/exfat/super.c:463 exfat_read_boot_sector
- **NumberOfFats (byte 110 of the boot sector) is 1 or 2**: NumberOfFats (byte 110 of the boot sector) is 1 or 2
  - Reason: rule B-none: r4: NumberOfFats 0 with both boot checksums made right: no cause, zero is not used as a divisor or size, no check kind. | r3: settled: Record names no hang, crash or outside read; zero count is not a divisor here; no cause named.
  - Mistake of a careless reader: Tests only whether NumberOfFats is 2, or not at all, and lists the files of a volume it must refuse.
  - Old name: EXFAT-INV-BOOT-011
  - Where it comes from: linux:fs/exfat/super.c:466 exfat_read_boot_sector
- **PercentInUse is 0 to 100 or FFh**: PercentInUse is 0 to 100 or FFh
  - Reason: no-effect; a reader that only reads does not need it, and the backup region stays sound; EXFAT-VAL-BOOT-020 variant C8h
  - Same as: EXFAT-GRD-BOOT-027
- **PercentInUse stale: a percentage that disagrees with the allocation bitmap (Linux never**: PercentInUse stale: a percentage that disagrees with the allocation bitmap (Linux never reads or updates the field)
  - Reason: rule E: r5: PercentInUse is never read by Linux; a hint. | r4: PercentInUse is a hint and statistic; never a case. | r3: Hints and statistics are never a case; the image stays for EXFAT-VAL-BOOT-016.
  - Mistake of a careless reader: Computes the free count from PercentInUse instead of the bitmap: shows a wrong free count.
  - Old name: EXFAT-STATE-004
  - Where it comes from: exfat-spec:exfat-specification.md:693 3.1.18
- **SectorsPerClusterShift (byte 109 of the boot sector) is at most 25 - BytesPerSectorShift** (guard): SectorsPerClusterShift (byte 109 of the boot sector) is at most 25 - BytesPerSectorShift
  - Reason: Second impossible-size field of the same boot sector; one guard per structure per kind, merged. | r14: the case it was merged into, EXFAT-GRD-BOOT-022, went too (NOTE-14): the same kind of change, judged again and left out
  - Mistake of a careless reader: Accepts SectorsPerClusterShift above the maximum and fails with an overflow, huge allocation or wrong content instead of refusing.
  - Old name: EXFAT-INV-BOOT-005
  - Where it comes from: linux:fs/exfat/super.c:484 exfat_read_boot_sector
- **The backup boot sector is all zeros and the main boot region is whole** (damage): The backup boot sector is all zeros, and the main boot region is whole.
  - Reason: r11: NOTE-11g rule 4: its mistake, refusing a volume whose backup boot sector is zero, is what Windows Server 2025 does (error 1005), and the specification does not forbid it (3, line 297: either copy is verified before it is used); no second mistake is left
  - Mistake of a careless reader: A reader that wants both regions sound refuses the volume.
  - Old name: EXFAT-DMG-BOOT-032
  - Where it comes from: exfat-spec:exfat-specification.md:295 Backup Boot Sector
- **The FAT length of the volume is 0xFFFFFFF8 sectors in both boot regions so that FatOffset** (guard): The FAT length of the volume is 0xFFFFFFF8 sectors in both boot regions, so that FatOffset plus FatLength times NumberOfFats wraps in 32 bits to a value below the cluster heap.
  - Reason: r14: a guard has to be realistic (rule book, class Guard): the boot region has a checksum and a copy, both changed and made right
  - Mistake of a careless reader: Adds FatOffset and FatLength\*NumberOfFats in 32 bits, finds the wrapped sum (2040) below ClusterHeapOffset, accepts the geometry and lists /a.bin and /b.bin of a volume that must be refused.
  - Old name: EXFAT-GRD-BOOT-033
  - Where it comes from: linux:fs/exfat/super.c:518 exfat_read_boot_sector
- **the FatLength wrap: FatOffset + FatLength \* NumberOfFats passes 32 bits**: FatLength FFFFFFF8h in both boot sectors.
  - Reason: Built in round 9 as EXFAT-GRD-BOOT-033. | r14: the case it was merged into, EXFAT-GRD-BOOT-033, went too (NOTE-14): the same kind of change, judged again and left out
  - Mistake of a careless reader: Adds the offsets in 32 bits and takes the wrapped sum for a sound layout.
  - Old name: EXFAT-INV-BOOT-007
  - Where it comes from: linux:fs/exfat/super.c:516 exfat_read_boot_sector
- **The main boot sector is all zeros and the backup boot region is whole** (damage): The main boot sector is all zeros, and the backup boot region is whole.
  - Reason: r11: NOTE-11g rule 4: its mistake, no fall-back to the backup region when the main boot sector is unreadable, is what Windows Server 2025 (error 1005) and Linux 7.3 do, and the specification does not forbid it; no second mistake is left. DiscUtils fault EXFAT-F04 (refuses instead of reading the backup) goes with it and is now an allowed answer on EXFAT-DMG-BOOT-028
  - Mistake of a careless reader: Needs a readable main boot sector for the geometry and does not fall back to the backup region, so its user sees no volume although the backup is sound.
  - Old name: EXFAT-DMG-BOOT-029
  - Where it comes from: exfat-spec:exfat-specification.md:289 3 Main and Backup Boot Regions
- **The main boot sector names cluster 100 as the root directory while checksum sector 11 and** (damage): The main boot sector names cluster 100 as the root directory, while checksum sector 11 and the backup region still describe the old root.
  - Reason: r14: its only mistake is that a reader skips the boot checksum, and the check EXFAT-CHK-BOOT-030 holds that
  - Mistake of a careless reader: Skips the boot checksum, takes the changed root cluster of the main boot sector and lists an empty root without a word.
  - Same as: EXFAT-CHK-BOOT-030
  - Old name: EXFAT-DMG-BOOT-028
  - Where it comes from: linux:fs/exfat/super.c:583 exfat_verify_boot_region
- **VolumeFlags with ClearToZero or reserved bits 4..15 set i.e. a non-zero flags word beyond**: VolumeFlags with ClearToZero or reserved bits 4..15 set, i.e. a non-zero flags word beyond ActiveFat, VolumeDirty and MediaFailure
  - Reason: rule E: r5: Reserved VolumeFlags bits: Linux keeps only VolumeDirty and MediaFailure (super.c:512) and gives the rest no meaning. | r4: Reserved VolumeFlags bits; no reader seen acting on them (Linux writes them back unchanged), the dirty misreport is a guessed reader. | r3: Reserved bits never a ca
  - Mistake of a careless reader: Compares the whole flag word with zero: reports the volume dirty or refuses it as damaged.
  - Old name: EXFAT-STATE-003
  - Where it comes from: exfat-spec:exfat-specification.md:652 3.1.13.4
- **VolumeFlags.MediaFailure set** (valid): VolumeFlags.MediaFailure set
  - Reason: Spec gives the bit meaning. | set merge: Refuses the volume for a VolumeFlags state bit; another bit of one mistake, EXFAT-VAL-BOOT-019 has a real writer.
  - Mistake of a careless reader: Refuses the volume, or reads the bit as VolumeDirty and reports a wrong state.
  - Same as: EXFAT-VAL-BOOT-019
  - Old name: EXFAT-STATE-002
  - Where it comes from: exfat-spec:exfat-specification.md:636 3.1.13.3
- **VolumeLength is at least 2^20 / 2^BytesPerSectorShift sectors (1 MiB)**: VolumeLength is at least 2^20 / 2^BytesPerSectorShift sectors (1 MiB)
  - Reason: rule B-none: r4: Consistent volume one sector below the minimum, checksums recomputed; no cause and no reader shows anything wrong. | r3: A consistent small volume: no hang, crash or outside read, no cause, no check kind; the careless reader shows nothing wrong.
  - Mistake of a careless reader: Skips the lower bound of VolumeLength and opens a volume that must be refused.
  - Old name: EXFAT-INV-BOOT-014
  - Where it comes from: exfat-spec:exfat-specification.md:483 3.1.5

### CHAIN: the FAT, its cluster chains, and NoFatChain runs

- **/b.bin is a run of two clusters from cluster 3585 which ends past the last cluster of the** (guard): /b.bin is a run of two clusters from cluster 3585, which ends past the last cluster of the heap.
  - Reason: r14: a guard has to be realistic (rule book, class Guard): every set of entries has a checksum, made right again
  - Mistake of a careless reader: Reads past the cluster heap and passes a short read off as the file, or crashes.
  - Old name: EXFAT-GRD-CHAIN-018
  - Where it comes from: exfat-spec:exfat-specification.md:1795 6.4.2.2
- **every cluster of a chain has a non-zero FAT entry (broken by a chain that runs into a**: every cluster of a chain has a non-zero FAT entry (broken by a chain that runs into a free entry, 00000000h, before DataLength is reached)
  - Reason: same-mistake; a next value of 0 is caught by the same range check of the next cluster; zero can be a break there; whole rule
  - Same as: EXFAT-GRD-CHAIN-020
- **FAT entry 5 holds FFFFFFF8h the lowest value above the end mark as the end of** (guard): FAT entry 5 holds FFFFFFF8h, the lowest value above the end mark, as the end of the root directory chain.
  - Reason: r11: NOTE-11g rule 4: Windows Server 2025 refuses the volume (error 1392), which is its mistake, and the specification supports it (4.1.3, line 1161: FFFFFFFFh is the only valid last entry); following FFFFFFF8h as a cluster past ClusterCount+1 is the range check of EXFAT-GRD-CHAIN-020
  - Mistake of a careless reader: Accepts only FFFFFFFFh as the end, follows FFFFFFF8h as a cluster and refuses the volume or loses the listing.
  - Old name: EXFAT-GRD-CHAIN-010
  - Where it comes from: exfat-spec:exfat-specification.md:1163 4.1.3
- **FAT entry 6 holds 3585 ClusterCount+2 of a volume cut by 8 sectors so the chai** (guard): FAT entry 6 holds 3585, ClusterCount+2 of a volume cut by 8 sectors, so the chain of /a.bin leaves the volume.
  - Reason: r11: rebuilt: its volume was also cut by 8 sectors (VolumeLength 32760 in a 32768-sector image), Windows Server 2025 refused it as a whole (error 1005) and the chain was never reached (NOTE-11g); the new disk differs from the base by the FAT entry alone. DiscUtils fault EXFAT-F08 stays shown by exfat-grd-chain-015 and others
  - Mistake of a careless reader: Uses the FAT value without a full range check and returns 4096 bytes from behind the volume as the second half of /a.bin.
  - Same as: EXFAT-GRD-CHAIN-020
  - Old name: EXFAT-GRD-CHAIN-014
  - Where it comes from: exfat-spec:exfat-specification.md:1161 4.1.3
- **In a FAT chain (NoFatChain clear and the root) every entry followed holds a cluster index**: In a FAT chain (NoFatChain clear, and the root), every entry followed holds a cluster index from 2 to ClusterCount+1 or a value of FFFFFFF7h or above
  - Reason: same-mistake; a reader without the range check fails on the upper bound as well; EXFAT-GRD-CHAIN-014, EXFAT-GRD-CHAIN-015, the FAT entry of /a.bin's first cluster is 1
  - Same as: EXFAT-GRD-CHAIN-020
- **No cluster belongs to more than one allocation**: No cluster belongs to more than one allocation
  - Reason: same-mistake; a reader that refuses a second user of a cluster fails on the shared directory as well; one that keeps visited directory clusters fails there only; EXFAT-DMG-CHAIN-019, /b.bin, one cluster, lies on the second cluster of /a.bin
  - Same as: EXFAT-DMG-CHAIN-019
- **The FAT chain of a directory the root included never leads back to a cluster it has**: The FAT chain of a directory, the root included, never leads back to a cluster it has already passed
  - Reason: same-mistake; the same loop, which a reader that stops at DataLength or at the 00h entry never enters; EXFAT-GRD-CHAIN-013, /d's chain leads back to its first cluster
  - Same as: EXFAT-GRD-CHAIN-013
- **The first cluster of /a.bin is 1 a place below the cluster heap where 4096 bytes of 5Ah** (guard): The first cluster of /a.bin is 1, a place below the cluster heap, where 4096 bytes of 5Ah lie.
  - Reason: r14: a guard has to be realistic (rule book, class Guard): every set of entries has a checksum, made right again
  - Mistake of a careless reader: Computes a sector from FirstCluster without a check and returns 4096 bytes from before the cluster heap in /a.bin.
  - Old name: EXFAT-GRD-CHAIN-017
  - Where it comes from: exfat-spec:exfat-specification.md:1432 6.2.2
- **The upper three bytes of FatEntry\[0\] are FFh and FatEntry\[1\] is FFFFFFFFh**: The upper three bytes of FatEntry\[0\] are FFh and FatEntry\[1\] is FFFFFFFFh
  - Reason: rule E: r5: FatEntry\[0\] and \[1\] are never read by Linux or fsck.exfat; reserved entries. | r4: Reserved FAT entries 0 and 1 that no reader acts on (spec 4.1.2: FatEntry\[1\] not interpreted); only a strict reader refuses. | r3: Torn between out E and merge into FAT-001 by rule 3 (same mistake); reserv
  - Mistake of a careless reader: Validates the two reserved FAT entries before mounting and refuses a volume whose files the reference reads.
  - Old name: EXFAT-INV-FAT-001
  - Where it comes from: exfat-spec:exfat-specification.md:1145 4.1.1

### DIR: directory as a list of entries: size, end, nesting; system entries of the root

- **A non-root directory holds no critical primary entry in use other than File entries**: A non-root directory holds no critical primary entry in use other than File entries
  - Reason: rule B-none: r5: Readdir skips every entry that is not a File entry (dir.c:122-125) and the label lookup reads only the root; the misplaced label entry is never given a meaning. | r4: Volume Label entry in a subdirectory: no cause (Linux zeroes new directory clusters; tune.exfat bug writes only the
  - Mistake of a careless reader: Takes WRONG from the entry in /d as the volume label, or rejects /d, so first.txt is lost.
  - Old name: EXFAT-INV-DIR-001
  - Where it comes from: exfat-spec:exfat-specification.md:1370
- **an unrecognized critical secondary entry (C2h) after the File Name entries of one of two** (check): an unrecognized critical secondary entry (C2h) after the File Name entries of one of two files
  - Reason: Unknown critical secondary of a set (8.2, 6.4.1.2.1); separate structure from the root's primary. | set merge: Second unknown-type check on the directory entry TypeCode (critical secondary beside critical primary).
  - Mistake of a careless reader: Fails the whole directory, or stops, so keep2.txt is missing; or shows keep1.txt as if it understood the set.
  - Same as: EXFAT-CHK-DIR-019
  - Old name: EXFAT-SET-009
  - Where it comes from: exfat-spec:exfat-specification.md:1370
- **Directory /d has a DataLength of 0 and the first cluster 6.** (guard): Directory /d has a DataLength of 0 and the first cluster 6.
  - Reason: r14: a guard has to be realistic (rule book, class Guard): every set of entries has a checksum, made right again; same check as FILE-009 (a count of 0 minus one). Windows and Linux both read it as an empty folder
  - Mistake of a careless reader: Computes the last cluster of /d as FirstCluster + count - 1 with a count of 0, an unsigned underflow, and reads without bound or crashes.
  - Old name: EXFAT-GRD-DIR-015
  - Where it comes from: exfat-spec:exfat-specification.md:3459
- **Directory /d has a DataLength of 1 TiB.** (guard): Directory /d has a DataLength of 1 TiB.
  - Reason: r14: a guard has to be realistic (rule book, class Guard): every set of entries has a checksum, made right again
  - Mistake of a careless reader: Takes any directory DataLength and walks the chain or allocates by it instead of failing the directory.
  - Old name: EXFAT-GRD-DIR-016
  - Where it comes from: exfat-spec:exfat-specification.md:3459
- **The first cluster of directory /d is 1 below the cluster heap where a sound set of ghost** (guard): The first cluster of directory /d is 1, below the cluster heap, where a sound set of ghost.txt lies.
  - Reason: r14: a guard has to be realistic (rule book, class Guard): every set of entries has a checksum, made right again
  - Mistake of a careless reader: Computes a place from FirstCluster 1, reads the bytes before the heap as the directory and lists ghost.txt in /d.
  - Old name: EXFAT-GRD-DIR-018
  - Where it comes from: linux:fs/exfat/namei.c:659 exfat_find

### ENTRY: entry set of a file: checksum, secondary entries, attribute bits

- **A Vendor Allocation entry of /b.bin with a GUID and the first cluster 100000 outside the** (guard): A Vendor Allocation entry of /b.bin, with a GUID and the first cluster 100000, outside the heap, stands where the root ended.
  - Reason: r14: a guard has to be realistic (rule book, class Guard): every set of entries has a checksum, made right again; a pointer led elsewhere in an entry that no program writes
  - Mistake of a careless reader: Follows the vendor allocation while reading the set and fails the whole file, or takes its clusters as sound.
  - Old name: EXFAT-GRD-ENTRY-012
  - Where it comes from: exfatprogs:fsck/fsck.c:925 read_file_dentry_set
- **Every secondary entry counted by the SecondaryCount of an in-use File entry has InUse set**: Every secondary entry counted by the SecondaryCount of an in-use File entry has InUse set
  - Reason: rule B-none: r5: Linux fails the set whose name entry has InUse clear; it refuses the form. | r4: InUse of the name entry cleared with checksum recomputed: a half delete leaves the checksum stale (dir.c:560), so not the shape of cause a. | r3: Damage a (half delete) vs out: the recomputed checksum i
  - Mistake of a careless reader: Ignores the InUse bit of secondaries and returns /a.bin under the stale name.
  - Old name: EXFAT-INV-SET-005
  - Where it comes from: exfat-spec:exfat-specification.md:1347 EntryType
- **No benign secondary entry stands before the Stream Extension or before or between the**: No benign secondary entry stands before the Stream Extension or before or between the File Name entries of a set: benign secondaries follow the last File Name entry
  - Reason: rule B-none: r5: Linux fails the set with a Vendor Extension before the name; it refuses the form. | r4: Vendor Extension inserted before the name with checksum recomputed: no writer or cause leaves this order. | r3: Order rule broken with checksum made right; no cause, no guard or check kind.
  - Mistake of a careless reader: Takes entry 2 onward as name entries by position and returns a name made of vendor bytes, or cut at the gap.
  - Old name: EXFAT-INV-SET-008
  - Where it comes from: exfat-spec:exfat-specification.md:3575 VendorExtension
- **non-zero reserved fields and reserved flag bits in File File Name and Stream Extension**: non-zero reserved fields and reserved flag bits in File, File Name and Stream Extension entries (File Reserved1/2, Stream Reserved1-3, name CustomDefined)
  - Reason: rule E: r5: Reserved bytes of the set that Linux and fsck.exfat never read. | r4: Reserved bytes that neither Linux nor fsck.exfat read; the only mistake is a strict zero test. | r3: Reserved bytes are never a case.
  - Mistake of a careless reader: A reader requires reserved fields to be zero and omits the file or fails the directory.
  - Old name: EXFAT-SET-005
  - Where it comes from: exfat-spec:exfat-specification.md:1801
- **reserved attribute bits set (bit 3 the FAT volume-label bit and bits 6-15)**: reserved attribute bits set (bit 3, the FAT volume-label bit, and bits 6-15)
  - Reason: rule E: r5: Reserved attribute bits: Linux keeps bit 3 as a plain bit and drops bits 6-15; it gives them no meaning, so no leniency. | r4: Reserved attribute bits; no reader seen acting on them, and the hidden-file habit is a guessed reader, not content shown from the bits. | r3: Torn between valid
  - Mistake of a careless reader: Treats reserved bit 3 as a FAT volume-label bit and hides the file, or passes reserved bits on as host attributes.
  - Old name: EXFAT-ATTR-002
  - Where it comes from: exfat-spec:exfat-specification.md:2863
- **SecondaryCount of every File entry is at least 2: the set holds a Stream Extension and at**: SecondaryCount of every File entry is at least 2: the set holds a Stream Extension and at least one File Name entry
  - Reason: rule B-none: r5: Linux fails the short set silently (/a.bin is not listed); it refuses the form, so no leniency. | r4: SecondaryCount lowered with checksum made right: partial deletes (V-013, unlink) leave other shapes and a stale checksum; no cause. | r3: settled: Record names quiet wrong listing,
  - Mistake of a careless reader: Reads the following entries anyway and lists /a.bin with a borrowed name, or with an empty name ends the listing and hides every following file.
  - Old name: EXFAT-INV-SET-002
  - Where it comes from: exfat-spec:exfat-specification.md:1557 SecondaryCount
- **SetChecksum of an in-use Volume GUID entry is the checksum of its set every byte except** (check): SetChecksum of an in-use Volume GUID entry is the checksum of its set, every byte except bytes 2 and 3 of the entry
  - Reason: Single wrong SetChecksum: the one check for the directory entry-set checksum kind in this batch. | set merge: Second SetChecksum check; one per kind of checksum, the File set is the clearer one.
  - Mistake of a careless reader: Does not verify the entry's checksum and reports a GUID the volume never had, or verifies it and refuses the whole volume.
  - Same as: EXFAT-CHK-ENTRY-008
  - Old name: EXFAT-INV-GUID-002
  - Where it comes from: exfat-spec:exfat-specification.md:3256 7.5.3
- **Stream Extension GeneralSecondaryFlags with reserved bits set (bits 2 to 7) on a file**: Stream Extension GeneralSecondaryFlags with reserved bits set (bits 2 to 7) on a file with a FAT chain
  - Reason: rule 3: settled: settled for first judge: Linux tests only ==03h, a reader testing bit 1 to the letter reads the same; no difference a user sees, round-4 merge kept | r5: Linux reads the flags byte but takes 0xFD as a FAT chain, as a reader testing bit 1 to the letter does; no leniency against the t
  - Mistake of a careless reader: A reader compares the flags byte whole instead of testing bit 1, so it takes a FAT-chain file for contiguous and returns the wrong clusters, or refuses it.
  - Old name: EXFAT-SET-006
  - Where it comes from: exfat-spec:exfat-specification.md:1801
- **The entry directly after a File entry is its Stream Extension (type C0h)**: The entry directly after a File entry is its Stream Extension (type C0h)
  - Reason: rule B-none: r5: Linux fails the set whose second entry is not a Stream Extension; it refuses the form. | r4: Stream Extension retyped to C1h with checksum recomputed: no cause, known type so no check, no guard symptom. | r3: Out vs check version: C1h is a known type, not an unknown one; no guard ki
  - Mistake of a careless reader: Takes size and first cluster from whatever entry is second, without checking its type, and returns /a.bin as if sound.
  - Old name: EXFAT-INV-SET-004
  - Where it comes from: exfat-spec:exfat-specification.md:3371 TypeCode

### FILE: data length, valid data length and first cluster of a file

- **a chain longer than DataLength needs: surplus clusters linked before the end mark and** (damage): a chain longer than DataLength needs: surplus clusters linked before the end mark and marked used after the last data cluster (left by an interrupted truncate or append)
  - Reason: Torn between damage a (half a truncate) and valid; same mistake as EXFAT-VAL-FILE-005 (size from chain, not DataLength), merged.
  - Mistake of a careless reader: Takes the file size from the chain length and returns a longer file with trailing bytes of clusters 8 and 10.
  - Same as: EXFAT-VAL-FILE-005
  - Old name: EXFAT-CHAIN-008
  - Where it comes from: linux:fs/exfat/file.c:200 \__exfat_truncate
- **The DataLength of /a.bin is 263.** (guard): The DataLength of /a.bin is 2^63.
  - Reason: r14: a guard has to be realistic (rule book, class Guard): every set of entries has a checksum, made right again
  - Mistake of a careless reader: Allocates a buffer of 2^63 bytes or loops over that length, and crashes, hangs or runs out of memory instead of failing the file.
  - Old name: EXFAT-GRD-FILE-008
  - Where it comes from: exfat-spec:exfat-specification.md:1448
- **The ValidDataLength of /a.bin is 263.** (guard): The ValidDataLength of /a.bin is 2^63.
  - Reason: r14: a guard has to be realistic (rule book, class Guard): every set of entries has a checksum, made right again
  - Mistake of a careless reader: Allocates or loops by the ValidDataLength of 2^63 and crashes, hangs or runs out of memory instead of failing or bounding the file.
  - Old name: EXFAT-GRD-FILE-007
  - Where it comes from: exfat-spec:exfat-specification.md:3447 ValidDataLength

### LABEL: volume label entry and volume GUID entry

- **a 0000h inside the volume label within CharacterCount** (valid): The volume label is G, 0000h, P with CharacterCount 3.
  - Reason: r11 judges (both): the specification forbids 0000h in a label (7.3.3, table 35); no writer makes it and no cause leaves it, so it fits no class (valid needs a writer or a defining line that gives it a meaning; a forbidden value is damage only with a cause)
  - Mistake of a careless reader: Returns the three units with the NUL inside the label, or validates the label like a file name and refuses the volume.
  - Old name: EXFAT-VAL-LABEL-011
  - Where it comes from: exfat-spec:exfat-specification.md:2679 7.3.3
- **a deleted label or GUID entry is left in the root**: a deleted label or GUID entry is left in the root
  - Reason: same-mistake; the image with a deleted label and a deleted GUID entry shows both; EXFAT-VAL-LABEL-008, a deleted GUID entry ahead of the only label
  - Same as: EXFAT-VAL-LABEL-008
- **AllocationPossible (bit 0 of GeneralPrimaryFlags) of an in-use Volume GUID entry is 0**: AllocationPossible (bit 0 of GeneralPrimaryFlags) of an in-use Volume GUID entry is 0
  - Reason: rule B-none: r5: Linux never reads the GUID entry flags. | r4: AllocationPossible set on the GUID entry with checksum recomputed: no cause; the careless reader refuses, it does not read outside. | r3: Torn between guard pointer-outside and out: the pointer exists only for a reader misreading the ent
  - Mistake of a careless reader: Honours the AllocationPossible bit, reads a FirstCluster from the GUID bytes outside the heap and refuses the volume.
  - Old name: EXFAT-INV-GUID-005
  - Where it comes from: exfat-spec:exfat-specification.md:3205 7.5
- **CharacterCount of the Volume Label entry is at most 11**: CharacterCount of the Volume Label entry is at most 11
  - Reason: same-mistake; a reader without the check shows a wrong label for 15 as well, and 15 passes a check of the entry's bounds; EXFAT-DMG-LABEL-013, CharacterCount 16 over the label GAP
  - Same as: EXFAT-DMG-LABEL-013
- **SecondaryCount of an in-use Volume GUID entry is 0**: SecondaryCount of an in-use Volume GUID entry is 0
  - Reason: rule B-none: r5: Linux never reads the GUID entry and judges every slot by its own type byte; the SecondaryCount is not looked at. | r4: GUID SecondaryCount 2 with checksum over 96 bytes made right: no cause; only a needless refusal. | r3: settled: Record names only a needless refusal, no guard symp
  - Mistake of a careless reader: Skips SecondaryCount entries after the GUID entry, finds no allocation bitmap or up-case table and refuses the volume.
  - Old name: EXFAT-INV-GUID-003
  - Where it comes from: exfat-spec:exfat-specification.md:3250 7.5.2 valid value 0
- **The root directory holds at most one in-use Volume GUID entry**: The root directory holds at most one in-use Volume GUID entry
  - Reason: rule B-none: r5: Linux never reads Volume GUID entries, first or second. | r4: Second GUID entry: no cause leaves it; quiet wrong identity without a nameable cause stays out. | r3: Forbidden duplicate with quiet wrong metadata and no nameable cause.
  - Mistake of a careless reader: Reports the last GUID as the volume's identity instead of the first.
  - Old name: EXFAT-INV-GUID-004
  - Where it comes from: exfat-spec:exfat-specification.md:3169 valid number 0 to 1
- **The VolumeGuid of an in-use Volume GUID entry is not the null GUID**: The VolumeGuid of an in-use Volume GUID entry is not the null GUID
  - Reason: rule B-none: r5: Linux never reads the Volume GUID entry; the null value is given no meaning. | r4: Null GUID with set checksum made right; no writer (mkfs and tune refuse it) and no cause. | r3: Forbidden value with no nameable cause and no hang, crash or outside read.
  - Mistake of a careless reader: Reports the null GUID as the volume's identity instead of no GUID.
  - Old name: EXFAT-INV-GUID-001
  - Where it comes from: exfat-spec:exfat-specification.md:3274 7.5.5

### NAME: File Name entries, name length and name hash

- **/a.bin has an empty name NameLength 0 NameHash 0 and a File Name entry of zeros.** (guard): /a.bin has an empty name: NameLength 0, NameHash 0 and a File Name entry of zeros.
  - Reason: r14: a guard has to be realistic (rule book, class Guard): every set of entries has a checksum, made right again
  - Mistake of a careless reader: Lists an entry with an empty name, or crashes on it.
  - Old name: EXFAT-GRD-NAME-011
  - Where it comes from: exfat-spec:exfat-specification.md:3408
- **/a.bin has NameLength 16 and one File Name entry of 15 characters abcdefghijk.bin.** (guard): /a.bin has NameLength 16 and one File Name entry of 15 characters, abcdefghijk.bin.
  - Reason: r14: a guard has to be realistic (rule book, class Guard): every set of entries has a checksum, made right again
  - Mistake of a careless reader: Reads NameLength characters into the following entries or past the set and returns garbage or fails.
  - Old name: EXFAT-GRD-NAME-012
  - Where it comes from: exfat-spec:exfat-specification.md:3512
- **a File set holds no more File Name entries than NameLength needs**: a File set holds no more File Name entries than NameLength needs
  - Reason: same-mistake; one mistake: reading the name past NameLength; its image showed it only with characters behind NameLength, which is the kept case; whole rule
  - Same as: EXFAT-VAL-NAME-008
- **a name holding an unpaired surrogate code unit**: a name holding an unpaired surrogate code unit
  - Reason: rule E: r4: Lone surrogate in a name: odd grammar in text; no writer is named in the record (Linux cannot create it), so no valid route is shown. | r3: Out E (text grammar) vs valid (spec asks only for a Unicode string, Windows allows it).
  - Mistake of a careless reader: Fails the directory or cannot open an entry whose name holds a lone UTF-16 surrogate, because it converts the name strictly to UTF-8.
  - Old name: EXFAT-NAME-003
  - Where it comes from: exfat-spec:exfat-specification.md:3495
- **a non-recommended compressed up-case table as FatFs f_mkfs makes it (only identity runs** (valid): a non-recommended compressed up-case table as FatFs f_mkfs makes it (only identity runs of 128 or more packed, shorter runs literal, its own mappings and TableChecksum)
  - Reason: Same mistake as NAME-006 (folds names with a table other than the volume own up-case table, or accepts only the recommended table): both images hold a non-recommended table, and a reader with a built-in or recommended-only table fails both; only the mappings differ (1FF3h and 1FFCh for 00E9h)
  - Mistake of a careless reader: Accepts only the recommended table (checksum E619D30Dh) or substitutes a built-in one, so look-ups follow other mappings than the volume's and a name is not found or the volume is refused. With the built-in table the hash of ῳ.txt differs from the stored one, so a reader that pre-checks NameHash does not find the file by either name. The only mappings in which the two tables differ are 1FF3h and 1
  - Same as: EXFAT-VAL-NAME-005
  - Old name: EXFAT-UPCASE-003
  - Where it comes from: fatfs:source/ff.c:6213 f_mkfs
- **a set named '.'** (guard): The name of a file or folder is '.' (NameLength 1, with the hash of that name).
  - Reason: r11 NOTE-11e 3: one guard per format for names that lead out of the folder, EXFAT-GRD-NAME-014 (a set named '..'); '.', a second separator and the empty name as a path part stay out.
  - Mistake of a careless reader: Takes the set named '.' as a path part and lists the folder inside itself, or writes into the folder instead of a file.
  - Same as: EXFAT-GRD-NAME-014
  - Where it comes from: exfat-spec:exfat-specification.md:3565
- **NameHash does not match the name** (check): The NameHash of /a.bin is 44211, one more than the hash of its name.
  - Reason: r11 NOTE-11j 6: both outcomes are allowed answers (Windows Server 2025 opens /a.bin despite the hash, Linux drops it), so the case demands nothing; no DiscUtils fault in r6/faults.tsv
  - Mistake of a careless reader: Drops /a.bin from the listing, or fails the whole root, because its NameHash does not match, so its user does not see that /a.bin is there.
  - Old name: EXFAT-CHK-NAME-010
  - Where it comes from: exfat-spec:exfat-specification.md:3324
- **No two File sets of one directory have names that are equal after up-casing with the**: No two File sets of one directory have names that are equal after up-casing with the volume's up-case table
  - Reason: same-mistake; a reader that keys by the up-cased name loses the exact duplicate as well; EXFAT-DMG-NAME-015, /b.bin is renamed to A.bin
  - Same as: EXFAT-DMG-NAME-015
- **None of the first NameLength characters of a name is 0000h**: None of the first NameLength characters of a name is 0000h
  - Reason: rule B-none: r4: NUL inside a file name with hash and checksum recomputed: no writer or cause, not a guard kind. | r3: Chosen character edited with hash and checksum recomputed; no cause, not loop/pointer/size/length.
  - Mistake of a careless reader: Returns a name with an embedded NUL, or a cut name that collides with another file.
  - Old name: EXFAT-INV-NAME-004
  - Where it comes from: exfat-spec:exfat-specification.md:3554

### TIME: timestamps, 10 ms fields and UTC offsets

- **Every timestamp is a real date and time (Month 1..12 Day 1 to the last day of the month**: Every timestamp is a real date and time (Month 1..12, Day 1 to the last day of the month, Hour 0..23, Minute 0..59, DoubleSeconds 0..29)
  - Reason: same-mistake; the strict date constructor fails on 30 February as well; EXFAT-VAL-TIME-009, month 13
  - Same as: EXFAT-VAL-TIME-009
- **Every timestamp is a real date and time (Month 1..12 Day 1 to the last day of the month (2)**: Every timestamp is a real date and time (Month 1..12, Day 1 to the last day of the month, Hour 0..23, Minute 0..59, DoubleSeconds 0..29)
  - Reason: same-mistake; the strict date constructor fails on 30 February as well; EXFAT-VAL-TIME-009, hour 31, minute 63, DoubleSeconds 31
  - Same as: EXFAT-VAL-TIME-009

### UPCASE: up-case table: place, compression, checksum

- **DataLength of the Up-case Table entry is the byte length of the table: even at most**: DataLength of the Up-case Table entry is the byte length of the table: even, at most 131072 and within its cluster chain
  - Reason: same-mistake; a reader that refuses for a table it cannot use fails on the wrong checksum as well; EXFAT-GRD-UPCASE-015, DataLength 5837, odd
  - Same as: EXFAT-CHK-UPCASE-008
- **FirstCluster of the Up-case Table entry lies in 2..ClusterCount+1**: FirstCluster of the Up-case Table entry lies in 2..ClusterCount+1
  - Reason: same-mistake; the other end of one range test; EXFAT-GRD-UPCASE-013, FirstCluster is ClusterCount+2
  - Same as: EXFAT-GRD-UPCASE-013
- **non-zero bytes in Reserved1 (bytes 1-3) and Reserved2 (bytes 8-19) of the Up-case Table**: non-zero bytes in Reserved1 (bytes 1-3) and Reserved2 (bytes 8-19) of the Up-case Table entry
  - Reason: rule E: r5: Reserved bytes of the up-case entry that Linux never reads. | r4: Reserved bytes of the up-case entry that Linux and fsck.exfat never read; the generic-layout misread is guessed, not seen. | r3: Reserved bytes are never a case, though the layout mistake is real.
  - Mistake of a careless reader: Reads the entry with a generic primary layout (byte 1 as SecondaryCount or flags) and skips following entries, so files or the label vanish.
  - Old name: EXFAT-UPCASE-009
  - Where it comes from: exfat-spec:exfat-specification.md:2084 Table 23
- **TableChecksum of the Up-case Table entry is the checksum of the DataLength bytes of the**: TableChecksum of the Up-case Table entry is the checksum of the DataLength bytes of the up-case table
  - Reason: same-mistake; the table is right, so only a reader that refuses for a wrong checksum differs, and it does so on the changed table as well; EXFAT-CHK-UPCASE-008, TableChecksum is zeroed over a sound table
  - Same as: EXFAT-CHK-UPCASE-008
- **The last run of the up-case table has the count FFFFh past the end of a table of 65536 en** (guard): The last run of the up-case table has the count FFFFh, past the end of a table of 65536 entries.
  - Reason: r14: a guard has to be realistic (rule book, class Guard): the table has a checksum, made right again
  - Mistake of a careless reader: Expands the run past its 65536-entry table and crashes or fails the open.
  - Old name: EXFAT-GRD-UPCASE-010
  - Where it comes from: exfat-spec:exfat-specification.md:2211 compression
- **The root directory holds an Up-case Table entry**: The root directory holds an Up-case Table entry
  - Reason: rule B-none: r5: Linux finds no up-case entry, reports a file system error (nls.c:798, remount ro) and uses its built-in table; it treats the form as an error, not as an accepted one. | r4: Up-case entry InUse cleared alone: no cause leaves one type byte changed (a zeroed root sector loses all entri
  - Mistake of a careless reader: Refuses the volume or lists nothing; or is left with no table to fold with and does not find /a.bin as A.BIN.
  - Old name: EXFAT-INV-UPCASE-007
  - Where it comes from: exfat-spec:exfat-specification.md:2058 valid number is 1

### Other

- **A directory's DataLength is a whole number of clusters and equals the size of its**: A directory's DataLength is a whole number of clusters and equals the size of its allocation (its FAT chain, or the NoFatChain run)
  - Reason: same-mistake; files behind the length are lost, as with a length rounded down; EXFAT-GRD-DIR-015, DataLength of /d is one cluster of its three | r14: the case it was merged into, EXFAT-GRD-DIR-015, went too (NOTE-14): the same kind of change, judged again and left out
- **A directory's DataLength is a whole number of clusters and equals the size of its (2)**: A directory's DataLength is a whole number of clusters and equals the size of its allocation (its FAT chain, or the NoFatChain run)
  - Reason: same-mistake; a chain that ends before the length: EXFAT-DMG-CHAIN-011; EXFAT-GRD-DIR-015, DataLength of /d is one cluster more than its chain has | r14: the case it was merged into, EXFAT-GRD-DIR-015, went too (NOTE-14): the same kind of change, judged again and left out
- **A FAT cluster chain ends with exactly FFFFFFFFh never with another value above FFFFFFF7h**: A FAT cluster chain ends with exactly FFFFFFFFh, never with another value above FFFFFFF7h
  - Reason: same-mistake; one test of the end mark; a reader that stops by DataLength never reads the file's last entry; EXFAT-GRD-CHAIN-010, the end mark of /a.bin's chain is FFFFFFF8h
  - Same as: FAT entry 5 holds FFFFFFF8h the lowest value above the end mark as the end of
- **a file with DataLength 0 has no allocation flag set: NoFatChain 1 with DataLength 0 and**: a file with DataLength 0 has no allocation flag set: NoFatChain 1 with DataLength 0 and FirstCluster 0 is broken
  - Reason: same-mistake; one rule, NoFatChain set with DataLength 0; FirstCluster 0 is the weaker of its two forms; whole rule | r14: the case it was merged into, EXFAT-GRD-FILE-009, went too (NOTE-14): the same kind of change, judged again and left out
- **a file with non-zero DataLength has FirstCluster in 2..ClusterCount+1 (two breaks: 0 and**: a file with non-zero DataLength has FirstCluster in 2..ClusterCount+1 (two breaks: 0, and above ClusterCount+1)
  - Reason: same-mistake; the same rule as the alloc one, decided by the duplicate unit; whole rule | r14: the case it was merged into, EXFAT-GRD-CHAIN-017, went too (NOTE-14): the same kind of change, judged again and left out
- **a name holds no control code and none of " \* : \< > ? |**: a name holds no control code and none of " \* : \< > ? |
  - Reason: same-mistake; one list of forbidden characters, checked in one place; a slash also breaks the path; whole rule | r14: the case it was merged into, EXFAT-VAL-NAME-013, went too (NOTE-14): the same kind of change, judged again and left out
- **A non-root directory holds no critical primary entry in use other than File entries (2)**: A non-root directory holds no critical primary entry in use other than File entries
  - Reason: same-mistake; a reader that rejects the entry's type fails on the label entry as well; the unknown type is EXFAT-CHK-DIR-019's; kept: EXFAT-INV-DIR-001; EXFAT-INV-DIR-001, entry 3 of /d is a critical primary of unknown type 15
- **BytesPerSectorShift (byte 108 of the boot sector) is 9 to 12**: BytesPerSectorShift (byte 108 of the boot sector) is 9 to 12
  - Reason: same-mistake; the other end of one range test; the value cannot be read otherwise, so nothing wrong is shown; EXFAT-GRD-BOOT-022, BytesPerSectorShift 8 | r14: the case it was merged into, EXFAT-GRD-BOOT-022, went too (NOTE-14): the same kind of change, judged again and left out
- **clusters of a Vendor Allocation are its own and marked in the bitmap**: clusters of a Vendor Allocation are its own and marked in the bitmap
  - Reason: write-only; only a writer or checker uses the bitmap; EXFAT-GRD-ENTRY-012, clusters shared with a file or marked free, length 0 | r14: the case it was merged into, EXFAT-GRD-ENTRY-012, went too (NOTE-14): the same kind of change, judged again and left out
- **DataLength of a file is at most ClusterCount clusters (ClusterCount \* the cluster size in**: DataLength of a file is at most ClusterCount clusters (ClusterCount \* the cluster size in bytes)
  - Reason: no-effect; nothing differs: Linux counts in 32 bits itself and shows what the careless reader shows; EXFAT-GRD-FILE-008, DataLength is 2^32 + 2 clusters | r14: the case it was merged into, EXFAT-GRD-FILE-008, went too (NOTE-14): the same kind of change, judged again and left out
- **every entry of a live set is in use**: every entry of a live set is in use
  - Reason: same-mistake; the image is the same; kept: EXFAT-INV-SET-005; EXFAT-GRD-ENTRY-009, SecondaryCount reaches an unused entry
- **FatOffset is at least 24**: FatOffset is at least 24
  - Reason: same-mistake; one mistake: regions that overlap; its break is now the first of the two of the kept rule; whole rule | r14: the case it was merged into, EXFAT-GRD-BOOT-024, went too (NOTE-14): the same kind of change, judged again and left out
- **FirstCluster of a Stream Extension with a non-zero DataLength is a cluster index from 2**: FirstCluster of a Stream Extension with a non-zero DataLength is a cluster index from 2 to ClusterCount+1
  - Reason: same-mistake; a run that leaves the heap: the mistake and the image of EXFAT-GRD-CHAIN-018; EXFAT-GRD-CHAIN-017, FirstCluster of the contiguous /b.bin is ClusterCount+2 | r14: the case it was merged into, EXFAT-GRD-CHAIN-018, went too (NOTE-14): the same kind of change, judged again and left out
- **flags beyond ActiveFat VolumeDirty and MediaFailure are set**: flags beyond ActiveFat, VolumeDirty and MediaFailure are set
  - Reason: same-mistake; a reader that compares the whole flag word with zero fails on the reserved bits as well; kept: EXFAT-STATE-003, FFF0h; EXFAT-STATE-003, ClearToZero alone
- **NameLength fits the File Name entries of the set**: NameLength fits the File Name entries of the set
  - Reason: same-mistake; the same shortage of name entries; EXFAT-INV-SET-008, a missing File Name entry | r14: the case it was merged into, EXFAT-GRD-NAME-012, went too (NOTE-14): the same kind of change, judged again and left out
- **NameLength of a Stream Extension is at least 1**: NameLength of a Stream Extension is at least 1
  - Reason: same-mistake; a reader that goes by NameLength sees an empty name in both; the name that Linux lists here cannot be opened; EXFAT-GRD-NAME-011, NameLength 0 over the stored name a.bin | r14: the case it was merged into, EXFAT-GRD-NAME-011, went too (NOTE-14): the same kind of change, judged again and left out
- **NumberOfFats (byte 110 of the boot sector) is 1 or 2 (2)**: NumberOfFats (byte 110 of the boot sector) is 1 or 2
  - Reason: same-mistake; the other end of one range test; kept: EXFAT-INV-BOOT-011; EXFAT-INV-BOOT-011, NumberOfFats 3
- **The first CharacterCount units of the Volume Label hold no 0000h and none of the**: The first CharacterCount units of the Volume Label hold no 0000h and none of the characters forbidden in file names (0001h-001Fh and " \* / : \< > ? \\ |; specification 7.3.3, table 35)
  - Reason: same-mistake; one check of the label's characters; a reader that validates them fails on 0000h as well; EXFAT-VAL-LABEL-011, the label is G:P | r11: the case it was merged into, EXFAT-VAL-LABEL-011, went (both judges: forbidden by 7.3.3, no writer, no cause); the same holds for these characters
- **the root has an Allocation Bitmap entry; break: none**: the root has an Allocation Bitmap entry; break: none
  - Reason: same-mistake; the same rule and the same look-up of the bitmap entry, found twice; kept: EXFAT-INV-BITMAP-003; whole rule
- **the Stream Extension is the first secondary**: the Stream Extension is the first secondary
  - Reason: same-mistake; the reader checks the second entry of the set in one place; kept: EXFAT-INV-SET-004; EXFAT-INV-SET-008, a benign secondary before the Stream Extension
- **VendorGuid of a Vendor Extension entry is not all zero**: VendorGuid of a Vendor Extension entry is not all zero
  - Reason: no-effect; a reader ignores vendor entries whatever their GUID; whole case | r14: the case it was merged into, EXFAT-GRD-ENTRY-012, went too (NOTE-14): the same kind of change, judged again and left out
- **VolumeLength is at most the sectors of the device (broken by twice the length)**: VolumeLength is at most the sectors of the device (broken by twice the length)
  - Reason: no-effect; the specification gives no such limit, and every file still reads whole, so no image shows a mistake; a really cut image needs a step an edit cannot do; whole rule | r14: the case it was merged into, EXFAT-GRD-BOOT-023, went too (NOTE-14): the same kind of change, judged again and left out
