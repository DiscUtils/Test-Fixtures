# squashfs-name-011

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 66 inodes, 1 fragment block, an export table.

SQUASHFS-NAME-011: Index names and first run names of lengths 1 and 255 within one extended directory.
A reader with the mistake takes the size for a signed byte: the listing breaks off at a long name.
On this image `name-127` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
