# squashfs-dir-007

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

SQUASHFS-DIR-007: Directory inode nlink values: 2 (empty), entries+2, and larger when subdirectories or hard links exist; the kernel takes nlink as given.
A reader with the mistake gives every folder two links, whatever is stored.
On this image `nlink-fixed` (other data) of `wrongreaders.py` differs from Linux.
