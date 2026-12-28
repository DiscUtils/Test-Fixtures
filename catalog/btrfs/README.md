# Btrfs catalog

## Format

Btrfs, Linux's copy-on-write filesystem with its own volume management: trees of items, subvolumes and snapshots, checksums, compression, and data
spread or copied over several devices. The authority is the Linux driver (`sources.json`); there is no published specification, so the driver and its
checker decide what is valid. The cases are the forms a reader must handle; the rules are what every valid volume obeys, each with the edit that breaks it.

## Current as of

linux v7.3 and btrfs-progs v7.3, 2026-12-28, accepted at the wave limit; past forms back to linux v2.6.31 and btrfs-progs v0.19.

## State

### Fixtures

- **Images:** 210 fixtures (80 valid, 130 broken), 376 disks, all built clean, 76 MB as stored in `images/btrfs` of the image store. `fixture-plan.md` lists them.
- **Held:** all 209 cases and all 121 rules (`checklist.tsv`, `coverage.md`).
- **Expected answers:** each manifest has its `expect` block, one answer for each case. Where Linux itself goes wrong, `linux-differs.tsv` says so and `expect.tsv` has the right answer; `not-covered.md` lists the places.
- **Right reader:** `btrfsread.py` agrees with Linux on every image but for the rows of `linux-differs.tsv`.
- **Wrong readers:** `mistakes.py` and `mistakes_valid.py`; of 341 pairs of image and case, 141 show other data and 108 catch a needless refusal. The rest is in `proof-kinds.tsv` and `not-covered.md`.
- **Checks that need words:** `written.py` has one `differs`: BTRFS-DEV-006 writes the file `second` to the other of two cloned volumes, and the view is that of the first.

### Records

- `rules.md` version 2 (2026-12-28): version 1 and the user's two answers before the audit.
- 209 live cases and 121 live rules, all complete. Four rules are retired since their images were built, more records were left out before (`pruned.tsv`). The IDs are fixed.

| Area | Cases | Rules |
|---|---|---|
| volume | 11 | 11 |
| tree | 10 | 12 |
| chunk | 55 | 23 |
| dir | 18 | 24 |
| inode | 30 | 9 |
| file | 28 | 19 |
| subvol | 19 | 9 |
| csum | 9 | 9 |
| log | 23 | 2 |
| space | 6 | 3 |

- Confidence of the cases: 206 `sourced`, 3 `hypothesis`.
- Rules by what the reference reader does: it refuses in most, gives an error when the object is read in about a quarter, and notices nothing in 22 (in three more the result depends on the path).
- `variation.tsv`: 16 objects, every class with a case or a rule. `map.tsv`: 708 anchor keys, 89 of them `not-relevant` with a reason.
- `ledger.jsonl`: 23 changes over time; 12 past forms can be made with today's programs, 11 need an older writer.
- The build lines of the cases were run on v7.3, and most volumes were mounted and read back: `traces/pilot-runs.md`, `traces/stage2-runs.md`. The breaks of all
  rules were applied and read (`traces/break-runs.md`); the builds ran the repairs too.
- Source coverage: every file is read or in `sources-skipped.tsv`; the last readings gave no new form.

### Audit, 2026-12-28

- Excess first: 48 cases retired before the first wave, since a kept case catches their mistake (each names it in `moved_to`). A second judge kept 3 of 51 candidates.
- Waves over the whole catalog, each with a fix round and a targeted wave on what it changed:

| Wave | Auditors | Confirmed, major | Confirmed, minor | Targeted wave after it: auditors, major |
|---|---|---|---|---|
| 1 | 14 | 4 | 2 | 4, 2 |
| 2 | 16 | 7 | 3 | 2, 1 |
| 3 | 14 | 3 | 2 | 2, 1 |

- Twins of wave 1: one confirmed finding in their slices, by one twin only, too few for an estimate. The auditors named no further case as excess.
- They read 74 of 354 slices of the sources (70,000 of 348,000 lines), and nearly every record once. The rest was read in Phase 1 only.
- Sampled audit of the reduction and the fix rounds of the waves, 91 of 263 changes: 7.5% wrong (95% interval 1.5 to 13.4), 2.1% seriously (0 to 5.8). Rows of `variation.tsv` were the worst (3 of 15), so all 83 changed
  rows were read again and 13 corrected.
- Blind gap review, one round: 26 workers, 23 of them over 47,000 lines, 1,635 needs, 285 not plainly held, 188 groups; 27 confirmed (17 major, 10 minor): 26 made an existing record wider, one is a new case
  (BTRFS-SB-011). 24 of the 27 were named by one or two workers only, so more of this kind is likely left. The new forms were made and read in the VM, except the one of mkfs.btrfs v4.14.
- A last short review by another model, of the whole result: 11 findings, 9 of them led to corrections in 14 records and two traces.
- A fault that came back three times, a break that names a file its base does not make, was searched for by script; the 17 rules found were checked and corrected where wrong.

## Known gaps

