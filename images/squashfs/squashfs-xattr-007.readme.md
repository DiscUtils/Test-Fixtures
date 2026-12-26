# squashfs-xattr-007

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-XATTR-007: several xattrs on one inode with mixed prefixes user, trusted, security in one list.
A reader with the mistake takes every attribute for a user one.
On this image `xattr-all-user` (other data) of `wrongreaders.py` differs from Linux.
