# squashfs-sparse-004

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 2 inodes, an export table.

SQUASHFS-SPARSE-004: Extended regular file with sparse larger than file_size or inconsistent with the block list (reader-only; only st_blocks changes).
A reader with the mistake leaves the sparse bytes out of the size: the file is empty.
On this image `sparse-taken` (other data) of `wrongreaders.py` differs from Linux.
