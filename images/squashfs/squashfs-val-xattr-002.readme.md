# squashfs-val-xattr-002

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-VAL-XATTR-002: xattr name of 255 bytes (longest name the xattr API allows with its prefix).
A reader with the mistake takes the name's size for a signed byte: the list fails.
On this image `xattr-name-127` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
