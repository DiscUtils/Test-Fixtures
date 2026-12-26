# LVM2 catalog

## Format

LVM2, the Linux logical volume manager: physical volumes with a label and a text metadata area, volume groups, and logical
volumes of every segment type lvm2 writes, with the on-disk metadata of the device-mapper targets behind them (thin, cache,
writecache, raid, mirror log, snapshot, integrity, vdo). The authority is lvm2 with the Linux device-mapper targets (class
`reference-implementation`, `sources.json`); thin-provisioning-tools and lvm2's own checks are the checkers. Each case in
`cases.jsonl` is one on-disk form a reader must handle; each invariant in `invariants.jsonl` is one rule every valid volume
obeys, with the edits that break it. A volume is a set of PV images; the content of a logical volume is opaque bytes.

## Current as of

lvm2 `v2_03_44` (78606201edbd), linux `v7.3` (c03c1a14507d), thin-provisioning-tools `v1.3.5` (32d994b7be9a) and vdo `8.3.2.1`
(53a0f58da4e0), as `sources.json` pins them. History from the first release tag of each: lvm2 v2_00_05, linux v2.6.12,
thin-provisioning-tools v0.0.1, vdo 6.1.0.61. Checks passed on 2026-12-24. Accepted at the audit wave limit.

## State

`rules.md` version 2 is in force. Retired: 1 case and 98 invariants, each with its reason and, where there is one, the record that stands in; most of the
  invariants went because no image can show a wrong reader.

- **Cases:** 978: hypothesis 819, reader-only 159; confidence sourced 675, hypothesis 303. 51 are past forms with a
  `superseded_by` link. Build routes: 899 by a writer, 407 by a field edit.
  - By area: CACHE 81, INTEG 100, LABEL 14, LV 46, MDA 66, MIRROR 46, PV 24, PVHDR 52, RAID 129, SEG 39, SNAP 35, TEXT 26, THIN 97, VDO 130, VG 52, WCACHE 41.
  - Reader: reads-as-valid 755, unobserved 121, warn-continue 49, refuses 42, error-on-access 7, read-only-only 3, uses-redundant-copy 1.
- **Invariants:** 292: CACHE 26, INTEG 15, LABEL 7, LV 17, MDA 18, MIRROR 12, PV 10, PVHDR 3, RAID 30, SEG 36, SNAP 15, TEXT 14, THIN 29, VDO 42, VG 6, WCACHE 12.
  - Reader actions (entries): refuses 340, warn-continue 149, not-detected 57, error-on-access 23, goes-read-only 7, read-only-only 6, unobserved 2, uses-redundant-copy 1, crashes 1.
  - Checker actions (entries): report-only 190, not-detected 59, abort 23, unobserved 9, fix-no-loss 1.
- **Breaks:** 416 breaks of 292 rules that are worth an image, and 27 that are not (`how` starts with "No image:"; they stay
  because a break is named by its place in the list). 417 have a recipe in `break-recipes.json` that ran on linux 7.3 with
  lvm2 2.03.44; 301 of these are the recipe of a built image, on a base of the image builder, made so that a wrong reader shows.
  289 rules carry a run's result in `notes`. `break-order.tsv` ranks the
  breaks of the 103 rules with more than one: 95 first choices, 83 really different failures, 49 variants of a failure already listed.
- **Pruned rules:** 415 rows in `pruned.tsv`: rules and breaks a reader has no reason to test (no effect on reading, a write-only
  check, or the same mistake as another), each with the reason and what stands in for it.
- **Ledger:** 73 rows; recorded as older-driver 49, none 12, latest-tools-option 11, latest-driver 1.
- **Variation:** 978 classes over 12 objects; case 672, invariant 136, n/a 107, out-of-limit 63.
- **Map:** on-disk lists 2184 keys, 1535 to records, the rest not relevant with a reason; invariant lists 7687 keys,
  963 to records.
- **IDs are permanent.** The numbers have gaps: a gap is a record that was merged or dropped, and its number is never used again.
  Built images hold these IDs as names of volumes and groups, so `renumber.py` must not be run on this catalog. A new record takes
  a number above the highest ever used in its area: CACHE 255, INTEG 141, INV-CACHE 84, INV-INTEG 62, INV-LABEL 19, INV-LV 48,
  INV-MDA 60, INV-MIRROR 35, INV-PV 24, INV-PVHDR 32, INV-RAID 116, INV-SEG 82, INV-SNAP 39, INV-TEXT 27, INV-THIN 123,
  INV-VDO 175, INV-VG 34, INV-WCACHE 51, LABEL 27, LV 115, MDA 211, MIRROR 119, PV 37, PVHDR 117, RAID 310, SEG 80, SNAP 100, TEXT
  80, THIN 319, V 73, VDO 352, VG 109, WCACHE 71.
