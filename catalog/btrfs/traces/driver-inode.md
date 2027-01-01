# Writer trace: linux v7.3 driver as writer of inodes and attributes

Pointers are `linux:` v7.3; `fs/btrfs/` is left out for btrfs files (`fs/x.c`, `include/...` are written in full). Read from source;
nothing was run, except the hash pair below, computed from the hash function. The read side is `reader-kernel-inode.md`; names,
links, unlink, rename and hash items of directories are `driver-dir.md`.

## operation: create an inode, fields written [BTRFS-INODE]

`btrfs_create_new_inode` (inode.c:6631) inserts the inode item (and INODE_REF, one batch), zeroes all 160 bytes, then
`fill_inode_item` (inode.c:4299). Updates go through `btrfs_update_inode` (inode.c:4371; delayed item, in the tree by commit).

| field | at creation | changed by |
|---|---|---|
| generation | creating transaction id | never |
| transid | creating transaction | every update of the item (transaction of that update) |
| size | 0 (symlink: target length, inode.c:9082) | the persisted `disk_i_size`; directory: 2 * name length (`driver-dir.md`, "directory size") |
| nbytes | 0 (symlink: target length, inode.c:9083) | see "check: nbytes and size" |
| nlink | 1; O_TMPFILE 0; directory 1 | `driver-dir.md` (link, unlink) |
| uid, gid, mode | VFS `inode_init_owner` (fs/inode.c:2722: setgid parent gives its gid; a new directory also gets S_ISGID); mode minus umask, or by the default ACL | chmod, chown, ACL set |
| rdev | device number for mknod: kernel `dev_t`, major<<20 \| minor (inode.c `fill_inode_item`); else 0 | never |
| flags | inherited and mount options, see "check: flags at creation" | chattr, property, fallocate, compression |
| sequence | the VFS `i_version` as is (`inode_peek_iversion`) | +1 per modification (below) |
| atime, mtime, ctime, otime | all one value, now (`simple_inode_init_ts`, fs/libfs.c:2125; inode.c:6631 body) | below; otime never |
| block_group | 0 | rewritten 0 on every update |
| reserved[4] | 0 | not written by updates (kept as found) |

- Times: nanosecond granularity (`s_time_gran = 1`, super.c:965). mtime+ctime: data write (file.c:1056), size change (inode.c:5421),
  fallocate/clone/punch (file.c:2505), directory changes (`driver-dir.md`). ctime only: chmod/chown/utimes (VFS, `btrfs_setattr`
  inode.c:5501), chattr (ioctl.c:281), setxattr/removexattr (xattr.c:223), link (inode.c:7055). A truncate to the same size via
  `ftruncate` carries ATTR_MTIME|CTIME from the VFS; the driver adds none itself. atime: VFS relatime default (fs/inode.c:2266
  `atime_needs_update`), none with `noatime` or the NOATIME inode flag; write through `btrfs_update_time` (inode.c:6490; EROFS
  on a read-only subvolume). The driver sets no range limit on seconds (values from utimes are stored as signed into u64).
- sequence: `inode_inc_iversion` forces the increment (include/linux/iversion.h:203) at write, setattr, setxattr, chattr,
  link, unlink, rename, fallocate. A plain creation does not call it (first value expected 0: `unobserved`).
- A new subvolume's top directory goes through the same function with an INODE_REF `..` (index 0) under its own number.
  No flags and no ACL or LSM attribute are inherited; properties come from the parent **subvolume's** top directory
  (inode.c:6631 body), not from the directory it is made in.
- The inode number is the next free objectid of the subvolume (`btrfs_get_free_objectid`); FIFO and sockets have nothing
  but the item and the name.

## check: nbytes and size [BTRFS-INODE BTRFS-FILE BTRFS-COMP]

In memory count = VFS `i_blocks`/`i_bytes`, stored whole (inode.c:4324); adjusted by `btrfs_update_inode_bytes` (inode.c:10669).

| event | nbytes |
|---|---|
| inline file | data length, not rounded; compressed inline: the uncompressed length (inode.c:656) |
| regular extent written | + the file range length (uncompressed, sector multiple), minus what it replaced (inode.c:3062 `insert_reserved_file_extent`) |
| inline replaced by regular | inline remainder exchanged for a full sector (inode.c:3128-3132) |
| fallocate (also KEEP_SIZE past size) | preallocated ranges counted, same function (inode.c:9180) |
| punch hole, truncate down | dropped ranges subtracted (file.c:2421; inode.c:5306 area; `btrfs_truncate` `inode_sub_bytes` inode.c:7950) |
| truncate up | size only; hole item (without no-holes) adds nothing (`btrfs_cont_expand`) |
| directory | 0 |

- Inline is only used when data < sectorsize, <= nodesize - 147 and <= `max_inline` (default 2048, fs.h:352; inode.c:570-580).

## check: flags at creation and automatic flags [BTRFS-INODE BTRFS-PROP BTRFS-COMP]

