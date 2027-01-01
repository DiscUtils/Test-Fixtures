# squashfs-val-xattr-018

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-VAL-XATTR-018: Set with the same name twice (duplicate keys; getxattr returns the first).
A reader with the mistake gives the last of two values of one name, where the driver gives the first.
On this image `xattr-last-wins` (other data) of `wrongreaders.py` differs from Linux.
