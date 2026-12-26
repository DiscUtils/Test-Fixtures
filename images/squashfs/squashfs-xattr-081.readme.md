# squashfs-xattr-081

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 4 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-XATTR-081: -xattrs-add (or a pseudo/action xattr) adding user. to a symlink or device: mksquashfs drops it for those types.
A reader with the mistake gives no attributes to the file beside it.
On this image `xattr-none` (silent zeros) of `wrongreaders.py` differs from Linux.
