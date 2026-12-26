# squashfs-export-011

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 2 fragment blocks, an export table.

SQUASHFS-EXPORT-011: Export table after an append: rewritten for the larger inode count, new inodes numbered after existing ones.
A reader with the mistake counts the entries from 0: each handle opens the next inode.
On this image `export-from-zero` (other data) of `wrongreaders.py` differs from Linux.
