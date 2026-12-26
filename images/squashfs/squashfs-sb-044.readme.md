# squashfs-sb-044

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-SB-044: Table order with xattr table present: id table next_table is the xattr table start (xattr content belongs to xattr).
A reader with the mistake wants the id table to end the volume: refuses it.
On this image `tables-to-end` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
