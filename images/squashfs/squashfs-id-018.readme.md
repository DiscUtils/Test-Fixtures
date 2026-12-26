# squashfs-id-018

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

SQUASHFS-ID-018: -noI alone: id blocks stored raw while superblock bit 11 (NOID) stays clear.
A reader with the mistake takes every block of the id table for compressed: no owner can be read.
On this image `id-never-raw` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
