# squashfs-dup-004

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 3 inodes, an export table.

SQUASHFS-DUP-004: Duplicate files with deduplication off (superblock flag DUPLICATE bit 6 clear): data stored twice, distinct start_block.
A reader with the mistake takes one block size for all volumes: the file reads short or fails.
On this image `block-128k` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