- **Audit:** two whole-catalog waves and one targeted wave on the last fixes. Wave 1: 207 auditors, 1040 confirmed findings
  (783 major). Wave 2, live records only: 132 auditors, 78 confirmed (63 major). Targeted: 10 auditors on 100 changed records, 5
  confirmed (3 major). Second pass over the skimmed source slices: 7 auditors, 1
  confirmed (1 major). All are fixed.
- **Blind gap review** (2026-12-24, with the images built): workers who never saw the catalog listed what a reader must handle, others
  compared the lists with the catalog, and judges ruled on what was left. Round 1: 47 slices of the sources (100,504 lines) and three lists
  without a slice, 2476 needs, 588 of them open, 311 groups, 78 gaps (65 major, 13 minor); 18 of the major ones were named by one worker only.
  Round 2, other lenses on the 16 slices (34,365 lines) with four or more major gaps: 638 needs, 75 groups, 9 gaps (7 major, 2 minor), 6 of
  them named by one worker only. Nearly all were disks too weak to show the mistake, not forms without a record. All but one are built (`not-covered.md`).
  Not read: the VDO deduplication index, the code of the lvm2 commands other than `pvck`, the request paths of the thin and cache targets,
  dmeventd, lvmlockd and the devices file.
- **Decisions:** 970 duplicate pairs decided; 1070 source files set aside with a reason.

## Known gaps

- Cases are read from the sources. The image builder's findings of 2026-12-23 and 2026-12-24 (552 images) are worked in; what they left open is in the
  ledger rows whose `notes` start with "Open:", or below.
- No writer at hand for LVM-MDA-034, LVM-MDA-146 and LVM-THIN-297 (a big-endian host), LVM-VDO-324 (the kvdo module of older
  distributions), LVM-THIN-296, LVM-CACHE-243 and LVM-CACHE-244 (older Rust tools whose crates have not been fetched).
- LVM-VDO-132 needs a host with about 69 GiB of free memory, LVM-VDO-133 about 7 GiB.
- The last audit fixes come from source reading. A run should settle first: the interrupted raid states (LVM-RAID-038,
  LVM-RAID-279, LVM-RAID-308, LVM-RAID-309, LVM-RAID-310, LVM-RAID-278), the raid superblock edits (LVM-RAID-054,
  LVM-RAID-065, LVM-RAID-304), vdo sizes and recovery state (LVM-VDO-002, LVM-VDO-043, LVM-VDO-099, LVM-VDO-128, LVM-VDO-139,
  LVM-INV-VDO-012), LVM-THIN-009, LVM-THIN-015, LVM-INV-THIN-012, LVM-PVHDR-011, LVM-PVHDR-054, LVM-PV-033, LVM-PV-035,
  LVM-LV-065, LVM-MIRROR-008, LVM-VG-099, LVM-CACHE-008 and LVM-WCACHE-071.
- LVM-RAID-303: whether lvm2 reports `extent_count` before or after the removed stripes was not seen in a run.
- The second audit wave ran in four rounds (11, 63, 26 and 32 auditors). In its third round, on code that runs but stores nothing on
  disk, 17 of the 26 auditors read only the record index and skimmed their material. That material got no second pass, so this
  round says little about what the catalog lacks there. The slices skimmed in the first two rounds were audited again.
- About 200 records name one place in the sources where the same behaviour may exist at a second; the second place is not listed.

Defaults taken in the unattended run, open to the user's review: the history cut-offs above; an LVM1 volume group converted by
`vgconvert -M2` is allowed as a build intermediate; text edits give their offsets in the base writer's text; `--yes` is implied
for every lvm2 command of a build.

The checks behind "Current as of": `lint-catalog.py --done` on the record files and this README, `check-citations.py` on the
`.jsonl` files, `variation.py --fs lvm --check --done`, `unmapped-anchors.py --fs lvm` (also with the invariant lists) and
`find-dups.py --done --decisions dups-decided.tsv`.

## For the next phase

- **Writers** (`writers` in `sources.json`): lvm2 (all text, labels and headers), the kernel targets (their own metadata, at
  activation and on writes), thin_restore, thin_repair, cache_restore, cache_repair, vdoformat, vdoreadonly, vdoforcerebuild.
  `dmsetup` and byte editors are build methods, never writers.
