# squashfs-dup-016

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 4 inodes.

SQUASHFS-DUP-016: gensquashfs / tar2sqfs dedup of identical files by block hash (DONT_DEDUPLICATE off).
A reader with the mistake looks for each file's blocks behind those of the file before: the second copy reads other bytes.
On this image `start-ignored` (other data) of `wrongreaders.py` differs from Linux.
