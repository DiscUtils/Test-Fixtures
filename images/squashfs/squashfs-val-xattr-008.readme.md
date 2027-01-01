# squashfs-val-xattr-008

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 514 inodes, 1 fragment block, an export table, 513 attribute lists.

SQUASHFS-VAL-XATTR-008: xattr id table with xattr_ids = 513: spills into a second metadata block, two index entries.
A reader with the mistake looks for all lists in the first metadata block of the table: the last file fails.
On this image `xattr-ids-one-block` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
