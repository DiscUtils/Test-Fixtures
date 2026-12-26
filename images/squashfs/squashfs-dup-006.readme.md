# squashfs-dup-006

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 5 inodes, an export table.

SQUASHFS-DUP-006: Three or more files sharing the same blocks, one inode each.
A reader with the mistake looks for each file's blocks behind those of the file before: the later copies read other bytes.
On this image `start-ignored` (other data) of `wrongreaders.py` differs from Linux.
