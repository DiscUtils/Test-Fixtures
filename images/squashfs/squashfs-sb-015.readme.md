# squashfs-sb-015

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, lz4, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

SQUASHFS-SB-015: flags bit 10 (COMP_OPT, mask 0x0400) set: a compressor options block follows the superblock at byte 96.
A reader with the mistake expects data or a table right behind the superblock: refuses the options block.
On this image `options-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
