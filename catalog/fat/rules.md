# Rules for `fat` records

**Version:** 1, frozen 2026-12-18. **Record format:** version 6. **Changes:** none yet (one line per later version:
number, date, the user decision, the migration).

The record, its vocabulary, placement and the general rulings are in `.claude/skills/_shared/record-format.md`, at the version
above. This file holds only what is specific to `fat`. A rule marked (user, date) is a user decision and is not reopened by a
worker, reviewer or settler.

## 0. Run facts

- Sources (`catalog/fat/sources.json`), under `${CORPUS_SRC:-$HOME/.cache/corpus-src}/<name>/<version>`: `linux` v7.3 (`fs/fat/`,
  `fs/nls/`, `include/uapi/linux/msdos_fs.h`, `include/linux/msdos_fs.h`, `Documentation/filesystems/vfat.rst`), `dosfstools` v4.2,
  `mtools` 4.0.50, `fatgen` 1.03 (the Microsoft FAT specification, `fatgen103.txt`), FreeDOS `kernel` ke2046 and `format` v0.92a.
  Authority: `linux`, class `reference-implementation` (user, 2026-12-18).
- One catalog for FAT12, FAT16 and FAT32; exFAT is not in it. The FAT type is decided by the cluster count (linux: FAT32 when
  `fat_length` is 0 and `fat32.length` is not; otherwise FAT16 above 4084 clusters, else FAT12); it is a setting where a writer
  option fixes it (`mkfs.fat:-F` with values `12`, `16`, `32`), otherwise a `prose` variant.
