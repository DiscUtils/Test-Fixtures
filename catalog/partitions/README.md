# Partition tables catalog

## Format

Partition tables on a disk: the MBR with extended and logical partitions, GPT with its protective MBR and backup copy, the Apple partition map (APM), and disks that
hold more than one of them. The UEFI specification 2.11 defines GPT. MBR has no standard: Microsoft's description and the UEFI text come first, then what two unrelated
programs agree on. Apple's *Inside Macintosh* and Apple's own code define APM (`rules.md` section 0). Each case in `cases.jsonl` is one on-disk form a reader must
handle; each invariant in `invariants.jsonl` is one rule a sound table obeys, with the way a disk can break it. Every live record begins its `notes` with the mistake it catches.

## Current as of

2026-12-29, Phase 1 accepted at the wave limit, Phase 2 built. Pinned sources: UEFI 2.11 (and EFI 1.10 for what older disks hold), linux v7.3, util-linux v2.42.4, parted v3.8, gptfdisk 1.0.10, pdisk,
grub 2.14, edk2, FreeBSD, Apple's IOStorageFamily, *Inside Macintosh: Devices*, TN2166 and Microsoft's "How Basic Disks and Volumes Work" (`sources.json`). The cut-off is linux v2.6.12.

## State

- **Rules:** `rules.md` version 3 (user, SI-139, SI-141 and SI-142), frozen for every area.
- **Cases:** 81 records, 73 live (`mbr-table` 13, `mbr-logical` 15, `gpt-header` 12, `gpt-entries` 16, `apm` 14, `mixed` 3). By default route: 52 made by a writer, 21 by a field edit.
- **Rules on disk:** 37 records, 35 live (`mbr-table` 3, `mbr-logical` 11, `gpt-header` 10, `gpt-entries` 5, `apm` 6). Each has its break, and a strict and a lenient answer, or one answer where a sound second copy exists or a list can only be wrong.
- **Left out:** `pruned.tsv` says what was dropped and why, or which record holds it now.
- **Variation:** 9 objects, 317 rows, no class without a record or a reason.
- **Anchors:** 520 keys mapped in `map.tsv`, 151 of them not relevant.
- **Runs:** every writer route whose tool is in the build, and every break, was made once on an image file and read with an independent parser of our own: it gives the record's
  right answer, and the same parser with the named mistake switched on gives another one. `expected.reader` of a record is read from the kernel's source.
- **Fixtures:** 118 images (80 valid, 38 broken), 20 MB as stored. All 73 cases and 35 rules are held (`checklist.tsv`, `coverage.md`).
- **Read by programs that are not ours** (`readers.tsv`, one line `=` for each image): Linux and at least one more give the expected answer on 101, others without Linux on 15, 2 are partly
  confirmed, kept by the user (`not-covered.md`).
- **Where Linux is not right:** `linux-differs.tsv` has the image and why. The `expect` block of each manifest has the right list.
- **Wrong readers:** `mistakes.py` has one or more for every case; each gives another answer than the right one, or does not end (`proof-kinds.tsv`).

### Audit, 2026-12-29

| Wave | Auditors | Findings | Confirmed, major | Confirmed, minor |
|---|---|---|---|---|
| 1 | 10 | 10 | 5 | 2 |
| 2 | 12 | 2 | 2 | 0 |

- One further unit in each wave read what the auditors had noticed and not reported; its findings are in the table. Two auditors of wave 1 had the same slices: one reported nothing, the other one finding, which was rejected.
- Of the confirmed findings, two became new cases (PARTITIONS-MBR-048, PARTITIONS-MIXED-003); the other missing forms were added to a case that existed (PARTITIONS-GPT-027, PARTITIONS-APM-002, PARTITIONS-APM-008,
  PARTITIONS-APM-011), and three records were corrected. No finding of wave 2 was about a wrong record; both were missing forms.
- A last short review by another model named records that said the same thing twice or broke a ruling: four were retired (PARTITIONS-MBR-015, PARTITIONS-MBR-046, PARTITIONS-GPT-004, PARTITIONS-INV-GPT-024) and four lost an image that
  another record holds.
- Read: every slice of the sources that defines, reads, writes or checks one of these tables, 126 of 126, once or more (but for about 90 lines of EFI 1.10 that UEFI 2.11 replaces); every live record at least once by a record auditor in each wave.
  Left out with a reason: other labels, user interfaces, manuals, test scripts and the parts of the two specifications that are not about partition tables.
- The user set two whole-catalog waves and no targeted ones. One pass misses part of what is wrong in a slice, so a few mistakes of this kind are likely left.

## Known gaps

- What no other program confirms, and what no wrong reader proves, is in `not-covered.md`.
- Not run: the routes of `fixparts` (not in the pinned build), of FreeBSD's `gpart`, of Windows and of Disk Utility. Their forms are known from code or documents and are made by field edits.
- PARTITIONS-GPT-033: no source says what a reader makes of half a surrogate pair at the end of a name. The first 35 characters are compared, the rest is not.
- PARTITIONS-APM-008, partly confirmed: only Apple's own code reads a packed CD map right; Linux, libblkid and grub do not, and sleuthkit, disktype and file miss the unit of one entry.
- PARTITIONS-APM-002: free entries of start 0 and length 0 are not compared.
- Two partitions with the same GUID have no record: the specification calls the outcome indeterminate.
- No survey of older versions of the tools and kernels was made.

## For the next phase

- Build host: WSL with the tools of `.claude/skills/corpus-partitions/scripts/build-tools.sh`; reader: the build VM, which must attach images with 512 and with 4096-byte sectors.
- PARTITIONS-APM-010, PARTITIONS-MBR-012, PARTITIONS-MBR-039, PARTITIONS-MBR-044 and PARTITIONS-GPT-019 need sparse disks of 1 to 3 TiB; nothing but the tables and the partitions' own fill is stored.
- PARTITIONS-MBR-001, PARTITIONS-MBR-004 and PARTITIONS-MBR-005 are three mistakes on one image: one fixture holds them.
- The answer to compare is a list of partitions with their content hashes (`rules.md` section 7); `expect.py` takes it from the design (`Partitions`).

## Features

- `PARTITIONS-MBR` (mbr-table, mbr-logical): the sector at LBA 0 with its four entries; the extended partition and its chain of boot records.
- `PARTITIONS-GPT` (gpt-header, gpt-entries): the protective MBR and the two headers; the partition entries.
- `PARTITIONS-APM` (apm): the driver descriptor record and the map entries.
- `PARTITIONS-MIXED` (mixed): hybrid MBRs.
- `PARTITIONS-INV-MBR` (mbr-table, mbr-logical): signatures, limits, overlaps, and the shape of the chain.
- `PARTITIONS-INV-GPT` (gpt-header, gpt-entries): validity of the headers and the array, positions, entry ranges.
- `PARTITIONS-INV-APM` (apm): signatures, the entry count, limits and overlaps.

## See also

[rules.md](rules.md), [record format](../../.claude/skills/_shared/record-format.md), [glossary](../../.claude/skills/_shared/glossary.md),
[conventions](../../.claude/skills/_shared/conventions.md)
