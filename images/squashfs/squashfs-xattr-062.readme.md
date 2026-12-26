# squashfs-xattr-062

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-XATTR-062: Id-table metadata blocks compressed versus stored uncompressed (block header bit 15), independent of the kv blocks [stored uncompressed].
A reader with the mistake takes every block of the table of lists for compressed: no attributes, or an error.
On this image `xattr-never-raw` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
