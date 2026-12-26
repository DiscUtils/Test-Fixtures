# squashfs-file-019

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 4 inodes, 3 fragment blocks, an export table.

SQUASHFS-FILE-019: Regular file whose fragment index is the last fragment table entry (fragments-1).
A reader with the mistake does not read the tail: the file ends in zeros.
On this image `tail-dropped` (silent zeros) of `wrongreaders.py` differs from Linux.
