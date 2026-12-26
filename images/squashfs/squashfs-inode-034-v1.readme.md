# squashfs-inode-034-v1

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 2 inodes, 1 fragment block.

SQUASHFS-INODE-034: directory parent_inode of the root: mksquashfs stores the next free inode number, tools-ng stores 0.
Makes the root its own parent: another number for its ..; no reader is named: only the number that readdir gives beside a name changes, which stat does not repeat.
