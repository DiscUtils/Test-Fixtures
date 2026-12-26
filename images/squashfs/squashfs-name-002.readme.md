# squashfs-name-002

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 4 inodes, 1 fragment block, an export table.

SQUASHFS-NAME-002: Entry name of typical length (8 to 30 ASCII bytes) [16].
A reader with the mistake takes the size field for the length: names without their last byte.
On this image `name-size-as-is` (other data) of `wrongreaders.py` differs from Linux.
