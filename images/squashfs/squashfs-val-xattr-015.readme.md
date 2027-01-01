# squashfs-val-xattr-015

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-XATTR-015: inode with an xattr index set but the image has no xattr id table (flag NO_XATTRS): reader ignores the index.
A reader with the mistake wants a table for an index: the file fails.
On this image `xattr-table-wanted` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
