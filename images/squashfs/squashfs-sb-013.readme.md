# squashfs-sb-013

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-SB-013: flags bit 8 (NOX, mask 0x0100) set: xattr data and xattr id table stored uncompressed.
A reader with the mistake goes by the flag for the inode table: the attributes fail.
On this image `meta-raw-by-flag` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
