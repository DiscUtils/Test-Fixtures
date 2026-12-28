# ext4: cases and invariants no fixture holds

Every case and invariant of `checklist.tsv` that is not held in a fixture (its `contained` column `-`) is listed here with the
reason, the source line it rests on and what was tried. A person reviews this list (corpus-build, "Done means").

## Cases

Every case but EXT4-JOURNAL-108 (below) is held in a fixture. (Cases that no disk could show went with the reduction of 2026-12-27; `reduced.tsv` has each with its reason.)

Two groups needed a route of their own: the v2.6.28 forms through the initramfs route (`ext4-4k-kernel-2-6-28`), EXT4-VERITY-010 in the arm64 guest with 64 KiB pages (`ext4-16k-verity-64k-pages`).

## Invariants

Each invariant break is its own fixture (`ext4-<bs>-inv-<area>-<nnn>`): a parent design with its case tags removed, plus
host-step debugfs edits (`.corpus-work/skills-edit17/brk.py`). EXT4-INV-LAYOUT-025 is formed by the format itself, with the
patched writer `e2fsprogs 1.47.4-gdtspill` (`ext4-1k-inv-layout-025`).

306 of the 318 breaks have a fixture of their own, among them EXT4-INV-CRYPT-014 (`ext4-4k-encrypt-no-context`, no design of the parent-and-edit kind) and
EXT4-INV-HTREE-001 (`ext4-4k-convert-dirindex-off`, written by tune2fs 1.45.6). Five of the other 12 are held by a disk that was made for something else:

| Invariant | Disk |
|---|---|
| EXT4-INV-EXTENTS-022 | `ext4-4k-orphan-live-truncate`: written blocks past the size of a file without the verity flag |
| EXT4-INV-EXTENTS-023 | `ext4-4k-edit-extents`: a tree of depth 5 at 4 KiB blocks |
| EXT4-INV-JOURNAL-025 | `ext4-4k-journal-removed-recover`: needs_recovery without has_journal |
| EXT4-INV-LAYOUT-028 | `ext4-4k-convert-off`: reserved GDT blocks without resize_inode |
| EXT4-INV-VERITY-001 | `ext4-4k-inv-verity-002-no-extents`, as EXT4-INV-VERITY-002: the same refusal as for a block-mapped or inline verity file |

Seven have no disk, since no reader could get one wrong, or only damage gives the form and the result is not wrong:

| Invariant | Why it has no disk | Rests on |
|---|---|---|
| EXT4-INV-BLOCKMAP-002 | A block-mapped file on bigalloc: no writer makes it, and Linux refuses it. The disks that the checklist lists have only the resize inode. | the blind gap review, below |
| EXT4-INV-INODES-004 | The journal inode or the root inode deleted: only damage gives it, Linux refuses, and a program that does not look shows the right files. | the record's `expected`; below |
| EXT4-INV-JOURNAL-017 | The journal inode encrypted or no regular file: as above. The disks that the checklist lists have no journal, so their inode 8 is empty. | below |
| EXT4-INV-QUOTA-002 | A read-only mount never opens the quota inode; only a read-write mount and e2fsck notice. No name and no content changes. | the record's `expected` |
| EXT4-INV-QUOTA-011 | As for EXT4-INV-QUOTA-002: a read-only mount does not open the quota files. The disk that also had the form (`ext4-4k-quota-disable-int`) went with its case on 2026-12-27. | the record's `expected` |
| EXT4-INV-QUOTA-015 | With the quota feature off nothing reads the inodes. | the record's `expected` |
| EXT4-INV-XATTR-014 | With only the link or reference count changed the attribute's value is still right; a program that reads it is only more forgiving than Linux. | the record's `expected` |

Built with a rule that cannot see the break: the checklist counts these as `claimed`, though the build's aimed check reports the
rule not held.
- EXT4-INV-SUPERBLOCK-002: dumpe2fs refuses a revision above 1 ("Filesystem revision too high"), so the tally reads nothing.
- EXT4-INV-CRYPT-011: no tool reports `s_encryption_level`, so `ext4:sb.encryption_level` is never a fact.

## Found by the blind gap review (2026-12-24), not built

