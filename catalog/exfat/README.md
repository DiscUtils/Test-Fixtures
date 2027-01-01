# exFAT catalog

## Format

exFAT, file system revision 1.00, as Microsoft's published specification defines it (the authority, `sources.json`). TexFAT is out, except how a plain reader treats such a volume. Each case in `cases.jsonl` is one on-disk form that a reader meets.

## Current as of

The specification at documentation commit `bc82a65f`, linux v7.3, exfatprogs 1.4.5, relan's exfat v1.4.0 and FatFs R0.16, as `sources.json` pins them; the version survey goes back to linux v5.7, exfatprogs 1.0.1 and exfat v1.0.0. IDs are permanent.

## State

Every case has one class, which its ID names (`<SET>-<CLASS>-<AREA>-<NNN>`):

- **VAL**, valid: a form the format allows, made by a writer or given its meaning by the defining source. A reader must return the data.
- **DMG**, damage: a form the format forbids that a named cause leaves (an interrupted write, a lost sector, a cut-off image, an older second copy, a named program). The answer names the smallest part that fails and what still reads.
- **GRD**, guard: a value a reader must not trust (a loop, a pointer outside, an impossible size, a length past its container) that makes a careless reader hang, crash, read outside or allocate without limit.
- **CHK**, check: a wrong magic, an unknown version or required feature, or a wrong checksum over sound content, one per kind; with a strict and a lenient answer.

The expected answer of each image is the `expect` block of its manifest in `images/exfat/`. It is decided by the first of these that says it: what the build wrote; the specification; what several unrelated programs agree on. Where the specification is silent, the order is Windows, then Linux: Windows Server 2025 (exfat.sys) read every disk (reader `windows` in `readers.tsv`), and the Linux driver with `fsck.exfat` is the reader of the build. Two disks that Windows wrote itself are second images of valid cases (exfat-val-windows, exfat-val-windows-pulled). `expect.tsv` holds every answer that differs from what the reference reader shows, with its reason; `linux-differs.tsv` lists where Linux shows otherwise. What the outside readers and checkers did with each image is in `readers.tsv`; `proven` in a manifest says whether a reader with the case's mistake is caught by the image.

`coverage.md`, written by `checklist.py`, gives the counts: cases by class and area, images, and what each image proves. `gaps.tsv` has no open row. Forms that are not cases stay in `candidates.tsv`.

## Known gaps

- `not-covered.md`: second values without an image, routes not taken, and cases that no wrong reader proves.
- EXFAT-GRD-UPCASE-013 and -015: the answer is Linux's, which refuses the volume because a read fails and not because it tests the entry.
- Not run: the FatFs routes of EXFAT-VAL-FILE-004, EXFAT-VAL-LABEL-006 and EXFAT-VAL-NAME-005, the 386318-file route of EXFAT-VAL-DIR-009, and `defrag.exfat`. What relan's driver and checker do with the breaks is read from their source.
- A FAT32 volume formatted over an exFAT one has no record: telling formats apart is not an exFAT reader's task.

## For the next phase

- Rebuild one image: `make-designs.py try SLUG`, then `tools/corpus/phase2/build-design.sh SLUG`.
- `exfat-val-chain-009` needs a VM of 4 GiB (`CORPUS_VM_MEM=4G`, `CORPUS_VM_LIMIT=900`).
- relan's FUSE driver runs in WSL without root only from the changed build `exfat-user`; its `exfatfsck` never ends on a folder loop.
- `fsck.exfat -y` is the repair run; `-s` exits 1 on a sound volume.

## Features

- `BITMAP` (8 cases): the allocation bitmap and the free count from it.
- `BOOT` (26 cases): the boot sector, volume flags, boot checksum and the backup boot region.
- `CHAIN` (16 cases): the FAT, cluster chains and NoFatChain runs.
- `DIR` (17 cases): a directory as a list of entries, its size, end and nesting, and the root's system entries.
- `ENTRY` (11 cases): the entry set of a file, its checksum, secondary entries and attribute bits.
- `FILE` (6 cases): data length, valid data length and first cluster of a file.
- `LABEL` (12 cases): the volume label entry and the volume GUID entry.
- `NAME` (12 cases): File Name entries, name length and name hash.
- `TIME` (10 cases): timestamps, 10 ms fields and UTC offsets.
- `UPCASE` (13 cases): the up-case table, its place, compression and checksum.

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
- `dups-decided.tsv`: decisions a rerun must not ask again; so is `sources-skipped.tsv`, the source files set aside.
- `rule-ok.tsv`: lint findings accepted, with the reason.
- `gaps.tsv`: open gaps; only its header when there are none.
- `system-view.jsonl`: what Windows Server 2025 showed of each image; `system-view-ok.tsv`: the differences from the expected answer that are accepted, with the reason.
- Work tables of the build and the proof, each with a header that names its columns: `accept.tsv`, `break-shows.tsv`, `departures.tsv`, `jobs/`, `reader-mistakes.tsv`.
