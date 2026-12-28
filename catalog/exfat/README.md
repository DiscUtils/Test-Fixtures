# exFAT catalog

## Format

exFAT, file system revision 1.00, as Microsoft's published specification defines it (the authority, `sources.json`). TexFAT is out, except how a plain
reader treats such a volume. Each case in `cases.jsonl` is one on-disk form a reader must handle; each invariant in `invariants.jsonl` is one rule a valid
volume obeys, with the way a volume can break it.

## Current as of

2026-12-29, Phase 2 complete: every live case and rule is held in a fixture. Phase 1 was accepted at the wave limit. Pinned sources: the specification at documentation commit `bc82a65f`, linux v7.3, exfatprogs 1.4.5, relan's exfat v1.4.0,
FatFs R0.16. The version survey goes back to linux v5.7, exfatprogs 1.0.1 and exfat v1.0.0.

## State

### Fixtures

- **Images:** 139 (48 valid, 91 broken), all built clean, 3.3 MB as stored in `images/exfat` of the image store. `fixture-plan.md` lists them.
- **Held:** all 105 cases and all 81 rules (`checklist.tsv`, `coverage.md`).
- **Expected answers:** each manifest has its `expect` block, one answer for each case. Where Linux is not right, `linux-differs.tsv` says so and the block has the right reader's answer.
- **Right reader:** `exfatread.py` agrees with Linux on every image but for the rows of `linux-differs.tsv`.
- **Wrong readers:** `mistakes.py` has one for nearly every case; what they show is in `proof-kinds.tsv`, and what they do not prove in `not-covered.md`.
- **Checks that need words:** `written.py` cannot follow five entries (EXFAT-DIR-007, EXFAT-DIR-008, EXFAT-DIR-009, EXFAT-INV-DIR-004, EXFAT-SET-008): their files are made by the build's own program for
  many names, `$OPS names`. The case rule, the `forms` of the design and the right reader hold them.

### Records

`rules.md` is version 2 (2026-12-28): version 1 and the user's answers before the audit. All five areas are enumerated, elaborated, re-reviewed and audited.

- **Cases:** 130 records, 105 live (`boot` 23, `set` 31, `alloc` 17, `system` 22, `file` 12), 25 retired. By default route: 64 made by a writer, 41 by a field edit.
- **Rules:** 93 records, 81 live (`boot` 18, `set` 24, `alloc` 15, `system` 18, `file` 6), 12 retired. Each live rule has its break and its answers. What the reader test removed is in `pruned.tsv`.
- **Variation:** 15 objects, 510 rows, no class without a record.
- **Anchors:** every key of the on-disk lists (866) and of the rule lists (672) is mapped in `map.tsv`.
- **Interactions:** the three shared resources (stream entry, root directory and heap, name matching) gave no new case.
- **Versions:** 44 change points in `ledger.jsonl`, none of which needs a case of its own.
- **Coverage:** 168 source files, each read, pointed to or in `sources-skipped.tsv`.
- **Runs:** every command line of the writers (66 different lines), every mounted route and every break element was made once and read with Linux v7.3 and `fsck.exfat -y`. The records hold what was seen.

### Audit, 2026-12-28

- Excess first: 17 cases retired before the first wave, since a kept case catches their mistake (each names it in `moved_to`); 7 left a value in the kept case. A second judge kept 1 of 18 candidates, and later kept EXFAT-CHAIN-005 beside EXFAT-FAT-002.
- Waves over the whole catalog, each with a fix round and a targeted wave on what it changed:

| Wave | Auditors | Confirmed, major | Confirmed, minor | Targeted wave after it: auditors, major, minor |
|---|---|---|---|---|
| 1 | 12 | 4 | 2 | 3, 1, 1 |
| 2 | 12 | 2 | 4 | 3, 0, 0 |
| 3 | 9 | 0 | 0 | 2, 0, 1 |

- One further unit in each wave read what the auditors had noticed and not reported. The two pairs of twins of wave 1 found one confirmed problem, both twins of the pair. No auditor named a further case as excess.
- Read: the whole specification (4,052 lines) twice or more, and every slice of the driver and tool sources that defines, reads, writes or checks the format, 79 of 79 slices, 39,884 lines in all; every live case, rule and recipe at least once by a record auditor. Left
  out with a reason: 49 slices, mostly code page and up-case tables, release notes, manual pages and test scripts.
- Blind gap review, one round: 13 workers (10 over 23,604 lines, 3 without a source), 1,112 needs, 167 not plainly held, 82 groups; 21 confirmed (12 major, 9 minor): 20 made existing records wider, one was ruled out of scope by the user (SI-136). 12 of the 21 were
  named by one or two workers only, so a few more of this kind are likely left. A second matcher disagreed on 3 of 44 lines called held.
- Sampled audit of all changes above, 77 of 113: 1 wrong (0.9% weighted), none seriously. It was corrected.
- A last short review by another model: 7 findings, 5 of them led to corrections in 5 rules.
- All new and widened forms were made and read in the build VM, except those named under Known gaps.