Major:
- **Folder of 4 GiB or more** (EXT4-HTREE-006, EXT4-INV-INODES-020): a program that takes 32 bits of a folder's size loses the names past 4 GiB. The folder needs over 4 GiB of
  real blocks, over the limit of 1 GiB.
- **EXT4-JOURNAL-108** (`designs/ext4-4k-huge-journal-tags.json`): tags for blocks above 2^32 in a dirty jbd2 log. The design works on the raw image; unpacking its 32 TiB VHDX took over
  20 minutes of processor time, so no view could be made. A program that drops t_blocknr_high writes the logged blocks 2^32 too low.
- **Encrypted contents under the rarer ciphers** (EXT4-CRYPT-012, EXT4-CRYPT-014, EXT4-CRYPT-018, EXT4-CRYPT-019 hold only empty folders): AES-128-CBC with ESSIV, Adiantum (also with DIRECT_KEY), HCTR2 and SM4. The build
  VM's kernel lacks these ciphers; a kernel with them (setup-vm-kernel.sh) is needed.

Minor gaps of the review that got no disk (the other 73 of 85 have one, some of them share it):
- verity-interrupted-enable-named-file: a live file on the orphan list, which ext4-4k-orphan-live-truncate has; a crash inside the enable ioctl would add only the 32 MiB.
- encrypt-child-other-policy: the policy differs, contents and names read the same: only a check of genuineness is missed, and INV-CRYPT-008's disk needs that check too.
- folder-of-4-gib: needs over 1 GiB of real folder blocks, see above.
- name-longer-than-entry: ext4-4k-inv-dir-001-name-len, built for a major gap, has a name_len above its rec_len.
- fc-head-features-valid-crc: no bit of fc_features was ever defined, so no log exists that a reader could misread; the disk with the old CRC has the field.
- fast-commit-inode-extra-size-out-of-range: the same field out of range as on the disk of INV-INODES-001; only the copy it is read from differs.
- block-mapped file on bigalloc: the driver refuses such a file, and so does a reader that takes extents for granted; only one that scales block pointers by the cluster differs.
- group-free-count-above-group-size: only the free-space figure is wrong, as on the two disks that are off by one.
- EA-inode entry with e_value_size 0: the record's disk has the other half of the same disagreement of the entry with its EA inode.
- hole-inside-the-log: (EXT4-INV-JOURNAL-018): Linux v7.3 itself replays up to the hole, logs `journal bmap failed` and mounts, so a reader that does the same makes no mistake.
- home-block-above-2-32: the disk it would copy is stored at 64.8 MB; the same mistake as EXT4-JOURNAL-108 above.
- old inodes in a table that was never cleared: `ext4-1k-stale-inode-table` (EXT4-ALLOC-039) already shows 298 such inodes.

Minor gaps of the second round (21 slices again, other points of view) that got no disk (18 of 29 have one):
- encrypt-no-key-name-without-index: only the no-key form of a name differs, which no program needs to match.
- encrypt-folder-unknown-context-version: the unknown version sits on an empty file on the disk of INV-CRYPT-002; on a folder it adds how much a program gives up. No program makes the form.
- rec_len not a multiple of 4: the third length test of INV-DIR-001. Its two disks fail the other two, so a program without this test lists an invented file unnoticed; only crafted damage gives the form.
- fc-dentry-record-length: both disks of INV-FASTCOMMIT-003 also have a stale tail checksum, so a program that tests that first is not caught; only crafted damage has a right one.
- vfsold record 0 with zero grace times: only the default of one week for a stored 0.
- maxlen-below-file-wrapped-log: no known writer makes a log shorter than its file; the one disk with it has an empty log.
- checksum-v1-over-many-descriptors: the old transaction checksum over one descriptor is on ext4-4k-journal-checksum-v1; this adds only its sum over several.
- journal-inode-encrypt-or-not-regular: only damage gives it; the driver refuses the volume, and a program that does not look replays a sound log.
- journal-inode-deleted: as the line above, with the link count.
- unknown-block-type-ends-log: only damage gives it; the logs of the other disks end by a wrong magic or sequence.
- two entries that name the same value: no writer shares a value, though the documentation allows it; the driver returns both. The disk of INV-XATTR-006 has its value past the block end, so it does not show this either.
