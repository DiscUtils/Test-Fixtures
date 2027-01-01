# ext4 catalog

## Format

ext4, the Linux extended filesystem, with its jbd2 journal and the ext3 forms the ext4 driver still reads. The authority is the Linux kernel driver (`linux`, class `reference-implementation`, `sources.json`); e2fsprogs supplies the official tools and the checker, `e2fsck`. Each case in `cases.jsonl` is one on-disk form that a reader meets, with its own image where it is broken.

## Current as of

linux `v7.3` (c03c1a14507d) and e2fsprogs `v1.47.4` (7ee1d505ef3b), as `sources.json` pins them, with the version cut-off at linux v2.6.28 and e2fsprogs v1.41.0. IDs are permanent: an ID that went is never given again.

## State

Every case has one class, which its ID names (`<SET>-<CLASS>-<AREA>-<NNN>`):

- **VAL**, valid: a form the format allows, made by a writer or given its meaning by the defining source. A reader must return the data.
- **DMG**, damage: a form the format forbids that a named cause leaves (an interrupted write, a lost sector, a cut-off image, an older second copy, a named program). The answer names the smallest part that fails and what still reads.
- **GRD**, guard: a value a reader must not trust (a loop, a pointer outside, an impossible size, a length past its container) that makes a careless reader hang, crash, read outside or allocate without limit.
- **CHK**, check: a wrong magic, an unknown version or required feature, or a wrong checksum over sound content, one per kind; with a strict and a lenient answer.

The expected answer of each image is the `expect` block of its manifest in `images/ext4/`. It is decided by the first of these that says it: what the build wrote; what the Linux driver, the reference implementation, does; what several unrelated programs agree on. The reference reader is the Linux driver, the reference checker `e2fsck`. Where it answers otherwise than the expected answer, the disk, the answer or the reader was checked, and the record says which. Each disk has one view, taken after the replay of its journal where it has one. `expect.tsv` holds every answer that differs from what the reference reader shows, with its reason. What the outside readers and checkers did with each image is in `readers.tsv`; `proven` in a manifest says whether a reader with the case's mistake is caught by the image.

`coverage.md`, written by `checklist.py`, gives the counts: cases by class and area, images, and what each image proves. `gaps.tsv` has no open row. Forms that are not cases stay in `candidates.tsv`.

## Known gaps

- `not-covered.md` names the forms without a disk of their own, with the reason.
- The verity signature forms have no disk: the build kernel has no CONFIG_FS_VERITY_BUILTIN_SIGNATURES.
- EXT4-DMG-LINK-003 has no lenient answer: its inode reads whole, but each of its 65,536 names would need rows.
- The traces do not follow quota-tools (`quotacheck`, `quotaon`, `setquota`).
- Not read by the blind gap review: mballoc, the extent status cache, `dquot.c`, most of the kernel's VFS side, tdb and other helpers. Single gaps are still to be expected, above all in combinations of old features.

## For the next phase

- **Writers** (`writers` in `sources.json`): the ext4 driver, the ext3 driver up to v4.3, mke2fs, tune2fs, e2fsck, resize2fs, e2fsdroid, fuse2fs, e4defrag, e2undo. debugfs and byte editors are build methods, never writers.
- **Older writers:** cases that name an `older:` era need ext4 driver releases from v2.6.28 to v6.19, the ext3 driver, or e2fsprogs releases from v1.41.0 to v1.47.3; the ledger's `driver_needed` names each.
- **Migrating mounts:** keep an image of every form whose later form is reached by mounting or checking it.
- **Mount options:** answers that depend on a mount option carry it in `depends_on` (mostly `errors=`).
- **Build notes:** debugfs (v1.43 to v1.47.4) copies the journal UUID with the wrong stride, so it cannot write the journal-v3 UUID form. Blocks above the host page size mount from linux v6.19 with CONFIG_TRANSPARENT_HUGEPAGE, never with encryption.

## Features

- `ACL`: POSIX ACL value in an attribute.
- `BLOCKMAP`: direct and indirect block pointers, and holes of a file.
- `CASEFOLD`: case-insensitive directories: folding and hash.
- `CRYPT`: encryption contexts, encrypted names and contents.
- `CSUM`: metadata checksums and their seed.
- `DIR`: linear directory blocks and their entries.
- `EXTENT`: extent tree of an inode.
- `FASTCOMMIT`: fast-commit area of the journal and its tags.
- `GROUP`: block groups: descriptors, bitmaps, inode tables, clusters, volume geometry.
- `HTREE`: hashed directory index.
- `INLINE`: file or directory data inside the inode.
- `INODE`: inode record: size, mode, owner, project, flags, extra fields, Hurd fields; quota.
- `JOURNAL`: jbd2 journal and its replay.
- `LINK`: link counts and the names of an inode.
- `NAME`: bytes and length of file names.
- `SPECIAL`: device nodes, FIFOs and sockets.
- `SUPER`: superblock: feature flags (also after conversion), state, orphan list, MMP.
- `SYMLINK`: fast and slow symlink targets.
- `TIME`: inode timestamps and their extra bits.
- `VERITY`: fs-verity descriptor and Merkle tree.
- `XATTR`: extended attributes in the inode, a block or an EA inode.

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
- `ledger.jsonl`: changes of the format over the releases, and the older writer each needs.
- `writer-recipes.jsonl`: writer operations whose results are cases.
- `dups-decided.tsv`: decisions a rerun must not ask again; so is `sources-skipped.tsv`, the source files set aside.
- `rule-ok.tsv`: lint findings accepted, with the reason.
- `gaps.tsv`: open gaps; only its header when there are none.
- Work tables of the build and the proof, each with a header that names its columns: `answers-of.tsv`, `build-check.tsv`, `change-keys.json`, `fixture-set.md`, `long-term.json`, `observe-again-seen.txt`, `observe-again.tsv`, `packing-fixture2.json`, `packing-pilot.json`, `packing-sample.groups.json`, `packing-sample.json`, `triggers/`, `word-decisions.tsv`, `word-differences.tsv`.
