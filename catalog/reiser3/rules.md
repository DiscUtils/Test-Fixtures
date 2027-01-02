# Rules for `reiser3` records

**Version:** 1, frozen 2027-01-02. **Record format:** version 6. **Changes:** none yet.

Answers marked (coordinator, 2027-01-02) were given by the session that runs this target, from rules the user has already set; the user may still decide otherwise.

## 0. Run facts
- Sources: as in `sources.json`. Authority: `linux` v6.12 (the last release with the driver), class `reference-implementation`. Where 6.12 refuses what an older release wrote and read, the older release
  (`linux-2.2` 3.5.34, `linux-2.4`, Linux 2.6.20) is the authority for that form (case-rules, "Every released version counts").
- Cut-off: driver 3.5.34 for Linux 2.2.19, the oldest to be had; older forms (the superblock at 8 KiB) come from the code that still reads them.
- Variants: format 3.5, format 3.6, and 3.5 upgraded to 3.6 (`-o conv`). `requires` says which: `mkreiserfs:--format` or the mount option `conv`.
- Areas: `areas.tsv`. Conversion belongs to the structure it changes: magic and labels SUPER, stat data STAT, key forms TREE, names DIR. Safe links and the bad-block list are TREE.

## 1. Scope
- What is valid: the original program decides; there is no specification.
- Areas: the twelve of `areas.tsv` (coordinator, 2027-01-02).
- Superblock at 8 KiB: one disk, made by our script, log placed as the driver expects it, and only if the original driver reads it in full (coordinator, 2027-01-02).
- Blocks of 8192 bytes: one disk, by Linux 6.12 on ARM with 64 KiB pages (coordinator, 2027-01-02).
- `.reiserfs_priv`: the right answer hides it and gives the attributes at their files; showing the folder as well is the lenient answer (coordinator, 2027-01-02).
- Short 3.5 folders that Linux 5.11 and later refuse: valid; the refusal is recorded (coordinator, 2027-01-02).
- Reiser4: out, another format (coordinator, 2027-01-02).
- Bitmap blocks and the object-id map: no area, since only writers and checkers open them.

## 2. Writers and readers
- Reference writers: the Linux driver 6.12, 2.6.20, 2.6.12, 2.4.37.11, 3.5.34 on 2.2.19; reiserfsprogs (mkreiserfs, reiserfstune, resize_reiserfs, reiserfsck). No common writers, no foreign creators.
- Debugging tool (never a writer): debugreiserfs.
- Reference reader: Linux 6.12 for 3.6, Linux 2.6.20 for 3.5 and upgraded volumes. The working system for valid images is the same driver.
- Outside readers for broken images: the driver, and GRUB 2 (`grub-fstest`, own code). Third: libreiserfs 0.3.0.5 (own code), reiserfsck (checker). GRUB 2 replays no log and reads no attributes: cases about
  these take the driver in two releases and reiserfsck; they are not independent, and `readers.tsv` says so.
- Systems that differ: Linux before 2.6.30 or without attribute support lists `.reiserfs_priv`; 2.2 takes 64 KiB before 8 KiB, later kernels the reverse.

## 3. Checker, log and reading
- Checker: `reiserfsck`. Repair run: `reiserfsck --fix-fixable -y`. Its exit code on a sound volume: 1 (it rewrites a few superblock bytes), so the verdict comes from its text and from `--check`, which gives 0.

| Verdict | `reiserfsck --check` result |
|---|---|
| clean | exit 0 |
| repaired | does not apply: `--check` repairs nothing but replays the log |
| problem left | exit 1, 2 or 6 |
| stopped | exit 4, 8, 16 |

- Results that do not follow the table: volumes of 3.5.34 give exit 6 for directory block counts that this driver writes; no defect.
- The log: metadata journal without checksums, `data=journal` also file data. A mount replays it, also with `ro` and `nolog`, and writes the volume; so does `reiserfsck --check`. Both run on a copy.
- A log with transactions to replay is a valid state: the answer is the volume after the replay. It is no damage that a commit block is missing: the format says that the transaction does not count.
- Opening and reading: `mount -t reiserfs -o ro,user_xattr,acl,attrs` (a 3.5 volume: `-o ro`) and file reads; an external log with `jdev=`.
- Known disagreements: `reiserfs.h` comments say that new items have version 2 and that every direct item holds 0xFFFF in `ih_free_space`; the code writes version 1, and 0 in the items of link targets. The code wins.

## 4. Keys and build host
- Option keys: `mkreiserfs:<option>`, `reiserfstune:<option>`, `resize_reiserfs:<option>`, `reiserfsck:<option>`.
- Settings that look like actions: `-o conv` (upgrades once and for good).
- Standard build host: WSL Ubuntu 24.04, QEMU; kernels `linux-6.12-reiserfs`, `linux-2.6.20-all`, `linux-2.4.37.11-reiserfs`, `linux-2.2.19-reiserfs`; reiserfsprogs 3.6.27 in `/opt/corpus/tools`.

