# squashfs-val-compress-001

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 43 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-COMPRESS-001: superblock compression_id=1 (ZLIB), data and metadata blocks compressed with it (mksquashfs -comp gzip; gensquashfs -c gzip).
A reader with the mistake takes the streams for deflate without the zlib header: the mount fails.
On this image `raw-deflate` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
