# squashfs-val-xattr-017

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-VAL-XATTR-017: OOL entry whose vsize is not 8 (squashfs-tools reader refuses; kernel reads 8 bytes regardless; reader-only).
A reader with the mistake wants the size 8 in front of a reference: the value fails.
On this image `xattr-reference-size` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
