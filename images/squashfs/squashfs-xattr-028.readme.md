# squashfs-xattr-028

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-XATTR-028: xattr id entries xattr field reference with block part 0 and offset 0 (first list).
A reader with the mistake counts the lists from 1: the file fails.
On this image `xattr-ids-from-one` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
