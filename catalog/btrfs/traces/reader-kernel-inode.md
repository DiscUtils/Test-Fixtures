# Reader trace: linux v7.3 as reader of inodes, symlinks and attributes

Pointers are `linux:` v7.3; `fs/btrfs/` is left out for btrfs files. All claims are read from source; nothing was run.
Edits of a tree block assume a recomputed checksum (all copies). "Leaf refused" is as in `reader-kernel-dir.md`,
section "check: what a refused leaf does": the whole leaf fails with **EIO**, on ro mounts too.

## check: tree-checker, inode item [BTRFS-INODE BTRFS-INV-INODE]

`check_inode_item` (tree-checker.c:1208-1297). Each failure refuses the leaf.

- Key: objectid in [256, 2^64-256], or 6, or -12; offset 0 (tree-checker.c:438 `check_inode_key`).
- Item size != 160 (short or long) (tree-checker.c:1226).
- generation > super generation + 1; transid > super generation + 1.
- mode has bits outside 0177777 (S_IFMT | 07777).
- S_IFMT: accepted when it has a single bit (FIFO 0010000, CHR 0020000, DIR 0040000, REG 0100000) or is LNK 0120000,
  BLK 0060000, SOCK 0140000; anything else, 0 included, is refused.
- Directory with nlink > 1. Nlink of other types is not checked (0 included).
- Lower 32 flag bits outside `BTRFS_INODE_FLAG_MASK` (0x80000FFF): refused on every mount.
- Upper 32 bits (ro flags) other than verity (bit 0): refused only when `!sb_rdonly`; accepted on ro.
- Not checked: size, nbytes, rdev, uid, gid, times (nsec too), block_group, reserved, sequence.

## operation: read an inode (stat, open) [BTRFS-INODE BTRFS-FILE]

`btrfs_iget` (inode.c:6000) → `btrfs_read_locked_inode` (inode.c:4054-4300).

- No item with key (ino, INODE_ITEM, 0): **ENOENT**.
- Copied as stored: mode, nlink (`set_nlink`, 0 included: no error, stat shows 0), 32-bit uid and gid, size, nbytes,
  generation, four times, rdev, flags split in two halves. `reserved` and `block_group` are never read.
- Mode type differing from the dir entry type: EUCLEAN at lookup (inode.c:6108).
- Type switch: REG, DIR, LNK; everything else `init_special_inode` with rdev. CHR/BLK: major = rdev >> 20, minor =
  rdev & 0xFFFFF (kernel dev_t; `rdev` is cut to u32). FIFO/SOCK: rdev ignored. Extent items of a special file are never
  read (no read path); stat still reports the stored size and nbytes (BTRFS-DMG-INODE-018).
- `btrfs_getattr` (inode.c:8246): st_blocks = round_up(nbytes, sectorsize) / 512 (no delalloc on a fresh read); st_size =
  size; btime = otime with STATX_BTIME; `stat->subvol` = tree id. nbytes is not compared with size or extents.
- st_ino is the objectid (64 bit).

## check: times [BTRFS-INODE]

- On-disk sec (u64) is taken as signed time64: negative = before 1970; WinBtrfs/ntfs2btrfs wrapped values (1844358788170)
  stay huge positive numbers. No clamping, no range check, 2038/2106 need nothing special.
- atime, mtime: nsec is stored unchanged (include/linux/fs.h:1625, :1659), so nsec >= 10^9 reaches stat as is.
- ctime: `inode_set_ctime` normalizes (fs/inode.c:2827 `set_normalized_timespec64`): nsec >= 10^9 is carried into sec.
- otime: kept raw (`i_otime_sec`, `i_otime_nsec`, u32).

## option: flags as lsattr and statx show them [BTRFS-INODE BTRFS-PROP BTRFS-COMP]

lsattr = `btrfs_fileattr_get` (ioctl.c:273, :161); only directory and regular file operations have it (inode.c:10769, 10857).

| on-disk bit | lsattr | statx attribute |
|---|---|---|
| NODATACOW 0x2 | NOCOW (C) | - |
| SYNC 0x20 | S | - |
| IMMUTABLE 0x40 | i | IMMUTABLE |
| APPEND 0x80 | a | APPEND |
| NODUMP 0x100 | d | NODUMP |
| NOATIME 0x200 | A | - |
| DIRSYNC 0x400 | D | - |
| NOCOMPRESS 0x8 | m (NOCOMP) | - |
| COMPRESS 0x800 | c, only when NOCOMPRESS is clear | COMPRESSED (also with NOCOMPRESS) |
| ro bit 0 (verity) | V | VERITY |
| NODATASUM 0x1, READONLY 0x4, PREALLOC 0x10 | not shown | - |

