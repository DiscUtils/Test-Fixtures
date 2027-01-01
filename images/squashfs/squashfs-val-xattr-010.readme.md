# squashfs-val-xattr-010

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-VAL-XATTR-010: xattr id entry with count = 0 (id referring to an empty list) (reader-only).
A reader with the mistake takes an empty list for damage: the file fails.
On this image `xattr-count-wanted` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
