# squashfs-file-015

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, an export table, 1 attribute list.

SQUASHFS-FILE-015: Extended regular file with xattr index 0xFFFFFFFF (none), and with a valid index (index field only; table belongs to xattr).
A reader with the mistake takes 0xFFFFFFFF for an index: the file fails.
On this image `xattr-none-is-index` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
