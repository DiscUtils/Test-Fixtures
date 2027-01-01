# What the `ntfs` collection does not cover

Every form on disk that we know of and that has no image of its own, with the reason. Written by `candidates.py report` from `candidates.tsv`: change the table,
not this text. What makes a form a case, and what valid, damage, guard and check mean, is in `.claude/skills/_shared/case-rules.md`.

| Part | Forms |
|---|---|
| To become a case | 0 |
| Cannot be built | 4 |
| Not decided | 63 |
| Left out | 55 |

## Cannot be built

These would be cases, but we have no way to make the disk. The reason says what is missing.

### ATTRLIST: attribute list and extension records

- **`missing|ntfs-3g:libntfs-3g/inode.c|234`: No writer makes an attribute list over 256 KiB**: `missing|ntfs-3g:libntfs-3g/inode.c|234`: No writer makes an attribute list over 256 KiB, and a reader that accepts one still reads correct data: a driver limit (encyclopedia), not a reader test; NTFS-GRD-ATTRLIST-007 covers the list entry rules.
  - Reason: left-out.md: Audit wave 2

### DATA: data streams: runs, sizes, holes, named and encrypted streams; USN journal

- **`missing|linux:fs/ntfs/wof.c|688`: No writer makes a :WofCompressedData stream with**: `missing|linux:fs/ntfs/wof.c|688`: No writer makes a :WofCompressedData stream with ValidDataLength below its size, only fs/ntfs rejects it; the reader mistake with ValidDataLength is tested by NTFS-VAL-DATA-004.
  - Reason: left-out.md: Audit wave 2

### INDEX: index root, index blocks and their entries

- **`missing|linux:fs/ntfs3/fsntfs.c|2314`: $Reparse:$R and $ObjId:$O root type and collation**: `missing|linux:fs/ntfs3/fsntfs.c|2314`: $Reparse:$R and $ObjId:$O root type and collation matter only to a reader that enumerates through those indexes; no writer makes them wrong (same reason as the $Reparse:$R finding left out in wave 2); NTFS-VAL-INDEX-007 covers the index form.
  - Reason: left-out.md: Audit wave 2

### NAME: $FILE_NAME, name spaces, hard links; $UpCase

- **`missing|linux:fs/ntfs3/inode.c|437`: Header link count against the $FILE_NAME count is**: `missing|linux:fs/ntfs3/inode.c|437`: Header link count against the $FILE_NAME count is not a reader test: the names are walked from the attributes, and NTFS-VAL-NAME-008 tests hard links; no writer makes a mismatch. (Review 1: NTFS-INV-REC-008 keeps only the count-0 break, where the file must still be listed and read.)
  - Reason: left-out.md: Audit wave 1

## Not decided

Nobody has judged these yet, or no class of the rule book fits them. The reason says which, where there is one.

### ATTR: attribute headers and types; object id

- **`ntfs-val-attr-003` (NTFS-VAL-ATTR-003 type 0xC0 on 1.2): it is the only image that holds**: `ntfs-val-attr-003` (NTFS-VAL-ATTR-003, type 0xC0 on 1.2): it is the only image that holds the case, but it adds little. No writer produces the form (a hand edit), the rule is inferred from linux-ntfs-docs, and no outside program has returned the expected answer as a decision by the volume's version. The image is kept; whether to remove it is for the user.
  - Reason: not-covered.md: Notes on images that add little
- **ATTR: NTFS-GRD-ATTR-006 (2-5) INV-ATTR-006 (2-6) NTFS-GRD-ATTR-008 (2-9) INV-ATTR-004 (2)**: ATTR: NTFS-GRD-ATTR-006 (2-5), INV-ATTR-006 (2-6), NTFS-GRD-ATTR-008 (2-9), INV-ATTR-004 (2)
  - Reason: not-covered.md: One image per rule (125 further breaks of 44 invariants)
- **Case: NTFS-VAL-ATTR-003; Variant not imaged: attribute type 0x40 on a 1.2 volume; Why: no**: Case: NTFS-VAL-ATTR-003; Variant not imaged: attribute type 0x40 on a 1.2 volume; Why: no 1.2 image holds one; Later: yes, edit of `ntfs-val-nt4-base`
  - Reason: not-covered.md: Forms and variants of held cases that no image has
