# squashfs-frag-013

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 4 inodes, 1 fragment block, an export table.

SQUASHFS-FRAG-013: Several files packed into one fragment block at increasing offsets; the last tail ends exactly at block_size (full fragment block).
A reader with the mistake takes the fragment block's first bytes: another file's tail.
On this image `tail-at-zero` (other data) of `wrongreaders.py` differs from Linux.
