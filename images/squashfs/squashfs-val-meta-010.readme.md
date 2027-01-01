# squashfs-val-meta-010

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 257 inodes.

SQUASHFS-VAL-META-010: Inode table stored as metadata blocks of 4096, 4096 and 32 bytes: a block that is not the last holds fewer than 8192 bytes.
A reader with the mistake takes every inner metadata block to hold 8192 bytes: the root is not found.
On this image `inner-blocks-full` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
