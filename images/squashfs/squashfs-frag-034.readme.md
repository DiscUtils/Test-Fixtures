# squashfs-frag-034

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, lzo, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

SQUASHFS-FRAG-034: Image written with lzo compression (mksquashfs -comp lzo) whose files have tails: the fragment block is compressed with lzo; with -Xcompression options block where the compressor has one.
A reader with the mistake takes no block for compressed: the tail is stored bytes, or fails.
On this image `data-always-raw` (other data) of `wrongreaders.py` differs from Linux.