- **Older writers** (the `older:` eras of the build routes): linux v3.12, v4.4, v4.7, v4.8; lvm2 v2_00_05, v2_00_15, v2_01_10, v2_02_05, v2_02_39, v2_02_43, v2_02_68, v2_02_72, v2_02_83, v2_02_88, v2_02_92, v2_02_93, v2_02_98, v2_02_111, v2_02_117, v2_02_125, v2_02_142, v2_02_168, v2_02_171, v2_02_177, v2_03_02, v2_03_05, v2_03_39; thin-provisioning-tools v0.0.1, v1.0.3; vdo 6.1.0.61, 6.2.0.35, 8.1.0.264.
- **Version survey** (`survey` in `sources.json`): the cut-offs above and the releases that serve each change point.
- **Keep an image before activating it.** 21 ledger rows change form on the first write and 4 on activation; the kernel targets also
  commit at activation, so a break or a dirty state is imaged before the first `vgchange -ay`.
- **One image per rule**, from its first break; a further image only for a break marked `different` in `break-order.tsv`. Each
  break violates one rule, with checksums recomputed unless the checksum is the rule.
- **Breaks that take the host down** (run them in a VM with a time limit): LVM-INV-INTEG-059 and the second break of
  LVM-INV-VDO-114 crash the guest, LVM-INV-THIN-022 hangs it.
- **Settings the result depends on** (`depends_on`): `thin_check` and `cache_check` run on activation unless
  `global/thin_check_executable` or `global/cache_check_executable` is empty, and a failed check refuses the pool before the
  kernel reads it; `devices/md_component_checks` decides whether an md member is skipped; a volume group with one metadata area
  loses what a second one would save.
- **Build host:** `rules.md` section 4. lvm2 needs `devices/use_devicesfile=0` and a filter for loop devices.

## Features

Case features (owning area from `rules.md` section 0):

- `LVM-LABEL` (label): the label sector, its position, checksum and type.
- `LVM-PVHDR` (label): PV header, data and metadata area lists, header extension, bootloader area, alignment.
- `LVM-MDA` (mda): metadata area header, raw locations, circular buffer and wrap, ignored and missing areas, copies across PVs.
- `LVM-TEXT` (text): the text grammar: sections, values, strings, escapes, comments, arrays.
- `LVM-VG` (text): volume group keys, status and flags, seqno, extent size, system id, lock type.
- `LVM-PV` (text): PV entries of a volume group: ids, extents, missing PVs, device hints.
- `LVM-LV` (text): LV keys, status and flags, segment lists, tags, historical LVs.
- `LVM-SEG` (seg): segment entries, linear, striped, zero and error segments, extent arithmetic.
- `LVM-MIRROR` (mirror): the mirror segment type and its disk and core logs.
- `LVM-SNAP` (snap): old snapshots and the persistent exception store, merging, full and invalid snapshots.
- `LVM-THIN` (thin): thin pools and volumes, their btrees and space maps, held root, external origins.
- `LVM-CACHE` (cache): cache, cache-pool and cachevol segments and the dm-cache metadata.
- `LVM-WCACHE` (writecache): the writecache segment type and its on-disk entries.
- `LVM-RAID` (raid): raid0 to raid10 layouts, dm-raid superblock, bitmap, takeover and reshape states.
- `LVM-INTEG` (integrity): integrity segments, dm-integrity superblock, journal, bitmap and tags.
- `LVM-VDO` (vdo): vdo pools and volumes, geometry, super block, block map, slabs, journals, compressed blocks.

Invariant areas (same owners):

- `LVM-INV-LABEL` (label): label position, checksum and type.
- `LVM-INV-PVHDR` (label): PV header fields and area lists.
- `LVM-INV-MDA` (mda): area header, raw locations, text checksum, copies that agree.
- `LVM-INV-TEXT` (text): text syntax and value types.
- `LVM-INV-VG` (text): volume group keys and limits.
- `LVM-INV-PV` (text): PV entries, ids, `pe_start` and extent counts.
- `LVM-INV-LV` (text): LV keys, ids and segment coverage.
- `LVM-INV-SEG` (seg): segment keys, stripe areas, extents inside their PV.
- `LVM-INV-MIRROR` (mirror): mirror legs, regions and the log header.
- `LVM-INV-SNAP` (snap): snapshot links, chunk size, exception store header and areas.
- `LVM-INV-THIN` (thin): thin superblock, btree nodes, space maps and pool keys.
- `LVM-INV-CACHE` (cache): cache superblock, mapping array, dirty and discard bitsets.
- `LVM-INV-WCACHE` (writecache): writecache superblock and entries.
- `LVM-INV-RAID` (raid): raid superblocks, bitmap and image counts.
- `LVM-INV-INTEG` (integrity): integrity superblock, journal and tag settings.
- `LVM-INV-VDO` (vdo): vdo geometry, super block, component states, block map and journals.

## See also

- [rules.md](rules.md): the LVM2 rulings.
- [Record format](../../.claude/skills/_shared/record-format.md), [glossary](../../.claude/skills/_shared/glossary.md),
  [conventions](../../.claude/skills/_shared/conventions.md).
