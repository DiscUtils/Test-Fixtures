# squashfs-dup-002

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

SQUASHFS-DUP-002: Two identical files smaller than a block (tail only): both inodes share one fragment index and offset.
A reader with the mistake looks for each tail behind the tail before: the second copy reads other bytes.
On this image `tails-in-order` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
