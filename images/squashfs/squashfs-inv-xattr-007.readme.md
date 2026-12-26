# squashfs-inv-xattr-007

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 3 inodes, 1 fragment block, an export table, 2 attribute lists.

Break of SQUASHFS-INV-XATTR-007 (An inode's xattr index is either SQUASHFS_INVALID_XATTR (no xattrs) or below xattr_ids): bytes raw:33171 00000100000010000000; set inode:/f xattr=3. the index is one above the count; what pads the image completes the entry.
A reader with the mistake reads on behind the table of lists: f has the first list of the volume, another file's.
On this image `carries-on-anywhere` (other data) of `wrongreaders.py` differs from Linux.
