# squashfs-xattr-006

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-XATTR-006: entry type with a bit outside prefix mask and OOL (e.g. 0x200): reader ignores entry as unrecognised in list; get compares prefix = type&0xff (reader-only).
A reader with the mistake looks at the prefix alone: lists an attribute that the driver leaves out.
On this image `xattr-type-masked` (other data) of `wrongreaders.py` differs from Linux.
