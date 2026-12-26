# squashfs-comp-026-v2

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 43 inodes, 1 fragment block, an export table.

SQUASHFS-COMP-026: xz options flags with unknown bits set (bit 8 other than tng EXTREME, or bits 9 and above); kernel reads only dictionary_size [0xffffffff].
A reader with the mistake refuses an option flag it does not know, which the driver never reads.
On this image `option-flags-known` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
