# VMDK catalog

## Format

VMDK disk files as VMware's desktop products define them: here the container is under test, not what lies on its disk. VMware's technical note "Virtual Disk Format 5.0" (2011) defines it. The answer of an image is the content of its virtual disk by ranges (`rules.md` section 7). Each case in `cases.jsonl` is one form of the file that a reader meets.

### Not read by VMware

**No VMware program has written or read any disk of this set.** None could be had. The disks are made by QEMU (`qemu-img`) and by `vmdk-convert` of VMware's open-source open-vmdk, many of them with a byte edit after that, and were read by QEMU, libvmdk and 7-Zip.

- A case is here only when its answer follows from what was written or from VMware's specification, or, for a few that the specification does not name, when at least two of the three programs agree. For a valid form at least one outside program that did not write the disk also gave the expected data, and two for a form that none of our writers makes.
- Some valid disks are forms that QEMU and `vmdk-convert` write although the specification describes them otherwise, such as a stream without markers before its tables. Their records have the basis `agreed` and say so.
- **Two exceptions.** VMDK-VAL-CHAIN-007 is a parent named by its full path. Only QEMU, which wrote it, reads it, and only after the placeholder in the stored file is replaced by the real path; that was done on Linux, so a path of Windows was not tried. libvmdk's `vmdkmount` joins the path to the child's folder and finds nothing, and 7-Zip reads no child disk. The specification calls this field the path to the parent and, unlike for an extent's file name, does not say that it is relative.
  VMDK-GRD-CHAIN-010 is two disks that name each other as parent. The specification does not speak of such a loop; the answer, a refusal, follows from its description of a chain, which ends in a disk without a parent. No program here gives it: QEMU does not end, `vmdkmount` crashes, and 7-Zip reads no child disk.
- Cases where the programs disagree and the text does not settle it, whose answer would be a guess of what VMware does, or that only the writer confirms are not here. They are in `candidates.tsv` with the reason "waits for VMware"; the disks of those that were built are kept.
- VMware may still treat a disk here in another way than its case says, above all a broken one: the specification says almost nothing about errors. The open questions, each with the command that answers it, are kept with the working files of the project, which are not published.

## Current as of

The sources as `sources.json` pins them. IDs are permanent.

## State

Every case has one class, which its ID names (`<SET>-<CLASS>-<AREA>-<NNN>`):

- **VAL**, valid: a form the format allows, made by a writer or given its meaning by the defining source. A reader must return the data.
- **DMG**, damage: a form the format forbids that a named cause leaves (an interrupted write, a lost sector, a cut-off image, an older second copy, a named program). The answer names the smallest part that fails and what still reads.
- **GRD**, guard: a value a reader must not trust (a loop, a pointer outside, an impossible size, a length past its container) that makes a careless reader hang, crash, read outside or allocate without limit.
- **CHK**, check: a wrong magic, an unknown version or required feature, or a wrong checksum over sound content, one per kind; with a strict and a lenient answer.

The expected answer of each image is the `expect` block of its manifest in `images/vmdk/`. It is decided by the first of these that says it: what the build wrote; VMware's Virtual Disk Format 5.0; what several unrelated programs agree on. What the outside readers and the checker did with each image is in `readers.tsv`; `proven` in a manifest says whether a reader with the case's mistake is caught by the image.

No script writes counts for this set yet; `cases.jsonl` and `images/vmdk/` are the lists. `gaps.tsv` has no open row. Forms that are not cases stay in `candidates.tsv`.

### Sources

- The specification, "Virtual Disk Format 5.0", read on the web. Version 1.1 could not be found in a readable form.
- The code of QEMU, libvmdk, 7-Zip, open-vmdk and VirtualBox (`traces/`). VirtualBox was not run.

### Readers

| Program | Reads | Does not read |
|---|---|---|
| QEMU 11.2.0 (`qemu-img`, `qemu-io`) | every kind here; it also wrote most of the disks | an extent whose line does not say `RW` (it passes over the line and shows a shorter disk); a descriptor that is not at sector 1 |
| libvmdk 20260714 (`vmdkmount`) | sparse, split and stream disks, and chains of them | a `monolithicFlat` disk, sound or not; a header without the newline bytes, also where its flag says that they do not count. It reads a grain marked as zeros as data, without an error |
| 7-Zip 26.07 | sparse, flat and split disks | a child disk; a stream without a marker before its tables, which is what QEMU and `vmdk-convert` write |

Where a program refuses every disk of a kind, its refusal of a broken one is no evidence, and `readers.tsv` says so in the row. On a valid disk its word `error-on-access` also stands for wrong data without an error; the column `shows` tells which.

## Known gaps

- No VMware reading, see above.
- Forms that only ESXi makes are out: COWD (`vmfsSparse`), seSparse, thin disks and raw device mappings. So are encrypted disks. VMDK-VAL-EXTENT-009, a `VMFS` line over a flat file, is in: the specification lists it, and VirtualBox can write it too, by its code.
- One disk names a sector size of 4096 bytes. Its content is tested (VMDK-VAL-DESCRIPTOR-014); the sector size that a reader should report is not, since no program at hand shows one.
- The older releases of the open writers, the variation table and the coverage map are not made.

## For the next phase

- A test copies the files of a fixture to their `place` in an empty folder and opens the `image` ([using-the-sets.md](../../docs/using-the-sets.md)). `lay-out.py` does it, also for the disk with a full path.

## Features

- `DESCRIPTOR`: descriptor text: header keys, disk database (ddb.*) keys incl. geometry, text rules, embedded in a sparse extent or a separate file
- `EXTENT`: extent description lines: access, size, type (FLAT, SPARSE, ZERO, VMFS, VMFSSPARSE, SESPARSE, VMFSRDM, VMFSRAW), file, offset; split files and device/raw mappings
- `HEADER`: hosted sparse extent header (KDMV): version, flags, newline test, capacity, grain size, offsets, unclean shutdown
- `GRAIN`: grain directory, redundant grain directory, grain tables and entries, zero and unallocated grains, grain placement
- `STREAM`: stream-optimized layout: compressed grains, markers (EOS, GT, GD, footer), footer header copy
- `COWD`: ESX/Workstation sparse extent (COWD, vmfsSparse): header, grain directory and tables
- `SESPARSE`: space-efficient sparse extent (seSparse): header, tables, grains
- `CHAIN`: snapshots and parent chains: CID, parentCID, parentFileNameHint, the parent found and read through

COWD and SESPARSE have no case, see "Known gaps".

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
- `expect.tsv`: what the manifests say beyond the records: the exact edits and the second answers, with the reason.
- `readers.tsv`: what each outside reader and checker did with each image (written by `finish.py` of corpus-vmdk).
- `proof-kinds.tsv`: per image and case, how a reader with the case's mistake is caught.
- `checklist.tsv`: per case its home image and marks (`checklist.py`).
- `tally-rules.tsv`: when an image holds a case, over the tally's facts; `facts.md` lists the facts.
- `keys.tsv`: the option keys of the writers; `locators.tsv`: the structures an edit can reach.
- `traces/`: what a writer's or reader's code does per option.
- `runs/`: what each option of the writers gave when it was run.
- `gaps.tsv`: open gaps; only its header when there are none.
