# udf catalog

## Format

UDF, the OSTA Universal Disk Format, revisions 1.02, 1.50, 2.00, 2.01, 2.50 and 2.60, with the ECMA-167 volume and file structures
beneath it (NSR02 and NSR03). One catalog: sparable partitions and sparing tables, virtual partitions and the VAT (write-once
media), metadata partitions and the volume recognition sequence are in. An ISO 9660 bridge's own structures are out (another
catalog); only their coexistence with UDF is in. The authority is the Linux `fs/udf` driver (`linux` in `sources.json`); udftools
supplies the writers (mkudffs, wrudf, cdrwtool, udflabel) and the checker, `udfinfo`. ECMA-167 and the OSTA specifications are the
format documents: where they or another system differ from Linux, `expected` follows Linux and the difference is in `notes`. Each
case in `cases.jsonl` is one on-disk form a reader must handle; each invariant in `invariants.jsonl` is one rule every valid volume
obeys, with the edit that breaks it.

## Current as of

Linux v7.3, udftools 2.3, the NetBSD netbsd-10 branch at 867ccd5d, cdrkit 1.1.11, ECMA-167 3rd edition (the 2nd for NSR02),
OSTA UDF 2.60 (with 1.02 to 2.50 read for what differs), run of 2026-12-22. Accepted after five audit waves and the check of the
standards. Windows and macOS are in from documentation only.

The IDs are permanent, gaps included: images hold them as folder names, so this catalog is never renumbered. The IDs in `reduced.tsv` are
never given again.

## State

`rules.md` version 1.2 is in force.

- **Reduction (2026-12-27):** 316 cases on which no reader goes wrong alone, or that another case shows as well, were taken out, with the 88 disks
  that held nothing else. `reduced.tsv` names each with its reason and the record that holds the behaviour; git history has the records.
  Six are now variants of another case and two are rules. Folders on the disks and entries of stored tallies can still have an old ID, so
  `case-rules.tsv` keeps the rules of the old IDs that a tally names.
- **Cases:** 400 records, 340 live: `hypothesis` 192, `reader-only` 148 (no writer creates the form by itself).
  Confidence: `sourced` 266, `hypothesis` 74. Retired 60: duplicate 43, out-of-scope 7, wrong 6, moved-to-invariant 4.
  - Reader: reads-as-valid 254, read-only-only 52, refuses 11, error-on-access 9, warn-continue 8, hangs 3, uses-redundant-copy 3.
    Checker: no-change 298, report-only 32, abort 8, unobserved 2.
- **Build routes of live cases:** 458: field edit 261, mkudffs 98, linux 70, makefs udf 15, genisoimage 5, newfs_udf 4, wrudf 3, netbsd 2.
  176 cases have no writer route.
- **Invariants:** 657 records, 237 live, one break per failure a reader can tell apart (275 breaks). Confidence: `sourced` 187,
  `hypothesis` 50. Retired 420: moved-to-case 172, out-of-scope 148, duplicate 100. On the user's decision 136 rules and 76 breaks that
  tested the same failure twice, or none a reader sees, were taken out; `pruned.tsv` names each with its reason, and
  the four rules retired after Phase 2: no image could show them, or another record holds the state.
  - By `area`: partition 71, volume 51, file 38, ea 35, directory 24, space 15, tag 2, spec 1.
  - Reader actions (entries): not-detected 156, refuses 64, error-on-access 49, uses-redundant-copy 21, warn-continue 10,
    read-only-only 8, hangs 5, crashes 1.
  - Checker actions (`udfinfo`): not-detected 159, report-only 91, abort 5. It reads the volume structures and no file entry.
