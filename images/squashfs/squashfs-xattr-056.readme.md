# squashfs-xattr-056

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 3 inodes, 1 fragment block, 1 attribute list.

SQUASHFS-XATTR-056: image with xattr table where some inodes have xattrs and others have index 0xFFFFFFFF.
A reader with the mistake takes 0xFFFFFFFF for an index: the files without attributes fail.
On this image `xattr-none-is-index` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
