# squashfs-val-meta-006

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, an export table.

SQUASHFS-VAL-META-006: Superblock flag NOD (uncompressed data, bit 1) set while a file's data blocks are compressed.
A reader with the mistake goes by the flag, which says raw: gives stored bytes, or fails.
On this image `data-raw-by-flag` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
