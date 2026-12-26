# squashfs-xattr-042

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-XATTR-042: extended directory (LDIR) with xattr index: valid index 0.
A reader with the mistake counts the lists from 1: the folder fails.
On this image `xattr-ids-from-one` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
