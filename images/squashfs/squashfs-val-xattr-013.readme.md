# squashfs-val-xattr-013

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-VAL-XATTR-013: xattr table stored with metadata blocks uncompressed (flag UNCOMPRESSED_XATTRS 0x100 set; bit 15 of block headers set).
A reader with the mistake goes by the flag for the inode table: the attributes fail.
On this image `xattr-raw-by-inodes` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
