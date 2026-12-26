# squashfs-inv-data-001-b3

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 3 inodes, an export table.

Break of SQUASHFS-INV-DATA-001 (Every block-list word of a file has a stored size above 0 (or the whole word is 0 for a hole), no larger than block_size, and the block (start_block plus the stored sizes before it, plus its own) lies below bytes_used): set inode:/f start_block=4294971488. a file with two names, whose inode has 64 bits for the place; the low half names the block of g.
A reader with the mistake keeps 32 bits of where the data begins: f holds the data of g.
On this image `start-32` (other data) of `wrongreaders.py` differs from Linux.
