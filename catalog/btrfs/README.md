# Btrfs catalog

## Format

Btrfs, Linux's copy-on-write filesystem with its own volume management: trees of items, subvolumes and snapshots, checksums, compression, and data spread or copied over several devices. The authority is the Linux driver (`sources.json`); there is no published specification, so the driver and its checker decide what is valid. Each case in `cases.jsonl` is one on-disk form that a reader meets.

## Current as of

linux v7.3 and btrfs-progs v7.3, as `sources.json` pins them; past forms back to linux v2.6.31 and btrfs-progs v0.19. IDs are permanent.

## State

Every case has one class, which its ID names (`<SET>-<CLASS>-<AREA>-<NNN>`):

- **VAL**, valid: a form the format allows, made by a writer or given its meaning by the defining source. A reader must return the data.
- **DMG**, damage: a form the format forbids that a named cause leaves (an interrupted write, a lost sector, a cut-off image, an older second copy, a named program). The answer names the smallest part that fails and what still reads.
- **GRD**, guard: a value a reader must not trust (a loop, a pointer outside, an impossible size, a length past its container) that makes a careless reader hang, crash, read outside or allocate without limit.
- **CHK**, check: a wrong magic, an unknown version or required feature, or a wrong checksum over sound content, one per kind; with a strict and a lenient answer.

The expected answer of each image is the `expect` block of its manifest in `images/btrfs/`. It is decided by the first of these that says it: what the build wrote; what the Linux driver, the reference implementation, does; what several unrelated programs agree on. The reference reader is the Linux driver, the reference checker `btrfs check`; `btrfs restore` reads the stored bytes. Where it answers otherwise than the expected answer, the disk, the answer or the reader was checked, and the record says which. `expect.tsv` holds every answer that differs from what the reference reader shows, with its reason; `linux-differs.tsv` lists where Linux shows otherwise. What the outside readers and checkers did with each image is in `readers.tsv`; `proven` in a manifest says whether a reader with the case's mistake is caught by the image.

`coverage.md`, written by `checklist.py`, gives the counts: cases by class and area, images, and what each image proves. `gaps.tsv` has no open row. Forms that are not cases stay in `candidates.tsv`.

## Known gaps

- `not-covered.md`: second values without an image, places where Linux goes wrong, and what the readers contradict.
- Out by decision: zoned volumes, features that need an experimental kernel, volumes before linux v2.6.31, send streams, codec internals.
- The volume with 64 KiB sectors (BTRFS-VAL-SUPER-003) is refused by the build host's kernel; an arm64 kernel reads it.
- Forms that need an old kernel or tool were read in the history, not run. The forms that only WinBtrfs or ntfs2btrfs write were not run either.

## For the next phase

- Build an image through its design: `tools/corpus/phase2/build-design.sh SLUG`.
- BTRFS-VAL-TREE-008, BTRFS-VAL-TREE-012 and BTRFS-GRD-LOG-024 take ten minutes and more: a repair or a mount in them never ends.
- BTRFS-VAL-SUPER-003 is read with `corpus-host-setup/scripts/arm64-read.sh`.
- A replace caught half way must not be followed by a sync. The log root is lost when the driver commits in between: such an image needs few steps and `commit=300`.

## Features

- `LOG` (23 cases): log tree and its replay.
- `SUBVOL` (16 cases): subvolumes, snapshots and their root items.
- `RAID` (22 cases): stripe profiles, copies and rebuilding from parity.
- `DEVICE` (22 cases): device items, several devices, seed and replace.
- `EXTENT` (16 cases): file extent items: inline, regular, preallocated, holes.
- `DIR` (17 cases): directory items and indexes.
- `INODE` (18 cases): inode item: mode, owner, times, flags, device number.
- `SUPER` (15 cases): superblock and its copies.
- `CHUNK` (12 cases): chunk tree and system chunk array: logical to physical.
- `COMPRESS` (13 cases): compressed extents: zlib, LZO, zstd.
- `CSUM` (14 cases): checksums of tree blocks and data.
- `TREE` (13 cases): tree blocks: nodes, leaves, keys, generations.
- `XATTR` (12 cases): extended attribute items, also ACLs.
- `LINK` (6 cases): inode references and hard links.
- `SYMLINK` (7 cases): symlink targets.
- `SPACE` (4 cases): block groups, extent tree, free space, quota and relocation trees.
- `VERITY` (2 cases): fs-verity items.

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
- `dups-decided.tsv`: decisions a rerun must not ask again; so is `sources-skipped.tsv`, the source files set aside.
- `rule-ok.tsv`: lint findings accepted, with the reason.
- `gaps.tsv`: open gaps; only its header when there are none.
- Work tables of the build and the proof, each with a header that names its columns: `accept.tsv`, `change-keys.json`, `departures.tsv`, `long-term.json`, `not-ids.tsv`.
