# squashfs-val-xattr-014

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-VAL-XATTR-014: superblock NO_XATTRS flag set although a valid xattr table exists (reader ignores flag).
A reader with the mistake goes by the flag: gives no attributes.
On this image `xattrs-by-flag` (silent zeros) of `wrongreaders.py` differs from Linux.
