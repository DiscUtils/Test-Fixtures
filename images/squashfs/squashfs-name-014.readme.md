# squashfs-name-014

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

SQUASHFS-NAME-014: Names of different lengths in one header: lookup's first-byte early exit (name[0] < dire->name[0]) ends the scan.
A reader with the mistake takes the size field for the length: names without their last byte.
On this image `name-size-as-is` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
