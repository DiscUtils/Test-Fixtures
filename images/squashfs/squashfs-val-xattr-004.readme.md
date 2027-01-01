# squashfs-val-xattr-004

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-VAL-XATTR-004: xattr value of 65536 bytes (the Linux xattr API cap) or larger: the on-disk vsize is a u32 and the writer's XATTR_TARGET_MAX does not cap it.
A reader with the mistake keeps 16 bits of the value's size: an empty value.
On this image `xattr-value-16` (other data) of `wrongreaders.py` differs from Linux.
