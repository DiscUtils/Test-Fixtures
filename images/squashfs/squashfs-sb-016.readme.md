# squashfs-sb-016

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

SQUASHFS-SB-016: flags bit 11 (NOID, mask 0x0800) set: the id table is stored uncompressed (-noId without -noI).
A reader with the mistake goes by the flag for the inode table: the owners fail.
On this image `meta-raw-by-flag` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