- `btrfs_inherit_iflags` (inode.c:6608), from the parent directory only: NOCOMPRESS (wins, clears COMPRESS) or COMPRESS;
  NODATACOW, plus NODATASUM on a regular file. **Nothing else is inherited** (not IMMUTABLE, APPEND, NODUMP, NOATIME,
  SYNC, DIRSYNC). Applies to every type, devices and symlinks included.
- Mount options on new regular files only (inode.c:6724-6732): `nodatasum` -> NODATASUM; `nodatacow` -> NODATACOW|NODATASUM.
- NOCOMPRESS set by the driver when data does not shrink, unless `compress-force` or a property is set (inode.c:990).
- PREALLOC set by fallocate (inode.c:9314); no code clears it (searched).
- READONLY (0x4): no code sets it (read at inode.c:9407). verity ro flag: `verity.c`.

## operation: chattr (FS_IOC_SETFLAGS) [BTRFS-INODE BTRFS-PROP BTRFS-COMP]

`btrfs_fileattr_set` (ioctl.c:281); only regular files and directories have it.

- Refusals: read-only subvolume EROFS; fsx attributes EOPNOTSUPP; any flag but i, a, A, d, S, D, m, c, C -> EOPNOTSUPP
  (`check_fsflags` ioctl.c:221); c with m, c with C, or C against an existing c/m (either direction) -> EINVAL.
  Non-regular, non-directory types are masked by `btrfs_mask_fsflags_for_type` (ioctl.c:146: non-directory loses D).
- i, a, A, d, S, D -> the same inode flag set or cleared.
- C on a regular file: only if size 0 (then NODATACOW|NODATASUM), **otherwise silently ignored**; on a directory NODATACOW.
  -C on an empty file also clears NODATASUM unless mounted `nodatasum`.
- c -> COMPRESS, NOCOMPRESS cleared, and `btrfs.compression` written: the existing property algorithm, else the mount's
  compress type, else `zlib`. m -> NOCOMPRESS and the property **removed**. Neither -> both flags and property cleared.
- Then ctime, sequence, item update.

## operation: set the btrfs.compression property [BTRFS-PROP BTRFS-XATTR BTRFS-COMP]

`btrfs_xattr_handler_set_prop` (xattr.c:422) -> `btrfs_validate_prop`/`btrfs_set_prop` (props.c:67, :107).

- Only `btrfs.compression` exists; another `btrfs.*` name EINVAL. Value: prefix match of zlib, lzo, zstd (compression.c:73,
  so `zstd:3` or `zlibx` pass), or exactly `no`/`none`; else EINVAL. Stored bytes = the value as given, no NUL added.
- On a type other than file or directory the set is silently ignored (success, nothing stored; `prop_compression_ignore`).
- Empty value or removexattr deletes the attribute and clears both flags. `no`/`none` -> NOCOMPRESS; algorithm -> COMPRESS.
  lzo and zstd also set the incompat feature bit at once (props.c `prop_compression_apply`).
- Inheritance (`btrfs_inode_inherit_props`, props.c:398): a new file or directory gets a **copy of the xattr** only when the
  parent's effective algorithm is zlib, lzo or zstd, and then as the bare name (`zstd`, level dropped). A `no` parent
  passes on only the NOCOMPRESS flag, no attribute. Symlinks and special files get no attribute.

## operation: O_TMPFILE and linkat [BTRFS-ORPHAN BTRFS-INODE BTRFS-LINK]

- `btrfs_tmpfile` (inode.c:9413): inode item with nlink 0, **orphan item** (-5, 48, ino), no INODE_REF, no DIR_ITEM, no
  DIR_INDEX, parent untouched (inode.c:6877). Flags, properties and ACL are inherited from the directory as usual.
- `linkat` -> `btrfs_link` (inode.c:7055): adds ref and entry, nlink 1, deletes the orphan item (inode.c:7112).
- Unlinked-while-open: the last unlink adds the orphan item (inode.c:4590), as do rmdir (inode.c:4987) and rename over a
  target (inode.c:8802). Names are removed at once; item, attributes and extents stay until the last close.

## operation: eviction, clean unmount and crash [BTRFS-ORPHAN BTRFS-INODE]

- `btrfs_evict_inode` (inode.c:5659), nlink 0: truncates all items of the inode (inode item, xattrs, extents) in several
  transactions, then deletes the orphan item.
- A clean unmount cannot happen with the file open; after it no orphan is expected. Left behind if eviction fails (ENOSPC
  or error: "orphan items in the tree ... cleaned up on the next mount").
- Crash or power loss after a commit while open (`sync`): on disk the nlink 0 inode, its data and the orphan item. Before
  any commit nothing of the change is on disk. A crash during eviction leaves the nlink 0 inode with part of its items
  removed, plus the orphan item. What the next mount does: `reader-kernel-inode.md`, "orphan items".
- Log replay also inserts orphan items for inodes it leaves with nlink 0 (tree-log.c:1889).
- Other users of orphan items with nlink > 0: verity enable (verity.c:613); relocation and the v1 space cache for their own
  inodes (relocation.c:3882, free-space-cache.c:263). Truncate adds none.

## check: limits of links and symlink length [BTRFS-LINK BTRFS-SYMLINK]

