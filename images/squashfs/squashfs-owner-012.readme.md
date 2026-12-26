# squashfs-owner-012

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 9 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-OWNER-012: extended inodes (types 8-14: ldir, lreg, lsymlink, lblkdev, lchrdev, lfifo, lsocket) each with non-zero uid and guid indices (uid index 1, guid index 2 of a three-entry id table): the common 16-byte header is read by squashfs_new_inode before the type-specific extended struct, so the id table is read for extended types as for basic ones.
A reader with the mistake takes the index for the id: 1 and 2 for owner and group.
On this image `ids-direct` (other data) of `wrongreaders.py` differs from Linux.
