---
name: corpus-btrfs
description: The Btrfs catalog's own scripts and guidance for the disk format conformance corpus - the plug-ins the common tools load, the right reader, the field editor, the designs of the images, the wrong readers and the list extractors. Use this with corpus-discover, corpus-build or corpus-consume whenever the format is Btrfs.
---

# Btrfs: the catalog's scripts and guidance

The shared skills say what to do for any format; this skill holds what is Btrfs's own. The catalog is `catalog/btrfs/`, its scope and rulings are in `catalog/btrfs/rules.md`.

**Folders inside the images.** A disk keeps the folder names of the day it was built: `/cases/<name>` may bear a case's older name. `catalog/btrfs/names.tsv` translates. A script
takes a case's folder from there (`designlib.FOLDERS`, the engine's `case_dirs`), never from its ID.

## Scripts (`scripts/`)

| Script | What it does |
|---|---|
| `plugin.py` | The source trees (linux, btrfs-progs), release tags and patterns for the common tools |
| `anchors/struct_fields.py`, `anchors/constants.py`, `anchors/tool_options.py`, `anchors/kernel_recipe.py` | The lists: struct fields and constants; tool options, mount options, ioctls |
| `make-keys.py`, `make-locators.py` | `keys.tsv` and `locators.tsv` from the lists |
| `btrfsread.py` | The right reader, from raw images; `--check` prints the broken rules by case name, `--list` the files |
| `btrfscheck.py`, `btrfslog.py` | The format's rules as checks over a volume; the log trees and their replay |
| `btrfsedit.py` | The field editor of unmounted images, in the words of the records |
| `phase2.py`, `ops.py` | The build engine's plug-in; file operations that no allowed program does (`$OPS`) |
| `designlib.py`, `planned.py`, `cases_*.py` | How a design is written; the plan of the images with their tally rules; the designs' steps |
| `breaks.py`, `breaks_volume.py`, `breaks_tree.py` | The broken forms made by an edit: base and edits of each case; `ALSO` in `breaks.py`: what else a break breaks |
| `make-designs.py` | Tries the designs in a VM boot and writes them, `fixture-plan.*`, `rule-ok.tsv` and the readmes' purposes; `--check` compares the tables with the catalog |
| `record-departures.py` | The designs of the built images against their records' routes |
| `mistakes.py`, `mistakes_valid.py`, `wrongreaders.py` | Readers with one mistake each, run on the stored images against every right answer (also `lenient` and `also`): they write `proof-kinds.tsv`, from which `expect.py` sets `proven`. Run it after each rebuild, then `expect.py` |
| `against-linux.py` | The right reader against what Linux showed (`linux-differs.tsv`) |

The image tally is `tools/corpus/common/tally_btrfs.py`; it reads with `btrfsread.py`, so a rule's name there is the case's name, or plain words where no case breaks the rule.

## Build commands

Beside the engine's common file commands: `mkfs.btrfs`, `btrfstune`, `btrfs-convert`, `btrfs` (`balance`, `device`, `filesystem`, `property`, `qgroup`, `quota`, `replace`,
`scrub`, `subvolume`), `chgrp`, and `$OPS`, `$FSOP`, `$CONTENT`, `$BTRFSEDIT`.

Older versions that some records need: btrfs-progs 4.14 (`BTRFS-VAL-CHUNK-005`) and 4.1 (`BTRFS-VAL-TREE-010`), Linux 5.10's btrfs driver (`BTRFS-VAL-LOG-020`).
