# squashfs-val-compress-005

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, lz4, 131072-byte blocks, 43 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-COMPRESS-005: lz4 options block version=1 flags=1 (LZ4_HC); mksquashfs -Xhc.
A reader with the mistake takes the HC flag for a form it cannot read: refuses the volume.
On this image `option-flags-zero` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
