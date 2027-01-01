---
name: corpus-exfat
description: The exFAT catalog's own scripts and guidance for the disk format conformance corpus - the plug-in the common tools load, the anchor and list extractors, the keys and locators tables, the parser, the designs and the after-build checks. Use this with corpus-discover, corpus-build or corpus-consume whenever the format is exFAT, exfatprogs or fuse-exfat - to fetch exFAT sources, rerun an exFAT extractor, build or check an exFAT image, or read or change an exFAT key or locator.
---

# exFAT: the catalog's scripts and guidance

The shared skills (corpus-pipeline, corpus-discover, corpus-build, ...) say what to do for any format; this skill holds what is exFAT's own. The catalog is
`catalog/exfat/` on branch `corpus-exfat`. TexFAT is out, except how a plain reader treats such a volume. FAT12, FAT16 and FAT32 are another format.

## Sources

`catalog/exfat/sources.json`: Microsoft's exFAT specification (the authority: a Markdown file of the public documentation repository at a fixed commit, downloaded once
to `exfat-spec/bc82a65f/`), linux `fs/exfat/`, exfatprogs, and relan's `exfat` (FUSE driver and tools). Fetch the git trees with `tools/corpus/common/fetch-sources.sh --fs exfat`.

## Scripts (`scripts/`)

| Script | What it does |
|---|---|
| `plugin.py` | The plug-in of the common tools |
| `anchors/spec_layout.py` | The specification's structure tables, defined values and MUST sentences (Markdown tables, which `spec-anchors.py` does not read) |
| `anchors/struct_fields.py`, `constants.py` | Fields of every on-disk struct (libclang) and the flags, types and limits of linux, exfatprogs and relan's exfat |
| `anchors/tool_options.py`, `mount_ioctls.py` | The recipe lists: options of every tool, mount options, ioctls |
| `invariants/cscan.py`, `fsck_problems.py`, `reader_checks.py` | The lists of checks: the problems fsck.exfat reports and the checks of each reader (`cscan.py` is their C scanner) |
| `make-keys.py`, `make-locators.py` | `catalog/exfat/keys.tsv` and `locators.tsv` from the lists |
| `phase2.py`, `designlib.py` | The plug-in of the build engine; how a design is written |
| `make-designs.py` | The designs: `try` (WSL as root), `plan`, `registry`, `readmes`, `list` |
| `records.py`, `cases_records.py`, `cases_volumes.py`, `cases_edited.py` | What each image holds: edits of plain volumes from the records, whole volumes, valid forms made by edits |
| `exfatread.py`, `exfatedit.py` | The right reader, which also names the cases whose forbidden form a volume holds (`--check`); the field editor |
| `against-linux.py`, `record-departures.py` | After a build: the right reader against the views; the edits against the records |
| `wrongreaders.py`, `mistakes.py` | What a reader with one mistake shows of each image (`catalog/exfat/proof-kinds.tsv`); run it before `expect.py` |
| `judged.py` | Whether the manifest's answer catches a mistake (`catalog/exfat/reader-mistakes.tsv`); a row with `proven` in `expect.tsv` rests on it |

The tally part is `tools/corpus/common/tally_exfat.py`; it parses the disk with `exfatread.py`, and `exfat:check.broken` is what that finds.

## Names on the disks

A case's folder `/cases/<name>` keeps the name its image was built with; `catalog/exfat/names.tsv` says which case that is (`designlib.folder`,
`fixturelib.case_folder`). A folder that no case has is part of its image all the same: the designs make it with `Image.bare`.

## Build commands (conventions section 4)

The allow-list for fixture steps.

| Where | Allowed |
|---|---|
| In the build VM, on the mounted volume | `mkdir mv rm rmdir truncate touch sync mount umount` (only the fixture's device at `$MOUNT`), `$CONTENT`, `$FSOP` |
| On the host, on the unmounted image | `mkfs.exfat fsck.exfat tune.exfat exfatlabel defrag.exfat`, relan's `mkexfatfs exfatlabel exfatattrib exfatfsck`, with `$IMG` |
