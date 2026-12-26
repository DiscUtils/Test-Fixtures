# squashfs-dev-009

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-DEV-009: extended block device inode (type 11) with xattr index.
A reader with the mistake knows the basic types only: the device fails, or loses its attribute.
On this image `extended-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
