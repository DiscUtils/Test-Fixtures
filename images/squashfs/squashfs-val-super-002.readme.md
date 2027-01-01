# squashfs-val-super-002

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 1 inodes, an export table.

SQUASHFS-VAL-SUPER-002: inode count 1: only the root directory (an image of an empty tree).
A reader with the mistake reads a header from an empty root too: an error for a volume that holds nothing.
On this image `header-at-least` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
