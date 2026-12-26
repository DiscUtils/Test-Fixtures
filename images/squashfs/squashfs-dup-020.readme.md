# squashfs-dup-020

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 4 inodes, an export table.

SQUASHFS-DUP-020: two files of different length share start_block and an identical block list, the short last block of both being a hole.
A reader with the mistake looks for each file's blocks behind those of the file before: other bytes.
On this image `start-ignored` (other data) of `wrongreaders.py` differs from Linux.
