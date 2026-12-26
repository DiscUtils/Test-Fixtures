# squashfs-export-012

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, an export table.

SQUASHFS-EXPORT-012: Export table with an unused inode number (empty action, orphaned inode): that entry stays zero.
A reader with the mistake counts the entries from 0: each handle opens the next inode.
On this image `export-from-zero` (other data) of `wrongreaders.py` differs from Linux.
