# squashfs-val-file-012

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 2 inodes, an export table.

SQUASHFS-VAL-FILE-012: Data block stored compressed (bit 24 clear) whose compressed size is exactly block_size, the largest accepted value.
A reader with the mistake refuses a compressed block that is no smaller than what it holds: the file fails.
On this image `expanded-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
