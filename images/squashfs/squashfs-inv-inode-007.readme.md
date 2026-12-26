# squashfs-inv-inode-007

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 4 inodes, an export table.

Break of SQUASHFS-INV-INODE-007 (A symlink inode's symlink_size is at most 4096 (the symlink target length bound)): set inode:/a symlink_size=4097.
A reader with the mistake gives a target of more than 4096 bytes: its own and the inodes behind it.
On this image `link-any-length` (other data) of `wrongreaders.py` differs from Linux.
