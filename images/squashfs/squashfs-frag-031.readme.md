# squashfs-frag-031

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 4 inodes, 1 fragment block, an export table.

SQUASHFS-FRAG-031: last partial fragment block flushed at the end of the image.
A reader with the mistake does not read the tail: the file ends in zeros.
On this image `tail-dropped` (silent zeros) of `wrongreaders.py` differs from Linux.
