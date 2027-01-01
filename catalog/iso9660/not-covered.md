# What the `iso9660` collection does not cover

Every form on disk that we know of and that has no image of its own, with the reason. Written by `candidates.py report` from `candidates.tsv`: change the table,
not this text. What makes a form a case, and what valid, damage, guard and check mean, is in `.claude/skills/_shared/case-rules.md`.

| Part | Forms |
|---|---|
| To become a case | 0 |
| Cannot be built | 2 |
| Not decided | 37 |
| Left out | 191 |

## Cannot be built

These would be cases, but we have no way to make the disk. The reason says what is missing.

### Other

- **High Sierra volume: identifier CDROM at byte 9 of the descriptor**: A High Sierra disc (the 1986 forerunner of ECMA-119): volume descriptors with standard identifier CDROM at byte 9, other field offsets and 6-byte dates
  - Reason: Out of scope: High Sierra discs (rules.md section 1, user 2026-12-27). No old writer of it is in sources.json or can be run here. The check 'not CD001' (ISO9660-CHK-VD-028) is the one a reader of this format meets on such a disc.
  - Mistake of a careless reader: A reader that knows only CD001 refuses a disc that Linux reads, or one that takes CDROM for CD001 reads every field at the wrong offset.
  - Where it comes from: linux:fs/isofs/inode.c:640-682 isofs_fill_super; ecma-119:ECMA-119_6th_edition_december_2025.txt:308
- **raw 2352-byte sector image**: an image file of 2352-byte raw CD sectors, each holding 2048 bytes of user data behind a 16-byte sync and header
  - Reason: Out of scope: raw 2352-byte sector images are a container, not this format (rules.md section 1, user 2026-12-27; reviewer round 11: NO for now).
  - Mistake of a careless reader: A reader that takes the file as 2048-byte sectors finds no descriptor at byte 32768 and refuses the disc, or reads shifted data.
  - Where it comes from: ecma-119 6.1.2

## Not decided

Nobody has judged these yet, or no class of the rule book fits them. The reason says which, where there is one.

### DIR: directory records and their file flags

- **A directory's Data Length is a whole number of sectors: its records and the unused bytes**: A directory's Data Length is a whole number of sectors: its records and the unused bytes after the last record of each sector.
  - Reason: round 14, doubtful (r13-rules/LIST.md): bsdtar rounds the length up and lists AB.TXT, xorriso and 7zip do not | rule B-none: r4: Element 0 leaves a stale record behind a Data Length of 108, but ECMA forbids a non-sector directory length and no writer or cause is named; not the valid stored-length case. | r3: Length 90 ends mid-record; no hang or overread, no cause named.
  - Mistake of a careless reader: A reader rounds the directory length or stops in mid-record, so entries go missing or are invented.
  - Old name: ISO9660-INV-DIR-006
  - Where it comes from: linux:fs/isofs/dir.c:104 do_isofs_readdir
- **ISO9660-VAL-DIR-004 a case of round 13** (valid): a directory on a volume with 512-byte logical blocks: a record lies across a logical block boundary inside one sector (allowed: only the sector bounds a record)
  - Reason: no outside program returns the folder: Linux and bsdtar stop at the record over the end of a block, isoinfo lists nothing, 7zip, xorriso and Windows do not open the disc; ECMA-119 6.8.1.1 is clear, but no writer makes such a disc
  - Mistake of a careless reader: Reads block by block and cuts the record: a wrong name, missing entries or an error; Linux, which bounds a record by the logical block, stops at the record over byte 512 (F10.DAT) and then readdir returns EIO 'Corrupted directory entry' (error-on-access), though ECMA-119 bounds a record only by the logical sector.
  - Old name: ISO9660-VAL-DIR-004
  - Where it comes from: linux:fs/isofs/namei.c:13 isofs_dir_record_valid

### ELTORITO: El Torito boot record, catalog and images

- **ISO9660-VAL-ELTORITO-004 a case of round 13** (valid): boot indicator that is neither 88 nor 00: the specification flags it as not bootable
  - Reason: not one outside program that runs here returns the expected answer (NOTE-14 asks for one at least); xorriso and libisofs take the indicator 80 as bootable, 7zip stops listing the catalog there, isoinfo and geteltorito show the default entry only
  - Mistake of a careless reader: A reader takes any non-zero indicator byte as bootable and reports the entry bootable.
  - Old name: ISO9660-VAL-ELTORITO-004
  - Where it comes from: el-torito:boot-cdrom.txt:549 4.3
- **ISO9660-VAL-ELTORITO-015 a case of round 13** (valid): non-zero data that no header counts, looking like a header or entry, after the last counted entry of the final header (91)
  - Reason: one program that reads the whole catalog, xorriso, gives the four entries; OVMF, the other one, passes over the headers and takes the uncounted record for a fifth boot entry; no writer makes the form
  - Mistake of a careless reader: A reader walks every non-zero slot ignoring header counts and the final mark, showing a phantom boot entry (load segment 0x2000, load RBA 35).
  - Old name: ISO9660-VAL-ELTORITO-015
  - Where it comes from: el-torito:boot-cdrom.txt:392
- **ISO9660-VAL-ELTORITO-017 a case of round 13** (valid): section entry media type byte with bit 6 or 7 set (ATAPI or SCSI driver in the image)
  - Reason: not one outside program that runs here returns the expected answer (NOTE-14 asks for one at least); xorriso and 7zip show the whole byte (0x40, 64) for the emulation, isoinfo and geteltorito show the default entry only
  - Mistake of a careless reader: A reader compares the whole media byte with the media codes and shows an unknown emulation or a wrong image size.
  - Old name: ISO9660-VAL-ELTORITO-017
  - Where it comes from: el-torito:boot-cdrom.txt:414
- **ISO9660-VAL-ELTORITO-018 a case of round 13** (valid): a chain of several section entry extensions, the last with its bit 5 clear
  - Reason: not one outside program that runs here returns the expected answer (NOTE-14 asks for one at least); xorriso takes an extension for an entry and loads no image, 7zip gives a header error, isoinfo and geteltorito show the default entry only
  - Mistake of a careless reader: A reader skips only one extension and reads the next as an entry, inventing a bogus entry and losing b.
  - Old name: ISO9660-VAL-ELTORITO-018
  - Where it comes from: el-torito:boot-cdrom.txt:318
- **ISO9660-VAL-ELTORITO-022 a case of round 13** (valid): a section header whose number of section entries is 0, before the final header or as the final header: it adds no entry
  - Reason: one program that reads the counts of the section headers, xorriso, gives the entries; OVMF does not look at them, SeaBIOS and geteltorito read the default entry only; no writer makes the form
  - Mistake of a careless reader: A reader reads at least one entry per header and takes the next header or zeros for it: an extra or missing entry.
  - Old name: ISO9660-VAL-ELTORITO-022
  - Where it comes from: el-torito:boot-cdrom.txt:401
- **ISO9660-VAL-ELTORITO-027 a case of round 13** (valid): further boot entries recorded directly after the default entry, each a 32-byte default-entry record (indicator 88 or 00), with no section header
  - Reason: not one outside program that runs here returns the expected answer (NOTE-14 asks for one at least); xorriso, 7zip, isoinfo and geteltorito show the default entry only
  - Mistake of a careless reader: A reader stops after the default entry or takes the further entry for a header and misses the second (UEFI) image.
  - Old name: ISO9660-VAL-ELTORITO-027
  - Where it comes from: cdrkit:genisoimage/eltorito.c:349 get_torito_desc

### ENHANCED: enhanced volume descriptor and its tree

- **ISO9660-VAL-ENHANCED-001 a case of round 13** (valid): an enhanced volume descriptor (type 2, version 2, file structure version 2, no escape sequences) with its own directory tree, as xorriso -iso-level 4 or -compliance iso_9660_1999 writes (libisofs): names longer than 31 characters, no separators or version numbers, so a name ending in ;1 or a dot, holding several dots or lower case is shown exactly as recorded
  - Reason: not one outside program that runs here returns the expected answer (NOTE-14 asks for one at least); Linux, bsdtar, xorriso, 7zip and isoinfo list the primary tree; Windows (cdfs.sys) lists the primary tree too
  - Mistake of a careless reader: Treats it as a Joliet descriptor (UCS-2 garbage), requires version 1 and rejects the disc, strips ';1' and dots or folds case in enhanced names, or ignores the descriptor and shows the shortened primary names.
  - Old name: ISO9660-VAL-ENHANCED-001
  - Where it comes from: libisofs:libisofs/iso1999.c:775 iso1999_writer_write_vol_desc
- **ISO9660-VAL-ENHANCED-003 a case of round 13** (valid): enhanced-tree identifiers at the limit of 207 bytes, file and directory
  - Reason: not one outside program that runs here returns the expected answer (NOTE-14 asks for one at least); Linux, bsdtar, xorriso, 7zip and isoinfo list the primary tree; Windows (cdfs.sys) lists the primary tree too
  - Mistake of a careless reader: Holds names in a buffer sized for 31 or less than 207 and cuts them or fails. Each directory record is 240 bytes (33 + 207, no pad). xorriso 1.5.8 by default and libarchive 3.8.12 show the plain tree's shortened names. Linux differs: shows the plain tree's shortened names. mkisofs -iso-level 4 reaches 207 only in a shared tree (ISO9660-VAL-ENHANCED-002 form), so it is no route here.
  - Old name: ISO9660-VAL-ENHANCED-003
  - Where it comes from: libisofs:libisofs/iso1999.c:61 get_iso1999_name
- **ISO9660-VAL-ENHANCED-004 a case of round 13** (valid): Past form: an enhanced volume descriptor (type 2, version 2) whose file structure version is 1, as libisofs before 1.2.4 writes
  - Reason: not one outside program that runs here returns the expected answer (NOTE-14 asks for one at least); Linux, bsdtar, xorriso, 7zip and isoinfo list the primary tree; Windows (cdfs.sys) lists the primary tree too
  - Mistake of a careless reader: A reader requires file structure version 2 and drops the enhanced tree, showing the shortened plain names.
  - Old name: ISO9660-VAL-ENHANCED-004
  - Where it comes from: libisofs:libisofs/iso1999.c:841 iso1999_writer_write_vol_desc

### FILE: file extents, sections, sizes and extended attribute records

- **ISO9660-VAL-FILE-015: small files joined by an edit with the bytes that the writer's**: ISO9660-VAL-FILE-015: small files joined by an edit, with the bytes that the writer's source gives.
  - Reason: not-covered.md: Held, but not from the writer that the record names
- **ISO9660-VAL-FILE-016 a case of round 13** (valid): a Rock Ridge file of two sections whose records differ in PX and TF values, or whose first record holds NM and TF entries that the last lacks: only the entries of the last record apply
  - Reason: one program, xorriso, takes the entries of the last record; Linux, bsdtar and 7zip take those of the first; no writer makes the form
  - Mistake of a careless reader: A reader takes mode, owner and times from the first section record and returns mode 0640 and mtime 2001-02-03.
  - Old name: ISO9660-VAL-FILE-016
  - Where it comes from: susp 4

### INTERLEAVE: interleaved files: unit and gap

- **ISO9660-VAL-INTERLEAVE-003 a case of round 13** (valid): an interleaved file section with an extended attribute record: it takes the whole first file unit and the data starts in the second (field edit)
  - Reason: not one outside program that runs here returns the expected answer (NOTE-14 asks for one at least); Linux shows size 0, bsdtar and isoinfo -x return the attribute record and the gaps as data; Windows (cdfs.sys) skips the attribute record as one block and takes the units from there, so it returns the gaps as data: it reads the form otherwise than ECMA-119 7.4.3.4
  - Mistake of a careless reader: A reader skips the attribute record in contiguous blocks and returns the gap as data, or returns the record bytes.
  - Old name: ISO9660-VAL-INTERLEAVE-003
  - Where it comes from: ecma-119 7.4.3.4

### JOLIET: Joliet descriptor, its tree and names