- statx attributes_mask set by btrfs: APPEND, COMPRESSED, IMMUTABLE, NODUMP (inode.c:8246).
- Flags come from the item (and the property below), never from the extents (BTRFS-VAL-INODE-011).
- **The `btrfs.compression` xattr overrides the item's two compress flags in memory** (inode.c:4224-4235,
  props.c:314 `prop_compression_apply`): zlib/lzo/zstd (prefix match) → COMPRESS set, NOCOMPRESS cleared; "no"/"none" →
  NOCOMPRESS set, COMPRESS cleared; empty value → both cleared; anything else → warning `error applying prop`, flags stay.
  So lsattr can differ from the on-disk flags when item and xattr disagree. It does not change how extents are read.
- Props are loaded only when the scan after the inode item finds an xattr or reaches the leaf end (inode.c:3929-4019
  `acls_after_inode_item`; 8 or more backref items before the xattrs can skip them).

## check: READONLY flag and subvolume read-only [BTRFS-INODE]

`btrfs_permission` (inode.c:9397): MAY_WRITE on a regular file, directory or symlink: read-only subvolume → EROFS; flag
READONLY (0x4) → **EACCES** (root too). Mode in stat is unchanged. Reading is unaffected.

## operation: orphan items, at mount and at lookup [BTRFS-ORPHAN BTRFS-INODE]

Item (-5, ORPHAN_ITEM 48, ino) in the tree of the inode. No directory lists it; a reader of names never needs it.

`btrfs_orphan_cleanup` (inode.c:3737) runs only when writing is possible:

- rw mount and ro→rw remount: `btrfs_start_pre_rw_mount` (disk-io.c:3063, called at :3767 and super.c:1321) for loaded
  subvolume roots, tree 5 and the root tree. `sb_rdonly` returns before it (disk-io.c:3764).
- Lookup that crosses into a subvolume, only if `!sb_rdonly` (inode.c:6133). Also snapshot creation (ioctl.c:846) and the
  start-sync ioctl (ioctl.c:3039).
- **ro mount: nothing is removed.** An nlink 0 inode with no name stays invisible; one with links reads normally.
- Per item: inode missing (ENOENT) → delete the orphan item; inode with nlink > 0 → drop verity items, delete the orphan
  item, **no truncate** (extents past size stay, size rules the content); nlink 0 → evict, deleting the inode's items.
- Same inode twice or any other iget error (e.g. EIO) → `could not do orphan cleanup`; the rw mount or lookup fails.
- A name that leads to an nlink 0 inode is not refused by any read path found: stat shows links 0.

## operation: readlink and following a symlink [BTRFS-SYMLINK BTRFS-INV-SYMLINK]

`page_get_link` (fs/namei.c:6496) reads page 0 (`btrfs_read_folio` extent_io.c:1411 → `btrfs_get_extent` inode.c:7237 →
`read_inline_extent` inode.c:7192), then `nd_terminate_link(kaddr, i_size, PAGE_SIZE - 1)`. Result = bytes up to the first
NUL, at most min(size, 4095).

| form | result |
|---|---|
| inline, uncompressed, ram_bytes = size (driver) | the target |
| inline with trailing NUL counted in ram_bytes, size = length (mkfs --rootdir) | the target |
| inline, compressed | decompressed into the page (`uncompress_inline` inode.c:7151; min(ram_bytes, sectorsize)), then cut as above |
| size < inline data | cut at size |
| size > inline data | zero filled: ends at the data's end |
| NUL inside the data | cut at the NUL |
| no extent item (hole), size > 0 | empty string |
| size 0 | empty string; extents not looked at |
| regular or prealloc extent at offset 0 (BTRFS-DMG-SYMLINK-007) | **EUCLEAN** `regular/prealloc extent found for non-regular inode` (inode.c:7329) |

- Longest target the driver writes: name_len < sectorsize and <= max inline data (inode.c:9071): 4095 at 4 KiB sectors.
- stat of the link itself reports mode, size and times from the inode item whatever the extent holds.
- What a path walk does with an empty target was not read.
- Symlink inodes have `listxattr`, and xattr get through the handlers; ACL get is EOPNOTSUPP (fs/posix_acl.c:1192).

