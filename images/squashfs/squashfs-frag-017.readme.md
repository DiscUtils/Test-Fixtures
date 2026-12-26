# squashfs-frag-017

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

SQUASHFS-FRAG-017: Last fragment block positioned directly before the inode table (its start_block + stored size equals inode_table_start).
A reader with the mistake does not read the tail: the file ends in zeros.
On this image `tail-dropped` (silent zeros) of `wrongreaders.py` differs from Linux.
