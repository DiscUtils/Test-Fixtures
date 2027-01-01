# Reader trace: linux v7.3 as reader of directories and names

Pointers are `linux:` v7.3; `fs/btrfs/` is left out for btrfs files. All claims are read from source; nothing was run.
Every edit of a tree block below assumes its checksum is recomputed; a stale checksum is a different failure (disk-io.c:358).

## check: what a refused leaf does (all leaf checks below)

- Every leaf is checked when it is read, on ro mounts too: `btrfs_check_leaf` (disk-io.c:448 `btrfs_validate_extent_buffer`,
  tree-checker.c:2433 `__btrfs_check_leaf`). A failure makes the read return **-EIO** (not -EUCLEAN) and logs
  `corrupt leaf: ...` and `read time tree block corruption detected` (tree-checker.c:143 `dir_item_err`, disk-io.c:448-456).
- Another copy is tried when one exists; only when all fail does the caller see the error (disk-io.c:214
  `btrfs_read_extent_buffer`). With DUP or RAID1 an edit must therefore name all copies.
- The **whole leaf** is refused; no entry is skipped. Every operation that needs that leaf (stat, open, readdir, inode reads of
  unrelated files that share it) fails with EIO. If the leaf is needed to open the tree root or inode 256, the mount fails.
- `rescue=ignoremetacsums` skips only the checksum, not the leaf check (disk-io.c:358-456). No mount option that skips the leaf
  check was found in this function.
- In readdir, a read error stops the walk (`ret < 0`, inode.c:6326 `btrfs_real_readdir`): entries already copied out in
  earlier page-sized batches were returned; those of the current batch are lost; the call reports the error.

## check: leaf-level rules that cover directory items and references

- Key order: each key in a leaf must be greater than the one before (tree-checker.c:2433 `__btrfs_check_leaf`); so duplicate
  keys and unsorted DIR_INDEX items refuse the leaf.
- `check_prev_ino` (tree-checker.c:175): in a subvolume tree, a DIR_ITEM, DIR_INDEX, INODE_REF or INODE_EXTREF that is not in
  slot 0 must follow an item of the **same objectid**, else the leaf is refused. In slot 0 nothing is checked (BTRFS-INV-DIR-016).

## check: dir item record (DIR_ITEM and DIR_INDEX), tree-checker

`check_dir_item` (tree-checker.c:548) walks every `btrfs_dir_item` record of the item. Any failure below refuses the leaf.

- Header or header+name+data crosses the item end (tree-checker.c:572, 653).
- Location key type not ROOT_ITEM, INODE_ITEM or **0** (tree-checker.c:586). For INODE_ITEM or 0: objectid must be in
  [256, -256], or 6 (root tree dir), or -12 (free ino), and offset 0 (tree-checker.c:438 `check_inode_key`). For ROOT_ITEM:
  objectid must be a subvolume tree id (5 or ≥256); the offset is not checked (tree-checker.c:490 `check_root_key`).
- Entry type, after masking 0x80, must be 1..8 (tree-checker.c:600); type 8 (XATTR) under DIR_ITEM/INDEX is refused.
- `name_len` > 255 (tree-checker.c:629). **`name_len` 0 is not refused here.**
- `data_len` non-zero for a non-xattr entry (tree-checker.c:643).
- DIR_ITEM only: key offset must equal the name hash of **every** record (tree-checker.c:671). DIR_INDEX offsets and hashes are
  not checked.
- Not checked: that a DIR_INDEX item holds one record; duplicate names; `/`, NUL, `.` or `..` in names; offsets 0 and 1.
- An item of size 0 passes (the loop does not run); what readdir then returns is `unobserved` (it reads a header without a size
  check, inode.c:6326).

## check: INODE_REF, INODE_EXTREF and inode item, tree-checker

- INODE_REF (tree-checker.c:1893 `check_inode_ref`): item size must exceed the header; in a subvolume tree the key offset
  (parent) must be in [256, -256]; each record's name_len 1..255 and inside the item. Failure: leaf refused (EIO).
