# squashfs-val-xattr-009

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 101 inodes, 1 fragment block, an export table, 100 attribute lists.

SQUASHFS-VAL-XATTR-009: xattr id entries with reference block part nonzero (lists in later metadata blocks of the xattr table).
A reader with the mistake looks for every list in the first metadata block: another file's attributes.
On this image `xattr-block-ignored` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
