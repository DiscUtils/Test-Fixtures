# squashfs-id-007

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 4 inodes, 1 fragment block, an export table.

SQUASHFS-ID-007: id table stored uncompressed (NOID set): metadata blocks carry bit 15 in the 2-byte header; the kernel follows the block header, not the flag.
A reader with the mistake goes by the flag for the inode table: the owners fail.
On this image `meta-raw-by-flag` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
