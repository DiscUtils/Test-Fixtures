# squashfs-sb-056

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, an export table, 1 attribute list.

SQUASHFS-SB-056: Xattr table present with export table present and fragments = 0: the id table is bounded by xattr_table_start, the export table by id_table[0], the directory table by the export table's first block.
A reader with the mistake wants the id table to end the volume: refuses it.
On this image `tables-to-end` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
