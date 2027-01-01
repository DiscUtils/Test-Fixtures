# Reader trace: linux v7.3 as reader of subvolumes

Sources: `linux` v7.3 `fs/btrfs/`. Nothing was run. Related: order of trees in `reader-kernel-volume.md`; lookup, readdir,
INO_LOOKUP walk and NFS parent in `reader-kernel-dir.md`; a refused leaf in `reader-kernel-dir.md` "what a refused leaf does".

## check: root item in a leaf, tree-checker [BTRFS-SUBVOL BTRFS-TREE]

`check_root_key` (tree-checker.c:490), `check_root_item` (tree-checker.c:1297). Each failure is EUCLEAN for the whole leaf.
- Key objectid 0: refused. Internal tree ids are allowed in ROOT_ITEM keys (only DIR_ITEM locations must be subvolume trees).
- Item size must be 439 or 239 (239 = offset of `generation_v2`); anything else refused (BTRFS-GRD-SUBVOL-020).
- `generation`, `generation_v2`, `last_snapshot` ≤ super generation + 1. `bytenr` aligned to sector size. `level` < 8, `drop_level` < 8.
- `drop_progress.objectid != 0` needs `drop_level >= 1`.
- `flags & ~(RDONLY bit 0 | DEAD bit 48) != 0`: refused. This is the raw value, before the zeroing below.
- `refs` and `root_dirid` are not checked. Legacy items are padded with zeros for the checks.

## operation: find and read a root [BTRFS-SUBVOL]

`btrfs_get_root_ref` (disk-io.c:1279) → `read_tree_root_path` (disk-io.c:989) → `btrfs_find_root` (root-tree.c:67).
- On-demand reads only for ids where `btrfs_is_fstree` (5, or ≥ 256 and not negative, ctree.h:727) and data reloc; other ids that are
  not already loaded: ENOENT.
