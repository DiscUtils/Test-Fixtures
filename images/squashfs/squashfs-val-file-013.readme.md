# squashfs-val-file-013

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 3 inodes, an export table.

SQUASHFS-VAL-FILE-013: Basic regular file whose first block lies below 2^32 and whose further blocks lie behind it.
A reader with the mistake adds up the places of the blocks in 32 bits: from the second block on other bytes.
On this image `places-32` (other data) of `wrongreaders.py` differs from Linux.
