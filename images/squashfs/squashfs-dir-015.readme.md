# squashfs-dir-015

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 302 inodes, 1 fragment block, an export table.

SQUASHFS-DIR-015: Entry offset field: inode offset within its metadata block 0 and a large value near the block end; the header start_block gives the block.
A reader with the mistake keeps 12 bits of an inode's offset: other inodes for those in the block's second half.
On this image `inode-offset-12` (other data) of `wrongreaders.py` differs from Linux.
