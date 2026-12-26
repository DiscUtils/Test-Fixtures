# squashfs-inv-data-008-b1

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 3 inodes, 1 fragment block, an export table.

Break of SQUASHFS-INV-DATA-008 (The block list holds floor(file_size/block_size) words when the inode has a fragment and ceil(file_size/block_size) when it has none (0xFFFFFFFF); a zero-length file has none; the list lies wholly inside the inode table stream, directly after the fixed part of the inode. Exception: the extended inode that gensquashfs writes for an all-zero nosparse file whose fragment block was dropped holds one surplus block word 0 although it has a fragment (SQUASHFS-FRAG-043)): set inode:/f file_size=0x7fffffffffffffff. the largest size that is no negative number.
Judged: no reader is named: who works the number of blocks out with signed numbers gets a negative one, and an empty file; Linux gives an error and none of the data.
