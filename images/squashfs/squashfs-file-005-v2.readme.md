# squashfs-file-005-v2

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 2 fragment blocks, an export table.

SQUASHFS-FILE-005: Basic regular file of block_size-1 bytes: no full block, whole file is a tail in a fragment [plus a 2-byte file].
A reader with the mistake does not read the tail: the file is zeros.
On this image `tail-dropped` (silent zeros) of `wrongreaders.py` differs from Linux.
