# squashfs-sb-054

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 4 inodes, 1 attribute list.

SQUASHFS-SB-054: xattr table present but export and fragment tables absent: id table bounded by xattr_table_start, export/fragment skipped, fragment_table_start and lookup_table_start both -1 in one superblock.
A reader with the mistake wants the id table to end the volume: refuses it.
On this image `tables-to-end` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
