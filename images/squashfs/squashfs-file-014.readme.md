# squashfs-file-014

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table.

SQUASHFS-FILE-014: Extended regular file with nlink 1, and with nlink above 1 (hard-linked file) [2 or more].
A reader with the mistake gives a file one link, whatever is stored.
On this image `nlink-fixed` (other data) and `extended-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
