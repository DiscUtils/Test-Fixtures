# squashfs-sb-009

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

SQUASHFS-SB-009: flags bit 3 (NOF, mask 8) set: fragment blocks stored uncompressed.
A reader with the mistake decompresses a fragment block that is stored as it is: the reads fail.
On this image `data-never-raw` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
