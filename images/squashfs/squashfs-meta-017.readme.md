# squashfs-meta-017

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, an export table.

SQUASHFS-META-017: inode table uncompressed but directory table compressed (flag covers the inode table only); and the reverse mix in one image [directory raw, inode compressed].
A reader with the mistake takes one flag for both tables: one of them fails.
On this image `meta-raw-by-flag` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
