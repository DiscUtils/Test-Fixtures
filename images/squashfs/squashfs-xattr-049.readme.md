# squashfs-xattr-049

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-XATTR-049: extended symlink (LSYMLINK) with xattr index, 4 bytes after target path: SQUASHFS_INVALID_XATTR 0xFFFFFFFF (no xattrs).
A reader with the mistake takes 0xFFFFFFFF for an index: the link fails.
On this image `xattr-none-is-index` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
