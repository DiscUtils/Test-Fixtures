---
name: corpus-btrfs
description: The Btrfs catalog's own scripts and guidance for the disk format conformance corpus - the plug-in the common tools load, the anchor extractors, and the scripts that write the keys and locators tables. Use this with corpus-discover, corpus-invariants or corpus-build whenever the format is Btrfs.
---

# Btrfs: the catalog's scripts and guidance

The shared skills say what to do for any format; this skill holds what is Btrfs's own. The catalog is `catalog/btrfs/`, its scope and
rulings are in `catalog/btrfs/rules.md`.

## Scripts (`scripts/`)

| Script | What it does |
|---|---|
| `plugin.py` | The source trees (linux, btrfs-progs), release tags and patterns for the common tools |
| `anchors/struct_fields.py`, `anchors/constants.py` | The on-disk lists: struct fields with offsets, constants |
| `anchors/tool_options.py`, `anchors/kernel_recipe.py` | The recipe lists: tool options, mount options, ioctls |
| `make-keys.py`, `make-locators.py` | `catalog/btrfs/keys.tsv` and `locators.tsv` from the lists |

## Build commands

The allow-list of build commands (conventions section 4) is written when Phase 2 starts. So far known: `mkfs.btrfs`, `btrfstune`,
`btrfs-convert`, `btrfs` (`subvolume`, `property`, `device`, `replace`, `filesystem`) and the common file commands.
