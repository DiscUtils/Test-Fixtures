# squashfs-symlink-006

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes.

SQUASHFS-SYMLINK-006: Symlink target exactly PAGE_SIZE (4096) bytes: largest the reader accepts.
A reader with the mistake takes 4095 bytes for the most: the link fails.
On this image `link-below-page` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
