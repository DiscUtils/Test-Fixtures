# squashfs-xattr-034

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-XATTR-034: id table header xattr_table_start: first byte of xattr value table, below the first index location; SQUASHFS-XATTR-041: layout order id table, then xattr value blocks, xattr id entries, xattr header + index (next_table = xattr_table bounds the id table).
A reader with the mistake of SQUASHFS-XATTR-034 wants the id table to end the volume: refuses it.
On this image `tables-to-end` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-XATTR-041 wants the id table to end the volume: refuses it.
On this image `tables-to-end` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
