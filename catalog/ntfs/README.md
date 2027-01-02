# NTFS catalog

## Format

NTFS, the Windows file system: version 3.1 as the main part, with a few cases each for 3.0 and 1.2 for what a reader does differently. The authority is Microsoft's published documents (`win32` in `sources.json`, standing for all the Microsoft sources), class `specification`. Windows Server is the reference reader and writer; it is closed, so what it does is known only from what it showed on an image. Each case in `cases.jsonl` is one on-disk form that a reader meets.

## Current as of

`win32` bc82a65f, `sdk-api` 656e9656, `windows-driver-docs-ddi` 7515063c, `windowsserverdocs` cadbfed6, `ms-fscc` 251121, `ms-fsa` 250909, `ms-dtyp` 42.0, `ms-xca` 240423, `ms-efsr` 240916, `linux` v7.3 (`fs/ntfs3` and `fs/ntfs`), `ntfs-3g` 2026.12.17, `libfsntfs` 20260827, `sleuthkit` 4.15.0, `linux-ntfs-docs` 641edd36 and `rust-ntfs` 47ae0168, as `sources.json` pins them. IDs are permanent.

## State

Every case has one class, which its ID names (`<SET>-<CLASS>-<AREA>-<NNN>`):

- **VAL**, valid: a form the format allows, made by a writer or given its meaning by the defining source. A reader must return the data.
- **DMG**, damage: a form the format forbids that a named cause leaves (an interrupted write, a lost sector, a cut-off image, an older second copy, a named program). The answer names the smallest part that fails and what still reads.
- **GRD**, guard: a value a reader must not trust (a loop, a pointer outside, an impossible size, a length past its container) that makes a careless reader hang, crash, read outside or allocate without limit.
- **CHK**, check: a wrong magic, an unknown version or required feature, or a wrong checksum over sound content, one per kind; with a strict and a lenient answer.

The expected answer of each image is the `expect` block of its manifest in `images/ntfs/`. It is decided by the first of these that says it: what the build wrote; the Microsoft documents (where one contradicts every Windows image at hand, `rules.md` section 7 notes the erratum), else what Windows writes by itself; what several unrelated programs agree on. Else the answer is what the reference Windows Server 2025 shows, with its build number. The Sleuth Kit, libfsntfs, ntfs-3g and ntfs3 read the stored bytes; `confirmed.tsv` says who returns each image's expected answer, and `departures.md` where readers depart from it. `expect.tsv` holds every answer that differs from what the reference reader shows, with its reason. What the outside readers and checkers did with each image is in `readers.tsv`; `proven` in a manifest says whether a reader with the case's mistake is caught by the image.

`coverage.md`, written by `checklist.py`, gives the counts: cases by class and area, images, and what each image proves. `gaps.tsv` has no open row. Forms that are not cases stay in `candidates.tsv`.

### Reading the answers

- **Folder names:** the folders inside the disks may carry older case numbers. The manifest says which files a case is about (`paths`), and `names.tsv` maps old names to new.
- **Strict and lenient:** where an entry has `lenient`, a strict reader gives an error or refuses, and a lenient one reads on as the entry says. Both pass. Where it has `also`, each of the answers is right.
- **Disks that need log replay:** NTFS-VAL-LOG-001, -002, -004, -006 and -009 were cut off while in use. The answer is the state after `$LogFile` is replayed; a reader that only reads does the replay in memory. Of the programs used here only Windows gives this answer. The outside readers do not replay: they show the older state, which on -006 differs only in the times of one folder.
- **NTFS-DMG-MFT-008:** the first record of `$MFT` is lost, and the answer is that the volume reads through `$MFTMirr`. Microsoft's description says so and Windows does it; ntfs3, ntfs-3g, libfsntfs and The Sleuth Kit all refuse the volume.

### Where Windows Server 2025 answers differently

The cases whose result in `readers.tsv` is not the manifest's, or whose entry has `also`. `departures.md` has the details.

| Case | Windows Server 2025 | Expected answer | Does the Windows answer pass? |
|---|---|---|---|
| NTFS-CHK-WOF-006 | zeros, no error | read error | only as the lenient answer |
| NTFS-GRD-NAME-018 | lists the name with a slash | the name is an error | only as the lenient answer |
| NTFS-DMG-BOOT-008 | refuses the cut-off volume | reads what is there, an error for the rest | yes |
| NTFS-VAL-COMPRESS-010 | no sparse attribute on one file | the attribute that is stored | yes |
| NTFS-VAL-REPARSE-001 | error for a junction that has its print name first | the target | yes |
| NTFS-VAL-REPARSE-004 | a WSL link is a file with a tag | a symbolic link with its target | yes |
| NTFS-VAL-REPARSE-008 | cannot open a file with this tag | an empty file with the tag | yes |
| NTFS-VAL-SECURITY-011 | a default owner and list | no descriptor, or that default | yes |
| NTFS-VAL-VOLUME-002 | the first 32 characters of the label | all 128 characters | yes |

### Where the old systems and Windows Server 2025 differ

Windows Server 2025 is the only reference reader. Windows NT 4.0 (build 1381, Service Pack 1) and Windows 2000 (build 2195, Service Pack 4) also read the stored disks that they wrote, for information only: they never decide an answer. NT 4.0 read `ntfs-val-nt4-base`, `-nt4-compressed`, `-nt4-converted` and `ntfs-val-index-008` (a disk of NT 4.0 with one byte edited in each boot sector), Windows 2000 `ntfs-val-w2k-base` and `-w2k-index-split`.

