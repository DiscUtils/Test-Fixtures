# squashfs-xattr-096

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 2 inodes, 1 fragment block, 1 attribute list.

SQUASHFS-XATTR-096: xattr id entry that no inode refers to: xattr_ids is 1 and every inode has no xattr index or 0xFFFFFFFF.
A reader with the mistake gives the list that no object has to the root.
On this image `xattr-none-is-index` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