## Known gaps

- `not-covered.md`: second values without an image, routes not taken, and cases that no wrong reader proves.
- EXFAT-INV-UPCASE-006 and EXFAT-INV-UPCASE-009: the answer taken is that of Linux, which refuses the volume because a read fails and not because it tests the entry. A reader that takes its built-in table gives every file right.
- EXFAT-INV-NAME-007: the listing has two lines of one name, told apart by `nth` in the `expect` block.
- Not run: the FatFs routes of EXFAT-FILE-004, EXFAT-LABEL-004 and EXFAT-UPCASE-003 (no built FatFs program; EXFAT-UPCASE-003's table was generated and tried as an edit), the 386318-file route of EXFAT-DIR-009, and recipe EXFAT-R-008 (`defrag.exfat` is not in the build).
- What relan's driver and checker do with the breaks is read from their source, not run. Windows was not run at all.
- FatFs writes access time 0 on every file. The specification forbids that date, so it is a break of EXFAT-INV-TIME-002, although a common writer makes it. The 12 to 15 character label of relan's tools is a break of EXFAT-INV-LABEL-003 for the same reason.
- For a forbidden name the right answer is what Linux does, though it can be odd: a name with a slash ends the listing with an error (EXFAT-INV-NAME-005), and an impossible date gives an overflowed one (EXFAT-INV-TIME-002).
- A volume shorter than its VolumeLength has no record: an edit cannot cut the image, and with only the field changed every file reads whole.
- A FAT32 volume formatted over an exFAT one, with the exFAT backup boot region left in sectors 12 to 23, has no record: telling formats apart is not an exFAT reader's task (SI-136).
- `defrag.exfat` was read, not run.

## For the next phase

- Published as the release `exfat-1` (`docs/using-the-sets.md` says how to fetch it).
- Rebuild one image: `make-designs.py try SLUG`, then `tools/corpus/phase2/build-design.sh SLUG`; afterwards `against-linux.py`, `record-departures.py`, `wrongreaders.py` and `expect.py images/exfat`.
- `exfat-clusters-above-2-31` needs a VM of 4 GiB (`CORPUS_VM_MEM=4G`, `CORPUS_VM_LIMIT=900`); it takes over two minutes, the others seconds.
- relan's FUSE driver runs in WSL without root only from the changed build `exfat-user`, which leaves out four mount options; its `exfatfsck` never ends on a folder loop.
- `fsck.exfat -y` is the repair run; `-s` exits 1 on a sound volume.

## Features

- `EXFAT-BOOT` (boot): the boot sector and the geometry it gives.
- `EXFAT-REGION` (boot): the other sectors of the boot region, its checksum and the backup copy.
- `EXFAT-STATE` (boot): the volume flags and the percentage in use.
- `EXFAT-SET` (set): the entry set of a file or directory and its unused, vendor and unknown entries.
- `EXFAT-NAME` (set): file names, their hash and their look-up.
- `EXFAT-DIR` (set): the directory that holds the sets.
- `EXFAT-ATTR` (set): the attribute bits.
- `EXFAT-FAT` (alloc): the file allocation table's own entries.
- `EXFAT-CHAIN` (alloc): how a file's clusters are found, by chain or as one run.
- `EXFAT-BITMAP` (alloc): the allocation bitmap.
- `EXFAT-ROOT` (system): the root directory and its critical entries.
- `EXFAT-UPCASE` (system): the up-case table.
- `EXFAT-LABEL` (system): the volume label.
- `EXFAT-GUID` (system): the volume GUID.
- `EXFAT-FILE` (file): file data and its two lengths.
- `EXFAT-TIME` (file): the three timestamps and their time zones.
- `EXFAT-INV-BOOT` (boot): limits of the boot sector's fields.
- `EXFAT-INV-REGION` (boot): the boot checksum of both regions.
- `EXFAT-INV-SET` (set): the order, count and checksum of a set's entries.
- `EXFAT-INV-NAME` (set): length, characters and hash of a name.
- `EXFAT-INV-DIR` (set): entry types, size and clusters of a directory.
- `EXFAT-INV-FAT` (alloc): the reserved FAT entries.
- `EXFAT-INV-CHAIN` (alloc): the values, length and end of a chain.
- `EXFAT-INV-BITMAP` (alloc): the bitmap's presence, size and agreement with the files.
- `EXFAT-INV-ROOT` (system): the entry types allowed in the root directory.
- `EXFAT-INV-UPCASE` (system): the up-case table's entry, size, checksum and mappings.
- `EXFAT-INV-LABEL` (system): the count, characters and number of labels.
- `EXFAT-INV-GUID` (system): the GUID entry's count, checksum and value.
- `EXFAT-INV-FILE` (file): the two lengths of a file.
- `EXFAT-INV-TIME` (file): the date, time and time zone fields.

## See also

[rules.md](rules.md), [record format](../../.claude/skills/_shared/record-format.md), [glossary](../../.claude/skills/_shared/glossary.md),
[conventions](../../.claude/skills/_shared/conventions.md)
