# squashfs-val-xattr-005

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-VAL-XATTR-005: xattr binary value containing NUL and high bytes.
A reader with the mistake ends the value at its first 0 byte.
On this image `xattr-value-text` (other data) of `wrongreaders.py` differs from Linux.
