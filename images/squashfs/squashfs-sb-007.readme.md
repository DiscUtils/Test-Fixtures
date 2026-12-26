# squashfs-sb-007

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

SQUASHFS-SB-007: flags bit 0 (NOI, mask 1) set: inode table stored uncompressed (metadata blocks with the uncompressed bit).
A reader with the mistake takes every metadata block for compressed: refuses the volume.
On this image `meta-never-raw` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
