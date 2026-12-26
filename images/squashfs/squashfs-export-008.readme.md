# squashfs-export-008

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 1502 inodes, 1 fragment block, an export table.

SQUASHFS-EXPORT-008: export entries: inode reference (block<<16|offset) of inode number i+1, including the root's entry and offsets up to 8191.
A reader with the mistake looks for the inode of an entry in the table's first metadata block: other objects.
On this image `export-block-ignored` (other data) of `wrongreaders.py` differs from Linux.
