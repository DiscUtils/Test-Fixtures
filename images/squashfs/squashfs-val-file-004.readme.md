# squashfs-val-file-004

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, an export table.

SQUASHFS-VAL-FILE-004: Basic regular file under NO_FRAG with size not a multiple of block_size: last block is a short data block, block list has ceil(size/block_size) words, fragment 0xFFFFFFFF.
A reader with the mistake expects each tail in a fragment: the end of the file is missing.
On this image `tail-block-lost` (silent zeros) of `wrongreaders.py` differs from Linux.