- **Variation:** 780 rows over 14 objects.
- **Map:** 6757 anchor keys (2883 on-disk, 3874 from checks and rules), each mapped to a record or not relevant with a reason.
- **Ledger:** 88 change points: 55 need an older writer, 17 an option of today's tools, 1 today's driver, 15 leave the bytes alike.
- **Built and run in Phase 1** (Linux 7.3, udfinfo 2.3; `tools/corpus/udf/buildcheck/`): of the 740 routes tried, 729 were made and
  11 cannot be made on the build machine; the files keep those of the cases that stayed. Not tried: every route that needs a NetBSD writer, routes added later, and the live cases
  with no row in `results.tsv` (most of them `new` in `phase2-changes.tsv`).
  - Reading the results: `cases-results.tsv` has the word one route's run gave; the record has the word for the form. They differ
    where a log line is a routine notice (`No VRS found` at the smaller block sizes) or where one route's medium, not the form, lets
    Linux mount it only read-only. In `breaks-results.tsv`, `not-detected` against `other-result` is a break that Linux reads without
    an error and with other content; the record's `depends_on` says what changes.
- **Audit:** every slice of the sources was attacked at least once, the text of ECMA-167 (parts 1 to 4) and UDF 1.02 to 2.60
  included. A judge ruled on each finding; a second judge, blind, agreed on all 26 drawn. The first wave's twin auditors put the
  findings it missed at about 7. Every confirmed finding is fixed.

  | Wave | Auditors | Confirmed (major) | Aim |
  |---|---|---|---|
  | 1 | 14 | 67 (59) | whole catalog |
  | 2 | 12 | 22 (13) | whole catalog |
  | 3 | 38 | 50 (44) | every remaining slice |
  | 4 | 36 | 45 (22) | the standards |
  | 5 | 11 | 1 (1) | second pass over the 11 slices where wave 3 found most |

- **Blind gap review (2026-12-24):** 37 workers who had not seen the catalog read 70,174 lines (the readers of Linux, NetBSD and udftools, and
  the layout chapters of ECMA-167 and UDF) and listed what a reader must get right: 2,877 needs with a quote that holds. 1,755 were
  held by a record at once, 34 ruled out, 13 no need; the rest, with 11 that a second matcher took back, made 444 groups. Judges found
  13 major gaps (six forms with no disk, seven whose disk was too narrow) and 62 minor ones; the other groups are held, ruled out or no fault.
  - The 13 major ones are built: UDF-AD-132, UDF-AD-133, UDF-BLOCK-322, UDF-FID-276 to -278, UDF-META-031, UDF-REV-271,
    UDF-SPARING-036, UDF-SPARING-037, UDF-VAT-301, UDF-INV-AD-028 and UDF-INV-PMAP-054. Ten of them were named by two workers or more, three by one only.
  - On UDF-META-031 Linux 7.3 is the wrong reader: it reads an extent that crosses two extents of the metadata file from the wrong place behind
    the first one (`udf_try_read_meta`), and lists other names without an error.
  - The 62 minor ones are settled: 58 built, most on disks the set had, with 19 new records, and 4 closed with a reason in `not-covered.md`.
    The set grew from 521 to 528 images.
- **Disks that show their case (2026-12-25):** three disks are built again (two of them for UDF-META-009 and UDF-INV-VDS-019) and eight are new, one each for UDF-FSD-013, UDF-AD-003,
  UDF-ICB-002, UDF-META-007 and UDF-META-009, and three for UDF-SPARING-002, since the old ones held a form on which a wrong reader gives the
  right answer. No Windows-written sparable volume is in the set. The set had 537 images then; it has 449 since the reduction.
  - Each case has one right answer (SI-127). Linux differs from it, and is wrong, on a sparing table with a marker or a larger original before the
    wanted entry, two sparing tables with different numbers, a table tag of zeros at 1.50, and metadata that reads but does not fit its CRC
    (`linux-differs.tsv`).
- **Duplicates:** every candidate pair is decided (`dups-decided.tsv`). 44 source files are set aside (`sources-skipped.tsv`).
- **Phase 2:** `phase2-changes.tsv` lists the records that changed since its first images were planned: `new`, `rebuild` (the build
  changed), `compare` (`expected` changed, not the build) and `text`.
  The correction round of 2026-12-23 took in what the 514 built images showed: expected words, wrong or stale texts, rules a break
  also puts out of step, and other sound answers (in `notes`). UDF-INV-NAME-001 has a new break value (0x09); its expected words
  are from the source until the image is rebuilt.

