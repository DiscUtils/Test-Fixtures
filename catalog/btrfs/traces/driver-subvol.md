# Driver as writer of subvolumes (linux v7.3)

Pointers are `linux:fs/btrfs/` at v7.3 unless a tag is given (`@v3.5`). Nothing was run. Read side: `reader-kernel-subvol.md`.
Directory entries, sizes and index allocation for ordinary names: `driver-dir.md` ("structures written for one name",
"index allocation"). mkfs-made subvolumes: `mkfs.btrfs.md` `--subvol`.

## operation: create subvolume [BTRFS-SUBVOL BTRFS-DIR]

Path: ioctl.c:1160 `__btrfs_ioctl_snap_create` → ioctl.c:881 `btrfs_mksubvol` → ioctl.c:552 `create_subvol`.
- Guards: target not a directory ENOTDIR; name with `/` EINVAL; `.`/`..` EEXIST; name hash collision that would overflow is
  checked first; parent subvolume with refs 0 is skipped.
- id = next free objectid of the **root tree** (ioctl.c:581; disk-io.c:5083), at least 256. The counter is set at mount from the
  highest root-tree objectid below -256 (disk-io.c:5044 `btrfs_init_root_free_objectid`), so the id of a dropped highest
  subvolume can be reused after a remount (not run).
- New one-leaf tree, header owner = id (ioctl.c:627).
- Root item, 439 bytes, key (id, ROOT_ITEM, **0**) (ioctl.c:637-671): embedded inode generation 1, size 3, nlink 1,
  nbytes = nodesize, mode 040755, inode flags 0x80000000 only; flags 0, byte_limit 0; bytenr, level 0, used = nodesize;
  generation = generation_v2 = ctransid = otransid = current transid; ctime = otime = now; uuid random; parent_uuid,
  received_uuid, stransid, rtransid, stime, rtime zero; refs 1; last_snapshot 0; root_dirid 256.
- UUID tree item (ioctl.c:713).
- Top directory (inode.c:6750-6822 `btrfs_create_new_inode`): inode item 256 **in the new tree** plus INODE_REF
  (256, INODE_REF, 256), index 0, name `..` (a self reference; nothing names the containing directory). It inherits
  properties from the parent **subvolume's** top directory, not from the containing directory (inode.c:6827-6835). Its
  times and mode differ from the root item's template inode.
- In the parent tree (inode.c:6914 `btrfs_add_link`): ROOT_REF (parent, 156, id) and ROOT_BACKREF (id, 144, parent) with
  dirid, sequence = dir index, name; DIR_ITEM and DIR_INDEX with location (id, ROOT_ITEM, **0**), type DIR; directory size
  + 2 × name length; directory mtime/ctime.
- **Not committed**: ends with `btrfs_end_transaction` (ioctl.c:741). After a crash before the next commit nothing of it
  exists. An fsync of the parent directory in that transaction forces a full commit, not a log (ioctl.c:720
  `btrfs_record_new_subvolume`; tree-log.c:8034, 7034). A clean unmount commits.

## operation: create snapshot, writable and read-only [BTRFS-SUBVOL]

Path: ioctl.c:928 `btrfs_mksnapshot` (flushes delalloc and waits ordered extents, so dirty data is in the snapshot) →
ioctl.c:757 `create_snapshot` → ioctl.c:836 pending snapshot → transaction commit → transaction.c:1673
`create_pending_snapshot`. **Committed before the ioctl returns**: on disk after a crash.
- Guards: source must be a subvolume's top directory (inode 256) else EINVAL; same filesystem else EXDEV; owner else EPERM;
  refs 0 ENOENT; source with an active swapfile ETXTBSY; existing name EEXIST (transaction.c:1764).
- Source root item: last_snapshot = transid (transaction.c:1798).
- New root item = copy of the source's (transaction.c:1799): embedded inode, flags, byte_limit, root_dirid, refs,
  drop fields, ctransid, **ctime (the source's)**, last_snapshot (= this transid). Uninitialised flags are zeroed and
  0x80000000 set (root-tree.c:449).
- Then set (transaction.c:1801-1824): RDONLY bit 0 set if read-only, cleared if not; generation_v2 = transid; new uuid;
  parent_uuid = source's uuid; otime, otransid = now. **Writable only** (1814): received_uuid, stime, rtime, stransid,
  rtransid zeroed. Read-only snapshots keep all five.
- Root node: one new copy of the source's root block with owner = new id (1827); lower blocks are shared. bytenr, level,
  generation point to it. Key (id, ROOT_ITEM, **transid**) (1842). Refs added (1854).
- Parent directory entry location is (id, ROOT_ITEM, **all ones**) (1863, 1893); parent size, mtime, ctime updated.
- UUID tree: uuid item; and a received-uuid item when received_uuid is non-empty, i.e. read-only snapshot of a received
  subvolume (1910-1918). A full item (EOVERFLOW) is skipped silently, so the received-uuid item can lack this id.
- Nested subvolume inside the source: its directory entry is copied with the leaves; no ROOT_REF is made under the new id.
  A snapshot made in a directory of its own source holds no entry for itself (the root is copied before the entry is
  inserted).
- Snapshot of a snapshot: same code; parent_uuid = the immediate source's uuid.

## operation: location offset of a subvolume entry [BTRFS-SUBVOL BTRFS-DIR]

`btrfs_add_link` copies the loaded root's `root_key`, which is the **found** key (inode.c:6925; disk-io.c:1004;
root-tree.c:67). So the DIR_ITEM/DIR_INDEX location offset is:
| entry written by | offset |
|---|---|
| subvolume create | 0 |
| snapshot create | all ones |
| rename of a plain subvolume | 0 |
| rename of a snapshot | its creation transid |
| `default` entry (set-default) | 0 or the snapshot's transid |

