# squashfs-file-018

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

SQUASHFS-FILE-018: Tail ending exactly at the end of a block_size fragment block (offset + tail size = block_size).
A reader with the mistake takes the fragment block's first bytes: another file's tail.
On this image `tail-at-zero` (other data) of `wrongreaders.py` differs from Linux.
