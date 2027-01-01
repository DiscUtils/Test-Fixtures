# squashfs catalog

## Format

SquashFS 4.0, the compressed read-only filesystem of Linux. The authority is the Linux kernel driver (`linux` `fs/squashfs/`, class `reference-implementation`, `sources.json`); squashfs-tools (mksquashfs, sqfstar, unsquashfs) and squashfs-tools-ng are the writers and the other readers, and `squashfs-tools-ng:doc/format.adoc` is an independent description used as a pointer, never as the authority. SquashFS has no checker. Each case in `cases.jsonl` is one on-disk form that a reader meets.

## Current as of

linux `v7.3` (c03c1a14507d), squashfs-tools `4.7.5` (708c59ae8085) and squashfs-tools-ng `v1.3.2` (667faf69cc35), as `sources.json` pins them, with the cut-off at format 4.0 (linux v2.6.29, squashfs-tools 4.4, squashfs-tools-ng v0.1). IDs are permanent.

## State

Every case has one class, which its ID names (`<SET>-<CLASS>-<AREA>-<NNN>`):

- **VAL**, valid: a form the format allows, made by a writer or given its meaning by the defining source. A reader must return the data.
- **DMG**, damage: a form the format forbids that a named cause leaves (an interrupted write, a lost sector, a cut-off image, an older second copy, a named program). The answer names the smallest part that fails and what still reads.
- **GRD**, guard: a value a reader must not trust (a loop, a pointer outside, an impossible size, a length past its container) that makes a careless reader hang, crash, read outside or allocate without limit.
- **CHK**, check: a wrong magic, an unknown version or required feature, or a wrong checksum over sound content, one per kind; with a strict and a lenient answer.

The expected answer of each image is the `expect` block of its manifest in `images/squashfs/`. It is decided by the first of these that says it: what the build wrote; what the Linux driver, the reference implementation, does; what several unrelated programs agree on. The reference reader is the Linux driver; `unsquashfs` reads every image too. Where it answers otherwise than the expected answer, the disk, the answer or the reader was checked, and the record says which. Folders that several cases share are described in `merged.tsv`. `expect.tsv` holds every answer that differs from what the reference reader shows, with its reason; `linux-differs.tsv` lists where Linux shows otherwise. What the outside readers and checkers did with each image is in `readers.tsv`; `proven` in a manifest says whether a reader with the case's mistake is caught by the image.

`coverage.md`, written by `checklist.py`, gives the counts: cases by class and area, images, and what each image proves. `gaps.tsv` has no open row. Forms that are not cases stay in `candidates.tsv`.

## Known gaps

- **Compression:** by the scope ruling, one sample per compressor (gzip, lzma, lzo, xz, lz4, zstd), the options block and the option fields the kernel reads are cases; encoder settings and stream internals are out.
- **Left out on purpose** (`candidates.tsv`): forms that another case tests by the same mistake, or that no writer makes, such as inode number 0xFFFFFFFF, or a folder index count of 65,535, which takes Linux more than 30 minutes to walk.
- **Readers that are not graded:** where squashfs-tools-ng or unsquashfs differ from the kernel, records say so in `notes` only.
- **Vendor forks** (OpenWrt and firmware mksquashfs variants) are not sources; their forms count as damage.

## For the next phase

- **Build host:** WSL Ubuntu 24.04 with linux v7.3 in the QEMU/KVM build VM, its kernel built with every squashfs compressor, xattrs and the XZ BCJ decoders; squashfs-tools 4.7.5 and squashfs-tools-ng v1.3.2 in `/opt/corpus`. A case whose `reader_parameters` names `kconfig:<SYMBOL>` needs a second kernel of the same tag.
- **Older writers:** mksquashfs 4.4; lzma images come from squashfs-tools-ng, and the v7.3 kernel refuses them.
- **Reader run:** `mount -t squashfs -o ro,loop`, then read every file, link and xattr; `unsquashfs -d <dir> <image>` on each image.

## Features

- `COMPRESS` (12 cases: 9 valid, 0 damage, 1 guard, 2 check): compressor id, compressor options and compressed streams.
- `DIR` (29 cases: 14 valid, 0 damage, 14 guard, 1 check): directory listings and the index of extended directories.
- `FILE` (26 cases: 17 valid, 0 damage, 9 guard, 0 check): data blocks of a file: block list, start, holes, shared blocks.
- `FRAG` (17 cases: 9 valid, 0 damage, 8 guard, 0 check): fragment table and fragment blocks.
- `INODE` (20 cases: 14 valid, 0 damage, 5 guard, 1 check): inode records: type, mode, link count, time.
- `META` (9 cases: 7 valid, 0 damage, 2 guard, 0 check): metadata blocks and references into them.
- `NAME` (11 cases: 11 valid, 0 damage, 0 guard, 0 check): bytes and length of file names.
- `OWNER` (15 cases: 8 valid, 0 damage, 7 guard, 0 check): id table and the owners that it gives.
- `SPECIAL` (8 cases: 8 valid, 0 damage, 0 guard, 0 check): device nodes, FIFOs and sockets.
- `SUPER` (14 cases: 8 valid, 0 damage, 4 guard, 2 check): superblock: version, flags, table positions.
- `SYMLINK` (12 cases: 12 valid, 0 damage, 0 guard, 0 check): symlink targets.
- `XATTR` (34 cases: 19 valid, 0 damage, 14 guard, 1 check): extended attribute table, lists and values.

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
- `checklist.tsv`: per case its home image and marks; `coverage.md` is the report with the counts (`checklist.py`).
- `fixture-plan.tsv`: which image serves which case; `fixture-plan.md` says the same in prose.
- `designs/`: the build design of each image.
- `tally-rules.tsv`: when an image holds a case, over the tally's facts; `facts.md` lists the facts.
- `keys.tsv`: the option keys of the writers; `locators.tsv`: the structures an edit can reach.
- `traces/`: what a writer's or reader's code does per option.
- `variation.tsv`: whether the list is complete: each object and dimension, and the case that holds it.
- `map.tsv`: each item of the lists taken from the sources, with its case or the reason it has none.
- `ledger.jsonl`: changes of the format over the releases, and the older writer each needs.
- `dups-decided.tsv`: decisions a rerun must not ask again; so is `sources-skipped.tsv`, the source files set aside.
- `rule-ok.tsv`: lint findings accepted, with the reason.
- `gaps.tsv`: open gaps; only its header when there are none.
- Work tables of the build and the proof, each with a header that names its columns: `break-order.tsv`, `break-plan.tsv`, `break-shows.tsv`, `case-shows.tsv`, `image-proofs.tsv`, `merged.tsv`, `not-ids.tsv`, `reader-siblings.tsv`, `word-differs.tsv`.