## 5. Field edits
- References to a structure that an allocator placed, a closed list: `root block`; `leaf with the stat data of <path>`; `internal node above the leaf of <path>`; `item head of item <kind> <n> of <path>`;
  `body of item <kind> <n> of <path>` (kind: stat, directory, indirect, direct; n from 1); `entry head <n> of item <n> of <path>`; `journal block <n>` (n from the first log block);
  `description block of transaction <n>` and `commit block of transaction <n>` (n from the oldest not replayed). Locators: `locators.tsv`.
- Values: `u16le`, `u32le`, `u64le` with a number; `bytes` with hex; `zero <n>`. Every field on the disk is little-endian. Expressions over named fields of the base are allowed.
- There is no checksum in the format: every edit has `checksum` `none`, but for attribute values, whose header holds a sum.
- Structures stored compressed: none.

## 6. Objects and granularity
- Objects: superblock, internal node, leaf, object (stat data), directory, file body, link target, attribute, log.
- One case per branch where a reader's interpretation changes; 3.5 and 3.6 are two cases only where the bytes differ and the mistake does.

## 7. Format-specific rulings
- A broken case whose object gives an error has its objects in `/cases/<ID>/`, also where the record names them without that folder. A case that is a state of the volume, its root, its tree or its log has no folder; its word is the whole volume's.
- The listing of a 3.5 or upgraded volume comes from Linux 5.10, since later versions refuse folders with short names. Where no kernel of these reads a form, the answer in `expect.tsv` is the listing of the older or foreign kernel that does, and `readers.tsv` names it.
- A reader that does not replay the log gives no word for a volume with transactions to replay, nor for a case about the log: right by not looking is no confirmation.

## 8. Scoped view keys

Written by `make-designs.py --registry` from `REGISTRY` in the plug-in's phase2.py; do not edit by hand. The disk's own values are the tally's facts (`facts.md`).

| Key | Meaning | Kind | Encoding | Source |
|---|---|---|---|---|
| `reiser3:statx_attributes` | Entry: statx stx_attributes (masked by stx_attributes_mask) | named | list of STATX_ATTR_* names, lowercase | reader |
| `reiser3:blocks` | Entry: statx stx_blocks; pairs with sd_blocks of the stat data | number | 512-byte units | reader |
| `reiser3:blksize` | Entry: statx stx_blksize | number | bytes | reader |
| `reiser3:rdev` | Entry: statx rdev major and minor, for a device node; null otherwise; pairs with the facts reiser3:inode.major and minor | number | [major, minor] | reader |
| `reiser3:flags` | Entry: FS_IOC_GETFLAGS, with the mount option attrs only; pairs with the fact reiser3:inode.attrs | named | list of FS_*_FL names without prefix and suffix, lowercase; unknown_0x<bit> | reader |
| `reiser3:generation` | Entry: FS_IOC_GETVERSION; file and dir only; pairs with the fact reiser3:inode.word | number | u32 | reader |
| `reiser3:label_error` | Volume: the error that ioctl FS_IOC_GETFSLABEL ends with, only when it does | named | errno name | reader |
| `reiser3:statfs_bsize` | Volume: statfs f_bsize; pairs with the fact reiser3:super.bs | number | bytes | reader |
| `reiser3:statfs_frsize` | Volume: statfs f_frsize | number | bytes | reader |
| `reiser3:statfs_blocks` | Volume: statfs f_blocks (super.c reiserfs_statfs: the block count less the bitmap blocks) | number | blocks | reader |
| `reiser3:statfs_bfree` | Volume: statfs f_bfree: s_free_blocks | number | blocks | reader |
| `reiser3:statfs_bavail` | Volume: statfs f_bavail | number | blocks | reader |
| `reiser3:statfs_files` | Volume: statfs f_files, always 0 | number | count | reader |
| `reiser3:statfs_ffree` | Volume: statfs f_ffree, always 0 | number | count | reader |
| `reiser3:statfs_namemax` | Volume: statfs f_namemax | number | bytes | reader |
| `reiser3:statfs_flags` | Volume: statfs f_flag of the read-only view mount | named | list of ST_* names, lowercase | reader |
| `reiser3:mount_options` | Volume: the superblock options /proc/self/mountinfo shows for the view mount | named | list of option words as the driver prints them | reader |
| `reiser3:format` | Volume: the format of the superblock as the driver names it in the kernel log at the mount | text | 3.5 or 3.6 | reader |
| `reiser3:hash` | Volume: the hash of names as the driver names it in the kernel log at the mount; pairs with the fact reiser3:super.hash | named | tea, rupasov or r5 | reader |
| `reiser3:replayed` | Volume: transactions that the mount replayed, from the kernel log; pairs with the fact reiser3:log.waiting | number | count | reader |
