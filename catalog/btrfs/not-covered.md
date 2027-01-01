# What the `btrfs` collection does not cover

Every form on disk that we know of and that has no image of its own, with the reason. Written by `candidates.py report` from `candidates.tsv`: change the table,
not this text. What makes a form a case, and what valid, damage, guard and check mean, is in `.claude/skills/_shared/case-rules.md`.

| Part | Forms |
|---|---|
| To become a case | 0 |
| Cannot be built | 1 |
| Not decided | 25 |
| Left out | 155 |

## Cannot be built

These would be cases, but we have no way to make the disk. The reason says what is missing.

### Other

- **`judged`: this reader cannot make the mistake or a listing does not show it; the reason**: `judged`: this reader cannot make the mistake, or a listing does not show it; the reason is in the row: BTRFS-VAL-DEVICE-001, BTRFS-VAL-DIR-011, BTRFS-VAL-INODE-010, BTRFS-INV-DIR-015, BTRFS-GRD-EXTENT-020, BTRFS-INV-LINK-003, BTRFS-INV-LINK-006, BTRFS-INV-SPACE-002, BTRFS-INV-SPACE-003, BTRFS-INV-SPACE-005, BTRFS-INV-SUBVOL-001, BTRFS-INV-SUBVOL-007, BTRFS-VAL-SPACE-001, BTRFS-VAL-SPACE-002, BTRFS-VAL-SUBVOL-019, BTRFS-VAL-SYMLINK-006, BTRFS-VAL-TREE-004.
  - Reason: not-covered.md: Held, but no wrong reader proves it

## Not decided

Nobody has judged these yet, or no class of the rule book fits them. The reason says which, where there is one.

### CSUM: checksums of tree blocks and data

- **BTRFS-CHK-CSUM-010 BTRFS-DMG-CSUM-011 (b2): a long read of RAID5 data that cannot be**: BTRFS-CHK-CSUM-010, BTRFS-DMG-CSUM-011 (b2): a long read of RAID5 data that cannot be rebuilt gives zeros and no error; a short one gives the error. Right: an error.
  - Reason: not-covered.md: Where Linux itself goes wrong
- **checksum-on-file-without-checksums** (valid): A file marked "no checksums" has an old, wrong entry in the checksum tree
  - Reason: note 14 (2026-12-31): doubtful on the list: an error and no wrong data, and no real reader seen that does it.
  - Mistake of a careless reader: Checks it and fails a good file
  - Old name: BTRFS-INV-CSUM-009
  - Where it comes from: linux:fs/btrfs/file-item.c:363

### DEVICE: device items, several devices, seed and replace

- **case BTRFS-DMG-DEVICE-009** (damage): fsid change interrupted: superblock flag CHANGING_FSID_V2 on a member (reader refuses the scan)
  - Reason: btrfs restore passes over the flag and gives every file as it was written, so to open the volume is right as well as to refuse it: no careless reader differs from a right one
  - Mistake of a careless reader: Ignores the flag of an unfinished fsid change and opens the set: it lists and reads the files of a volume that must be refused.
  - Old name: BTRFS-DEV-009
  - Where it comes from: linux:fs/btrfs/volumes.c:804 device_list_add

### DIR: directory items and indexes

- **BTRFS-GRD-DIR-018: a listing has one name twice. Right: an error or each name once.**: BTRFS-GRD-DIR-018: a listing has one name twice. Right: an error, or each name once.
  - Reason: not-covered.md: Where Linux itself goes wrong
- **index-below-two** (valid): A name stands at index 1, before the first one that Linux reads
  - Reason: note 14 (2026-12-31): doubtful on the list: a changed key, which no program writes.
  - Mistake of a careless reader: Lists a name that is not there
  - Old name: BTRFS-INV-DIR-012
- **second-record-in-index-item** (valid): A DIR_INDEX item holds a second name
  - Reason: note 14 (2026-12-31): doubtful on the list: nothing explains such a disk.
  - Mistake of a careless reader: Lists a name that is not there
  - Old name: BTRFS-INV-DIR-011

### LOG: log tree and its replay

- **BTRFS-GRD-LOG-024: the mount never comes back from the replay of the log. Right: an error.**: BTRFS-GRD-LOG-024: the mount never comes back from the replay of the log. Right: an error.
  - Reason: not-covered.md: Where Linux itself goes wrong
- **case BTRFS-VAL-LOG-004** (valid): a log tree whose subvolume no longer exists (ROOT_ITEM offset names a deleted subvolume); it is skipped
  - Reason: made by an edit: no driver writes a log whose subvolume is gone, as a commit that drops the subvolume drops the log too; Linux 7.3 passes over the log, and logs kernel warnings at the unmount
  - Mistake of a careless reader: fails to open the volume, or applies or shows the logged files of a subvolume that does not exist.
  - Old name: BTRFS-LOG-004
  - Where it comes from: linux:fs/btrfs/tree-log.c:7822 btrfs_recover_log_trees
- **case BTRFS-VAL-LOG-006** (valid): a DIR_INDEX item in the log naming an inode that neither the subvolume nor the log holds: the name is not added (an older entry of the same name stays)
  - Reason: made by an edit: no driver writes such an item, and nothing explains the disk; Linux 7.3 keeps the older name and does not add the new one, and it logs kernel warnings at the unmount. A trace of a writer that leaves it would bring it back.
  - Mistake of a careless reader: shows an entry with no inode: the listing has a name whose stat fails, or the older file of that name is gone.
  - Old name: BTRFS-LOG-006
  - Where it comes from: linux:fs/btrfs/tree-log.c:2043 delete_conflicting_dir_entry

### RAID: stripe profiles, copies and rebuilding from parity

- **BTRFS-DMG-RAID-012 BTRFS-DMG-RAID-013 is held with RAID1 not with each of the other**: BTRFS-DMG-RAID-012, BTRFS-DMG-RAID-013 is held with RAID1, not with each of the other profiles that its record allows.
  - Reason: not-covered.md: Second values without an image

### SUBVOL: subvolumes, snapshots and their root items

- **case BTRFS-VAL-SUBVOL-006 (note 14)** (valid): the parent of a subvolume's top directory (256): it has no inode reference to the containing directory in its own tree; the parent is the root back reference's parent tree and dirid
  - Reason: The parent of a subvolume's top folder is in no compared field. It can come back with such a field (BTRFS_IOC_SUBVOL_GETFLAGS, BTRFS_IOC_GET_SUBVOL_INFO, the root back reference).
  - Mistake of a careless reader: Takes the parent from the top folder's own reference, which names itself. Right: the parent of `d/s` is `d`.
  - Old name: BTRFS-SUBVOL-006
  - Where it comes from: linux:fs/btrfs/export.c:169 btrfs_get_parent
- **case BTRFS-VAL-SUBVOL-010 (note 14)** (valid): a read-only subvolume or snapshot: root item flags bit 0
  - Reason: The read-only property of a subvolume is in no compared field. It can come back with such a field (BTRFS_IOC_SUBVOL_GETFLAGS, BTRFS_IOC_GET_SUBVOL_INFO, the root back reference).
  - Mistake of a careless reader: Shows a read-only subvolume as writable, or a subvolume inside it as read-only. Right: `ro` and `p` read-only, `s` and `p/inner` not.
  - Old name: BTRFS-SUBVOL-010
  - Where it comes from: linux:fs/btrfs/ioctl.c:1304 btrfs_ioctl_subvol_getflags
- **case BTRFS-VAL-SUBVOL-011 (note 14)** (valid): a root item written by an early kernel without the INODE_ROOT_ITEM_INIT bit (0x80000000) in its embedded inode flags: flags and byte_limit hold undefined bytes and count as zero
  - Reason: The read-only property of a subvolume is in no compared field. It can come back with such a field (BTRFS_IOC_SUBVOL_GETFLAGS, BTRFS_IOC_GET_SUBVOL_INFO, the root back reference).
  - Mistake of a careless reader: takes the flags as stored and reports a writable subvolume as read-only.
  - Old name: BTRFS-SUBVOL-011
  - Where it comes from: linux:fs/btrfs/root-tree.c:449 btrfs_check_and_init_root_item
- **case BTRFS-VAL-SUBVOL-013 (note 14)** (valid): a full root item whose generation_v2 differs from generation (an older kernel rewrote it): every field from generation_v2 on (UUIDs, transids, times) is invalid and counts as absent
  - Reason: The UUIDs and times of a subvolume are in no compared field. It can come back with such a field (BTRFS_IOC_SUBVOL_GETFLAGS, BTRFS_IOC_GET_SUBVOL_INFO, the root back reference).
  - Mistake of a careless reader: returns the stale UUIDs, received UUID and creation time as the subvolume's.
  - Old name: BTRFS-SUBVOL-013
  - Where it comes from: linux:fs/btrfs/root-tree.c:26 btrfs_read_root_item

### SUPER: superblock and its copies

- **BTRFS-VAL-SUPER-003: sectors of 64 KiB. The build host's kernel has pages of 4 KiB and**: BTRFS-VAL-SUPER-003: sectors of 64 KiB. The build host's kernel has pages of 4 KiB and refuses the volume. The arm64 kernel of the same version with pages of 64 KiB read it, by hand; the answer is in \[expect.tsv\](expect.tsv).
  - Reason: not-covered.md: Held, but not from the writer that the record names, or not seen by the build's own reader

### TREE: tree blocks: nodes, leaves, keys, generations

- **BTRFS-INV-TREE-012: a listing leaves two names out though each opens by its name. Right:**: BTRFS-INV-TREE-012: a listing leaves two names out, though each opens by its name. Right: all names.
  - Reason: not-covered.md: Where Linux itself goes wrong

### Other

- **`does not end`: BTRFS-GRD-DIR-019 BTRFS-GRD-EXTENT-018 BTRFS-GRD-LINK-007**: `does not end`: BTRFS-GRD-DIR-019, BTRFS-GRD-EXTENT-018, BTRFS-GRD-LINK-007, BTRFS-GRD-LOG-024, BTRFS-GRD-SUBVOL-022, BTRFS-GRD-SUBVOL-023.
  - Reason: not-covered.md: Held, but no wrong reader proves it
- **`gate`: the right reader refuses or fails and one without the test gives what the**: `gate`: the right reader refuses or fails, and one without the test gives what the unbroken volume holds, or no volume either: BTRFS-DMG-DEVICE-009, BTRFS-DMG-DEVICE-014, BTRFS-GRD-CHUNK-012, BTRFS-INV-CHUNK-005, BTRFS-CHK-CHUNK-013, BTRFS-GRD-CHUNK-014, BTRFS-GRD-CHUNK-014, BTRFS-INV-CHUNK-011, BTRFS-INV-CHUNK-012, BTRFS-INV-CHUNK-015, BTRFS-GRD-COMPRESS-015, BTRFS-INV-CSUM-004, BTRFS-GRD-CSUM-013, BTRFS-INV-CSUM-006, BTRFS-CHK-SUPER-014, BTRFS-DMG-CSUM-014, BTRFS-INV-DEV-001, BTRFS-INV-DEV-002, BTRFS-DMG-DEVICE-021, BTRFS-INV-DEV-004, BTRFS-INV-DEV-006, BTRFS-INV-DEV-007, BTRFS-CHK-DIR-013, BTRFS-CHK-DIR-016, BTRFS-INV-DIR-016, BTRFS-CHK-EXTENT-017, BTRFS-CHK-INODE-016, BTRFS-INV-LOG-001, BTRFS-CHK-SUPER-012, BTRFS-CHK-SUPER-014, BTRFS-CHK-SUPER-014, BTRFS-GRD-SUPER-015, BTRFS-GRD-SUPER-015, BTRFS-GRD-SUPER-016, BTRFS-INV-SB-011, BTRFS-GRD-SUBVOL-020, BTRFS-CHK-SUBVOL-024, BTRFS-GRD-TREE-011, BTRFS-GRD-TREE-014, BTRFS-INV-TREE-010, BTRFS-INV-TREE-011, BTRFS-GRD-VERITY-003, BTRFS-CHK-XATTR-010.
  - Reason: not-covered.md: Held, but no wrong reader proves it
- **`no sibling`: every volume has the form so the mistake fails on ordinary volumes as well:**: `no sibling`: every volume has the form, so the mistake fails on ordinary volumes as well: BTRFS-VAL-DIR-001, BTRFS-VAL-DIR-002, BTRFS-VAL-EXTENT-001, BTRFS-VAL-SUPER-002, BTRFS-VAL-SUBVOL-001, BTRFS-VAL-TREE-002.
  - Reason: not-covered.md: Held, but no wrong reader proves it
- **`silent`: the wrong reader leaves something out or gives zeros: BTRFS-VAL-DIR-005**: `silent`: the wrong reader leaves something out or gives zeros: BTRFS-VAL-DIR-005, BTRFS-VAL-DIR-012, BTRFS-GRD-COMPRESS-013, BTRFS-INV-COMP-005, BTRFS-INV-COMP-007, BTRFS-INV-TREE-008, BTRFS-INV-TREE-012, BTRFS-VAL-LOG-001, BTRFS-VAL-LOG-003, BTRFS-VAL-LOG-005, BTRFS-VAL-LOG-009, BTRFS-VAL-LOG-017, BTRFS-VAL-SUBVOL-012, BTRFS-VAL-SUBVOL-015, BTRFS-VAL-SUBVOL-016, BTRFS-VAL-SUBVOL-018, BTRFS-VAL-TREE-005.
  - Reason: not-covered.md: Held, but no wrong reader proves it
