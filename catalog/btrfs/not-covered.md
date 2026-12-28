# Btrfs: cases and breaks no fixture holds

Every live case and rule is held in a fixture. This page lists what is not on any image besides, and what no wrong reader proves. A person reviews it (corpus-build, "Done means").

## Cases and rules

None is missing.

## Second values without an image

Another image shows the same mistake; [pruned.tsv](pruned.tsv) has a line for each.

- Dropped elements of a rule's break: COMP-003 (a segment length of LZO), COMP-005 (a shorter extent), COMP-007 (zstd inline data), DIR-016 (an extent item), XATTR-001 (a longer value).
- BTRFS-RAID-015 is held with RAID1, not with each of the other profiles that its record allows.

## Rules that went out after they were built

- CHUNK-014, DEV-005, SPACE-001 and SPACE-004: only the driver tests them when it opens a volume. A reader without the test returns every file right, so no image can show a wrong answer ([pruned.tsv](pruned.tsv)).

## Held, but not from the writer that the record names, or not seen by the build's own reader

- BTRFS-SB-003: sectors of 64 KiB. The build host's kernel has pages of 4 KiB and refuses the volume. The arm64 kernel of the same version with pages of 64 KiB read it, by hand; the answer is in [expect.tsv](expect.tsv).
- BTRFS-DEV-010 and BTRFS-RAID-019: that the volume opens only for reading was seen by hand. The build opens every volume read only.
- What departs from its record in a command or a value is in [departures.tsv](departures.tsv).

## Where Linux itself goes wrong

The right answer is in [expect.tsv](expect.tsv), and a reader is not asked to do as Linux does ([linux-differs.tsv](linux-differs.tsv)).

- BTRFS-INV-CSUM-001 (b2): a long read of RAID5 data that cannot be rebuilt gives zeros and no error; a short one gives the error. Right: an error.
- BTRFS-INV-LOG-002: the mount never comes back from the replay of the log. Right: an error.
- BTRFS-INV-TREE-012: a listing leaves two names out, though each opens by its name. Right: all names.
- BTRFS-INV-DIR-017: a listing has one name twice. Right: an error, or each name once.

## Held, but no wrong reader proves it

[proof-kinds.tsv](proof-kinds.tsv) has each image, case, mistake and kind. Other than `other data` and `too strict`:

- `gate`: the right reader refuses or fails, and one without the test gives what the unbroken volume holds, or no volume either: BTRFS-DEV-009, BTRFS-DEV-014, BTRFS-INV-CHUNK-001, BTRFS-INV-CHUNK-005, BTRFS-INV-CHUNK-006, BTRFS-INV-CHUNK-009, BTRFS-INV-CHUNK-010, BTRFS-INV-CHUNK-011, BTRFS-INV-CHUNK-012, BTRFS-INV-CHUNK-015, BTRFS-INV-COMP-006, BTRFS-INV-CSUM-004, BTRFS-INV-CSUM-005, BTRFS-INV-CSUM-006, BTRFS-INV-CSUM-007, BTRFS-INV-CSUM-008, BTRFS-INV-DEV-001, BTRFS-INV-DEV-002, BTRFS-INV-DEV-003, BTRFS-INV-DEV-004, BTRFS-INV-DEV-006, BTRFS-INV-DEV-007, BTRFS-INV-DIR-001, BTRFS-INV-DIR-006, BTRFS-INV-DIR-016, BTRFS-INV-FILE-005, BTRFS-INV-INODE-001, BTRFS-INV-LOG-001, BTRFS-INV-SB-001, BTRFS-INV-SB-003, BTRFS-INV-SB-004, BTRFS-INV-SB-005, BTRFS-INV-SB-006, BTRFS-INV-SB-007, BTRFS-INV-SB-011, BTRFS-INV-SUBVOL-002, BTRFS-INV-SUBVOL-009, BTRFS-INV-TREE-001, BTRFS-INV-TREE-007, BTRFS-INV-TREE-010, BTRFS-INV-TREE-011, BTRFS-INV-VERITY-001, BTRFS-INV-XATTR-001.
- `silent`: the wrong reader leaves something out or gives zeros: BTRFS-DIR-005, BTRFS-DIR-012, BTRFS-INV-COMP-003, BTRFS-INV-COMP-005, BTRFS-INV-COMP-007, BTRFS-INV-DIR-013, BTRFS-INV-TREE-008, BTRFS-INV-TREE-012, BTRFS-LOG-001, BTRFS-LOG-003, BTRFS-LOG-005, BTRFS-LOG-006, BTRFS-LOG-009, BTRFS-LOG-017, BTRFS-SUBVOL-012, BTRFS-SUBVOL-015, BTRFS-SUBVOL-016, BTRFS-SUBVOL-018, BTRFS-TREE-005.
- `does not end`: BTRFS-INV-DIR-018, BTRFS-INV-FILE-008, BTRFS-INV-LINK-001, BTRFS-INV-LOG-002, BTRFS-INV-SUBVOL-006.
- `no sibling`: every volume has the form, so the mistake fails on ordinary volumes as well: BTRFS-DIR-001, BTRFS-DIR-002, BTRFS-FILE-001, BTRFS-SB-002, BTRFS-SUBVOL-001, BTRFS-TREE-002.
- `judged`: this reader cannot make the mistake, or a listing does not show it; the reason is in the row: BTRFS-DEV-001, BTRFS-DIR-011, BTRFS-INODE-010, BTRFS-INV-DIR-015, BTRFS-INV-FILE-010, BTRFS-INV-LINK-003, BTRFS-INV-LINK-006, BTRFS-INV-SPACE-002, BTRFS-INV-SPACE-003, BTRFS-INV-SPACE-005, BTRFS-INV-SUBVOL-001, BTRFS-INV-SUBVOL-007, BTRFS-SPACE-001, BTRFS-SPACE-002, BTRFS-SUBVOL-019, BTRFS-SYMLINK-006, BTRFS-TREE-004.
