# squashfs-xattr-079-v1

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-XATTR-079: Same name under different prefixes (user.x, trusted.x, security.x) in one set [-xattrs-add].
A reader with the mistake takes every attribute for a user one: one name for three.
On this image `xattr-all-user` (silent zeros) of `wrongreaders.py` differs from Linux.