- INODE_EXTREF (tree-checker.c:1959 `check_inode_extref`): parent_objectid in [256, -256]; name_len 1..255; record inside
  the item. **The key offset (name hash) is not checked** (a removed invariant (An INODE_EXTREF key offset equals crc32c ...)).
- Neither checks index, characters in the name, or that the parent exists.
- INODE_ITEM of a directory with nlink > 1 refuses the leaf (tree-checker.c:1275 `check_inode_item`, BTRFS-GRD-LINK-007). Size
  and nlink are otherwise not checked against entries.

## operation: lookup by name (stat, open, path walk)

Path: `btrfs_lookup` (inode.c:6167) → `btrfs_lookup_dentry` (inode.c:6084) → `btrfs_inode_by_name` (inode.c:5781) →
`btrfs_lookup_dir_item` (dir-item.c:209).

- Name longer than 255 bytes: ENAMETOOLONG (inode.c:6094).
- Only DIR_ITEM is used: key (dir, DIR_ITEM, crc32c seeded `~1`, not inverted) (dir-item.h:52 `btrfs_name_hash`,
  BTRFS-VAL-DIR-002). DIR_INDEX and INODE_REF are never consulted. The hash is crc32c whatever the volume's checksum type.
- All records of the item are compared by length and `memcmp` (dir-item.c:369 `btrfs_match_dir_item_name`): collisions work
  (BTRFS-VAL-DIR-003), case and normalisation are not folded (BTRFS-VAL-DIR-010).
- No item or no matching record: ENOENT (dir-item.c:174 `btrfs_lookup_match_dir`; inode.c:6172).
- Location type 0 (passes the tree-checker): **EUCLEAN**, warning `gets something invalid in DIR_ITEM` (inode.c:5813).
- INODE_ITEM location: the inode is read from the same subvolume (`btrfs_iget`, inode.c:6000). No inode item: **ENOENT**
  (inode.c:4073 `btrfs_read_locked_inode`), although readdir still lists the name (BTRFS-INV-DIR-009).
- Entry type differs from the inode's mode: **EUCLEAN**, critical message `inode mode mismatch with dir` (inode.c:6107,
  BTRFS-INV-DIR-007). readdir still shows the entry's type.
- ROOT_ITEM location: `fixup_tree_root_location` (inode.c:5833) requires a ROOT_REF (this tree, subvol id) whose dirid and name
  match; if it does not (-ENOENT), the name resolves to an empty stub directory with inode number 2 (inode.c:6124
  `new_simple_dir`); other errors are returned. Owned by the subvolume area.
- A second entry naming a directory already cached (BTRFS-DMG-DIR-017, BTRFS-GRD-LINK-007/BTRFS-GRD-LINK-007): if it is an ancestor of the place
  looked up, **ELOOP** (`would have caused loop`); otherwise the cached dentry is moved to the new name, or ESTALE when its
  locks cannot be taken (fs/dcache.c:3244 `d_splice_alias_ops`, fs/dcache.c:3211 `__d_unalias`). The result depends on what
  was looked up first.

## operation: readdir (order, source items)

Path: `btrfs_opendir` (inode.c:6265) → `btrfs_real_readdir` (inode.c:6326) → `btrfs_filldir` (inode.c:6308).

- "." and ".." come from the VFS (`dir_emit_dots`, inode.c:6346), not from disk; positions 0 and 1. A stored "." or ".." entry
  would be listed in addition (BTRFS-INV-DIR-005; nothing refuses it on this path).
- Entries come **only from DIR_INDEX**, in key offset (index) order, starting at offset = position (2 after the dots). So an
  entry at index 0 or 1 is never listed, though lookup finds it (BTRFS-INV-DIR-012). Gaps are skipped naturally
  (BTRFS-VAL-DIR-005); the walk crosses leaves (`btrfs_for_each_slot`, BTRFS-VAL-TREE-005) and ends at another objectid or type.