- Key (id, ROOT_ITEM, all ones): the item with the **highest offset** of that id is taken (a snapshot's offset is its creation
  transid, a plain subvolume's 0). None: ENOENT. An item stored with offset all ones: EUCLEAN.
- `check_ref` callers (lookup, mount, ioctls): `refs == 0` gives ENOENT.
- Root node: read at `bytenr` with `level`, `generation` and owner checked; its header owner must equal the root id, else EUCLEAN
  (disk-io.c:1030-1043). Below it, a subvolume tree accepts any **subvolume** id as owner and refuses a non-subvolume owner
  (tree-checker.c:2662 `btrfs_check_eb_owner`) (BTRFS-VAL-SUBVOL-007: shared blocks of a snapshot read normally).
- The inode cache is keyed by (root, inode number) (inode.c:5976, `btrfs_iget_locked`):
  equal inode numbers in two subvolumes are different inodes (BTRFS-VAL-SUBVOL-003).
- `stat`: `st_dev` is a per-root anonymous device, `statx` subvolume field = root id (inode.c:8277-8280).

## check: legacy, stale and uninitialised root item fields [BTRFS-SUBVOL]

- `btrfs_read_root_item` (root-tree.c:26): size < 439, or `generation != generation_v2`, zeroes everything **from `generation_v2`
  on** and makes a **random uuid in memory** (BTRFS-VAL-SUBVOL-012, BTRFS-VAL-SUBVOL-013). So GET_SUBVOL_INFO returns a random, non-zero uuid,
  different between mounts; parent and received uuid, transids and times read zero. A warning is logged only if
  `generation_v2 != 0`. Fields before it (refs, flags, root_dirid, drop_progress, level) are used as stored.
- `btrfs_check_and_init_root_item` (root-tree.c:449), for subvolume trees (disk-io.c:1083-1088): embedded inode flags without
  `0x80000000` → `flags` and `byte_limit` are zeroed in memory (so RDONLY is gone). The tree-checker has already refused unknown
  flag bits, so undefined flag bytes read as zero only if they contain nothing but bits 0 and 48 (BTRFS-VAL-SUBVOL-011).
- The embedded inode of the root item is not used for `stat`: the subvolume's top directory is the inode item `root_dirid` in its
  own tree (BTRFS-VAL-SUBVOL-004).

## check: root reference items, tree-checker [BTRFS-SUBVOL]

`check_root_ref` (tree-checker.c:1401), for ROOT_REF and ROOT_BACKREF: item size > 18, `name_len` ≤ 255, size == 18 + `name_len`.
Else EUCLEAN for the leaf (BTRFS-GRD-SUBVOL-021). `name_len` 0 (size 18) is refused. Name bytes, dirid and sequence are not
checked, nor that the two items agree.

## operation: lookup across a subvolume entry [BTRFS-SUBVOL BTRFS-DIR]

`btrfs_lookup_dentry` (inode.c:6084) → `fixup_tree_root_location` (inode.c:5833), for a DIR_ITEM with location type ROOT_ITEM.
The location offset is ignored; only the objectid counts. Entry type is not compared with anything on this path.
1. Search exact ROOT_REF (this tree's id, ROOT_ITEM, subvolume id) — key (parent, 156, child). **ROOT_BACKREF is not read.**
2. `dirid` == this directory's inode, `name_len` and name bytes equal the looked-up name.
3. Root read with `check_ref` (above).
4. Inode = `root_dirid` of that root (not the constant 256), INODE_ITEM, from that tree.

| State | Result |
|---|---|
| no ROOT_REF, or dirid or name differ | empty stub directory (BTRFS-VAL-SUBVOL-008, BTRFS-VAL-SUBVOL-009) |
| ref matches, root item missing or `refs == 0` | the same stub: ENOENT from step 3 is turned into it (BTRFS-VAL-SUBVOL-008) |
| root node unreadable, wrong owner | that error (EIO, EUCLEAN) |
| no inode item `root_dirid` in the subvolume | ENOENT: listed by readdir, `stat` says no such file (BTRFS-INV-SUBVOL-008) |
| location objectid internal tree or 0 | leaf refused by the tree-checker (BTRFS-INV-DIR-008) |

Stub (`new_simple_dir`, inode.c:6030): inode number 2, `S_IFDIR` 0755, uid and gid of the parent, size 0, ctime, mtime and btime =
time of the lookup, atime = parent's; no xattrs; listing is "." and ".." only; any name in it is ENOENT.
`stat` device is that of the containing subvolume (`root` is the parent's).

Readdir (inode.c:6326) shows the entry from DIR_INDEX with `d_ino` = subvolume id and the stored type, stub or not
(BTRFS-VAL-SUBVOL-002). A snapshot copies the parent's entries but has no ROOT_REF under its own id, so the nested ones are stubs.
A ref (snapshot, id) added later opens only the entry whose dirid and name match; the other entries stay stubs.
A ro mount runs no orphan cleanup on the first crossing; a rw mount does (inode.c:6144-6150).

## operation: parent of a subvolume's top directory [BTRFS-SUBVOL]

Path walks use the dentry cache for "..". NFS export `btrfs_get_parent` (export.c:152) for inode 256: the **last** ROOT_BACKREF
(highest parent id), then `dirid` in the parent's tree. None: ENOENT. The top directory's own INODE_REF is not used
(BTRFS-VAL-SUBVOL-006).

## option: subvol= and subvolid= mount [BTRFS-SUBVOL]

`btrfs_parse_param` (super.c:360-372), `mount_subvol` (super.c:1164). The filesystem is first set up with subvolume 5 as root
(super.c:949 `btrfs_fill_super`: inode 256 of tree 5; missing → mount fails); then a path is walked from there.
- `subvolid=0` → 5. `subvol=` with an empty value is ignored.
- `subvol=PATH`: path walked by normal lookup. The target must have **inode number 256**, else EINVAL (`is not a valid subvolume`):
  an ordinary directory, or a stub (inode 2), is refused.
- `subvolid=N` only: path built by `btrfs_get_subvol_name_from_objectid`, then walked the same way; the reached root id must
  equal N, else EINVAL. Both options: the path is used and must give id N.
- Neither: the default subvolume (next section), then the same as `subvolid=`.
- A `root_dirid` other than 256 fails the 256 test.

Path building (super.c:793): from N until 5, the **highest-offset ROOT_BACKREF** of the id gives parent, dirid, name; then within
the parent tree the highest INODE_REF of each directory (first record) until dirid 256. No back reference: ENOENT. Parent root
with `refs == 0` or missing: ENOENT (the check is made on each parent; N itself is checked by the lookup). Chain that never reaches
5 (a loop, BTRFS-GRD-SUBVOL-022, BTRFS-GRD-SUBVOL-023) or a path over 4095 bytes: ENAMETOOLONG. The same function fills `subvol=` in
`/proc/mounts`; on failure only `subvolid=` is shown (super.c:1144).

With `subvolid=5` (the corpus reader) none of this runs: path "/" and no reference is read.

| State | `subvolid=5` listing | `subvolid=N` / default |
|---|---|---|
| ROOT_REF without ROOT_BACKREF | enters normally | ENOENT |
| ROOT_BACKREF without ROOT_REF | stub | EINVAL (stub) |
| dirid or name differ, BACKREF wrong | enters normally | ENOENT (name not found), or EINVAL if it hits another non-subvolume |
| dirid or name differ, REF wrong | stub | EINVAL |

(BTRFS-VAL-SUBVOL-009.)

## operation: default subvolume [BTRFS-SUBVOL BTRFS-SB]

`get_default_subvol_objectid` (super.c:911): DIR_ITEM `default` in the root tree under the super's `root_dir_objectid` (6),
looked up by name hash (`btrfs_lookup_dir_item`, dir-item.c:215); only the location **objectid** is used. Run only when a mount
names no subvolume.
- No such item or no record with that name: **5** (BTRFS-VAL-SUBVOL-017).
- The `DEFAULT_SUBVOL` incompat bit is **not tested**; the item decides. It is set by the ioctl (ioctl.c:2866) (BTRFS-VAL-SUBVOL-016).
- Location naming a missing root, one with `refs == 0` and no back reference: ENOENT, mount fails (BTRFS-INV-SUBVOL-007). The
  location type and offset are not checked. A target with a back reference but `refs == 0`: the path is built, the
  walk ends at a stub (EINVAL) or at no entry (ENOENT).
- Setting it needs the item to exist (ENOENT otherwise, ioctl.c:2846); it writes the target's root key.

## check: read-only flag [BTRFS-SUBVOL]

`btrfs_root_readonly` = root flags bit 0 (ctree.h:321). Reading is unchanged. Write permission on files, directories and
symlinks in that root: EROFS (inode.c:9405). `BTRFS_IOC_SUBVOL_GETFLAGS` (ioctl.c:1292, `btrfs property get ro`) on inode 256
only (else EINVAL) reports RDONLY. Not inherited by nested subvolumes (their own flags).

## check: deleted subvolumes and dead roots at mount [BTRFS-SUBVOL]

- **ro mount**: dead roots are not looked for. `btrfs_find_orphan_roots` is reached only from `btrfs_start_pre_rw_mount`
  (disk-io.c:3063, :3126; a ro mount returns before it, disk-io.c:3764). A root with `refs == 0` is never opened by
  lookup, ioctl or TREE_SEARCH (`check_ref`), so half-freed trees (`drop_progress`) are not read.
- **rw mount**: `btrfs_find_orphan_roots` (root-tree.c:213) walks ORPHAN items (objectid -5, offset = root id) of the root tree:
  missing root → the item is deleted; `refs == 0` → queued for the cleaner (non-zero `drop_progress` also blocks balance);
  `refs > 0` → left alone. These are writes and do not change what a listing shows.
- A deletion leaves no entry and no references; the content is not listed (BTRFS-VAL-SUBVOL-018). An entry that still has a matching
  ref to a `refs == 0` root is a stub.
- DEAD flag (bit 48): no lookup, readdir, mount or listing ioctl tests it. With `refs > 0` the subvolume reads normally. It is
  tested by send and swapfile activation (send.c:7983, inode.c:10423) and set by delete (inode.c:4829).

## operation: ioctl GET_SUBVOL_INFO [BTRFS-SUBVOL]

`_btrfs_ioctl_get_subvol_info` (ioctl.c:1970), on any inode of the subvolume (`btrfs subvolume show`).
- `treeid`, `generation`, `flags` (raw, after the zeroing above), uuid, parent_uuid, received_uuid, c/o/s/r transid and time,
  from the cached root item (so the legacy reset applies).
- For 5: `parent_id` 0, `dirid` 0, name empty. Otherwise the **first** ROOT_BACKREF (lowest parent) gives parent_id, dirid, name.
  None: ENOENT (EUCLEAN if no item at all follows in the root tree).
- parent_uuid is returned as stored; no check that the source exists (BTRFS-VAL-SUBVOL-014). received fields as stored (BTRFS-VAL-SUBVOL-015).

## operation: ioctl GET_SUBVOL_ROOTREF [BTRFS-SUBVOL]

ioctl.c:2142: the direct children of the file's subvolume: ROOT_REF items (id, 156, child ≥ `min_treeid`), giving (treeid,
dirid). At most 255 per call, then EOVERFLOW with `min_treeid` advanced. The child's root item and the back reference are not read.
If the root tree ends right after the last child item: EUCLEAN (as the code reads; not run).

## operation: ioctl INO_LOOKUP and listing by tree search [BTRFS-SUBVOL]

- INO_LOOKUP (ioctl.c:1882): `treeid` 0 → the file's subvolume id. `objectid` 256 → empty name, with no privilege and no
  existence check of the tree. Other objectids: CAP_SYS_ADMIN, walk as in `reader-kernel-dir.md`.
- `btrfs subvolume list` reads the root tree through TREE_SEARCH (CAP_SYS_ADMIN, ioctl.c:1616): raw items, so none of the
  `btrfs_read_root_item` resets or `check_ref` filtering apply to what it returns. How btrfs-progs filters is not this trace.

## check: UUID tree at mount [BTRFS-SUBVOL]

- Loaded at disk-io.c:2278-2290: absent (ENOENT) → mount goes on; any other read error fails unless `rescue=ignorebadroots`.
- ro mount: the content is never read; listing, lookup, mount by id and the ioctls above do not use it (BTRFS-VAL-SUBVOL-019).
- rw mount only: absent → created (disk-io.c:3178); super `uuid_tree_generation != generation` or `rescan_uuid_tree` → a thread
  checks and fills it (disk-io.c:3627, :3775).
- Item size not a multiple of 8 (BTRFS-INV-SUBVOL-001): a warning, the item is not found by a lookup (uuid-tree.c:26) and skipped
  by the check thread (uuid-tree.c:295); no mount error. Stale entries are removed by that thread (rw).
- The scan that fills it skips root items shorter than 439 bytes and roots with `refs == 0` (uuid-tree.c:391).

## Corrections to the stubs

- BTRFS-VAL-SUBVOL-008: a missing root item behind a matching reference gives the empty stub directory, not an error.
- BTRFS-VAL-SUBVOL-009: the listing from 5 uses only ROOT_REF; the back reference matters for `subvolid=`, the default,
  GET_SUBVOL_INFO and NFS parent.
- BTRFS-VAL-SUBVOL-011: flag bytes with bits outside 0 and 48 are refused by the tree-checker before the reset.
- BTRFS-VAL-SUBVOL-012, BTRFS-VAL-SUBVOL-013: the reader makes up a random uuid; "absent" holds for the other fields.
- BTRFS-VAL-SUBVOL-016: the incompat bit does not gate the reader.
- BTRFS-GRD-SUBVOL-022, BTRFS-GRD-SUBVOL-023: a detached loop is not seen from subvolume 5 at all; only mounting one of its members fails.
