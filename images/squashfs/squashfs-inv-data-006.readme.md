# squashfs-inv-data-006

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 3 inodes, an export table.

Break of SQUASHFS-INV-DATA-006 (A hole is the block word 0; a word with the uncompressed bit (bit 24) set and size 0 (0x01000000) is not a valid stored block): set inode:/f block_list[0]=0x01000000.
A reader with the mistake takes the first block for a hole, and reads its data as the second block.
On this image `size-zero-is-hole` (other data) of `wrongreaders.py` differs from Linux.
