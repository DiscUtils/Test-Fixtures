# squashfs-dir-003

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

SQUASHFS-DIR-003: Basic directory inode whose listing starts at a non-zero offset inside a directory metadata block (offset field 1..8191), start_block 0.
A reader with the mistake reads from the start of the metadata block: another folder's entries.
On this image `dir-offset-ignored` (other data) of `wrongreaders.py` differs from Linux.