The tree-checker does not check the offset for these (tree-checker.c:524-535); the lookup searches by id alone
(`reader-kernel-subvol.md` "find and read a root"). A reader must not require all ones.

## operation: nested subvolumes [BTRFS-SUBVOL]

Same create and snapshot paths with the parent directory in another subvolume: refs name the immediate parent tree and the
dirid in it (inode.c:6931-6936). Deleting a subvolume that still has any ROOT_REF under its id is ENOTEMPTY
(inode.c:4709 `may_destroy_subvol`), so children are deleted or moved first.

## operation: rename and move of a subvolume [BTRFS-SUBVOL BTRFS-DIR]

inode.c:8577 `btrfs_rename`; old inode 256.
- Allowed across subvolumes (ordinary files and directories: EXDEV, 8605). Over an existing subvolume: ENOTEMPTY (8608-8610).
  Into a stale empty subvolume directory: EPERM (8601).
- Removes DIR_ITEM, DIR_INDEX, ROOT_REF, ROOT_BACKREF (inode.c:4603 `btrfs_unlink_subvol`), adds the four anew with a new
  dir index from the destination (inode.c:6914). Index and ref sequence change even in the same directory.
- The subvolume's root item and its inode 256 are not rewritten (no `btrfs_update_inode` for it). Both directories are.
- Forces a full commit instead of a log tree for any fsync in that transaction; the rename itself is not committed.
- A stale entry (inode number 2) can be renamed or removed: the path removes only DIR_ITEM and DIR_INDEX, no ROOT_REF
  (inode.c:4623-4677). Renaming the stale entry itself is ENOTEMPTY (8608).
- RENAME_EXCHANGE of two subvolume entries is allowed across subvolumes (inode.c:8292, guard 8320-8325).

## operation: delete subvolume, state before the cleaner [BTRFS-SUBVOL]

ioctl.c:2231 `btrfs_ioctl_snap_destroy` (or rmdir on an empty one, inode.c:4933) → inode.c:4791 `btrfs_delete_subvolume`.
- Guards: not inode 256 EINVAL; the subvolume holding the ioctl's own directory EINVAL; send in progress or active swapfile
  EPERM; it is the `default` entry's target EPERM; has child ROOT_REFs ENOTEMPTY. Ordinary files inside do not block
  SNAP_DESTROY. rmdir needs an empty directory.
- One transaction: parent's DIR_ITEM and DIR_INDEX and both root refs removed, parent size and times; root item gets
  flags |= DEAD (bit 48, 4828), drop_progress 0, drop_level 0, **refs 0** (4874); orphan item (-5, ORPHAN_ITEM 48, id) in
  the root tree (4877); UUID items for uuid and received_uuid removed (4886-4900). The tree, its items and extents stay.
  generation/uuid fields stay.
- **Not committed** (`btrfs_end_transaction`): a crash before the next commit leaves the subvolume fully present. An fsync of
  the parent forces a full commit (tree-log.c:8012 `btrfs_record_snapshot_destroy`).
- Stale entries for it in snapshots are untouched.

## operation: delete subvolume, the cleaner and unmount [BTRFS-SUBVOL BTRFS-TREE]

- The root joins the dead list when its last cached inode goes (inode.c:5920-5928) or at a read-write mount from the orphan
  items (disk-io.c:3126; root-tree.c:213 `btrfs_find_orphan_roots`; an orphan item whose root item is gone is just
  removed). The cleaner is woken by the transaction kthread (disk-io.c:1580), then transaction.c:2701.
- extent-tree.c:6260 `btrfs_drop_snapshot`: frees the tree in several transactions, saving drop_progress (a key) and
  drop_level in the root item between them; at the end deletes the root item (6454) and the orphan item (6474). Shared
  blocks only lose a reference.
- close_ctree parks the cleaner before the last commit (disk-io.c:4362); a drop in progress stops early with its progress
  saved (fs.h:1192). Unmounting at once after delete therefore should leave: refs 0, DEAD, orphan item, tree whole or partly
  dropped. Whether the cleaner gets in first depends on timing: unobserved; check the dump of a fixture.
- A fully cleaned deletion leaves no root item, no refs, no orphan item and no UUID item for the id.
- A read-only mount runs no cleanup (cleaner and orphan processing are read-write work): unobserved here beyond
  `reader-kernel-subvol.md` "deleted subvolumes and dead roots at mount".

