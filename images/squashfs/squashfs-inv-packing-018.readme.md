# squashfs-inv-packing-018

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

Break of SQUASHFS-INV-PACKING-018 (When the fragment count is non-zero it does not exceed the inode count (every fragment is used by at least one file inode)): set sb fragments=400.
A reader with the mistake refuses the volume, which Linux reads: the count is above the number of inodes.
On this image `fragments-bound` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
