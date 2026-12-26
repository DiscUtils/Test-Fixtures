# squashfs-inv-data-009

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 3 inodes, an export table.

Break of SQUASHFS-INV-DATA-009 (Each block-list word has bits 25-31 clear: bit 24 is the uncompressed flag and bits 0-23 the on-disk size): set inode:/f block_list[0]=0x02000000. the size bits are 0, so that leaving bit 25 out changes what is read.
A reader with the mistake takes the first block for a hole, and reads its data as the second block.
On this image `size-zero-is-hole` (other data) of `wrongreaders.py` differs from Linux.
