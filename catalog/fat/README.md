# fat catalog

## Format

FAT, the File Allocation Table file system, as one catalog for FAT12, FAT16 and FAT32 (exFAT is a separate format and not in it): the
boot sector and BPB, the FSInfo sector, the FAT copies and cluster chains, the root and subdirectories, short and long names,
attributes, times, the volume label and file data. The authority is the Linux kernel FAT driver (`linux`, class
`reference-implementation`, `sources.json`); dosfstools supplies the official tools and the checker (`fsck.fat`). Each case in
`cases.jsonl` is one on-disk form a reader must handle; each invariant in `invariants.jsonl` is one rule every valid volume obeys,
with the edit that breaks it.

## Current as of

As `sources.json` pins them: linux `v7.3` (c03c1a14507d), dosfstools `v4.2` (697f7692c951), mtools `4.0.50` (release archive),
fatgen `1.03` (the Microsoft FAT specification, `fatgen103.txt`), FreeDOS kernel `ke2046` (5ffb5502d39a) and FreeDOS format
`v0.92a` (f602d418f6c7). Cut-off: linux v2.6.12 and dosfstools v2.11. Run 2026-12-18 to 2026-12-22; accepted at the end of the audit
waves (`rules.md` section 0). IDs are permanent from here on: a later run appends and retires. `renumber.py` ran for
the last time on 2026-12-22, and [renumbered.tsv](renumbered.tsv) gives the new ID of each older one.

## State

