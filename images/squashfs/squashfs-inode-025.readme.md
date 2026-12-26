# squashfs-inode-025

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 4 inodes, 1 fragment block.

SQUASHFS-INODE-025: squashfs-tools-ng directory inode nlink value (writer computed).
A reader with the mistake gives every folder two links, whatever is stored.
On this image `nlink-fixed` (other data) of `wrongreaders.py` differs from Linux.
