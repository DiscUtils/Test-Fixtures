# squashfs-val-dir-006

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 303 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-DIR-006: Directory whose entries refer to inodes in two different inode metadata blocks: a new header (run) starts where the inode start_block changes.
A reader with the mistake looks for the inodes of all entries in the table's first metadata block: other files, or errors.
On this image `entry-block-ignored` (other data) of `wrongreaders.py` differs from Linux.