Counted by script from the files in `catalog/fat/` (the audit lines from the run's wave table); `rules.md` version 1 in force.

- **Cases:** 208 records. By status and confidence: `hypothesis`/`sourced` 162, `reader-only`/`sourced`
  34, `hypothesis`/`hypothesis` 7, `reader-only`/`hypothesis` 5. By area: dir 99, volume 72, table 28, file 9.
- **Reduced** (2026-12-27): 232 of the 440 cases went, because they test no reader mistake that a kept case does not test. [reduced.tsv](reduced.tsv) names each,
  why it went and the case that stands for it; its ID is not given out again, and Git history keeps the record. 101 images went with them.
- **Invariants:** 67 rules with 105 breaks, 5 of them retired (100 in use), all `hypothesis`/`sourced`; 27 rules have
  several breaks in the record. By area: BPB 16, LFN 11, DIR 9, CHAIN 8, FILE 5, SFN 5, TABLE 4, FSINFO 3, ATTR 2, BOOT 1, LABEL 1, ROOT 1, STATE 1.
  Expected reader words over the records' reader entries: not-detected 65, error-on-access 32, refuses 22, goes-read-only 11,
  warn-continue 4. Checker words: abort 33, fix-discards-data 27, fix-no-loss 23, not-detected 12, report-only 8.
- **Break runs:** every break was made on Linux on a volume the linux driver had used, then mounted, read and checked with
  `fsck.fat`; the breaks of 34 rules were also written to. `fsck.fat` itself crashes on FAT-INV-CHAIN-001 and FAT-INV-TABLE-003 (break 0), and on the valid volumes of the cases FAT-BPB-022, FAT-BPB-058 and FAT-CHAIN-033. None hangs or crashes linux. The records state what the runs gave.
- **Break order:** [break-order.tsv](break-order.tsv) ranks the breaks of the 27 rules that have several: 27 first choices, 36 that
  catch another mistake (3 of them retired), 2 variants (1 of them retired).
- **Pruned rules:** a rule or break stays only if a reader that does not notice it does something wrong with the volume. What went,
  and why, is in [pruned.tsv](pruned.tsv).
- **Corrected from the built images** (2026-12-23, 79 records): one reader word and seven repair words; the answers other readers
  may give, in the notes; and four breaks retired, because a reader that skips the check still shows the right data or no image can
  hold the break (a fifth, FAT-INV-SFN-002 element 3, went on 2026-12-24 as the same mistake as element 2): FAT-INV-BPB-007 (element 1), FAT-INV-BPB-008, FAT-INV-DIR-002 (element 0) and
  FAT-INV-DIR-007 (element 2). A retired break stays in its record, so that the numbers of the others hold; its `how` begins
  with "Retired". FAT-INV-BPB-008 has no other break
  and stays as a rule for the reader test.
- **Images:** 309, 209 of valid volumes and 100 of broken ones. They hold all 208 cases and all 100 breaks in use; the values and retired breaks that no image
  holds are in [not-covered.md](not-covered.md). What each shows of a careless reader is in [fixture-plan.md](fixture-plan.md):
  for 10 cases the reader with the mistake has no sibling volume that it reads right, and for 12 no such reader can be named.
  Eleven images were made for no case of their own: they stay as the volume to compare another image with. A folder on an image may be named after a removed case.
- **Variation:** `variation.tsv` has 683 classes (one row each) over 9 objects (volume 115, directory entry 114, file data 81, fat 78,
  long name 72, volume label 63, directory 59, fsinfo 52, root directory 49). By kind: case 511, invariant 122, n/a 34,
  out-of-limit 16.
- **Map:** 1367 keys. On-disk lists (struct-fields, constants, code-pages, spec-layout): 814 keys, 806 to records, 8
  not-relevant. Invariant lists (copies, fsck-messages, fsck-tests, reader-checks, reserved, spec-rules): 553 keys, 179 to
  invariants, 374 not-relevant (162 of them name the case that holds the form).
- **Ledger:** 11 rows: an older release needed 7, the latest tools 2, no driver 2. **Writer recipes:** 37 (`writer-recipes.jsonl`).
- **Audit:** 8 waves. Confirmed findings (major, minor): wave 1 20 (12, 8), wave 2 19 (14, 5), wave 3 5 (3, 2), wave 4 6 (4, 2),
  wave 5 34 (21, 13), wave 6 249 (198, 51), wave 7 217 (79, 138), wave 8 1 (1, 0). Waves 6 and 7 used Opus auditors that read their
  slices in chunks of at most 300 lines, and found what the earlier waves had read past: about 6.3 and then 3.0 major findings
  per 10 slices, record auditors included. Wave 8 was a sample, three Sonnet auditors on 16 slices of the linux driver in
  chunks of at most 250 lines: 0.6 per 10 slices. No sampled error rate was measured: the catalog claims none.
- **Blind review** (2026-12-24): workers who never saw the catalog listed from the sources what a reader must handle; the lists were then compared with
  the catalog. Round 1: 39 slices, 78,152 lines given and read, 7 slices read twice and 3 free lists; 2,696 needs, 187 groups after matching, 21 confirmed (16 major,
  5 minor), which are 16 different gaps. Two of three confirmed groups were named by only one or two of the 42 workers. Round 2, the 7 slices with two or more major gaps
  (14,480 lines): 405 needs, 67 groups, 3 confirmed (2 major, 1 minor). All are in the records and on images: 3 new cases, 3 new breaks, the rest as further forms
  of cases that were there. Not read: the tables of `fs/nls`, the `.xxd` test volumes of dosfstools, translated manual pages, build files and some small headers.
- **Build runs:** the builds of 56 cases were run on Linux: 211 of 218 images were made, and none differs from its record as it now
  stands. The other 7 need FreeDOS, an older dosfslabel or a power cut. The five
  images of FAT-BPB-025 with the `E9` jump read as the record says.

## Known gaps

- **Excluded variants, valid but not tested** (`rules.md` section 1): the Atari ST variant (`mkfs.fat --variant atari`),
  compressed volume files (DoubleSpace, DriveSpace, Stacker) and UMSDOS. They are valid FAT volumes with real images; they are left
  out because their structure differs (the Atari boot sector and geometry rules; a compressed volume file with its own layout
  inside a host FAT file; UMSDOS's metadata file over a plain FAT directory). Supporting one needs more than a flag; the ext4 Hurd
  exclusion was different, the same file system with extra bits in some flags. A reader that meets one is outside what the corpus tests.
- **Forms left out on purpose:** 20 forms the audit confirmed as real, which test no reader mistake of their own:
  [left-out.md](left-out.md).
- **How the sources were read:** every source line in the audit's material was given to an auditor; the code-page translation tables
  of linux `fs/nls` were compared by script and not read. ECMA-107 and ISO/IEC 9293 are not among the sources.
- **Invariant-list keys with no invariant:** a share of the 374 not-relevant invariant-list keys (162 name a case in
  their reason, mostly `fsck.fat` repairs) map to no invariant, because the form was ruled readable and is a
  case. Not wrong, but a reader looking for the rule as an invariant will not find it.
- **Survey:** the extractors read the checkpoint tags, but the survey diffed them for three tags only (see the checkpoints under
  the next phase).
- **Closed writers:** MS-DOS and Windows (FORMAT, the FAT driver, CHKDSK/SCANDISK) have no build host; their behaviour is
  `unobserved` and goes in `notes`, described by the specification. FreeDOS was read from source only in Phase 1: its forms are field edits until the Phase 2 FreeDOS VM observes them.
- **Not measured:** no sampled error rate. Wave 8 still found one major mistake in 16 slices, so a few more are likely.
- **Build routes not run here:** one route each of FAT-LABEL-030 (FreeDOS) and FAT-LABEL-004 (dosfslabel v3.0.15). Each case has another route. No case can be made
  only by MS-DOS, Windows or FreeDOS.

## For the next phase

- **Writers** (`writers` in `sources.json`): the linux FAT driver (reference writer and reader; `vfat` and `msdos`
  personalities), dosfstools (`mkfs.fat`, `fsck.fat`, `fatlabel`; the tool was `mkdosfs` up to v3.0.17), mtools (`mformat`, `mlabel`,
  `mattrib`, ...), FreeDOS `format` and kernel. MS-DOS and Windows are closed writers. `minfo`, `mdir`, `mshowfat` and hex editors
  are build methods, never writers. Build host: WSL Ubuntu 24.04 with the corpus VM (linux v7.3 with `vfat`, `msdos` and `nls`),
  dosfstools 4.2 and mtools 4.0.50 built into `/opt/corpus`.
- **Older writers** (the ledger rows with a release in `driver_needed`): mkdosfs v3.0.17 for the OEM name `mkdosfs` (FAT-BOOT-005;
  FAT-V-005), labels stored as given (FAT-LABEL-006, FAT-LABEL-029; FAT-V-010) and bad clusters marked two too low (FAT-TABLE-028;
  FAT-V-011); dosfslabel v3.0.15 for a label in the boot sector only (FAT-LABEL-004; FAT-V-007); mkdosfs v3.0.15 for a boot label of spaces (FAT-LABEL-004;
  FAT-V-008); mkfs.fat v4.1 for FAT16 with 4085 clusters (FAT-CHAIN-003; FAT-V-003) and the backup boot sector over the FSInfo
  sector (FAT-BPB-057; FAT-V-009). The default FAT32 layout of v4.1, without a backup FSInfo at sector 7, comes from the latest
  tool with `-R 7` (FAT-BPB-047; FAT-V-002).
- **Checkpoints** (`survey` in `sources.json`): cut-off linux v2.6.12 and dosfstools v2.11. dosfstools v2.11 (cut-off) covers
  alignment, backup boot sector, cluster limits and the OEM name; dosfstools v3.0.28 (last release of a change point's range) covers
  alignment, backup boot sector, cluster limits and label deletion; linux v2.6.12 (cut-off) covers the `shortname=` default.
- **Mount-option dependence** (`reader_parameters` of the cases, `rules.md` section 3): `shortname=` (SFN 8, LFN 1), `codepage=`
  (SFN 9, LFN 1), `iocharset=` (SFN 2, LFN 2), `utf8` (SFN, LFN), `tz=` (TIME 12), `usefree` (FSINFO 1), `check=`
  (LFN 1), `dotsOK` (ATTR 1), `sys_immutable` (ATTR), `dos1xfloppy` (BPB), and the `vfat`
  against `msdos` personality (LFN, ATTR, and one case in TABLE). The linux `shortname=` default changed from lower to mixed (ledger FAT-V-006).
- **DOS, Windows and FreeDOS specifics** the Linux driver does not show: `rules.md` section 1 makes them field edits on an open
  writer's base with `expected` following linux and `fsck.fat`, and the Microsoft or FreeDOS behaviour in `notes`. Cases with a
  pointer into the Microsoft specification (`fatgen`): 90 (BPB 22, TABLE 14, LABEL 10, BOOT 9, LFN 9, SFN 9, CHAIN 7, FILE 3, ATTR 2, ROOT 2,
  STATE 2, FSINFO 1); into FreeDOS `format`: 14 (BOOT 5, BPB 4, LABEL 3, FSINFO 1, ROOT 1);
  into the FreeDOS `kernel`: 43 (BPB 9, LABEL 7, BOOT 6, SFN 5, DIR 3, TABLE 3, ATTR 2, CHAIN 2, FILE 2, FSINFO 1, LFN 1, ROOT 1,
  STATE 1).
  The classes: the boot signature and extended signature checks, short DOS BPBs, `BPB_ExtFlags` (active FAT, mirroring off),
  FSInfo and backup sector numbers 0xFFFF, the FAT[1] clean and error bits, the LFN attribute tested as a mask, labels in
  subdirectories, `BPB_SecPerClus` 0 read as 256, the kernel file name in the boot code, FAT32 entries with the top bits set,
  and 0x0FFFFFF0 as a bad mark.
- **Writer recipes** (`writer-recipes.jsonl`, 37): operations (label set or removed, repairs, grow and so on) whose resulting
  forms are cases; each names the writer, the options and the source lines.
- **FreeDOS VM** (`rules.md` section 4): a FreeDOS host (kernel ke2046, `format` v0.92a) that builds FreeDOS `format`'s own
  forms and observes what the FreeDOS kernel and checker do with the DOS-track cases. FreeDOS is not an authority: `expected`
  stays with linux and `fsck.fat`, and the FreeDOS result goes in `notes`.
- **Reference reader and checker:** `mount -t vfat -o ro` of the image (and `-t msdos` where a case names it); `fsck.fat -a`
  then `fsck.fat -n`, with the verdict table in `rules.md` section 3.

## Features

Case features (owning area from `rules.md` section 0):

- `FAT-BOOT` (volume): boot sector: jump, OEM name, boot code, signature, extended boot signature, serial, boot label, type string.
- `FAT-BPB` (volume): BPB geometry fields and the FAT type they decide, DOS BPB versions, the backup boot sector.
- `FAT-FSINFO` (volume): the FSInfo sector.
- `FAT-STATE` (volume): dirty and error state: boot state byte and FAT entry 1 bits.
- `FAT-LABEL` (volume): the volume label in the boot sector and the root directory entry.
- `FAT-TABLE` (table): FAT copies, entry widths and packing, entries 0 and 1, the active FAT and mirroring.
- `FAT-CHAIN` (table): cluster chains and states: free, allocated, end of chain, bad, reserved.
- `FAT-DIR` (dir): directories: entries, `.` and `..`, deleted and end markers, size and chains.
- `FAT-ROOT` (dir): the root directory: the fixed FAT12/16 region, the FAT32 cluster chain.
- `FAT-SFN` (dir): short names: 8.3, padding, the 0x05 lead byte, case bits, OEM code page bytes.
- `FAT-LFN` (dir): long names: slots, ordinals, checksum, UCS-2 content, padding.
- `FAT-ATTR` (dir): attribute bits and their combinations.
- `FAT-TIME` (dir): creation, modification and access dates and times, the tenths byte.
- `FAT-FILE` (file): file data: size against chain length, empty files, the largest sizes.

Invariant areas (owning area from `rules.md` section 0; the records' `area` slug in brackets):

- `FAT-INV-BPB` (volume, `volume`): BPB field bounds and consistency, FAT type thresholds.
- `FAT-INV-FSINFO` (volume, `volume`): FSInfo signatures and field rules.
- `FAT-INV-LABEL` (volume, `volume`): volume label rules.
- `FAT-INV-BOOT` (volume, `volume`): boot sector rules.
- `FAT-INV-STATE` (volume, `volume`): dirty and error state rules.
- `FAT-INV-CHAIN` (table, `table`): cluster chain shape: loops, bounds, shared clusters.
- `FAT-INV-TABLE` (table, `table`): FAT entry and copy consistency.
- `FAT-INV-DIR` (dir, `dir`): directory entry and directory chain rules.
- `FAT-INV-ROOT` (dir, `dir`): root directory rules.
- `FAT-INV-SFN` (dir, `dir`): short name byte and character rules.
- `FAT-INV-LFN` (dir, `dir`): long name slot, ordinal and checksum rules.
- `FAT-INV-ATTR` (dir, `dir`): attribute rules.
- `FAT-INV-FILE` (file, `file`): file size against chain length rules.

## See also

- [`rules.md`](rules.md): scope and placement rulings for this catalog.
- [Record format](../../.claude/skills/_shared/record-format.md), [glossary](../../.claude/skills/_shared/glossary.md) and
  [conventions](../../.claude/skills/_shared/conventions.md).

