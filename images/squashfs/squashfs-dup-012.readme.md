# squashfs-dup-012

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 4 inodes, an export table.

SQUASHFS-DUP-012: two identical files of exactly one block, no fragment: shared start_block, same block list.
A reader with the mistake looks for each file's blocks behind those of the file before: the second copy reads other bytes.
On this image `start-ignored` (other data) of `wrongreaders.py` differs from Linux.
