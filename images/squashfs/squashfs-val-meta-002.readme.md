# squashfs-val-meta-002

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 601 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-META-002: uncompressed metadata block of exactly 8192 bytes: header 0xA000.
A reader with the mistake takes a stored size of 8192 for too much: what lies in the block fails.
On this image `meta-below-8192` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
