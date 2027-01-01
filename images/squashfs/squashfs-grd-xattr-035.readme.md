# squashfs-grd-xattr-035

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 3 inodes, 1 fragment block, an export table, 2 attribute lists.

Break of SQUASHFS-GRD-XATTR-035 (an inode's xattr index is SQUASHFS_INVALID_XATTR or below xattr_ids): bytes raw:33179 0e00000000000000010000000f000000; set inode:/f xattr=4. The index is two above the last of the 2 ids; a planted entry in the padding, where entry 4 would be, names the list of /z (ref 14, 1 attribute, 15 bytes).
A reader with the mistake reads the planted entry past the xattr id table and shows user.other=seen, the attribute of /z, on /f.
On this image `carries-on-anywhere` (other data) of `wrongreaders.py` differs from Linux.
