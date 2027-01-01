# XFS catalog

## Format

XFS, versions 4 and 5 (CRC), with the realtime device and the external log device. The authority is the Linux kernel driver (`sources.json` pins it); xfsprogs supplies the official tools and the checker, `xfs_repair`, and the XFS design documents describe the layout. Each case in `cases.jsonl` is one on-disk form that a reader meets, with its own image where it is broken.

## Current as of

linux `v7.3` (c03c1a14507d), xfsprogs-dev `v7.3.0` (e02d0a8efd81) and xfs-documentation `v2025-04-08` (7d07fb949b0f), as `sources.json` pins them, with xfstests-dev `v2026.12.07`. IDs are permanent: an ID that went is never given again.

## State

Every case has one class, which its ID names (`<SET>-<CLASS>-<AREA>-<NNN>`):

- **VAL**, valid: a form the format allows, made by a writer or given its meaning by the defining source. A reader must return the data.
- **DMG**, damage: a form the format forbids that a named cause leaves (an interrupted write, a lost sector, a cut-off image, an older second copy, a named program). The answer names the smallest part that fails and what still reads.
- **GRD**, guard: a value a reader must not trust (a loop, a pointer outside, an impossible size, a length past its container) that makes a careless reader hang, crash, read outside or allocate without limit.
- **CHK**, check: a wrong magic, an unknown version or required feature, or a wrong checksum over sound content, one per kind; with a strict and a lenient answer.

The expected answer of each image is the `expect` block of its manifest in `images/xfs/`. It is decided by the first of these that says it: what the build wrote; what the Linux driver, the reference implementation, does; what several unrelated programs agree on. The reference reader is the Linux driver, the reference checker `xfs_repair`. Where it answers otherwise than the expected answer, the disk, the answer or the reader was checked, and the record says which. `expect.tsv` holds every answer that differs from what the reference reader shows, with its reason; `linux-differs.tsv` lists where Linux shows otherwise. What the outside readers and checkers did with each image is in `readers.tsv`; `proven` in a manifest says whether a reader with the case's mistake is caught by the image.

`coverage.md`, written by `checklist.py`, gives the counts: cases by class and area, images, and what each image proves. `gaps.tsv` has no open row. Forms that are not cases stay in `candidates.tsv`.

## Known gaps

- **Not in an image:** the forms in `candidates.tsv` with the state `open`. Version 1 directories are out of scope.
- **Zoned device:** zoned forms need a zoned block device; loop devices on files report no zones.
- **Writer recipes:** there is no `writer-recipes.jsonl`; operations of `xfs_repair` and `mkfs.xfs` configuration files are not recorded as recipes.

## For the next phase

- **Older writers:** cases name `older:` eras: the xfs driver of Linux 2.6.12, 2.6.20, 3.10 (also a 32-bit build), 4.1, 5.4 and 6.17, mkfs.xfs 1.3.0 and xfsprogs-dev commit 906b762f.
- **Breaks:** `break-table.tsv` and `breaks/` say how each broken image was made and what Linux and `xfs_repair` did with it.

## Features

- `ACL`: POSIX ACL values in attributes.
- `AG`: allocation groups: headers, free-space, reverse-map and reference-count trees.
- `DIR`: directories in every form, from short form to node.
- `EXTENT`: extents of a file fork, as a list or a tree.
- `INOBT`: the inode btree and the free inode btree.
- `INODE`: inode records: versions, flags, times, counts; metadata inodes.
- `LOG`: the log and its replay: records, items, intents, clean and dirty states.
- `REALTIME`: the realtime device, its extents and groups.
- `SPECIAL`: device nodes, FIFOs and sockets.
- `SUPER`: the superblock: version and feature bits, geometry; quota flags; metadump images.
- `SYMLINK`: symlink targets, inline and remote.
- `XATTR`: extended attributes in every form, and parent pointers.
- `ZONED`: the zoned realtime section.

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
- Work tables of the build and the proof, each with a header that names its columns: `audit-skipped.tsv`, `break-decisions.tsv`, `break-images/`, `break-places.tsv`, `break-seconds.tsv`, `break-table.tsv`, `breaks/`, `case-steps.json`, `change-keys.json`, `departures.tsv`, `long-term.json`, `prune-proposal.tsv`, `siblings.tsv`, `word-differs.tsv`.
