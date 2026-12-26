# squashfs-name-015

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 41 inodes, an export table.

SQUASHFS-NAME-015: Directory of 256-byte names (about 264 bytes per entry): headers and metadata-block splits after few entries.
A reader with the mistake takes 255 bytes for the most: the folder is empty.
On this image `name-255` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
