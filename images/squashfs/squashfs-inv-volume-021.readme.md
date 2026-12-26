# squashfs-inv-volume-021

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

Break of SQUASHFS-INV-VOLUME-021 (flags: bit 2 (the retired check bit) and bits 12 to 15 are zero): set sb flags=|4.
A reader with the mistake refuses the volume, which Linux reads: the bit has no use any more.
On this image `unknown-flags-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
