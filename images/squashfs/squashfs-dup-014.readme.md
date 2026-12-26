# squashfs-dup-014

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, an export table.

SQUASHFS-DUP-014: identical sparse files: extended inodes share start_block and a block list with zero words.
A reader with the mistake takes a block of no bytes for an error: both files fail.
On this image `hole-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