- Links: nlink >= 65535 -> EMLINK (inode.c:7070); other subvolume EXDEV. Spill to INODE_EXTREF: `driver-dir.md`.
- Symlink: length > nodesize - 147 or >= sectorsize -> ENAMETOOLONG (inode.c:9071; `file-item.h:26`): 4095 at 4 KiB sectors
  and 16 KiB nodes, 3949 at 4 KiB nodes. Layout of the inline extent: `driver-dir.md`, "symlink". `max_inline` does not
  apply. A symlink inherits iflags; no ACL, no property; an LSM label can be stored on it.

## operation: setxattr and removexattr, layout and size [BTRFS-XATTR]

`btrfs_setxattr_trans` (xattr.c:223) -> `btrfs_setxattr` (xattr.c:71) -> `btrfs_insert_xattr_item` (dir-item.c:56).

- Names reaching it: `security.`, `trusted.`, `user.` (handlers xattr.c:458-486), `btrfs.` (property), ACL names. Others
  EOPNOTSUPP (VFS). Name <= 255 and value <= 65536 are VFS limits; `user.` on symlink or special file is refused by the VFS.
- Item key (ino, XATTR_ITEM 24, crc32c(~1, full name)). Record: location 17 zero bytes, transid, data_len, name_len, type 8,
  name, value. No NUL added; empty value data_len 0.
- **Size:** name_len + value_len > nodesize - 101 - 25 - 30 -> ENOSPC (ctree.h:499, xattr.c:82): 16228 at 16 KiB nodes,
  3940 at 4 KiB, 65380 at 64 KiB (arithmetic). A record at the limit fills a leaf alone.
- XATTR_CREATE on an existing name EEXIST; XATTR_REPLACE or remove of a missing one ENODATA.
- Each set or remove updates ctime, sequence and the inode's transid; the record's transid is that of its last write.
- Replace of a record alone in its item: resized in place (growth needs leaf free space, else ENOSPC). In a **shared** item:
  the old record is cut out and the new one appended at the **end** (order changes). Remove cuts one record; the item goes
  only with its last record (`btrfs_delete_one_dir_name`).
- Many names: one item per hash, spread over as many leaves as needed; no per-inode total limit in the driver.

## check: colliding attribute names, one item [BTRFS-XATTR]

- A new name whose hash item exists is appended to it (`insert_with_overflow`, dir-item.c:22): records packed in order of
  insertion, item size = sum of (30 + name_len + data_len).
- The combined item must still fit one leaf: otherwise the split returns EOVERFLOW and setxattr returns **ENOSPC**
  (xattr.c:71 body), although each record is within the limit.
- **Worked pair (user.*):** `user.ccaoacux` and `user.wcjifoae` (13 bytes each) both hash to 0xa21c0bc2 (2719747010);
  key (ino, 24, 2719747010). Checked with a table and a bitwise crc32c (seed 0xFFFFFFFE, no final xor, as `dir-item.h:52`).
  Set in that order with values `1` and `2`: one item of 2 * (30 + 13 + 1) = 88 bytes.

## operation: POSIX ACLs as stored [BTRFS-XATTR BTRFS-INODE]

`btrfs_set_acl` (acl.c:104) -> `__btrfs_set_acl` (acl.c:58); names `system.posix_acl_access`, `system.posix_acl_default`.

- Value = `posix_acl_to_xattr` (fs/posix_acl.c:838): u32 version 2, then 8-byte entries (u16 tag, u16 perm, u32 id);
  id 0xFFFFFFFF for every tag but USER (0x02) and GROUP (0x08); ids of the initial user namespace. The driver re-encodes:
  what userspace passed is not stored byte for byte.
- Access ACL equivalent to a mode (only owner, group, other): **not stored**, the mode is changed instead, an existing one
  removed (`posix_acl_update_mode`, fs/posix_acl.c:712; may clear setgid). Otherwise the mode's group bits show the mask.
- Default ACL: directories only (EINVAL elsewhere); stored even if minimal.
- chmod rewrites the access ACL (`posix_acl_chmod`, inode.c:5501 body).
- Creation in a directory with a default ACL (`posix_acl_create`, fs/posix_acl.c:640, called from inode.c:6542): umask not
  applied; mode masked by the ACL (`posix_acl_create_masq`, :459); access ACL stored only if it has named entries or a
  mask; a new directory also gets a copy of the default ACL. Symlinks get none. Order written: default, then access, then
  LSM (inode.c:407). Without a default ACL only the umask applies.
- Mounted `noacl` (super.c:447): no SB_POSIXACL, so no inheritance. Subvolume tops get none.

## operation: security and trusted names [BTRFS-XATTR]

- LSM label at creation: `btrfs_xattr_security_init` (xattr.c:528) -> `btrfs_initxattrs` (xattr.c:490) writes
  `security.` + name with the module's value bytes (same record format). Which names and whether a NUL is included depend
  on the LSM loaded: `unobserved`. Subvolume tops get none.
- `security.capability` and other `security.*` set by userspace are stored as given. A data write strips privileges through
  the VFS (`file_remove_privs`, file.c:1045 area), removing the capability attribute.
- `trusted.*`: same storage, VFS requires CAP_SYS_ADMIN to set.
