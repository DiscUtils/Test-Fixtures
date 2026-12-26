# squashfs-meta-022

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 2 inodes, an export table.

SQUASHFS-META-022: Compression-options block: a 2-byte metadata header 0x8000|size then the options, directly after the superblock at byte 96, from a compressor with non-default options; superblock flag 0x400 set.
A reader with the mistake expects data or a table right behind the superblock: refuses the options block.
On this image `options-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
