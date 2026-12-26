# squashfs-sb-008

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 6 inodes, 1 fragment block, an export table.

SQUASHFS-SB-008: flags bit 1 (NOD, mask 2) set: data blocks stored uncompressed.
A reader with the mistake decompresses blocks that are stored as they are: the reads fail.
On this image `data-never-raw` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
