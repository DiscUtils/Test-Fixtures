# squashfs-frag-037

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, zstd, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

SQUASHFS-FRAG-037: Image written with zstd compression (mksquashfs -comp zstd) whose files have tails: the fragment block is compressed with zstd; with -Xcompression options block where the compressor has one.
A reader with the mistake takes no block for compressed: the tail is stored bytes, or fails.
On this image `data-always-raw` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
