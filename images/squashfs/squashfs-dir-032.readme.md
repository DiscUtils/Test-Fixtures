# squashfs-dir-032

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 516 inodes, 1 fragment block, an export table.

SQUASHFS-DIR-032: Directory with exactly 256 entries and with 257 entries: basic versus extended inode threshold (mksquashfs ldir at 257 entries; libsquashfs extended from 256, DIR_INDEX_THRESHOLD).
A reader with the mistake knows the basic types only: the folder of 257 names fails.
On this image `extended-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
