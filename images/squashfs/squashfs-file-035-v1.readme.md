# squashfs-file-035-v1

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 8192-byte blocks, 2 inodes, an export table.

SQUASHFS-FILE-035: Basic file inode with a multi-block block list in an image with block_size 8192 and in one with 65536, read by the FILE_CACHE and by the FILE_DIRECT decompressor path [8192].
A reader with the mistake takes 128 KiB for the block size: the file fails.
On this image `block-128k` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
