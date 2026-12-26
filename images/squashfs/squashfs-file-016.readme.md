# squashfs-file-016

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table.

SQUASHFS-FILE-016: Basic regular file with fragment offset 0 and a valid fragment index (tail at the start of the fragment block).
A reader with the mistake does not read the tail: the file ends in zeros.
On this image `tail-dropped` (silent zeros) of `wrongreaders.py` differs from Linux.