For files and folders below the root there is no difference in what they list: names, short names, sizes, contents, streams, attributes, the created, written and accessed times, link counts, file numbers, owners and access lists. The differences are:

| | NT 4.0, Windows 2000 | Windows Server 2025 |
|---|---|---|
| Mounting a 1.2 volume for writing | NT 4.0 leaves it as it is, and wrote nothing at all | makes it 3.1 and uses free clusters for that |
| `chkdsk` without `/f` | no problem found on any of the six | reports errors on all six: `$UpCase`, and on NT 4.0's also `$AttrDef` (`rules.md` section 3) |
| The root folder | Windows 2000 sets the archive bit on it when it mounts, so its listing has the bit, which the stored disk has not | no such bit |
| Log version of a Windows 2000 volume | not reported; the log stays 1.1 on the disk | says 2.0 even when it mounts read-only, the version that it would write |

Not compared: the change time (the listing program does not ask for it), the places of the clusters, allocated and valid sizes, and the system files. NT 4.0 also has no call that gives the NTFS version, so its rows show only that it mounts and lists the volume.

## Known gaps

- The view does not show system files: `$BadClus` (NTFS-VAL-DATA-009) and `$UsnJrnl` (NTFS-VAL-DATA-014) stand in `right` as files a reader may leave out.
- A second search for missing forms (2027-01) is worked in. The forms it wanted that nobody here can make are in `not-covered.md` with what was tried.
- The server's `$LogFile` forms for unclean 1.2 volumes stay out (`rules.md` section 7).

## For the next phase

- Images that a mount changes (the 1.2 volumes: Windows upgrades them on the first mount) are kept as stored; read them read-only.
- The ntfs plug-in of the build engine has no `READERS` table: `readers-table.py` takes its programs from the observation.

## Features

- `ATTR` (5 cases): attribute headers and types, the object id, resident and non-resident forms, unknown types.
- `ATTRLIST` (11 cases): the attribute list and extension records.
- `BOOT` (12 cases): the boot sector and its copy: sizes, clusters, the start of `$MFT`.
- `COMPRESS` (13 cases): LZNT1 compressed streams: units, chunks, tokens.
- `DATA` (23 cases): data streams: runs, sizes, holes, named and encrypted streams, the USN journal.
- `EA` (6 cases): extended attributes (`$EA`, `$EA_INFORMATION`).
- `INDEX` (11 cases): index root, index blocks and their entries, the bitmap, sub-node pointers.
- `INFO` (5 cases): `$STANDARD_INFORMATION`: times, attribute bits.
- `LOG` (6 cases): `$LogFile` and its replay.
- `MFT` (12 cases): `$MFT` as a file, its mirror, its bitmap and the system records.
- `NAME` (17 cases): `$FILE_NAME`, name spaces, hard links, case folding with `$UpCase`.
- `RECORD` (19 cases): the file record: header, fixups, flags, references, extension and free records.
- `REPARSE` (14 cases): reparse points: junctions, symbolic links, tags of other makers.
- `SECURITY` (9 cases): security descriptors and `$Secure`.
- `VOLUME` (6 cases): `$Volume`: label, version, flags.
- `WOF` (7 cases): files compressed by the Windows Overlay Filter.

## See also

- [`rules.md`](rules.md): the scope and the rulings of this set.
- [Case rules](../../.claude/skills/_shared/case-rules.md), [record format](../../.claude/skills/_shared/record-format.md), [glossary](../../.claude/skills/_shared/glossary.md) and [conventions](../../.claude/skills/_shared/conventions.md).
- [Using the sets](../../docs/using-the-sets.md): how to fetch and read the images.

Files in this folder:

- `cases.jsonl`: the cases, one record per line.
- `rules.md`: the scope and the rulings of this set.
- `sources.json`: the pinned sources, the authority and the writers.
- `areas.tsv`: the areas: the structure each case is about.
- `causes.md`: how each damage case comes about.
- `candidates.tsv`: forms that are not cases, with their state (`open`, `removed`) and the reason; `not-covered.md` is written from it.
- `names.tsv`: earlier case and image names and what each is today.
- `expect.tsv`: answers that differ from what the reference reader shows, with the reason.
- `readers.tsv`: what each outside reader and checker did with each image (`readers-table.py`, from the observations).
- `not-compared.tsv`: values of the view that are not compared, and why.
- `proof-kinds.tsv`: per image and case, how a reader with the case's mistake is caught.
- `checklist.tsv`: per case its home image and marks; `coverage.md` is the report with the counts (`checklist.py`).
- `fixture-plan.tsv`: which image serves which case; `fixture-plan.md` says the same in prose.
- `designs/`: the build design of each image.
- `tally-rules.tsv`: when an image holds a case, over the tally's facts; `facts.md` lists the facts.
- `keys.tsv`: the option keys of the writers; `locators.tsv`: the structures an edit can reach.
- `traces/`: what a writer's or reader's code does per option.
- `variation.tsv`: whether the list is complete: each object and dimension, and the case that holds it.
- `map.tsv`: each item of the lists taken from the sources, with its case or the reason it has none.
- `dups-decided.tsv`: decisions a rerun must not ask again; so is `sources-skipped.tsv`, the source files set aside.
- `rule-ok.tsv`: lint findings accepted, with the reason.
- `gaps.tsv`: open gaps; only its header when there are none.
- Work tables of the build and the proof, each with a header that names its columns: `confirmed.tsv`, `departures.md`, `jobs/`, `reader-agreement.tsv`, `routes.tsv`.
