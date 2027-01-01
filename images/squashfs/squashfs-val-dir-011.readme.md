# squashfs-val-dir-011

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 140003 inodes, 11 fragment blocks, an export table.

SQUASHFS-VAL-DIR-011: Extended dir inode 32-bit fields: file_size, start_block, nlink, parent_inode at values above 16 bits (start_block over 65535 metadata offsets).
A reader with the mistake keeps 16 bits of the place of the listing: the names of b are not found.
On this image `folder-start-16` (other data) of `wrongreaders.py` differs from Linux.
