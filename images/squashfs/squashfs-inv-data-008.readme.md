# squashfs-inv-data-008

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 3 inodes, 2 fragment blocks, an export table.

Break of SQUASHFS-INV-DATA-008 (The block list holds floor(file_size/block_size) words when the inode has a fragment and ceil(file_size/block_size) when it has none (0xFFFFFFFF); a zero-length file has none; the list lies wholly inside the inode table stream, directly after the fixed part of the inode. Exception: the extended inode that gensquashfs writes for an all-zero nosparse file whose fragment block was dropped holds one surplus block word 0 although it has a fragment (SQUASHFS-FRAG-043)): set inode:/f file_size=9096. g has the mode 0400: type and mode read as the word 0x01000002.
A reader with the mistake takes the type and mode of the next inode for a block word: 2 bytes of another file, zeros, and then the tail.
On this image `short-block-padded` (other data) of `wrongreaders.py` differs from Linux.