- One record per DIR_INDEX item: the first. Further records are ignored (BTRFS-INV-DIR-011).
- Upper bound: at open, `last_index` = highest DIR_INDEX offset (inode.c:6181 `btrfs_set_inode_index_count`, 6234); higher
  offsets are not returned (inode.c:6375). An exact item at offset 2^64-1 makes open fail with EUCLEAN (inode.c:6181). The leaf
  holding the last index must be readable or open fails.
- No entries: only the dots (BTRFS-VAL-DIR-004). The directory inode's size is not used, so a wrong size does not cut the listing
  (BTRFS-INV-DIR-013); `stat` shows the stored size. It matters to rmdir only (size > 0: ENOTEMPTY, inode.c:4942).
- d_type = stored type, 0x80 masked (include/uapi/linux/btrfs_tree.h:414; BTRFS-VAL-DIR-007). No inode is read: a wrong type or a
  missing inode is listed as stored.
- d_ino = location objectid. For a subvolume entry that is the **subvolume id**, while `stat` of the name gives the inode
  number of its root (256) (inode.c:6326, inode.c:5833).
- d_off is the index. Offsets above 2^32 are handled as 64-bit; after the last entry the position is set to INT_MAX, or
  LLONG_MAX if already ≥ INT_MAX (inode.c:6437) (BTRFS-VAL-DIR-012). Behaviour at offsets ≥ 2^63 and for 32-bit callers:
  `unobserved`.
- Delayed (not yet committed) items are merged in (delayed-inode.c:1693, 1787); a ro mount without log replay has none.
- DIR_ITEM items are never read by readdir.

## check: names returned by readdir (VFS)

- `verify_dirent_name` (fs/readdir.c:155, called from `filldir64`, fs/readdir.c:359): length 0 or a `/` in the name gives
  **EIO** (BTRFS-INV-DIR-004, BTRFS-INV-DIR-005). Entries before it are returned; btrfs stops there with the position at the bad index, so
  later calls fail with EIO and **entries after it are unreachable by listing** (inode.c:6308 `btrfs_filldir`; fs/readdir.c
  `getdents64`).
- NUL, control bytes, non-UTF-8, "." and ".." pass unchanged (BTRFS-VAL-DIR-009). What userspace shows for a name with an embedded
  NUL (C string cut) is `unobserved`.
- A name_len 0 record in a DIR_ITEM passes only if the key offset is the hash of the empty string.

## check: DIR_ITEM and DIR_INDEX disagree or one is missing

Nothing in the reader compares them (BTRFS-INV-DIR-010).

| State | readdir | lookup |
|---|---|---|
| DIR_INDEX only | listed, with its type and objectid | ENOENT |
| DIR_ITEM only | not listed | opens by name |
| Different location | shows DIR_INDEX's objectid | follows DIR_ITEM's |
| Different type | shows DIR_INDEX's type | DIR_ITEM's type against the inode mode, EUCLEAN if different |
| Different name | DIR_INDEX's name (ENOENT on stat) | DIR_ITEM's name works (hash of that name) |

Pointers: inode.c:6326 `btrfs_real_readdir`, inode.c:5781 `btrfs_inode_by_name`. Unlinking such an entry is a write path and
is not traced here.

## operation: parent and path from references (NFS export)

- Lookup and readdir do not use INODE_REF or INODE_EXTREF; ".." comes from the dentry cache. References are read for parent
  and path reconstruction only.
- `btrfs_get_parent` (export.c:152): takes the last INODE_REF key of the inode (highest parent); for inode 256, the
  ROOT_BACKREF. No INODE_REF: ENOENT; INODE_EXTREF is not consulted. A missing or non-directory parent is not checked
  beyond `btrfs_iget` (BTRFS-INV-LINK-006).
- `btrfs_get_name` (export.c:230): exact key (ino, INODE_REF, parent), first record's name. A file whose names under that
  parent are all in INODE_EXTREF gets ENOENT (BTRFS-VAL-LINK-006). A parent that is not a directory: EINVAL.
