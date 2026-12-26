# squashfs-frag-025

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 2 inodes, 1 fragment block, an export table.

SQUASHFS-FRAG-025: extended regular file (lreg inode) with fragment index and offset.
A reader with the mistake knows the basic types only: the file fails.
On this image `extended-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
