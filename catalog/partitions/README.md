# Partition tables catalog

## Format

Partition tables on a disk: the MBR with extended and logical partitions, GPT with its protective MBR and backup copy, the Apple partition map (APM), and disks that hold more than one of them. The UEFI specification 2.11 defines GPT. MBR has no standard: Microsoft's description and the UEFI text come first, then what two unrelated programs agree on. Apple's *Inside Macintosh* and Apple's own code define APM (`rules.md` section 0). The answer of an image is its list of partitions with the bytes inside, not files. Each case in `cases.jsonl` is one on-disk form that a reader meets.

## Current as of

UEFI 2.11 (and EFI 1.10 for what older disks hold), linux v7.3, util-linux v2.42.4, parted v3.8, gptfdisk 1.0.10, pdisk, grub 2.12, edk2, FreeBSD, Apple's IOStorageFamily, *Inside Macintosh: Devices*, TN2166 and Microsoft's "How Basic Disks and Volumes Work", as `sources.json` pins them. The cut-off is linux v2.6.12. IDs are permanent.

## State

Every case has one class, which its ID names (`<SET>-<CLASS>-<AREA>-<NNN>`):

- **VAL**, valid: a form the format allows, made by a writer or given its meaning by the defining source. A reader must return the data.
- **DMG**, damage: a form the format forbids that a named cause leaves (an interrupted write, a lost sector, a cut-off image, an older second copy, a named program). The answer names the smallest part that fails and what still reads.
- **GRD**, guard: a value a reader must not trust (a loop, a pointer outside, an impossible size, a length past its container) that makes a careless reader hang, crash, read outside or allocate without limit.
- **CHK**, check: a wrong magic, an unknown version or required feature, or a wrong checksum over sound content, one per kind; with a strict and a lenient answer.

The expected answer of each image is the `expect` block of its manifest in `images/partitions/`. It is decided by the first of these that says it: what the build wrote; the documents above; what several unrelated programs agree on. Linux is the reference reader; a disk that a real program wrote needs one outside reader, a form that no writer makes two that agree (`readers.tsv`; `readers-notread.tsv` says per image and reader whether it confirms the expected list, or why it cannot). `expect.tsv` holds every answer that differs from what the reference reader shows, with its reason; `linux-differs.tsv` lists where Linux shows otherwise. What the outside readers and checkers did with each image is in `readers.tsv`; `proven` in a manifest says whether a reader with the case's mistake is caught by the image.

`coverage.md`, written by `checklist.py`, gives the counts: cases by class and area, images, and what each image proves. `gaps.tsv` has no open row. Forms that are not cases stay in `candidates.tsv`.

## Known gaps

- PARTITIONS-VAL-APM-006, PARTITIONS-VAL-GPT-019, -021 and -029: Linux does not give the expected list; other programs do (`readers.tsv`).
- PARTITIONS-GRD-GPT-032: the header CRC stays as it was, since no CRC over a HeaderSize of 4 GiB can be made; `lint-catalog.py` reports it.
- PARTITIONS-VAL-GPT-025: no source says what a reader makes of half a surrogate pair at the end of a name; the first 35 characters are compared.
- Two partitions with the same GUID have no record: the specification calls the outcome indeterminate.
- Not run: the routes of `fixparts`, FreeBSD's `gpart` and Disk Utility; their forms are made by field edits.

## For the next phase

- Build host: WSL with the tools of `.claude/skills/corpus-partitions/scripts/build-tools.sh`; reader: the build VM, which attaches images with 512 and with 4096-byte sectors.
- PARTITIONS-VAL-APM-010, PARTITIONS-VAL-MBR-010, -022, -025 and PARTITIONS-VAL-GPT-012 are sparse disks of 1 to 3 TiB.
- The answer to compare is a list of partitions with their content hashes (`rules.md` section 7).

## Features

- `APM` (16 cases): the driver descriptor record and the map entries.
- `GPT` (39 cases): the protective and hybrid MBR, the two headers and the entry arrays.
- `MBR` (39 cases): the sector at LBA 0 with its four entries; the extended partition and its chain of boot records.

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
- `designs/`: the build design of each image.
- `tally-rules.tsv`: when an image holds a case, over the tally's facts; `facts.md` lists the facts.
- `keys.tsv`: the option keys of the writers; `locators.tsv`: the structures an edit can reach.
- `traces/`: what a writer's or reader's code does per option.
- `variation.tsv`: whether the list is complete: each object and dimension, and the case that holds it.
- `map.tsv`: each item of the lists taken from the sources, with its case or the reason it has none.
- `dups-decided.tsv`: decisions a rerun must not ask again; so is `sources-skipped.tsv`, the source files set aside.
- `rule-ok.tsv`: lint findings accepted, with the reason.
- `gaps.tsv`: open gaps; only its header when there are none.
- Work tables of the build and the proof, each with a header that names its columns: `jobs/`, `readers-notread.tsv`.