- `not-covered.md`: second values without an image, places where Linux goes wrong, and cases that no wrong reader proves.
- Out by decision: zoned volumes, features that need an experimental kernel, volumes before linux v2.6.31, send streams, codec internals.
- The volume with 64 KiB sectors (BTRFS-SB-003) is refused by the build host's kernel. An arm64 kernel read it by hand, so the build has no view of it.
- That v7.3 mounts a volume written by v2.6.31 was not tried; no such image is at hand.
- Volumes made by btrfs-convert: one form of today's tool (BTRFS-FILE-013) and one of an old release (BTRFS-TREE-010); no further reader mistake could be named.
- Forms that need an old kernel or tool were read in the history, not run.
- Structures that only a writer needs have at most one case and one rule each. The old inode cache of a real old kernel is refused by v7.3 (by its sources, not run); BTRFS-INODE-015 holds the part Linux reads. Device statistics and the old inode cache have a case and no rule: no break of theirs
  can be named that a reader meets. Device extents have neither: every volume holds them, and no reader needs them.
- The forms that only WinBtrfs or ntfs2btrfs write are cases where Linux and its checker accept them, else rules. Neither program was run.

## For the next phase

- Published as the releases `btrfs-1` and `btrfs-2` (`docs/using-the-sets.md` says how to fetch them).
- Rebuild one image: `make-designs.py try SLUG`, then `tools/corpus/phase2/build-design.sh SLUG` (many: through `batch.py`); afterwards `make-designs.py readmes`, `against-linux.py`, `record-departures.py`, `wrongreaders.py` and `expect.py images/btrfs`.
- A line of `accept.tsv` reaches a build only through the design, so `try` comes first.
- BTRFS-INV-TREE-008, BTRFS-INV-TREE-012 and BTRFS-INV-LOG-002 take ten minutes and more: a repair or a mount in them never ends.
- BTRFS-SB-003 is read with `corpus-host-setup/scripts/arm64-read.sh`; the older writers are the rows of `/opt/corpus/env-btrfs.tsv`, their designs are in `cases_old.py`.
- A replace that is caught half way must not be followed by a sync: it would be finished by then.
- The log root is lost when the driver commits in between. Such an image needs few steps and `commit=300`.

## Features

Case features (owning area from `rules.md` section 0):

- `BTRFS-SB` (volume): super block, its copies, sizes, feature bits, flags, label, backup roots.
- `BTRFS-TREE` (tree): tree blocks, levels, item order, the root tree, items to step over.
- `BTRFS-CHUNK` (chunk): system chunk array, chunk items, address translation, block group types.
- `BTRFS-RAID` (chunk): each profile's stripes, copies and parity, damaged and missing copies.
- `BTRFS-DEV` (chunk): device items and the set of devices.
- `BTRFS-DIR` (dir): directory entries by name and by index, names, types.
- `BTRFS-LINK` (dir): inode references, extended references, hard links, parents.
- `BTRFS-INODE` (inode): inode items, special files, times, flags, orphans.
- `BTRFS-SYMLINK` (inode): targets.
- `BTRFS-XATTR` (inode): attributes, ACLs, properties.
- `BTRFS-FILE` (file): inline, regular and preallocated extents, holes, shared and partly used extents, converted volumes.
- `BTRFS-COMP` (file): compressed extents per method and their framing.
- `BTRFS-VERITY` (file): files with verity.
- `BTRFS-SUBVOL` (subvol): root items, references, snapshots, default and deleted subvolumes.
- `BTRFS-CSUM` (csum): checksum types, checksum items, data without checksums.
- `BTRFS-LOG` (log): log trees and the content after their replay.
- `BTRFS-SPACE` (space): accounting structures a reader steps over.

Invariant areas:

- `BTRFS-INV-SB` (volume): magic, sizes, levels, feature bits, flags, label, position of the super block.
- `BTRFS-INV-TREE` (tree): header, item bounds, key order, levels, parent and child.
- `BTRFS-INV-CHUNK` (chunk): chunk items and the system chunk array.
- `BTRFS-INV-RAID` (chunk): stripe counts of a profile.
- `BTRFS-INV-DEV` (chunk): device items and device membership.
- `BTRFS-INV-DIR` (dir): directory entry items.
- `BTRFS-INV-LINK` (dir): inode references and link counts.
- `BTRFS-INV-INODE` (inode): mode, flags and size of the inode item.
- `BTRFS-INV-SYMLINK` (inode): the target's extent and size.
- `BTRFS-INV-XATTR` (inode): attribute items.
- `BTRFS-INV-FILE` (file): extent items, their order and bounds.
- `BTRFS-INV-COMP` (file): compressed lengths and streams.
- `BTRFS-INV-VERITY` (file): descriptor and hash tree.
- `BTRFS-INV-SUBVOL` (subvol): root items and root references.
- `BTRFS-INV-CSUM` (csum): checksums of blocks and data.
- `BTRFS-INV-LOG` (log): the log root.
- `BTRFS-INV-SPACE` (space): one rule per accounting structure.

## See also

- [rules.md](rules.md)
- [record format](../../.claude/skills/_shared/record-format.md), [glossary](../../.claude/skills/_shared/glossary.md), [conventions](../../.claude/skills/_shared/conventions.md)
