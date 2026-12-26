# squashfs-id-014

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 3 inodes, 1 fragment block.

SQUASHFS-ID-014: Inode uid index at the last valid index (no_ids - 1): the root inode uses the last table entry.
A reader with the mistake takes the index for the id: a small number for the root's owner.
On this image `ids-direct` (other data) of `wrongreaders.py` differs from Linux.
