# fat catalog

## Format

FAT, the File Allocation Table file system, as one set for FAT12, FAT16 and FAT32 (exFAT is a set of its own): the boot sector and BPB, the FSInfo sector, the FAT copies and cluster chains, the root and other folders, short and long names, attributes, times, the volume label and file data. The authority is the Linux FAT driver (`linux`, class `reference-implementation`, `sources.json`); dosfstools supplies the official tools and the checker, `fsck.fat`. Each case in `cases.jsonl` is one on-disk form that a reader meets.

## Current as of

As `sources.json` pins them: linux `v7.3` (c03c1a14507d), dosfstools `v4.2` (697f7692c951), mtools `4.0.50`, the Microsoft FAT specification `fatgen 1.03`, FreeDOS kernel `ke2046` and FreeDOS format `v0.92a`. Cut-off: linux v2.6.12 and dosfstools v2.11. IDs are permanent.

## State

Every case has one class, which its ID names (`<SET>-<CLASS>-<AREA>-<NNN>`):

- **VAL**, valid: a form the format allows, made by a writer or given its meaning by the defining source. A reader must return the data.
- **DMG**, damage: a form the format forbids that a named cause leaves (an interrupted write, a lost sector, a cut-off image, an older second copy, a named program). The answer names the smallest part that fails and what still reads.
- **GRD**, guard: a value a reader must not trust (a loop, a pointer outside, an impossible size, a length past its container) that makes a careless reader hang, crash, read outside or allocate without limit.
- **CHK**, check: a wrong magic, an unknown version or required feature, or a wrong checksum over sound content, one per kind; with a strict and a lenient answer.

The expected answer of each image is the `expect` block of its manifest in `images/fat/`. It is decided by the first of these that says it: what the build wrote; what the Linux driver, the reference implementation, does; what several unrelated programs agree on. The reference reader is the Linux driver, the reference checker `fsck.fat`. Where it answers otherwise than the expected answer, the disk, the answer or the reader was checked, and the record says which. Windows Server 2025 (its FAT driver and `chkdsk`) and mtools read every disk as outside readers (`readers.tsv`). `expect.tsv` holds every answer that differs from what the reference reader shows, with its reason; `linux-differs.tsv` lists where Linux shows otherwise. What the outside readers and checkers did with each image is in `readers.tsv`; `proven` in a manifest says whether a reader with the case's mistake is caught by the image.

`coverage.md`, written by `checklist.py`, gives the counts: cases by class and area, images, and what each image proves. `gaps.tsv` has no open row. Forms that are not cases stay in `candidates.tsv`.

## Known gaps

- **Excluded variants** (`rules.md` section 1): the Atari ST variant, compressed volume files (DoubleSpace, DriveSpace, Stacker) and UMSDOS.
- **Closed writers:** MS-DOS and Windows FORMAT write no disk here; forms that only they make are field edits described by the specification, with their behaviour in `notes`.
- **Not run:** one route each of FAT-VAL-LABEL-016 (FreeDOS) and FAT-VAL-LABEL-003 (dosfslabel v3.0.15); each case has another route.
- ECMA-107 and ISO/IEC 9293 are not among the sources. No error rate was measured: the set claims none.

## For the next phase

- **Writers** (`writers` in `sources.json`): the Linux FAT driver (`vfat` and `msdos`), dosfstools (`mkfs.fat`, `fsck.fat`, `fatlabel`), mtools, FreeDOS `format` and kernel. `minfo`, `mdir`, `mshowfat` and hex editors are build methods, never writers.
- **Older writers:** the ledger rows with a release in `driver_needed` (mkdosfs v3.0.15 and v3.0.17, dosfslabel v3.0.15, mkfs.fat v4.1).
- **Mount options** (`reader_parameters`): `shortname=`, `codepage=`, `iocharset=`, `utf8`, `tz=`, `usefree`, `check=`, `dotsOK`, `sys_immutable`, `dos1xfloppy`, and `vfat` against `msdos`.
- **Reference reader and checker:** `mount -t vfat -o ro` (and `-t msdos` where a case names it); `fsck.fat -a`, then `fsck.fat -n`, with the verdicts of `rules.md` section 3.

## Features

- `ATTR`: the attribute byte of a directory entry: bits and their combinations.
- `BOOT`: the boot sector: BPB geometry, the FAT type it decides, serial, dirty state, backup boot sector.
- `CHAIN`: the FAT: entries, copies, and the cluster chains in it (free, end, bad, loops, shared clusters).
- `DIR`: directories as lists of entries: end marker, `.` and `..`, nesting, size and chains; the root directory.
- `FILE`: first cluster and size of a file against its chain.
- `FSINFO`: the FSInfo sector: signatures, free count and next-free hint.
- `LABEL`: the volume label in the root directory and in the boot sector.
- `LFN`: long-name slots: ordinals, checksum, UCS-2 content, padding.
- `SFN`: the 8.3 short name: bytes, case flags, the 0x05 lead byte, code page.
- `TIME`: dates and times of a directory entry, the tenths byte.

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
- `linux-differs.tsv`: where Linux shows other than the expected answer, and why.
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
- `ledger.jsonl`: changes of the format over the releases, and the older writer each needs.
- `writer-recipes.jsonl`: writer operations whose results are cases.
- `rule-ok.tsv`: lint findings accepted, with the reason.
- `gaps.tsv`: open gaps; only its header when there are none.
- `system-view.jsonl`: what Windows Server 2025 showed of each image; `system-view-ok.tsv`: the differences from the expected answer that are accepted, with the reason.
- Work tables of the build and the proof, each with a header that names its columns: `break-order.tsv`, `break-shows.tsv`, `case-shows.tsv`, `change-keys.json`, `departures.tsv`, `label-differs.tsv`, `reader-mistakes.tsv`, `refused-trees.tsv`, `siblings.tsv`.
