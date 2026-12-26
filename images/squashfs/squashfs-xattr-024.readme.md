# squashfs-xattr-024

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 4 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-XATTR-024: xattr id table with exactly one id entry (xattr_ids = 1): one index entry, one metadata block.
A reader with the mistake counts the lists from 1: the file fails.
On this image `xattr-ids-from-one` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
