# squashfs-dev-012

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, an export table.

SQUASHFS-DEV-012: device with minor 255 (largest in the low byte).
A reader with the mistake takes the word for major << 20 | minor: 0:511 for 1:255.
On this image `kernel-dev` (other data) of `wrongreaders.py` differs from Linux.
