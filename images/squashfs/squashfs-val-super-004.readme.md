# squashfs-val-super-004

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, an export table.

SQUASHFS-VAL-SUPER-004: bytes_used equal to the file size exactly (no padding).
A reader with the mistake wants the disk to be longer than bytes_used, or reads it by pages of 4096 bytes: refuses the volume.
On this image `used-below-size` (refuses what Linux reads) and `whole-pages` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
