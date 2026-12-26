# squashfs-inv-packing-025

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 516 inodes, 514 fragment blocks, an export table.

Break of SQUASHFS-INV-PACKING-025 (The fragment table blocks hold 512 entries each uncompressed (8192 bytes), except the last, which holds fragments mod 512 entries (or 512)): set meta:frag:0 header=0x9ff0.
A reader with the mistake puts the blocks one after the other: fragment 511 is the entry of 512, and a file holds the data of another.
On this image `tables-concatenated` (other data) of `wrongreaders.py` differs from Linux.
