# squashfs-file-004

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table.

SQUASHFS-FILE-004: Basic regular file of block_size+1 bytes: one full block plus a one-byte tail in a fragment.
A reader with the mistake does not read the tail: the last byte is 0.
On this image `tail-dropped` (silent zeros) of `wrongreaders.py` differs from Linux.
