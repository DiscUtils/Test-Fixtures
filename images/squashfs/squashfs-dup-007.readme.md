# squashfs-dup-007

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 4 inodes, an export table, 1 attribute list.

SQUASHFS-DUP-007: Duplicate pair where one inode is basic and the other extended, blocks shared.
A reader with the mistake knows the basic types only: one of the two files fails.
On this image `extended-refused` (refuses what Linux reads) and `start-ignored` (other data) of `wrongreaders.py` differs from Linux.
