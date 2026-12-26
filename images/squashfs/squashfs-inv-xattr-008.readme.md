# squashfs-inv-xattr-008

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table, 1 attribute list.

Break of SQUASHFS-INV-XATTR-008 (Every xattr metadata block except the last holds exactly SQUASHFS_METADATA_SIZE bytes uncompressed): set meta:kv:0 header=0x9fff.
A reader with the mistake goes to the block's real end, one byte on: the value lacks a byte.
On this image `raw-blocks-are-full` (other data) of `wrongreaders.py` differs from Linux.