- Cut-off: linux `v2.6.12` (the oldest release tag of the `fs/fat` history; `v2.6.11` names a tree with no history) and dosfstools `v2.11` (user, 2026-12-18). Older forms (DOS 1.x to 3.x boot sectors and BPBs) are cases from `fatgen` and FreeDOS, not survey checkpoints.
- Areas (the `area` field) and the case features they own:
  - `volume`: `FAT-BOOT` (boot sector: jump, OEM name, boot code, signature, extended boot signature, serial, boot label, type
    string), `FAT-BPB` (BPB geometry fields and the FAT type they decide; DOS BPB versions; the backup boot sector),
    `FAT-FSINFO` (FSInfo sector), `FAT-STATE` (dirty and error state: boot state byte, FAT entry 1 bits), `FAT-LABEL` (the volume
    label: boot sector and root directory entry).
  - `table`: `FAT-TABLE` (the FAT copies, entry widths and packing, entries 0 and 1, the active FAT and mirroring of
    `BPB_ExtFlags`), `FAT-CHAIN` (cluster chains and cluster states: free, allocated, end of chain values, bad, reserved).
  - `dir`: `FAT-DIR` (directories: entries, `.` and `..`, deleted and end markers, directory size and chains), `FAT-ROOT` (the
    root directory: the fixed region of FAT12/16, the cluster chain of FAT32), `FAT-SFN` (short names: 8.3, padding, the 0x05 lead
    byte, case bits, OEM code page bytes), `FAT-LFN` (long names: slots, ordinals, checksum, UCS-2 content, padding), `FAT-ATTR`
    (attribute bits and their combinations), `FAT-TIME` (creation, modification and access dates and times, the tenths byte).
  - `file`: `FAT-FILE` (file data: size against chain length, empty files, the largest sizes).
  - Cross-area topics: a directory's cluster chain is `dir`'s (it uses `table`'s chain forms by reference); the volume label entry
    in the root is `volume`'s (`FAT-LABEL`); the FAT type thresholds are `volume`'s (`FAT-BPB`); the dirty bits in FAT entry 1 are
    `volume`'s (`FAT-STATE`).
- Audit wave limit: 3 whole-catalog waves, plus one targeted wave on what each fix round touched, at most 4 waves in all (user,
  2026-12-18); later decisions added waves 5 to 7 and wave 8, a sample of 3 auditors.

## 1. Scope

The default scope is conventions section 7, and the goal and its limit are at the top of the conventions.

Format-specific exceptions:

- In: the forms that DOS, Windows or FreeDOS write and that Linux does not (the FAT32 `BPB_ExtFlags` active FAT with mirroring
  off, FSInfo and backup boot sector numbers of 0xFFFF, the clean and hard-error bits of FAT entry 1, the boot state byte's other
  bits, the 0x28 and 0x29 extended boot signatures, the DOS 2.x to 3.x BPB lengths, LFN attribute masks, ...) are cases of common
  writers, built by field edits on an open writer's base; `expected` follows linux and `fsck.fat`, and what DOS, Windows or
  FreeDOS do with the form goes in `notes` (user, 2026-12-18).
- Out: the Atari ST variant (`mkfs.fat --variant atari`), compressed volume files (DoubleSpace, DriveSpace, Stacker) and UMSDOS
  (user, 2026-12-18). A partition table around a volume is another format; the table `mkfs.fat --mbr` writes into the boot sector
  is in.
- **Caveat on that exclusion.** These variants are valid FAT volumes in their own right, and real images of them exist. They are
  left out because their structure differs from the FAT the rest of this catalog describes: the Atari boot sector and its
  geometry rules, a compressed volume file with its own internal layout inside a host FAT file, UMSDOS's metadata file over a
  plain FAT directory. Supporting one means more than a flag. The ext4 Hurd exclusion was a different kind: the same file system
  with extra bits in certain flags. A reader that meets one of these variants is outside what the corpus tests. The catalog
  README's Known gaps repeats this caveat.
- exFAT is a separate format.

## 2. Writers

Record-format section 9. The entries are `writers` in `catalog/fat/sources.json`.

- Reference writers: the linux FAT driver (`linux-fat`, with the `vfat` and `msdos` personalities as option rows), dosfstools
  (`mkfs.fat`, `fsck.fat` - its repairs write -, `fatlabel`), and its predecessor `mkdosfs` (until v3.0.27).
- Common writers: mtools (`mformat` and the commands that write), FreeDOS `format` and the FreeDOS kernel, MS-DOS and Windows
  (closed: FORMAT, the FAT driver, CHKDSK/SCANDISK; described by `fatgen`, behaviour `unobserved` until Phase 2).
- Reference reader: `linux-fat-reader`.
- Debugging tools of this format (never writers; build methods): `minfo`, `mdir`, `mshowfat`, `fsck.fat -v` output, hex editors.

## 3. Checker and verdict mapping

Record-format sections 7 and 10.

- Checker: `fsck.fat` (dosfstools v4.2). Repair run Phase 2 observes: `fsck.fat -a <image>`, then the check run `fsck.fat -n
  <image>` on its result. `fsck.fat` exits 1 for "fixed", "problem left" and "aborted" alike, so the verdict reads the output and
  the second run (user, 2026-12-18):

| Verdict | `fsck.fat` result |
|---|---|
| clean | `-a` exits 0 |
| fixed | `-a` exits 1, prints "Writing changes." with no abort message, and the `-n` run that follows exits 0 |
| problem left | `-a` exits 1 and the `-n` run that follows exits 1 |
| aborted | `-a` exits 1 with an abort (`die`) message and no "*** Filesystem was changed ***" line; or exits 2, 3 or 6 |

- Edges: a volume that is only dirty (boot state bit 0 set, or the clean bit of FAT entry 1 clear on FAT16/32) gives exit 1 and
  "fixed" with no other change; the hard-error bit is never reported; FAT12 has no entry-1 bits; `-a` also salvages lost chains to
  files (`FSCK*.REC`), which is "fixed"; with all writes queued, an abort leaves the image unchanged.
- The log: FAT has no journal or log. The dirty state takes its place: the linux driver sets bit 0 of the boot sector state byte at
  a read-write mount and clears it at unmount, warns and continues on a dirty volume, and never reads or writes the FAT entry 1
  bits; `fsck.fat -a` clears the state bit and sets the clean bit of entry 1 in every FAT copy.
- The reader's open step and read: `mount -t vfat -o ro` (and `-t msdos` where the case names it) of the image on a loop device,
  list every directory, read every file, `FAT_IOCTL_GET_ATTRIBUTES` per entry, `VFAT_IOCTL_READDIR_BOTH` for short and long names,
  `FAT_IOCTL_GET_VOLUME_ID`. Mount options that change how existing forms read (`codepage=`, `iocharset=`, `utf8`, `shortname=`,
  `tz=`, `time_offset=`, `check=`, `dos1xfloppy`, `usefree`, `nocase`, `dotsOK`, `numtail`, `uni_xlate`) go in
  `reader_parameters`.
- Labels: linux reports no volume label, so a repair that only removes or rewrites one leaves the view unchanged: `fix-no-loss`.
- Authority and reference reader: the user named Linux the authority (user, 2026-12-18), so `expected` follows the linux driver
  and `fsck.fat`; where the Microsoft specification or a DOS/Windows reader differs, that goes in `notes`.

## 4. Key mapping and build host

Record-format sections 4 and 6.

- Option keys: `<tool>:<option>` for `mkfs.fat`, `fsck.fat`, `fatlabel`, the mtools commands (`mformat`, `mlabel`, `mattrib`,
  `mcopy`, `mmd`, ...) and FreeDOS `format`; `mount` for every mount option (`mount:<option>`); rows of `catalog/fat/keys.tsv`
  (made from the recipe lists by `.claude/skills/corpus-fat/scripts/make-keys.py`).
- Environment keys: `<tool>:env` for the tools that read variables (mtools: `MTOOLSRC`, ...); configuration keys:
  `mtoolsrc:<key>` for the mtools configuration file.
- Settings that look like actions, and actions that look like settings: `fatlabel`'s new label and `mlabel`'s label are values
  of a setting (the label); `fsck.fat -a` is an action (a repair), never a setting.
- Standard build host: WSL Ubuntu 24.04 with the corpus build VM (QEMU, linux v7.3 with `vfat`, `msdos` and the `nls` modules),
  dosfstools 4.2 and mtools 4.0.50 built from source into `/opt/corpus`, named in `sources.json` `environment`. FreeDOS is a
  common writer and reader, not an authority: in Phase 1 its forms are field edits on an open writer's base. Phase 2 adds a
  FreeDOS VM (kernel ke2046, `format` v0.92a) as an observing host: it builds the forms FreeDOS `format` writes and records what
  the FreeDOS kernel and its checker do with the DOS-track cases; `expected` still follows linux and `fsck.fat`, and the FreeDOS
  result goes in `notes` (user, 2026-12-19).
- Closed-writer base dumps: none (the closed writers MS-DOS and Windows have no build host in Phase 1; their forms are field edits
  on an open writer's base).

## 5. Reference kinds

Record-format section 5. The closed list of references a field edit may use to locate an allocator-placed structure:

- `sector N of the volume` (absolute; the boot sector is sector 0)
- `the backup boot sector` (sector `BPB_BkBootSec`; FAT32)
- `the FSInfo sector` (sector `BPB_FSInfo`; FAT32)
- `FAT copy K` (the `FATSz` sectors from `BPB_RsvdSecCnt + K * FATSz`, K from 0) and `the FAT entry of cluster N in FAT copy K`
- `the root directory region` (FAT12/16: `RootDirSectors` sectors from `BPB_RsvdSecCnt + BPB_NumFATs * FATSz`)
- `data cluster N` (sector `(N - 2) * BPB_SecPerClus + FirstDataSector`) and `the n-th cluster of the chain from cluster S`
- `the first cluster of path P` (the directory entry's `DIR_FstClusHI << 16 | DIR_FstClusLO`)
- `the directory entry of path P` (the 32-byte short entry), `the LFN slot j before the directory entry of path P`, and `the
  volume label entry` (the root entry with `ATTR_VOLUME` that is not an LFN slot)

Locators: `catalog/fat/locators.tsv`. Edit values: integers little-endian with their width (`u8`, `u16le`, `u32le`); a FAT12 entry is
a 12-bit value written through its reference (`the FAT entry of cluster N in FAT copy K = 0xFF7`), never as raw bytes; byte strings
as hex (`e5`, `41 00 42 00`) or quoted ASCII padded with spaces (`"NO NAME    "`); fills as `<byte> x <count>`. Expressions of named
fields of the base: only the locator formulas above; an edit's value is a literal.
- Derived values a field edit can leave stale (each edit says `recompute`, `leave-stale` or `none` as `checksum`): the LFN
  checksum of every slot of the entry whose short name changes; the FSInfo free count and next-free hint; the backup boot sector;
  the other FAT copies.
- Compressed structures: none (compressed volume files are out of scope, section 1).

## 6. Objects and granularity

Record-format section 11.

- Objects (with the structs each owns, linux names; the other trees' structs of the same layout belong to the same object):
  `volume` (`fat_boot_sector` with its FAT12/16 and FAT32 parts, the backup boot sector), `fsinfo` (`fat_boot_fsinfo`), `fat`
  (the FAT copies: an array of 12, 16 or 32-bit entries; no struct), `root directory` (the FAT12/16 region; the FAT32 root chain),
  `directory` (a subdirectory's chain of entries with `.` and `..`), `directory entry` (`msdos_dir_entry`: short name, attributes,
  case bits, times, first cluster, size; the volume label entry is a directory entry), `long name` (`msdos_dir_slot`), `file data`
  (a cluster chain; no struct), `volume label` (the boot sector label and the root label entry, read together).
- Granularity: one case per on-disk form class that changes how a reader interprets the structure (conventions section 3); a FAT
  type (12, 16, 32) is a setting varied in `variants`, not a separate case, unless the form exists only on one type (the FAT32
  root chain, FSInfo, entry packing of FAT12).

## 7. Format-specific rulings

- Code pages: short-name bytes are cased by class (ASCII only; single-byte OEM characters 0x80 to 0xFF; double-byte lead and trail
  bytes, a 0xE5 trail byte among them), each with the code pages as `reader_parameters` vectors (`mount:codepage`,
  `mount:iocharset`), never one case per code page (user, 2026-12-18).
- The FAT type: a form that exists on FAT12, FAT16 and FAT32 is one case with the type in `variants`; a form that exists on one
  type only, or reads differently per type, is a case per type.
- Breaks: a broken image is made on a volume the linux driver has used (folders, long names, deleted entries, fragmented files), so the
  edit's place is found by path, entry or chain position; a byte address in a record holds for the fresh base only.
- Invariant IDs: `FAT-INV-<FEATURE>-<NNN>`, the feature as in section 0 (`FAT-GRD-LFN-023, FAT-GRD-LFN-024`).

## 8. Scoped view keys

The keys of a fixture's view that only FAT has, one a row; written from `REGISTRY` of `corpus-fat/scripts/phase2.py` by
`make-designs.py registry`. `reader` is the driver of the pinned kernel in the build VM, on a read-only mount.

| Key | Meaning | Kind | Encoding | Source |
|---|---|---|---|---|
| `fat:attributes` | Entry: ioctl FAT_IOCTL_GET_ATTRIBUTES (file.c fat_ioctl_get_attributes): the attribute byte's low six bits; the root has dir alone; pairs with the fact fat:entry.attr | `named` | list of ro, hidden, sys, volume, dir, arch | `reader` |
| `fat:blksize` | Entry: statx stx_blksize (file.c fat_getattr: the cluster size) | `number` | bytes | `reader` |
| `fat:blocks` | Entry: statx stx_blocks (inode.c fat_fill_inode: the size rounded up to clusters) | `number` | 512-byte units | `reader` |
| `fat:label_blkid` | Volume: the label that `blkid -p` of the build system shows of the mounted device, null when it says there is none; the driver shows none, so this is no word of the authority | `text` | text, spaces at the end cut | `reader` |
| `fat:label_blkid_raw` | Volume: the bytes of the key label_blkid, only when they are not valid UTF-8 | `text` | hex | `reader` |
| `fat:label_failed` | Volume: which of the three label tools ended with an error (their label is null then); what a tool says beside the label is no part of it | `named` | list of fatlabel, mlabel, blkid | `reader` |
| `fat:label_fatlabel` | Volume: the label that `fatlabel` of dosfstools 4.2 shows of the mounted device, null when it says there is none; the driver shows none, so this is no word of the authority | `text` | text, spaces at the end cut | `reader` |
| `fat:label_fatlabel_raw` | Volume: the bytes of the key label_fatlabel, only when they are not valid UTF-8 | `text` | hex | `reader` |
| `fat:label_mlabel` | Volume: the label that `mlabel -s` of mtools 4.0.50 shows of the mounted device, null when it says there is none; the driver shows none, so this is no word of the authority | `text` | text, spaces at the end cut | `reader` |
| `fat:label_mlabel_raw` | Volume: the bytes of the key label_mlabel, only when they are not valid UTF-8 | `text` | hex | `reader` |
| `fat:mount_options` | Volume: the superblock options /proc/self/mountinfo shows for the view mount (inode.c fat_show_options); vfat alone shows shortname | `named` | list of option words as the driver prints them | `reader` |
| `fat:rdev` | Entry: always null, FAT has no device nodes | `number` | [major, minor] | `reader` |
| `fat:short_name` | Entry: the 8.3 name that ioctl VFAT_IOCTL_READDIR_BOTH gives for the entry in its folder's list (dir.c fat_ioctl_filldir), in the mount's character set and case; null for the root, on a mount as msdos, and where the folder cannot be listed; pairs with the facts fat:entry.short and fat:entry.name_hex | `text` | as the driver prints it; U+FFFD for bytes that are not UTF-8 | `reader` |
| `fat:short_name_raw` | Entry: the bytes of the key short_name, only when they are not valid UTF-8 | `text` | hex | `reader` |
| `fat:statfs_bavail` | Volume: statfs f_bavail (f_bfree) | `number` | clusters | `reader` |
| `fat:statfs_bfree` | Volume: statfs f_bfree: the free entries counted, or FSInfo's count on a mount with usefree; pairs with the facts fat:table.free and fat:info.free | `number` | clusters | `reader` |
| `fat:statfs_blocks` | Volume: statfs f_blocks: the clusters the driver uses, no more than the FAT has entries for; pairs with the fact fat:layout.clusters | `number` | clusters | `reader` |
| `fat:statfs_bsize` | Volume: statfs f_bsize (inode.c fat_statfs: the cluster size); pairs with the fact fat:layout.cluster_bytes | `number` | bytes | `reader` |
| `fat:statfs_ffree` | Volume: statfs f_ffree, always 0 | `number` | count | `reader` |
| `fat:statfs_files` | Volume: statfs f_files, always 0 | `number` | count | `reader` |
| `fat:statfs_flags` | Volume: statfs f_flag of the read-only view mount | `named` | list of ST_* names, lowercase | `reader` |
| `fat:statfs_frsize` | Volume: statfs f_frsize | `number` | bytes | `reader` |
| `fat:statfs_namemax` | Volume: statfs f_namemax (255 or 12 characters of 6 bytes) | `number` | bytes | `reader` |
| `fat:statx_attributes` | Entry: statx stx_attributes (masked by stx_attributes_mask); the driver sets none of its own, a system file is immutable with sys_immutable | `named` | list of STATX_ATTR_* names, lowercase | `reader` |
| `fat:volume_id` | Volume: ioctl FAT_IOCTL_GET_VOLUME_ID (inode.c fat_fill_super: the serial number, whatever the signature before it says); pairs with the fact fat:boot.serial | `number` | u32 | `reader` |
