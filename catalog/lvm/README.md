# LVM2 catalog

## Format

LVM2, the Linux logical volume manager: physical volumes with a label and a text metadata area, volume groups, and logical volumes of every segment type lvm2 writes, with the on-disk metadata of the device-mapper targets behind them (thin, cache, writecache, raid, mirror log, snapshot, integrity, vdo). The authority is lvm2 with the Linux device-mapper targets (class `reference-implementation`, `sources.json`); thin-provisioning-tools and lvm2's own checks are the checkers. A volume is a set of PV images; the content of a logical volume is opaque bytes. Each case in `cases.jsonl` is one on-disk form that a reader meets.

## Current as of

lvm2 `v2_03_44` (78606201edbd), linux `v7.3` (c03c1a14507d), thin-provisioning-tools `v1.3.5` (32d994b7be9a) and vdo `8.3.2.1` (53a0f58da4e0), as `sources.json` pins them; history from lvm2 v2_00_05, linux v2.6.12, thin-provisioning-tools v0.0.1 and vdo 6.1.0.61. IDs are permanent.

## State

Every case has one class, which its ID names (`<SET>-<CLASS>-<AREA>-<NNN>`):

- **VAL**, valid: a form the format allows, made by a writer or given its meaning by the defining source. A reader must return the data.
- **DMG**, damage: a form the format forbids that a named cause leaves (an interrupted write, a lost sector, a cut-off image, an older second copy, a named program). The answer names the smallest part that fails and what still reads.
- **GRD**, guard: a value a reader must not trust (a loop, a pointer outside, an impossible size, a length past its container) that makes a careless reader hang, crash, read outside or allocate without limit.
- **CHK**, check: a wrong magic, an unknown version or required feature, or a wrong checksum over sound content, one per kind; with a strict and a lenient answer.

The expected answer of each image is the `expect` block of its manifest in `images/lvm/`. It is decided by the first of these that says it: what the build wrote; what lvm2 and the Linux device-mapper targets, the reference implementation, do; what several unrelated programs agree on. The reference reader is the Linux driver with lvm2; the checkers are `pvck`, `vgck`, `thin_check`, `cache_check` and `vdoaudit`. Where it answers otherwise than the expected answer, the disk, the answer or the reader was checked, and the record says which. Where Linux refuses a volume the format allows, the answer is what a right reader returns, and `linux-differs.tsv` says why Linux does not. `expect.tsv` holds every answer that differs from what the reference reader shows, with its reason; `linux-differs.tsv` lists where Linux shows otherwise. What the outside readers and checkers did with each image is in `readers.tsv`; `proven` in a manifest says whether a reader with the case's mistake is caught by the image.

`coverage.md`, written by `checklist.py`, gives the counts: cases by class and area, images, and what each image proves. `gaps.tsv` has no open row. Forms that are not cases stay in `candidates.tsv`.

## Known gaps

- About 200 records name one place in the sources where the same behaviour may exist at a second; the second place is not listed.
- Defaults taken in the unattended run, open to review: the history cut-offs above; an LVM1 volume group converted by `vgconvert -M2` is allowed as a build intermediate; text edits give their offsets in the base writer's text.

## For the next phase

- **Writers** (`writers` in `sources.json`): lvm2, the kernel targets, thin_restore, thin_repair, cache_restore, cache_repair, vdoformat, vdoreadonly, vdoforcerebuild. `dmsetup` and byte editors are build methods, never writers.
- **Older writers** (the `older:` eras of the routes): linux v3.12, v4.7, v4.8; lvm2 releases from v2_00_05 to v2_03_39; thin-provisioning-tools v0.0.1; vdo 6.1.0.61, 6.2.0.35, 8.1.0.264.
- **Keep an image before activating it:** the kernel targets commit at activation, so a break or a dirty state is imaged before the first `vgchange -ay`.
- **Settings the result depends on** (`depends_on`): `thin_check` and `cache_check` run on activation unless their executables are set empty; `devices/md_component_checks`; the number of metadata areas.
- **Build host:** `rules.md` section 4. lvm2 needs `devices/use_devicesfile=0` and a filter for loop devices.

## Features

- `CACHE` (28 cases: 24 valid, 1 damage, 0 guard, 3 check): dm-cache volumes and their metadata.
- `INTEGRITY` (33 cases: 25 valid, 3 damage, 0 guard, 5 check): dm-integrity superblock, tags and journal.
- `LABEL` (7 cases: 5 valid, 0 damage, 0 guard, 2 check): label sector: place, type, offset of the PV header.
- `LV` (21 cases: 20 valid, 0 damage, 1 guard, 0 check): logical volume section of the text.
- `MDA` (22 cases: 18 valid, 2 damage, 0 guard, 2 check): metadata area: header, raw locations, ring buffer, checksums.
- `MIRROR` (18 cases: 15 valid, 2 damage, 0 guard, 1 check): old mirror segments and their log.
- `PV` (11 cases: 10 valid, 1 damage, 0 guard, 0 check): physical volume section of the text.
- `PVHEADER` (18 cases: 16 valid, 2 damage, 0 guard, 0 check): PV header on the disk, its area lists and extension.
- `RAID` (69 cases: 58 valid, 9 damage, 0 guard, 2 check): raid segments and the dm-raid superblock.
- `SEGMENT` (15 cases: 14 valid, 0 damage, 0 guard, 1 check): segments: linear, striped, and their mapping.
- `SNAPSHOT` (22 cases: 19 valid, 0 damage, 1 guard, 2 check): old snapshots and their exception store.
- `TEXT` (29 cases: 27 valid, 0 damage, 0 guard, 2 check): grammar of the metadata text.
- `THIN` (40 cases: 36 valid, 1 damage, 0 guard, 3 check): thin pools and their metadata trees.
- `VDO` (48 cases: 40 valid, 1 damage, 1 guard, 6 check): VDO pools: geometry, super block, block map, compression.
- `VG` (21 cases: 20 valid, 1 damage, 0 guard, 0 check): volume group section of the text.
- `WRITECACHE` (13 cases: 10 valid, 1 damage, 0 guard, 2 check): dm-writecache volumes and their metadata.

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
- Work tables of the build and the proof, each with a header that names its columns: `break-changes.jsonl`, `break-forms.tsv`, `break-order.tsv`, `break-recipes.json`, `case-words.tsv`, `change-keys.json`, `design-sources.tsv`, `direct-tables.tsv`, `long-term.json`, `word-differs.tsv`.
