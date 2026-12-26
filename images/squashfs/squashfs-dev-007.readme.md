# squashfs-dev-007

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

SQUASHFS-DEV-007: rdev in old 16-bit encoding (major<<8|minor, below 65536), boundary 255:255.
A reader with the mistake takes the word for major << 20 | minor: 0:65535 for 255:255.
On this image `kernel-dev` (other data) of `wrongreaders.py` differs from Linux.
