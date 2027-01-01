# squashfs-val-name-003

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, an export table.

SQUASHFS-VAL-NAME-003: Entry name of 256 bytes (size field 255, SQUASHFS_NAME_LEN): the squashfs reader lists and looks up the name, which is longer than the 255 bytes a Linux source file system holds (a writer makes it via pseudo definitions, tar input or a 257-byte name truncated to 256).
A reader with the mistake takes 255 bytes for the most: the listing breaks off at the name.
On this image `name-255` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
