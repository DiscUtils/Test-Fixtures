# udf catalog

## Format

UDF, the OSTA Universal Disk Format, revisions 1.02, 1.50, 2.00, 2.01, 2.50 and 2.60, with the ECMA-167 volume and file structures beneath it (NSR02 and NSR03): sparable partitions and sparing tables, virtual partitions and the VAT, metadata partitions and the volume recognition sequence. An ISO 9660 bridge's own structures belong to the ISO 9660 set; only their coexistence with UDF is here. ECMA-167 and the OSTA specifications are the format documents; the Linux `fs/udf` driver is the reference reader, and udftools supplies the writers (mkudffs, wrudf, cdrwtool, udflabel) and the checker, `udfinfo`. Each case in `cases.jsonl` is one on-disk form that a reader meets.

## Current as of

Linux v7.3, udftools 2.3, the NetBSD netbsd-10 branch at 867ccd5d, cdrkit 1.1.11, ECMA-167 3rd edition (the 2nd for NSR02) and OSTA UDF 2.60 (with 1.02 to 2.50 read for what differs), as `sources.json` pins them. macOS is in from documentation only. IDs are permanent, gaps included.

## State

Every case has one class, which its ID names (`<SET>-<CLASS>-<AREA>-<NNN>`):

- **VAL**, valid: a form the format allows, made by a writer or given its meaning by the defining source. A reader must return the data.
- **DMG**, damage: a form the format forbids that a named cause leaves (an interrupted write, a lost sector, a cut-off image, an older second copy, a named program). The answer names the smallest part that fails and what still reads.
- **GRD**, guard: a value a reader must not trust (a loop, a pointer outside, an impossible size, a length past its container) that makes a careless reader hang, crash, read outside or allocate without limit.
- **CHK**, check: a wrong magic, an unknown version or required feature, or a wrong checksum over sound content, one per kind; with a strict and a lenient answer.

The expected answer of each image is the `expect` block of its manifest in `images/udf/`. It is decided by the first of these that says it: what the build wrote; the format documents, ECMA-167 and OSTA UDF; what several unrelated programs agree on. The reference reader is the Linux driver; where it and the documents differ, the answer follows the document, Linux's word stands in `readers.tsv` and the record's `notes` name the difference. A disk that a real program wrote needs one outside reader; a form no writer makes needs two that agree, and Windows Server 2025 counts as the second. `expect.tsv` holds every answer that differs from what the reference reader shows, with its reason; `linux-differs.tsv` lists where Linux shows otherwise. What the outside readers and checkers did with each image is in `readers.tsv`; `proven` in a manifest says whether a reader with the case's mistake is caught by the image.

`coverage.md`, written by `checklist.py`, gives the counts: cases by class and area, images, and what each image proves. `gaps.tsv` has no open row. Forms that are not cases stay in `candidates.tsv`.

## Known gaps

- **Not observed:** what `udfinfo` says of UDF-VAL-EXTENT-023 and UDF-VAL-LVID-006.
- **Needs a system the build machine lacks:** NetBSD for every `makefs udf`, `newfs_udf` and `netbsd` route; a big-endian host (UDF-DMG-VAT-013); Linux v3.18 (UDF-VAL-EXTENT-019). Windows and macOS forms are field edits from the standards.
- **ECMA-167 part 5** (record structure) is left out: UDF does not use it.
- **Breaks in one copy only:** UDF-CHK-TAG-004 edits one volume descriptor sequence; a reader that falls back to the other sequence hides the break.
- **Scope choices:** named streams are in though Linux shows none; ICB strategy 4096 and UDF 1.02 forms are in.

## For the next phase

- **Writers** are in `sources.json`. mkudffs and Linux make most forms; cases with only NetBSD writers also have a field-edit route.
- **Older writers to build:** udftools 1.0.0b1, 1.0.0b3, 1.3, 2.0 and 2.2; Linux releases from v2.6.12 to v5.17. No change migrates a volume on mount.
- **Read-write mounts:** a route that writes through Linux needs a block size of at most 4096 and media that Linux mounts writable. A VAT volume mounts read-only.
- **Hangs and crashes:** Linux 7.3 lists some looping folders without end and oopses on UDF-GRD-ICB-017 and -018; give those runs a time limit and a VM of their own.
- **Options:** answers that need a mount option (`anchor=`, `novrs`, `session=`, `lastblock=`, `unhide`) carry it in `depends_on` or `reader_parameters`.

## Features

- `ANCHOR`: anchor volume descriptor pointer.
- `BLOCK`: logical block size and how it is found.
- `DIR`: directories and their file identifier descriptors.
- `EA`: extended attribute space of a file entry.
- `EXTENT`: allocation descriptors, their chains, and data in the ICB.
- `FILE`: file entry and extended file entry: lengths, link count, permissions, owner.
- `FSD`: file set descriptor and root address.
- `ICB`: ICB tag: file types, strategies, indirect entries.
- `LVID`: logical volume integrity descriptor: open state, counts, unique ids.
- `METAPART`: metadata partition: main, mirror and bitmap file.
- `NAME`: compressed names (d-characters, Unicode) and their translation.
- `PMAP`: partition maps of the logical volume.
- `REVISION`: UDF revision numbers and what they allow.
- `SPACE`: space bitmap and space table of a partition.
- `SPARING`: sparing tables and the sparable partition.
- `STREAM`: named streams and stream directories.
- `SYMLINK`: symlink path components.
- `TAG`: descriptor tag: version, checksum, CRC, location.
- `TIME`: timestamps and time zones.
- `VAT`: virtual allocation table.
- `VDS`: volume descriptor sequence and general descriptor rules.
- `VRS`: volume recognition sequence.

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
- Work tables of the build and the proof, each with a header that names its columns: `answers-of.tsv`, `break-hand.json`, `break-plan.tsv`, `break-shows.tsv`, `break-steps.json`, `case-shows.tsv`, `case-steps.json`, `change-keys.json`, `checker-lines.tsv`, `fixture-plan-overrides.tsv`, `phase2-changes.tsv`, `prune-proposal.tsv`, `word-differs.tsv`.
