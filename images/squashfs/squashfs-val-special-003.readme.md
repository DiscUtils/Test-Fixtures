# squashfs-val-special-003

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-SPECIAL-003: rdev with major above 255 (major in rdev bits 8-19).
A reader with the mistake reads 8 bits of the major number: 44:5 for 300:5.
On this image `old-dev` (other data) of `wrongreaders.py` differs from Linux.
