# squashfs-val-file-008

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, an export table.

SQUASHFS-VAL-FILE-008: Basic regular file with start_block just below 2^32 (largest 32-bit data offset).
A reader with the mistake takes the place for a signed number: the file fails.
On this image `start-signed` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
