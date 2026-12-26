# squashfs-sparse-018

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 4096-byte blocks, 2 inodes.

SQUASHFS-SPARSE-018: gensquashfs / tar2sqfs sparse file: library detects zero blocks, extended inode with accumulated sparse.
A reader with the mistake leaves the sparse bytes out of the size: the file is short.
On this image `sparse-taken` (other data) of `wrongreaders.py` differs from Linux.
