# squashfs-id-019

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 1 inodes, an export table.

SQUASHFS-ID-019: Id table holding ids that no inode uses (left by a mksquashfs append with new root owners): inodes 1, no_ids 4, the root uses entries 2 and 3.
A reader with the mistake takes the index for the id: 2 and 3 for the root's owner and group.
On this image `ids-direct` (other data) of `wrongreaders.py` differs from Linux.
