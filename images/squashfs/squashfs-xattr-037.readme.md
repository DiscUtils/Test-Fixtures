# squashfs-xattr-037

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table, 2 attribute lists.

SQUASHFS-XATTR-037: xattr table where some metadata blocks are compressed and some stored uncompressed (incompressible) in the same table.
A reader with the mistake goes by the flag for the inode table: some of the attributes fail.
On this image `xattr-raw-by-inodes` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
