# squashfs-export-010

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-EXPORT-010: all optional tables present together (fragment, export, id, xattr): next_table chain order.
A reader with the mistake wants the id table to end the volume, attributes or not: refuses it.
On this image `tables-to-end` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
