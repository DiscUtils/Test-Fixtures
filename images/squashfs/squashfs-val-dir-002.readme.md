# squashfs-val-dir-002

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 306 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-DIR-002: Basic directory inode whose listing starts in a later directory metadata block (start_block non-zero, relative to directory_table_start).
A reader with the mistake reads from the first metadata block of the table: another folder's entries.
On this image `dir-start-ignored` (other data) of `wrongreaders.py` differs from Linux.
