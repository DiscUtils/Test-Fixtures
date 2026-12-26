# squashfs-symlink-014

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, an export table.

SQUASHFS-SYMLINK-014: symlink inode nlink 0 (reader-only; the kernel set_nlink(0)).
A reader with the mistake gives a link one name where 0 is stored.
On this image `nlink-at-least-one` (other data) of `wrongreaders.py` differs from Linux.