- Inode 256 has no directory entry; its self INODE_REF (256, 12, 256) ".." is skipped by the walkers below except as the stop
  condition (BTRFS-VAL-LINK-001).

## operation: ioctl INO_PATHS (`btrfs inspect-internal inode-resolve`)

- Needs CAP_DAC_READ_SEARCH (ioctl.c:3222). `paths_from_inode` (backref.c:2752) lists **every** INODE_REF record
  (backref.c:2584 `iterate_inode_refs`), then every INODE_EXTREF record by scanning, not by hash (backref.c:2645
  `iterate_inode_extrefs`, backref.c:2039). Names only in extrefs are found (BTRFS-VAL-LINK-002..BTRFS-VAL-LINK-006). nlink is not consulted
  (BTRFS-INV-LINK-003).
- No INODE_REF and no INODE_EXTREF: ENOENT.
- Each parent chain is walked by the first record of the parent's first INODE_REF item until a self reference
  (backref.c:2121 `btrfs_ref_to_path`). A parent with no INODE_REF (absent, or a chain that lacks the root's ".."):
  ENOENT for the call. A reference cycle without a self reference has no exit in the loop; runtime outcome `unobserved`
  (BTRFS-GRD-LINK-007).
- A reference with no directory entry is reported as a path (BTRFS-INV-LINK-002); a name differing from the directory entry is
  reported as the reference has it (BTRFS-INV-LINK-002).

## operation: ioctl INO_LOOKUP, INO_LOOKUP_USER and subvolume path

- INO_LOOKUP (ioctl.c:1882, 1683 `btrfs_search_path_in_tree`): inode 256 gives ""; otherwise needs CAP_SYS_ADMIN and walks up
  by the last INODE_REF item's first record until parent 256. No INODE_REF: ENOENT; too long (also what bounds a cycle):
  ENAMETOOLONG. Meant for directories; INODE_EXTREF is not consulted.
- INO_LOOKUP_USER (ioctl.c:1940, 1744): same walk, reading each parent inode and checking read+exec permission; ROOT_REF of
  the wrong dirid: EINVAL.
- Subvolume path (`subvolid=` mount and mount options display): `btrfs_get_subvol_name_from_objectid` (super.c:793) walks
  ROOT_BACKREF then INODE_REF items the same way; failure fails a `subvolid=` mount and omits `subvol=` from the options
  (super.c:793-900, `btrfs_show_options`). Owned by the subvolume area.

## check: hard links and directory link counts

- Lookup and readdir treat each name independently; `stat` reports the inode item's nlink as stored (inode.c:4073), with no
  comparison to references or entries (BTRFS-INV-LINK-003).
- Adding a subdirectory does not raise the parent's nlink; a name adds `2 * name_len` to the directory's size
  (inode.c:6954 `btrfs_add_link`) (BTRFS-VAL-DIR-001, BTRFS-VAL-DIR-011).

## check: extref key hash (who uses it)

- The hash `crc32c(parent, name)` (inode-item.h:83 `btrfs_extref_hash`) is used by the exact-name search
  (inode-item.c:81 `btrfs_lookup_inode_extref`), reached from modifying paths. None of the read paths above uses it: a
  mismatching offset is read normally by INO_PATHS and invisible to lookup and readdir (a removed invariant (An INODE_EXTREF key offset equals crc32c ...)).

## Corrections to the dir stubs

- BTRFS-INV-DIR-004: the tree-checker accepts name_len 0; the failure is EIO from the VFS name check at listing.
- BTRFS-CHK-DIR-016: type 8 and 0 and ≥9 refuse the leaf; 0x80 is masked first.
- BTRFS-INV-DIR-008: location type 0 passes the tree-checker and fails lookup with EUCLEAN.
- BTRFS-INV-DIR-011: the kernel lists the first record only; the leaf is accepted.
- a removed invariant (An INODE_EXTREF key offset equals crc32c ...): no kernel read path refuses or misses a name because of the extref offset.
