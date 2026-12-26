# squashfs-dev-013

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, an export table.

SQUASHFS-DEV-013: device with major 4095 and minor 0xfffff (the largest values mksquashfs keeps).
A reader with the mistake reads 8 bits of each number: 255:255 for 4095:1048575.
On this image `old-dev` (other data) of `wrongreaders.py` differs from Linux.
