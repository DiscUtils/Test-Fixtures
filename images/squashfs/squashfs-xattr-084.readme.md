# squashfs-xattr-084

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, 1 attribute list.

SQUASHFS-XATTR-084: One user xattr whose value is exactly 65535 bytes on one inode, stored out of line by the squashfs-tools writers.
A reader with the mistake takes the value's size for a signed 16-bit number: the value fails.
On this image `xattr-value-signed` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