## Known gaps

- **Not observed:** what `udfinfo` says of UDF-AD-130 and UDF-LVID-124.
- **Unclear when run:** the breaks of UDF-INV-EA-031, -042, -079, UDF-INV-META-009 and UDF-INV-SPACE-014; each record says why.
- **Needs a system the build machine lacks:** NetBSD for every `makefs udf`, `newfs_udf` and `netbsd` route (21), and as the base of
  routes of UDF-VAT-037 and UDF-VAT-039; a
  big-endian host (UDF-VAT-295); Linux v3.18 (UDF-AD-123). Windows and macOS forms are field edits from the standards and
  documentation; no volume written by either was read.
- **Race-dependent:** a route of UDF-AD-039 needs a stop between two writes and cannot be repeated at will.
- **ECMA-167 part 5** (record structure) is left out: UDF does not use it.
- **Left out on purpose:** older bytes that appear only after a race, failed write or I/O error have no case; such states are the
  invariants' matter.
- **Breaks in one copy only:** UDF-INV-TAG-004, UDF-INV-VDS-010 and UDF-INV-VDS-011 edit one volume descriptor sequence where the
  rule is about the descriptor itself. A reader that falls back to the other sequence hides the break.
- **Scope choices made while the run was unattended:** named streams are in though Linux shows none; ICB strategy 4096 and UDF 1.02
  forms are in; the ECMA-167 interchange levels are rules of the directory and file areas. A reversal is a fix over those records.

