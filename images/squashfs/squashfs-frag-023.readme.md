# squashfs-frag-023

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 4 inodes, 3 fragment blocks, an export table.

SQUASHFS-FRAG-023: file whose tail end is in a fragment: inode fragment index N, offset 0 (first tail in the block).
A reader with the mistake does not read the tail: the file is zeros.
On this image `tail-dropped` (silent zeros) of `wrongreaders.py` differs from Linux.
