# squashfs-xattr-089

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-XATTR-089: xattr id entry size field 0 (reader-only): inode i_blocks wraps.
A reader with the mistake leaves the attributes out of st_blocks, where the driver's count wraps.
On this image `blocks-without-xattrs` (other data) of `wrongreaders.py` differs from Linux.
