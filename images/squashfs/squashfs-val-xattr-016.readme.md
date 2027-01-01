# squashfs-val-xattr-016

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-VAL-XATTR-016: Entry name with non-ASCII or binary bytes (not null terminated, no charset check).
A reader with the mistake takes the name for UTF-8: other characters for its bytes.
On this image `xattr-name-latin-1` (other data) of `wrongreaders.py` differs from Linux.