- **BTRFS-VAL-DEVICE-010 and BTRFS-VAL-RAID-017: that the volume opens only for reading was**: BTRFS-VAL-DEVICE-010 and BTRFS-VAL-RAID-017: that the volume opens only for reading was seen by hand. The build opens every volume read only.
  - Reason: not-covered.md: Held, but not from the writer that the record names, or not seen by the build's own reader
- **CHUNK-014 DEV-005 SPACE-001 and SPACE-004: only the driver tests them when it opens a**: CHUNK-014, DEV-005, SPACE-001 and SPACE-004: only the driver tests them when it opens a volume. A reader without the test returns every file right, so no image can show a wrong answer (\[pruned.tsv\](pruned.tsv)).
  - Reason: not-covered.md: Rules that went out after they were built
- **Dropped elements of a rule's break: COMP-003 (a segment length of LZO) COMP-005 (a**: Dropped elements of a rule's break: COMP-003 (a segment length of LZO), COMP-005 (a shorter extent), COMP-007 (zstd inline data), DIR-016 (an extent item), XATTR-001 (a longer value).
  - Reason: not-covered.md: Second values without an image
- **Synology DSM btrfs volumes with vendor fields**: A btrfs volume written by Synology DSM, which carries fields of its own that mainline btrfs does not define (vendor fields).
  - Reason: round 11 reviewer: candidate row only; no Synology source, writer or image is pinned, so no field, class or mistake can be named yet.
- **What departs from its record in a command or a value is in**: What departs from its record in a command or a value is in \[departures.tsv\](departures.tsv).
  - Reason: not-covered.md: Held, but not from the writer that the record names, or not seen by the build's own reader

## Left out

These were cases once, or say the same as another one. They stay here so that nobody adds them again.

### CHUNK: chunk tree and system chunk array: logical to physical

- **A chunk item not flagged REMAPPED has the stripe count of its profile: single 1 DUP 2**: A chunk item not flagged REMAPPED has the stripe count of its profile: single 1, DUP 2, RAID1 2, RAID1C3 3, RAID1C4 4, at least 2 for RAID10, at least 2 for RAID5 and at least 3 for RAID6
  - Reason: rule B-none: r4: Type bits rewritten to single with two stripes and leaf csum fixed: no cause writes the type field alone; quiet wrong data is no guard kind. | r3: Profile/stripe-count mismatch fits no guard kind; quiet wrong data without a nameable cause.
  - Mistake of a careless reader: Maps the chunk as single on its first stripe and returns the wrong 64 KiB unit from the second unit on
  - Old name: BTRFS-INV-CHUNK-002
  - Where it comes from: linux:fs/btrfs/tree-checker.c:1084 btrfs_check_chunk_valid
- **A chunk item's length is not 0 is a multiple of the sector size and is below 4294967295 \***: A chunk item's length is not 0, is a multiple of the sector size and is below 4294967295 \* 65536, and the chunk's logical start (the key offset) is a multiple of the sector size and its sum with length does not overflow 64 bits
  - Reason: rule B-none: r4: Chunk length 0 with leaf csum fixed has no cause; the record sentence is a reader that ignores length and reads right, so no hang, crash or read outside. | r3: Between guard zero-size and out; sentence names no guard outcome, and chunk zero-size guard is held by CHUNK-001.
  - Mistake of a careless reader: Picks the chunk by its logical start alone, ignores the length and reads the files as if the image were valid
  - Old name: BTRFS-INV-CHUNK-005
  - Where it comes from: linux:fs/btrfs/tree-checker.c:996 btrfs_check_chunk_valid
- **A chunk item's stripe_len is 65536**: A chunk item's stripe_len is 65536
  - Reason: rule B-none: r4: stripe_len 32768 is a plausible nonzero size, no writer or cause; the careless reader stays inside the volume with wrong data, not a guard kind. | r3: Between guard zero-size (impossible size) and out; reader stays inside the volume, wrong data only.
  - Mistake of a careless reader: Maps with the stored 32 KiB unit and returns the other stripe's data as file offset 32768
  - Old name: BTRFS-INV-CHUNK-004
  - Where it comes from: linux:fs/btrfs/tree-checker.c:1007 btrfs_check_chunk_valid
- **A chunk item's type has at most one profile bit**: A chunk item's type has at most one profile bit
  - Reason: rule B-none: r4: Two known profile bits is not an unknown type (no check) and no cause writes a type field alone; quiet wrong data only. | r3: Between check version (merge into CHUNK-006) and out; invalid combination of known bits, quiet wrong data.
  - Mistake of a careless reader: Tests the RAID1 bit first and reads stripe 0 as a full copy, returning wrong bytes from the second 64 KiB unit on
  - Old name: BTRFS-INV-CHUNK-007
  - Where it comes from: linux:fs/btrfs/tree-checker.c:1034 btrfs_check_chunk_valid
- **A RAID10 chunk item not flagged REMAPPED has sub_stripes 2**: A RAID10 chunk item not flagged REMAPPED has sub_stripes 2
  - Reason: rule 3: r4: Same mistake (takes sub_stripes from disk) as the older-mkfs sub_stripes 0 case BTRFS-VAL-CHUNK-008 (causes e); value 1 has no writer and is only another value. | r3: Torn between guard zero-size (impossible divisor) and out; outcome is quiet wrong data, not hang/crash/out-of-bounds.
  - Mistake of a careless reader: Takes sub_stripes from disk and reads unit 1 from the copy of unit 0 instead of the second mirror pair
  - Old name: BTRFS-INV-CHUNK-003
  - Where it comes from: linux:fs/btrfs/tree-checker.c:1084 btrfs_check_chunk_valid
- **A system chunk array entry is byte for byte the chunk item of the same logical start in**: A system chunk array entry is byte for byte the chunk item of the same logical start in the chunk tree
  - Reason: rule B-none: r4: Sys array and chunk tree are written in one commit; a hand-moved stripe offset with root planted and super csum fixed is no cause d shape. | r3: Between damage d and out; one field changed with checksum fixed and root planted, no cause shows that shape.
  - Mistake of a careless reader: Lets the chunk tree's item replace the array's entry, so it never meets the disagreement and mounts
  - Old name: BTRFS-INV-CHUNK-012
  - Where it comes from: linux:fs/btrfs/volumes.c:7715 read_one_chunk
- **Every chunk stripe has exactly one device extent at the stripe's devid and offset and of**: Every chunk stripe has exactly one device extent, at the stripe's devid and offset and of the chunk's per-device length, and every device extent belongs to a chunk stripe
  - Reason: retired in the catalog
  - Old name: BTRFS-INV-CHUNK-014
  - Where it comes from: linux:fs/btrfs/volumes.c:8653 verify_one_dev_extent
- **Every chunk stripe has exactly one device extent at the stripe's devid and offset and of (2)**: Every chunk stripe has exactly one device extent, at the stripe's devid and offset and of the chunk's per-device length, and every device extent belongs to a chunk stripe
  - Reason: write-only; a reader maps addresses by the chunk items; the device extents serve the allocator, and one that does not compare the two returns every file right; kept: -
  - Old name: BTRFS-INV-CHUNK-014
- **Every system chunk array entry (disk key chunk and all its stripes) ends at or before** (guard): Every system chunk array entry (disk key, chunk and all its stripes) ends at or before sys_chunk_array_size
  - Reason: Second length-past guard on the same system chunk array; kept CHUNK-009.
  - Mistake of a careless reader: Parses bytes beyond the declared array size as part of the chunk and mounts
  - Old name: BTRFS-INV-CHUNK-010
  - Where it comes from: linux:fs/btrfs/disk-io.c:2366 validate_sys_chunk_array
- **Every system chunk array entry has a key of type CHUNK_ITEM (228) and a chunk whose type**: Every system chunk array entry has a key of type CHUNK_ITEM (228) and a chunk whose type has the SYSTEM bit
  - Reason: rule B-none: r4: Key type 216 is a known type in the wrong place, not unknown; the careless reader mounts and shows right content, no cause. | r3: Between check version and out; known but wrong key type, reader shows nothing wrong.
  - Mistake of a careless reader: Walks the array as chunk entries without testing the key type or the SYSTEM bit and mounts
  - Old name: BTRFS-INV-CHUNK-011
  - Where it comes from: linux:fs/btrfs/disk-io.c:2354 validate_sys_chunk_array
