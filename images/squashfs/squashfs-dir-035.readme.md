# squashfs-dir-035

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 140003 inodes, 11 fragment blocks, an export table.

SQUASHFS-DIR-035: Extended dir inode 32-bit fields: file_size, start_block, nlink, parent_inode at values above 16 bits (start_block over 65535 metadata offsets).
A reader with the mistake reads from the first metadata block of the table: another folder's entries.
On this image `dir-start-ignored` (other data) of `wrongreaders.py` differs from Linux.
