# squashfs-inv-data-004

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 3 inodes, 2 fragment blocks, an export table.

Break of SQUASHFS-INV-DATA-004 (A regular file inode with a fragment (fragment field not 0xFFFFFFFF) has a file_size that is not a multiple of block_size): set inode:/f file_size=4096.
A reader with the mistake gives the first block as the whole file: its tail is lost.
On this image `tail-any-size` (other data) of `wrongreaders.py` differs from Linux.
