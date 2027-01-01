# squashfs-val-inode-005

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 4 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-INODE-005: basic directory inode (type 1) nlink typical (2 + subdirs).
A reader with the mistake gives every folder two links, whatever is stored.
On this image `nlink-fixed` (other data) of `wrongreaders.py` differs from Linux.
