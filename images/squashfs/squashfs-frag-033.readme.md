# squashfs-frag-033

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

SQUASHFS-FRAG-033: Image written with gzip compression (mksquashfs -comp gzip) whose files have tails: the fragment block is compressed with gzip; with -Xcompression options block where the compressor has one.
A reader with the mistake takes no block for compressed: the tail is stored bytes, or fails.
On this image `data-always-raw` (other data) of `wrongreaders.py` differs from Linux.
