# squashfs-inv-packing-023

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 4 inodes, 1 fragment block, an export table.

Break of SQUASHFS-INV-PACKING-023 (Superblock flags 'uncompressed inodes', 'uncompressed fragments' and 'uncompressed ids' (bits 0, 3, 11) are set only when every block of that kind is stored uncompressed (bit 15 / bit 24 set)): set sb flags=|0x9.
A reader with the mistake takes the compressed inode table as it is stored, and refuses the volume, which Linux reads.
On this image `raw-when-flagged` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