- **In a Joliet supplementary descriptor every byte of the Escape Sequences field after the**: In a Joliet supplementary descriptor every byte of the Escape Sequences field after the last escape sequence is zero.
  - Reason: round 14, doubtful (r13-rules/LIST.md): the byte behind the mark is spare; bsdtar, xorriso and 7zip show the Joliet names | rule B-none: r4: Non-zero byte after the Joliet escape sequence: forbidden padding with no stored length behind it, no writer or cause. | r3: Unused bytes after the sequence are padding; rule E.
  - Mistake of a careless reader: Compares more than the three sequence bytes, does not take the descriptor as Joliet and lists the short primary names.
  - Old name: ISO9660-INV-JOLIET-003
  - Where it comes from: ecma-119:ECMA-119_6th_edition_december_2025.txt:2111 9.5.7

### PATHTABLE: path tables

- **ISO9660-INV-PATHTABLE-006: its wrong reader does not find a folder and refuses and a**: ISO9660-INV-PATHTABLE-006: its wrong reader does not find a folder and refuses, and a strict reader refuses the disc too, so no test can tell them apart (`choice`).
  - Reason: not-covered.md: Held, but no wrong reader proves it

### RELOC: Rock Ridge relocated directories (CL, PL, RE)

- **ISO9660-VAL-RELOC-004 has two layouts: `rr_moved` and the root. A relocation directory**: ISO9660-VAL-RELOC-004 has two layouts: `rr_moved` and the root. A relocation directory named RELOC is the same mistake.
  - Reason: not-covered.md: Second values without an image

### RRATTR: Rock Ridge mode, owner, device, times, sparse (PX, PN, TF, SF)

- **A directory record whose PX file type is a character or block device carries a PN entry**: A directory record whose PX file type is a character or block device carries a PN entry giving the device number.
  - Reason: round 14, doubtful (r13-rules/LIST.md): of little use: bsdtar invents a number, xorriso leaves the file out | rule B-none: r4: Device without PN: no writer or cause leaves it; device number shows 0:0, no guard. | r3: Missing mandatory entry, chosen edit; fits no class.
  - Mistake of a careless reader: Reports an invented device number instead of 0.
  - Old name: ISO9660-INV-RRATTR-001
  - Where it comes from: rrip 4.1.2
- **ISO9660-GRD-RRATTR-024 a case of round 13** (guard): SF put before NM of /sparse.bin, with the values of the header block; then entry 3 of the index block = data block 24, behind the file's Data Length, and that block filled with 'Z'
  - Reason: its valid form, a sparse file (ISO9660-VAL-RRATTR-015), is read by no outside program, so nothing shows that a sound reader comes this far
  - Mistake of a careless reader: A reader follows a table entry past the file section and returns bytes of another file.
  - Old name: ISO9660-GRD-RRATTR-024
  - Where it comes from: rrip 4.1.7.1
- **ISO9660-VAL-RRATTR-015 a case of round 13** (valid): a sparse file by RRIP 1.12: an SF entry (virtual size, table depth 1) and a file section that holds a header block, an index block and the 256-byte data blocks that are not all zero
  - Reason: not one outside program that runs here returns the expected answer (NOTE-14 asks for one at least); Linux, bsdtar and 7zip return the stored bytes, xorriso says that it does not support sparse files and refuses the disc
  - Mistake of a careless reader: Returns the encoded section (header, table, data) as the file's content.
  - Old name: ISO9660-VAL-RRATTR-015
  - Where it comes from: rrip 4.1.7
- **ISO9660-VAL-RRATTR-021 a case of round 13** (valid): a sparse file with a multi-level index by RRIP 1.12: SF table depth 2, a TABLE entry names an index block of depth 1, and an EMPTY and a data entry of the depth 2 block each cover 64 KiB
  - Reason: not one outside program that runs here returns the expected answer (NOTE-14 asks for one at least); Linux, bsdtar and 7zip return the stored bytes, xorriso says that it does not support sparse files and refuses the disc
  - Mistake of a careless reader: Takes the TABLE entry as a data reference and returns index bytes, or counts each entry of the first index block as 256 bytes, and returns wrong data for sparse2.bin.
  - Old name: ISO9660-VAL-RRATTR-021
  - Where it comes from: rrip 4.1.7
- **ISO9660-VAL-RRATTR-027 a case of round 13** (valid): a sparse file whose virtual size is above 4 GiB (SF Virtual File Size High 1, Low 256, table depth 4, each depth-4 entry covering 4 GiB)
  - Reason: not one outside program that runs here returns the expected answer (NOTE-14 asks for one at least); Linux, bsdtar and 7zip return the stored bytes, xorriso says that it does not support sparse files and refuses the disc
  - Mistake of a careless reader: Takes only Virtual File Size Low, or computes the size or an entry's 4 GiB span in 32 bits, and shows sparse3.bin with size 256 and 256 zero bytes or loses its 'A' block.
  - Old name: ISO9660-VAL-RRATTR-027
  - Where it comes from: rrip 4.1.7

### RRNAME: Rock Ridge names (NM)

- **An NM entry has the CURRENT flag only on the record with identifier 00 and the PARENT**: An NM entry has the CURRENT flag only on the record with identifier 00 and the PARENT flag only on the record with identifier 01.
  - Reason: round 14, doubtful (r13-rules/LIST.md): bsdtar calls the file ".", xorriso shows LONG_MIX.TXT, 7zip a name of its own | rule B-none: r4: NM with CURRENT on an ordinary record: no writer or cause named. | r3: Flag misuse fits no class.
  - Mistake of a careless reader: Names the file '.' or gives it an empty name.
  - Old name: ISO9660-INV-RRNAME-001
  - Where it comes from: rrip 4.1.4
- **The name content of an NM entry contains no NUL byte.**: The name content of an NM entry contains no NUL byte.
  - Reason: round 14, doubtful (r13-rules/LIST.md): no line of the texts says that a name ends at a zero byte; bsdtar, xorriso and 7zip do so | rule E: r4: NUL in an NM name: odd grammar of a name, no writer or cause. | r3: Odd grammar of a name.
  - Mistake of a careless reader: Returns a name with an embedded NUL or with the bytes after it, without report.
  - Old name: ISO9660-INV-RRNAME-003
  - Where it comes from: rrip 3.4.1

### SUSP: system use entries: SP, ER, CE, ST

- **ISO9660-VAL-SUSP-016: field edits. mkisofs `-apple` needs a character table that the**: ISO9660-VAL-SUSP-016: field edits. mkisofs `-apple` needs a character table that the pinned build has not; the bytes are those of its source.
  - Reason: not-covered.md: Held, but not from the writer that the record names
- **ISO9660-VAL-SUSP-018 has two of the builds that were planned; the third was the same**: ISO9660-VAL-SUSP-018 has two of the builds that were planned; the third was the same mistake.
  - Reason: not-covered.md: Second values without an image

### TIME: dates of directory records and descriptors

- **ISO9660-VAL-TIME-006 a case of round 13** (valid): a zone offset of +56 (UTC+14), above the standard's +52, as mkisofs records it
  - Reason: not one outside program that runs here returns the expected answer (NOTE-14 asks for one at least); Linux applies another offset, bsdtar and isoinfo show no such time; Windows (cdfs.sys) leaves the zone out and shows 2001-06-16 02:00:00 UTC, as Linux does with a zone above +52
  - Mistake of a careless reader: Drops an offset above +52 or rejects the date, so on a disc made at UTC+14 every time is 14 hours wrong.
  - Old name: ISO9660-VAL-TIME-006
  - Where it comes from: ecma-119 10.1.6

### VD: volume descriptors, logical block size, and the choice of a tree

