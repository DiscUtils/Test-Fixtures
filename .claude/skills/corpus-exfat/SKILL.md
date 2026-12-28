---
name: corpus-exfat
description: The exFAT catalog's own scripts and guidance for the disk format conformance corpus - the plug-in the common tools load, the anchor extractors, and the keys and locators tables. Use this with corpus-discover, corpus-invariants, corpus-version-survey, corpus-audit or corpus-build whenever the format is exFAT, exfatprogs or fuse-exfat - to fetch exFAT sources, rerun an exFAT extractor, or read or change an exFAT key or locator.
---

# exFAT: the catalog's scripts and guidance

The shared skills (corpus-pipeline, corpus-discover, ...) say what to do for any format; this skill holds what is exFAT's own. The
catalog is `catalog/exfat/` on branch `corpus-exfat`. TexFAT is out, except how a plain reader treats such a volume. FAT12, FAT16
and FAT32 are another format.

## Sources

`catalog/exfat/sources.json`: Microsoft's exFAT specification (the authority: a Markdown file of the public documentation repository at a fixed commit,
downloaded once to `exfat-spec/bc82a65f/`), linux `fs/exfat/`, exfatprogs, and relan's `exfat` (FUSE driver and tools). Fetch the git trees with
`tools/corpus/common/fetch-sources.sh --fs exfat`.

## Scripts (`scripts/`)

| Script | What it does |
|---|---|
| `plugin.py` | `TREES`, `INCLUDE_ROOTS`, `BLOCK_IO`, `WRITER_COMMAND`, `SAMPLE_FILE`, `derived_names`, `CORE_WRITERS`, `VOLUME_KINDS` |
| `anchors/spec_layout.py` | The specification's structure tables, its defined values and its rule sentences (Markdown tables, which `spec-anchors.py` does not read) |
| `anchors/struct_fields.py`, `constants.py` | Fields of every on-disk struct (libclang) and the flags, types and limits of linux, exfatprogs and relan's exfat |
| `anchors/tool_options.py`, `mount_ioctls.py` | The recipe lists: options of every tool, mount options, ioctls |
| `invariants/cscan.py`, `fsck_problems.py`, `reader_checks.py` | The rule lists: the problems fsck.exfat reports and the checks of each reader (`cscan.py` is their C scanner) |
| `make-keys.py`, `make-locators.py` | `catalog/exfat/keys.tsv` and `locators.tsv` from the lists |
| `phase2.py`, `designlib.py`, `make-designs.py` | The plug-in of the build tools; the designs: `try`, `tables`, `plan`, `registry`, `readmes` |
| `records.py`, `cases_records.py`, `cases_volumes.py`, `cases_edited.py` | What each image holds: the broken ones and plain edits from the records, whole volumes, valid forms made by edits |
| `exfatread.py`, `exfatedit.py` | The right reader and rule checker; the field editor |
| `against-linux.py`, `record-departures.py` | After a build: the right reader against the views; the edits against the records |
| `wrongreaders.py`, `mistakes.py` | What a reader with one mistake shows of each image (`catalog/exfat/proof-kinds.tsv`); run it before `expect.py` |

## Build commands (conventions section 4)

The allow-list for fixture steps; Phase 2 confirms it with the first fixture.

| Where | Allowed |
|---|---|
| In the build VM, on the mounted volume | `mkdir mv rm rmdir truncate touch sync mount umount` (only the fixture's device at `$MOUNT`), `$CONTENT`, `$FSOP` |
| On the host, on the unmounted image | `mkfs.exfat fsck.exfat tune.exfat exfatlabel defrag.exfat`, relan's `mkexfatfs exfatlabel exfatattrib exfatfsck`, with `$IMG` |