- **NTFS 1.2 volume where type 0x40 means VOLUME_VERSION and 0xC0 SYMBOLIC_LINK (from 3.0 OBJE** (valid): NTFS 1.2 volume where type 0x40 means $VOLUME_VERSION and 0xC0 $SYMBOLIC_LINK (from 3.0: $OBJECT_ID, $REPARSE_POINT)
  - Reason: r14: no program writes the form, and the original system does not read it: Windows Server 2025 upgrades a 1.2 volume at the mount and gives error 4393 for the file; from a read-only disk (2026-12-31) it does not mount the volume at all (error 19). ntfs-3g and Sleuth Kit read it as written. Back when NT 4.0 or another original reader returns the content
  - Mistake of a careless reader: Decides by type number only and reports a reparse point that does not exist on a 1.2 volume, where unnamed 0xC0 is $SYMBOLIC_LINK.
  - Old name: NTFS-VAL-ATTR-003
  - Where it comes from: linux-ntfs-docs:attributes/index.html:142
- **The RecordLength of the resident attribute header of attribute 0x80 unnamed of file reco** (guard): The RecordLength of the resident attribute header of attribute 0x80, unnamed, of file record N (the base's user file) is 0.
  - Reason: r14: no program is named that leaves such a disk; until one is, it is no guard. NTFS has no checksum, so a wrong value from another driver or bad memory passes unnoticed; but a bad sector does not (the check word at its end fails) and the log covers interrupted writes. No program is named. Keep this one as the zero length of a file record, or drop?
  - Mistake of a careless reader: Advances by the attribute length unchecked: endless loop, overrun or crash.
  - Old name: NTFS-GRD-ATTR-006
  - Where it comes from: win32:desktop-src/DevNotes/attribute-record-header.md:29

### ATTRLIST: attribute list and extension records

- **Case: NTFS-VAL-ATTRLIST-001 LIST-003 LIST-005; Variant not imaged: list flags; pieces out**: Case: NTFS-VAL-ATTRLIST-001, LIST-003, LIST-005; Variant not imaged: list flags; pieces out of record order; equal instances; Why: field edits not designed; Later: yes
  - Reason: not-covered.md: Forms and variants of held cases that no image has
- **LIST: INV-LIST-001 (2-3) NTFS-GRD-ATTRLIST-007 (2-7) INV-LIST-003 (2) INV-LIST-005 (2)**: LIST: INV-LIST-001 (2-3), NTFS-GRD-ATTRLIST-007 (2-7), INV-LIST-003 (2), INV-LIST-005 (2)
  - Reason: not-covered.md: One image per rule (125 further breaks of 44 invariants)

### BOOT: boot sector and its copy

- **BOOT: NTFS-GRD-BOOT-005 (2-3) NTFS-GRD-BOOT-005 (2-3) NTFS-GRD-BOOT-006 (2-4)**: BOOT: NTFS-GRD-BOOT-005 (2-3), NTFS-GRD-BOOT-005 (2-3), NTFS-GRD-BOOT-006 (2-4), INV-BOOT-004 (2), NTFS-DMG-BOOT-007 (2-7)
  - Reason: not-covered.md: One image per rule (125 further breaks of 44 invariants)
- **Case: NTFS-VAL-BOOT-001; Variant not imaged: cluster sizes other than 128 KiB (up to 2**: Case: NTFS-VAL-BOOT-001; Variant not imaged: cluster sizes other than 128 KiB (up to 2 MiB); Why: one size imaged; Later: yes, Server 2025 format
  - Reason: not-covered.md: Forms and variants of held cases that no image has
- **Case: NTFS-VAL-BOOT-003; Variant not imaged: positive record and index size bytes**: Case: NTFS-VAL-BOOT-003; Variant not imaged: positive record and index size bytes (512-byte clusters); Why: the case rule counts negative ones only; Later: yes; needs a rule of its own
  - Reason: not-covered.md: Forms and variants of held cases that no image has

### COMPRESS: compressed streams (LZNT1 units)

- **Case: NTFS-VAL-COMPRESS-004; Variant not imaged: short raw chunk (field edit); Why: not**: Case: NTFS-VAL-COMPRESS-004; Variant not imaged: short raw chunk (field edit); Why: not designed; Later: yes
  - Reason: not-covered.md: Forms and variants of held cases that no image has
- **Case: NTFS-VAL-COMPRESS-005; Variant not imaged: the other short forms; Why: one form**: Case: NTFS-VAL-COMPRESS-005; Variant not imaged: the other short forms; Why: one form imaged; Later: yes
  - Reason: not-covered.md: Forms and variants of held cases that no image has
- **Case: NTFS-VAL-COMPRESS-006; Variant not imaged: clusters of 1024 and 2048 bytes; Why:**: Case: NTFS-VAL-COMPRESS-006; Variant not imaged: clusters of 1024 and 2048 bytes; Why: one size imaged; Later: yes
  - Reason: not-covered.md: Forms and variants of held cases that no image has
- **Case: NTFS-VAL-COMPRESS-007; Variant not imaged: resident sparse flag (ntfs3 route); Why:**: Case: NTFS-VAL-COMPRESS-007; Variant not imaged: resident sparse flag (ntfs3 route); Why: not built; Later: yes, Linux writer
  - Reason: not-covered.md: Forms and variants of held cases that no image has
- **LZNT: NTFS-CHK-COMPRESS-011 (2-3) INV-LZNT-002 (2-3) INV-LZNT-005 (2-3)**: LZNT: NTFS-CHK-COMPRESS-011 (2-3), INV-LZNT-002 (2-3), INV-LZNT-005 (2-3)
  - Reason: not-covered.md: One image per rule (125 further breaks of 44 invariants)

### DATA: data streams: runs, sizes, holes, named and encrypted streams; USN journal

- **`missing|linux:fs/ntfs3/attrlist.c|70`: Reader mistake (trusting an attribute's VCN**: `missing|linux:fs/ntfs3/attrlist.c|70`: Reader mistake (trusting an attribute's VCN range) is tested by NTFS-GRD-DATA-017; a reader ignoring the list's LowestVcn reads correct data.
  - Reason: left-out.md: Audit wave 1
- **`missing|linux:fs/ntfs3/record.c|369`: Reader mistake (deciding compression from the**: `missing|linux:fs/ntfs3/record.c|369`: Reader mistake (deciding compression from the compression unit field) is tested by NTFS-VAL-DATA-008 (sparse, not compressed, unit 4).
  - Reason: left-out.md: Audit wave 1
- **Case: NTFS-VAL-DATA-002; Variant not imaged: run fields of 5 to 8 bytes; Why: need**: Case: NTFS-VAL-DATA-002; Variant not imaged: run fields of 5 to 8 bytes; Why: need cluster numbers or lengths past 2^31: a volume size we do not produce; Later: only as a field edit of a very large sparse volume
  - Reason: not-covered.md: Forms and variants of held cases that no image has
- **Case: NTFS-VAL-DATA-010; Variant not imaged: two streams that differ in case only; Why:**: Case: NTFS-VAL-DATA-010; Variant not imaged: two streams that differ in case only; Why: no writer step made the pair; Later: yes, ntfs-3g or edit
  - Reason: not-covered.md: Forms and variants of held cases that no image has
- **DATA: NTFS-GRD-DATA-015 (2) NTFS-GRD-DATA-016 (2-4) NTFS-GRD-DATA-017 (2-3)**: DATA: NTFS-GRD-DATA-015 (2), NTFS-GRD-DATA-016 (2-4), NTFS-GRD-DATA-017 (2-3), NTFS-GRD-DATA-018 (2-4), INV-DATA-005 (2-3)
  - Reason: not-covered.md: One image per rule (125 further breaks of 44 invariants)
- **non-resident $DATA with ValidDataLength 0 and all its clusters allocated with stale** (valid): non-resident $DATA with ValidDataLength 0 and all its clusters allocated with stale bytes
  - Reason: round 11 (r10): on no image of the set; it left the record of NTFS-VAL-DATA-004 and needs a build of its own
  - Mistake of a careless reader: a reader that returns the stale clusters instead of zeros past ValidDataLength
  - Where it comes from: ms-fsa 2.1.5.3
- **sparse not compressed $DATA with compression unit 4 on 65536-byte clusters** (valid): sparse, not compressed $DATA with compression unit 4 on 65536-byte clusters (ntfs-3g)
  - Reason: round 11 (r10): on no image of the set; it left the record of NTFS-VAL-DATA-008 and needs a build of its own
  - Mistake of a careless reader: a reader that decides compression from the compression unit field runs LZNT1 over plain data
  - Where it comes from: ntfs-3g:libntfs-3g/attrib.c:5895
- **The first run of /cases/NTFS-DATA-004/subject is 4 clusters at LCN 4096 one past the volu** (guard): The first run of /cases/NTFS-DATA-004/subject is 4 clusters at LCN 4096, one past the volume's 4095 clusters, where 16384 marker bytes are planted in the grown container.
  - Reason: r14: no program is named that leaves such a disk; until one is, it is no guard. NTFS has no checksum, so a wrong value from another driver or bad memory passes unnoticed; but a bad sector does not (the check word at its end fails) and the log covers interrupted writes. No program is named. Keep this one as the pointer past the volume, or drop?
  - Mistake of a careless reader: Reads a run outside the volume unchecked: crash, hang or foreign bytes returned as file content.
  - Old name: NTFS-GRD-DATA-015
  - Where it comes from: ntfs-3g:libntfs-3g/runlist.c:917

### EA: extended attributes ($EA, $EA_INFORMATION)

- **EA: NTFS-VAL-EA-004 (2-4)**: EA: NTFS-VAL-EA-004 (2-4)
  - Reason: not-covered.md: One image per rule (125 further breaks of 44 invariants)

### INDEX: index root, index blocks and their entries

- **`missing|ntfs-3g:libntfs-3g/reparse.c|983`: $Extend\\$Reparse:$R consistency matters only**: `missing|ntfs-3g:libntfs-3g/reparse.c|983`: $Extend\\$Reparse:$R consistency matters only to a reader that enumerates or checks through the index: checker knowledge, not a reader test; NTFS-INV-REP-002 and NTFS-VAL-INDEX-007 cover the flag and the index form.
  - Reason: left-out.md: Audit wave 1
- **Case: NTFS-VAL-INDEX-002 IDX-003; Variant not imaged: other cluster sizes; Why: one image**: Case: NTFS-VAL-INDEX-002, IDX-003; Variant not imaged: other cluster sizes; Why: one image per form; Later: yes
  - Reason: not-covered.md: Forms and variants of held cases that no image has
- **IDX: NTFS-GRD-INDEX-012 (2-6) INV-IDX-008 (2) NTFS-GRD-INDEX-010 (2-4) NTFS-GRD-INDEX-011**: IDX: NTFS-GRD-INDEX-012 (2-6), INV-IDX-008 (2), NTFS-GRD-INDEX-010 (2-4), NTFS-GRD-INDEX-011 (2-5), NTFS-DMG-INDEX-013 (2-6)
  - Reason: not-covered.md: One image per rule (125 further breaks of 44 invariants)
- **The size of the index entry header of the 1st entry of index block with VCN 0 of folder (** (guard): The size of the index entry header of the 1st entry of index block with VCN 0 of folder \\ (root) is 0.
  - Reason: r14: no program is named that leaves such a disk; until one is, it is no guard. NTFS has no checksum, so a wrong value from another driver or bad memory passes unnoticed; but a bad sector does not (the check word at its end fails) and the log covers interrupted writes. No program is named. Keep this one as the zero length of a folder block, or drop?
  - Mistake of a careless reader: Loops forever on an index entry of length 0.
  - Old name: NTFS-GRD-INDEX-012
  - Where it comes from: ntfs-3g:libntfs-3g/index.c:534

### LOG: $LogFile and its replay

- **Case: NTFS-VAL-LOG-002 to NTFS-VAL-LOG-005; Variant not imaged: log wrap checkpoint with**: Case: NTFS-VAL-LOG-002 to NTFS-VAL-LOG-005; Variant not imaged: log wrap, checkpoint with a non-empty dirty page table, page 1 newer than page 0, shrunk log, checked log, torn page; Why: `p2.ps1` job steps did not make them; a cut gave no torn page; Later: partly: field edits of the unclean images; the rest needs new job steps
  - Reason: not-covered.md: Forms and variants of held cases that no image has
- **LOG: INV-LOG-001 (2-3) NTFS-GRD-LOG-007 (2-6) NTFS-GRD-LOG-008 (2-7)**: LOG: INV-LOG-001 (2-3), NTFS-GRD-LOG-007 (2-6), NTFS-GRD-LOG-008 (2-7)
  - Reason: not-covered.md: One image per rule (125 further breaks of 44 invariants)
- **volume not dismounted cleanly whose log does not end where the normal record pages say the** (valid): volume not dismounted cleanly whose log does not end where the normal record pages say: the last records are only in the tail copy pages, not yet at their home offset in $LogFile; or the last RCRD page was being written and is torn (update sequence mismatch), so the log ends at the last sound page or its tail copy; or (not an end of the log) a record page with later sound pages after it is damaged (stale update sequence word) and no tail copy stands in for it
  - Reason: r14: nothing is lost on its disk when the log ends early: readers that replay nothing give the whole right answer. Wanted: a disk whose last renames stand only in the tail copy pages
  - Mistake of a careless reader: a reader that takes only the normal record pages ends the log early and lacks the last committed renames and the last folder
  - Old name: NTFS-VAL-LOG-005
  - Where it comes from: linux:fs/ntfs3/fslog.c:1634 last_log_lsn

### MFT: $MFT as a file, its mirror, its bitmap and system records

- **MFT: NTFS-DMG-MFT-008 (2)**: MFT: NTFS-DMG-MFT-008 (2)
  - Reason: not-covered.md: One image per rule (125 further breaks of 44 invariants)
- **user files in records 16 to 23** (valid): Ordinary user files held in $MFT records 16-23, as NT 4.0 convert leaves them from record 17 and a volume completely out of space has them
  - Reason: r14: cut from NTFS-VAL-RECORD-005, whose disk has zeros there; the mistake is another one and no disk holds the form
  - Mistake of a careless reader: a reader that takes the records below 24 for system files leaves them out
  - Where it comes from: libfsntfs:libfsntfs/libfsntfs_mft_entry.c:587 libfsntfs_mft_entry_read_header

### NAME: $FILE_NAME, name spaces, hard links; $UpCase

- **`missing|ntfs-3g:libntfs-3g/attrib.c|462`: Reader mistake (a NUL inside a name truncates**: `missing|ntfs-3g:libntfs-3g/attrib.c|462`: Reader mistake (a NUL inside a name truncates or aliases it) is tested by NTFS-GRD-NAME-018.
  - Reason: left-out.md: Audit wave 1
- **NAME: NTFS-GRD-NAME-018 (2-6)**: NAME: NTFS-GRD-NAME-018 (2-6)
  - Reason: not-covered.md: One image per rule (125 further breaks of 44 invariants)
- **UPC: NTFS-GRD-NAME-015 (2-4)**: UPC: NTFS-GRD-NAME-015 (2-4)
  - Reason: not-covered.md: One image per rule (125 further breaks of 44 invariants)

### RECORD: file record: header, fixups, flags, references

- **REC: NTFS-GRD-RECORD-011 (2-3) INV-REC-003 (2) NTFS-GRD-RECORD-012 (2-4) INV-REC-005 (2)**: REC: NTFS-GRD-RECORD-011 (2-3), INV-REC-003 (2), NTFS-GRD-RECORD-012 (2-4), INV-REC-005 (2)
  - Reason: not-covered.md: One image per rule (125 further breaks of 44 invariants)

### REPARSE: reparse points: links, junctions, tags

- **Case: NTFS-VAL-REPARSE-008; Variant not imaged: tag 0x80000023 (WSL socket); Why: ntfs-3g**: Case: NTFS-VAL-REPARSE-008; Variant not imaged: tag 0x80000023 (WSL socket); Why: ntfs-3g refuses an empty buffer with it and no allowed program makes a socket; Later: yes, field edit
  - Reason: not-covered.md: Forms and variants of held cases that no image has
- **REP: NTFS-GRD-REPARSE-009 (2-5) INV-REP-002 (2)**: REP: NTFS-GRD-REPARSE-009 (2-5), INV-REP-002 (2)
  - Reason: not-covered.md: One image per rule (125 further breaks of 44 invariants)

### SECURITY: security descriptors and $Secure

- **Case: NTFS-VAL-SECURITY-006; Variant not imaged: a descriptor with no access list; Why:**: Case: NTFS-VAL-SECURITY-006; Variant not imaged: a descriptor with no access list; Why: not written; Later: yes
  - Reason: not-covered.md: Forms and variants of held cases that no image has
- **SEC: INV-SEC-002 (2-3) NTFS-GRD-SECURITY-008 (2-5)**: SEC: INV-SEC-002 (2-3), NTFS-GRD-SECURITY-008 (2-5)
  - Reason: not-covered.md: One image per rule (125 further breaks of 44 invariants)

### VOLUME: $Volume: label, version, flags

- **Case: NTFS-VAL-VOLUME-004; Variant not imaged: other flag values; Why: one value imaged;**: Case: NTFS-VAL-VOLUME-004; Variant not imaged: other flag values; Why: one value imaged; Later: yes
  - Reason: not-covered.md: Forms and variants of held cases that no image has
- **VOL: NTFS-GRD-VOLUME-006 (2-3)**: VOL: NTFS-GRD-VOLUME-006 (2-3)
  - Reason: not-covered.md: One image per rule (125 further breaks of 44 invariants)

### WOF: WOF compressed files

- **WOF: NTFS-CHK-WOF-006 (2) NTFS-GRD-WOF-007 (2-3)**: WOF: NTFS-CHK-WOF-006 (2), NTFS-GRD-WOF-007 (2-3)
  - Reason: not-covered.md: One image per rule (125 further breaks of 44 invariants)

### Other

- **`missing|linux:fs/ntfs3/super.c|1033`: No writer omits 0x55AA and ntfs3 and ntfs-3g**: `missing|linux:fs/ntfs3/super.c|1033`: No writer omits 0x55AA, and ntfs3 and ntfs-3g accept the sector; a reader that requires it loses no real volume.
  - Reason: left-out.md: Audit wave 1
- **`missing|ntfs-3g:libntfs-3g/attrib.c|3596`: Same reader mistake as NTFS-GRD-INFO-006**: `missing|ntfs-3g:libntfs-3g/attrib.c|3596`: Same reader mistake as NTFS-GRD-INFO-006 (reads a fixed structure from a resident value too short for it); NTFS-VAL-ATTR-005 already tests the assumed $OBJECT_ID size, and no traced writer makes a value under 16 bytes.
  - Reason: left-out.md: Audit wave (targeted)
- **client restart version 0 tables in $LogFile**: A $LogFile whose client restart area has version 0 tables
  - Reason: no disk built: no tool writes the version; named in variation.tsv
  - Mistake of a careless reader: a reader that replays the log reads the tables with the wrong layout
  - Where it comes from: linux:fs/ntfs3/fslog.c:4251
- **DACL whose AclSize is larger than its header plus its AceCount ACEs the free space** (valid): DACL whose AclSize is larger than its header plus its AceCount ACEs, the free space holding a stale ACE
  - Reason: round 11 (r10): on no image of the set; it left the record of NTFS-VAL-SECURITY-005 and needs a build of its own
  - Mistake of a careless reader: a reader that walks ACEs until AclSize is used up lists the stale ACE
  - Where it comes from: ntfs-3g:include/ntfs-3g/layout.h:1725
- **file with neither a security id nor a $SECURITY_DESCRIPTOR** (valid): file with neither a security id nor a $SECURITY_DESCRIPTOR attribute
  - Reason: round 11 (r10): on no image of the set; it left the record of NTFS-VAL-SECURITY-002 and needs a build of its own
  - Mistake of a careless reader: a reader that requires a descriptor fails the file
  - Where it comes from: ntfs-3g:libntfs-3g/security.c:1933
- **file with the name-surrogate tag 0xA0000019** (valid): A file with the name-surrogate tag 0xA0000019 (IO_REPARSE_TAG_GLOBAL_REPARSE)
  - Reason: cut from NTFS-VAL-REPARSE-008: no writer here sets the tag, and Windows Server 2025 refuses the file (error 4393); the object is still on ntfs-val-lnx-reparse
  - Mistake of a careless reader: a reader that takes every name surrogate for a link shows a broken link
  - Where it comes from: ms-fscc:ms-fscc.txt
- **index block whose clusters lie in two runs** (valid): An index block of several clusters whose clusters lie in two runs of the folder's index
  - Reason: r14: cut from NTFS-VAL-INDEX-003, whose index is one run; seen on a Windows 2000 volume
  - Mistake of a careless reader: a reader that reads the block as one piece of the volume from its first cluster gets foreign bytes and loses names
  - Where it comes from: linux:fs/ntfs3/index.c:945
- **index block whose slack after the end entry holds an aligned well-formed stale** (valid): index block whose slack after the end entry holds an aligned, well-formed stale entry (field edit)
  - Reason: round 11 (r10): on no image of the set; it left the record of NTFS-VAL-INDEX-005 and needs a build of its own
  - Mistake of a careless reader: a reader that walks past the end entry lists the ghost name
  - Where it comes from: ntfs-3g:libntfs-3g/index.c
- **junction whose print name comes before the substitute name** (valid): A junction (tag 0xA0000003) whose path buffer holds the print name before the substitute name
  - Reason: cut from NTFS-VAL-REPARSE-001: no writer makes the order, and Windows Server 2025 refuses the folder (ERROR_INVALID_REPARSE_DATA); the object is still on ntfs-val-lnx-reparse
  - Mistake of a careless reader: a reader that takes the first name of the buffer gives the print name as the target
  - Where it comes from: ms-fscc:ms-fscc.txt
- **LZNT1 chunks that fill the stored clusters of a unit exactly** (valid): LZNT1 chunks that fill the stored clusters of a compression unit exactly, with no zero header after them
  - Reason: No disk has it: ntfs-3g always adds two zero bytes, so it needs an edit that is not designed
  - Mistake of a careless reader: a reader that looks for the zero header reads past the stored clusters or refuses the unit
  - Where it comes from: ntfs-3g:libntfs-3g/compress.c:466
- **LZNT1 compression unit whose first chunk header is 0 (an empty unit inside a** (valid): LZNT1 compression unit whose first chunk header is 0 (an empty unit inside a compressed attribute)
  - Reason: round 11 (r10): on no image of the set; it left the record of NTFS-VAL-COMPRESS-005 and needs a build of its own
  - Mistake of a careless reader: a reader that takes the zero header as a raw chunk fails or returns stale bytes instead of zeros
  - Where it comes from: ntfs-3g:libntfs-3g/compress.c
- **LZNT1 short chunk (under 4096 bytes of output) followed by a further chunk in the** (valid): LZNT1 short chunk (under 4096 bytes of output) followed by a further chunk in the same unit
  - Reason: round 11 (r10): on no image of the set; it left the record of NTFS-VAL-COMPRESS-005 and needs a build of its own
  - Mistake of a careless reader: a reader that does not zero-fill to the next 4096-byte boundary puts the next chunk's bytes at the wrong offset
  - Where it comes from: ntfs-3g:libntfs-3g/compress.c
- **LZNT1 unit whose last chunk is stored uncompressed with fewer than 4096 bytes** (valid): LZNT1 unit whose last chunk is stored uncompressed with fewer than 4096 bytes (header bit 15 clear, size field + 1 bytes)
  - Reason: round 11 (r10): on no image of the set; it left the record of NTFS-VAL-COMPRESS-004 and needs a build of its own
  - Mistake of a careless reader: a reader that copies 4096 bytes for a raw chunk returns bytes that are not content, or rejects the chunk
  - Where it comes from: ms-xca 2.5.1.2
- **metadata names under $Extend and in reserved records**: File names of the metadata files of 3.0 and later in $Extend and in the reserved records 12 to 15
  - Reason: no disk built: the base volumes hold the names but no case asks for the listing; named in variation.tsv
  - Mistake of a careless reader: a reader that lists the system names as user files shows $ObjId, $Quota, $Reparse and $UsnJrnl in the root
  - Where it comes from: 3.0 and later
- **non-zero security id and a leftover $SECURITY_DESCRIPTOR attribute that disagree**: A file record whose $STANDARD_INFORMATION holds a security id and which also keeps a 0x50 attribute with another descriptor
  - Reason: no disk built; named in variation.tsv
  - Mistake of a careless reader: a reader that takes the 0x50 attribute reads other permissions than the one that takes the id from $Secure
  - Where it comes from: ntfs-3g
- **reparse point whose folder index entry holds 0 at byte 60 instead of the tag (ntfs3** (valid): reparse point whose folder index entry holds 0 at byte 60 instead of the tag (ntfs3 refreshing the entry of a short or non-resident reparse value)
  - Reason: round 11 (r10): on no image of the set; it left the record of NTFS-VAL-EA-002 and needs a build of its own
  - Mistake of a careless reader: a reader that takes the tag from the index entry alone has tag 0 for a reparse point
  - Where it comes from: linux:fs/ntfs3/frecord.c:3093
- **The unclean Windows 2000 volume (restart area 0.0; Windows 2000 replays it Server 2025**: The unclean Windows 2000 volume (restart area 0.0; Windows 2000 replays it, Server 2025 does not) and the unclean NT 4.0 volume (`rules.md` section 7, SI-143). No live case or invariant needs one. Later: yes, both machines exist; it needs the user's decision.
  - Reason: not-covered.md: Left out by decision
- **volume with no change journal (never created)**: A volume whose $Extend holds no $UsnJrnl: the journal stream of the other images is absent.
  - Reason: no disk built: no case of the USN area holds the form; named in variation.tsv
  - Mistake of a careless reader: a reader that expects $Extend:$UsnJrnl on a 3.x volume fails the open or reports a damaged $Extend
  - Where it comes from: windows format, mkntfs
- **WSL AF_UNIX socket file (reparse tag 0x80000023 empty reparse** (valid): WSL AF_UNIX socket file (reparse tag 0x80000023, empty reparse data)
  - Reason: round 11 (r10): on no image of the set; it left the record of NTFS-VAL-REPARSE-008 and needs a build of its own
  - Mistake of a careless reader: a reader that shows the socket as a plain empty file
  - Where it comes from: ntfs-3g:libntfs-3g/reparse.c

## Left out

These were cases once, or say the same as another one. They stay here so that nobody adds them again.

### ATTR: attribute headers and types; object id

- **$STANDARD_INFORMATION $FILE_NAME $OBJECT_ID $INDEX_ROOT and $EA_INFORMATION attributes**: $STANDARD_INFORMATION, $FILE_NAME, $OBJECT_ID, $INDEX_ROOT and $EA_INFORMATION attributes and a $LOGGED_UTILITY_STREAM named $TXF_DATA have form code 0 (resident), and $INDEX_ALLOCATION and the $BITMAP of file record 0 ($MFT) have form code 1 (non-resident)
  - Reason: rule B-none: r4: Form code flip of $FILE_NAME; no cause writes that byte alone, and the garbage run list an honouring reader would decode is speculation (no reader seen to crash), so not clearly a pointer-outside guard. | r3: Form code flip is no guard kind (only indirectly a pointer outside) and ha
  - Mistake of a careless reader: Honours the form code of a resident-only $FILE_NAME and decodes it as non-resident: no name, garbage runs or sizes, overrun or crash.
  - Old name: NTFS-INV-ATTR-006
  - Where it comes from: linux:fs/ntfs3/inode.c:210
- **No two attributes of a file have the same type code name and lowest VCN except $FILE_NAME**: No two attributes of a file have the same type code, name and lowest VCN, except $FILE_NAME
  - Reason: rule B-none: r4: Name length set to 0 makes a second unnamed $DATA; one chosen field in a sound record, no cause leaves it, and duplicate streams are no guard kind. | r3: One chosen field makes a duplicate stream; not one of the guard kinds and no cause named.
  - Mistake of a careless reader: Takes whichever duplicate unnamed $DATA it meets first or last, or lists the stream twice: wrong content or size with no error.
  - Old name: NTFS-INV-ATTR-005
  - Where it comes from: win32:desktop-src/DevNotes/attribute-list-entry.md:123
- **The 0xFFFFFFFF end marker of the attributes of the file record of /cases/NTFS-DATA-001/sub** (guard): The 0xFFFFFFFF end marker of the attributes of the file record of /cases/NTFS-DATA-001/subject is 0 (followed by a length of 8), the used size (392) is unchanged, and behind the used size lies a well-formed resident $DATA named ghost (GHOST-BEYOND-END) followed by a second end marker.
  - Reason: r14: a guard has to be realistic (rule book, class Guard): one chosen value in a record or index block whose check words and neighbours are all right: a bad sector fails the check word, the log covers interrupted writes
  - Mistake of a careless reader: Walks on until a marker: reads remnants after the used size as attributes (extra streams) or past the buffer.
  - Old name: NTFS-GRD-ATTR-007
  - Where it comes from: win32:desktop-src/DevNotes/master-file-table.md:24
- **The attribute records of a file record are in ascending order of type code and for one**: The attribute records of a file record are in ascending order of type code and, for one type, of name
  - Reason: rule B-none: r4: One name character changed so attribute name order breaks; no cause in causes/ntfs.md leaves a single changed character in a sound record, and no hang, crash or outside read follows. | r3: Name order broken by one byte; no hang, crash or outside read, and no cause named for damage.
  - Mistake of a careless reader: A lookup that stops at the first higher type or name reports a stream that is there as missing, with no error.
  - Old name: NTFS-INV-ATTR-004
  - Where it comes from: ntfs-3g:libntfs-3g/attrib.c:2880
- **The NameOffset of the resident attribute header of DATA s1 (name length 2) of the file rec** (guard): The NameOffset of the resident attribute header of $DATA s1 (name length 2) of the file record of /cases/NTFS-ATTR-001/subject is 0xFFF8, past the end of its 48-byte attribute and of the 1024-byte record; ValueLength stays 10.
  - Reason: r14: a guard has to be realistic (rule book, class Guard): one chosen value in a record or index block whose check words and neighbours are all right: a bad sector fails the check word, the log covers interrupted writes
  - Mistake of a careless reader: Reads past the attribute unchecked: foreign bytes as name, content or runs, overrun or crash.
  - Old name: NTFS-GRD-ATTR-008
  - Where it comes from: linux:fs/ntfs3/record.c:291

### ATTRLIST: attribute list and extension records

- **Each attribute list entry names an attribute (type name lowest VCN and instance) that the**: Each attribute list entry names an attribute (type, name, lowest VCN and instance) that the referenced record holds
  - Reason: rule B-none: r4: Instance 0x7FFF in a list entry while the record still holds the attribute by type, name and VCN; causes/ntfs.md:17 covers an extension record that no longer holds the attribute or is free, not an instance mismatch, and the field is Reserved per Microsoft. | r3: Chosen instance valu
  - Mistake of a careless reader: Silently skips a list entry whose attribute the record lacks: cut or missing content without an error.
  - Old name: NTFS-INV-LIST-003
  - Where it comes from: win32:desktop-src/DevNotes/attribute-list-entry.md:28
- **Each attribute list entry's segment reference names an in-use record with the same**: Each attribute list entry's segment reference names an in-use record with the same sequence number that belongs to this file (it is the base record or its base reference names it)
  - Reason: rule 2: r4: Element 1 (stale sequence 0x7FFF only): the reference reaches the right record, so a careless reader returns the file's own data; no wrong thing seen by the user on this image. | r3: Careless reader returns the right data on this image; only a check missed. No guard kind, no cause.
  - Mistake of a careless reader: Follows an attribute list reference without comparing the sequence number.
  - Old name: NTFS-INV-LIST-001
  - Where it comes from: win32:desktop-src/DevNotes/attribute-list-entry.md:33
- **The attribute list entries are ordered by type code then name then lowest VCN and the**: The attribute list entries are ordered by type code, then name, then lowest VCN, and the pieces of a split non-resident attribute join: the first has lowest VCN 0 and each next one has lowest VCN = the previous piece's highest VCN + 1
  - Reason: rule B-none: r4: One entry length set to 64 so a walk skips the 3rd entry; a zeroed list cluster (causes/ntfs.md:29) leaves length 0, and the length stays inside the list, so no cause and no guard kind. | r3: Entry length stays inside the list; silent wrong data with no cause named.
  - Mistake of a careless reader: Appends listed pieces' runs unchecked: data shifted or taken from wrong clusters without an error.
  - Old name: NTFS-INV-LIST-005
  - Where it comes from: ntfs-3g:libntfs-3g/attrib.c:818
- **The AttributeTypeCode of the attribute list entry k of file record N (the base's file with** (guard): The AttributeTypeCode of the attribute list entry k of file record N (the base's file with a resident list; k = the entry of type 0x10, whose reference is record N) is 32.
  - Reason: r14: a guard has to be realistic (rule book, class Guard): a loop: one chosen value in a record or index block whose check words and neighbours are all right: a bad sector fails the check word, the log covers interrupted writes
  - Mistake of a careless reader: Follows the type 0x20 entry back into the same list without end: hang or stack overflow.
  - Old name: NTFS-GRD-ATTRLIST-008
  - Where it comes from: linux:fs/ntfs3/inode.c:198
- **The RecordLength of the attribute list entry k of file record N (the base's file with a re** (guard): The RecordLength of the attribute list entry k of file record N (the base's file with a resident $ATTRIBUTE_LIST; k = the first entry whose reference is not record N) is 0.
  - Reason: r14: a guard has to be realistic (rule book, class Guard): one chosen value in a record or index block whose check words and neighbours are all right: a bad sector fails the check word, the log covers interrupted writes
  - Mistake of a careless reader: Advances by the list entry length unchecked: endless loop or overrun.
  - Old name: NTFS-GRD-ATTRLIST-007
  - Where it comes from: linux:fs/ntfs3/attrlist.c:148

### BOOT: boot sector and its copy

- **The boot sector's file record size byte and index block size byte read signed (positive:** (guard): The boot sector's file record size byte and index block size byte, read signed (positive: that many clusters; negative n: 2^-n bytes), each give a power of two from 512 to 4096 bytes
  - Reason: Second zero-size guard on the boot sector; one per structure per kind, kept BOOT-001.
  - Mistake of a careless reader: Takes the record size byte unchecked: zero or huge record size, shift overflow, huge allocation or reads past buffers.
  - Same as: NTFS-GRD-BOOT-005
  - Old name: NTFS-INV-BOOT-002
  - Where it comes from: linux:fs/ntfs3/super.c:1080 ntfs_init_from_boot
- **The boot sector's total sectors is above 0 and total sectors \* bytes per sector is at**: The boot sector's total sectors is above 0 and total sectors \* bytes per sector is at most the size of the partition
  - Reason: rule B-none: r4: Total sectors 65536 on a 16 MiB image with the backup at 16 MiB-512 still saying 32767 and $Bitmap sized for 16 MiB: not the shape of a cut-off 32 MiB volume (c) nor of an interrupted ntfsresize (needs the device enlarged); runs lie inside the image so no reader reads outside. | r3:
  - Mistake of a careless reader: Accepts total sectors 0 as the volume size with no error or read-only state.
  - Old name: NTFS-INV-BOOT-004
  - Where it comes from: linux:fs/ntfs3/super.c:1176 ntfs_init_from_boot

### COMPRESS: compressed streams (LZNT1 units)

- **A back-reference in a compressed chunk does not point before the first byte that chunk**: A back-reference in a compressed chunk does not point before the first byte that chunk produces
  - Reason: rule E: r4: Back-reference bound is inside the LZNT1 codec; both real readers reject it and the reach stays inside the unit buffer. | r3: Back-reference bounds are inside the LZNT1 codec (rule E).
  - Mistake of a careless reader: Reads a back-reference before the output buffer: foreign or leaked bytes or crash.
  - Old name: NTFS-INV-LZNT-003
  - Where it comes from: ms-xca 2.5.1.4
- **A chunk header of a compressed unit has signature 3 (unless it is the 0 end header) its**: A chunk header of a compressed unit has signature 3 (unless it is the 0 end header), its size keeps the chunk inside the unit's stored clusters, and a compressed chunk does not end inside a token
  - Reason: rule E: r4: LZNT1 chunk header size is codec framing (MS-XCA); no real reader seen to crash or read outside (ntfs3 rejects, ntfs-3g bounded by the unit buffer). Would be guard length-past if a reader is seen to read past the stored clusters. | r3: LZNT1 chunk header is inside the compression codec (
  - Mistake of a careless reader: Follows an LZNT1 chunk size past the input buffer: crash or garbage.
  - Old name: NTFS-INV-LZNT-002
  - Where it comes from: ms-xca 2.5.1.2
- **A compressed attribute's compression unit field is 4**: A compressed attribute's compression unit field is 4
  - Reason: rule B-none: r4: Compression unit 5 (32 clusters) on this element: readers refuse (EOPNOTSUPP/EIO) or read wrong bytes; no cause writes the field, not a version/type/feature for check, and the overflow guard is the 2^64 element, not this image. | r3: Unit 32 clusters gives wrong bytes, no hang or cr
  - Mistake of a careless reader: Honours compression unit 5 unchecked: takes two units as one and returns wrong bytes.
  - Old name: NTFS-INV-LZNT-005
  - Where it comes from: ntfs-3g:libntfs-3g/attrib.c:545
- **A compressed chunk expands to at most 4096 bytes**: A compressed chunk expands to at most 4096 bytes
  - Reason: rule E: r4: Over-long chunk expansion is inside the LZNT1 codec; ntfs3 shifts data but no reader seen to hang or crash. | r3: Chunk expansion is inside the LZNT1 codec (rule E).
  - Mistake of a careless reader: Writes past the chunk or unit buffer when a chunk expands beyond 4096: crash or shifted data.
  - Old name: NTFS-INV-LZNT-004
  - Where it comes from: linux:fs/ntfs3/lznt.c:240
- **Within one compression unit of a compressed attribute no data run follows a hole**: Within one compression unit of a compressed attribute no data run follows a hole
  - Reason: rule B-none: r4: Run list, TotalAllocated and layout written by hand; no cause leaves it, and readers disagreeing on content without a cause stays out per section B. | r3: Run layout chosen by hand; no guard kind, no cause.
  - Mistake of a careless reader: Joins the clusters or takes the unit as raw when a data run follows a hole in a unit: silent wrong bytes.
  - Old name: NTFS-INV-LZNT-006
  - Where it comes from: ntfs-3g:libntfs-3g/compress.c:737

### DATA: data streams: runs, sizes, holes, named and encrypted streams; USN journal

- **Past form: hole stored as a run with an offset field that comes to cluster -1 not as an**: Past form: hole stored as a run with an offset field that comes to cluster -1, not as an omitted offset: the first run of $BadClus:$Bad on NTFS 1.2 (NT 4.0), also met on a 3.x volume
  - Reason: no disk was ever built (catalog hypothesis); candidate list
  - Mistake of a careless reader: Past form: hole stored as a run with an offset field that comes to cluster -1, not as an omitted offset: the first run of $BadClus:$Bad on NTFS 1.2 (NT 4.0), also met on a 3.x volume
  - Old name: NTFS-DATA-010
  - Where it comes from: sleuthkit:tsk/fs/ntfs.c:735 ntfs_make_data_run
- **The FileSize of DATA unnamed of the file record of /cases/NTFS-DATA-004/subject is 20480** (guard): The FileSize of $DATA, unnamed, of the file record of /cases/NTFS-DATA-004/subject is 20480, above its AllocatedLength of 16384 (ValidDataLength stays 16384).
  - Reason: r14: a guard has to be realistic (rule book, class Guard): one chosen value in a record or index block whose check words and neighbours are all right: a bad sector fails the check word, the log covers interrupted writes
  - Mistake of a careless reader: Reads past the allocation or returns a wrong length when FileSize exceeds AllocatedLength.
  - Old name: NTFS-GRD-DATA-018
  - Where it comes from: linux:fs/ntfs3/record.c:346
- **The HighestVcn of DATA unnamed of the file record of /cases/NTFS-DATA-004/subject is 1 a** (guard): The HighestVcn of $DATA, unnamed, of the file record of /cases/NTFS-DATA-004/subject is 1 and its only run is 2 clusters, so runs and HighestVcn cover 2 clusters while AllocatedLength and FileSize say 4 (16384 bytes).
  - Reason: r14: a guard has to be realistic (rule book, class Guard): one chosen value in a record or index block whose check words and neighbours are all right: a bad sector fails the check word, the log covers interrupted writes
  - Mistake of a careless reader: Silently returns a short file when runs and HighestVcn cover fewer clusters than AllocatedLength and FileSize.
  - Old name: NTFS-GRD-DATA-017
  - Where it comes from: ntfs-3g:libntfs-3g/runlist.c:944
- **The run list of /cases/NTFS-DATA-004/subject has three runs whose LCN deltas add up past 2** (guard): The run list of /cases/NTFS-DATA-004/subject has three runs whose LCN deltas add up past 2^63 and wrap back to LCN 2561, the file's own place: the first run starts at LCN 2^63-1, the second adds 2^63-1 again (the sum wraps to -2), the third adds 2563.
  - Reason: r14: a guard has to be realistic (rule book, class Guard): one chosen value in a record or index block whose check words and neighbours are all right: a bad sector fails the check word, the log covers interrupted writes; the numbers are chosen to wrap back to the right place
  - Mistake of a careless reader: Adds the LCN deltas without an overflow check: the wrapped sum lands on the file's real clusters, so a reader that never looks at the running value of the first two runs returns the content of a file whose run list is broken.
  - Old name: NTFS-GRD-DATA-019
  - Where it comes from: ntfs-3g:libntfs-3g/runlist.c:917
- **The run list of DATA unnamed of the file record of /cases/NTFS-DATA-004/subject is 21 02** (guard): The run list of $DATA, unnamed, of the file record of /cases/NTFS-DATA-004/subject is 21 02 01 0A 21 02 02 00: two runs of 2 clusters (LCN 2561 and 2563) that fill the 8-byte mapping pairs area, so no 0 terminator lies inside the attribute.
  - Reason: r14: a guard has to be realistic (rule book, class Guard): one chosen value in a record or index block whose check words and neighbours are all right: a bad sector fails the check word, the log covers interrupted writes
  - Mistake of a careless reader: Decodes runs past the end of the attribute: crash or garbage clusters.
  - Old name: NTFS-GRD-DATA-016
  - Where it comes from: ntfs-3g:libntfs-3g/runlist.c:937
- **The unnamed $DATA of $Bitmap (record 6) has a size that is a multiple of 8 bytes and**: The unnamed $DATA of $Bitmap (record 6) has a size that is a multiple of 8 bytes and holds at least one bit for every cluster of the volume, the bit of every cluster in a non-sparse run is set, and the bits from the cluster count to the end of $Bitmap's data are set
  - Reason: rule 1: r5: $Bitmap is a free map only writers and free counts use; reading T is unaffected, and Windows outcomes are unobserved. | $Bitmap is a free map only writers and free-space counts use; reading T is unaffected.
  - Mistake of a careless reader: Trusts $Bitmap to cover the volume: reads past its end or reports clusters in use as free.
  - Old name: NTFS-INV-DATA-005
  - Where it comes from: linux:fs/ntfs3/super.c:1538-1539

### INDEX: index root, index blocks and their entries

- **A $I30 entry's key matches a $FILE_NAME attribute of the record the entry refers to in**: A $I30 entry's key matches a $FILE_NAME attribute of the record the entry refers to, in name and parent reference
  - Reason: rule B-none: r4: The root's own entry has a key naming the sibling folder as parent; a half-done move (causes/ntfs.md:14) would leave the mismatched key in the new folder's index, not in the root's, so this image lacks the shape of any listed cause. Rebuilding it as an interrupted move would be dama
  - Mistake of a careless reader: Builds the path from the index key's parent, so a file listed in the root is reported under another folder.
  - Old name: NTFS-INV-IDX-007
  - Where it comes from: linux:fs/ntfs3/dir.c:346
- **index block 1 holds the 4096 stored bytes of index block 0 (byte 3706880)** (damage): index block 1 holds the 4096 stored bytes of index block 0 (byte 3706880)
  - Reason: r14: a misplaced folder block under check words that fit: the log keeps an interrupted write from leaving it, and no program is named that writes it
  - Mistake of a careless reader: Lists the names of one leaf twice and none of the other's, without an error, when a block holds another block's bytes.
  - Old name: NTFS-DMG-INDEX-014
  - Where it comes from: ntfs-3g:libntfs-3g/index.c:467
- **The index_block_size of the index root header of folder (root) is 0.** (guard): The index_block_size of the index root header of folder \\ (root) is 0.
  - Reason: r14: a guard has to be realistic (rule book, class Guard): one chosen value in a record or index block whose check words and neighbours are all right: a bad sector fails the check word, the log covers interrupted writes
  - Mistake of a careless reader: Divides by the index block size or reads 0-byte blocks: exception or empty folder listing.
  - Old name: NTFS-GRD-INDEX-010
  - Where it comes from: linux:fs/ntfs3/index.c:924
- **The names in each $I30 node ascend in the collation order of the volume's $UpCase table**: The names in each $I30 node ascend in the collation order of the volume's $UpCase table (names equal after upcasing ordered by their code units), and every name under an entry's child VCN sorts before that entry's name and after the name of the entry before it
  - Reason: rule B-none: r4: Two adjacent entries swapped inside a leaf with fixups re-applied; a torn block (causes/ntfs.md:10) fails the update sequence and a zeroed $UpCase cluster (:30) leaves the index bytes intact, so neither has this shape. | r3: Order broken; no guard kind and no cause named.
  - Mistake of a careless reader: Trusts the name order for lookup, so a name the listing shows is silently reported as not found.
  - Old name: NTFS-INV-IDX-008
  - Where it comes from: linux:fs/ntfs3/index.c:797
- **The subnode VCN of the index entry subnode VCN of the 1st entry of index block with VCN A** (guard): The subnode VCN of the index entry subnode VCN of the 1st entry of index block with VCN A of the base's large folder, A = child VCN of the 1st entry of its index root is copy of the subnode VCN of the 1st entry of the index root of the same folder bytes 0..7.
  - Reason: r14: a guard has to be realistic (rule book, class Guard): a loop: one chosen value in a record or index block whose check words and neighbours are all right: a bad sector fails the check word, the log covers interrupted writes
  - Mistake of a careless reader: A descent or recursive tree walk returns to the same node forever: hang or stack overflow.
  - Old name: NTFS-GRD-INDEX-015
  - Where it comes from: ntfs-3g:libntfs-3g/dir.c:1358
- **The used of the index node header of index block with VCN 0 of folder (root) is 65536.** (guard): The used of the index node header of index block with VCN 0 of folder \\ (root) is 65536.
  - Reason: r14: a guard has to be realistic (rule book, class Guard): one chosen value in a record or index block whose check words and neighbours are all right: a bad sector fails the check word, the log covers interrupted writes
  - Mistake of a careless reader: Copies or slices used bytes of the node beyond the block: exception, crash or garbage names.
  - Old name: NTFS-GRD-INDEX-011
  - Where it comes from: linux:fs/ntfs3/index.c:622

### INFO: $STANDARD_INFORMATION: times and attribute bits

- **An in-use base file record holds a $STANDARD_INFORMATION attribute**: An in-use base file record holds a $STANDARD_INFORMATION attribute
  - Reason: rule B-none: r4: $STANDARD_INFORMATION cut out and the rest moved down with fixups recomputed: a hand-made record no cause leaves; both real readers refuse cleanly and a missing attribute is no guard kind. | r3: Missing attribute is no guard kind and no cause is named.
  - Mistake of a careless reader: Dereferences the absent $STANDARD_INFORMATION and crashes or fails the whole folder, or reports 1601 times as the file's.
  - Old name: NTFS-INV-INFO-002
  - Where it comes from: linux:fs/ntfs3/inode.c:418 ntfs_read_mft
- **The value length of the resident attribute header of attribute STANDARD_INFORMATION unnam** (guard): The value length of the resident attribute header of attribute $STANDARD_INFORMATION, unnamed, of file record N (/small.bin) is 8; the value offset of the resident attribute header of attribute $STANDARD_INFORMATION, unnamed, of file record N (/small.bin) is 64.
  - Reason: r14: a guard has to be realistic (rule book, class Guard): one chosen value in a record or index block whose check words and neighbours are all right: a bad sector fails the check word, the log covers interrupted writes
  - Mistake of a careless reader: Reads times and flags past a short $STANDARD_INFORMATION value: garbage times or out-of-bounds read.
  - Old name: NTFS-GRD-INFO-006
  - Where it comes from: linux:fs/ntfs3/inode.c:171 ntfs_read_mft

### LOG: $LogFile and its replay

- **A $LogFile that is not wholly filled with 0xFF has at least one sound restart page (at**: A $LogFile that is not wholly filled with 0xFF has at least one sound restart page (at byte 0 or at one system page size): signature RSTR or CHKD, system and log page sizes powers of two of 512 or more and equal to each other, version 1.1 or 2.0, restart-area offset 8-aligned, past the update sequence array and inside the page, a chkdsk LSN of 0 on a page signed RSTR, and fixups that match (a CHKD page may have no array)
  - Reason: rule B-none: r4: BAAD on both restart pages: causes/ntfs.md:11 and :32 leave one page torn or zeroed with the other sound; both bad needs two independent damages; a restart-page signature is not the format's magic for check. | r3: Restart page signature is not the format's magic (check magic is one
  - Mistake of a careless reader: Ignores an unusable log and silently shows the pre-replay tree.
  - Old name: NTFS-INV-LOG-001
  - Where it comes from: linux:fs/ntfs3/fslog.c:435 is_rst_page_hdr_valid
- **The client array offset of the restart area of both restart pages of LogFile is 0xFFF8 (65** (guard): The client array offset of the restart area of both restart pages of $LogFile is 0xFFF8 (65528), past the end of the 4096-byte page.
  - Reason: r14: a guard has to be realistic (rule book, class Guard): log pages have check words, and there are two restart pages, both changed
  - Mistake of a careless reader: Follows restart area offsets unchecked: reads outside the page, crashes or loops.
  - Old name: NTFS-GRD-LOG-007
  - Where it comes from: linux:fs/ntfs3/fslog.c:484 is_rst_area_valid
- **The redo_off of the NTFS log record header of the first update record after the last check** (guard): The redo_off of the NTFS log record header of the first update record after the last checkpoint that has lcns_follow not 0 and redo_len not 0 and that redo applies, in $LogFile is 0xFFF8.
  - Reason: r14: a guard has to be realistic (rule book, class Guard): log pages have check words: garbage ends the log
  - Mistake of a careless reader: Applies a log record unchecked: takes redo data from outside the record, crashes or shows a corrupted file.
  - Old name: NTFS-GRD-LOG-008
  - Where it comes from: linux:fs/ntfs3/fslog.c:707 check_log_rec

### MFT: $MFT as a file, its mirror, its bitmap and system records

- **record 15 copied to record 2076 record 15 flags 0 the list entry names 2076** (guard): record 15 copied to record 2076, record 15 flags 0, the list entry names 2076
  - Reason: r14: a guard has to be realistic (rule book, class Guard): a loop: one chosen value in a record or index block whose check words and neighbours are all right: a bad sector fails the check word, the log covers interrupted writes
  - Mistake of a careless reader: Recurses or loops while mapping $MFT: hang or stack overflow at mount.
  - Old name: NTFS-GRD-MFT-009
  - Where it comes from: ntfs-3g:libntfs-3g/volume.c:349 ntfs_mft_load

### NAME: $FILE_NAME, name spaces, hard links; $UpCase

- **The data size of the non-resident attribute header of attribute 0x80 unnamed of file rec** (guard): The data size of the non-resident attribute header of attribute 0x80, unnamed, of file record 10 is 512; the initialized size of the non-resident attribute header of attribute 0x80, unnamed, of file record 10 is 512.
  - Reason: r14: a guard has to be realistic (rule book, class Guard): one chosen value in a record or index block whose check words and neighbours are all right: a bad sector fails the check word, the log covers interrupted writes
  - Mistake of a careless reader: Indexes past a short $UpCase table (crash), or folds names wrongly and reports an existing file as not found.
  - Old name: NTFS-GRD-NAME-015
  - Where it comes from: linux:fs/ntfs3/super.c:1679
- **The file colonx of folder /cases/NTFS-NAME-005 is named colon/x unit 5 of its name** (valid): The file colon:x of folder /cases/NTFS-NAME-005 is named colon/x: unit 5 of its name is 0x002F in both the index entry of the folder and the $FILE_NAME attribute of its file record.
  - Reason: round 11 (NOTE-11j 4): a slash is not legal in a name, so the form is a guard; its disk became the disk of NTFS-GRD-NAME-018
  - Mistake of a careless reader: Splits the stored name at the slash: lists no such entry, a folder colon holding a file x, or an entry that cannot be found again by the name it lists.
  - Same as: NTFS-GRD-NAME-018
  - Old name: NTFS-VAL-NAME-016
  - Where it comes from: ms-fscc:ms-fscc.txt:735
- **The index entry inside (the build's i.txt) of the index root of folder /cases/NTFS-NAME-01** (guard): The index entry inside (the build's i.txt) of the index root of folder /cases/NTFS-NAME-010/subject (the build's d1) refers to that folder itself: its file reference is the one of the folder's own entry in its parent, and its key's file attributes are 0x10000000 (a folder), so a walk enters the folder again.
  - Reason: r14: a guard has to be realistic (rule book, class Guard): a folder that holds itself: one chosen value in a record or index block whose check words and neighbours are all right: a bad sector fails the check word, the log covers interrupted writes; old references carry a use count that no longer fits
  - Mistake of a careless reader: A recursive walk lists /cases/NTFS-NAME-010/subject/inside/inside/... without end.
  - Old name: NTFS-GRD-NAME-013
  - Where it comes from: ntfs-3g:libntfs-3g/dir.c:985

### RECORD: file record: header, fixups, flags, references

- **A file record that a directory entry or an attribute list entry references carries the**: A file record that a directory entry or an attribute list entry references carries the signature FILE
  - Reason: rule B-none: r4: Only the 4-byte FILE signature zeroed (element 0); a zeroed stride (causes/ntfs.md:26) takes 512 bytes, and the careless reader returns the right 100 bytes, so no cause and no user-visible mistake. | r3: Careless reader returns the right 100 bytes; sub-structure signature is not the
  - Mistake of a careless reader: Does not check the FILE signature and parses the record anyway.
  - Old name: NTFS-INV-REC-003
  - Where it comes from: win32:desktop-src/DevNotes/file-record-segment-header.md:28
- **A file reference that is followed names a record that is in use and whose sequence number**: A file reference that is followed names a record that is in use and whose sequence number equals the reference's
  - Reason: rule B-none: r4: Sequence set to 32767 with in-use flag set and the same file's content; an interrupted delete or reuse (causes/ntfs.md:12-14) leaves a freed record or another file's content, not this shape, and the careless reader returns the right data. | r3: Careless reader returns the right data
  - Mistake of a careless reader: Ignores the sequence number and in-use flag and returns a deleted file's content.
  - Old name: NTFS-INV-REC-005
  - Where it comes from: win32:desktop-src/DevNotes/file-record-segment-header.md:30
- **The link count at offset 18 of an in-use base file record equals the number of $FILE_NAME**: The link count at offset 18 of an in-use base file record equals the number of $FILE_NAME attributes of the file, a DOS name and names held in extension records included
  - Reason: rule B-none: r5: Windows and chkdsk outcomes are unobserved; no observation shows the program giving a link count of 0 a meaning. | r4: Link count 0 with the entry and $FILE_NAME present; no listed cause leaves it (an interrupted ntfs-3g delete removes the entry before the count) and it is no guard
  - Mistake of a careless reader: Trusts the header link count 0 and drops a named file or reports 0 links.
  - Old name: NTFS-INV-REC-008
  - Where it comes from: linux:fs/ntfs/inode.c:616-618
- **The record number stored in an in-use file record of the 3.1 layout equals the record's**: The record number stored in an in-use file record of the 3.1 layout equals the record's position in $MFT
  - Reason: rule B-none: r4: Stored record number changed alone; no cause writes that field alone, no reader checks it, and a careless reader returns the right data. | r3: Careless reader returns the right data and no reader checks it; no cause.
  - Mistake of a careless reader: Does not compare the stored record number: a misplaced record is returned as this file.
  - Old name: NTFS-INV-REC-006
  - Where it comes from: ntfs-3g:libntfs-3g/mft.c:435
- **The SegmentNumberLowPart of the index entry header of the 1st entry of the index root of f** (guard): The SegmentNumberLowPart of the index entry header of the 1st entry of the index root of folder dir is 1048576.
  - Reason: r14: a guard has to be realistic (rule book, class Guard): one chosen value in a record or index block whose check words and neighbours are all right: a bad sector fails the check word, the log covers interrupted writes; old references carry a use count that no longer fits
  - Mistake of a careless reader: Computes the place of a referenced record without a bound check: foreign bytes, exception or crash.
  - Old name: NTFS-GRD-RECORD-013
  - Where it comes from: win32:desktop-src/DevNotes/mft-segment-reference.md:28
- **The UpdateSequenceArraySize of the multi sector header of file record N (the base's 400-by** (guard): The UpdateSequenceArraySize of the multi sector header of file record N (the base's 400-byte file) is 5.
  - Reason: r14: a guard has to be realistic (rule book, class Guard): one chosen value in a record or index block whose check words and neighbours are all right: a bad sector fails the check word, the log covers interrupted writes
  - Mistake of a careless reader: Applies the fixup unchecked: restores words outside the record, crash or corrupted content.
  - Old name: NTFS-GRD-RECORD-011
  - Where it comes from: win32:desktop-src/DevNotes/multi-sector-header.md:29
- **The used size of the file record header of file record N (the base's small.bin) is 2048.** (guard): The used size of the file record header of file record N (the base's small.bin) is 2048.
  - Reason: r14: a guard has to be realistic (rule book, class Guard): one chosen value in a record or index block whose check words and neighbours are all right: a bad sector fails the check word, the log covers interrupted writes
  - Mistake of a careless reader: Trusts the used size and walks past the record buffer.
  - Old name: NTFS-GRD-RECORD-012
  - Where it comes from: linux:fs/ntfs3/record.c:175

### REPARSE: reparse points: links, junctions, tags

- **Data Deduplication file: reparse tag 0x80000013 unnamed stream sparse content in the** (valid): Data Deduplication file: reparse tag 0x80000013, unnamed stream sparse, content in the chunk store (one case)
  - Reason: Same sentence as NTFS-VAL-REPARSE-005 (reparse file whose unnamed stream is sparse and content lies elsewhere: returns zeros of the file size with no error or mark); only the reparse tag differs (0x80000013 for the cloud tags)
  - Mistake of a careless reader: a reader that takes the sparse unnamed stream as content returns 131072 zeros with no error
  - Same as: NTFS-VAL-REPARSE-005
  - Old name: NTFS-DATA-008
  - Where it comes from: ms-fscc:ms-fscc.txt:519 IO_REPARSE_TAG_DEDUP
- **The reparse-point flag 0x400 is set in the file attributes of $STANDARD_INFORMATION**: The reparse-point flag 0x400 is set in the file attributes of $STANDARD_INFORMATION exactly when the file has a $REPARSE_POINT attribute
  - Reason: rule B-none: r5: Windows and chkdsk outcomes are unobserved; no observation shows Windows reading the flag without the attribute in a defined way. | r4: Reparse flag set in $STANDARD_INFORMATION without a $REPARSE_POINT (element 0); flag and attribute share one record write, no listed cause leaves t
  - Mistake of a careless reader: Trusts the reparse flag and reports an ordinary file as a broken link.
  - Old name: NTFS-INV-REP-002
  - Where it comes from: ms-fscc:ms-fscc.txt:4281 File Attributes
- **The ReparseDataLength of the mount point reparse buffer of file record 73 (/cases/NTFS-REP** (guard): The ReparseDataLength of the mount point reparse buffer of file record 73 (/cases/NTFS-REP-001/j2, a 118-byte value) is 4096.
  - Reason: r14: a guard has to be realistic (rule book, class Guard): one chosen value in a record or index block whose check words and neighbours are all right: a bad sector fails the check word, the log covers interrupted writes; the drivers check the length when it is set
  - Mistake of a careless reader: Trusts the reparse data length: reads out of bounds or returns a target padded with stale bytes.
  - Old name: NTFS-GRD-REPARSE-009
  - Where it comes from: ntfs-3g:libntfs-3g/reparse.c:494 valid_reparse_data

### SECURITY: security descriptors and $Secure

- **A non-zero security id in $STANDARD_INFORMATION has an entry in $Secure:$SII**: A non-zero security id in $STANDARD_INFORMATION has an entry in $Secure:$SII
  - Reason: rule B-none: r4: Security id set to 0x7FFF by hand; a lost $SII block would drop entries, not change the id in $STANDARD_INFORMATION, so the image lacks any cause's shape; no guard kind. | r3: Chosen id; no guard kind, no cause.
  - Mistake of a careless reader: Takes the nearest $SII entry for a missing security id and reports another file's ACL.
  - Old name: NTFS-INV-SEC-001
  - Where it comes from: linux:fs/ntfs3/fsntfs.c:2021 ntfs_get_security_by_id
- **descriptors with a null or an empty DACL** (valid): descriptors with a null or an empty DACL
  - Reason: r11 judges (both): null and empty DACL are different stored bytes; a reader that hands the descriptor on as bytes shows them right, and a parsing mistake is no case here
  - Mistake of a careless reader: a reader that treats a null DACL (everyone) like an empty one (no one) or like no DACL
  - Old name: NTFS-SEC-006
  - Where it comes from: ms-dtyp 2.4.6
- **descriptors with object callback label and resource ACEs** (valid): descriptors with object callback label and resource ACEs
  - Reason: r11 judges (both): a parsing mistake that a reader which hands the bytes on never makes; no reader mistake shows
  - Mistake of a careless reader: a reader that parses ACEs reads the wrong trustee or loses an ACE of an unusual layout
  - Old name: NTFS-SEC-007
  - Where it comes from: ms-dtyp 2.4.4
- **The 20-byte header of an $SDS entry equals the data of the $SII entry that points to it**: The 20-byte header of an $SDS entry equals the data of the $SII entry that points to it, and its size is at least 20 and keeps the entry inside the stream, and the hash in an $SDS entry header (both copies), in its $SII entry data and in its $SDH key and data is the hash of the descriptor bytes (h = word + rol32(h, 3) over the whole 32-bit words)
  - Reason: rule B-none: r4: $SII offset pointed at another $SDS entry (element 0) by hand; causes/ntfs.md:31 and :49 concern a lost or differing $SDS block, not a changed $SII offset; the offset stays inside the stream. | r3: Chosen offset within the stream; no guard kind, no cause.
  - Mistake of a careless reader: Follows an $SII offset to another $SDS entry without comparing headers and returns another file's descriptor.
  - Old name: NTFS-INV-SEC-002
  - Where it comes from: linux:fs/ntfs3/fsntfs.c:2055 ntfs_get_security_by_id
- **The AceSize of the ACE header the 1st ACE of the ACL at the DACL offset of security descri** (guard): The AceSize of the ACE header the 1st ACE of the ACL at the DACL offset of security descriptor of file record N (the second file) is 0.
  - Reason: r14: a guard has to be realistic (rule book, class Guard): one chosen value in a record or index block whose check words and neighbours are all right: a bad sector fails the check word, the log covers interrupted writes
  - Mistake of a careless reader: A reader that parses the ACEs of the file's own $SECURITY_DESCRIPTOR never advances past the 1st ACE of size 0: it reports that ACE 100 times in place of 100 different ones, or loops.
  - Old name: NTFS-GRD-SECURITY-008
  - Where it comes from: linux:fs/ntfs3/fsntfs.c:1815 is_sd_valid

### VOLUME: $Volume: label, version, flags

- **$Volume (file record 3) holds a resident $VOLUME_INFORMATION attribute with a value of at**: $Volume (file record 3) holds a resident $VOLUME_INFORMATION attribute with a value of at least 12 bytes
  - Reason: rule B-none: r4: $VOLUME_INFORMATION removed from record 3 and its mirror with the record rewritten: a hand-made record no cause leaves; both real readers refuse cleanly and a missing attribute is no guard kind. | r3: Missing attribute is no guard kind and no cause named.
  - Mistake of a careless reader: Dereferences a missing $VOLUME_INFORMATION: crash or wrong version assumed.
  - Old name: NTFS-INV-VOL-001
  - Where it comes from: linux:fs/ntfs3/super.c:1396 ntfs_fill_super
- **The value length of the VOLUME_NAME attribute (a 256-byte label) of file record 3 (Volume)** (guard): The value length of the $VOLUME_NAME attribute (a 256-byte label) of file record 3 ($Volume) and of its copy in $MFTMirr is 0xFFFE (65534).
  - Reason: r14: a guard has to be realistic (rule book, class Guard): one chosen value in a record or index block whose check words and neighbours are all right: a bad sector fails the check word, the log covers interrupted writes
  - Mistake of a careless reader: Copies an unchecked label length: overrun or garbage label.
  - Old name: NTFS-GRD-VOLUME-006
  - Where it comes from: ntfs-3g:libntfs-3g/volume.c:1218 ntfs_device_mount
