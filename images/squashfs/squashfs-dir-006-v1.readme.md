# squashfs-dir-006-v1

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 4 inodes, 1 fragment block.

SQUASHFS-DIR-006: Directory inode parent_inode values: root's child (parent = root inode number), deep child, and the root itself (its parent_inode field as written by each writer).
Makes the root its own parent: another number for its ..; no reader is named: only the number that readdir gives beside a name changes, which stat does not repeat.
