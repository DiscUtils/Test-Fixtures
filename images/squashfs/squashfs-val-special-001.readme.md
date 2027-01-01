# squashfs-val-special-001

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-SPECIAL-001: rdev 0 (device 0:0).
A reader with the mistake takes device 0:0 for damage: the node fails.
On this image `zero-dev-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
