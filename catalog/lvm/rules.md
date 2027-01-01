# Rules for `lvm` records

**Version:** 3, 2026-12-30 (version 1 frozen 2026-12-19). **Record format:** version 6. **Changes** (one line per later version:
number, date, the decision, the migration):

- 2, 2026-12-22, corrections of fact from the sources and the first runs, open to the user's review: section 3 (exit 64 of
  `thin_check` and `cache_check`, `--file` of `pvck --repair`, read-only mode before `vdoforcerebuild`) and section 4 (`--yes`
  is implied). Records with the old values are changed with the fixes of audit wave 1.
- 3, 2026-12-30, the records follow record format 6 and the renaming of SI-144 (names, class limits); no ruling changes.

The record, its vocabulary, placement and the general rulings are in `.claude/skills/_shared/record-format.md`, at the version
above. This file holds only what is specific to `lvm`. A rule marked (user, date) is a user decision and is not reopened by a
worker, reviewer or settler.

## 0. Run facts

- Sources (`catalog/lvm/sources.json`), under `${CORPUS_SRC:-$HOME/.cache/corpus-src}/<name>/<version>`: `lvm2` (newest
  release tag), `linux` v7.3 (`drivers/md/`: the device-mapper targets lvm2's segment types use, md RAID personalities and
  bitmaps, `dm-vdo/`; `include/uapi/linux/raid/`; `Documentation/admin-guide/device-mapper/`), `thin-provisioning-tools`
  (newest release tag), `vdo` userspace (newest release tag). Authority: `lvm2` with the Linux device-mapper targets, class
  `reference-implementation` (user, 2026-12-19).
- One catalog for LVM2: a volume is a set of physical volumes (PV images) holding one or more volume groups; the catalog covers
  the LVM2 label and PV header, the metadata areas and the text metadata, every segment type lvm2 writes, and the on-disk
  metadata of the device-mapper targets those segment types use.
- Cut-off: the oldest LVM2 release tag in lvm2's git history (format_text era), named by the version survey; the kernel
  targets from the tag each appeared in.
