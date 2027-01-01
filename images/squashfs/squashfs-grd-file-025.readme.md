# squashfs-grd-file-025

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 3 inodes, 2 fragment blocks, an export table.

Break of SQUASHFS-GRD-FILE-025 (An extended regular file inode's file_size, read as a signed 64-bit value, is not negative (at most 2^63-1)): set inode:/f file_size=0x8000000000000064. the low half is 100, not 0.
A reader with the mistake takes the low 32 bits, 100: the file is the beginning of its tail.
On this image `file-size-32` (other data) of `wrongreaders.py` differs from Linux.
