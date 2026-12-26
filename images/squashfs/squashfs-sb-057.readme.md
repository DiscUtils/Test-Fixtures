# squashfs-sb-057

**Facts** (generated from the build log and the tally): an image; SquashFS 4.65535, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-SB-057: reader-only: s_major=4 with s_minor 0x8000..0xFFFF (negative as signed short) is accepted by the kernel.
A reader with the mistake takes 0 for the only minor version: refuses a volume that the driver takes.
On this image `minor-zero` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
