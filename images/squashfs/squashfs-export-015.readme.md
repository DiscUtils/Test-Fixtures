# squashfs-export-015

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 6 inodes, 1 fragment block, an export table.

SQUASHFS-EXPORT-015: export table as written by gensquashfs and tar2sqfs --exportable: table position and layout per writer.
A reader with the mistake counts the entries from 0: each handle opens the next inode.
On this image `export-from-zero` (other data) of `wrongreaders.py` differs from Linux.
