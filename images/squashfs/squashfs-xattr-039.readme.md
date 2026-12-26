# squashfs-xattr-039

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-XATTR-039: superblock xattr_id_table_start valid, NO_XATTRS flag clear: xattrs present.
A reader with the mistake gives no attributes.
On this image `xattr-none` (silent zeros) of `wrongreaders.py` differs from Linux.
