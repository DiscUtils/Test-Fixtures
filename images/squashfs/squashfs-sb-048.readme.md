# squashfs-sb-048

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 5 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-SB-048: Image from the squashfs-tools-ng writer with fragments, export, id and xattr tables: tables follow in the order data, inode, directory, fragment, export, id, xattr.
A reader with the mistake wants the id table to end the volume: refuses it.
On this image `tables-to-end` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