- Areas (the `area` field) and the case features they own:
  - `label`: `LVM-LABEL` (the label sector: scan position in the first four sectors, label header, checksum, type), `LVM-PVHDR`
    (PV header: UUID, device size, data and metadata area lists, the PV header extension, bootloader areas, data alignment).
  - `mda`: `LVM-MDA` (metadata area header, raw locations, the circular buffer, wrap-around, committed and precommitted slots,
    ignored and missing mdas, mda copies across PVs).
  - `text`: `LVM-TEXT` (the text grammar: sections, values, strings and escaping, comments, numbers, arrays), `LVM-VG` (VG
    section keys, status and flags, seqno, extent size, max sizes, tags, system id, lock type), `LVM-PV` (PV entries of a VG:
    ids, pe_start, pe_count, missing, ext version, tags), `LVM-LV` (LV keys, status and flags, segments list, historical LVs,
    tags, creation info).
  - `seg`: `LVM-SEG` (segment entries and the plain segment types: linear, striped, zero, error, free and unknown; stripe areas,
    PV and LV areas, extent arithmetic).
  - `mirror`: `LVM-MIRROR` (the mirror segment type and the dm-log disk log and core log forms).
  - `snap`: `LVM-SNAP` (the old snapshot segment type and the dm-snapshot persistent exception store: header, exception
    areas, merging, invalid and full snapshots).
  - `thin`: `LVM-THIN` (thin pool and thin segment types; the thin pool metadata: superblock, mapping and device btrees,
    space maps, held root; external origins).
  - `cache`: `LVM-CACHE` (cache, cache-pool and cachevol segment types; the dm-cache metadata: superblock, mappings, dirty
    bits, discard bitset; policy hints out).
  - `writecache`: `LVM-WCACHE` (the writecache segment type and the dm-writecache on-disk format).
  - `raid`: `LVM-RAID` (raid0/raid0_meta, raid1, raid4, raid5 and raid6 layouts, raid10; the dm-raid superblock, the md bitmap,
    takeover and reshape states, rmeta/rimage pairs).
  - `integrity`: `LVM-INTEG` (the integrity segment type and the dm-integrity on-disk format: superblock, journal, tags).
  - `vdo`: `LVM-VDO` (vdo and vdo-pool segment types and the VDO on-disk format: geometry, super block, layout, slab depot,
    block map, recovery and slab journals, compressed blocks; the UDS index only as far as the target's reading needs it).
  - Cross-area topics: an LV's segment list is `text`'s (`LVM-LV`), each segment's type-specific keys are the owning
    segment area's; a sub-LV (`_tdata`, `_tmeta`, `_rimage`, `_rmeta`, `_cdata`, `_cmeta`, `_vdata`, `_imeta` ...) is the owning
    area's; the extent mapping to PV areas is `seg`'s.
- Audit wave limit: 3 whole-catalog waves, plus one targeted wave on what each fix round touched, at most 4 waves in all
  (default; unattended run).

## 1. Scope

The default scope is conventions section 7, and the goal and its limit are at the top of the conventions.

Format-specific decisions:

- In: PV labels and headers, metadata areas and the text metadata, every segment type lvm2 writes, thin pool metadata, and
  RAID layouts (a reader needs them to find the data) (user, 2026-12-19).
- Cache (dm-cache and dm-writecache): in, as far as reading needs: the mappings and the dirty state, so a reader of a
  writeback cache returns current data. Cache policy hints are out (user, 2026-12-19).
- Out: LVM1 (format1) and the pool format: no current kernel or tool reads them (user, 2026-12-19).
- The payload of a logical volume is opaque bytes (conventions section 7, item 3) (user, 2026-12-19).

## 2. Writers

Record-format section 9. The entries are `writers` in `catalog/lvm/sources.json`.

- Reference writers: `lvm2` (one writer; the command, such as `lvcreate` or `lvconvert`, is a setting of the record's route),
  with `older:` options for past forms (`older:pre-PV-header-extension`, `older:pre-mda_header-change`,
  `older:mirror-log-forms`); the kernel targets as runtime writers of their own metadata (`linux dm-thin`, `linux dm-cache`,
  `linux dm-writecache`, `linux dm-raid/md`, `linux dm-mirror log`, `linux dm-snapshot`, `linux dm-integrity`, `linux dm-vdo`);
  `thin-provisioning-tools thin_restore`, `thin_repair`, `cache_restore`, `cache_repair`; `vdoformat`.
- Common writers and foreign creators: `thin-provisioning-tools thin_metadata_pack`.
- Reference reader: `linux device-mapper` (the targets, with lvm2's scan and activation building the tables).
- Debugging tools of this format (never writers; build methods): `pvck --dump`, `vgcfgbackup`, `lvs`/`pvs`/`vgs` reports,
  `dmsetup table`/`status`, `thin_dump`, `thin_ls`, `cache_dump`, `vdodumpmetadata`, `vdolistmetadata`, `vdodebugmetadata`.

## 3. Checker and verdict mapping

Record-format sections 7 and 10. One checker per layer: `pvck` (label, PV header, mda), `vgck` (VG metadata), `thin_check`
(thin pool metadata), `cache_check` (cache metadata), and the vdo checks (`vdoaudit`). dm-integrity, dm-writecache and the
dm-raid superblocks have no offline checker: `expected.checker` is left out for forms only they hold.

- Repair runs Phase 2 observes: `pvck --repair --file FILE -y PV` (`--file` is required), `vgcfgrestore`,
  `lvconvert --repair -y LV` (runs `thin_repair` or `cache_repair`), `thin_check --auto-repair`, `vdoforcerebuild` (it refuses a
  volume that is not in read-only mode, so the kernel or `vdoreadonly` must have put it there first).

| Verdict | lvm2 commands (`pvck`, `vgck`) | `thin_check`, `cache_check` |
|---|---|---|
| clean | exit 0, no repair message | exit 0 |
| fixed | exit 0 after a repair command wrote (repair output) | exit 0 with `--auto-repair` after it wrote |
| problem left | exit 5 (ECMD_FAILED) | exit 64 (`EX_USAGE`, which these tools use for every failure) |
| aborted | exit 2 to 4, a signal, tool or device missing | a signal, tool missing |

- Edges: lvm2 gives exit 0 both for clean and for fixed; only the output separates them (Phase 2 confirms the text).
- The log: the metadata area's circular buffer with the committed (slot 0) and precommitted (slot 1) raw locations and the
  VG `seqno`; each target's own state: thin `needs_check`, cache clean shutdown and `needs_check`, raid resync and the
  bitmap, the integrity journal, the writecache, the vdo recovery and slab journals. A replay is what activation does to them.
- The reader's open step and read: attach the PV images as loop devices, `pvscan`/`vgscan`, `vgchange -ay`, then range reads
  of `/dev/<VG>/<LV>`; non-activating views by `pvck --dump`, `vgcfgbackup -f`, the reports.
- Authority and reference reader: lvm2 with the Linux targets is both; no separate specification. Where lvm2's userspace
  view and a kernel target disagree, `expected` follows what the activated LV returns, lvm2's view in `notes`.

## 4. Key mapping and build host

- Option keys: `<command>:<option>` for the lvm2 commands (`lvcreate:--type`, `lvcreate:--thinpool`), `<tool>:<option>`
  for thin-provisioning-tools and vdo tools; rows of `catalog/lvm/keys.tsv` (made by `scripts/make-keys.py`).
- Configuration keys: `lvm.conf:<section>/<setting>`. Segment types are values of `lvcreate:--type` and
  `lvconvert:--type`, never keys of their own. dm table parameters are not keys: lvm2 derives them from the metadata.
- Prompts: every lvm2 command of a build runs with `--yes`, and with no terminal; a build need not spell it. A record names
  `--yes` only where the answer changes what is written. A prompt that `--yes` does not answer (an unrecognised writecache
  setting) is named in the record with its answer.
- Settings that look like actions: `lvconvert` conversions (a route of a record, not an operation case).
- Standard build host: WSL Ubuntu 24.04 with the corpus QEMU build VM on linux v7.3 (dm-thin-pool, dm-cache,
  dm-writecache, dm-raid, dm-mirror, dm-snapshot, dm-integrity, dm-vdo modules), lvm2 and thin-provisioning-tools at the
  pinned tags built from source; lvm.conf with `devices/use_devicesfile=0`, a filter accepting loop devices and
  `obtain_device_list_from_udev=0`. Set up in Phase 2 (corpus-lvm-setup).
- Closed-writer base dumps: none (every writer is open).

## 5. Reference kinds

Record-format section 5. A field edit locates a structure only by these (the `locator` column of `catalog/lvm/locators.tsv`):

- fixed: the label of PV P; the geometry block of the vdo volume.
- field: the pv_header of PV P; a disk_locn of PV P's lists; the pv_header_extension of PV P; mda header i of PV P;
  raw_locn slot k of mda header i of PV P; the current (or precommitted) text of VG V; the PV section of PV P; extent e of
  LV L; the superblock of the metadata of LV L; btree node N of the metadata of LV L; the superblock of the rmeta sub-LV
  of LV L; the write-intent bitmap of LV L; the superblock of the integrity image of LV L; the superblock of the cache of LV L;
  the exception store of the snapshot LV L; a component of the vdo volume of LV L.

Edit values: little-endian integers (`le32:0x...`), byte strings as hex, text edits of the metadata as the exact old and new
text; every edit says which derived values it recomputes or leaves stale: label `crc_xl`, `mda_header` `checksum_xl`,
`raw_locn` checksum of the text, VG `seqno` across PVs, target superblock and btree node checksums.

## 6. Objects and granularity

Record-format section 11.

- Objects: `pv` (label_header, pv_header, disk_locn, pv_header_extension), `mda` (mda_header, raw_locn, the text buffer),
  `vg-text` (the VG metadata text: the vg, physical_volumes, logical_volumes and historical sections), `lv` (an LV and its
  segments with their areas), `thin-metadata` (thin superblock, device details, mapping and device btrees, space maps),
  `cache-metadata` (cache superblock, mappings, dirty bitset, discard bitset), `writecache` (wc_memory_superblock and
  entries), `raid-metadata` (dm_raid_superblock, md bitmap), `mirror-log` (log_header_disk and the region bits),
  `snapshot-store` (disk_header and exception areas), `integrity` (dm-integrity superblock, journal, tags), `vdo` (geometry,
  super block and components, slabs, block map, journals, compressed blocks).
- Members (pilot, 2026-12-19): `thin-metadata` also holds node_header, disk_metadata_index, disk_index_entry,
  disk_bitmap_header and disk_sm_root. `mda` holds mda_header and raw_locn; the text buffer is no struct and is reached through the
  locator `lvm2_text_metadata`. `mda` classes about copies across several PVs (agreeing, disagreeing, missing PVs) stay in `mda`.
- The lvm2 keys of thin-pool and thin segments (in the VG text) are classes of `lv`; the `thin-metadata` rows may name those cases
  as well, as cross-references. Magic and checksum fields have no dimension of their own: they fall under version-feature and
  damage.
- Granularity: one case per on-disk form class that changes how a reader finds or interprets the data of an LV, or a
  structure of the PV and metadata (a segment type, a layout, a state, a threshold side); a segment type's parameters are
  classes of that case only where the reader's mapping changes (stripe count 1 vs more, a raid layout, a chunk size class).

## 7. Format-specific rulings

- lvm2 and the Linux device-mapper targets its segment types use are the reference writer and reader;
  thin-provisioning-tools and the lvm2 checks are the checkers (user, 2026-12-19).
- Pilot rulings (2026-12-19, from the mda and thin pilot):
  - A field-edit `base` is a case ID, or `fresh image` with the writer and options named in `how`; never a description.
  - An edit's `structure` starts with the structure name of `catalog/lvm/locators.tsv` (its first column: `label_header`,
    `pv_header`, `mda_header`, `raw_locn`, `lvm2_text_metadata`, `pv_text_section`, `thin_superblock`, `thin_btree_node`, ...),
    then the instance (`raw_locn slot 1 of mda header 0 of PV P`, `thin_superblock of LV pool_tmeta`).
  - A text edit of the metadata: `structure` `lvm2_text_metadata ...`, `field` the key path (`vg/seqno`,
    `logical_volumes/lv0/segment1/stripe_count`), `offset` the byte offset of the old token in the text as the base's writer
    writes it (from the trace or the base dump; Phase 2 confirms it), `size` the old token's length, `value` the exact old and new
    text (`"old -> new"`); `checksum` names the raw_locn size and checksum and the mda_header checksum it recomputes or leaves stale.
  - A stub that is a writer recipe is retired `out-of-scope` with `moved_to` a recipe ID; when none exists yet, the stub stays live
    and is named as a lead.
  - `interacts_with` mirrors across units are added by `lint-catalog.py --fix-symmetric` after the merge, not by the unit.

## 8. Scoped view keys

The fixture view's keys that only LVM2 has (`_shared/fixture.md` section 4). The table is generated from the plug-in's registry by
`.claude/skills/corpus-lvm/scripts/make-registry.py`; do not edit it by hand.

- **Paths.** An LV is `/<vg>/<lv>`, hidden sub-LVs too, without the brackets of `lvs`; a volume group is `/<vg>`; the PV on image file N
  is `/@pv<N>`. A reader is judged by an LV's `size` and `content`. A hidden sub-LV or a pool has `content` null.
- **Content** is the SHA-256 of every byte of the activated LV. `holes` is always empty: a block device has none.
- **Left out** because it changes from run to run: device numbers, open counts, cache hit counters and the progress of a sync.
- **Kind** is `named` (a word lvm2 prints), `number`, `text` or `object` (a list or a structure).
- **Source** is `reader`: lvm2 and device-mapper of the pinned kernel, in the VM. The second oracle is
  `tools/corpus/common/lvmdisk.py`, our own reader of the raw disks: it compares the LVs there are, their size, UUID, segment count
  and content hash, the group's UUID, seqno and extent size, and the PV UUIDs.

| Key | Meaning | Kind | Encoding | Source |
|---|---|---|---|---|
| `lvm:cache_total_blocks` | LV line: Total cache blocks. (`lvs -o cache_total_blocks`, lvm2:lib/report/columns.h:139) | `number` | `--units b --nosuffix`, sizes in bytes | `reader` |
| `lvm:cache_used_blocks` | LV line: Used cache blocks. (`lvs -o cache_used_blocks`, lvm2:lib/report/columns.h:140) | `number` | `--units b --nosuffix`, sizes in bytes | `reader` |
| `lvm:convert_lv` | LV line: For lvconvert, Name of temporary LV created by lvconvert. (`lvs -o convert_lv`, lvm2:lib/report/columns.h:93) | `text` | lvm2's word | `reader` |
| `lvm:data_lv` | LV line: For cache/thin/vdo pools, the LV holding the associated data. (`lvs -o data_lv`, lvm2:lib/report/columns.h:97) | `text` | lvm2's word | `reader` |
| `lvm:data_percent` | LV line: For snapshot, cache and thin pools and volumes, the percentage full if LV is active. (`lvs -o data_percent`, lvm2:lib/report/columns.h:134) | `text` | lvm2's word | `reader` |
| `lvm:dev_size` | PV line: Size of underlying device in current units. (`pvs -o dev_size`, lvm2:lib/report/columns.h:183) | `number` | `--units b --nosuffix`, sizes in bytes | `reader` |
| `lvm:lv_active` | LV line: Active state of the LV. (`lvs -o lv_active`, lvm2:lib/report/columns.h:66) | `named` | lvm2's word | `reader` |
| `lvm:lv_allocation_policy` | LV line: LV allocation policy. (`lvs -o lv_allocation_policy`, lvm2:lib/report/columns.h:60) | `named` | lvm2's word | `reader` |
| `lvm:lv_autoactivation` | LV line: Set if LV autoactivation is enabled. (`lvs -o lv_autoactivation`, lvm2:lib/report/columns.h:64) | `named` | lvm2's word | `reader` |
| `lvm:lv_check_needed` | LV line: whether the kernel's status of a thin pool or a cache says needs_check (`lvs -o lv_check_needed`, lvm2:lib/report/columns.h:154). Null also where the flag is on the disk: lvm2 runs `thin_check` or `cache_check` with --clear-needs-check-flag before it activates the volume (lvm2:lib/config/defaults.h:110), so the kernel never sees a flag that stands alone | `named` | lvm2's word | `reader` |
| `lvm:lv_converting` | LV line: Set if LV is being converted. (`lvs -o lv_converting`, lvm2:lib/report/columns.h:59) | `named` | lvm2's word | `reader` |
| `lvm:lv_count` | Volume group line: Number of LVs. (`vgs -o lv_count`, lvm2:lib/report/columns.h:250) | `number` | `--units b --nosuffix`, sizes in bytes | `reader` |
| `lvm:lv_fixed_minor` | LV line: Set if LV has fixed minor number assigned. (`lvs -o lv_fixed_minor`, lvm2:lib/report/columns.h:62) | `named` | lvm2's word | `reader` |
| `lvm:lv_health_status` | LV line: LV health status. (`lvs -o lv_health_status`, lvm2:lib/report/columns.h:152) | `text` | lvm2's word | `reader` |
| `lvm:lv_host` | LV line: Creation host of the LV, if known. (`lvs -o lv_host`, lvm2:lib/report/columns.h:108) | `text` | lvm2's word | `reader` |
| `lvm:lv_layout` | LV line: LV layout. (`lvs -o lv_layout`, lvm2:lib/report/columns.h:54) | `object` | list, empty when none | `reader` |
| `lvm:lv_major` | LV line: Persistent major number or -1 if not persistent. (`lvs -o lv_major`, lvm2:lib/report/columns.h:70) | `number` | `--units b --nosuffix`, sizes in bytes | `reader` |
| `lvm:lv_merging` | LV line: Set if snapshot LV is being merged to origin. (`lvs -o lv_merging`, lvm2:lib/report/columns.h:58) | `named` | lvm2's word | `reader` |
| `lvm:lv_metadata_size` | LV line: For thin and cache pools, the size of the LV that holds the metadata. (`lvs -o lv_metadata_size`, lvm2:lib/report/columns.h:74) | `number` | `--units b --nosuffix`, sizes in bytes | `reader` |
| `lvm:lv_minor` | LV line: Persistent minor number or -1 if not persistent. (`lvs -o lv_minor`, lvm2:lib/report/columns.h:71) | `number` | `--units b --nosuffix`, sizes in bytes | `reader` |
| `lvm:lv_parent` | LV line: For LVs that are components of another LV, the parent LV. (`lvs -o lv_parent`, lvm2:lib/report/columns.h:53) | `text` | lvm2's word | `reader` |
| `lvm:lv_permissions` | LV line: whether the metadata lets the LV be written (`lvs -o lv_permissions`, lvm2:lib/report/columns.h:122): writeable or read-only, lvm2's `read-only-override` (the view's own read-only activation) read as writeable; null on an inactive writeable LV | `named` | lvm2's word | `reader` |
| `lvm:lv_profile` | LV line: Configuration profile attached to this LV. (`lvs -o lv_profile`, lvm2:lib/report/columns.h:104) | `text` | lvm2's word | `reader` |
| `lvm:lv_read_ahead` | LV line: Read ahead setting in current units. (`lvs -o lv_read_ahead`, lvm2:lib/report/columns.h:72) | `text` | lvm2's word | `reader` |
| `lvm:lv_role` | LV line: LV role. (`lvs -o lv_role`, lvm2:lib/report/columns.h:55) | `object` | list, empty when none | `reader` |
| `lvm:lv_skip_activation` | LV line: Set if LV is skipped on activation. (`lvs -o lv_skip_activation`, lvm2:lib/report/columns.h:63) | `named` | lvm2's word | `reader` |
| `lvm:lv_snapshot_invalid` | LV line: Set if snapshot LV is invalid. (`lvs -o lv_snapshot_invalid`, lvm2:lib/report/columns.h:156) | `named` | lvm2's word | `reader` |
| `lvm:lv_tags` | LV line: Tags, if any. (`lvs -o lv_tags`, lvm2:lib/report/columns.h:103) | `object` | list, empty when none | `reader` |
| `lvm:lv_time` | LV line: Creation time of the LV, if known (`lvs -o lv_time`, lvm2:lib/report/columns.h:106) | `text` | lvm2's word | `reader` |
| `lvm:lv_uuid` | LV line: Unique identifier. (`lvs -o lv_uuid`, lvm2:lib/report/columns.h:48) | `text` | lvm2's word | `reader` |
| `lvm:lv_when_full` | LV line: For thin pools, behavior when full. (`lvs -o lv_when_full`, lvm2:lib/report/columns.h:65) | `named` | lvm2's word | `reader` |
| `lvm:max_lv` | Volume group line: Maximum number of LVs allowed in VG or 0 if unlimited. (`vgs -o max_lv`, lvm2:lib/report/columns.h:246) | `number` | `--units b --nosuffix`, sizes in bytes | `reader` |
| `lvm:max_pv` | Volume group line: Maximum number of PVs allowed in VG or 0 if unlimited. (`vgs -o max_pv`, lvm2:lib/report/columns.h:247) | `number` | `--units b --nosuffix`, sizes in bytes | `reader` |
| `lvm:metadata_lv` | LV line: For cache/thin pools, the LV holding the associated metadata. (`lvs -o metadata_lv`, lvm2:lib/report/columns.h:99) | `text` | lvm2's word | `reader` |
| `lvm:metadata_percent` | LV line: For cache and thin pools, the percentage of metadata full if LV is active. (`lvs -o metadata_percent`, lvm2:lib/report/columns.h:136) | `text` | lvm2's word | `reader` |
| `lvm:mirror_log` | LV line: For mirrors, the LV holding the synchronization log. (`lvs -o mirror_log`, lvm2:lib/report/columns.h:95) | `text` | lvm2's word | `reader` |
| `lvm:move_pv` | LV line: For pvmove, Source PV of temporary LV created by pvmove. (`lvs -o move_pv`, lvm2:lib/report/columns.h:91) | `text` | lvm2's word | `reader` |
| `lvm:origin` | LV line: For snapshots and thins, the origin device of this LV. (`lvs -o origin`, lvm2:lib/report/columns.h:76) | `text` | lvm2's word | `reader` |
| `lvm:origin_size` | LV line: For snapshots, the size of the origin device of this LV. (`lvs -o origin_size`, lvm2:lib/report/columns.h:78) | `number` | `--units b --nosuffix`, sizes in bytes | `reader` |
| `lvm:pe_start` | PV line: Offset to the start of data on the underlying device. (`pvs -o pe_start`, lvm2:lib/report/columns.h:197) | `number` | `--units b --nosuffix`, sizes in bytes | `reader` |
| `lvm:pool_lv` | LV line: For cache/thin/vdo volumes, the cache/thin/vdo pool LV for this volume. (`lvs -o pool_lv`, lvm2:lib/report/columns.h:101) | `text` | lvm2's word | `reader` |
| `lvm:pv_allocatable` | PV line: Set if this device can be used for allocation. (`pvs -o pv_allocatable`, lvm2:lib/report/columns.h:202) | `named` | lvm2's word | `reader` |
| `lvm:pv_ba_size` | PV line: Size of PV Bootloader Area in current units. (`pvs -o pv_ba_size`, lvm2:lib/report/columns.h:211) | `number` | `--units b --nosuffix`, sizes in bytes | `reader` |
| `lvm:pv_ba_start` | PV line: Offset to the start of PV Bootloader Area on the underlying device in current units. (`pvs -o pv_ba_start`, lvm2:lib/report/columns.h:210) | `number` | `--units b --nosuffix`, sizes in bytes | `reader` |
| `lvm:pv_count` | Volume group line: Number of PVs in VG. (`vgs -o pv_count`, lvm2:lib/report/columns.h:248) | `number` | `--units b --nosuffix`, sizes in bytes | `reader` |
| `lvm:pv_duplicate` | PV line: Set if PV is an unchosen duplicate. (`pvs -o pv_duplicate`, lvm2:lib/report/columns.h:213) | `named` | lvm2's word | `reader` |
| `lvm:pv_exported` | PV line: Set if this device is exported. (`pvs -o pv_exported`, lvm2:lib/report/columns.h:203) | `named` | lvm2's word | `reader` |
| `lvm:pv_ext_vsn` | PV line: PV header extension version. (`pvs -o pv_ext_vsn`, lvm2:lib/report/columns.h:189) | `number` | `--units b --nosuffix`, sizes in bytes | `reader` |
| `lvm:pv_in_use` | PV line: Set if PV is used. (`pvs -o pv_in_use`, lvm2:lib/report/columns.h:212) | `named` | lvm2's word | `reader` |
| `lvm:pv_mda_count` | PV line: Number of metadata areas on this device. (`pvs -o pv_mda_count`, lvm2:lib/report/columns.h:208) | `number` | `--units b --nosuffix`, sizes in bytes | `reader` |
| `lvm:pv_mda_size` | PV line: Size of smallest metadata area on this device in current units. (`pvs -o pv_mda_size`, lvm2:lib/report/columns.h:188) | `number` | `--units b --nosuffix`, sizes in bytes | `reader` |
| `lvm:pv_mda_used_count` | PV line: Number of metadata areas in use on this device. (`pvs -o pv_mda_used_count`, lvm2:lib/report/columns.h:209) | `number` | `--units b --nosuffix`, sizes in bytes | `reader` |
| `lvm:pv_missing` | PV line: Set if this device is missing in system. (`pvs -o pv_missing`, lvm2:lib/report/columns.h:204) | `named` | lvm2's word | `reader` |
| `lvm:pv_pe_alloc_count` | PV line: Total number of allocated Physical Extents. (`pvs -o pv_pe_alloc_count`, lvm2:lib/report/columns.h:206) | `number` | `--units b --nosuffix`, sizes in bytes | `reader` |
| `lvm:pv_pe_count` | PV line: Total number of Physical Extents. (`pvs -o pv_pe_count`, lvm2:lib/report/columns.h:205) | `number` | `--units b --nosuffix`, sizes in bytes | `reader` |
| `lvm:pv_size` | PV line: Size of PV in current units. (`pvs -o pv_size`, lvm2:lib/report/columns.h:198) | `number` | `--units b --nosuffix`, sizes in bytes | `reader` |
| `lvm:pv_tags` | PV line: Tags, if any. (`pvs -o pv_tags`, lvm2:lib/report/columns.h:207) | `object` | list, empty when none | `reader` |
| `lvm:pv_uuid` | PV line: Unique identifier. (`pvs -o pv_uuid`, lvm2:lib/report/columns.h:182) | `text` | lvm2's word | `reader` |
| `lvm:readable` | LV line: an LV with ranges the driver refuses to read: the ranges it does read, at 64 KiB granularity, and the SHA-256 of their bytes in order | `object` | {ranges: [[offset, length]], sha256} | `reader` |
| `lvm:samples` | LV line: an LV above 1 GiB (above 4 GiB `content` is null): SHA-256 of 64 KiB at each of nine offsets spread over it | `object` | list of [offset, sha256] | `reader` |
| `lvm:seg_count` | LV line: Number of segments in LV. (`lvs -o seg_count`, lvm2:lib/report/columns.h:75) | `number` | `--units b --nosuffix`, sizes in bytes | `reader` |
| `lvm:segments` | LV line: its segments in order, each with the `lvs` segment fields that have a value (`lvs -o segtype,seg_start,seg_size,stripes,...`, lvm2:lib/report/columns.h SEGS), sizes in bytes; a PV in `seg_le_ranges` is its view path | `object` | list of objects by field name | `reader` |
| `lvm:table` | LV line: the device-mapper tables lvm2 loaded for it, its own and its layers' (`dmsetup table`), a device number written as the view path of the disk or the device-mapper name | `object` | object: layer suffix to list of table lines | `reader` |
| `lvm:unmerged` | LV line, only of an origin that a thin snapshot waits to merge into: its content as the disks hold it, read by its own device ID before activation. `content` is the content after the merge, which lvm2 finishes when it activates the origin (lvm2:lib/activate/dev_manager.c:3800, tools/vgchange.c:74). A reader that does what lvm2 does returns `content`; one that never merges and shows the origin's own device returns this one, and lists the snapshot, whose content is `content` | `object` | {size, sha256} | `reader` |
| `lvm:unwritten` | LV line, of an active LV: what lvm2 returns where nobody wrote. `zero`: by definition (a thin LV's unmapped blocks, a VDO volume's, a zero segment). `disk`: what the disk holds there, also after a removed LV, a new leg's sync or a reshape; a fixture's zeros in such a range come from the zeroed disk its build starts on (ranges.py) | `named` | `zero` or `disk` | `reader` |
| `lvm:vdo_compression_state` | LV line: For vdo pools, whether compression is running. (`lvs -o vdo_compression_state`, lvm2:lib/report/columns.h:158) | `named` | lvm2's word | `reader` |
| `lvm:vdo_operating_mode` | LV line: For vdo pools, its current operating mode. (`lvs -o vdo_operating_mode`, lvm2:lib/report/columns.h:157) | `named` | lvm2's word | `reader` |
| `lvm:vg_allocation_policy` | Volume group line: VG allocation policy. (`vgs -o vg_allocation_policy`, lvm2:lib/report/columns.h:232) | `named` | lvm2's word | `reader` |
| `lvm:vg_autoactivation` | Volume group line: Set if VG autoactivation is enabled. (`vgs -o vg_autoactivation`, lvm2:lib/report/columns.h:230) | `named` | lvm2's word | `reader` |
| `lvm:vg_clustered` | Volume group line: Set if VG is clustered. (`vgs -o vg_clustered`, lvm2:lib/report/columns.h:233) | `named` | lvm2's word | `reader` |
| `lvm:vg_exported` | Volume group line: Set if VG is exported. (`vgs -o vg_exported`, lvm2:lib/report/columns.h:229) | `named` | lvm2's word | `reader` |
| `lvm:vg_extendable` | Volume group line: Set if VG is extendable. (`vgs -o vg_extendable`, lvm2:lib/report/columns.h:228) | `named` | lvm2's word | `reader` |
| `lvm:vg_extent_count` | Volume group line: Total number of Physical Extents. (`vgs -o vg_extent_count`, lvm2:lib/report/columns.h:244) | `number` | `--units b --nosuffix`, sizes in bytes | `reader` |
| `lvm:vg_extent_size` | Volume group line: Size of Physical Extents in current units. (`vgs -o vg_extent_size`, lvm2:lib/report/columns.h:243) | `number` | `--units b --nosuffix`, sizes in bytes | `reader` |
| `lvm:vg_free_count` | Volume group line: Total number of unallocated Physical Extents. (`vgs -o vg_free_count`, lvm2:lib/report/columns.h:245) | `number` | `--units b --nosuffix`, sizes in bytes | `reader` |
| `lvm:vg_lock_args` | Volume group line: Lock args of the VG used by lvmlockd. (`vgs -o vg_lock_args`, lvm2:lib/report/columns.h:240) | `text` | lvm2's word | `reader` |
| `lvm:vg_lock_type` | Volume group line: Lock type of the VG used by lvmlockd. (`vgs -o vg_lock_type`, lvm2:lib/report/columns.h:239) | `named` | lvm2's word | `reader` |
| `lvm:vg_mda_copies` | Volume group line: Target number of in use metadata areas in the VG. (`vgs -o vg_mda_copies`, lvm2:lib/report/columns.h:259) | `text` | lvm2's word | `reader` |
| `lvm:vg_mda_count` | Volume group line: Number of metadata areas on this VG. (`vgs -o vg_mda_count`, lvm2:lib/report/columns.h:255) | `number` | `--units b --nosuffix`, sizes in bytes | `reader` |
| `lvm:vg_mda_used_count` | Volume group line: Number of metadata areas in use on this VG. (`vgs -o vg_mda_used_count`, lvm2:lib/report/columns.h:256) | `number` | `--units b --nosuffix`, sizes in bytes | `reader` |
| `lvm:vg_missing_pv_count` | Volume group line: Number of PVs in VG which are missing. (`vgs -o vg_missing_pv_count`, lvm2:lib/report/columns.h:249) | `number` | `--units b --nosuffix`, sizes in bytes | `reader` |
| `lvm:vg_partial` | Volume group line: Set if VG is partial. (`vgs -o vg_partial`, lvm2:lib/report/columns.h:231) | `named` | lvm2's word | `reader` |
| `lvm:vg_permissions` | Volume group line: VG permissions. (`vgs -o vg_permissions`, lvm2:lib/report/columns.h:227) | `named` | lvm2's word | `reader` |
| `lvm:vg_pr` | Volume group line: Persistent Reservation status. (`vgs -o vg_pr`, lvm2:lib/report/columns.h:242) | `text` | lvm2's word | `reader` |
| `lvm:vg_profile` | Volume group line: Configuration profile attached to this VG. (`vgs -o vg_profile`, lvm2:lib/report/columns.h:254) | `text` | lvm2's word | `reader` |
| `lvm:vg_seqno` | Volume group line: Revision number of internal metadata.  Incremented whenever it changes. (`vgs -o vg_seqno`, lvm2:lib/report/columns.h:252) | `number` | `--units b --nosuffix`, sizes in bytes | `reader` |
| `lvm:vg_shared` | Volume group line: Set if VG is shared. (`vgs -o vg_shared`, lvm2:lib/report/columns.h:234) | `named` | lvm2's word | `reader` |
| `lvm:vg_systemid` | Volume group line: System ID of the VG indicating which host owns it. (`vgs -o vg_systemid`, lvm2:lib/report/columns.h:238) | `text` | lvm2's word | `reader` |
| `lvm:vg_tags` | Volume group line: Tags, if any. (`vgs -o vg_tags`, lvm2:lib/report/columns.h:253) | `object` | list, empty when none | `reader` |
| `lvm:vg_uuid` | Volume group line: Unique identifier. (`vgs -o vg_uuid`, lvm2:lib/report/columns.h:224) | `text` | lvm2's word | `reader` |
| `lvm:warnings` | Volume: the WARNING lines of `vgs`, `lvs` and `pvs` on the open volume, device names as view paths | `object` | list | `reader` |
| `lvm:writecache_total_blocks` | LV line: Total writecache blocks. (`lvs -o writecache_total_blocks`, lvm2:lib/report/columns.h:162) | `number` | `--units b --nosuffix`, sizes in bytes | `reader` |
