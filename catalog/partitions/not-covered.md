# What the `partitions` collection does not cover

Every form on disk that we know of and that has no image of its own, with the reason. Written by `candidates.py report` from `candidates.tsv`: change the table,
not this text. What makes a form a case, and what valid, damage, guard and check mean, is in `.claude/skills/_shared/case-rules.md`.

| Part | Forms |
|---|---|
| To become a case | 0 |
| Cannot be built | 1 |
| Not decided | 8 |
| Left out | 38 |

## Cannot be built

These would be cases, but we have no way to make the disk. The reason says what is missing.

### APM: Apple partition map and driver descriptor

- **PARTITIONS-VAL-APM-008 (`partitions-val-apm-008`): no program that was run gives the**: PARTITIONS-VAL-APM-008 (`partitions-val-apm-008`): no program that was run gives the whole list. sleuthkit, disktype and file give the entries 1, 2, 3 and 5 as expected, and count the driver's entry in 512-byte blocks; Linux and grub find that entry alone, at the expected place. Only Apple's own code (IOApplePartitionScheme.cpp, `dpmeOldSchool`) does both, and it was read, not run.
  - Reason: not-covered.md: Partly confirmed, kept by the user

## Not decided

Nobody has judged these yet, or no class of the rule book fits them. The reason says which, where there is one.

### APM: Apple partition map and driver descriptor

- **PARTITIONS-GRD-APM-016: the lenient answer comes from `file` alone without the bytes. The**: PARTITIONS-GRD-APM-016: the lenient answer comes from `file` alone, without the bytes. The other programs refuse the map or stop early.
  - Reason: not-covered.md: Confirmed, but not by Linux
- **PARTITIONS-INV-APM-001: libblkid 7zip and sleuthkit refuse the map which is the strict**: PARTITIONS-INV-APM-001: libblkid, 7zip and sleuthkit refuse the map, which is the strict answer. No program lists the entry without a signature, which is the lenient one (user, SI-141); disktype gives the three sound entries under their numbers and leaves the bad one out.
  - Reason: not-covered.md: Partly confirmed, kept by the user
