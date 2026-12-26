# squashfs-dup-010

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes.

SQUASHFS-DUP-010: Files with identical content, one stored compressed and one uncompressed (block words differ, no sharing).
A reader with the mistake goes by the superblock's flag, which says compressed: the raw copy fails.
On this image `data-raw-by-flag` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
