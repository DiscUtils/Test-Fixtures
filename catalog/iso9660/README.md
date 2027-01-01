# iso9660 catalog

## Format

ISO 9660, the filesystem of CD-ROM and of most `.iso` files, with its extensions Joliet and Rock Ridge (on SUSP), zisofs, multi-session discs and El Torito boot records. The authorities are ECMA-119 6th edition, which holds Joliet as its Annex C, and for the extensions SUSP 1.12, Rock Ridge 1.12 and El Torito 1.0 (`sources.json`). Zisofs has no such document: its cases rest on libisofs `doc/` and on the programs. There is no checker. Each case in `cases.jsonl` is one on-disk form that a reader meets.

## Current as of

The sources as `sources.json` pins them: Linux v7.3, libisofs and xorriso 1.5.8.pl02, mkisofs 2024-03-21, genisoimage 1.1.11, libarchive 3.8.12 and the netbsd-10 branch. IDs are permanent.

## State

Every case has one class, which its ID names (`<SET>-<CLASS>-<AREA>-<NNN>`):

- **VAL**, valid: a form the format allows, made by a writer or given its meaning by the defining source. A reader must return the data.
- **DMG**, damage: a form the format forbids that a named cause leaves (an interrupted write, a lost sector, a cut-off image, an older second copy, a named program). The answer names the smallest part that fails and what still reads.
- **GRD**, guard: a value a reader must not trust (a loop, a pointer outside, an impossible size, a length past its container) that makes a careless reader hang, crash, read outside or allocate without limit.
- **CHK**, check: a wrong magic, an unknown version or required feature, or a wrong checksum over sound content, one per kind; with a strict and a lenient answer.

The expected answer of each image is the `expect` block of its manifest in `images/iso9660/`. It is decided by the first of these that says it: what the build wrote; the standards above; what several unrelated programs agree on. Linux `fs/isofs/` is the reference reader. The right reader `isoread.py` differs from Linux on many discs, as Linux reads no path table, no interleaved file, no enhanced tree, no attribute record and no boot catalog. A disc that a real program wrote needs one outside reader (bsdtar, xorriso, 7-Zip, isoinfo); a form that no writer makes needs two that agree. Windows Server 2025 (cdfs.sys) read 120 of the 121 discs as `.iso` files (`iso9660-val-dir-018` only as the disc before it). readers.tsv has its word on the 59 discs whose form it shows; the other discs hold a form that it does not show, or it went wrong on them, and have no Windows row. `expect.tsv` holds every answer that differs from what the reference reader shows, with its reason. What the outside readers and checkers did with each image is in `readers.tsv`; `proven` in a manifest says whether a reader with the case's mistake is caught by the image.

`coverage.md`, written by `checklist.py`, gives the counts: cases by class and area, images, and what each image proves. `gaps.tsv` has no open row. Forms that are not cases stay in `candidates.tsv`.

## Known gaps

- **What Windows shows:** the Joliet tree, else the primary one; no Rock Ridge, zisofs, enhanced tree, boot catalog or date of an attribute record, and of a file the first session alone. It has no row on `iso9660-val-vd-008` and `-009` (it shows the Joliet tree whatever the choice of tree), `iso9660-val-vd-025` (it names the file from the Joliet tree) or `iso9660-val-dirs-65536` (its listing stopped).
- xorriso leaves duplicate, unsorted identifiers in the relocation directory of ISO9660-VAL-RELOC-006, against ECMA-119.
- NetBSD and macOS were not run: what notes say of NetBSD rests on its code. Rock Ridge 1.09 and 1.10 are not in the sources.

## For the next phase

- A reader's boot entries are compared by `boot` in `expect`; the listing does not show them.
- iso9660-val-dirs-65536 is slow to list (its build needs `CORPUS_CASE_LIMIT=900`); iso9660-val-files-huge and iso9660-val-zisofs-huge are sparse discs with files of many gigabytes: read them by range.
- No Linux writer makes blocks below 2048 bytes, interleaved files or extended attribute records: field edits make them.
- On an image file Linux takes no session number: a later session is reached with `sbsector=`. `bsdtar` shows an image that its ISO reader rejects as an empty archive with exit 0.
- Give each reader a time limit: xorriso does not end within a minute on the session chain of ISO9660-GRD-SESSION-009.

## Features

- `DIR`: Directory records, their extents, sector ends, order, depth, and file flags.
- `ELTORITO`: Boot records, boot catalogs, boot images and the entry forms.
- `ENHANCED`: The enhanced volume descriptor (ISO 9660:1999) and its tree.
- `FILE`: File sections, large and empty files, shared and unusual extents, extended attribute records.
- `INTERLEAVE`: Files recorded in interleaved mode: unit and gap.
- `JOLIET`: The Joliet descriptor, its escape sequences, its tree and identifiers.
- `NAME`: Identifiers of the plain tree: levels, version numbers, relaxed names.
- `PATHTABLE`: Path tables, for a reader that uses them.
- `RELOC`: Relocated directories (CL, PL, RE).
- `RRATTR`: Mode, owner, links, device numbers, times, sparse files (PX, PN, TF, SF).
- `RRNAME`: Alternate names (NM) and the old RR entry.
- `SESSION`: The sessions of a multisession disc.
- `SUSP`: System use entries: SP, ER, CE, ST.
- `SYMLINK`: Symbolic links (SL).
- `TIME`: Dates of directory records and descriptors.
- `VD`: Volume descriptors, logical block sizes, and the choice of a tree.
- `ZISOFS`: Zisofs compressed files.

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
- `dups-decided.tsv`: decisions a rerun must not ask again; so is `sources-skipped.tsv`, the source files set aside.
- `rule-ok.tsv`: lint findings accepted, with the reason.
- `gaps.tsv`: open gaps; only its header when there are none.
- Work tables of the build and the proof, each with a header that names its columns: `accept.tsv`, `departures.tsv`, `not-ids.tsv`, `second-observations/`.
