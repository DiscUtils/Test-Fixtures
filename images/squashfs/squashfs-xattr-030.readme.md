# squashfs-xattr-030

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-XATTR-030: xattr id entry size field: total uncompressed bytes of the list (names+values) used for inode i_blocks.
A reader with the mistake leaves the attributes out of st_blocks.
On this image `blocks-without-xattrs` (other data) of `wrongreaders.py` differs from Linux.
