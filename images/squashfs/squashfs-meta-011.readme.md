# squashfs-meta-011

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 3 inodes, an export table.

SQUASHFS-META-011: data block size word bit 24 set (uncompressed) vs clear (compressed), 24-bit size.
A reader with the mistake goes by the superblock's flag, or takes all blocks alike: the reads fail.
On this image `data-raw-by-flag` (refuses what Linux reads) and `data-always-raw` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
