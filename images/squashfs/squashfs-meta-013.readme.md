# squashfs-meta-013

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 401 inodes, 1 fragment block, an export table.

SQUASHFS-META-013: metadata block with uncompressed length exactly 8192 (full block, the maximum).
A reader with the mistake takes 8192 bytes for one too many: the full block fails.
On this image `meta-below-8192` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