## check: tree-checker, XATTR_ITEM [BTRFS-XATTR BTRFS-INV-XATTR]

`check_dir_item` (tree-checker.c:548-685), every packed record; failure refuses the leaf.

- Location of a record: in an XATTR_ITEM it must be all zero (objectid, type, offset; tree-checker.c:438
  `check_inode_key`, refused without a message of its own).
- Entry type: under XATTR_ITEM must be XATTR (8); type 8 under another key is refused.
- name_len > 255 (BTRFS-DMG-XATTR-012); name_len + data_len > max xattr size = nodesize - 101 - 25 - 30
  (16228 at 16 KiB, 3940 at 4 KiB).
- Header or header + name + data crosses the item end.
- Key offset != name hash (crc32c seed ~1) of **every** record: colliding names share one item.
- name_len 0 and duplicate names in one item are not refused. Name content and prefix are not checked.

## operation: getxattr [BTRFS-XATTR]

VFS `xattr_permission` (fs/xattr.c:126) → `xattr_resolve_name` (fs/xattr.c:62) → handler (xattr.c:458-486) →
`btrfs_getxattr` (xattr.c:27).

- Lookup by hash of the full name, then byte compare among the item's records. Absent: ENODATA. Buffer 0: length
  returns; buffer too small: ERANGE. Empty value: 0 bytes. Value bytes are returned as is, NULs included.
- Handlers: `security.`, `trusted.`, `user.`, `btrfs.`. A stored name with another prefix: listed, but get gives
  EOPNOTSUPP (`system.posix_acl_*` go the ACL way below).
- `user.` on a symlink, device or FIFO: ENODATA even if stored (regular file, directory, socket only). `trusted.` without
  CAP_SYS_ADMIN: ENODATA. `security.`: no VFS restriction; a missing `security.capability` is cached per inode.
- A new-subvolume placeholder directory has no xattr support (inode.c `new_simple_dir`; dir trace).

## operation: listxattr [BTRFS-XATTR]

`btrfs_listxattr` (xattr.c:271): walks all (ino, XATTR_ITEM, *) keys across leaves, in hash order, records in item order;
every stored name plus NUL, no filtering by prefix or privilege, ACL names included, no dedup. A NUL inside a stored name
splits it for the caller. Buffer too small: ERANGE. A leaf error: EIO. Total above 65536 bytes: userspace gets E2BIG
(fs/xattr.c:945).

## check: POSIX ACL read [BTRFS-XATTR BTRFS-INV-XATTR]

`vfs_get_acl` (fs/posix_acl.c:1170) → `btrfs_get_acl` (acl.c:20) → `posix_acl_from_xattr` (fs/posix_acl.c:778, :735).

| stored value of system.posix_acl_access / _default | getxattr |
|---|---|
| absent, empty, or 4-byte header of version 2 with no entries | ENODATA (still listed if stored) |
| shorter than 4 bytes, or (len-4) not a multiple of 8 | EINVAL |
| version != 2 | EOPNOTSUPP |
| tag other than 0x01, 0x02, 0x04, 0x08, 0x10, 0x20; USER/GROUP id -1 | EINVAL |
| mounted `noacl` (super.c:447, :1108), or on a symlink | EOPNOTSUPP |

- The value is re-encoded from the parsed ACL: entries keep order; e_id of owner, group, mask and other entries is
  returned as 0xFFFFFFFF whatever is stored (fs/posix_acl.c:868). No ordering or required-entry validation on read.
- Permission effect (fs/namei.c `acl_permission_check`): for a caller who is not the owner, with a non-zero group mode
  field, the access ACL is read and a parse error is returned from the open or path walk itself. The owner uses mode bits.
- The mode is read from the inode item; it is not recomputed from the ACL. The default ACL acts only at creation.
- The cache "no ACL" is set when the leaf scan after the inode item shows none (inode.c:4252 `cache_no_acl`); it assumes
  ACLs when the leaf ends or after 8 items.

## operation: what stays unread [BTRFS-INODE]

- Old inode cache (objectid -12): no name, never reached by iget from a listing.
- `sequence`, `generation`, `transid` affect no content read (generation and transid are only range checked).
- NODATASUM, NODATACOW, PREALLOC, NODUMP and SYNC change writing or reporting, not the bytes read.
