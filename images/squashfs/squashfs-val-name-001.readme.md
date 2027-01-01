# squashfs-val-name-001

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-NAME-001: Entry name of length 1 (size field 0).
A reader with the mistake takes the size field for the length: an empty name for one of 1 byte.
On this image `name-size-as-is` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
