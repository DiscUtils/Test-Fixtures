# squashfs-val-xattr-011

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-VAL-XATTR-011: id table header unused field: nonzero value (reader ignores it).
A reader with the mistake takes the unused word for damage: refuses the volume.
On this image `xattr-unused-checked` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
