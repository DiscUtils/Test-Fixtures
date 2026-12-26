# squashfs-inode-017

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 7 inodes, 1 fragment block, an export table.

SQUASHFS-INODE-017: every basic type used in one image (types 1 to 7, one inode each).
A reader with the mistake knows files, folders and links only: the other nodes fail.
On this image `special-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