- **Each 17-byte date of the primary volume descriptor is sixteen digits in range (year 1 to**: Each 17-byte date of the primary volume descriptor is sixteen digits in range (year 1 to 9999, month 1 to 12, day 1 to 31, hour 0 to 23, minute and second 0 to 59, hundredths) with an offset byte from -48 to +52, or sixteen digits 0 with offset 0 (writer-made exception: in a time zone east of UTC+13, mkisofs, genisoimage, makefs unless a reproducible timestamp is set, and bsdtar (libarchive) record an offset up to +56).
  - Reason: round 14, doubtful (r13-rules/LIST.md): near ISO9660-VAL-VD-023; bsdtar, xorriso and 7zip list the disc | rule B-none: r5: isofs never reads the volume dates of the primary descriptor; the month 13 is not looked at, so no leniency (rule E no longer applies; the field is simply unread). | r4: PVD creation date with month 13 or spaces: text metadata grammar, no writer or cause. | r3: Fits no class; date f
  - Mistake of a careless reader: Parses the volume dates when opening and fails the whole volume instead of listing the files.
  - Old name: ISO9660-INV-VD-011
  - Where it comes from: ecma-119 9.4.27.2
- **ISO9660-VAL-VD-010 a case of round 13** (valid): the Joliet supplementary descriptor recorded at sector 16 and the primary descriptor, whose tree carries Rock Ridge, at sector 17
  - Reason: one program, bsdtar, gives the Rock Ridge tree; Linux, Windows and 7zip list the Joliet tree, xorriso refuses the disc; no writer makes the form
  - Mistake of a careless reader: Stops scanning at the Joliet descriptor and never reads the primary one: shows Joliet names and loses Rock Ridge.
  - Old name: ISO9660-VAL-VD-010
  - Where it comes from: ecma-119 7.7.2

### Other

- **`does not end`: ISO9660-VAL-DIR-011 ISO9660-GRD-DIR-019 ISO9660-INV-JNAME-006**: `does not end`: ISO9660-VAL-DIR-011, ISO9660-GRD-DIR-019, ISO9660-INV-JNAME-006, ISO9660-INV-NAME-003, ISO9660-GRD-PATHTABLE-009, ISO9660-GRD-RELOC-008, ISO9660-GRD-SESSION-009, ISO9660-GRD-SUSP-025, ISO9660-DMG-VD-027.
  - Reason: not-covered.md: Held, but no wrong reader proves it
- **`no sibling`: every disc has the form so the mistake fails on ordinary discs as well:**: `no sibling`: every disc has the form, so the mistake fails on ordinary discs as well: ISO9660-VAL-DIR-001, ISO9660-VAL-TIME-005, ISO9660-VAL-VD-011.
  - Reason: not-covered.md: Held, but no wrong reader proves it
- **`silent`: the wrong reader leaves something out or gives nothing: ISO9660-VAL-DIR-002**: `silent`: the wrong reader leaves something out or gives nothing: ISO9660-VAL-DIR-002, ISO9660-VAL-DIR-003, ISO9660-VAL-DIR-005, ISO9660-VAL-DIR-008, ISO9660-VAL-DIR-010, ISO9660-VAL-ELTORITO-012, ISO9660-VAL-ELTORITO-013, ISO9660-VAL-ELTORITO-019, ISO9660-VAL-ELTORITO-023, ISO9660-VAL-ELTORITO-027, ISO9660-VAL-FILE-003, ISO9660-VAL-FILE-004, ISO9660-VAL-FILE-007, ISO9660-VAL-FILE-011, ISO9660-VAL-FILE-012, ISO9660-VAL-FILE-014, ISO9660-GRD-DIR-015, ISO9660-INV-DIR-004, ISO9660-GRD-DIR-018, ISO9660-GRD-DIR-020, ISO9660-INV-DIR-010, ISO9660-INV-DIR-011, ISO9660-INV-DIR-013, ISO9660-DMG-DIR-021, ISO9660-GRD-DIR-019, ISO9660-INV-DIR-017, ISO9660-DMG-DIR-022, ISO9660-GRD-FILE-019, ISO9660-INV-FLAGS-002, ISO9660-GRD-INTERLEAVE-006, ISO9660-GRD-PATHTABLE-010, ISO9660-INV-RRATTR-003, ISO9660-INV-RRATTR-007, ISO9660-INV-RRATTR-010, ISO9660-GRD-RELOC-009, ISO9660-INV-RRRELOC-003, ISO9660-INV-RRRELOC-004, ISO9660-INV-TIME-001, ISO9660-CHK-VD-029, ISO9660-GRD-VD-030, ISO9660-INV-VD-008, ISO9660-VAL-NAME-012, ISO9660-VAL-NAME-014, ISO9660-VAL-PATHTABLE-001, ISO9660-VAL-PATHTABLE-002, ISO9660-VAL-RELOC-005, ISO9660-VAL-RELOC-007, ISO9660-VAL-ZISOFS-007.
  - Reason: not-covered.md: Held, but no wrong reader proves it
- **Forms that only an old release wrote (`older:` in the record): field edits of a current**: Forms that only an old release wrote (`older:` in the record): field edits of a current image.
  - Reason: not-covered.md: Held, but not from the writer that the record names
- **Only an error is right: ISO9660-INV-SUSP-013 ISO9660-INV-ELTORITO-008 ISO9660-INV-XAR-001**: Only an error is right: ISO9660-INV-SUSP-013, ISO9660-INV-ELTORITO-008, ISO9660-INV-XAR-001, ISO9660-INV-RRATTR-003, ISO9660-INV-FILE-004, ISO9660-INV-ZISOFS-002.
  - Reason: not-covered.md: Held, but no document or program settles the answer
- **Proven on another of its images and silent or endless on one: ISO9660-GRD-FILE-020**: Proven on another of its images, and silent or endless on one: ISO9660-GRD-FILE-020, ISO9660-GRD-FILE-021, ISO9660-GRD-PATHTABLE-007, ISO9660-GRD-PATHTABLE-008, ISO9660-GRD-RRATTR-024, ISO9660-GRD-RRATTR-025, ISO9660-GRD-SUSP-026, ISO9660-GRD-ZISOFS-013, ISO9660-GRD-ZISOFS-014, ISO9660-VAL-RELOC-004.
  - Reason: not-covered.md: Held, but no wrong reader proves it
- **The date is not compared: ISO9660-VAL-FILE-017 ISO9660-VAL-TIME-002 ISO9660-VAL-VD-023**: The date is not compared: ISO9660-VAL-FILE-017, ISO9660-VAL-TIME-002, ISO9660-VAL-VD-023, ISO9660-VAL-FILE-016 (its second file), ISO9660-INV-TIME-001, ISO9660-GRD-RRATTR-023, ISO9660-INV-RRATTR-007.
  - Reason: not-covered.md: Held, but no document or program settles the answer
- **What departs from its record in a command or a value is in**: What departs from its record in a command or a value is in \[departures.tsv\](departures.tsv).
  - Reason: not-covered.md: Held, but not from the writer that the record names

## Left out

These were cases once, or say the same as another one. They stay here so that nobody adds them again.

### DIR: directory records and their file flags

- **A directory record with the Directory bit set has the Associated File Record and**: A directory record with the Directory bit set has the Associated File, Record and Multi-extent bits clear.
  - Reason: rule B-none: r4: Directory with Associated/Record/Multi-extent bits: no writer or cause named; no guard kind. | r3: Directory with Associated bit: no cause, no guard kind.
  - Mistake of a careless reader: A reader hides the directory HDIR when its Associated bit is set.
  - Old name: ISO9660-INV-FLAGS-002
  - Where it comes from: ecma-119 10.1.7
- **Bits 5 and 6 of the File Flags of a directory record are 0.**: Bits 5 and 6 of the File Flags of a directory record are 0.
  - Reason: rule E: r4: Reserved flag bits 5 and 6; no real reader acts on them (Linux reads only the Directory bit). | r3: Reserved bits no reader acts on.
  - Mistake of a careless reader: A reader rejects the entry or takes the non-zero flags byte as a type: a missing or wrong object.
  - Old name: ISO9660-INV-FLAGS-001
  - Where it comes from: ecma-119 10.1.7
- **data length = both32 16777216; data length = both32 16777216**: data length = both32 16777216; data length = both32 16777216
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-GRD-DIR-020 break 2
  - Same as: ISO9660-GRD-DIR-020
- **ISO9660-GRD-DIR-019 a case of round 13** (guard): put directory record of path /D1/D2 in the plain tree 2 8 copy: the 8 bytes at offset 2 of the directory record of path /D1 in the plain tree
  - Reason: no realistic guard: a loop in a format that is written once; garbage does not lead back, and there are no leftover entries; the owner approved the list of guards (NOTE-14)
  - Mistake of a careless reader: A reader recurses without end into D2, which names D1 itself: a hang or stack overflow.
  - Old name: ISO9660-GRD-DIR-019
  - Where it comes from: libarchive:libarchive/archive_read_support_format_iso9660.c:1894 parse_file_info
- **length of file identifier = 00**: length of file identifier = 00
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-GRD-DIR-017 break 2
  - Same as: ISO9660-GRD-DIR-017
- **No two records of a directory have the same identification apart from the records of the**: No two records of a directory have the same identification, apart from the records of the sections of one file and an associated file beside its ordinary file. Excepted: relocated directories (records with RE), to which xorriso may give one identifier.
  - Reason: rule B-none: r4: Two ordinary records of one identification: no writer or cause named; no guard kind. | r3: Duplicate identification: no cause named, no guard kind.
  - Mistake of a careless reader: A reader returns the other duplicate bytes or throws on the duplicate key and loses the directory.
  - Old name: ISO9660-INV-DIR-012
  - Where it comes from: ecma-119 7.8.1.1
- **The directory record of a directory has File Unit Size 0 and Interleave Gap Size 0 (a**: The directory record of a directory has File Unit Size 0 and Interleave Gap Size 0 (a directory is not recorded in interleaved mode).
  - Reason: rule B-none: r4: Interleave fields on a directory: a known feature in the wrong place, not a version or type; no cause, no guard kind. | r3: Interleave on a directory: no cause, no guard kind, not a version.
  - Mistake of a careless reader: A reader treats the non-zero interleave field of a directory as unsupported and shows HDIR empty, losing INNER.TXT.
  - Old name: ISO9660-INV-DIR-017
  - Where it comes from: ecma-119 7.8.1.1
- **The first logical block of a directory's extent is the lowest-numbered logical block of**: The first logical block of a directory's extent is the lowest-numbered logical block of the logical sector that contains it.
  - Reason: rule B-none: r4: Directory placed in the system area at a half-sector start under block size 1024: no writer and no cause leaves it. | r3: how says own-writer, but the image is a forbidden form (directory not at a sector start, in the system area); no cause. Torn valid vs out.
  - Mistake of a careless reader: A reader that addresses a directory by sector starts at block 0, finds zeros and lists an empty root.
  - Old name: ISO9660-INV-DIR-013
  - Where it comes from: ecma-119 7.8.1.1
- **The first record of a directory has the one-byte identifier 00 (the directory itself) and**: The first record of a directory has the one-byte identifier 00 (the directory itself) and the second has the one-byte identifier 01 (its parent).
  - Reason: rule B-none: r4: No dot records, but the image moves INNER.TXT to offset 0, not the all-zero first sector that cause b leaves (causes line 22); no guard kind. | r3: Missing dot records: no hang or overread, no cause named.
  - Mistake of a careless reader: A reader skips the first two records by position and hides INNER.TXT.
  - Old name: ISO9660-INV-DIR-010
  - Where it comes from: ecma-119 7.8.2.3
- **The little-endian and big-endian halves of a directory record's Location of Extent hold**: The little-endian and big-endian halves of a directory record's Location of Extent hold the same number, and so do those of its Data Length.
  - Reason: rule B-none: r4: LE/BE halves of extent or length disagree: one chosen field, no sector-shaped cause; location 16 stays inside the image. | r3: Halves disagree; no cause can be named and location 16 stays inside the image: fits no class.
  - Mistake of a careless reader: A reader reads the other byte-order half than the reference reader and returns wrong bytes or a wrong size.
  - Old name: ISO9660-INV-DIR-005
  - Where it comes from: linux:fs/isofs/inode.c:1364 isofs_read_inode
- **The Location of Extent of a directory's '.' record is that of the directory itself and** (guard): The Location of Extent of a directory's '.' record is that of the directory itself, and that of its '..' record is that of its parent (of the root itself in the root), except that below the root a '..' record naming the directory itself is the writer-made form ISO9660-VAL-DIR-011.
  - Reason: r4 back in: Element 0 makes a directory cycle that a recursive walker follows forever; doubt: element 1 ('..' to file data) is no guard and another loop guard may exist. | r3 out : Wrong dot extent shows wrong data; no cause. Torn between out and guard loop. | r4 limits: guard directory tree: loop (
  - Mistake of a careless reader: A reader follows the extent of the dot record and lists the root names under HDIR.
  - Old name: ISO9660-INV-DIR-016
  - Where it comes from: ecma-119 7.8.2.3

### ELTORITO: El Torito boot record, catalog and images

- **A hard disk emulation image starts with a partition table (signature 55 AA) that holds**: A hard disk emulation image starts with a partition table (signature 55 AA) that holds exactly one partition, in its first slot.
  - Reason: rule B-none: r4: Boot image partition table forms are inside an opaque boot image; no reader of names or files sizes it here, and no writer route is established. | r3: Partition in the second slot: no cause, no guard kind (size stays small).
  - Mistake of a careless reader: A reader takes the size from a wrong or garbage partition slot and returns a wrong boot image size.
  - Old name: ISO9660-INV-ELTORITO-008
  - Where it comes from: el-torito:boot-cdrom.txt:537
- **A section entry or extension with bit 5 of its byte 1 set is followed inside the catalog**: A section entry or extension with bit 5 of its byte 1 set is followed, inside the catalog, by an extension record whose indicator at offset 0 is 44.
  - Reason: rule B-none: r4: Extension chain bit before a non-extension, read stays inside the catalog; no writer or cause named. | r3: Chain bit set before a non-extension inside the catalog: no overread here, no cause named.
  - Mistake of a careless reader: A reader skips or swallows a real entry while following the extension chain, or runs out of bounds.
  - Old name: ISO9660-INV-ELTORITO-006
  - Where it comes from: el-torito:boot-cdrom.txt:316
- **boot media type = 05**: boot media type = 05
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-CHK-ELTORITO-032 break 3
  - Same as: ISO9660-CHK-ELTORITO-032
- **boot media type = 10**: boot media type = 10
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-CHK-ELTORITO-032 break 4
  - Same as: ISO9660-CHK-ELTORITO-032
- **boot media type = 20**: boot media type = 20
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-CHK-ELTORITO-032 break 2
  - Same as: ISO9660-CHK-ELTORITO-032
- **load RBA = le32 (image size in 2048-byte sectors -**: load RBA = le32 (image size in 2048-byte sectors -
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-GRD-ELTORITO-030 break 3
  - Same as: ISO9660-GRD-ELTORITO-030
- **load RBA = le32 4294967040 (ffffff00 hex)**: load RBA = le32 4294967040 (ffffff00 hex)
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-GRD-ELTORITO-030 break 1
  - Same as: ISO9660-GRD-ELTORITO-030
- **number of section entries = le16 2**: number of section entries = le16 2
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-GRD-ELTORITO-031 break 1
  - Same as: ISO9660-GRD-ELTORITO-031
- **number of section entries = le16 2 (2)**: number of section entries = le16 2
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-GRD-ELTORITO-031 break 2
  - Same as: ISO9660-GRD-ELTORITO-031
- **The El Torito boot record is the descriptor at sector 17 of the last session.**: The El Torito boot record is the descriptor at sector 17 of the last session.
  - Reason: rule B-none: r4: Boot record at sector 18: no writer places it there and no cause moves descriptors; no guard or check kind. | r3: Misplaced boot record: forbidden, no cause, no guard or check kind.
  - Mistake of a careless reader: A reader that reads only sector 17 and one that scans the sequence disagree: boot entries appear or vanish.
  - Old name: ISO9660-INV-ELTORITO-009
  - Where it comes from: el-torito:boot-cdrom.txt:269

### ENHANCED: enhanced volume descriptor and its tree

- **A type 2 descriptor records descriptor version and file structure version as a matching**: A type 2 descriptor records descriptor version and file structure version as a matching pair, 2 and 2 for an enhanced volume descriptor and 1 and 1 for a supplementary one, except that version 2 with file structure version 1 is the writer-made form ISO9660-VAL-ENHANCED-004.
  - Reason: rule B-none: r4: Descriptor version 1 with file structure version 2: both values known, only the pair mismatches; not clearly an unknown version for check. | r3: Both versions known, only the pair mismatches; torn between check version and out.
  - Mistake of a careless reader: A reader takes the descriptor as enhanced from its file structure version and reads the tree under the wrong naming rules.
  - Old name: ISO9660-INV-ENHANCED-003
  - Where it comes from: ecma-119:ECMA-119_6th_edition_december_2025.txt:1937 9.4.31
- **In an enhanced volume descriptor the two halves of every both-byte-order field including**: In an enhanced volume descriptor the two halves of every both-byte-order field, including those of the root directory record, agree, and the root directory extent lies inside the volume space.
  - Reason: r7 step 3: Group (with dropped ISO9660-INV-DIR-005) out under rule B: a both-byte-order half mismatch edited in one field (be32 24 at root record offset 6) with no named cause and no hang or outside read; the extent a reader takes is a listing of the wrong folder only.
  - Mistake of a careless reader: A reader takes the other byte-order half of the enhanced root location and lists Mixed.Dir as the root.
  - Old name: ISO9660-INV-ENHANCED-002
  - Where it comes from: ecma-119:ECMA-119_6th_edition_december_2025.txt:2056 9.5

### FILE: file extents, sections, sizes and extended attribute records

- **a file whose extended attribute record gives creation and modification dates that differ** (valid): a file whose extended attribute record gives creation and modification dates that differ from the directory record's recording date
  - Reason: Same sentence as XAR-001; dates are not compared.
  - Mistake of a careless reader: Takes the attribute record for a part of the file, or refuses the file.
  - Same as: ISO9660-VAL-FILE-017
  - Old name: ISO9660-XAR-004
  - Where it comes from: ecma-119:ECMA-119_6th_edition_december_2025.txt:2687 10.5
- **In a file section recorded in interleaved mode with an extended attribute record the**: In a file section recorded in interleaved mode with an extended attribute record, the extended attribute record length equals the file unit size.
  - Reason: rule B-none: r4: Interleaved section with an XAR length that differs from the unit size: no writer or cause named. | r3: Fits no class.
  - Mistake of a careless reader: Places the data by the record length in one reader and by units in another, so content starts at the wrong block.
  - Old name: ISO9660-INV-XAR-001
  - Where it comes from: ecma-119 7.4.3.4
- **ISO9660-GRD-FILE-021 a case of round 13** (guard): put directory record of path /C.DAT in the plain tree 10 8 both32 16777216 + put primary descriptor 80 8 both32 100000
  - Reason: the same check as ISO9660-GRD-FILE-020 (data past the disc), with the volume size raised to match, which is chosen; the owner approved the list of guards (NOTE-14)
  - Mistake of a careless reader: Checks the section only against the Volume Space Size of the descriptor and returns C.DAT as whole with the bytes of its neighbours or zeros behind the end of the image, or a short file, with no error.
  - Same as: ISO9660-GRD-FILE-020
  - Old name: ISO9660-GRD-FILE-021
  - Where it comes from: ecma-119 7.4.1
- **ISO9660-GRD-INTERLEAVE-006 a case of round 13** (guard): put directory record of path /A.DAT in the plain tree 26 1 01 + put directory record of path /A.DAT in the plain tree 27 1 c8 + put directory record of path /A.DAT in the plain tree 10 8 both32 4096
  - Reason: the same check as ISO9660-GRD-FILE-020 (data past the disc), with chosen interleave bytes; the owner approved the list of guards (NOTE-14)
  - Mistake of a careless reader: A reader bounds-checks location plus data length only and reads past the volume, returning zeros or unrelated bytes.
  - Same as: ISO9660-GRD-FILE-020
  - Old name: ISO9660-GRD-INTERLEAVE-006
  - Where it comes from: ecma-119 7.4.3
- **location of extent = both32 1048576**: location of extent = both32 1048576
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-GRD-FILE-020, ISO9660-GRD-FILE-021 break 1
  - Same as: ISO9660-GRD-FILE-020
- **The directory records of one file's sections have the same existence directory associated**: The directory records of one file's sections have the same existence, directory, associated and record bits.
  - Reason: rule B-none: r4: Section records with different flag bits: no writer or cause named; no guard kind. | r3: Section flags differ: no cause, no guard kind.
  - Mistake of a careless reader: A reader filters record by record and finds a later section alone: a cut file or a partly shown hidden file.
  - Old name: ISO9660-INV-FILE-004
  - Where it comes from: ecma-119:ECMA-119_6th_edition_december_2025.txt:2549 10.2
- **The records of a file's sections follow one another in the directory with one identifier:**: The records of a file's sections follow one another in the directory with one identifier: after a record with the Multi-extent bit set comes the next section of the same file.
  - Reason: rule B-none: r4: Multi-extent bit with no following section: no writer bug or cause named, read stays inside the directory. | r3: Broken section chain inside the directory: no overread, no cause.
  - Mistake of a careless reader: A reader merges B.DAT into A.DAT, so a name is missing and size and content are wrong.
  - Old name: ISO9660-INV-FILE-002
  - Where it comes from: ecma-119 7.5.1

### INTERLEAVE: interleaved files: unit and gap

- **interleave file unit size nonzero with gap size 0** (valid): a record with a nonzero file unit size and interleave gap size 0: the units lie back to back and the data is contiguous
  - Reason: merged by the JUDGE verdicts of round 11 (both judges): gap 0 is another value of the same field; refusing a nonzero file unit size is 001's 'rejects the file' (ECMA-119 7.4.3.2)
  - Mistake of a careless reader: A reader refuses any non-zero file unit size as interleaving and cannot read the file or the image.
  - Old name: ISO9660-VAL-INTERLEAVE-002
  - Where it comes from: ecma-119 7.4.3.2

### JOLIET: Joliet descriptor, its tree and names

- **A Joliet identifier other than those of '.' and '..' is not empty '.' or '..' once a**: A Joliet identifier other than those of '.' and '..' is not empty, '.' or '..' once a final ';1' and a final dot are removed.
  - Reason: rule B-none: r4: A file named '..' or ';1': name-based, the extent names a file, so no structure loop; no writer or cause. | r3: Name-based loop is not a structure loop; between guard loop and out.
  - Mistake of a careless reader: Returns a second '..' or '.' entry or an entry with an empty name, so that a walk loops, leaves the tree or fails.
  - Old name: ISO9660-INV-JNAME-006
  - Where it comes from: ecma-119:ECMA-119_6th_edition_december_2025.txt:3684 Annex C.4.7
- **Bit 0 of the Volume Flags of a Joliet supplementary descriptor is zero.**: Bit 0 of the Volume Flags of a Joliet supplementary descriptor is zero.
  - Reason: rule B-none: r4: Joliet volume flag bit 0 set: one chosen field, no writer; not an unknown version or required feature. | r3: Between check (feature flag) and out; bit 0 is a general SVD flag, not an unknown version or required feature.
  - Mistake of a careless reader: Rejects the Joliet tree and shows the primary tree's names with no report.
  - Old name: ISO9660-INV-JOLIET-001
  - Where it comes from: ecma-119:ECMA-119_6th_edition_december_2025.txt:3617 Annex C.4.2
- **Every surrogate code unit in a Joliet identifier belongs to a pair: a high surrogate**: Every surrogate code unit in a Joliet identifier belongs to a pair: a high surrogate (D800 to DBFF) immediately followed by a low one (DC00 to DFFF), except a high surrogate that bsdtar leaves alone (ISO9660-VAL-JOLIET-010): as the last code unit of a name it cuts at 64 units (103 with joliet=long), or directly before the 3-digit number it gives a duplicate name, where the number overwrites the low one (before the dot, if the name has one).
  - Reason: rule 3: Annex C states no pairing rule; same sentence as writer-made ISO9660-VAL-JOLIET-010 (decoder raises on lone surrogate). Between valid and out 3.
  - Mistake of a careless reader: A strict decoder raises and the whole listing fails, or a decoder that pairs without looking swallows the 'A'.
  - Old name: ISO9660-INV-JNAME-005
  - Where it comes from: libisofs:libisofs/util.c:2401 iso_handle_split_utf16
- **No Joliet identifier contains a code point 0001 to 001F '\*' ':' '?' '\\' or a ';' other**: No Joliet identifier contains a code point 0001 to 001F, '\*', ':', '?', '\\', or a ';' other than the one before the version number.
  - Reason: rule E: r4: Forbidden characters in a Joliet name: odd grammar of text metadata, no writer or cause. | r3: Odd grammar of a name; no cause, no guard or check kind.
  - Mistake of a careless reader: Cuts at the first ';' and lists A instead of the recorded name.
  - Old name: ISO9660-INV-JNAME-004
  - Where it comes from: libisofs:libisofs/util.c:819 valid_j_char
- **No Joliet identifier contains the UCS-2 code point 002F ('/').**: No Joliet identifier contains the UCS-2 code point 002F ('/').
  - Reason: rule B-none: r4: Slash in a Joliet name: forbidden, no writer or cause named; path traversal is not one of the guard kinds. | r3: Forbidden name character; security-relevant but fits no class; between out B-none and E (text grammar).
  - Mistake of a careless reader: Takes the code point as a path separator and reads or writes XT outside the directory.
  - Old name: ISO9660-INV-JNAME-002
  - Where it comes from: libisofs:libisofs/util.c:819 valid_j_char
- **No Joliet identifier other than that of '.' contains the code unit 0000.**: No Joliet identifier other than that of '.' contains the code unit 0000.
  - Reason: rule E: r4: Zero code unit in a Joliet name: odd grammar of text metadata, no writer or cause. | r3: Odd grammar of a name; one chosen field, no cause, no guard kind.
  - Mistake of a careless reader: Ends the name at the zero unit and shows A, or passes the embedded NUL to a C string API.
  - Old name: ISO9660-INV-JNAME-003
  - Where it comes from: linux:fs/isofs/joliet.c:26 uni16_to_x8
- **The two halves of each both-byte-order field of a Joliet supplementary descriptor (volume**: The two halves of each both-byte-order field of a Joliet supplementary descriptor (volume space size, volume set size, volume sequence number, logical block size, path table size) hold the same number.
  - Reason: rule 3: r4: Both-byte-order half mismatch in the Joliet descriptor: same mistake as ISO9660-INV-DIR-005; no cause. | r3: Both-byte-order mismatch of one field: not damage without cause e, not a guard (512 inside its sector).
  - Mistake of a careless reader: Takes the big-endian half unchecked and finds files outside the volume, reads at wrong offsets or misses a directory.
  - Old name: ISO9660-INV-JOLIET-002
  - Where it comes from: linux:fs/isofs/inode.c:727 isofs_fill_super

### NAME: plain identifiers and versions

- **A file identifier has a file name or a file name extension of at least one character: it**: A file identifier has a file name or a file name extension of at least one character: it is not ';1', '.;1' or '..;1'; and a directory identifier other than the reserved one-byte 00 and 01 is not '.' or '..'.
  - Reason: rule B-none: r4: Identifier '..;1'/'.;1'/';1': name-based, the extent is real, so no structure loop; no writer or cause. | r3: Name-based traversal, no structure loop; between guard loop and out.
  - Mistake of a careless reader: Returns a second '.' or '..' entry or an entry with an empty name: traversal outside the directory, a loop.
  - Old name: ISO9660-INV-NAME-003
  - Where it comes from: ecma-119 8.5.1
- **No file or directory identifier of the primary tree or of an 8-bit enhanced tree contains**: No file or directory identifier of the primary tree, or of an 8-bit enhanced tree, contains the byte 2F ('/').
  - Reason: rule B-none: r4: Slash in a primary identifier: no writer or cause named; traversal is not a guard kind. | r3: Forbidden name character; security-relevant but fits no class; between out B-none and E.
  - Mistake of a careless reader: Takes '/' as a path separator and writes the file outside the output folder (../E.EXT).
  - Old name: ISO9660-INV-NAME-001
  - Where it comes from: ecma-119 8.5.1
- **No file or directory identifier of the primary tree or of an 8-bit enhanced tree contains (2)**: No file or directory identifier of the primary tree, or of an 8-bit enhanced tree, contains a zero byte, except the one-byte directory identifier 00 of the root and of '.'.
  - Reason: rule E: r4: Zero byte in a primary identifier: odd grammar of text metadata, no writer or cause. | r3: Odd grammar of a name; no cause, no guard kind.
  - Mistake of a careless reader: Returns a name with an embedded NUL, or passes it to a C string API and silently shows NA.
  - Old name: ISO9660-INV-NAME-002
  - Where it comes from: ecma-119 8.5.1

### PATHTABLE: path tables

- **A path table holds exactly one record for each directory of its hierarchy with that**: A path table holds exactly one record for each directory of its hierarchy, with that directory's identifier, extent location and parent.
  - Reason: rule B-none: r4: Path table record with wrong name, extent, parent or size: chosen fields, no cause; no observed hang. | r3: Fits no class: no guard kind, no cause, not a check.
  - Mistake of a careless reader: A reader that uses the table shows a missing or extra directory or lists another extent's content.
  - Old name: ISO9660-INV-PATHTABLE-002
  - Where it comes from: ecma-119:ECMA-119_6th_edition_december_2025.txt:2644 10.4
- **ISO9660-GRD-PATHTABLE-008 a case of round 13** (guard): Path table records 2 (ABC) and 4 (FGH) name each other as parent in both the type L and the type M table, so following the parents never reaches the root. The directory records are whole.
  - Reason: no realistic guard: a loop in a format that is written once; garbage does not lead back, and there are no leftover entries; the owner approved the list of guards (NOTE-14)
  - Mistake of a careless reader: Follows the parent numbers up the table without a bound: records 2 and 4 name each other, so the walk never ends (a hang).
  - Old name: ISO9660-GRD-PATHTABLE-008
  - Where it comes from: ecma-119 10.4.5
- **length of directory identifier = ff; length of directory identifier = ff**: length of directory identifier = ff; length of directory identifier = ff
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-GRD-PATHTABLE-009 break 2
  - Same as: ISO9660-GRD-PATHTABLE-009
- **location of type L path table = le32 0**: location of type L path table = le32 0
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-GRD-PATHTABLE-010 break 1
  - Same as: ISO9660-GRD-PATHTABLE-010
- **location of type L path table = le32 16**: location of type L path table = le32 16
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-GRD-PATHTABLE-010 break 2
  - Same as: ISO9660-GRD-PATHTABLE-010
- **location of type M path table = be32 0**: location of type M path table = be32 0
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-GRD-PATHTABLE-010 break 4
  - Same as: ISO9660-GRD-PATHTABLE-010
- **optional path table copies identical to the first** (valid): optional occurrences of the type L and type M tables recorded, identical to the first (location fields nonzero)
  - Reason: removed by the JUDGE verdicts of round 11 (both judges): rules A1 and E, the optional tables are identical copies, and trusting either gives the same tree
  - Mistake of a careless reader: A reader that uses the tables reads both copies as one table or counts them as two groups: every directory twice.
  - Old name: ISO9660-VAL-PATHTABLE-004
  - Where it comes from: ecma-119:ECMA-119_6th_edition_december_2025.txt:1763 9.4.16
- **parent directory number = le16 100; parent directory number = be16 100**: parent directory number = le16 100; parent directory number = be16 100
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-GRD-PATHTABLE-007, ISO9660-GRD-PATHTABLE-008 break 2
  - Same as: ISO9660-GRD-PATHTABLE-007
- **Path table records are ordered by directory level then by parent directory number then by**: Path table records are ordered by directory level, then by parent directory number, then by directory identifier. Excepted: the records of relocated directories, which xorriso puts in the order of its relocation directory's records (ISO9660-INV-DIR-011).
  - Reason: rule B-none: r4: Path table records out of order: no writer or cause named (the RE exception is separate). | r3: Order break fits no class.
  - Mistake of a careless reader: A reader that searches the table by the order does not find a directory that is there.
  - Old name: ISO9660-INV-PATHTABLE-006
  - Where it comes from: ecma-119:ECMA-119_6th_edition_december_2025.txt:2665 10.4.5
- **path table size = both32 16777216**: path table size = both32 16777216
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-GRD-PATHTABLE-010 break 5
  - Same as: ISO9660-GRD-PATHTABLE-010
- **path table size = both32 38**: path table size = both32 38
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-GRD-PATHTABLE-009 break 3
  - Same as: ISO9660-GRD-PATHTABLE-009
- **The type L and type M path tables of a volume descriptor and each optional copy of them**: The type L and type M path tables of a volume descriptor, and each optional copy of them, hold the same records with the same values, each in its byte order.
  - Reason: rule B-none: r4: L and M tables differ by one name byte: not the all-zero sector cause b leaves (causes line 25), no writer writes them apart. | r3: Between damage d (second copy differs) and out: a single changed name byte is not the shape a stale copy leaves.
  - Mistake of a careless reader: A reader of the other table lists other directories than a reader of this one, with no error.
  - Old name: ISO9660-INV-PATHTABLE-001
  - Where it comes from: ecma-119:ECMA-119_6th_edition_december_2025.txt:1763 9.4.16

### RELOC: Rock Ridge relocated directories (CL, PL, RE)

- **A directory record has at most one CL entry and at most one PL entry.**: A directory record has at most one CL entry and at most one PL entry.
  - Reason: rule B-none: r4: Two CL or two PL entries: no writer or cause named. | r3: Duplicate entry fits no class.
  - Mistake of a careless reader: A reader takes the last (or first) of two CL entries and lists another directory without noticing.
  - Old name: ISO9660-INV-RRRELOC-006
  - Where it comes from: rrip 4.1.5.1
- **Each relocated directory has all of CL PL and RE: a CL at its original place names it its**: Each relocated directory has all of CL, PL and RE: a CL at its original place names it, its record in the new parent carries RE and its '..' record carries PL; no other directory record carries RE, except that of the relocation directory itself.
  - Reason: rule B-none: r4: Relocated directory missing RE/PL or stray RE: no writer or cause named. | r3: Fits no class.
  - Mistake of a careless reader: Shows a directory Linux hides, or loses it silently.
  - Old name: ISO9660-INV-RRRELOC-003
  - Where it comes from: rrip 4.1.5
- **ISO9660-GRD-RELOC-008 a case of round 13** (guard): put system use entry CL (occurrence 1) of path /d1/d2/d3/d4/d5/d6/d7/d8 in the rock-ridge tree 4 8 copy: the 8 bytes at offset 2 of the directory record of path /D1 in the plain tree
  - Reason: no realistic guard: a loop in a format that is written once; garbage does not lead back, and there are no leftover entries; the owner approved the list of guards (NOTE-14)
  - Mistake of a careless reader: Recurses without end.
  - Old name: ISO9660-GRD-RELOC-008
  - Where it comes from: rrip 4.1.5.1
- **location of child directory = copy: the 8 bytes at offset 2 of the dir**: location of child directory = copy: the 8 bytes at offset 2 of the dir
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-GRD-RELOC-009 break 2
  - Same as: ISO9660-GRD-RELOC-009
- **The little-endian and big-endian halves of the location in a CL entry record the same**: The little-endian and big-endian halves of the location in a CL entry record the same number.
  - Reason: rule 3: r4: CL halves disagree; the loop a big-endian reader meets is the guard already kept in ISO9660-GRD-RELOC-008 b0. | r3: Both-byte-order mismatch; the BE loop is already guard RRRELOC-001 b0 and halves differ, so not a clean guard.
  - Mistake of a careless reader: A big-endian reader shows another directory than Linux (d1 under d8, a loop).
  - Old name: ISO9660-INV-RRRELOC-004
  - Where it comes from: rrip 4.1.5.1
- **The PL entry of a relocated directory's '..' record holds in both byte orders the first**: The PL entry of a relocated directory's '..' record holds, in both byte orders, the first logical block of the original parent, the directory that holds the CL record.
  - Reason: rule B-none: r4: PL names the wrong parent: no writer or cause named; PL is not followed by Linux or libarchive. | r3: Fits no class.
  - Mistake of a careless reader: A reader using PL resolves '..' to the wrong directory (d1 instead of d7).
  - Old name: ISO9660-INV-RRRELOC-005
  - Where it comes from: rrip 4.1.5.2

### RRATTR: Rock Ridge mode, owner, device, times, sparse (PX, PN, TF, SF)

- **a '..' record two levels below the root holds the grandparent's PX and TF** (damage): the Rock Ridge entries of a '..' record hold the grandparent's mode, owner and times, not the parent's (past form: libisofs 0.6.18 to 1.5.6.pl01)
  - Reason: Its image iso9660-val-rock-fields-edited held other cases; rebuilt on an image of its own as ISO9660-DMG-RRATTR-026 (the number of a removed case is not used again).
  - Mistake of a careless reader: Takes a directory's attributes from the '..' record of a child and returns the grandparent's owner, mode and times.
  - Same as: ISO9660-DMG-RRATTR-026
  - Old name: ISO9660-DMG-RRATTR-019
  - Where it comes from: libisofs:libisofs/ecma119.c:795 write_one_dir_record
- **flags = 8e**: flags = 8e
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-GRD-RRATTR-023 break 2
  - Same as: ISO9660-GRD-RRATTR-023
- **ISO9660-GRD-RRATTR-025 a case of round 13** (guard): put extent of path /sparse.bin in the rock-ridge tree 2048 8 both32 1073741825
  - Reason: no realistic guard: a loop in a format that is written once; garbage does not lead back, and there are no leftover entries; the owner approved the list of guards (NOTE-14)
  - Mistake of a careless reader: Follows an index entry that has the TABLE bit set back to the index block that holds it, never ends (a hang) or returns the index as file data.
  - Old name: ISO9660-GRD-RRATTR-025
  - Where it comes from: rrip 4.1.7.1
- **ISO9660-GRD-SUSP-028 a case of round 13** (guard): put system use entry PX (occurrence 1) of path /a.txt in the rock-ridge tree 2 1 14 + put system use entry PX (occurrence 1) of path /a.txt in the rock-ridge tree 20 16 50441001000000000000000000000000
  - Reason: the same check as ISO9660-GRD-RRATTR-023 (an entry shorter than its fields); the owner approved the list of guards (NOTE-14)
  - Mistake of a careless reader: Reads fields past the entry and shows a uid made of the next entry's bytes.
  - Same as: ISO9660-GRD-RRATTR-023
  - Old name: ISO9660-GRD-SUSP-028
  - Where it comes from: susp 4.1
- **length = 14; PD entry of 8 bytes = 5044080100000000**: length = 14; PD entry of 8 bytes = 5044080100000000
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-GRD-SUSP-028 break 2
  - Same as: ISO9660-GRD-RRATTR-023
- **POSIX file mode = a0f100000000f1a0**: POSIX file mode = a0f100000000f1a0
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-CHK-RRATTR-022 break 2
  - Same as: ISO9660-CHK-RRATTR-022
- **The little-endian and big-endian halves of each PN number (Dev_t High and Dev_t Low)**: The little-endian and big-endian halves of each PN number (Dev_t High and Dev_t Low) record the same value.
  - Reason: rule B-none: r4: PN halves disagree: one chosen field, no cause. | r3: Both-byte-order mismatch of one field.
  - Mistake of a careless reader: A reader reads one half without checking the other and reports another device number.
  - Old name: ISO9660-INV-RRATTR-009
  - Where it comes from: rrip 4.1.2
- **The little-endian and big-endian halves of the Virtual File Size High and Low of an SF**: The little-endian and big-endian halves of the Virtual File Size High and Low of an SF entry record the same values.
  - Reason: rule B-none: r4: SF size halves disagree: one chosen field, no cause; no allocation guard observed. | r3: Both-byte-order mismatch of one field.
  - Mistake of a careless reader: A reader takes one half and returns a wrong file size.
  - Old name: ISO9660-INV-RRATTR-010
  - Where it comes from: rrip 4.1.7
- **The PX file type is a directory exactly when the directory flag of the record is set**: The PX file type is a directory exactly when the directory flag of the record is set, except in the placeholder record of a relocated directory (the record with CL), which is flagged as a file whatever type its PX names.
  - Reason: rule B-none: r4: PX type and directory flag disagree: no writer or cause named; Linux parses file data as records but stays inside the extent. | r3: Mismatch of two fields fits no class; no guard kind on this element.
  - Mistake of a careless reader: Lists a directory as a file or a file as a directory without a report.
  - Old name: ISO9660-INV-RRATTR-003
  - Where it comes from: rrip 4.1.1
- **The two byte-order halves of each PX number are equal.**: The two byte-order halves of each PX number are equal.
  - Reason: rule B-none: r4: PX uid halves disagree: one chosen field, no sector-shaped cause. | r3: Both-byte-order mismatch of one field; not damage without e.
  - Mistake of a careless reader: A reader of the big-endian half shows another owner than others, with no report.
  - Old name: ISO9660-INV-RRATTR-005
  - Where it comes from: rrip 4.1.1

### RRNAME: Rock Ridge names (NM)

- **An NM entry has flag bits 3 4 6 and 7 zero at most one of the bits 0 to 2 set and length**: An NM entry has flag bits 3, 4, 6 and 7 zero, at most one of the bits 0 to 2 set, and length 5 when any of the bits 1, 2 or 5 is set.
  - Reason: rule B-none: r4: NM host-name bit with name bytes: no writer or cause named. | r3: Image holds the bit-5 element, not reserved bit 3; fits no class.
  - Mistake of a careless reader: Uses the bytes of a host-name entry as the file name, or shows an empty name.
  - Old name: ISO9660-INV-RRNAME-002
  - Where it comes from: rrip 4.1.4
- **an NM entry with no name bytes and flags 0**: an NM entry with no name bytes and flags 0
  - Reason: same-mistake; an empty NM name with flags 0 is a break of ISO9660-GRD-RRNAME-011; whole rule
  - Same as: ISO9660-GRD-RRNAME-011
- **Within one directory record (system use area and continuation areas together) every NM**: Within one directory record (system use area and continuation areas together), every NM entry that is followed by another NM entry has the CONTINUE flag set.
  - Reason: rule B-none: r4: CONTINUE missing between two NM: no writer or cause named. | r3: Flag fits no class.
  - Mistake of a careless reader: Ignores or appends the second NM: a different name from the same disc.
  - Old name: ISO9660-INV-RRNAME-005
  - Where it comes from: rrip 4.1.4

### SUSP: system use entries: SP, ER, CE, ST

- **A directory hierarchy holds exactly one SP entry in the '.' record of its root; no other**: A directory hierarchy holds exactly one SP entry, in the '.' record of its root; no other record holds one.
  - Reason: rule B-none: r4: Second SP outside the root: no writer or cause named; quiet wrong attributes, no guard kind. | r3: Quiet wrong data from a misplaced entry whose cause nobody names.
  - Mistake of a careless reader: Changes the skip for all later records and shows plain names for them.
  - Old name: ISO9660-INV-SUSP-003
  - Where it comes from: susp 5.3
- **a PD padding entry between other entries**: a PD padding entry between other entries
  - Reason: rule 3: r5: fs/isofs/rock.c has no case for PD and skips it by its length like any unknown entry, as SUSP itself says to; a reader to the letter does the same, so no leniency. Same sentence as the unknown-entry skip. | valid or out: walking past PD is the same sentence as an unknown entry skipped by
  - Mistake of a careless reader: Stops at PD or takes it as unknown data and loses the following entries.
  - Old name: ISO9660-SUSP-006
  - Where it comes from: susp 5.2
- **A system use field or continuation area holds at most one CE entry.**: A system use field or continuation area holds at most one CE entry.
  - Reason: rule B-none: r4: Two CE in one area: no writer or cause named; no loop or overread. | r3: Fits no class; quiet wrong name, cause not named.
  - Mistake of a careless reader: Silently drops the names or attributes of one of the two areas.
  - Old name: ISO9660-INV-SUSP-013
  - Where it comes from: susp 5.1
- **ISO9660-GRD-SUSP-025 a case of round 13** (guard): the continuation area of the file named by 200 'x' begins with a copy of the CE that names it, so that the chain comes back to itself; the rest of the area is PD
  - Reason: no realistic guard: a loop in a format that is written once; garbage does not lead back, and there are no leftover entries; the owner approved the list of guards (NOTE-14)
  - Mistake of a careless reader: Hangs on a looping continuation chain.
  - Old name: ISO9660-GRD-SUSP-025
  - Where it comes from: susp 5.1
- **LEN_SRC = ff**: LEN_SRC = ff
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-GRD-SUSP-023 break 2
  - Same as: ISO9660-GRD-SUSP-023
- **length = 19; last four name bytes = 00000000**: length = 19; last four name bytes = 00000000
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-GRD-SUSP-026 break 3
  - Same as: ISO9660-GRD-SUSP-026
- **length of continuation area = both32 0x7fffff00**: length of continuation area = both32 0x7fffff00
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-GRD-SUSP-024 break 2
  - Same as: ISO9660-GRD-SUSP-024
- **length of the NM in the area = c8**: length of the NM in the area = c8
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-GRD-SUSP-027 break 2
  - Same as: ISO9660-GRD-SUSP-027
- **Rock Ridge entries without an ER entry that declares them** (valid): the ER entry in the root continuation area has the unknown signature XX: no ER declares Rock Ridge; SP, NM, PX, SL stay; a Joliet tree is present
  - Reason: candidate since round 11 (NOTE-11i 1): no named writer leaves the ER declaration out and every reader reads on; VAL only once a source or writer that leaves it out is found
  - Mistake of a careless reader: Takes the missing ER declaration of Rock Ridge for a broken volume and refuses the whole disc, so its user sees no file at all, where a strict reader still lists the plain tree with a report and a lenient one lists the Rock Ridge names
  - Old name: ISO9660-VAL-SUSP-022
  - Where it comes from: susp 5.5
- **Rock Ridge entries without an SP entry in the root '.' record** (valid): the root '.' record has no SP entry (its first entry has the unknown signature XX), but Rock Ridge entries and the ER follow
  - Reason: candidate since round 11 (NOTE-11i 1): no named writer leaves the SP mark out and every reader reads on; VAL only once a source or writer that leaves it out is found
  - Mistake of a careless reader: Takes the missing Rock Ridge mark for a broken volume and refuses the whole disc, so its user sees no file at all, where a strict reader still lists the plain tree with a report and a lenient one lists the Rock Ridge names
  - Old name: ISO9660-VAL-SUSP-020
  - Where it comes from: susp 5.3
- **The little-endian and big-endian halves of the block location offset and length in a CE**: The little-endian and big-endian halves of the block location, offset and length in a CE entry record the same numbers.
  - Reason: rule B-none: r4: CE offset halves disagree: one chosen field, both inside the volume, no cause. | r3: Quiet wrong data with no nameable cause; both halves point inside the volume.
  - Mistake of a careless reader: A big-endian-reading reader follows another area and returns another name.
  - Old name: ISO9660-INV-SUSP-008
  - Where it comes from: susp 5.1

### SYMLINK: Rock Ridge symlink targets (SL)

- **A directory record whose PX file type is a symbolic link carries SL entries with at least**: A directory record whose PX file type is a symbolic link carries SL entries with at least one component record.
  - Reason: rule B-none: r4: Symlink PX without SL: no writer or cause named; readlink fails with EIO, no hang. | r3: Missing mandatory entry fits no class.
  - Mistake of a careless reader: Returns an empty target or the record's data as the target without report, or fails the whole listing.
  - Old name: ISO9660-INV-RRLINK-003
  - Where it comes from: rrip 4.1.3
- **An SL component record has flag bits 6 and 7 zero at most one of the bits 0 to 3 set and**: An SL component record has flag bits 6 and 7 zero, at most one of the bits 0 to 3 set, and length 0 when any of the bits 1 to 5 is set.
  - Reason: rule B-none: r4: SL component flag and length disagree: no writer or cause named. | r3: Flag and length disagree; fits no class.
  - Mistake of a careless reader: Takes the text of a PARENT component and returns '../a/./b' unreported.
  - Old name: ISO9660-INV-RRLINK-002
  - Where it comes from: rrip 4.1.3.1
- **An SL entry follows an earlier SL entry of the same record only if that earlier one has**: An SL entry follows an earlier SL entry of the same record only if that earlier one has its CONTINUE flag set.
  - Reason: rule B-none: r4: CONTINUE cleared between two SL: no writer or cause named. | r3: Flag fits no class.
  - Mistake of a careless reader: Glues the second SL to the target with or without a separator, or keeps only the last SL.
  - Old name: ISO9660-INV-RRLINK-005
  - Where it comes from: rrip 4.1.3
- **The content of an SL component record with no flag but CONTINUE contains no '/' and no**: The content of an SL component record with no flag but CONTINUE contains no '/' and no NUL byte.
  - Reason: rule B-none: r4: Slash or NUL in an SL component: no writer or cause named; not a guard kind. | r3: Forbidden character; between out B-none and E.
  - Mistake of a careless reader: Silently returns a path with one level more than the components recorded.
  - Old name: ISO9660-INV-RRLINK-006
  - Where it comes from: rrip 4.1.3.1
- **The last SL entry of a record has its CONTINUE flag clear and so has its last component**: The last SL entry of a record has its CONTINUE flag clear, and so has its last component record.
  - Reason: rule B-none: r4: CONTINUE flag on the last SL: no writer or cause named. | r3: Flag fits no class.
  - Mistake of a careless reader: Appends '/' and returns 'dir1/dir2/file.txt/', or reports nothing about an unfinished target.
  - Old name: ISO9660-INV-RRLINK-004
  - Where it comes from: rrip 4.1.3

### TIME: dates of directory records and descriptors

- **a TF stamp of all zero bytes (date unspecified) among announced times** (valid): a TF stamp of all zero bytes (date unspecified) among announced times
  - Reason: ECMA-119 10.1.6 defines all zero as not specified. | set merge: Same mistake in the same 7-byte date form: an all-zero date fails the record instead of meaning not specified.
  - Mistake of a careless reader: Fails the record on a short-form stamp of seven zero bytes (not specified).
  - Same as: ISO9660-VAL-TIME-002
  - Old name: ISO9660-RRATTR-017
  - Where it comes from: rrip 4.1.6
- **a zone offset at the edges -48 and +52** (valid): a zone offset at the edges, -48 and +52
  - Reason: keep or merge: same mistake as ISO9660-VAL-TIME-006 (a used offset taken as out of range), another value; ISO9660-VAL-TIME-006 is writer-made.
  - Mistake of a careless reader: Treats an edge offset (-48 or +52) as out of range: a time wrong by 12 or 13 hours.
  - Old name: ISO9660-TIME-002
  - Where it comes from: linux:fs/isofs/util.c:19 iso_date
- **The Offset from Greenwich byte of a directory record's date read as signed is from -48 to**: The Offset from Greenwich byte of a directory record's date, read as signed, is from -48 to +52 (writer-made exception, ISO9660-VAL-TIME-006: mkisofs in a time zone east of UTC+13 records up to +56).
  - Reason: rule B-none: r4: Out-of-range GMT offset: one chosen field, no writer (the mkisofs +56 form is a separate valid case), no cause. | r3: Quiet wrong time with no nameable cause.
  - Mistake of a careless reader: Reads the signed byte as unsigned or ignores it and returns a time off by many hours.
  - Old name: ISO9660-INV-TIME-001
  - Where it comes from: ecma-119 10.1.6

### VD: volume descriptors, logical block size, and the choice of a tree

- **a long-form TF stamp of all 0 digits and zero offset (date unspecified)** (valid): a long-form TF stamp of all 0 digits and zero offset (date unspecified)
  - Reason: Same idea as ISO9660-VAL-TIME-002 (not specified) but long-form digit decoding is its own branch; between keep and merge into ISO9660-VAL-TIME-002. | set merge: Same mistake in the same 17-byte date form: an unspecified stamp built as year 0, month 0 and failing.
  - Mistake of a careless reader: Builds a date from year 0, month 0 and fails on a long-form stamp that is not specified.
  - Same as: ISO9660-VAL-VD-023
  - Old name: ISO9660-RRATTR-018
  - Where it comes from: rrip 4.1.6
- **an extended attribute record longer than one logical block (long application use or** (valid): an extended attribute record longer than one logical block (long application use or escape sequences, length up to 255), or on a volume with 512 or 1024 byte blocks where its length counts blocks and not sectors
  - Reason: Attribute record length in logical blocks; own unit mistake. | set merge: Same mistake on the same image: the attribute record counted in 2048-byte sectors instead of 512-byte blocks.
  - Mistake of a careless reader: Skips one block or counts 2048-byte sectors for the attribute record: content starts at the wrong byte.
  - Same as: ISO9660-VAL-VD-001
  - Old name: ISO9660-XAR-002
  - Where it comes from: ecma-119 7.4.4.2
- **an interleaved file section on a volume with 512 or 1024 byte logical blocks: File Unit** (valid): an interleaved file section on a volume with 512 or 1024 byte logical blocks: File Unit Size and Interleave Gap Size count logical blocks, not 2048-byte sectors (field edit)
  - Reason: ECMA-119 7.4.3.1 counts units in logical blocks. | set merge: Same mistake on the same image: counting in 2048-byte sectors instead of the 512-byte logical block.
  - Mistake of a careless reader: A reader counts unit and gap in 2048-byte sectors instead of 512-byte blocks: gap bytes returned as data, data skipped.
  - Same as: ISO9660-VAL-VD-001
  - Old name: ISO9660-INTERLEAVE-005
  - Where it comes from: ecma-119 7.4.3
- **Each field of the primary volume descriptor that is recorded in both byte orders (volume**: Each field of the primary volume descriptor that is recorded in both byte orders (volume space size, volume set size, volume sequence number, logical block size, path table size) holds the same number in both halves.
  - Reason: rule 3: r4: Both-byte-order half mismatch in the PVD: same mistake as ISO9660-INV-DIR-005; no cause. | r3: Quiet wrong data from disagreeing halves; fits no class.
  - Mistake of a careless reader: Silently picks a half and gets a wrong block size: wrong or missing files with no error.
  - Old name: ISO9660-INV-VD-006
  - Where it comes from: libarchive:libarchive/archive_read_support_format_iso9660.c:890 isPVD
- **file flags = 00**: file flags = 00
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-GRD-VD-030 break 2
  - Same as: ISO9660-GRD-VD-030
- **file identifier = 41**: file identifier = 41
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-GRD-VD-030 break 3
  - Same as: ISO9660-GRD-VD-030
- **file structure version = 02**: file structure version = 02
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-CHK-VD-029 break 2
  - Same as: ISO9660-CHK-VD-029
- **header ID = 00**: header ID = 00
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-CHK-VD-028 break 1
  - Same as: ISO9660-CHK-VD-028
- **key byte at 31 = 00**: key byte at 31 = 00
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-CHK-VD-028 break 3
  - Same as: ISO9660-CHK-VD-028
- **location of extent = both32 1000000**: location of extent = both32 1000000
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-GRD-VD-030 break 4
  - Same as: ISO9660-GRD-VD-030
- **logical block size = both16 1536**: logical block size = both16 1536
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-GRD-VD-026 break 3
  - Same as: ISO9660-GRD-VD-026
- **logical block size = both16 256**: logical block size = both16 256
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-GRD-VD-026 break 2
  - Same as: ISO9660-GRD-VD-026
- **The directory hierarchy of a Joliet supplementary descriptor shares no directory with the**: The directory hierarchy of a Joliet supplementary descriptor shares no directory with the primary hierarchy: its root directory record does not name the primary root directory.
  - Reason: rule B-none: r4: Joliet root naming the primary root: no writer or cause named; garbled names but no loop or overread. | r3: Quiet garbled names, cause unnamed: fits no class.
  - Mistake of a careless reader: Takes the root from the Joliet descriptor and decodes the shared d-character names as UCS-2BE garbage.
  - Old name: ISO9660-INV-TREE-001
  - Where it comes from: ecma-119 7.8.3
- **The El Torito boot record has 1 in its descriptor version byte at offset 6.** (check): The El Torito boot record has 1 in its descriptor version byte at offset 6.
  - Reason: Unknown descriptor version 2 of a structure that carries its own. | set merge: Second version check on the volume descriptor header version byte; the boot record is a volume descriptor.
  - Mistake of a careless reader: A reader matches only the identifier and reports the entries of a boot record version it does not know, without an error.
  - Same as: ISO9660-CHK-VD-029
  - Old name: ISO9660-INV-ELTORITO-010
  - Where it comes from: el-torito:boot-cdrom.txt:489 fig 7
- **the reserved byte after the file structure version (offset 882 of the primary descriptor)**: the reserved byte after the file structure version (offset 882 of the primary descriptor) holds 20h instead of zero
  - Reason: rule E: r5: Reserved descriptor byte 882 is never read by isofs; reserved byte. | r4: Non-zero PVD reserved byte: no writer route established (pinned makefs clears it), and the only reader cited accepts it. | r3: Reserved bytes are never a case.
  - Mistake of a careless reader: Checks the reserved byte for zero and rejects the disc.
  - Old name: ISO9660-VD-011
  - Where it comes from: libarchive:libarchive/archive_read_support_format_iso9660.c:947 isPVD
- **The validation entry has header ID 01 at offset 0 and the key bytes 55 at offset 30 and** (check): The validation entry has header ID 01 at offset 0 and the key bytes 55 at offset 30 and AA at offset 31.
  - Reason: Key byte 55 cleared, sum recomputed. Torn: magic is one per format; catalog key bytes are El Torito own signature, else out B-none. | set merge: Second magic check for the format; the CD001 identifier is the format's one magic.
  - Mistake of a careless reader: A reader accepts a block that is no boot catalog and lists entries from it.
  - Same as: ISO9660-CHK-VD-028
  - Old name: ISO9660-INV-ELTORITO-002
  - Where it comes from: el-torito:boot-cdrom.txt:324
- **The volume descriptor sequence holds a primary volume descriptor (type 1).**: The volume descriptor sequence holds a primary volume descriptor (type 1).
  - Reason: rule B-none: r4: PVD type byte 0: not the all-zero PVD sector cause b leaves (causes line 19); type 0 is a known type, so no check. | r3: out or check: no primary is not wrong magic; edit staged beyond one field.
  - Mistake of a careless reader: Takes sector 16 as the primary whatever its type and lists SUB as the root.
  - Old name: ISO9660-INV-VD-002
  - Where it comes from: linux:fs/isofs/inode.c:698 isofs_fill_super
- **The volume descriptor set terminator has volume descriptor version 1.** (check): The volume descriptor set terminator has volume descriptor version 1.
  - Reason: check limit: terminator version as its own structure next to ISO9660-CHK-VD-029. | set merge: Second version check on the volume descriptor header version byte; the terminator is another descriptor of it.
  - Mistake of a careless reader: Does not take the type 255 sector for a terminator and reads on into data, listing a Joliet tree behind the set.
  - Same as: ISO9660-CHK-VD-029
  - Old name: ISO9660-INV-VD-010
  - Where it comes from: ecma-119:ECMA-119_6th_edition_december_2025.txt:1617 9.3.4
- **The volume space size is large enough to hold every recorded extent and path table of the**: The volume space size is large enough to hold every recorded extent and path table of the volume and no larger than the image; on a later session whose size counts only its own blocks, the extents and path tables need only lie inside the image.
  - Reason: rule B-none: r4: Element 0 (size smaller than the extents) has no cause; element 1, size past the end of the image, matches cause c (causes line 35) but is not this image. | r3: Quiet loss with no nameable cause; element 1 (cut-off) is not this image.
  - Mistake of a careless reader: Clips at the volume size and drops SUB or gives short files without an error.
  - Old name: ISO9660-INV-VD-008
  - Where it comes from: linux:fs/isofs/inode.c:729 isofs_fill_super
- **volume creation modification expiration and effective dates all not specified: sixteen** (valid): volume creation, modification, expiration and effective dates all not specified: sixteen digits 0 and offset byte 0
  - Reason: Digit-zero dates mean not specified; distinct parse from ISO9660-VAL-VD-023. | set merge: Same mistake: unspecified 17-byte volume dates parsed as year 0 or throwing on open.
  - Mistake of a careless reader: Returns year 0 for unspecified volume dates, throws and fails to open the volume, or treats a zero expiration date as expired.
  - Same as: ISO9660-VAL-VD-023
  - Old name: ISO9660-VD-008
  - Where it comes from: schilytools:mkisofs/write.c:2157 pvd_write
- **whole sector: the terminator moves here = copy: the 2048 bytes of sector 17 (the t; whole**: whole sector: the terminator moves here = copy: the 2048 bytes of sector 17 (the t; whole sector: second primary descriptor = copy: the 2048 bytes of sector 16 (the p; volume identifier of the second
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-DMG-VD-031 break 1
  - Same as: ISO9660-DMG-VD-031

### ZISOFS: zisofs compressed files

- **A file with a ZF entry starts with the zisofs header of that entry's version whose**: A file with a ZF entry starts with the zisofs header of that entry's version, whose uncompressed size, header size/4 and block size log2 equal the entry's, and the two byte orders of a version 1 entry's size agree.
  - Reason: rule B-none: r4: zisofs header and ZF disagree: chosen fields, no cause; no allocation guard. | r3: Disagreeing copies with no nameable cause.
  - Mistake of a careless reader: Decompresses by one of the two sizes without a check and returns 50000 bytes with no error.
  - Old name: ISO9660-INV-ZISOFS-002
  - Where it comes from: libisofs:doc/zisofs_format.txt:85
- **a zisofs version 2 file with another algorithm than zlib** (valid): a zisofs version 2 file whose algorithm is not zlib: ZF entry of version 2 with 'XZ', 'ZD' or 'B2'
  - Reason: dropped by the user, 2027-01-01: no program that was tried returns the data, and the forms are rare
  - Mistake of a careless reader: Takes every version 2 entry as zlib without looking at the algorithm, and fails unexplained or returns garbage; a reader that lacks the codec should say the compression is unsupported or show the stored bytes.
  - Old name: ISO9660-VAL-ZISOFS-010
  - Where it comes from: libisofs:doc/zisofs2_format.txt:36-47 Supported compressors
- **P0 start of block 0 = le32 16**: P0, start of block 0 = le32 16
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-GRD-ZISOFS-013, ISO9660-GRD-ZISOFS-014 break 3
  - Same as: ISO9660-GRD-ZISOFS-013
- **P4 end of block 3 = le32 2147483632**: P4, end of block 3 = le32 2147483632
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-GRD-ZISOFS-013, ISO9660-GRD-ZISOFS-014 break 2
  - Same as: ISO9660-GRD-ZISOFS-013
- **parms\[1\] log2 of the block size = 0e; log2 of the block size (header byte 13) = 0e**: parms\[1\], log2 of the block size = 0e; log2 of the block size (header byte 13) = 0e
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-GRD-ZISOFS-012 break 1
  - Same as: ISO9660-GRD-ZISOFS-012
- **stored block 0 first bytes: a zlib stream of 16 bytes 'Z' =**: stored block 0, first bytes: a zlib stream of 16 bytes 'Z' = 7801011000efff5a5a5a5a5a5a5a5a5a5a5a5a5a
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-GRD-ZISOFS-015, ISO9660-CHK-ZISOFS-016 break 2
  - Same as: ISO9660-GRD-ZISOFS-015

### Other

- **A directory record has at most one SF entry.**: A directory record has at most one SF entry.
  - Reason: same-mistake; two SF entries only matter as a disagreeing SF size, the same mistake as trusting one half of it; kept: ISO9660-INV-RRATTR-010
- **A sparse file table entry with the EMPTY bit set records block number zero.**: A sparse file table entry with the EMPTY bit set records block number zero.
  - Reason: no-effect; no writer makes sparse files, and a reader that goes by the number 0 in place of the bit reads every one right that follows the text
- **CL signature length version = 434c0c01; CL location = copy: the 8 bytes at offset 2 of**: CL signature, length, version = 434c0c01; CL location = copy: the 8 bytes at offset 2 of the dir; PD entry of 14 bytes = 50440e0100000000000000000000
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-GRD-RELOC-008 break 2
- **code unit 1 ('.') to U+0001 = 0001**: code unit 1 ('.') to U+0001 = 0001
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-JNAME-004 break 1; ISO9660-INV-JNAME-004 break 3
- **code units 6 and 7 swapped = de00d83d**: code units 6 and 7 swapped = de00d83d
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-JNAME-005 break 1; ISO9660-INV-JNAME-005 break 2
- **component flags = 01**: component flags = 01
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-RRLINK-004 break 1; ISO9660-INV-RRLINK-004 break 2
- **component flags = 40**: component flags = 40
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-RRLINK-002 break 1; ISO9660-INV-RRLINK-002 break 2
- **data length = both32 108; data length = both32 108; root record data length = both32 108**: data length = both32 108; data length = both32 108; root record data length = both32 108
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-DIR-006 break 2; ISO9660-INV-DIR-006 break 1
- **data length = both32 2048**: data length = both32 2048
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-GRD-RRATTR-024, ISO9660-GRD-RRATTR-025 break 2
- **data length big-endian half = be32 0**: data length, big-endian half = be32 0
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-DIR-005 break 3; ISO9660-INV-DIR-005 break 2
- **data length little-endian half = le32 0**: data length, little-endian half = le32 0
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-DIR-005 break 3; ISO9660-INV-DIR-005 break 1
- **Dev_t High big-endian half = be32 9**: Dev_t High, big-endian half = be32 9
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-RRATTR-009 break 1; ISO9660-INV-RRATTR-009 break 2
- **directory identifier = 2e; directory identifier = 2e; directory identifier = 2e**: directory identifier = 2e; directory identifier = 2e; directory identifier = 2e
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-NAME-003 break 1; ISO9660-INV-NAME-003 break 5
- **extension indicator = 00**: extension indicator = 00
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-ELTORITO-006 break 2; ISO9660-INV-ELTORITO-006 break 1
- **extra record 5 (ZZ parent 2) = 02001700000002005a5a; extra record 5 (ZZ parent 2) =**: extra record 5 (ZZ, parent 2) = 02001700000002005a5a; extra record 5 (ZZ, parent 2) = 02000000001700025a5a; path table size = both32 54
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-PATHTABLE-002 break 1; ISO9660-INV-PATHTABLE-002 break 5
- **file flags = 01**: file flags = 01
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-FILE-004 break 1; ISO9660-INV-FILE-004 break 2
- **file flags = 02**: file flags = 02
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-RRATTR-003 break 1; ISO9660-INV-RRATTR-003 break 3
- **file flags = 0b**: file flags = 0b
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-FLAGS-002 break 1; ISO9660-INV-FLAGS-002 break 2
- **file flags = 80; file identifier = A.DAT;1**: file flags = 80; file identifier = A.DAT;1
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-FILE-002 break 1; ISO9660-INV-FILE-002 break 2
- **file flags = 83**: file flags = 83
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-FLAGS-002 break 1; ISO9660-INV-FLAGS-002 break 3
- **file unit size = 01**: file unit size = 01
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-DIR-017 break 1; ISO9660-INV-DIR-017 break 2
- **flags = 08**: flags = 08
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-RRNAME-002 break 2; ISO9660-INV-RRNAME-002 break 1
- **header size / 4 (header byte 12) = 05**: header size / 4 (header byte 12) = 05
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-ZISOFS-002 break 2; ISO9660-INV-ZISOFS-002 break 3
- **interleave gap size = 01**: interleave gap size = 01
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-DIR-017 break 1; ISO9660-INV-DIR-017 break 3
- **length = 05; bytes after the SL flags made an XX entry = 58581601**: length = 05; bytes after the SL flags, made an XX entry = 58581601
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-RRLINK-003 break 1; ISO9660-INV-RRLINK-003 break 2
- **length of directory record = 94; second PX entry appended =**: length of directory record = 94; second PX entry appended = 5058240180810000000081800100000000000001
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-RRATTR-008 break 4; ISO9660-INV-RRATTR-008 break 1
- **length of file identifier = 02; file identifier and the bytes after it =**: length of file identifier = 02; file identifier and the bytes after it = 3b310000000000000000
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-NAME-003 break 1; ISO9660-INV-NAME-003 break 3
- **length of file identifier = 03; file identifier and the bytes after it =**: length of file identifier = 03; file identifier and the bytes after it = 2e3b3100000000000000
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-NAME-003 break 1; ISO9660-INV-NAME-003 break 2
- **length of file identifier = 04; file identifier pad and the bytes after it =**: length of file identifier = 04; file identifier, pad and the bytes after it = 003b003100000000000000
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-JNAME-006 break 1; ISO9660-INV-JNAME-006 break 2
- **location of extent = copy: the 8 bytes at offset 158 of the p**: location of extent = copy: the 8 bytes at offset 158 of the p
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-GRD-DIR-019 break 2
- **location of extent = copy: the 8 bytes at offset 2 of the dir**: location of extent = copy: the 8 bytes at offset 2 of the dir
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-GRD-DIR-019 break 2
- **location of extent = le32 23; location of extent = be32 23**: location of extent = le32 23; location of extent = be32 23
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-PATHTABLE-002 break 1; ISO9660-INV-PATHTABLE-002 break 2
- **location of extent both halves = both32 1048576**: location of extent, both halves = both32 1048576
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-ENHANCED-002 break 2; ISO9660-INV-ENHANCED-002 break 3
- **location of parent directory big-endian half = copy: the 4 bytes at offset 6 of the dir**: location of parent directory, big-endian half = copy: the 4 bytes at offset 6 of the dir
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-RRRELOC-005 break 1; ISO9660-INV-RRRELOC-005 break 2
- **log2 of the block size (header byte 13) = 10**: log2 of the block size (header byte 13) = 10
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-ZISOFS-002 break 2; ISO9660-INV-ZISOFS-002 break 4
- **logical block size = both16 1024**: logical block size = both16 1024
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-ENHANCED-001 break 5; ISO9660-INV-ENHANCED-001 break 2
- **magic first byte = 00**: magic, first byte = 00
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-ZISOFS-002 break 2; ISO9660-INV-ZISOFS-002 break 1
- **MBR signature = 0000**: MBR signature = 0000
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-ELTORITO-008 break 4; ISO9660-INV-ELTORITO-008 break 1
- **month = 00**: month = 00
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-TIME-002 break 1; ISO9660-INV-TIME-002 break 2
- **month digits of the modify stamp = 4141**: month digits of the modify stamp = 4141
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-RRATTR-007 break 1; ISO9660-INV-RRATTR-007 break 2
- **offset from Greenwich = cc**: offset from Greenwich = cc
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-TIME-001 break 1; ISO9660-INV-TIME-001 break 2
- **parent directory number = le16 3; parent directory number = be16 3**: parent directory number = le16 3; parent directory number = be16 3
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-PATHTABLE-002 break 1; ISO9660-INV-PATHTABLE-002 break 3
- **path table size (big-endian half) = be32 0**: path table size (big-endian half) = be32 0
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-VD-006 break 2; ISO9660-INV-VD-006 break 4
- **path table size = both32 32**: path table size = both32 32
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-PATHTABLE-002 break 1; ISO9660-INV-PATHTABLE-002 break 4
- **path table size big-endian half = be32 10**: path table size, big-endian half = be32 10
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-JOLIET-002 break 2; ISO9660-INV-JOLIET-002 break 3
- **PD entry of 7 bytes over SP = 50440701000000; SP entry over TF = 53500701beef00; PD entry**: PD entry of 7 bytes over SP = 50440701000000; SP entry over TF = 53500701beef00; PD entry of 19 bytes = 50441301000000000000000000000000000000
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-VAL-SUSP-020 break 1
  - Same as: Rock Ridge entries without an SP entry in the root '.' record
- **PL signature length version = 504c0c01; PL location = copy: the 8 bytes at offset 2 of**: PL signature, length, version = 504c0c01; PL location = copy: the 8 bytes at offset 2 of the dir; PD entry of 14 bytes = 50440e0100000000000000000000
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-RRRELOC-006 break 1; ISO9660-INV-RRRELOC-006 break 2
- **POSIX file mode = 8081000000008180**: POSIX file mode = 8081000000008180
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-RRATTR-008 break 4; ISO9660-INV-RRATTR-008 break 3
- **POSIX file mode = e8810000000081e8; POSIX file mode = e8810000000081e8**: POSIX file mode = e8810000000081e8; POSIX file mode = e8810000000081e8
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-RRATTR-003 break 1; ISO9660-INV-RRATTR-003 break 2
- **real_size big-endian half = be32 50000**: real_size, big-endian half = be32 50000
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-ZISOFS-002 break 2; ISO9660-INV-ZISOFS-002 break 6
- **record 2 identifier third byte = 58**: record 2 identifier, third byte = 58
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-PATHTABLE-001 break 1; ISO9660-INV-PATHTABLE-001 break 2
- **record of INNER.TXT;1 copied to the start = copy: the 44 bytes at offset 68 of the e;**: record of INNER.TXT;1, copied to the start = copy: the 44 bytes at offset 68 of the e; records '.' and '..', moved 44 bytes on = copy: the 68 bytes at offset 0 of the ex
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-DIR-010 break 1; ISO9660-INV-DIR-010 break 2
- **signature = 5858**: signature = 5858
  - Reason: same-mistake; the same check of a reader finds it as the kept break; ISO9660-VAL-SUSP-022 break 1
  - Same as: Rock Ridge entries without an ER entry that declares them
- **signature = 5a5a**: signature = 5a5a
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-RRRELOC-003 break 2; ISO9660-INV-RRRELOC-003 break 1
- **signature = 5a5a (2)**: signature = 5a5a
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-RRRELOC-003 break 2; ISO9660-INV-RRRELOC-003 break 3
- **text byte 4 = 00**: text byte 4 = 00
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-RRLINK-006 break 1; ISO9660-INV-RRLINK-006 break 2
- **TF replaced by a second PN and a filler entry = 504e140108000000000000080200000000000002;**: TF replaced by a second PN and a filler entry = 504e140108000000000000080200000000000002; RR flags (TF bit cleared) = 0b
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-RRATTR-008 break 4; ISO9660-INV-RRATTR-008 break 2
- **The depth of a sparse file's first index block equals the Table Depth of its SF entry and**: The depth of a sparse file's first index block equals the Table Depth of its SF entry, and each index block a table entry names has depth one less.
  - Reason: same-mistake; a wrong depth is a break of the same SF table walk, caught with the block check of ISO9660-GRD-RRATTR-024, ISO9660-GRD-RRATTR-025
- **The two byte-order halves of the block number in a sparse file index block table entry**: The two byte-order halves of the block number in a sparse file index block table entry are equal.
  - Reason: same-mistake; disagreeing table entry halves are caught in the same table walk
- **the unused and reserved fields of the descriptors are zero (beyond the makefs form):**: the unused and reserved fields of the descriptors are zero (beyond the makefs form): non-zero bytes there (one rule for the group)
  - Reason: same-mistake; the makefs case already holds non-zero unused bytes and catches the strict reader that rejects them; kept: ISO9660-VD-011
- **type of partition 1 = 00**: type of partition 1 = 00
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-ELTORITO-008 break 4; ISO9660-INV-ELTORITO-008 break 2
- **type of partition 2 = 83**: type of partition 2 = 83
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-ELTORITO-008 break 4; ISO9660-INV-ELTORITO-008 break 3
- **Virtual File Size High big-endian half = be32 1**: Virtual File Size High, big-endian half = be32 1
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-RRATTR-010 break 1; ISO9660-INV-RRATTR-010 break 2
- **volume creation date and time = 2020202020202020202020202020202000**: volume creation date and time = 2020202020202020202020202020202000
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-VD-011 break 1; ISO9660-INV-VD-011 break 2
- **volume descriptor type = 00**: volume descriptor type = 00
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-VD-002 break 1; ISO9660-INV-VD-002 break 2
- **volume sequence number (big-endian half) = be16 2**: volume sequence number (big-endian half) = be16 2
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-VD-006 break 2; ISO9660-INV-VD-006 break 3
- **volume set size = both16 2**: volume set size = both16 2
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-ENHANCED-001 break 5; ISO9660-INV-ENHANCED-001 break 3
- **volume space size (big-endian half) = be32 18**: volume space size (big-endian half) = be32 18
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-VD-006 break 2; ISO9660-INV-VD-006 break 1
- **volume space size = both32 100000**: volume space size = both32 100000
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-VD-008 break 1; ISO9660-INV-VD-008 break 2
- **volume space size = both32 24**: volume space size = both32 24
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-ENHANCED-001 break 5; ISO9660-INV-ENHANCED-001 break 1
- **volume space size = both32 24 (2)**: volume space size = both32 24
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-ENHANCED-001 break 5; ISO9660-INV-ENHANCED-001 break 4
- **volume space size big-endian half = be32 24**: volume space size, big-endian half = be32 24
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-ENHANCED-002 break 2; ISO9660-INV-ENHANCED-002 break 1
- **volume space size big-endian half = be32 24 (2)**: volume space size, big-endian half = be32 24
  - Reason: same-mistake; the same check of a reader finds it as the kept break; kept: ISO9660-INV-JOLIET-002 break 2; ISO9660-INV-JOLIET-002 break 1