- **removed case BTRFS-GRD-CHUNK-012** (guard): The data chunk item has num_stripes 0.
  - Reason: note 14 (2026-12-31, the owner's list): a guard must be realistic, and this one is not: every tree block and the superblock have a checksum and are never written in place
  - Mistake of a careless reader: Divides the stripe number by num_stripes (0) or maps the chunk nowhere instead of refusing the item, and crashes or reads nothing
  - Old name: BTRFS-INV-CHUNK-001#0
  - Where it comes from: linux:fs/btrfs/tree-checker.c:967 btrfs_check_chunk_valid
- **removed case BTRFS-GRD-CHUNK-014** (guard): The sys_chunk_array_size of the super block is 2049, one above the 2048 bytes of the array.
  - Reason: note 14 (2026-12-31, the owner's list): a guard must be realistic, and this one is not: every tree block and the superblock have a checksum and are never written in place
  - Mistake of a careless reader: Takes the size 2049 as it is, reads the real entry and the left-over copy behind it, stops at the zero bytes that follow and mounts, where it must refuse
  - Old name: BTRFS-INV-CHUNK-009#0,BTRFS-INV-CHUNK-010
  - Where it comes from: linux:fs/btrfs/disk-io.c:2322 validate_sys_chunk_array
- **removed case BTRFS-GRD-CHUNK-015** (guard): The extent of /big points at logical address 4194304, which lies below the first chunk (13631488).
  - Reason: note 14 (2026-12-31, the owner's list): a guard must be realistic, and this one is not: every tree block and the superblock have a checksum and are never written in place
  - Mistake of a careless reader: Takes the nearest chunk, or logical as physical, and returns unrelated bytes
  - Old name: BTRFS-INV-CHUNK-013#0
  - Where it comes from: linux:fs/btrfs/volumes.c:3443 btrfs_get_chunk_map
- **the device item copy in the super block differs from the chunk tree's device item in**: the device item copy in the super block differs from the chunk tree's device item in total_bytes and bytes_used; the reader takes sizes from the chunk tree item
  - Reason: rule B-none: r5: Super dev_item total_bytes/bytes_used are only written (disk-io.c:4195-4197), never read: sizes come from the chunk tree DEV_ITEM; no leniency. | r4: Super dev_item 1 MiB/0 against the chunk tree item: every commit writes both from one value, no cause a-e leaves this pair, and no wr
  - Mistake of a careless reader: Takes the device size or use from the super block's dev_item and rejects valid chunks or reports wrong sizes
  - Old name: BTRFS-CHUNK-012
  - Where it comes from: linux:fs/btrfs/volumes.c:7885 read_one_dev
- **The item size of a chunk item with num_stripes above 0 is 48 + 32 \* num_stripes bytes**: The item size of a chunk item with num_stripes above 0 is 48 + 32 \* num_stripes bytes
  - Reason: rule B-none: r4: num_stripes below what the item holds is not a count past its container; no cause or writer, quiet wrong data. | r3: Count below its container fits no guard kind; quiet wrong data, cause not named.
  - Mistake of a careless reader: Trusts num_stripes and reads every unit from the first stripe, so all but the first unit are wrong
  - Old name: BTRFS-INV-CHUNK-008
  - Where it comes from: linux:fs/btrfs/tree-checker.c:1124 check_leaf_chunk_item
- **The logical ranges of two chunk items do not overlap**: The logical ranges of two chunk items do not overlap
  - Reason: rule B-none: r4: Lengthened chunk overlapping the next, leaf csum fixed: no cause writes length alone; overlap is not one of the four guard kinds. | r3: Overlap is not one of the four guard kinds; dev extent also mismatched; no cause named.
  - Mistake of a careless reader: Accepts two chunks that claim the same addresses and resolves an address there by whichever it finds
  - Old name: BTRFS-INV-CHUNK-015
  - Where it comes from: linux:fs/btrfs/volumes.c:8653 verify_one_dev_extent

### COMPRESS: compressed extents: zlib, LZO, zstd

- **A compressed extent holds a stream its decoder accepts: valid zlib data a zstd frame**: A compressed extent holds a stream its decoder accepts: valid zlib data, a zstd frame (writers make windows of at most 128 KiB; the exact window limit of the reader is not known, v7.3 read 256 KiB without an error and refused 8 MiB), or LZO segments that are valid LZO1X
  - Reason: rule E: r4: Reserved deflate block type with the data csum recomputed is codec inside; a lost sector would fail the data csum instead (BTRFS-CHK-CSUM-010, BTRFS-DMG-CSUM-011). | r3: Broken zlib stream with data checksum recomputed is codec inside; no cause.
  - Mistake of a careless reader: Swallows the decoder error and returns zeros or partial data as the file
  - Old name: BTRFS-INV-COMP-005
  - Where it comes from: linux:fs/btrfs/zlib.c:425 Z_STREAM_END
- **A preallocated file extent item has compression 0**: A preallocated file extent item has compression 0
  - Reason: rule B-none: r4: Prealloc item with compression byte set: no writer, no cause writes that byte alone; read error vs zeros is no guard kind. | r3: Field combination fits no guard or check kind; planted stream, cause not named.
  - Mistake of a careless reader: Lets the preallocated type win over the compression byte and returns 16384 zero bytes where Linux gives an error
  - Old name: BTRFS-INV-COMP-002
  - Where it comes from: btrfs-progs:check/main.c:1793 I_ERR_BAD_FILE_EXTENT
- **removed case BTRFS-GRD-COMPRESS-013** (guard): The first segment length of the LZO extent of /f is 6647, where its stored value is 2213.
  - Reason: note 14 (2026-12-31, the owner's list): a guard must be realistic, and this one is not: file data has a checksum too, made right again
  - Mistake of a careless reader: Follows the LZO lengths past the extent's bytes or past a fixed buffer and crashes or returns foreign bytes
  - Old name: BTRFS-INV-COMP-003#1
  - Where it comes from: linux:fs/btrfs/lzo.c:448 lzo header invalid
- **removed case BTRFS-GRD-COMPRESS-015** (guard): The compressed extent of /g has disk_num_bytes 135168 (128 KiB and one sector), more than the data it holds.
  - Reason: note 14 (2026-12-31, the owner's list): a guard must be realistic, and this one is not: every tree block and the superblock have a checksum and are never written in place
  - Mistake of a careless reader: Sizes a fixed 128 KiB input buffer and overruns it, or allocates whatever disk_num_bytes says and reads other extents as stream
  - Old name: BTRFS-INV-COMP-006#0
  - Where it comes from: linux:fs/btrfs/compression.c:587 btrfs_submit_compressed_read
- **The stream of a compressed inline extent decompresses to at least ram_bytes bytes**: The stream of a compressed inline extent decompresses to at least ram_bytes bytes
  - Reason: rule B-none: r4: Short self-ended zlib stream in an inline item with leaf csum fixed: no writer or cause; Linux refuses, so it is not valid old bytes behind a length. | r3: Fits no guard kind; stale tail bytes but no cause named.
  - Mistake of a careless reader: Zero-fills the short output as for a regular extent and returns a silently cut file as good data
  - Old name: BTRFS-INV-COMP-007
  - Where it comes from: linux:fs/btrfs/zlib.c:491 zlib_decompress

### CSUM: checksums of tree blocks and data

- **Every sector of a regular (not preallocated not hole) extent referenced by a file without**: Every sector of a regular (not preallocated, not hole) extent referenced by a file without NODATASUM has an entry in the checksum tree
  - Reason: rule B-none: r4: Checksum item trimmed by key, offset and size edits with planted data and leaf csum fixed: no cause leaves that shape. | r3: Missing entry fits no guard or check kind; planted bytes, cause not named.
  - Mistake of a careless reader: Returns the data as sound where Linux gives a read error for a sector without a checksum entry
  - Old name: BTRFS-INV-CSUM-003
  - Where it comes from: linux:fs/btrfs/file-item.c:467 btrfs_lookup_bio_sums
- **Every tree block has in each copy in its first csum_size bytes the checksum (of the super**: Every tree block has, in each copy, in its first csum_size bytes the checksum (of the super block's csum_type) of bytes 32 to the end of the node
  - Reason: same-mistake; the same check of a tree block; a leaf below a root is read by the same call; BTRFS-CHK-CSUM-012, csum byte 0 of tree block at level 0, index 0 of tree 7, all copies = stored byte XOR 0xff
  - Same as: BTRFS-CHK-CSUM-012
- **No checksum tree entry covers a sector of a data extent that only files with the**: No checksum tree entry covers a sector of a data extent that only files with the NODATASUM inode flag reference
  - Reason: rule B-none: r5: The kernel uses the NODATASUM flag with its ordinary meaning and never looks at the checksum entry (the flipped byte); no other writing of a value is accepted, only an unchecked combination. | r4: Linux sets NODATASUM only on empty files (ioctl setflags), no writer known per record
  - Mistake of a careless reader: Verifies data whenever a checksum entry is found and fails the read of a file that reads correctly
  - Old name: BTRFS-INV-CSUM-009
  - Where it comes from: linux:fs/btrfs/file-item.c:363
- **removed case BTRFS-GRD-CSUM-013** (guard): The checksum item in the root leaf of tree 7 is 66 bytes long, which is not a whole number of 4-byte entries.
  - Reason: note 14 (2026-12-31, the owner's list): a guard must be realistic, and this one is not: every tree block and the superblock have a checksum and are never written in place
  - Mistake of a careless reader: Rounds the entry count and reads a checksum past the item end
  - Old name: BTRFS-INV-CSUM-005#0
  - Where it comes from: linux:fs/btrfs/tree-checker.c:411 check_csum_item
- **The key offset of a checksum item the logical address of its first sector is a multiple**: The key offset of a checksum item, the logical address of its first sector, is a multiple of the sector size
  - Reason: rule B-none: r4: Unaligned csum key offset, leaf csum fixed: no writer or cause; false errors or wrong compare is no guard kind. | r3: Fits no guard kind; quiet false errors, cause not named.
  - Mistake of a careless reader: Computes a fractional or shifted entry index and compares sectors with the wrong checksums
  - Old name: BTRFS-INV-CSUM-006
  - Where it comes from: linux:fs/btrfs/tree-checker.c:405 check_csum_item
- **The sector ranges of the checksum items do not overlap: each item's key offset plus its**: The sector ranges of the checksum items do not overlap: each item's key offset plus its number of entries times sectorsize is at most the key offset of the next item
  - Reason: rule B-none: r4: Overlapping checksum items from one moved key, leaf csum fixed: no cause; overlap is no guard kind. | r3: Overlap is no guard kind; edit also breaks two other rules.
  - Mistake of a careless reader: Takes the entry from whichever item the search lands on and reports false errors or accepts bad data
  - Old name: BTRFS-INV-CSUM-004
  - Where it comes from: linux:fs/btrfs/tree-checker.c:424 check_csum_item
- **The super block flags hold neither CHANGING_DATA_CSUM nor CHANGING_META_CSUM**: The super block flags hold neither CHANGING_DATA_CSUM nor CHANGING_META_CSUM
  - Reason: same-mistake; one mask of super flags; BTRFS-DMG-CSUM-014, flags of super block = flags of the base | 0x10000000000
  - Same as: BTRFS-DMG-CSUM-014
- **When super log_root is not 0 the tree block at that logical address the root of the log (2)**: When super log_root is not 0, the tree block at that logical address, the root of the log root tree, has a correct checksum, header level log_root_level and header generation equal to the super generation + 1
  - Reason: same-mistake; the checksum of a tree block is CSUM-002; the generation is what only the log root has; BTRFS-INV-LOG-001, csum of btrfs_header of the tree block at logical log_root (the log root tree), all copi = fill 00 32
  - Same as: BTRFS-CHK-CSUM-012

### DEVICE: device items, several devices, seed and replace

- **A device item in the chunk tree has key objectid 1 an item size of 98 (btrfs_dev_item)**: A device item in the chunk tree has key objectid 1, an item size of 98 (btrfs_dev_item) and a devid equal to its key offset
  - Reason: rule B-none: r4: devid field differing from the key, leaf csum fixed: no writer or cause; not a check or guard kind. | r3: Fits no guard or check kind; cause not named.
  - Mistake of a careless reader: Keys a device by the item's devid and reads RAID0 stripes from the wrong image
  - Old name: BTRFS-INV-DEV-002
  - Where it comes from: linux:fs/btrfs/tree-checker.c:1182 check_dev_item
- **A replace target device (devid 0) is present only when the dev tree holds a replace item**: A replace target device (devid 0) is present only when the dev tree holds a replace item of the right size in state STARTED (1) or SUSPENDED (4)
  - Reason: rule B-none: r4: A cancel cut before the target super is scratched might leave this, but no causes line or traced source names it; state field edited alone. | r3: Fits no guard or check kind; cause not named.
  - Mistake of a careless reader: Treats the leftover replace target as a member and returns wrong bytes
  - Old name: BTRFS-INV-DEV-007
  - Where it comes from: linux:fs/btrfs/dev-replace.c:101 btrfs_init_dev_replace
- **A seed device's super generation equals the generation in that device's item in the**: A seed device's super generation equals the generation in that device's item in the sprout's chunk tree
  - Reason: rule B-none: r4: Cause d (seed written after sprouting) changes the seed; here the sprout item generation is edited alone with leaf csum fixed and the seed is unchanged. | r3: Between damage d and out; seed actually unchanged, one field edited, no cause.
  - Mistake of a careless reader: Uses a seed that has changed since sprouting and returns wrong content
  - Old name: BTRFS-INV-DEV-006
  - Where it comes from: linux:fs/btrfs/volumes.c:7947 read_one_dev
- **Every chunk stripe's devid and dev_uuid together are those of one device item**: Every chunk stripe's devid and dev_uuid together are those of one device item
  - Reason: rule B-none: r4: Stripe dev_uuid replaced with a pattern, leaf csum fixed: no cause; the careless reader reads right data, no reader shows wrong. | r3: Reader shows nothing wrong; fits no class, no cause.
  - Mistake of a careless reader: Matches the stripe to a device by devid alone and reads it
  - Old name: BTRFS-INV-DEV-001
  - Where it comes from: linux:fs/btrfs/volumes.c:7757 read_one_chunk
- **The super block's dev_item.fsid equals the filesystem's metadata UUID (metadata_uuid with**: The super block's dev_item.fsid equals the filesystem's metadata UUID (metadata_uuid with METADATA_UUID, else fsid)
  - Reason: rule B-none: r4: Foreign dev_item.fsid with super csum fixed on a single device: no cause (an fsid change marks CHANGING_FSID); careless reader returns every file. | r3: Single device, careless reader returns every file; no class.
  - Mistake of a careless reader: Assembles a foreign device into the set
  - Old name: BTRFS-INV-DEV-004
  - Where it comes from: linux:fs/btrfs/disk-io.c:2500 validate_super
- **The super block's num_devices is not 0**: The super block's num_devices is not 0
  - Reason: retired in the catalog
  - Old name: BTRFS-INV-DEV-005
  - Where it comes from: linux:fs/btrfs/disk-io.c:2566 validate_super
- **The super block's num_devices is not 0 (2)**: The super block's num_devices is not 0
  - Reason: write-only; the count serves the driver when it waits for devices; a reader that ignores it, or takes the device items, returns every file right; kept: -
  - Old name: BTRFS-INV-DEV-005

### DIR: directory items and indexes

- **A DIR_INDEX item holds exactly one record**: A DIR_INDEX item holds exactly one record
  - Reason: rule B-none: r5: readdir reads only the first record of a DIR_INDEX item; the second record is never looked at. | r4: Second record in a DIR_INDEX item: ntfs2btrfs (causes e) duplicates in DIR_ITEM, not DIR_INDEX; no cause for this shape. | r3: Fits no guard or check kind.
  - Mistake of a careless reader: Returns every record of the item, and so a name that is not there
  - Old name: BTRFS-INV-DIR-011
  - Where it comes from: btrfs-progs:check/main.c:1571
- **A directory entry name holds no "/" and no NUL byte and is neither "." nor ".."**: A directory entry name holds no "/" and no NUL byte and is neither "." nor ".."
  - Reason: rule E: r4: A slash in a name is odd text grammar; no writer or cause, no hang or read outside. | r3: Between out E and a guard; name bytes are text metadata.
  - Mistake of a careless reader: Returns a name that walks into another path
  - Old name: BTRFS-INV-DIR-005
  - Where it comes from: linux:fs/readdir.c:159
- **an XATTR_ITEM whose key offset is not the hash of the name it holds**: an XATTR_ITEM whose key offset is not the hash of the name it holds
  - Reason: same-mistake; hash mismatch on the same key-offset check as for directory items; a scanning reader reads the attribute right; whole rule
  - Same as: BTRFS-CHK-DIR-013
- **In a subvolume tree every DIR_ITEM DIR_INDEX INODE_REF INODE_EXTREF XATTR_ITEM and**: In a subvolume tree every DIR_ITEM, DIR_INDEX, INODE_REF, INODE_EXTREF, XATTR_ITEM and EXTENT_DATA item belongs to an objectid that has an inode item, which precedes it in key order
  - Reason: rule B-none: r4: INODE_REF moved to an objectid without inode, leaf csum fixed: no cause; not a guard kind. | r3: Fits no guard or check kind.
  - Mistake of a careless reader: Lists entries of an ownerless directory, or takes them for the neighbouring inode's
  - Old name: BTRFS-INV-DIR-016
  - Where it comes from: linux:fs/btrfs/tree-checker.c:198
- **In a subvolume tree every name has both a DIR_ITEM record and a DIR_INDEX item with the**: In a subvolume tree every name has both a DIR_ITEM record and a DIR_INDEX item with the same location, type and name
  - Reason: rule B-none: r4: One name byte changed in DIR_INDEX, leaf csum fixed: no writer or cause. | r3: Fits no guard or check kind.
  - Mistake of a careless reader: Uses one of the two for both listing and lookup, so it lists a name that does not open, or the reverse
  - Old name: BTRFS-INV-DIR-010
  - Where it comes from: linux:fs/btrfs/inode.c:5807
- **Only an inode whose mode is a directory has DIR_ITEM and DIR_INDEX items**: Only an inode whose mode is a directory has DIR_ITEM and DIR_INDEX items
  - Reason: rule B-none: r5: The kernel uses mode and dir type with their ordinary meaning (regular file); the leftover dir entries are never looked at. No other writing of a value. | r4: Directory mode rewritten to regular, leaf csum fixed: no writer or cause; no guard kind. | r3: Fits no guard or check kind.
  - Mistake of a careless reader: Decides directory or file by the presence of entries and lists a file as a directory
  - Old name: BTRFS-INV-DIR-015
  - Where it comes from: btrfs-progs:check/main.c:877
- **removed case BTRFS-GRD-DIR-014** (guard): The DIR_INDEX item of /d/apple has name_len 200, 195 bytes past the end of its 35-byte item.
  - Reason: note 14 (2026-12-31, the owner's list): a guard must be realistic, and this one is not: every tree block and the superblock have a checksum and are never written in place
  - Mistake of a careless reader: Reads past the item and returns a garbage name or crashes
  - Old name: BTRFS-INV-DIR-002#0
  - Where it comes from: linux:fs/btrfs/tree-checker.c:653
- **removed case BTRFS-GRD-DIR-015** (guard): the DIR_INDEX item of the 255-byte name in /d gets a name of 256 bytes, its length field says 256, and the item grows by one byte
  - Reason: note 14 (2026-12-31, the owner's list): a guard must be realistic, and this one is not: every tree block and the superblock have a checksum and are never written in place; no writer of 256-byte file names is known (attributes have one, a Damage case already)
  - Mistake of a careless reader: Returns an over-long name or overflows a fixed 255-byte buffer
  - Old name: BTRFS-INV-DIR-003#0
  - Where it comes from: linux:fs/btrfs/tree-checker.c:629
- **removed case BTRFS-GRD-DIR-018** (guard): d holds zebra, apple and mango at the indexes 2, 3 and 4; a DIR_INDEX item of index 5 with no byte in it is added behind that of mango.
  - Reason: note 14 (2026-12-31, the owner's list): a guard must be realistic, and this one is not: every tree block and the superblock have a checksum and are never written in place
  - Mistake of a careless reader: Reads a record at the place of the empty item without testing its size, finds that of mango and lists mango twice
  - Old name: BTRFS-INV-DIR-017#0
  - Where it comes from: linux:fs/btrfs/tree-checker.c:561
- **removed case BTRFS-GRD-DIR-019** (guard): The last entry mango of /d has the directory index 2^64-1 in its DIR_INDEX key and its INODE_REF.
  - Reason: note 14 (2026-12-31, the owner's list): a guard must be realistic, and this one is not: a circle at the largest number: every tree block and the superblock have a checksum and are never written in place
  - Mistake of a careless reader: Computes the next position as offset + 1, wraps to 0 and lists the directory again without end
  - Old name: BTRFS-INV-DIR-018#0
  - Where it comes from: linux:fs/btrfs/inode.c:6201
- **The inode that a directory entry's INODE_ITEM location names exists in the same subvolume**: The inode that a directory entry's INODE_ITEM location names exists in the same subvolume
  - Reason: rule B-none: r4: Re-pointed entry with leaf csum fixed: a lost leaf write (b) leaves a stale-generation block, not this shape; no half-delete leaves it. | r3: Between damage a (half a delete) and out; shape is a re-pointed entry, not a torn delete.
  - Mistake of a careless reader: Lists a file that cannot be read, or takes the next inode item and shows the mode, times and size of another file
  - Old name: BTRFS-INV-DIR-009
  - Where it comes from: linux:fs/btrfs/inode.c:4103
- **The key offset of a DIR_INDEX item is 2 or more**: The key offset of a DIR_INDEX item is 2 or more
  - Reason: rule B-none: r5: readdir starts at index 2 and never reaches the index-1 item; the program never looks at it. | r4: Index item at offset 1 inserted by hand: indexes start at 2 in every writer, no cause. | r3: how says own-writer but image is an editor insert of a forbidden key; between valid and out
  - Mistake of a careless reader: Lists an entry the reference readdir never returns
  - Old name: BTRFS-INV-DIR-012
  - Where it comes from: linux:fs/btrfs/inode.c:6373
- **The location key of an entry is INODE_ITEM with objectid from 256 to -256 and offset 0 or**: The location key of an entry is INODE_ITEM with objectid from 256 to -256 and offset 0, or ROOT_ITEM with a subvolume tree id
  - Reason: rule 3: r4: Unknown location key type is the check held by BTRFS-CHK-DIR-016 for the same structure; no cause for this value. | r3: Between check version (merge into BTRFS-CHK-DIR-016) and out.
  - Mistake of a careless reader: Takes only the number out of the location and shows the folder of that number, with no error
  - Old name: BTRFS-INV-DIR-008
  - Where it comes from: linux:fs/btrfs/tree-checker.c:455
- **The name of a directory entry is not empty (name_len >= 1)**: The name of a directory entry is not empty (name_len >= 1)
  - Reason: rule B-none: r4: Empty-name entry repacked by hand: no writer or cause; record length is never 0, so no loop, and no reader was seen to hang. | r3: Between guard zero-size and out; record length never 0, so no loop.
  - Mistake of a careless reader: Lists an entry with an empty name, or loops on it
  - Old name: BTRFS-INV-DIR-004
  - Where it comes from: linux:fs/btrfs/tree-checker.c:572
- **The type byte of a DIR_ITEM or DIR_INDEX record without the 0x80 bit is 1 to 7**: The type byte of a DIR_ITEM or DIR_INDEX record, without the 0x80 bit, is 1 to 7
  - Reason: same-mistake; one range test of the type byte; BTRFS-CHK-DIR-016, type of dir item of the name apple in directory d of subvolume 5 = 8; type of dir index item of the name apple in directory d of subvolume 5 = 8
  - Same as: BTRFS-CHK-DIR-016
- **The type of a directory entry matches the file type of the mode of the inode it points to**: The type of a directory entry matches the file type of the mode of the inode it points to
  - Reason: rule B-none: r4: Entry type changed in both entries, leaf csum fixed: no writer or cause; not a guard or check kind. | r3: Fits no guard or check kind; cause not named.
  - Mistake of a careless reader: Trusts the entry type and returns the file's bytes as the target of a link
  - Old name: BTRFS-INV-DIR-007
  - Where it comes from: linux:fs/btrfs/inode.c:6107

### EXTENT: file extent items: inline, regular, preallocated, holes

- **an EXTENT_DATA item in a log tree has type inline regular or prealloc**: an EXTENT_DATA item in a log tree has type inline, regular or prealloc
  - Reason: same-mistake; log extent items have the layout and decoder of committed ones; unknown type read as regular is the same mistake; whole rule
  - Same as: BTRFS-CHK-EXTENT-017
- **An EXTENT_DATA item is at least 21 bytes long and a regular or preallocated one is** (guard): An EXTENT_DATA item is at least 21 bytes long, and a regular or preallocated one is exactly 53
  - Reason: Between length-past and zero-size (impossible item size); kept BTRFS-GRD-EXTENT-016.
  - Mistake of a careless reader: Reads the fields past the item from its neighbour and returns data from a wrong address
  - Old name: BTRFS-INV-FILE-003
  - Where it comes from: linux:fs/btrfs/tree-checker.c:239 item_size
- **An inline extent holds at most one sector: uncompressed ram_bytes is below the sector**: An inline extent holds at most one sector: uncompressed, ram_bytes is below the sector size (at most 4095 at 4 KiB); compressed, ram_bytes is at most the sector size
  - Reason: same-mistake; one bound of an inline item, at one sector; BTRFS-DMG-EXTENT-015, ram_bytes of btrfs_file_extent_item of the extent covering offset 0 of /i, all copies = 4097; size of btrfs_inode_item of /i, all copies = 4097
  - Same as: BTRFS-DMG-EXTENT-015
- **An inline file extent item has key offset 0**: An inline file extent item has key offset 0
  - Reason: rule B-none: r4: Inline item key moved to 4096, leaf csum fixed: no writer or cause named. | r3: Fits no guard or check kind.
  - Mistake of a careless reader: Places the inline bytes at the key offset and returns content Linux never shows
  - Old name: BTRFS-INV-FILE-011
  - Where it comes from: linux:fs/btrfs/tree-checker.c:275 invalid file_offset for inline
- **ram_bytes disk_bytenr disk_num_bytes offset and num_bytes of a regular or preallocated**: ram_bytes, disk_bytenr, disk_num_bytes, offset and num_bytes of a regular or preallocated file extent item are each a multiple of the sector size
  - Reason: rule B-none: r4: Extent offset 10 written alone with leaf csum fixed: no writer or cause. | r3: Fits no guard or check kind.
  - Mistake of a careless reader: Rounds or uses the value as it is and returns bytes from a shifted place with no error
  - Old name: BTRFS-INV-FILE-007
  - Where it comes from: linux:fs/btrfs/tree-checker.c:333 CHECK_FE_ALIGNED
- **removed case BTRFS-GRD-EXTENT-016** (guard): The inline extent of /s has ram_bytes 200 where it holds 100 bytes, and the inode of /s has size and nbytes 200.
  - Reason: note 14 (2026-12-31, the owner's list): a guard must be realistic, and this one is not: every tree block and the superblock have a checksum and are never written in place
  - Mistake of a careless reader: Copies ram_bytes bytes and reads past the item, returning neighbouring items' bytes
  - Old name: BTRFS-INV-FILE-002#0,BTRFS-INV-FILE-003,BTRFS-INV-SYMLINK-002
  - Where it comes from: linux:fs/btrfs/tree-checker.c:288 ram_bytes
- **removed case BTRFS-GRD-EXTENT-018** (guard): The hole extent of /m at file offset 65536 has num_bytes and ram_bytes 0xFFFFFFFFFFFFF000, so its end wraps to 61440.
  - Reason: note 14 (2026-12-31, the owner's list): a guard must be realistic, and this one is not: every tree block and the superblock have a checksum and are never written in place
  - Mistake of a careless reader: Wraps to a negative position and loops
  - Old name: BTRFS-INV-FILE-008#1
  - Where it comes from: linux:fs/btrfs/tree-checker.c:363 file extent end range
- **removed case BTRFS-GRD-EXTENT-019** (guard): The extent of /p at file offset 65536 has num_bytes 0.
  - Reason: note 14 (2026-12-31, the owner's list): a guard must be realistic, and this one is not: every tree block and the superblock have a checksum and are never written in place
  - Mistake of a careless reader: Advances its read position by num_bytes and never ends
  - Old name: BTRFS-INV-FILE-009#0
  - Where it comes from: btrfs-progs:check/main.c:1788 I_ERR_BAD_FILE_EXTENT
- **removed case BTRFS-GRD-EXTENT-020** (guard): The extent of /p at file offset 0 starts 4096 bytes into its stored extent (offset 4096) and still has the full num_bytes.
  - Reason: note 14 (2026-12-31, the owner's list): a guard must be realistic, and this one is not: every tree block and the superblock have a checksum and are never written in place
  - Mistake of a careless reader: Keeps only the 65536 bytes of the stored extent and copies num_bytes from offset 4096, so it crashes or gives zeros or an error for bytes 61440 to 65535 of /p, where Linux returns the first 4096 bytes of /x
  - Old name: BTRFS-INV-FILE-010#0
  - Where it comes from: btrfs-progs:check/main.c:1790 num_bytes + extent_offset
- **The compression byte of every EXTENT_DATA item is 0 (none) 1 (zlib) 2 (LZO) or 3 (zstd)** (check): The compression byte of every EXTENT_DATA item is 0 (none), 1 (zlib), 2 (LZO) or 3 (zstd)
  - Reason: Unknown encoding of the file extent item; one version check per structure, kept BTRFS-CHK-EXTENT-017.
  - Mistake of a careless reader: Falls back to uncompressed and returns raw bytes with no error
  - Same as: BTRFS-CHK-EXTENT-017
  - Old name: BTRFS-INV-COMP-001
  - Where it comes from: linux:fs/btrfs/tree-checker.c:259 check_extent_data_item
- **The encryption byte of a file extent item is 0** (check): The encryption byte of a file extent item is 0
  - Reason: One version check per file extent item; kept BTRFS-CHK-EXTENT-017.
  - Mistake of a careless reader: Ignores the encryption byte and returns ciphertext as content
  - Same as: BTRFS-CHK-EXTENT-017
  - Old name: BTRFS-INV-FILE-005
  - Where it comes from: linux:fs/btrfs/tree-checker.c:267 invalid encryption
- **The key offset of every EXTENT_DATA item is a multiple of the sector size**: The key offset of every EXTENT_DATA item is a multiple of the sector size
  - Reason: rule B-none: r4: WinBtrfs (causes e) leaves a hole item at offset 10 after an inline extent without NO_HOLES; this image is a data extent at 131082 on NO_HOLES, not that shape. | r3: Fits no guard or check kind.
  - Mistake of a careless reader: Lays the extent at the key's byte and returns the data 10 bytes late
  - Old name: BTRFS-INV-FILE-006
  - Where it comes from: linux:fs/btrfs/tree-checker.c:217 unaligned file_offset

### INODE: inode item: mode, owner, times, flags, device number

- **An inode mode is one of the seven S_IF\* file types combined with permission bits 07777: (2)**: An inode mode is one of the seven S_IF\* file types combined with permission bits 07777: no other S_IFMT value and no bit above 0177777
  - Reason: same-mistake; one test of the mode kind; BTRFS-CHK-INODE-019 (mode 0777 of /link), mode of inode item of path /f in subvolume 5 = 98720
  - Same as: BTRFS-CHK-INODE-019
- **In a subvolume tree the link count of an inode equals the number of its names the records (2)**: In a subvolume tree the link count of an inode equals the number of its names, the records of its INODE_REF and INODE_EXTREF items; the old inode number cache inode (objectid -12, BTRFS-VAL-INODE-015: link count 1, no name), which Linux reads and btrfs check reports and relinks, does not count as valid
  - Reason: same-mistake; the other side of one comparison; kept: BTRFS-INV-LINK-003; BTRFS-INV-LINK-003, nlink of btrfs_inode_item of path d/a in subvolume 5 = 5
- **removed case BTRFS-GRD-INODE-017** (guard): The inode item of /f is 159 bytes long, one byte shorter than an inode item.
  - Reason: note 14 (2026-12-31, the owner's list): a guard must be realistic, and this one is not: every tree block and the superblock have a checksum and are never written in place
  - Mistake of a careless reader: reads the fixed structure without checking the item size and returns bytes of a neighbouring item as times or flags.
  - Old name: BTRFS-INV-INODE-002#0
  - Where it comes from: linux:fs/btrfs/tree-checker.c:1225

### LINK: inode references and hard links

- **In a subvolume tree every entry with an inode location has a matching INODE_REF or**: In a subvolume tree every entry with an inode location has a matching INODE_REF or INODE_EXTREF record (same parent, name and index), and every reference record has a DIR_ITEM and DIR_INDEX entry in the parent it names; the reference named ".." by which a subvolume's top directory (inode 256) names itself has no entry
  - Reason: rule B-none: r5: Lookup and listing never read INODE_REF names; only INO_PATHS does. No leniency. | r4: One byte of the reference name changed, leaf csum fixed: no cause; not a second copy of the entry. | r3: Single chosen field, no cause shown; torn with damage d (second copy differs) but shape is
  - Mistake of a careless reader: takes names or parents from the reference and reports another name or parent than the listing.
  - Old name: BTRFS-INV-LINK-002
  - Where it comes from: btrfs-progs:check/main.c:3361
- **In a subvolume tree the link count of an inode equals the number of its names the records**: In a subvolume tree the link count of an inode equals the number of its names, the records of its INODE_REF and INODE_EXTREF items; the old inode number cache inode (objectid -12, BTRFS-VAL-INODE-015: link count 1, no name), which Linux reads and btrfs check reports and relinks, does not count as valid
  - Reason: rule B-none: r5: nlink is stored raw (set_nlink, inode.c:4115) and only reported by stat; the kernel gives the wrong count no meaning of its own; unchecked, not lenient. | r4: nlink lowered alone with leaf csum fixed: no named program or cause. | r3: Single field edit, no writer, no cause; not a gua
  - Mistake of a careless reader: stops after nlink names and drops one, or waits for more names than exist.
  - Old name: BTRFS-INV-LINK-003
  - Where it comes from: btrfs-progs:check/main.c:3343
- **removed case BTRFS-GRD-LINK-007** (guard): The entry f of directory d1/d2/d3 names directory d1, so d1/d2/d3/f is d1 again.
  - Reason: note 14 (2026-12-31, the owner's list): a guard must be realistic, and this one is not: a loop: every tree block and the superblock have a checksum and are never written in place
  - Mistake of a careless reader: walks the tree or builds a path without end.
  - Old name: BTRFS-INV-LINK-001#0
  - Where it comes from: linux:fs/dcache.c:3263
- **removed case BTRFS-GRD-LINK-008** (guard): The INODE_REF of f in d1/d2/d3 has name_len 200 in an item of 11 bytes.
  - Reason: note 14 (2026-12-31, the owner's list): a guard must be realistic, and this one is not: every tree block and the superblock have a checksum and are never written in place
  - Mistake of a careless reader: reads past the item or loops, returning a garbage name.
  - Old name: BTRFS-INV-LINK-004#0
  - Where it comes from: linux:fs/btrfs/tree-checker.c:1942
- **removed case BTRFS-GRD-LINK-009** (guard): The INODE_EXTREF of a file in /d has name_len 256, past the 255-byte limit and past the end of its 273-byte item.
  - Reason: note 14 (2026-12-31, the owner's list): a guard must be realistic, and this one is not: every tree block and the superblock have a checksum and are never written in place
  - Mistake of a careless reader: reads past the item and returns a garbage name.
  - Old name: BTRFS-INV-LINK-005#0
  - Where it comes from: linux:fs/btrfs/tree-checker.c:1993
- **The parent named by an INODE_REF key offset or an extref's parent_objectid is in \[256**: The parent named by an INODE_REF key offset or an extref's parent_objectid is in \[256, -256\] and is an existing directory inode of the same subvolume
  - Reason: rule B-none: r5: Lookup and listing never read the reference parent; only upward walks do. No leniency. | r4: Reference parent set to 999, leaf csum fixed: no cause; failed upward walk is no guard kind. | r3: Dangling parent; reader fails lookup, no hang or read outside; no cause.
  - Mistake of a careless reader: a path walk upward fails or returns a path through a file.
  - Old name: BTRFS-INV-LINK-006
  - Where it comes from: linux:fs/btrfs/export.c:221

### LOG: log tree and its replay

- **removed case BTRFS-GRD-LOG-024** (guard): The first DIR_LOG_INDEX range of the log of subvolume 5, which starts at 4, has its end at 0.
  - Reason: note 14 (2026-12-31, the owner's list): a guard must be realistic, and this one is not: a loop: every tree block and the superblock have a checksum and are never written in place; seen: Linux 7.3 hangs in mount
  - Mistake of a careless reader: the range walk repeats the same range: the reader hangs.
  - Old name: BTRFS-INV-LOG-002#0
  - Where it comes from: linux:fs/btrfs/tree-log.c:2356 find_dir_range
- **When super log_root is not 0 the tree block at that logical address the root of the log**: When super log_root is not 0, the tree block at that logical address, the root of the log root tree, has a correct checksum, header level log_root_level and header generation equal to the super generation + 1
  - Reason: rule B-none: r4: Cause b (lost log write) leaves the last commit content at the address; this image keeps the log content and lowers only the generation, csum fixed. | r3: One chosen field; a real stale block would carry old content too, so damage b shape not met.
  - Mistake of a careless reader: follows a stale or damaged block and shows wrong content, or silently shows the committed state as if complete.
  - Old name: BTRFS-INV-LOG-001
  - Where it comes from: linux:fs/btrfs/disk-io.c:2052 btrfs_replay_log

### RAID: stripe profiles, copies and rebuilding from parity

- **RAID10 chunk with num_stripes 2 (one mirror pair)** (valid): RAID10 chunk with num_stripes 2 (one mirror pair)
  - Reason: asks for the profile's usual stripe count and refuses: BTRFS-VAL-RAID-004's sentence (btrfs-val-raid0-one) with another profile and count
  - Mistake of a careless reader: Asks for four stripes and refuses the volume. Right: 1000 bytes in the leaf, 1 MiB and 100 KiB, each line with its own offset.
  - Same as: BTRFS-VAL-RAID-004
  - Old name: BTRFS-RAID-009
  - Where it comes from: linux:fs/btrfs/tree-checker.c:898 valid_stripe_count
- **RAID5 chunk with num_stripes 2 (one data stripe per full stripe)** (valid): RAID5 chunk with num_stripes 2 (one data stripe per full stripe)
  - Reason: asks for the profile's usual stripe count and refuses: BTRFS-VAL-RAID-004's sentence with another profile and count
  - Mistake of a careless reader: Asks for three stripes and refuses the volume. Right: 1000 bytes in the leaf, 1 MiB and 100 KiB, each line with its own offset.
  - Same as: BTRFS-VAL-RAID-004
  - Old name: BTRFS-RAID-011
  - Where it comes from: linux:fs/btrfs/tree-checker.c:907 valid_stripe_count
- **RAID6 chunk with num_stripes 3 (one data stripe)** (valid): RAID6 chunk with num_stripes 3 (one data stripe)
  - Reason: asks for the profile's usual stripe count and refuses: BTRFS-VAL-RAID-004's sentence with another profile and count
  - Mistake of a careless reader: Asks for four stripes and refuses the volume. Right: 1000 bytes in the leaf, 1 MiB and 100 KiB, each line with its own offset.
  - Same as: BTRFS-VAL-RAID-004
  - Old name: BTRFS-RAID-013
  - Where it comes from: linux:fs/btrfs/tree-checker.c:909 valid_stripe_count

### SPACE: block groups, extent tree, free space, quota and relocation trees

- **a volume with an extent tree and block group items read as usual** (valid): a volume with an extent tree and block group items: extent items and skinny metadata items with inline and keyed back references (data and tree block, shared ones with full backrefs); the block group items lie in the extent tree or, with compat_ro BLOCK_GROUP_TREE, in a tree of their own; variants: SKINNY_METADATA off (tree block info in an extent item), block group tree on and off; the files list and read as usual
  - Reason: round 11 judges (both): A1, E: extent tree, back references and block group items are writer-only space structures that a reader needs for no file; its own mistake said a reader needs none of them. The image btrfs-val-shared-extents stays (BTRFS-VAL-SPACE-002).
  - Mistake of a careless reader: Looks for the block groups in the extent tree, or parses its items and fails at a short one or at a reference of its own. Right: a reader needs none of them; every copy reads.
  - Old name: BTRFS-VAL-SPACE-001
  - Where it comes from: linux:fs/btrfs/block-group.c:2663 btrfs_read_block_groups
- **device statistics items in the device tree (objectid DEV_STATS type PERSISTENT_ITEM**: device statistics items in the device tree (objectid DEV_STATS, type PERSISTENT_ITEM, offset devid), with non-zero error counters; variant: an item shorter than five counters, the missing ones zero; the files, where the image holds any, list and read as usual
  - Reason: rule E: r5: Device stats counters are statistics: Linux only prints them (volumes.c:8308-8320) and drops no device. | r4: Device stats counters are statistics; a short item is read with missing counters zero, and the record names no writer. | r3: Dev stats are statistics (rule E); torn as a reader d
  - Mistake of a careless reader: takes the item for a device extent when walking the device tree and maps wrongly, or drops a device with non-zero counters and fails to read its files.
  - Old name: BTRFS-SPACE-006
  - Where it comes from: linux:fs/btrfs/volumes.c:8279 btrfs_device_init_dev_stats
- **Every chunk has one block group item keyed (chunk logical start 192 chunk length) whose**: Every chunk has one block group item keyed (chunk logical start, 192, chunk length) whose flags carry the chunk's type and profile bits, and every block group item has such a chunk.
  - Reason: retired in the catalog
  - Old name: BTRFS-INV-SPACE-001
  - Where it comes from: linux:fs/btrfs/block-group.c:2197
- **Every chunk has one block group item keyed (chunk logical start 192 chunk length) whose (3)**: Every chunk has one block group item keyed (chunk logical start, 192, chunk length) whose flags carry the chunk's type and profile bits, and every block group item has such a chunk.
  - Reason: write-only; block groups serve the allocator; a reader maps addresses by the chunk items and returns every file right without them; kept: -
  - Old name: BTRFS-INV-SPACE-001
- **No free range recorded in the v1 free space cache of a block group extent entry or set**: No free range recorded in the v1 free space cache of a block group, extent entry or set bitmap bit, overlaps an extent allocated in that group.
  - Reason: rule 1: r5: The v1 free space cache is never read on a ro mount and is a writer structure. | Free space cache is writer-only; reader of files unaffected.
  - Mistake of a careless reader: a reader of files is unaffected; a writer that trusts the cache allocates over live data.
  - Old name: BTRFS-INV-SPACE-005
  - Where it comes from: btrfs-progs:common/clear-cache.c:822
- **The extent_count of a block group's free space info item equals the number of free**: The extent_count of a block group's free space info item equals the number of free extents of that group, counted from its free space extent items or from the runs of set bits in its bitmap items.
  - Reason: rule 1: r5: Free space tree extent count is read only on a rw mount by the allocator; a reader of files never looks at it. | Free space tree is a writer's structure; a reader of files is unaffected.
  - Mistake of a careless reader: a reader of files is unaffected; a writer trusting the count mis-sizes its free space, and btrfs check reports it.
  - Old name: BTRFS-INV-SPACE-002
  - Where it comes from: linux:fs/btrfs/free-space-tree.c:1649
- **The key offset of a relocation tree root item (objectid TREE_RELOC) is the id of a**: The key offset of a relocation tree root item (objectid TREE_RELOC) is the id of a subvolume tree, 5 or a subvolume id from 256 up.
  - Reason: retired in the catalog
  - Old name: BTRFS-INV-SPACE-004
  - Where it comes from: linux:fs/btrfs/tree-checker.c:505
- **The key offset of a relocation tree root item (objectid TREE_RELOC) is the id of a (2)**: The key offset of a relocation tree root item (objectid TREE_RELOC) is the id of a subvolume tree, 5 or a subvolume id from 256 up.
  - Reason: write-only; no reader comes to a relocation tree that belongs to no subvolume, and every file reads right without it; kept: -
  - Old name: BTRFS-INV-SPACE-004
- **While the quota status flags have neither INCONSISTENT nor RESCAN the rfer and excl of**: While the quota status flags have neither INCONSISTENT nor RESCAN, the rfer and excl of each qgroup info item equal the referenced and exclusive bytes of the extents its qgroup covers; under simple quotas (status flag SIMPLE_MODE) only extents of generation enable_gen or later count, each for its owner subvolume alone and the qgroups above it, so both fields equal the bytes of those extents.
  - Reason: rule 1: r5: Qgroup counts are loaded without verification and only reported; writers/statistics, no reader of files depends on them. | Quota counts are writer/statistics data; reader of files unaffected.
  - Mistake of a careless reader: a reader of files is unaffected; a program reporting subvolume usage from the items reports a wrong size, and btrfs check says the counts are different.
  - Old name: BTRFS-INV-SPACE-003
  - Where it comes from: btrfs-progs:check/qgroup-verify.c:1345

### SUBVOL: subvolumes, snapshots and their root items

- **A subvolume id that a directory entry and its matching ROOT_REF name has a ROOT_ITEM in** (valid): A subvolume id that a directory entry and its matching ROOT_REF name has a ROOT_ITEM in the root tree
  - Reason: r5 valid: A reader written to the letter fails the listing or the volume when the root item is missing, where Linux shows an empty directory and reads the rest. | Same ENOENT-to-stub line as the writer-made snapshot entry of BTRFS-VAL-SUBVOL-008. | r4 out: r4: Root item type changed, leaf csum fixed: de
  - Mistake of a careless reader: crashes or fails the whole parent listing instead of failing or emptying that one folder.
  - Same as: BTRFS-VAL-SUBVOL-008
  - Old name: BTRFS-INV-SUBVOL-004
  - Where it comes from: linux:fs/btrfs/disk-io.c:1007
- **Every ROOT_REF (parent 156 id) has a ROOT_BACKREF (id 144 parent) with the same dirid and** (valid): Every ROOT_REF (parent, 156, id) has a ROOT_BACKREF (id, 144, parent) with the same dirid and name, and the reverse
  - Reason: rule B-none: r5: Changed ROOT_BACKREF name: a subvolid=5 listing reads only ROOT_REF (inode.c:5862-5878); the back reference is used only to build a subvolid mount path, nothing a listing shows depends on it. | r4: Back reference name changed alone, leaf csum fixed: no cause; not an older copy. | r3
  - Mistake of a careless reader: builds paths from one of them and returns a subvolume at a wrong place or loses it.
  - Same as: BTRFS-VAL-SUBVOL-009
  - Old name: BTRFS-INV-SUBVOL-005
  - Where it comes from: linux:fs/btrfs/inode.c:5878
- **Every ROOT_REF (parent 156 id) has a ROOT_BACKREF (id 144 parent) with the same dirid and (2)**: Every ROOT_REF (parent, 156, id) has a ROOT_BACKREF (id, 144, parent) with the same dirid and name, and the reverse
  - Reason: same-mistake; a back reference that does not answer the reference, as with the changed name; BTRFS-VAL-SUBVOL-009, key.type of item header of key (256, 144, 5) of the root tree = 145
  - Same as: BTRFS-VAL-SUBVOL-009
- **removed case BTRFS-GRD-SUBVOL-020** (guard): The root item of subvolume s is 400 bytes long instead of 439: the last 39 bytes, all of the reserved area, are missing.
  - Reason: note 14 (2026-12-31, the owner's list): a guard must be realistic, and this one is not: every tree block and the superblock have a checksum and are never written in place
  - Mistake of a careless reader: Does not test the size of the root item, takes 39 bytes of the item behind it for its end and lists s and s/f as sound, where Linux refuses the volume
  - Old name: BTRFS-INV-SUBVOL-002#0
  - Where it comes from: linux:fs/btrfs/tree-checker.c:1310
- **removed case BTRFS-GRD-SUBVOL-021** (guard): The ROOT_REF of subvolume s has name_len 200 in an item of 19 bytes.
  - Reason: note 14 (2026-12-31, the owner's list): a guard must be realistic, and this one is not: every tree block and the superblock have a checksum and are never written in place
  - Mistake of a careless reader: reads the name past the item and returns a wrong name or crashes.
  - Old name: BTRFS-INV-SUBVOL-003#0
  - Where it comes from: linux:fs/btrfs/tree-checker.c:1422
- **removed case BTRFS-GRD-SUBVOL-022** (guard): The back reference of subvolume s1 (256) names subvolume s2 (257) as its parent, and s2 lies in s1.
  - Reason: note 14 (2026-12-31, the owner's list): a guard must be realistic, and this one is not: a loop: every tree block and the superblock have a checksum and are never written in place
  - Mistake of a careless reader: walks back references towards 5 without end and hangs.
  - Old name: BTRFS-INV-SUBVOL-006#0
  - Where it comes from: linux:fs/btrfs/super.c:842
- **removed case BTRFS-GRD-SUBVOL-023** (guard): The entry s2 in a/s1/b names subvolume 256 (s1) instead of 257, so a/s1/b/s2 is a/s1 again.
  - Reason: note 14 (2026-12-31, the owner's list): a guard must be realistic, and this one is not: a loop: every tree block and the superblock have a checksum and are never written in place
  - Mistake of a careless reader: Follows the entry s2 of a/s1/b into subvolume s1 again while it builds a path or walks the tree, and its user sees a hang.
  - Old name: BTRFS-INV-SUBVOL-006#1
  - Where it comes from: linux:fs/btrfs/super.c:842
- **The `default` entry of root tree directory 6 when present names a subvolume that has a**: The `default` entry of root tree directory 6, when present, names a subvolume that has a ROOT_ITEM with refs above 0
  - Reason: rule 2: r5: Record itself: no mistake can be told from the reference; Linux refuses without subvolid as well. No leniency. | r4: Record says no mistake can be told from the reference; Linux also refuses without subvolid and the kernel refuses deleting the default subvolume. | r3: Record itself says
  - Mistake of a careless reader: fails to open the whole volume although a listing from subvolume 5 does not depend on it.
  - Old name: BTRFS-INV-SUBVOL-007
  - Where it comes from: linux:fs/btrfs/super.c:831
- **The size of a UUID tree item (type 251 or 252) is a multiple of 8 an array of 8-byte**: The size of a UUID tree item (type 251 or 252) is a multiple of 8, an array of 8-byte subvolume ids
  - Reason: rule 1: r5: The UUID tree is never read on a ro mount; a reader skips it. | UUID tree is an index a reader skips; Linux never reads it on ro.
  - Mistake of a careless reader: reads the UUID tree when it opens the volume and refuses it for a bad item, or reads ids past the end of the item.
  - Old name: BTRFS-INV-SUBVOL-001
  - Where it comes from: linux:fs/btrfs/uuid-tree.c:57
- **The tree of a linked subvolume holds an inode item for the root_dirid of its root item**: The tree of a linked subvolume holds an inode item for the root_dirid of its root item (256)
  - Reason: rule B-none: r4: Top inode item type changed, leaf csum fixed: no cause; error is no guard kind. | r3: Missing inode item, no cause, no guard effect.
  - Mistake of a careless reader: shows the folder with the attributes of the root item's embedded inode, or as an empty folder, instead of reporting an error.
  - Old name: BTRFS-INV-SUBVOL-008
  - Where it comes from: linux:fs/btrfs/inode.c:4097

### SUPER: superblock and its copies

- **Each root pointer of the super block (root with generation and root_level; chunk_root**: Each root pointer of the super block (root with generation and root_level; chunk_root with chunk_root_generation and chunk_root_level) is sector aligned and names a tree block whose logical address, generation and level are the ones recorded
  - Reason: rule B-none: r4: Super root pointer set to the previous root block with super csum fixed; nobarrier (a) leaves old content at the new address, not an old address. | r3: One chosen field, no cause shown; torn with damage a/d.
  - Mistake of a careless reader: reads whatever lies at the address (a stale or unrelated block) and lists wrong or missing files without an error.
  - Old name: BTRFS-INV-SB-008
  - Where it comes from: linux:fs/btrfs/disk-io.c:408 btrfs_validate_extent_buffer
- **flags of the super block holds no bit outside WRITTEN RELOC ERROR SEEDING METADUMP and** (check): flags of the super block holds no bit outside WRITTEN, RELOC, ERROR, SEEDING, METADUMP and METADUMP_V2, except these bits that btrfstune leaves when stopped midway: CHANGING_FSID_V2 (BTRFS-DMG-DEVICE-009), CHANGING_DATA_CSUM, CHANGING_META_CSUM and CHANGING_BG_TREE
  - Reason: Second unknown-feature check on the super block; kept BTRFS-CHK-SUPER-014.
  - Mistake of a careless reader: reads a half-converted volume with two checksum types or fsids and reports false errors or wrong data; for element 1, a reader that knows the old flag opens a half-rewritten volume whose tree blocks carry two fsids.
  - Same as: BTRFS-CHK-SUPER-014
  - Old name: BTRFS-INV-SB-004
  - Where it comes from: linux:fs/btrfs/disk-io.c:2411 btrfs_validate_super
- **flags of the super block holds no bit outside WRITTEN RELOC ERROR SEEDING METADUMP and (2)**: flags of the super block holds no bit outside WRITTEN, RELOC, ERROR, SEEDING, METADUMP and METADUMP_V2, except these bits that btrfstune leaves when stopped midway: CHANGING_FSID_V2 (BTRFS-DMG-DEVICE-009), CHANGING_DATA_CSUM, CHANGING_META_CSUM and CHANGING_BG_TREE
  - Reason: same-mistake; one mask of super flags; a UUID change is also BTRFS-DMG-DEVICE-009; BTRFS-CHK-SUPER-014, btrfs_super_block.flags of super block of device 1 = flags of the base | 0x800000000
  - Same as: BTRFS-CHK-SUPER-014
- **nodesize of the super block is a power of two not below sectorsize and not above 65536** (guard): nodesize of the super block is a power of two, not below sectorsize and not above 65536
  - Reason: Second impossible-size guard on the super block; kept BTRFS-GRD-SUPER-015.
  - Mistake of a careless reader: reads tree blocks of a wrong size, past the block, or hangs or crashes.
  - Old name: BTRFS-INV-SB-006
  - Where it comes from: linux:fs/btrfs/disk-io.c:2456 btrfs_validate_super
- **removed case BTRFS-GRD-SUPER-015** (guard): The sectorsize of the super block is 6144, which is not a power of two.
  - Reason: note 14 (2026-12-31, the owner's list): a guard must be realistic, and this one is not: every tree block and the superblock have a checksum and are never written in place
  - Mistake of a careless reader: divides by zero, allocates a wrong size or returns bytes from wrong offsets.
  - Old name: BTRFS-INV-SB-005#0,BTRFS-INV-SB-006
  - Where it comes from: linux:fs/btrfs/disk-io.c:2443 btrfs_validate_super
- **removed case BTRFS-GRD-SUPER-016** (guard): The root_level of the super block is 8, which is deeper than a tree can be.
  - Reason: note 14 (2026-12-31, the owner's list): a guard must be realistic, and this one is not: every tree block and the superblock have a checksum and are never written in place
  - Mistake of a careless reader: indexes past a path array of 8 levels or recurses without bound.
  - Old name: BTRFS-INV-SB-007#0
  - Where it comes from: linux:fs/btrfs/disk-io.c:2423 btrfs_validate_super
- **The \__unused_leafsize field of the super block (offset 152 4 bytes the former leafsize)**: The \__unused_leafsize field of the super block (offset 152, 4 bytes, the former leafsize) equals nodesize
  - Reason: rule 5: Sentence concerns v0.19 images with leaves of leafsize; this image only changes the field.
  - Mistake of a careless reader: takes nodesize as the size of a leaf and reads item data from wrong offsets.
  - Old name: BTRFS-INV-SB-011
  - Where it comes from: btrfs-progs:mkfs.c:353@v0.19 nodesize = leafsize
- **The bytenr field of a super block equals the byte offset on the device at which that copy**: The bytenr field of a super block equals the byte offset on the device at which that copy lies: 65536 for the primary
  - Reason: rule B-none: r4: An older copy-1 super placed at the primary offset: no listed cause leaves it and nothing is shifted. | r3: Shifted-volume cause not shown by the image; one super edited, nothing shifted.
  - Mistake of a careless reader: does not compare the field, so takes a super block copy found at the wrong offset (a shifted or wrongly cut volume) as the primary and reads tree blocks from wrong bytes.
  - Old name: BTRFS-INV-SB-009
  - Where it comes from: linux:fs/btrfs/volumes.c:1405 btrfs_read_disk_super

### SYMLINK: symlink targets

- **A symlink has an inline extent item at key offset 0 whose data is at least as long as the** (guard): A symlink has an inline extent item at key offset 0 whose data is at least as long as the inode size
  - Reason: Careless reader reads size bytes past the inline item. | set merge: Second length-past guard on the inline EXTENT_DATA item; same read past the inline data.
  - Mistake of a careless reader: reads size bytes past the inline data (outside the item) or fails with an internal error.
  - Old name: BTRFS-INV-SYMLINK-002
  - Where it comes from: linux:fs/btrfs/inode.c:7211

### TREE: tree blocks: nodes, leaves, keys, generations

- **A child block's first key equals the key of the key pointer that leads to it.**: A child block's first key equals the key of the key pointer that leads to it.
  - Reason: rule B-none: r4: Key pointer key raised with csum fixed: no cause writes it alone; missed name is no guard kind. | r3: Single field, no cause; reader misses files, no guard effect.
  - Mistake of a careless reader: searches the wrong subtree and reports existing files as absent without an error: a search for the child's first key now descends into leaf 0.
  - Old name: BTRFS-INV-TREE-003
  - Where it comes from: linux:fs/btrfs/disk-io.c:430 btrfs_validate_extent_buffer
- **A leaf's item data is contiguous downward from the block end (item 0 ends at nodesize -**: A leaf's item data is contiguous downward from the block end (item 0 ends at nodesize - 101, each later item ends where the one before starts) and does not overlap the item header array.
  - Reason: rule B-none: r4: Item data offset made to overlap another inside the block, csum fixed: no cause and no read outside on this image. | r3: Pointer stays inside the block; no guard effect on this image, no cause.
  - Mistake of a careless reader: reads outside the block, or returns overlapping or foreign bytes as item data: on element 0 a careless reader returns the bytes of a.txt for b.txt; on element 1 it takes item headers as file data.
  - Old name: BTRFS-INV-TREE-009
  - Where it comes from: linux:fs/btrfs/tree-checker.c:2540 \__btrfs_check_leaf
- **A root block named by a root item or the super block has that tree's id as header owner**: A root block named by a root item or the super block has that tree's id as header owner (log and relocation trees excepted); a block below a non-file tree's root has that tree's id, and a block below a file tree's root has the id of a file tree (5, or 256 to -256).
  - Reason: rule B-none: r4: Owner field set to the csum tree on current-generation content, csum fixed: a stale block (b) would be older; no cause. | r3: Chosen owner field, no cause.
  - Mistake of a careless reader: follows a pointer into another tree and returns its items as this tree's: a/f20 has other bytes.
  - Old name: BTRFS-INV-TREE-006
  - Where it comes from: linux:fs/btrfs/tree-checker.c:2706 btrfs_check_eb_owner
- **A tree block in a striped chunk (RAID0 RAID10 RAID5 RAID6) lies inside one 64 KiB stripe** (valid): A tree block in a striped chunk (RAID0, RAID10, RAID5, RAID6) lies inside one 64 KiB stripe unit
  - Reason: r5 valid: A reader written to the letter refuses a tree block that is not nodesize aligned, or maps only its first byte and reads the whole node from one stripe, where Linux reads the node across both devices. | Same accepting line as the past form BTRFS-VAL-TREE-010 (btrfs-convert \< 4.2, single/DUP). T
  - Mistake of a careless reader: maps only the block's first byte and reads the whole node from one stripe.
  - Same as: BTRFS-VAL-TREE-010
  - Old name: BTRFS-INV-RAID-002
  - Where it comes from: linux:fs/btrfs/extent_io.c:3633 check_eb_alignment
- **A tree block's header generation equals the generation in the key pointer root item or**: A tree block's header generation equals the generation in the key pointer, root item or super block that leads to it.
  - Reason: same-mistake; the same check of a block's generation, at the root; BTRFS-DMG-TREE-012, generation of btrfs_header of the root block of the fs tree, all copies = btrfs_root_item.generation of the fs tree - 1
  - Same as: BTRFS-DMG-TREE-012
- **Every key in a tree block is below the key of the next key pointer in its parent and so**: Every key in a tree block is below the key of the next key pointer in its parent, and so below every later key pointer of its ancestors
  - Reason: rule B-none: r5: Linux compares only a child first key (disk-io.c:430); a misordered key is unchecked, not given a meaning. No leniency. | r4: One key raised past the parent pointer, csum fixed: no cause; missed or doubled names are no guard kind. | r3: Single key change, no cause, no guard effect.
  - Mistake of a careless reader: trusts that blocks are ordered between each other: a lookup by search misses the misplaced item while a leaf-by-leaf listing returns it, or returns entries twice.
  - Old name: BTRFS-INV-TREE-012
  - Where it comes from: linux:fs/btrfs/disk-io.c:430 btrfs_validate_extent_buffer
- **removed case BTRFS-GRD-TREE-011** (guard): A leaf below the level-1 root of tree 5 has the level 1 in its header.
  - Reason: note 14 (2026-12-31, the owner's list): a guard must be realistic, and this one is not: every tree block and the superblock have a checksum and are never written in place
  - Mistake of a careless reader: descends a block of the wrong level, parsing items as pointers, overrunning its path or looping on a cycle.
  - Old name: BTRFS-INV-TREE-001#0
  - Where it comes from: linux:fs/btrfs/disk-io.c:408 btrfs_validate_extent_buffer
- **removed case BTRFS-GRD-TREE-014** (guard): The root node of tree 5 has nritems 494, one more key pointer than fits a 16384-byte node.
  - Reason: note 14 (2026-12-31, the owner's list): a guard must be realistic, and this one is not: every tree block and the superblock have a checksum and are never written in place
  - Mistake of a careless reader: reads key pointers past the block's end, or treats an empty node as an empty tree and lists nothing.
  - Old name: BTRFS-INV-TREE-007#0
  - Where it comes from: linux:fs/btrfs/tree-checker.c:2614 \__btrfs_check_node
- **The bytenr in a tree block's header equals the logical address the block is read from.**: The bytenr in a tree block's header equals the logical address the block is read from.
  - Reason: rule B-none: r4: A block of the same generation from another address is a misdirected write, which is not in causes a-e; lost write (b) leaves an older block. | r3: Misdirected write is no listed cause; torn with damage b.
  - Mistake of a careless reader: accepts a misplaced or wrong block and returns another block's content: a/f20 has the bytes of b/f20.
  - Old name: BTRFS-INV-TREE-004
  - Where it comes from: linux:fs/btrfs/disk-io.c:373 btrfs_validate_extent_buffer
- **The keys of a tree block leaf or node are strictly ascending by (objectid type offset)**: The keys of a tree block, leaf or node, are strictly ascending by (objectid, type, offset), each unsigned.
  - Reason: rule B-none: r4: Duplicate key edited with csum fixed: no cause; only btrfs check --repair (a checker, not a reader) was seen to loop. | r3: No cause; reader effect is a missed name, only check --repair loops.
  - Mistake of a careless reader: binary search misses existing names or returns one of two duplicate items.
  - Old name: BTRFS-INV-TREE-008
  - Where it comes from: linux:fs/btrfs/tree-checker.c:2520 \__btrfs_check_leaf
- **The root block of the root tree chunk tree device tree top file tree (5) data reloc tree**: The root block of the root tree, chunk tree, device tree, top file tree (5), data reloc tree and, without extent tree v2, extent tree is not an empty leaf (a relocation block excepted), and no leaf below a node is empty in any tree.
  - Reason: rule B-none: r4: nritems set to 0 with csum fixed: no cause; showing an empty volume is no hang or read outside. | r3: Reader shows an empty volume, no hang or crash; no cause.
  - Mistake of a careless reader: shows an empty volume or folder instead of an error.
  - Old name: BTRFS-INV-TREE-010
  - Where it comes from: linux:fs/btrfs/tree-checker.c:2462 \__btrfs_check_leaf
- **The root tree holds a ROOT_ITEM for the top-level file tree (objectid 5).**: The root tree holds a ROOT_ITEM for the top-level file tree (objectid 5).
  - Reason: rule B-none: r4: Root item type changed to 133, csum fixed: no cause; empty volume vs refusal is no guard kind. | r3: No cause, no guard effect.
  - Mistake of a careless reader: shows an empty volume, or another tree as the top level, instead of an error.
  - Old name: BTRFS-INV-TREE-011
  - Where it comes from: linux:fs/btrfs/root-tree.c:102 btrfs_find_root

### VERITY: fs-verity items

- **removed case BTRFS-GRD-VERITY-003** (guard): The verity descriptor of the file has size 512, while its items hold 256 bytes.
  - Reason: note 14 (2026-12-31, the owner's list): a guard must be realistic, and this one is not: every tree block and the superblock have a checksum and are never written in place
  - Mistake of a careless reader: trusts the size and reads or allocates beyond the items, or opens a file Linux refuses.
  - Old name: BTRFS-INV-VERITY-001#0
  - Where it comes from: linux:fs/btrfs/verity.c:684 reserved

### XATTR: extended attribute items, also ACLs

- **removed case BTRFS-GRD-XATTR-011** (guard): The xattr user.color of /u has data_len 104 for a 4-byte value, so it ends 100 bytes past its item.
  - Reason: note 14 (2026-12-31, the owner's list): a guard must be realistic, and this one is not: every tree block and the superblock have a checksum and are never written in place
  - Mistake of a careless reader: reads past the item and returns bytes of another item as the value, or crashes or loops.
  - Old name: BTRFS-INV-XATTR-002#0
  - Where it comes from: linux:fs/btrfs/tree-checker.c:653
- **The value of a system.posix_acl_access or system.posix_acl_default attribute is empty (2)**: The value of a system.posix_acl_access or system.posix_acl_default attribute is empty (BTRFS-VAL-XATTR-008) or a 4-byte version 2 header followed by whole 8-byte entries with tags 1, 2, 4, 8, 16 or 32
  - Reason: same-mistake; one validation of an ACL value; BTRFS-CHK-XATTR-010, btrfs_disk_key.offset of item header of the XATTR_ITEM of attribute 'user.' + 250 x 'n' of path /n in the = 0x797eb1ff; data_len of xattr item of path /n in subvolume 5, attribute 'user.' + 250 x 'n' = data_len + 232
  - Same as: BTRFS-CHK-XATTR-010

### Other

- **A compressed extent holds a stream its decoder accepts: valid zlib data a zstd frame (2)**: A compressed extent holds a stream its decoder accepts: valid zlib data, a zstd frame (writers make windows of at most 128 KiB; the exact window limit of the reader is not known, v7.3 read 256 KiB without an error and refused 8 MiB), or LZO segments that are valid LZO1X
  - Reason: no-effect; a reader without a window limit returns the right file; that Linux refuses the window is its own limit; kept: BTRFS-INV-COMP-005; BTRFS-INV-COMP-005, zstd frame after the magic of data extent of the file extent covering offset 0 of /h = window of 8 MiB, the blocks unchanged
- **A compressed extent holds a stream its decoder accepts: valid zlib data a zstd frame (3)**: A compressed extent holds a stream its decoder accepts: valid zlib data, a zstd frame (writers make windows of at most 128 KiB; the exact window limit of the reader is not known, v7.3 read 256 KiB without an error and refused 8 MiB), or LZO segments that are valid LZO1X
  - Reason: same-mistake; a zlib stream that its decoder rejects, as in the kept zlib break; kept: BTRFS-INV-COMP-005; BTRFS-INV-COMP-005, disk_num_bytes of file extent item of path /f in subvolume 5 that covers file offset 0 = 4096
- **A leaf's item data is contiguous downward from the block end (item 0 ends at nodesize - (2)**: A leaf's item data is contiguous downward from the block end (item 0 ends at nodesize - 101, each later item ends where the one before starts) and does not overlap the item header array.
  - Reason: same-mistake; one test of where an item's data lies; kept: BTRFS-INV-TREE-009; BTRFS-INV-TREE-009, offset of btrfs_item of slot 6 of the root block of the fs tree, all copies = 100; size of btrfs_item of slot 6 of the root block of the fs tree, all copies = 15778
- **A node holds at least 1 and at most (nodesize - 101) / 33 key pointers (493 at nodesize**: A node holds at least 1 and at most (nodesize - 101) / 33 key pointers (493 at nodesize 16384).
  - Reason: same-mistake; one range test of the pointer count; an empty block is BTRFS-INV-TREE-010; BTRFS-GRD-TREE-014, nritems of btrfs_header of the root block of the fs tree, all copies = 0
- **A replace target device (devid 0) is present only when the dev tree holds a replace item (2)**: A replace target device (devid 0) is present only when the dev tree holds a replace item of the right size in state STARTED (1) or SUSPENDED (4)
  - Reason: same-mistake; a target without a running replace: a missing item and a cancelled one lead to the same decision; kept: BTRFS-INV-DEV-007; BTRFS-INV-DEV-007, key.type of btrfs_item header of the replace item (0, 250, 0) in the dev tree, all copies = 254
- **A root block named by a root item or the super block has that tree's id as header owner (2)**: A root block named by a root item or the super block has that tree's id as header owner (log and relocation trees excepted); a block below a non-file tree's root has that tree's id, and a block below a file tree's root has the id of a file tree (5, or 256 to -256).
  - Reason: same-mistake; the same check of a block's owner, at the root; kept: BTRFS-INV-TREE-006; BTRFS-INV-TREE-006, owner of btrfs_header of the root block of the fs tree, all copies = 256
- **A symlink has an inline extent item at key offset 0 whose data is at least as long as the (2)**: A symlink has an inline extent item at key offset 0 whose data is at least as long as the inode size
  - Reason: same-mistake; a target shorter than the size; BTRFS-GRD-EXTENT-016, btrfs_disk_key.type of item header of the file extent item (key offset 0) of the symlink of the case in = 109; nbytes of inode item of the symlink of the case in subvolume 5 = 0
- **A tree block's header level is below 8 and equals the level that led to it: the root**: A tree block's header level is below 8 and equals the level that led to it: the root item's or super block's level for a root block, the parent's level minus 1 for a child.
  - Reason: same-mistake; the same check of a block's level, at the root; BTRFS-GRD-TREE-011, level of btrfs_header of the root block of the fs tree, all copies = 1
- **An EXTENT_DATA item is at least 21 bytes long and a regular or preallocated one is (2)**: An EXTENT_DATA item is at least 21 bytes long, and a regular or preallocated one is exactly 53
  - Reason: same-mistake; one test of the item size before its fields are read; BTRFS-GRD-EXTENT-016, offset of btrfs_item of key (257, 108, 0) of tree 5, all copies = old offset + old size - 20; size of btrfs_item of key (257, 108, 0) of tree 5, all copies = 20
- **Each record of an INODE_EXTREF item has a name_len of 1 to 255 and lies header and name**: Each record of an INODE_EXTREF item has a name_len of 1 to 255 and lies, header and name, inside the item
  - Reason: same-mistake; one test of a record's name length; BTRFS-GRD-LINK-009, name_len of btrfs_inode_extref entry 0 of the INODE_EXTREF item of name 061 of inode 258, pa = 0
- **Each record of an INODE_REF item has a name_len of 1 to 255 and lies header and name**: Each record of an INODE_REF item has a name_len of 1 to 255 and lies, header and name, inside the item
  - Reason: same-mistake; one test of a record's name length; BTRFS-GRD-LINK-008, name_len of btrfs_inode_ref of path d1/d2/d3/f in subvolume 5 = 0
- **Each root pointer of the super block (root with generation and root_level; chunk_root (2)**: Each root pointer of the super block (root with generation and root_level; chunk_root with chunk_root_generation and chunk_root_level) is sector aligned and names a tree block whose logical address, generation and level are the ones recorded
  - Reason: same-mistake; a level that is not the block's, as under a node; BTRFS-INV-SB-008, btrfs_super_block.root_level of super block of device 1 = 1
- **Each root pointer of the super block (root with generation and root_level; chunk_root (3)**: Each root pointer of the super block (root with generation and root_level; chunk_root with chunk_root_generation and chunk_root_level) is sector aligned and names a tree block whose logical address, generation and level are the ones recorded
  - Reason: same-mistake; a level that is not the block's, as under a node; BTRFS-INV-SB-008, btrfs_super_block.chunk_root_level of super block of device 1 = 1
- **Every chunk has one block group item keyed (chunk logical start 192 chunk length) whose (2)**: Every chunk has one block group item keyed (chunk logical start, 192, chunk length) whose flags carry the chunk's type and profile bits, and every block group item has such a chunk.
  - Reason: no-effect; a reader maps by the chunk item; both breaks show only the missing comparison; kept: BTRFS-INV-SPACE-001; BTRFS-INV-SPACE-001, flags of btrfs_block_group_item of chunk logical 13631488 (all copies) = 4
- **Every system chunk array entry has a key of type CHUNK_ITEM (228) and a chunk whose type (2)**: Every system chunk array entry has a key of type CHUNK_ITEM (228) and a chunk whose type has the SYSTEM bit
  - Reason: no-effect; the chunk is still mapped by the entry, so every file reads right; only the key type leads a reader astray; kept: BTRFS-INV-CHUNK-011; BTRFS-INV-CHUNK-011, chunk type of system chunk array entry of the SYSTEM chunk in the super block of device 1 = 36
- **In a subvolume tree every DIR_ITEM DIR_INDEX INODE_REF INODE_EXTREF XATTR_ITEM and (2)**: In a subvolume tree every DIR_ITEM, DIR_INDEX, INODE_REF, INODE_EXTREF, XATTR_ITEM and EXTENT_DATA item belongs to an objectid that has an inode item, which precedes it in key order
  - Reason: same-mistake; an item without its inode item, as with the reference of the kept break; kept: BTRFS-INV-DIR-016; BTRFS-INV-DIR-016, objectid of btrfs_disk_key of the item header of key (258, 108, 0) of tree 5 = 259
- **In an uncompressed inline extent ram_bytes equals the item size less 21**: In an uncompressed inline extent ram_bytes equals the item size less 21
  - Reason: same-mistake; the other side of one comparison; the bytes behind ram_bytes stay unread; BTRFS-GRD-EXTENT-016, ram_bytes of btrfs_file_extent_item of the extent covering offset 0 of /s, all copies = ram_bytes - 1
- **nodesize of the super block is a power of two not below sectorsize and not above 65536 (2)**: nodesize of the super block is a power of two, not below sectorsize and not above 65536
  - Reason: same-mistake; one test of the node size; BTRFS-GRD-SUPER-015, btrfs_super_block.nodesize of super block of device 1 = 12288; btrfs_super_block.\__unused_leafsize of super block of device 1 = 12288
- **root_level chunk_root_level and log_root_level of the super block are below 8**: root_level, chunk_root_level and log_root_level of the super block are below 8
  - Reason: same-mistake; one test of three levels; BTRFS-GRD-SUPER-016, btrfs_super_block.chunk_root_level of super block of device 1 = 8
- **sectorsize of the super block is a power of two from 4096 to 65536**: sectorsize of the super block is a power of two from 4096 to 65536
  - Reason: same-mistake; one test of the sector size; BTRFS-GRD-SUPER-015, btrfs_super_block.sectorsize of super block of device 1 = 131072
- **super log_root is aligned to the sector size**: super log_root is aligned to the sector size
  - Reason: same-mistake; an unaligned log_root leads to no valid tree block, which the check of the block at log_root already catches; kept: BTRFS-INV-LOG-001; whole rule
- **super log_root_level is below 8**: super log_root_level is below 8
  - Reason: same-mistake; log_root_level of 8 or more is checked on the super block together with the other root levels; whole rule
- **The `default` entry of root tree directory 6 when present names a subvolume that has a (2)**: The `default` entry of root tree directory 6, when present, names a subvolume that has a ROOT_ITEM with refs above 0
  - Reason: same-mistake; a default entry that names no live subvolume; kept: BTRFS-INV-SUBVOL-007; BTRFS-INV-SUBVOL-007, location.objectid of dir item of the name default in directory 6 of the root tree = key.objectid of the root item whose refs is 0
- **The keys of a tree block leaf or node are strictly ascending by (objectid type offset) (2)**: The keys of a tree block, leaf or node, are strictly ascending by (objectid, type, offset), each unsigned.
  - Reason: same-mistake; one order test for leaves and nodes; kept: BTRFS-INV-TREE-008; BTRFS-INV-TREE-008, key of btrfs_key_ptr of the root block of the fs tree, all copies, key pointer 1 = the 17 key bytes of key pointer 0 of the same node
- **The LE32 lengths of an LZO extent stay in bounds: in a regular extent the total is at**: The LE32 lengths of an LZO extent stay in bounds: in a regular extent the total is at most disk_num_bytes and 128 KiB and, rounded up to a sector, not below disk_num_bytes, each segment length is at most the LZO worst case for a sector (4421 bytes at 4 KiB) and the segment ends within disk_num_bytes
  - Reason: same-mistake; a segment length over its bound, as in the kept break; BTRFS-GRD-COMPRESS-013, lzo segment length of data extent of the file extent covering offset 0 of /h = 4096
- **The LE32 lengths of an LZO extent stay in bounds: in a regular extent the total is at (2)**: The LE32 lengths of an LZO extent stay in bounds: in a regular extent the total is at most disk_num_bytes and 128 KiB and, rounded up to a sector, not below disk_num_bytes, each segment length is at most the LZO worst case for a sector (4421 bytes at 4 KiB) and the segment ends within disk_num_bytes
  - Reason: same-mistake; a reader that stops at the end of the output returns the right file from it; the kept value cuts the file short; BTRFS-GRD-COMPRESS-013, lzo total length of data extent of the file extent covering offset 0 of /f = disk_num_bytes of the item + 1
- **The LE32 lengths of an LZO extent stay in bounds: in a regular extent the total is at (3)**: The LE32 lengths of an LZO extent stay in bounds: in a regular extent the total is at most disk_num_bytes and 128 KiB and, rounded up to a sector, not below disk_num_bytes, each segment length is at most the LZO worst case for a sector (4421 bytes at 4 KiB) and the segment ends within disk_num_bytes
  - Reason: same-mistake; the same total length, read by the same decoder from an inline item; BTRFS-GRD-COMPRESS-013, lzo total length of btrfs_file_extent_item of the extent covering offset 0 of /i, all copies = item size - 20
- **The location key of an entry is INODE_ITEM with objectid from 256 to -256 and offset 0 or (2)**: The location key of an entry is INODE_ITEM with objectid from 256 to -256 and offset 0, or ROOT_ITEM with a subvolume tree id
  - Reason: no-effect; a reader goes by the objectid of the location, so the file reads right; the unknown key type is kept; kept: BTRFS-INV-DIR-008; BTRFS-INV-DIR-008, location.offset of dir item of the name apple in directory d of subvolume 5 = 1; location.offset of dir index item of the name apple in directory d of subvolume 5 = 1
- **The parent named by an INODE_REF key offset or an extref's parent_objectid is in \[256 (2)**: The parent named by an INODE_REF key offset or an extref's parent_objectid is in \[256, -256\] and is an existing directory inode of the same subvolume
  - Reason: same-mistake; a parent that is no folder of the tree; kept: BTRFS-INV-LINK-006; BTRFS-INV-LINK-006, offset of btrfs_disk_key of the item header of key (260, 12, 257) of tree 5 = 258
- **The records of an XATTR_ITEM (30-byte header name and value) fill the item exactly: none**: The records of an XATTR_ITEM (30-byte header, name and value) fill the item exactly: none crosses its end
  - Reason: same-mistake; one test of where a record ends; BTRFS-GRD-XATTR-011, data_len of xattr item of path /u in subvolume 5, attribute user.color = data_len - 1
- **The root block of the root tree chunk tree device tree top file tree (5) data reloc tree (2)**: The root block of the root tree, chunk tree, device tree, top file tree (5), data reloc tree and, without extent tree v2, extent tree is not an empty leaf (a relocation block excepted), and no leaf below a node is empty in any tree.
  - Reason: same-mistake; one test for an empty block; kept: BTRFS-INV-TREE-010; BTRFS-INV-TREE-010, nritems of btrfs_header of the tree block at level 0, index 1, of the fs tree, all copies = 0
- **The stream of a compressed inline extent decompresses to at least ram_bytes bytes (2)**: The stream of a compressed inline extent decompresses to at least ram_bytes bytes
  - Reason: same-mistake; a short stream whatever the algorithm; what lies behind it is decided once, after decoding; kept: BTRFS-INV-COMP-007; BTRFS-INV-COMP-007, inline data: zstd frame of btrfs_file_extent_item of the extent covering offset 0 of /i, all copies = 28b52ffd206423030041
- **The super block's num_devices equals the number of device items in the chunk tree (2)**: The super block's num_devices equals the number of device items in the chunk tree
  - Reason: same-mistake; the other side of one comparison of two counts; kept: BTRFS-DMG-DEVICE-022; num_devices of btrfs_super_block primary of devid 1 = 1; num_devices of btrfs_super_block primary of devid 2 = 1
- **The verity descriptor header item has both reserved words 0 and its size equals the**: The verity descriptor header item has both reserved words 0, and its size equals the number of descriptor bytes stored in the VERITY_DESC items from key offset 1 on
  - Reason: no-effect; a reader without verity shows the file right, and one with it goes by the size; BTRFS-GRD-VERITY-003, reserved\[0\] of verity descriptor item of path /v in subvolume 5 (257, 36, 0) (all copies) = 1
