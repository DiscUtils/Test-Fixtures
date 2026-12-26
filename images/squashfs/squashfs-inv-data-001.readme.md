# squashfs-inv-data-001

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 3 inodes, an export table.

Break of SQUASHFS-INV-DATA-001 (Every block-list word of a file has a stored size above 0 (or the whole word is 0 for a hole), no larger than block_size, and the block (start_block plus the stored sizes before it, plus its own) lies below bytes_used): grow 16384 4d61726b; pad 4d61726b; set inode:/f start_block=pos:meta:inode:0. start_block is changed, not the size word: a larger size alone would break the block's length too.
A reader with the mistake reads the block that ends behind bytes_used: the tables and what lies behind the volume for the file's data.
On this image `used-ignored` (other data) of `wrongreaders.py` differs from Linux.
