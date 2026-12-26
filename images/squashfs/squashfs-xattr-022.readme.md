# squashfs-xattr-022

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 3 inodes, 1 fragment block, 2 attribute lists.

SQUASHFS-XATTR-022: squashfs-tools-ng writer: value out of line per its own rule in xattr_writer_flush (OOL flag on entry type).
A reader with the mistake takes the reference for the value: 8 bytes of it.
On this image `xattr-ool-ignored` (other data) of `wrongreaders.py` differs from Linux.
