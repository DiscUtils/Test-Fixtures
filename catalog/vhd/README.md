# VHD catalog

## Format

VHD disk files: here the container is under test, not what lies on its disk. The VHD specification 1.0 (Microsoft, 2006) defines it, and Windows is the reference reader. The answer of an image is the content of its virtual disk by ranges (`rules.md` section 7). Each case in `cases.jsonl` is one form of the file that a reader meets.

## Current as of

The sources as `sources.json` pins them. IDs are permanent.

## State

Every case has one class, which its ID names (`<SET>-<CLASS>-<AREA>-<NNN>`):

- **VAL**, valid: a form the format allows, made by a writer or given its meaning by the defining source. A reader must return the data.
- **DMG**, damage: a form the format forbids that a named cause leaves (an interrupted write, a lost sector, a cut-off image, an older second copy, a named program). The answer names the smallest part that fails and what still reads.
- **GRD**, guard: a value a reader must not trust (a loop, a pointer outside, an impossible size, a length past its container) that makes a careless reader hang, crash, read outside or allocate without limit.
- **CHK**, check: a wrong magic, an unknown version or required feature, or a wrong checksum over sound content, one per kind; with a strict and a lenient answer.

The expected answer of each image is the `expect` block of its manifest in `images/vhd/`. It is decided by the first of these that says it: what the build wrote; the VHD specification 1.0 (Microsoft, 2006); what several unrelated programs agree on. Windows is the reference reader; `system-view.jsonl` holds what it gave, and `system-view-ok.tsv` its accepted differences. `expect.tsv` holds every answer that differs from what the reference reader shows, with its reason. What the outside readers and checkers did with each image is in `readers.tsv`; `proven` in a manifest says whether a reader with the case's mistake is caught by the image.

No script writes counts for this set yet; `cases.jsonl` and `images/vhd/` are the lists. `gaps.tsv` has no open row. Forms that are not cases stay in `candidates.tsv`.

## Known gaps

- A reader with the case's mistake was run on every disk and fails its expected answer (`proof-kinds.tsv`). Where it crashes or does not end instead of giving wrong data, `proven` is false in the manifest: the answer is right all the same.
- The older releases of the open writers, the variation table and the coverage map are not made.

## For the next phase

- A test copies the files of a fixture to their `place` in an empty folder and opens the `image` ([using-the-sets.md](../../docs/using-the-sets.md)).

## Features

- `FOOTER`: hard disk footer at the file end and its copy at offset 0
- `HEADER`: dynamic disk header ("cxsparse")
- `BAT`: block allocation table and the placement of blocks
- `BITMAP`: sector bitmap of a block and the data sectors it marks
- `PARENT`: parent identity, parent locators and the differencing chain
- `SIZE`: disk size, geometry and file length (fixed layout included)
- `SPLIT`: split disk: an image stored in consecutive pieces (.vhd, .v01, ...)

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
- `expect.tsv`: answers that differ from what the reference reader shows, with the reason.
- `readers.tsv`: what each outside reader and checker did with each image (`readers-table.py`, from the observations).
- `proof-kinds.tsv`: per image and case, how a reader with the case's mistake is caught.
- `checklist.tsv`: per case its home image and marks (`checklist.py`).
- `tally-rules.tsv`: when an image holds a case, over the tally's facts; `facts.md` lists the facts.
- `keys.tsv`: the option keys of the writers; `locators.tsv`: the structures an edit can reach.
- `traces/`: what a writer's or reader's code does per option.
- `gaps.tsv`: open gaps; only its header when there are none.
- `system-view.jsonl`: what Windows Server 2025 showed of each image; `system-view-ok.tsv`: the differences from the expected answer that are accepted, with the reason.
