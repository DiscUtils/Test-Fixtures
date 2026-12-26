# squashfs-dup-022

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 5 inodes, 2 fragment blocks.

SQUASHFS-DUP-022: One stored block used both as a fragment block and as another file's data block (libsquashfs deduplicates a data block against a fragment block).
A reader with the mistake looks for each file's blocks behind those of the file before: other bytes.
On this image `tail-dropped` (silent zeros) of `wrongreaders.py` differs from Linux.
