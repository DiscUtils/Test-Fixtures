# squashfs-val-xattr-019

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-VAL-XATTR-019: Two names with the same prefix and different lengths sharing leading bytes (getxattr matches length then bytes).
A reader with the mistake finds an attribute by the beginning of its name: one value for two names.
On this image `xattr-prefix-match` (other data) of `wrongreaders.py` differs from Linux.
