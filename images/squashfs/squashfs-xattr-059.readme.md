# squashfs-xattr-059

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 8 inodes, 1 fragment block, 7 attribute lists.

SQUASHFS-XATTR-059: xattrs on inodes of every extended type in one image (dir, file, symlink, dev, ipc) sharing the id table.
A reader with the mistake gives no attributes.
On this image `xattr-none` (silent zeros) of `wrongreaders.py` differs from Linux.
