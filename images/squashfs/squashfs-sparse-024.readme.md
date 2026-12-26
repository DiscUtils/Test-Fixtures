# squashfs-sparse-024

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table.

SQUASHFS-SPARSE-024: reader-only: all full blocks sparse, fragment tail valid.
A reader with the mistake does not read the tail: nothing of the file's data is left.
On this image `tail-dropped` (silent zeros) of `wrongreaders.py` differs from Linux.
