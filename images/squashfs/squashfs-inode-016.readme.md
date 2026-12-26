# squashfs-inode-016

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

SQUASHFS-INODE-016: inode type disagrees with the directory entry's type (entry says dir, inode is file).
A reader with the mistake takes the entry's word for the object: a file is shown as a folder, or fails.
On this image `type-from-entry` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