- **Blind gap review:** two rounds; readers who had not seen the catalog listed what a UDF reader must handle, and judges compared that with the
  disks. The second (23,201 lines: the areas where the first found most, the checker's and the writers' code, NetBSD's block allocation) gave no
  major gap and six minor ones. Not read by either: ECMA-167 before part 3's layouts except its definitions, UDF 2.00 and 2.50 outside their
  sections on partition maps, tables and file entries, and the parts of 1.02, 1.50 and 2.01 that repeat 2.60.

## For the next phase

- **Writers** are in `sources.json`. mkudffs and Linux make most forms. 12 live cases have NetBSD writers (`newfs_udf`,
  `makefs udf`, the kernel) and no Linux one, most of them metadata partitions; each also has a field-edit
  route. UDF-NAME-225 and UDF-VDS-060 have genisoimage as their only route.
- **Cut-off:** Linux v2.6.12 and udftools 1.0.0b1 (the user, 2026-12-19). `fs/udf` is there from the first tag, and UDF 1.02 is the
  first revision a reader meets.
- **Checkpoints read:** Linux v2.6.12, v5.0, v5.17 and v7.2; udftools 1.0.0b1, 1.0.0b3, 1.3, 2.0 and 2.2; the NetBSD 10 branch. The
  change points each covers are in `sources.json`, `survey.releases`.
- **Older writers to build:** udftools 1.0.0b1, 1.0.0b3, 1.3, 2.0 and 2.2; Linux v2.6.12, v2.6.20, v2.6.37, v3.1, v3.10, v3.16, v3.18,
  v4.4, v5.0, v5.2 and v5.17. 25 live cases have only such routes. No change migrates a volume on mount, so no image must be
  kept from before one.
- **Read-write mounts:** a route that writes through Linux needs a block size of at most 4096 and media that Linux mounts writable.
  A VAT volume mounts read-only.
- **Hangs and crashes:** on UDF-FID-272, UDF-FID-275, UDF-NAME-225 and UDF-INV-FID-001 to -005 Linux 7.3 lists the
  folder without end (UDF-FID-275 and UDF-NAME-225 are from reading the source, not yet run), and it oopses on UDF-INV-FTYPE-015.
  udfinfo 2.3 dies of a signal on the second break of UDF-INV-SPARING-002. Give those runs a time limit and a VM of their own.
- **Options and state:** 51 live invariants have a reader entry whose `depends_on` says what it needs: a mount option (`anchor=`,
  `novrs`, `session=`, `lastblock=`, `unhide`), a read-only or read-write mount, or the operation that meets the break. 8 live cases
  have `reader_parameters`, the options the reader needs to open them (`session`, `bs`, `undelete` and others).
- **Recipes:** `tools/corpus/udf/buildcheck/recipes/` made the routes as they were on 2026-12-22. A recipe there whose case is in
  `reduced.tsv` stays because breaks use its volume as their base. `phase2-changes.tsv` marks the
  records whose build changed after that with `rebuild`: the record is right and the recipe old.

## Features

Case features (`feature`):

- `UDF-VRS`: volume recognition sequence (BEA01, NSR02 and NSR03, TEA01).
- `UDF-ANCHOR`: anchor volume descriptor pointers and their locations.
- `UDF-VDS`: main and reserve volume descriptor sequences and their descriptors.
- `UDF-LVID`: logical volume integrity descriptor and its counts.
- `UDF-BLOCK`: logical block sizes.
- `UDF-REV`: UDF revision numbers and identifiers.
- `UDF-MISC`: other volume-level forms.
- `UDF-PMAP`: partition maps, type 1, type 2 and virtual.
- `UDF-SPARING`: sparable partitions and sparing tables.
- `UDF-VAT`: the virtual allocation table of write-once media.
- `UDF-META`: metadata partitions and their mirror files.
- `UDF-FSD`: file set descriptors.
- `UDF-FE`: file entries.
- `UDF-EFE`: extended file entries.
- `UDF-ICB`: ICB tags, strategies and indirect entries.
- `UDF-AD`: allocation descriptors and extents.
- `UDF-FTYPE`: file types.
- `UDF-PERM`: permissions.
- `UDF-TIME`: timestamps.
- `UDF-UNIQUE`: unique IDs.
- `UDF-TAG`: descriptor tags.
- `UDF-FID`: file identifier descriptors.
- `UDF-NAME`: file name encodings and lengths.
- `UDF-SYMLINK`: symbolic link path components.
- `UDF-EA`: extended attributes.
- `UDF-STREAM`: named streams and the stream directory.
- `UDF-SPACE`: space bitmaps and space tables.

Invariant areas (the ID prefix):

- `UDF-INV-VRS`: volume recognition sequence rules.
- `UDF-INV-ANCHOR`: anchor placement and content.
- `UDF-INV-VDS`: volume descriptor sequence rules.
- `UDF-INV-LVID`: integrity descriptor counts and consistency.
- `UDF-INV-BLOCK`: block size rules.
- `UDF-INV-REV`: revision rules.
- `UDF-INV-SPEC`: specification-level rules.
- `UDF-INV-PMAP`: partition map rules.
- `UDF-INV-SPARING`: sparing table rules.
- `UDF-INV-VAT`: VAT rules.
- `UDF-INV-META`: metadata partition rules.
- `UDF-INV-FSD`: file set descriptor rules.
- `UDF-INV-FE`: file entry rules.
- `UDF-INV-EFE`: extended file entry rules.
- `UDF-INV-ICB`: ICB rules.
- `UDF-INV-AD`: allocation descriptor rules.
- `UDF-INV-FTYPE`: file type rules.
- `UDF-INV-FILE`: other file rules.
- `UDF-INV-UNIQUE`: unique ID rules.
- `UDF-INV-TAG`: descriptor tag rules.
- `UDF-INV-FID`: file identifier rules.
- `UDF-INV-NAME`: file name rules.
- `UDF-INV-PATH`: pathname rules.
- `UDF-INV-DIRECTORY`: directory rules, including the ECMA-167 4/15 interchange levels.
- `UDF-INV-SYMLINK`: symbolic link rules.
- `UDF-INV-EA`: extended attribute rules.
- `UDF-INV-STREAM`: stream rules.
- `UDF-INV-SPACE`: space bitmap and table rules.

## See also

- [`rules.md`](rules.md): scope and placement rulings for this catalog.
- [Record format](../../.claude/skills/_shared/record-format.md): the fields and words of a record.
- [Glossary](../../.claude/skills/_shared/glossary.md) and [conventions](../../.claude/skills/_shared/conventions.md).
