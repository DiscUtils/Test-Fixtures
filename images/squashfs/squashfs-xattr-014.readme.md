# squashfs-xattr-014

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-XATTR-014: xattr value of 129 bytes: out of line in squashfs-tools (value > inline max), entry type has OOL bit and holds an 8-byte reference.
A reader with the mistake takes the reference for the value: 8 bytes for 129.
On this image `xattr-ool-ignored` (other data) of `wrongreaders.py` differs from Linux.
