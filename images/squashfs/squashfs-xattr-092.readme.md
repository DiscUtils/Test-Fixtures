# squashfs-xattr-092

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 5 inodes, 1 attribute list.

SQUASHFS-XATTR-092: user. xattr entry stored on an inode that is neither a regular file nor a directory (symlink, device, fifo, socket).
No reader is named, and one that refuses it or leaves it out does what Linux does.
