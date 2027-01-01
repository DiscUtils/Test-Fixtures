# squashfs-val-special-002

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-SPECIAL-002: rdev with minor above 255 (minor bits 8-19 stored in rdev bits 20-31).
A reader with the mistake reads 8 bits of the minor number: 8:44 for 8:300.
On this image `old-dev` (other data) of `wrongreaders.py` differs from Linux.
