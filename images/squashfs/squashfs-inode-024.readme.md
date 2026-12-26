# squashfs-inode-024

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 3 inodes, 1 fragment block.

SQUASHFS-INODE-024: squashfs-tools-ng file inode: basic when link_count 1, extended when hard-linked.
A reader with the mistake knows the basic types only: the linked file fails.
On this image `extended-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
