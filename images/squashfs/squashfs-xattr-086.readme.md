# squashfs-xattr-086

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 302 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-XATTR-086: extended directory inode (type 8) with i_count > 0 (directory index entries follow) and a valid xattr index: the xattr field (before the index entries) is read from the same fixed area as the index count; both present in one inode.
A reader with the mistake gives no attributes to a folder with an index.
On this image `xattr-none` (silent zeros) of `wrongreaders.py` differs from Linux.
