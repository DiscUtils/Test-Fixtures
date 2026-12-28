# Rules for `exfat` records

**Version:** 3, 2026-12-28 (user, SI-136); version 2, 2026-12-28 (user, SI-135); version 1 frozen 2026-12-27 (user, SI-132). **Record format:** version 5. **Changes:** version 2,
2026-12-28: access time 0, labels of 12 to 15 characters and a VolumeLength beyond the device are answered (section 7); no record changes. Version 3: a volume another format was written over is out (section 1); no record changes.

The record, its vocabulary, placement and the general rulings are in `.claude/skills/_shared/record-format.md`, at the version
above. This file holds only what is specific to `exfat`. A rule marked (user, date) is a user decision and is not reopened by a
worker, reviewer or settler.

## 0. Run facts

- Sources (`catalog/exfat/sources.json`), under `${CORPUS_SRC:-$HOME/.cache/corpus-src}/<name>/<version>`: `exfat-spec` (Microsoft's
  published exFAT file system specification, revision 1.00, Markdown), `linux` v7.3 (`fs/exfat/`), `exfatprogs` 1.4.5, `exfat`
  v1.4.0 (relan's independent driver and tools), `fatfs` R0.16 (the driver of many small devices; not a git repository). Authority: `exfat-spec`, class `specification` (user, 2026-12-27).
- Cut-off: linux `v5.7`, the first release with `fs/exfat/` (user, 2026-12-27). The two forms only the older staging driver left (old bytes behind the end of a
  name, OffsetValid clear) are made by byte edits.
- Areas (the `area` field) and the case features they own:
  - `boot`: `EXFAT-BOOT` (main boot sector: jump, name, must-be-zero region, geometry fields and shifts, revision, serial, signature,
    drive select, boot code), `EXFAT-REGION` (the rest of the main boot region and the whole backup boot region: extended boot
    sectors, OEM parameters, reserved sector, boot checksum sector, the backup copy), `EXFAT-STATE` (VolumeFlags: ActiveFat,
    VolumeDirty, MediaFailure, ClearToZero; PercentInUse).
  - `set`: `EXFAT-SET` (the directory entry set: type byte and its bits, SecondaryCount, SetChecksum, the order of File, Stream
    Extension and File Name entries, benign secondary entries such as Vendor Extension and Vendor Allocation, unused and deleted
    entries), `EXFAT-NAME` (file names: length, characters, padding, the name hash, look-up by up-cased name), `EXFAT-DIR` (the
    directory that holds the sets: end marker, sets over a sector or cluster border, empty and large directories, directory size,
    contiguous or chained), `EXFAT-ATTR` (FileAttributes).
  - `alloc`: `EXFAT-FAT` (the FAT and its entries 0 and 1), `EXFAT-BITMAP` (allocation bitmap entry and bytes), `EXFAT-CHAIN`
    (cluster chains, NoFatChain runs, bad clusters).
  - `system`: `EXFAT-UPCASE` (up-case table entry, its checksum, compressed and uncompressed tables), `EXFAT-LABEL` (volume label
    entry), `EXFAT-GUID` (volume GUID entry), `EXFAT-ROOT` (which primary entries the root holds, unknown critical and benign
    primaries, their order).
  - `file`: `EXFAT-FILE` (file data: DataLength, ValidDataLength, empty files, large files), `EXFAT-TIME` (the three timestamps,
    the 10 ms increments, the UTC offsets).
  - Cross-area topics: what NoFatChain means for reading clusters is `alloc`'s, the bit in a set is `set`'s only as part of the
    entry's layout; the content of the up-case table is `system`'s, matching a name with it `set`'s; a directory's own cluster
    chain uses `alloc`'s forms by reference; TexFAT's second FAT and ActiveFat are `boot`'s.
- Audit wave limit: 3 whole-catalog waves, plus one targeted wave on what each fix round touched (SI-122, SI-131).

## 1. Scope

The default scope is conventions section 7, and the goal and its limit are at the top of the conventions.

What is valid (record-format section 8): the specification decides: `exfat-spec` (user, 2026-12-27, SI-132).

Format-specific exceptions:

- In: boot region, FAT and allocation bitmap, directory entry sets, names and the up-case table, timestamps, damaged forms (user,
  2026-12-27).
- Out: TexFAT, except how a plain reader should treat such a volume: two valid images, one per value of ActiveFat, answered from the
  active FAT and bitmap (user, 2026-12-27).
- In, one image each: a form the specification allows though no known writer makes it (byte edits); an up-case table that is cut short, as damage (the files
  list and read; looking up a name with characters beyond its end is not judged); the partition entry `mkfs.exfat` can write into the
  boot sector. Out: a GPT or any other partition table around the volume (user, 2026-12-27).
- Out: a volume that another format was written over, such as FAT32 over exFAT with the backup boot region left (user, 2026-12-28, SI-136).
- Test components, not combinations (user, 2026-12-24, SI-124). A form is a stub only when it names the mistake a plausible reader
  makes and what that reader then visibly returns (SI-131).

## 2. Writers

Record-format section 9. The entries are `writers` in `catalog/exfat/sources.json`.

- Reference writers: `linux-exfat`, and exfatprogs' `mkfs.exfat`, `fsck.exfat` (its repairs write), `tune.exfat`, `exfatlabel`,
  `defrag.exfat`.
- Common writers: relan's `exfat-fuse`, `mkexfatfs`, `exfatfsck`, `exfatlabel-relan`, `exfatattrib`; FatFs
  (`fatfs`, source only); Windows (closed).
- Reference reader: `linux-exfat-reader`.
- Debugging tools of this format (never writers; build methods): `dump.exfat`, `exfat2img`, `dumpexfat`, hex editors.

- `linux-staging-exfat` (`drivers/staging/exfat`, v5.4 to v5.6) is a predecessor writer: sets with OffsetValid clear, stale bytes after
  a name's end. It is older than the cut-off: its forms are byte edits.

## 3. Checker and verdict mapping

Record-format sections 7 and 10.

- Checker: `fsck.exfat` (exfatprogs 1.4.5). Repair run Phase 2 observes: `fsck.exfat -y <image>`. `-s` (rescue of lost clusters) marks every volume as changed
  and exits 1 on a sound one, so it is used only where a case names it. `-p` declines the boot-region restore; `-b` only where a case names it. Verdicts:

| Verdict | `fsck.exfat -y` result |
|---|---|
| clean | exit 0 |
| fixed | exit 1 |
| problem left | exit 4 |
| aborted | exit 8 and above, or a signal |

- Edges: exit 4 also covers every boot region that fails and cannot be restored (the run then stops at once). fsck clears VolumeDirty
  at the end of a run whatever it was, without a message or an exit code. An in-use entry behind the end marker makes it turn the marker into a deleted entry, so that
  what follows becomes live. Repairs delete: a bad SetChecksum or a malformed set
  removes the file. It never looks at JumpBoot, MustBeZero, the backup region of a sound volume, PercentInUse, ActiveFat,
  timestamps or FAT entries 0 and 1.
- The log: exFAT has none. VolumeDirty takes its place: Linux sets it before its first change and clears it at unmount (`sync` leaves it set), and warns
  and mounts when it finds it set. No replay exists.
- The reader's open step and read: `mount -t exfat -o ro` of the image on a loop device, list every directory, read every file,
  `statx` (birth, modification and access time), `FAT_IOCTL_GET_ATTRIBUTES`, `FS_IOC_GETFSLABEL`, `statfs`. Options that change how a form reads (`iocharset=`,
  `utf8`, `keep_last_dots`, `sys_tz`, `time_offset=`, `errors=`, `zero_size_dir`) go in `reader_parameters`.
- Authority and reference reader: the specification decides what is right (section 7); `expected` records what Linux and
  fsck.exfat do, `logical_effect` what a right reader exposes, and `notes` name a difference after the lead words `Right answer:`. Known disagreements (reader side): Linux ignores the revision, MediaFailure (warning only), ActiveFat and the backup
  boot region, does not verify SetChecksum, skips unknown critical primary entries, ends a name at the first NUL and not at
  NameLength, reads the bitmap and the up-case table as contiguous clusters (and refuses the volume when
  that run of clusters is not marked used in the bitmap), and swaps a short or damaged up-case table for its own.

## 4. Key mapping and build host

Record-format sections 4 and 6.

- Option keys: `<tool>:<option>` for `mkfs.exfat`, `fsck.exfat`, `tune.exfat`, `exfatlabel`, `defrag.exfat`, `mkexfatfs`, `exfatfsck`,
  `exfatlabel-relan`, `exfatattrib`, `mount.exfat-fuse`; `mount:<option>` for the Linux driver; rows of `catalog/exfat/keys.tsv`. Use the
  short spelling where a long one exists too.
- Environment keys: `<tool>:env` for the exfatprogs tools; no configuration files.
- Settings that look like actions, and actions that look like settings: `tune.exfat -I`, `-L`, `-U` and `exfatlabel` set a value of the
  volume (setting); `fsck.exfat -y` and `defrag.exfat` are actions.
- Standard build host: WSL Ubuntu 24.04 with the corpus build VM (QEMU, linux v7.3 with `exfat`), exfatprogs 1.4.5 and relan exfat
  v1.4.0 built from source, named in `sources.json` `environment`.
- Closed-writer base dumps: none; Windows forms are field edits on an open writer's base.

## 5. Reference kinds

Record-format section 5. The closed list of references a field edit may use:

- `sector N of the volume`; `sector N of the main boot region` (volume sector N, 0 to 11); `sector N of the backup boot region` (volume
  sector 12 + N)
- `FAT K` and `the FAT entry of cluster N in FAT K` (byte 4 * N from sector FatOffset + K * FatLength)
- `the bit of cluster N in the allocation bitmap`; `byte N of the up-case table`
- `data cluster N` (sector ClusterHeapOffset + (N - 2) * 2^SectorsPerClusterShift); `the n-th cluster of the chain from cluster S`
- `the root directory`; `entry j of the directory of path P` (32-byte entries from 0)
- `the File entry of path P`, `the Stream Extension entry of path P`, `the k-th File Name entry of path P`, `the k-th secondary entry of path P`
- `the bitmap entry of the root`, `the up-case entry of the root`, `the label entry of the root`, `the GUID entry of the root`

Locators: `catalog/exfat/locators.tsv`. Edit values: integers little-endian with their width (`u8`, `u16le`, `u32le`, `u64le`); byte
strings as hex; text as quoted UTF-16LE (`u"abc"`); fills as `<byte> x <count>`; a value is a literal.

- Derived values an edit can leave stale (each edit says `recompute`, `leave-stale` or `none` as `checksum`): the boot checksum sector
  of the region edited (bytes 106, 107 and 112 of the boot sector are not covered); the set's SetChecksum; the up-case entry's TableChecksum; the
  NameHash (an edit of its own); the backup boot region (an edit of its own).
- Compressed structures: none. The up-case table has its own run-length form, stored as plain bytes, so offsets stay exact.

## 6. Objects and granularity

Record-format section 11.

- Objects (with the structs each owns): `boot sector` (the main boot sector and its geometry), `boot region` (extended boot sectors, OEM
  parameters, reserved and checksum sectors, main and backup), `volume state` (VolumeFlags, PercentInUse), `fat`, `allocation bitmap`,
  `cluster chain` (no struct), `up-case table`, `volume label`, `volume guid`, `root directory`, `directory` (no struct of its own),
  `directory entry set` (generic, File, Stream Extension, Vendor entries, attributes), `file name` (File Name entry), `timestamp`,
  `file data` (no struct).
- Granularity: one case per on-disk form that changes what a reader does and for which a mistake can be named. A plain-data field
  gets one representative and its edges only where a reader computes with it. Sector size and cluster size are settings (`variants`), a case
  of their own only where a structure's position or a limit changes. One case for "the same mistake in the same code path", whatever field shows it.

## 7. Format-specific rulings

- **Valid or damaged** (user, 2026-12-27, SI-132; in place of the program columns of record-format section 8): the specification decides, also where Linux or
  fsck.exfat disagree. What it allows is a case, though a program refuses, deletes or misreads it (a revision 1.x volume, an unknown
  benign entry, an unknown critical secondary, whose set is then left out). What it
  forbids is an invariant, though every program reads it (JumpBoot, a clear AllocationPossible). A reserved field with other bytes is allowed.
- **The right answer for a forbidden value** (user, 2026-12-27): in the boot sector, refused, since the specification has a reader verify every field first (3.1);
  anywhere else, what Linux reads.
- **A damaged main boot region with a sound backup reads** (user, 2026-12-27): the right answer is the files, by the backup's geometry; its VolumeFlags and
  PercentInUse are stale and not judged. It follows that a boot-field rule is broken in BOTH regions, each checksum recomputed, or its answer would be the
  files; and that a wrong VolumeFlags or PercentInUse never makes a volume unreadable, as the backup's copy of them is ignored. Both regions damaged: refused.
- **Images that show the mistake:** the volume has a label and files, one with a chain that is not contiguous, unless the form forbids it.
- **Damage though a common writer makes it** (user, 2026-12-28, SI-135): an access time of 0, which FatFs writes (EXFAT-INV-TIME-002), and a volume label of 12 to 15
  characters, which relan's tools allow (EXFAT-INV-LABEL-003). No rule for a VolumeLength beyond the end of the device.
- Windows forms: a form the specification describes and only Windows writes is a case of `windows-exfat`, built by a field edit (user, 2026-12-27).

## 8. Scoped view keys

Written by `make-designs.py registry` from `REGISTRY` in the plug-in's phase2.py; do not edit by hand. The disk's own values are the tally's
facts (`facts.md`).

| Key | Meaning | Kind | Encoding | Source |
|---|---|---|---|---|
| `exfat:statx_attributes` | Entry: statx stx_attributes (masked by stx_attributes_mask); the driver sets none of its own | named | list of STATX_ATTR_* names, lowercase | reader |
| `exfat:blocks` | Entry: statx stx_blocks (inode.c exfat_fill_inode: the size rounded up to clusters) | number | 512-byte units | reader |
| `exfat:blksize` | Entry: statx stx_blksize (file.c exfat_getattr: the cluster size) | number | bytes | reader |
| `exfat:rdev` | Entry: always null, exFAT has no device nodes | number | [major, minor] | reader |
| `exfat:attributes` | Entry: ioctl FAT_IOCTL_GET_ATTRIBUTES (file.c exfat_ioctl_get_attributes): the attributes the driver keeps; a directory never shows ro; pairs with the fact exfat:entry.attr | named | list of ro, hidden, sys, volume (the reserved bit 3), dir, arch | reader |
| `exfat:other_case_opens` | Entry: what opens by the name with the case of each letter turned round (one character for one): `itself`, `another` object, or the error; null for a name without such letters and for the root. It shows the up-case table in use | named | itself, another or an errno name | reader |
| `exfat:label_error` | Volume: the error that ioctl FS_IOC_GETFSLABEL ends with (dir.c exfat_read_volume_label), only when it does | named | errno name | reader |
| `exfat:statfs_bsize` | Volume: statfs f_bsize (super.c exfat_statfs: the cluster size); pairs with the fact exfat:layout.cluster_bytes | number | bytes | reader |
| `exfat:statfs_frsize` | Volume: statfs f_frsize | number | bytes | reader |
| `exfat:statfs_blocks` | Volume: statfs f_blocks: ClusterCount; pairs with the fact exfat:boot.clusters | number | clusters | reader |
| `exfat:statfs_bfree` | Volume: statfs f_bfree: ClusterCount less the bits set in the bitmap (balloc.c exfat_count_used_clusters); pairs with the fact exfat:bitmap.free | number | clusters | reader |
| `exfat:statfs_bavail` | Volume: statfs f_bavail (f_bfree) | number | clusters | reader |
| `exfat:statfs_files` | Volume: statfs f_files, always 0 | number | count | reader |
| `exfat:statfs_ffree` | Volume: statfs f_ffree, always 0 | number | count | reader |
| `exfat:statfs_namemax` | Volume: statfs f_namemax | number | bytes | reader |
| `exfat:statfs_flags` | Volume: statfs f_flag of the read-only view mount | named | list of ST_* names, lowercase | reader |
| `exfat:mount_options` | Volume: the superblock options /proc/self/mountinfo shows for the view mount (super.c exfat_show_options) | named | list of option words as the driver prints them | reader |
