# squashfs-file-036

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block.

SQUASHFS-FILE-036: Basic file inode written by gensquashfs or tar2sqfs: block list of the full blocks, tail in a fragment, blocks_start of the first block.
A reader with the mistake does not read the tail: the file ends in zeros.
On this image `tail-dropped` (silent zeros) of `wrongreaders.py` differs from Linux.
