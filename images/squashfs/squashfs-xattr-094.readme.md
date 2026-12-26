# squashfs-xattr-094

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-XATTR-094: xattr set whose names alone exceed 64 KiB: all values inline, stored list over XATTR_TARGET_MAX and name list over the listxattr cap.
No reader is named, and one that refuses it or leaves it out does what Linux does.
