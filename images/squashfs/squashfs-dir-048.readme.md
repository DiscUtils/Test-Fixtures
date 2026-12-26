# squashfs-dir-048

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

SQUASHFS-DIR-048: One directory inode named by two directory entries, no cycle (reader-only).
A reader with the mistake does not walk an inode it has walked, as a guard against a tree that goes round: one of the two folders is empty.
On this image `folder-once` (other data) of `wrongreaders.py` differs from Linux.
