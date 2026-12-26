# squashfs-frag-016

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 1048576-byte blocks, 5 inodes, 1 fragment block, an export table.

SQUASHFS-FRAG-016: Fragment blocks at the minimum block size 4096 and at the maximum 1 MiB [1048576].
A reader with the mistake takes 128 KiB for the block size: the files fail.
On this image `block-128k` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
