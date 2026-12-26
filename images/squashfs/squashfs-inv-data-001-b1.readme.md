# squashfs-inv-data-001-b1

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 3 inodes, an export table.

Break of SQUASHFS-INV-DATA-001 (Every block-list word of a file has a stored size above 0 (or the whole word is 0 for a hole), no larger than block_size, and the block (start_block plus the stored sizes before it, plus its own) lies below bytes_used): set inode:/f block_list[0]=0x01002000. block size 4096, the word says 8192.
A reader with the mistake takes the 8192 stored bytes of the first block: the second and third block are read 4096 bytes too far, the end from g.
On this image `block-any-length` (other data) of `wrongreaders.py` differs from Linux.
