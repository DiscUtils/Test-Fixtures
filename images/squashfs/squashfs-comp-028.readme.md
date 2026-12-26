# squashfs-comp-028

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 4 inodes, an export table.

SQUASHFS-COMP-028: COMP_OPT set with an options block while NOI (bit 0) is also set: the options block is always a raw metadata block (header bit 15 set) at byte 96, independent of the NOI flag; inode_table_start = 96 + 2 + options length.
A reader with the mistake expects data or a table right behind the superblock: refuses the options block.
On this image `options-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
