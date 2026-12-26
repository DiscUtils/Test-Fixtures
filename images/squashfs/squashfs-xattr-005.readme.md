# squashfs-xattr-005

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-XATTR-005: entry type with prefix id 255 (maximum of the prefix mask), no handler (reader-only).
A reader with the mistake takes an unknown prefix for an error: the file's other attributes are lost too.
On this image `xattr-unknown-error` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