- **PARTITIONS-VAL-APM-008 a case of round 13** (valid): old-style map on a CD (Apple CD masters): driver descriptor block size 2048 but map entries packed every 512 bytes ('PM' at byte 512), start and length counted in 512-byte blocks, except for a driver entry at a place divisible by 4, counted in 2048-byte blocks (Apple's IOKit detects this)
  - Reason: no program that runs here reads the packed form with the driver entry counted in 2048-byte blocks (Linux, libblkid, 7zip, parted, grub, disktype, file and sleuthkit differ or refuse); only the source of Apple's driver gives it a meaning (NOTE-12c, NOTE-13)
  - Mistake of a careless reader: Spaces entries and scales starts by the recorded block size: reads at byte 2048 and reports one partition (LBA 24640, 1024); the others are missing.
  - Old name: PARTITIONS-VAL-APM-008
  - Where it comes from: IOStorageFamily:IOApplePartitionScheme.cpp:370 scan dpmeOldSchool
- **The status word of an Apple map (PARTITIONS-VAL-APM-013 PARTITIONS-VAL-APM-001): `file`**: The status word of an Apple map (PARTITIONS-VAL-APM-013, PARTITIONS-VAL-APM-001): `file` alone shows it, of the first entries.
  - Reason: not-covered.md: Confirmed, but not in every field

### GPT: GPT headers and entries, protective and hybrid MBR

- **PARTITIONS-CHK-GPT-035 PARTITIONS-INV-GPT-005 PARTITIONS-CHK-GPT-036: others give the**: PARTITIONS-CHK-GPT-035, PARTITIONS-INV-GPT-005, PARTITIONS-CHK-GPT-036: others give the list, and Linux alone the bytes.
  - Reason: not-covered.md: Confirmed, but not in every field

### MBR: MBR table and the chain of logical partitions

- **PARTITIONS-VAL-MBR-024 a case of round 13** (valid): one used primary entry has a boot flag byte other than 0x00 and 0x80 (e.g. 0x01), beside an entry with 0x00; signature and LBA fields sound
  - Reason: no writer makes it, Linux finds no table on the disk, and one of the two defining texts allows only 00 and 80 in the boot byte (ms-disks:how-basic-disks-work.txt:368); two tools (libfdisk, sleuthkit) read it, no working system does (NOTE-13)
  - Mistake of a careless reader: Refuses the whole table over the boot flag, or takes any non-zero value as active: no partitions, or partition 2 bootable.
  - Old name: PARTITIONS-VAL-MBR-024
  - Where it comes from: uefi-spec 5.2.1 BootIndicator: other values are not bootable

### Other

- **Linux departs and others give the answer: every other row of**: Linux departs, and others give the answer: every other row of \[linux-differs.tsv\](linux-differs.tsv) but the names that libblkid trims.
  - Reason: not-covered.md: Confirmed, but not by Linux
- **Partitions above 1 GiB: the first and the last MiB were compared. The listing has no**: Partitions above 1 GiB: the first and the last MiB were compared. The listing has no content for those above 4 GiB (PARTITIONS-VAL-MBR-025, PARTITIONS-VAL-APM-010).
  - Reason: not-covered.md: Confirmed, but not in every field

## Left out

These were cases once, or say the same as another one. They stay here so that nobody adds them again.

### APM: Apple partition map and driver descriptor

- **a name or type shorter than 32 bytes with leftover non-zero bytes after the NUL**: a name or type shorter than 32 bytes with leftover non-zero bytes after the NUL
  - Reason: whole case; no writer leaves bytes behind the NUL; kept: -
  - Old name: PARTITIONS-APM-012
- **an entry with a block count of 0 between sound entries**: an entry with a block count of 0 between sound entries
  - Reason: whole case; freebsd-gpart writes unused slots so; held as one value of the kept case
  - Same as: PARTITIONS-VAL-APM-002
  - Old name: PARTITIONS-APM-017
- **Every map entry numbered 1 to pmMapBlkCnt of the first entry begins with the signature**: Every map entry numbered 1 to pmMapBlkCnt of the first entry begins with the signature 'PM' (0x504D)
  - Reason: rule B-none: r4: Causes b (APM entry block zeroed) and a (parted map write cut, likely) leave the whole 512-byte entry zero or old; this image clears only the 2-byte PM and keeps the entry, and its lenient answer (2 at LBA 64) depends on that shape; rebuilt as a whole zeroed block it would be damage
  - Mistake of a careless reader: A reader that stops at the bad entry returns only partition 1 as if complete, or skips it and renumbers data2 as 2.
  - Old name: PARTITIONS-INV-APM-001
  - Where it comes from: inside-macintosh-devices:scsi-manager.txt:546 The Partition Map
- **in such an old-style 2048/512 map an Apple_Driver (Driver43 Driver_ATA Driver_ATAPI**: in such an old-style 2048/512 map, an Apple_Driver (Driver43, Driver_ATA, Driver_ATAPI, Patches) entry at a position divisible by 4 whose start and length are in 2048-byte blocks
  - Reason: whole case; held in the one packed map of the kept case
  - Old name: PARTITIONS-APM-024
- **map entries with the older signature 0x5453 ('TS' which Inside Macintosh calls still**: map entries with the older signature 0x5453 ('TS', which Inside Macintosh calls still supported) in place of 0x504D, with the current entry layout
  - Reason: whole case; no writer makes it, and real maps of that age have another layout; kept: -
  - Old name: PARTITIONS-APM-016
- **No two map entries the map's own included have overlapping block ranges**: No two map entries, the map's own included, have overlapping block ranges
  - Reason: rule B-none: r4: A parted APM write cut midway (a, likely) can leave an old later entry overlapping a new earlier one, but then every entry after it is old too; here only entry 3's start differs and entry 4 is the new layout, a shape no cut or stale block leaves; overlap gives a wrong list, not a ha
  - Mistake of a careless reader: A reader silently drops or trims partition 2 or 3, so the list is neither an error nor the entries as written.
  - Old name: PARTITIONS-INV-APM-011
  - Where it comes from: parted:libparted/labels/mac.c:798 mac_read
- **status word with attribute bits and bits beyond the low byte** (valid): status word with attribute bits set (valid, allocated, in use, bootable, readable, writable) differing between two partitions, and bits set beyond the low byte (for example 0x100, 0x200, 0x40000000)
  - Reason: r11 judges (both): only the low status byte is defined (inside-macintosh-devices:scsi-manager.txt:1384); bits above it are flags no reader acts on (rule E); merged into PARTITIONS-VAL-APM-001, built by the same pdisk route
  - Mistake of a careless reader: Reads the status as one byte or little-endian, or masks to the documented bits: entry 2 comes out as 0x7f (low byte or masked), 0x40 (first byte) or 0x7f030040 (little-endian) in place of 0x4000037f.
  - Same as: PARTITIONS-VAL-APM-001
  - Old name: PARTITIONS-VAL-APM-014
  - Where it comes from: inside-macintosh-devices:scsi-manager.txt:1357 pmPartStatus

### GPT: GPT headers and entries, protective and hybrid MBR

- **a damaged primary and a sound backup whose entry array does not end directly before the**: a damaged primary and a sound backup whose entry array does not end directly before the backup header (a gap between them, e.g. it follows LastUsableLBA), its PartitionEntryLBA correct
  - Reason: retired in the catalog
  - Mistake of a careless reader: a damaged primary and a sound backup whose entry array does not end directly before the backup header (a gap between them, e.g. it follows LastUsableLBA), its PartitionEntryLBA correct
  - Old name: PARTITIONS-GPT-010
  - Where it comes from: efi-spec:efi-1.10.txt:16874 11.2.2
- **a header whose Revision is higher than 1.0 (e.g. 0x00010200) and is otherwise sound**: a header whose Revision is higher than 1.0 (e.g. 0x00010200) and is otherwise sound
  - Reason: retired in the catalog
  - Mistake of a careless reader: a header whose Revision is higher than 1.0 (e.g. 0x00010200) and is otherwise sound
  - Old name: PARTITIONS-GPT-004
  - Where it comes from: uefi-spec:uefi-2.11.txt:12663 Table 5.5 Revision
- **a partition that starts on the sector right after the one before ends (StartingLBA =**: a partition that starts on the sector right after the one before ends (StartingLBA = previous EndingLBA + 1)
  - Reason: whole case; no program read gets touching partitions wrong; kept: -
  - Old name: PARTITIONS-GPT-021
- **a protective MBR whose 0xEE entry has SizeInLBA 0**: a protective MBR whose 0xEE entry has SizeInLBA 0
  - Reason: retired in the catalog
  - Mistake of a careless reader: a protective MBR whose 0xEE entry has SizeInLBA 0
  - Old name: PARTITIONS-GPT-018
  - Where it comes from: linux:block/partitions/efi.c:214 is_pmbr_valid
- **a protective MBR with two 0xEE entries (the first with a starting LBA other than 1 the**: a protective MBR with two 0xEE entries (the first with a starting LBA other than 1, the second with starting LBA 1) before a sound GPT
  - Reason: retired in the catalog
  - Mistake of a careless reader: a protective MBR with two 0xEE entries (the first with a starting LBA other than 1, the second with starting LBA 1) before a sound GPT
  - Old name: PARTITIONS-GPT-017
  - Where it comes from: linux:block/partitions/efi.c:180 is_pmbr_valid
- **a table laid out for 512-byte sectors on a 4096-byte disk**: a table laid out for 512-byte sectors on a 4096-byte disk
  - Reason: no-effect; a reader that finds it all the same does no harm; PARTITIONS-VAL-GPT-001 catches the wrong unit
  - Same as: PARTITIONS-VAL-GPT-001
  - Old name: PARTITIONS-INV-GPT-020
- **attribute bit 1 set (named NoBlockIOProtocol by util-linux) or an undefined bit between 2** (valid): attribute bit 1 set (named NoBlockIOProtocol by util-linux) or an undefined bit between 2 and 47 set
  - Reason: Same mistake as PARTITIONS-VAL-GPT-026 (leaves a partition out because of an attribute bit): only the bit differs (bit 1 or 5 for bits 60 and 62); PARTITIONS-VAL-GPT-026 also holds the 32-bit and signed reads
  - Mistake of a careless reader: Treats the bit as making the entry unusable (as firmware does for bit 1) and leaves the partition out: on this image only partition 2 comes out. Linux never reads the attributes and lists both. Bit 1 tells firmware not to produce a block device (uefi-spec:uefi-2.11.txt:12821); it does not remove the partition for an operating system reader.
  - Same as: PARTITIONS-VAL-GPT-026
  - Old name: PARTITIONS-GPT-035
  - Where it comes from: uefi-spec:uefi-2.11.txt:12821 Table 5.8 bit 1 No Block IO Protocol
- **FirstUsableLBA is at most LastUsableLBA and both are LBAs of the disk**: FirstUsableLBA is at most LastUsableLBA and both are LBAs of the disk
  - Reason: retired in the catalog
  - Old name: PARTITIONS-INV-GPT-008
  - Where it comes from: uefi-spec:uefi-2.11.txt:12558 5.3.1
- **MyLBA of a GPT header is the LBA the header lies at**: MyLBA of a GPT header is the LBA the header lies at
  - Reason: rule B-none: r5: refused this copy: Linux checks MyLBA against the LBA read (efi.c:383-389), refuses the primary header and, with gpt, reads the backup at the last LBA. | r4: The causes d line for this record cites the record's own notes; nothing writes a primary header with MyLBA of the backup whil
  - Mistake of a careless reader: Does not compare MyLBA with the LBA read: returns partition 2 at LBA 45056 with 4096 sectors.
  - Old name: PARTITIONS-INV-GPT-005
  - Where it comes from: uefi-spec:uefi-2.11.txt:12721 5.3.2
- **No two used GPT partition entries have a sector in common**: No two used GPT partition entries have a sector in common
  - Reason: rule B-none: r4: The same one-sector overlap in both arrays with both CRC pairs redone: no writer makes it (sfdisk and sgdisk refuse overlap), a cut between copies leaves the copies different, and no faulty program is named; readers list, drop or refuse, none hangs. | r3: Overlap fits no class.
  - Mistake of a careless reader: Silently drops one or both entries, or moves the start of entry 2 to LBA 18432.
  - Old name: PARTITIONS-INV-GPT-025
  - Where it comes from: uefi-spec:uefi-2.11.txt:12584 5.3.1
- **PARTITIONS-GRD-GPT-037 a case of round 13** (guard): PartitionEntryLBA of the primary GPT header is 131072, the first LBA past the end of the disk; both CRCs are recomputed and the backup is whole.
  - Reason: no realistic guard: the header has a checksum, made right again: a pointer led elsewhere; the owner approved the list of guards (NOTE-14)
  - Mistake of a careless reader: Lets the failed read end the scan, or goes on with an unfilled buffer: raises an error or returns no partitions instead of the backup's two.
  - Old name: PARTITIONS-GRD-GPT-037
  - Where it comes from: linux:block/partitions/efi.c:241 read_lba
- **PARTITIONS-GRD-GPT-040 a case of round 13** (guard): SizeOfPartitionEntry is 64 in both GPT headers, with the header CRCs recomputed.
  - Reason: no realistic guard: both tables have checksums, made right again; no program writes entries of 64 bytes; the owner approved the list of guards (NOTE-14)
  - Mistake of a careless reader: Takes 64 as the stride and returns partitions 1 and 3 (the second under the wrong number).
  - Old name: PARTITIONS-GRD-GPT-040
  - Where it comes from: uefi-spec:uefi-2.11.txt:12707 5.3.2
- **PARTITIONS-GRD-GPT-041 a case of round 13** (guard): EndingLBA of GPT entry 2 is 39935, below its StartingLBA 40960, in both arrays, with the CRCs recomputed.
  - Reason: no realistic guard: both tables have checksums, made right again; no program writes an end before the start; the owner approved the list of guards (NOTE-14)
  - Mistake of a careless reader: Leaves partition 2 out without an error: its user sees a list with partition 1 only and no sign that an entry is bad.
  - Old name: PARTITIONS-GRD-GPT-041
  - Where it comes from: uefi-spec:uefi-2.11.txt:12790 5.3.3
- **PARTITIONS-GRD-GPT-043 a case of round 13** (guard): NumberOfPartitionEntries is 33554560 in both GPT headers, so the declared array is 2^32 + 16384 bytes, which is 16384 in 32 bits; the header CRCs are recomputed.
  - Reason: no realistic guard: both tables have checksums, made right again; the count is chosen so that 32 bits wrap; the owner approved the list of guards (NOTE-14)
  - Mistake of a careless reader: Multiplies count by size in 32 bits, finds the CRC matching and returns the table as sound, then may loop over 33554560 entries in a 16384-byte buffer.
  - Old name: PARTITIONS-GRD-GPT-043
  - Where it comes from: uefi-spec:uefi-2.11.txt:12569 5.3.1
- **StartingLBA and EndingLBA of a used GPT partition entry lie within**: StartingLBA and EndingLBA of a used GPT partition entry lie within FirstUsableLBA..LastUsableLBA of the header
  - Reason: retired in the catalog
  - Old name: PARTITIONS-INV-GPT-024
  - Where it comes from: uefi-spec:uefi-2.11.txt:12582 5.3.1
- **the 0xEE entry does not start at LBA 1**: the 0xEE entry does not start at LBA 1
  - Reason: no-effect; no program writes it (rules.md section 1); kept: -
  - Old name: PARTITIONS-INV-GPT-010
- **The backup header at AlternateLBA and its entry array are valid; when they are not the** (check): The backup header at AlternateLBA and its entry array are valid; when they are not, the sound primary alone answers
  - Reason: Same checksum kind as PARTITIONS-CHK-GPT-036 (one check per kind). Torn check/damage d (backup differs).
  - Mistake of a careless reader: Reads the backup first and returns partition 2 at LBA 45056 because it checks the header only.
  - Same as: PARTITIONS-CHK-GPT-036
  - Old name: PARTITIONS-INV-GPT-009
  - Where it comes from: uefi-spec:uefi-2.11.txt:12749 5.3.2
- **two used entries with the same UniquePartitionGUID**: two used entries with the same UniquePartitionGUID
  - Reason: no-effect; the specification calls the outcome indeterminate; kept: -
  - Old name: PARTITIONS-INV-GPT-026

### MBR: MBR table and the chain of logical partitions

- **a small partition starting beyond 4 GiB (start sector times sector size exceeds 32 bits)**: a small partition starting beyond 4 GiB (start sector times sector size exceeds 32 bits)
  - Reason: retired in the catalog
  - Mistake of a careless reader: a small partition starting beyond 4 GiB (start sector times sector size exceeds 32 bits)
  - Old name: PARTITIONS-MBR-046
  - Where it comes from: IOStorageFamily:IOFDiskPartitionScheme.cpp:548 instantiateMediaObject
- **a used entry with a non-zero type and start but SizeInLBA 0 in a slot before a used one**: a used entry with a non-zero type and start but SizeInLBA 0, in a slot before a used one
  - Reason: whole case; the text says a record of size 0 may be ignored, so listing it and leaving it out are both right; kept: -
  - Old name: PARTITIONS-MBR-036
- **An extended entry of the MBR starts after LBA 0** (guard): An extended entry of the MBR starts after LBA 0
  - Reason: Same structure and kind as PARTITIONS-GRD-MBR-028 (EBR chain loop); merged into image partitions-grd-mbr-028.
  - Mistake of a careless reader: Reads the MBR as an EBR and returns LBA 2048 and 20480 again as 5, 6 and on, for ever or up to a number limit.
  - Same as: PARTITIONS-GRD-MBR-028
  - Old name: PARTITIONS-INV-MBR-009
  - Where it comes from: util-linux:libblkid/src/partitions/dos.c:55 Bad offset in primary extended
- **an extended partition of type 0x85 (Linux extended) with logical partitions** (valid): an extended partition of type 0x85 (Linux extended) with logical partitions
  - Reason: Same mistake as MBR-002 (an extended type the reader does not know, so a partition of that type and no logicals): only the type value differs (0x85 for 0x0F); MBR-002 also holds the link-type mistake
  - Mistake of a careless reader: Recognises only the types 0x05 and 0x0F: returns a partition of type 0x85 and none of the logical partitions. 0x85 is extended by agreement of programs (libfdisk, parted, gptfdisk, grub, Apple; Linux too); the defining source is silent; edk2 lists it as an ordinary partition and freebsd does not take it as an outer extended type. Links are typed 0x05.
  - Same as: PARTITIONS-VAL-MBR-002
  - Old name: PARTITIONS-MBR-003
  - Where it comes from: linux:block/partitions/msdos.c:51 is_extended_partition
- **logical partition numbered 10 or higher: its ID is the MBR disk signature a dash and the**: logical partition numbered 10 or higher: its ID is the MBR disk signature, a dash and the number in two hex digits
  - Reason: retired in the catalog
  - Mistake of a careless reader: logical partition numbered 10 or higher: its ID is the MBR disk signature, a dash and the number in two hex digits
  - Old name: PARTITIONS-MBR-023
  - Where it comes from: linux:block/partitions/msdos.c:113 set_info
- **MBR entry 1 of type 0x00 from LBA 0 over the whole disk holding the 0xEF entry (edited)** (valid): MBR entry 1 has type 0x00, boot flag 0x80, LBA 0 and 32768 sectors (the whole disk); entry 2 (type 0xEF, LBA 8192, 4096 sectors) lies inside it.
  - Reason: r11 (NOTE-11b 1): bytes are edited only for forms no writer makes; xorriso 1.5.8.pl02 writes this form, so the disk is rebuilt by the writer as PARTITIONS-VAL-MBR-038 (class VAL, answer both entries as written); the edited sfdisk disk goes, its mistake is held by the written one
  - Mistake of a careless reader: Counts the record of type 0x00 as a partition in its overlap check: refuses the whole table, or drops partition 2, so the EFI system partition is missing.
  - Same as: PARTITIONS-VAL-MBR-038
  - Old name: PARTITIONS-VAL-MBR-036
  - Where it comes from: uefi-spec:uefi-2.11.txt:12380 5.2.1
- **MBR entry 1 of type 0x17 from LBA 0 over the whole disk holding the 0xEF entry (edited)** (damage): MBR entry 1 (type 0x17, boot flag 0x80) starts at LBA 0 and covers the whole disk (32768 sectors); entry 2 (type 0xEF, LBA 8192, 4096 sectors) lies inside it.
  - Reason: r11 (NOTE-11b 1): bytes are edited only for forms no writer makes; xorriso 1.5.8.pl02 writes this form, so the disk is rebuilt by the writer as PARTITIONS-VAL-MBR-039 (class VAL, answer both entries as written); the edited sfdisk disk goes, its mistake is held by the written one
  - Mistake of a careless reader: Silently drops an entry that lies inside another, or cuts partition 1 short where partition 2 begins: the EFI system partition of a hybrid ISO image is missing, or partition 1 comes out 8192 sectors long, with no error.
  - Same as: PARTITIONS-VAL-MBR-039
  - Old name: PARTITIONS-DMG-MBR-035
  - Where it comes from: uefi-spec:uefi-2.11.txt:12387 5.2.1
- **more than 251 logical partitions**: more than 251 logical partitions
  - Reason: same-mistake; a fixed limit is caught by PARTITIONS-VAL-MBR-009; 251 is Linux's own
  - Same as: PARTITIONS-VAL-MBR-009
  - Old name: PARTITIONS-INV-MBR-012
- **No two used entries of the MBR the extended one included and 0xEE ones aside (the GPT**: No two used entries of the MBR, the extended one included and 0xEE ones aside (the GPT areas), share a sector, except that an entry starting at LBA 0 may contain others (PARTITIONS-VAL-MBR-020, isohybrid images)
  - Reason: rule B-none: r4: Primary entries sharing sectors: the MBR is one sector written whole, so no cut leaves it, no stale-copy line applies to plain MBR primaries, and no faulty program is named; readers list, ask or refuse, none hangs. | r3: Overlap fits no class.
  - Mistake of a careless reader: Drops partition 2 or trims it to start at LBA 18432, or returns only partition 1.
  - Old name: PARTITIONS-INV-MBR-016
  - Where it comes from: efi-spec 11.2.2.3 not overlap
- **PARTITIONS-GRD-MBR-030 a case of round 13** (guard): The logical partition 7 in the EBR at LBA 63488 is 70000 sectors long, so it ends past the extended partition and past the disk.
  - Reason: the same check as PARTITIONS-GRD-MBR-033, for a logical partition; the owner approved the list of guards (NOTE-14)
  - Mistake of a careless reader: Silently cuts partition 7 to the disk or extended end, drops it, or ends the walk there.
  - Same as: PARTITIONS-GRD-MBR-033
  - Old name: PARTITIONS-GRD-MBR-030
  - Where it comes from: util-linux:libblkid/src/partitions/dos.c:105 data partition outside
- **The logical partition of an EBR starts after that EBR (relative start greater than 0)**: The logical partition of an EBR starts after that EBR (relative start greater than 0)
  - Reason: rule B-none: r4: Relative data start 0 in an EBR: no traced writer or causes line leaves it (traces/sfdisk.md:66 lists the forms sfdisk never writes; its EBRs put data at the EBR + 2048); readers list, skip or report a recursive partition (parted), none was seen to hang or crash, so no guard. | r3:
  - Mistake of a careless reader: Drops the partition without an error, or ends the walk in the first EBR.
  - Old name: PARTITIONS-INV-MBR-004
  - Where it comes from: IOStorageFamily:IOFDiskPartitionScheme.cpp:520 isPartitionInvalid
- **The MBR holds at most one entry of an extended type with a non-zero size**: The MBR holds at most one entry of an extended type with a non-zero size
  - Reason: rule B-none: r4: A second extended entry in the MBR with its own signed EBR: no writer makes it (traces/sfdisk.md:66) and the MBR is one sector written whole, so no cut, lost or stale sector leaves a new entry and a new EBR; the effect is a missing or extra logical, not a hang. | r3: Forbidden (ms-d
  - Mistake of a careless reader: Reads the first chain only and drops the logical partition at LBA 127040 without an error.
  - Old name: PARTITIONS-INV-MBR-008
  - Where it comes from: util-linux:libfdisk/src/dos.c:974 Ignoring extra extended partition
- **The sector every link of an EBR chain names carries the signature 55 AA at bytes 510-511**: The sector every link of an EBR chain names carries the signature 55 AA at bytes 510-511
  - Reason: rule B-none: r4: Causes a (link to an EBR not yet written, likely) and b (EBR zeroed) leave a sector of old bytes or zeros, not a sound EBR missing only 55 AA; the mistake here (parsing the intact entries as a sound chain) needs that shape; the wrong-magic check is held by PARTITIONS-CHK-MBR-032. | r3: Torn ch
  - Mistake of a careless reader: Parses the unsigned sector and returns partitions 6 and 7 as if the chain were sound.
  - Old name: PARTITIONS-INV-MBR-005
  - Where it comes from: linux:block/partitions/msdos.c:156 msdos_magic_present
