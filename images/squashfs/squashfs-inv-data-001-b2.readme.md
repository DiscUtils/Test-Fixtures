# squashfs-inv-data-001-b2

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 3 inodes, an export table.

Break of SQUASHFS-INV-DATA-001 (Every block-list word of a file has a stored size above 0 (or the whole word is 0 for a hole), no larger than block_size, and the block (start_block plus the stored sizes before it, plus its own) lies below bytes_used): grow 20480 4d61726b; pad 4d61726b; set inode:/f start_block=16384. the block is behind bytes_used and inside the file, not at 0x10000000.
A reader with the mistake reads the block that lies behind bytes_used: marks from behind the volume for the file's data.
On this image `used-ignored` (other data) of `wrongreaders.py` differs from Linux.
