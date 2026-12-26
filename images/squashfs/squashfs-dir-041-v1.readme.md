# squashfs-dir-041-v1

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

SQUASHFS-DIR-041: Directory inode start_block beyond the directory table, or offset 8192 or more (reader-only field-edit).
A reader with the mistake reads the first metadata block, or its start, in place of the one that is not there: another folder's entries.
On this image `dir-offset-ignored` (other data) of `wrongreaders.py` differs from Linux.
