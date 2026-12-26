# squashfs-sb-032

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, lz4, 131072-byte blocks, 4 inodes.

SQUASHFS-SB-032: inode_table_start = 96 + compressor options block (COMP_OPT set; 2-byte header + options).
A reader with the mistake expects data or a table right behind the superblock: refuses the options block.
On this image `options-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