## operation: set read-only [BTRFS-SUBVOL]

ioctl.c:1314 `btrfs_ioctl_subvol_setflags`: inode 256 else EINVAL; flags other than RDONLY EOPNOTSUPP; no change = nothing
written; ro→rw refused during send. Sets or clears root flags bit 0, `btrfs_update_root`, **commits**. received_uuid and the
receive fields are not touched by this ioctl (ro→rw keeps them; btrfs-progs behaviour is not traced here).

## operation: SET_RECEIVED_SUBVOL [BTRFS-SUBVOL]

ioctl.c:3903 `_btrfs_ioctl_set_received_subvol`: owner; inode 256 else EINVAL; read-only subvolume EROFS (so set while
writable, then made read-only). Writes received_uuid, stransid, stime (from the caller), rtransid = transid, rtime = now;
`btrfs_update_root`; moves the UUID-tree entry of type 252 (old removed, new added, empty UUID adds none); **commits**.
EOVERFLOW is refused before the transaction. otime, uuid, ctime, ctransid unchanged by the ioctl itself.

## operation: set-default [BTRFS-SUBVOL BTRFS-SB]

ioctl.c:2794 `btrfs_ioctl_default_subvol`: CAP_SYS_ADMIN; id 0 means 5; target must load (refs > 0) and be a subvolume.
Rewrites only the location key of the existing `default` DIR_ITEM of root-tree directory 6 (2863; offset as in the table
above; transid of the dir item unchanged); no `default` item: ENOENT, nothing created. Sets incompat DEFAULT_SUBVOL (2866),
also when set back to 5, and never clears it. **Not committed** by the ioctl (`btrfs_end_transaction`).

## operation: root item updates, generation_v2 and ctransid [BTRFS-SUBVOL]

- `btrfs_insert_root` (root-tree.c:203) and `btrfs_update_root` (root-tree.c:128) always copy generation into generation_v2.
- Every changed root is rewritten at commit (transaction.c:1499 `commit_fs_roots`): bytenr, level, generation of the new
  root node.
- ctransid and ctime move on inode creation and on inode item updates in that subvolume (root-tree.c:461; inode.c:4388,
  6874), not on a snapshot of it. Creating, deleting or renaming a subvolume bumps them in the parent through the directory
  inode update.
- A short (239) item met by update_root is deleted and re-inserted at 439 bytes (root-tree.c:167); the appended fields come
  from the in-memory item, which was zeroed with a fresh random uuid on read (root-tree.c:26), so that uuid becomes
  permanent on first rewrite, with no UUID-tree item added here.

## operation: UUID tree items [BTRFS-SUBVOL]

uuid-tree.c:78 `btrfs_uuid_tree_add`: key from the 16 UUID bytes, type 251 or 252; data = le64 ids, appended in arrival
order; an id already there is not added twice. uuid-tree.c:130 remove: deletes the item when it held one id, else closes
the gap and truncates. super `uuid_tree_generation` is written from the UUID root's generation at commit
(transaction.c:1999); a mismatch at mount triggers a check of the tree (`reader-kernel-subvol.md` "UUID tree at mount").

## check: older kernels and short root items [BTRFS-SUBVOL]

| fact | evidence |
|---|---|
| kernels ≤ v3.5 have no generation_v2, uuid or time fields: `sizeof` root item = 239 | `@v3.5` has no `generation_v2`; `@v3.6:fs/btrfs/ctree.h:732` |
| ≤ v3.5 subvolume create and snapshot insert 239-byte items (snapshot copies only 239 bytes of the source) | `@v3.5:fs/btrfs/root-tree.c:126`, `transaction.c:1009,1043` |
| ≤ v3.5 update_root writes 239 bytes over a 439-byte item: generation moves, generation_v2 stays → stale (BTRFS-VAL-SUBVOL-013) | `@v3.5:fs/btrfs/root-tree.c:116` |
| SET_RECEIVED_SUBVOL from v3.6 | `@v3.6:fs/btrfs/ioctl.h:441` |
| UUID tree from v3.12 (v3.6 to v3.11 write UUIDs and no UUID tree) | `@v3.12:fs/btrfs/ctree.h:1954`; none at `@v3.11` |
| set-default ioctl from v2.6.34 | `@v2.6.34:fs/btrfs/ioctl.h:178` |
| RDONLY flag and ROOT_ITEM_INIT present at v3.0, absent at v2.6.37 (exact release between: not traced) | `@v3.0:fs/btrfs/ctree.h:626,1382` |

## Corrections to the stubs

- BTRFS-VAL-SUBVOL-002: the location offset is all ones only for a snapshot's first entry; see the offset table.
- BTRFS-VAL-SUBVOL-006: inode 256 does have an INODE_REF: (256, 12, 256) named `..`; it just does not name the containing
  directory.
- BTRFS-VAL-SUBVOL-018: the DEAD flag is on disk together with refs 0, and the deletion is not durable until a commit.
- BTRFS-VAL-SUBVOL-002: a snapshot's ctime and ctransid are inherited from the source; otime and otransid are its own.
