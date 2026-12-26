# squashfs-xattr-001

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-XATTR-001: one xattr with user. prefix: entry type 0, inline value.
A reader with the mistake takes the name to be stored whole: loses the prefix.
On this image `xattr-no-prefix` (other data) of `wrongreaders.py` differs from Linux.
