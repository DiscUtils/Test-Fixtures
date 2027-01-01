# squashfs-grd-inode-018

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 4 inodes, 1 fragment block, an export table.

Break of SQUASHFS-GRD-INODE-018 (A symlink inode's target (symlink_size bytes after the header) lies inside the inode table and is readable): set inode:/a symlink_size=4096.
A reader with the mistake gives what there is up to the first 0: the target and a byte of the next inode.
On this image `short-reads-fine` (other data) of `wrongreaders.py` differs from Linux.
