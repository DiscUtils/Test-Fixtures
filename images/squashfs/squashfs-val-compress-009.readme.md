# squashfs-val-compress-009

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, lz4, 4096-byte blocks, 2 inodes.

SQUASHFS-VAL-COMPRESS-009: short last data block stored as compressed (bit 24 clear) with a stored size larger than its content (tools-ng lz4).
A reader with the mistake refuses a compressed block that is no smaller than what it holds: the file fails.
On this image `expanded-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
