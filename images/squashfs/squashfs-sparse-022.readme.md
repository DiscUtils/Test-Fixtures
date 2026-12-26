# squashfs-sparse-022

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, an export table.

SQUASHFS-SPARSE-022: Basic file inode (type 2) with a zero word in its block list.
A reader with the mistake knows holes in extended files only: the file fails.
On this image `hole-in-basic-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
