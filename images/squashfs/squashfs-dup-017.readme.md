# squashfs-dup-017

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes.

SQUASHFS-DUP-017: gensquashfs with SQFS_BLK_DONT_DEDUPLICATE: identical files stored twice.
A reader with the mistake decompresses a block that is stored as it is: the read fails.
On this image `data-never-raw` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
